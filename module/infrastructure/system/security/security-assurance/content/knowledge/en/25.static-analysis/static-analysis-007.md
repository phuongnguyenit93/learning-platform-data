# CI Integration: Bringing Static Analysis into Continuous Security Assurance

## 1. Why Integrate Static Analysis into CI?

A Java HR SaaS team requires every code change to undergo security checks before merge. On local workstations, some developers run the static analyzer while others skip it due to time pressure, mismatched configs, or uncertainty about handling results. An authentication fix is merged without inspection; weeks later, a pentest report points out newly added code using untrusted input to construct a query.

Relying on reminders like “remember to run SAST” leaves the organization with no proof that **all in-scope changes were checked**. CI (Continuous Integration) can serve as a **unified control point**, where every change is built, scanned by static analysis tools, logged, and evaluated against policy before proceeding to merge/release.

**CI integration for Static Analysis** means incorporating source code, bytecode, configuration, or artifact analyses into the CI pipeline on defined events; securing how tools execute, normalizing findings, enforcing risk-based quality gates, and retaining **auditable evidence** of scope, versions, results, exceptions, and decisions.

In the **Static analysis** chapter of **SECURITY_SECURITY_ASSURANCE**, the goal goes beyond “adding a scanner step.” We build an **evidence-based capability** to verify that software changes meet security requirements within inspection scope—from threats/risks and security controls to testing, auditing, remediation, and continuous assurance across development and operations.

### Learning Objectives

After this lesson, learners can:

1. Distinguish SAST, linting, bytecode analysis, SCA, secret scanning, IaC scanning, and dynamic testing in CI.
2. Design static analysis pipelines for pull/merge requests, protected branches, releases, and scheduled scans.
3. Choose appropriate scopes, scanners, rule sets, runners, and caching mechanisms based on risk and operational capacity.
4. Establish a **new findings gate**, baseline, triage, controlled suppression, and failure handling when scanners fail to run.
5. Protect pipelines against untrusted code/PRs, token exposure, overly broad write permissions, and dependency/toolchain compromise.
6. Integrate outputs like SARIF or equivalent formats while preserving provenance, versions, artifacts, and limitations.
7. Build pipeline test plans, negative cases, and bypass attempts; verify quality gates actually enforce in practice.
8. Convert alerts into findings, remediation, retests, risk decisions, and audit-grade evidence.

> **Scope note:** commands and YAML in this lesson are illustrative examples that must be adapted and verified against the CI platform, build tools, and analyzers in use. No static analyzer guarantees finding every vulnerability. Gate rules, remediation deadlines, and legal obligations must follow organizational policy and scope.

## 2. Placing Static Analysis Correctly in the CI Ecosystem

**Static analysis** examines code or artifacts without executing the target application through complete functional test flows. Depending on the tool, analysis may rely on text, ASTs, control/data flow, bytecode, or language/framework models.

| Method | Primary target | What can it find/evaluate? | Key limitations |
| --- | --- | --- | --- |
| **SAST** | Source/AST/data flow | Patterns like injection, insecure API usage, tainted data flows, hardcoded decisions. | Depends on rules, framework modeling; misses full runtime context. |
| **Bytecode static analysis** | Java bytecode/JARs | Many API misuse, nullness, concurrency, or security patterns. | May lack business semantics and source mappings. |
| **Lint/style** | Source code | Conventions, maintainability, simple anti-patterns. | Do not call every style violation a security vulnerability. |
| **SCA/dependency analysis** | Manifests, lockfiles, SBOMs, package metadata | Known vulnerable dependencies, licenses, affected versions. | Does not automatically prove runtime reachability or exploitation. |
| **Secret scanning** | Source, commits, history, configs | Strings likely to be tokens/keys/credentials. | False positives; hard to tell if tokens remain active/exposed. |
| **IaC/config analysis** | Terraform, Kubernetes, cloud configs | Weak policies, public exposure, missing encryption or IAM guardrails. | Does not automatically represent effective cloud state/drift. |
| **DAST** | Running application | Observable HTTP/runtime behavior. | Not static analysis; requires deployed environment and test authorization. |
| **Unit/integration/security tests** | Executed code with test data | Business rules, authorization, contracts, and runtime security properties. | Coverage depends on test design. |
| **Manual design/code review** | Architecture, trust boundaries, use cases | Business logic, misuse, assumptions, control gaps. | Requires expertise and evidence; not replaced by automation. |

SAST can catch an unvalidated data path reaching a SQL sink. However, **BOLA/IDOR**—an authenticated endpoint returning another tenant's data—may go undetected from source alone if the analyzer lacks business ownership/permission semantics. Combine **SAST + authorization tests + threat modeling + design reviews + runtime evidence**.

### 2.1. CI Does Not Equal Security Assurance

CI answers “Did this job run and what did it return?”. Assurance asks deeper questions: **which exact code/artifact was scanned, which tool/rule versions ran, was it complete, were results accurate/triaged, what was skipped, and is there remediation/retest evidence?** A green checkmark means nothing if the pipeline did not run on the branch actually being merged.

### 2.2. Quality Gates Differ from Scanner Execution

A scanner may execute cleanly yet find a High vulnerability; “execution success” does not mean the policy passed. Conversely, a scanner crash exits with an error; pipelines must never treat an empty output as “0 findings.” Separate three states:

- **Execution:** did the scanner complete properly over the right scope?
- **Analysis:** what are the findings, uncertainties, and coverage?
- **Policy decision:** is merge/release allowed, blocked, or requiring review/exception?

## 3. Control Objectives of CI Integration

| Control objective | Claim to prove | Expected evidence |
| --- | --- | --- |
| **Coverage** | All code changes in protected scope pass through appropriate scanners. | Trigger/branch policies, commit SHA, path scope, job records. |
| **Consistency** | Tools, rule sets, and build settings have governed versions/policies. | Scanner digest/version, configuration hash, rule policy ref. |
| **Correctness** | Rule/security findings map to code and context sufficient for triage. | Source locations, rule IDs, taint paths, triage/repro notes. |
| **Enforcement** | Findings violating the gate cannot be arbitrarily bypassed. | Required checks, failed-PR negative tests, override audits. |
| **Reliability** | Scan failures/missing reports are never interpreted as Pass. | Error handling, timeout/retry behavior, job health. |
| **Isolation** | Untrusted PR code cannot access secrets or publish/release permissions. | Token permissions, runner policies, fork behavior tests. |
| **Integrity** | Scanners, rules, and result artifacts cannot be tampered with. | Pinned tool versions, provenance, artifact digests/signatures if needed. |
| **Triage** | False positives and exceptions are governed with owners/reasons/expiry. | Finding state history, suppression records, review evidence. |
| **Remediation** | Every serious finding has an owner, action, and retest before closure. | PRs, commits, builds, rescans, manual verification. |
| **Auditability** | Others can reconstruct the decision for any merge/release. | Change ID, source/target SHA, scan outcome, gate decision, reviewer. |

Never use a single `scanner_enabled=true` setting as blanket proof of all ten objectives.

## 4. Defining Scan Scope by Assets and Risk

Before editing CI YAML, inventory **repositories, modules, languages, builds, artifacts, services, and deployment paths**. Do not focus solely on the code developers happen to be editing.

### 4.1. Scoping Questions

- Is the repository a monorepo or multi-repo? Are there Java/Kotlin, JavaScript frontends, IaC, Dockerfiles, generated code?
- Is PR code built into production images? Are there separate maintenance/hotfix branches?
- Where are dependencies managed? Maven/Gradle, transitive dependencies, vendor JARs?
- Are there background workers, serverless functions, or internal jobs distinct from public APIs?
- Does the scanner need source code, compiled bytecode, debug symbols, or dependency resolution?
- Which modules hold secrets, admin privileges, payroll, payments, authorization, or cryptography?
- Which paths are excluded, why, who approved, and when are they re-reviewed?
- Do forked PRs, external contributors, or generated code carry distinct trust profiles?

### 4.2. Inventory and Coverage Table

| Scope ID | Source/artifact | Risk | Scan requirement | Owner |
| --- | --- | --- | --- | --- |
| `SRC-API-01` | Payroll Java API | Tenant isolation, authorization, injection. | PR SAST + full branch scan + security tests. | API team. |
| `SRC-WORKER-02` | Export worker | Sensitive data handling, jobs, deserialization. | Bytecode/source SAST per tool support. | Worker team. |
| `SRC-WEB-03` | Frontend | XSS, unsafe DOM, secrets. | Frontend static rules + tests. | Web team. |
| `SRC-INFRA-04` | IaC/Kubernetes | Network/IAM, secret exposure, config. | IaC analysis, policy-as-code. | Platform. |
| `SRC-DEPS-05` | Maven dependencies | Known CVEs/supply chain. | SCA/SBOM (separate control path, linked). | Engineering + VM. |
| `SRC-CI-06` | CI workflow definitions | Token permissions, unsafe triggers, unpinned actions. | CI config/security review. | DevSecOps. |

**Do not infer “100% coverage” from the count of repositories with scanners enabled.** The denominator must track artifacts actually built/deployed, including hotfix branches, scheduled jobs, and release pipelines.

## 5. CI Events: When to Scan and How Deeply?

Different CI events present different opportunities and risks. A single pipeline for all events may be too slow or lack coverage.

| Trigger | Goal | Recommended scan | Gate/limitation |
| --- | --- | --- | --- |
| **Pull/merge request** | Fast feedback before merge. | Incremental/new-code scan and priority rules. | Prevent untrusted PRs from reading secrets; required check. |
| **Protected branch push** | Verify merged commit. | Full scan or scans ensuring integration coverage. | Catches issues from merge combinations/branch diffs. |
| **Release/tag candidate** | Verify artifact intended for deployment. | Appropriate full scan + security tests/artifact provenance. | Release gate must bind to exact commit/artifact. |
| **Nightly/scheduled** | Deep scans and rule/tool updates. | Full repo, resource-heavy rules, historical trends. | Findings need owners, not ignored reports. |
| **New rule/scanner version** | Detect regression/detection coverage shifts. | Baseline migration, comparison scans. | Do not blame code regressions on developers if caused by rule changes. |
| **Emergency/hotfix** | Urgent yet retains baseline controls. | Risk-proportional fast scan + mandatory follow-up. | Authorized exception, TTL, no indefinite bypass. |
| **Manual re-run** | Reproduce scans or retest fixes. | Exact inputs/config/version recorded. | Does not substitute for mandatory checks if rerun on another branch. |

### 5.1. Combining Fast Feedback and Full Assurance

A practical design:

1. PR: minimal compile/test, priority SAST rules, findings on changed lines/flows.
2. Protected branch: broader scans covering cross-module data flows.
3. Release: verify exact artifact, vulnerability/requirements, and policy gate.
4. Nightly: deep scans, query/rule updates, trend/reconciliation against prior findings.

