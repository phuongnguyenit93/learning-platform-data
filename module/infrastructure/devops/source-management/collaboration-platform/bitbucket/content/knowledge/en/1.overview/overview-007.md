# Reading the Feature Matrix by Cloud Plan and Data Center Version

In a software development team, deciding to use Bitbucket does not stop at being able to create Git repositories or open pull requests (PRs). The team also needs to know **which features are provided, which can be strictly enforced, what the usage quotas are, and which technical prerequisites must be met**. This is why reading a feature matrix is essential before choosing a plan, designing a review workflow, or planning an upgrade.

This lesson belongs to the **Overview** chapter of `COLLABORATION_BITBUCKET`. The scope is organizing development collaboration on Bitbucket: workspaces, Git repositories, permissions, branches, PRs, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security. The goal is knowing **how to read and verify a matrix**, not merely memorizing plan names.

> **Information checkpoint:** Figures and version examples in this lesson were verified against Atlassian documentation as of **December 15, 2026**. Cloud plans, quotas, new features, and release lifecycles may change. In actual practice, always re-check official documentation and your system's subscription/version status.

## 1. What Will Learners Be Able to Do After This Lesson?

- Distinguish **Bitbucket Cloud Free / Standard / Premium** from **self-managed Bitbucket Data Center** and Data Center version numbers.
- Correctly interpret indicators such as `available`, `limited`, `conditional`, `available via integration only`, and `not supported` in a matrix.
- Read quotas at the **workspace** level rather than assuming per-repository or per-user quotas.
- Distinguish **configuring merge checks to warn** from **enforcing merge blocking**, while recognizing additional required administrative permissions and integrations.
- Match operational, CI/CD, and security requirements to the appropriate Cloud plan or Data Center version, citing source evidence for conclusions.

## 2. Understanding the Three Axes of the Matrix

### 2.1. Cloud: Comparing by Subscription Plan

Bitbucket Cloud is operated by Atlassian. The three plans on the Bitbucket pricing page are **Free**, **Standard**, and **Premium**. All plans provide Git, repositories, PRs, and core collaboration capabilities; differences lie in quotas, administrative controls, advanced enforcement features, and support tiers. Limits as of the verification date are listed on the [Bitbucket pricing page][pricing].

When reading a row in the pricing table, ask in order:

1. **Which entity** is counted: users, workspaces, repositories, builds, PRs, or deployment environments?
2. Does the row state **feature availability**, **usage allowance**, or **policy enforcement capability**?
3. Are there qualifiers such as `Premium`, `requires Atlassian Guard`, or other configuration prerequisites?
4. Has a feature included in the plan actually **been enabled and configured** in the workspace/repository?

### 2.2. Data Center: Comparing by License, Version, and Infrastructure

Bitbucket Data Center is a self-managed Git product. The organization operates servers, databases, storage, security updates, backups, and CI/CD integrations. Evaluating a Data Center feature must be tied to the **running version**, **license**, **configuration**, and sometimes **integrated app versions**. For instance, a feature introduced in 11.0 does not exist on an active 9.x instance.

Specifically, **Free / Standard / Premium are not Data Center version names**, and **11.0 is not a Cloud plan name**. Do not merge these two axes into one generic `Bitbucket` column and conclude that a feature exists across every deployment model.

### 2.3. Five Statuses to Use When Building Your Own Matrix

| Status | Meaning | Follow-up Verification Needed |
|---|---|---|
| **Available** | Vendor lists the feature within the scope under review | Access permissions, configuration, and limits |
| **Available, limited** | Feature exists but is constrained by quota or count | Billing unit, cycle, current usage |
| **Conditional** | Requires a specific plan, permission, add-on app, or compatible version | Condition name and where to verify it |
| **Via integration** | Requires an external product or system to complete the flow | Compatibility, cost, and integration operations |
| **Not in this scope** | Not provided as a feature of the specific plan/version evaluated | Whether an alternative or upgrade fits |

For unconfirmed items, mark **`Unverified`**—never silently convert them to `Not available`.

## 3. Reading the Bitbucket Cloud Feature Matrix

The matrix below is a **snapshot of information published as of December 15, 2026**, and does not replace the live pricing page. Columns describe plans for **one workspace**, not software versions installed on servers.

