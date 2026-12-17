# Tracking Pipelines Quotas, LFS Storage, and Packages

## 1. Lesson Objectives

Bitbucket Cloud is more than a place to store Git repositories for collaboration via workspaces, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, and runners. When multiple teams share a workspace or organization, **running CI/CD, storing large files, and publishing packages** generate distinct types of resource consumption. Without dedicated oversight, teams can run into overage charges, blocked pipelines, failed Git LFS pushes, or disrupted package distribution.

This lesson belongs to the **Cloud Governance** chapter of the `COLLABORATION_BITBUCKET` module. Its purpose is to equip administrators, DevOps engineers, and repository owners to **read metrics accurately, forecast, alert, and remediate in a controlled manner**.

After this lesson, you will be able to:

- Identify the **four usage meters** of Bitbucket Cloud: **Pipelines Build Minutes**, **Git LFS Storage**, **Packages Storage**, and **Packages Network**.
- Distinguish **periodic consumption flows** (build minutes, network transfer) from **stored capacity** (LFS, Packages Storage).
- Look up usage in **Atlassian Administration**, **Workspace settings**, and individual pipeline/repository details, depending on plan, permissions, and billing system.
- Approximate build minutes using **runtime × step size**, including parallel steps and reruns.
- Interpret reference quotas for Free/Standard/Premium, distinguishing **included allowance**, **overage**, **usage packs**, **pay-as-you-go**, and billing edit rights.
- Understand how Git LFS pointers differ from Git repository size, avoiding deletion of LFS objects still referenced by branches/tags.
- Track version counts, sizes, and downloads of **Bitbucket Packages** (OCI, Maven, npm, NuGet, PyPI).
- Build consumption tables and **internal tracking thresholds**, investigate spikes, and optimize pipelines without bypassing tests.
- Establish a cleanup workflow incorporating **impact assessment, backups, approval rights, and post-change verification**.
- Understand the boundaries of self-hosted runners, pipeline artifacts, caches, and package registries to avoid optimizing the wrong target.

> **Scope and timing:** **Bitbucket Cloud**, per Atlassian documentation checked on **15/12/2026**. From **26/10/2026 through the end of March 2027**, Atlassian is gradually migrating pay-as-you-go billing for monthly plans into **Atlassian Administration**; consequently, menus and aggregation scopes may vary across organizations. All prices, quotas, and permission types below are **reference points at lookup time** and must be verified against the **actual plan, billing cycle, contract, and live usage screens** before budgeting or modifying billing. No additional SPECIAL_NOTE applies to this lesson.

## 2. The Four-Meter Model

```text
                     Bitbucket Cloud Organization
                                  |
                  Workspace(s) + Git Repositories
                                  |
                +-----------------+------------------+
                |                                    |
          Pipelines CI/CD                      Files / Packages
                |                                    |
       Atlassian-hosted steps          +-------------+-------------+
                |                      |                           |
      PIPELINES BUILD MINUTES     Git LFS objects            Bitbucket Packages
            min / month               GB stored                  |
                |                      |                   +------+------+
    duration × size multiplier         |                   |             |
                |                LFS STORAGE         PACKAGES       PACKAGES
                |                                     STORAGE        NETWORK
                |                                     GB stored      GB egress/month
                +----------------------+--------------------------+
                                       |
                         Billing / usage dashboard
                          quota → trend → alert
                         investigate → optimize
```

### 2.1. Classifying Measurements

| Meter | Unit | What It Measures | Characteristics |
| --- | --- | --- | --- |
| **Pipelines Build Minutes** | Billable minutes within the **billing cycle** | Cloud-hosted step execution duration with size multiplier | **Accumulates per cycle**; repeated builds increase minute totals |
| **Git LFS Storage** | **GB stored** | Total size of stored LFS objects | **Standing capacity**; binary history may retain multiple versions |
| **Packages Storage** | **GB stored** | Size of package/image versions in Bitbucket Packages | **Standing capacity**; retained versions increase storage |
| **Packages Network** | **GB transferred** | Data **downloaded (egress)** from Bitbucket Packages | **Accumulates per cycle**; multiple clients/CI jobs pulling the same package increase transfer |

Key takeaway: If you glance at a “GB” chart and assume it is storage, you may miss **Packages Network**, which measures **data transfer**. Similarly, wall-clock CI minutes do not necessarily equal **billed build minutes**, because step sizes apply multipliers.

### 2.2. Activities That Do Not Automatically Count Toward These Four Meters

Per Atlassian billing management guidance, activities such as **ordinary Git push/pull, viewing code/diffs, PR reviews, merge checks, branch permissions, and repository hosting** are not billed under the four meters above. However, **Git repository size** still has its own technical limits: never interpret “Git repository storage is not metered as LFS” as “Git repositories have unlimited size”.

**Self-hosted runners** do not consume Pipelines cloud build minutes per documentation, yet carry **host, staffing, network, and security costs**, and where applicable **Premium runners/concurrency** fees. Therefore, “moving all CI to self-hosted runners to cut minutes” does not guarantee lower total cost.

## 3. Free, Standard, Premium Plans and Key Quotas to Remember

### 3.1. Included Build Minutes and Git LFS Allowances

Reference numbers per **Limitations of Bitbucket Pipelines** and **Storage policy for Git LFS**:

| Bitbucket Cloud Plan | Included Build Minutes / Month | Included LFS Storage |
| --- | ---: | ---: |
| **Free** | 50 min | 1 GB |
| **Standard** | 2,500 min | 5 GB |
| **Premium** | 3,500 min | 10 GB |

For **Academic** or special contracts, limits may differ; LFS docs note a dedicated allowance for Academic plans. The figures above are planning baselines, **not the remaining balance of a specific workspace**.

