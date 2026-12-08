# Ensuring Gates Never Replace Full Review Responsibility

A pull request has passed the build, unit tests, coverage checks, and static analysis. The dashboard shows **Quality Gate: PASS**. Still, reviewers must ask: does the change actually fulfill requirements, could it expose another tenant's data, what happens to order state if the payment service times out, and can operators recover the system?

A **quality gate** enforces verifiable conditions consistently before merging or releasing. Yet tools only evaluate **configured rules and inputs**. They do not fully grasp business intent, architectural context, design trade-offs, or user impact. Therefore, **PASS is necessary evidence in the process, never a replacement for human review responsibility**.

In the **Quality Gates** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, this lesson explains how to keep source code **reliable, understandable, and changeable**. A strong process pairs automated checks with accountable code review: machines run repeatable, quantifiable checks; reviewers assess semantics, context, and risks tools cannot fully conclude.

> Quality gates answer "do the defined conditions pass?". Review must also answer "is this change right, fitting, and safe in this specific system?".

## 1. What Is a Quality Gate?

A **quality gate** is a set of conditions used to decide whether a change, branch, or artifact qualifies to move forward in the process. Gates typically run in CI/CD and aggregate outcomes from multiple checks.

For example, a gate might require:

- Project compiles successfully.
- Mandatory unit tests do not fail.
- Zero new critical errors from static analysis.
- Zero dependency vulnerabilities exceeding policy thresholds.
- New code meets agreed coverage levels.
- Artifacts are produced cleanly and trace back to commits.
- Required security and configuration checks completed.

When a condition fails, pipelines can block merges, block release creation, or require authorized exception handling. A gate is a **technical policy-enforcement mechanism**, not a comprehensive valuation of the change.

### 1.1. Distinguishing Related Concepts

| Concept | Role | Example |
| --- | --- | --- |
| **CI check** | A single verification step | Running build/test commands |
| **Quality gate** | Set of conditions deciding whether to advance | Green build, tests passing, zero new blockers |
| **Dashboard** | Displays status and trends | Warning counts by module |
| **Code review** | Human evaluation of correctness, design, context, and risks | Reviewer catches missing authorization check |
| **Approval rule** | Defines who must review or approve | Requires one module maintainer |
| **Release approval** | Release decision based on operational context | On-call operator confirms rollout readiness |

A green dashboard does not automatically prove a branch is properly protected. A passing CI check might not yet be enforced as mandatory by the quality gate. Distinguish **ran**, **reported**, and **actually blocks progression**.

### 1.2. Gates Check Conditions, Not Holistic Quality

Suppose a project sets an 80% coverage threshold. A PR hitting 82% passes the gate. Yet if tests merely invoke methods and call **assertNotNull**, high coverage still misses bugs at business thresholds. Conversely, a complex numerical algorithm module might have excellent tests with coverage below an ill-fitting blanket threshold.

Metrics are **proxies for one attribute**, not complete code quality. Reviewers must understand what the gate measures and the limits of that measurement.

## 2. What Do Machines Check Well vs. What Humans Must Inspect?

A helpful division of responsibility:

| Well-Suited for Automation | Requiring Human Review |
| --- | --- |
| Compilation, dependency resolution, rule-based formatting | Does the change solve the right problem within the right scope? |
| Running defined tests | Do test oracles reflect real requirements? |
| Static analysis and selected data flows | Does the warning apply in context? Are there unmodeled paths? |
| Coverage, mutation scores if available | Do tests verify critical outcomes or merely step through lines? |
| Policy-based dependency and config scans | Is the component actually deployed, how is it reachable, how is risk mitigated? |
| License, secret, and artifact metadata checks | Does library or data usage align with product and organizational policy? |
| Rule-based schema and migration script checks | Are rollout order, legacy data, and rollback/fix-forward safe? |
| Structural API format and schema checks | Did API semantics, compatibility, or caller experience shift? |

Machines excel at repeatability: identical rules run on every PR regardless of whether reviewers remember each detail. Humans excel at connecting requirements, architecture, data, users, and consequences that cannot be fully codified as rules.

**Never burden reviewers with manually checking formatting rules or re-running routine commands** when pipelines can automate them reliably. Equally, never let a coverage score tell reviewers a design is good.

## 3. Typical Layers in a Quality Gate

