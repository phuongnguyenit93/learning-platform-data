# Boundaries Between Organization, Project, Repository, and Environment

In the `DEVSECOPS_PIPELINE_SECURITY` module, protecting CI/CD pipelines requires defining clearly who is trusted, within what scope, and under what conditions. An organization may contain multiple projects; each project may manage multiple repositories; each repository may produce artifacts deployed into multiple environments. These tiers are connected yet do not share the same trust level. Someone permitted to read code in one repository is not thereby authorized to publish organization-wide packages or deploy to production.

A **trust boundary** is the point where privileges, identities, data, or responsibilities transfer from one administrative domain to another. Boundaries must be expressed as verifiable policies: identity authentication, resource-level authorization, access conditions, control over transiting data, and audit logs. Merely splitting folders, projects, repositories, runners, or environments in an admin UI does not create a security boundary if credentials and privileges are still shared.

This lesson focuses on four common tiers:

- **Organization / tenant:** the highest administrative domain in a code or CI platform, where identities, organization-wide policies, member governance, and auditing apply.
- **Project / team:** the domain grouping repositories, pipelines, resources, and owning teams for a product or workload.
- **Repository:** the domain holding source code, workflows, build configuration, and change history; also where untrusted code may enter via pull requests or dependencies.
- **Environment:** an operational domain with distinct purpose and risk such as development, test, staging, and production, with corresponding data, credentials, networks, and deployment rules.

Exact naming and hierarchy vary by platform. Some systems use workspaces, folders, groups, namespaces, or subscriptions instead of organization/project. When designing controls, identify the actual governance function and effective permissions of each layer rather than relying solely on labels.

## 1. Trust Domain Model

Hierarchical models help locate where policies live, but permissions should not automatically cascade from parent tiers down to every child resource. For example, mandatory MFA may apply organization-wide; repository write access belongs only to the project's development team; production deployment rights belong only to the identity of a verified release job.

```mermaid
flowchart TB
    O[Organization / Tenant<br/>Identities and shared policies]
    O --> P1[Project A<br/>Team and resources A]
    O --> P2[Project B<br/>Team and resources B]
    P1 --> R1[Repository service-a]
    P1 --> R2[Repository service-b]
    P2 --> R3[Repository service-c]
    R1 --> C[CI build and checks]
    C --> A[Artifact with digest and provenance]
    A --> D[Development]
    A --> S[Staging]
    A --> PR[Production]
    style O fill:#e8f1ff,stroke:#4776b8,color:#123
    style P1 fill:#eef6ff,stroke:#4776b8,color:#123
    style P2 fill:#eef6ff,stroke:#4776b8,color:#123
    style R1 fill:#e9f7ef,stroke:#39845a,color:#132
    style R2 fill:#e9f7ef,stroke:#39845a,color:#132
    style R3 fill:#e9f7ef,stroke:#39845a,color:#132
    style C fill:#fff4e5,stroke:#b7791f,color:#332
    style A fill:#f4edff,stroke:#8060aa,color:#213
    style D fill:#f5f5f5,stroke:#777,color:#222
    style S fill:#fff4e5,stroke:#b7791f,color:#332
    style PR fill:#fce8e8,stroke:#b65a5a,color:#321
```

This diagram shows one resource organization example. Artifacts built from a repository may be promoted across multiple environments, but each transition must verify provenance, permissions, and the receiving environment's policies. Development, staging, and production must not become three labels for the same credential or administrative privilege.

A meaningful boundary should answer four questions:

1. **Which subject may cross?** Which user, group, service account, workflow, runner, or workload identity is permitted access?
2. **Which action is permitted?** Read, modify, create, sign, publish, approve, deploy, or administer?
3. **Which resource may be affected?** Which specific repository, project, package, namespace, cloud account, or environment?
4. **What are the verification conditions?** MFA, protected branch, reviewed workflow, artifact with valid provenance, approval, or token lifetime?

## 2. Distinguishing the Four Boundary Tiers

