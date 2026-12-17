# Storing Test Results and Rerunning When Protective Configurations Change

In the **DEVSECOPS_PIPELINE_SECURITY** module, verifying security controls does not end when a job returns `success`. Test results are meaningful only when you know precisely which configuration was tested, which test suite ran, which environment was used, and whether the evidence still matches current state. A test suite that previously passed can become outdated after branch protections, workflow permissions, runner images, identity federation, secret policies, scanner rules, or deployment approvals change.

Pipelines must store verification results alongside configuration fingerprints and impactful dependencies. Whenever protective configurations change, the system must determine which tests are affected and rerun them before relying on results to publish or deploy. If impact scope cannot be determined reliably, rerun the entire relevant verification suite. Never reuse stale passing results merely because the branch, workflow name, or artifact version matches.

The goal is building a traceable chain of evidence: configuration tested, tests executed, observed outcomes, gate decisions, and configuration used at deployment. This exposes control drift, stops stale result reuse, and proves release decisions rest on current protective posture.

## Learning Objectives

After completing this lesson, learners can:

- Identify which protective configuration components affect CI/CD verification results.
- Store test results alongside versions, fingerprints, and snapshots of tested configurations.
- Distinguish test results, evidence completeness, and current control state.
- Determine which changes invalidate historical verification results.
- Design mappings from control/configuration changes to test suites requiring reruns.
- Choose targeted reruns vs. full reruns based on impact and confidence level.
- Prevent caches or stale passing statuses from applying to updated configurations.
- Protect integrity, access permissions, retention, and auditing of test evidence.
- Revalidate configurations prior to deployment to avoid race conditions and TOCTOU.

## 1. Why Must Test Results Bind to Configurations?

A security test proves observed behavior only under specific conditions. For instance, a test confirming pull requests cannot fetch production secrets is meaningful only for the recorded workflow permissions, identity trust policy, runner, and secret access policy. If any component changes, old results may no longer reflect current risk.

Common examples:

- Branch protection drops a required check; previous tests no longer prove the gate remains mandatory.
- Workflow permissions widen from `read` to `write`; old tests never checked the new privileges.
- OIDC trust policies add broader subject patterns; new workflows might obtain credentials uncovered by prior tests.
- Runner images alter tools, shells, certificate stores, or network routes.
- Secret policies change paths, roles, or access conditions.
- Scanner rules/databases update, changing how findings are detected.
- Artifact registries change write permissions, retention, or immutable tag settings.
- Signing policies alter trusted issuers or keys.
- Deployment environments reduce approval requirements.
- New policy exceptions alter gate outcomes.

Storing only `PASS` and a timestamp leaves pipelines blind to which configuration was validated. When configs drift, systems may continue honoring stale passes, creating false assurance.

## 2. Defining the Scope of Protective Configurations

Before designing storage and reruns, catalog configurations affecting trust boundaries, privileges, security gates, and deployments.

| Configuration group | Tracked components | Example impactful changes |
|---|---|---|
| Source governance | Branch/tag protection, `CODEOWNERS`, required reviews, merge policy | Dropping reviewers, changing required checks, permitting force pushes. |
| Workflow | Workflow files, reusable workflows, action versions, triggers, conditions | Changing job dependencies, expressions, actions, or execution conditions. |
| Permissions | Job/workflow token scopes, repository/app permissions | Adding write privileges, package admin, or deployment permissions. |
| Identity federation | Issuer, audience, subject conditions, trust relationships | Expanding repositories/refs/workflows allowed to assume cloud roles. |
| Runner | Runner images, groups, labels, agent versions, network egress | Switching to runners with different privileges or network access. |
| Secret management | Secret paths, policies, roles, lease TTLs, rotation settings | Opening secret read access or extending credential lifetimes. |
| Build/dependencies | Toolchains, lockfiles, build images, package sources, cache policies | Changing compilers, dependencies, or package sources. |
| Artifact registry | Namespace permissions, immutable tags, retention, replication | Allowing overwrites, deletes, or publishes from different producers. |
| Signing/provenance | Signer identities, key policies, attestation requirements | Changing trusted issuers, keys, subjects, or verification policies. |
| Security scanning | Scanner versions, rules, databases, profiles, thresholds | Altering severity gates, coverage, or rulesets. |
| Deployment | Environment protections, approver sets, target mappings, concurrency | Reducing approvals or expanding targets. |
| Security policy | Policy bundles, exceptions, deny rules, admission policies | Changing allow/deny decisions or exception scopes. |
| Network/control plane | Firewalls, proxies, DNS, TLS trust, API endpoints | Altering paths to registries, secret managers, or cloud APIs. |
| Test harness | Test code, fixtures, validators, schemas, assertions | Changing how tests observe or judge controls. |

