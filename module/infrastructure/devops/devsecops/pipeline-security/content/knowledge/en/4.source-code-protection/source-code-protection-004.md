# Code Ownership for Configurations, Shared Libraries, and Policies

## Objectives and Scope

In a CI/CD pipeline, changing just a few lines of configuration can determine which code gets executed, which jobs receive secrets, which artifacts are released, and who is allowed to deploy. A shared build library can affect dozens of repositories; a security policy can apply organization-wide. Therefore, repository protection requires clearly defining who is accountable for reviewing each type of change and how approval requirements are enforced.

This lesson belongs to the **DEVSECOPS_PIPELINE_SECURITY** module and focuses on establishing **code ownership** for configurations, shared libraries, and policies. A code owner is an individual or team responsible for understanding the context, evaluating the impact, and deciding whether a change meets the standards of the component they oversee. This mechanism creates verifiable review boundaries across the entire pipeline—from workflows, build scripts, and dependencies to policy-as-code, release rules, and deployment configurations.

After completing this lesson, learners will be able to:

- Classify paths and components that require explicit ownership.
- Design an ownership matrix for workflows, configurations, shared libraries, and policies.
- Use `CODEOWNERS` or an equivalent mechanism to automatically assign reviewers.
- Combine code ownership with branch protection, rulesets, and mandatory approval requirements.
- Design cross-functional review workflows when changes affect security and releases.
- Manage ownership for shared libraries, policy-as-code, and organization-wide configurations.
- Verify that sensitive changes cannot be merged or released without required approvals.

## 1. Why code ownership is needed

### 1.1. Configuration is also high-impact code

A repository does not only contain application code. It also contains files controlling how code is built, tested, packaged, and deployed:

- CI/CD workflows and reusable workflows.
- Build, test, release, and deploy scripts.
- Dockerfiles, container build contexts, and image definitions.
- Runner, cache, artifact, and environment configurations.
- Dependency manifests, lockfiles, and registry configurations.
- Infrastructure as Code (IaC) and infrastructure control policies.
- Secret reference configurations, workload identities, and access permissions.
- Branch protection rules, required checks, and policy-as-code.
- Build libraries, internal actions, and repository templates.

A change in these files can alter a job's effective permissions, dependency sources, upload targets, security gate conditions, or the identity used for deployment. A review by someone who only understands application logic may miss impacts at the pipeline layer.

### 1.2. Ownership clarifies review accountability

Without ownership, a sensitive pull request could be approved by someone unfamiliar with what the component does. Conversely, if every change requires a central team, that team can become a bottleneck and delay legitimate work.

Good ownership helps answer:

- Who understands the component's design and risks?
- Who has authority to evaluate changes within that scope?
- When multiple domains are involved, which teams must review together?
- If the primary owner is unavailable, who is the backup?
- When an incident or policy change occurs, who coordinates the response?
- What evidence proves the right people reviewed and approved the change?

Ownership does not mean one individual has to write, review, and operate everything alone. It is a way to assign domain accountability and ensure changes are evaluated by qualified people.

### 1.3. Relation to trust boundaries and least privilege

Workflow files, scripts, and policies often sit on the boundary between untrusted code and high-privilege systems. Anyone with permission to alter them can indirectly modify:

- Read or write permissions of job tokens.
- Secrets and credentials injected into the environment.
- Selected runners and reachable network resources.
- Executed actions, plugins, images, and dependencies.
- Artifacts that are signed, published, or deployed.
- Approval conditions and security gates.

Accordingly, ownership must reflect the component's blast radius. Workflow changes with production release privileges should be reviewed by the CI/CD platform owner and the team accountable for security or releases, per organizational policy.

## 2. Defining the scope requiring ownership

### 2.1. Inventory by function and impact

Start by categorizing files by function. Do not rely solely on file extensions or directory names; a script under `tools/` might hold publish privileges, while a YAML file elsewhere might only hold documentation metadata.