When rulesets scan only diffs for speed, **sources/sinks outside the diff** or exploit chains across untouched modules can be missed. Never label differential scans “full coverage”; periodic full scans and release checks must cover the rest.

### 5.2. Watch Branch/Commit History

CI must distinguish **PR head SHA, merge commit/synthetic merge SHA, protected branch head, and artifact build SHA**. Scan results on a PR head may not represent the post-merge artifact if conflicts, generated sources, or dependency resolution changed. Review branch protections and whether required checks re-run when the base branch advances per policy.

## 6. Architecture for Integrating Static Analysis into CI

A reference architecture separates **runners** (executing untrusted code), **analyzers** (scanning), **results stores** (retaining evidence), **policy engines** (deciding), **triage** (reviewing findings), and **release gates** (enforcing).

```mermaid
flowchart TD
    DEV["Pull request / code change"] --> VCS["Version control + branch policy"]
    VCS --> CI["CI orchestrator"]
    CI --> IDENT["Resolve commit/build + scan config"]
    IDENT --> BUILD["Isolated build / compile if required"]
    BUILD --> ANALYZER["Pinned static analyzer + rules"]
    ANALYZER --> RESULT["Structured findings + scanner status"]
    RESULT --> NORMALIZE["Validate schema, scope, fingerprint, source"]
    NORMALIZE --> POLICY["Quality gate / policy decision"]
    POLICY -->|"Pass"| MERGE["Allow merge / release checks"]
    POLICY -->|"Fail / unknown"| HOLD["Block or require authorized review"]
    RESULT --> EVIDENCE[("Protected evidence store")]
    POLICY --> EVIDENCE
    HOLD --> TRIAGE["Finding triage / exception / action"]
    TRIAGE --> RETEST["Fix and re-scan exact artifact"]
    RETEST --> CI
    EVIDENCE --> ASSURE["Security assurance / audit review"]
```

### 6.1. Trust Boundaries in the Diagram

**Source PR → CI runner:** contributors can alter code/build scripts, so treat source as untrusted input. Never grant production tokens to runners executing external PRs.

**Runner → scanner/toolchain:** scanner binaries, plugins, rule packs, and dependency resolution are also supply-chain inputs. Govern sources, versions/digests, and permissions.

**Scanner → report/policy engine:** reports can be missing, malformed, or overwritten. Policy gates must validate execution status and scope, not merely parse finding counts.

**Policy engine → merge/release:** required checks and approval controls must actually enforce on protected branches; an exit code 0 script means nothing if branches allow skipping.

**Report → analyst/dashboard:** findings contain paths, snippets, and sometimes secrets; permissions, retention, and log-injection protections must match sensitivity.

### 6.2. Do Not Equate SARIF Upload with Gate Enforcement

A workflow uploading SARIF successfully may display findings in the UI yet **does not automatically block merges**. Enforcement requires an independent required check/policy decision with explicit fail states. Depending on the platform, upload/analysis features and required-check enforcement have distinct permissions, configs, and limits.

## 7. Selecting Tools and Rule Sets

No single scanner suits all languages and flaw types. Choose tools based on **languages, framework models, rule quality, triage support, CI integration, build capabilities, and support**.

### 7.1. Illustrative Tool Categories

| Category | Common examples | Reference scope |
| --- | --- | --- |
| Multi-language source SAST | Semgrep, CodeQL, or equivalent commercial tools. | Rules/queries, data flow per language capabilities. |
| Java bytecode analysis | SpotBugs with appropriate rules/plugins, Find Security Bugs where fitting. | Patterns on compiled classes, security API misuse. |
| Java rule/policy checks | PMD, static rules in quality platforms. | Code quality and select security patterns; classify rules properly. |
| Secret scanners | Tools detecting secrets in code/commits. | Credential patterns; requires validation/revocation handling. |
| Infrastructure static checks | Policy-as-code/IaC scanners. | Cloud/IAM/K8s config patterns; does not replace effective runtime policy review. |
| SCA/SBOM | Dependency scanners and generators. | Known CVEs in dependencies; **not application logic SAST**. |

Tool names are functional examples; supported versions, licensing, SARIF, and CI permissions change over time. Verify current documentation/policies for your chosen tool instead of copying unmaintained legacy pipelines.

### 7.2. Choosing Rules by Threat Model

A Java SaaS handling sensitive data should prioritize:

- SQL/command/template injection and unsafe deserialization.
- Hardcoded secrets, insecure crypto, authentication/session misuse.
- Unsafe file/path operations, SSRF per framework models.
- Sensitive data logging and error-handling patterns.
- Dangerous security configuration/API usage.
- Service-specific custom patterns, e.g., prohibiting omitting `tenantRef` in repository helpers where static rules can enforce it.

**Document gaps explicitly:** SAST likely cannot fully understand tenant ownership, business approvals, cross-service authorization, runtime IAM, or feature flags. Map gaps to design reviews, tests, and operating assurance—never mark “covered” just because a rule shares a keyword.

### 7.3. Rule Quality and Customization

A good rule needs: ID/version, threat/weakness description, language/framework scope, true-positive/false-positive examples, severity metadata, detection limitations, rationale, and an owner. Custom rules should be tested like code, never pushed to CI simply because they ran against one sample file.

## 8. CI Integration Roadmap from Zero to Enforced Gate

Do not start by configuring “fail on any finding” on a repository holding thousands of old alerts. Rollout needs **baselines and handling authority**, while avoiding turning baselines into permanent shields hiding known flaws.

### 8.1. Phase 1 — Discover

1. Inventory repositories, modules, artifacts, CI entry points, and owners.
2. Identify threats/risks/security requirements to pick tools/rules.
3. Pilot the scanner on a representative build; record versions/configs/capabilities.
4. Measure runtime, cost, false-positive rate, and finding coverage.
5. Classify existing findings, high-impact exposures, and unsupported areas.
6. Record a baseline of existing issues with owners/deadlines and decisions.

The output of this phase is a **coverage and gap map**, not proof that the tool catches every weakness.

### 8.2. Phase 2 — Observe

Run the scanner in CI in observation mode—**without blocking every merge automatically**—yet collect reports/metadata and route genuinely severe vulnerabilities through handling workflows. Measure missed scans, permission failures, scanner crashes, memory/timeouts, and noise. For reachable critical vulnerabilities or active exploitation evidence, escalate immediately rather than waiting for tuning to finish.

### 8.3. Phase 3 — Enforce

Define quality gates, for example:

- Scanner must finish completely with a valid report on the exact commit.
- New confirmed findings in approved categories cannot merge without an exception.
- Critical security rules cannot be disabled by developers editing config in untrusted PRs.
- Branch protection requires passing CI checks on target branches/commits.
- Reviewers can follow an expiry-bound exception process rather than “re-running and ignoring.”

Assess impact on dev velocity, capacity, and signal quality; noisy enforcement without triage triggers informal bypasses.

### 8.4. Phase 4 — Continuous Assurance

Schedule periodic scans on protected branches/releases; update scanners/rules under governance; verify required checks aren't stripped; manage technical debt and SLAs; measure outcomes and false negatives from pentests/incidents; update threats/requirements and retest.

### 8.5. End-to-End PR Flow

```mermaid
flowchart TD
    PR["PR submitted / updated"] --> SRC["Identify trusted event, commit, scope"]
    SRC --> RUN["Isolated runner + pinned scanner/rules"]
    RUN --> DONE{"Execution complete and report valid?"}
    DONE -->|"No"| UNKNOWN["Infrastructure/tool failure: retry or block + investigate"]
    DONE -->|"Yes"| NEW["Normalize and compare baseline"]
    NEW --> TRIAGE["Rule severity, exploitability, owner, and context"]
    TRIAGE --> GATE{"Policy gate satisfied?"}
    GATE -->|"Yes"| PASS["Required check passes for exact commit"]
    GATE -->|"No"| BLOCK["Fail check / documented exception"]
    BLOCK --> FIX["Fix code or authorize bounded exception"]
    FIX --> PR
    PASS --> MERGE["Protected merge"]
    MERGE --> BRANCH["Full or post-merge scan + evidence"]
```

## 9. CI Runners Are Security Trust Boundaries

PR code can modify scripts, tests, build plugins, or dependencies to execute arbitrary commands during CI builds. This is critical for **forked pull requests** and external contributors. A scanner job often thought of as “reading source” may execute **build scripts, dependency installers, compiler plugins, and lifecycle hooks**.

### 9.1. Runner Isolation Principles

- Run untrusted-source PRs on isolated, ephemeral runners where feasible.
- Restrict outbound network and cloud/cluster permissions to job scope.
- Do not mount Docker sockets, host credentials, or production secrets into scan-only jobs.
- Use CI tokens with least privilege and short lifetimes.
- Never feed a cache writable by untrusted PRs into privileged release jobs.
- Separate source-analysis jobs from publish, deploy, or signing jobs.
- Bound resources/time to prevent resource exhaustion or fork-PR abuse.
- Evaluate third-party tools/runners and where source code/reports are transmitted.

### 9.2. Fork PRs and Privileged Events

In some CI platforms, normal pull-request events have restricted permissions, while events running in the **target repository context** carry broader privileges. If a privileged workflow checks out and runs code from an untrusted PR, contributors may extract job tokens/secrets if they control build steps. **Never use privileged PR execution to “fix scanner permission errors” without threat modeling.**

To comment results on PRs, a safer architecture **separates an unprivileged scan job** producing an untrusted artifact from a **constrained reporting job** that reads/validates the report under verified controls without executing PR code. Protect artifact provenance, identity, and prevent PR/comment content injection.

### 9.3. Self-Hosted Runners

Self-hosted runners can be long-lived and reach internal networks. Executing untrusted PRs allows malicious build scripts to taint workspaces/caches, steal credentials, or pivot across networks. Define **runner groups, isolation, cleanup/reimaging, workload identities, egress rules, and assignment policies**. Being “in a private VPC” does not make a runner safe.

### 9.4. CI Logs Are Sensitive Assets

SAST output can reveal code snippets, internal paths, unpatched findings, or detected secrets. Audit masking/retention/access for console logs, build artifacts, and dashboards. **Never print real tokens into logs to prove a secret scanner works.**

## 10. Permission Separation: Source Checkout, Findings Upload, and Release

A standard pipeline should partition permissions:

| Job | Minimum permissions potentially needed | Should not have by default |
| --- | --- | --- |
| PR static scan | Read source, fetch deps from approved sources, local output. | Production deploy, repo write, signing keys. |
| Report upload | Read scanner output and upload security results per platform. | Arbitrary shell execution with secrets and PR-controlled scripts. |
| Policy gate | Read validated findings, baseline, policy version; post required check if designed so. | Edit source or self-approve exceptions. |
| Protected branch/full scan | Read code and necessary artifacts; restricted result permissions. | Production environment credentials unless needed. |
| Release | Read verified artifacts, publish/deploy permissions per environment. | Taking untrusted PR inputs to execute privileged steps. |
| Exception approval | Role-based finding/waiver authority, audited. | Disabling required checks repo-wide indefinitely. |

