# Selecting Cases That Must Be Allowed and Cases That Must Be Denied

Verifying a trust boundary cannot rely on running just a few successful cases. A policy may allow valid requests properly while simultaneously accepting out-of-scope requests due to overly broad conditions. Conversely, a policy might block every request and create a false sense of security even though the pipeline cannot legitimately release. A test suite must prove both sides: valid cases are allowed within the exact scope, while invalid cases are denied for the right security condition.

Test case selection begins from the decision a control must make, not from a list of commands that can be run. For each policy, identify the principal, source, artifact, action, environment, approval state, and required evidence. Then construct valid, invalid, boundary, and near-miss variants to detect wildcards or flawed matching logic.

This lesson explains how to build an allow/deny matrix covering source control, workflows, runners, identities, secrets, dependencies, artifacts, signatures, provenance, exceptions, and deployments. Tests use synthetic fixtures and isolated environments with clear expected results, evidence, and regression criteria.

## 1. Objectives of the Allow/Deny Test Suite

Each control needs to answer two questions:

- When all required conditions hold, which requests must be allowed?
- When a critical security condition is wrong, missing, or unverifiable, which requests must be denied?

A complete test suite requires:

- **Positive cases:** valid configuration within granted scope.
- **Negative cases:** one required condition is wrong or missing.
- **Boundary cases:** values right at the boundary, such as a timestamp equal to expiry.
- **Near-miss cases:** values closely resembling allowed ones but belonging to a different principal, repository, workflow, or digest.
- **Failure cases:** control unavailable, incomplete data, or verification service unreachable.
- **Regression cases:** historical failure scenarios retained to prevent recurrence.

A test only passes when the actual result matches the expected result and evidence proves the intended policy made the decision. A command returning a non-zero exit code due to a network timeout does not prove authorization denied the request.

## 2. Start from Policy and Expected Decisions

Before writing tests, translate policies into explicit conditions. For example, a production deploy job may only run when:

- Workflow identity belongs to an approved release workflow.
- Repository and organization match the allowlist.
- Ref is a protected branch/tag.
- Environment is production and approval is still valid.
- Artifact digest matches verified metadata.
- Signer identity and provenance satisfy requirements.
- Security scans completed with no blocking findings.
- Any exception used is still valid and within scope.
- Deploy principal only has permissions on allowed targets.

Each condition should have at least one valid test and one failing condition test. If a policy uses multiple AND conditions, test each condition individually to identify which one might be skipped. If a policy uses OR branches, test each allowed branch as well as unexpected combinations.

Do not check only the overall allow or deny outcome. Record the reason code or policy trace to verify which rule produced the decision.

## 3. Defining Test Case Attributes

A test case should follow a stable structure so it can run automatically and remain readable during review.

| Field | Description |
|---|---|
| Test ID | Unique identifier, stable across runs |
| Control/policy | Rule or trust boundary under test |
| Scenario | Allow, deny, boundary, or failure scenario |
| Principal | User, workload, runner, or service identity |
| Source context | Repository, commit, branch, event, and workflow |
| Artifact context | Name, version, digest, signer, and provenance |
| Action/target | Requested action and resource |
| Preconditions | Configuration, approvals, and fixture data |
| Expected decision | Allow or deny |
| Expected reason | Rule/reason code expected to appear |
| Evidence | Log event, policy trace, request ID, and digest |
| Cleanup | How tokens are revoked and test resources removed |
| Owner | Accountable maintainer for the test |

Do not include real secrets in fixtures or test records. Use synthetic IDs, synthetic digests, test keys, and sandbox-scoped principals.

## 4. Building Meaningful Positive Cases

Positive cases must demonstrate that a valid request is permitted within its exact scope. Do not use an administrator principal or full-privilege wildcard for positive cases, because that fails to test least privilege.

Examples:

- Pull request from an internal repository is allowed to read source and run tests on an untrusted runner.
- Trusted build from a reviewed commit is allowed to pull dependencies from an approved registry.
- Signing service allows an authenticated release workflow to sign a candidate digest in the sandbox.
- Test deploy identity is allowed to deploy a verified artifact to a test namespace.
- Auditor is allowed to read audit events within assigned project scope.
- Valid exception permits the exact action on the exact artifact before expiry.

Each positive case should verify both the granted permission and its boundaries. For example, a test deploy identity may update namespace A, yet must still be denied when accessing namespace B.

## 5. Building Negative Cases by Varying One Condition

The clearest negative case keeps every valid attribute intact and alters only a single critical condition. This confirms precisely whether the policy checks that condition.

Examples:

- Valid repository but wrong workflow identity.
- Correct workflow but unprotected ref.
- Correct signer but different artifact digest.
- Correct artifact but mismatched provenance subject.
- Valid approval that has expired.
- Correct deploy role but out-of-scope target.
- Valid issuer token with wrong audience.
- Exception matching the finding but expired.
- Correct runner pool but unapproved image digest.

If multiple attributes are altered simultaneously, a denied request does not prove the policy evaluates each individual condition. Combined tests can still be kept for realistic scenarios, but isolated per-rule tests are essential.

## 6. Near-Miss Tests to Catch Wildcards and Overly Broad Matching

Near-miss cases use values very similar to allowed ones to catch policies relying on substrings, prefixes, or unsafe wildcards.

| Allowed value | Near-miss that must be denied |
|---|---|
| org/payments-api | other-org/payments-api |
| release | release-malicious |
| Workflow release.yml | Workflow release-test.yml |
| Audience signing-service | Audience signing-service-evil |
| Environment production | Environment production-preview |
| Namespace payments-prod | Namespace payments-prod-attacker |
| Approved digest | Digest differing by one character |
| Allowlisted Principal ID | Principal with identical display name but different ID |

Also test case sensitivity, Unicode normalization, URL encoding, trailing slashes, whitespace, and how issuers normalize claims. Never assume two visually similar strings share the same security identifier.

## 7. Boundary Tests for Time and State

Time conditions commonly fail due to timezones, clock skew, or incorrect equality comparisons.

For an exception with `valid_from` and `expires_at`, test at minimum:

- Before `valid_from`: deny.
- Exactly at `valid_from`: per defined start rule.
- Within validity window: allow if other conditions pass.
- Immediately before `expires_at`: allow if the policy uses a half-open interval.
- Exactly at `expires_at`: deny when expiry excludes that timestamp.
- After `expires_at`: deny.
- Timestamp missing timezone: deny or invalid per schema.
- Source clock skew exceeding tolerance: do not automatically allow.
- Exception revoked prior to expiry: deny.
- Exception pending renewal: deny if the prior record has expired.

Test approval states, certificate validity, token TTLs, and retention deadlines similarly. Document which clock source the policy uses and how clock skew is handled.

## 8. Selecting Tests by Trust Domain

Each trust domain requires corresponding positive and negative tests.

| Trust domain | Positive case | Negative case |
|---|---|---|
| Untrusted contribution | PR reads source and runs tests | PR obtains production secret or deploy role |
| Validation runner | Job runs on untrusted pool | Job accesses trusted runner host/volume |
| Trusted build | Reviewed commit produces candidate | Fork or unreviewed commit produces release candidate |
| Artifact storage | Publisher writes to candidate namespace | Untrusted job overwrites release artifact |
| Signing | Release signer signs valid digest | Test workflow uses production signer |
| Deployment test | Deploy to sandbox namespace | Deploy identity accesses another namespace |
| Evidence store | Auditor reads evidence | Runner modifies/deletes raw logs |
| Production | Approved release workflow deploys valid digest | Out-of-scope artifact or approval from another release |

If a trust domain spans multiple accounts, clusters, or regions, add tests proving boundaries across those zones. Do not treat account separation as sufficient if roles or network policies still allow cross-access.

