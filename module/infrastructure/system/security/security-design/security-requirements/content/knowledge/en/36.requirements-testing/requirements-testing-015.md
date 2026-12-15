# Verification evidence: evidence for verifying security requirements

## 1. Why must evidence be managed?

A green dashboard or a "test passed" report is not enough for others to confirm a security requirement has been met. The report might omit software versions, test only one access path, use the wrong account, or have been generated before configuration changed.

Verification evidence consists of information and artifacts collected, contextualized, and reviewed to support conclusions about a defined requirement. Their value lies in the connection among what is claimed, how it was verified, and what was actually observed.

NIST describes verification as confirming that specified requirements have been fulfilled through objective evidence. In this lesson, the focus is verifying security requirements, not verifying an individual's identity. [Source: NIST CSRC — Verification](https://csrc.nist.gov/glossary/term/verification).

In the Requirements Testing chapter of the Security Requirements module, evidence connects information security objectives and risks to architecture, test cases, outcomes, and release or operational decisions.

After this lesson, learners can:

- Identify evidence needed for each acceptance criterion.
- Distinguish observations, results, conclusions, and governance decisions.
- Bind evidence to the exact deployment, configuration, scope, and time.
- Protect provenance, integrity, and sensitive data in records.
- Assess when evidence is sufficient, still applicable, or requires re-verification.

Identifiers, lifetimes, and data structures in this lesson are internal design examples for a hypothetical system. They are not mandatory NIST schemas or sufficient conditions to certify compliance.

## 2. Separating requirements, observations, results, and decisions

Suppose the requirement is: "Users may read invoices only for organizations where they have permission."

| Component | Meaning | Example |
| --- | --- | --- |
| Requirement | What the system must guarantee | Isolate invoice read permissions across organizations |
| Acceptance criterion | Concrete condition for evaluation | User A receives no B data across listed paths |
| Method | How evidence is collected | Testing APIs, download paths, and reviewing permission config |
| Observation | Recorded facts | Request with identity A received generic error, no B data |
| Result | Comparing observations against criteria | Case T-AUTHZ-07 passed on the deployed build under test |
| Conclusion | Claim supported by evidence | Criteria within verification scope passed |
| Decision | Action under authority | Approve release, require fix, or review exception |

One "PASS" row is a result summary, not a replacement for the full basis. Approval signatures are evidence of a decision; they do not by themselves prove system behavior.

Also distinguish verification from evaluating whether requirements fit real operational needs. A system can meet a specified requirement accurately while that requirement missed an access path or failed to address the right risk. Therefore, verification evidence must be placed within the context of requirement scope.

### Reasoning connecting evidence to conclusions

A record should show:

~~~text
Claim:
  The invoice export API enforces organization-based permissions.

Evidence:
  Test identities and permissions; synthetic data; allowed and unauthorized case results;
  responses, business side effects, and relevant deployment config.

Reasoning:
  Representative cases test exact enforcement points and outcomes satisfy criteria.

Limitations:
  New file download paths or background jobs outside the scope list are not yet tested.
~~~

Do not drop limitations and inflate the conclusion into "the entire system has no authorization bugs."

## 3. Evidence sources and usage scope