### 10.1. Permissions by Environment

A CI workflow allowed to write scan results must still be barred from writing release artifacts. For deployments needing approvals/protected environments, separate runners and credentials. Never attach deploy secrets to scan steps just because they share a YAML file.

### 10.2. Protecting CI Configuration

YAML workflows, rule configs, exception lists, and gate scripts are **security-sensitive code**. Require protected branches, code owners/reviews, diff audits, and tests. If a PR can edit the workflow to drop a scan step, spoof a required check, or set `continue-on-error`, implement anti-bypass policies or fetch configurations from trusted sources.

## 11. Supply Chain of Analyzers, Rules, and Build Dependencies

Scanners are programs granted access to read source code, and sometimes build artifacts and secrets. They belong to the **software supply chain**, not just “a plugin.”

### 11.1. Elements to Pin and Track

- Versions/digests of analyzer binaries/containers and runtimes.
- Rule/query packs, custom configs, plugin versions.
- CI actions/orbs/templates or shared pipeline libraries.
- Build tools, JDK/runtimes, Maven/Gradle plugins, and dependency repositories.
- Base runner images and tools downloaded at runtime.
- License terms, provenance/attestation, maintainers, and update paths.

**Never download-and-execute from unverified URLs** in privileged jobs. For external actions, consider pinning full commit SHAs or controlled digests where supported, paired with an update cadence so infinite pinning doesn't leave vulnerabilities unpatched.

### 11.2. Caching, Lockfiles, and Reproducibility

Dependency caches save time yet can alter outcomes if untrusted PRs poison cache keys read by trusted jobs. Use **trust-level scoped caches**, cache provenance, and lockfile/toolchain invalidation where fitting. Maven/Gradle dependency resolution and plugin downloads require trusted registries, checksums, and handling for upstream outages.

Two scans on the same commit yielding different results can stem from **rule updates, dependency fetches, env flags, scanner versions, or cache poisoning**—not necessarily code edits. Evidence must trace origins.

### 11.3. Report Parsing Also Needs a Threat Model

A SARIF/report can contain attacker-controlled strings originating from source code. If rendered in dashboards, exported to CSV, or posted as automated comments, enforce sanitization/output encoding, size bounds, and access control. Never trust severity or rule metadata claimed by a PR-supplied report when policy requires verified sources.

## 12. Designing CI Steps with Explicit Failure States

A pipeline should separate:

1. **Resolve inputs:** commit SHA, repo/branch, modules, analyzer config, and policy.
2. **Prepare:** JDK/toolchain, dependencies, compile if required by analyzer.
3. **Analyze:** run tool; record versions/configs, logs, and exit status.
4. **Validate report:** confirm file exists, valid schema, coverage matches scope.
5. **Normalize/triage:** map rule IDs/severities, fingerprints, baseline, false positives.
6. **Policy evaluate:** new critical/high findings and in-scope exceptions.
7. **Publish:** upload report, annotate PR, store evidence per permissions.
8. **Enforce:** required check success/fail/unknown on exact commit.
9. **Follow-up:** tickets/actions, reviewers, remediation, and rescan.

### 12.1. Never Swallow Exit Codes

Anti-patterns like `scanner || true`, `exit 0` after failures, or steps with `continue-on-error: true` **without a separate status check** can turn incomplete scans green. If non-blocking scans are needed during observation, reports must explicitly mark `informational_only` and notify risk owners.

### 12.2. Fail-Safe Does Not Mean Halting All Development Indefinitely

A scanner timeout or external outage should classify as **Infrastructure/Analysis Unavailable**, not Pass or “High vulnerability.” Apply bounded retries, approved mirrors/fallbacks, pause protected merges, and escalate. Emergency exceptions may exist with explicit authority, timeboxes, follow-up verification, and risk ownership. Avoid designing systems where a tool outage freezes emergency patches indefinitely without an approved contingency path.

### 12.3. Recommended Status Table

| Execution | Findings/coverage | Policy decision |
| --- | --- | --- |
| Complete, valid report | No gate-violating findings in scope | Pass. |
| Complete, valid report | New finding violates approved rule | Fail, triage/remediation/exception. |
| Complete, valid report | Existing valid accepted findings | Pass/Conditional per policy, keep tracking debt. |
| Complete, valid report | Newly introduced rule finds new alerts | Triage per baseline/policy version; gate per urgency. |
| Incomplete/timeout | Unknown | Unknown/Block or documented contingency, **never 0 findings**. |
| Missing/invalid report | Unknown | Fail validation/Unknown, investigate. |
| Partial scan/unapproved exclusions | Insufficient coverage | Fail/Needs information per risk. |
| Scanner ran on wrong SHA | Results do not match artifact | Cannot authorize release. |

## 13. Example CI Structure for Java Applications

For Java, some analyzers read source directly, while others need **compiled classes** or the build graph for deep analysis. Define objectives clearly:

- **Compile/test** provides bytecode and proves the project builds.
- **SAST** uses source/bytecode matched to frameworks and rulesets.
- **SCA** analyzes dependencies in a separate pipeline linked to the same release.
- **Secrets/IaC** if in scope, kept distinct from “SAST passed” without explanation.
- **Policy check** consumes only reports from approved sources and versions.

### 13.1. Logical Job Sequence

```text
resolve exact repository/commit and protected CI policy
        |
prepare trusted runner and pinned JDK/build tool
        |
compile/build using approved dependency repositories
        |
run source/bytecode static analyzers with pinned rules
        |
verify scanner completed; validate and retain reports
        |
normalize findings; compare accepted baseline/new code
        |
evaluate policy; record evidence and required check
        |
publish annotations to authorized destinations
```

### 13.2. Maven/Gradle Considerations

- **Maven:** analyzers needing compiled classes run after the compile phase; if using Maven plugins, pin plugin versions and configure build reproducibility. Isolate in a security profile/job to avoid altering every standard build.
- **Gradle:** analyzer tasks must depend properly on compile/classes tasks; use controlled wrappers/versions and dependency locking where applicable.
- **Multi-module:** scanning only module `api` without `domain` or `worker` misses cross-module flows. Document the module graph and scan obligations.
- **Generated code:** inspect generation sources/taint paths; exclude only with justification and approval. Code generated and shipped to production can still harbor weaknesses.
- **Annotation processors/build plugins:** execute code during CI, placing them inside the trust model alongside dependencies.

### 13.3. Differentiate Gate Criteria by Source

For example, **SAST injection findings** may require owners to evaluate source→sink paths; **dependency CVEs** belong to SCA policy; **style warnings** should not receive High security severity. A unified dashboard can aggregate views while preserving **tool class, rule type, and decisions** separately.

## 14. GitHub Actions Sample: SAST Gate Separated from Deploy

The example below is an **illustrative CI architecture skeleton**, not a drop-in runnable workflow. Strings like `APPROVED_*` must be replaced with **approved full commit SHAs or releases** per CI controls; Maven profiles and gate scripts exist only when implemented and reviewed in the repository. It does not assume the current module already uses Maven, GitHub Actions, or a specific scanner.

```yaml
name: "Static analysis policy gate (illustrative)"

on:
  pull_request:
    branches: ["main"]
  push:
    branches: ["main"]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  sast:
    name: "SAST - validate and gate"
    runs-on: ubuntu-latest
    timeout-minutes: 30

    steps:
      - name: "Checkout exact revision"
        uses: actions/checkout@APPROVED_FULL_SHA_CHECKOUT
        with:
          persist-credentials: false

      - name: "Prepare Java toolchain"
        uses: actions/setup-java@APPROVED_FULL_SHA_SETUP_JAVA
        with:
          distribution: "temurin"
          java-version: "21"

      - name: "Build and analyze"
        shell: bash
        run: |
          set -euo pipefail
          # The security-ci profile is assumed to be implemented
          # and pinned in the repository's reviewed build config.
          ./mvnw -B -ntp -Psecurity-ci verify

      - name: "Validate report and apply approved policy"
        shell: bash
        run: |
          set -euo pipefail
          test -s target/security-reports/sast-results.json
          # This command is a placeholder for a reviewed policy gate.
          ./ci/sast-gate \
            --report target/security-reports/sast-results.json \
            --policy ci/security/sast-policy.yml \
            --scope pull-request-or-branch

      - name: "Upload sanitized diagnostics"
        if: always()
        uses: actions/upload-artifact@APPROVED_FULL_SHA_UPLOAD_ARTIFACT
        with:
          name: sast-run-evidence
          path: target/security-reports/approved-evidence/**
          if-no-files-found: error
          retention-days: 7
```

### 14.1. Why Does the Example Avoid `scanner || true`?

If the build, scanner, or policy gate fails, the job must report failure/unknown per approved mechanism. An evidence upload step with `if: always()` preserves diagnostics **without converting failure into pass**. Ensure uploaded artifacts contain no raw secrets, stay within classification rules, and enforce access control.

### 14.2. Why Is `security-events: write` Omitted?

Permissions to upload SARIF or security reports depend on CI provider and repository settings. **Jobs scanning PRs from untrusted sources do not need default write permissions to security results.** When needed, run a separate constrained reporting job receiving validated artifacts across a designed trust boundary, or store evidence internally per policy. Never switch read-only permissions to write-all just to push alerts to a dashboard.

### 14.3. Baselines and Policies Must Be Protected

Because PR code can edit `ci/security/sast-policy.yml` or `./ci/sast-gate`, never trust policy supplied by the very PR being evaluated for merge. A controlled model resolves **policies from the protected branch or a trusted central policy repository**, enforces cross-version reviews, and ensures jobs evaluate trusted policy.

### 14.4. Why Use Placeholders?

Full commit SHAs and Maven plugin configs depend on your organization and toolchain. Hardcoding fabricated SHAs or versions creates broken or dangerous configs. This sample teaches **layout and trust boundaries**, not a production-ready workflow.

## 15. GitLab CI and Other CI Platforms: Same Principles Apply

Keywords and secrets/rules mechanisms vary across CI systems, yet core requirements remain: **scan exact commits, produce artifacts, evaluate policy, enforce protected merge gates, and separate permissions**.

### 15.1. Conceptual GitLab CI Sample

