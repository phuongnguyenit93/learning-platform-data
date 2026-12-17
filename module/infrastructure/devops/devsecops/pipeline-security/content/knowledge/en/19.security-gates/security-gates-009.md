# Protecting Policy Configuration Sources and Threshold Modification Permissions

A security gate is only as trustworthy as the policy it enforces. A pipeline can run scanners accurately, verify signatures, and generate complete reports, yet still let artifacts pass if someone modifying a workflow can lower severity thresholds, add paths to ignore lists, disable a rule, or swap policy bundles before the gate runs. Therefore, policy configuration sources and threshold modification permissions are part of the CI/CD trust boundary.

Within `DEVSECOPS_PIPELINE_SECURITY`, policies must have clear provenance, versions, accountable owners, and approval workflows. Jobs processing source code may supply data for evaluation, yet must never alter the rules evaluating that job itself. Changes to thresholds, suppressions, allowlists, exceptions, or skip conditions require risk-based review, pre-enforcement testing, and durable audit trails.

A robust policy gate protects all three parts: **policy content**, **policy distribution paths**, and **policy decision authority**. Valid content fetched from a mutable tag can still be replaced; a signed bundle issued by an unauthorized identity remains untrusted; a thorough review workflow still leaves a governance gap if administrators can bypass all checks.

## 1. What Counts as a Policy Configuration Source?

Policy is not just a single `policy.yaml` file. Final decisions can be influenced by many configuration sources:

| Source | Examples | Risk if unprotected |
|---|---|---|
| Rulesets | Rego, OPA bundles, Checkov rules, scanner rules | Deleting or weakening blocking rules |
| Thresholds | Minimum severity, CVSS cutoff, allowed finding count | Lowering thresholds so dangerous findings no longer block |
| Suppressions/ignores | `.trivyignore`, baselines, exception files | Masking findings with overly broad scope or unlimited expiration |
| Workflow definitions | CI YAML, reusable workflows, job conditions | Skipping scanners, changing targets, or swapping configs |
| Scanner configuration | Config files, flags, plugins, profiles | Disabling scan types or shrinking coverage |
| Policy engine settings | Fail-open, timeouts, caches, bundle sources | Letting pipelines continue when policy fails to load |
| Remote policy bundles | Registries, object stores, policy services | Remotely altering bundles or pointing to different versions |
| Environment variables | `POLICY_REF`, `SEVERITY`, `IGNORE_FILE` | Overriding policy via job or environment variables |
| Admin consoles/APIs | Project settings, organization rulesets, exception UIs | Changing policy out-of-band from Git without review |
| Trust stores | Public keys, issuers, signer allowlists | Allowing unapproved identities to issue policies |

Inventory every source capable of changing gate decisions. If a value is passed via environment variables, command-line flags, templates, or admin UIs, it is still security configuration and must be governed. Do not protect only the policy repository while neglecting project settings or workflow variables.

## 2. Threat Model When Policies Can Be Modified

Attackers often do not need to disable a scanner. They can keep the scanner running normally while evaluating against weaker rules. Typical attack paths:

- A pull request changes `CRITICAL` to `HIGH` or shifts the blocking cutoff from `8.0` to `9.8`.
- A pull request adds the entire `src/` directory or `**/*` to an ignore list.
- A workflow substitutes a protected policy file with one from an unreviewed branch.
- A build job overwrites the policy bundle in a shared workspace before the release gate reads it.
- Project- or organization-level variables override scanner arguments without appearing in Git diffs.
- Remote policies are referenced via the `latest` tag, allowing content to change without changing the workflow revision.
- An administrator bypasses required checks or modifies branch protection mid-release.
- Unexpiring exceptions continue masking findings after risk conditions shift.
- A runner holds write permissions to the policy repository or trust store, allowing tampering with future runs.

The goal is preventing untrusted code changes from lowering their own evaluation standards, while still letting security teams update policies through a controlled process.

## 3. Separating Policy from Evaluated Code