NIST SP 800-53A uses assessment methods such as examining objects, interviewing, and testing to gather evidence. Choosing methods should fit the assessment objective and target object. [Source: NIST CSRC — Assessment Method](https://csrc.nist.gov/glossary/term/assessment_method).

The table below illustrates how this applies to software development:

| Evidence source | What it can support | Limitations to record |
| --- | --- | --- |
| Reviewed requirements and designs | Scope, assumptions, control locations, and criteria | Does not yet prove real implementation matches design |
| Code review | Logic examined at a revision | Does not prove the deployed artifact was built from that revision |
| Automated test results | Behavior on defined fixtures and environment | Depends on assertions, mocks, coverage, and data quality |
| Manual testing | Behavior or config needing specialist observation | Requires explicit steps, facts, and reviewer |
| Effective configuration | Real state at collection time | May change afterward; differs from desired config in repository |
| Logs and traces | Event sequences, identities, timestamps, and outcomes | Missing logs do not automatically prove an event did not occur |
| Scanner reports | Findings within executed scope and rules | Does not prove all control layers or absence of all weaknesses |
| Interviews, operational confirmations | Understanding processes, ownership, and data locations | For technical behavior, usually needs corroborating execution evidence |
| Drill reports | Recoverability in a specific scenario | Does not prove every incident type is handled |
| Approval records | Who decided, when, and on what basis | Risk-acceptance decisions do not turn unmet requirements into met |

No single artifact type always outweighs all others. Screenshots can help capture UI state, while a clearly sourced config export may fit effective-permission criteria better. Choose based on what needs proving.

## 4. Attributes of valuable evidence

A good record should be evaluated along multiple dimensions:

- **Relevant:** answers the exact criterion, not merely naming a tool or control.
- **Sufficiently scoped:** covers committed assets, access paths, roles, and timestamps.
- **Provenanced:** identifies who or which system collected it and from which object.
- **Version-accurate:** ties to matching requirements, code, artifacts, configs, and policies.
- **Inspectable / reproducible:** holds enough info to understand or repeat the method when needed.
- **Protected:** restricts tampering, unauthorized access, deletion, and out-of-purpose exposure.
- **Still applicable:** no changes have invalidated the basis of the conclusion.
- **Transparent on limits:** shows missing data, assumptions, and unevaluated parts.

"Objective" does not mean all data is right merely because a machine generated it. An automated job may run against the wrong environment or use an allow-all mock. Inspect sources, configs, and how outcomes were produced.

## 5. Specifying evidence alongside acceptance criteria

Do not wait until the end of a test cycle to ask what needs capturing or storing. When writing criteria, define the "evidence contract" upfront.

| Item | Content to align on |
| --- | --- |
| Claim to prove | Specific statement with scope and version |
| Requirement source | Requirement ID, risk, obligation, or related policy |
| Target object | Service, endpoint, data, role, environment |
| Method | Test, review, config inspection, reconciliation, or combination |
| Preconditions | Identities, permissions, data, and dependencies required |
| Expected results | Behavior, thresholds, timing, and allowed or prohibited side effects |
| Data to record | Observations sufficient to check each condition |
| Deployment identifiers | Artifact, configuration, policy, key dependencies |
| Timing | Start milestone, end milestone, timezone, and interval measurement method |
| Tooling / executor | Harness version, scanner rules, or assessor |
| Protection | Access permissions, data classes, redaction, and storage location |
| Reuse | Conditions for continuing applicability and changes forcing re-verification |
| Decision | Reviewer, status, findings, and closure conditions |

For example, a 60-second session-revocation criterion needs evidence of the revocation milestone at the authoritative source, new requests across relevant paths, server evaluation timestamps, and outcomes. Only a screenshot of a locked account does not prove old sessions lost access.

A key-management criterion may require inspecting configuration and effective permissions, unreplaceable by a screenshot of an API returning 200. Pick evidence sources matching the property to confirm.

## 6. Scenario: evidence for invoice export authorization

### 6.1. Requirement and scope

Suppose:

**SEC-AUTHZ-31 v2:** users create and download invoice exports only within organizations where they have permission; APIs, workers, and download paths must not break this constraint.

Criteria include:

- AC-31-01: user with export permission at A can create an export with exact data of A.
- AC-31-02: user A cannot create an export of B's data via the API.
- AC-31-03: worker preserves exact organization and granted dataset.
- AC-31-04: user A cannot download a file belonging to B via supported download paths.
- AC-31-05: in-scope operations have audit meeting related requirements.

Fixtures have accounts A-exporter and B-exporter with separate permissions, synthetic invoices with distinguishable values, and independent client sessions.

### 6.2. Illustrative evidence package

| ID | Content | Purpose |
| --- | --- | --- |
| E-01 | Snapshot of used requirements and criteria | Know which conditions are evaluated |
| E-02 | Artifact, deployment, configuration, and policy identifiers | Tie results to real objects |
| E-03 | Fixture descriptions, permissions, and expected data | Confirm preconditions independently of responses |
| E-04 | Valid and unauthorized API test results | Supports AC-31-01, AC-31-02 |
| E-05 | Worker observations and record set inside file | Supports AC-31-03 |
| E-06 | File download requests using test identities | Supports AC-31-04 |
| E-07 | Audit with correlation IDs and timestamps | Supports AC-31-05 |
| E-08 | Conclusions, findings, and assessment decisions | Preserve reasoning and accountability |

In this hypothetical scenario, the API rejects unauthorized requests and the worker creates the right file, yet the download path still serves file B to user A knowing the file ID. Results:

| Criterion | Result |
| --- | --- |
| AC-31-01 | PASS |
| AC-31-02 | PASS |
| AC-31-03 | PASS |
| AC-31-04 | FAIL |
| AC-31-05 | PASS on tested operations |

Do not use a "API tests PASSED" report to conclude SEC-AUTHZ-31 passed overall. Evidence E-06 directly shows one criterion failed. Conclusions must preserve the failure path, exploitation conditions in fixtures, and evaluated scope.

If E-06 has not been collected, AC-31-04 is unevaluated, not automatically PASS or FAIL. Missing evidence and evidence of violation are two different situations.

### 6.3. Separating raw data, processed copies, and summaries

An evidence package may contain:

~~~text
evidence-package/
  manifest.json
  requirement-snapshot.txt
  test-results.json
  sanitized-http-observations.txt
  effective-policy-snapshot.json
  audit-query-and-results.txt
  assessment-decision.txt
~~~

This is an illustrative structure, not mandatory files to create for every test.

Raw data may contain sensitive info, needing dedicated storage and permissions. Redacted copies serve broader reviewers; summaries support decisions or tracking. Copies must preserve provenance links so a filtered table is not mistaken for total observations.

Do not delete facts contradicting a desired conclusion. If one run FAILS then the next run PASSES, keep the link among the defect, remediation change, and re-verification run.

## 7. Manifest and mapping each conclusion

A manifest is the index of the evidence package: identifiers, scope, artifacts, traceability links, and read conditions. It aids locating and verifying data without replacing artifact contents.

The JSON example below is an illustrative internal schema, not SLSA format or a certification standard. Values like `<...>` are placeholders.

~~~json
{
  "evidencePackageId": "EV-AUTHZ-31-RUN-042",
  "requirement": {
    "id": "SEC-AUTHZ-31",
    "version": "2"
  },
  "scope": {
    "service": "billing-export",
    "environment": "verification",
    "paths": ["export-api", "export-worker", "download-api"]
  },
  "subject": {
    "sourceRevision": "<source-revision>",
    "artifactDigest": "sha256:<artifact-digest>",
    "deploymentId": "<deployment-id>",
    "effectiveConfigDigest": "sha256:<config-snapshot-digest>",
    "policyVersion": "<policy-version>"
  },
  "execution": {
    "runId": "RUN-042",
    "testSuiteRevision": "<test-suite-revision>",
    "startedAt": "<ISO-8601-timestamp>",
    "completedAt": "<ISO-8601-timestamp>"
  },
  "findings": [
    {
      "criterionId": "AC-31-04",
      "result": "FAIL",
      "evidenceRefs": ["E-03", "E-06"],
      "findingId": "F-AUTHZ-09"
    }
  ],
  "limitations": [
    "Conclusions apply only to the recorded scope and deployment"
  ]
}
~~~

A real package must map all in-scope criteria, including unevaluated outcomes. The example shows one finding solely to focus on structure.

The manifest can store references to access-restricted configurations or data rather than embedding full contents. Digests must bind to the exact referenced artifact version; if a redacted copy has different contents, it has its own digest and provenance link.

A package "full of files" where it is unclear which file supports AC-31-04 remains hard to inspect. Mapping should point to exact observation segments, records, or test cases, with enough context to avoid cherry-picking data.

## 8. Binding evidence to the exact deployed object

"Tested commit X" does not prove the running artifact was built from commit X. "Tested image release-2" is also insufficient if that tag can point to different contents.

Maintain links suited to the system:

1. Source revision used to build the artifact.
2. Specific artifact produced, usually with a content-addressed identifier.
3. Deployment actually running that artifact.
4. Configuration and policies effective during evaluation.
5. Test-suite versions, scanner rules, and dependencies relevant to conclusions.

In SLSA, provenance provides verifiable info on the origin and how an artifact was built. This type of info can support linking source to artifact; it does not by itself prove application authorization or logging requirements passed. [Source: SLSA v1.2 — Provenance](https://slsa.dev/spec/v1.2/provenance).

### Desired configuration vs effective configuration

A config file in a repository may be right while environment variables, feature flags, IdP policies, or gateway configs differ.

For criteria affected by those factors, versioned snapshots or references to effective state are needed. Collect within the verification window and control changes between snapshotting state and running tests.

You need not freeze everything in the environment. Identify components affecting the claim. For instance, when verifying session revocation, decision caching mechanisms and resource server policies may matter more than an unrelated UI config.

When evidence applies only to a test environment, state that clearly. To support deployment decisions in target environments, review relevant differences and evidence confirming required configurations were applied.

## 9. Integrity, provenance, and inspectability

### 9.1. What do digests support?

Digests like SHA-256 can help detect whether content changed compared to a trusted reference value.

Illustrative flow:

- Finalize and identify the artifact.
- Compute the digest on the exact data to be referenced.
- Record the relationship among artifact, digest, and collecting person or system.
- Protect storage of digests and artifacts per design.
- When re-checking, compute the digest and compare the right version.

If someone with file-modification rights can also alter digests and manifests without trace, comparison may fail to detect that tampering. Digests do not by themselves prove who created a file, when it was created, or that source data is accurate.

Hashes are also not a secret-hiding mechanism. Do not treat hashing an easily guessable value as grounds that sensitive data is adequately protected.

### 9.2. Signatures and verifying issuers

If using signatures or attestations, check signed contents, referenced objects, signing identity, trust roots, and corresponding acceptance policies. A valid signature under an arbitrary key is insufficient if that key does not belong to a trusted source.

Signatures help protect the link between issuer and content under established trust conditions. They do not turn a test with wrong assertions or a report run on the wrong environment into valid evidence.

Avoid claiming an evidence package "meets an assurance level" merely because it contains signatures. Assurance levels also depend on collection methods, data-creation permissions, execution environments, and issuer controls.

### 9.3. Inspectability and chain of custody

For important evidence, record who collected it, who handed it off, transformations or redactions, and storage locations of each version. When pulling or exporting from external systems, keep source identifiers and required query parameters.

Inspectability does not always mean rebuilding every byte of a running environment. Enough info is needed for reviewers to understand the method, inspect facts, and repeat an equivalent evaluation when needed.

If a source consists only of an expiring URL or continuously mutating dashboard, records can lose reviewability. Snapshots or versioning mechanisms suited to evidence requirements are needed.

## 10. Evidence for five security requirement groups

| Group | Illustrative claim | Evidence to combine | Insufficient to conclude |
| --- | --- | --- | --- |
| Authentication | All in-scope admin paths enforce auth policy | Effective policy, test sessions, valid and missing-condition cases, end-to-end outcomes | Seeing only that the account enrolled in MFA |
| Authorization | Actions restricted to right subject, resource, and org | Permission fixtures, allow and deny cases, business side effects, API/worker/download paths | Only annotations or HTTP 403 |
| Data | Data protected per required scope and mechanisms | Storage/transit configs, key mechanisms, effective permissions, behavioral checks, and related copies | Merely not seeing plaintext strings in one file |
| Logging | Mandatory events retrievable with right content and latency | Synthetic action sequences, correlation IDs, queries, outcomes, and time measurements | Only a collector heartbeat or one log screenshot |
| Recovery | System recovers data and business ops per requirements | Drill reports, data milestones, timing, post-recovery permission and feature checks | Only a backup job reporting success |

### Logging example: keep both expectations and observations

Suppose a check triggers three permission-change operations. A report listing only two received events can look valid if the list of three expected operations is not saved.

You need the set of emitted actions, correlation to events, deduplication conditions if retries exist, and latency limits. When observing only two of three events, do not use "both events have right structure" to conclude the full requirement passed.

### Recovery example: proving outcomes

With an approved RTO/RPO target, record incident milestone, milestone when service meets readiness criteria, and consistent recoverable data milestone. Include results of business checks, access permissions, and required dependencies.

Do not use backup-file modification times as sole evidence of recovered data age. If a drill excluded identity services or decryption keys, conclusions must reflect that exclusion.

## 11. Protecting data inside evidence packages

HTTP traces, logs, and screenshots can contain tokens, cookies, personal info, invoice contents, or sensitive configs. Evidence stores must be designed as handlers of valuable data, with appropriate read, write, delete, and export permissions.

Execution principles:

- Use synthetic data whenever it still proves criteria.
- Collect parts needed for conclusions; avoid dumping all data out of habit.
- Strip credentials from shared copies.
- Separate permissions on raw data from permissions on summary reports.
- Log access to or changes of important evidence.
- Apply storage protection, key management, and backups per classification.
- Control downloads and link sharing if sources contain sensitive data.

### Redaction must preserve probative value

If needing to prove person A did not receive B's data, do not redact all markers distinguishing A and B and still claim the redacted copy suffices to prove isolation.

Real names can be replaced by synthetic IDs or consistent pseudonyms, preserving necessary comparison relationships. Raw and processed copies need separate identifiers, transformation descriptions, and corresponding access permissions.

If a criterion itself tests secret leakage in logs, do not broadcast that secret to report the bug. Detailed evidence can be stored in restricted scope alongside a redacted sample representation allowing authorized reviewers to verify the finding.

### Retention and end of lifecycle

Retention periods should rest on purpose, risk, investigative needs, contracts, and applicable obligations. Do not infer a generic number of years from a standard's name or report type.

Define deletion, permission revocation, and handling of copies when purposes end. Recording "evidence was deleted per policy" differs from evidence never having existed or having proven all properties.

## 12. Is evidence still applicable or stale?

An old report may remain accurate historical evidence yet no longer suffice to support conclusions for current state. Distinguish record integrity from result applicability.

Changes that can affect validity:

| Change | Evidence parts to review |
| --- | --- |
| Editing permission-check logic | Cases and reviews involving functions, objects, properties |
| Adding APIs or download paths | Access scope, allow/deny cases, criteria mapping |
| Changing IdP or session policy | Auth, revocation, identity context, and lifetimes |
| Changing encryption or key config | Permissions, protection mechanisms, and recoverability |
| Changing collectors or audit schemas | Completeness, content, and latency of evidence |
| Changing backup strategies | Recovery scenarios, data milestones, and timing |
| Changing environments or key dependencies | Assumptions on which prior conclusions relied |
| Discovering buggy assertions or tools | Results generated by the affected evaluation part |

You do not necessarily rerun everything for every change. Analyze impact, identify which evidence still applies, and record justification for reuse.

### Example: config change without artifact change

Build R1 was verified under policy P1. Later, the artifact stays unchanged yet the gateway switches to P2, opening a new file download path.

Matching artifact digests do not mean AC-31-04 remains proven. Check whether the new policy and new access path were covered in old evidence.

Conversely, if only UI descriptive text changed without affecting control or observation paths, appropriate evidence can be reused on documented grounds. Decisions should rest on impact, not merely elapsed days.

### Separating three state dimensions

- **Evaluation outcome:** PASS, FAIL, or insufficient basis for the criterion.
- **Applicability:** still applicable, superseded, or needs re-evaluation.
- **Decision:** accept, require remediation, or permit conditionally under authority.

A prior PASS can stay historically accurate yet require re-evaluation for the present. A FAIL with an active exception remains technically FAIL; the exception record documents the governance decision and operational limits separately.

When fixing evaluation bugs or amending conclusions, create a new version or addendum linked to the old record. Do not silently alter history so all runs look green.

## 13. Process for collecting and reviewing evidence

Can be organized in nine steps:

1. **Plan:** define requirements, criteria, scope, methods, and evidence contracts.
2. **Prepare:** confirm fixtures, permissions, environments, tools, and observation points.
3. **Collect:** record planned valid, prohibited, boundary, and failure outcomes.
4. **Contextualize:** link objects, versions, policies, timestamps, and executors.
5. **Protect:** identify artifacts, control access, store raw and processed copies per purpose.
6. **Reconcile:** map each criterion to observations, checking contradictions and gaps.
7. **Conclude:** record outcomes, limits, and findings; never use decisions to alter facts.
8. **Decide:** authorized owner confirms actions and conditions to proceed.
9. **Maintain:** track changes, applicability, retention, and re-verification.

Evidence creators should supply enough basis for reviewers to understand conclusions. For critical items, organizations should choose an appropriate review independence level; do not assume one "approve" button substitutes for quality review.

### Points reviewers must confirm

- Are used criteria the right version and right scope?
- Do real objects match the manifest and deployment awaiting decision?
- Do preconditions and expected results have sufficiently clear independent sources?
- Does evidence support every part of the claim, or prove only an easy case?
- Are there contradicting facts, failed runs, or unevaluated paths?
- Did tools and environments bypass controls needing verification?
- Do redacted copies still preserve needed probative value?
- Which conditions invalidate conclusions and who monitors them?

These questions steer reviews toward conclusion quality. Do not collect extra documents just to add pages when those documents resolve no gaps.

## 14. Integrating into pipelines and release records

Pipelines can automatically generate run IDs, record revisions, capture artifact IDs, gather test results, and build evidence indexes. However, evaluation conditions must be designed from requirements; automation cannot detect missing scope on its own.

Illustrative processing flow:

~~~text
When a verification run finishes:

1. Confirm requirement, criteria set, and target object identifiers.
2. Save observations alongside outcomes for every case, including failed or skipped cases.
3. Verify referenced artifacts exist and match versions.
4. Map every mandatory criterion to corresponding evidence.
5. Keep status unevaluated if evidence is insufficient.
6. Publish a summary with safe links to the protected package.
7. Route conclusions and findings to the agreed decision process.
~~~

This is a process description, not a mandatory tool or schema to install.

NIST provides an SSDF implementation example mentioning recording approvals, denials, and exception requests for security checks within workflow systems. That approach can be used to preserve decision traces alongside verification facts. [Source: NIST NCCoE — SSDF Analysis, PO.4.2](https://pages.nist.gov/nccoe-devsecops/appendix-c.html).

### Measuring evidence coverage

Suppose 10 criteria are in the list: 6 PASS, 1 FAIL, 2 unevaluated, and 1 confirmed not applicable. With a denominator of 9 applicable criteria:

- Evaluated coverage: 7/9, roughly 77.8%.
- Proven satisfaction rate: 6/9, roughly 66.7%.
- 1 FAIL and 2 insufficiently grounded criteria exist; must be displayed explicitly.

The PASS rate among evaluated items is 6/7, roughly 85.7%, yet does not represent all 9 applicable criteria. One critical FAIL also must not be hidden behind many low-risk PASSes.

Denominators must rest on managed requirement scope, not solely executed cases. One criterion with many cases must not be counted as multiple proven requirements while other mandatory conditions remain missing.

### Release records

A decision summary should record: deployment, requirement scope, outcomes, unevaluated parts, open findings, related exceptions, applicability limits, and decision-maker.

You do not need to copy full logs into this record. Stable links, proper access permissions, and ability to locate exact supporting evidence for each conclusion are needed.

## 15. Common mistakes

| Mistake | Conclusion risk | Adjustment |
| --- | --- | --- |
| Saving only green dashboard screenshots | Unknown criteria, deployments, or missing parts | Keep indexes, detailed results, and scope |
| Recording only commits | Actual artifacts or configs may differ | Link source, artifact, deployment, and effective policy |
| Storing links to continuously changing reports | Cannot reproduce used facts | Save versioned copies or identified snapshots |
| Keeping only the final PASS run | Hides recurring failures or flaky results | Keep links across runs and reasons for re-verification |
| Using a signature as substitute for review | Wrong contents can still be signed | Check both trust roots and probative value |
| Treating digests as full provenance evidence | Unknown who created or modified files and digests | Protect manifests, publishing rights, and change traces |
| Using only scanner reports | Misses business logic and architecture boundaries | Combine methods per criteria |
| Redacting all context in sanitized copies | Reviewers cannot compare subjects and data | Keep needed comparison links using safe identifiers |
| Marking unexecuted parts as PASS | False security reporting | Separate unevaluated results and applicability conditions |
| Reusing old evidence solely because days have not elapsed | Ignores changes affecting conclusions | Analyze impact and check versions |
| Turning FAIL into PASS because an exception exists | Loses technical truth and governance basis | Keep evidence, results, and decisions separate |
| Storing tokens in broadly shared traces | Evidence package becomes an unauthorized access source | Minimize data and restrict access by purpose |

## 16. Practice: building an evidence package

For the invoice export feature, pick one authorization requirement and one audit requirement. Define acceptance criteria, fixtures, access paths, deployment, and measurement conditions.

Design a manifest, map each criterion to evidence sources, separate raw data from shared copies, and state exact conclusions that can be drawn. Then consider three changes: opening a new file download path, changing gateway policy, and discovering a bug in an old assertion.

The evidence package must show which conclusions are affected, which evidence retains historical value, which parts must be re-collected, and who decides next actions.

Verification evidence is valuable when others can check why a conclusion was drawn, on which object, and within what limits. A sound record keeps requirements, facts, reasoning, and accountability clear while protecting the very information used to prove security.
