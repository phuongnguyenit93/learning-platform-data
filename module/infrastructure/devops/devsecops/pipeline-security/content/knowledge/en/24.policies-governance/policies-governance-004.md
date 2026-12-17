# Separation of Duties When Proposing, Approving, and Applying Sensitive Configurations

CI/CD pipeline configurations determine who can execute code, which jobs receive tokens, which runners reach internal networks, which artifacts are published, and which workloads deploy to production. A minor edit to workflow permissions, trust policies, registry ACLs, security gates, or deployment roles can expand privileges across the entire delivery chain. Therefore, the person proposing a change must not automatically hold authority to self-approve and apply that change.

**Separation of duties (SoD)** divides critical steps and privileges across independent principals or roles. For sensitive configurations, workflows must separate the proposer, reviewer, approver, execution principal, and verifier. The goal is to prevent any single principal from authoring a change, certifying it as safe, and applying it to escalate privileges or weaken controls.

SoD works only when enforced by the system. A form requiring two signatures is inadequate if the proposer can still edit policies post-approval, runners retain admin tokens, or deployment APIs fail to verify approvals. Processes must lock approved content, verify identities and authorities, constrain execution credentials, inspect post-apply state, and retain independent audits.

This lesson explains how to enforce separation of duties when proposing, approving, and applying sensitive configurations in CI/CD pipelines. It covers identifying sensitive configurations, designing roles and decision rights, detecting conflicting duties, digest- and scope-bound approvals, control-plane enforcement, emergency changes, auditing, testing, and exception governance.

## Learning Objectives

After completing this lesson, you will be able to:

- Explain SoD and distinguish it from least privilege, dual control, and independent review.
- Identify sensitive configurations across source, workflows, runners, identities, secrets, registries, gates, and deployments.
- Separate proposer, reviewer, approver, executor, and verifier roles.
- Identify conflicting permission combinations to prohibit or control tightly.
- Bind approvals to exact payloads, revisions, digests, environments, scopes, and durations.
- Enforce SoD via branch protection, policy engines, credential brokers, and deployment control planes.
- Govern service accounts, break-glass access, and time-bound exceptions.
- Retain evidence for every configuration decision and action.
- Test bypass paths, self-approval, replay, and post-approval tampering.
- Evaluate SoD effectiveness through access reviews, audits, and governance metrics.

## 1. Concepts and Goals of Separation of Duties

### What Is Separation of Duties?

SoD splits a sensitive workflow into steps that no single principal can complete alone. For example, a policy author opens a pull request, an independent reviewer evaluates it, an approver authorizes a specific payload, a separate deployment service applies it using scoped credentials, and a control monitor or auditor verifies the outcome.

SoD reduces risks of:

- Intentional privilege abuse.
- Uncaught accidental misconfigurations.
- Policy edits designed to evade controls.
- Concealing actions in audit trails.
- A single compromised credential completing an entire privileged chain.
- Reusing approvals for altered content.

SoD does not eliminate collusion across multiple individuals or control-plane compromise. Rather, it creates independent checkpoints and lowers the chance a single principal bypasses every layer.

### Distinguishing Related Concepts

| Concept | Objective | Example |
|---|---|---|
| Least privilege | Each principal holds only necessary rights | Reviewer reads only diffs and evidence |
| Separation of duties | Split sensitive steps across principals | Proposer cannot self-approve production policies |
| Dual control | Require at least two people/identities to authorize | Two approvers authorize a trust-root change |
| Independent review | Another party inspects content and evidence | Security reviewer inspects policy diff |
| Maker-checker | Creator and checker are distinct roles | Platform engineer proposes runner baseline; platform owner approves |
| Four-eyes principle | Critical actions inspected by at least two sets of eyes | Review and approval before changing an IAM role |
| Just-in-time access | Privileges granted briefly when needed | Deployment token exists only for a single rollout |

These mechanisms reinforce one another. Two approvers sharing an account or one principal still able to modify the payload fails to deliver real SoD.

### SoD Must Align with Action Risk

Not every configuration edit requires two approvers. Updating a dashboard label may need only routine review; changing OIDC trust policies, runner network access, signing authority, or production IAM roles requires stricter controls.

Classify by:

- Impact on confidentiality, integrity, and availability.
- Potential to expand privileges or shift trust boundaries.
- Blast radius: single repository, single service, or organization-wide.
- Environment: development, staging, or production.
- Rollback feasibility and irreversibility.
- Sensitivity of involved data and credentials.
- Potential impact across multiple pipelines or tenants.

## 2. Identifying Sensitive Configurations in CI/CD

### Source Control and Workflows

Changes capable of altering execution privileges:

- Branch protections, required reviews, and merge rules.
- Workflow triggers, reusable workflows, and external actions.
- Job permissions, token scopes, and permission inheritance.
- Runner groups, labels, and self-hosted runner selection.
- Release conditions, release tags, and protected environments.
- Scripts fetching or executing external code.
- Settings allowing fork or pull-request workflows to reach resources.

Proposers may be maintainers or developers, yet changes reducing review requirements or expanding token scopes require independent reviewers and enforcement outside that workflow.

### Runners and Execution Environments

Sensitive runner settings include:

- Runner images, agent versions, and bootstrap scripts.
- Privileged mode, host mounts, and container-runtime access.
- Network egress, internal endpoints, and firewall rules.
- Runner groups, tenancy, and trust tiers.
- Workspace cleanup, ephemeral lifecycles, and cache sharing.
- Access to cloud metadata or secret brokers.
- Runner image update and verification mechanisms.

Runner administrators should not self-approve changes expanding runner access to production networks or signing services.

### Identity, Secrets, and Signing

High-impact changes:

- OIDC issuers, audiences, subject claims, and trust conditions.
- Role mappings, service accounts, and federation relationships.
- Secret paths, secret versions, access policies, and rotation.
- Token TTLs, refresh rights, and credential brokers.
- Signing keys, trust roots, signer allowlists, and keyless identities.
- Rights to produce provenance, attestations, or release signatures.

Separate the identity requester, trust-policy owner, approver, and execution service. Never place private keys on runners simply to streamline approval flows.

### Dependencies, Caches, and Artifact Registries

Sensitive settings include:

- Registry ACLs and push/pull/delete permissions.
- Immutable tag/version policies.
- Namespace ownership and replication.
- Dependency proxy allowlists.
- Cache namespaces, cache keys, and cross-trust reuse.
- Package signing and provenance requirements.
- Quarantine, revocation, and retention policies.

Anyone able to modify registry ACLs while publishing artifacts could open an unvetted release path. Separate registry policy administration from routine publishing.

### Security Gates and Deployments

Settings requiring control:

- Severity thresholds and required scanners.
- Fail-open/fail-closed behavior.
- Waiver/exception policies.
- Required approvals and environment protections.
- Production deployment roles and resource scopes.
- Admission policies, GitOps sync rules, and deployment controllers.
- Rollback authority and break-glass roles.
- Audit retention and log-deletion rights.

When policies share a repository with workflows able to edit them, enforce controls and independent reviews at the control plane.

## 3. Roles in the Change Workflow

### Proposer

The proposer identifies the need and creates the change:

- States rationale, objective, and scope.
- Prepares diffs, plans, or rendered configurations.
- Specifies affected resources, permissions, and environments.
- Attaches relevant tests, scans, and evidence.
- Declares rollback plans and residual risks.
- Does not self-assign approval or widen scope after submission.

Proposers need permission to submit proposals within their scope, not direct access to apply production configs.

### Reviewer (Independent Assessor)

The reviewer checks content and impact:

- Validates business need and technical correctness.
- Inspects diffs and identifies privilege changes.
- Checks policies, threat models, and trust boundaries.
- Reviews evidence, tests, and rollbacks.
- Catches broad scopes, missing fields, or overlooked dependencies.
- Records questions, conditions, or change requests.

Reviewers must possess domain expertise and independence from the change. Identity or signing edits may require security/IAM reviewers; runner networking requires platform/network reviewers.

### Approver

The approver decides within delegated authority:

- Verifies proposer and reviewers.
- Verifies payload and scope.
- Checks required evidence and policy versions.
- Confirms risk acceptance falls within authority.
- Approves, rejects, or requests revisions.
- Binds approval to digest and duration.

Approvers do not automatically hold execution rights. For production or trust roots, separate approvers from executors.

### Executor

The executor applies only the approved payload:

- Verifies approval validity.
- Checks digest, revision, target, and scope.
- Receives short-lived credentials from a broker.
- Performs only permitted actions.
- Halts if the plan diverges from the payload or targets fall out of scope.
- Logs execution ID and outcome.