Do not track only files inside the repository. Branch protections, organization policies, runner groups, identity providers, registry permissions, and deployment environments are often configured outside Git. Capture snapshots from authoritative APIs/control planes wherever feasible.

## 3. Distinguishing Test Results from Current Control State

Test results are evidence of an execution run. Control state is the configuration currently active on the target system. These two facts are related yet distinct.

For example, a test confirms a workflow token held only read access when executed. Later, a repository administrator switches default permissions to write. The test record still reads `PASS` for the old fingerprint; it does not prove the current control remains valid.

Track separately:

- **Test result:** `pass`, `fail`, `skipped`, `inconclusive`, or `error`.
- **Evidence state:** `complete`, `partial`, `unavailable`, or `invalid`.
- **Configuration state:** current fingerprint, snapshot time, and authoritative source.
- **Freshness state:** `current`, `stale`, `expired`, or `unknown`.
- **Gate decision:** `allow`, `deny`, `hold`, or `require-rerun`.

Never collapse these states into one boolean. A test might `PASS` while evidence uploads are missing; or `PASS` with complete evidence while the active fingerprint already shifted. Neither case qualifies for reusing old results during deployment.

## 4. Designing Test Evidence Records

Every verification run must generate a record traceable and independently verifiable.

Recommended fields:

- Unique evidence ID and schema version.
- Tested control ID or control group.
- Test suite ID, version, commit, and test case IDs.
- Per-test outcomes and aggregate outcome.
- Configuration snapshot ID, canonical fingerprint, and capture timestamp.
- Configuration source: repository commit, control-plane API, or policy registry.
- Workflow/run/attempt/job IDs and trigger type.
- Runner identity, runner image digest, and toolchain versions.
- Target/environment ID and environment tier.
- Source commit, artifact digest, or deployment plan digest if applicable.
- Dependency/rule database versions influencing outcomes.
- Start/end timestamps, event time, and collector ingest time.
- Log/report/attestation references with checksums.
- Evidence completeness and rationale if partial.
- Policy version, gate decision, and reason code.
- Signer/collector identity and signature reference.

Never store secret values, tokens, or private keys in records. Reference secret IDs/versions and workload identity metadata when correlating events. Where reports hold sensitive data, store them in restricted repositories with appropriate access policies and place only references in the evidence index.

## 5. Configuration Snapshots and Fingerprints

Fingerprints determine whether test results apply to the active configuration. Never hash just a single workflow file because critical controls reside outside repositories.

A configuration snapshot may include:

- Workflow definitions and reusable workflow revisions.
- Action/plugin commit references.
- Effective workflow/job permissions.
- Branch protection and required check settings.
- Runner groups, image digests, agent/tool versions.
- Identity trust policies and relevant issuer/audience/subject rules.
- Secret access policies and lease configurations.
- Scanner rules/databases/profiles.
- Artifact registry permissions and immutability settings.
- Signing/attestation verification policies.
- Deployment environment approval settings.
- Policy bundles, exception references, and expiries.
- Relevant network/TLS trust configurations.

Fingerprinting procedure:

1. Fetch configurations from authoritative sources.
2. Normalize representations per defined schema/version.
3. Exclude volatile non-semantic fields such as request timestamps or display ordering where proven safe.
4. Retain every field affecting control decisions or behavior.
5. Serialize in canonical format.
6. Compute a digest over the normalized snapshot.
7. Store snapshot, digest, source references, and capture timestamp.
8. Sign manifests or write into integrity-protected evidence stores.

