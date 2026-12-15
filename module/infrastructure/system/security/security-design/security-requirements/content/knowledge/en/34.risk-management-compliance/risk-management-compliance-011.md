# Evidence collection: gathering evidence for security requirements

## 1. Which question does evidence answer?

In risk management and compliance, a security requirement needs an answer to: **On what basis do we conclude the system satisfies the requirement, within which scope, and at which time?**

Evidence collection is the process of identifying, gathering, and managing evidence to support a verifiable conclusion. For security requirements specification, preserve a clear chain:

**Risk → requirement → control → verification method → evidence → conclusion and treatment decision.**

For example, "protect customer data" does not tell what to collect. Written as "the export download API permits only users with proper rights in the right tenant to access objects," developers can identify test scenarios, expected outputs, and records to keep.

This lesson focuses on evidence supporting security requirements in the development life cycle. Post-incident evidence collection may demand specialized forensic procedures; ordinary test evidence packages do not automatically cover all needs of that work.

After this lesson, learners can:

- Plan evidence from a measurable requirement and concrete risk.
- Separate descriptive docs, observed results, and evidence-backed conclusions.
- Design records linking to versions, environments, timestamps, and accountable owners.
- Protect data during collection, storage, and evidence sharing.
- Handle missing, stale, or failing results while preserving decision history.

## 2. Distinguishing artifacts, evidence, and conclusions

An artifact is a product or trace created during work: design docs, config files, test reports, logs, change logs, or sign-off tickets.

An artifact becomes useful evidence when linked to a claim needing proof and carrying enough context for evaluation.

| Component | Example | Value and limitations |
| --- | --- | --- |
| Requirement | Only users with `customer.export` may create exports for their tenant | States required behavior; does not prove implementation |
| Design artifact | Diagram of authorization enforcement points | Explains intended implementation; does not prove running system matches |
| Test artifact | Report attempting to download another tenant's export | Shows one run; needs build, environment, data, and assertions |
| Contextualized evidence | Above report bound to requirement ID, test case, version, and object-state checks | Supports assessing behavior within that run's scope |
| Conclusion | Tested build denied listed cross-tenant cases | Asserts only what was observed; misses uncovered paths |
| Risk decision | Permit release when acceptance criteria pass, or accept time-bound exception | Requires authorized role; never inferred from a green report alone |

A passing pipeline proves only the tasks that pipeline actually ran and the assertions it actually checked. If the pipeline skips direct file-download paths, a green run does not prove that path enforces permissions.

Similarly, a screenshot showing "Enable encryption" checked supports recognizing displayed config at capture time. It does not conclude every data copy, backup, and transit hop is encrypted.

## 3. Starting from requirements and risks

### 3.1. Writing verifiable claims

A requirement well-suited for evidence collection clarifies:

1. **Targets and scope:** which APIs, data, environments, tenants, or roles.
2. **Conditions:** which actions, session states, and assumptions.
3. **Required behavior:** what to allow, deny, log, delete, or restore.
4. **Thresholds:** meaningful durations, volumes, rates, or pass criteria.
5. **Verification method:** where to observe and which criteria determine passing.

Example:

> SEC-EXP-01: When an authenticated user in tenant B requests downloading an export belonging to tenant A, the service must deny the request and return no export content, even if the user holds export permissions in tenant B.

This statement clearly specifies targets, conditions, and behavior. Evidence must include info on both tenants, user permissions, export ownership, and response assertions. If responses return an error code yet still carry sensitive data, tests must fail.

If the organization also requires concealing object existence, specify and verify that response behavior separately. Never assume one specific HTTP code is mandatory policy across all systems.

### 3.2. Matching evidence rigor to risk

Investment in evidence depends on risk impact and likelihood, change scope, and decisions to be made.

- For low-sensitivity features, a traceable test report plus change approval may fit internal needs.
- For bulk customer-data downloads, inspect alternate paths, server-side authorization, deployment config, and suitable operational observability.
- For critical data recovery, pair "backup succeeded" alerts with restore tests and post-restore data checks.