Atlassian also notes:
- Up to **100 steps/pipeline** per the limits page at lookup time.
- **Concurrent step** limits, step sizes, memory, and timeouts depend on plan and execution mode.
- Pushing more than **5 refs** simultaneously in a single event may not trigger Pipelines to prevent unexpected minute burn.
- On Free, usage limits and **overage protection** differ from paid plans; do not plan around purchasing overages the way Standard/Premium allow.

**Governance decision:** Before changing `size` or increasing parallel builds, check concurrency limits, quotas, and billing on the actual workspace. Marketing pricing pages may update faster than older support docs.

### 3.2. Bitbucket Packages Available Only on Standard/Premium

**Bitbucket Packages** is Bitbucket Cloud's built-in registry supporting container/OCI images, Maven, npm, NuGet, and PyPI per current documentation. This feature requires **Standard or Premium**, with storage/network limits and terms governed by the plan.

This lesson **does not hardcode a fixed included GB figure for Packages**, as contract tiers and allowances may be managed differently depending on migration timing/organization. Administrators must monitor two separate meters:

- **Packages Storage allowance**.
- **Packages Network allowance**.

If a Free workspace lacks a Packages tab, do not assume zero package distribution costs elsewhere: external registries carry independent billing.

### 3.3. Overage Differs from Included Allowance

Per the **Manage your plan and billing** page at the time of writing:

| Usage Above Allowance | Reference Rate |
| --- | --- |
| Cloud Pipelines build minutes | **10 USD / 1,000 additional build minutes** |
| Git LFS storage | **10 USD / 100 GB additional LFS per month** |
| Bitbucket Packages Storage | **0.35 USD / GB / month** additional |
| Bitbucket Packages Network | **0.70 USD / GB transferred** additional |

Do not calculate exact monetary totals from this table without knowing **currency, billing cycle, included levels, billing rounding rules, contracts, taxes, prepaid packs, and pay-as-you-go settings**. These rates are reference points from December 2026 official docs, not fixed quotes for every tenant.

### 3.4. Git Repository Size and LFS Are Separate Limits

Bitbucket Cloud enforces **dedicated repository size thresholds**: Atlassian recommends keeping Git repositories under roughly **2 GB** and notes a **4 GB** technical limit on applicable plans. Free also has separate total workspace storage rules per recent docs. This is a Git repository limit, **not** the Git LFS quota; pushing binaries straight into Git to avoid the LFS meter can hit the Git repository limit first.

Do not treat Git LFS as a dumping ground for every file type:
- Source code/text belongs in regular Git.
- Large assets that must be versioned alongside code can use **Git LFS** after evaluation.
- Build/test binaries belong in **Pipelines artifacts** or targeted registries/storage.
- Container images and language dependencies belong in a **package registry**, never committed to Git.

## 4. Viewing Usage in Atlassian Administration and Bitbucket

### 4.1. Workflow Under New Billing (Organization)

Atlassian instructs:

1. Open **https://admin.atlassian.com** with an account holding appropriate permissions.
2. Select the target **organization** if you belong to multiple.
3. Go to **Billing and subscriptions**.
4. Select **Usage → Meters** (or the corresponding meter/subscription page in the current UI).
5. Choose one of the four meters:
   - **Bitbucket Pipelines Build Minutes**
   - **Git LFS**
   - **Packages Storage**
   - **Packages Network**
6. Record **allowance, usage, overage, billing cycle**, and trends.
7. Cross-check the organization, linked subscriptions, and relevant workspaces/repositories before assigning optimization ownership.

In the new billing system, allowances may be **pooled at the organization level** across subscriptions. Do not manually **sum single-workspace limits** if the dashboard already aggregates them or the contract uses a shared pool. Viewing billing requires the appropriate **billing administrator** or equivalent role; a repo developer with Write cannot automatically view invoices.

### 4.2. Inside Bitbucket Cloud (Workspace / Repository)

Documentation describes the following paths depending on rollout:

- **Workspace settings → Plans and billing**: choose the meter to inspect.
- **Workspace settings → Pipelines usage**: table of Pipelines minutes per repository for current/previous billing periods, subject to permissions/plan.
- **Workspace settings → Plan details**: plan, aggregated usage, and billing cycle (in some legacy billing UIs).
- **Workspace settings → Git LFS**: check workspace LFS storage.
- **Repository settings → Git LFS**: view LFS objects for a repository; admins can view lists and deletion options.
- **Workspace/Project/Repository → Packages**: inspect packages, versions, linked repositories, and metadata; obtain total storage/network from meters rather than guessing from package counts.
- **Repository → Pipelines → select run/step**: view duration, step size, reruns, caches, and causes of minute consumption.

**Migration note:** Screens for organizations migrated to Atlassian Administration may not match older docs referencing “Plan details”. Navigate by functional labels **Usage/Meters/Pipelines usage** rather than assuming a feature vanished when only the menu path moved.

### 4.3. Role Access Matrix

| Role | Needed Information | Typical Capabilities |
| --- | --- | --- |
| Organization / Billing admin | Invoices, pay-as-you-go, quotas, linked subscriptions | View/adjust billing policies per permissions |
| Workspace admin / owner | Workspace usage, Pipelines totals, LFS, groups/repos | Coordinate owners and cross-repo optimization |
| Repository admin | Run history, pipeline config, LFS objects, linked packages | Propose CI changes, manage files per permissions |
| Repository Write developer | Run logs, local Git LFS usage, propose `bitbucket-pipelines.yml` edits | Cannot buy packs, alter billing, or delete critical release data |
| Security / FinOps | Usage reports, package assets, trends, and risks | Assess costs, approve retention/budgets |

To audit cleanly, avoid granting **workspace admin** to every developer just so they can view usage. Publish tables/reports extracted by authorized roles without exposing secrets or private metadata.

## 5. Tracking Pipelines Build Minutes

### 5.1. Build Minutes Scale by Step Size Multiplier

For cloud-hosted steps, Atlassian describes the approximate formula:

```text
Billed minutes ≈ actual step duration (minutes) × size multiplier

Workspace usage ≈ sum(billed minutes of every cloud-hosted step/run
                       in the billing cycle)
```