Not every project needs every condition below. Choose based on product type, risk level, tooling capability, and maintenance cost.

### 3.1. Builds and Basic Validity Checks

Builds verify code compiles, dependencies resolve, and configured packaging completes.

For a Gradle Java project, an illustrative step:

~~~bash
./gradlew clean check
~~~

This runs tasks defined in the build and wired to `check`; it does not guarantee all modules, source sets, or profiles are covered if project config omits them.

Reviewers still check:

- Which modules built and which were skipped?
- Were the right JDK, compiler flags, and dependency versions used?
- Which tests skipped due to profiles or environment flags?
- Does the artifact hold the right classes, resources, and release metadata?
- Were any build steps cached or skipped, making results stale relative to new source?

### 3.2. Unit, Integration, and Contract Tests

Automated tests can gate merges, provided test types match risks:

- **Unit tests:** test small rules, typically fast and isolated.
- **Integration tests:** test interactions across modules, DBs, queues, or external services in controlled environments.
- **Contract tests:** verify protocols relied upon by both providers and consumers.
- **End-to-end tests:** verify journeys across many components, usually slower and more environment-sensitive.

Never treat test count as the sole measure. A suite full of cases copying the same wrong oracle fails to protect contracts.

### 3.3. Static Analysis and Code Conventions

Checkstyle, PMD, SpotBugs, or similar tools catch distinct issue groups. Gates can constrain:

- Compiler errors or warnings deemed critical.
- Violations of mandatory source rules.
- Certain null patterns, resource leaks, or unsafe API usage.
- New warnings in changed code.

Results depend on **tool version, rulesets, classpath, source sets, config, and scan scope**. If the gate did not scan the modified module, PASS yields zero evidence for that module.

### 3.4. Coverage and Test Quality

Coverage measures lines, branches, or other units per tool. It helps spot unexecuted code during tests without directly telling whether assertions are right.

Example:

~~~java
@Test
void quoteReturnsSomething() {
    var quote = QuoteCalculator.quote(validLines(), false);
    assertNotNull(quote);
}
~~~

This test executes many lines yet verifies neither subtotal, shipping fee, payable total, nor thresholds. A test with a sharper oracle:

~~~java
@Test
void regularCustomerGetsFreeShippingAtThreshold() {
    var lines = List.of(new QuoteCalculator.Line(500_000L, 1));

    var quote = QuoteCalculator.quote(lines, false);

    assertEquals(0L, quote.shippingFeeVnd());
    assertEquals(500_000L, quote.payableVnd());
}
~~~

Coverage is an **execution signal**, whereas test assertions and oracle quality reveal which outcomes were truly verified.

### 3.5. Security, Dependencies, and Configuration

Gates can block:

- Secrets detected in source or artifacts.
- Dependencies with known vulnerabilities exceeding policy.
- Deployment configs violating security rules.
- Artifacts failing provenance or signature policies.
- Static security analysis alerts at selected risk levels.

Yet tools cannot conclude full exploitability or business impact alone. Reviewers still ask whether the component is packaged and deployed, whether data reaches the risky point, how permissions work, and what mitigations apply.

### 3.6. Artifact Checks and Traceability

A green build producing an artifact untraceable to a source commit, lacking an SBOM, or using dependencies differing from scanned ones weakens release reliability.

Conditions may include:

- Artifacts tagged clearly with commit/version.
- Dependencies locked or resolved per chosen policy.
- SBOM or component manifests generated if process requires.
- Scanned artifact equals the exact artifact released.
- Check results trace back to the matching build and config.

This checks **build-chain integrity and traceability**. It does not replace reviewing business changes.

## 4. Things Quality Gates Cannot Conclude on Their Own

### 4.1. Business Requirements Without an Oracle

A static analyzer sees valid comparisons, right types, and zero warnings. It cannot know whether store policy is **free starting at 500,000 VND** or **free strictly above 500,000 VND**, unless that rule is encoded into concrete checks.

Reviewers must verify against:

- Acceptance criteria and decision tables.
- Boundary values and rejected cases.
- Units, rounding, timezones, or precedence rules.
- Distinction between behavior-preserving refactors and business changes.

### 4.2. Full Architectural Context

A function can pass every unit test yet sit in the wrong place in a workflow. For instance, a service saves an order before verifying authorization; the save function satisfies its local contract while orchestration violates the system contract.