| Feature / Quota | Free | Standard | Premium |
|---|---|---|---|
| Users | Up to **5** | Unlimited per user-limit row | Unlimited per user-limit row |
| Private repositories | Unlimited count | Unlimited count | Unlimited count |
| PRs and PR reviewers | Available; unlimited reviewers | Available; unlimited reviewers | Available; unlimited reviewers |
| Jira integration | Available | Available | Available |
| Bitbucket Pipelines | Available | Available | Available |
| Included monthly build minutes | **50 minutes** | **2,500 minutes** | **3,500 minutes** |
| Included Git LFS storage | **1 GB** | **5 GB** | **10 GB** |
| Listed deployment environments | **10** | **100** | **100** |
| Code Insights integrations | **3** | **3** | **Unlimited** |
| Advisory/warning merge checks | Available | Available | Available |
| **Enforced merge checks** blocking unmet merges | No | No | **Available** |
| IP allowlisting for private content | No | No | **Available** |
| Required two-step verification for private access | No | No | **Available** |
| Advanced deployment permissions | No | No | **Available** |
| Repository-level access tokens | Available | Available | Available |
| Project / workspace-level tokens | No | No | **Available** |
| Dynamic CI/CD pipelines (per pricing page) | No | No | **Available** |
| SSO and audit logs via Atlassian Guard | **Requires eligible Guard subscription** | **Requires eligible Guard subscription** | **Requires eligible Guard subscription** |

Sources: [Atlassian – Compare plans][pricing], [Atlassian – Merge checks][cloud-merge], [Atlassian – Access tokens][tokens]. Pipelines and LFS limits should also be checked in [Pipelines limitations][pipelines-limits].

**Properly interpreting four commonly misunderstood rows:**

- **Unlimited repositories** does not mean unlimited build minutes or Git LFS storage. The 50 / 2,500 / 3,500 minute and 1 / 5 / 10 GB allowances are shared across the **workspace**; check add-on/overage rules if demand is high.
- **Unlimited reviewers** means many people can be invited to review. This row **does not automatically create a rule requiring at least two approvals**; review requirements must be configured separately, and enforcement depends on the plan.
- **Merge checks available** does not mean **merges are always blocked**. On Cloud Free/Standard, unmet checks can show warnings while authorized users can still merge; Cloud Premium allows enabling options to block merging until checks pass [per documentation][cloud-merge].
- **Two-step verification (2SV) available** differs from **administrators requiring all users accessing private content to use 2SV**. That enforcement control belongs to Premium; do not conclude every identity management capability comes automatically with Premium.

### Example: Reading Merge Check Results on the Same PR

Suppose PR `feature/payment` → `main` requires at least two approvals, zero open tasks, and one passing build:

| PR Outcome | Cloud Standard | Cloud Premium with Enforcement Enabled |
|---|---|---|
| Enough approvals, tasks closed, green build | Can merge if permissions and other rules allow | Can merge if permissions and other rules allow |
| Only one approval, one task open | Check warns unmet; authorized users **can still merge** | **Blocks merge** until conditions are met |
| Build failed | Warns check unmet | **Blocks merge** if corresponding check is configured |

What must be verified in practice is **check status** *and* **policy when a check fails**, not merely the presence of a toggle labeled `merge checks`. Merge permissions and branch permissions applying to `main` must also be inspected.

### Where Do Pipelines, Runners, and Webhooks Fit in the Matrix?

**Bitbucket Pipelines** is **Cloud's** CI/CD service; all plans can define build, test, and deploy flows via `bitbucket-pipelines.yml`, subject to differing quotas. Minimal configuration example for a Cloud repository:

```yaml
# bitbucket-pipelines.yml - illustrating CI on Bitbucket Cloud
image: atlassian/default-image:4

pipelines:
  pull-requests:
    '**':
      - step:
          name: Verify pull request
          script:
            - echo "Replace with project build and test commands"
```

**Self-hosted runners** let Pipelines steps execute on team infrastructure, yet remain **runners orchestrated by Bitbucket Cloud Pipelines**; they do not turn a Cloud repository into Bitbucket Data Center. In YAML, runner steps declare `runs-on` and registered runner labels. Per plan management docs, steps running on self-hosted runners do not count against Atlassian-hosted build minutes, though runner prerequisites, queues, concurrency, resources, and other limits must still be checked [runners][runner-docs], [billing][billing].

**Webhooks** are event-emission mechanisms allowing external systems (such as Jenkins, chat tools, or test services) to react to pushes or PRs. Having webhooks **does not mean** Bitbucket runs any CI type natively. Between Cloud and Data Center, endpoint configurations, events, and payload fields can differ; for instance, Cloud uses account IDs instead of certain username fields in payloads for privacy reasons [admin differences][cloud-dc-diff].

## 4. Reading the Matrix by Bitbucket Data Center Version

For Data Center, list rows by **required feature** and columns by **running version / target upgrade version**. Never assume a feature appearing in new release notes exists on older versions. Illustrative milestones:

| Version Milestone | What to Watch When Reading the Matrix | Evaluator Action |
|---|---|---|
| **8.14 (2023)** | Added **Code owners** for Data Center; 8.14.x was also the final feature release supporting legacy **Server** licenses | Do not equate Server with Data Center; verify exact version and license |
| **9.0 (July 23, 2024)** | Allowed using **reviewer groups** as code owners, alongside platform and security changes | Check app/Java compatibility before upgrading |
| **10.2 (March 3, 2026)** | Designated by Atlassian as a **Long Term Support (LTS) release** | Cross-check support policies and long-term stability needs |
| **11.0 (December 8, 2026)** | Platform release introducing **Mesh import/export**, moving to Data Center platform 9, and requiring **Java 25** | Read upgrade matrix; test plugins and dependent systems before upgrading |

Sources: [8.14 release notes][dc-814], [9.0 release notes][dc-90], [release list][dc-release], [11.0 release notes][dc-110]. These illustrate **feature milestones and upgrade prerequisites**, not an exhaustive list of features per branch.

### Cloud and Data Center Matrices Are Not One-to-One Equivalents

| Requirement | In Bitbucket Cloud | In Bitbucket Data Center |
|---|---|---|
| Git repository, branches, PRs, and reviews | Core features on Free / Standard / Premium | Core features; check version and permissions |
| Enforcing merge rules | Distinguish advisory checks from **Premium enforcement** | Has merge checks/required builds; exact setup and integration depend on version/license |
| CI/CD | **Bitbucket Pipelines** with workspace quotas; can use self-hosted runners | Usually connects **Bamboo, Jenkins, or external CI**; do not treat `bitbucket-pipelines.yml` as an equivalent native Data Center CI feature |
| Webhooks, APIs, and Jira integration | Cloud APIs/webhooks, Cloud authentication and payloads | Data Center APIs/webhooks and integrations; must check version-specific APIs |
| Infrastructure administration | Atlassian operates service and upgrades | Organization owns deployment, updates, performance, backups, and recovery |
| Geographic scaling | Per Cloud service capabilities and network connectivity | Supports **Smart Mirroring** for Data Center; requires setup, operations, and version verification |
| Permissions and identity | Workspace/project/repository permissions; Guard or Premium may relate to advanced policies | Project/repository/branch permissions and system configs; directory integration per self-managed architecture |

In Data Center, **required builds** exemplify the `conditional` status: Bitbucket supports requiring a passing build before merging, yet an appropriate CI must report build status; documentation requires Bamboo 7.1+ or compatible integration plugin versions [Data Center merge checks][dc-merge]. Similarly, Smart Mirroring is a Data Center capability, yet mirrors must be deployed and infrastructure configured—it does not appear automatically upon upgrading a license [Data Center][dc-product].

### Data Center Lifecycle: Verify the Exact Product

Atlassian announced 2029 end-of-life timelines for **certain** Data Center products. **Bitbucket Data Center and Bamboo Data Center are exceptions**: per Atlassian's announcement, these two products **do not reach end of life on March 28, 2029**; existing customers have a **Bitbucket Hybrid License** path to continue self-managed environments alongside Cloud [official announcement][dc-eol]. Therefore, do not use a generic `Data Center EOL 2029` headline to conclude Bitbucket Data Center will stop operating on that date. Long-term planning still requires confirming license purchase/exchange eligibility, supported versions, and organizational requirements with Atlassian.

## 5. How to Verify a Feature Before Selecting a Plan or Upgrading

A decision matrix should be an **evidence-backed document**, not merely a checkmark table. Follow this process:

1. **Turn needs into testable conditions.** Replace `need good security` with `employees outside corporate IP ranges cannot clone private repositories`; replace `need code review` with `PRs to main require two approvals and green build before merging`.
2. **Identify the specific environment.** For Cloud, note the active plan and workspace. For Data Center, note the running version (e.g., `10.2.x`), license type, core configuration, and related CI/Marketplace apps.
3. **Locate matching documentation.** Consult the exact Cloud pricing page, Cloud feature guide, or **Data Center documentation specifying the version number**. Record the check date and URL. For version changes, read release notes and the upgrade matrix.
4. **Distinguish availability, enforcement, and quota.** For example, `merge checks available` does not prove `blocks merge`; `Pipelines available` does not prove enough build minutes exist.
5. **Cross-check permission scope.** Do you have workspace, repository, project, or target-branch permissions? Does the policy apply workspace-wide or per repository? Are add-ons, Guard, tokens, or runners required?
6. **Test in an authorized sandbox repository or environment.** For merge checks, test an ineligible PR; for webhooks, test events and payloads; for Data Center, test apps in staging prior to upgrading.
7. **Record decisions and open conditions.** Select the option meeting mandatory requirements, budget costs/quotas, and clearly list `unverified` items needing administrator confirmation.