Example:

| Step | Duration | Size | Consumed Minutes |
| --- | ---: | ---: | ---: |
| Lint | 3 min | 1x | 3 min |
| Unit test | 8 min | 2x | 16 min |
| Package | 6 min | 1x | 6 min |
| **Total per pipeline run** | **17 cumulative execution min** | — | **25 billable min** |

**Calculation**: `3 × 1 + 8 × 2 + 6 × 1 = 25` minutes. If this PR reruns 4 times with similar durations, the total approaches **100 billed minutes**. When steps run in parallel, wall-clock pipeline time is shorter, yet usage still **sums the minutes of every individual step**.

This is an **educational calculation**, not the official billing engine: actual timing, rounding, setup/runtime overhead, and size tiers must be read from the numbers Bitbucket displays per step and usage screen.

### 5.2. Factors Causing Unexpected Usage Spikes

- **Duplicate triggers**: the same commit runs both `default`/`branches` and `pull-requests`.
- **Frequent reruns** due to flaky tests or environmental errors.
- **Step size** bumped from 1x to 2x/4x/8x without a proportional drop in runtime.
- **Parallel steps** scaling out without per-service execution conditions.
- **Cache misses** from changing dependency versions or invalidated caches.
- **Build images** downloading/installing toolchains on every run instead of pinning valid images.
- **Integration tests** hanging on external services with unbounded retries.
- **Scheduled pipelines** firing repeatedly even when code hasn't changed.
- **Release branches/tags** triggering redundant jobs alongside main on a push.
- **Pipelines not failing fast**: failed commands swallowed with `|| true`, letting subsequent steps burn minutes uselessly.

### 5.3. Viewing Top Repositories and Run Details

From **Workspace settings → Pipelines usage** (when available), administrators can view:
1. Current and previous billing periods.
2. Usage per repository.
3. Top consuming repositories.
4. Links to each repository's Pipelines.
5. Builds around the time of a usage spike.
6. Step durations, sizes, reruns, and trigger patterns.

If the organization only has the Usage/Meters page, use those totals as the authoritative baseline and combine them with Pipelines run details to **attribute ownership** without fabricating per-repo breakdowns if the UI lacks them.

### 5.4. Self-Hosted Does Not Mean Zero Cost

Bitbucket supports **self-hosted runners** to execute CI on organizational Linux Docker/Linux Shell/Windows/macOS machines. Those steps **do not deduct from Cloud build minutes** per Bitbucket documentation, yet:

- Machines/VMs, CPU, RAM, disk, and networking still cost money.
- Administrators must patch OSes, runner agents, Docker, and build tools.
- Untrusted PR code must be isolated from secrets and private networks.
- **Premium runners/concurrency** fees may apply depending on enabled features.

When moving a step from cloud to self-hosted, evaluate **TCO (total cost of ownership)** alongside speed and reliability rather than claiming savings solely from the Build Minutes meter.

## 6. Optimizing Pipelines in a Controlled Way

### 6.1. Choosing Just-Right Triggers Without Dropping Mandatory Tests

To cut duplication, define clearly:
- Should lint/tests run on every push to a feature branch?
- Should tests run when a PR opens/updates?
- Should tests/scans run on `main` post-merge?
- When are release/tag jobs authorized?
- Should heavy jobs be **custom/manual** or scheduled?

A commit-based pipeline can execute twice if both `default` and `pull-requests` match. Avoid removing jobs relied upon by **merge checks** just to save minutes. Eliminating overlap through trigger design is good; dropping reviews/tests is false optimization.

### 6.2. Using `changesets` Conditions When Appropriate

For example, a repository has `services/api` and `docs` directories, and the team wants API tests to run only when API code or relevant build configs change:

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  pull-requests:
    "**":
      - step:
          name: Verify API when relevant paths change
          condition:
            changesets:
              includePaths:
                - "services/api/**"
                - "pom.xml"
                - "bitbucket-pipelines.yml"
          caches:
            - maven
          script:
            - mvn -B -ntp -pl services/api -am verify
```

**This is a Maven multi-module example**, valid only if the project actually defines a `services/api` module; verify `pom.xml`, dependencies, and shared files. On PRs, `changesets` evaluates changed commits across the PR per docs; on non-PR pipelines, rules may evaluate only the latest commit and **miss impacts** across multi-commit pushes.

**Do not apply path filters to repo-wide mandatory checks like secret scanning** if risk spans files outside the list. When a step is skipped, confirm how the team's merge checks interpret that skipped state.

### 6.3. Using Caches Accurately

Maven example:

```yaml
caches:
  - maven
script:
  - mvn -B -ntp clean verify
```

Caching `~/.m2/repository` speeds up dependency resolution when reused. However:
- A cache is not an approved release artifact.
- Caches may start empty or expire; builds must still pass cleanly with a cold cache.
- Never store tokens/credentials in caches or artifacts.
- Misconfigured cache keys/paths can slow builds down, yet **must never** be “fixed” by skipping tests.

### 6.4. Cutting Duration Without Cutting Quality

| Action | When Helpful | Mandatory Control |
| --- | --- | --- |
| Pin valid Docker images | Avoids reinstalling compilers/dependencies from scratch | Update and scan images on a schedule |
| Cache dependencies | Infrequent lockfile/POM changes | Build must pass on empty cache |
| Split fast tests and slow tests | Multi-tier test suites | Never leave PRs missing required checks |
| Path-based `condition` | Multi-service monorepo | Audit changeset scopes and shared code |
| Build once, pass artifacts | Multiple steps need the same binary | Never rebuild uncontrolled divergent binaries |
| Fix flaky tests | Frequent reruns | Fix root causes instead of infinite auto-retries |
| Right-size step `size` | Step has excess CPU/RAM | Measure runtime and billed minutes before/after |
| Use custom/scheduled jobs | Heavy suites not needed on every push | Ensure schedules/approvals satisfy policy |
| Self-hosted runners | Private network/hardware needs or steady scale | Account for TCO, security, and capacity |

## 7. Tracking Git LFS Storage

### 7.1. An LFS Pointer Is Not the Actual Binary File

Git LFS (Large File Storage) is a Git extension storing a **small pointer file** inside the Git tree while placing binary payloads in **LFS object storage**. Putting a `design.psd` file in LFS prevents the Git repository itself from growing by the PSD's size; simultaneously, each new binary version creates additional objects in LFS storage.

```text
Git Repository:
  assets/design.psd  -> LFS POINTER
                         oid sha256:...
                         size 104857600
                               |
                               v
                      Bitbucket LFS storage
                      binary object ~100 MB
