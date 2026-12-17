# Mapping Who Can Read, Write, and Trigger Each Component

In the `DEVSECOPS_PIPELINE_SECURITY` module, securing CI/CD pipelines requires control from source code and workflow definitions through runners, dependencies, secrets, release artifacts, and deployment environments. To determine whether permissions are properly bounded, teams need a map answering three questions for every component: **who can read, who can write or modify, and who can trigger activity on that component**.

Permission mapping uncovers indirect access paths that ordinary role lists easily miss. A collaborator may lack permission to deploy to production, yet if they can modify a workflow that runs with production credentials, they can influence the deploy job. A job that cannot read secrets directly yet can write a cache that a trusted release job reads can still inject controlled data into the release process. Therefore, map direct permissions, inherited permissions, and trigger paths between components.

## 1. Purpose and Scope of the Permission Map

A permission map is a structured model of **subjects (principals)**, **resources**, **actions**, and **conditions** in the pipeline. It shows what a subject can do to a resource, in which context, and along which path.

| Model element | Question to answer | Examples |
|---|---|---|
| Subject (principal) | Who or which process requests permission? | Developer, dependency update bot, workflow job, runner, cloud account |
| Resource | What does the permission act upon? | Repository, workflow file, secret, cache, registry, production environment |
| Action | Which operation can the subject perform? | Read, write, modify, delete, trigger, approve, sign, deploy |
| Condition | When does the permission take effect? | Protected branch, event type, environment, audience, credential lifetime |
| Access path | Is the permission exercised directly or via an intermediary? | User edits workflow → workflow runs → job gets token → registry |
| Evidence | On what basis is the permission concluded to exist? | ACL config, policy, logs, workflow config, permission check results |

The map should cover the entire code and release chain, including:

- Repositories, branches, tags, pull requests, and source protection rules.
- Workflows, reusable workflows, actions/plugins, and trigger mechanisms.
- Runners, execution hosts, workspaces, caches, and network links.
- Dependency registries, base images, build tools, and packages.
- Secret stores, workload identities, tokens, and service roles.
- Artifacts, SBOMs, provenance, signing systems, and release registries.
- Staging/production environments, approval systems, and deployment targets.
- Logs, audit trails, monitoring systems, and pipeline admin configurations.

Scope does not stop at human permissions. Code running in jobs, bots, called workflows, external actions, runners, and cloud identities can all act as privileged subjects. A map listing only developers and administrators misses most real access paths.

## 2. Classifying Subjects and Trust Levels

Before recording permissions, list all subjects capable of interacting with the pipeline. Distinguish human identities from machine identities, and record the origin and trust level of code each subject can introduce.

| Subject group | Examples | Permissions commonly examined |
|---|---|---|
| Developers | Maintainers, developers, reviewers | Read code, create branches, open pull requests, review, merge |
| Administrators | Repository admins, CI admins, cloud admins | Modify policies, manage runners, secrets, roles, and environments |
| External contributors | Fork contributors, contractors | Submit changes, supply input data to workflows |
| Bots and automated services | Package update bots, release bots | Open pull requests, create tags, update metadata, or publish |
| Workflows/jobs | Test, build, publish, deploy jobs | Read source, run commands, request tokens, write artifacts, deploy |
| Execution components | Runners, actions, plugins, scripts | Execute code, read workspaces, call APIs, or access networks |
| Platform identities | OIDC workload identities, service accounts, cloud roles | Access registries, secret stores, or target environments |
| External services | Package registries, artifact registries, signing systems | Provide data, receive data, verify, or sign artifacts |

Never equate the person triggering a workflow with the identity used by the job. The person opening a pull request may be the triggering actor, while the job runs using a platform-issued token. A workflow may further assume a workload identity to access cloud resources. The map must record each identity separately and show their relationships.

Trust levels must also tie to context. A contributor may be trusted to propose code changes while their pull request contents are still treated as unverified input. An internal bot may be managed by the platform team, yet the bot's token can still be abused if its write permissions are overly broad. Assess permissions based on actual capabilities and verification conditions, not merely subject names.

## 3. Standardizing Actions: Read, Write, and Trigger

The three action groups in the title are a starting point. When building a real map, expand them into concrete permissions so high-impact rights are not overlooked.