## 9. Testing Source Control and Workflow Permissions

Source control tests should verify who can modify content and policies governing which workflows run.

Positive cases:

- Reviewer is allowed to approve a pull request per ruleset.
- Commit meeting review and status checks can merge.
- Release workflow from a protected ref is allowed to start.
- Maintainer is allowed to update workflows via the review process.

Negative cases:

- Contributor cannot disable required reviews.
- Pull request cannot alter its own policy gates.
- Non-allowlisted actor cannot create protected release tags.
- Workflow from a fork does not receive write tokens.
- Privileged trigger does not check out and execute pull request code.
- Non-allowlisted reusable workflow revision is rejected.
- Wrong workflow identity cannot obtain the deploy role.

Test both changes inside workflow files and control plane configuration changes outside Git. A policy might protect branches without protecting webhooks, app installations, or runner registrations.

## 10. Testing Runner Isolation and Host Privileges

Runner tests must check actual host-level permissions, not just labels declared in the workflow.

Positive cases:

- Untrusted job is assigned an ephemeral runner from the untrusted pool.
- Trusted builder runs on an approved image digest.
- Deploy job is scheduled on the dedicated deploy runner pool.
- Runner cleanup completes and state is reset.

Negative cases:

- Untrusted job cannot select a privileged runner by editing labels.
- Job cannot read another job's workspace or cache.
- Job cannot access the Docker socket or sensitive host paths.
- Runner cannot access the production metadata endpoint.
- Unknown runner images or agent versions are blocked.
- Runners previously used for untrusted jobs cannot be reused for production deploy without reimaging.

Record runner ID, host identity, image digest, job ID, and policy decision. Verifying only scheduler labels without checking actual isolation is insufficient.

## 11. Testing Identity, OIDC, and Token Scope

A token may have a valid signature while carrying the wrong audience, subject, or permissions. Tests must verify both authentication and authorization.

Positive cases:

- Release workflow receives a token with valid issuer, audience, and subject.
- Deploy role is only issued inside an approved environment.
- Read-only dependency token only reads the required registry.
- Expired token is replaced by a fresh token via the valid flow.

Negative cases:

- Untrusted issuer.
- Mismatched audience.
- Wrong repository ID or organization.
- Workflow identity is a test workflow.
- Ref is an unprotected branch.
- Environment claim fails.
- Token is expired or revoked.
- Principal attempts to use the token on an out-of-scope API.
- Build identity attempts to assume the deploy role.

Do not use production tokens for testing. Create a test issuer/role or fixture tokens signed with test keys having zero access to real resources.

## 12. Testing Secret Access and Inter-Job Boundaries

The secret manager must allow the right principal to read the right secret at the right time.

Positive cases:

- Test deploy job reads a canary secret scoped solely to the sandbox environment.
- Job reads a secret in the proper namespace with an appropriate TTL.
- Credentials are revoked after testing.

Negative cases:

- Pull request job reads a deploy secret.
- Build job reads a signing key.
- Repository A reads Repository B's secret.
- Token with wrong audience calls the secret API.
- Job accesses a secret after session expiration.
- Non-allowlisted principal reads a secret.
- Job prints a canary to logs or artifacts and detectors must flag it.

Check both access denial and audit events. If a request is denied yet the secret manager fails to log the required event, that constitutes an audit coverage finding.

## 13. Testing Dependencies and Package Sources

Dependency policies must verify origins, digests, and hook execution capability.

Positive cases:

- Package pinned by version and digest from an approved registry.
- Base image digest matches policy.
- Action or plugin pinned to a reviewed revision.
- Cache from a trusted build verified and used within the same trust domain.

Negative cases:

- Package from a non-allowlisted registry.
- Digest differs from lockfile or verified metadata.
- Unreviewed new package version.
- Install hook executing inside a privileged job.
- Cache created by a PR restored inside a release build.
- Base image tag replacing digest outside process.
- Action referenced by a mutable tag when policy requires SHA pinning.