Never arbitrarily omit fields from fingerprints simply to cut rerun volume. If a field has zero effect on controls, document the rationale and canonicalization rule version. Updating canonicalization rules can itself invalidate prior fingerprints.

### File Hashes Do Not Equal Effective Configuration Hashes

A workflow file can remain unchanged while repository permissions, organization policies, or runner groups shifted. Conversely, comment or formatting edits can alter file hashes without altering semantics. Use both source digests and effective configuration snapshots; specify clearly which fingerprint each test depends on.

## 6. Linking Test Cases to Controls

Every test should declare which control it proves, input conditions, and expected evidence.

| Control ID | Objective | Suggested test case | Dependent configuration |
|---|---|---|---|
| SCM-PR-01 | Protect release branch | Unapproved PR blocked | Branch protection, reviewer rules, repository policy. |
| CI-PERM-02 | Validation job lacks write access | Token write attempt denied | Workflow/job permissions, token policy. |
| ID-FED-03 | Only trusted workflows obtain cloud roles | Wrong fork/ref denied by broker | OIDC trust policy, subject/audience, broker policy. |
| RUN-ISO-04 | Untrusted jobs cannot reuse privileged workspaces | Runner identity/workspace isolation test | Runner group, image, lifecycle, workspace policy. |
| SEC-SCAN-05 | Security gate enforces approved ruleset | Findings exceeding threshold fail gate | Scanner version, rule database, severity threshold. |
| ART-IMM-06 | Release artifacts cannot be overwritten | Pushing duplicate immutable digest/tag denied | Registry permissions, immutability settings. |
| SIGN-VER-07 | Artifacts carry valid provenance | Untrusted signer rejected | Trust store, signer policy, attestation rules. |
| DEP-APP-08 | Production requires in-scope approval | Missing approver or expired approval blocked | Environment protections, approver group, expiry policy. |

Control-to-test mappings should be managed as versioned data. When configurations change, the system identifies dependent tests programmatically instead of guessing from filenames or job names.

## 7. When Must Tests Rerun?

Rerun triggers must reflect control impact. The table below is illustrative; adapt to your actual architecture.

| Change | Minimum tests to rerun |
|---|---|
| Branch protection or required checks | PR enforcement, required statuses, bypass/admin exceptions. |
| Workflow triggers, conditions, or dependency graphs | Workflow execution, skip/bypass, untrusted event handling. |
| Workflow/job permissions | Token scope, unauthorized API actions, secret access boundaries. |
| Reusable workflow/action revisions | Workflow trust, action pinning, permission inheritance, and behavior tests. |
| OIDC trust policy | Issuer/audience/subject negative tests, role assumption boundaries. |
| Runner image/group/network | Isolation, tool integrity, filesystem, egress, and credential cleanup tests. |
| Secret access policy/lease TTL | Unauthorized read, scope, expiry, revocation, and renewal tests. |
| Scanner rules/profile/database | Rerun scans against identical subject digest and gate threshold tests. |
| Artifact registry permissions/immutability | Unauthorized push/delete/overwrite and digest retrieval tests. |
| Signer/trust store/provenance policy | Valid/invalid signers, subject binding, provenance verification. |
| Deployment approval/target mapping | Missing/expired approvals, target mismatches, bypass tests. |
| Policy bundle/exception/deny rules | Related policy unit, positive/negative, and integration tests. |
| Test harness/parser/assertions | All affected tests; reassess trustworthiness of prior evidence. |
| Unidentifiable impact | Full relevant control-verification suite. |

A single change can invalidate multiple tests. For example, changing a runner image can affect scanners, signing clients, secret helpers, shell behavior, and evidence collectors. Do not rerun only tests directly named after runners.

## 8. Distinguishing Material vs. Non-Impactful Changes

Not every byte change requires rerunning the entire suite. However, skipping reruns must rest on verifiable, auditable semantic analysis.

Classification:

- **Material change:** capable of altering privileges, trust, execution, security decisions, evidence, or targets. Requires invalidating dependent tests.
- **Non-material change:** alters only content proven not to affect behavior/controls, such as comments or formatting in files unused as inputs. Results may persist if canonicalization rules and dependency mappings support it.
- **Unknown change:** insufficient data to determine impact. Mark freshness `unknown` and execute a full suite run.