This scales assurance by risk. It creates no absolute guarantees and does not replace external assessor criteria or organizational obligations.

### 3.3. Point-in-time vs. period-of-time claims

Requirements can assert state at an instant or activity over an interval:

| Claim to substantiate | Example suitable evidence |
| --- | --- |
| Policy designed and approved | Policy version, approver, scope, effective date |
| Candidate build satisfies authorization scenarios | Test results bound to that build and executed scenario list |
| Deployed config aligns | Effective config snapshot, environment ID, capture time |
| Periodic permission reviews occurred in window | Periodic review logs, account scope, finding handling |
| Recovery procedure meets chosen targets | Drill records, measured timestamps, recovered data state, acceptance criteria |

A valid config at period end does not prove it held throughout the period. When sampling, state the population, selection method, unsampled items, and conclusion limits.

## 4. Planning evidence before implementation

Evidence plans belong inside requirement refinement and acceptance criteria. Waiting until right before assessment leaves teams missing source data, unsure which version was tested, or pulling logs packed with unnecessary sensitive info.

Each plan item should capture:

| Field | Question to answer |
| --- | --- |
| Evidence ID | How is evidence uniquely identified for stable traceability? |
| Risk ID and Requirement ID | Which risk and requirement does it serve? |
| Claim to verify | Precisely what must be proven? |
| Source | Which CI, service, config store, identity system, or approval record? |
| Method | Testing, config extraction, observation, drill, or review? |
| Scope | Which versions, environments, tenants, paths, period, samples? |
| Pass criteria | Which assertions, measurements, or acceptance conditions? |
| Accountable roles | Who collects, reviews, and decides when gaps appear? |
| Timing and refresh conditions | When collected, and what changes require re-collection? |
| Classification and access | Which sensitive data resides in records; who may view or export? |
| Retention and disposal | How long retained per policy; when disposable? |
| Limitations | Which data or behaviors went unobserved? |

No single retention period or refresh cycle fits all systems. Choose values from verification needs, risk, and confirmed policies or obligations for that scope.

Include event-driven refresh triggers, such as:

- Changes to authorization logic, auth middleware, or tenant resolution.
- Changes to download paths, storage configs, key policies, or deployment pipelines.
- Dependency changes affecting controls under proof.
- Incidents, test failures, config drift, or observability gaps.

Even a recently dated report can be invalid if generated before a major change.

## 5. Running example: customer data export in a multi-tenant system

### 5.1. Context and threat model

A service lets authorized staff create and download customer-data exports for their company. Each company is a tenant.

Considered risk scenarios:

- An authorized tenant B user guesses tenant A's export ID.
- A background job accepts a valid request yet queries wrong-tenant data.
- A user whose permissions were revoked keeps downloading via old links.
- Operational logs expose tokens or customer content.
- The team cannot trace who downloaded exports within specified monitoring scope.

Download paths may route through APIs or separate file-serving grant mechanisms. Evidence plans must list real paths; testing one path and concluding for all lacks basis.

### 5.2. Traceability matrix

Thresholds below are illustrative assumptions for this system, not universal mandatory standards.

| Risk | Security requirement | Intended evidence | Verification criteria |
| --- | --- | --- | --- |
| Cross-tenant access | SEC-EXP-01: allow export downloads only for right tenant and permission | Tests for valid owner, same-tenant unprivileged, cross-tenant; related config snapshot | Valid cases get expected data; forbidden cases receive no content |
| Cross-tenant mixing in background jobs | SEC-EXP-02: every export row belongs to authorized request's tenant | Integration tests with synthetic datasets carrying tenant markers | Output holds exact expected records, zero markers from other tenants |
| Downloads continue post-revocation | SEC-EXP-03: all listed download paths deny new requests within 60s max after permission system confirms revocation | Per-path tests recording revocation time, request time, response | Post-threshold new requests denied; measurements have bounded error |
| Logs leak secrets | SEC-LOG-01: in-scope log sources omit access tokens or export contents | Logging config, synthetic-marker tests, searches across listed sources | Expected events present; zero prohibited markers found in test scope |
| Missing traceability | SEC-AUD-01: create, download, and download-denial emit events with actor, tenant, action, object, outcome, correlation ID | Event-triggering scenarios and corresponding audit records | Every action in scenario has matching event linked by correlation ID |