| Component group | Example paths | Risk if changed without domain review |
|---|---|---|
| CI/CD workflows | `.github/workflows/` | Alters triggers, job permissions, secrets, or release conditions |
| Shared actions and workflows | `.github/actions/`, `.github/workflows/reusable-*.yml` | Expands permissions across multiple repositories or executes third-party code |
| Build and release scripts | `scripts/build/`, `scripts/release/` | Alters commands, input sources, or publish targets |
| Container configurations | `Dockerfile`, `containers/` | Alters base images, runtime privileges, or image contents |
| Dependencies | `package.json`, lockfiles, manifests | Adds code sources, changes versions, or runs install scripts |
| Build libraries | `build-logic/`, `buildSrc/`, internal plugins | Affects numerous consuming projects simultaneously |
| IaC and deployment configs | `infra/`, `deploy/`, `charts/` | Opens cloud permissions, alters networks, or deploys to wrong environments |
| Security policies | `policies/`, `security/` | Relaxes controls or creates overly broad exceptions |
| Repository rules | `.github/CODEOWNERS`, templates, policy configs | Weakens review mechanisms and branch protections |

The inventory must reflect actual repositories and systems. If a component is auto-generated, identify the source of truth and the owner of both the source and the generation process.

### 2.2. Classifying by sensitivity level

Three tiers provide a practical starting point:

- **Routine:** narrow-scope changes that do not affect permissions, releases, or shared policies.
- **Significant:** changes to workflows, build logic, dependencies, runners, or deployment configurations within a product group's scope.
- **Sensitive:** changes to production permissions, secret access, signing keys, organization-wide policies, security gates, trust policies, or approval mechanisms.

Sensitivity determines review teams and required approval counts. A single file may span multiple tiers depending on what part is modified. For example, changing a job timeout may be routine; modifying `permissions` to grant package write access may be sensitive.

### 2.3. Component-based ownership, not just directory-based

Paths are how reviews are routed automatically, but risk is tied to component behavior. One script may be called by many workflows; one policy may be imported by many repositories; one shared library may build artifacts for multiple teams.

For each component, document:

- Purpose and scope of use.
- Technical owner and backup team.
- Consuming repositories or workflows.
- Permissions and resources the component can use.
- Interfaces, inputs, and outputs.
- Compatibility and versioning policy.
- Security gates and required evidence.
- Incident handling and emergency update procedures.

If a library is stored in a separate repository, that repository's ownership must reflect consuming teams and release owners. If a library is copied or vendored into multiple places, establish a way to track origins and updates to avoid unmaintained copies.

## 3. Designing an ownership model

### 3.1. Choosing appropriate owners

Owners should have sufficient expertise and authority to evaluate changes. Common roles include:

| Component | Primary owner | Teams that may need additional review |
|---|---|---|
| Workflows and runners | CI/CD platform team | AppSec, operations team |
| Build and release scripts | Build engineering | AppSec, release engineering |
| Shared build libraries | Library development team | Consumer representatives |
| Dependency policies | Supply chain security | Build platform, language teams |
| IaC and cloud configs | Cloud platform / infrastructure | Cloud security, SRE |
| Policy-as-code | Security engineering / policy owners | Platform, compliance |
| Production release rules | Release engineering | Service owner, security |
| CODEOWNERS and branch rules | Repository governance | Platform engineering |

Team names are illustrative only. Organizations must use teams that actually exist and hold appropriate access permissions.

An owner can be a team rather than an individual to preserve continuity. High-impact components should have at least one primary team and one backup team. Avoid making a single individual the owner of organization-wide policies, as leave, role transfers, or departures can stall all changes.

### 3.2. Separating author, reviewer, and approver roles

Roles must be distinguished:

- **Author:** proposes the change and supplies rationale, scope, and test evidence.
- **Code owner:** evaluates domain-specific impact within their assigned paths.
- **Security reviewer:** evaluates permissions, trust boundaries, secrets, dependencies, and abuse potential.
- **Approver:** party authorized to accept risk or permit the change per process.
- **Maintainer:** accountable for operating and maintaining the component after merge.

One person may hold multiple roles in a small team, but for sensitive changes, avoid having the same person propose and self-approve the entire change. Separation of duties rules must be reflected in branch protections or rulesets.

