# Repository Access Rights and Governance Responsibilities

The source code repository is the root of the software supply chain. Application code, CI/CD workflow definitions, build scripts, dependency configurations, and deployment policies can all determine what gets executed and which artifacts are released. If a user or integration can modify these components without proper controls, they can alter build outputs, expose secrets, or introduce unapproved code into production.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, protecting the repository requires combining two groups of controls: **access management** so each identity only has the permissions it needs, and **repository governance** so critical changes are reviewed, approved, logged, and audited. Responsibilities must be clearly assigned to organization owners, repository administrators, maintainers, reviewers, contributors, and automated accounts. No broad administrative privilege should become a path to bypass every security gate.

## 1. The repository as a pipeline trust boundary

A repository typically contains or references many security-sensitive assets:

- Application source code, internal libraries, tests, and supporting scripts.
- CI/CD workflows, reusable workflows, internal actions, and runner configurations.
- Manifests, lockfiles, Dockerfiles, build images, IaC, and deployment configurations.
- Files defining code ownership, review policies, branch/tag rules, and release settings.
- Operational documentation, sample environment configurations, and references to secrets or external services.

Anyone with write access to the repository can modify these assets. A change in a test script can alter what gets executed; a workflow change can expand token permissions; a build file change can introduce a new dependency into an artifact. Therefore, source code write access is also the ability to affect the pipeline and the software supply chain.

Define governance boundaries at both the organization and repository levels. The organization level manages identities, teams, shared policies, integrated apps, and compliance requirements. The repository level manages member permissions, branch/tag rules, reviewers, scoped secrets, allowed runners, and release settings. Repository-level policies must not weaken mandatory organization-level security requirements.

## 2. Building a permission model by identity and duty

Every permission must be tied to a verifiable identity: an individual user, a managed group, or the workload identity of an automated application. Avoid shared accounts because it is impossible to accurately attribute who made a change, and it is difficult to revoke access for one individual without affecting others.

| Role | Typical duties | Recommended permissions |
|---|---|---|
| Organization owner | Responsible for organization-level policies, configurations, and handling critical incidents. | Strictly limited in number; use individual accounts with strong MFA and an approval process for sensitive changes. |
| Repository administrator | Manages members, protection rules, integrations, and repository settings. | Admin permissions scoped to the assigned repository; sensitive actions require auditing and independent review where appropriate. |
| Maintainer | Maintains code, triages issues, and coordinates reviews and releases. | Scoped write or merge permissions; does not implicitly need organization admin rights or production secret management. |
| Reviewer / code owner | Evaluates changes within an area of expertise or sensitive components. | Review and approval permissions; write access granted only when needed for specific duties. |
| Contributor | Proposes changes to code, documentation, or tests. | Permission to create branches/propose changes and read authorized content; changes go through the review process. |
| Automated account | Runs checks, generates reports, updates versions, or publishes releases via workflows. | Tokens or workload identities scoped by repository, operation, and lifetime; do not use human admin permissions unless necessary. |

Exact role names and permission levels vary across platforms. When mapping to a real system, examine the effective permissions of each role, including permissions inherited from groups, organizations, apps, and tokens. Do not rely solely on displayed role names.

### 2.1. Applying least privilege

Least privilege means an identity is only granted sufficient permissions to complete its defined task. A reviewer typically only needs read and approval access; a quality-check bot only needs to read code and write check statuses; a build job may need to write candidate artifacts without deploying to production. Membership administration, modifying branch rules, and managing integrations should be separated from day-to-day coding permissions.

When designing permissions, examine all of the following capabilities:

- Reading repositories, cloning private code, viewing logs, and downloading artifacts.
- Creating branches, pushing commits, editing workflows, opening pull requests, and merging.
- Bypassing reviews or status checks, force-pushing, deleting branches/tags, and changing the default branch.
- Modifying branch rules, code owners, secrets, variables, runners, webhooks, or integrated apps.
- Creating tokens, installing apps, granting cloud permissions, or triggering deployments.

Bypass permissions must be treated as high-privilege access. If the platform allows admins or a specific group to bypass rules, restrict which identities are permitted, record the reason, require a ticket/approval, and review logs after use. Emergency cases must have a clear scope and expiration.

## 3. Managing human identities

User accounts are the gateway to source code and administrative operations. Organizations should use centralized identities, SSO, and MFA per enterprise policy; prioritize phishing-resistant methods for high-privilege accounts. When the platform supports it, synchronize groups and account lifecycles through the identity management system to reduce inconsistent manual provisioning.

Key controls include:

- Require individual accounts; do not share passwords, tokens, or sessions among members.
- Enforce mandatory MFA and apply stronger authentication tiers for organization owners, admins, and release-authorized users.
- Grant permissions through groups aligned to roles and repositories; avoid assigning many individual direct permissions that are hard to audit.
- Define expiration dates for temporary access, contractor access, and external support access.
- Revoke sessions, tokens, and access rights when personnel leave the organization or change roles.
- Review inactive accounts, guest accounts, and members who no longer belong to authorized groups.

Do not treat MFA as a substitute for authorization controls. A strongly authenticated account that holds unnecessary admin permissions still poses major risk if compromised.

## 4. Managing machine identities and automated integrations

Pipelines often need access to repositories, package registries, artifact registries, signing systems, or cloud environments. Each integration needs a dedicated identity so actions can be attributed and revoked independently. Avoid using an employee's long-lived personal token as the default credential for bots or workflows.

Prioritize in an order suited to the platform:

1. **Workload identity or OIDC:** the job proves its identity through a trusted issuer and receives short-lived credentials. Policies on the target side must bind repository, workflow, branch, environment, and audience appropriately.
2. **Managed apps or service accounts:** grant installation permissions scoped to the required repositories, limit permissions by operation, and rotate keys on a schedule.
3. **Narrowly scoped access tokens:** use only when no better method is available; restrict repositories, permissions, lifetime, and owner. Track expiration dates and revocation procedures.
4. **Deploy keys or dedicated credentials:** bind to a single purpose and repository whenever possible; avoid reusing the same key across multiple pipelines.

Each machine identity must have a record containing its owner, purpose, authorized repositories, permissions, issuing source, lifetime, rotation method, secret storage location, and revocation procedure. Unused bots must be disabled and their associated credentials revoked. Do not allow an integrated app to hold organization-wide write access just because one workflow needs to update a single repository.

## 5. Protecting main branches and change history

Main or release branches are direct inputs to trusted builds. Configure branch protection or rulesets to control who can introduce changes into these branches. Commonly required rules include:

- Allow changes only through pull requests or an equivalent review process.
- Require an appropriate number of approvals and approvals from code owners for sensitive files/paths.
- Require mandatory status checks, such as tests, static analysis, secret scanning, and dependency checks.
- Dismiss or require re-review when new commits are pushed after approval, depending on risk level.
- Block force-pushes and deletion of protected branches.
- Restrict or eliminate bypasses; all exceptions must be logged and audited.
- Protect release tags and release creation rules if tags trigger builds or deployments.

Required status checks must be stably identified, bound to trusted workflows, and protected against check names being spoofed by another job. For critical repositories, consider using a merge queue or equivalent mechanism to verify the integrated state before merging. Enabling a rule without an owner to maintain it or without monitoring results creates a false sense of security.

## 6. Change review and CODEOWNERS management

Review is the control point to detect unintended changes, security flaws, or modifications that weaken the pipeline. The review process must specify who has approval authority, the required number of approvals, re-review triggers, and how to handle reviewer conflicts of interest.

Commonly sensitive paths in a DevSecOps repository include:

- `.github/workflows/` or equivalent workflow directories.
- Build, test, release, deploy, and runner bootstrap scripts.
- `Dockerfile`, build images, container configuration files, and deployment manifests.
- Lockfiles, dependency declaration files, action/plugin lists, and package source configurations.
- IaC, security policies, permission configurations, approval rules, and environment management files.
- Tools for signing, provenance generation, SBOMs, and artifact verification.

CODEOWNERS or an equivalent mechanism maps paths to responsible teams or individuals for review. Illustrative example:

```text
# Illustrative example; replace group names with your organization's actual identities
/.github/workflows/       @platform-security
/scripts/release/         @release-engineering
/deploy/                  @platform-operations
/infra/                   @cloud-security
```

The CODEOWNERS file only identifies owners/reviewers according to platform configuration. For approvals to have protective effect, the repository must still enable code owner review requirements in branch rules. Verify that designated teams remain active, have enough members, and have backups during absences. Changes to CODEOWNERS itself must also be reviewed by appropriate authorities, because such changes can transfer approval power to a different group.

Reviewers must inspect the purpose of the change, dependency sources, workflow permissions, inputs passed to shells, accessible secrets, output artifacts, and impact on deployment environments. For security-sensitive changes, require qualified reviewers and separate the author from the approver when risk warrants it.

## 7. Controlling workflow permissions tied to the repository

Workflows stored in the repository can change alongside source code, so permission to modify workflows must be protected just like permission to modify application logic. A small change in a CI file can grant extra token permissions, select a high-privilege runner, or skip a security gate.

Measures to apply include:

- Set default workflow token permissions to read-only; elevate permissions on specific jobs only with clear justification.
- Require code owner review for workflow files, build/release scripts, and runner configurations.
- Pin external actions, reusable workflows, and images to immutable revisions or digests where supported by the platform.
- Separate jobs that test contributed code from jobs that require secrets, artifact write access, or deployment permissions.
- Do not provide production secrets to workflows processing code from forks or untrusted pull requests.
- Use environment protections, deployment approvals, and short-lived workload identities for privileged steps.
- Monitor changes to permissions, runner labels, trigger conditions, reusable workflows, and steps capable of executing external code.

A conceptual reference configuration:

```yaml
repository_governance:
  default_workflow_token: read_only
  protected_branches:
    - main
    - release/*
  pull_request:
    required_review: true
    require_code_owner_review: true
    required_checks:
      - tests
      - secret_scan
      - dependency_audit
  workflow_changes:
    require_security_owner: true
  untrusted_contributions:
    production_secrets: none
    deploy_permissions: none
  production_deploy:
    environment_approval: required
    workload_identity: short_lived
    artifact_reference: immutable_digest
```

This is a conceptual policy illustration, not a direct configuration for a specific platform. The requirements must be translated into corresponding branch rules, permissions, environment protections, and policies in the system in use.

## 8. Governing integrations, webhooks, and apps

Apps installed in an organization or repository can read code, receive events, write statuses, or modify content. Administrators must review the list of installed apps, owners, permissions, authorized repositories, webhook endpoints, event subscriptions, and last review dates.

Before installing or expanding an integration, determine:

- What task does the integration solve, and which internal owner is accountable for it?
- What data does it need to read/write, in which repositories, and does it truly need organization-level permissions?
- What is the vendor's update process, data retention policy, and incident handling mechanism?
- Does the webhook verify signatures, protect its secret, prevent replays, and log events?
- Can credentials be rotated or revoked without disrupting other integrations?

Remove apps that are no longer needed, revoke associated tokens, and verify remaining webhooks. When changing integration permissions, record the requester, approver, new scope, and effective timestamp.

## 9. Governance responsibilities and separation of duties

Repository governance is an ongoing responsibility. Organization owners set policies and bear overall risk accountability; repository admins implement policies within their assigned scope; maintainers uphold quality and merge processes; code owners evaluate domain-specific changes; the IAM team manages identity lifecycles; and the DevSecOps team manages pipeline standards and control evidence.

| Activity | Primary responsible party | Supporting controls |
|---|---|---|
| Approving organization-level permission policies | Organization owner / security governance | IAM, DevSecOps, and service owners |
| Granting or revoking member access | IAM or delegated administrator | Direct manager confirms need; ticket and audit log retained |
| Configuring branch rules and CODEOWNERS | Repository admin / maintainer | Code owners and security reviewers inspect sensitive paths |
| Approving privileged workflow changes | Code owner / security reviewer | Maintainer ensures status checks and policies are satisfied |
| Managing apps and webhooks | Designated integration admin | Security and system owners evaluate scope, endpoints, and secrets |
| Managing tokens and workload identities | Integration owner / DevSecOps | IAM or cloud security verifies permissions, lifetime, and rotation |
| Approving production deployments | Environment authority | Requester and approver separated per policy |
| Periodic access reviews | Repository owner and IAM | Security governance tracks exceptions and remediation results |
| Investigating access incidents | Security incident response | Repository admin, IAM, DevSecOps, and service owners |

Separation of duties reduces the likelihood that one person can author a change, approve it, and deploy it within a high-risk flow. Not every minor change needs multiple layers of approval; the level of separation should match the privileges and impact of the change. Emergency access must be controlled, restricted, and reviewed after use.

## 10. Lifecycle of provisioning, changing, and revoking access

Access rights must be managed alongside personnel and integration lifecycles:

1. **Request:** the manager or service owner specifies the repository, task, permission level, and required duration.
2. **Approval:** the repository owner or authorized party confirms the need; elevated privileges require additional approval.
3. **Provisioning:** add the user to the appropriate group, configure repository permissions, and verify MFA/SSO compliance per policy.
4. **Modification:** when roles change, re-evaluate existing permissions before granting new ones; avoid accumulating permissions across multiple projects.
5. **Review:** periodically confirm that permissions remain necessary, have the right owner, and are appropriately scoped.
6. **Revocation:** upon departure from the organization, contract end, or integration retirement, revoke membership, tokens, sessions, keys, and related permissions.

Access reviews must cover direct permissions, group-based permissions, organization-inherited permissions, app permissions, deploy keys, personal tokens, and bypass rights. Inspect lists of users with admin access, users who can modify rulesets, users who can install apps, and users who can create or use production credentials.

For temporary access, document the requester, reason, approver, scope, and expiration date. If the platform does not support automatic expiration, establish a reminder and confirmation mechanism for revocation. Do not treat a user's lack of recent login as the sole proof that access can be revoked; consult the task owner and check for active dependencies.

