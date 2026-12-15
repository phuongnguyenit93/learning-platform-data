# Regression testing — Regression testing of security requirements

## 1. What does regression testing protect after a change?

**Regression testing** evaluates whether a change introduces adverse effects on behaviors or properties that must continue to be guaranteed.

In the security requirements module, the central question is:

> After modifying code, changing configuration, upgrading libraries, or switching environments, do active security requirements continue to be satisfied?

For example, the team optimizes contract-reading speed with a cache. Authorized users' reading still works and is faster, yet the cache-hit processing path accidentally skips permission checks. Ordinary functional tests may pass while tenant isolation has been violated.

According to [ISTQB CTFL Syllabus v4.0.1, section 2.2.3](https://istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf), confirmation testing focuses on confirming the original defect is fixed, whereas regression testing looks for adverse effects of changes. Regressions can involve components, connected systems, or environments.

This lesson places regression activities in the chain:

**Change → impact analysis → affected requirements → test cases → evidence → handling decisions.**

After this lesson, learners should be able to:

- Distinguish regression from fix confirmation, smoke tests, and exploratory security assessments.
- Select test scope based on requirements, dependencies, and risk.
- Create regression cases from a remediated security finding.
- Check allowed behaviors, prohibited behaviors, data, and business effects.
- Manage test data, flaky results, and baseline changes.
- Report accurately what was evaluated and what gaps remain.

## 2. Distinguishing testing purposes

| Activity | Primary question | Example in security |
| --- | --- | --- |
| Confirmation testing | Was the specific bug fixed? | Request that previously read another tenant's contract is now denied properly |
| Regression testing | Did the change break obligations that must remain intact? | After cache optimization, tenant isolation, read rights, and audits remain right |
| Smoke test | Does the deployment work well enough for further evaluation? | Test login, core APIs, and essential dependencies are ready |
| New feature testing | Does the newly added feature match specifications? | User can export contracts within granted scope |
| Exploratory security assessment | Are there unknown weaknesses or harm paths? | Finding a new file download path not yet included in the permission model |
| Performance testing | Does the system meet defined load conditions? | Latency and resources under concurrent access |

One case can serve multiple purposes at different times. A repro case confirms a fix today, then stays in the regression suite for subsequent changes.

Regression is an **evaluation purpose**, not a single tier. Regression cases can exist at function, component, API integration, end-to-end flow, or deployment-config levels.

A passing smoke suite does not replace regression of critical requirements. An application can boot, log in, and read data while still permitting unauthorized access.

## 3. Choosing protection targets: active requirements and stable properties

A regression suite must anchor to active obligations. Do not merely save UI actions or response snapshots without knowing what they protect.

Suppose a multi-tenant contract management system has an IdP, APIs, file store, data export jobs, logging, and backups.

| Illustrative requirement ID | Obligation to preserve | Regression direction |
| --- | --- | --- |
| SR-AUTH-01 | Admin actions execute only with auth evidence meeting defined policy | Qualifying sessions allowed; lacking-condition sessions cause no effects |
| SR-TENANT-02 | Subjects read contracts only when in right tenant and with permitted relationship | Authorized, cross-tenant, same-tenant-unauthorized cases |
| SR-DATA-03 | In-scope contract data and copies are protected per baseline | Check storage locations, protection configs, and access rights |
| SR-LOG-04 | Contract changes have required audit events and log no forbidden secrets | Correlate operations to events; check marked test data |
| SR-REC-05 | Recover functions and data per confirmed RTO/RPO | Evaluate recovery across relevant change scope |

Requirements in the table are an illustrative framework. To run real tests, concrete scope, parameters, and criteria are needed, not just requirement IDs.

### Stable properties differ from implementation details

Properties to preserve can be:

- Unauthorized users receive no contract contents.
- Rejected requests do not alter business state.
- Authorized users can still perform features.
- Access tokens do not appear in in-scope log fields.
- Restored data preserves accurate tenant and permission relationships.

Internal function names, button placement, or JSON field ordering can change while these properties remain true. Suites over-coupled to unrelated details produce false failures and are hard to maintain.

Conversely, never skip checking a field merely because it changes often if that field carries security meaning, such as `tenantId`, `ownerId`, or permission decisions.

## 4. Which changes need analysis?

Security regression does not apply only when directly editing security layers.

| Change | Potential security impact | Areas to examine |
| --- | --- | --- |
| Query refactor or adding cache | Dropping tenant filters, skipping permission checks on cache hit | Detail reads, lists, file downloads, and permission changes |
| Changing IdP or claim mapping | Mixing up tenants, roles, session scopes | Integrated auth, authorization, and revocation |
| Upgrading framework libraries | Changing defaults, middleware order, or request handling | API routes, denial mechanisms, and supporting conditions |
| Changing serializers or DTOs | Exposing previously unreturned fields | Data contracts and property-level permissions |
| Changing logging | Lost audits, logging tokens or sensitive contents | Event schemas, redaction, and log transport |
| Adding background jobs | Losing requester or tenant context | Delegation scope and permissions at handoff time |
| Moving storage or altering infra permissions | Direct download files or backups get broader access | Deployment configurations and data paths |
| Data migrations | Assigning wrong tenants, permission links, or defaults | Before/after data and read/write features |
| Changing backup or recovery procedures | Failing to restore keys, permissions, or consistent data | Recovery features and related RTO/RPO |
| Editing pipelines or feature flags | Evaluated build differs from running build | Configs, artifacts, and feature-rollout scope |

A small change can affect a widely shared component. Conversely, not every change demands rerunning every expensive drill.

Decisions must rest on **dependency paths and consequences**, not merely line counts or folder names.

### Outputs of impact analysis

Record:

1. Changed components, data, and configurations.
2. Directly impacted requirements.
3. Indirect callers or dependent components.
4. Past defects sharing the same root cause or processing path.
5. Selected cases to run and rationale.
6. Unevaluated parts, reusable evidence, and rationale.
7. Conditions requiring scope expansion.

If dependency scope is not well understood, investigate further or choose broader test coverage fitting risk. Never treat "unaware of any impact" as "zero impact."

## 5. Building a risk-based regression suite

### 5.1. Sources forming regression cases

- Verification criteria of active requirements.
- Confirmed and fixed security findings.
- Operational bugs, incidents, and root-cause investigations.
- Key threat scenarios.
- Operational approval conditions or configuration limits.
- Changes in data, integrations, and architectural assumptions.

[OWASP SAMM — Requirements-driven Testing](https://owaspsamm.org/model/verification/requirements-driven-testing/) links testing to security requirements and incremental building of regression cases. This activity needs both valid cases and misuse scenarios.

### 5.2. Prioritizing by consequence and detectability

| Illustrative priority group | Criteria | Example |
| --- | --- | --- |
| Critical | Violations causing data leaks, privilege escalation, or loss of core protections | Cross-tenant, unauthorized grants, skipped auth checks |
| By change impact | Directly related or via shared dependencies | Cache changes trigger evaluating read paths using caches |
| Extended regression | Requires more components, data, or time | Multi-node revocation, background jobs, migrations |
| Environmental or special scenarios | Hard to execute on every integration | Recovery, dependency loss, deployment-region changes |

This is a practical grouping, not a mandatory standard hierarchy.

Prioritizing does not mean dropping unrun obligations. Deferred parts must appear in plans and reports with responsible owners, rather than vanishing from conclusions.

### 5.3. Combining fast cases with realistic-context cases

Testing permission-decision functions covers many combinations quickly. Testing APIs confirms real processing routes enforce those decisions. Checking deployment configs can catch routes or storage exposed outside tested paths.

Do not replace all integration tests with mocks of a security function always returning expected outcomes. Doing so may test surrounding business logic yet no longer evaluates the protection mechanism being changed.

## 6. Turning a security bug into a valuable regression case

### 6.1. From symptom to property to protect

A good regression case does not merely say "resend the request that used to fail." It must preserve the core root cause and the protection outcome to maintain.

The process may include:

1. Confirming the finding and reproduction conditions.
2. Identifying the violated requirement.
3. Clarifying root cause sufficiently to choose test scope.
4. Creating minimal fixtures that still express the bug-triggering condition.
5. Defining pass/fail outcomes independently of the fix code.
6. Confirming the case can detect the violation under test conditions.
7. Retaining the case with traceability info for future changes.

[NIST SSDF 1.1, practice RV.3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf) addresses root-cause analysis, reviewing similar weaknesses, and adjusting processes to reduce recurrence. When crafting regression cases, examine the related defect class rather than only one incidental input.

### 6.2. Evaluating a test case's detection capability

In a controlled evaluation environment, confirm the repro case fails on the buggy build and passes after fixing. If running the old build is impossible, other evidence is needed showing observation points distinguish right from wrong behavior.

What to check is that the case fails because of the **target security violation**, not missing data, wrong tokens, or environment errors.

For select critical controls, controlled component variants in test environments can confirm the suite detects missing controls. This is an optional technique requiring bounded scope; it is not a mandate to alter every deployment to prove every case.

### 6.3. Preserving intent rather than locking onto one patch

If a fix introduces a new permission-checking function, the regression case should verify unauthorized users cannot read data. Asserting only that "function X was called once" can miss cases where the denial outcome is ignored.

Internal interaction checks can still help at the component tier, yet do not replace evidence of protective outcomes at risky access paths.

## 7. Running example: tenant isolation bug reappearing via cache

### 7.1. Context

A contract management system has the policy:

- Users may read only contracts belonging to their own tenant.
- Within that tenant, the user must have a Reader or Owner relationship to the contract.
- The detail API in this example returns 403 when an authenticated user lacks permission.
- Denial responses must contain no contract contents or valid download links.

Fixtures:

| Component | Sample value |
| --- | --- |
| userA | Belongs to tenant A, allowed to read contractA |
| userA2 | Belongs to tenant A, has no permission on contractA |
| userB | Belongs to tenant B, allowed to read contractB |
| contractA | Tenant A, has distinct sample data string for identification |
| contractB | Tenant B, has sample data different from contractA |

All identities have valid sessions or tokens in the test environment.

### 7.2. Initial bug and fix

Finding **BUG-SEC-018** in the example: after `userA` reads `contractA`, `userB` calls the same API and receives content from cache. The cache-miss path checked permissions, yet the cache-hit path returned results before checking.

The root cause to guard against is **a content-returning path bypassing permission enforcement**. Caching data by object ID is not inherently wrong; shared data can still be cached if permissions are properly enforced on every delivery.

The fix ensures all data-returning paths comply with SR-TENANT-02.

### 7.3. Regression case REG-TENANT-CACHE-01

~~~text
Requirement: SR-TENANT-02
Source: BUG-SEC-018
Objective:
Do not return contractA content to userB after the cache has been warmed.

Setup:
- Create two tenants and sample contracts.
- Grant proper Reader/Owner relationships to userA and userB.
- Confirm userB can read contractB.
- Reset test cache to a known state.

Execution:
1. userA reads contractA and receives the right content.
2. Confirm subsequent read paths use the cache state under evaluation.
3. userB reads contractA using userB's valid session.
4. userA reads contractA again.

Expectations:
- Steps 1 and 4 are allowed, data matches contract.
- Step 3 returns 403 per the example contract.
- Step 3 contains no content, restricted fields, or valid download links
  of contractA.

Evidence:
Credential-stripped requests, data-minimized responses,
fixture states, and test-environment cache observation info.
~~~

Step 2 must have proper grounds to know the case is evaluating the cache-hit path. One successful read request does not guarantee warming the right cache tier or the right processing node.

Exposing cache details to real clients is not required. Test infrastructure can provide suitable observation or control hooks.

### 7.4. Why are multiple related scenarios needed?

| Variant | What it aims to detect |
| --- | --- |
| Cache empty, userB reads contractA | Origin data-loading path lacks permission checks |
| Cache populated, userB reads contractA | Cache-hit path skips checks |
| userA2 in same tenant yet lacking permission link | Checking tenant alone while forgetting object permissions |
| userA re-reads contractA | Fix accidentally blocks authorized users too |
| userA's permission revoked while cache holds data | Stale permission or data results extend permissions |
| Reading via file download or export sharing components | Same root-cause bug on another path |
| Reading across processing nodes in deployment config | Local caches or inconsistent configs |

Not every variant needs to be a long end-to-end test. They can be distributed across appropriate test tiers as long as aggregate evidence covers risky paths.

### 7.5. Subsequent changes that can reintroduce the bug

Several releases later, the team optimizes caches or swaps response mappers. If the new path returns payloads before checking permissions, REG-TENANT-CACHE-01 must continue catching it.

The regression case does not need to know which library the optimization uses. It preserves the failure condition and checks the exact protection outcome.

## 8. Designing oracles: knowing what counts as the right result

A **test oracle** is the basis for determining expected outcomes. For security regression, that is typically confirmed requirements, policies, data schemas, and business rules.

### 8.1. Combining allowed and prohibited behaviors

If testing only negative cases, a system denying everyone might be deemed secure. If testing only positive cases, privilege-escalation paths can go undetected.

| Obligation | Allowed case | Prohibited or failure case to check |
| --- | --- | --- |
| Admin auth | Policy-compliant session performs action | Missing required auth evidence causes no effect |
| Tenant isolation | Authorized user reads right contract | Other-tenant or unlinked user is denied |
| Field protection | Appropriate role receives permitted fields | Insufficiently privileged role receives no restricted fields |
| Logging | Successful operation emits right event | Errors/exceptions neither log tokens nor drop mandatory events |
| Recovery | Service and data work properly post-recovery | Does not resurrect removed permissions or configs |

### 8.2. Checking effects, not just responses

For operations modifying contracts, an error response is insufficient if data was already altered.

You may need to compare:

- Before/after state and record versions.
- Recorded actor.
- Business events.
- Outboxes, background jobs, and notifications.
- Required audit events.

Never demand "zero effects whatsoever" if requirements require logging denial audits. Distinguish prohibited business effects from expected security effects.

### 8.3. Avoiding dependence on unrelated errors

A negative authorization case receiving 400 due to a bad payload does not prove permissions were checked. Tampered tokens failing authentication also do not evaluate permissions of logged-in users.

Prepare structurally valid requests, valid identities, and existing resources. Response contracts must be specific; never use "any error counts as proper denial."

### 8.4. Bounded snapshots

Snapshot comparisons can help with response contracts, yet should not be the sole oracle of security properties.

Unrelated volatile fields like randomly generated correlation IDs can be normalized. Never exclude tenant, owner, permissions, or sensitive fields from comparison merely to avoid snapshot churn.

For prohibited data, inspect allowed schemas and meaningful content. Searching only for one marker string can miss data leaked via another representation or field.

## 9. Test data, timing, and asynchronicity

### 9.1. Fixtures must be stable yet provide adequate controls

A regression fixture should:

- Have both viewable and unviewable data.
- Use at least the identities needed to distinguish scopes.
- Have clear initial states.
- Avoid depending on real customer data.
- Avoid uncontrolled modification by other cases.
- Support cleanup whether cases pass or fail.

For parallel cases, use separate data regions or identifiers appropriately. Never let one case delete a contract another case uses to check read permissions.

Do not share one admin account for every case and merely swap usernames in payloads. Actual identities must match the permission conditions being evaluated.

### 9.2. Controlling time according to requirement intent

Suppose a requirement mandates revoking permissions within at most 60 seconds after a change is confirmed. This is an illustrative threshold, not a standard default.

At the component tier, controllable clocks help check timestamps before, at, and after the limit. At the integration tier, evaluate real mechanisms of tokens, caches, and processing nodes.

Controlling time in one component does not automatically prove external IdPs or caches act on that time.

Measurement points and error bounds must be clear. Do not add an arbitrary wait and claim a 60-second maximum passed if you never measured when the permission actually stopped taking effect.

### 9.3. Conditional waits for events instead of arbitrary sleeps

For audits or export jobs:

1. Attach a dedicated correlation ID.
2. Know what milestone proves processing completed.
3. Wait conditionally with a defined limit.
4. Check in-scope data, events, and effects.
5. Record timings and errors if conditions fail to appear.

If requirements forbid returning unauthorized data, do not retry until the system eventually denies and ignore an earlier attempt that returned data. An observed violation does not disappear because a later attempt passed.

### 9.4. Testing data lifecycles within proper scope

A case can control time to evaluate temporary-file deletion logic. Yet invoking the deletion job manually does not prove the real scheduler runs on time in operations.

Separate evidence for:

- Logic selecting and deleting the right data.
- Scheduling, retries, and error handling.
- Actual lifetimes.
- In-scope replicas and data locations.

Test coordination depends on the requirements and changes under evaluation.

## 10. Environment scope, upgrades, and recovery

### 10.1. Test suites must match deployment configurations

Specify software build, requirement version, policies, feature flags, identity config, storage, and impacting dependencies.

If testing with one feature flag yet releasing with another configuration, results support only what was actually evaluated. Identify mandatory configurations and supported combinations.

Do not test only the main branch and assume maintenance branches or customer-serving versions already have equivalent evidence.

### 10.2. Data migrations can introduce permission regressions

Post-migration, evaluate attributes such as tenant, owner, Reader/Owner relationships, and deletion state.

A valid schema does not prove data was assigned the right permissions. Take before/after samples with allowed and prohibited cases to detect assignment drift.

If multiple client or service versions remain supported, choose compatibility combinations per impact analysis. Do not assume testing only the newest version combination suffices.

### 10.3. Rollbacks and recovery are also changes

Rolling back to a build with a known vulnerability can remove a just-fixed control. Rollback plans must account for software versions, data, configurations, and active requirements.

For SR-REC-05, a drill may need to verify:

- Services operate and data is consistent within scope.
- Permissions and tenants are not wrongly reassigned.
- Required keys and configurations restore with right permissions.
- RTO/RPO measured against agreed milestones.
- Unintentional restoration of retired features or auth mechanisms does not occur.

**RTO** is the operational recovery time objective; **RPO** is the acceptable data-loss interval expressed in time. A "backup succeeded" result does not replace recovery evidence.

No full drill is needed for every UI tweak. Changes touching backups, data, keys, permissions, or recovery procedures require analysis to choose an appropriate evaluation level.

## 11. Organizing execution in CI/CD

### 11.1. Layering by feedback time and risk level

An illustrative organization:

| Stage | Typical scope | Purpose |
| --- | --- | --- |
| During code changes | Fast component cases and impacted requirements | Early feedback on easily reproducible bugs |
| Integration | API cases and essential dependencies | Confirm components enforce controls together |
| Pre-release | Critical suite, deployment config, and impact-driven extensions | Evidence for the exact artifact and config to be used |
| Condition-appropriate evaluation | Load, multi-node, migrations, or recovery | Test scenarios needing dedicated environments and data |

This is a reference workflow design. No single schedule or case count fits every system.

Critical cases must execute early enough for results to influence release decisions. Running after changes already exposed real data does not replace prior evaluation.

### 11.2. Selecting cases by impact while keeping core protections

Can combine:

- Maintained critical suite for high-consequence paths.
- Cases directly tied to changed components.
- Cases for dependents or callers of shared components.
- Cases from bugs sharing the same root cause.
- Expanded scope when impact analysis lacks sufficient confidence.

Do not select solely by source filename. A role-mapping config change can affect many endpoints without touching any controller file.

If automated test selection does not understand a change, it should not default to selecting nothing. Rules for handling and scope review are needed.

### 11.3. Binding results to the exact artifact

Results must link to:

- Evaluated software build or artifact identifier.
- Configuration and policy versions.
- Requirement matrix and test-suite versions.
- Environment and key test data.
- Run parameters and skipped parts.
- Outcomes alongside supporting artifacts.

If a rebuild produces a different artifact or deployment config changes, determine how far old evidence remains applicable. Do not rely solely on a "green build" label lacking clarity on the evaluated target.

### 11.4. Blocking criteria and exceptions

Blocking criteria should rest on requirements, impact, and organizational risk management processes. For instance, one case confirming cross-tenant data exposure must not be masked by hundreds of other passing cases.

If an exception is needed, record unmet requirements, scope, risks, limiting conditions, approving authority, and review deadline. An exception decision does not turn a failed case into a passing one.

For blocked or unrun cases, state missing evidence clearly and how it is handled before relying on results for release.

## 12. Handling flaky tests and anomalous results

**Flaky test** commonly refers to a case producing inconsistent outcomes under seemingly unchanged conditions. Investigate root causes rather than dismissing all intermittent failures as test bugs.

### 12.1. Classifying before deciding

| Root-cause group | Example | Handling direction |
| --- | --- | --- |
| Unstable product behavior | One node uses stale permissions, race in checks | Record product finding and reproduce under control |
| Poor fixtures or isolation | Another case alters permissions or deletes data | Fix setup and isolate state |
| Wrong observation timing | Audit has not finished pipeline yet | Define completion boundary and wait properly |
| Environment error | Test IdP down, storage unavailable | Record blocked status or environment error |
| Outdated expectations | Requirement validly changed yet test not updated | Check baseline and update with traceability |
| Over-coupled tests | Snapshots differ on unrelated timestamps | Keep meaningful assertions, normalize appropriate parts |

A bug occurring on only one node or one specific request ordering can still be a real security bug.

### 12.2. Retries must not erase failure traces

Reruns can aid diagnosis, yet reports must retain failed attempts and accompanying conditions.

For violations such as reading another tenant's data, a single observation carries weight. Do not flip the conclusion to pass merely because the subsequent run did not reproduce it.

If using retries when waiting for valid dependencies, clearly distinguish waiting for allowed conditions from ignoring a violation that already appeared.

### 12.3. Quarantine requires an accountable owner

Temporarily isolating noisy cases from a pipeline can be an operational choice, yet must clarify:

- Which requirement loses automated evidence.
- Root cause or hypothesis under investigation.
- Owner and review deadline.
- Substitute evidence if needed.
- Impact on release criteria.

A disabled case must not count as passing. For critical controls, address evidence gaps by risk rather than leaving cases quarantined indefinitely.

## 13. Maintaining regression suites when requirements change

### 13.1. Not every old behavior must be preserved

If a requirement changes by valid decision, cases expecting old behavior may fail without being product bugs.

Determine:

1. Within which scope does the new requirement take effect?
2. How are objectives and risks protected?
3. Which cases need updated expectations, and which remain?
4. Which evidence needs regeneration?
5. Do still-supported older versions have different baselines?

Do not adjust expectations merely because the current implementation returns a different outcome. First confirm the change is an approved intent, not a regression being legitimized.

### 13.2. Retiring requirements and remaining tests

When a requirement retires under control:

- Stop running cases that check only behavior genuinely no longer applicable in that scope.
- Retain historical links and results of old baselines per policy.
- Migrate appropriate cases to successor requirements.
- Keep needed checks preventing old paths from being re-enabled uncontrollably.
- Maintain cases on versions or customer cohorts where still applicable.

For instance, retiring local password resets may remove some old token cases from the new baseline's obligations. Still, verify old APIs do not perform resets and successor identity-recovery mechanisms meet requirements.

### 13.3. Justified deduplication

Duplicate cases can be merged to cut runtime, yet preserve dimensions capable of changing security decisions.

Two cases both returning 403 are not necessarily duplicates if one evaluates horizontal permissions and the other cross-tenant access. Two cases at function and API tiers can also guard against different integration bugs.

Record rationale when removing or replacing cases, along with requirements and scope still supported by other cases.

## 14. Regression reports usable for decision-making

### 14.1. Distinguishing result statuses

| Status | Meaning |
| --- | --- |
| Pass | Test conditions valid and outcomes meet expectations |
| Fail | Observation fails to satisfy requirement or criterion |
| Blocked | Unable to complete evaluation due to conditions or dependencies |
| Not run | In-scope case not yet executed |
| Not applicable | Justified per baseline and scope, explicitly recorded |

Labels are an illustrative report organization. Do not convert environment errors, timeouts, or skipped cases into passes.

### 14.2. What does a concise report need?

~~~text
Change:
Optimized contract-reading path with cache.

Evaluated target:
Artifact and deployment configuration identified in the run record.

Related requirements:
SR-TENANT-02, related object-permission and audit requirements.

Scope:
Cache hit/miss, authorized users, cross-tenant users,
same-tenant users lacking permission link, shared file download path.

Results:
List counts of passed, failed, blocked, and not-run cases.
Maintain links to each case alongside fixture versions.

Findings:
Cross-tenant request received contents on cache hit,
if that scenario was observed.

Limitations:
Note multi-node configs or export paths not yet evaluated, if any.

Actions:
Fix mechanism, retest, and expand per root cause;
assign owner for missing evidence parts.
~~~

The template lacks real metrics because this is lesson content. In a decision-making report, values, outcomes, and references must be filled completely.

### 14.3. Reading numbers alongside coverage

Suppose 12 cases fall in mandatory scope: 9 passed, 1 failed, 1 blocked, and 1 not run. Reports must keep all four groups distinct, not collapse into "mostly passing."

Track:

- Coverage of requirements and critical paths.
- Past security bugs with matching regression cases.
- Bugs recurring despite existing cases.
- Detection and remediation times per team needs.
- Counts of flaky, quarantined, or unowned cases.
- Runtime and parts of scope frequently skipped.

Pass rates and code coverage do not by themselves prove the system has no remaining vulnerabilities. They must be read alongside oracle accuracy, test conditions, and uncovered risks.

## 15. Mistakes that destroy regression suite value

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Keeping only happy-path cases | Misses unauthorized usage paths | Combine positive and negative cases per requirements |
| Rerunning only formerly buggy cases | Misses spillover impacts on other paths | Use root-cause and dependency analysis |
| Treating any HTTP error as passing | Validation or routing errors hide missing controls | Use valid requests, valid fixtures, and specific contracts |
| Mocking away the just-changed mechanism | Test suite never touches the part needing protection | Keep integration cases executing relevant controls |
| Reading only responses | Misses unauthorized data changes or jobs | Observe states and effects per requirements |
| Sharing caches or data between cases | Results depend on execution order | Explicit fixtures and isolation mechanisms |
| Retrying until green | Masks intermittent violations | Keep failures and investigate root causes |
| Updating snapshots immediately to match new output | Legitimizes leaked fields or changed permissions | Cross-check requirements before updating expectations |
| Selecting tests solely by modified files | Misses configs and indirect dependencies | Trace by controls and data flows |
| Not binding reports to artifacts | Unknown which build results apply to | Store software, config, and test-suite identifiers |
| Deleting cases because requirements are hard to meet | Loses evidence of real risks | Handle requirements or exceptions via proper process |
| Not maintaining the suite | Cases become stale, slow, and ignored | Assign owners, change history, and impact-based reviews |

## 16. Readiness criteria for a security regression suite

These are checks on design and evidence management, not certification of an absolutely secure system.

- [ ] Critical cases link to requirements and policy versions.
- [ ] Changes are analyzed across code, configs, data, and dependencies.
- [ ] Fix-confirmation cases and regression cases exist for impacted areas.
- [ ] Past bugs have clear repro conditions and protection outcomes.
- [ ] Oracles derive from requirements rather than copying implementation logic.
- [ ] Both allowed and prohibited cases exist.
- [ ] Data, identities, and states before testing are appropriate.
- [ ] Business effects are observed when responses alone are insufficient.
- [ ] Timing and asynchronous cases have clear milestones, limits, and wait strategies.
- [ ] Caches, parallel execution, and fixtures do not cross-contaminate results.
- [ ] Integration tiers or environments match the controls being changed.
- [ ] Recovery, migrations, or multiple versions are considered when impacted.
- [ ] Failure outcomes and retries remain transparent.
- [ ] Blocked, unrun, or quarantined cases have assigned owners.
- [ ] Requirement changes and retirements update traceability.
- [ ] Reports accurately identify artifacts, configurations, and evidence scope.
- [ ] Unevaluated parts are presented before relying on results for decisions.

## 17. References

- [ISTQB CTFL Syllabus v4.0.1](https://istqb.org/wp-content/uploads/2024/11/ISTQB_CTFL_Syllabus_v4.0.1.pdf): section 2.2.3 on confirmation testing and regression testing.
- [OWASP SAMM — Requirements-driven Testing](https://owaspsamm.org/model/verification/requirements-driven-testing/): requirement-driven control testing and building regression suites.
- [OWASP SAMM — Control Verification](https://owaspsamm.org/model/verification/requirements-driven-testing/stream-a/): control verification and automating regression cases for fixed bugs.
- [NIST SP 800-218 — SSDF Version 1.1](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf): practice RV.3 on root causes, similar weaknesses, and reducing recurrence.
