# Periodic Access and Configuration Reviews

Privileges in a CI/CD pipeline are typically granted when a repository, workflow, runner, or operations group is created. Over time, projects change owners, staff switch teams, workflows are replaced, runners scale out, new secrets are added, and deployment environments evolve. Without periodic reviews, initial grants outlive actual need: former contributors retain admin rights, bots hold broad write tokens, legacy runners keep internal network routes, or retired workflows can still fetch production credentials.

Within the **Policies and Governance** chapter of the `DEVSECOPS_PIPELINE_SECURITY` module, this lesson focuses on **periodic access and configuration reviews**. Its goal is establishing a process with clear owners, scopes, cadences, evidence, and decisions to verify which humans or workloads still require which privileges, which configurations still comply with baselines, and which items require revocation, remediation, or time-bound exceptions. Reviews must span human identities, service accounts, bots, workload identities, runners, secrets, registries, signers, and deployment rights.

## 1. Why Are Periodic Reviews a Security Control?

Access privileges and configurations shift over system lifecycles. A grant appropriate at creation can become a risk as context evolves.

Common scenarios include:

- Employees transfer teams or leave the company yet remain repository administrators or production approvers.
- Members join teams holding package-write, runner-management, or branch-ruleset edit rights without corresponding duties.
- Bots or GitHub Apps remain installed across more repositories than needed.
- Personal access tokens, deploy keys, or service credentials lose owners without being revoked.
- Deprecated workflows no longer invoked still retain rights to mint OIDC tokens, write packages, or access secrets.
- Legacy self-hosted runners remain registered, route to production, or run unpatched images.
- Environment protections relaxed during an emergency release are never restored.
- Registries still permit tag/package overwrite or deletion against current release policy.
- Signer/KMS roles can sign any artifact despite needing to sign only one product.
- Secrets sit unused for long periods while retaining high privileges.
- Required checks, CODEOWNERS, or policy thresholds were altered without independent review.

Periodic reviews uncover excess privileges, baseline drift, unowned identities, and expired exceptions. They also generate evidence that the organization validates privileges against current business needs rather than leaving historical settings untouched.

Reviews never replace continuous controls. When triggering events occur—such as departures, incidents, ownership transfers, credential leaks, or trust-boundary shifts—review immediately rather than waiting for the next cycle.

## 2. Defining Review Scope

Start with a complete inventory. Checking repository members while ignoring bots, runners, or cloud roles leaves privileged paths invisible.

| Control Domain | Objects to Inventory | Key Questions |
|---|---|---|
| Source control | Organizations/teams, repo collaborators, admins, branches/rulesets, CODEOWNERS | Who can read, write, merge, administer, or bypass? |
| CI workflows | Workflows, reusable workflows, actions, app integrations, workflow permissions | Which jobs run and which privileges can they obtain? |
| Runners | Hosted/self-hosted runners, groups, labels, images, networks, registration tokens | Which workloads can use runners and what can runners reach? |
| Identity | Human accounts, bots, GitHub Apps, service principals, OIDC trusts, cloud roles | Which identities stay active and which systems trust them? |
| Secrets | Repo/org/environment secrets, vault paths, deploy keys, certificates | What are owners, consumers, scopes, rotations, and expirations? |
| Artifacts/registries | Package repositories, publishers, readers, delete/overwrite, retention | Who can pull, push, promote, delete, or overwrite tags? |
| Signing | KMS/HSM keys, signer identities, certificates, trust policies | Who can request signatures and for which artifacts? |
| Deployment | Environments, approvers, deploy roles, cluster namespaces, cloud resources | Who can deploy, approve, roll back, or alter targets? |
| Governance | Policy-as-code, required checks, exceptions, audit settings | Who can modify acceptance rules and bypasses? |

Inventories must cover both active configurations and dormant resources. A workflow deleted from the main branch may leave run history, app permissions, or secret mappings behind; an idle runner may stay registered and network-connected.

Record each inventory source: API/control plane, identity provider, cloud IAM, secret manager, registry, runner controller, or CMDB. Never rely solely on owner-maintained spreadsheets when authoritative system exports exist.

## 3. Selecting Cadences by Risk Level