## 11. Logging, auditing, and governance evidence

A governance process is only verifiable when evidence exists. Enable and protect audit logs at the organization/repository level if supported by the platform; forward logs to storage with restricted write access and an appropriate retention period. Track at least the following events:

- Adding/removing members, changing groups, roles, admin rights, and bypass permissions.
- Modifying branch rules, rulesets, CODEOWNERS, the default branch, and tag protections.
- Modifying workflows, secrets/variables, runner groups, environment protections, and token permissions.
- Installing/uninstalling apps, modifying permissions, webhooks, deploy keys, and tokens.
- Creating/deleting repositories, changing visibility, transfers, archiving, and release operations.
- Merges, force-pushes, branch/tag deletions, approvals, and deployments involving sensitive environments.

For each significant event, capture the acting identity, timestamp, target object, before/after values if available, request source, and linked ticket/approval. Time synchronization helps correlate logs across source code management, CI, IAM, cloud, and release systems. Do not write raw secrets into logs or tickets; store only safe references and necessary metadata.

Governance metrics to track include the percentage of repositories with branch protection enabled, percentage of workflows using read-only default tokens, number of admin accounts, number of tokens without expiration dates, number of integrations lacking an owner, number of overdue temporary permissions, and time to revoke access after employee departure. Metrics must be tied to targets and remediation owners to avoid collecting numbers without action.

## 12. Handling repository access incidents

When an account, token, or integration is suspected of compromise, prioritize preventing further access and preserving evidence:

1. Identify the potentially affected identities, repositories, organizations, tokens/apps, and time window.
2. Revoke compromised sessions/tokens/keys; disable apps or webhooks if needed to halt ongoing activity.
3. Temporarily restrict write, merge, bypass, or deployment permissions within the affected scope per incident response procedures.
4. Preserve audit logs, commits, pull requests, workflow runs, runner logs, artifact digests, and approval histories.
5. Inspect changes in workflows, CODEOWNERS, branch rules, secrets, dependencies, runners, and integrations.
6. Identify affected commits or artifacts; if needed, rebuild artifacts from verified revisions and verify provenance before release.
7. Restore access following least privilege, update policies, and document root cause, scope, and remediation actions.

Do not delete repositories, logs, or runner images before determining evidence preservation needs. Isolation or suspension must be performed by authorized personnel under the response plan to avoid destroying investigative data.

## 13. Repository governance checklist

- [ ] Every user has an individual identity, SSO/MFA per policy, and permissions granted via appropriate groups.
- [ ] The number of organization owners and repository admins is limited, with clear owners and justifications.
- [ ] Contributors, reviewers, maintainers, and bots have permissions separated by duty.
- [ ] Bypass rights, force-pushes, branch/tag deletions, and ruleset modifications are restricted and audited.
- [ ] Main and release branches require reviews, status checks, and appropriate protections.
- [ ] Workflow files, release scripts, IaC, dependencies, and deployment configurations have code owners.
- [ ] Changes to CODEOWNERS are reviewed; code owner approval requirements are enabled in branch rules.
- [ ] Workflow tokens are read-only by default; privileged jobs receive only necessary permissions.
- [ ] Jobs processing untrusted code cannot access production secrets or deploy permissions.
- [ ] Automated accounts use dedicated identities, narrow/short-lived tokens, or workload identities.
- [ ] Apps, webhooks, deploy keys, and integrations have owners, least-privilege permissions, and revocation procedures.
- [ ] Human and machine permissions are reviewed periodically, with unneeded accounts addressed.
- [ ] Audit logs cover changes to permissions, policies, workflows, integrations, and release actions.
- [ ] Procedures exist for credential revocation, evidence preservation, and recovery after access incidents.

## 14. Outputs to retain after each review cycle

A governance cycle should produce an auditable record containing:

1. **Identity and permission matrix:** users/groups/bots, repositories, roles, effective permissions, owners, and expirations.
2. **Repository control inventory:** branch/tag rules, required checks, CODEOWNERS, default token permissions, secrets, runners, and environment protections.
3. **Integration catalog:** apps, webhooks, deploy keys, tokens, and workload identities along with scope, owner, expiry/rotation, and revocation procedures.
4. **Responsibility matrix:** who requests, approves, implements, reviews, and handles incidents for each governance activity.
5. **Evidence and exceptions:** audit logs, check results, approval tickets, time-bound exceptions, and remediation plans.

Re-review whenever the organization restructures teams, opens new repositories, adds runners or integrations, modifies release processes, or expands deployment permissions. Source code protection is effective when permissions are granted to the right people for the right duties, sensitive changes have accountable reviewers, and every critical governance action can be traced from request to outcome.