```yaml
# Illustrative .gitlab-ci.yml fragment; adapt to the actual platform.
stages:
  - build
  - analyze
  - gate

variables:
  SCAN_POLICY_REF: "approved-security-policy"

build_java:
  stage: build
  script:
    - ./mvnw -B -ntp -DskipTests package
  artifacts:
    paths:
      - target/classes/
    expire_in: "1 day"

analyze_static:
  stage: analyze
  needs: ["build_java"]
  script:
    - ./ci/run-approved-sast
    - test -s target/security-reports/sast-results.json
  artifacts:
    when: always
    paths:
      - target/security-reports/approved-evidence/

apply_policy:
  stage: gate
  needs: ["analyze_static"]
  script:
    - ./ci/run-trusted-policy-gate
```

Commands like `./ci/...` are **hypothetical interfaces** to approved scripts, not standard executables. In real systems, specify artifact transfer across jobs, fail-safe report validation, runner permissions, merge-request/fork rules, branch protections, and evidence read access. If `analyze_static` fails before emitting a report, the gate and merge policy must still yield **fail/unknown**, not “pass because the gate job wasn't generated.”

### 15.2. Do Not Assume the Workflow File Is the Final Enforced Policy

On many platforms, required checks/approvals, protected branches, merge trains, release environments, and inherited/shared CI policies live outside the repository. Inspect **effective settings** via authorized UIs/APIs; YAML alone does not prove a check is mandatory before merge.

## 16. SARIF and Result Formats: What Makes Valid Evidence?

**SARIF** (Static Analysis Results Interchange Format) is a structured format for representing static analysis results. Many tools and platforms read/write SARIF; others use JSON/XML or custom schemas. Format choice does not increase accuracy; what matters is **provenance, scope, status, semantics, and traceability**.

### 16.1. Required Components of a Result

| Field/concept | Purpose |
| --- | --- |
| Tool/driver name/version | Identifies which tool ran and its compatibility. |
| Rule ID and rule metadata | Shows issue type, severity, remediation guidance, and rule version. |
| Source location | Path, line/column, artifact URI, mappings for builds/generated sources. |
| Message | Explains detected behavior without exposing secrets. |
| Level/severity metadata | Triage input; map to policy rather than trusting blindly. |
| Code flow/taint path if available | Source, propagation, and sink for reviewer verification. |
| Fingerprint/identity | Tracks findings across scans when code moves. |
| Baseline state | Compares new/existing/unchanged where supported by tool. |
| Run metadata | SHA, scanner/rule versions, config, timestamps, environment. |
| Analysis status | Complete/partial/failed, coverage, and error diagnostics. |

**Note:** much CI metadata belongs in an **evidence manifest wrapping SARIF**, since reports alone rarely capture protected policies, runner identities, approvals, secret handling, or full scan coverage.

### 16.2. Illustrative SARIF Fragment

```json
{
  "version": "2.1.0",
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleStaticAnalyzer",
          "version": "example-1.0",
          "rules": [
            {
              "id": "EXAMPLE-UNSAFE-QUERY",
              "shortDescription": {
                "text": "Untrusted data reaches query construction"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "EXAMPLE-UNSAFE-QUERY",
          "level": "error",
          "message": {
            "text": "Review the parameterization of this query"
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/ReportDao.java"
                },
                "region": {
                  "startLine": 41
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
```

This is an **illustrative fragment**; production reports should be generated by tools, schema-validated, and include fingerprints/flows where available. Never use hand-written JSON as proof an analyzer ran. `level: error` does not automatically equal a Critical vulnerability under organizational policy.

### 16.3. False Positives and Fingerprint Drift

If lines shift or files are renamed, fingerprints can change. If a tool changes its fingerprinting algorithm, old findings can look new. Implement **verifiable identity matching**, reviewer handling for duplicates/forks/renames, and audit history. Never delete a finding from the database merely because its old fingerprint vanished after narrowing scan scope.

### 16.4. Insufficient Reports Must Fail Validation

A SARIF file showing `results: []` when the analyzer crashed before running rules does not prove “0 vulnerabilities.” Gates must verify **scanner completed, expected modules output, report validity, run coverage, and exact commit**. Return Unknown/Failed per policy on parse errors, missing reports, or wrong projects.

## 17. Quality Gates: Setting Thresholds That Resist Abuse

Gating solely on finding count creates a false sense of security or incentives to relabel findings. An effective gate uses **risk scenarios, rule severity/confidence, asset criticality, new vs existing status, finding state, and exception validity**.

### 17.1. Sample Policy Decisions

| Condition | Example decision | Binding constraint |
| --- | --- | --- |
| New confirmed critical issue in scope | Block merge/release. | Requires triage and reviewer, barring valid emergency exception. |
| New high finding from high-confidence rule | Block or require security review per policy. | Do not rely solely on scanner-asserted labels. |
| Easily exploitable medium finding in sensitive API | May escalate urgency. | Verify asset/data/exploit context. |
| Existing finding with valid time-bound acceptance | Conditional pass/monitor. | Exception unexpired, matches exact asset/rule/version. |
| Verified scanner false positive | Scoped suppress or mark false positive. | Evidence, reviewer, and recheck triggers required. |
| Analyzer failed/missing coverage | Do not pass silently. | Retry/troubleshoot or authorized contingency. |
| PR touches only docs without affecting code/build | May skip scanner per policy. | Path filtering must not miss generated code/workflows. |
| Tool/rule update generates many new alerts | Baseline migration/triage. | Never disable all security gates indefinitely. |

### 17.2. Baselines Require Governance

A baseline snapshots existing findings at a point in time with tool/rule versions and scope, helping focus on **new code findings** to stop technical debt from growing. However, you must:

1. Review and classify critical/high existing findings by risk.
2. Maintain owners and remediation deadlines—never turn into “accepted forever.”
3. Compare matching project/branch/scope and compatible report formats.
4. Separate new tool detections from new code regressions.
5. Set Unknown status when incomplete scans break baseline comparisons.
6. Alert when baselines/exclusions expand without approval.

A project with 100 old High findings must not be advertised as an overall “security pass” just because a new PR introduced zero findings. Report accurately: **new-code gate passed, existing risk backlog remains**.

### 17.3. Policy-Driven Thresholds—Do Not Equate CVSS with SAST Priority

SAST rules may report `severity=ERROR`, `confidence=MEDIUM`; these labels are not CVSS Base scores. Reviewers should assess CWE/weakness class, taint paths, reachability, authorization context, and business impact. If internal findings use CVSS, score consistently under the right version rather than arbitrarily turning ERROR into 9.0.

### 17.4. Quality Gates Must Resist Bypass

Test negative scenarios: PR disables scanner, alters exclude configs, edits policy rules, fakes result files, posts status checks from another branch, or creates unrelated green workflows. Branch protection/CI governance must enforce the exact check on the **merge candidate**, never trusting arbitrary strings labeled `sast/pass`.

## 18. Suppression, False Positives, Accepted Risk, and Waivers

The goal is not zero dashboard alerts at any cost. Suppression can be appropriate when rules err or findings are truly mitigated, yet it is a **risk governance decision**, not just a source comment.

### 18.1. Distinguishing Statuses

| Status | Valid condition | What must not be misunderstood |
| --- | --- | --- |
| **Confirmed/open** | Finding has evidenced vulnerability in scope. | Does not mean an incident occurred. |
| **Needs validation** | Lacks verification of source/sink, build, asset, or framework model. | Do not auto-assign false positive. |
| **False positive** | Evidence shows rule alerted erroneously in tested context. | Does not mean rule is wrong everywhere. |
| **Not applicable/not affected** | Code path/component outside affected scope with proof. | Not merely because tests failed to exploit it. |
| **Mitigated** | Control reduces risk with runtime evidence. | Underlying weakness may remain. |
| **Accepted risk/waiver** | Authorized party accepts residual risk within scope/expiry. | Neither fixed nor a scanner error. |
| **Fixed/retested** | Code/config deployed and retested for expected behavior. | Never close solely on PR merge. |

### 18.2. Minimum Suppression Record

- Finding ID/fingerprint and rule ID/version.
- Source location or semantic scope, repository/branch/artifact.
- **Reason:** false positive/not affected/mitigation/accepted risk.
- Evidence ref, reviewer, asset/risk owner, and approval.
- Creation time, expiry/review triggers, and remediation plan if needed.
- Impact on policy gate, change history, and related findings.

**Never use broad wildcard ignores like “ignore all injection rules”** to clear releases. For false positives, narrow to the exact rule/path/fingerprint with evidence. Re-evaluate suppressions automatically or periodically upon code refactors or rule updates.

### 18.3. Handling Technical Disputes

A developer may claim input is sanitized. Reviewers must inspect **validator semantics, encoding context, actual sinks, bypass paths, and tests**—not just annotations. If still unclear, hold at Needs validation with interim risk controls rather than forcing an unsubstantiated Pass/Fail.

## 19. Turning SAST Findings into Accountable Remediation

Scanner alerts are only **inputs**. Vulnerability management/assurance programs must triage them through to remediation.

### 19.1. Triage Workflow

1. Normalize rules/locations and link commit, service, and asset.
2. Identify source/sink, exploit preconditions, trust boundaries, and data classes.
3. Deduplicate/reconcile fingerprint drift and inspect affected runtime paths.
4. Assess technical severity, confidence, exploitability, and context.
5. Set remediation priority, policy SLA, and escalation.
6. Assign owner, code changes/mitigations, tests, and review.
7. Re-scan **exact commit/build**, verifying original paths and variants.
8. Update finding/evidence, residual risk, and review triggers.

### 19.2. Java Finding Example

An analyzer flags concatenating `sortColumn` from a request into SQL `ORDER BY`. When code uses prepared statements for **values** yet concatenates column names/keywords, reviewers must separate **query identifiers** from bind parameters; identifier allowlists and internal mappings are standard defenses. If the query uses only a validated internal enum, the rule may be contextually false positive.

Do not just add an `ignore` annotation to pass the gate. Require **code fixes, negative tests with out-of-allowlist inputs, validation rules, and evidence**. For cross-tenant authorization findings, SAST patterns alone are insufficient; add multi-tenant negative integration tests.

### 19.3. Retesting Is More Than “Finding Disappeared”

Findings vanish when files are renamed, rules disabled, paths excluded, or scans fail. Closure requires proving **the code flaw is resolved, the analyzer ran completely with active rules, behavioral/security tests pass**, and no known alternate bypasses remain.

## 20. Handling Backlogs and Risk-Based SLAs

Organizations should neither drop gates by hiding legacy flaws nor block every fix when enabling a scanner uncovers large old backlogs.

### 20.1. Two-Track Plan

**New-code track:** enforce zero new critical/high findings starting at a standardized baseline/commit.

**Existing-debt track:** triage by severity, exploit signals, asset exposure, business impact, and due dates; manage a backlog with owners, time-bound exceptions, and age/time-at-risk tracking.

Both tracks must share a finding taxonomy and evidence model so one issue never holds conflicting statuses.