```

A single asset with multiple versions can occupy far more space than the latest file alone. Deleting the file in the working tree or dropping a recent commit **does not automatically purge older LFS objects** referenced by historical pointers/storage.

### 7.2. Where to Check LFS Usage

For workspace admins:
1. Open **Workspace settings → Git LFS**, or check the Git LFS meter under **Billing/Usage**.
2. Record current storage used, allowance, threshold, and reporting timestamp.
3. Break down by repository if supported by the UI.
4. In repos with admin permissions, open **Repository settings → Git LFS** to inspect objects/sizes and management actions.
5. Reconcile large repos/videos/binaries with owners before proposing deletions.

Locally, these commands help inspect **LFS files referenced by the current clone**, without replacing server-wide workspace totals:

```bash
git lfs version
git lfs ls-files
git lfs status
git lfs track
git status
```

`git lfs ls-files` lists LFS files matching refs present in the local clone, but **cannot accurately compute total remote storage from a local clone** because server refs, forks, history, and stored objects may differ.

### 7.3. Cost Rules and Quota Incidents

Per Atlassian documentation at lookup time:
- Free includes roughly **1 GB**, Standard **5 GB**, Premium **10 GB** of LFS storage.
- Paid plans may automatically bill additional **100 GB** blocks when exceeding allowance per current billing policy.
- When pushing new files **exceeds the storage limit**, Bitbucket may **reject LFS pushes**.
- LFS billing measures **GB stored**, not GB downloaded like Packages Network.

Do not confuse an `HTTP 413` or per-file size limit error with hitting the LFS quota: read the **exact error message and current meter**.

## 8. Choosing Git LFS vs. Other Binary Storage

| Content | Typically Appropriate Location | Why |
| --- | --- | --- |
| Source code and text configs | Git repository | Git diff/merge workflows |
| Large design assets versioned with project | Git LFS | Pointer in Git, binary outside Git |
| Installers / JARs built by CI | Package registry / Downloads | Separates build outputs from source history |
| Docker/OCI images | Bitbucket Packages or another container registry | Pull by version/digest |
| Short-lived unit-test reports | Pipelines artifacts | Temporary per pipeline run (typically 14 days) |
| Huge datasets or immutable backups | Dedicated object storage/registry | Independent retention/lifecycle without bloating LFS |

**LFS is not an artifact repository for every file.** Pushing daily-changing release binaries into LFS accumulates objects and inflates storage, while package managers cannot directly resolve LFS pointers as a registry.

### 8.1. Enabling LFS for Appropriate File Types

```bash
# Only inside an authorized lab clone:
git lfs install
git lfs track "*.psd"
git lfs track "*.blend"

