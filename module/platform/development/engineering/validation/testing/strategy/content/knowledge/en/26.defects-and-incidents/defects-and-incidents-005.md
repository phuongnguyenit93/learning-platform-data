# Linking Defects to Requirements, Risks, Builds, and Evidence

## Lesson Objectives

A defect report only supports fixing and release decisions when readers understand what the defect affects, under what conditions it occurs, which version is impacted, and what evidence proves the erroneous behavior. If a report has only a title like "cannot save data" and a screenshot, the team may reproduce the wrong conditions, misjudge severity, or not know which build contains the fix.

In the VALIDATION_TESTING_STRATEGY strategy, defect management must maintain traceable links between **defects, requirements, risks, builds, and evidence**. These links form an explanatory chain from what the product must do, what could go wrong, actual symptoms, and affected versions, through to verification results after the fix. They help teams determine impact scope, prioritize remediation, reproduce defects, verify fixes, and provide grounds for release decisions.

After this lesson, learners can:

- Explain the roles of requirements, risks, defects, builds, and evidence in defect management.
- Design bidirectional traceability between defects and related requirements or risks.
- Record builds, commits, artifacts, configurations, and environments to determine affected scope.
- Collect reproducible, verifiable evidence while protecting sensitive information.
- Distinguish severity, priority, impact, and urgency.
- Track the defect lifecycle from detection through fix verification to defect closure.
- Link defects to test cases, test runs, code changes, and verified builds.
- Use traceability data to analyze trends, recurring defects, and residual risks.

## 1. Why Link Defects to Other Artifacts?

A defect does not exist in isolation. It is a symptom showing that actual behavior may differ from a requirement, contract, or invariant the product must satisfy. One defect may affect multiple requirements; one requirement may be impacted by multiple defects; one risk may manifest across multiple defects; and one defect may appear across multiple builds or environments.

If these links are not maintained, teams easily encounter problems:

- Not knowing which requirement the defect violates or which behavior must be protected.
- Failing to identify business, security, or data risks the defect could cause.
- Not knowing which build contains the defect, which build is fixed, or which artifact was deployed.
- Unable to reproduce due to missing environment, configuration, data, and version details.
- Not knowing which test detected the defect or which tests must rerun after the fix.
- Closing a defect after verifying one screen works while data side effects persist.
- Unable to prove a release resolved critical defects.
- Difficulty analyzing recurring defects, problematic components, or testing gaps.

Traceability links turn a defect report from an isolated note into an investigable, verifiable record. When changes happen, teams can trace from requirement to test and build; when a defect is found, teams can trace backward from evidence to requirement, risk, and version scope.

## 2. Model Linking Defects, Requirements, Risks, Builds, and Evidence

A simple model may include these objects:

- **Requirement:** functional/non-functional requirement, business rule, or acceptance criterion.
- **Risk:** consequence and likelihood if the requirement is not met.
- **Defect:** recorded incorrect behavior or deviation.
- **Build/Release:** source code version, artifact, and related deployment package.
- **Test case/test run:** scenario that detects or verifies the defect.
- **Evidence:** logs, screenshots, videos, requests/responses, traces, data, and execution results.
- **Change:** commit, pull request, migration, or configuration modified to fix the defect.
- **Environment:** environment, configuration, and dependencies where the defect occurs or is verified.

### 2.1. High-Level Traceability Diagram

~~~mermaid
flowchart TD
    REQ[Requirement / acceptance criteria] --> RISK[Related risk]
    REQ --> TEST[Test case / test objective]
    RISK --> DEF[Defect]
    TEST -->|detects| DEF
    DEF --> EVID[Detection evidence]
    DEF --> BUILD[Affected build]
    DEF --> CHANGE[Fix change]
    CHANGE --> FIXBUILD[Fix candidate build]
    FIXBUILD --> RETEST[Retest / regression run]
    RETEST --> FIXEVID[Verification evidence]
    BUILD --> ENV[Environment and configuration]
    EVID --> ENV
~~~

The diagram illustrates key links. In real systems, one defect may link to multiple requirements, risks, test runs, builds, and evidence items. Do not force every relationship into one-to-one if the product spans multiple components or versions.

