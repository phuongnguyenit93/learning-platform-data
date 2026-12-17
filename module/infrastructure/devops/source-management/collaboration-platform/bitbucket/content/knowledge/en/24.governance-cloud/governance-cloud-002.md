# Choosing a Plan Based on Permission Needs, Merge Checks, and Resources

A team starting on Bitbucket Cloud typically begins with **Free**, then considers **Standard** as member count grows or Bitbucket Pipelines and Git LFS usage increases, and evaluates **Premium** if they must enforce strict rules around code integration, deployment, and repository access. However, choosing a plan based solely on **user count or price per user** often leads to mistakes: a plan may provide enough build minutes yet **fail to enforce merge checks**; or a team may have Premium without an administrator enabling mandatory checks, allowing pull requests (PRs) to be merged without approvals.

The goal of this lesson is to help learners **select a plan based on permission requirements, merge blocking capabilities, and actual resource budgets**, and then verify those assumptions on a Bitbucket Cloud workspace. The content belongs to the **Cloud Governance** chapter of the **COLLABORATION_BITBUCKET** module, connecting plan selection with workspaces, Git repositories, permissions, branches, pull requests and code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, packages, deployments, and team collaboration security.

> **Initial takeaway:** **Free** suits learning and very small teams; **Standard** addresses collaboration scale, CI, and Packages, though **built-in merge checks are primarily advisory**; **Premium** is required when an organization needs to **prevent merges if checks are unresolved**, granular deployment permissions, and advanced private content controls. **Premium does not automatically enable these policies** — an admin must configure them and test with a non-compliant PR. Pricing, quotas, and features vary by time, contract, and Atlassian billing model.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **Bitbucket Cloud Free, Standard, and Premium** plans and avoid confusing them with **Atlassian Guard** or **Premium Runners**.
2. Build a requirements table covering **member count, Read/Write/Admin, branch permissions, PR reviews, merge checks, and deployment permissions**.
3. Clearly explain how **branch restrictions can block Git/merge operations** versus **advisory merge checks** on non-Premium plans.
4. Identify the condition **Premium + “Prevent a merge with unresolved merge checks”** when mandatory review/build workflows must be enforced.
5. Distinguish standard checks (approvals, reviewer tasks, build status) from **Premium-only rules** such as resetting approvals and required custom checks.
6. Compare illustrative limits: **users, Pipelines minutes, Git LFS, Packages, runners, deployment environments**.
7. Accurately calculate **build minutes based on total step duration and 1x/2x/4x/8x size multipliers**, including parallel steps.
8. Explain why **self-hosted runner minutes do not consume Cloud build minutes**, yet still incur host, management, and optional Premium Runners costs.
9. Separate **base allowances and overages** from seat subscription fees, Packages Storage/Network, and other Atlassian services.
10. Recommend a plan for three realistic scenarios and produce verification evidence along with a controlled upgrade/downgrade plan.

## 2. Choosing a Plan Across Four Dimensions, Not Just Price

A decision can be framed around four groups of requirements:

| Evaluation Axis | Questions to Answer | If Ignored |
| --- | --- | --- |
| **Permissions / Collaboration** | How many users? Who gets Read/Write/Admin? Are tokens needed at repo/project/workspace scope? | Overly broad permissions or missing automation credentials |
| **Merge Quality** | Are reviews, build checks, and resolved tasks mandatory before merge? | PRs failing CI can still be merged on warning-only plans |
| **Security / Release** | Are 2SV requirements, IP allowlisting, signed commits, or release-only production deploys needed? | Plan does not support compliance requirements |
| **Resources and Budget** | What are the build minutes, LFS, Packages, CI size, concurrency, and runner costs? | Unexpected overages, queued pipelines, or failures |

~~~mermaid
flowchart TD
    A["Identify user count and repo workflows"] --> B{"Mandatory merge checks / Premium policy?"}
    B -->|"Yes"| P["Evaluate Bitbucket Cloud Premium"]
    B -->|"No"| C{"Over 5 users or need Packages / higher quota?"}
    C -->|"No"| F["Evaluate Free"]
    C -->|"Yes"| S["Evaluate Standard"]
    F --> Q["Estimate build minutes, LFS, and costs"]
    S --> Q
    P --> Q
    Q --> R["Check actual workspace entitlement/usage"]
    R --> T["Test branch/merge/deploy policies in sandbox"]
    T --> U["Finalize plan + owner + review schedule"]
~~~

**Reading the diagram correctly:** You may choose **Premium even for a 4-person team** if enforcing merge checks is mandatory. Conversely, **20 developers on Standard** can make sense if governance relies primarily on advisory reviews alongside other approved controls. The final choice is a governance/risk decision, not a “once you hit N users, switch to Premium” rule.

## 3. Comparison Table: Free, Standard, and Premium

The table below summarizes **Bitbucket Cloud** documentation reviewed as of **December 2026**. These are **reference default quotas**, not commitments for every contract, trial workspace, nonprofit/academic plan, or beta feature.

| Need / Feature | Free | Standard | Premium |
| --- | --- | --- | --- |
| Paid/participating members | Up to **5 users** | **No Free 5-user limit** | **No Free 5-user limit** |
| Public/private Git repositories | Yes | Yes | Yes |
| Git branches, PRs, and code reviews | Yes | Yes | Yes |
| Repository Read/Write/Admin and branch restrictions | Yes, per permissions/config | Yes | Yes |
| Configured built-in merge checks | **Advisory/warning** | **Advisory/warning** | **Can enforce** |
| Block merge with unresolved merge checks | **No** | **No** | **Yes**, must enable blocking option |
| Reset approvals when PR source changes | No corresponding Premium rule | No | Yes, per Premium configuration |
| Custom checks (Forge-based) | Check per-app capability; not required | Check per-app capability; not required | Supports **Required** option and project-level capability per docs |
| Default Pipelines minutes/month | **50** | **2,500** | **3,500** |
| Default Git LFS storage | **1 GB** | **5 GB** | **10 GB** |
| Pipelines CI/CD | Yes | Yes | Yes |
| Bitbucket Packages (npm, Maven, NuGet, PyPI, container) | **No** per current plan | **Yes**, subject to limits/usage | **Yes**, subject to limits/usage |
| Custom deployment permissions per environment | No | No | **Yes** |
| Require 2SV for private workspace content | Not included in Premium controls | Not included in Premium controls | **Yes** |
| IP allowlisting for private workspace content | No | No | **Yes** |
| Workspace/project access tokens | No | No | **Yes** |
| Repository access tokens | Yes, per current feature | Yes | Yes |
| Require verified signed commits at repo/project/workspace | No Premium enforcement | No Premium enforcement | **Yes** |
| Smart Mirroring and certain enterprise controls | No | No | Subject to Premium terms |
| Self-hosted Pipelines runners | Basic runner tier available | Yes | Yes; Premium Runners are an add-on option |

**Critical distinction:** “Can enforce” is not “is enforced”. If a workspace is on **Premium** and an admin sets `Minimum number of approvals = 2` **without** enabling `Prevent a merge with unresolved merge checks`, you must not assume the rule blocks merges. Verify behavior using a test PR with **0 approvals/failed build**.

### 3.1. Features Not to Use as False Differentiators

- **Git, PRs, code review, and branch permissions** are core capabilities of Bitbucket Cloud; you do not need Premium just to create PRs.
- **Jira integration** works across plans, though it may require separate Jira subscriptions/permissions; do not treat it as “all of Jira included for free”.
- **SSO/SAML and SCIM** generally belong to **Atlassian Guard/organization entitlements**, and do not automatically appear simply by upgrading to Bitbucket Premium.
- **Pipelines artifacts** and **LFS** are different storage types; LFS quota does not represent total storage across all Git repositories or Packages.
- **Package Registry** on Standard/Premium has separate Storage/Network meters; do not treat it as unlimited free storage.

## 4. Pricing: Understanding the 2026 Updates and Billing Units

### 4.1. Do Not Copy Old Pricing into Budgets

Atlassian's current public pricing page shows reference rates of **Standard starting at 3.65 USD/user/month** and **Premium starting at 8 USD/user/month** at the corresponding pricing tier. Atlassian announced pricing changes effective **13/10/2026** for certain usage levels. Some older support pages still show examples like **3 USD/6 USD**, **15/30 USD for 1–5 users**, or legacy models — do not use them as budget estimates for the current billing period.