# Inspect generated/updated .gitattributes:
git lfs track
git status
```

`git lfs track` writes tracking rules to `.gitattributes`. Teams must review and commit `.gitattributes` so teammates share the same rules. Tracking a pattern today **does not retroactively convert historical binaries already committed**; migrating history is a separate project that rewrites Git SHAs and requires coordination.

## 9. Cleaning Up Git LFS: A Destructive Action Requiring Approval

### 9.1. Never Delete Objects Still Referenced by History

Per Atlassian, deleting an LFS object from the server via the repository Git LFS page is a **destructive action**:

- The binary file in LFS storage is deleted.
- **Pointer files in Git history remain.**
- Any branch/tag/commit referencing that pointer may fail to fetch the corresponding content on checkout.
- Rewriting Git history/running BFG to remove pointers does not mean LFS storage objects vanish automatically.
- Options that “skip LFS download errors” merely mask failures and leave raw pointers behind, causing silent build/test corruption.

**Therefore, never treat `Delete LFS file` as a bulk trash-emptying button** without proving the object is no longer needed for releases, audits, active branches, tags, or teammates' clones.

### 9.2. Safe Storage Reduction Workflow

1. Export **LFS usage and the list of large objects**.
2. Map each object/repository to an owner, consuming environments, retention policy, and business purpose.
3. Identify every branch/tag/revision pointing to the object; cross-check release history.
4. **Back up** binaries and verify restore capability with a tested procedure.
5. Separate decisions:
   - Files needing Git versioning → keep in LFS.
   - Build binaries → publish future versions to a package registry/storage without reckless history rewrites.
   - Obsolete files → schedule object removal per official guidance.
6. Obtain approvals from the owner and compliance/security if sensitive data or mandatory retention applies.
7. Test on a clone/lab repository, checking older checkouts, branches, and Pipelines.
8. Execute cleanup with proper authorization during a maintenance window.
9. Verify post-cleanup usage, test cloning/checking out key refs, and record changes and backup locations.

**Never force all developers to run `git push --force --all` or purge full history just to reclaim a few GBs.** Those actions can break releases, PR links, and historical reproducibility.

## 10. Tracking Bitbucket Packages Storage and Network

### 10.1. Packages Is a Registry, Distinct from LFS and Pipelines Artifacts

Bitbucket Packages hosts packages with **names, versions, and metadata** for package managers:

- Docker/OCI container images and layers.
- Maven artifacts/JARs/POMs.
- npm packages.
- NuGet packages.
- PyPI distributions.

Packages are linked to a repository and follow **Private/Internal** permissions or applicable policies. From workspace/project/repository views you can inspect Packages and versions; however, the number of listed packages does not directly tell you total **stored bytes** or **download traffic**.

### 10.2. The Two Packages Meters

| Meter | Estimation Formula | Typically Increases When |
| --- | --- | --- |
| **Packages Storage** | Total GB of stored package/image versions (subject to registry layer optimizations) | Publishing new versions, retaining image layers and old builds |
| **Packages Network** | Total GB of data **downloaded** from the registry during the cycle | CI, developer machines, runners, and deploy environments pull/install |

Illustrative example (not actual registry billing):
- **10 versions** of a package averaging **0.4 GB** → raw data estimate **4 GB**.
- **50 downloads** at **0.4 GB** each → download traffic estimate **20 GB**.
- OCI layers can be **shared/deduplicated/cached**, so actual billing may differ from simple multiplication. Measure officially via the **Packages Storage/Network meters**, not by summing Docker image sizes displayed locally.

### 10.3. Tracking Which Package/Version Drives Usage

Workflow:

1. Under **Usage → Meters**, inspect **Packages Storage** and **Packages Network** separately, noting the measurement period.
2. From **Workspace/Project/Repository → Packages**, identify large packages, high version counts, or unowned packages.
3. Review **package type, linked repository, version, publish time, and source pipeline** if available.
4. Correlate authorized registry client/CDN/runner logs to spot repetitive pull workloads.
5. Verify image labels, digests, and package versions currently deployed in production.
6. Mark **retain** on versions actively deployed or required for rollback.
7. Propose per-package-type retention and cleanup; **never delete all old versions** solely due to high count.
8. Re-check usage meters and install/pull health after changes.

### 10.4. Permissions to Delete Packages/Versions

Per Bitbucket Packages documentation:
- **Repository Read** can typically consume corresponding private packages per permissions.
- **Repository Write** can publish and **delete package versions**.
- **Repository Admin** can create package entries and **delete entire packages**.
- Switching a package to **Internal** grants broader workspace-member read access depending on settings, without granting publish rights.

Deleting a **package version** can break future `npm install`/`mvn dependency:get`/`docker pull` runs pinned to that version. Verify dependency lockfiles, image digests, and deployment manifests before deleting.

## 11. Packages Cleanup Workflow and the 30-Day Post-Repo-Deletion Risk

### 11.1. Retaining the Right Versions

A retention policy should classify:

| Version Category | Example | Decision |
| --- | --- | --- |
| Active production | `api-service:1.4.0@sha256:...` | Retain |
| Approved rollback version | `1.3.9` | Retain per policy |
| Signed/audited release | `v1.3.0`, matching Maven package | Retain per compliance |
| Old nightly snapshots | `snapshot-2026-09-14` | Eligible for deletion after retention |
| Closed PR preview images | `pr-142-abc123` | Eligible for deletion once unreferenced |
| Image tagged only `latest` | Mutable alias, unclear digest | Verify digest first; do not delete by tag name alone |

Pruning unused versions reduces storage, but you must verify pipelines/deployments no longer reference that **digest/package version**.

### 11.2. Deleting a Repository Does Not Immediately Stop Packages Charges

Atlassian documentation emphasizes:
- When **deleting a repository**, linked packages may become **inaccessible** yet remain in the system for **up to 30 days**, and **may still incur storage charges** during that period.
- To avoid unnecessary charges, consider **deleting packages before deleting the repository** following an approved workflow.
- When **deleting a workspace**, packages may remain on the system for up to 30 days, though docs note storage is not billed during that corresponding window.

These actions may be **irreversible in ways users do not expect**. Never delete a repo/workspace as a trick to cut bills. Always verify backups, permissions, deletion authorization, and all downstream consumers first.

### 11.3. Do Not Confuse Docker Tags with OCI Digests

`api-service:latest` is a mutable tag that can point to a new digest, whereas `api-service@sha256:...` uniquely identifies content. Cleanup procedures must verify deployed image digests, multiple tags sharing underlying layers, and immutable tag policies. Deleting a tag may not free all expected storage if layers are shared across multiple versions.

## 12. Distinguishing Quota, Usage, Overage, and Cost

### 12.1. Basic Governance Formulas

```text
Remaining allowance = Included / prepaid allowance - Period usage

Projected period usage ≈ (Usage to date / elapsed days)
                         × days in billing cycle

Potential overage = max(0, Projected usage - Allowance)
```

These formulas are an **internal estimation model**, not a replacement for rounding rules, prepaid pack deductions, or Atlassian charts. Also distinguish:

- **Build Minutes and Packages Network:** suitable for rate-based forecasting over the cycle.
- **Git LFS and Packages Storage:** measure **standing stored volume**; forecast from new data/versions and cleanup plans rather than linear time extrapolation when workloads are uneven.
- **Pay-as-you-go:** exceeding allowance may generate charges in the next billing cycle.
- **Usage limits/notifications:** may be set by admins or triggered under the new billing engine.
- **Prepaid packs:** can alter effective allowances and rates relative to default pricing.
- **Free plan:** never assume automatic ability to purchase overages when blocked.

### 12.2. Build Minutes Forecasting Example

A reference Standard workspace has **2,500 minutes/month**. After day 10 of a 30-day cycle, the meter shows **1,100 minutes**:

```text
Average usage per elapsed day = 1100 / 10 = 110 minutes
Projected total for cycle     = 110 × 30 = 3300 minutes
Projected overage             = 3300 - 2500 = 800 minutes
```

This is a signal to investigate **before the cycle ends**, not a guarantee the bill will be 8 USD: Atlassian may bill overages in 1,000-minute blocks, adjusted for purchased allowances and billing policies. Likewise, do not assume the remaining 20 days will match the first 10 if a major release is upcoming.

### 12.3. Packages Storage and Network Example

Suppose the organization's plan/contract provides allowances:
- Packages Storage: `S_allow` GB.
- Packages Network: `N_allow` GB per cycle.

After measuring:
- Current storage `S_used` GB.
- Network egress this month `N_used` GB.

```text
Storage overage estimate = max(0, S_used - S_allow) GB
Network overage estimate = max(0, N_used - N_allow) GB