### 2.2. Traceability Relationships to Maintain

| From Object | To Object | Question to Answer |
|---|---|---|
| Defect | Requirement | Which behavior fails to meet the requirement? |
| Defect | Risk | If the defect occurs, what consequences may arise? |
| Defect | Build | Which version is affected or contains the fix? |
| Defect | Evidence | What evidence confirms the symptoms and defect conditions? |
| Defect | Test case/test run | Which test detected, reproduced, or verified the defect? |
| Defect | Change | Which commit or change is claimed to fix the cause? |
| Build | Artifact | Which exact deployment package was built from which source code? |
| Test run | Environment | Where did the check run, with what configuration and data? |
| Requirement | Risk/Test | Which risks and checks protect the requirement? |

Links must be meaningful. Attaching a defect to dozens of generic requirements does not create good traceability. Specify the violated requirement clause and why the risk applies.

## 3. Linking Defects to Requirements

Requirements provide the basis for determining what behavior is correct. When finding a defect, the reporter must identify the violated requirement or acceptance criterion. If the requirement is unclear, log the ambiguity rather than inventing expected outcomes.

### 3.1. Types of Requirements That May Apply

- **Functional requirements:** the product must perform an action or workflow.
- **Business rules:** conditions, limits, calculations, or states that must be enforced.
- **Non-functional requirements:** performance, availability, security, usability, or compatibility.
- **Interface/contract requirements:** API schemas, error codes, event formats, or integration behavior.
- **Data requirements:** integrity, retention, access permissions, expiration, and transformation rules.
- **Acceptance criteria:** specific conditions confirming a feature or change is complete.

### 3.2. Specifying the Violated Clause

For example, the requirement "users may only view orders belonging to their active tenant" can break down into:

- The user must have a valid account.
- Membership in the tenant must be active.
- The user must have order-read permission.
- The order must belong to the selected tenant.
- List queries and detail queries must enforce the same permission boundary.

If the defect occurs only on the detail endpoint, link to the criteria for tenant scope and resource read permissions. There is no need to attach unrelated login or UI requirements if unaffected.

### 3.3. When Requirements Change or Are Ambiguous

Some defects are reported because the tester interprets behavior differently from the product. Before concluding, determine:

- What version or effective date does the requirement have?
- Was the current rule approved?
- Is the actual behavior within supported scope?
- Is this an implementation defect, a missing requirement, or an enhancement proposal?
- Is there a product or architectural decision explaining the difference?

If no basis exists yet, place the defect in a needs-clarification state. Do not build regression tests to guard an unagreed expectation.

### 3.4. Bidirectional Traceability

Forward traceability from requirement to defect shows which requirements have open bugs. Backward traceability from defect to requirement shows which product commitments a bug threatens.

Both directions help when:

- Assessing the impact of requirement changes.
- Identifying tests to rerun.
- Preparing release readiness reports.
- Investigating escaped defects.
- Proving a critical requirement has been addressed.

## 4. Linking Defects to Risks

Requirements state what the product must do; risks describe the consequences if that behavior is wrong or unmet. Two defects with identical technical symptoms can carry very different risk levels depending on data, users, transactions, and impact scope.

### 4.1. Risk Information to Record

A risk record may include:

- Scenario causing the risk.
- Affected assets, processes, or user groups.
- Business, data, financial, security, or operational consequences.
- Likelihood and exposure level.
- Existing preventive or detective controls.
- Risk owner.
- Acceptance level and escalation conditions.

A defect should link to the specific risk it increases or realizes. A minor display bug may have low impact; a similar bug on the payment confirmation screen could cause users to execute wrong transactions.

### 4.2. Severity, Priority, and Risk Are Not Identical

| Concept | Meaning | Example Question |
|---|---|---|
| Severity | Seriousness of impact caused by the defect. | Does it cause data loss, info leak, or core flow outage? |
| Priority | Handling priority by schedule and business need. | Before which release must it be fixed? |
| Risk | Combined risk level from likelihood and consequence. | Who can hit this scenario and what is the consequence? |
| Impact | Actual or potential scope or magnitude of effect. | How many tenants, transactions, or users are affected? |
| Urgency | Need for immediate action. | Must we halt release or apply immediate mitigation? |