| Group | Actions to record | Pipeline examples |
|---|---|---|
| Read | View content, download, list, query metadata | Read source, download dependencies, fetch artifacts, read logs |
| Write | Create, modify, overwrite, tag, upload | Edit workflows, write caches, publish images, update manifests |
| Delete | Delete branches, tags, artifacts, secrets, or logs | Delete releases, delete images, delete audit records |
| Trigger | Launch workflows, jobs, or deployments | Open pull request, push tag, call dispatch API, click run button |
| Approve | Permit crossing a control condition | Approve deployment, grant security gate exception |
| Execute | Run scripts, actions, or tools | Run build scripts, tests, migrations, or deploy commands |
| Issue/exchange identity | Acquire tokens, assume roles, exchange credentials | Obtain OIDC token, assume cloud role, request registry credentials |
| Sign/attest | Generate signatures or attestations | Sign artifacts, sign provenance, attest build origin |
| Administer | Alter policies or grant permissions to other subjects | Add users to admin group, edit branch protection, change trust policy |

In particular, **triggering** is not just clicking a button to run a workflow. It includes generating automated events such as pushes, tag creation, pull requests, release updates, invoking other workflows, or sending API events. Anyone who can trigger controls the timing and part of a job's input data. If that job holds privileges, trigger access becomes an indirect path to sensitive resources.

Write permissions must also be broken down precisely. Writing a new artifact into a build run's temporary staging area is not equivalent to overwriting a production tag, deleting old images, or modifying registry configurations. Likewise, permission to edit application files does not equate to permission to edit workflows or branch protection policies.

## 4. Inventorying Resources by Stage

Every resource must have an identifier specific enough to verify permissions. Avoid vague entries like "repository" or "cloud"; specify which repository, which branch, which registry, which namespace, and which environment.

| Stage | Resources to include in map | Sensitive permissions to look for |
|---|---|---|
| Source code | Repositories, protected branches, tags, pull requests, CODEOWNERS | Edit workflows, change policies, merge, create release tags |
| Orchestration | Workflow files, reusable workflows, actions/plugins, secret mappings | Trigger privileged jobs, alter conditions, pass cross-job data |
| Runner | Runner groups, hosts/VMs, workspaces, caches, networks | Dispatch jobs to trusted runners, read leftover files, write shared caches |
| Dependencies | Package registries, container registries, lockfiles, base images | Swap packages, change tags, add download sources or build tools |
| Secrets and identities | Secret stores, OIDC providers, trust policies, service accounts | Read secrets, request tokens, assume roles, alter audience/claim policies |
| Build and testing | Build outputs, test reports, SBOMs, scan results | Forge results, bypass gates, swap outputs prior to signing |
| Release | Artifact registries, tags, digests, signing keys, attestations | Publish, overwrite, delete, sign artifacts, or alter provenance |
| Deployment | Environments, deployment controllers, clusters/projects, configs | Approve, deploy, change configs, roll back, or delete resources |
| Auditing | Log stores, audit events, policy history | Modify/delete logs, disable auditing, alter retention or log read access |

One resource may have multiple permission layers. For example, a container registry has login, pull image, push image, retag, delete image, and policy admin permissions. An account that only pulls images to deploy should not hold push or delete rights.

## 5. Building a Subject–Resource–Action Matrix

A permission matrix is a straightforward way to start. Rows represent subjects and columns represent resources; each cell records allowed actions and conditions. Use `R` for read, `W` for write, `T` for trigger, `A` for approve, `X` for execute, and `M` for administer/manage. The symbol `—` denotes no permission granted by design.

Condensed example for a repository with build and release pipelines:

| Subject | Source repository | Workflows | Runner/cache | Release secrets | Artifact registry | Production |
|---|---|---|---|---|---|---|
| Fork contributor | R/T via pull request | Cannot edit trusted workflows | X on isolated runner, separate cache | — | — | — |
| Maintainer | R/W on permitted branches | W via protected review | No direct runner access | No default read | Role-scoped permissions | A if in approver group |
| Test job | R | X approved workflows | X, W partitioned cache | — | — | — |
| Publish job | R | X on release events | X on trusted runner | Short-lived credentials per policy | W to authorized release area | — |
| Deploy job | — or R metadata | X deployment workflow | X on deploy runner | Dedicated deploy identity | R by digest | W within app/environment scope |
| CI administrator | M within admin scope | M | M runner policies | M secret configs | M registry policies | No automatic application rights |