### 3.3. Using default ownership and specialized ownership

A maintainable model typically includes:

1. A default owner for the remainder of the repository.
2. Specialized owners for workflows and build scripts.
3. Owners for shared libraries.
4. Owners for IaC, deployment configs, and environments.
5. Owners for security policies and configurations.
6. Owners for the ownership definition file itself.

This pattern routes sensitive paths to specialists while ensuring regular files still have an accountable party.

Avoid assigning every directory to one generic group. Overly broad ownership floods reviewers with out-of-domain requests; overly granular ownership creates complex rules that are hard to understand and maintain.

### 3.4. Establishing backups and response times

Ownership only works if people respond. Define:

- Backup teams when primary owners are unavailable.
- Channels or procedures for requesting urgent reviews.
- Target response SLAs based on sensitivity tier.
- Escalation paths when no qualified reviewer is available.
- Handover procedures when teams or components change.
- Who is responsible for periodically reviewing the owner list.

Do not resolve missing owners by dropping review requirements. If no appropriate person is available, escalate to governance or risk owners to designate a temporary authorized reviewer.

## 4. CODEOWNERS and review routing mechanisms

### 4.1. How does CODEOWNERS work?

Many source code management platforms support a `CODEOWNERS` file to map paths to accountable individuals or teams. When a pull request modifies declared paths, the platform can automatically request reviews from those owners.

On GitHub, the file can be placed in one of the platform-supported locations such as `.github/CODEOWNERS`, the repository root, or `docs/`; the platform uses the first valid file found in its search order. Check the documentation and behavior of your platform before choosing a location. The example below places the file at `.github/CODEOWNERS`.

`CODEOWNERS` routes review requests; the file itself does not guarantee that a pull request is blocked without approval. Branch protection or rulesets must be configured to require code owner approval on protected branches.

### 4.2. CODEOWNERS example

The following example illustrates a repository with teams owning the CI/CD platform, build libraries, and security policies:

```text
# Default owner for the repository
* @acme/service-maintainers

# Workflows and actions that can control execution permissions
/.github/workflows/ @acme/ci-platform
/.github/actions/ @acme/ci-platform

# The ownership file itself must be protected
/.github/CODEOWNERS @acme/repository-governance

# Build and release scripts
/scripts/build/ @acme/build-platform
/scripts/release/ @acme/release-engineering

# Shared build libraries and internal plugins
/build-logic/ @acme/build-platform

# Security and dependency policies
/policies/ @acme/supply-chain-security
/security/ @acme/appsec

# Infrastructure and deployment configurations
/infra/ @acme/cloud-platform
/deploy/ @acme/release-engineering
```

The handles in the example are placeholders. When applying in practice, replace them with real users or teams that have repository access.

### 4.3. Pattern ordering and scope

In GitHub's `CODEOWNERS`, patterns resemble `.gitignore` syntax with some differences; for instance, negation with `!` and character ranges are not supported. Patterns are case-sensitive. If multiple lines match the same path, the last matching line determines the final owners for that path.

Therefore:

- Place general rules first and specialized rules later.
- Test patterns against real paths, including root files and nested directories.
- Avoid assuming a lint tool or glob library's pattern matching behaves identically to `CODEOWNERS`.
- Do not use negation patterns to try to exclude a file from ownership if the platform does not support them.
- Check edge cases with uppercase letters, dots, or deeply nested directories in filenames.
- Verify that assigned teams hold appropriate permissions in the repository.

A broad pattern placed after a specialized pattern can override the intended owner. Consequently, reviewing `CODEOWNERS` changes must verify final matching outcomes, not just read individual lines in isolation.

### 4.4. Protecting the CODEOWNERS file itself

If anyone with write access can edit `CODEOWNERS` and remove owners from workflows or policies, ownership controls can be disabled by the very change they are meant to govern.

Assign the `CODEOWNERS` file itself to the repository governance team or a trusted administrative group. Combine this with branch protection requiring owner approval for changes to this file. If the platform has separate rulesets or administrative permissions, protect both ruleset configuration changes and bypass rights.

