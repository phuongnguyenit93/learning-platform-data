# Comparing Bitbucket Cloud and Bitbucket Data Center

Bitbucket is a Git repository collaboration platform supporting repository organization, branch management, permissions, pull requests (PRs), code review, and release workflow integration. The two primary deployment options are **Bitbucket Cloud** (a service operated by Atlassian) and **Bitbucket Data Center** (software self-deployed and operated by the enterprise). Both serve team source code management, yet differ significantly in infrastructure responsibility, administration, CI/CD integration, and operational cost.

After this lesson, learners will be able to:

- Distinguish Cloud's SaaS model from Data Center's self-managed model.
- Compare repository organization, access permissions, code review, merge checks, CI/CD, runners, webhooks, and security.
- Choose the right option for a development team based on technical, data, and resource requirements.
- Identify checkpoints when migrating from Data Center to Cloud and accurately interpret Atlassian's Data Center licensing roadmap.

## 1. Two Deployment Models

**Bitbucket Cloud** is a SaaS service accessed through Bitbucket on Atlassian's infrastructure. Organizations create a **workspace**, organize **projects** and **repositories**, and grant member access; Atlassian operates the application servers, maintenance, upgrades, and service storage infrastructure. The organization remains responsible for access policies, code quality, accounts, repository settings, secrets, and the target systems CI/CD deploys to.

**Bitbucket Data Center** is a self-managed product deployable in a private data center or on cloud infrastructure controlled by the enterprise. The enterprise deploys the application, connects databases and storage, performs upgrades, monitoring, backups, recovery, security patching, certificate management, and high-availability operations. Data Center supports multi-node architecture and **Smart Mirroring** for geographically distributed teams; actual benefits depend on infrastructure design.

Note: **Bitbucket Server** (the legacy self-managed edition) and **Bitbucket Data Center** are not interchangeable names. When comparing features or planning migrations, always identify the exact product and version in use.

### Responsibility Diagram

~~~mermaid
flowchart TD
    Dev["Developers and reviewers"] --> Choice{"Bitbucket platform"}
    Choice --> Cloud["Cloud: Atlassian operates Git service"]
    Choice --> DC["Data Center: Enterprise operates Git service"]
    Cloud --> CP["Bitbucket Pipelines"]
    CP --> CR["Atlassian runners or self-hosted runners"]
    DC --> Ext["Bamboo / Jenkins / external CI tools"]
    CR --> CD["Test, build, release"]
    Ext --> CD
~~~

The diagram shows where the **code hosting service** and **build jobs** run. Cloud runners can reside on enterprise machines, yet that **does not turn a Bitbucket Cloud repository into a self-hosted repository**.

## 2. Quick Comparison Table

| Criterion | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| Model | SaaS on Atlassian infrastructure | Self-deployed on enterprise-managed infrastructure |
| Management structure | Workspace → project → repository | Instance → project → repository |
| Operations and upgrades | Atlassian performs platform upgrades and maintenance | Operations team handles upgrades, patching, resource monitoring, and recovery |
| High availability | Per service architecture and Cloud plan commitments | Self-designed clustering, load balancing, storage, database, and recovery procedures |
| Permissions | Workspace roles, project/repository permissions, and branch restrictions | System/global, project, repository, and branch permissions |
| Pull requests and code review | PRs, comments, review requests, merge checks | PRs, comments, review requests, merge checks |
| Merge check enforcement | Checks available across plans; **enforce** checks per plan capability, notably Premium | Configure merge checks and policies at appropriate levels; extensible via apps/hooks |
| CI/CD | Built-in **Bitbucket Pipelines**; declared via YAML | Typically connects to **Bamboo, Jenkins**, or other CI; no built-in Bitbucket Pipelines like Cloud |
| Job execution | Atlassian runners or Pipelines **self-hosted runners** | CI agents/runners managed by external CI systems |
| APIs, webhooks, integrations | REST API, webhooks, Marketplace/Forge, and Atlassian Cloud services | REST API, webhooks, plugins/hooks, and integrations suited to the Data Center version |
| Identity management | Atlassian accounts; SSO/IdP and advanced security requirements depend on plan or Atlassian Guard | Can integrate enterprise-managed identity systems and authentication mechanisms |
| Data location | Per residency options and availability commitments **specific to Bitbucket Cloud**; must verify current residency requirements | Enterprise controls where code, logs, backups, networks, and storage reside |
| Backup/recovery | Atlassian maintains backups for service disaster recovery; does not by default offer recovery of user-deleted repositories | Enterprise designs, tests, and owns backup/recovery |
| Scale and limits | Subject to plan, service, and API quotas/limits | Depends on license, configuration, resources, and deployed version limits |
| Cost | Per-user/plan subscriptions, CI/CD resources, additional storage, and integrations | Eligible licensing, servers, operations, backups, upgrades, HA, and CI tooling |