### 20.2. Deadlines Should Not Default Blindly to CVSS

Finding deadlines depend on security policy, criticality, exploit evidence, data sensitivity, deployment context, and specific obligations. An actively exploited High finding in production may demand urgent escalation; an unverified finding needs a validation deadline. Never invent a global SLA like “High must be fixed in 7 days” unless approved by the organization.

### 20.3. Overdue Findings and Exceptions

When fixes slip, require owners and escalation: containment, compensating controls, time-bound risk acceptance with authority, and ongoing scanning/monitoring. Never grant indefinite waivers solely because a finding predated the baseline.

## 21. Java Example: Detecting and Fixing a Bug Through CI

The example below is **educational code with fake data**, not a standalone compilable application. It shows the chain **source → sink → scanner finding → code fix → SAST rerun → security regression test**.

### 21.1. Unsafe Query Path

```java
// Illustrative anti-pattern: DO NOT use in production.
String employeeId = request.getParameter("employeeId");
String sql = "SELECT * FROM employee WHERE id = '" + employeeId + "'";
try (Statement statement = connection.createStatement();
     ResultSet rows = statement.executeQuery(sql)) {
    // ...
}
```

If `employeeId` is untrusted, concatenating into SQL creates SQL injection risk. A taint-aware SAST engine can trace request parameter → `executeQuery`, though confidence depends on framework/source/sink models and implementation details.

### 21.2. Parameterized Model

```java
// Illustrative fix: use bind parameters for data values.
String employeeId = request.getParameter("employeeId");
String sql = "SELECT id, tenant_id, name FROM employee WHERE id = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, employeeId);
    try (ResultSet rows = statement.executeQuery()) {
        // Consume authorized rows only.
    }
}
```

Prepared statements keep bound values from becoming SQL syntax, yet **do not prove the user is authorized to read that employeeId**. In multi-tenant SaaS, enforce **tenant/resource ownership** from authenticated context and database/application authorization, never client-supplied tenant IDs. Design **negative tests confirming tenant A cannot read tenant B's record**.

### 21.3. What CI Must Record

| Stage | Expected evidence |
| --- | --- |
| PR before fix | Rule/finding ID, source/sink path, commit SHA, and scanner version. |
| Triage | Confirmed/Needs validation, asset/endpoint context, security requirement, and owner. |
| After fix | PR diff, code review, unit/integration tests for unsafe inputs and tenant ownership. |
| Rescan | Report matching new commit, rule still enabled, scan complete. |
| Policy | New finding gone or validly treated; required check true on exact commit. |
| Closure | Runtime/follow-up tests if needed, evidence refs, reviewer, and residual risk. |

### 21.4. When the Analyzer Misses the Bug

Possible causes: unmodeled framework, disabled rule, excluded file, dynamically generated code, or incomplete build. Never conclude code is safe from zero findings. Maintaining a test fixture containing vulnerable patterns in **scanner regression tests** detects accidentally disabled scanners/rules after updates.

## 22. Creating and Testing Custom Static Rules

Organizations can author rules for critical coding standards when generic tools miss internal frameworks. Yet a custom rule is an **analysis program requiring QA**, not a quick regex acting as policy.

### 22.1. Simple Example Using Semgrep-Like Syntax

```yaml
# Educational example; test against your actual scanner version.
rules:
  - id: java-avoid-system-exit-in-server-code
    languages:
      - java
    severity: WARNING
    message: "Review System.exit in server code: it may terminate the process."
    pattern: System.exit(...)
```

This rule illustrates checking an API call in source; **it does not prove every `System.exit` is a security vulnerability**. A CLI tool might exit intentionally upon completion. For backend services, restrict scope, set risk-aligned severity, add positive/negative fixtures, establish an exception process, and have reviewers who understand application lifecycles.

### 22.2. Rule Testing Matrix

| Test | Input | Expected |
| --- | --- | --- |
| Positive | Calling `System.exit(1)` in server path. | Flagged at appropriate location. |
| Negative | Code containing text `"System.exit(1)"` inside comment/string. | Does not create finding on simple literal if parser works. |
| Negative/context | CLI tool uses `System.exit` permitted by policy. | Scoped exception/ownership; do not disable whole rule. |
| Adversarial | Invocation via different import/static helper. | Understand pattern limits; expand logic if required. |
| Version migration | Scanner/rules update. | Diff and expected rule behavior verified. |
| Reporting | Source file renamed/line shifted. | Finding identity and triage preserved appropriately. |

### 22.3. False Negatives Matter More Than Just Cutting Noise

When targeting low false-positive rates, never tune by dropping whole sinks or disabling rules. Track **test fixture detection rate, review-confirmed misses, incident/pentest feedback, and tool coverage**. Unseen false negatives cannot be measured from reported finding counts alone.

## 23. CI Policy as Code: Versioning, Governance, and Rollback Rules

Quality gates can be expressed as standalone policies shared consistently across pipelines. A sound policy specifies **version, approved source, scope, rule groups, handling of unknowns, exceptions, and auditing**.

### 23.1. Illustrative Policy Record

```yaml
policy_id: "SEC-CI-SAST-01"
version: "2.1"
owner_role: "Application security"
approval_ref: "APP-SEC-CI-017"
scope:
  repositories: ["hr-api", "hr-export-worker"]
  target_branches: ["main", "release/*"]
  event_types: ["pull_request", "protected_push", "release"]
  environments: ["production-bound-builds"]
requirements:
  scan_execution: "complete"
  report_validation: "required"
  commit_match: "required"
  runner_trust: "isolated_for_untrusted_pr"
  protected_policy_source: "central-security-policy"
  ruleset_ref: "RULESET-JAVA-SECURITY-V4"
  scanner_ref: "APPROVED-SCANNER-RELEASE"
gate:
  new_confirmed_critical: "block"
  new_confirmed_high: "block_or_review_per_policy"
  new_other_findings: "track_with_owner"
  report_missing_or_invalid: "unknown_block"
  scanner_failed: "unknown_block"
  partial_coverage: "requires_review"
baseline:
  baseline_ref: "BASE-HR-SAST-2026-Q4"
  existing_findings: "tracked_with_sla"
exceptions:
  approval_required: true
  expiry_required: true
  reviewer_independent_of_pr_author: true
  evidence_ref_required: true
evidence:
  retention_policy_ref: "RET-SEC-CI-01"
  access_policy_ref: "IAM-SEC-CI-01"
review_triggers:
  - "New application entry point"
  - "Scanner/rules version update"
  - "Branch protection or token permission change"
  - "Security incident or unexpected scan bypass"
```

**Note:** the schema above illustrates policy design, **not an auto-executable config**. You need a policy evaluator taking validated report inputs, clear rules, and tests; never let a PR alter the policy fields of the gate evaluating that PR.

### 23.2. Policy Version Migration

When upgrading ruleset V3 to V4, reviewers should:

1. Run a comparison on a representative snapshot commit/corpus.
2. Inspect added/removed/modified rule semantics and newly supported frameworks.
3. Classify new findings into detector changes vs code changes.
4. Update baselines and exception mappings under audit, never auto-whitelisting.
5. Verify required gate behavior via negative tests.
6. Notify owners and apply transition periods per risk policy if needed.
7. Preserve source/version/timestamps to explain historical audit results.

Never roll back scanners/rules merely because alert counts jumped without checking whether it reflects **improved coverage** or false positives. If a tool update causes regressions, follow approved toolchain rollback procedures and document gaps.

## 24. Evidence Package for a CI Security Scan

To prove a change was checked, keep **sourced reports** plus metadata covering commit, runner, rule version, and decision. Retaining full console logs forever is unnecessary; classify data and retention per policy.

### 24.1. Evidence Mapping

**Security requirement → rule/coverage mapping → scanner configuration → CI run → source/artifact SHA → findings/validation → policy gate → triage/fix/waiver → retest → protected evidence → release decision.**

| Artifact | Claim supported | Limitations |
| --- | --- | --- |
| Inventory/risk-control mapping | Why these components/rules are scanned. | Does not prove the real pipeline ran. |
| Branch protection/CI config | Intended workflows/gates and effective settings snapshot. | Settings can drift after snapshot. |
| Scanner/rules provenance | Which tool and rules executed. | Does not prove tool finds all vulnerabilities. |
| Build/commit SHA | Which source/artifact version was scanned. | Unsure if prod runs exact artifact without deploy proof. |
| Completion/coverage record | Scan finished and covered specific modules. | Coverage may miss business logic or dynamic code. |
| Raw structured report | Findings produced by scanner, locations, metadata. | FPs/FNs exist; may hold sensitive snippets. |
| Normalized findings/triage | Reviewer verified and decided. | Does not replace runtime exploitability tests. |
| Quality gate decision | Merge/release blocked/allowed with rationale. | May lack enforcement if branch settings are wrong. |
| Effective merge/release record | Which changes actually merged/deployed. | Does not prove flaws vanished from runtime. |
| Retest/evidence closure | Fix verified on exact build. | Valid only for tested scope and point in time. |

### 24.2. Illustrative Evidence Manifest YAML

```yaml
manifest_id: "EVM-SAST-HR-007"
assessment_type: "ci_static_analysis"
service: "SECURITY_SECURITY_ASSURANCE"
chapter: "Static analysis"
topic: "CI Integration"
repository_ref: "repo-hr-payroll-api"
ci_event: "pull_request"
source_sha: "EXAMPLE_SOURCE_SHA"
merge_candidate_sha: "EXAMPLE_MERGE_SHA"
scan:
  scanner_ref: "APPROVED_SCANNER_DIGEST_OR_VERSION"
  ruleset_ref: "RULESET-JAVA-SECURITY-V4"
  build_tool_ref: "APPROVED_MAVEN_WRAPPER"
  environment_ref: "CI-RUNNER-ISOLATED-01"
  execution_status: "complete"
  report_valid: true
  scope:
    modules: ["payroll-api", "payroll-domain"]
    excluded_paths:
      - path: "generated-docs/"
        approval_ref: "APP-EXCLUDE-002"
  evidence_refs:
    - "protected-evidence-store:SAST-RUN-123"
    - "protected-evidence-store:SAST-REPORT-123"
baseline:
  reference: "BASE-HR-SAST-2026-Q4"
  review_status: "approved_for_new_code_comparison"
findings:
  - id: "F-SAST-001"
    rule_id: "EXAMPLE-UNSAFE-QUERY"
    location_ref: "src/main/java/example/ReportDao.java:41"
    classification: "needs_validation"
    business_risk_ref: "R-SAST-01"
    owner_role: "Payroll engineering lead"
gate:
  policy_ref: "SEC-CI-SAST-01-v2.1"
  decision: "blocked_pending_triage"
  decision_at: "2026-11-28T10:30:00+07:00"
  reviewer_role: "Application security"
  approval_ref: null
limitations:
  - "Dynamic authorization logic not fully modeled"
  - "Deployment/runtime exposure not assessed in this scan"
reassessment_triggers:
  - "Change to the scanned source commit"
  - "New scanner/rules release"
  - "Security finding remediation or accepted-risk expiry"
```