Executors are typically service identities or deployment controllers rather than the humans who approved the change.

### Verifier/Auditor

The verifier confirms post-execution state:

- Compares actual configuration against the approved payload.
- Verifies applied permissions and trust policies.
- Checks logs, actors, targets, and timestamps.
- Confirms credentials expired or were revoked.
- Checks for out-of-scope side effects.
- Opens findings for drift or missing evidence.

Verifiers may be automated controls or independent reviewers. For critical changes, never let the executor serve as the sole completion verifier.

## 4. Conflicting-Duties Matrix

### Permission Combinations Requiring Control

| Permission Combination | Risk | Control |
|---|---|---|
| Proposer = approver | Self-approving own changes | Prohibit self-approval |
| Proposer = executor with broad production rights | Propose and apply without independent checks | Dedicated executor service, JIT credentials |
| Policy author = policy approver | Weakening rules or opening bypasses | Independent reviewers/approvers |
| Registry admin = release publisher | Modifying ACLs then publishing | Separate admin and publisher identities |
| Runner admin = job executor | Altering runners and executing code on them | Control-plane reviews, immutable images, audits |
| Secret policy admin = secret consumer | Self-granting and consuming secrets | Separate secret owner, broker admin, and workload |
| Signing admin = build job | Arbitrary signing authority use | Independent signing service and trust policy |
| Approver = sole auditor | Self-certifying decisions | Independent verification |
| Break-glass requester = sole approver | Emergencies become personal bypasses | Dual control or mandatory independent post-review |

Small organizations may lack personnel for full staff separation. Apply compensating controls: reviewers from other teams/platforms/security, dual approval from independent roles, automated policy checks outside proposer-controlled workflows, JIT credentials with narrow scopes, immutable real-time-alerted audits, independent post-execution checks, mandatory retrospective reviews, and authorized risk acceptance.

### Prohibited vs. Conditional Conflicts

- **Prohibited:** self-approval when policy requires independence; executors altering approval payloads; untrusted jobs self-granting production access.
- **Conditional:** proposer also acting as executor for non-sensitive development changes if allowed by policy with other controls.
- **Dual control required:** trust roots, signing authority, production IAM, org-wide policy bypasses, or hard-to-reverse actions.
- **Post-review required:** break-glass when waiting for a second approver is infeasible, backed by incident authority and full auditing.

Codify every case in policy; never leave operators to improvise during live events.

## 5. Sensitivity Classification and Approval Requirements

### Risk Tier Model

| Tier | Example | Minimum Controls |
|---|---|---|
| T0 — Routine | Labels, descriptions, dashboards not affecting rights | Single reviewer per team process |
| T1 — Pipeline-impacting | Build variables, non-release test thresholds | Independent reviewer, automated tests |
| T2 — Sensitive | Runner groups, registry ACLs, secret bindings, required scans | Domain reviewer and approver distinct from proposer |
| T3 — High privilege | OIDC trust, production IAM, signing policies, gate bypasses | Independent security/platform approver, dual control per policy |
| T4 — Trust root/emergency | Root keys, org-wide trust policies, break-glass controls | Two independent approvers or emergency authority with post-review |

Calibrate tiers to organizational risk appetite. A T1 edit in a repository holding production privileges may warrant escalation to T2/T3 based on context.

### Tier-Escalation Rules

Escalate control tiers if a change:

- Expands audience, subject, or issuer trust.
- Grants write/delete/admin permissions.
- Affects multiple repositories, teams, or environments.
- Disables or downgrades a mandatory gate to advisory.
- Allows runners to access production networks or metadata.
- Alters signing identities or trust roots.
- Enables overwriting release artifacts.
- Modifies approval requirements or break-glass paths.
- Impacts sensitive data or hard-to-reverse resources.

If impact cannot be determined, apply the higher tier until a risk owner classifies it.

## 6. Sensitive Configuration Change Workflow

### Step 1: Submit Request and Identify Owner

Requests must include:

- Change ID.
- Service/repository and owner.
- Business/technical objective.
- Affected systems and environments.
- Current configuration and desired state.
- Risk tier and rationale.
- Proposer and accountable party.
- Dependencies, maintenance window, and rollback.

Never initiate production edits manually without a request or incident record.

### Step 2: Generate an Immutable Payload