Not all privileges warrant the same review frequency. Cadence should reflect privilege level, abuse potential, scope breadth, and rate of change.

| Risk Level | Examples | Suggested Cadence |
|---|---|---|
| Very high | Org admins, production deploy, signer/KMS admins, runner admins, trust policies/OIDC roles | Monthly and upon significant changes |
| High | Repo admin/write, registry publishers, secret manager access, environment approvers | Quarterly |
| Medium | Group repo read/write, non-prod deploy, narrowly scoped automation bots | Every 6 months |
| Low | Read access to documentation or non-sensitive logs | Annually or per governance cycle |
| Temporary | Break-glass, incident roles, exceptions, credential leases | After every use and at expiry |

These are starting baselines; adjust to threat models, compliance obligations, scale, and automation maturity. Production rights with wide blast radius warrant more frequent checks than documentation-repo read access.

Beyond scheduled reviews, trigger out-of-band reviews when:

- Staff join, leave, or change roles.
- Repositories transfer owners, organizations, or data classifications.
- Workflows, runner groups, cloud roles, or trust policies change.
- Secrets/keys rotate, are revoked, or face suspected exposure.
- Incidents reveal privilege misuse or insufficient logging.
- Exceptions or break-glass paths are activated.
- Systems migrate CI providers, registries, cloud accounts, or deployment platforms.

## 4. Distinguishing Human and Machine Identities

Reviews must address each principal type differently because proving need and revoking access vary.

| Principal | Evidence to Inspect | What to Confirm |
|---|---|---|
| Human user | Account ID, team/group, role, manager/owner, recent activity | Does their role still require this access? |
| Bot/service account | Service owner, purpose, consumer workflows, credential type | Can it switch to workload identity or narrower scopes? |
| GitHub App/integration | App ID, installation scope, permission set, owner | Does it still need every repository and permission? |
| OIDC workload | Issuer, subject, audience, repo/workflow/ref/environment claims | Does trust policy allow only intended workloads? |
| Cloud role/service principal | Role policy, trust relationships, session history | Are resource/action permissions too broad or unused? |
| Runner identity | Runner group, instance lifecycle, network role, registration | Does the runner belong in a trusted pool with an owner? |
| Signing identity | Key ID, signer policy, allowed subjects/artifacts | Who can request signatures and are keys properly protected? |

Never treat last-login timestamps as sole proof of necessity. A production approver may act infrequently yet remain essential; conversely, a daily-active bot may operate beyond its intended scope. Owners must confirm purpose and resource scope while usage data serves as supporting signal.

For workload identities, inspect actual trust policies and claims rather than just role names. A role lacking long-lived access keys remains dangerous if any workflow across an organization can mint an OIDC token to assume it.

## 5. An Auditable Review Process

Review cycles require owners, reviewers, deadlines, inputs, and recorded outcomes. Suggested workflow:

1. **Lock scope:** identify organizations/repositories, environments, registries, runner groups, cloud accounts, and related systems.
2. **Collect inventory:** extract principals, permissions, trust policies, secret consumers, runners, and configs from APIs/control planes.
3. **Reconcile owners:** identify business owners, technical owners, and authorized approvers.
4. **Compare to baseline:** verify least privilege, branch/rulesets, required checks, runner isolation, secret scopes, and registry policies.
5. **Assess need:** owners confirm privileges, resources, and durations remain necessary.
6. **Separate approvals:** reviewed principals never self-approve their own access; privileged rights need independent reviewers.
7. **Decide:** retain, reduce scope, transfer owner, revoke, investigate, or issue a time-bound exception.
8. **Execute:** apply changes through protected change processes.
9. **Verify:** re-query source systems to confirm changes took effect.
10. **Close cycle:** store evidence, pending items, accountable owners, and due dates.

Never mark a review complete merely after emailing owners or opening tickets. Record explicit decisions per privilege or group, confirming actors, timestamps, and post-remediation configuration evidence.

## 6. Reviewing Repository and Organization Access

Check:

- Do individual accounts hold organization owner or repository admin rights without current duties?
- Do teams hold write/admin access across more repositories than their scope?
- Do external collaborators retain access after contracts or projects end?
- Are bots/App installations scoped org-wide when needed by only a few repositories?
- Do branch protections/rulesets require PRs, independent reviews, and required status checks?
- Are admin bypasses restricted and audited?
- Does CODEOWNERS list current owners, active teams, and required reviews?
- Do secret/release/policy paths have dedicated owners?
- Are legacy tokens/deploy keys still active or overly broad?
- Were integrations and deploy privileges revoked when repositories archived or transferred?

Prefer team- and role-based access over direct per-user grants when supported. Still, audit team memberships regularly; overly broad teams undermine role-based access.

For admin or bypass rights, mandate business justification, owners, MFA, auditing, and time-bound grants. Never assign admin roles to shared accounts, which destroys accountability.

## 7. Reviewing Workflows and Job Permissions

Workflows declare token permissions and invoke external actions/reusable workflows. Reviews must inspect per-job effective privileges and executed code origins.

Inspect:

- Which workflows remain actively triggered versus obsolete?
- Do any jobs use `write-all` or overly broad workflow-level permissions?
- Which jobs receive rights to mint OIDC tokens, write packages, write repos, or deploy?
- Do any workflows run PR/fork code in contexts holding secrets or elevated rights?
- Are actions/reusable workflows pinned by commit SHA or digest?
- Are privileged workflows protected by CODEOWNERS and independent reviews?
- Can required checks be skipped, renamed, or swapped?
- Are self-hosted runners assigned to untrusted workflows?
- Are workflows still consuming legacy secrets, tokens, or environments?
- Do jobs persist credentials across artifacts, caches, outputs, or workspaces?

Compare declared permissions against action requirements. Source-scan jobs typically need only read; signing jobs need dedicated signing identities; publish jobs need targeted package-write rights; deploy jobs need target-environment roles. Never leave workflow-wide write access active merely for one step.

When reusable workflows are called cross-repo, record pinned revisions, owners, and trust boundaries. Trigger out-of-band reviews whenever owners or revisions change.

## 8. Reviewing Runners and Execution Environments

Runners bring code and credentials together. Broad networking or host access dramatically widens a job's blast radius.

Inventory and inspect:

- Runner groups, repository access, and workflow allowlists.
- Hosted/self-hosted, ephemeral/persistent status, and lifecycles.
- OS/image versions, patch levels, agent versions, and provisioning sources.
- Network routes, egress, access to metadata services, internal APIs, and production.
- Docker sockets, privileged containers, host mounts, and local admin rights.
- Cache/workspace sharing across differing trust tiers.
- Runner registration tokens, instance identities, and certificates.
- Runner admin permissions and ability to alter images/labels.
- Logs/telemetry, heartbeats, and instance deprovisioning.
- Idle or unowned runners.

Separate privileged runners from PR/fork runners. Prefer ephemeral runners built from verified images and destroyed post-job. Where persistent runners remain necessary, enforce cleanup, drift checks, and proof that credentials/caches do not survive job termination.

Runner configuration reviews must cover cloud/IAM and network layers—not merely labels in the CI console. A `production` label alone never proves a runner is isolated or restricted to approved workflows.

## 9. Reviewing Secrets, Certificates, and Workload Identities

For every secret or identity, document owner, purpose, consumers, scope, creation time, last use, rotation/expiry, and revocation mechanism.

Check:

- Are secrets stored at repository, organization, environment, or external secret-manager levels?
- Which workflows/jobs can read each secret?
- Are secrets shared across dev/staging/production?
- Do any secrets lack owners or active consumers?
- Do tokens hold broader admin/write permissions than needed?
- Do certificates/private keys define clear expiry, rotation, and revocation?
- Do OIDC trusts constrain repository, workflow, ref, event, environment, and audience?
- Do cloud roles enforce short session durations and narrow permission policies?
- Do secrets appear in logs, artifacts, caches, outputs, or runner workspaces?
- Can long-lived credentials be replaced with short-lived tokens or dynamic leases?

Never auto-revoke a secret purely due to recent inactivity; verify consumers and owners first. Still, flag secrets lacking owners, purposes, or usage evidence for investigation and scheduled revocation. When rotating credentials, update consumers, confirm legacy versions see zero traffic, and revoke promptly—never leave dual active credentials indefinitely.