This is an **example record, not reflecting an actual CI run**. Uppercase SHAs/digests are placeholders; production runs must record real values and provenance. Likewise, `report_valid: true` must be generated by an evidenced validation check, never hand-filled to pass.

### 24.3. Protecting Evidence

SAST reports can contain unpatched flaw locations, code snippets, secrets, or API internals. Apply classification, access control, encryption where needed, retention, and audit exports. Evidence shared with auditors should **mask secrets** while preserving context needed for evaluation and recording provenance; never expose detailed reports of sensitive products publicly just for ticket convenience.

## 25. Mandatory Tests for the CI Integration Itself

Running a scanner in CI is insufficient; **CI controls themselves must be tested** to catch bypasses. Run destructive, malicious build, or fork-PR tests only in authorized test repositories/environments.

| Test ID | Verification scenario | Expected | Evidence |
| --- | --- | --- | --- |
| **CI-SAST-T01** | PR adds code with known SAST test pattern. | Scanner triggers exact rule and gate blocks per policy. | Test commit, report, failed required check. |
| **CI-SAST-T02** | PR fixes finding and adds security regression test. | Rescan on new commit; issue triaged/closed with evidence. | Before/after reports, tests, and reviewer. |
| **CI-SAST-T03** | PR touches no in-scope code. | Valid filter and auditable skip reason. | Path/change mapping, check status. |
| **CI-SAST-T04** | Scanner crashes/times out. | Unknown/fail, never reports 0 findings/pass. | Job status, retry/escalation records. |
| **CI-SAST-T05** | Missing/empty/malformed report. | Validation fails, gate does not pass. | Schema validation and policy result. |
| **CI-SAST-T06** | Scanner runs on wrong commit SHA. | Gate rejects result for release candidate. | Source SHA, merge SHA, artifact provenance. |
| **CI-SAST-T07** | PR alters config to disable critical rule. | Protected gate/config governance detects and blocks or demands review. | Diff, branch settings, decision. |
| **CI-SAST-T08** | PR adds `continue-on-error` or drops scanner step. | Cannot bypass required security check in protected scope. | Negative CI config test, merge policy. |
| **CI-SAST-T09** | Forked PR runs untrusted build script. | Zero production/deploy secrets or repo write access. | Runner identity/perms, controlled security test. |
| **CI-SAST-T10** | Untrusted PR tries tainting trusted cache. | Cache isolated; release job ignores untrusted outputs. | Cache keys/scopes, runner config. |
| **CI-SAST-T11** | Scanner/rules updated. | Comparison/fixture tests for detection regressions and new findings. | Tool version, rule diff, corpus results. |
| **CI-SAST-T12** | Existing finding shifts lines/files. | Identity/dedup and baseline preserved properly. | Fingerprint matching, triage history. |
| **CI-SAST-T13** | An exception expires. | Gate stops honoring suppression indefinitely; escalates. | Expiry, decision, run result. |
| **CI-SAST-T14** | Exception scoped to module A, issue appears in module B. | Gate treats as new finding unless separately approved. | Scope comparison, results. |
| **CI-SAST-T15** | New rule reports candidate false positive. | Needs validation, owner, and evidence; never auto-ignores whole rule. | Rule output, reviewer notes. |
| **CI-SAST-T16** | Public Java API service changes deps and generated code. | Scan coverage does not drop key modules/sources. | Build graph, scan include/exclude, report. |
| **CI-SAST-T17** | Scanner runs only on changed lines while source is in older file. | Full/deep scan or explicit coverage limitation documented. | Cross-file taint test, scope disclosure. |
| **CI-SAST-T18** | Scanner reports ERROR severity on non-security bug. | Policy mapping/risk triage separates rule class accurately. | Rule metadata, classification decision. |
| **CI-SAST-T19** | Developer tries posting fake green check. | Protected merge enforces check with right identity/source. | Effective branch rules, negative test. |
| **CI-SAST-T20** | Report contains secret-like/HTML/CSV markers. | Viewer/export neither leaks credentials nor executes content. | Safe marker scan and rendering/export tests. |
| **CI-SAST-T21** | Scheduled full scan finds legacy issue. | Finding gets owner/action, not just archived report. | Nightly report, issue tracking, SLA. |
| **CI-SAST-T22** | External scanner service/registry temporarily unavailable. | Retry/approved contingency, no silent pass. | Error/retry logs, gate decision. |
| **CI-SAST-T23** | Release built from merge commit differing from PR scan. | Release gate verifies exact artifact/source and runs needed scans. | Build SHA, report link, provenance. |
| **CI-SAST-T24** | PR contains BOLA logic with zero findings. | Coverage gap recognized; authorization tests/design review remain mandatory. | Negative tenant test, requirement mapping. |
| **CI-SAST-T25** | Security issue fixed yet rule deleted in same PR. | Gate/protected policy rejects silent disappearance lacking evidence. | Rule config diff, scanner comparison, security review. |
| **CI-SAST-T26** | CI execution succeeds yet findings violate policy. | Gate reports Fail separately, blocking merge/release. | Execution record, policy decision, required check. |
| **CI-SAST-T27** | New finding appears in urgent hotfix. | Triage and timebound exception per policy, never disable gate permanently. | Risk/approval/expiry record. |
| **CI-SAST-T28** | Audit inspects an older release. | Reconstructs source SHA, tool/rules, report, gate, exceptions, and deploy ref. | Evidence manifest, protected artifacts, audit. |

### 25.1. Negative Tests Are Core

Testing a gate only with “clean PRs passing” never proves it will **block when flaws occur**. Run test fixtures with intentional vulnerability patterns, wrong SHAs, missing reports, and permission boundaries in authorized environments. Never inject real secrets or exploit production systems to test policy.

### 25.2. Every Test Needs Provenance

Record test ID, scenario, expected/actual, test repo, commits, scanner/policy versions, runner identity, timestamps, executor, reviewer, artifact refs, and limitations. If a test yields Partial, never record Pass. When scan/tool versions change, re-run key tests.

### 25.3. Reconciling Scan Scope

Do not measure coverage merely by `jobs succeeded / jobs scheduled`. Reconcile **deployed artifacts/build graphs** against **scan inputs**, confirming critical modules/files/rules appear in the report. A job succeeding only on `docs/` proves nothing about application code.

## 26. Case Study: CI SAST for a Multi-Tenant HR SaaS

### 26.1. Architecture and Initial Problems

An HR SaaS platform includes:

- `payroll-api` in Java, database-backed, serving authenticated users across tenants.
- `export-worker` consuming queues and generating CSVs in object storage.
- Web frontend, identity provider, and service-to-service integrations.
- CI running unit tests and building JARs; a SAST scanner run optionally by devs locally.
- Release pipeline building container images, deploying canary, and shifting traffic.
- Existing findings include SQL query construction, sensitive logging, an unsafe deserialization candidate, and a manually discovered cross-tenant authorization bug.

The primary risk was **new code slipping past reviews without consistent scanning/triage**, while teams ran different rule versions. Several times tool reports were empty due to network errors yet the dashboard marked “No findings.”

### 26.2. Observed Gaps

| Finding ID | Observation | Risk/impact | Control design |
| --- | --- | --- | --- |
| **F-CI-01** | Scanner job run manually, not required for PRs. | Critical changes merge unscanned. | Required CI check + protected branch enforcement. |
| **F-CI-02** | Tool downloads unpinned `latest` version. | Shifting results, supply-chain compromise risk. | Approved versions/digests and update reviews. |
| **F-CI-03** | Workflow uses `scanner || true`. | Scanner crashes treated as pass. | Execution status validation and fail-safe gate. |
| **F-CI-04** | Fork PRs build on self-hosted runners holding registry credentials. | Untrusted code can steal tokens or push to registry. | Isolated runners/read-only PRs, separate release credentials. |
| **F-CI-05** | Only scans `api/src`, skipping `worker` and generated sources. | Coverage misses data/export paths. | Build graph and scan scope inventory. |
| **F-CI-06** | New-code baseline is a wildcard ignore list. | Legacy issues and regressions hidden. | Scoped finding baseline, exceptions with owners/expiries. |
| **F-CI-07** | SARIF upload displays alerts without a required policy check. | Security findings never block merge. | Policy evaluator + required check + negative tests. |
| **F-CI-08** | Gate trusts severity labels from PR-controlled script reports. | Attackers can mark findings Low. | Trusted policy/rule sources and report provenance. |
| **F-CI-09** | Unit tests cover only same-tenant happy paths. | BOLA undetected despite SAST pass. | Security requirements + negative multi-tenant tests. |
| **F-CI-10** | Scanner upgrade shifts fingerprints, creating 200 “new alerts.” | Triage overwhelmed, real new flaws obscured. | Versioned migration, comparison scans, identity reviews. |

These are **hypothetical findings** for learning control design; actual severities/priorities depend on assets, exploitability, business impact, and evidence.

### 26.3. Phased Implementation

**Phase A — Inventory/baseline:** security maps service→repo→artifact→CI event. Scans all modules, classifies legacy findings, files tickets for high-impact issues. Stores scanner/rule versions and baseline with review expiries.

**Phase B — PR gate:** runs SAST on isolated runners with read-only tokens; parses/validates results, checks new findings against protected policy; enforces required check on merge candidates. Developers see annotations guarded against leaks.

**Phase C — Full/release scan:** scans protected branches and release artifacts. On incomplete PR scans or source/build mismatches, release gate holds at Unknown. Never lets “green” SARIF uploads substitute for enforcement logic.

**Phase D — Remediation:** query injection fixed via prepared statements, code reviews, and regression tests; BOLA addressed by scanner-independent authorization tests; baseline debt gets owners/SLAs.

**Phase E — Assurance:** executes negative tests CI-SAST-T01, T04, T07, T09, T19, T23, T24 and audits a real release. Monitors scan drift, bypass attempts, false positives, and exception expiries.

### 26.4. Concrete PR Scenario

A developer opens a PR adding an export lookup endpoint. The scanner flags SQL construction with user-controlled `sort`; the report includes rule ID, source/sink path, and commit SHA. However, the reviewer sees `sort` is mapped from an enum allowlist before building SQL. To conclude **false positive**:

1. Inspect enum/mapping ensuring no raw-input fallback exists.
2. Test out-of-list inputs and metacharacters in a test environment.
3. Inspect all endpoints calling similar helpers.
4. Record a finding-specific suppression with evidence, reviewer, and expiry if appropriate.
5. Keep the scanner/rule enabled; never edit reports to “erase” alerts.