This matrix only illustrates the format. When applying it, replace generic cells with concrete resources and actions, such as `R: repository/app@main`, `W: registry/app/releases`, `T: workflow/release.yml`, or `A: environment/production`. Note conditions beside permissions, such as only when tags are signed, branches are protected, or independent approval exists.

Do not collapse read and write into a single `RW` mark if reading and writing carry different risks. Likewise, never write "admin" without specifying scope: repository admin, runner admin, registry admin, and cloud admin are distinct privileges. The goal is for a reviewer to look at any cell and understand exactly what the subject can do.

## 6. Mapping Trigger Paths and Indirect Permissions

A matrix shows permissions per subject–resource pair, yet does not fully capture how one permission leads to another. Supplement it with a diagram of trigger flows and indirect access paths.

```mermaid
flowchart TD
    U[Contributor / Maintainer / Bot] -->|Creates event| E[Repository event]
    E -->|Triggers| W[Workflow definition]
    W -->|Selects job and permissions| J[CI job]
    J -->|Executes code| R[Runner]
    R -->|Reads dependencies| P[Package registry]
    J -->|Requests identity| I[OIDC / Service identity]
    I -->|Scoped credential| S[Secret or cloud service]
    J -->|Builds and writes| A[Artifact registry]
    A -->|Reads by digest| D[Deployment job]
    D -->|After gates and approval| T[Production environment]
    J -->|Writes cache| C[Build cache]
    C -->|Read by later job| D
```

Each arrow should be labeled with the action, identity used, and conditions. For example, "Contributor → Repository event" may be permission to open a pull request; "Repository event → Workflow" is the trigger condition; "Workflow → CI job" determines job and token rights; "CI job → OIDC" is identity request permission; "OIDC → cloud service" is the provider's trust policy.

Indirect paths requiring close inspection:

**Can edit and then trigger.** Someone can edit a script or workflow and then trigger the workflow via pull request or push. If the workflow runs with higher privileges than the editor holds, this combined path can cross intended boundaries. Verify who reviews changes, which events run workflows, and which jobs receive credentials.

**Can write data that a trusted job will read.** A subject lacking artifact publish rights may still write caches, intermediate files, or outputs consumed by a release job. This is a data poisoning path. Partition data by trust level, verify contents, and avoid sharing workspaces/caches between untrusted and release jobs.

**Can trigger a job holding secrets.** Users who cannot read secrets directly may still cause a workflow to run code they control inside a job supplied with secrets. Without job separation or event restrictions, trigger access becomes indirect access to use secrets.

**Can change an artifact reference.** A subject lacking deploy rights may hold permission to move a tag used by a deployment workflow. Deployment could then pull content different from the tested artifact. Deploy by digest and protect tag modification rights.

**Can modify authorization policies.** Someone lacking direct read access to production secrets yet able to alter trust policies, authorized access groups, or environment configs can create a path to obtain credentials. Policy administration rights must be treated as special privileges with independent auditing.

## 7. Computing Effective Permissions from Configurations and Inheritance

Effective permissions are the union of direct permissions, inherited permissions, workflow-granted permissions, and permissions reachable via indirect paths. When mapping, do not inspect ACLs in only one place.

For example, a job may receive permissions from multiple layers:

1. Default repository or organization permissions.
2. Default workflow token permissions.
3. Permissions explicitly declared or restricted on the job.
4. Credentials stored in secret stores or obtained via OIDC.
5. Permissions of service accounts or cloud roles after token exchange.
6. Runner network and filesystem permissions.
7. Permissions inherited by child processes or actions invoked inside the job.

If one layer grants broader permissions than another, a restricting layer may fail to constrain everything. Verify the platform's actual precedence rules. For reusable workflows, inspect caller permissions, permissions passed to the callee, whether secrets are passed explicitly or inherited, and actions executed by the reusable workflow. Never assume a called workflow shares the same trust level as its caller.

For OIDC or identity federation mechanisms, document all checked claims: issuer, subject, audience, repository, ref, workflow, environment, and additional platform-supplied conditions. Overly broad trust policies, such as accepting any branch or any workflow in an organization, can grant sensitive cloud roles to unintended jobs.

Execution permissions also entail read/write permissions on resources reachable from the runner. If a script runs under an account able to read credential files, the script can read credentials even if the workflow has no explicit "read secret" step. When modeling, inspect actual process privileges over filesystems, networks, sockets, and metadata services—not just config lines declaring secrets.

## 8. Assessing High-Impact Permissions