The decision flow can be visualized as follows:

```mermaid
flowchart TD
    A["Specific team requirement"] --> B{"Cloud or Data Center?"}
    B -->|Cloud| C["Identify workspace and Free / Standard / Premium"]
    B -->|Data Center| D["Identify license, version, plugins, and CI"]
    C --> E["Check official documentation for exact scope"]
    D --> E
    E --> F{"Feature, enforcement, and quota all met?"}
    F -->|Unclear| G["Test and verify missing conditions"]
    G --> F
    F -->|Yes| H["Record decision with source and verification date"]
    F -->|No| I["Evaluate another plan, version, or integration solution"]
    I --> E
```

### Sample Project Evaluation Matrix

| Measurable Requirement | Evaluation Scope | Outcome | Evidence to Retain |
|---|---|---|---|
| PRs to `main` cannot merge without two approvals | Cloud Standard | **Does not meet enforcement requirement** | Merge checks docs; test PR outcome |
| PRs to `main` must pass two approvals and green build | Cloud Premium | **Conditional**: admin configures checks and enables merge blocking | Plan, branch policy, test PR screenshot/log |
| Requires 1,800 Atlassian-hosted build minutes monthly | Cloud Standard | **Within published quota** of 2,500 min/month, if workspace total stays under limit | Pricing page, actual usage minutes |
| Code owners on Bitbucket Data Center 8.13 | Data Center 8.13 | **Built-in feature announced in 8.14**; evaluate upgrade | 8.14 release notes and instance version |
| Promote Data Center 11.0 features to production | Data Center upgrade to 11.0 | **Conditional**: Java 25 and compatible apps | 11.0 release notes, upgrade matrix, and staging results |

This template matters because a single `Yes` cell can hide configuration or operational prerequisites; recording evidence makes decisions auditable.

## 6. Three Practical Scenarios

### Scenario A: Four-Person Startup Team

A team has four developers, all repositories are private, needs Jira and PRs, and estimates **70 Atlassian-hosted Pipelines minutes/month** and roughly **2 GB Git LFS**.

- Free satisfies user count, repositories, Jira, and PRs, yet **falls short** of published quotas: only 50 build minutes and 1 GB LFS.
- Standard meets both sample quotas (2,500 minutes, 5 GB) provided this represents **total workspace usage**. Combined usage must be checked, not just one repository.
- If a rule later mandates **nobody may merge a PR with a red build**, that requirement changes the conclusion: Premium enforcement or external controls must be evaluated.

**Lesson:** Choose plans by quota rows and mandatory enforcement criteria, not just member headcount.

### Scenario B: 40-Person Product Team with Controlled Release Branches

An organization requires every PR into `release/*` to be reviewed, pass builds, and **automatically block merges** when conditions are unmet; anyone accessing private content must use 2SV and connect from allowed IP ranges.

- Cloud Free fails the user count requirement. Standard provides repositories/PRs/Pipelines yet **lacks** merge enforcement, IP allowlisting, and mandatory 2SV per the matrix above.
- **Cloud Premium** is the Cloud plan to evaluate because it provides those control mechanisms.
- Purchasing the plan does not complete enforcement: administrators must still **enable the policies** for the workspace/branches, test non-compliant PRs, and determine whether SSO/audit needs require **Atlassian Guard**.

**Lesson:** Feature inclusion in a plan differs from controls being actively enforced.

### Scenario C: Company Running Data Center 8.13

A team wants automatic reviewer assignment via **code owners**, while also evaluating an upgrade to **11.0**.

- Per release notes, code owners was introduced in **Data Center 8.14**; the team must verify the live 8.13 installation and plan an appropriate upgrade instead of marking it `available`.
- Version **9.0** added support for reviewer groups as code owners; **10.2** is an LTS milestone; **11.0** adds Mesh import/export with underlying platform changes.
- For 11.0, **Java 25** and **plugin compatibility** are explicit upgrade conditions; read the upgrade matrix and test on staging before scheduling rollout.
- If the company uses Jenkins/Bamboo, build-status/webhook integration compatibility with the new version must also be verified. Having Git repositories on Data Center does not allow Cloud Bitbucket Pipelines YAML to run natively on an internal server.

**Lesson:** A Data Center matrix must include **version, dependencies, and upgrade tasks**, not a single checkmark for the whole product line.