Never allow a single change to simultaneously:
- Remove owners from sensitive directories.
- Relax review requirements.
- Modify workflows to bypass security gates.
- Merge that change without independent approval.

Such modifications must be treated as sensitive policy changes and reviewed under a dedicated process.

### 4.5. Verifying owners can receive and perform reviews

A syntactically valid pattern can still fail to work as intended if a team lacks repository access or its members are inactive.

Periodically verify:

- Teams exist and have appropriate read or write permissions.
- Members can access the repository.
- Teams have at least one active reviewer.
- Owners are automatically requested when pull requests touch covered paths.
- Owners can view diffs and required evidence.
- Rules requiring approval genuinely block merges when approvals are missing.
- Members cannot bypass requirements via unintended permissions.

Establish automated checks or periodic reports to detect nonexistent owners, empty teams, or unassigned sensitive paths.

## 5. Combining ownership with branch protection and rulesets

### 5.1. Requiring code owner approval

For reviews to be effective, branch configurations or rulesets must require:

- Pull requests rather than direct pushes to protected branches.
- Minimum approval counts commensurate with risk.
- Approval from code owners for managed paths.
- Passing required status checks.
- Resolution of review conversations before merging.
- Re-evaluation of approvals when new commits alter reviewed content.
- Restricted bypass rights with audit logging for exceptions.

Option names and behaviors differ across platforms. On GitHub, code owner approval can be enabled in branch protection or rulesets; simply declaring `CODEOWNERS` without enabling this requirement does not create a mandatory merge gate.

### 5.2. Protecting approvals from post-review changes

An approval is only valid for the content the reviewer inspected. If the author pushes additional commits after approval, the platform must have a policy to invalidate stale approvals or require re-approval per rules.

Pay particular attention when final changes touch:

- Workflow `permissions`.
- Lists of accessible secrets or environments.
- Actions, plugins, or images used.
- Release or deployment conditions.
- Dependencies and lockfiles.
- Policy-as-code or exceptions.
- `CODEOWNERS` and branch rules.

Reviews must cover the latest diff, check results tied to the current commit, and the final approval state. Never rely on an approval granted before sensitive changes were added to a pull request.

### 5.3. Bypass rights and administrative accounts

Some platforms allow administrators or special roles to bypass branch protection. These privileges must be restricted, monitored, and used only under emergency procedures.

- Minimize the number of accounts with bypass permissions.
- Separate repository administration rights from production release rights where appropriate.
- Record the reason, approver, and incident ID when bypassing.
- Require post-incident review for emergency changes.
- Periodically inspect audit logs to detect out-of-process bypasses.
- Protect policies and rulesets from being self-modified within normal pull requests.

If an account or token can edit `CODEOWNERS`, disable approval requirements, and merge a change, ownership on paper will not protect the repository. Administrative permission models must be evaluated alongside ownership.

### 5.4. Security gates and code ownership

Ownership determines who must review; security gates provide technical evidence of quality and risk. The two mechanisms complement each other:

| Component | Role |
|---|---|
| `CODEOWNERS` | Routes reviews to accountable parties |
| Branch protection / rulesets | Enforces review requirements before merging |
| Required status checks | Blocks merging when mandatory checks fail |
| Security scanning | Detects issues in source code, secrets, dependencies, and configurations |
| Policy-as-code | Evaluates changes against defined rules |
| Audit log | Retains evidence of reviewers, approvals, and bypasses |

Never use code owner approval to replace automated checks. Conversely, green scanner results do not replace reviewing business impact or permission changes.

## 6. Ownership for workflows and pipeline configurations

### 6.1. Workflows with execution privileges

Workflows determine which events trigger jobs, what code runs, what permissions jobs receive, and where artifacts go. Therefore, owners must understand:

- Triggers and filter conditions.
- Default permissions and per-job permissions.
- Provided secrets and credentials.
- Runner labels, environments, and network access.
- Actions or reusable workflows.
- Artifacts, caches, and registries.
- Security gates and bypass conditions.
- Environment approvals and deployment steps.