## 10. Reviewing Registries, Artifacts, and Signing Rights

Artifact permissions can allow tampering with releases or destroying evidence.

Registries/packages:

- Who holds pull, push, delete, overwrite, and retention-management rights?
- Are release tags/versions immutable?
- Are publisher identities constrained by repository/workflow?
- Are there orphaned packages, unowned versions, or unused publisher tokens?
- Do mirrors/caches synchronize deny/quarantine states?
- Are push/pull/delete audits stored independently?

Signing/KMS/HSM:

- What are key owners, purposes, allowed signer identities, and policy versions?
- Who can request signatures, rotate, disable, or export key material?
- Can signers sign arbitrary digests or only permitted artifacts/repositories?
- Is there separation between builders, signers, and release approvers?
- Do keys/certificates define expiry, rotation, revocation, and incident procedures?
- Do signing audits correlate request IDs, artifact digests, and workload identities?

Signing access does not imply publishing access; publishing access does not imply deployment access. Separate roles by action and resource so one compromised credential cannot complete the entire release chain.

## 11. Reviewing Deployment Environments and Production Access

Production demands strict controls because minor privileges can directly alter live services and data.

Review:

- Required reviewer lists and non-self-approval rules.
- Protected branches/tags and deployment-permitted workflows.
- Cloud roles, Kubernetes RBAC, namespaces, and resource scopes.
- Deployment brokers, service accounts, and OIDC trusts.
- Rollback, scaling, secret-read, and network-change permissions.
- Whether approvals bind to artifact digests, source SHAs, and target environments.
- Owners, approvers, expiries, and audits for exceptions/break-glass access.
- Deployment histories, runtime image digests, and cloud/Kubernetes audits.
- Admin permissions over environments, runner groups, and secret mappings.
- Accounts, vendors, and third-party integrations retaining production access.

Separate approval rights from deployment execution where dual control applies. Release creators must not self-approve their own releases. If platforms cannot block self-approval natively, enforce independent actor/approver checks via policies or brokers before side effects.

## 12. Comparing Actual Configurations to Baselines and Detecting Drift

Reviews matter only when checking live state against approved standards. Baselines should be versioned as policy-as-code or owned configuration baselines.

| Configuration | Expected Baseline | Drift Indicators |
|---|---|---|
| Workflow tokens | Job-scoped least privilege | Global write rights or unneeded scopes |
| Required checks | Mandatory gates from trusted sources | Checks removed, skipped, or provider swapped |
| Branches/rulesets | PR + review + owner review | Direct pushes or broadened bypasses |
| OIDC trust | Claims bound to workflow/ref/environment | Overly broad subject wildcards |
| Runners | Ephemeral, managed images | Outdated, persistent, or open-network runners |
| Secrets | Owners, consumers, expiry/rotation | Orphaned or poorly scoped secrets |
| Registries | Immutable releases, publisher allowlists | Broad overwrite/delete rights |
| Signing | Narrow key purpose and signer scope | Many workloads sharing one signer |
| Production | Independent approvals and fixed targets | Self-approval or standing admin roles |
| Auditing | Independent logs, protected retention | Logging disabled or retention shortened |

Classify drift:

- **Expected:** ticketed/approved change within validity window.
- **Unapproved:** change lacking approval records.
- **Stale:** configuration lacking owners or serving decommissioned systems.
- **Unknown:** origin or purpose cannot be determined.
- **Critical:** expanded privileges, disabled gates, altered trust roots, or lost audits.

Critical drift should block affected actions or trigger incidents per policy. Never auto-remediate blindly before assessing impact; preserve evidence first, identify owners, and execute controlled changes.

## 13. Review Evidence and Decision Criteria

Every review item needs a record sufficient for independent verification:

- Reviewed principal/resource and stable ID.
- Current permissions/trust/config from authoritative sources.
- Confirmed owner and business purpose.
- Usage evidence over a defined window.
- Baseline/policy version evaluated against.
- Detected risks or drift.
- Decision: retain, reduce, transfer, revoke, investigate, or exception.
- Reviewer, approver, timestamp, and ticket/change reference.
- Due date or next review cycle.
- Post-change evidence and verification outcome.