## 7. Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| `Every Cloud plan has merge checks, so all of them block merges.` | Cloud Free/Standard can warn; enforcement capability belongs to Premium and must be enabled. |
| `Unlimited repositories means unlimited CI/CD usage.` | Build minutes, Git LFS, and other quotas are metered separately; check billing units and workspace usage. |
| `Self-hosted runners mean using Bitbucket Data Center.` | Self-hosted runners can still be part of **Cloud Pipelines**; where builds execute does not determine where repositories are hosted. |
| `Enabling Premium automatically provides SSO and audit logs with nothing else needed.` | Check **Atlassian Guard** subscription requirements and specific identity configurations. |
| `Bitbucket has code owners, so every Data Center version must have it.` | Check release notes/version; 8.14 introduced code owners for Data Center. |
| `Data Center EOL in 2029 means Bitbucket Data Center definitely reaches EOL then.` | **Bitbucket and Bamboo are named exceptions by Atlassian**; read the product-specific notice and Hybrid License terms. |
| `Having webhooks means a build pipeline is already built in.` | Webhooks deliver events; the CI engine must exist and be integrated, secured, and operated separately. |

## 8. Self-Practice

**Exercise 1.** A Cloud workspace has 5 members and needs 600 Atlassian-hosted build minutes monthly. Can it select Free solely because headcount fits within the limit? Identify the two matrix rows that must be read.

**Exercise 2.** A team lead requires `every PR into main is blocked if open tasks remain or the build is not green`. You are on Standard. Is a checkmark in the `merge checks` row sufficient evidence that the requirement is met? What would you test?

**Exercise 3.** A team running Data Center 10.2 LTS wants to upgrade to 11.0 and has multiple custom-built plugins. List the conditions that must be added to the evaluation matrix before upgrading.

**Reference answers:**

1. **No.** Member count fits Free, yet **600 > 50** minutes/month; inspect both the user-limit row **and** the build-minutes row. Standard includes 2,500 minutes, though total workspace usage must still be verified.
2. **No.** Standard provides advisory checks rather than Premium's merge-blocking enforcement. Test a PR to `main` with an open task or failed build and verify whether an authorized user can still merge; verify branch and active policies.
3. Verify **11.0 release notes and upgrade matrix**, Java 25, current Java runtime, Marketplace/in-house plugin compatibility, API/platform changes, CI/webhooks, staging plan, backups, and incident rollback procedures.

Before finalizing any choice, ask yourself: **right product, right plan/version, right quota scope and units, policies genuinely enforced, and sufficiently current sources?**

## 9. Official Documentation for Verification

The links below are priority sources when updating a matrix for a project:

1. [Bitbucket – Pricing / Compare plans][pricing]: Free, Standard, Premium, quotas, and per-plan features.
2. [Bitbucket Cloud – Suggest or require checks before a merge][cloud-merge]: distinguishing recommended checks from merge blocking.
3. [Bitbucket Cloud – Limitations of Bitbucket Pipelines][pipelines-limits]: CI/CD quotas and limits.
4. [Bitbucket Cloud – Access tokens][tokens], [Runners][runner-docs], and [Manage your plan and billing][billing]: token scopes, runners, and usage metering.
5. [Differences administering Bitbucket Data Center and Cloud][cloud-dc-diff]: behavioral differences when switching deployment models.
6. [Bitbucket Data Center – Release notes][dc-release], [8.14][dc-814], [9.0][dc-90], [11.0][dc-110]: comparing by version milestones and upgrade conditions.
7. [Bitbucket Data Center – Checks for merging pull requests][dc-merge] and [Data Center product overview][dc-product]: merge checks, required builds, and system scaling.
8. [Atlassian – Data Center End of Life][dc-eol]: verifying Bitbucket/Bamboo exceptions and licensing roadmap.

[pricing]: https://bitbucket.org/product/pricing
[cloud-merge]: https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/
[pipelines-limits]: https://support.atlassian.com/bitbucket-cloud/docs/limitations-of-bitbucket-pipelines/
[tokens]: https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/
[runner-docs]: https://support.atlassian.com/bitbucket-cloud/docs/runners/
[billing]: https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/
[cloud-dc-diff]: https://support.atlassian.com/migration/docs/differences-administering-bitbucket-data-center-and-cloud/
[dc-release]: https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-release-notes-872139866.html
[dc-814]: https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-and-server-8-14-release-notes-1252331880.html
[dc-90]: https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-9-0-release-notes-1369277827.html
[dc-110]: https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-11-0-release-notes-1904149891.html
[dc-merge]: https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-overview-776640039.html
[dc-product]: https://www.atlassian.com/software/bitbucket/enterprise/data-center
[dc-eol]: https://www.atlassian.com/licensing/data-center-end-of-life