Never automatically infer priority from severity. A high-severity bug in an unreleased feature may be scheduled normally; a medium-severity bug causing widespread impact may require urgent priority.

### 4.3. Linking to the Risk Register

When the organization maintains a risk register, defects should reference the risk ID instead of duplicating risk text across multiple places. The defect record still needs to describe the specific impact of this occurrence.

If a defect exposes a previously unrecorded risk, create or update a risk record per process. Never merely raise the defect's severity and assume the entire risk is now managed.

## 5. Linking Defects to Builds, Commits, and Artifacts

Build provenance answers which version has the bug, where the fix lives, and which artifact was deployed. Recording only "latest" or "staging yesterday" is insufficient for reproduction.

### 5.1. Version Information to Record

Depending on the system, records should capture:

- Product or service name.
- Version/build number.
- Commit SHA or revision.
- Related pull request/merge request.
- Branch or release branch.
- Immutable artifact ID, digest, or image tag.
- Critical dependency versions.
- Database schema/migration version.
- Relevant feature flags and configuration.
- Build and deployment timestamps.

Avoid using mutable tags like `latest` as artifact identifiers. Immutable digests or IDs pinpoint the exact running package.

### 5.2. Distinguishing Detection Build from Fix Verification Build

A defect may span multiple build milestones:

| Milestone | Meaning |
|---|---|
| First affected build | First build confirmed to contain the defect. |
| Last known good build | Most recent build verified free of the defect. |
| Detection build | Build in which testing or users found the defect. |
| Fix candidate build | Build containing the change claimed to fix the defect. |
| Verified fixed build | Build that ran retest/regression and has passing evidence. |
| Deployed build | Actual artifact deployed to the target environment. |

These milestones do not always coincide. A defect may have existed across multiple prior versions before detection. A fix may be merged without yet being in the deployed artifact.

### 5.3. Recording Affected Version Scope

If the first defective build is unknown, explicitly record the range as undetermined. Narrow it down by:

- Comparing the last passing build and the first failing build.
- Inspecting changed commits or migrations.
- Rerunning tests on archived artifacts.
- Comparing configuration and feature flags.
- Checking whether other supported versions exhibit the same behavior.

Do not conclude a defect affects only one build without checking branches or artifacts sharing the same component.

## 6. Linking Defects to Environments and Configurations

The same build can behave differently across local, integration, staging, and production due to configuration, data, dependencies, or topology.

Environment details may include:

- Environment ID and deployment region.
- Operating system, runtime, container image.
- Database, broker, cache, and dependent service versions.
- Relevant application configuration.
- Feature flags, tenant plans, and account permissions.
- Locale, timezone, and data formatting.
- Network state, proxy, TLS, and certificates.
- Data scale, load, and instance count.
- Execution time and system state.

### 6.1. Separating Build from Environment

The build identifies code and artifacts; the environment identifies execution conditions. The same artifact can deploy to multiple environments. Recording only environment without build loses which code ran; recording only build without environment prevents reproducing configuration differences.

### 6.2. Recording Relevant Config Without Copying Secrets

Record feature flag names, configuration values, policy versions, or config identifiers needed. Never copy real passwords, tokens, private keys, or secrets into defects. Use reference IDs to secret versions or secret management systems.

### 6.3. Recording Time and Data Conditions

For defects involving timing, concurrency, or data, capture:

- Timestamp and timezone.
- Synthetic/anonymized tenant, user, or transaction IDs.
- Data state before execution.
- Concurrent operations.
- Correlation ID or trace ID.
- How to reset or recreate the data.

These details help distinguish logic bugs from stale state, race conditions, or environment differences.

## 7. Collecting and Managing Evidence

Evidence is the basis for others to verify defect symptoms and evaluate fixes. Good evidence is directly relevant to the objective, has clear provenance, sufficient context, and is traceable.

### 7.1. Types of Evidence