A pull request should not have permission to edit the effective policy used to evaluate itself. Policies may live in the same repository for development convenience, yet release gates must fetch protected policies from a trusted revision or a separate policy repository/service.

Common models:

| Model | How it works | Protection requirements |
|---|---|---|
| Separate policy repository | Security teams manage rules and release versions independently | Separate repo with reviews, branch protection, release identity, and auditing |
| Protected policy directory | Policy resides in the app repo with dedicated CODEOWNERS/rulesets | Workflows must load an approved revision; PRs must not run self-edited policies to decide releases |
| Central policy service | Gates query policy from a governed service | Authentication, authorization, version pinning, auditing, and availability policy |
| Signed policy bundle | Policies are built into bundles, signed, and distributed immutably | Consumers verify signature, digest, and signer identity before loading |

For application repositories, pull request scans may run candidate policies for early author feedback. However, those results are dry runs only. Merge, publication, or deployment decisions must re-run using a trusted policy revision. Never let candidate policies override policies enforced on protected branches.

## 4. Defining a Single Source of Truth for Effective Policy

Many systems accumulate overlapping configurations: in-repo rules, CI environment variables, scanner UI settings, registry policy bundles, and deployment-environment overrides. Without clear precedence, reviewers struggle to see which thresholds actually apply.

Every gate should have a deterministic policy identity capturing:

- Policy name and policy ID.
- Source repository or service.
- Revision, release version, or bundle digest.
- Executing engine/version.
- Applicable environment/scope.
- Effective thresholds and suppression profile.
- Precedence order among defaults, organization policies, project policies, and exceptions.
- Owning team/person and authorized change approvers.

Prefer versioned, immutable configuration. If environment-specific overrides are needed, express them as versioned, reviewed files or policy objects rather than hidden values in an untraceable console variable. When multiple policy layers exist, record the resolved effective values and which source provided each.

## 5. Least-Privilege Policy Modification Permissions

Not everyone with write access to source code needs permission to modify security thresholds. Role-based separation reduces the chance of contributors relaxing gates to merge their own changes.

Reference roles:

| Role | Appropriate permissions | Permissions that should not be granted by default |
|---|---|---|
| Developer | Propose source and candidate policy edits, view findings | Approve production policies or bypass gates |
| Policy code owner | Review rules within owned scope | Unilaterally release any policy without release controls |
| Security policy maintainer | Edit rules, thresholds, suppression schemas, and tests | Edit application artifacts or self-deploy to production |
| Policy approver | Approve high-risk changes or exceptions | Unaudited changes |
| Policy release service | Sign/publish vetted bundles | Alter policy content unilaterally without review |
| CI runner/job identity | Read policies and submit scan results | Write to policy repositories or trust stores |
| Deployment controller | Read policies and enforce decisions | Edit policies or self-grant exceptions |
| Platform administrator | Administer infrastructure and operational access per process | Unlogged bypasses or sharing identities with policy authors |

Write access to policy repositories, merge rights on protected branches, bundle release permissions, bundle signing rights, and organization ruleset admin permissions should be reviewed independently. A single account does not need all of these permissions for day-to-day work.

## 6. Protecting Policy Repositories with Reviews and Branch Rules

When managing policies in Git, apply protections equal to or stricter than critical source code:

- Enable protected branches/rulesets on policy release branches.
- Mandate pull requests; block direct pushes and force pushes.
- Require reviews from policy code owners.
- Require at least one independent reviewer; major threshold changes may require two approvers from distinct roles.
- Dismiss stale approvals when new commits alter reviewed content.
- Require status checks from trusted workflows bound to the exact workflow/source.
- Block merges if policy unit tests, fixture tests, or schema validation fail.
- Restrict administrator bypasses; audit every exception.
- Protect workflow files that publish policies and files defining reviewers.

Illustrative `CODEOWNERS` example:

```text
# Policies and thresholds require security team review.
/policy/                 @org/security-policy-owners
/policy-tests/           @org/security-policy-owners
/.github/workflows/publish-policy.yml @org/platform-security
/scanner-config/         @org/security-policy-owners
```