Reviewers inspect **boundaries and call flows**:

- Who invokes the method and who owns the transaction?
- Is data validated and authorized before use?
- Do side effects happen before mandatory preconditions are checked?
- Does the change break other modules, scheduled jobs, or external clients?
- Are new cyclic dependencies, coupling, or misplaced responsibilities introduced?

### 4.3. Holistic Design Quality

A gate counts warnings, tool complexity, or coverage. Yet it struggles to judge:

- Do domain names and abstractions reflect business concepts?
- Is one class accumulating too many responsibilities?
- Is the API intuitive and hard to misuse?
- Are we prematurely abstracting or merging two independent policies?
- Does the design support upcoming changes without adding coupling?

Metrics can highlight **places worth inspecting**, while design decisions require humans who understand the system and product goals.

### 4.4. All Runtime Scenarios

CI runs on controlled data and environments. It does not automatically cover:

- Concurrent schedules or rare race conditions.
- Network partitions, dropped mid-step connections, and ambiguous timeouts.
- Real production configs or externally injected secrets.
- Real-scale traffic, data volumes, and dependency behavior.
- Historical data, legacy clients, and external systems.
- Operational impact during rollouts, rollbacks, or incident recovery.

Gates can run concurrency, load, or integration tests to reduce risk, yet every test retains **scope and limits**. Reviewers must read results proportionally, never mistaking green tests for absolute guarantees.

## 5. How Should Quality Gates and Code Review Collaborate?

An effective flow lets both mechanisms reinforce each other:

~~~text
Author opens Pull Request
          |
          v
 CI runs build / test / analysis
          |
          v
 Quality gate evaluates policy
          |
          +---- Fails ------> Fix bug or request exception
          |
          v
 Reviewer inspects change and context
          |
          +---- Issues found -> Discuss / fix / verify
          |
          v
 Technical criteria + approvals met
          |
          v
       Merge / release
~~~

This is a conceptual model. In practice, CI runs multiple times as the author updates the PR, reviewers may inspect diffs before CI finishes, and some release checks run post-merge. What matters is **never waiving mandatory conditions just because someone reviewed**, and never auto-merging solely because the gate is green when process requires approval.

### 5.1. Author Responsibilities

Authors must:

- Write descriptions stating the problem, before/after behavior, and scope.
- Add tests with oracles for new or changed logic.
- Read gate outcomes and fix warnings they introduced.
- Justify suppressions or exceptions with evidence.
- Highlight migration, compatibility, rollout, and rollback risks where relevant.
- Respond to review comments with evidence or technical reasoning.

Never treat "CI will catch mistakes" as an excuse to skip reviewing your own diff and tests.

### 5.2. Reviewer Responsibilities

Reviewers must:

- Check whether changes meet requirements and preserve contracts.
- Read tests to evaluate oracle quality, boundaries, and error paths.
- Inspect design, authorization, data, concurrency, and side effects proportionally to risk.
- Verify the scope of CI results and accepted warnings.
- Separate blocking bugs from out-of-scope improvements.
- Never approve solely based on peer approvals or green status badges.

Reviewers do not need to repeat work machines already performed reliably when scope is clear. Spend review time on **things requiring judgment**.

### 5.3. Pipeline Maintainer Responsibilities

CI and quality-policy owners must:

- Ensure mandatory checks actually run and results are never silently ignored.
- Keep tool versions, rules, and configs traceable.
- Verify modules, source sets, generated code, and artifacts are covered.
- Manage baselines, false positives, and exceptions transparently.
- Keep execution fast enough that teams do not look for workarounds.
- Monitor stability, flakiness, and gate bypasses.

A broken or noisy gate erodes user trust. Maintaining pipeline reliability is priority engineering work.

## 6. Merge Rules Must Be Explicit and Verifiable

Quality gates truly protect branches only when merge policies are configured properly.

For example, a repository may require:

- All mandatory CI checks complete successfully.
- At least one approval from an authorized reviewer.
- PR stays up to date with the target branch per policy.
- Zero unresolved review threads or change requests per rules.
- Only maintainers permitted to bypass in defined situations.

Exact rules vary by source-hosting platform and organization. Never assume enabling a CI workflow alone protects a branch.

### 6.1. Distinguishing Statuses