For SEC-EXP-03, specify handling for download streams started prior to revocation separately. The table rule covers new download requests only; never infer the system cuts active transfers automatically.

If an issued download link remains valid past 60 seconds and the download mechanism skips re-checking permissions, evidence reveals the design fails the requirement. Fix the design, adjust the requirement via approval flows, or manage an exception—never ignore that path.

For timing measurements, prefer monotonic clocks within the test runner to measure intervals. When correlating timestamps across systems, account for clock skew and error bounds. Measurements barely under the cap with uncontrolled skew do not prove passing.

### 5.3. Behavioral test criteria

```gherkin
Feature: Customer export download authorization

  Scenario: User authorized in another tenant cannot download export
    Given export EXP-A belongs to tenant A
    And authenticated user USER-B belongs to tenant B
    And USER-B holds customer.export permission in tenant B
    When USER-B requests to download EXP-A
    Then the request is denied per API contract
    And the response contains no export content
    And a download-denial audit event links to that request

  Scenario: Background job preserves tenant scope
    Given synthetic data of tenant A and tenant B carry distinct markers
    And a user authorized to export tenant A data
    When the export job completes
    Then the export holds the exact expected tenant A records
    And the export contains zero tenant B markers
```

These scenarios are behavioral specs, not proof tests have run. Once automated into runnable tests, reports must save assertion outcomes, suite IDs, and real run statuses. Skipped or unrun tests must be noted clearly.

## 6. Collection and assessment process

### Step 1: Lock scope and versions

Record requirement IDs, build ID or artifact digest, environment, relevant configs, access paths, and test datasets. If test environments differ from live operations, note differences able to sway conclusions.

Testing in staging evidences staging and the tested artifact. To support release decisions, verify that artifact's link to the deployed one and review configs unique to target environments.

### Step 2: Prepare observability

Set up correlation IDs, synthetic data, test accounts, and minimal collection permissions. Confirm log sources and read rights upfront so tests do not run only to find logs dropped or unlinkable.

Do not turn on full request/response or token logging just for "more evidence." Observation methods must obey data-protection rules.

### Step 3: Collect raw data with context

Capture test outcomes, effective configs, and related events. Keep failures, infra errors, and skipped tests too. Separate collector faults from control failures.

Collection timestamp and event-occurrence timestamp differ. A record exported today may describe an event from earlier.

### Step 4: Inspect collection package quality

Before concluding, verify:

- Are files readable, complete, and tied to right requirement IDs?
- Do reports match locked versions, environment, and timestamps?
- Did mandatory assertions actually run?
- Were any access paths, log sources, or failure cases missed?
- Does sensitive data need policy redaction before sharing?
- Are limitations and error margins documented for reviewer evaluation?

This checks evidence quality in the product workflow, never an excuse to turn failed runs into passes.

### Step 5: Review results and log findings

Reviewers compare evidence against pass criteria. Independence between collector and reviewer follows risk and organizational processes.

For instance, "no direct-path download logs found" may signal missing observability or missing audit controls. Never conclude right away that no downloads occurred.

### Step 6: Record conclusions and decisions

Separate verification status from risk decisions. A requirement can fail yet receive temporary acceptance by an authorized role within defined scope and timeframe. Verification status still stays failed.

### Step 7: Track changes and re-collect when needed

Link evidence packages to invalidating changes. Keep collection history to explain what changed and why later conclusions differ from earlier ones.