Never declare a change non-material merely because the diff is small. A single character inside a permission condition, subject pattern, or required-check name can drastically alter security posture.

## 9. Building a Dependency Graph for Test Invalidation

Control-to-test mappings should capture dependencies across configurations, execution components, test cases, and gate decisions.

~~~mermaid
flowchart TD
  A[OIDC trust policy] --> B[Workload identity broker]
  C[Workflow revision] --> B
  D[Runner image] --> E[Deployment job]
  B --> E
  F[Approval policy] --> E
  G[Artifact provenance policy] --> H[Release gate]
  E --> I[Deployment control tests]
  H --> J[Release verification tests]
~~~

If the OIDC trust policy changes, rerun tests covering identity issuance, broker authorization, and deployment jobs. Unrelated UI formatting tests need not rerun. Yet if the mapping is incomplete or shared dependencies remain unmodeled, select the full suite.

Graphs need owners and versions. Whenever adding a new control or test, update mappings in the same change to prevent invalidation blind spots.

## 10. Choosing Targeted Rerun vs. Full Rerun

Targeted reruns save time when impact is precisely bounded. Full reruns reduce risk of missing dependencies when changes are broad or unclear.

Choose targeted reruns when:

- New snapshots pinpoint exact changed fields/resources.
- Dependency graph is complete and versioned.
- Directly and indirectly dependent test cases are enumerated.
- Runners/toolchains and test harnesses are unaffected unexpectedly.
- Skipped tests have evidence proving their dependencies stayed unchanged.

Choose full reruns when:

- Control plane configurations cannot be fully snapshotted.
- Runner images, test harnesses, policy engines, or canonicalization rules changed.
- A shared dependency across multiple controls changed.
- Unexplained drift occurred or evidence is missing.
- Dependency graph is incomplete or untrusted.
- An incident, suspected compromise, or exception change just happened.

Document the rationale for chosen rerun scope. Never use targeted reruns as a tactic to skip failing tests.

## 11. Never Reuse Stale Results from Caches

Caching accelerates pipelines yet must never sever the link between test results and the tested configuration.

A cache key for control verification must include at minimum:

- Test suite ID/version and test case set.
- Relevant configuration fingerprint.
- Control/policy bundle version.
- Runner image/toolchain digest if impactful.
- Target/environment identity.
- Artifact/source digest if tests depend on subjects.
- Relevant scanner/rule/database versions.
- Schema/canonicalization version.

Never use branch name, job name, or static keys as sole cache keys. Never fetch the latest successful result without inspecting fingerprint and freshness. A cache hit only confirms data was found; consumers must still verify record signatures, completeness, and configuration fingerprints.

### TTL Is Only a Supplementary Layer

A result becomes stale immediately upon a material change even if generated minutes ago. Conversely, results may stay valid longer if configs remain unchanged and policy permits. Use fingerprints as the primary condition; TTL serves only as an additional max-age cap, never replacing change-driven invalidation.

## 12. Pre-Test and Post-Test Verification Procedure

To catch configuration changes happening mid-run, capture snapshots before tests and re-verify after tests.

Procedure:

1. Resolve exact source, workflow, artifact, and target.
2. Collect configuration snapshots from authoritative sources.
3. Compute fingerprints and record evidence run context.
4. Select test suites per dependency mapping.
5. Run tests on pinned runners/toolchains.
6. Collect logs, reports, assertions, and evidence receipts.
7. Recollect fingerprints post-test.
8. Compare pre/post fingerprints.
9. If material changes occurred mid-run, mark results stale and rerun.
10. Issue gate decisions only when evidence is complete and fingerprints are stable.

Post-test checks detect controls changing while tests ran. If control planes lack consistent snapshotting, document the limitation and employ locks/change freezes or re-verify immediately prior to deployment.

## 13. Preventing Race Conditions and TOCTOU

TOCTOU arises when a pipeline verifies one configuration yet deploys after the configuration shifted. For example, tests confirm an approval policy requires two approvers; subsequently the policy is edited to require one approver before deploy executes.

Measures:

- Bind test results to specific configuration fingerprints.
- Bind approvals to identical snapshot/change IDs.
- Re-verify fingerprints right before issuing credentials or deploying.
- On fingerprint mismatch, invalidate results and approvals per policy.
- Use locks/change freezes on sensitive control planes where appropriate.
- Deploy from immutable configuration revisions or policy versions.
- Record snapshot timestamps, approval timestamps, and execution timestamps.
- Never re-resolve mutable tags/config references downstream.

If configurations cannot be locked, require pre-deployment verification querying the latest control plane state. Never treat early pipeline checks as guarantees covering the entire run lifespan.

## 14. Storing Test Results and Evidence Safely

Evidence stores must preserve integrity and queryability by control, fingerprint, run, and artifact.

Requirements:

- Use immutable object IDs or versioned storage.
- Separate write, read, delete, and retention administration rights.
- Sign manifests or store digests in an independent system.
- Encrypt data in transit and at rest.
- Enforce access policies by project, environment, and sensitivity.
- Audit all reads/exports/deletes.
- Prevent jobs under test from editing/deleting their own results.
- Keep sensitive raw reports in restricted stores; share redacted copies when needed.
- Enforce retention and incident/legal holds.
- Record receipts proving objects arrived completely.

Never place secrets, tokens, or raw environment dumps inside evidence. When linking secret access events, store secret references, lease IDs, identities, and timestamps.

## 15. Protecting Result Integrity and Origin

A JSON file carrying `result: PASS` does not prove tests ran. Consumers must verify who created the record, which suite executed, which inputs were tested, and whether the record was tampered with.

Evidence manifests should include:

- Evidence ID and schema version.
- Test suite/test case versions.
- Configuration snapshot ID and fingerprint.
- Workflow/run/attempt/job and runner identities.
- Subject digest/target/environment.
- Summary results and per-test statuses.
- Log/report references with checksums.
- Collector/storage receipt.
- Signer identity, signature, and signing timestamp.
- Policy version and gate decision.

Signers must be policy-accepted identities. Never allow repository scripts to self-sign results using production keys readable by that job. Use dedicated evidence services or workload identities scoped strictly to signing the right record types.

## 16. Test Statuses and Handling Incomplete Results

Do not force every outcome into `PASS`/`FAIL`. Verification suites can face interruptions or unmet prerequisites.

| Status | Meaning | Gate handling |
|---|---|---|
| `PASS` | Required assertions met and evidence complete | Usable if fingerprint remains current. |
| `FAIL` | Control failed or violation confirmed | Block per policy; open finding/change request. |
| `SKIPPED` | Tests skipped conditionally | Never treat as `PASS`; inspect rationale and prerequisites. |
| `INCONCLUSIVE` | Results insufficient to conclude | Hold or rerun. |
| `ERROR` | Test harness, runner, or dependency errored | Incomplete evidence; never equate with control pass. |
| `PARTIAL` | Only partial tests/evidence completed | Disallowed for gates requiring full coverage. |
| `NOT APPLICABLE` | Control inapplicable per approved scope | Record rationale, owner, and policy reference. |
| `STALE` | Fingerprint or dependencies no longer match | Invalidate and rerun before use. |

A test skipped due to misconfiguration can mask an untested control. `NOT APPLICABLE` requires verified rationale and scope; never use it to bypass difficult or failing tests.

## 17. Checking Out-of-Git Configuration Changes

Many controls are managed through provider UIs or APIs. Pipelines must detect changes occurring outside repositories.

Inspection sources:

- SCM audit logs for branch protections, required checks, and repository permissions.
- Organization audit logs for app installations, token permissions, and policies.
- CI control plane for workflow/job permissions, environment protections, and runner groups.
- Cloud audits for IAM policies, role trusts, networking, and KMS.
- Identity providers for issuers, audiences, claim mappings, and federation trusts.
- Secret managers for policies, secret versions, lease TTLs, and access grants.
- Registry audits for push/delete/retag/immutability settings.
- Scanner services for rules/profiles/database versions.

Periodically or before deployment, compare actual configurations against approved baselines. Upon detecting out-of-change drift, mark configuration state `unknown`/`changed`, block reuse of old results, and emit alerts. Never auto-overwrite drift with baselines without identifying source and impact.

