# Managing Policies as Code and Policy Change Permissions

In the `DEVSECOPS_PIPELINE_SECURITY` module, policies determine which pipelines may run, which jobs receive identities, which artifacts are released, and which releases are allowed to modify environments. When policies are scattered across workflows, CI variables, admin consoles, and manual scripts, organizations struggle to know which rules are active, who can modify them, and why a deployment was permitted.

Managing policies as code (policy as code) brings rules into a workflow with versioning, review, testing, release, and rollback. This creates an auditable change history, enables pre-enforcement policy testing, and ensures repositories share consistent baselines. However, the policy repository and policy engine become part of the trust root. Anyone able to edit policies, approve changes, and publish bundles can alter protection conditions across many pipelines simultaneously.

Consequently, policy governance must protect **policy content, configuration data, modification rights, approval workflows, published policy artifacts, and enforcement points**. Every policy version must carry provenance, signature or integrity metadata, test evidence, and an effective scope. Permissions to modify policies must be separated from permissions to consume policies in pipelines and permissions to approve releases.

## 1. What Problems Does Policy as Code Solve?

Policy as code expresses security and governance requirements in a machine-readable, testable, and enforceable format. Policies can describe least privilege, permitted workflow sources, runner pools, provenance requirements, security gates, approval conditions, deployment targets, and exception durations.

When policies are managed as code, an organization can:

- Review changes via pull requests and require domain-expert approvals.
- Run unit tests, schema validation, static analysis, and negative tests before merging.
- Compare policy versions across environments and determine which rules applied.
- Produce immutable artifacts/bundles bound to digests and signatures.
- Roll out under change control to CI admission, release controllers, IAM, or deployment platforms.
- Roll back to known-good versions when a new policy causes outages or weakens protection.
- Audit who proposed, reviewed, approved, released, and altered policy permissions.

Policy as code does not automatically guarantee a policy is correct. A flawed rule tested only with inadequate examples will consistently enforce the wrong behavior. Threat models, owners, representative test cases, and independent reviews remain essential.

## 2. Distinguishing Policy Code, Policy Data, and Policy Decisions

Three components require separate governance:

| Component | Content | Example | Primary Controls |
|---|---|---|---|
| Policy code | Decision logic | Rego rule blocking deploy when provenance is invalid | Review, tests, versioning, and signing |
| Policy data | Data consumed by rules | Permitted workflow list, severity thresholds, environment mappings | Owners, schemas, sources, and access controls |
| Policy decision | Evaluation result for a request | Allow/deny, reason, policy version, and input references | Decision logs, correlation, and evidence |

Changing policy data can weaken protections even without modifying policy code. For instance, adding a workflow to an allowlist, raising an allowed severity threshold, or extending an exception are all policy changes requiring appropriate review.

Never allow an application pipeline to write policy data used to evaluate that same pipeline. Allowlists for workflows, runners, signers, and deploy targets must reside in governed sources with independent trust boundaries.

## 3. Defining Policy Scope and Categories

Before creating a policy repository, identify which decisions require standardization and which systems enforce them.

Common policy categories:

- **Source/workflow policy:** permitted repositories, protected branches/tags, workflow revisions, reusable workflows, actions/plugins, and triggers.
- **Identity/permission policy:** token scopes, OIDC issuers/audiences/subjects, service accounts, IAM roles, and resource permissions.
- **Runner policy:** pools, image digests, executors, isolation, networking, labels, and lifecycles.
- **Build policy:** dependency integrity, toolchains, reproducibility, build isolation, and provenance.
- **Artifact/release policy:** digests, signatures, SBOMs, vulnerability evidence, licenses, and registry immutability.
- **Deployment policy:** target allowlists, environment approvals, rollouts, migrations, rollbacks, and deployment identities.
- **Exception policy:** scope, owners, approvers, expiry, compensating controls, and revocation conditions.
- **Audit policy:** mandatory events, retention, integrity, access, and telemetry health.

Each policy should have a clear purpose and be enforced at the appropriate boundary. Avoid dumping all logic into one monolithic file where minor edits require write access to the entire control plane.

## 4. Designing the Policy Repository and Trust Boundary

A policy repository holds logic or data governing pipeline privileges. Protecting this repository is equivalent to protecting a security control component.

Minimum requirements:

- Dedicated repository or protected directory with explicit ownership.
- Only policy maintainers may propose changes to policy code and policy data.
- Enable protected branches/rulesets, required reviews, and trusted-system-managed status checks.
- Use CODEOWNERS or equivalent for policies, schemas, allowlists, and exception directories.
- Never permit automated bots to self-approve changes they open.
- Never let application pipelines write directly to the policy repository.
- Protect tag/release refs and prevent overwriting published policy versions.
- Audit all changes to memberships, permissions, branch protections, and deploy keys.
- Separate repository administration from policy bundle signing/publishing permissions whenever possible.

Even when the policy repository resides within the organization, verify actors and trust conditions. An internal repository is not automatically trustworthy if external contributors or untrusted workflows can write to it.

### Separating Policy Authoring from Policy Consumption

Application pipelines should only read published policy bundles. They do not need permissions to edit policy source, alter allowlists, or create exceptions. Policy engines may cache verified bundles, provided they check versions/freshness and never silently fall back to older policies when an approved decision is absent.

## 5. Policy Change Permissions and Separation of Duties

No single person or service principal should be able to edit, self-approve, and release production policies. Separate roles by impact level.

| Role | Appropriate Permissions | Should Not Hold by Default |
|---|---|---|
| Policy author | Create branches/PRs and propose policy changes | Self-approve or publish production policies |
| Policy reviewer | Review logic, tests, threat impact, and data changes | Push directly to protected branches |
| Security approver | Approve changes affecting security baselines | Deploy outside audited release flows |
| Policy release operator | Release approved bundles and sign | Alter source or skip tests |
| Policy engine identity | Read published bundles and evaluate | Write policy source or grant admin rights |
| Platform administrator | Operate policy infrastructure under change control | Self-exempt controls without audit |
| Auditor | Read history, evidence, and decision logs | Edit policies or delete evidence |

Changes that relax permissions, add signers, reduce scan requirements, or expand production targets require independent review by the security owner. Changes to policy engines, trust roots, or signing keys require special procedures and potentially two-person approval.

### Permissions Must Be Verified at the Control Plane

CODEOWNERS or reviewer lists in a repository work only if the platform enforces them. Check admin bypass rights, ruleset-editing rights, required-check overrides, app/token management rights, and audit deletion rights. If administrators can bypass checks, log and alert on every use.

## 6. Policy Change Workflow

Policy changes should follow a standard workflow from proposal to release:

1. Open a change request stating objective, rationale, scope, and affected threats/controls.
2. Open a pull request with clear diffs for policy code and policy data.
3. Validate schemas, formatting, dependencies, and policy bundle structure.
4. Run unit, regression, negative, and compatibility tests.
5. Assess impact on pipeline groups, releases, and environments consuming the policy.
6. Obtain reviews from policy owners and appropriate security approvers.
7. Merge into the protected branch once required checks pass.
8. Build an immutable policy bundle with digest and provenance.
9. Sign the bundle using a separately managed signing identity.
10. Promote through staging/canary to production per release policy.
11. Record the active policy version/digest at every enforcement point.
12. Monitor decisions, false positives, deny spikes, and drift; roll back if needed.

Never release directly from a proposer's branch. Production bundles must build from merged revisions with verified provenance.

## 7. Policy Schemas and Structure

Schemas define valid data structures, types, required fields, enums, and versions. Schemas catch misconfigurations before policies take effect.

Example policy structure:

```yaml
apiVersion: security.example.internal/v1
kind: PipelinePolicy
metadata:
  name: production-release
  version: 4
  owner: platform-security
  effectiveFrom: "<UTC_TIMESTAMP>"
spec:
  source:
    repositories:
      - "scm.example.internal/platform/payments-api"
    protectedRefs:
      - "refs/heads/main"
    allowedWorkflowDigests:
      - "sha256:<WORKFLOW_DIGEST>"
  artifact:
    requireDigest: true
    requireVerifiedProvenance: true
    requireSbom: true
    requireCurrentSecurityEvidence: true
  deployment:
    environments:
      - staging
      - production
    productionApprovalCount: 2
    requireDigestBoundApproval: true
  exceptions:
    requireOwner: true
    requireExpiry: true
```

This example is illustrative, not a standard schema. Define exact data types, field semantics, verification sources, and default behaviors. Placeholder digests are invalid for deployment. Unknown fields or unsupported versions should be rejected under strict policies rather than silently ignored.

### Defaults Must Be Fail-Safe