| Status | Meaning | Next Action |
| --- | --- | --- |
| **PASS** | Configured executed conditions passed | Still wait for review/approval if process requires |
| **FAIL** | At least one condition failed | Investigate and fix, or follow valid exception process |
| **PENDING** | Check not yet run or awaiting final outcome | Wait for result; never treat as PASS |
| **SKIPPED** | Check did not run due to conditions or config | Verify skipping is allowed and scope was not lost |
| **CANCELLED** | Run aborted | Re-run or identify why cancelled |
| **UNKNOWN / ERROR** | No reliable outcome could be determined | Treat as missing evidence, never default to pass |

A skipped check can be valid—for example, docs edits skipping Java tests. Yet if a security check skips due to missing credentials or bad config, it **cannot be read as zero security findings**.

### 6.2. Gates Must Run on the Exact Content Being Merged

Green results from an older commit do not necessarily apply to a new diff. When a PR changes after CI finishes, mechanisms must:

- Re-run needed checks on the new commit.
- Tie results to the exact SHA or artifact.
- Block merging stale states under branch policy.
- Re-verify after base branch updates if builds depend on target branch according to risk.

This ensures reviewers and automation judge **the exact same change version**. Reviewing one diff while merging another commit invalidates approval evidence.

### 6.3. Auditing Bypass Scope and Authority

When gates allow exceptions or bypasses, clarify:

- Who holds bypass authority?
- Which situations allow it?
- Is a rationale or incident ticket required?
- Are person, timestamp, commit, and skipped checks logged?
- Who tracks post-bypass remediation?

If any developer can bypass gates anytime, gates cease to act as guardrails. If nobody can override during a severe infra outage, emergencies get blocked. Aim for **bounded authority, audit trails, and post-bypass follow-up**.

## 7. Setting Meaningful Gate Thresholds

Overly loose gates fail to block risks; overly strict or mismatched gates cause false positives, sluggish feedback, and evasion.

### 7.1. Prioritize Risk-Tied Conditions

An illustrative starter set:

| Condition | Rationale | How to Avoid Mechanical Thresholds |
| --- | --- | --- |
| Mandatory build passes | Never ship uncompilable/unpackaged code | Target supported modules and JDK |
| Mandatory tests do not fail | Protect behaviors with oracles | Verify tests actually run and stay stable |
| Zero new critical security bugs | Reduce high-risk release exposure | Assess applicability and handle exceptions with evidence |
| Zero policy-violating dependencies | Control consumed components | Check runtime artifacts, impact, and upgrade paths |
| Zero critical bugs added to new code | Halt debt growth | Keep legacy baseline transparent with remediation plans |
| Required review approval | Ensure human judgment | Pick reviewers knowledgeable in the area, avoid rubber-stamping |

### 7.2. Coverage: Overall vs. New-Code Thresholds

If a repository holds large amounts of untested legacy code, enforcing a high global coverage bar immediately blocks every PR over historical debt. One strategy:

- Record the **current baseline**.
- Set expectations for **new or modified code**.
- Prevent changes from dropping coverage below agreed policy.
- Prioritize tests on high-consequence branches.
- Track legacy coverage debt and improvement plans.

Measuring "new code" coverage also warrants care: splitting files or adding branches shifts denominators. Reviewers should look at **test oracles and risk**, not just numbers.

### 7.3. Count New Warnings Instead of Masking Old Ones

Baselines prevent new debt from growing while paying down backlog. Still:

- Never exclude an entire module just because it has many warnings.
- Old warnings can turn severe when usage shifts.
- Tool upgrades can shift rulesets and results.
- Suppressions must state specific rationales and narrow scopes.
- "Zero new issues" does not mean "zero issues."

Good gates make **new debt harder to slip in**, while keeping remaining legacy debt visible.

### 7.4. Do Not Turn Metrics into Easily Gamed Targets

When a single number becomes the sole target, teams optimize the number rather than quality:

- Adding weak assertions just to boost coverage.
- Excluding hard files from scan scope.
- Disabling noisy rules.
- Splitting or renaming modules to alter denominators.
- Writing tests that step through code without checking outcomes.

Use **multiple complementary signals**, protect config integrity, and review edits that change measurement scope. Metrics help when informing judgment, not replacing thinking.

## 8. When Gates Fail: Fix Root Causes Instead of Chasing Green