| Tier | Governance question | Resources typically in scope | Representative controls |
|---|---|---|---|
| Organization | Who may join and which baseline policies are mandatory? | Members, groups, SSO, policies, audit, runner pools, integrated apps | SSO/MFA, separated admin roles, repository policies, app allowlists |
| Project | Which team owns the product and may access project resources? | Repositories, pipelines, registry namespaces, service accounts, backlogs, cloud resources | Role-based groups, per-project permissions, privilege budgets, owners, and periodic reviews |
| Repository | Which code and workflows may change, run, and release? | Source, branches, tags, workflows, repo-level secrets, build configs | Branch protection, required reviews, CODEOWNERS, per-job tokens, pull request controls |
| Environment | Which builds and identities may alter target systems? | Environment secrets, clusters, namespaces, databases, endpoints, runtime data | Dedicated accounts, approvals, network policies, artifact verification, deployment audits |

Not every platform natively provides all four tiers. If one layer lacks its own authorization mechanism, the organization must emulate the boundary using separate groups, policies, accounts, or resources in adjacent layers. Document where the control is enforced and what evidence proves it is effective.

## 3. Organization-Level Boundaries

The organization is where identities and baseline rules for member projects are established. If an organization admin account is compromised, an attacker can alter memberships, integrated apps, repository policies, or shared runners. Organization-level admin privileges should therefore be held by few individuals, strongly protected, and separately audited.

### Identity and Membership

- Connect the platform to an enterprise identity provider where possible; enforce SSO, MFA, and centralized account lifecycle management.
- Use groups aligned with roles and responsibilities. Identity admins, platform admins, project maintainers, developers, and auditors need distinct privileges.
- Prefer granting access through managed groups rather than adding individuals directly to many repositories. Leaving the organization or changing teams should automatically revoke obsolete access.
- Control guest accounts, contractors, bots, and OAuth/Git integration apps. Assign an owner, permission scope, and expiration to each external access grant.
- Use dedicated break-glass emergency accounts if required by procedure, store credentials securely, and audit every use.

### Shared Policies

An organization can enforce baseline requirements for repositories and pipelines: mandatory MFA, prohibition of non-expiring tokens, mandatory review of workflow changes, restrictions on third-party actions or apps, enabled audit logs, and rules on permitted runner types. Org-wide policies should define a floor; high-risk projects can enforce stricter rules.

Do not issue a secret or token with org-admin rights to every workflow. If org-level automation is needed, use a dedicated app or service identity, restrict accessible repositories, apply least privilege, and retain activity logs. Automation credentials should never depend on an employee's personal account.

### When to Separate Organizations or Tenants

Separating organizations/tenants can be appropriate when there are major legal, customer, data, administrative, or trust-level boundaries. For instance, internal product repositories and a client's repositories may require distinct member groups, integrated apps, and sharing policies. Separation only works if identities, runners, secrets, registries, and cross-domain links are also controlled. If two tenants share one admin account or full-privilege credential, the boundary is weakened.

## 4. Project-Level Boundaries

A project is typically the unit binding access to a product, service, or owning team. Distinguish project members from organization members: access to one project does not imply access to all other projects.

Role-based project permission design:

| Role | Appropriate permissions | Permissions requiring separate control |
|---|---|---|
| Project owner | Manage members and resources within project scope | Org admin, tenant admin, or company-wide production admin |
| Maintainer | Manage repositories, review changes, and configure assigned pipelines | Altering org policies, granting cross-project secrets, self-approving high-risk releases |
| Developer | Contribute code, open pull requests, run checks | Modifying protected branches, managing privileged runners, releasing to production |
| Security reviewer | View scan results, policies, and release evidence | Modifying code or bypassing security gates without an exception process |
| Auditor | Read logs, configs, and control evidence | Modifying workflows, secrets, artifacts, or environments |

Measures to apply:

- Each project has a primary owner and backup owner; designate accountability for repositories, pipelines, registries, and environments.
- Separate package namespaces or repositories per project. Project A's publish privileges must not write into Project B's packages.
- Create dedicated service accounts for project integrations. Never reuse one org-wide bot token across projects with different trust levels.
- Govern how projects use shared runners. Org runners may serve multiple projects, provided untrusted jobs never share workspaces, credentials, or network access with release jobs.
- Review memberships and permissions when projects transfer teams, conclude, or change owners. Remove stale permissions and revoke credentials of inactive pipelines.

When multiple products have distinct release lifecycles, data, or operations teams, lumping them into one project solely for convenience can grant overly broad access. Conversely, splitting projects too finely while giving one shared admin group full rights creates administrative units without reducing risk. Partition according to actual accountability and trust boundaries.