**Do not read this table as an absolute feature guarantee.** Cloud plans (Free, Standard, Premium, Enterprise), Data Center versions, installed apps, and licensing policies can alter specific capabilities. For example, having merge checks in Cloud does not mean every plan includes the ability to **enforce** that all checks pass before merging.

## 3. Repository Organization, Access Permissions, and Workflows

### 3.1. Workspace and Project Are Not Strictly Equivalent

In Cloud, a **workspace** is a core collaboration and governance unit: it contains projects and repositories, and workspace admins manage members, certain policies, and billing. Projects group repositories by application or business domain.

In Data Center, an **instance** contains multiple projects, and each project contains multiple repositories; organizations grant permissions at the system, project, or repository tier. Data Center does not use workspaces in the same Cloud model. Therefore, during migration you cannot merely swap a URL and assume permissions, groups, and admin tiers remain intact.

Example for a sales system development organization:

~~~text
Cloud
  Workspace: commerce-team
    Project: CHECKOUT
      Repository: checkout-api
      Repository: checkout-ui

Data Center
  Instance: bitbucket.corp.example
    Project: CHECKOUT
      Repository: checkout-api
      Repository: checkout-ui
~~~

These are illustrative names. Learners must distinguish **how repositories are grouped** from **the tier where policies apply**. One difference to review during migration: Bitbucket Cloud requires repository names to be unique within a workspace per Cloud naming rules, whereas Data Center can have identically named repositories in different projects.

### 3.2. Permissions and Branch Protection

Both platforms support the workflow:

1. Grant developers read and contribution permissions on relevant repositories.
2. Restrict direct modifications to the main branch (e.g., **main**) and prevent force pushes/branch deletions per supported policy.
3. Require PRs for discussion, testing, and change approval.
4. Merge only when configured conditions are met.

The difference lies in the **permission model and enforcement level**:

- **Cloud:** combines workspace/project/repository permissions, branch restrictions, and merge checks. For checks configured as advisory, authorized users can still merge before checks pass; strict enforcement requires verifying **enforced merge checks** on an eligible plan.
- **Data Center:** combines system/project/repository permissions, branch permissions, and merge checks. Administrators can block direct pushes to protected branches and extend checks via apps/plugins supported by the version.

A useful review configuration for a development team is: no direct pushes to **main**, PRs require two independent approvals, passing build, zero unresolved review tasks, and the PR author cannot bypass the approval process. Exact checks must be evaluated and configured on each platform rather than assumed to share identical names or capabilities.

### 3.3. Is Code Review Identical?

The objective is similar: reviewers inspect diffs, leave inline comments, request changes, and evaluate PRs. However, UI layouts, review task displays, approval permissions, webhook events, API endpoints, and integrated apps **are not necessarily one-to-one compatible**. If an organization builds automated PR-commenting bots, target APIs and payloads must be verified before migrating.

## 4. CI/CD: Differences Directly Affecting Release Workflows

### 4.1. Cloud Includes Bitbucket Pipelines

In Cloud, teams can place a **bitbucket-pipelines.yml** file at the repository root to declare test, build, and deployment jobs. Pipelines can trigger on push, branch, PR, or manually per configuration. Steps can run on Atlassian infrastructure or on team-deployed runners.

Example Node.js application: install dependencies and run tests on every PR, while re-verifying on the main branch.

~~~yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: Validate pull request
          caches:
            - node
          script:
            - npm ci
            - npm test
  branches:
    main:
      - step:
          name: Validate main
          script:
            - npm ci
            - npm test
~~~

This example is for **Bitbucket Cloud**, assuming the repository is a Node.js project with **package.json**, a lockfile, and an appropriate test command. Enable Pipelines in the repository and verify workspace quotas/settings before use. This file does **not** automatically create CI jobs in Bitbucket Data Center.

When jobs need internal resource access, Cloud Pipelines can use a **self-hosted runner** registered to the workspace or repository:

~~~yaml
pipelines:
  default:
    - step:
        name: Run on company runner
        runs-on:
          - self.hosted
          - linux
        script:
          - echo "Build step on registered Linux Docker runner"
~~~

The example illustrates a step running on a pre-configured Linux Docker runner with matching labels. Runners must be secured, network access restricted, secrets managed, and runner labels validated. **Build job location does not dictate Git storage location**: the repository remains hosted on Bitbucket Cloud.

### 4.2. Data Center Integrates with External CI Tools

In Data Center, a typical flow is:

1. Developer pushes a branch and opens a PR in Bitbucket Data Center.
2. A webhook or integration triggers **Bamboo/Jenkins** to fetch code and run tests.
3. The CI system posts **build status** back to the commit/PR via integration or API.
4. Reviewers inspect results; merge checks allow or block merging per settings.
5. After merging, the CI/CD system deploys according to enterprise workflows.

With this approach, the organization controls build machine placement, internal networks, and CI tooling, yet must also operate them and handle failed webhooks, service account permissions, build queues, and plugin updates.

### 4.3. What to Compare Before Choosing CI

| Question | Using Cloud Pipelines | Using Data Center + External CI |
| --- | --- | --- |
| Who maintains the CI orchestration service? | Atlassian operates Pipelines; team manages config and self-hosted runners if used | Operations team manages Jenkins/Bamboo and associated agents |
| Can jobs run inside internal networks? | Possible via self-hosted runners, depending on network setup and policy | Yes, if CI/agents are deployed in that network |
| Are build results shown in PRs? | Natively integrated with Pipelines | Via integration or commit/build status API |
| Which costs tend to arise? | Build minutes, step sizes, storage/runners, service plan | CI infrastructure and operations, licenses if applicable, agent capacity |
| Can config files be reused verbatim when switching platforms? | Do not assume so | Must convert jobs and verify triggers/status reporting |

## 5. Security, Compliance, and Data Responsibility

### Bitbucket Cloud

- Atlassian handles platform infrastructure and updates; the enterprise manages members, repository permissions, branch restrictions, approval policies, and integration accounts.
- Two-step verification can be enabled by users; the ability to **enforce** two-step verification, IP allowlisting, and certain advanced policies depends on the service plan.
- Single sign-on (SSO) integration with an identity provider requires checking Enterprise plan or Atlassian Guard requirements and organizational setup.
- Use only **secured variables**, secret vaults, or suitable short-lived identity mechanisms for sensitive information; never commit API keys, passwords, or tokens to Git.
- Regarding **data residency**, verify the current support status and eligibility **specifically for Bitbucket Cloud** at deployment time; do not extrapolate Jira or Confluence residency capabilities to Bitbucket.
- Atlassian's operational backups for service disaster recovery **do not mean** there is an on-demand feature to restore any repository accidentally deleted by users. Organizations need an independent code backup/export strategy if standalone recovery is required.

### Bitbucket Data Center

- The enterprise decides data location and network paths, yet must independently secure application servers, databases, storage, load balancers, admin accounts, plugins, and dependent services.
- Can be deployed in restricted network zones, integrated with internal identity directories, customized for storage/logging, and paired with organizational security controls.
- Self-governance carries requirements to verify backup/restore, apply periodic vulnerability patches, manage TLS certificates, monitor capacity, maintain high availability, and maintain incident response procedures.
- When enabling webhooks, REST APIs, hooks, or plugins, restrict token/service account permissions and secure event-receiving endpoints.

**Security conclusions must rest on real constraints:** Cloud does not automatically fit every data residency mandate; Data Center is not automatically more secure merely because it sits inside a private network. Operational responsibilities, data zones, auditing, recovery capability, and concrete control requirements must be evaluated.

## 6. Cost and Scalability

Cloud costs are typically visible in user/plan tiers, Pipelines resources, storage limits, and add-on apps. In return, the team avoids operating Bitbucket server clusters, databases, or application upgrade schedules.

For Data Center, **total cost of ownership (TCO)** evaluation must include licensing and eligibility, multi-node infrastructure if HA is needed, storage, database, backups, networking, monitoring, on-call operations staff, and external CI services. Enterprises can proactively scale resources or deploy Smart Mirroring, yet must benchmark against expected repository count, Git volume, and concurrency.

Comparison examples:

- A 12-person team without dedicated operations staff wanting quick PRs and testing: Cloud's initial cost and governance are generally more favorable.
- An enterprise with many teams, strict private network requirements, and mandates that source code reside on organization-managed locations: Data Center offers infrastructure control advantages given sufficient operational capacity and eligible licensing.
- A team hosting repositories on Cloud whose builds must call internal test services: test Cloud with a self-hosted runner before concluding a move to Data Center is mandatory.

Never rely on a fixed price figure to conclude: plans, quotas, sales policies, and operational costs change over time.

## 7. Choosing in Typical Scenarios

| Scenario | Priority to Evaluate | Rationale and Verification Questions |
| --- | --- | --- |
| Small product team, quick start, remote collaboration | **Cloud** | Reduces setup and upgrade overhead; check permissions, Pipelines plan, and per-user cost |
| Multiple Git repositories, Jira integration, standard PR workflow | **Both** | Both cover core Git/PR needs; compare governance, plugins, and existing CI |
| Policy requires code and backups inside self-controlled environments | **Data Center** if licensed and operationally viable | Review legal mandates, network isolation, HA, DR, and licensing terms |
| Want builds on own machines without self-hosting repositories | **Cloud + self-hosted runner** | Runners control where jobs execute; Git repos remain hosted by Atlassian |
| Heavy investment in Jenkins/Bamboo, custom hooks, and Data Center plugins | **Evaluate both including switching cost** | Inventory dependencies needing replacement/rewriting; review license roadmap |
| Distributed dev teams needing Git clones close to sites | **Evaluate Data Center Smart Mirroring** | Review network characteristics, Git read demand, and mirror operating costs |

A sound decision sequence:

1. **Identify non-negotiable requirements:** code location, network paths, access policies, audit mandates, RTO/RPO, and operational authority.
2. **Inventory workflows:** repository count, branch rules, reviewers, merge checks, plugins, webhooks, APIs, CI/CD, and group permissions.
3. **Pilot one repository:** create branches, push, PR, review, run tests, lock merges, deploy staging, and check audit logs.
4. **Estimate TCO and risks:** include maintenance labor, pipeline failures, data recovery, and migration costs.
5. **Confirm plans and licenses:** Cloud features and Data Center eligibility/maintenance terms per policy at decision time.

## 8. Practical Example: Protecting a Development Team's Main Branch

Suppose a team builds **checkout-api** with 8 developers, one staging environment, and a policy: all changes to **main** require a PR, two approvals, and passing tests.

**On Bitbucket Cloud:**

1. Create workspace, project, and repository; grant least-privilege access per role.
2. Configure branch restrictions to block direct pushes to **main**.
3. Enable Pipelines, add test configurations, and ensure build results attach to PRs/commits.
4. Configure merge checks requiring two approvals and a passing build; **verify that the plan supports enforced merge checks** before treating it as a strict gate.
5. Store release secrets in appropriate secure variables; use deployment permissions if supported by the plan.

**On Bitbucket Data Center:**

1. Create project and repository, and grant project/repository permissions to teams.
2. Configure branch permissions to prevent direct pushes to **main**.
3. Integrate Jenkins/Bamboo; trigger jobs via webhooks/PRs and report build status back.
4. Configure appropriate merge checks/apps to enforce approvals and passing builds.
5. Add management for build machines, backups, logs, and Bitbucket service recovery plans.

**Verify rather than merely checking settings:** attempt a direct push to **main**, open a PR with only one approval, trigger a failed build, and try to merge. The expected result is that policy-violating actions are rejected in the configured live environment.

## 9. Migrating from Data Center to Cloud: Commonly Overlooked Differences

Migrating is not as simple as running Git push to a new remote. Git history can be copied, yet user permissions, PRs, configurations, and integrations reside outside raw Git data.

**Bitbucket Cloud Migration Assistant** is Atlassian's recommended path for repositories and PRs from Data Center. According to Atlassian migration documentation, pay attention to:

- Repository size limits applying to the migration tool (current documentation publishes a **4 GB** threshold).
- User permissions, group memberships, project permissions, and branch permissions **are not fully migrated automatically**.
- Marketplace apps and external integrations require evaluation and reconfiguration.
- Some PR attachments and project settings may fall outside migration scope.
- Identically named repositories across different Data Center projects may need renaming to fit Cloud rules.
- Remote URLs, SSH keys, credentials, webhooks, API endpoints, CI/CD configs, and automation scripts must all be re-verified.