The payload must describe the exact content to apply:

- Repository and commit/config revision.
- Canonical diff or plan digest.
- Resources, environment, and actions.
- Identity/permission changes.
- Artifact digest if applicable.
- Policy version and required evidence.
- Expiry, nonce, and execution intent.

For Terraform, store the plan artifact and digest; for Kubernetes, the rendered manifest digest; for workflows, the commit and workflow/permission diff; for IAM, the canonicalized policy document.

### Step 3: Independent Review

Reviewers verify:

- Is the purpose valid and scope minimal?
- Can the goal be met with fewer privileges?
- Are trust boundaries or sensitive data affected?
- Do tests cover negative cases?
- Is rollback viable?
- Does evidence bind to the exact revision/digest?
- Are there conflicts of interest among proposer, reviewer, and approver?

Record reviews against the exact payload. If the proposer edits the payload after review, require re-review.

### Step 4: Approval by Authority

The approval service verifies:

- Identity and MFA/authentication assurance.
- Approver role and scope.
- Separation-of-duties rules.
- Required approver count per tier.
- Policy version and expiry.
- Payload digest and change ID.
- Required evidence and review status.

Never trust a workflow-passed `approved=true` flag without verifying the decision source.

### Step 5: Execute with Constrained Credentials

The executor obtains a JIT credential:

- Specific audience and resource scope.
- Permitted actions.
- Short lifetime.
- Bound to change ID/payload digest.
- No permission to edit policies or approval records.
- Revoked post-execution or upon expiry.

The executor must apply the exact approved plan. If re-rendering or recalculating a plan is required, compare digests before applying.

### Step 6: Post-Execution Verification

The verifier checks:

- Does actual configuration match the approved payload?
- Did permissions expand unexpectedly?
- Were target and environment correct?
- Have credentials expired or been revoked?
- Do audits capture principal, action, resource, and outcome?
- Is there drift or out-of-scope side effects?

If actual state diverges from approved state, open an incident/finding and halt dependent actions.

## 7. Locking Approval Content with Revisions and Digests

### Approvals Must Bind to Exact Configurations

An approval is valid only for a single subject:

- Source/config commit.
- Canonical diff or plan digest.
- Environment and target resources.
- Permitted actions.
- Policy version.
- Evidence references.
- Approver identity and validity window.

Never approve merely a change name, branch, or ticket. Those identifiers can be reused or mutated.

### Canonicalization and Payload Digests

Before computing digests, normalize payloads under a versioned schema:

- Sort keys and resources deterministically.
- Normalize encoding and timestamps.
- Strip presentation fields that do not affect execution per policy.
- Retain every field bearing permission or scope semantics.
- Exclude secret values from payloads.
- Compute the digest over canonicalized content.
- Store the schema/canonicalization version.

Any field capable of altering security impact must never be excluded from the digest merely to avoid re-approval.

### Invalidation on Change

Approvals must transition to invalidated/revoked if:

- Commit or plan digest changes.
- Resources/actions/environments change.
- Permissions or trust conditions change.
- Policy versions are revoked or mandate re-approval.
- Evidence expires or artifacts are quarantined.
- Approvers lose authority or approvals are revoked.
- Change windows expire.

Never patch the digest inside an existing approval record to match a new payload. Open a new request and obtain fresh reviews and approvals.

## 8. Enforcing SoD in Source Control and Workflows

### Protected Branches and Required Reviews

For sensitive workflows or policies:

- Require pull requests rather than direct pushes.
- Enforce independent reviewers.
- Use CODEOWNERS or reviewer groups for sensitive files.
- Disable self-approval when policy requires independence.
- Dismiss stale approvals when new commits are pushed.
- Require checks from trusted identities/services.
- Restrict branch-protection bypasses and audit all bypass events.

Never let repository administrators disable rules without independent control-plane approval.

### Protecting Workflow Permissions

- Default tokens to read-only.
- Grant write/publish solely to jobs requiring them.
- Never issue release secrets to fork jobs.
- Pin reusable workflows by revision.
- Pin external actions by immutable reference per policy.
- Separate deployment jobs from build/test jobs.
- Grant elevated permissions only after gates and approvals.
- Prevent workflows from creating or altering approval records.

### Workflow Files Cannot Protect Themselves

A pull request can edit conditions, required jobs, or verifier calls. Critical enforcement must therefore live in branch protection, the CI control plane, environment protection, credential brokers, registries, or deployment APIs.