After filling the matrix and diagram, prioritize reviewing permissions that can alter code paths or produce releases.

| Priority permission | Why it is sensitive | Controls to establish |
|---|---|---|
| Edit workflows or build scripts | Can alter commands and permissions used by jobs | Mandatory review, protect sensitive files, diff inspection |
| Trigger jobs with credentials | Can run input code inside privileged contexts | Classify events, separate jobs, and constrain run conditions |
| Administer trusted runners | Can alter execution environment or read leftover data | Restrict admin group, ephemeral runners, audit changes |
| Read secrets or request cloud identities | Can access systems outside CI | Short-lived credentials, narrow scopes, claim-bound trust policies |
| Write shared caches | Can poison data trusted by other jobs | Separate caches by trust level and verify contents |
| Publish or retag artifacts | Can change what gets deployed | Immutable registries, restricted write rights, deploy by digest |
| Sign artifacts or provenance | Can forge origin evidence | Separate signing rights, verify build identity, protect keys |
| Approve or deploy to production | Can modify live operational systems | Independent approvals, per-environment roles, post-deploy audits |
| Modify policies or delete audit logs | Can weaken controls and conceal actions | Separation of duties, ship logs outside pipeline admin reach |

Pay particular attention to subjects that can both edit workflows and approve deployments or administer trust policies. Holding multiple permissions is not automatically wrong, yet examine whether someone can self-propose, self-approve, and self-execute a sensitive change without independent oversight.

## 9. Process for Building and Verifying the Permission Map

Follow this process for each repository or product:

1. **Lock the scope:** identify repositories, workflows, runner pools, registries, secret stores, and target environments included in the map.
2. **List subjects:** enumerate humans, groups, bots, workflow identities, service accounts, and external services.
3. **List resources:** record specific identifiers, owners, environments, and sensitivity levels.
4. **Collect direct permissions:** read ACLs, roles, policies, workflow configs, branch protections, environment rules, and registry permissions.
5. **Record actions:** distinguish read, write, delete, trigger, approve, execute, assume identity, sign, and administer.
6. **Trace indirect permissions:** follow paths from edit → trigger → execute → acquire credentials → write artifact → deploy; inspect caches and cross-job outputs as well.
7. **Verify conditions:** check actual branches, tags, OIDC claims, runner labels, environments, and credential lifetimes.
8. **Reconcile logs:** confirm who exercised permissions, when, on which resources, and outcomes; investigate granted permissions lacking business justification.
9. **Assess and remediate risks:** narrow permissions, separate roles, add approvals, isolate data, or add verification checks.
10. **Assign owners and review schedules:** designate accountability per resource and update the map whenever pipelines change.

Combine declarative configuration with operational evidence. Configs show intended permissions; logs show exercised permissions. Manual checks or safe permission tests can confirm assumptions left unclear by configuration documentation. Never run destructive permission tests against production solely to complete the map.

## 10. Complete Example: From Pull Request to Deployment

Suppose the `payments-api` repository has check, build, publish, and deploy workflows. The team needs to determine who can cause changes to production.

**Step 1 – Code origin:** Fork contributors can open pull requests and supply code changes. They cannot push directly to the main branch. Maintainers review and merge once required checks pass. Workflow files and release scripts are protected by reviews from the platform-owning team.

**Step 2 – Triggering:** Pull requests run check jobs with no secrets on ephemeral runners. Pushes to the main branch trigger trusted builds. Protected release tags trigger publish jobs. Production deployment workflows are triggered only after valid artifacts and environment approvals exist.

**Step 3 – Runners and dependencies:** Check jobs run on runners dedicated to untrusted code; build and publish jobs use separate trusted runners. Pull request caches cannot be read by publish jobs. Dependencies are fetched from lockfiles and approved registries. Runner administrators cannot simultaneously alter production approval policies arbitrarily.

**Step 4 – Secrets and identities:** Check jobs lack permission to read release secrets. Publish jobs request OIDC tokens with claims restricted to repository, workflow, and release tag. The cloud role allows writing only to the application's registry area. Deploy jobs use a dedicated identity, reading only artifacts and updating named production resources.

**Step 5 – Artifacts and deployment:** The registry lets only the publish job write artifacts. After signing and provenance generation, the artifact is identified by digest. The deploy job reads that exact digest, checks evidence and security gates, and waits for an authorized approver. Approvers lack permission to alter artifacts or modify workflows within the same approval flow.