Do not use UI package/version counts as the sole proxy for S_used.
Do not use image push counts as a proxy for N_used.
```

Reconcile against official meter numbers and measurement timestamps, especially after storage garbage collection following version deletion or registry layer deduplication.

## 13. Designing Internal Alerts and Periodic Reporting

### 13.1. Sample Recommended Thresholds (Not Bitbucket Defaults)

Teams can define their own tiers, for example:

| Tracking Level | Illustrative Condition | Action |
| --- | --- | --- |
| **Monitor** | ≥ 70% allowance | Notify owner, compare burn rate against previous cycle |
| **Warning** | ≥ 85% allowance or forecast > 100% | Investigate top repos/packages/runners, prepare optimization plan |
| **Critical** | ≥ 95% allowance or pushes/builds begin failing | Escalate to workspace/billing admin, prioritize CI continuity and data safety |
| **Over Allowance** | Meter > 100% or usage cap hit | Review overages, packs, pay-as-you-go, and policy; do not alter billing unilaterally |

**These are team-designed operational thresholds**, not fixed Bitbucket built-in alerts. Atlassian Administration offers limit notifications/usage controls depending on the billing engine; if additional automation is required, verify a supported integration before promising an unverified alerting API.

### 13.2. Suitable Audit Cadence

- **Weekly:** Build Minutes per repo, rerun/flaky job counts, and spikes.
- **Biweekly:** New large Git LFS objects, file type changes, repos nearing thresholds.
- **Weekly or post-release:** Packages Storage and version/image digest counts.
- **Monthly:** Packages Network, pull/install forecasts, runner TCO.
- **Before billing close & major releases:** Snapshot meters, remaining allowance, on-call owner, and overage policy.
- **Post-incident:** Root cause, preventive actions, adjusted permissions/quotas, and verification evidence.

Detailed automated exports of every meter may not exist across all plans/tenants. For external dashboards, verify authorized APIs and official export paths; never build scrapers or read high-privilege billing screens as a default workaround.

### 13.3. Sample Governance Table

| Field | Meaning |
| --- | --- |
| Snapshot date | Timestamp with timezone |
| Organization / workspace | Measured usage source |
| Billing cycle | Start/end dates |
| Meter | Build Minutes / LFS / Packages Storage / Network |
| Plan and allowance | Value from billing, not guessed |
| Current usage | Official UI reading |
| % used | Usage / Allowance × 100 |
| Forecast | Primarily for flow meters, factoring planned releases |
| Top contributors | Authorized repos, steps, or packages |
| Period-over-period delta | Absolute value and % |
| Owner | Accountable person for action |
| Risk | Pipeline block, LFS push reject, install fail, bill spike |
| Recommendation | Verified optimization |
| Outcome and evidence | Screen/run URLs, change record |

## 14. Handling Spikes Without Disrupting the Team

### 14.1. Pipelines Runbook

If build minutes spike:

1. Identify the meter and billing cycle, avoiding confusion between weekly and monthly views.
2. Pull per-repo usage and identify top contributors.
3. Inspect run/step history, durations, and **size multipliers**.
4. Check for overlapping commit/PR triggers or overly frequent schedules.
5. Inspect reruns, flaky tests, cache misses, dependency downloads, and hung jobs.
6. Propose `bitbucket-pipelines.yml` edits via PR, never pushing straight to a protected main branch.
7. Run tests and compare minutes/quality on identical workloads.
8. Keep mandatory merge checks/security checks enabled; monitor post-merge.
9. If quota exhaustion threatens a release, notify the billing admin to assess allowances/usage packs per policy.

### 14.2. Git LFS Runbook

If LFS storage nears capacity or pushes are rejected:

1. Check Usage/Meters and workspace Git LFS to pinpoint volume and affected repos.
2. Inspect Git LFS object sizes and asset history.
3. Distinguish legitimate new design files from build artifacts accidentally tracked in LFS.
4. Avoid deleting objects referenced by active branches/tags/releases.
5. If reduction is required, evaluate migrating to object storage/registries, back up, and preserve checkout integrity.
6. Only authorized admins perform approved deletions; test in a lab and verify.
7. If safe deletion isn't possible, evaluate raising allowances/billing via the formal process.
8. Document data provenance: SHAs/LFS object IDs, dependent refs, and owners.

### 14.3. Packages Storage/Network Runbook

If Packages Storage spikes:
- Locate unused packages/versions, PR preview builds, and nightly snapshots.
- Verify image digests and dependency consumers.
- Apply owner-approved retention, backups, and official UI/documented deletion procedures.
- Never delete versions active in production deployments, releases, or active lockfiles.

If Packages Network spikes:
- Identify services/runners repeatedly calling `docker pull`/`npm install`/`mvn dependency:resolve`.
- Verify caches actually hit without storing sensitive credentials.
- Avoid re-pulling large images across steps/regions where valid caching applies.
- Evaluate appropriate geographic mirrors/registries without violating policy.
- Re-measure the **network egress meter** post-optimization; cleaning storage alone does not necessarily cut network traffic.

## 15. Distinguishing Common Quota Errors

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Pipelines won't run due to exhausted minutes | Free plan or usage cap / exceeded allowance | Plan/Usage Build Minutes, overage policy |
| Build minutes rose after adding `size: 2x` | Runtime did not drop enough to offset multiplier | Step duration × size across identical workloads |
| Pipeline runs twice per PR commit | `default`/`branches` and `pull-requests` both match | YAML triggers, run history |
| Builds unusually slow | Cache misses, image pulls, flaky tests/network | Step logs, caches, dependency resolution |
| Self-hosted still incurs costs | Other Cloud steps or Premium runner/concurrency fees | Infrastructure invoices and runner feature settings |
| Git LFS push rejected | Workspace LFS over quota or auth/size/network error | Git LFS meter, error text, token |
| LFS file checks out as pointer only | Object deleted or LFS download failed | `git lfs status`, repo LFS object availability |
| Deleting file in Git didn't shrink LFS storage | Remote LFS object still exists | LFS admin view and refs/history |
| Deleting LFS object broke old tag checkout | Git pointer still references deleted binary | Restore from backup or handle refs per plan |
| Git repo exceeds 2/4 GB while LFS has room | Large files committed directly to Git | Repository size vs. LFS meter |
| Packages feature missing | Workspace not Standard/Premium, disabled, or different UI | Plan, workspace Packages settings |
| Packages Storage grows despite few package names | Single package has many versions/layers | Package versions and storage meter |
| Packages Network high while storage flat | Repeated pulls by many users/CI jobs | Network meter and consumer usage |
| Deleting package version causes 404 builds | Consumers still pin deleted version | Dependency manifests/lockfiles, release audit |
| Repo deleted yet Packages charges persist | Linked packages retained up to 30 days per policy | Linked package status, billing cycle |
| User cannot see Usage/Meters | Missing org billing role or UI mid-migration | Billing admin and Workspace settings |
| Plan includes quota yet overages billed | Pay-as-you-go enabled and usage exceeded allowance | Meters, invoices, usage packs, plan |

Never solve every issue by **deleting data**: distinguish **storage capacity, execution minutes, download volume, network errors, credentials, permissions, and pricing changes**. Each root cause requires a different remediation.

## 16. Security, Accountability, and Governance Permissions

### 16.1. Least Privilege

- Developers can modify CI via PRs, but cannot unilaterally alter billing.
- Repository owners can inspect runs and the LFS/packages they manage; deletions require a retention policy.
- Workspace admins coordinate usage allocation across teams.
- Organization/billing admins manage allowances, pay-as-you-go, prepaid packs, and invoices.
- Security/Compliance governs retention of releases, dependency metadata, and auditable records.

**Do not grant Admin just to view charts** if metrics can be shared via approved reports.

### 16.2. Secrets, Private Packages, and Runners

- Never store access tokens, registry passwords, or billing credentials in `bitbucket-pipelines.yml` or artifacts.
- Avoid printing secret environment variables in logs and never store credentials in caches.
- **Internal** packages are readable more broadly across workspace members than repo-scoped packages; choose Private/Internal with risk review.
- Self-hosted runners inside internal networks must restrict host permissions and prevent untrusted PRs from accessing private registries/deploy tokens.
- Version cleanup must consider vulnerability scans, SBOMs, license compliance, and rollback readiness.
- Store redacted billing snapshots; never post invoice/organization IDs in public issues.

### 16.3. Separating “Cost Savings” from “Staying Compliant”

A cost-cutting action is valid only if it **does not break**:
- Mandatory merge checks and CI gates.
- Reproducibility of published releases.
- LFS history/checkout for active branches/tags.
- Dependency resolution for deployed applications.
- Legal, contractual, or security retention obligations.
- Registry access controls and audits.

## 17. Hands-on Exercise: Building a Tracking Sheet and Handling Scenarios

### 17.1. Scenario

The lab team manages three fictional repositories:
- `api-service`: Java Maven, high PR volume.
- `design-assets`: uses Git LFS for `.psd` and `.blend`.
- `ui-kit`: publishes npm packages via Bitbucket Packages.

You may view usage screens provided by an admin, but **must not alter billing, delete real LFS objects, or delete real package versions**. Use the simulated figures below for analysis practice.

### 17.2. Simulated Figures

| Meter | Simulated Allowance | Observed Usage | Notes |
| --- | ---: | ---: | --- |
| Build Minutes | 2,500 min/cycle | 2,050 min | 30-day cycle, 7 days left |
| Git LFS | 5 GB | 4.4 GB | `design-assets` grew recently |
| Packages Storage | 8 GB | 6.5 GB | **Fictional** value, not actual Standard quota |
| Packages Network | 40 GB/cycle | 34 GB | **Fictional** value, not actual Standard quota |

### 17.3. Part A — Classification and Calculation

Calculate percentages:
- Build Minutes: `2050 / 2500 = 82%`.
- LFS Storage: `4.4 / 5 = 88%`.
- Packages Storage: `6.5 / 8 = 81.25%`.
- Packages Network: `34 / 40 = 85%`.

Using internal thresholds of `70%` monitor, `85%` warning, `95%` critical, prioritize actions. **LFS** at `88%` and **Packages Network** at `85%` require early inspection; Build Minutes at `82%` could still breach before cycle end if burn rate stays high. **Packages Storage at `81.25%`** also warrants tracking during continuous publishing.

### 17.4. Part B — Pipelines Analysis

Given a simulated pipeline:

| Step | Duration | Size |
| --- | ---: | ---: |
| Maven test | 7 min | 2x |
| Docker package | 5 min | 1x |
| Security scan | 4 min | 1x |

Calculate build minutes per run:

```text
7 × 2 + 5 × 1 + 4 × 1 = 23 billed minutes
```

With 12 runs/day: `12 × 23 = 276 minutes/day`. The next 7 days could add roughly `1,932 minutes`, exceeding the allowance unless addressed. Verify real runs and rerun/trigger causes; **never drop the security scan** to reduce minutes.

### 17.5. Part C — Investigating LFS

1. List the top 5 largest LFS objects using lab data.
2. Identify objects referenced by tags/releases that must be retained.
3. Determine which files should move to LFS or external storage **going forward**.
4. Draft a backup plan, checkout verification, and approval steps before removing old objects.
5. Explain why deleting a file on branch HEAD does not automatically free all LFS storage.

### 17.6. Part D — Investigating Packages

1. List unused old npm/OCI versions using simulated data.
2. Identify applications/lockfiles/deployment manifests pinning versions.
3. Classify as `keep`, `review`, or `candidate for cleanup`.
4. Calculate expected network GB when 50 CI jobs pull a 0.2 GB package: `50 × 0.2 = 10 GB` prior to caching and layer optimizations.
5. Propose download/cache and retention optimizations without causing 404s for consumers.

### 17.7. Outcome Record

```text
Organization / workspace: [lab environment name or anonymized]
Snapshot date & timezone: [YYYY-MM-DD, TZ]
Billing cycle: [start ... end]
Plan: [Free/Standard/Premium, migration status]
Meters:
  Build Minutes: [allowance / usage / % / projected]
  Git LFS: [allowance / GB stored / %]
  Packages Storage: [allowance / GB stored / %]
  Packages Network: [allowance / GB egress / %]