**Actual pricing depends on:**

- Number of billable users and **progressive user tiers**.
- Monthly/annual contracts, discounts, legacy contracts, and renewal terms.
- Region, currency, taxes/fees, and billing entity.
- Whether the workspace has migrated to the new billing engine.
- Build-minute/LFS/Packages overages and Premium Runners if applicable.
- **Separate** subscriptions for **Atlassian Guard**, Jira, Marketplace apps, or cloud providers.

For formal budgeting, use **Plans & pricing** and **Atlassian Administration → Billing and subscriptions** on the target organization, rather than just multiplying list price by Git commit count.

### 4.2. Illustrative Seat Cost Calculation (Not a Quote)

Suppose a workspace has **20 users**, all falling within an illustrative rate of 3.65/8.00 USD, ignoring taxes, discounts, and special seat tiers:

~~~text
Standard:
  20 users x 3.65 USD ≈ 73.00 USD/month

Premium:
  20 users x 8.00 USD ≈ 160.00 USD/month

Seat subscription difference ≈ 87.00 USD/month
~~~

**This is a hypothetical calculation to illustrate units**, excluding CI overages, Packages, runner infrastructure, taxes, or specific billing rules. For larger workspaces or annual contracts, substitute the **actual tier pricing table and official quote** rather than multiplying everyone by a single flat rate.

### 4.3. Billing Scopes: Workspace and Organization

Bitbucket documentation reflects an ongoing shift of billing workflows into **Atlassian Administration**. Metering may be aggregated at the **organization** level, while **Workspace settings / Pipelines usage** views help break down usage by repository and workspace.

~~~text
Atlassian organization
  ├─ Billing/subscriptions: seats + plans
  ├─ Usage → Meters:
  │    Pipelines Build Minutes
  │    Git LFS Storage
  │    Packages Storage
  │    Packages Network
  └─ Bitbucket workspaces/repositories:
       cost/usage breakdown by repo where supported
~~~

**Do not assume every workspace receives a completely isolated pool of build minutes** when an organization uses new usage aggregation/billing. When forecasting, verify the **quota scope** and meters screen on the actual tenant.

## 5. Authorization: Do Not Equate Upgrading Plans with Granting Permissions

To choose a plan based on permission needs, first understand the core permissions:

| Permission / Object | Meaning | Notes |
| --- | --- | --- |
| **Workspace admin** | Manages workspace settings and users per supported model | Broad impact; do not grant solely for PR reviews |
| **Project admin** | Policies, permissions, and resources within a project | Not identical everywhere to workspace admin |
| **Repository Read** | View, clone, and fetch authorized private repo content | Cannot push |
| **Repository Write** | Push/propose changes subject to branch policies | Does not automatically allow merging to protected branches |
| **Repository Admin** | Administer repository/policies/tokens per capability | Keep to a minimum, audit changes |
| **Branch restriction** | Blocks or restricts direct writes/merges to specific refs | Can enforce Git operations regardless of advisory merge checks |
| **Deployment permission** | Restricts who can trigger environment deployments | Granular custom permissions are Premium |
| **API/access token scopes** | Limits automation read/write per repo/project/workspace | Token types and scopes may depend on plan |

### 5.1. Designing Roles by Responsibility

| Persona | Typical Required Permissions | Should Not Grant by Default |
| --- | --- | --- |
| Developer | Write on team repos, create PRs | Workspace admin |
| Reviewer | Read/Write per role, approve/comment | Production deployment |
| Release engineer | Approved deployment trigger rights | Repo admin on every repo |
| Security auditor | Read/audit metadata as needed | Write/force push |
| CI bot | Repo read, write reports/PR comments per job | Workspace-wide admin token |
| Contractor | Narrow permissions, time-bound | Access to all Internal repos |

This is a **policy template**, not built-in role names like Developer/Reviewer in the UI. Map these to actual permissions and verify what a user can do using a test account.

### 5.2. Scoped Tokens: Which Plan Includes What?

**Bitbucket Cloud Access tokens** documentation distinguishes:

- **Repository access token:** scoped to a single repository, suitable for single-repo clone/reporting bots.
- **Project access token:** scoped to a project, **Premium-only**.
- **Workspace access token:** scoped to a workspace, **Premium-only**.

The deciding factor is not “Premium has stronger tokens” but **the risk of falling back to broad user tokens due to missing scoped machine identities**. If a bot only serves one repo, **you do not need a workspace token** even on Premium.

**Tokens are secrets**: assign an owner, narrow scopes, expiry/rotation, and auditing. Browser SSO does not automatically convert into a CI token, and branch restrictions/permissions still apply based on the token actor/capability.

## 6. How Do Branch Restrictions Differ from Merge Checks?

This point very frequently causes wrong plan decisions.

### 6.1. Branch Permissions / Restrictions

**Branch restrictions** control **which users/groups can write directly, merge, or alter refs** on branches/patterns such as `main` or `release/*`. They act as **access rules** and can block a Git operation even if the workspace has not purchased Premium.

Example:

~~~text
main:
  direct writes: restricted to release group
  merge via PR: only authorized merge group
  delete/rewrite: prohibited by policy