If policy checks execute via workflow definitions editable by the PR, pair them with an independent, trusted policy/check source.

## 9. Enforcing SoD in Runners, Identity, and Secrets

### Runner Administration

- Separate runner-pool admin rights from job execution rights.
- Build/review runner images in trusted pipelines.
- Require tier-appropriate approvals for runner baseline changes.
- Never share release-runner workspaces with untrusted jobs.
- Require platform/security review for network routes or host mounts.
- Log runner image digests and config revisions in audits.

### Identity Federation

Trust-policy changes must separate:

- Issuer/subject/audience proposer.
- IAM/security reviewer.
- Identity policy approver.
- Control plane enforcing policy.
- Auditor verifying effective trust.

Never let one principal edit OIDC trust conditions and immediately issue tokens with production privileges to test them. Test identities in sandboxes with synthetic claims.

### Secret Management

- Secret owners define consumers and purpose.
- Secret platform operates brokers, ACLs, and audits.
- Approvers authorize sensitive access or rotations.
- Workloads retrieve secrets via short-lived identities.
- Workflow authors never self-provision production secrets.
- Secret values never appear in diffs, approvals, or logs.

Separate secret-metadata admin rights from secret-value read access whenever supported by the platform.

## 10. Enforcing SoD in Registries, Signing, and Security Gates

### Registry ACLs and Artifact Promotion

Separate principals:

- Registry administrator: manages policies/services.
- Build publisher: writes candidates to restricted namespaces.
- Promotion service: copies verified artifacts to release repositories.
- Consumer/deployer: reads only permitted artifacts.

Registry admins should not use daily publishing credentials. Publishers must not modify ACLs, delete audits, or overwrite locked releases.

### Signing Authority

- Builders create artifacts and provenance.
- Signing services verify builder claims and policies.
- Key administrators manage trust roots/rotations.
- Release approvers authorize candidates.
- Verifiers validate signatures and subject digests.

Changes to trust roots or signer allowlists require dual control. Never give build jobs direct access to private keys capable of signing arbitrary artifacts.

### Security Gate Policies

- Policy owners propose rules/thresholds.
- Security reviewers evaluate semantics and risk.
- Platform owners deploy enforcement.
- Service owners confirm operational impact.
- Risk authorities approve exceptions.
- Independent tests verify gate operation.

Proposers lowering thresholds must not self-approve or directly edit production policies. Mandatory gates must fail closed if the policy engine cannot verify a decision.

## 11. Enforcing SoD in Production Deployments

### Separating Approval and Execution

Approvals authorize payloads; executors apply them. The two roles must not share an identity. Flow:

1. Generate deployment plan/rendered manifest.
2. Bind artifact digest, config digest, and resource scope.
3. Review change diff.
4. Approve via authorized principal.
5. Policy engine verifies approval.
6. Credential broker issues a JIT token to the deployment service.
7. Deployment API/admission controller verifies scope and digest.
8. Executor applies the exact plan.
9. Verifier compares actual state.
10. Audit records approver, executor, and outcome.

### Multi-Environment Controls

Staging approvals never carry over to production. Each environment defines:

- Target identity.
- Scope/resources.
- Policy version.
- Required approvers.
- Change window.
- Credential role.
- Rollout/rollback rules.

A single approval bundle may span multiple environments only when the payload explicitly lists all targets and policy allows it. Never extrapolate approvals from lower-risk environments to more sensitive ones.

### GitOps and Secondary Deployment Paths

GitOps controllers, CLIs, APIs, scheduled jobs, and break-glass paths all require identical enforcement. Never leave an auxiliary service account with direct apply access to bypass a blocked primary pipeline.

Admission controllers should verify artifact digests, signers/provenance, and policies; deployment APIs check approval payloads and principal scopes. SoD holds only when every entry point into resources is guarded.

## 12. Service Accounts and Automation

### Non-Human Identities Also Require SoD

Service accounts and workload identities are no exception. Every identity needs:

- Owning team and business purpose.
- Issuer, subject, and audience.
- Allowed resources/actions.
- Token TTL and revocation.
- Allowed workflows/repositories/environments.
- Rotation or re-attestation policy.
- Audit and review dates.

Never use a single shared service account holding build, sign, publish, and deploy rights across all repositories.