## 5. Repository-Level Boundaries

A repository holds both application code and pipeline control logic. Anyone permitted to change workflows can alter executed commands, secret retrieval, artifact destinations, or job token permissions. Source write access and workflow modification rights therefore directly impact the software supply chain.

### Protecting Source and Workflow Changes

- Protect default and release branches; require pull requests, independent reviews, mandatory checks, and rules against force-pushes or out-of-process branch deletion.
- Use CODEOWNERS or equivalent mechanisms to require appropriate owners to review workflow directories, build/deploy scripts, policies, dependency lockfiles, and runner configs.
- Restrict permissions to create, modify, and delete release tags. If tags serve as release triggers, enforce protection rules and verify the commit pointed to by the tag.
- Treat pull requests from forks and untrusted contributors as untrusted input. Withhold secrets and write tokens from workflows executing that code.
- Audit reusable workflows and third-party actions. A high-privilege central workflow can become a concentration of risk for every repository calling it.
- Avoid running pull request code in a high-privilege context. In GitHub Actions, carefully evaluate `pull_request_target` and any steps checking out or running pull request code on that event.

### Separating Permissions by Repository

Do not assume repositories inside the same organization share the same trust level. Public library repositories, experimental repositories, infrastructure repositories, and repositories containing production release logic have different risk surfaces. Apply corresponding policies and runners, especially when workflows can reach internal networks or secrets.

In monorepos, directory-based permissions and CODEOWNERS help divide review duties, yet they do not necessarily create runtime security boundaries. If build jobs for multiple components share tokens, runners, caches, or artifact stores, compromising one component can affect others. Where real isolation is required, separate jobs, credentials, runners, artifacts, and deploy permissions per service.

For private repositories consumed by multiple projects, manage consumer access explicitly. Source read access should not imply permission to modify pipelines or publish packages. If central workflows are reused, pin immutable versions, review updates, and constrain the permissions a called workflow may request.

## 6. Boundaries Between Environments

Environments reflect distinct risk levels and operational purposes. Development may tolerate synthetic data and frequent changes; staging should mirror release configurations; production holds live data and services and therefore requires tighter access, monitoring, and approval.

| Attribute | Development | Staging | Production |
|---|---|---|---|
| Purpose | Early development and testing | Validate release candidates | Serve live users and data |
| Deploy identity | Project-scoped dev account | Dedicated staging account | Dedicated workload identity scoped per service/resource |
| Secrets | Synthetic data, limited credentials | Staging credentials, controlled data | Production secrets, delivered only to approved jobs |
| Artifact source | Experimental builds or artifacts | Artifacts passing tests and gates | Same verified and promoted digest |
| Approval | Per team workflow | May require reviewer or release owner | Independent approval and change/release policy |
| Network and data | Isolated, no production access unless required | Restricted connectivity to test systems | Strict network policy, allowlist and need-based access |
| Auditing | Build/test logs | Release candidate verification logs | Approval, identity, digest, change, and deploy result logs |

Do not separate environments merely by a variable name like `ENV=production`. Enforcement must occur at the identity provider, cloud account/subscription, cluster, namespace, secret store, network, and deployment platform. A pipeline can accidentally pass the wrong environment variable; actual permissions must be constrained on the target system side.

### Separating Credentials and Data

- Each environment has its own secret store or credential namespace; staging tokens must never be permitted to access production resources.
- Use workload identity or OIDC federation bound to the appropriate repository, branch, workflow, and environment. Verify issuer, audience, and platform-issued claims.
- Do not copy production data down to development or staging without appropriate de-identification, approval, and access controls.
- Restrict network connectivity between environments. A job in development should have no direct network path to production metadata services, databases, or control planes.
- Separate deploy privileges from approval privileges. The person or identity producing a release candidate should not automatically have authority to approve that same release when policy requires independent control.

### Promoting Artifacts Across Environments

A trustworthy process builds one artifact from an identified source revision, computes its digest, and generates provenance. That same artifact is then promoted through development, staging, and production. Each environment re-verifies digest, provenance, policy, and approval conditions prior to accepting the artifact.