A change that only renames a job may be low-risk; changing `pull_request_target`, token permissions, secret inheritance, or high-privilege runners requires thorough review. `CODEOWNERS` routes by path, while review checklists must identify sensitive content inside files.

### 6.2. Build, release, and deploy scripts

Scripts are often where workflow-invoked logic executes. Owners must inspect:

- Inputs that may come from pull requests or external data.
- Handling of environment variables and shell commands.
- Invoked dependencies and tools.
- File, process, and network permissions.
- Credentials that can be read.
- Upload or deployment targets.
- Error handling, retries, and cleanup.
- Build reproducibility and traceability.

If a build script is called by multiple workflows, a change can propagate impact beyond the current repository. Require reviewers to evaluate critical callers and verify input/output contracts.

### 6.3. Runner and environment configurations

Runner configurations can change the isolation level and privileges of every job scheduled onto them. Owners must understand:

- Whether runners are ephemeral or reused.
- Which repositories are permitted to use them.
- Network and internal system access privileges.
- Shared volumes, caches, and workspaces.
- Docker sockets or container runtimes.
- Host credentials and workload identities.
- Runner update, cleanup, and revocation mechanisms.

Changing a runner label or pool assignment can route untrusted jobs onto high-privilege machines. Therefore, owners must inspect both job routing logic and runner trust policies.

## 7. Ownership for shared libraries

### 7.1. Why shared libraries need a dedicated process

Build libraries, plugins, actions, and reusable workflows are typically consumed by many repositories. A single change can affect multiple teams simultaneously, including teams not participating in the pull request.

Common risks include:

- Default changes expanding job permissions.
- Dependency resolution changes breaking build reproducibility.
- Incompatible action or image updates.
- Publish script changes writing artifacts to the wrong destination.
- Cache key changes mixing data across trust levels.
- Shared policy changes causing repositories to lose security gates.
- New versions breaking consumer release pipelines.

Library owners must understand not only the source code, but also how consumers use the library, compatibility commitments, and release procedures.

### 7.2. Establishing consumer contracts

Every shared library should publish:

- Purpose and supported use cases.
- API or input/output contract.
- Required permissions and processed data.
- Version compatibility and deprecation policies.
- Breaking changes.
- Testing and verification methods.
- Release, signing, and provenance retrieval procedures.
- Issue reporting channels and operational owners.

Consumers should not have to read the entire source code to understand what privileges a library uses. Contracts must explicitly state if the library requires tokens, secrets, network access, or write permissions.

### 7.3. Library review and release process

An appropriate process may include:

1. Author describes the objective, blast radius, and intended consumers.
2. Library code owner reviews design, API, and compatibility.
3. Platform or security owner reviews if permissions, credentials, runners, or policies change.
4. CI runs unit tests, integration tests, and compatibility tests against representative consumers.
5. Security gates check dependencies, secrets, configurations, and artifacts.
6. Versions are created per versioning rules and bound to reviewed commits.
7. Artifacts are published with digests and provenance.
8. Consumers update versions via reviewed pull requests.

Never release directly from untested branches or commits. If the library can affect release pipelines, publisher identity controls and registry write permissions must be managed separately.

### 7.4. Testing compatibility and cascading impact

Before changing a shared library, identify consumers that may be affected. Use:

- An inventory of repositories importing or calling the library.
- Contract and integration testing.
- Matrices of supported runtime or platform versions.
- Checks for API and default configuration changes.
- Changelogs highlighting new behaviors and permissions.
- Canary testing with a subset of consumers.
- Mechanisms to roll back or pin to a previous version.

Not every minor change needs the full consumer matrix, but changes to permissions, secret handling, dependency sources, or release behavior require broader testing coverage.

### 7.5. Avoiding bottlenecks from centralized ownership

A platform team can own a library without being the sole contributor. Consuming teams can be allowed to propose changes while library owners remain accountable for reviewing contracts and releases.

This model requires:

- Clear contribution guidelines.
- Backup reviewers.
- Review SLAs aligned with impact levels.
- Deprecation procedures.
- Change announcement channels.
- An inventory of consumers and their owners.