feature/*:
  writes: developers for the repo
  merge into main: via PR workflow
~~~

This is a **policy description**, not a YAML configuration for Pipelines. Branch restrictions are typically configured under **Repository settings → Branch restrictions** or **Project settings → Branch restrictions** when teams want to reuse them across multiple repositories.

### 6.2. Merge Checks

**Merge checks** inspect PR conditions at merge time:

- Are there enough approvals?
- Have default reviewers approved?
- Is anyone marked **Changes requested**?
- Are there unresolved PR tasks?
- Does the latest commit have enough **successful builds**, with no failed/in-progress builds per the rule?
- Is the source branch too far behind the destination branch?
- Are corresponding custom checks satisfied?

On **Free/Standard**, when built-in merge checks are not met, Bitbucket typically **displays a warning**, but a user with merge permission can still choose to merge. This is **advisory**, not mandatory in an enforcement sense.

On **Premium**, when the workspace/repo enables **`Prevent a merge with unresolved merge checks`**, Bitbucket **blocks the merge** if checks are not met. This is one of the clearest reasons to choose Premium.

### 6.3. Behavior Comparison

| Condition | Branch Restriction | Merge Check |
| --- | --- | --- |
| Developer lacks direct push permission on `main` | **Blocks push**, if rule is configured | Does not govern direct push |
| Developer has PR merge permission but CI is red | Still satisfies merge permission | Free/Standard: warning; Premium + enforce: **block** |
| PR lacks 2 approvals | Not standard branch access scope | Free/Standard: warning; Premium + enforce: block |
| Unresolved review task | Not a branch write ACL | Free/Standard: warning; Premium + enforce: block |
| User not allowed to merge `main` | **Blocks merge** per restriction | Passing checks **do not grant extra permission** |
| Green pipeline on an old commit | Does not decide | Must check **latest/source commit** per rule |

**Combine both:** Use branch restrictions to **restrict who** can push/merge; use merge checks to **restrict PR conditions**. Upgrading to Premium does not replace Git permission design.

## 7. Common Merge Rules and Premium Conditions

### 7.1. Sample Policy for Branch `main`

~~~text
Branch pattern                     : main
Direct write                       : authorized group only
Merge access via PR                : release group + maintainers
Minimum approvals                  : 2
Minimum default-reviewer approvals : 1
No Changes requested               : true
No unresolved PR tasks             : true
Successful builds on latest commit : >= 1
Maximum commits behind main        : 0 or approved threshold
When source changes                : reset approvals (if Premium)
Enforce unresolved checks          : true (Premium only)
~~~

**Do not treat this table as an importable command.** Option names and menus may vary by project/repository, plan, or Forge apps. The `>=1 successful build` condition does not specify **which suite** is required; teams must design CI so build statuses accurately reflect critical tests.

### 7.2. Configuring in the UI

1. Open a test repository (or project) that already has a `main` branch.
2. Select **More actions (…) → Settings → Branch restrictions**.
3. Select **Add a branch restriction** for `main` or the appropriate pattern.
4. Configure **Branch permissions**: who can direct write, who can merge via PR.
5. Open **Merge checks/Merge settings**, choose minimum approvals, tasks, and build status.
6. On **Premium**, locate/enable **`Prevent a merge with unresolved merge checks`**.
7. **Save**, then use a test PR with missing approvals and a failed build to verify actual behavior.
8. Next, test a PR meeting all conditions with a user who has merge permission.

**Do not “verify by merging a real PR that violates policy”.** Use a sandbox repository or a dummy PR that does not push code to production. Features and UI may change; verify plan entitlement in the target workspace.

### 7.3. Approval Invalidation and Premium

A common risk: a reviewer approves a PR, the author pushes a new commit altering logic after approval, and merges immediately. Bitbucket Premium provides **reset approvals when the source branch changes**, along with the ability to retain approvals if the diff has not changed under supported conditions.

When an organization requires **every post-approval change to be re-reviewed**, this is a compelling reason to consider Premium. Still, test these cases:

- Pushing a commit that changes actual code.
- Rebase/empty commit that does not change the diff.
- Reviewer leaving `Changes requested` followed by author fixes.
- PR author self-approving (the author's approval does not count toward minimum approvals per docs).

Do not assume upgrading to Premium makes protection work automatically when a rule has not been configured.

## 8. Custom Merge Checks and Project Scope

Bitbucket supports **custom merge checks** provided by Forge apps. Example rule checks:

~~~text
Commit security attestation = valid
SAST/secret scanning = passed
Release Jira issue = approved
Coverage threshold = met
Artifact digest = scanned
~~~

These conditions are **example logic from an app deployed/installed by an organization**, not all built-in checks.

According to documentation:

- Requires a **Forge app** providing the custom check and appropriate admin permissions.
- Workspace admins can configure checks per supported capabilities.
- With **Premium**, you can mark checks as **Required** to **block merges** if the check fails.
- **Project-level management** is one of the Premium capabilities documented for custom checks.
- Without an actual Forge app/check, a checkbox alone cannot perform a security scan.

~~~mermaid
flowchart TD
    PR["PR to main"] --> A["Built-in checks: approvals, tasks, builds"]
    PR --> C["Forge custom check: compliance"]
    A --> D{"All checks passed?"}
    C --> D
    D -->|"No, Free/Standard"| W["Warning; branch permissions still apply"]
    D -->|"No, Premium Required"| X["Merge blocked"]
    D -->|"Yes"| P["Check merge permission per branch restriction"]
    P --> M["Authorized merge"]
~~~

**Important:** Built-in checks and custom checks are two separate categories; **“custom merge checks available”** does not mean **“required custom check is enforced”**. Use a failing test PR to verify both.

## 9. Pipelines Resources: Numbers and Units

### 9.1. Default Allowances

| Reference Allowance | Free | Standard | Premium |
| --- | ---: | ---: | ---: |
| Atlassian-hosted Pipelines build minutes/month | **50** | **2,500** | **3,500** |
| Git LFS storage | **1 GB** | **5 GB** | **10 GB** |
| Max steps in a pipeline YAML | **100** | **100** | **100** |
| 2x step capability | Subject to current limits | Yes | Yes |
| 4x/8x step size | Check entitlement | Yes | Yes |
| Self-hosted runner option | Yes | Yes | Yes |
| Packages (Storage/Network meters) | No native Packages per plan | Yes | Yes |

The **Limitations of Bitbucket Pipelines** and **Plans & pricing** documentation may change across releases, especially limits on **concurrent steps, extra build minutes, and runner tiers**. Before committing to an SLA, check plan details and release documentation directly.

### 9.2. One Build Minute Is Not Always One Wall-Clock Minute

According to Atlassian, **build minutes are billed based on each step's runtime and size**. Example:

~~~text
Step A: 10 minutes running at 1x → 10 build minutes
Step B: 10 minutes running at 2x → 20 build minutes
Step C: 10 minutes running at 4x → 40 build minutes
Step D: 10 minutes running at 8x → 80 build minutes
~~~

**Parallel steps** reduce calendar wait time, but billed minutes are the **sum of every step**. Two parallel steps running 6 minutes each at 1x take roughly 6 minutes wall-clock time (excluding overhead) yet still consume **12 build minutes**.

### 9.3. Forecasting Formula

~~~text
Monthly build minutes =
  Σ (runs of step_i per month
      × average actual runtime of step_i (minutes)
      × size multiplier of step_i)

Remaining allowance =
  plan quota - used build minutes

Projected overage =
  max(0, projected build minutes - granted quota)
~~~

This is an **estimation** formula and does not capture all backend rounding or billing tier details. For actual billing, rely on measured figures in **Usage → Meters** and **Workspace Pipelines usage**.

### 9.4. YAML Configuration Increasing Step Size

~~~yaml
image: node:22-bookworm

pipelines:
  pull-requests:
    '**':
      - step:
          name: Fast unit tests
          size: 1x
          script:
            - npm ci
            - npm test
      - step:
          name: Integration tests
          size: 2x
          script:
            - npm ci
            - npm run test:integration
~~~

**Run prerequisites:** the repository must have matching npm scripts and Pipelines enabled. `size: 2x` **does not automatically make tests twice as fast**; it allocates more resources, which can also increase build minutes consumed if runtime does not drop proportionally.

### 9.5. Why Does CI Usage Spike Unexpectedly?

- A single push triggers both `branches/default` and `pull-requests`.
- Every push runs a heavy integration suite even when only `README` changed.
- Pipelines use `size: 4x/8x` for simple jobs.
- Retries/re-runs due to flaky tests.
- Parallel matrices multiply the number of executed steps.
- Large base container images pulling dependencies from scratch without caching.
- Scheduled nightly scans across many repos sharing the organization's build minutes.

**Do not upgrade plans before distinguishing “genuine capacity shortage” from “wasteful workflows”.** You can optimize pipelines so Standard fits, but **never remove mandatory security checks solely to cut the bill**.

## 10. Pipelines Usage Case Study with Numbers

### 10.1. Fictional Dataset

A workspace has:

| Workload | Runs/Month | Avg Runtime | Size | Build Minutes |
| --- | ---: | ---: | ---: | ---: |
| PR unit test | 264 | 5 min | 1x | 1,320 |
| PR integration test | 132 | 4 min | 2x | 1,056 |
| Release pipeline | 4 | 15 min | 2x | 120 |
| **Total** | | | | **2,496** |

**Comparing allowances:**

- **Free (50 min)**: unsuitable if workload remains unchanged.
- **Standard (2,500 min)**: leaves **4 minutes** before exceeding the threshold — a very risky forecast due to retries/re-runs, commit bursts, and added features.
- **Premium (3,500 min)**: leaves **1,004 minutes** of headroom, though quota alone is not the sole reason to upgrade.

If the team needs **enforced merge checks**, Premium can be chosen **regardless** of whether 2,496 minutes fits inside Standard. If they do **not** need Premium controls, the team can optimize/increase allowance appropriately and compare total costs.

### 10.2. Example Efficiency Gain via Technical Optimization

Suppose integration tests drop from 4 to 3 minutes through proper caching and lighter test fixtures, still at size 2x:

~~~text
PR integration before: 132 × 4 × 2 = 1,056 build minutes
PR integration after : 132 × 3 × 2 =   792 build minutes
Savings                                264 build minutes/month
New total                            2,232 build minutes/month
~~~

**Do not replace measured runtimes with “optimistic estimates” in a spreadsheet.** Measure over a representative CI window including normal PRs, failed builds, and re-runs, then adjust the forecast.

### 10.3. Overage Does Not Always Mean Immediate Plan Upgrade

Per Atlassian billing docs, additional Cloud build minutes on Standard/Premium have a reference rate of **10 USD/1,000 minutes**. If you are short by 100–300 minutes a month, compare:

~~~text
Option A: keep Standard, optimize steps, pay for additional usage as needed
Option B: upgrade to Premium for additional controls/allowances
Option C: move certain workloads to governed self-hosted runners
Option D: combine optimization + Premium due to audit/merge enforcement needs
~~~

**Do not claim Free can purchase overages the same way as Standard/Premium**; overage purchasing/billing eligibility depends on the plan, billing engine, and current workspace.

## 11. Git LFS: Storage Separate from Git Repository Size

**Git LFS (Large File Storage)** handles large files such as media, datasets, binary test fixtures, and model weights referenced from Git. Bitbucket Cloud has reference quotas of **1/5/10 GB** for Free/Standard/Premium.

### 11.1. Storage Calculation Example

~~~text
Repository A: 2.4 GB LFS assets
Repository B: 1.8 GB LFS assets
Repository C: 0.9 GB LFS assets
--------------------------------
Total in use: 5.1 GB
~~~

With Standard's 5 GB, the team is **0.1 GB over** in this example, even though each individual repo looks small. Check **usage at the actual organization/workspace scope**, and avoid confusing Git history size, Docker image size, and Pipelines artifacts with LFS.

### 11.2. Four Optimization Practices

1. Do not commit build outputs/`node_modules` or database backups into Git.
2. Use `.gitignore` and `.gitattributes` to explicitly define LFS-tracked file types.
3. Use object storage/artifact registries for data requiring separate retention.
4. Establish a retention policy when multiple versions of large binaries are stored in LFS.

**Do not randomly delete Git LFS objects on production repositories** to fix a quota error: doing so can break clones/history and requires a migration procedure and dependency assessment.

### 11.3. LFS Overage Pricing

Per the billing page, Standard/Premium have a reference rate of **10 USD/100 GB additional LFS** per corresponding billing period. Billing/measurement units may be in blocks; exceeding by 0.1 GB **does not necessarily mean paying 0.1/100 of the pack**. Use actual billing tables for forecasting.

## 12. Packages and Newer Cloud Resource Meters

As of 2026, **Bitbucket Packages** supports container/OCI, Maven, npm, NuGet, and PyPI on eligible workspaces. **Standard/Premium** have access to the native package registry; **Free does not include this feature by default**.

### 12.1. Two Separate Usage Types

| Meter | Unit | Example |
| --- | --- | --- |
| **Packages Storage** | GB of stored package/image versions | 3 images × 500 MB × 10 versions ≈ 15 GB |
| **Packages Network** | GB egress/download | 1 GB package downloaded 10 times ≈ 10 GB |

With a CI build matrix, even if an artifact is uploaded once, **100 jobs downloading the same large image** can generate significant egress. Build minutes and package network are **two separate cost sources**.

### 12.2. Reference Pricing

Atlassian's billing page lists Packages Storage overages at roughly **0.35 USD/GB/month** and Packages Network at roughly **0.70 USD/GB**, subject to applicable policies/allowances. These are reference figures excluding taxes, discounts, or custom contracts.

Example:

~~~text
Billable storage overage: 20 GB
Billable network overage: 80 GB
Assuming list unit prices apply:
  Storage: 20 × 0.35 = 7.00 USD
  Network: 80 × 0.70 = 56.00 USD
  Example total overage = 63.00 USD
~~~

**This applies only to usage above the allowance, not all usage.** Obtain actual allowances and billing scopes from the organization, and do not assume every package upload incurs overage fees.

### 12.3. When Is Standard Enough?

If a team only needs to **publish/consume internal npm/NuGet/PyPI/container images** with repository-linked permissions and typical artifact storage, **Standard may be sufficient**. You do not need Premium **solely for native Packages**.

If you simultaneously require **enforced merge checks**, **project/workspace access tokens** for centralized bots, **custom deploy permissions**, or **IP allowlisting**, evaluate Premium independently on those criteria.

### 12.4. Preventing Package Exposure

- Native **Private** packages follow repository permissions; **Internal** packages can be read by any workspace member per docs.
- Review package visibility before setting Internal, as artifacts may contain code/source maps you do not wish to share broadly.
- Do not accidentally publish npm packages to npmjs.com, PyPI to pypi.org, or NuGet to nuget.org due to client defaults.
- Pin versions/digests, scan/attest, and publish only from approved pipelines/branches.

## 13. Deployment Permissions: From Merge Rights to Release Rights

An application may have 50 developers while only 3 people are authorized to deploy to production. **Permission to merge into `main` should not automatically grant permission to deploy to Production.**

### 13.1. Managing Environments

In Bitbucket Pipelines, a deployment step is marked as:

~~~yaml
pipelines:
  branches:
    main:
      - step:
          name: Verify source
          script:
            - echo "Run approved build and quality checks here"
      - step:
          name: Production deployment review - dry run
          deployment: production
          trigger: manual
          script:
            - echo "DRY RUN: no production mutation performed"
~~~

**This is a dry-run skeleton**, not an application deployment. `deployment: production` places the step in an environment scope supporting **deployment variables and tracking**, while `trigger: manual` requires a user with permission to trigger the step. **A manual step is not equivalent to custom deployment permissions or a formal release approval.**

### 13.2. Free/Standard vs. Premium

| Question | Free/Standard | Premium |
| --- | --- | --- |
| Can deployment environments be used? | Yes, within limits | Yes |
| Can `deployment: production` be defined? | Yes | Yes |
| Can manual steps be used? | Yes | Yes |
| Can per-environment variables be managed? | Yes, per supported features | Yes |
| **Custom deployment permissions** by user/group | **Not included in plan** | **Yes** |
| Restrict users/groups who can trigger Prod per granular policy | Must use other mechanisms/remaining conditions | Use custom permissions with repo write and policy |
| Do automated/scheduled deployments always bypass permissions? | Should not assume so | **No**; custom restrictions may cause jobs to pause |

Atlassian documents custom deployment permissions as **Premium-only**, configured at **Repository settings → Pipelines → Deployments → environment → Deployment permissions**. Added users must still hold the required **Write permission** on the repository to run pipelines; merely being on the deployment allowlist does not grant Git Write.

### 13.3. When Is This a Mandatory Requirement?

~~~text
Policy requires:
  Developers: PR + CI + merge
  QA: review + Staging deployment
  Release Engineers: Production deployment
  Automation: no long-lived production admin tokens

If Production authorization must be enforced inside Bitbucket:
  → evaluate Premium custom deployment permissions.
~~~

If an organization already uses an **independent deployment orchestrator** with strict access policies, Standard may suffice for Bitbucket, but **you must verify end-to-end** that Bitbucket CI cannot bypass the release gate. Never treat an `echo "Approved"` command in developer YAML as a real approval.

## 14. Premium Security Controls to Evaluate Separately

### 14.1. Require Two-Step Verification (2SV)

Bitbucket Premium can **enforce 2SV** for anyone accessing **private workspace content**. Do not confuse “individual users can enable 2SV” with “workspace admin requires every user to use 2SV”.

### 14.2. IP Allowlisting

Premium can restrict access to Git source/private content to approved **IP addresses/CIDRs**. Example:

~~~text
Corporate network/VPN:  allowed to access private Git data
Self-hosted CI egress:  must be allowlisted if cloning private repos
Other personal IPs:     denied per access controls
~~~

**Note:** Private source/Git data can be protected, while certain **metadata such as PR titles, comments, and repository names may not be subject to the same restriction** per Atlassian. Do not promote IP allowlisting as protecting every single bit of Bitbucket data.

### 14.3. Require Signed Commits

Per Cloud documentation, **requiring verified signatures on pushed commits** at the repository, project, or workspace level is **Premium-only**. It helps reject commits without valid signatures, but requires preparation:

- Developers must have proper GPG/SSH signing keys.
- CI bots creating commits need a signing policy, not ad-hoc keys.
- Bitbucket-signed system commits (merge commits/browser edits) configured if needed.
- Test merge strategies, legacy commit histories, force-pushes, and third-party integrations.

**Signed commits do not prove code is safe**; they only increase confidence in author authenticity. PR reviews, scanning, and branch restrictions must still operate.

### 14.4. Atlassian Guard Is Not in the Same Comparison Tier

An organization may need **SAML SSO, SCIM provisioning, and managed account authentication policies**. These belong to **Atlassian Guard Standard/organization identity controls** when supported.

~~~text
Bitbucket Cloud Premium:
  enforced merge checks, IP allowlist,
  custom deployment permissions, required signed commits...

Atlassian Guard Standard:
  SAML SSO, SCIM accounts, authentication policies...

Premium Runners:
  additional capacity/concurrency and runner features...
~~~

**These are three distinct entitlements.** Do not buy Premium and assume “SSO/SCIM included” on a governance checklist without the corresponding Guard contract and IdP setup.

## 15. Self-Hosted Runners and the Difference Between Cloud Minutes and Runner Costs

### 15.1. Runners Are Not Completely Free

Bitbucket supports **self-hosted runners**: repository runners serve one repo; workspace runners can serve multiple repos within the same workspace. According to Atlassian, **build time on self-hosted runners does not count against Cloud build minutes**.

However, the organization still pays for:

- Host/VM/Kubernetes compute, RAM, disk, registry pulls, and power/network.
- OS/Docker/Java/agent updates, network security, and credentials.
- Operations staff, logs/monitoring, backups/disaster recovery.
- **Premium Runners** fees if paid runner features/concurrency are enabled.
- External network/artifact registry costs outside Bitbucket.

**Do not conclude Standard has enough CI simply because you have 10 self-hosted runners**: inspect runner labels, capacity/queues, features, and current concurrency limits.

### 15.2. Two “Premium” Terms Often Confused

| Name | Meaning | Terms / Cost |
| --- | --- | --- |
| **Bitbucket Cloud Premium plan** | Seat plan with enforced merge/security/deployment policies | Per user / plan |
| **Premium Runners** | Advanced runner features: runner groups, queue priority, concurrency, storage, updates... | Depends on enabled workspace features, concurrent slots, and billing |

Atlassian notes scenarios where a **Standard workspace using Premium Runners** has different default concurrent slot limits than a **Premium workspace**, and increasing concurrency may incur separate charges. Runner documentation in 2026 also distinguishes **Free Runners vs. Premium Runners** with different limits; do not treat numbers as immutable as the product evolves.

### 15.3. Checklist Before Relying on Runners

1. Open **Workspace settings → Pipelines → Workspace runners**.
2. Check current **Free/Premium Runners** status and concurrency configuration options.
3. Check the number of **Online** runners, platform/architecture, and `runs-on` labels.
4. Measure **step queue** wait times and concurrent job counts.
5. Check logs/reports for resource exhaustion or image pull failures.
6. Calculate TCO covering hosts + agent operations + premium runner slots.
7. Test sandbox workloads during peak hours, not only when the workspace is idle.

### 15.4. Example Workload Offloaded to a Runner

~~~yaml
pipelines:
  custom:
    integration-on-self-hosted:
      - step:
          name: Test on approved Linux Docker runner
          runs-on:
            - self.hosted
            - linux
            - pool.integration
          script:
            - echo "Replace with approved integration tests"
~~~

**Prerequisite:** a real Linux Docker runner must be Online with the `pool.integration` label. This is a smoke-test example, not a way to provision runners. Labels only perform **routing**, not secret protection or production access control.

## 16. Code Insights, Jira, Webhooks, and the Third-Party Ecosystem

### 16.1. Code Insights

**Code Insights** brings reports (coverage, static analysis, security findings) into PRs/code reviews. Atlassian's pricing table lists a limit of **3 integrations** on Free/Standard and **unlimited** on Premium across supported integration types.

Do not assume buying Premium provides a built-in SAST tool or vulnerability scanner; **the tool must be installed/connected**, generate reports on the right commit/PR, and hold appropriate permissions. To turn a report into a **required custom merge check**, review Forge apps/Required/Premium as covered in Section 8.

### 16.2. Jira and Collaboration

Jira integration links issue keys, commits, PRs, and build/deployment statuses. **It does not mean you have purchased an appropriate Jira plan or resolve Atlassian Cloud's 2026 deprecation of native Bitbucket Issues/Wikis.**

If the organization uses Jira Cloud as its issue tracker, Jira costs and app access must be evaluated **separately**. Code merge policies should bind to actual build statuses and approvals; a “Done ticket” alone does not prove safe deployment.

### 16.3. Webhooks and Automation

Webhooks, REST APIs, and OAuth/apps can support notifications/automation across plans, but check:

- Do you have permission to create the webhook or appropriate token?
- Are there rate limits, event delivery retries, and duplicate prevention?
- Should the bot merge/deploy automatically or only report?
- Do credentials have expiry/rotation, owners, and auditing?
- Does a custom integration or Marketplace app require a separate license?

**Do not upgrade to Premium just to send webhooks**, and do not assume a webhook can replace a native required merge check without evaluating enforcement and bypass risks.

## 17. Determining Governance Maturity Before Choosing a Plan

### 17.1. Level 0 — Learning / Sandbox

~~~text
Users            : 1–5
Repositories     : a few sandbox repos
PR               : voluntary review
CI               : minimal, under 50 min/month
LFS              : under 1 GB
Packages         : no native Packages needed
Mandatory checks : not required
~~~

**Assessment:** Free is a sensible starting point. However, do not use Free as a substitute for audit policies when production source code requires mandatory approvals/builds.

### 17.2. Level 1 — Growing Development Team

~~~text
Users            : 12–25
Repositories     : multiple private repos
PR               : review policy with designated owners
CI               : 1,500–2,300 min/month
LFS              : 2–4 GB
Packages         : internal npm/NuGet/PyPI usage
Mandatory checks : warnings accepted per risk assessment
~~~

**Assessment:** Standard can suffice if organizational controls **accept advisory checks** or rely on an independently verified external gate. Configure branch restrictions to limit **who** can merge. Do not claim Standard **blocks** PRs lacking approvals.

### 17.3. Level 2 — Sensitive Applications with Mandatory Policies

~~~text
Users                 : 8–40
Source branch         : protected main/release
Approvals             : minimum 2
Build                 : latest commit CI must pass
Review tasks          : none unresolved
Approval invalidation : source changes require re-review
Production            : only release group can deploy
Private content       : require 2SV / IP allowlist
Signed commits        : mandatory
~~~

**Assessment:** Premium is appropriate because **enforced merge checks, deployment permissions, and security controls** are primary requirements, even if user count/CI minutes would fit Standard.

### 17.4. Level 3 — Multi-Workspace Enterprise

~~~text
Users        : hundreds, across multiple teams
Workspaces   : engineering, platform, vendor, sandbox
Identity     : SSO/SCIM/managed accounts
Policy       : project-level branch/merge checks
Automation   : scoped repo/project/workspace tokens
Runner       : shared pool, high concurrency
Supply chain : signed commits, package provenance
Cost         : organization-level meters and chargeback
~~~

**Assessment:** May require **Premium + Atlassian Guard + runner capacity**, but must be evaluated **per workspace, per permission, and across independent contracts**. One workspace on Premium does not automatically upgrade other workspaces or synchronize groups/permissions.

## 18. Requirements-Driven Decision Matrix

Instead of asking “Is Premium worth it?”, document the conditions and evidence:

| Requirement | Priority | Free | Standard | Premium | Evidence to Verify |
| --- | --- | --- | --- | --- | --- |
| Support 4 users, Git + PR | MUST | Met | Met | Met | Test clone/PR/review |
| 18 users | MUST | Not met | Met | Met | Member count |
| No direct push to `main` except maintainers | MUST | Capable | Yes | Yes | Test branch restriction |
| PR missing 2 approvals **cannot** merge | MUST | **No** (advisory) | **No** | **Yes**, if enforced | Test PR with 0 approvals |
| Failed CI build **cannot** merge | MUST | **No** (advisory) | **No** | **Yes**, if enforced | Test failing latest commit |
| Block unresolved PR tasks | MUST | Advisory | Advisory | Enforced when enabled | Test unresolved task |
| 3,000 Cloud build minutes/month | MUST | Short | Short 500 before overage | Within quota | Usage forecast + extra minutes cost |
| 8 GB LFS | MUST | Short | Short 3 GB before overage | Within quota | Usage meter |
| Native npm/NuGet/PyPI Packages | MUST | No | Yes | Yes | Package sandbox |
| Only release group deploys Prod in Bitbucket | MUST | No custom permission | No custom permission | Yes | User-denied test |
| Project/workspace scoped automation token | SHOULD | No | No | Yes | Token UI/API |
| Required signed commits | SHOULD | No | No | Yes | Unsigned push denied |
| SAML SSO and SCIM | MUST | Depends on Guard | Depends on Guard | Depends on Guard | Guard/IdP entitlement |

**One unmet MUST row can disqualify a plan**, even if it is cheaper or has spare CI quota. If substituted with a control outside Bitbucket, you need formal **risk acceptance** and **bypass-prevention proof** from an authorized party.

## 19. Budget Scenarios: Properly Comparing Plans and Overages

### 19.1. Projected Total Cost of Ownership (TCO)

~~~text
Monthly TCO =
  Bitbucket seat subscription
  + Pipelines build-minute overage
  + Git LFS overage
  + Packages Storage overage
  + Packages Network overage
  + Premium Runners extra/concurrency (if enabled)
  + Self-hosted infrastructure/operations
  + Atlassian Guard / Jira / Marketplace app fees
  + Related operational/compliance costs
~~~

This is a **decision model**, not an Atlassian invoice API formula. **Seat pricing** and **meters** may have different units, cycles, and scopes.

### 19.2. Costing the Same Scenario

Suppose:

~~~text
20 users
Cloud build forecast: 2,496 minutes/month
LFS: 4.2 GB
Packages: used, within reported allowance
Requirement: enforced PR checks NOT required
~~~

Standard can meet the nominal **2,500 minutes/5 GB LFS** quota, leaving only 4 minutes of CI headroom. Options:

1. **Optimize CI** and stay on Standard if quality/limits hold.
2. **Account for overage** beyond 2,500; compare against the seat price difference.
3. **Move suitable tests to runners** if an operationally safe/cost-effective pool exists.
4. **Upgrade to Premium** if governance desires mandatory merge/deployment/security controls; extra minute headroom is a secondary benefit.

If the requirement changes to:

~~~text
PRs must have 2 approvals + 1 passing latest-commit build,
no unresolved tasks, blocked from merging by the platform.
~~~

then the decision must prioritize **Premium enforcement** before comparing overages. Do not use “Standard is 87 USD/month cheaper” as an excuse to drop a **MUST** requirement.

### 19.3. The Mistake of Measuring by Wall-Clock Time

A team reports “our job runs fast at 5 minutes”, yet runs a 4-step parallel test matrix where each step takes 5 minutes at 2x:

~~~text
Wall-clock (excluding overhead): approx. 5 minutes
Build minutes                  : 4 steps × 5 min × 2 = 40 minutes
~~~

Choose the plan based on **40 build minutes**, not “5 wall-clock minutes”. This can determine whether the team should optimize the suite, adjust sizes, or manage triggers.

## 20. Upgrading and Downgrading: Billing Actions with Operational Risk

### 20.1. Before Upgrading to Premium

1. Confirm the exact **workspace and organization** to avoid purchasing on the wrong entity.
2. Check current Free/Standard status, billable users, cycle, and monthly/annual billing.
3. Document MUST requirements: merge checks, deploy permissions, IP allowlist, signed commits, token scopes.
4. Capture a secret-free policy snapshot: branch restrictions, approvals, CI.
5. Involve a **billing admin** for pricing and **workspace/repo admins** for feature configuration; these two roles are not automatically the same person.
6. Obtain a quote/estimate of total cost including meters/Guard/runners.
7. Prepare a sandbox PR for **negative enforcement testing**.
8. Approve the change and notify developers/release teams.

### 20.2. Reference Paths to Change Plans

Per Atlassian:

~~~text
Bitbucket Cloud
  → select workspace
  → Workspace settings
  → Plans and billing / Plan details
  → Upgrade plan or Change plan
  → select Standard / Premium per entitlement
  → verify payment details/approvals
~~~

New billing may be managed at:

~~~text
admin.atlassian.com
  → select organization
  → Billing and subscriptions
  → Subscription / usage/plan details
~~~

**These are not automated commands and should not be executed during a lab on a real workspace.** Billing permissions, menu labels, and payment methods may vary by organization.

### 20.3. After Upgrading

- Enable **Prevent a merge with unresolved merge checks** for the required branches/patterns.
- Configure reset approvals and custom required checks if needed.
- Set up deployment permissions, 2SV/IP access controls, and signed commits **per the change plan**.
- Review repo/project/workspace access tokens and automation inventories.
- Review quotas/meters/runners and cost alerts.
- Test a **red** PR, a PR **missing approvals**, a PR with **unresolved tasks**, and a user **without deploy permission**.

Only mark governance as **PASS** when real tests show the prohibited actions are blocked, not simply when billing status switches to Premium.

### 20.4. Before Downgrading from Premium to Standard/Free

**This change can remove mandatory controls.** You must:

1. Inventory all Premium features in use (required checks, deploy permissions, allowlists, tokens, signed commits).
2. Identify controls that will disappear or revert to advisory, especially **merge enforcement**.
3. Propose owner-approved compensating controls, if any.
4. Check user count: downgrading to Free requires **no more than 5 users** and meeting Free limits.
5. Audit Pipelines build minutes, LFS, Packages, and runners before switching.
6. Back up policies/evidence securely without exposing secrets publicly.
7. Schedule a change window and test permissions/merges/deploys after downgrading.

Atlassian's billing page warns that downgrading can **discard saved Premium settings** in certain situations. Do not downgrade a production environment to “save money for a day” expecting every policy to remain intact.

## 21. Guide to Establishing a Minimum Governance Baseline

### 21.1. Baseline on Free/Standard

Even without enforced merge checks, teams should:

1. Separate workspace/project/repository permissions using least privilege.
2. Restrict direct writes to `main` via **branch restrictions**.
3. Use PRs instead of force-pushes; assign reviewers/default reviewers.
4. Configure minimum approvals/build status/tasks checks **as warnings**.
5. Run unit/integration tests on the **latest commit** without swallowing exit codes.
6. Require users with merge access to inspect warnings and refrain from merging without approval **per human policy**.
7. Track exceptions and audit merges that bypass warnings; consider Premium if reliable enforcement is needed.
8. Restrict tokens, runner access, artifacts/secrets, and maintain an offboarding process.

**Weakness to log in the risk register:** users with merge permission can still override built-in merge check warnings. Branch restrictions control who can merge, **not whether an authorized merger can bypass warnings**.

### 21.2. Baseline on Premium

Add:

1. **Required merge checks** and negative tests.
2. **Review after updates**: reset approvals per policy.
3. Required custom Forge checks where use cases and compatible apps exist.
4. **Custom deployment permissions** protecting Staging/Production if needed.
5. **Require 2SV** and IP allowlisting for private content when required.
6. **Require signed commits** and signed system commits when appropriate.
7. Scoped project/workspace tokens for automation with clear owners.
8. Periodic audits of permissions and verification that settings remain enabled.

## 22. RACI: Who Is Accountable for Plan and Policy Decisions?

| Task | Workspace Admin | Repo/Project Admin | Platform/DevOps | Security/Compliance | Billing/Finance |
| --- | --- | --- | --- | --- | --- |
| Inventory users/workspaces | **A/R** | C | I | C | C |
| Design branch permissions | C | **A/R** | C | C | I |
| Configure PR merge checks | C | **A/R** | C | C | I |
| Set required compliance checks | C | R | R | **A** | I |
| Estimate build minutes/LFS | C | R | **A/R** | I | C |
| Audit Packages Storage/Network | C | R | **A/R** | I | C |
| Determine runner capacity | C | C | **A/R** | C | C |
| Decide plan/budget | C | C | C | C | **A/R** |
| Configure production permissions | C | R | R | **A** | I |
| Verify policy compliance | R | R | R | **A** | I |

**This RACI is an illustrative model**, not built-in Bitbucket role groups. A = accountable, R = responsible, C = consulted, I = informed. Each organization adapts it to its approval workflow, avoiding conflicting A owners for a single security change.

### 22.1. Decision Record

Keep a concise record:

~~~text
Decision ID       : GOV-2026-014
Workspace         : commerce
Plan proposed     : Premium
Reason MUST #1    : enforce 2 approvals + successful CI latest commit
Reason MUST #2    : custom Production deployment permissions
Reason SHOULD     : IP allowlist private repos
Expected users    : 20
Pipelines forecast: 2,496 build minutes/month
LFS forecast      : 4.2 GB
Packages          : internal, budget metered separately
Runner choice     : shared Linux Docker pool, independent cost
Guard requirement : SSO evaluated separately
Approval          : security owner + billing owner
Verification      : sandbox PR denied when CI failed
Review date       : next quarterly governance review
~~~

This is a **record template**, not an Atlassian API object. Never record payment card numbers, access tokens, or production secrets in governance documents.

## 23. Troubleshooting: Right Plan Chosen, Yet Behavior Still Wrong

| Symptom | Possible Cause | Check / Remediation |
| --- | --- | --- |
| On Premium, yet PR still merges when CI fails | `Prevent a merge with unresolved merge checks` not enabled or wrong branch scope | Check rule, test failing PR on `main` |
| Has 2 approvals, but new commit wasn't reviewed | Reset approvals not enabled | Check Premium reset approvals/policy |
| Standard shows minimum approvals but doesn't block merge | Built-in checks are **advisory** | Do not treat warnings as enforcement; consider Premium |
| User cannot direct-push `main` | Branch restriction working | Check access; do not confuse with CI merge check |
| Reviewer approved, yet user still cannot merge | Missing branch merge access, conflicts, or other permissions | Check repo permissions and restrictions |
| Custom Forge check not appearing | App not installed/not providing check | Install/check app, scopes, and plan |
| Custom check appears, yet failing check still allows merge | Not marked Required / Premium not enforcing | Check settings, run negative test |
| Production deploy can be run by non-release user | Custom deployment permissions missing/misconfigured | Check Premium env ACL, test denied user |
| Manual step paused even for automated release job | Deployment permissions can block scheduled/automated jobs | Have an approved operator resume per policy |
| Git SSO doesn't work after Premium upgrade | SSO belongs to Guard/IdP separately | Check organization/Guard and domain claim |
| IP allowlist blocks developers | Wrong VPN egress IP/CIDR | Audit IPs, safely update via admin |
| IP allowlist blocks runner clones | CI egress IP not allowlisted | Check runner/network; do not disable allowlist |
| Require signed commits blocks Git push | Developer/CI commit lacks valid signature | Guide commit signing; check bot/merge strategy |
| Package Registry missing on Free | Packages requires Standard/Premium | Check plan; upgrade when needed |
| Cannot create project access token | Premium-only feature | Use repo token or evaluate Premium upgrade |
| Cloud minutes spike despite fast jobs | Parallel steps, 2x/4x/8x, retries | Sum size-weighted runtimes |
| 2,500 minutes run out ahead of forecast | Overlapping branch/default + PR triggers | Analyze usage per repo/job, fix triggers |
| Using self-hosted, yet still seeing CI charges | Other Cloud steps in pipeline or Premium Runners costs | Separate Build Minutes meter vs. Runner costs |
| Builds get queued | Concurrent capacity/runner labels | Check Online runners, pools, queues/plan |
| LFS > quota while code repo is small | LFS is a separate storage meter | Check LFS usage at actual scope |
| High Packages egress | CI pulls images/packages repeatedly | Check caching/versioning and usage meters |
| Billing differs from spreadsheet | Progressive tiers/tax/annual/allowances/overages | Use official invoice/Atlassian billing |
| Cannot change plan | Missing billing admin or workspace entitlement | Ask the right admin; do not broadly grant Git Admin |
| Required checks lost after downgrade | Downgrading removes Premium features/settings | Execute rollback plan, review policy |
| Each workspace has unexpected quota | New billing pools organization meters | Check organization scope and plan details |

### 23.1. Shortest Troubleshooting Order

~~~text
1. Confirm the actual workspace and plan.
2. Confirm the user/role and target branch.
3. Distinguish branch restrictions from merge checks.
4. Check Premium entitlement and the enforce toggle.
5. Check latest-commit CI, reviewers, tasks, and custom check apps.
6. Check deployment environment permissions.
7. Inspect Pipelines usage, LFS, Packages, and runner queues.
8. Compare billing/plan metrics and forecasts.
9. Use a sandbox PR/user to verify behavior.
10. Document decisions and control owners.
~~~

## 24. Hands-on Exercise: Evaluating Two Fictional Workspaces

**Goal:** learners justify a plan choice using **evidence**, not simply “Premium has more features”.

### 24.1. Workspace A — Student Lab

~~~text
Users                      : 4
Repositories               : 6
PR review                  : 1 reviewer, blocking not mandatory
Monthly CI forecast        : 40 build minutes
Git LFS                    : 0.4 GB
Packages                   : none
Production deployment      : none
Enforced merge checks MUST : no
~~~

**Tasks:**

1. Select the minimum plan that satisfies requirements.
2. Create a sandbox repository with branch `main` and a branch restriction.
3. Create a PR with failing CI, **without actually merging**; observe warning vs. block behavior.
4. Write 2 risks of using Free for production code.
5. Identify which triggers could turn 40 minutes into over 50 minutes.

**Suggested answer:** Free if current status/entitlement holds. Monitor the 10-minute headroom, and never claim merge checks are enforced.

### 24.2. Workspace B — Commerce Production

~~~text
Users                      : 20
Repositories               : 15
Monthly CI forecast        : 2,496 build minutes
Git LFS                    : 4.2 GB
Packages                   : internal npm + NuGet
Security requirement       : corporate/VPN IP access only
Merge requirement          : 2 approvals + latest-commit passing build
                             + no unresolved tasks, MUST BLOCK if missing
Production deployment      : release group only
Automation                 : project token for CI bot
~~~

**Tasks:**

1. Highlight the **MUST** requirements that Standard does not natively satisfy.
2. Choose a plan and explain why **2,496 < 2,500** still fails to solve merge requirements.
3. Design 4 negative tests to prove enforcement.
4. Propose a least-privilege token/CI/prod deployment plan.
5. Estimate seat costs from published figures, then reconcile against actual billing and Guard/runner costs.

**Suggested answer:** Premium due to **enforced merge checks, IP allowlist, custom deployment permissions, and project access tokens**, not merely minute counts. After upgrading, enable policies and test end-to-end in a sandbox.

### 24.3. Changing Requirements Scenario

Suppose Workspace B **no longer** requires native enforced merges, IP allowlisting, custom deployment permissions, or project tokens, and Security approves an external orchestrator with equivalent controls. Then:

- **Standard** can be reconsidered.
- 2,496 minutes is too close to the quota, so plan optimization or purchasing extra minutes.
- Native Packages remain available on Standard.
- Must prove external gates genuinely prevent non-compliant deploys/merges.
- Record risk acceptance and audit evidence; never remove controls before approval.

### 24.4. Acceptance Criteria

| Condition | Evidence |
| --- | --- |
| MUST/SHOULD requirements list | Requirements table across 4 axes |
| Plan comparison | Free/Standard/Premium matrix |
| Distinguish branch restrictions and merge checks | Description of both distinct behaviors |
| Recognize Premium does not auto-enforce | Negative PR test results |
| Accurate CI minutes calculation | 2,496-minute table weighted by step size |
| Separate LFS/Packages calculation | Correct usage meter types |
| Scoped token/permission evaluation | Repo/project/workspace token matrix |
| Separate Guard and Premium Runners | Dedicated line items in TCO |
| Safe downgrade plan | Policy inventory + rollback plan |
| No secrets leaked in evidence | Report contains only policy names, build/statuses, and redacted IDs |

## 25. Self-Check Questions

1. **Why not choose a plan based solely on user count?** Governance/enforcement and resources may decide earlier.
2. **What is Free's user limit?** Up to 5 per reference pricing.
3. **Do Standard and Premium share Free's 5-user limit?** No.
4. **How do branch restrictions and merge checks differ?** One restricts who/which groups can act on branches; the other checks PR conditions.
5. **Do built-in merge checks on Standard block merges when approvals are missing?** Not by default; typically advisory/warning.
6. **Does Premium automatically block non-compliant PRs right after payment?** No; `Prevent a merge with unresolved merge checks` must be enabled for the target scope.
7. **Does a PR author's self-approval count toward required approvals?** No, per the minimum approvals rule.
8. **How does resetting approvals when the source branch changes help?** Reduces the risk of unreviewed new code slipping past old approvals.
9. **What do required Forge custom merge checks need?** An app providing the custom check and Premium Required/enforcement.
10. **What happens if someone without `main` merge permission has passing checks?** Branch restrictions still block them.
11. **What are the monthly Cloud minutes for Free, Standard, and Premium?** 50, 2,500, and 3,500 per documentation.
12. **What are the corresponding LFS quotas?** 1, 5, and 10 GB.
13. **Two 1x steps running in parallel for 8 minutes each consume how many build minutes?** 16, not 8.
14. **A 2x step running for 5 minutes counts as how many?** 10 build minutes.
15. **Does using 4x for unit tests always save minutes?** No; if runtime does not drop proportionally, minute consumption rises.
16. **Do self-hosted builds deduct from Cloud build minutes?** Per Atlassian, no, but host/ops/Premium Runner costs still apply.
17. **Are Premium Runners the same as the Bitbucket Premium plan?** No, they are a separate runner-related entitlement/cost.
18. **Does Standard include native Packages?** Yes, subject to Standard/Premium Packages terms.
19. **How does Packages Network differ from Packages Storage?** Network measures egress/downloads; Storage measures GB of stored versions.
20. **Which plan do project and workspace access tokens require per docs?** Bitbucket Cloud Premium.
21. **Does a repository access token require Premium?** It does not share the Premium restriction of project/workspace tokens.
22. **Are custom deployment permissions available on Standard?** No, Premium-only.
23. **Does upgrading to Premium automatically enable SSO/SCIM?** No; evaluate Guard/IdP separately.
24. **Is requiring signed commits Premium-only?** Yes, per documentation.
25. **Does IP allowlisting protect all PR metadata?** Should not be assumed; scope primarily covers private content/Git data.
26. **Is 6 GB of LFS on Standard always free of charges?** No; exceeding the 5 GB allowance requires accounting for overages.
27. **When usage nears 2,500 minutes, what is the first step?** Measure by repo/step and optimize before buying/upgrading.
28. **Why must merge checks be re-verified after downgrading?** Premium settings/enforcement may be lost.
29. **Are SSO/Guard costs automatically included in the Bitbucket seat plan?** Never assume so.
30. **What is the strongest proof that merge checks are enforced?** A non-compliant PR is blocked from merging on the target branch by a user who holds merge permission.

## 26. Plan Selection and Verification Checklist

**Needs and Permissions**

- [ ] Recorded current/forecast users, plan, and actual workspace/organization.
- [ ] Applied least privilege to repo/project/workspace permissions.
- [ ] Created a MUST/SHOULD table for branch restrictions, code reviews, and merge policies.
- [ ] Did not confuse branch permissions with advisory built-in merge checks.
- [ ] If blocking merges is mandatory, verified Premium and enabled enforcement.
- [ ] Executed negative tests for approvals, latest-commit builds, and tasks.
- [ ] Addressed re-reviewing code changes after approval per policy.
- [ ] Identified token requirements: repo vs. project/workspace.

**Security and Release**

- [ ] Separated Atlassian Guard SSO/SCIM from Bitbucket Premium.
- [ ] If private content 2SV/IP controls are needed, verified Premium entitlement.
- [ ] Planned allowlisting for VPN/CI runners to prevent lockouts.
- [ ] If verified signed commits are needed, tested Git CLI/CI/bots.
- [ ] Scoped Production deployment permissions to the right people/groups.
- [ ] Ensured secrets/tokens/runner identities are not broadly exposed to PRs.
- [ ] Evaluated Jira, Code Insights, webhooks, and Forge/Marketplace costs separately.

**Resources**

- [ ] Measured actual build minutes by repo/step and size multiplier.
- [ ] Built a 3-month forecast including retries/parallel/scheduled jobs.
- [ ] Accounted for Git LFS storage separately from Git repository/code size.
- [ ] Accounted for Packages Storage and Packages Network by meter.
- [ ] Understood self-hosted runners save Cloud minutes but carry TCO.
- [ ] Checked queues/concurrency/Premium Runners if utilized.
- [ ] Established a cost budget and overage monitoring triggers.
- [ ] Verified current pricing/billing at the organization level.

**Plan Changes**

- [ ] Identified owner/billing approver, change ticket, and risk assessment.
- [ ] Captured a policy snapshot and details of active Premium settings.
- [ ] After upgrading, admin enabled controls and tested behavior.
- [ ] Before downgrading, identified controls that will be lost and prepared alternatives.
- [ ] Never downgraded production merely to test the UI.
- [ ] Documented decisions, evidence, exceptions, and review dates.

## 27. Summary and References

**Bitbucket Cloud plan selection should start from policy, then calculate quotas and pricing:**

1. **Free**: suitable for teams up to 5 users with light CI/LFS needs where native review enforcement is not required.
2. **Standard**: suitable for larger teams, higher CI/LFS, and native Packages, though **built-in merge checks do not automatically block non-compliant PRs**.
3. **Premium**: required for **enforced merge checks**, granular deployment permissions, IP allowlisting/2SV requirements, signed commits, and project/workspace-scoped automation tokens.
4. **Pipelines & meters**: calculate build minutes per step **multiplied by size**, not wall-clock time; track LFS, Packages Storage/Network, and runner costs separately.
5. **Operational governance**: buying the right plan is not enough — you must **enable policies, run negative tests, monitor usage, and continuously audit**.

### Official Atlassian Sources (Reviewed December 2026)

1. [Bitbucket Cloud — Plans & pricing](https://www.atlassian.com/software/bitbucket/pricing) — three plans, user-tier pricing, permissions, and resources.
2. [Atlassian — Cloud pricing changes effective 13 October 2026](https://wac-cdn-a.atlassian.com/licensing/future-pricing/cloud/list/pricing-tables) — pricing adjustments, monthly progressive tiers/annual.
3. [Atlassian — Limitations of Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/limitations-of-bitbucket-pipelines/) — 50/2,500/3,500 minutes, 1/5/10 GB LFS, step limits.
4. [Atlassian — Manage your plan and billing](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/) — organization usage meters, Pipelines usage, overages, and plan changes.
5. [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — advisory vs. `Prevent a merge with unresolved merge checks` on Premium.
6. [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/) — restricting write/merge on branch patterns.
7. [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/) — applying uniform branch permissions/merge settings across a project.
8. [Atlassian — Set up and use custom merge checks](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/) — Forge checks, Premium Required, and project-level administration.
9. [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/) — Pipelines step size, resources, and build minute multipliers.
10. [Atlassian — Parallel step options](https://support.atlassian.com/bitbucket-cloud/docs/parallel-step-options/) — parallel runtime vs. total build minutes.
11. [Atlassian — How build minutes/seconds are calculated](https://support.atlassian.com/bitbucket-cloud/kb/how-build-minutes-seconds-are-calculated-in-bitbucket-cloud/) — 2x/4x/8x and parallel step examples.
12. [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/) — repository/workspace runners, self-hosted usage, queues, and Premium Runners.
13. [Atlassian — Configure runner concurrency and inspect step queue](https://support.atlassian.com/bitbucket-cloud/docs/configure-runner-concurrency-and-inspect-step-queue/) — concurrent slots, queues, and runner billing.
14. [Atlassian — Set custom deployment permissions for your environments](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/) — Premium-only authorization, Write permission, and scheduled run behavior.
15. [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/) — environments, deployment variables, history, and permissions.
16. [Atlassian — Control access to private content in a workspace](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/) — Premium require 2SV/IP allowlist and metadata limits.
17. [Atlassian — Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/) — repository vs. Premium project/workspace tokens and token scopes.
18. [Atlassian — Require signed commits for a repository](https://support.atlassian.com/bitbucket-cloud/docs/require-signed-commits/) — Premium verified-signature enforcement.
19. [Atlassian — Require signed commits for a project](https://support.atlassian.com/bitbucket-cloud/docs/require-signed-commits-for-a-project/) — project-level signed commits policy.
20. [Atlassian — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/) — Standard/Premium native packages, Private/Internal, and permissions.
21. [Atlassian — Guard product and plan availability](https://support.atlassian.com/security-and-access-policies/docs/atlassian-guard-product-and-plan-availability/) — separating SSO/SCIM from Bitbucket Premium.
22. [Atlassian — Manage Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/) — LFS file storage/usage and limits.
23. [Atlassian — Configure Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/) — triggers, `size`, `runs-on`, steps, and deployment fields.

*Currency note:* Quota values and plan features in this lesson were checked against Atlassian sources in **December 2026**. Some support pages still display **older prices**, and Atlassian is migrating organization billing models, Premium Runners, and Packages. Therefore, **do not use this lesson in place of an actual quote or live entitlement configuration**. Verify pricing/Usage Meters in the target organization, consult the billing admin, and **test negative PR/deployment cases in a sandbox** before upgrading, downgrading, or applying policies to production repositories. Bitbucket Data Center is a self-managed product with different licensing, permissions, and CI; do not use the Cloud Free–Standard–Premium table for Data Center decisions.