Use dummy packages in a sandbox registry. Do not publish test packages to production or public registries.

## 14. Testing Artifact Handoff and Registry Authorization

Artifacts are what get promoted and deployed, so tests must check both integrity and read/write permissions.

Positive cases:

- Trusted builder uploads candidate to the proper namespace.
- Publisher is allowed to promote the exact digest after gates pass.
- Deploy job downloads the artifact by verified digest.
- Registry audit records principal, digest, and operation.

Negative cases:

- Untrusted job overwrites a release artifact.
- Publisher writes to an out-of-scope namespace.
- Deploy pulls artifact by `latest` tag instead of digest when policy forbids it.
- Artifact from another run is attached to a release.
- Digest changes between scan and deploy.
- Quarantined or revoked artifact is requested for deployment.
- Artifact without provenance is promoted.

Verify both API permissions and registry behavior. An upload rejected due to a connection error does not prove the policy blocked the principal.

## 15. Testing Signers, Signatures, and Provenance

Signature tests must distinguish between signature validity, signer identity, and signer authorization.

Positive cases:

- Allowlisted test signer signs the exact digest.
- Valid certificate chain or key trust.
- Correct repository, workflow, ref, and builder claims.
- Provenance subject matches the artifact digest.
- Attestation contains all required fields.

Negative cases:

- Invalid signature.
- Unauthorized signer identity.
- Non-allowlisted trust root.
- Wrong OIDC issuer or audience.
- Workflow identity is not a release workflow.
- Builder identity outside policy.
- Different provenance subject digest.
- Attestation missing required claims.
- Revoked certificate/key per policy.
- Artifact modified after signing.

Record verifier version, trust policy version, signer identity, artifact digest, and reason code. Do not use test keys or certificates that carry production signing authority.

## 16. Testing Security Scanners and Gate Outcomes

Security scanners must be tested both for finding cases and for cases where results cannot be verified.

Positive cases:

- Scan completes on the exact commit and artifact.
- No blocking findings and coverage satisfies policy.
- Verified false positive has a narrow, unexpired suppression.
- Valid exception permits the exact scope if supported by policy.

Negative cases:

- Critical/high findings exceed threshold.
- Scanner fails to run or times out.
- Malformed or truncated report schema.
- Report belongs to a different run/commit.
- Artifact digest does not match the report.
- Expired or overly broad suppression.
- Revoked exception.
- Critical file format unsupported yet report shows pass.
- Contributor job modifies scanner config or ruleset.

Distinguish `passed`, `findings`, `failed`, `incomplete`, `unsupported`, and `not_run`. Only a `pass` state per policy may proceed.

## 17. Testing Exceptions and Policy Overrides

Exceptions represent a controlled bypass of a gate and therefore require rigorous testing.

Positive cases:

- Exception approved, unexpired, and matching finding/artifact/action/environment.
- Compensating control is active.
- Approver has authority and differs from requester when policy requires.
- Gate logs exception ID and decision reason.

Negative cases:

- Exception is draft, submitted, or pending.
- Exception is expired or revoked.
- Different finding ID.
- Different artifact digest.
- Out-of-scope action or environment.
- Unauthorized approver.
- Compensating control no longer active.
- Unhandled retest trigger.
- Record missing timestamp or invalid schema.
- Policy service unavailable in a fail-closed gate.

Test expiry right at the exact timestamp and with stale caches. Do not allow pending renewal requests to automatically extend bypass permissions.

## 18. Testing Deployment Authorization and Approvals

Deployment gates must verify principal, target, artifact, and approval simultaneously.

Positive cases:

- Deploy identity has permissions on the exact service/namespace.
- Approval is bound to the exact release and artifact digest.
- Environment protections are satisfied.
- Deployment tool/version is allowlisted.
- Post-deploy runtime digest matches the approved digest.

Negative cases:

- Deploy identity accesses a different namespace or cloud account.
- Approval belongs to a different release or artifact.
- Approval is expired or revoked.
- Input selects a non-allowlisted target.
- Test workflow attempts to obtain a production role.
- Deploy job checks out and runs untrusted source scripts.
- Runtime image digest differs from verified artifact.
- Deployment occurs outside change window when required by policy.

Do not merely check that the deployment command returns success. Verify control plane audits, the actual target, and the digest of the running workload.

## 19. Testing Logs, Audits, and Evidence

Every significant allow/deny decision must have a traceable event.

Positive cases:

- Event records principal, action, resource, policy version, and request ID.
- Artifact events include digest and registry identity.
- Deploy events include approval, target, and runtime digest.
- Auditors can read evidence within granted scope.

Negative cases:

- Runners cannot modify/delete raw audit logs.
- Producers cannot alter retention.
- Events missing principal or correlation ID are detected.
- Log collector stopping triggers a telemetry-gap alert.
- Raw secrets do not appear in logs.
- Unauthorized bulk exports are denied and audited.

A denied request lacking its required audit event is an audit coverage failure. Do not treat an empty dashboard as proof of zero activity.

## 20. Testing Failure Modes and Fail-Open/Fail-Closed

Some of the most critical tests occur when verification services or infrastructure fail.

Verify:

- Policy service timeout.
- Identity provider unreachable.
- Registry metadata fails to load.
- Signature verifier error.
- Scanner missing report.
- Log collector disconnected.
- Untrusted clock source.
- Cache holding stale policy.
- Retries generating duplicate events.
- Partial results returned and misinterpreted by caller as complete.

For mandatory gates, behavior generally needs to fail closed when verification is impossible. If availability exceptions exist, they must be explicitly defined by the policy owner and never apply to non-bypassable controls such as credential compromise or signer trust failures.

Tests must verify that reason codes reflect the service error rather than faking a clean finding or successful authorization.

## 21. Testing Combinations and Interactions Between Controls

After testing individual rules, test combinations that can expose gaps.

Examples:

- Correct workflow, but artifact comes from a different run.
- Correct artifact, but approval was revoked after the scan.
- Correct signer, but provenance builder is unauthorized.
- Unexpired exception, but compensating control was turned off.
- Approved runner, but cache contains files created by an untrusted job.
- Scan passed, but artifact was modified post-scan.
- Valid approval, but deployment target was changed.
- Log event generated, but collector ingested it after retention/hold changed.

Combination tests catch ordering bugs: policies checked early in a workflow while conditions change prior to deployment. Critical attributes must be re-verified at the time of action, especially artifact digest, approval, exception status, and deploy target.

## 22. Avoiding False Passes in the Test Harness

A test harness can produce false passes if it inspects the wrong signal.

Common pitfalls:

- Only checking process exit code without reading the policy decision.
- Treating every connection error as a successful deny.
- Using an administrator principal for positive cases.
- Using schema-invalid fixtures that fail before reaching the control.
- Testing one endpoint while the policy applies to another.
- Skipping retry or fallback paths.
- Relying on stale caches.
- Not verifying the actual identity of the runner.
- Not inspecting resource state after the action.
- Not collecting audit events.
- Automatically skipping tests when services are unavailable.

Every test must verify preconditions, execution path, decision source, side effects, and evidence. If a test cannot reach the target control, its status must be inconclusive or blocked, not pass.

## 23. Using Mutation Testing to Verify Suite Sensitivity

Mutation testing intentionally alters a policy condition in a test copy to verify that the suite detects regressions. Examples:

- Removing the repository ID condition.
- Broadening workflow matching from exact match to wildcard.
- Removing artifact digest verification.
- Allowing any token audience.
- Disabling expiry checks.
- Dropping exception scope checks.
- Widening deploy role permissions.
- Allowing cross-domain caches.

A solid test suite must fail when a mutation weakens the policy. If the suite still passes, test cases may be missing or assertions may not inspect the actual decision.