| Evidence Type | Used to Prove | Notes |
|---|---|---|
| Steps to reproduce | Conditions and actions leading to the defect. | Concise, repeatable. |
| Screenshot/video | UI manifestation or action sequence. | Include version, timestamp, and prior state. |
| Application log | Processing flow and errors inside the app. | Include correlation ID, avoid sensitive data. |
| Request/response | API contract and exchanged payloads. | Strip tokens and personal data. |
| Trace/span | Path across multiple services. | Keep trace ID and timestamps. |
| Database evidence | Before/after data state. | Use test data or controlled extracts. |
| Test report | Test case, result, assertions, and run. | Link exact build and environment. |
| Metrics/profile | Performance, resources, and bottlenecks. | Record load config and measurement method. |
| Security finding | Conditions, impact, and security test proof. | Store with restricted access. |

### 7.2. Evidence Requires Context

A screenshot without version or prior steps may not suffice for reproduction. An exception log without a request ID cannot link to the transaction. A test report missing the commit may belong to a different build.

Every key piece of evidence should link to:

- Defect ID.
- Build/commit or artifact.
- Environment ID.
- Test case and test run if any.
- Timestamp.
- Collecting person or system.
- Description of content and purpose.
- Access permissions and retention period if needed.

### 7.3. Data Protection and Integrity

Never put credentials, personal data, or real customer data into screenshots, logs, or attachments unnecessarily. Use synthetic, anonymized, or reference data. Restrict viewers and follow retention policies for sensitive evidence.

When immutability is needed, store digests, collection timestamps, and controlled storage locations. Not every screenshot needs forensic-grade handling; protection should match defect type and governance needs.

## 8. Writing Traceable and Reproducible Defect Reports

A defect report must help the recipient understand what is wrong, the basis for expected results, and the conditions producing actual results.

### 8.1. Recommended Report Structure

~~~text
Defect ID:
Title:
Status:
Severity:
Priority:
Requirement ID / acceptance criteria:
Risk ID:
Service/component:
Affected build / commit / artifact:
Environment / configuration:
Test case / test run:
Preconditions:
Relevant data and state:
Steps to reproduce:
Expected result:
Actual result:
Reproduction frequency:
Impact and affected scope:
Evidence / links:
Root cause (once confirmed):
Fixing change / pull request:
Fix candidate build:
Verified fixed build:
Owner:
Residual risk notes:
~~~

Not every field must be filled at detection time. If root cause or first affected build is unknown, write "undetermined" and assign an investigator. Avoid presenting guesses as confirmed facts.

### 8.2. Writing Informative Titles

Titles should state subject, condition, and symptom. Examples:

- "Order detail API returns another tenant's profile data when using a valid ID"
- "Migration fails to preserve suspended membership status on build 2.8.14"
- "Payment retry creates second transaction when first response times out"

Avoid vague titles like "Not working," "Critical bug," or "New bug." Severity and priority belong in dedicated fields.

### 8.3. Separating Facts, Hypotheses, and Conclusions

Reports must distinguish:

- **Observation:** what happened and direct evidence.
- **Hypothesis:** possible cause explaining the symptom.
- **Conclusion:** cause verified through investigation.
- **Unknown scope:** what lacks sufficient evidence to assert.

Example: "Response returned HTTP 500" is an observation. "Maybe connection pool exhausted" is a hypothesis. Only after logs and experiments confirm it do you conclude connection pool exhaustion was the cause.

## 9. Defect Lifecycle and Traceability Checkpoints

Status names vary across tools, but the lifecycle must clarify accountability and transition conditions.

~~~mermaid
stateDiagram-v2
    [*] --> New
    New --> Triaged
    Triaged --> Accepted
    Triaged --> Rejected
    Triaged --> NeedInfo
    NeedInfo --> Triaged
    Accepted --> InProgress
    InProgress --> Fixed
    Fixed --> Retest
    Retest --> Closed
    Retest --> Reopened
    Reopened --> InProgress
    Accepted --> Deferred
    Deferred --> InProgress
    Rejected --> [*]
    Closed --> [*]