Missing fields must never default to `allow`. For example, omitting `requireVerifiedProvenance` must not lead the policy engine to infer provenance is optional. Enforce mandatory schemas, default deny for privileged actions, and `UNKNOWN` when data is insufficient.

## 8. Writing Deny-by-Default Policies

Policies should explicitly state allowed conditions and deny whenever critical data is missing or unverifiable.

Principles:

- Allowlist specific resources/identities rather than broad wildcards.
- Reject unrecognized workflows, runners, signers, or targets.
- Distinguish `allow`, `deny`, and `unknown`; never convert evaluation errors into allows.
- Never trust caller-asserted booleans or claims without verifying their origin.
- Check effective permissions at target systems rather than only reading YAML.
- Return reason codes in policy decisions so operators understand denials.
- Fail closed on privileged actions when the policy engine errors or bundles are missing.
- Maintain a separate break-glass procedure rather than embedding broad bypasses in main rules.

Design fail-closed behavior to avoid unnecessary disruption across unrelated operations. Read-only/report-only tasks may continue in some cases, but never grant publish, signing, or production deployment when policies cannot be verified.

## 9. OPA/Rego Example for Deployment Decisions

OPA/Rego is one way to implement policy as code. The following example illustrates minimum conditions for allowing a production deployment:

```rego
package pipeline.production

default allow := false

allow if {
    input.request.environment == "production"
    input.source.repository_id == data.trusted.repositories[_]
    input.source.ref in data.trusted.production_refs
    input.workflow.digest in data.trusted.workflow_digests
    input.runner.pool in data.trusted.production_runner_pools
    input.artifact.digest == input.provenance.subject_digest
    input.provenance.verified == true
    input.security_gate.result == "pass"
    input.security_gate.policy_version == data.policy.security_gate_version
    input.approval.verified == true
    input.approval.artifact_digest == input.artifact.digest
    input.approval.environment == "production"
}

deny contains "artifact_digest_mismatch" if {
    input.artifact.digest != input.provenance.subject_digest
}

deny contains "approval_not_bound_to_artifact" if {
    input.approval.artifact_digest != input.artifact.digest
}
```

This is a conceptual example. In production, `verified` must not be accepted simply because a caller set it to `true`; an independent verifier must validate signatures/attestations and supply trusted inputs. Allowlist data must be independently governed. Test missing fields, wrong types, duplicate claims, expired approvals, and unsigned policy data.

### Separating Policy Evaluation from Evidence Verification

OPA evaluates verified inputs, but does not automatically verify every signature or artifact origin on its own. Build a trusted verifier to validate attestations, signers, issuers, sources, workflows, and digests, then pass sourced outputs into policy inputs. Record references to raw evidence for audits.

## 10. Testing Policies

Policy tests must validate both allowed cases and cases requiring denial. A suite containing only positive cases can overlook overly permissive rules.

Test categories:

- Schema validation: missing fields, unknown fields, wrong types, invalid versions, and out-of-bounds values.
- Unit tests: minimal inputs and expected outcomes for every allow/deny rule.
- Negative tests: invalid sources/refs, runners, signers, digests, environments, or approvals.
- Regression tests: ensuring prior behavior does not shift unexpectedly.
- Boundary tests: expired timestamps, severity thresholds, wildcard scopes, and empty lists.
- Mutation tests: dropping conditions, flipping comparisons, or altering defaults; tests must fail.
- Integration tests: verifying policy engines, identity providers, artifact verifiers, and deployment controllers work together.
- Compatibility tests: confirming new policy versions handle supported client/input versions.
- Performance tests: measuring latency, caching, and load on admission paths.

### Example Test Table

| Case | Expected Outcome |
|---|---|
| Workflow digest allowlisted, artifact/provenance match, valid approval | Allow |
| Unrecognized workflow digest | Deny |
| Artifact digest differs from provenance subject | Deny |
| Approval belongs to a different digest | Deny |
| Expired approval or wrong environment | Deny |
| Security gate report missing policy version | Unknown/Deny per action |
| P0-pool runner requests production deploy | Deny |
| Policy bundle lacks valid signature | Do not load bundle |
| Policy engine times out during deploy | Fail closed |
| Policy input has unknown fields or wrong types | Reject/Unknown |
| Exception expired | Deny or fall back to baseline |

## 11. Static Analysis and Policy Linting

Beyond behavioral tests, inspect policy source to detect risky patterns:

- Overly broad allow rules or wildcards on repositories, subjects, environments, or resources.
- `default allow` on privileged actions.
- Critical conditions bypassed when inputs omit fields.
- Exceptions lacking expiry or scope.
- Policy data containing tokens/secrets or unnecessary personal data.
- Unpinned dependencies in policy engines or plugins.
- Untested rules or tests missing deny-path coverage.
- Debug logging capable of dumping sensitive inputs.
- Policy bundles including files from mutable or unverified sources.

Lint rules need owners and versions. Never let policy authors modify lint requirements to make their own changes pass. Required checks must be enforced in repositories/platforms with independent trust.

## 12. Managing Policy Dependencies and Toolchains

Policy engines, plugins, schema validators, test frameworks, and build tools are trust-root dependencies. If altered, policy outcomes can change even when policy source remains untouched.

- Pin dependencies by version and checksum/digest.
- Record engine, plugin, schema, and build-environment versions.
- Scan dependencies and licenses per platform policy.
- Separate dependency-download privileges from policy-bundle publish privileges.
- Never load arbitrary plugins at production policy evaluation time.
- Use dedicated runners/toolchains for policy releases.
- Generate SBOMs/provenance for policy bundles governing privileged actions.
- Verify compatibility when upgrading engines; run full regression/mutation suites.

If an engine version changes, identical policy source can yield different results. Log the engine version in decision records to reproduce decisions.

## 13. Building, Signing, and Releasing Policy Bundles

Merged policy source is not yet a production policy. A dedicated build and release flow must construct an integrity-protected bundle.

Standard flow:

1. Check out policy source from a protected commit SHA.
2. Validate schemas and dependency locks.
3. Run unit, negative, regression, mutation, and compatibility tests.
4. Build the bundle in a supported format/version.
5. Generate digest and provenance bound to source commit, workflow revision, and engine/schema versions.
6. Sign the bundle with a separately managed signing service/KMS or workload identity.
7. Upload to an immutable, access-controlled policy registry.
8. Record the release, approver, policy version, and digest.
9. Promote the signed bundle through staging/canary to production.
10. Verify digest/signature at each enforcement point before loading.

Never use long-lived private signing keys stored in repository variables. Never let pull-request jobs sign production policy bundles. Grant signing identities only to release jobs running from protected workflows/refs after approval.

### Immutable Policy Bundles

Published versions must be referenced by digest or immutable version ID. Never overwrite an existing bundle under the same version. When fixes are needed, publish a new version and record the superseding relationship. Consumers must know the exact bundle loaded.

## 14. Environment Promotion

Policies must be tested in staging before broad rollout. Promotion should advance the exact same bundle digest rather than rebuilding per environment.

| Environment | Purpose | Controls |
|---|---|---|
| Development | Author and experiment with rules | Synthetic data, no production decision power |
| Policy test | Run test fixtures and integration tests | Fixed engine/version, retained test evidence |
| Staging/canary | Observe decisions on representative workloads | Bounded shadow/report mode, never weakens existing controls |
| Production | Live enforcement | Signed bundle, approvals, rollout, and rollback plan |

Canary environments can evaluate new policies in shadow mode to compare decisions against current versions. If a new policy would deny valid requests or allow previously blocked ones, triage before promoting. Never use shadow mode to grant actual permissions.

## 15. Safe Policy Rollback

Rolling back a policy is privileged because it restores older rules that may carry outdated allowlists or security gaps.

Rollback procedure:

- Identify the incident and affected policy version/digest.
- Select a prior version still approved by the security owner and unrevoked.
- Verify that the prior version remains compatible with current threats, signers, trust roots, and resource inventories.
- Approve the rollback under separation of duties.
- Promote the older bundle via normal signing/verification procedures.
- Record rationale, actor, target, before/after digests, and timestamp.
- Monitor decisions and re-evaluate affected pipelines/releases.
- Produce a proper fix and release a replacement; never leave temporary rollbacks indefinite.

Never roll back by disabling the policy engine or setting `default allow`. If the current bundle fails to load, enforcement points must either use an approved last-known-good bundle within freshness policy or deny privileged actions.

## 16. Permissions to Modify Policy Data and Allowlists

Policy data can be as risky as policy code—for example, adding a trusted repository, allowing a new signer, adding a production runner pool, or raising a severity threshold.

For each data category, define:

- Authority source and owner.
- Who may create, edit, delete, and approve.
- Valid schemas and constraints.
- Whether security/platform review is required.
- How rationale and scope accuracy are proven.
- How data is versioned and restored.
- Which systems may read and cache it.

Never allow a repository to declare itself trusted via metadata inside that same repository. Never let PR workflows add signers or runners to allowlists. Onboard repositories through a dedicated registration workflow with owners, reviews, and evidence.

## 17. Managing Exceptions via Policy as Code

Exceptions should be schema-bound records with defined lifecycles, not workflow comments or hardcoded temporary conditions.

An exception record requires:

- Unique ID and exempted control.
- Specific pipeline/project/job/environment/resource.
- Owner, approver, and change/risk reference.
- Rationale, impact, and compensating controls.
- Start date, expiry, and review schedule.
- Early-revocation conditions.
- Applicable policy version and audit history.

The policy engine must validate expiry, scope, and approvers from protected data sources. Never accept caller-supplied `exception=true`. Exceptions must never waive non-waivable requirements such as artifact integrity or identity verification unless governed by a separately approved incident/break-glass procedure.

### Do Not Expand Exception Scope

A staging exception does not apply to production. An exception for one workflow revision does not apply to every workflow in a repository. Re-evaluate exceptions whenever source, artifact digests, runner pools, or risk contexts change.

## 18. Governing Policy Modification Rights in GitHub

In GitHub, use protected branches/rulesets, required reviews, CODEOWNERS, and required status checks to protect policy repositories.

Example CODEOWNERS:

```text
# Policy code and policy data require platform-security review.
/policies/                 @org/platform-security
/data/trust-allowlists/    @org/platform-security @org/iam-owners
/schemas/                  @org/platform-security
/exceptions/               @org/security-risk-approvers
/.github/workflows/        @org/platform-security
```

Team names are placeholders to replace with real teams. Configure rulesets to require code-owner review plus at least one independent reviewer, and enforce system-managed required checks. Restrict ruleset bypasses, branch/tag deletions, and CODEOWNERS edits. Audit all team-membership and ruleset changes.

### Do Not Trust Checks Defined by the PR Itself

If a PR can modify workflows to skip policy tests, required checks must be configured at the control plane and run from protected workflows/reusable workflows. Changes to policy workflows must be reviewed by the pipeline-security owner. Never allow write-privileged bots to self-merge PRs without independent approval.

## 19. Policy Governance in GitLab and Jenkins

GitLab:

- Protect branches/tags storing policies and configure approval rules for policy paths.
- Restrict Maintainer/Owner roles and permissions over group/project variables.
- Protect runners, environments, CI/CD variables, and job-token allowlists.
- Monitor include templates and component references; pin versions/revisions.
- Prevent merge-request pipelines from modifying policies and self-updating trusted baselines.
- Use audit events to track membership, protected branch, runner, and variable changes.

Jenkins:

- Store shared libraries/policy source in protected repositories and pin revisions.
- Restrict Configure, Script Approval, Manage Credentials, and plugin management permissions.
- Isolate policy-release folders/jobs from contributor validation jobs.
- Manage plugin/engine versions and agent images under change control.
- Log input/release approvers, job-config edits, and credential access.
- Prevent PR Jenkinsfiles from running with permissions to edit policies or sign bundles.

Feature specifics depend on platform version and configuration. Verify effective permissions and audit behavior on the live instance rather than relying solely on role names or UI settings.

## 20. Protecting the Policy Engine and Enforcement Points

Policy source may be secure, yet decisions remain untrustworthy if the policy engine is tampered with or an enforcement point loads the wrong bundle.

Engine controls:

- Engine binaries/container images maintain digests, provenance, and patching processes.
- Engine configs and plugins are managed as code with review.
- Load bundles only from allowlisted registries/sources.
- Verify signatures/digests before loading and log the running version.
- Limit bundle read access; engines have no write access to policy source.
- Emit decision logs containing policy version, input references, and reason codes.
- Never log secrets or full sensitive inputs.
- Health checks and telemetry detect stale or non-responsive engines/bundles.
- Fail closed for publish/sign/deploy when policies cannot be verified.

### Policy Decisions Must Be Reproducible

Record policy bundle digest, engine version, schema version, input/evidence references, decision, and timestamp. If retaining full inputs, redact secrets and sensitive fields. A decision record containing only `allow=true` without policy version or rationale is insufficient for audits.

## 21. Policy Caching and Freshness