A failing gate does not always mean buggy source code. It might be failing tests, unreachable dependency repos, broken scanners, missing configs, or real policy breaches. Classify before acting.

### 8.1. Separate Product Bugs from Verification Infra Failures

| Symptom | Likely Area to Investigate | Next Step |
| --- | --- | --- |
| Test assertions fail deterministically | Wrong behavior or outdated oracle/test | Reproduce, verify requirements, fix |
| Tests flip green and red | Races, shared state, timing, unstable environment | Investigate flakiness; avoid blind retries |
| Build fails to resolve dependencies | Repositories, credentials, versions, network | Check infra and reproducibility |
| Scanner fails to start | Tokens, versions, config, scanner service | Restore check; missing result is not PASS |
| New warnings appear | Code or config violates rule | Check applicability, fix, or request formal exception |
| Coverage drops | Missing tests, shifted measurement scope, bad config | Check diff and denominators; add needed tests |
| Artifact differs from scanned artifact | Build or packaging chain error | Halt release and verify provenance |

Never treat every FAIL as author error, nor every tool error as an excuse to bypass. **States lacking reliable evidence must remain non-passing** until resolved.

### 8.2. Do Not Retry Flaky Tests Until Green

If a test fails from a race condition, re-running might pass by chance. Yet the bug remains and can fire in production. Retries help only when:

- Evidence shows a transient infrastructure glitch.
- Retries are capped by policy.
- Every attempt's result stays logged and visible.
- Flaky issues are tracked for root-cause fixes.

Pipelines that blindly retry until green **destroy warning signal** and erode gate trustworthiness.

### 8.3. Handling Scanner Warnings

When warnings appear:

1. Confirm the tool scanned the right commit, module, and artifact.
2. Read the rule, location, data flow, and trigger condition.
3. Compare against contracts and actual runtime execution.
4. Fix code if the warning applies.
5. If false positive, document evidence and add narrow suppression per policy.
6. Add tests or compensating controls if risk is significant.
7. Record an owner and review trigger if time-bound exception applies.

Reviewers should reject bare "scanner is wrong" claims lacking specifics. Equally, authors should not mechanically refactor safe code if valid evidence proves a rule does not apply; what matters is **others can audit the decision**.

## 9. Exceptions and Bypasses Must Be Managed

No practical system keeps every gate 100% accurate everywhere. False positives, scanner outages, unpatched dependencies, or urgent production incidents happen.

That does not justify arbitrary bypasses. Distinguish:

- **False positive:** warning inapplicable per concrete evidence.
- **Risk acceptance:** organization accepts residual risk within scope and timeframe.
- **Emergency bypass:** skipping a condition during a controlled emergency.
- **Tool outage:** no result because tooling or test infra failed.

These differ in root cause and accountability.

### 9.1. What Information Does a Good Exception Need?

| Field | Information to Record |
| --- | --- |
| Exempted check | Check name, rule, commit, or artifact |
| Rationale | False positive, infra failure, or accepted risk? |
| Evidence | Why the rule does not apply or why emergency release is needed? |
| Scope | One warning, one module, or one release? |
| Mitigations | Extra tests, limited rollout, monitoring, or other controls |
| Approver | Who has authority to accept the risk? |
| Expiry/review trigger | When must it be fixed, re-run, or suppression removed? |

Not every exception needs identical paperwork. A local style suppression needs a brief note; skipping a pre-release security scan needs higher approval and stronger controls.

### 9.2. Emergency Bypasses Do Not Remove Accountability

During a production outage, teams may need to ship a fix before a non-essential check recovers. A controlled workflow should:

- Restrict execution to authorized roles.
- Record rationale, scope, and affected commit/artifact.
- Retain other essential checks that can run.
- Provide alternative verification matching the risk.
- Limit rollout and monitor post-deployment.
- File follow-up work to re-run checks, fix causes, and close exceptions.

If a security scanner is down, never declare zero vulnerabilities. If incident urgency forces shipping anyway, that is **deliberate risk acceptance**, requiring authorized accountability.

### 9.3. Exceptions Must Not Become Default Configuration

Warning signs:

- Rules disabled repository-wide due to a few false positives.
- Multiple modules excluded with no owners.
- Approvals granted automatically without human inspection.
- Security checks routinely bypassed for being slow.
- Suppressions lacking expirations or review triggers.
- Teams forgetting why gates are configured as they are.