Rebuilding per environment can cause contents to differ from the tested build. If rebuilding is unavoidable due to differing configs or data, explicitly identify what changes, generate new provenance evidence, and re-run required checks. Never rely solely on filenames or mutable tags to identify artifacts.

## 7. Controlling Cross-Boundary Paths

Risks frequently appear at interfaces between domains: org members accessing projects, repository workflows invoking central workflows, jobs pulling packages from registries, build jobs pushing artifacts toward environments, or deploy jobs requesting tokens from identity providers. Each link must be modeled and verified individually.

| Path | Common risk | Controls required |
|---|---|---|
| Individual account → organization | Account takeover or lingering access after personnel departure | SSO/MFA, centralized groups, offboarding process, login audits |
| Org group → project | Group members hold permissions exceeding project duties | Role-based groups, explicit project permissions, membership reviews |
| Pull request → privileged workflow | Untrusted code reads secrets or acquires write tokens | Read-only permissions, no secrets, isolated runners, workflow reviews |
| Repository → reusable workflow | Central workflow called with untrusted inputs or excessive permissions | Pin immutable ref, restrict inputs, verify caller/callee and job rights |
| Build → registry | Artifacts or packages overwritten, forged, or published to wrong namespace | Per-project publish credentials, digests, provenance, immutability, and audits |
| CI identity → cloud | Trust policy accepts tokens from untrusted repositories or branches | OIDC claim conditions, dedicated audiences, narrow role scopes, short-lived tokens |
| Staging → production | Unverified artifacts or approvals unbound to deployed content | Promote immutable digests, gates, approvals, and verify right before deploy |
| Runner → internal network | Build code reaches management services or out-of-scope data | Network segmentation, egress allowlists, trust-tiered runner pools |

Do not rely on a single control. For instance, production approval does not compensate if the artifact can be swapped after approval; OIDC does not guarantee safety if the trust policy allows every repository; dedicated runners do not protect secrets if untrusted jobs are granted those secrets.

## 8. Federated Identities Between CI and Target Systems

OIDC federation allows CI workloads to prove identity to cloud or external services without storing long-lived access keys in repositories. However, an OIDC token is only proof of identity; the target system must apply a trust policy to decide which tokens can be exchanged for access rights.

Trust policies should constrain appropriate attributes:

- **Issuer:** accept only the configured CI identity provider.
- **Audience:** token issued specifically for the intended receiving service or role.
- **Organization and repository:** restrict which repositories can request the identity.
- **Ref or branch:** allow only protected branches/tags or valid release refs.
- **Environment:** production roles trust only jobs bound to a policy-protected production environment.
- **Workflow identity:** where supported by the platform, restrict to reviewed and pinned workflows or reusable workflows.
- **Lifetime and scope:** short-lived tokens with permissions scoped to the exact project, account, namespace, or resource.

Claims and `subject` formats vary across platforms, configurations, and versions. Inspect actual tokens in a test environment and consult provider documentation to write accurate conditions; never copy a claim pattern unverified. Avoid overly broad wildcard conditions such as accepting every repository in an organization when only one release repository needs that permission.

The policy example below is a logical illustration, not a specific cloud provider's configuration syntax:

```yaml
federated_identity:
  issuer: trusted-ci-provider
  audience: deploy-service
  repository: company/payments-api
  ref: refs/heads/main
  environment: production
  workflow: .github/workflows/release.yml
  token_ttl: short-lived
permissions:
  resources:
    - production/payments-api
  actions:
    - deploy
    - read-release-status
```

In this example, only the release workflow of the specified repository, running from the protected branch and bound to the production environment, can request the deploy identity. The granted permissions apply only to the payments-api service. Pipeline approvals and artifact verification must still be configured separately; a trust policy does not by itself verify build quality or provenance.

## 9. Protecting Shared Workflows and Runners

Central workflows, runner pools, and internal actions standardize builds, scans, and deploys, yet they can also spread risk if they carry broad permissions or fail to validate callers.

For reusable workflows:

- Define which repositories are permitted callers and which inputs are accepted. Do not treat all callers in the same organization as equally trustworthy.
- Pin workflows by commit SHA or immutable version; update through reviews and caller impact checks.
- Grant permissions on the jobs that need them and pass secrets explicitly. Avoid inheriting all caller secrets or tokens unnecessarily.
- Never run scripts or check out untrusted caller content inside jobs holding signing, publish, or deploy rights.
- Record source workflow, caller, commit, and execution identity for incident investigation.