## 7. Choosing evidence types by what needs proving

Evidence sources complement one another. Never let one record type replace all verification.

| Requirement group | Typically needed evidence | Limitations to document |
| --- | --- | --- |
| Authentication | Approved policy, effective config, login/recovery flow tests | Identity provider config does not prove app handles sessions properly |
| Authorization | Permission matrix, allow/deny tests, resource/tenant boundary checks | Hiding UI buttons does not prove APIs deny |
| Data protection | Data classification, encryption/life-cycle configs, checks on real processing paths | Encrypting one store does not prove all copies enjoy equivalent protection |
| Logging and audit | Event specs, ingestion config, scenario-generated events, reconciliation queries | Missing events may reflect broken ingestion or wrong search scope |
| Recovery | Backup logs, restore runs, timing metrics, post-restore data checks | Backup success does not prove restore success |
| Risk management process | Findings, owners, decisions, deadlines, treatment evidence | Closing a ticket does not prove technical changes took effect |

For recovery-time requirements, evidence must note start/end measurement marks, tested services, and acceptable data state. Starting a process does not mean users can perform critical business operations.

For compliance requirements, state which internal requirements map to which confirmed organizational obligations, applicability scope, and interpretation owner. Having logs or a test report does not prove full compliance with every obligation.

## 8. Quality, provenance, and integrity

### 8.1. Quality dimensions to evaluate

Useful evidence packages should be evaluated across multiple dimensions:

- **Relevant:** directly supports the claim under verification.
- **Sufficient scope:** covers access paths, failure conditions, and samples needed to conclude.
- **Timely:** matches evaluated versions and timeframe.
- **Clear provenance:** names source, collecting user/service identity, method, and transformations.
- **Integrity:** detects post-collection edits and controls edits or replacements.
- **Interpretable:** reviewers understand results, criteria, units, and limits.
- **Re-verifiable:** holds enough info to repeat tests or cross-check conclusions when permitted.

Some operational observations cannot replay identical events. Retain query definitions, data sources, time windows, and sampling methods so others can verify reasoning.

### 8.2. What do hashes protect?

Hashes like SHA-256 detect file modifications relative to a trusted reference. Hashes do not prove file content tells the truth, who created it, or that collection covered full scope.

If someone can alter both file and hash manifest tracelessly, storing hashes next to files provides weak tamper resistance. Depending on risk, combine:

- Repositories with access control and version history.
- Access, write, and replacement logs.
- Signed manifests or confirmation by trusted systems.
- Immutability mechanisms or retention policies matching needs.

Signatures verify signer identity and integrity only when keys, identities, and verification workflows are properly governed. They cannot turn a flawed test into a valid one.

### 8.3. Recording evidence handling

If files are exported, filtered, redacted, or transferred, log steps impacting evaluation:

| Event | Info to store |
| --- | --- |
| Collection | Source, collecting identity, timestamp, method, scope |
| Transformation | Tool or redaction rules, stripped fields, executor, input/output lineage |
| Transfer | Recipient, timestamp, access justification |
| Review | Reviewer, criteria, conclusion, limitations |
| Disposal or expiration | Reason, scope, confirmation per policy |

Detail must match risk. Avoid turning routine tests into heavy forensic workflows; also never assume routine records suffice for situations demanding dedicated forensic handling.

## 9. Packaging traceable evidence

An evidence package can hold a manifest, test reports, appropriately sanitized configs, audit events, and review conclusions.

The layout below is an example organization scheme:

```text
evidence/EV-EXP-2026-0042/
  manifest.yml
  reports/export-authorization.xml
  reports/export-tenant-isolation.json
  observations/audit-events-redacted.json
  configuration/export-policy-sanitized.json
  review/conclusion.md
```

Illustrative manifest example:

```yaml
evidenceId: EV-EXP-2026-0042
riskIds:
  - RISK-CROSS-TENANT-EXPORT
requirementIds:
  - SEC-EXP-01
  - SEC-EXP-02
claim: "Authorization and tenant isolation across listed export/download paths"
buildDigest: "<digest of actually tested artifact>"
configurationVersion: "<effective config version>"
environment: staging
runId: "<CI run ID>"
testSuiteVersion: "<test suite commit>"
collectorIdentity: "<collection service identity>"
collectedAt: "<UTC timestamp with timezone>"
observationWindow:
  start: "<observation start>"
  end: "<observation end>"
scope:
  paths:
    - "POST /exports"
    - "GET /exports/{id}/download"
  dataSet: "<synthetic dataset version>"
  cases:
    - "Right tenant with permission"
    - "Right tenant lacking permission"
    - "Different tenant with permission in other tenant"
artifacts:
  - path: reports/export-authorization.xml
    sha256: "<SHA-256 of exact stored file>"
  - path: observations/audit-events-redacted.json
    sha256: "<SHA-256 of stored redacted version>"
transformations:
  - artifact: observations/audit-events-redacted.json
    ruleVersion: "<redaction rule version>"
    removedFields:
      - "Direct identifiers unneeded for conclusion"
limitations:
  - "Does not cover separate file-download grant path if additionally deployed"
verificationResult: "<PASS, FAIL, or INCONCLUSIVE per chosen convention>"
reviewer: "<reviewing person or role>"
retentionPolicyId: "<applicable retention policy>"
```

Values in `<...>` are placeholders, not real evidence. If the real system adds a separate file-download grant path, that limitation marks a gap requiring handling before concluding all download paths are covered.

Listing file paths alone is insufficient. Files must exist, open cleanly, match the manifest, and sit under proper access control.

## 10. Protecting data inside the evidence system itself

Security evidence can contain sensitive info: internal diagrams, usernames, customer IDs, permission details, or infra configs. Evidence stores therefore need their own security requirements.

### 10.1. Minimize data at the source

Prefer synthetic data and test accounts. Collect only fields needed to prove the claim. For instance, proving an audit event links to a requirement may need only correlation IDs and appropriate actor IDs; never paste entire customer records into reports.

Never collect passwords, access tokens, refresh tokens, private keys, or config secrets to prove they are "protected." Verify configs, usage, or behavior through mechanisms that never expose secret values.

If secrets accidentally enter evidence packages, handle via incident response, including considering revocation or rotation. Redacting shared copies does not erase the fact the secret was collected or exposed.

### 10.2. Separating originals from processed copies

Redacted copies must retain enough info to understand outcomes and carry their own hashes. Never attach the original's hash to a redacted copy.

If policy demands retaining originals, restrict access and link originals to shared copies. If keeping originals is unpermitted or unnecessary, avoid creating extra copies just to "complete files"; redesign collection and note verification limits.

Redaction must not erase details deciding conclusions. For example, replacing every tenant ID with the same string prevents reviewers from verifying cross-tenant access. Use consistent mappings within allowed scope while protecting any mapping table.

### 10.3. Access control and life cycle

Evidence creation rights, sensitive record reading rights, review rights, and risk acceptance rights are separate duties. For high risk, consider separating these duties per applicable processes.

Define retention periods, extension rules, legal-hold handling, and permitted disposal. Disposal must cover in-scope copies managed by the organization per chosen policy.

## 11. Integrating with CI/CD and operations

Automated collection cuts manual toil and maintains links to software changes. A rollout pipeline can execute:

1. Read applicable requirements and test cases for the release.
2. Run tests against a uniquely identified candidate artifact.
3. Export reports with build, suite, environment, and per-assertion outcomes.
4. Check collection health, package completeness, and prohibited data.
5. Hash after permitted transformations and store packages in access-controlled repos.
6. Evaluate release criteria, log conclusions, and request decisions for exceptions.
7. Post-deploy, gather required observations of effective artifacts and configs in target environments.