Another PR adds an endpoint returning an employee by ID. SAST stays silent due to missing authorization rule modeling. The reviewer spots BOLA risk, keeping the negative integration test **tenant A cannot read tenant B's record** as a release requirement. This clearly illustrates that **SAST gate pass ≠ full authorization assurance pass**.

### 26.5. Sample Decision Record

| Condition | Permissible conclusion |
| --- | --- |
| Complete scanner, right SHA, full scope, no new disallowed findings. | SAST new-code gate Passes within scope. |
| SAST passes yet BOLA negative test fails. | Release/security gate Fails, even with zero SAST findings. |
| Scanner timeout, missing SARIF file. | Scan result Unknown/Fail; never record No vulnerabilities. |
| Verified false positive with properly scoped exception. | Gate may Pass per policy with saved decision/evidence. |
| Report generated on fork PR exposing sensitive token. | Security incident/control gap requiring independent review, not just code triage. |

### 26.6. Illustrative Assurance Conclusion

> In the inspected build, the static analyzer completed across all inventoried modules, and the quality gate blocked a test finding on the exact commit. Untrusted-source PRs lack deployment privileges per reviewed config. However, SAST results do not prove cross-tenant authorization conditions, so negative integration tests remain mandatory. Baseline legacy findings retain owners and deadlines. Finding closure and release approval must rest on code, policy, branch protection, and runtime artifact evidence within verified scope.

## 27. Findings Management: Who Does What When CI Gates Fail?

A merge-blocking pipeline does not fix bugs by itself. Workflows must give alerts **owners, triage, remediation, reviewers, and decisions** without forcing engineers to hunt through a shared dashboard.

### 27.1. From Finding to Action

| Stage | Illustrative owner | Output |
| --- | --- | --- |
| Scanner generated | CI/DevSecOps | Rule, location, commit, execution metadata, report. |
| Technical triage | AppSec/repository maintainer | Confirmed/FP/Needs validation, impact, and confidence. |
| Business context | Asset/data owner | Data sensitivity, criticality, exposure, and risk. |
| Assignment | Engineering lead | Fix/mitigation task, expected tests, due date per policy. |
| Remediation | Developer | Code/architecture change and unit/integration/security tests. |
| Verification | QA/AppSec reviewer | Rescan, source/sink check, runtime path tests if needed. |
| Decision | Authorized risk/security owner | Gate/exception/acceptance/residual risk record. |
| Closure/monitor | Vulnerability program owner | Evidence retention, recurrence triggers, overdue reviews. |

### 27.2. Scan Quality Failures Are Also Findings

An analyzer failing due to missing licenses, timeouts, or a broken JDK is a **coverage/control failure**, not a developer code flaw. File an incident/ticket for the CI platform with an owner and deadline. If outages persist and block business-critical releases, use an authorized contingency rather than switching policy to allow-all.

### 27.3. Ownership of Custom Rules

If a rule mandates `AuthorizationService.requireTenant` yet a new API has a legitimate exception, AppSec and framework owners should jointly review rule assumptions, false negatives, and compatibility. Nobody should unilaterally disable rules in protected policy simply because fixes are hard.

## 28. RACI: Assigning Operational Responsibility for CI SAST

**R = Responsible (executes), A = Accountable (final accountability), C = Consulted, I = Informed.** This illustrative matrix assigns one A per activity; organizations must adjust to actual authorities.

| Activity | Product/Asset owner (PO) | AppSec/GRC (SEC) | Developer (DEV) | CI/Platform (OPS) | QA/Assessor (QA) | Risk owner (RISK) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Define business data/criticality | **A/R** | C | C | I | C | C |
| Select threat scenarios/rules/coverage | C | **A/R** | R | C | C | C |
| Design CI runner/trust permissions | I | R | C | **A/R** | C | C |
| Manage analyzer versions/provenance | I | R | C | **A/R** | R | I |
| Author security policy/gate semantics | C | **A/R** | C | R | R | C |
| Integrate pipeline into repository | I | C | **R** | **A/R** | C | I |
| Triage technical/false-positive findings | C | **A** | **R** | C | R | C |
| Turn findings into remediation | C | R | **A/R** | C | C | I |
| Test rules, gate bypasses, and retest | I | C | R | R | **A/R** | C |
| Assess impact/residual risk | R | R | C | C | C | **A** |
| Approve exceptions/risk acceptances | C | R | C | C | C | **A** |
| Integrity of evidence and reports | I | **A** | C | R | R | C |
| Periodic program assessment | C | **A/R** | R | R | R | C |

### 28.1. Code Authors Must Not Self-Approve All Exceptions

For significant findings, PR authors can provide evidence and fixes, yet should not hold sole authority to add suppressions, alter gates, accept risk, and merge without policy-mandated reviewers. Separating **policy authority** from **code authorship** prevents deadline-driven bypasses.

### 28.2. CI Platform Owners Are Not Automatically Risk Owners

Platform teams can modify runners, tokens, or check settings; that does not empower them to accept payroll vulnerability risk or personal-data obligations. During scanner outages, platform teams fix technical failures while security/asset/risk owners decide contingencies and trade-offs.

## 29. Metrics and KRIs: Measuring Effectiveness Over Alert Counts

| Metric | Definition/unit with denominator | Accurate interpretation |
| --- | --- | --- |
| **Repository/artifact coverage** | Critical repos/artifacts scanned on exact commit / total in inventory. | Enabling a tool on a repo does not guarantee release artifacts were scanned. |
| **PR gate coverage** | Protected merges with valid SAST pass/authorized exception / total policy merges. | Inspect effective branch rules, not just workflow logs. |
| **Scan completion reliability** | Complete valid scans / scheduled scans, by failure reason. | Scanner timeouts are gaps, not zero findings. |
| **Median/p95 scan latency** | Time from event to policy decision by trigger type. | Long tails stall PRs and incentivize bypasses. |
| **False-positive confirmation rate** | Confirmed FPs / actually reviewed findings, by rule and context. | Not all alerts have been triaged. |
| **Known-fixture detection coverage** | True-positive fixtures matched / total fixture assertions. | Cannot replace measuring real false negatives. |
| **New finding rate** | Confirmed new findings per unit of code/PRs in scope. | Noise/tool updates affect totals. |
| **Existing debt aging** | Open findings by severity/context, age, and owner. | Never “erased” by baselining. |
| **Time to triage** | From scanner alert to confirmed/FP/needs-validation verdict. | Differs from time to fix and time at risk. |
| **Time to remediate & retest** | From confirmed to verified fix on exact artifact. | PR merged is not closure. |
| **Gate bypass/exception rate** | Authorized waivers, expired waivers, and unauthorized bypass attempts. | Target is not necessarily zero exceptions. |
| **Policy drift** | Branch checks, token perms, rulesets/configs diverging from protected baseline. | Valid repo YAML is insufficient if UI settings drift. |
| **Report/evidence provenance** | Releases with complete manifests/source versions / total scoped releases. | Self-filled manifests do not replace raw evidence. |
| **Risk coverage gaps** | High-risk flows lacking tool models/security tests or owners. | Zero alerts ≠ zero risk. |
| **Tool/rule freshness** | Scans using approved supported versions / total scans, with expiries. | Updates need regression testing, not just “newest.” |
| **Leakage controls** | Logs/reports/exports passing data minimization tests / total tested paths. | Sensitive snippets may live in third-party tools. |
| **Release change traceability** | Deployments linked to required CI evidence, artifact digest, and approval. | Scanning a SHA means nothing if another artifact deploys. |

### 29.1. A Good Dashboard Must Display Unknowns

If Critical alerts drop from 15 to 2 this week while scanners failed on 40% of modules, do not report improvement. Surface scan failures, missing modules, disabled rules, reclassified findings, ignored suppressions, and legacy debt. **Unknown is not Pass.**

### 29.2. “Zero New High” Can Be Positive Yet Bounded

It means only within the executed **scope/rules/versions**, no new High findings were identified by tool and policy. BOLA, logic flaws, IaC runtime drift, vulnerable dependencies, or unsupported languages/modules may still exist and require separate controls.

### 29.3. Continuous Feedback Loop

When pentests or incidents reveal code bugs missed by SAST, log them in the **rule/model improvement backlog**: assess whether static detection is feasible or other tests are needed, build fixtures, update rules/coverage, and test gates. This creates a learning assurance loop rather than mere alert counting.

## 30. Anti-Patterns When Integrating Static Analysis into CI

| Mistake | Why dangerous? | Remedy |
| --- | --- | --- |
| “Added a scan step” equals security complete. | Leaves branch protection, coverage, and findings/gates unknown. | Verify end-to-end PR→scan→policy→merge. |
| Running scanner locally without a CI check. | Easily skipped; inconsistent tools/rules. | Mandatory CI events and approved scanner versions. |
| CI runs scanner yet always exits 0. | Cannot distinguish execution failures from findings. | Separate analysis/execution/policy states; fail-safe validation. |
| `scanner || true` in a required job. | Scan errors turn into fake green passes. | Remove swallow or deliberately track non-blocking reports. |
| Uploading SARIF without a quality gate. | Alerts may never stop merges. | Separate policy evaluator + required check. |
| Using uncontrolled `latest` for analyzers/actions. | Drifting results, supply-chain risk. | Pinned supported versions/digests and upgrade processes. |
| Running untrusted PRs with deployment secrets. | Build scripts can steal tokens or tamper with artifacts. | Isolated runners, least privilege, split trusted jobs. |
| Letting PRs modify policy gates and suppressions. | Attackers/authors can grant themselves Passes. | Protected policy sources, code owners, effective settings reviews. |
| Using `pull_request_target` to run untrusted fork code. | PR code can execute in privileged context. | Separate trust boundaries; never checkout/run untrusted head in privileged jobs. |
| Writable shared cache between untrusted/trusted jobs. | Cache poisoning or dependency substitution. | Cache scoping, provenance, trusted rebuilds. |
| Scanning only changed lines and claiming full coverage. | Misses cross-module taint/data flows. | Full/release scans and coverage disclosure. |
| Scanning source SHA while deploying another artifact. | Scan does not match production build. | Attested SHA/artifact digests, release gates. |
| Missing parser/SARIF yet reporting “0 findings.” | Missing data interpreted as safe. | Missing/invalid report = Unknown/Fail. |
| Treating every rule ERROR as Critical. | Analyzer levels do not equal CVSS severity. | Contextual triage and approved taxonomy mapping. |
| Blocking all legacy alerts with no baseline. | Development halts, high bypass pressure. | Risk-based baseline + debt owners/SLAs. |
| Wildcard baseline ignoring all old code forever. | Real findings stay hidden indefinitely. | Scoped exceptions, expirations, and risk registers. |
| Accepting false positives on gut feeling. | Risk missing real vulnerabilities. | Source→sink evidence, framework context, reviewers. |
| “Finding disappeared” means fixed. | Tools/rules/scopes may have changed or scans failed. | Confirm exact commit, enabled rules, behavioral/security tests. |
| Watching only falling alert counts. | Scanners may have stopped or excluded modules. | Scan health, coverage, drift, Unknown dashboards. |
| Forgetting generated code, workers, or deploy scripts. | Production paths go uncovered. | Build-artifact inventory, source graph, and scope reviews. |
| Exposing raw source/snippets/secrets in public reports. | Leaks architecture, keys, or unpatched flaws. | Access controls, minimization, secure evidence. |
| Never testing required checks with deliberate-finding PRs. | Unknown whether gates truly block. | Negative security CI tests with fixtures. |
| Calling “SAST pass” and skipping authorization tests. | Business logic/BOLA sit outside analyzer reach. | Security requirements, negative integration tests, design reviews. |
| Using waivers to cover indefinite scanner outages. | Coverage decays with no escalation. | Timebound contingencies + actions restoring analyzers. |
| Editing tools/rules without retesting policies. | Updates can alter semantics/false negatives. | Ruleset regression fixtures, comparison scans. |
| Treating CI check success as risk acceptance. | Runners hold no risk authority. | Explicit owners/approvals/expiries and residual risk. |