Top contributors: [repo/step/package/downloads]
Anomalies: [duplicate triggers, cache misses, large objects]
Impact: [quota/bill/CI/release]
Proposed actions: [no deletions without approval]
Owner and deadline: [person, date]
Evidence: [usage screens, pipeline runs, package versions]
Post-change measurement: [before/after, confirming builds/tests/checkouts intact]
```

## 18. Self-Check Questions

1. Which Bitbucket Cloud usage meters cover Pipelines, LFS, and Packages?
2. Why must Packages Storage and Packages Network be monitored **separately**?
3. How do actual execution minutes differ from billed build minutes when step size is 2x?
4. If two steps run in parallel, can wall-clock time be less than total billed minutes?
5. Do self-hosted runner builds deduct from Cloud build minutes? Are they completely free of cost?
6. How many included build minutes do Standard and Premium provide per documentation at the time of this lesson?
7. Why is Git LFS Storage not the same as Git repository size?
8. Does deleting an LFS object on the server delete its pointer in Git history?
9. Why does `git lfs ls-files` in a local clone fail to reflect full workspace LFS usage?
10. Which package formats does Bitbucket Packages support, and which plans include this feature?
11. When a package version is deleted, what issue will dependency consumers encounter?
12. Why is version count insufficient to derive exact GB on the invoice?
13. Deleting a repository linked to Packages can still incur storage charges for how long per Atlassian?
14. Why does moving CI to self-hosted runners require calculating TCO?
15. Are the 70/85/95% thresholds in this lesson Bitbucket defaults or example policies?
16. With 10 days left in the month and Build Minutes rising fast, what data should you use to forecast?
17. Why must you never drop merge checks/security scans to save build minutes?
18. Once billing moves to Atlassian Administration, which role and path must be checked?
19. What must be verified before deleting an LFS object or package version?
20. What should be included in a monthly report so administrators can audit costs?

## 19. Completion Checklist

- [ ] I can distinguish Pipelines Build Minutes, Git LFS Storage, Packages Storage, and Packages Network.
- [ ] I understand the different units and calculation models of storage vs. network transfer.
- [ ] I know the reference Build Minutes/LFS allowances for Free/Standard/Premium and how to verify a live plan.
- [ ] I know where to find Usage → Meters in Atlassian Administration and the relevant Workspace settings screens.
- [ ] I can distinguish Included Allowance, overage, pay-as-you-go, usage packs, and billing cycles.
- [ ] I can calculate billed minutes from duration and step size, and understand how parallel/rerun steps add to total usage.
- [ ] I know how to pinpoint repositories/steps driving Pipelines spikes without skipping mandatory tests.
- [ ] I understand self-hosted runners do not consume Cloud minutes yet carry their own TCO and operational risks.
- [ ] I know how to inspect Git LFS storage at workspace/repo scope without relying solely on a local clone.
- [ ] I understand LFS pointers can remain in Git history after deleting LFS objects, causing checkout failures.
- [ ] I distinguish Git repo size, Pipelines artifacts, LFS storage, and the Packages registry.
- [ ] I know Packages supports OCI/Maven/npm/NuGet/PyPI and has separate Storage/Network meters.
- [ ] I verify package versions, digests, consumers, and permissions before proposing retention rules.
- [ ] I know deleting a repo with linked packages does not necessarily stop storage charges immediately.
- [ ] I know how to set internal monitoring thresholds, forecast within a cycle, and assign owners.
- [ ] I maintain separate runbooks for Pipelines, LFS, and Packages spikes.
- [ ] I protect secrets, private packages, CI runners, and audit logs during cost optimization.
- [ ] I can complete the exercise using fictional figures without deleting real data.
- [ ] I can compare pre/post-change usage and prove CI/releases still function.
- [ ] I know to consult the billing admin before changing plans, making payments, or enabling overages.

**Conclusion:** Effective Bitbucket Cloud governance is not just “how much space is left”. You must track **four separate meters**, monitor **the exact billing cycle and organization/workspace scope**, analyze **CI minutes, LFS objects, package versions, and package downloads**, and then optimize with evidence. Every change must preserve **PR/merge check policies, release reproducibility, access controls, and retention**. That is how you balance collaboration speed, release reliability, security, and cost.

## Official References

- [Manage your plan and billing — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/)
- [How usage-based pricing works — Atlassian Support](https://support.atlassian.com/subscriptions-and-billing/docs/usage-charges-and-billing/)
- [Limitations of Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/limitations-of-bitbucket-pipelines/)
- [View your pipeline and build duration — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Step options and changeset conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Cache dependencies — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/)
- [Storage policy for Git LFS — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/)
- [Use Git LFS with Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/)
- [Use Git LFS with existing repositories — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-existing-bitbucket-repositories/)
- [Troubleshoot Git LFS in Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-git-lfs-in-bitbucket/)
- [Reduce repository size — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/)
- [Set up and use Packages — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/)
- [Working with the npm registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/)
- [Working with the container registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/)
- [Working with the Maven registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/)
- [Pipeline artifacts, distinct from storage meters — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