Never apply a single blanket "reviewed" checkbox across hundreds of rights without tracking individual principals. Grouping by policy or team is acceptable when rights, owners, and purposes align, provided exceptions and special privileges receive dedicated review.

Decision criteria:

| Outcome | When to Use | Action |
|---|---|---|
| Retain | Need, owner, scope, and config remain valid | Keep, record rationale and next review date |
| Reduce | Privileges exceed need | Narrow scope/role/resources |
| Transfer | Owner changed | Reassign owner and confirm accountability |
| Revoke | Need ended or unauthorized credential | Revoke and verify effectiveness |
| Investigate | Origin, usage, or owner unclear | Restrict temporarily per risk policy and investigate |
| Exception | Temporary need with accepted risk | Independent approver, compensating controls, expiry |

## 14. Managing Exceptions and Emergency Privileges

Exceptions must never become permanent mechanisms for keeping excess access. Exception requests must specify:

- Baseline privilege or setting waived.
- Affected principals, repositories, workflows, artifacts, or environments.
- Business justification and residual risk.
- Scope, permitted actions, and duration.
- Compensating controls such as extra approvals, monitoring, or network restrictions.
- Owner accountable for remediation.
- Independent approver matched to risk tier.
- Ticket/incident reference and revocation conditions.

Review break-glass access after every use: inspect who activated it, which privileges were granted, which targets were touched, whether time bounds held, whether credentials were revoked, and whether audits are complete. Never let break-glass accounts become standing admin accounts.

Alert automatically prior to exception expiry and deny privileges post-expiry when supported. When automatic revocation is unavailable, track owners and tickets until verification completes.

## 15. Automating Inventory and Evidence Collection

Automation reduces errors and expands coverage, yet automation must never auto-approve access based solely on usage or unverified metadata.

An automated pipeline can:

1. Run on schedule under a read-only workload identity.
2. Fetch principals, permissions, runners, secret metadata, and policy configs via APIs.
3. Normalize IDs, owners, scopes, last-used timestamps, and expirations.
4. Compare against protected baselines.
5. Flag unowned rights, wildcards, stale items, drift, and expiring exceptions.
6. Assemble review packages for owners/reviewers.
7. Record decisions and evidence once authorized humans or policy engines approve.
8. Re-verify configurations after remediation finishes.

Never store secret values in inventories; capture only secret IDs, metadata, consumers, and rotation/expiry dates. Avoid using broad admin tokens for collection when domain-scoped read-only connectors suffice.

Illustrative review policy example:

```yaml
reviewPolicy:
  version: "2026.3"
  cadence:
    organizationAdmin: P30D
    productionDeploy: P30D
    repositoryAdmin: P90D
    registryPublisher: P90D
    nonProductionAccess: P180D
  requiredEvidence:
    - principalId
    - resourceId
    - permissionSet
    - ownerId
    - purpose
    - sourceSystem
    - lastUsedAt
    - policyVersion
    - reviewerId
    - decision
  decisions:
    - retain
    - reduce
    - transfer
    - revoke
    - investigate
    - exception
  exception:
    requireIndependentApprover: true
    requireExpiry: true
    maximumDays: 30
    autoExpire: true
  missingOwner:
    decision: investigate
  unknownPermission:
    decision: deny
```

Cadences and durations above are illustrative and should reflect organizational policy. Store live policies in governed repositories with CODEOWNERS reviews and audited edits. Never allow reviewed repositories to modify policies governing themselves.

## 16. GitHub Actions Example for Collecting Review Evidence

The following example runs on a schedule and collects metadata solely with read-only tokens. Actions are pinned by full commit SHA, query official APIs, and output secret-free reports. The workflow does not auto-revoke permissions; remediation flows through separate approval/change workflows.