~~~

### 9.1. New and Triage

When creating a defect, check completeness, reproducibility, related requirements, build, and evidence. Triage determines:

- Is this a valid defect?
- Does it duplicate an existing defect?
- What are severity and priority?
- Which requirements and risks are affected?
- Who is the component owner and assignee?
- Must it block release or trigger an incident notification?

### 9.2. Accepted and In Progress

Once accepted, assign an owner and plan. Link code changes, pull requests, or migrations when fixing begins. If the cause spans multiple services, record the subtasks and collaborators clearly.

### 9.3. Fixed and Retest

Fixed status only means a change claimed to fix the bug exists. It does not prove the defect is gone. Identify the fix candidate build, verification test, and proper environment.

Retest must use the original failure conditions or an equivalent case. If data-dependent, recreate the data state. If build-dependent, run against the exact artifact containing the fix.

### 9.4. Closed or Reopened

Close only when:

- Verification tests pass.
- Evidence ties to the right build and environment.
- Major side effects are checked.
- No reopen conditions remain under agreed criteria.
- Requirement and risk traceability are updated.

If the defect still appears, reopen or file a linked defect per process. Never close merely because a commit merged or a ticket was moved to Fixed.

### 9.5. Rejected, Duplicate, and Deferred

- **Rejected:** evidence shows it is not a defect or actual behavior meets requirements.
- **Duplicate:** another defect tracks the same issue; link to the primary defect and preserve valuable new evidence.
- **Deferred:** decision not to fix in the current version; record risk, rationale, acceptor, and review date.

These statuses require clear reasons. "Not fixing" does not mean "zero risk."

## 10. Linking Test Cases and Test Runs to Defects

A test case describes how to check; a test run records a specific execution. They play distinct roles:

- One test case may run many times across multiple builds.
- One test run may uncover one or more defects.
- One defect may be detected by multiple test cases or environments.
- One test may verify fixes for multiple defects if objectives truly relate.

When linking, save test case ID, run ID, outcome, timestamp, build, and environment. Do not attach only a generic suite name.

### 10.1. Distinguishing Detection, Retest, and Regression

- **Detection run:** initial run that uncovered the defect.
- **Retest run:** run verifying the specific defect is fixed.
- **Regression run:** run checking that related behaviors remain unbroken by the change.
- **Release verification:** run on the release artifact or environment confirming pre/post-deployment status per process.

Link runs separately so it is clear which test detected, which verified the fix, and which provided regression evidence.

### 10.2. Creating Regression Tests from Defects

Once a defect is confirmed with a stable objective, evaluate creating or updating regression tests:

1. Identify minimal failure-inducing conditions.
2. Write assertions for the violated invariant or behavior.
3. Choose the test layer matching the root cause.
4. Confirm the test fails on the buggy version if feasible.
5. Confirm the test passes on the fix.
6. Link the test to the defect, requirement, and risk.
7. Integrate the test into the appropriate pipeline.

Not every defect requires automation. Some bugs need manual verification, expert review, or operational monitoring; that decision should still be recorded.

## 11. Linking Fix Changes and Verification Builds

A defect may be fixed across multiple commits or pull requests. Maintain links to know which changes resolved the cause and which artifact was verified.

### 11.1. Change Traceability

Record:

- Pull request or change ID.
- Commit SHA containing the fix.
- Affected components, files, or migrations.
- Reviews and approvals if applicable.
- Added or updated tests.
- Build generated from the commit.
- Artifact digest or package ID.
- Release containing the fix.

Do not link a defect to a pull request merely because of timing. Verify the change genuinely addresses the cause or belongs to the fix.

### 11.2. One Defect May Require Multiple Changes

For example, a duplicate-transaction defect may require:

- API change to accept an idempotency key.
- Database constraint change.
- Client retry behavior change.
- Logging change to record correlation IDs.
- Additional integration tests for concurrent requests.

Link all relevant changes and clarify each part's role. If one change only mitigates symptoms without fixing the root cause, log the residual risk.

### 11.3. Verifying the Actual Artifact

A successful build does not prove the deployed artifact is the tested artifact. Confirm:

- Artifact was built from the commit containing the fix.
- Digest or ID was not altered.
- Release pipeline picked the right artifact.
- Corresponding migrations and configs were applied.
- Smoke or verification tests ran on the deployed version.
- Results are linked to the release ID.

## 12. Managing Evidence by Risk Level

Not every defect requires the same depth of evidence. A simple UI glitch may need only steps and a screenshot; data loss or unauthorized access requires more rigorous verifiable proof.

### 12.1. Minimum Evidence by Defect Type

| Defect Type | Typically Required Evidence |
|---|---|
| UI/rendering | Screenshot/video, viewport, browser/version, steps, and expected result. |
| API/contract | Secret-stripped request/response, schema/version, status, and correlation ID. |
| Data integrity | Before/after state, synthetic IDs, transaction/logs, and verification queries. |
| Performance | Workload, resource config, percentiles, throughput, error rate, and measurement window. |
| Security/access control | Roles, permission scopes, test resources, request/response, and data impact. |
| Concurrency | Operation sequence/synchronization, request counts, transaction IDs, final state, and trace. |
| Deployment/configuration | Build/artifact, environment, relevant config, rollout event, and health check. |

### 12.2. Keeping Raw Evidence and Analysis Results

When possible, retain unaltered originals of logs or reports in a controlled repository. If sensitive info must be masked, save the sanitized copy and note the transformation. Never alter screenshots or logs in ways that change event meaning.

### 12.3. Retention and Access Control

Evidence retention should align with quality, security, and compliance policies. Sensitive evidence requires restricted access. When a defect closes, do not automatically purge all evidence if still needed for audits, trend analysis, or recurrence investigations.

## 13. Analyzing Impact Scope Using Traceability

When a defect is discovered, traceability shows where else to check.

### 13.1. From Defect to Components and Builds

- Which component produced the faulty behavior?
- Which services or consumers depend on that component?
- Which builds or releases share that version?
- Which environments are running the affected artifact?
- Do feature flags or configs alter exposure?

### 13.2. From Defect to Requirements and Risks

- Which requirement is violated?
- Are any acceptance criteria untested?
- Does the risk impact data, security, or transactions?
- Are specific user groups or tenants affected?
- Do related risks need re-evaluation?

### 13.3. From Defect to Tests and Evidence

- Which test uncovered the defect?
- Which tests sharing the same objective may be impacted?
- Which tests need adding or updating?
- Which tests must run across related builds?
- What evidence confirms the fix and absence of regressions?

Impact analysis should avoid blindly running every test. Use component, risk, and requirement links to scope checks while preserving mandatory gates.

## 14. Practical Example: Cross-Tenant Access Defect

A user in tenant Alpha calls the profile detail API using the ID of a profile in tenant Beta. The API returns the data successfully. The team must link the defect to related objects.

### 14.1. Traceability Record

| Object | Example Link |
|---|---|
| Defect | DEF-4821 — API returns profile data outside user's tenant. |
| Requirement | REQ-SEC-014 — Users may only access resources belonging to their authorized tenant. |
| Risk | RISK-DATA-003 — Cross-customer data leakage. |
| Detection test | API-ACL-021 — Access profile using tenant Alpha user and tenant Beta resource. |
| Detection build | Build 5.14.2, commit a1b2c3d (illustrative values). |
| Environment | Staging, two synthetic tenants, matching policy configuration. |
| Evidence | Sanitized request/response, trace ID, before/after profile state. |
| Change | PR-917 — Add tenant filter condition in query layer. |
| Fix candidate | Build 5.14.3, recorded artifact digest. |
| Retest | API-ACL-021 passes on build 5.14.3. |
| Regression | List, export, and detail query tests all verify tenant boundaries. |

The codes and versions above illustrate record structure only. Real defects must use actual project IDs and builds.

### 14.2. Handling Steps