Team names in the example are placeholders; substitute real teams. CODEOWNERS only nominates required reviewers; repository rulesets/branch protections must enforce those reviews. If administrators can bypass rulesets, minimize that list and monitor usage.

## 7. Protecting Policy-Executing Workflows

A policy repository may be well protected while workflows invoking policy can still be edited to load another bundle, inject skip flags, or drop gate steps. Workflows and reusable workflows holding release or deployment permissions must be governed like sensitive code.

Control points:

- Review workflow files, composite actions, reusable workflows, and scanner wrapper scripts.
- Pin third-party actions/plugins to verified commit SHAs or artifact digests.
- Never load gate scripts from mutable branches/tags.
- Separate untrusted scan jobs from privileged release/sign/deploy jobs.
- Constrain `permissions`/token scopes per job.
- Never grant write permissions to forked pull requests or untrusted workflows.
- Never let pull request inputs drive shell commands or policy paths without validation.
- Ensure required status checks originate from the exact authorized workflow identity.
- Protect workflow dispatch inputs and environment variables capable of overriding thresholds.

Never use a candidate workflow inside a pull request as the required check for a protected branch if contributors can modify that check logic. Candidate feedback workflows may run, yet required gates must run from a protected workflow revision or an external service outside the repository.

## 8. Pinning Policy Bundles by Version and Digest

When loading policies from registries, object storage, or policy services, never reference mutable tags such as `latest`, `stable`, or `production`. Consumers must know the exact bundle loaded.

Example reference:

```text
registry.example.internal/security/policies/pipeline@sha256:<full-bundle-digest>
```

Safe workflow:

1. Build bundles from merged, tested policy revisions.
2. Compute the bundle digest.
3. Sign the bundle using a protected policy release identity.
4. Publish to a registry/repository writable only by the release service.
5. Update consumer references to the approved digest.
6. Consumers verify signature, signer identity, and digest before loading.
7. Record the policy digest in every decision record.

If version aliases like `v3.4` are needed for discoverability, store the alias while still resolving and recording the exact digest in release gates. If a bundle changes, its digest changes and requires a new release/version. Never overwrite published bundles.

## 9. Verifying Policy Bundle Provenance

Policy bundles are themselves supply-chain artifacts. A valid signature is insufficient if the signer is unauthorized to release production policies or provenance points to an unprotected source.

Verifiers should check:

- Digest of the downloaded bundle.
- Signature and signer identity authorized to release policies.
- Issuer/key and current trust status.
- Bundle provenance: policy repository, commit, workflow, and builder.
- Policy test results and schema version.
- Release channel/environment permitted to consume the bundle.
- Release timestamp and any revocation/rollback status.

Never allow policy authors to build bundles manually and self-label `trusted=true`. The release service should pull protected source revisions, run tests, and sign using a separate identity. Consumers must verify using a trust root distributed independently of the bundle.

## 10. Threshold Modification Process

Thresholds govern when findings become blocking. Changing thresholds must be documented as an impactful policy change, not tweaking a number to make pipelines green.

A change process should include:

1. **Rationale:** real findings, threat model shifts, regulatory mandates, or baseline adjustments.
2. **Scope:** affected scanners, rule categories, repositories, artifact types, and environments.
3. **Before/after:** current value, proposed value, and findings changing state.
4. **Risk assessment:** which findings cease blocking and whether compensating controls exist.
5. **Testing:** fixtures, historical reports, or canary runs proving expected outcomes.
6. **Independent review:** security owners and approvers per risk tier.
7. **Release:** new policy version, digest, signer, and effective timestamp.
8. **Monitoring:** post-rollout comparison of decisions/findings with a rollback plan.

Reject vague justifications like "reduce false positives" lacking finding IDs, data, and verification results. If a finding is a false positive, apply a targeted suppression to that finding rather than lowering thresholds across the entire scanner.

## 11. Do Not Rely Solely on Numeric Severity