## 18. Managing Test Suites and Harnesses as Security Dependencies

Test code itself can have bugs, be tampered with, or lose detection fidelity. Version and integrity-check test suites accordingly.

Controls:

- Pin test harnesses and dependencies by version/digest.
- Review edits to assertions, fixtures, and expected results.
- Protect test paths with appropriate reviewers.
- Maintain mutation/negative tests proving suites catch violations.
- Separate permissions to edit tests from permissions approving production results.
- Record test suite commit and tool versions inside evidence.
- Verify tests cannot be skipped or disabled via PR inputs.
- Schedule regular reviews of coverage and test effectiveness.

If the test harness changes, re-evaluate historical results per mapping. Edits changing only log formatting might not affect assertions, whereas altering parsers, thresholds, or test conditions can alter conclusions.

## 19. Negative Tests and Mutation Testing

Positive tests confirm valid configurations operate. Negative tests prove invalid configurations are blocked. Mutation testing verifies suites detect intentional weakening of controls inside test environments.

Examples:

- Remove a required review and confirm PR gates fail.
- Widen workflow token permissions and confirm permission tests detect it.
- Relax OIDC subject conditions and confirm identity negative tests fail.
- Let untrusted runners reuse workspaces and confirm isolation tests detect it.
- Disable artifact immutability and confirm overwrite tests fail.
- Lower approval requirements and confirm deployment tests fail.
- Lower scanner severity thresholds and confirm gate tests detect it.
- Disable audit event forwarding and confirm evidence completeness tests fail.

Execute mutations strictly in controlled test environments. Restore baseline configurations post-test and verify fingerprints return to expected state. Never execute mutations directly against production control planes.

## 20. Controlled Reruns and Idempotency

When configurations change, multiple events can trigger the same test suite: new commits, webhooks, scheduled scans, and config drift detectors. Avoid redundant runs while ensuring zero gaps.

Design:

- Assign unique rerun request IDs.
- Link requests to old fingerprints, new fingerprints, and change events.
- Compute idempotency keys from control ID, new fingerprint, suite version, and target.
- Lock or serialize tests that mutate a shared test environment.
- Never let new reruns overwrite prior reruns' evidence.
- Log rerun rationale and test selection.
- Retry infrastructure errors without changing input snapshots.
- If input snapshots change mid-retry, issue a fresh request.
- Post-rerun, update freshness state per control/test.

Never mark a test `current` solely because a newer run occurred. The new run must complete, emit complete evidence, and match current configuration fingerprints.

## 21. Example Evidence Record

A record can be stored as JSON matching an internal schema:

~~~json
{
  "schemaVersion": "1",
  "evidenceId": "EVIDENCE_ID",
  "controlId": "CI-PERM-02",
  "testSuite": {
    "id": "pipeline-control-suite",
    "version": "SUITE_VERSION",
    "commit": "TEST_SUITE_COMMIT"
  },
  "configuration": {
    "snapshotId": "CONFIG_SNAPSHOT_ID",
    "fingerprint": "sha256:CONFIG_FINGERPRINT",
    "sourceReferences": [
      "SCM_POLICY_REVISION",
      "CI_CONTROL_PLANE_SNAPSHOT"
    ]
  },
  "execution": {
    "repositoryId": "REPOSITORY_ID",
    "workflowRevision": "WORKFLOW_REVISION",
    "runId": "RUN_ID",
    "attempt": 1,
    "jobId": "JOB_ID",
    "runnerImageDigest": "sha256:RUNNER_IMAGE_DIGEST"
  },
  "subject": {
    "artifactDigest": "sha256:ARTIFACT_DIGEST",
    "environment": "staging"
  },
  "result": {
    "status": "PASS",
    "evidenceState": "COMPLETE",
    "testCasesPassed": 18,
    "testCasesFailed": 0,
    "testCasesSkipped": 0
  },
  "policy": {
    "version": "POLICY_VERSION",
    "decision": "ALLOW"
  },
  "evidenceReferences": [
    "LOG_OBJECT_REFERENCE",
    "REPORT_OBJECT_REFERENCE"
  ],
  "signatureReference": "EVIDENCE_SIGNATURE_REFERENCE"
}
~~~