Separate at least three outcomes:

- **Control test failed:** testing showed behavior fails the requirement.
- **Collection failed:** tooling failed to gather trustworthy enough evidence to conclude.
- **Test skipped:** required scenarios did not execute.

A pipeline may block releases in all three cases depending on policy, yet root causes and remedies differ. When log collectors fail, never mark audit controls passed or failed automatically; determine what was actually observed.

Do not overwrite a "latest" path as the sole identifier for evidence. Pin run IDs and versions so new runs never alter content underpinning prior decisions.

Collector privileges need limits too. Collectors should read needed data without permission to modify controls under assessment unless justified and governed.

## 12. Verification conclusions and risk decisions

A simple status convention might include:

| Verification status | Meaning |
| --- | --- |
| PASS | Evidence supports meeting criteria within documented scope |
| FAIL | Results show at least one mandatory criterion unmet |
| INCONCLUSIVE | Missing, untrusted, or insufficient measurement prevents concluding |
| NOT_APPLICABLE | Requirement does not apply to this scope with approved rationale |

This is an illustrative convention. Projects must define their own statuses and handling per status.

A useful conclusion reads:

> On build X, config Y, staging environment, and synthetic dataset Z, listed authorization scenarios for the two APIs in the manifest passed. Evidence is missing for the separate file-download path, so fulfillment across all download paths cannot yet be concluded.

This conclusion states proven scope and missing parts. Saying "the system is secure" overreaches what those files support.

If an old download path fails to revoke permissions within 60 seconds:

- Save the failed run and link it to a finding.
- Determine impact, affected users/data, and remediation owner.
- Document interim mitigations if any.
- If accepting risk, record authorized official, rationale, scope, deadline, and review triggers.
- Post-fix, collect fresh evidence while keeping links to the earlier failure.

A risk-acceptance decision does not turn failed evidence into `PASS`. It explains why the organization allows an unfulfilled state to exist under defined conditions.

## 13. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Collecting evidence only after all tests pass green | Loses finding and remediation history | Keep relevant runs and distinguish pre/post-change |
| Saving dashboard screenshots only | Hard to trace source, version, and scope | Export contextual data, run IDs, and criteria |
| Testing allowed cases only | Unobserved behavior when forbidden | Test lacking permissions, wrong tenant, revoked rights, alternate paths |
| Using old reports for new configs | Conclusions detached from current system | Assess change impact and re-collect affected parts |
| Equating missing logs with zero actions | May miss broken ingestion or bad queries | Verify sources, ingestion, timeframes, known test events |
| Collecting excessive real data | Raises leak risk and retention costs | Minimize data, use synthetic data, restrict rights |
| Writing hashes while letting anyone edit manifests | Weak tamper resistance | Protect manifests and history with proper mechanisms |
| Closing findings upon opening fix tickets | Unproven whether changes took effect | Verify deployed versions and save fresh results |
| Interpreting one passing test as full compliance | Conclusions overreach scope | Map each requirement, evidence, limits, and confirmers |

## 14. Checklist for handing off evidence packages

Before using evidence for requirement acceptance or risk decisions, check:

- [ ] Each piece of evidence traces to requirement, risk, and claim to verify.
- [ ] Pass criteria were clear before interpreting results.
- [ ] Versions, configs, environments, sources, and timestamps are recorded.
- [ ] Forbidden cases and related access paths sit in scope or are logged as gaps.
- [ ] Skipped tests, collection errors, and failed results are clearly separated.
- [ ] Samples, error margins, observation limits, and environment differences are disclosed.
- [ ] Sensitive data is minimized; processed copies carry proper provenance and hashes.
- [ ] Evidence stores have suitable access control, history, and retention policies.
- [ ] Reviewers and risk decision-makers are identified.
- [ ] Conclusions cover only supported parts; exceptions have owners and deadlines.
- [ ] Re-collection triggers exist when requirements, design, configs, or systems change.