CVSS or scanner-assigned severity is a useful input, not a full representation of risk. A High finding in a library unused at runtime differs from a Medium finding on a public endpoint with a reachable exploit path. Conversely, a misconfiguration lacking a CVE can be critical due to exposed data or privileges.

Policies can combine:

- Severity/CVSS and finding category.
- Exploitability, known-exploited status, or organizationally accepted threat intelligence.
- Reachability and presence in runtime paths.
- Public exposure, sensitive data, and workload privileges.
- Environment: development, staging, production.
- Asset criticality and owner.
- Verified mitigations.
- Finding age and remediation SLA.

When thresholds vary by environment, maintain separate profiles with documented rationales. Never reuse a permissive profile in production merely because it was used in pull requests. One profile may warn in PRs for early remediation while publication/deployment gates enforce stricter blocks.

## 12. Protecting Suppressions, Ignores, and Baselines

Suppressions may be needed for false positives, accepted findings, or rules inapplicable to a specific resource. Yet suppression carries nearly the same impact as changing policy: it prevents a finding from influencing decisions.

Every suppression should include:

- Specific rule ID/finding ID and target.
- Repository, file, resource ID, or artifact digest in scope.
- Technical rationale and evidence.
- Accountable owner.
- Authorized approver.
- Creation date, expiration date, and review conditions.
- Compensating controls or remediation ticket if risk is accepted.

Never use broad wildcards like `**/*`, whole namespaces, or entire repositories when a finding involves a single file/resource. Never strip raw findings from reports; preserve pre-suppression findings alongside post-suppression status. When digests or resources change, re-evaluate suppressions instead of applying them indefinitely.

## 13. Thresholds, Suppressions, and Exceptions Are Three Distinct Mechanisms

These three mechanisms are often conflated despite having distinct effects:

| Mechanism | Effect | Appropriate scope |
|---|---|---|
| Threshold | Determines which severity/rules block the gate | Shared profile for scanners, artifact types, or environments |
| Suppression | Excludes a specific finding/rule from effective results | Verified specific finding/resource/path |
| Exception | Permits a release or resource to proceed despite policy findings | Specific digest/resource, environment, and timeframe |

Lowering thresholds to silence one false positive affects every similar finding. Overbroad rule suppression can mask real vulnerabilities. Exceptions do not erase findings; they record controlled risk acceptance. Reports must clearly indicate which mechanism shaped the decision.

## 14. Managing Time-Bound Exceptions

Exceptions are not long-term policy fixes. They are temporary decisions when the organization understands the risk yet must proceed for operational reasons or pending fixes.

An exception record should contain:

- Finding ID/rule ID and artifact digest or resource ID.
- Permitted environment.
- Rationale and risk assessment.
- Mitigations and remediation plan.
- Requester, owner, and approver.
- Start timestamp and expiration.
- Ticket/change reference.
- Early revocation triggers if risk shifts.

Gates must check expiration and scope on every evaluation. Staging exceptions do not automatically authorize production; exceptions for an old digest do not automatically apply to a new digest. Upon expiration, behavior reverts to default policy and requires a new decision if unresolved.

## 15. Protecting Environment Variables and Overrides in CI

Workflows can read thresholds from environment variables or inputs. If pull request authors can set these variables, they can alter policy without modifying policy files.

Controls:

- Never read production thresholds from free-form pull request inputs.
- Use protected variables/environments and restrict who can edit them.
- Never allow fork workflows to read secrets or variables with publish/deploy rights.
- Validate input enums/ranges and reject values outside allowlists.
- Record resolved effective values, provisioning sources, and policy versions.
- Never let repository scripts overwrite policy engine variables via dotenv files or untrusted output channels.
- Separate display/logging variables from enforcement values.

If parameterizing thresholds, permitted values must come from reviewed profiles. Job inputs may only select from an approved profile list, never supply arbitrary numbers to production gates.

## 16. Preventing Untrusted Jobs from Overwriting Policy Workspaces

A common mistake is checking out policies into the same workspace writable by build/test scripts. After scanners or release jobs download policies, another process can modify files before the policy engine reads them or before reports are generated.