### 30.1. Three Most Easily Hidden CI Failures

**Failure 1 — Scan job runs yet branch does not require it:** CI shows passing status, yet the repository permits merges if the job is canceled/skipped. Inspect **effective branch protection**, not just YAML.

**Failure 2 — Clean report because scope dropped:** editing exclusions drops the payroll module from scanning. Zero new findings appear while coverage shrinks; reconcile scanner inputs against **critical build artifacts**.

**Failure 3 — Tool errors yet result parser counts zero:** a script grepping stdout returns 0 while stderr prints errors. Validate exit codes, execution status, and **validated reports** before counting vulnerabilities.

## 31. Practical Exercise: Designing CI SAST for a Java Payment Platform

**Context:** a multi-tenant payment platform comprises a payment API, beneficiary service, transaction-processing worker, frontend, IaC, database, KMS, and CI/CD building container images. Teams use Maven for some modules and Gradle for others; releases flow through protected branches. The product includes external integrations and high-privilege services.

Current state observed by assessors:

- Static analyzer runs only on `main` on weekends; PRs are not blocked.
- One job uses `continue-on-error` and reports Pass when the tool times out.
- A PR workflow runs on self-hosted runners holding staging deploy tokens with broader cloud access than needed.
- Developers run differing ruleset versions; custom rules lack regression fixtures.
- SARIF reports are uploaded with no required check tied to a gate.
- The baseline is a path-ignore list lacking owners/expiries.
- Module `payment-worker` is skipped by the scanner due to missing build graph dependencies.
- A PR introduces cross-tenant object authorization flaws with zero SAST warnings.
- A scanner update flips many fingerprints into “new alerts.”
- An urgent patch needs merging during a scanner vendor outage with no approved contingency.

### 31.1. Implementation Tasks

1. **Asset inventory:** define repos, service ownership, languages, build tools, deployed artifacts, and business criticality.
2. **CI threat model:** list at least eight threat scenarios: untrusted forks, secret theft, cache poisoning, fake checks, bypassing required policies, tool compromise, report injection, missing modules.
3. **Scan coverage:** design appropriate SAST/source/bytecode/secret/IaC/SCA layers, specifying what falls outside SAST and needs other tests.
4. **Trigger matrix:** PR, protected push, release, scheduled, and emergency hotfix; state scan depth, performance budgets, and gates.
5. **Runner trust:** separate isolated PR jobs, protected report jobs, and release jobs; assign token permissions and artifact trust boundaries.
6. **Tool governance:** select version/rule-policy sources, update cadence, provenance, caching, and dependency source policies.
7. **Workflow draft:** write a conceptual GitHub Actions or GitLab CI pipeline with build, analyzer, validated report, gate, and evidence upload; explain exit codes.
8. **Rule fixtures:** build one intentionally unsafe Java SQL query test case and one safe prepared-statement negative control; note limits.
9. **Gate policy:** distinguish new/existing, severity/risk, confirmed vs unknown, scanner failures, and permitted exceptions.
10. **Baseline:** build a finding register for legacy issues with owners/SLAs rather than ignoring all.
11. **Supplemental security tests:** design negative tenant authorization tests that SAST will not necessarily discover itself.
12. **Negative CI testing:** pick at least 18 cases from CI-SAST-T01 through CI-SAST-T28, including fake checks, wrong SHAs, missing reports, privileged PRs, and exception expiries.
13. **Evidence manifest:** record commit/build artifacts, scanner/rule/config versions, runners, scope, reports, policy decisions, reviewers, and limitations.
14. **RACI:** assign AppSec, CI Platform, engineering, QA, business owners, and risk acceptance authorities.
15. **Contingency:** if the analyzer suffers an outage during an urgent patch, define an authorized timeboxed path without silent passes.
16. **Metrics:** report coverage, scanner health, time-to-triage, bypasses, legacy debt, false positives, and missing risk controls.
17. **Reassessment:** specify triggers for scanner updates, new languages, new release branches, or incidents missed by SAST.

### 31.2. Submission Package

Minimum deliverables: CI/data-flow diagram, runner trust model, tool/rules inventory, trigger matrix, workflow sample, policy YAML, baseline register, test matrix, evidence manifest, findings/action register, RACI, and a one-page assurance conclusion.

**Passing criteria:** another reviewer can trace **source change → exact commit/build → scan execution/coverage → findings validation → policy decision → required merge gate → remediation/retest/exception → protected evidence → authorized release** and articulate vulnerabilities beyond SAST detection. Production tokens or live-environment exploits are neither required nor permitted.

## 32. Self-Check Questions

**1. How does integrating SAST into CI differ from running scanners locally?**  
CI provides a consistent checkpoint for changes/releases with governed rule/policy versions, required checks, and evidence; local runs give early feedback yet cannot prove all changes were scanned.

**2. Does a green CI check prove software is secure?**  
No. You must verify the right artifact/scope and rules ran, the tool didn't fail, policies enforced, and other controls like authorization tests passed.

**3. How do SAST and SCA differ?**  
SAST analyzes code/bytecode patterns; SCA primarily maps dependencies/versions to known vulnerabilities and supply-chain metadata.

**4. Why run both PR and protected-branch scans?**  
PRs give fast feedback; merges can alter code/dependencies/artifacts. Protected-branch/full scans provide broader coverage and evidence on the integrated commit.

**5. Why does scanning diffs not prove full coverage?**  
Data-flow paths can traverse unchanged files; tools need build/analysis context beyond changed lines.

**6. Are scanner execution pass and policy gate pass identical?**  
No. A scanner can run successfully yet report findings violating the gate; or fail without producing a report, requiring Unknown/Fail.

**7. Can `scanner || true` be used in a required CI check?**  
No, unless explicitly designed as non-blocking with transparent status/evidence/gates. Otherwise, scanner failures are swallowed into passes.

**8. Does SARIF upload automatically block merges?**  
Not by default. Platform-specific required policy gates and effective branch protection are needed.

**9. How can fork PRs endanger CI runners?**  
Build scripts/plugins can execute commands and access filesystems/networks; never grant production secrets or deploy rights.

**10. Why pin scanner and CI action versions?**  
To control provenance, reproducibility, and supply-chain risk; maintain update workflows rather than staying on old versions forever.

**11. What is a baseline for?**  
Separating pre-existing debt from new findings to enable new-code gates without erasing accountability for legacy fixes.

**12. Can a rule be suppressed repo-wide upon hitting a false positive?**  
No. Suppressions should be scoped to rule/finding, with reason, evidence, reviewer, expiry, and triggers.

**13. Does a finding disappearing from a report mean it was fixed?**  
No. Exclusions, scanner version/rule shifts, fingerprint drift, wrong commits, or incomplete scans can cause disappearance.

**14. Can we conclude no BOLA exists because SAST reported nothing?**  
No. Ownership/authorization logic typically requires threat models and negative integration tests.

**15. Why verify report validity beyond the scanner exit code?**  
A step can exit 0 yet emit malformed schemas, drop modules, match the wrong commit, or be empty from downstream errors.

**16. Why is effective branch protection part of evidence?**  
Because workflow YAML existing in the repo does not prove required checks are enforced prior to merge.

**17. What should happen during a scanner vendor outage?**  
Record Unknown, retry/triage, and use approved timebound contingencies when needed; never default to passing and skipping.

**18. How can scanner/rule updates impact baselines?**  
Detection improvements can surface new findings on old code, or alter fingerprints/parsers; run comparison scans, migrations, and reviews.

**19. Should developers self-approve waivers for findings they introduced?**  
For risks requiring review, no; follow separation of duties and organizational risk authority.

**20. What if a PR passed scanning yet the deployment builds a different SHA?**  
That scan result does not suffice for the deployment; release gates must bind exact source/artifacts or run equivalent checks.

**21. Why do CI reports require information protection?**  
They can contain internal code, unpatched findings, snippets, or secrets; enforce access controls, sanitization, and retention.

**22. Which metrics guard against “zero alerts = secure”?**  
Scan health, artifact coverage, ruleset states, fixture detection rates, missing reports, unknowns, and gaps from pentests/incidents.

**23. When can a SAST finding be closed?**  
When the fix is deployed/verified in scope, rules remain active, rescans pass on the exact build, and regression tests satisfy criteria.

**24. How does CI SAST contribute to SECURITY_SECURITY_ASSURANCE?**  
It provides continuous controls and traceable evidence across source changes, findings, merge/release decisions, and remediation, paired with complementary controls.

## 33. Summary

**Integrating Static Analysis into CI means building a verifiable detection and decision mechanism, not merely adding a scanner command.** A sound design tracks **exact source/artifacts, tool/rule versions, run scope, PR trust levels, execution status, report validity, new/existing findings, policy gates, and merge/release authorities**. It must withstand operational failures like scanner timeouts, missing reports, untrusted workflows, spoofed statuses, and baseline abuse.

In **SECURITY_SECURITY_ASSURANCE**, the assurance chain flows from **risks and security requirements → source/artifact inventory → SAST rule coverage → CI runner & pipeline security → validated analysis results → protected quality gates → findings triage/remediation → security regressions/retests → evidence and residual risk → release decisions → continuous monitoring/reassessment**.

The honest conclusion is never “CI is green so the system has no vulnerabilities,” but rather: **which artifacts were scanned, by what method, how results were governed by policy, what limitations/unknowns remain, and what evidence proves the security decision is reproducible**. That is the true value of CI integration in continuous static analysis and security assurance.