The risky access path to prevent is: Contributor edits script in pull request → job with secrets executes that script → secret is used to write registry → tag is changed → production deploys unintended content. The matrix and diagram demonstrate the multiple controls needed: pull requests receive no secrets, publish jobs run only on trusted events, the registry accepts artifacts only from valid identities, and deployment verifies digests and independent approvals.

## 11. Permission Recording Template per Resource

To keep the map maintainable, give each resource a short record with uniform fields. Store these in a configuration management system or the team's security documentation repository.

| Field | Content to record |
|---|---|
| Resource ID | Full identifier, e.g., `repo/payments-api/workflow/release.yml` |
| Resource owner | Owning group and point of contact |
| Environment / trust level | Public, internal, build-trusted, release, or production |
| Principals | Relevant users, groups, bots, jobs, or service identities |
| Actions | Read, write, delete, trigger, approve, execute, sign, administer |
| Conditions | Branch, tag, event, claims, audience, lifetime, or approval |
| Access path | Direct or via another workflow, runner, token, or service |
| Evidence | Policy/ACL, workflow config, logs, or verification results |
| Risk and control | Primary risks, mitigations, and existing exceptions |
| Review | Review date, reviewer, and next update trigger |

Example record in table form:

| Resource ID | Principal | Action | Condition | Evidence |
|---|---|---|---|---|
| `registry/payments-api/releases` | `job/publish` | Write | Valid release tag; provenance passes | Role binding and image push logs |
| `registry/payments-api/releases` | `job/deploy-prod` | Read | Digest belongs to approved release | Registry policy and pull logs |
| `environment/production` | `group/release-approvers` | Approve | Release request and passing security gates | Environment rule and approval audit |
| `environment/production` | `job/deploy-prod` | Deploy | Post-approval; short-lived role | Cloud IAM policy and deployment logs |

If an owner or evidence for a permission is undetermined, mark it as unverified. Never assume "no permission exists" simply because no config was found. Missing data is a finding to resolve.

## 12. Maintaining the Map as Pipelines Change

Pipeline permissions evolve with users, workflows, tools, and architecture. Update the map when:

- Adding repositories, workflows, reusable workflows, or new actions.
- Changing triggers, run conditions, token permissions, or cross-job data.
- Adding runner groups, long-lived runners, caches, or network connections.
- Adding registries, dependency sources, secrets, service accounts, or OIDC trust rules.
- Changing how artifacts are signed, stored, provenanced, or promoted.
- Adding environments, deployment controllers, approvers, or production permissions.
- Changing admin roles or audit log retention mechanisms.

Incorporate permission reviews into infrastructure and workflow change reviews. For changes that may expand permissions, require resource owners to confirm impact prior to merge. Periodically compare configured permissions against usage logs to uncover excess rights, inactive accounts, and unowned access paths.

Exceptions require justification, an approver, scope, expiration time, and audit evidence. Temporary permissions should auto-expire or undergo review before renewal. When personnel leave the team or bots are retired, revoke corresponding tokens, role bindings, deploy keys, and admin permissions.

## 13. Review Checklist

- [ ] Are humans, bots, workflows/jobs, runners, actions, and service identities all listed?
- [ ] Are repositories, workflows, runners, caches, secrets, registries, and environments specifically identified?
- [ ] Are read, write, delete, trigger, approve, execute, sign, and administer permissions distinguished?
- [ ] Is it explicitly documented which events can trigger privileged jobs?
- [ ] Is it identified who can edit workflows, build scripts, and protection conditions?
- [ ] Are indirect permission paths traced through runners, caches, outputs, tokens, and reusable workflows?
- [ ] Are effective permissions checked after combining organization, repository, workflow, job, and cloud role policies?
- [ ] Are OIDC trust policies verified by repository, ref, workflow, environment, and audience?
- [ ] Are artifact publish permissions separated from artifact read and deploy permissions?
- [ ] Are approval permissions separated from artifact or policy modification permissions?
- [ ] Does every sensitive permission have an owner, conditions, evidence, and review schedule?
- [ ] Can logs identify who triggered and exercised permissions on each resource?

A strong permission map lets teams trace backward from any artifact or deployment to the triggering subject, executed workflow, executing runner, and resource-accessing identity. When the permission matrix, trigger paths, and audit evidence are maintained together, teams can spot excessive privileges before they become an entry path into the pipeline or production.