Controls:

- Use digest-pinned immutable policy bundles.
- Store policies in an isolated workspace or mount them read-only for reader processes.
- Never share writable workspaces between untrusted jobs and privileged policy/release jobs.
- Verify digest/signature immediately prior to loading.
- Pass serialized inputs from trusted sources to the policy engine instead of re-reading modifiable files.
- Separate runner/job identities and caches by trust domain.
- When using a remote policy service, authenticate endpoints and responses, and record policy revisions.

Read-only mounts are only one filesystem layer. Verify whether processes can still alter paths, symlinks, environment variables, or policy references before engine consumption.

## 17. Protecting Remote Policy Services and Bundle Distribution

A policy service can serve policies by organization, project, environment, or artifact type. If compromised, weakened policies can propagate everywhere at once. If clients cache policies, know which caches are trusted and whether they can be tampered with.

Requirements:

- Authenticate clients by workload identity and scope access to project/environment.
- Enforce TLS and endpoint allowlists; disallow redirects to unauthorized origins.
- Include version/digest and signatures or authenticated channels on policy responses.
- Separate read, publish, approve, and administer permissions.
- Audit requests, served policy versions, and configuration edits.
- Keep bundles immutable; never overwrite published contents.
- Enforce digests, expirations, and explicit stale/offline rules on caches.
- Maintain a process to revoke faulty versions and publish replacements.

If the policy service is unavailable, behave according to defined fail modes. For mandatory production gates, never silently fall back to an empty policy or permissive profile. If using a last-known-good cache, verify signature/digest and bound usage duration.

## 18. Fail-Open, Fail-Closed, and Policy-Unavailable States

Policy engines can fail due to timeouts, network issues, schema mismatches, invalid signatures, or missing bundles. Distinguish policy execution errors from `allow` decisions.

| Scenario | State | Suggested handling |
|---|---|---|
| Policy loaded and verified cleanly, zero violations | `ALLOW` | Proceed if other gates pass |
| Policy detects violation | `DENY` | Block and store finding |
| Policy bundle missing or digest mismatch | `INVALID_POLICY` | Reject bundle; hold gate |
| Policy service timeout | `UNAVAILABLE` | Bounded retry or verified cache per policy |
| Incompatible schema | `INCOMPATIBLE` | Do not guess semantics; hold gate and update consumer |
| Expired cache | `STALE_POLICY` | Do not pass production if exceeding limits |
| No policy configured | `NO_POLICY` | Never treat as allow; require config/owner |

Fail-closed does not require halting all development work. Experimental builds may run in isolated environments in a degraded state, yet production promotion or deployment must not proceed when mandatory gates cannot make reliable decisions. All fail-open exceptions require scope, expiration, approver, and auditing.

## 19. Testing Policies Before Release

A policy change can flip gate outcomes across thousands of repositories. Test both logic and impact before publishing.

Test types:

- **Schema validation:** policy matches schema and supported engine version.
- **Unit/fixture tests:** violating inputs deny; valid inputs allow.
- **Negative tests:** policy cannot be bypassed via missing fields, nulls, casing, or nested configs.
- **Regression tests:** previously blocked findings do not accidentally flip to allow.
- **Mutation tests:** drop rules, swap comparators, or invert conditions to verify tests catch regressions.
- **Historical replay:** run candidate policies against sanitized historical reports.
- **Canary:** roll out initially to owner-backed canary repositories/environments.
- **Performance tests:** verify policies do not time out or reduce coverage.

Example fixture test table:

| Input fixture | Expected outcome |
|---|---|
| Critical finding on production image | Deny |
| High finding with unexpired, digest- and scope-matching exception | Allow with exception |
| Expired exception | Deny or hold |
| Finding on a digest different from exception | Deny |
| Policy input missing severity | Unknown/deny per schema |
| Malformed scanner report | Hold/deny; never evaluate as zero findings |
| Missing policy bundle | Hold; never use empty policy |

Policy tests must run in protected workflows. Policy editors must not unilaterally delete tests or alter expected outputs without corresponding reviews.