Values above are placeholders. Consumers must verify fingerprints, source references, signers, and subject digests against authoritative sources. Never trust `status` or `decision` fields simply because they appear in JSON. Production schemas should constrain fields, data types, sizes, and version compatibility.

## 22. Example Rerun Decision Logic

Illustrative pseudocode:

~~~text
current = collect_authoritative_configuration()
current_fingerprint = fingerprint(current)

record = find_latest_evidence(control_id, target)

if record is missing:
    schedule_full_suite()
elif record.evidence_state != COMPLETE:
    schedule_required_suite()
elif record.test_suite_version != approved_suite_version:
    schedule_affected_suite()
elif record.configuration_fingerprint != current_fingerprint:
    changes = compare_snapshots(record.snapshot, current)
    affected = dependency_map.tests_for(changes)
    if affected is complete and trustworthy:
        schedule(affected)
    else:
        schedule_full_suite()
else:
    if record.status == PASS and record.is_within_max_age:
        reuse_verified_evidence()
    else:
        schedule_required_suite()
~~~

This is conceptual logic. `reuse_verified_evidence` is valid only after verifying signatures, storage integrity, source identity, target, suite version, and policy. If current configurations cannot be collected completely, never assume fingerprints match; state becomes `unknown` and triggers reruns per policy.

## 23. Example Workflow Checking Fingerprints Before Deployment

Pipelines can separate snapshotting, testing, and pre-deploy verification:

~~~yaml
jobs:
  snapshot:
    permissions:
      contents: read
    steps:
      - name: Collect approved control snapshot
        run: trusted-tools/collect-control-snapshot
      - name: Store snapshot fingerprint
        run: trusted-tools/store-snapshot-manifest

  verify-controls:
    needs: snapshot
    permissions:
      contents: read
    steps:
      - name: Run mapped control tests
        run: trusted-tools/run-control-suite
      - name: Publish signed evidence
        run: trusted-tools/publish-evidence

  pre-deploy:
    needs: verify-controls
    permissions:
      contents: read
    steps:
      - name: Recheck current control fingerprint
        run: trusted-tools/verify-current-fingerprint
      - name: Confirm evidence freshness
        run: trusted-tools/require-current-evidence
      - name: Request deployment authorization
        run: trusted-tools/request-deployment-approval
~~~

Tool names are placeholders. In real systems, credentials reading control planes and publishing evidence must issue via workload identity with narrow scopes. Deployment authorization must verify the exact same fingerprint and artifact digest. If fingerprints shift between `verify-controls` and `pre-deploy`, the workflow must halt and rerun affected tests.

## 24. Gating When Old Results Are No Longer Valid

When evidence is stale, missing, or unverifiable, pipelines require explicit states:

- `REQUIRE_RERUN`: material change detected and dependent tests known.
- `FULL_RERUN`: impact cannot be fully determined or dependency graph is untrusted.
- `HOLD`: waiting for configuration snapshots, control planes, or evidence stores to recover.
- `BLOCK`: fresh tests confirmed control failure or serious mismatch.
- `ALLOW`: complete, signed, current evidence with all mandatory gates passing.

Never auto-allow deployments when test services error or evidence stores are unreachable. Policies may allow certain unprivileged jobs to continue with `incomplete` status, yet signing, publishing, or production deployment requires mandatory evidence.

## 25. Retention, Freshness, and Change History

Retain evidence long enough for audits, incident response, and artifact traceability. Retention should distinguish:

- Test summaries and gate decisions.
- Configuration snapshots/fingerprints.
- Raw logs and detailed reports.
- Signed evidence manifests.
- Rerun requests and invalidation events.
- Exception/waiver and approval records.

Never delete prior records upon new reruns. Store `supersedes`/`invalidates` links to explain why older results stopped being valid. During incidents or audit holds, preserve related snapshots and evidence per procedure.

Freshness policies should define maximum ages by control type and risk tier. However, material configuration changes must invalidate evidence even while records remain within TTL. Conversely, TTL expiration triggers reruns even if fingerprints remained unchanged when periodic re-verification is required by policy.

## 26. Audits and Operational Metrics