```yaml
name: access-and-config-review-inventory

on:
  schedule:
    - cron: "17 3 1 * *"
  workflow_dispatch:

permissions: {}

jobs:
  collect:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
      actions: read
      packages: read
    steps:
      - name: Collect access and configuration inventory
        uses: ORG/collect-governance-evidence@<40_HEX_COMMIT_SHA>
        with:
          policy-ref: protected-governance-policy
          include-human-principals: "true"
          include-machine-principals: "true"
          include-runner-and-workflow-config: "true"
          include-secret-values: "false"

      - name: Validate and publish review package
        uses: ORG/validate-review-package@<40_HEX_COMMIT_SHA>
        with:
          require-owner: "true"
          require-source-system: "true"
          reject-secret-values: "true"
          output-format: "signed-json"
```

Before adopting:

1. Replace placeholder actions with reviewed full commit SHAs; verify actions only read API metadata and execute zero code from inspected repositories.
2. Match permission scopes to your provider's real APIs; if unsupported at workflow level, use a read-only GitHub App/service principal with minimal repository/org scope.
3. Never grant secret-value read, OIDC tokens, package write, admin, or deploy privileges to collectors.
4. Never export secret values, tokens, private keys, or authorization headers; collect only review metadata.
5. Review packages must include source system, timestamp, policy version, principal/resource IDs, and traceable evidence references.
6. Sign review packages using the collector's own identity; signatures attest package provenance rather than replacing reviewer decisions.
7. Open issues/tickets or review records for owners; enforce independent approvers for privileged rights.
8. Execute remediation through protected workflows/changes, then re-run collectors to confirm permissions changed.

This illustrates an evidence-collection flow. Adjust permission names and API scopes to your platform; never copy configurations blindly if your platform lacks exact scope support.

## 17. Measuring Access Review Effectiveness

Measurement reveals whether reviews genuinely trim excess access or merely check compliance boxes.

Useful metrics:

- Percentage of principals with confirmed owners and purposes.
- Percentage of privileged rights reviewed on schedule.
- Count of admin/write permissions reduced or revoked.
- Count of unowned service accounts/bots.
- Count of OIDC trust policies with wildcards or broad scopes.
- Count of secrets/keys lacking expiry/rotation evidence.
- Count of idle, outdated, or unowned runners.
- Count of overdue exceptions or ones lacking compensating controls.
- Mean time from drift detection to remediation.
- Percentage of remediations verified at the control plane.
- Count of bypasses or unapproved/unticketed config changes.
- Count of trace/audit gaps impairing decision proof.

Never set raw permission-reduction quotas because operational duties legitimately require access. Judge quality by clear ownership, bounded scopes, explicit expiry, complete evidence, and verified remediation. Track false positives to refine inventories and baselines.

## 18. Per-Cycle Review Checklist

- **Scope:** Covered repositories, workflows, runners, identities, secrets, registries, signing, and deployments?
- **Inventory:** Data pulled from APIs/control planes with clear timestamps and sources?
- **Ownership:** Every principal/resource has an owner and purpose?
- **Human access:** Members, teams, collaborators, and admins match current duties?
- **Machine access:** Bots, Apps, service accounts, and workload identities hold least privilege?
- **Workflows:** Per-job token rights, actions/reusable workflows, and secret consumers remain needed?
- **Runners:** Runner groups, images, networks, lifecycles, and admin rights match baselines?
- **Secrets:** Secrets/certificates define owners, consumers, expiries, rotations, and revocations?
- **Registries/signing:** Publisher, delete/overwrite, signer, and KMS privileges are separated?
- **Deployment:** Production approvers, roles, targets, and rollback rights are accurate?
- **Configuration drift:** Branches/rulesets, required checks, OIDC trusts, retention, and audits have not weakened unauthorized?
- **Evidence:** Records include source, ID, policy version, reviewer, decision, and post-remediation verification?
- **Exceptions:** Defined owners, independent approvers, compensating controls, and expiries?
- **Follow-up:** Every finding has an accountable owner, due date, and verified closure?

## Conclusion

Periodic access and configuration reviews must rely on authoritative inventories, risk tiering, and clear ownership. Inspect human principals, bots, workload identities, runners, secrets, registries, signers, and deployments; compare against protected baselines; require independent reviewers for privileged access; and retain, reduce, transfer, revoke, or issue time-bound exceptions. Automation streamlines collection and drift detection, yet decisions require policy, evidence, and audits. A review cycle closes only after remediations are applied and re-verified against live governance systems.