1. Confirm related requirement and risk; assess impact level.
2. Save request, response, trace, and test data for reproduction.
3. Identify defective build and artifact; check other environments or releases using the same component.
4. Investigate cause; confirm query lacked tenant condition.
5. Link fixing PR and commit.
6. Build new artifact and verify exact artifact identity.
7. Run retest for the detail endpoint.
8. Run regression for list, search, export, and related access paths.
9. Update defect status once evidence passes.
10. Review risk record and test coverage to prevent similar bugs.

### 14.3. Closure Conditions

Do not close merely because the API returns 403 after the fix. Verify the response leaks no sensitive info, no unauthorized side effects occur, related access paths are protected, and the verified build is the one slated for release.

## 15. Reporting and Querying Defect Data

Linked data supports multiple reports:

- Open defects by requirement or risk.
- High-severity defects by build or release.
- Builds with unverified defect fixes.
- Defects lacking test runs or evidence.
- Defects marked fixed but not yet retested.
- Reopened or recurring defects.
- Requirements with many defects and few protective tests.
- Components with high defect rates.
- Defects discovered post-release.
- Active exceptions or deferred defects.

### 15.1. Auditing Traceability Data Quality

Reports are reliable only when underlying data is maintained:

- Linked IDs exist and do not point to deleted objects.
- Statuses and update timestamps remain consistent.
- Builds and artifacts have immutable identifiers.
- Test runs record outcomes and environments.
- Evidence has valid permissions and storage paths.
- Duplicate defects link to the primary record.
- Deferred defects list a risk acceptor and review date.
- Closed defects contain verification evidence.

Never judge a team solely by closed defect counts. Traceability quality, recurrence rates, and escape prevention matter just as much.

## 16. Common Mistakes

- **Recording only title and screenshot:** misses requirements, build, environment, and reproduction data.
- **Linking every defect to one generic requirement:** fails to pinpoint the violated behavior.
- **Confusing severity with priority:** handling order fails to reflect technical consequences.
- **Writing "latest build":** fails to identify the exact artifact.
- **Failing to separate detection build and fix build:** unclear where the fix was verified.
- **Saving logs without correlation IDs:** hard to stitch events across services.
- **Omitting configuration or feature flags:** bugs fail to reproduce when environments shift.
- **Closing right after merge:** fails to prove the fixed artifact and passing tests.
- **Running retest only, skipping regression:** fixes one bug while breaking neighboring behavior.
- **Putting secrets in evidence:** creates security and privacy risks.
- **Not linking duplicate defects:** scatters defect data and double-counts reports.
- **Omitting risks on deferred defects:** postponement decisions lose traceability.
- **Treating hypotheses as confirmed root causes:** misdirects investigation and skews reports.

## 17. Defect and Evidence Traceability Checklist

- [ ] Defect has ID, descriptive title, and owner.
- [ ] Expected behavior is grounded in requirements or acceptance criteria.
- [ ] Requirements link to the exact violated clause.
- [ ] Related risks and consequences are recorded.
- [ ] Severity, priority, and impact are distinguished.
- [ ] Build, commit, artifact, and dependency versions are identified.
- [ ] Environment, configuration, feature flags, and relevant data are recorded.
- [ ] Steps to reproduce and reproduction frequency are clear.
- [ ] Evidence includes timestamps, sources, links, and context.
- [ ] Secrets and sensitive data are stripped or protected.
- [ ] Test cases and detection runs are linked.
- [ ] Fixing changes/PRs and fix candidate builds are linked when present.
- [ ] Retest and regression runs are recorded separately.
- [ ] Verified fixed builds and deployed builds are distinguished.
- [ ] Defects close only when verification criteria pass.
- [ ] Deferred items or exceptions list risk acceptors and deadlines.
- [ ] Bidirectional traceability supports impact analysis and release readiness.

## Conclusion

Linking defects to requirements, risks, builds, and evidence helps teams pinpoint exactly which behavior failed, what consequences may follow, which versions are affected, and what grounds confirm the fix. A strong defect record traces to requirements, risks, test runs, environments, changes, and artifacts while separating observations, hypotheses, and conclusions. Close defects only after retest and relevant regression checks produce evidence on the right build. When links are maintained across the lifecycle, teams prioritize by risk, reproduce incidents, assess release scope, and learn from failures.