## 20. Controlled Policy Release Workflow

A policy release can follow this flow:

```mermaid
flowchart TD
    A[Propose policy change] --> B[Owner and threat-impact review]
    B --> C[Schema, unit, negative, and regression tests]
    C --> D[Historical report replay and canary]
    D --> E{Approver approves?}
    E -- No --> F[Revise or reject]
    E -- Yes --> G[Build policy bundle]
    G --> H[Compute digest and sign with release identity]
    H --> I[Publish immutable version]
    I --> J[Consumers verify signer and digest]
    J --> K[Roll out by environment]
    K --> L[Monitor decisions and roll back if needed]
```

Release steps must record source commit, reviewers, test reports, bundle digest, signer, timestamp, and updated consumer list. Never update production bundles by modifying objects in place.

## 21. Separating Proposer, Approver, and Releaser

For broad-impact changes, enforce separation of duties. Policy authors should not be final approvers; the release service signs bundles after verifying criteria rather than giving authors private keys.

Reference separation:

- Policy author opens pull requests and explains changes.
- Domain owner reviews rule impact within their scope.
- Security approver evaluates major threshold, suppression, or exception changes.
- CI policy-test identity executes tests and emits results.
- Release identity signs vetted/tested bundles.
- Policy administrator manages permissions and trust stores with separate auditing.
- Consumers hold only read and verification permissions.

In small teams, one person may wear multiple hats yet should never self-approve sensitive changes. Apply compensating controls such as independent approvers, dual control, or reviews from another governance group.

## 22. Protecting Bypass and Break-Glass Privileges

Administrators or owners may hold permissions to bypass required checks, force-merge, or execute emergency deployments. These operational privileges cannot always be eliminated, but must be constrained and audited.

Break-glass should require:

- Strongly authenticated individual/workload identity; no shared accounts.
- Justification, ticket/incident ID, and exact resource/release scope.
- Short, auto-expiring duration.
- Independent approver when feasible; if emergencies cannot wait, mandatory post-incident review.
- Audit events immune to deletion or modification by the actor.
- Notifications to security/platform owners.
- Post-event review and revocation of temporary access.

Never use break-glass to make permanent policy changes. If a threshold continually blocks valid work, open a normal policy change with data and tests. Bypasses must retain status `BYPASSED_WITH_APPROVAL`, never logged as normal passes.

## 23. Managing Policy Rollbacks

New policies can cause widespread false positives, timeouts, or erroneous blocks. Maintain a rollback plan without reverting to a weak or unproven policy.

Safe rollback:

- Revert only to a previously signed, immutably stored bundle version.
- Log rationale, approver, and rollback scope.
- Verify digest/signer of the prior version just like a new release.
- Identify artifacts/releases evaluated under the faulty policy and determine if re-evaluation is needed.
- Never delete audit records of the rolled-back version.
- Fix the policy and test thoroughly before rolling forward again.

If rolling back because a policy was overly permissive or missed a rule, re-evaluate artifacts allowed during that window. Never merely flip a pointer to an old version and consider the incident closed.

## 24. Auditing Every Change Affecting Gate Decisions

Audits must answer who changed what, where it changed, who approved it, which policy version ran, and which decisions were affected.

Records should capture:

- Actor identity, role, and authentication context.
- Policy ID, repository/path, or remote object.
- Before and after revisions/digests.
- Changed fields: thresholds, rules, suppressions, exceptions, workflows, or trust settings.
- Pull request/change ticket and reviewers/approvers.
- Test runs, test results, and release ID.
- Effective time, rollout scope, and consumers.
- Affected decisions or counts of re-evaluated artifacts/resources.
- Bypasses/break-glass, rationale, and expirations.

Store logs where policy authors or runners cannot arbitrarily modify them. Never log secrets, private keys, or tokens. References to PRs, bundles, and test reports are useful if those targets have matching retention.

## 25. Binding Policy Revisions to Every Security Gate Decision