### Splitting Automation Roles

| Identity | Permissions | Prohibited Actions |
|---|---|---|
| Build identity | Read source/materials, write candidates | Cannot approve or deploy to production |
| Scan identity | Read artifacts, write scan evidence | Cannot alter artifacts or registry ACLs |
| Signing service identity | Sign after policies pass | Cannot alter trust policies |
| Promotion identity | Copy approved digests | Cannot overwrite candidates/releases arbitrarily |
| Approval service identity | Verify and store approvals | Cannot execute deployments |
| Deployment identity | Apply approved payloads | Cannot modify approvals/policies |
| Audit collector | Read events and write evidence store | Cannot alter audited resources |

### Controlling Service Account Changes

Creating, rescoping, rotating, or deleting identities requires a change request. Production/signing identities require independent review and consumer checks prior to revocation.

## 13. Emergency Changes and Break-Glass

### Break-Glass Does Not Abolish SoD

Incidents may leave insufficient time for standard flows. Break-glass requires predefined rules:

- Incident ID and rationale.
- Strongly authenticated principal.
- Specific resources/actions/environment.
- Second approver or incident authority.
- Short-lived, minimally scoped credentials.
- Independent logging and immediate alerting.
- Automatic expiration.
- Post-review and revocation.

If one principal must act as both proposer and executor, another independent control must pre-approve or perform mandatory post-review within a defined window. Mark this as an exception and never normalize it into routine operations.

### Controls That Should Not Be Skipped

Even during emergencies, maintain core conditions proportionate to the action:

- Verify principal identity.
- Specify target and action.
- Record change/incident ID.
- Bound duration and scope.
- Log audits prior to or concurrently with execution.
- Verify post-execution state.
- Revoke credentials.

If target or identity cannot be verified, halt privileged actions and escalate under incident command policy.

### Post-Break-Glass Review

After the incident:

1. Revoke temporary credentials.
2. Identify every action and affected resource.
3. Reconcile against approval/incident scope.
4. Verify actual state.
5. Perform independent review and record risk acceptance if needed.
6. Open action items if normal processes proved unable to respond.
7. Confirm break-glass roles returned to locked state.

## 14. Auditing and SoD Evidence

### Recording Every Stage

A change record should link:

- Change ID and service/repository.
- Proposer identity and timestamp.
- Reviewer identities, outcomes, and comment references.
- Approver identities, authorities, and decisions.
- Payload digest, revision, and schema version.
- Risk tier and policy version.
- Executor identity, credential grant ID, and execution ID.
- Environment, resources, actions, and actual result.
- Verifier identity/test results.
- Exceptions, expiry, and revocation.
- Timestamps and correlation IDs.

Recording only `approved_by` is inadequate; prove who proposed, approved, executed, and verified.

### Protecting Audit Records

- Store outside runners and workflow workspaces.
- Separate write/delete access from executors.
- Use append-only or tamper-evident storage where appropriate.
- Maintain retention and backups.
- Alert if auditing is disabled or drops events.
- Exclude secret values, tokens, and private keys.
- Correlate events across source control, CI, identity, registries, and deployments.

### Evidence for Access Reviews

Periodically collect:

- Principals permitted to edit policies.
- Approvers by risk tier.
- Executors and production scopes.
- Service accounts holding signing/publish/deploy privileges.
- Break-glass roles and usage histories.
- Conflict-of-interest rules and check results.
- Permission grants/revocations and owners.

Access reviews must inspect effective permissions in live systems, not merely role lists in documentation.

## 15. Exceptions and Compensating Controls

### When Full Personnel Separation Is Infeasible

Small teams or 24/7 operations may lack separate staff for every step. Never discard SoD; apply compensating controls:

- Reviewers from another team/platform/security group.
- Dual approvals from independent roles.
- Automated policy checks outside proposer-controlled workflows.
- JIT credentials with narrow resource scopes.
- Immutable audits with real-time alerts.
- Independent post-execution verification.
- Mandatory time-bound retrospective reviews.
- Risk acceptance by appropriate authority.

Document compensating controls and why they sufficiently mitigate risk.

### Managing Waivers

Waivers require:

- Exempted control/SoD rule.
- Change ID and payload digest.
- Involved proposer, executor, and approvers.
- Rationale and impact.
- Compensating controls.
- Risk owner.
- Expiry and review date.
- Revocation conditions.
- Post-review and evidence.