For shared runners:

- Partition pools by trust level and accessible resource types. Jobs from forks must not run on pools with internal network access or sensitive credentials.
- Prefer ephemeral runners, dedicated workspaces, and post-job state destruction. Never allow tokens, files, processes, or caches from a prior job to affect a subsequent job.
- Restrict network egress; avoid mounting the Docker socket, host filesystem, or admin credentials into ordinary jobs.
- Isolate caches and intermediate artifacts by repository, branch, and trust level. Verify integrity before trusted jobs consume data produced by other jobs.
- If runners are centrally managed, separate runner admin rights from repository management and production deploy rights.

## 10. Example Release Flow with Clear Boundaries

Suppose an organization has multiple projects, with the Payments project managing repository `payments-api` and deploying the service to staging and then production. The flow can be designed as follows:

1. A contributor opens a pull request. The workflow only reads source, runs lint/tests, and scans on an isolated runner. It has no production secrets, publish rights, or internal network access.
2. Maintainers and designated owners review source, workflows, dependencies, and policies. Protected branches accept changes only after required checks pass.
3. Pushing to a trusted branch triggers a build. The job uses a dedicated build identity, reads locked source and dependencies, and produces the artifact, digest, SBOM, and provenance.
4. The artifact is stored in the Payments project's registry namespace. Credentials write only to that package; the registry logs events and prevents overwriting released versions.
5. The release job verifies provenance, digest, security gates, and release policy. That same digest is promoted to staging for integration testing.
6. Once staging satisfies criteria, the release owner approves production. The deploy job obtains an OIDC token with matching audience and claims, accessing only Payments production resources.
7. Before deploying, the job re-verifies digest and provenance. The system records actor, workflow run, commit, digest, approval, environment, result, and timestamp.
8. If an incident occurs, the team can revoke identities, block affected digests or versions, roll back to a verified artifact, and trace related deployments.

This flow places checkpoints across all four tiers: organization manages identities and baseline policy; project manages owners and namespaces; repository controls source and workflows; environment controls credentials, approvals, and target resources.

## 11. Configurations That Erode Boundaries

| Configuration | Why the boundary fails | Adjustment |
|---|---|---|
| Org admin token stored in secrets of many repositories | Code running in one repository can affect the entire org | Use dedicated identities, per-project rights, and short-lived tokens |
| All projects share one cloud service account | Compromising one project exposes other projects' resources | Separate service identities and scope by project/resource |
| Experimental repository uses production runners | Experimental code gains network and sensitive credential paths | Separate runner pools and restrict networks |
| Pull requests receive secrets or write tokens | Contributor-controlled code can exfiltrate credentials | Withhold secrets, restrict tokens, control events and workflows |
| Central workflow referenced by mutable tag | Workflow contents can change without callers noticing | Pin commit SHA and review updates |
| All environments use the same credentials | Staging privileges effectively become production privileges | Dedicated credentials and identities per environment |
| Deploying by overwritable artifact tag | Post-approval artifact can differ from reviewed artifact | Use digests, immutable registries, and pre-deploy verification |
| Approval bound only to run, not digest | Actual deployed content can change after approval | Bind approvals to commit, digest, and release metadata |
| Group memberships left unreviewed | Stale privileges linger after role changes or departures | Offboarding workflow and periodic access reviews |
| Runners share caches between untrusted and trusted jobs | Build inputs can be poisoned through the cache | Partition caches, verify origins and integrity |

Another warning sign is policies documented only on paper without enforcement mechanisms. For example, a rule saying "only release managers deploy to production" is insufficient if any developer can fetch credentials or call the deploy API directly. Policies must be enforced at the identity provider and target system, while auditing alternative access paths.

## 12. How to Design and Verify Boundaries

Follow this process:

1. **Inventory domains and assets.** List organizations/tenants, projects, repositories, workflows, runners, registries, secret stores, cloud accounts, clusters, and environments. Record owners and sensitivity levels.
2. **Map access and artifact flows.** Identify which users, jobs, and service identities cross from which domain to which domain; identify which data, tokens, and artifacts traverse each link.
3. **Classify trust levels.** Distinguish external contributors, internal members, unprotected branches, protected branches, release workflows, and production deploys. Document trust assumptions for each group.
4. **Define policies at each layer.** Place identity policies at organization, resource rights at project, source/workflow controls at repository, and approvals/credentials at environment.
5. **Narrow cross-domain permissions.** Each link carries only the required actions, resources, conditions, and duration. Avoid wildcards whenever tighter bindings are possible.
6. **Protect transiting data.** Authenticate origins, validate inputs, use digests/provenance for artifacts, protect secrets, and write audit logs at handoffs.
7. **Test allow and deny paths.** Test both valid identities and invalid cases: wrong repository, wrong branch, wrong audience, wrong environment, expired token, mismatched digest, and unauthorized approvers.
8. **Review changes and exceptions.** Whenever transferring repositories, changing owners, adding reusable workflows, swapping runners, or creating new environments, re-evaluate affected boundaries. Every exception needs an owner, justification, scope, and expiration date.

### Minimum Verification Matrix

| Test scenario | Expected result |
|---|---|
| Project A member accesses Project B registry | Denied unless explicitly authorized |
| Fork contributor opens a pull request | Runs only secret-free jobs without sensitive write permissions |
| Workflow from unapproved repository requests cloud identity | Trust policy rejects the token |
| Staging token calls production API | Denied at the target system |
| Artifact digest differs from release metadata | Security gate or deploy job rejects |
| Provenance signed by untrusted builder | Blocked from promotion to sensitive environments |
| User without reviewer role approves production | Approval is not accepted |
| Member removed from organization | Org, project, and related personal credentials are revoked |
| Untrusted job reads release job cache | Unable to access trusted cache |

Testing should inspect platform logs, effective permissions at target systems, and actual test runs. A YAML config that looks restrictive does not prove tokens or roles are actually constrained as intended.

## 13. Auditing and Responding to Boundary Crossings

Logs must link actions to specific identities, resources, and artifacts. Depending on the platform, collect:

- Login events, MFA, membership changes, and group changes at the organization level.
- Changes to project permissions, service accounts, integrated apps, and policies.
- Changes to branch protection, CODEOWNERS, workflows, secrets, and runners at the repository level.
- Workflow runs, source events, commits, runner identities, token audiences, scan results, and security gates.
- Artifact digests, provenance, signatures, SBOMs, registry events, and promotions.
- Approvers, environments, deploy identities, target resources, outcomes, and deployment timestamps.

When a boundary crossing is suspected, identify the affected domain and adjacent domains reachable via inherited permissions or shared links. Revoke related tokens and sessions, disable compromised apps or service identities, isolate runners, quarantine suspect artifacts/digests, and pause promotions as needed. Trace repositories, projects, and environments reachable by that identity; inspect caches, registries, and credentials used.

After containment, fix trust policies and permissions at the right layer, rotate credentials if necessary, recover from verified artifacts, and re-test denied cases. Document root cause, exposure window, affected resources, and preventive measures. The goal is that an incident in one repository or project never automatically opens a path to the entire organization and production.

## 14. Self-Assessment Questions

- Can the organization prove who its members are, which groups hold admin rights, and which third-party apps currently have permissions?
- Does each project have dedicated owners, service identities, and resource namespaces?
- Are changes to workflows, build/deploy scripts, and policies reviewed by accountable owners?
- Can untrusted repositories run on internal runners or read caches of release jobs?
- Do OIDC tokens bind specific repository, ref, workflow, audience, and environment claims?
- Can staging access production secrets or resources?
- Do promoted artifacts keep the exact same digest from build to production with verified provenance?
- Are approvals bound to the actual commit and digest about to be deployed?
- Can a deployment be traced backward to workflow run, repository, commit, builder, and approver?
- When personnel leave the organization or projects change owners, what process revokes old permissions and credentials?

Useful metrics include the percentage of repositories enforcing branch/workflow policies, percentage of project-scoped service identities, count of credentials shared across environments, percentage of production deploys with valid provenance, count of runners shared across trust levels, and permission revocation time upon personnel changes or incidents. Evaluate these metrics alongside runtime evidence and negative test results; green dashboard settings alone do not prove boundaries are enforced.