When this occurs, fix **rules, scanner quality, scope, or pipeline speed** rather than loosening gates further.

## 10. Example: A PR PASSES Yet Still Needs Review

Suppose a Java project has a quality gate with:

~~~text
Build: PASS
Unit tests: PASS
Line coverage: 84% (threshold 80%)
Static analysis: PASS
Dependency scan: PASS
Secret scan: PASS
~~~

The PR modifies how customers are authorized to view invoices:

~~~java
public Invoice findInvoice(long invoiceId) {
    return invoiceRepository.findById(invoiceId)
            .orElseThrow(InvoiceNotFoundException::new);
}
~~~

The method compiles cleanly, has tests for existing and missing invoices, and raises zero static analysis alerts. Yet the endpoint contract requires **only the invoice owner or an administrator may read it**.

If the controller calls this method without permission checks, any user can swap `invoiceId` and read another user's invoice. All gates above still PASS because:

- Code is syntactically and type-valid.
- Tests verified only found vs. not-found, not permissions.
- Coverage met the threshold while missing per-tenant tests.
- Scanners lacked config or context to flag this authorization bug.

### 10.1. What Must Reviewers Ask?

1. Where does caller identity come from, and is it trustworthy?
2. Which tenant or user owns the invoice?
3. Where are admin privileges checked?
4. Do alternate call paths bypass permission checks?
5. When unauthorized, what error does the API return, and does it leak resource existence?
6. Do tests verify user A cannot read user B's invoice?
7. Is authorization enforced at the service layer so other callers stay protected?

An illustrative design direction:

~~~java
public Invoice findInvoice(
        long invoiceId, AuthenticatedUser actor) {
    Invoice invoice = invoiceRepository.findById(invoiceId)
            .orElseThrow(InvoiceNotFoundException::new);

    authorization.requireCanRead(actor, invoice);
    return invoice;
}
~~~

**AuthenticatedUser** and **authorization** are hypothetical components. This snippet only shows checking permissions on the loaded resource; real systems must also avoid leaking existence per policy, protect alternate call paths, and consider tenant-scoped queries right at the repository.

### 10.2. Added Tests Must Check Permissions, Not Just Coverage

~~~java
@Test
void userCannotReadAnotherUsersInvoice() {
    var invoice = invoiceOwnedBy(userB);
    invoiceRepository.save(invoice);

    assertThrows(AccessDeniedException.class,
            () -> invoiceService.findInvoice(
                    invoice.id(), authenticatedAs(userA)));
}
~~~

This is illustrative JUnit pseudocode; fixtures and user types belong to your project. Tests must verify **specific ownership**, not just that a method returns an object.

This case shows **gates and reviews have complementary roles**: gates confirm defined policies ran; reviewers spot missing critical policies and add tests/gates when risks recur.

## 11. Designing Gates to Support Review Instead of Creating False Security

Good gates are **trustworthy, clearly scoped, fast enough, and owned**. Unstable, unclear, or noisy checks erode trust and invite bypasses.

### 11.1. Start from Risks, Then Pick Checks

Never start by asking "how many rules does the tool have?" Start with:

1. What consequences could bad changes cause?
2. Which errors can automation catch reliably?
3. Which inputs do checks need, and do they cover the right modules/artifacts?
4. Are results fast enough to inform pre-merge feedback?
5. Who must judge things tools cannot conclude?

Example for a money-handling service:

| Risk | Suitable Automated Checks | Review Judgment Still Needed |
| --- | --- | --- |
| Wrong fee threshold | Boundary-value table unit tests | Does the decision table match store policy? |
| Integer overflow | Static rules and arithmetic tests | Do domain limits match business rules? |
| Duplicate payment | Idempotency tests, integration tests | Are gateway contracts and unknown states handled? |
| Cross-tenant data leak | Permission tests, static security analysis where suited | Are trust boundaries and all call paths guarded? |
| Data-destructive DB migration | Migration checks, integration tests | Are rollout, backfill, and recovery safe on real data? |

### 11.2. Tier Feedback by Time

Not every check must run on every file save. Structure as:

~~~text
Fast feedback on PR
  - compile
  - unit tests
  - formatting / source rules
  - essential static analysis
          |
          v