Recommended procedure:

1. **Build an inventory**: repositories, sizes, LFS, open PRs, users, groups, permissions, plugins, automation, and network requirements.
2. **Read tool/target limits**: migration-supported Data Center versions, Cloud quotas, plan requirements, and non-migrated fields.
3. **Run a pilot on a low-risk project**: migrate data, recreate permissions and branch restrictions, reconcile branches/tags/PRs, and re-run CI.
4. **Prepare cutover**: pick a freeze window, announce new URLs, update credentials, webhooks, and deployment integrations.
5. **Verify post-cutover**: permissioned clone/push, PRs, merge checks, build statuses, auditing, rollback plan, and data backups.

**Key checkpoint:** a successful Git clone is not enough to declare migration complete; you must prove PR workflows, access controls, and releases still comply with policy.

## 10. Notes on the Post-2026 Data Center Roadmap

Atlassian announced end-of-support timelines for **many Data Center products** on **March 28, 2029**, alongside license sales changes starting **March 30, 2026**. However, **Bitbucket Data Center and Bamboo Data Center are important exceptions**: Atlassian stated that these two products **will continue operating and remain supported under appropriate licensing models past 2029**, while introducing the **Bitbucket Hybrid License** for existing customers to combine usage of Bitbucket Data Center, Bamboo Data Center, and Bitbucket Cloud.

Therefore, do not conclude that **every Bitbucket Data Center instance will shut down on March 28, 2029**. At the same time, a product lifecycle exception **does not automatically guarantee every new customer can purchase Data Center licenses** after sales policy milestones take effect. When making purchase, renewal, or migration decisions, verify exact terms with Atlassian/partners and read updated official announcements.

## 11. Applied Exercise

**Scenario:** Company A has 25 developers across three countries. Web application source code may be hosted on a SaaS service; the workflow requires two reviewers, passing builds, and staging deployment. The company has a test suite running inside its internal network and no dedicated Bitbucket administration team.

Propose a platform and answer:

1. Where will Git code reside and where will build steps execute?
2. Which configurations prevent direct pushes to **main** and block merges when approvals are missing or builds fail?
3. How will internal tests connect to CI/CD?
4. If a user deletes a repository, what independent recovery plan does the team have?
5. When would new requirements force the team to re-evaluate its platform choice?

**Reference guidance:** Cloud is typically a strong candidate because code is allowed on SaaS, team size is moderate, and admin resources are limited. Cloud Pipelines with a self-hosted runner can run internal tests; verify a plan supporting enforced merge checks to guarantee PR policy. This proposal is acceptable only after verifying runner networking/secrets, independent recovery backups, and actual plan costs. If code must reside in company-operated environments, evaluate Data Center alongside operational capacity and licensing terms.

## 12. Takeaways and Reference Documentation

- **Cloud** eliminates Git server operations and integrates **Bitbucket Pipelines**, yet still requires managing identity, permissions, pipelines, secrets, and data protection.
- **Data Center** enables control over infrastructure, topology, and custom CI integration, in exchange for maintaining operations staff, backups, HA, and application security.
- Both environments share similar Git/PR workflow goals; **permissions, APIs, merge checks, and migration capabilities are not fully identical**.
- Self-hosted runners in Cloud **do not mean** repositories are self-hosted.
- The 2029 Data Center roadmap contains **exceptions for Bitbucket and Bamboo**; always check current licensing and documentation.

Official Atlassian documentation to consult during practice:

1. [Bitbucket Overview – Cloud and Data Center](https://www.atlassian.com/software/bitbucket/guides/getting-started/overview).
2. [Bitbucket Cloud vs. Data Center – product comparison](https://www.atlassian.com/migration/assess/compare-cloud-data-center/bitbucket).
3. [Differences administering Bitbucket Data Center and Cloud](https://support.atlassian.com/migration/docs/differences-administering-bitbucket-data-center-and-cloud/).
4. [Suggest or require checks before a merge – Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/).
5. [Runners – Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/runners/) and [Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/).
6. [Cloud migration methods for Bitbucket](https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/).
7. [Data Center End of Life – Bitbucket and Bamboo exceptions](https://www.atlassian.com/licensing/data-center-end-of-life).

*Date note:* Comparison details reflect Atlassian documentation verified in **December 2026**. Plan features, service limits, licensing policies, and data residency status must be re-verified before production adoption.