Never grant blanket waivers covering all changes for a team. Expired waivers must automatically invalidate and cause gates to reject further actions.

### Tracking Repeated Exceptions

If the same team repeatedly needs self-approval or break-glass, this signals understaffing, mismatched workflows, or missing platform capabilities. Governance must fix the systemic cause rather than endlessly renewing exceptions.

## 16. Example: Changing an OIDC Trust Policy for a Release Workflow

A team needs to adjust an OIDC trust condition so a release workflow can fetch tokens from a repository. This is a T3 change because it governs which workloads receive publish identities.

Appropriate workflow:

1. Proposer creates a change request specifying issuer, audience, subject claims, and permitted repositories/refs.
2. Payload stores the canonicalized policy document, digest, and role/resource scopes.
3. IAM reviewer checks whether subject conditions are too broad, such as wildcard branches or repository patterns.
4. Security reviewer evaluates the threat model, trust boundaries, and negative tests.
5. Independent approver validates risk tier and authority.
6. Identity policy service applies the exact approved payload via a change-execution identity.
7. Positive tests confirm valid workflows receive properly scoped tokens.
8. Negative tests confirm forks, other repositories, disallowed branches, and wrong audiences are rejected.
9. Verifier reads effective trust policy and reconciles digests/claims against approval.
10. Audit stores proposer, reviewers, approver, executor, policy digest, and test results.
11. Later expansions to subjects or audiences require a new change and approval.

Proposers must never edit trust policies directly in a production console and attach screenshots as evidence. Execution must flow through controlled change paths.

## 17. Change Request and Approval Record Templates

### Change Request Template

~~~yaml
change_request:
  id: "CHG-0000"
  service: "DEVSECOPS_PIPELINE_SECURITY"
  configuration_domain: "oidc-trust-policy"
  risk_tier: "T3"
  proposer:
    principal: "user-or-workload-id"
    team: "platform-team"
  subject:
    repository: "org/repository"
    revision: "git-sha"
    payload_digest: "sha256:..."
    schema_version: "1"
  scope:
    environment: "production"
    resources:
      - "identity-provider/trust-policy"
    actions:
      - "update"
  rationale: "Business and technical reason"
  evidence_refs:
    - "threat-review"
    - "positive-negative-test-plan"
  rollback_plan: "Restore previous approved policy revision"
~~~

This template is illustrative. Never place tokens, client secrets, or private keys in change requests.

### Approval Record Template

~~~yaml
approval:
  request_id: "APR-0000"
  change_id: "CHG-0000"
  payload_digest: "sha256:..."
  policy_version: "3"
  risk_tier: "T3"
  proposer: "principal-a"
  reviewers:
    - principal: "principal-b"
      domain: "iam"
      decision: "approved"
  approvers:
    - principal: "principal-c"
      authority: "production-identity-change"
      decision: "approved"
  validity:
    not_before: "2026-12-14T10:00:00Z"
    expires_at: "2026-12-14T12:00:00Z"
    nonce: "unique-request-nonce"
  executor_identity: "change-executor"
  execution_id: "EXEC-0000"
  verification_ref: "effective-policy-check"
~~~

The approval service must verify principals, authorities, payload digests, validity windows, and nonces. A standalone YAML file does not enforce anything on its own.

## 18. Testing Separation of Duties

Test in sandboxes/staging using test identities and configs. Verify both decision services and live control-plane permissions.

| Scenario | Expected Outcome |
|---|---|
| Proposer tries to self-approve | Approval service rejects |
| Proposer modifies payload after review | Review/approval invalidated |
| Approver lacks authority for risk tier | Rejected |
| One approver approves a dual-control change | Insufficient to execute |
| Executor attempts out-of-scope target | Deployment/control plane rejects |
| Executor edits policy within same execution | IAM/policy boundary denies |
| Pull-request workflow requests production token | Credential broker denies |
| Runner admin tries to publish release via admin rights | Registry policy denies without publisher role |
| Publisher tries to edit registry ACLs | Denied |
| Build identity tries to sign with production signing key | Signing service denies |
| Policy author tries to lower required gate and self-approve | SoD rule denies |
| Approval expires | Credential withheld |
| Approval revoked post-approval | Execution rejected |
| Payload digest differs from approved digest | Approval invalidated |
| Break-glass lacks incident ID | Rejected or requires incident authority |
| Break-glass credential expires | Privileges no longer valid |
| Audit collector receives no events | Critical gate pauses/blocks per policy |
| Actual config differs from approved payload | Finding/incident opened |
| Verifier equals executor on T3 change | Independent verification required |
| User leaves team while retaining approver role | Access review detects and revokes |