Extended checks pre-merge/release
  - integration / contract tests
  - dependency and configuration scans
  - artifact verification
          |
          v
Deployment-risk checks
  - migration verification
  - smoke / canary
  - operational readiness
~~~

This is a reference organization. Security scans or integration tests may need to run earlier depending on risk. Never push critical checks post-merge just to turn PRs green faster if changes cannot safely release without that evidence.

### 11.3. Checks Must Have Owners

Each gate needs an accountable person or team to:

- Define rule semantics and blocking levels.
- Update tool versions and rule databases.
- Investigate infra errors or false positives.
- Review exemption and suppression scopes.
- Monitor runtimes, flaky rates, and usefulness.
- Adapt policies as system requirements evolve.

Ownerless rules turn into **configuration relics**: nobody knows why they exist, nobody dares delete them, and nobody knows when to tune them.

## 12. Conceptual Pipeline Configuration Example

This YAML illustrates desired steps and conditions, not complete syntax for GitHub Actions, GitLab CI, Jenkins, or any specific platform:

~~~yaml
quality:
  required:
    - compile
    - unit-tests
    - static-analysis
    - dependency-scan
    - artifact-verification

  policy:
    fail_on:
      new_critical_findings: true
      required_test_failure: true
      missing_artifact_provenance: true

    review:
      required_approvals: 1
      owner_review_for_sensitive_paths: true

  exceptions:
    require_reason: true
    require_approver: true
    record_commit_and_check: true
    require_follow_up: true
~~~

This sample shows **automated checks** and **approval rules** living inside one governance policy. However, approvals cannot be evaluated by scanners alone. Use your hosting platform's branch protection and permission mechanisms to enforce them.

### 12.1. Gates Must Verify the Right Artifact

A build chain might:

1. Compile source.
2. Run tests and scanners.
3. Package JAR/container image.
4. Push artifact to registry.
5. Release that artifact.

If step 5 deploys a different artifact than what passed steps 2 and 3, the quality gate fails to cover the released artifact. Link **commit, build ID, digest, and artifact** appropriately for your process.

### 12.2. Check Outcomes Must Be Explainable

A generic "Gate failed" message helps nobody fix it. Useful results specify:

- Which check failed and its tool version.
- Which rule or assertion did not pass.
- Relevant file, line, module, or artifact.
- Scan scope and any exclusions.
- Where to view details and which owner supports it.

Similarly, a PASS status should trace **which commit/artifact was checked** and which policies applied.

## 13. Checklists for Authors and Reviewers

### 13.1. Before Requesting Review

- [ ] PR states the problem, goal, and change scope.
- [ ] Author self-reviewed the diff and removed unrelated edits.
- [ ] Tests have contract-based oracles, covering boundaries and key error paths.
- [ ] API, schema, or dependency changes include compatibility plans.
- [ ] Mandatory checks ran on the exact commit.
- [ ] FAIL, SKIPPED, or exception results are explained.
- [ ] No unexplained new suppressions or bypasses exist.
- [ ] Rollout/rollback risks are documented when operations are affected.

### 13.2. When Reviewers Inspect a PR

- [ ] Gates completed and statuses are traceable?
- [ ] Module, source set, config, and artifact scopes suffice?
- [ ] Did PASS come from checks truly running, or were any skipped/excluded?
- [ ] Are business contracts and intent preserved?
- [ ] Do key tests verify outcomes rather than merely padding coverage?
- [ ] Are boundary values, errors, permissions, concurrency, and side effects examined appropriately?
- [ ] Do suppressed warnings carry evidence and narrow scope?
- [ ] Is the new design understandable, changeable, and assigning responsibilities cleanly?
- [ ] Are there unmodeled risks needing notes or extra checks?
- [ ] Does approval reflect genuine inspection rather than trusting CI colors?

### 13.3. When Maintainers Update Quality Policies

- [ ] New rules tie to a concrete risk or requirement.
- [ ] Include/exclude scopes are verified.
- [ ] Tested on representative codebases before blocking.
- [ ] False positives and execution costs evaluated.
- [ ] Announced, documented, and supported for development teams.
- [ ] Protected modules or artifacts are not accidentally omitted.
- [ ] Existing exceptions reviewed when rules or tools change.

## 14. Common Misconceptions