Ownership centers on accountability for quality assurance, not necessarily monopolizing all authoring rights.

## 8. Ownership for policy-as-code and security rules

### 8.1. Policies also need specialist owners

Policy-as-code can check workflows, IaC, containers, dependencies, artifact provenance, or deployment conditions. Policy changes can tighten controls or relax them across the board.

Examples:

- Rules banning images without digests.
- Policies permitting only approved registries.
- Rules requiring short-lived workload identities.
- Conditions mandating provenance before deployment.
- Dependency scanning severity thresholds.
- Rules restricting job permissions.
- Exception lists and expiration dates.

Owners must understand control objectives, enforcement scope, false positives, exception handling, and impact on consuming teams.

### 8.2. Separating policy definers from exception requesters

The policy-owning team defines standards and evaluation logic. Product teams may request exceptions with justification and expiration dates, but should not edit shared policies directly to bypass controls for themselves.

An exception must specify:

- Component and scope of application.
- Accepted risk.
- Business justification.
- Compensating controls.
- Authorized approver.
- Expiration date and re-evaluation conditions.
- Audit evidence.

Exceptions should be represented explicitly in structured data, reviewed by policy owners, and checked automatically for expiration. Avoid hardcoding exceptions into general rules without an owner.

### 8.3. Testing policies before broad rollout

A policy change must test both allowed and blocked cases:

- Valid datasets still pass the gate.
- Violating cases are blocked.
- Active exceptions are handled within their exact scope.
- Expired exceptions are rejected.
- Changes do not inadvertently skip paths or resource types.
- Policies yield deterministic results for identical inputs.
- Results are explainable and tied to a policy version.

For organization-wide policies, use test environments, audit mode, or phased rollouts before enabling full enforcement. Owners must approve changes to logic and enforcement scope.

### 8.4. Protecting the policy engine and policy sources

A policy engine is only trustworthy if policy sources, versions, and input data are protected. Control:

- Who can edit the policy repository.
- Who can publish policy bundles.
- Which policy version is deployed.
- Bundle digests or signatures.
- Workload identities loading the policies.
- Rollback procedures if a policy causes disruption.
- Logs of allow/deny decisions.

Do not allow ordinary jobs to modify the very policies evaluating those jobs. Policy bundle publish permissions must be separated from test execution permissions and require mandatory reviews.

## 9. Review process for sensitive changes

### 9.1. Information authors must provide

A pull request modifying workflows, shared libraries, or policies should state:

- Objective and reason for the change.
- Affected paths and components.
- Impacted repositories, workflows, or consumers.
- Changes to permissions, secrets, runners, and resources.
- New dependencies, actions, or images.
- Test and security scan results.
- Residual risks and rollback plans.
- Requested exceptions, if any.

This information helps owners assess impact without having to infer intent solely from the diff.

### 9.2. Checklist for code owners

**Source and integrity**

- Does the change originate from an appropriate branch and author?
- Are workflows, actions, and images pinned to verified versions?
- Did dependencies and lockfiles change only as intended?
- Are any new scripts or configurations being executed?

**Permissions and trust boundaries**

- Does the job gain additional permissions or secrets?
- Does the runner change trust levels or network access?
- Is data from pull requests passed into commands or scripts?
- Does the shared component use service account privileges?
- Are there indirect paths to publishing, signing, or deploying?

**Security gates and releases**

- Are required checks still enforced?
- Can reviews or gates be bypassed via the new configuration?
- Do artifacts have digests, provenance, and proper signing workflows?
- Do deployments verify sources and approvals?
- Are audit evidence and rollback plans in place?

**Impact and maintenance**

- Which consumers may be affected?
- Are there breaking changes or new defaults?
- Are documentation, changelogs, and migration guides provided?
- Are primary owners and backup reviewers assigned?
- Is there an update plan or exception expiration?

### 9.3. Cross-functional reviews

A change may require multiple owners. For example, modifying a release workflow may require:

- CI platform owner to evaluate runners and job permissions.
- AppSec to evaluate trust boundaries and secrets.
- Release engineering to evaluate publish and deploy flows.
- Service owner to evaluate impact on the application.