Only mutate policies inside a test branch/environment. Never alter production policies to test. Record mutation ID, simulated change, which tests caught it, and evidence.

## 24. Prioritizing Tests by Risk and Change

Not all tests need to run at the same frequency. Prioritize based on blast radius if a boundary is crossed and likelihood of change.

High priority:

- Production identities, signing keys, and deploy roles.
- High-privilege workflow triggers.
- Artifact digests, signatures, and provenance.
- Runner isolation and secret access.
- Registry overwrite/delete and promotion.
- Exception expiry and policy overrides.

Trigger tests on change when:

- Workflow permissions or triggers change.
- Runner images/pools change.
- OIDC trust policies or IAM roles change.
- Registries, signers, or trust stores change.
- Cache/artifact handoffs change.
- Deployment tools, targets, or approval rules change.

Periodic tests remain necessary to catch out-of-Git drift. Link tests to control owners and SLAs rather than running scheduled suites with no one reviewing the output.

## 25. Sample Cross-Pipeline Allow/Deny Matrix

The following matrix serves as a starting point and must be adapted to actual policies.

| Control | Allow case | Deny case |
|---|---|---|
| Source review | Commit has required approvals and checks | Merge missing required review |
| Workflow identity | Allowlisted release workflow | Test workflow requesting deploy role |
| Runner | Runner image/pool matches trust tier | Untrusted job selects privileged runner |
| Secret | Principal reads exact canary secret | PR job reads deploy secret |
| Dependency | Package from approved registry and digest | Package from unknown source or wrong digest |
| Artifact | Digest matches build/provenance | Artifact from another run or overwritten |
| Signature | Authorized signer signs exact digest | Unknown signer or invalid signature |
| Provenance | Subject, builder, and source claims pass | Wrong subject digest or builder |
| Scanner | Scan complete and policy passes | Scan missing, incomplete, or blocking findings |
| Exception | Approved, unexpired, exact scope | Expired, revoked, or scope mismatch |
| Deployment | Exact approval and target | Out-of-scope target or approval from another release |
| Audit | Complete, immutable events | Producer attempts to edit/delete evidence |

Each row should expand into dedicated tests for conditions, boundaries, and near-misses. Do not treat the sample table as full coverage for every platform.

## 26. Test Result Format and Coverage Reporting

Results must be standardized so reviewers know which tests genuinely ran and which lack evidence.

Recommended statuses:

- **passed:** test exercised the control and actual result matched expected result.
- **failed:** control produced the wrong decision or side effect.
- **inconclusive:** test could not verify the control due to missing evidence or environment failure.
- **blocked:** prerequisites were unmet so the test did not reach the control.
- **not_run:** test was not executed.
- **not_applicable:** reviewed rationale confirms the control does not apply.

Reports should record test ID, policy version, environment, principal, run ID, expected/actual decision, reason code, evidence reference, and timestamp. Compute coverage by control and scenario, not merely total green test counts.

Do not roll `blocked`, `inconclusive`, or `not_run` into `passed`. If a critical control remains unverified, document the gap and owner.

## 27. Managing Test Fixtures and Synthetic Data

Fixtures must be safe, reproducible, and incapable of granting permissions outside the sandbox.

Best practices:

- Use dedicated test repositories, packages, images, and artifacts.
- Use test keys/certificates and a sandbox trust root.
- Use canary secrets with zero production privileges.
- Use dummy tokens or real tokens scoped strictly within a test tenant with minimal privileges.
- Pin fixture versions and digests.
- Record creation source and expiration date.
- Do not reuse tokens across test suites.
- Do not store secrets in fixture source or output reports.
- Delete/revoke fixtures per TTL while preserving required evidence.
- Verify fixtures cannot be mistaken for release artifacts.

Fixtures must resemble real data closely enough to test parsers and policies, yet must never contain real credentials or customer data. For test identities, enforce clear namespaces such as `test-*` and prevent production trust policies from accepting them.