Caching policy bundles lowers latency, yet stale policies may continue permitting newly forbidden actions.

- Cache by immutable digest/version, never by mutable tags.
- Record fetch time, verification time, and active version.
- Enforce TTL/freshness requirements aligned with risk.
- Maintain invalidation or version denylists when policies are revoked.
- Never fall back to the latest bundle if signatures or provenance fail verification.
- When registries are unreachable, permit last-known-good bundles only within policy-approved windows.
- After TTL expiration, halt privileged actions if new policies cannot be verified.
- Track which enforcement points run older versions.

Never allow indefinite stale caching in the name of availability. Read-only operations may have evaluated fallbacks; production deployments or admin privileges demand stricter freshness.

## 22. Auditing Policy Changes and Decisions

Audits must link source modifications to published bundles and runtime decisions.

Record:

- Change request, PR/MR ID, author, reviewer, approver, and timestamps.
- Repository ID, source commit SHA, policy file/path, and diff digest.
- Schema version, policy engine version, and dependency/toolchain versions.
- Test suite/version, test results, and critical coverage.
- Bundle digest, provenance, signer identity, and registry reference.
- Approval/release records, rollout stages, and environments.
- Enforcement point, active policy version/digest, and decision outcomes.
- Added/modified/removed exceptions and their approvers.
- Rollback/revocation events, rationale, actors, and replacement versions.

Audit stores must sit outside the delete/edit permissions of policy authors and policy release jobs. Store raw events, normalized events, and correlation IDs. Never record secrets, private keys, or tokens in diffs/logs.

## 23. Monitoring Drift and Unenforced Policies

Policy as code does not guarantee every system runs the latest policy. Enforcement points can disconnect, exceed cache TTLs, load wrong bundles, or suffer out-of-band configuration edits.

Continuous assessment should check:

- Whether running bundle digests appear in the release inventory.
- Whether engine versions and configs match baselines.
- Whether enforcement points verify signatures and freshness.
- Whether any pipeline bypasses policies or calls target systems directly.
- Whether policy decision logs are complete and reaching the audit store.
- Whether allowlist/exception data changed out of band.
- Whether any revoked bundle version remains in use.
- Whether any enforcement points missed updates or run outdated versions.

Upon detecting drift, assess impact and affected capabilities. Quarantine enforcement points, block privileged actions, or restore configs via reviewed releases. Never auto-promote drifted state as the new baseline.

## 24. Emergency Changes and Break-Glass Policies

An incident may require rapid policy updates—such as revoking a compromised signer or blocking an exploited workflow. Emergency paths must be fast while preserving audits and permission controls.

- Designate an incident commander or security authority authorized to trigger the path.
- Identify affected policies/resources/actions and an emergency duration.
- Apply minimal, narrowly scoped changes with second-person review whenever feasible.
- Create a dedicated record noting rationale, actor, approver, and evidence.
- Sign and release the policy hotfix using a managed emergency identity.
- Verify the bundle and roll out to required enforcement points.
- Revoke break-glass credentials/permissions immediately upon completion.
- Conduct post-review, convert the change into a formal PR, and run regression tests.
- Review decisions/deployments that occurred during the emergency window.

Never use break-glass to disable all policies or set `default allow`. For emergency containment, publish a narrow deny rule with expiry/review; audit every bypass.

## 25. End-to-End Testing of the Policy Pipeline

Test the entire lifecycle, not merely the evaluation function:

1. Authors cannot self-approve their own policy changes.
2. PRs missing code-owner review cannot merge.
3. Failing policy tests fail required checks.
4. Allowlist or exception edits route through appropriate reviewers.
5. Release jobs run only from protected revisions and never accept PR source.
6. Bundles are signed; flipping one byte breaks digest/signature verification.
7. Enforcement points reject unsigned, revoked, or TTL-expired bundles.
8. Policy engine timeouts block publish/deploy.
9. Rollbacks permit only approved, unrevoked versions.
10. Audit records link PRs, commits, bundle digests, signers, rollouts, and decisions.

Add tests for admin bypasses, reviewer membership changes, CODEOWNERS edits, required-check changes, and release workflow modifications. These tests validate governance trust boundaries, not just policy logic.

## 26. Policy Governance Metrics

Monitor quality and coverage:

- Percentage of policies with owners, approvers, versions, and review schedules.
- Percentage of policy code/data tested with negative/mutation coverage.
- Percentage of policy bundles with provenance, signatures, and immutable digests.
- Number of enforcement points running stale or unverified bundles.
- Time from merge to production promotion.
- Percentage of policy changes receiving security review when required.
- Frequency of admin bypass or break-glass usage.
- Counts of active, expiring, and overdue exceptions.
- Counts of `UNKNOWN`, `DENY`, and engine errors per policy version.
- Time to detect and remediate policy drift.
- Number of rollbacks/hotfixes and root causes.
- Percentage of deployments traceable to applied policy digests.

Do not optimize release speed by dropping reviews or skipping security tests. If promotion lags, improve tests, ownership, and automation while preserving required approvals.

## 27. Common Governance Pitfalls

| Pitfall | Consequence | Remediation |
|---|---|---|
| Policies scattered across workflows | Hard to know active rules | Centralize source and versioning |
| Policy authors self-approve and release | One person can weaken controls system-wide | Separation of duties and independent approval |
| Protecting policy code but not policy data | Allowlists/thresholds altered unreviewed | Govern data as code and audit |
| Required checks defined by PR | PR can drop its own checks | Enforcement in independent control plane |
| Policy bundles using mutable tags | Consumers may load altered content | Immutable digests and signature verification |
| Untested deny/unknown paths | Missing data treated as allow | Default deny and negative tests |
| Trusting caller-supplied booleans | Forged evidence passes gates | Independent verifier and sourced inputs |
| Unpinned engines/plugins | Policy outputs shift unexpectedly | Pin dependencies, log versions, and scan |
| Indefinite policy caching | Revoked rules remain active | TTLs, revocation, and freshness checks |
| Rolling back to outdated policies | Reopens old vulnerabilities | Validate version, threats, and approval before rollback |
| Exceptions without expiry | Bypasses become permanent | Mandatory schema expiry and auto re-evaluation |
| Unaudited policy decisions | Cannot explain why deploys ran | Decision records and correlation IDs |

## 28. Policy-as-Code Management Checklist

- [ ] Policy repository has an owner and trust boundary independent of application pipelines.
- [ ] Policy code, data, schemas, allowlists, and exceptions are all protected.
- [ ] Author, reviewer, approver, release operator, and auditor roles are separated.
- [ ] Branch protection, CODEOWNERS, and required checks are enforced at the control plane.
- [ ] Policy changes have change requests, threat impacts, and appropriate reviews.
- [ ] Schemas are strict, versioned, and reject unsupported fields/types.
- [ ] Privileged actions default to deny; `UNKNOWN` is never treated as allow.
- [ ] Unit, negative, regression, mutation, integration, and compatibility tests run.
- [ ] Policy engines, plugins, schemas, and toolchains are pinned and inventoried.
- [ ] Bundles build from protected commits with digests, provenance, and signatures.
- [ ] Bundle versions are immutable and promotions advance the same digest.
- [ ] Enforcement points verify signers, digests, versions, and freshness.
- [ ] Decision logs include policy versions, reason codes, and evidence references.
- [ ] Exceptions specify scope, owner, approver, compensating controls, and expiry.
- [ ] Rollbacks use still-approved versions; break-glass triggers post-audit.
- [ ] Continuous assessment detects stale bundles, bypasses, and policy drift.
- [ ] Audit stores remain outside edit/delete access of policy authors and release jobs.

## 29. Self-Assessment Questions

1. Where do policy code and policy data reside, who can edit them, and who can release them?
2. Can one person open a PR, approve it, and deploy a production policy?
3. Are allowlists for repositories, workflows, runners, signers, and targets reviewed like policy code?
4. When policy inputs lack evidence or contain unknown fields, what does the engine return?
5. How do you prove a running policy bundle matches the reviewed and signed bundle?
6. Can enforcement points use stale policy caches indefinitely?
7. Can application workflows alter policy engine configs or swap bundle sources?
8. Are exception scopes and expirations verified against authoritative sources?
9. During a rollback, who confirms the prior version remains safe against current threats?
10. Do audits link policy changes, test evidence, approvals, bundle digests, signers, rollouts, and deployment decisions?

Managing policies as code makes pipeline protection rules versioned, reviewable, testable, and consistently releasable. When modification rights are separated, bundles carry provenance and signatures, enforcement points verify versions and freshness, and exceptions and rollbacks are audited, policy becomes a trustworthy control plane for the entire CI/CD lifecycle.