Never assume a single approval from any one owner substitutes for all required expertise. Rulesets can require a specific approval count or specific review teams; for complex cross-team requirements, use a dedicated approval workflow or policy check verifying all required approvals are present.

### 9.4. Emergency approvals

Security incidents may demand rapid changes. Emergency procedures should specify:

- Who can request and approve.
- Backup owner teams when primary owners are unavailable.
- Permitted scope of changes.
- Minimum security checks that cannot be skipped.
- How justifications and evidence are recorded.
- Post-incident review deadlines.
- How to revert if changes cause side effects.

"Emergency" must never become a blanket label to skip reviews. Any bypass requires auditing and post-change review by the appropriate owner.

## 10. Maintaining ownership across the lifecycle

### 10.1. Periodic reviews

Ownership evolves as organizations, architectures, and operational responsibilities change. Periodically verify:

- Owners still exist and are active.
- Teams have backup reviewers.
- Repository access permissions are appropriate.
- New paths have assigned owners.
- Sensitive files do not fall under overly broad default rules.
- Legacy workflows or libraries have been retired or transferred.
- Branch protection rules and `CODEOWNERS` remain aligned.
- Policy exceptions have expired or received approved renewals.

Combine scheduled reviews with event-driven triggers when personnel changes, new repositories are created, or pipeline architectures evolve.

### 10.2. Ownership for auto-generated files and components

Some files are generated from templates or generators. Do not assign ownership solely to the generated output files if the generator source dictates the content.

Identify:

- The source template or schema.
- The generator and its version.
- The repository holding the source of truth.
- Who is responsible for releasing the generator.
- Processes for synchronizing consuming repositories.
- How generated files are verified against the source of truth.

If users edit generated files directly, changes may be overwritten on the next generation run. Ownership must direct reviews to the source of truth and the generation workflow.

### 10.3. Handover and retirement

When a library, workflow, or policy transfers to another team:

1. Identify the new owner and handover date.
2. Hand over documentation, dependencies, consumers, and required permissions.
3. Update `CODEOWNERS` and contact lists.
4. Transfer publish, signing, and operational permissions following least privilege.
5. Check related branch rules and workflows.
6. Notify consumers if APIs or support responsibilities change.
7. Verify the previous owner no longer holds unnecessary permissions.

When retiring a component, remove its triggers and permissions, update consumers, and retain necessary evidence. Do not merely delete a directory while leaving behind active service accounts, registry permissions, or policy bundles.

## 11. Verifying ownership mechanisms

### 11.1. Risk – control – evidence matrix

| Risk | Control | Verification method | Passing evidence |
|---|---|---|---|
| Sensitive workflows lack owners | Specialized `CODEOWNERS` | Open a test PR modifying a workflow | The right team is requested for review |
| `CODEOWNERS` edited to remove owners | Dedicated owner for `CODEOWNERS` and branch rules | Attempt to change owners of the file itself | PR requires approval from governance |
| Approvals not enforced | Branch protection / rulesets | Attempt to merge without code owner approval | Merge is blocked |
| Stale approvals remain valid after new commits | Dismiss stale approvals or require latest approval | Push a change after approval | Previous approval is insufficient to merge |
| Owner team inactive | Review membership and permissions | Inspect owner teams and reviewers | Valid owner exists and receives requests |
| Breaking change in shared library | Contract tests and consumer reviews | Modify API in a test branch | CI detects it or requires appropriate approvals |
| Policy relaxed out of process | Policy owners and policy tests | Attempt to modify rules or exceptions | Review and policy checks block unapproved changes |
| Overly broad bypass rights | Limit admins and audit | Inspect rulesets and audit events | Bypasses are restricted and traceable |
| New files lack assigned owners | Ownership coverage check | Add a test sensitive path | Alerts or requires adding an owner |

### 11.2. Checking ownership coverage

Build an inventory of sensitive paths and verify each path has a specific owner. Do not merely verify that a `CODEOWNERS` file exists.

Perform this by:

- Listing workflows, release scripts, policies, IaC, and build libraries.
- Matching each path against patterns.
- Checking final owners after applying pattern precedence.
- Verifying teams hold permissions and have active members.
- Opening a test pull request in a test repository.
- Confirming the correct owner is requested and merging is blocked without approval.

Verification tools must accurately emulate the platform's syntax. A generic glob script may produce different results than `CODEOWNERS` if pattern rules or precedence differ.

### 11.3. Checking permissions and bypass paths

Ownership can be nullified if administrators can merge or modify rulesets without approval. Check:

- Who holds repository and organization admin privileges?
- Who can modify branch protections or rulesets?
- Who can bypass required reviews?
- Do automation tokens have merge or policy modification permissions?
- Are audit events generated for configuration changes and bypasses?
- Are there post-event review processes and notifications to owners?

Test using test accounts or sandbox environments. Never intentionally bypass policies on production branches just to demonstrate risk.

## 12. Common pitfalls

**Adding `CODEOWNERS` without enabling required reviews.** The platform may request owner reviews yet still allow merges without approval if branch rules do not enforce it. Check both routing and blocking mechanisms.

**Using one owner team for every path.** Reviewers lack domain expertise and the central team becomes a bottleneck. Segment by component and impact level.

**Failing to protect `CODEOWNERS` itself.** Contributors can remove owners from sensitive files. Assign ownership to this file and protect branch rules.

**Treating approvals as the sole evidence.** Reviewers may miss the final commit or lack scanner results. Combine approvals with required checks and require re-review when content changes.

**Assigning owners who lack repository permissions.** Rules may fail to generate expected review requests. Verify team permissions and memberships.

**Having no backup owners.** One person's absence can stall all changes. Use teams with multiple reviewers and clear backup procedures.

**Ignoring consumers of shared libraries.** Changes can break multiple pipelines. Maintain consumer inventories, contract tests, and versioning policies.

**Allowing product teams to edit shared policies to bypass gates.** This creates a conflict of interest. Separate policy owners from exception requesters and enforce expirations.

**Failing to audit bypass rights.** Administrators or automation tokens can nullify ownership. Restrict privileges and audit every bypass usage.

**Reviewing ownership only after an incident.** Inactive owners or unowned new paths can persist for a long time. Schedule periodic reviews and automated coverage checks.

## 13. Self-check checklist

Before applying ownership to a repository or updating review workflows, confirm:

- [ ] Workflows, actions, build/release scripts, IaC, dependencies, and policies are inventoried.
- [ ] Paths are categorized by function and sensitivity level.
- [ ] Each critical component has a technical owner and a backup team.
- [ ] Ownership reflects actual privileges and blast radius of the component.
- [ ] `CODEOWNERS` or equivalent mechanisms have patterns verified against platform syntax.
- [ ] Specialized rules are ordered properly and not overridden by general patterns.
- [ ] The `CODEOWNERS` file itself and branch rule configs have appropriate owners.
- [ ] Owner teams exist, hold repository access, and have active reviewers.
- [ ] Branch protection or rulesets mandate code owner approvals.
- [ ] Approvals are re-evaluated on new commits per policy.
- [ ] Required status checks and security gates remain mandatory.
- [ ] Bypass rights are restricted, audited, and reviewed post-use.
- [ ] Shared libraries have contracts, consumer lists, versioning, and release procedures.
- [ ] Policy-as-code has independent owners and time-bound exception processes.
- [ ] Test pull requests confirm the right owners are requested and merges block without approval.
- [ ] Periodic ownership reviews and handover procedures exist when teams or components change.

## Conclusion

Code ownership establishes domain accountability for the components that govern how pipelines execute, use privileges, and release artifacts. `CODEOWNERS` routes reviews by path; branch protections and rulesets turn review requirements into mandatory gates; dedicated ownership for shared libraries and policy-as-code controls cascading impact. The mechanism is trustworthy only when owners have the expertise, access, and backups required, and when approvals are bound to the exact change revision and cannot be nullified by uncontrolled bypass paths. When ownership is regularly maintained and verified, every sensitive change in the CI/CD chain has an accountable reviewer and auditable evidence.