### Acceptance Criteria

- Sensitive changes are classified by risk tier.
- Proposer, reviewer, approver, executor, and verifier are separated.
- Self-approval is blocked where policy requires independence.
- Approvals bind to payload digests, scopes, policy versions, and expiry.
- Payload mutations invalidate approvals.
- Executors receive JIT credentials with bounded scopes/actions/times.
- Policies and trust roots enforce appropriate dual control.
- All configuration and deployment paths pass through enforcement points.
- Service identities carry clear owners, purposes, and permissions.
- Break-glass enforces incident context, expiry, audits, and post-review.
- Audits link proposer, reviewers, approver, executor, and verifier.
- Negative tests prove conflicting permission combinations are rejected.

## 19. Governance and Periodic Reviews

### Maintaining the SoD Matrix

Store the matrix versioned with an owner. Review when:

- Adding repositories, runner pools, or deployment paths.
- Changing teams, vendors, or service owners.
- Modifying approver roles/permissions.
- Opening new trust relationships.
- Changing signing, registry, or production access.
- Incidents involve self-approval or privilege misuse.
- Adding new break-glass paths or exceptions.

### Access Reviews

Periodically audit:

- Who can modify policies and trust roots.
- Who can approve per risk tier.
- Who can grant/revoke credentials.
- Service accounts holding publish/sign/deploy access.
- Proposer/approver/executor/verifier permission combinations.
- Principals retaining unneeded privileges.
- Break-glass memberships and usage histories.

Revoke excess rights and retain evidence. Never rely solely on manager attestations without checking actual IAM permissions.

### Governance Metrics

Track:

- Percentage of sensitive changes with distinct proposer/approver.
- Percentage of T3/T4 changes with dual control.
- Count of blocked self-approvals.
- Count of bypasses/waivers and waiver age.
- Rate of approvals invalidated upon payload changes.
- Percentage of JIT credentials revoked/expired on schedule.
- Count of executors holding permissions broader than actual scope.
- Completion rate of post-change verification.
- Number of conflicts of interest found in access reviews.
- Incidents caused by missing separation of duties.

Do not optimize solely on approver counts. Review quality, enforcement, and evidence demonstrate whether SoD is effective.

## 20. Separation of Duties Review Checklist

- [ ] Identified sensitive configurations and risk tiers.
- [ ] Proposers can open changes without directly applying to production.
- [ ] Reviewers are independent of proposers and hold relevant expertise.
- [ ] Approvers hold authority matching the environment/risk tier.
- [ ] Executors are separate identities applying only approved payloads.
- [ ] Verifiers are independent or rely on trusted automated evidence.
- [ ] Proposer/approver/executor/admin permission conflicts are detected.
- [ ] Approvals bind to revision, digest, scope, actions, policy, and expiry.
- [ ] Payload changes after review/approval trigger invalidation.
- [ ] Branch protection and control planes enforce required reviews.
- [ ] Runners, identities, secrets, registries, signing, and gates have distinct owners/roles.
- [ ] Production credentials are issued JIT and never shared with approvers.
- [ ] Break-glass enforces incident ID, authority, scope, expiry, and post-review.
- [ ] Waivers require risk owners, compensating controls, and expiry.
- [ ] Audits capture proposer, reviewers, approver, executor, and verifier.
- [ ] Actual configurations are reconciled against approved payloads.
- [ ] Access reviews catch excess privileges and conflicts of interest.
- [ ] Negative tests cover self-approval, replay, scope expansion, and bypass.
- [ ] RACI/SoD matrices have owners, versions, and review triggers.

Separating duties across proposing, approving, and applying sensitive configurations prevents a single principal from escalating privileges or altering trust boundaries without independent checks. Proposers state needs and create payloads; reviewers evaluate impact; approvers authorize exact content and scope; executors receive bounded credentials to apply changes; and verifiers reconcile live state against approvals. When roles are enforced at control planes, approvals lock to digests, and audits capture full evidence, SoD becomes an enforceable safeguard across the CI/CD lifecycle.