An `ALLOW` outcome is interpretable only when knowing which policy produced it. The same report might pass under an old threshold and deny under a new threshold. Therefore, decision records must bind to policy digest/revision and engine version.

Decision metadata should include:

- Artifact digest or resource snapshot ID.
- Source commit/workflow run.
- Policy ID, revision, bundle digest, and signer.
- Engine/version, schema version, and evaluation timestamp.
- Threshold profile and suppression/exception references.
- Scanner report references and execution/coverage/freshness status.
- Decision: allow, deny, hold, allow with exception, or bypassed.
- Rule IDs driving the decision and rationale.
- Environment and deployment target.

Never record merely `security_gate=passed`. If policy updates after an artifact builds, re-evaluating reports or rescanning may be needed depending on rule edits and freshness. Historical decisions stay archived, yet do not automatically qualify new deployments.

## 26. Example Controlled Threshold Configuration

The example below illustrates a versioned, explicitly scoped policy profile:

```yaml
apiVersion: security.example.internal/v1
kind: PipelinePolicy
metadata:
  name: production-release
  version: "4.2.0"
spec:
  scope:
    environments: ["production"]
    artifactTypes: ["container-image", "package"]
  vulnerability:
    blockSeverities: ["CRITICAL", "HIGH"]
    maxCvss: 8.9
    requireCurrentAdvisoryData: true
  evidence:
    requireSignature: true
    requireProvenance: true
    requireSbom: true
    requireScanCompletion: true
  exceptions:
    requireApprover: true
    maxDurationDays: 14
    bindToArtifactDigest: true
```

This is an illustrative schema, not a standard format for a specific scanner or policy engine. `maxCvss` does not replace severity rules; policies must define handling for findings lacking CVSS, known-exploited advisories, and unscored rules. Production profiles must be reviewed against real threat models rather than copying example numbers verbatim.

## 27. Preventing Threshold Overrides via Command Line

A policy file may mandate `CRITICAL`, yet the workflow invokes the scanner with `--severity HIGH` or `--ignore-unfixed`, changing the outcome. Determine whether each tool prioritizes config files, environment variables, or CLI flags.

Controls:

- Centralize command/config generation inside a protected adapter.
- Disallow jobs from passing arbitrary options to production gate scanners.
- Allowlist non-weakening options; reject unknown options.
- Log the effective command/config after redacting secrets.
- Test conflicts among config files, environment variables, and CLI flags.
- Verify wrappers do not silently drop options on parse failures.
- Separate exploratory scans from authoritative scans used for release decisions.

If a scanner supports named profiles/configs, the policy service should choose the profile by environment and distribute versioned references. Jobs may only select targets; never let them lower severity thresholds or swap suppression files.

## 28. Controlling Caches for Policies and Rule Bundles

Caching speeds up policy loading but risks serving stale versions or poisoned bundles. Separate policy caches from build/dependency caches.

Requirements:

- Cache keys include policy ID, version/digest, and engine compatibility.
- Cache only bundles with verified signatures and digests.
- Never share writable caches between untrusted jobs and release jobs.
- Enforce cache expirations and maximum staleness by environment.
- Support cache invalidation or denylisting when a policy is revoked.
- Log the actual loaded digest, not merely the cache key.
- On cache miss when the service is unavailable, return `UNAVAILABLE`; never substitute an empty bundle.

Never key caches solely by `production-policy`; contents can change without the key changing. If a cached bundle's digest mismatches the expected digest, reject it even if present in cache.

## 29. Policy Changes Affecting Many Repositories

A shared rule can impact hundreds of repositories. Rollouts need a strategy avoiding both abrupt breakage and control gaps.

Rollout workflow:

1. Run candidate policies in report-only mode against historical data.
2. Analyze new findings, impacted repositories/resources, and false positives.
3. Select a canary group with clear owners representing diverse workloads.
4. Run old and new policies in parallel and log decision diffs.
5. Review allow/deny shifts and refine rules where justified.
6. Approve release, sign bundle, and roll out by environment.
7. Monitor deny rates, unknown rates, exceptions, and remediation times.
8. Halt rollout or roll back if unexpected policy defects appear.