**"Quality Gate PASS means the PR is safe."** PASS confirms only that configured, executed conditions passed. It does not prove all requirements, risks, and context were examined.

**"Code review makes quality gates unnecessary."** Humans easily overlook repetitive checks like builds, tests, dependencies, and mandatory rules. Gates enforce them consistently.

**"Passing coverage thresholds proves tests are good."** Coverage does not directly measure oracles or bug-catching power. Tests must assert outcomes and critical conditions.

**"Zero static analysis errors means zero vulnerabilities."** Tools catch only what their rules and scopes model. Missing checks or modules are not safety proof.

**"Green gate means any PR can auto-merge."** Some changes still require approval from owners understanding modules, data, security, or operations.

**"Every warning must be fixed immediately."** Assess applicability and risk. Verified false positives can be handled via evidence and narrow policy-compliant suppressions.

**"Bypassing is fine because we're in a rush."** Emergency bypasses need authority, rationale, scope, mitigations, and follow-up. Otherwise exceptions become the default path.

**"More gates are always better."** Unstable, slow, or irrelevant gates hurt productivity and trust. Choose checks by risk and maintain pipeline quality.

**"Reviewers only need to inspect red checks."** Green checks still miss semantics, architecture, access control, and failure behaviors. Reviewers evaluate changes against contracts and context.

**"Gates are DevOps's job."** Pipeline owners run the machinery, yet developers and reviewers share responsibility for change quality and using gates rightly.

## 15. Practice Scenario

A PR adds an endpoint for customers to download PDF invoices. CI reports:

~~~text
Compile: PASS
Unit tests: PASS
Line coverage: 86%
Static analysis: PASS
Dependency scan: PASS
Secret scan: PASS
Quality Gate: PASS
~~~

Key diff:

~~~java
public byte[] downloadInvoice(long invoiceId) {
    Invoice invoice = invoiceRepository.findById(invoiceId)
            .orElseThrow(InvoiceNotFoundException::new);
    return pdfRenderer.render(invoice);
}
~~~

The team has tests for existing and missing invoices. However, there are no tests for users from different tenants. The API sits behind login authentication, yet the service snippet shows no authorization check.

### Questions

1. What evidence is the gate supplying, and what remains unverified?
2. Why doesn't 86% coverage prove the endpoint is secure?
3. Which contracts between authentication, authorization, repository, and controller must reviewers trace?
4. Which tests must be added to prove customers cannot download another tenant's invoice?
5. If a reviewer spots the flaw while static analysis stayed quiet, should they let it go because the gate passed?
6. Should a mandatory rule or test be added to the gate for endpoints accessing sensitive data? What makes such a rule valuable?
7. If the security scan was SKIPPED due to a scanner outage, can the PR count as meeting security conditions?

### Reference Hints

- The gate provides evidence only for configured compile, tests, coverage, static analysis, dependency scan, and secret scan. It has not proven tenant-level invoice read permissions.
- Coverage shows executed code, not that tests used different users/tenants or verified access denials.
- Reviewers must verify who owns invoices, which layer checks permissions, whether all service entry points are protected, and whether error responses leak existence.
- Add tests confirming valid owners download, cross-tenant users are denied, admin permissions follow policy, and missing resources behave correctly.
- Zero scanner warnings never remove review responsibility. When reviewers have evidence of missing authorization, request fixes or clarification before approving.
- Service/integration-tier permission tests can join CI since this is a recurring risk; static rules help only if tooling accurately models the authorization structure.
- SKIPPED security checks mean missing evidence. If mandatory per policy, restore the check or go through authorized risk acceptance—never treat as PASS.

## 16. Key Takeaways

- **Quality gates** enforce verifiable conditions consistently; they never evaluate full correctness, design, or change risks.
- **Code review** must still inspect intent, contracts, semantics, boundary values, error flows, permissions, side effects, and architectural impact.
- **PASS, FAIL, PENDING, SKIPPED, and ERROR** carry distinct meanings. Missing reliable results must never count as passing.
- Coverage, static analysis, and warning counts are **bounded signals**; examine oracles, scope, and test quality.
- Gates must tie to exact commits/artifacts, have owners, give stable feedback, and leave audit trails for exceptions.
- Reliable processes combine **machines verifying what can be automated** with **humans owning judgment that requires context**.