Audits must reconstruct the full chain of changes and rerun decisions:

- Change event ID and detection source.
- Old/new configuration fingerprints.
- Snapshot references and diff classification.
- Control/test dependency mapping version.
- Test suite/test case version and rerun scope.
- Rerun request ID, workflow/run/attempt/job.
- Runner/toolchain identities.
- Test results, evidence completeness, and signatures.
- Gate decision, reason code, and approving person/identity.
- Pre-deploy fingerprint check timestamp.
- Deployment/artifact digests authorized for use.

Recommended metrics:

- Count of configuration changes invalidating test results.
- Time from change event to rerun completion.
- Ratio of targeted reruns vs. full-suite reruns.
- Rate of test results turning stale at pre-deploy checks.
- Count of cache hits returning wrong fingerprints.
- Count of controls lacking test mappings or snapshot sources.
- Percentage of complete/signed evidence.
- Count of out-of-Git changes detected via control-plane audits.
- Count of deployments held due to stale or unknown evidence.
- Rate of negative/mutation tests catching control regressions.

Never optimize merely by cutting reruns regardless of impact. The goal is running the right impacted tests fast enough while never letting stale results cross gates.

## 27. Checklist for Storing Test Results and Rerunning on Protective Config Changes

- [ ] Control/configuration inventory spans SCM, workflows, permissions, identity, runners, secrets, scanners, artifacts, signing, deployment, and policies.
- [ ] Snapshots pull from repositories and authoritative control planes, including out-of-Git settings.
- [ ] Fingerprints generate from versioned canonical snapshots; no semantically impactful fields dropped.
- [ ] Test evidence logs control ID, suite/test versions, config fingerprint, run/runner/target, and subject digest.
- [ ] Test results, evidence completeness, configuration state, and freshness state are stored separately.
- [ ] Control-to-test mappings have versions, owners, and complete dependencies.
- [ ] Material changes auto-invalidate dependent tests; unknown changes trigger full reruns.
- [ ] Changes to branch protections, workflow permissions, OIDC trusts, runners, secrets, scanners, registries, signing, and approvals have corresponding tests.
- [ ] Targeted reruns execute only when impact mappings are complete and trustworthy.
- [ ] Cache keys include fingerprint, suite version, target, and dependencies; never branch/job names alone.
- [ ] Cache hits still verify signatures, completeness, fingerprints, and freshness.
- [ ] Snapshots are verified pre-test and post-test; mid-run shifts mark evidence stale.
- [ ] Pre-deploy verifies active fingerprints and artifact digests before granting privileges.
- [ ] Evidence stores provide immutable/versioned objects, digests/signatures, least privilege, and access audits.
- [ ] Raw logs/reports enforce classification, redaction, and retention; zero secrets stored.
- [ ] `PASS`, `FAIL`, `SKIPPED`, `INCONCLUSIVE`, `ERROR`, `PARTIAL`, `NOT APPLICABLE`, and `STALE` are handled distinctly.
- [ ] Test harnesses and dependencies are pinned/versioned; assertion edits trigger evidence re-evaluation.
- [ ] Negative/mutation tests verify weakened controls are detected in test environments.
- [ ] Rerun requests enforce idempotency, preserve prior evidence, and manage concurrency.
- [ ] Audits log old/new fingerprints, invalidation reasons, test selections, results, and gate decisions.

If an item fails, document the control, configuration, dependent tests, missing evidence, owner, and criteria needed before using results for releases/deployments. Prioritize controls capable of issuing credentials, bypassing reviews, altering runner trust, weakening security gates, or opening production deployment paths.

## Conclusion

Verification results hold value only for the recorded configuration, test suite, runner, target, and artifact. Pipelines must persist provenance-backed snapshots/fingerprints, map every test to controls and invalidation dependencies, and rerun upon material changes. Caches and TTLs never replace fingerprint checks; unknown changes require full reruns; targeted reruns fit only when impact mappings are complete. Post-test and pre-deployment fingerprint checks prevent TOCTOU, while immutable evidence stores, signatures, and audits preserve traceability. Whenever results turn stale or evidence is incomplete, pipelines must hold or rerun rather than continuing on a stale `PASS`.