Report-only mode must never serve as a required release gate. After canary validation, switch to enforcement on schedule and communicate effective timestamps clearly. If a new policy turns an already-allowed artifact into deny, define rules for pending deployments and running workloads.

## 30. Testing Against Unauthorized Policy Modification

Beyond testing rule logic, test the governance controls themselves:

- Pull requests modifying thresholds without a code owner must be blocked from review/merge.
- Self-approved PRs or stale approvals after new commits must not count.
- Candidate workflows cannot write production policy bundles.
- Untrusted jobs cannot modify protected organization/project variables.
- Consumers reject bundles with mismatched digests or unapproved signers.
- Mutating a tag does not cause consumers to load unexpected policies.
- Policy service timeouts do not fall back to empty policies or out-of-scope fail-open behavior.
- Expired or digest-mismatched exceptions have no effect.
- Admin bypasses emit audit events and are never recorded as routine passes.
- Rollbacks use only signed, immutably stored bundles.

Execute tests using canary repositories, identities, and bundles. Never test bypasses against real production pipelines handling live releases. Retain test outputs as evidence of control design.

## 31. Policy Change Review Checklist

Before merging or releasing a new policy, reviewers should confirm:

- [ ] Policy source and owner are identified; target revision is protected.
- [ ] Change rationale and threat/risk context are documented.
- [ ] Before/after thresholds and impacted findings are listed.
- [ ] Suppressions/exceptions include scope, owner, approver, and expiration.
- [ ] Change does not drop coverage or skip mandatory scanners.
- [ ] Workflows and adapters still load the exact approved policy revision.
- [ ] Schema, unit, negative, regression, and mutation tests pass.
- [ ] Historical replay/canary results show explainable impact.
- [ ] Policy bundle is built from reviewed commits, signed, and published immutably.
- [ ] Consumers verify signer, digest, and policy version.
- [ ] Rollout/rollback plans and effective timestamps are defined.
- [ ] Audit records capture actor, reviewers, approver, test results, and release reference.

## 32. Threshold and Policy Permission Protection Checklist

Review periodically:

- [ ] Roster of users/teams with write, merge, release, signing, and admin permissions.
- [ ] CODEOWNERS and branch rules enforce required reviews for policies/workflows.
- [ ] Direct pushes, force pushes, and bypasses are restricted.
- [ ] Organization/project variables capable of overriding thresholds are protected.
- [ ] Workflows/reusable workflows and actions/plugins are pinned and reviewed.
- [ ] Policy bundles are versioned, signed, digest-pinned, and immutably stored.
- [ ] Untrusted runners/jobs lack write access to policy repositories, bundles, or trust stores.
- [ ] Remote policy services enforce authn/authz, auditing, and cache freshness.
- [ ] Thresholds, suppressions, and exceptions are managed separately.
- [ ] Exceptions auto-expire and bind to specific digests/resources/environments.
- [ ] Fail-open/break-glass has scope, expiration, approvers, and auditing.
- [ ] Every gate decision logs policy digest, engine version, and effective thresholds.
- [ ] Periodic tests cover unauthorized changes, stale bundles, bypasses, and rollbacks.

## 33. Implementation Principles

Protect policies like privileged artifacts. Identify every configuration source capable of changing gate decisions, establish a clear source of truth, separate policies from untrusted code, and assign distinct permissions to authors, reviewers, approvers, release signers, consumers, and administrators. Protect repositories/workflows with reviews and branch rules; publish immutable, signed, digest-bound bundles; record policy revisions alongside every decision.

Threshold edits require rationale, impact analysis, testing, and independent approval. Suppressions and exceptions must bind to exact findings, artifacts/resources, environments, and expirations. Never allow jobs to override via variables or CLI flags; never load empty policies when services fail; never record bypasses as normal passes. When updating policies, roll out via canary, monitor decisions, and retain rollback capability to verified bundles. These controls ensure security gates enforce organizationally approved standards rather than standards a job can downgrade itself.