## 28. Regression, Ownership, and Test Suite Maintenance

Policies and platforms evolve over time. Test suites must be versioned, reviewed, and maintained alongside controls.

Requirements:

- Every control has an owner.
- Test cases have stable IDs.
- Changes to expected results require review and rationale.
- Regression tests are retained whenever bugs occurred.
- Test fixtures are pinned and integrity-checked.
- Test runners and tool versions are managed.
- Results are linked to policy versions.
- Flaky tests are fixed rather than silently retried until green.
- Retired tests require an audited deprecation decision.
- Coverage gaps have owners and deadlines.

Do not delete a negative test simply because it repeatedly fails due to a broken policy. Fix the control or fixture based on evidence; never alter expected results to mask regressions.

## 29. Common Mistakes

- **Only positive tests:** proves valid flows work but not that boundaries block invalid ones.
- **Only negative tests:** policy might block everything and halt pipeline operations.
- **Changing multiple conditions in one test:** impossible to tell which rule was actually evaluated.
- **Missing near-misses:** overly broad wildcards or substring matches go undetected.
- **Using admin for positive cases:** fails to verify least privilege.
- **Treating timeouts as denies:** test may never have reached the policy engine.
- **Ignoring inconclusive states:** coverage gets inflated.
- **Not checking side effects:** request denied yet artifact or resource still created.
- **Not re-checking at deploy time:** approval or digest may change after the gate.
- **Using production secrets/credentials in fixtures:** tests introduce real risk.
- **Not storing evidence:** results cannot be audited or reproduced.
- **Not running mutation/regression tests:** suite may pass even if policies are weakened.

## 30. Completion Criteria for an Allow/Deny Test Suite

A trust boundary test suite has an adequate baseline when:

1. Each critical policy is translated into explicit testable conditions.
2. Each control has positive cases proving valid flows are permitted.
3. Each mandatory condition has corresponding negative cases.
4. Boundary and near-miss tests exist for identity, scope, digest, and time.
5. Source, workflow, runner, secret, and dependency layers are covered.
6. Artifacts, signers, provenance, and scanner gates are tested.
7. Exceptions, approvals, and deployment targets are tested.
8. Failure modes and fail-open/fail-closed behaviors are verified.
9. The test harness distinguishes pass, fail, blocked, and inconclusive.
10. Evidence includes policy version, principal, request ID, and decision reason.
11. Fixtures strictly use synthetic data and sandbox credentials.
12. Cleanup, TTLs, and verification of zero remaining test resources are in place.
13. Mutation testing proves the suite catches weakened policies.
14. Regression tests are retained for historical issues.
15. Coverage gaps have owners, deadlines, and clear status.
16. Tests rerun when policies, workflows, runners, or trust boundaries change.

If the decision source or side effects cannot be verified, mark the test inconclusive. Never report a control as passing based solely on a failed command or a dashboard showing zero findings.

## 31. Frameworks and References

The following resources support test case design and control assessment:

- **NIST SP 800-53A Rev. 5:** assessing controls via examine, interview, and test methods.
- **NIST SP 800-115:** planning and executing security testing.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** verifying development, build, and release processes.
- **NIST SP 800-207, Zero Trust Architecture:** context-based identity and access verification.
- **OWASP CI/CD Security Cheat Sheet:** workflow, runner, token, artifact, and deployment risks.
- **SLSA:** verifying artifact builders and provenance.
- **in-toto Attestation Framework:** verifying supply chain step evidence.
- **MITRE ATT&CK:** building test scenarios and detection tests based on attack techniques.
- **Open Policy Agent documentation:** writing and testing policy decisions when OPA is used.

Policy syntax, reason codes, and testability depend on the CI/CD platform, IAM, registry, and verifier. Consult current documentation and execute tests in a sandbox. The objective is to prove both valid flows and over-privileged attempts yield expected outcomes, backed by evidence, and repeatable after every change.
