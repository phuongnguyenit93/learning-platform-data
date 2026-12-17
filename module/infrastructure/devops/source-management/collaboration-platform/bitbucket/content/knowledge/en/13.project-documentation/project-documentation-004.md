# Using Integrated Work Tracking When Available

In a Git repository, `README.md` and technical docs explain how the project works, whereas an **issue/work item tracker** helps teams record bugs, feature requests, tasks, and processing statuses. When those two areas are connected, managers can trace from a Jira work item to its related branch, commit, pull request (PR), test results, or deployment; developers can read task context directly inside Bitbucket.

This lesson belongs to the **Project Documentation** chapter of the **COLLABORATION_BITBUCKET** module. It focuses on collaborating in Bitbucket across workspaces, Git repositories, permissions, branches, PRs, and code reviews, while connecting work tracking with merge checks, Bitbucket Pipelines, webhooks, runners, and team security/release workflows.

> **Mandatory Date Notice (December 2026):** **Bitbucket Cloud's legacy built-in Issues tracker was completely removed by Atlassian on August 20, 2026**, including both UI and API. You cannot follow old guides to enable `Issues` or create native issues in Cloud. Today, the official approach is **connecting Jira to Bitbucket** and using the **Jira work items** view inside repositories when configured, or using an external work tracker per team policy. Atlassian stopped allowing new Issues/Wikis to be enabled in April 2026 and ended support for the legacy features on August 20, 2026. Sources: [Atlassian — Announcing sunset of Bitbucket Issues and Wikis](https://community.atlassian.com/forums/discussion/3193882/announcing-sunset-of-bitbucket-issues-and-wikis) and [Bitbucket Cloud changelog](https://developer.atlassian.com/cloud/bitbucket/changelog/).

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **discontinued Bitbucket Cloud Issues**, **integrated Jira work items**, **PR tasks**, and repository documentation files.
2. Determine whether the current environment supports viewing/managing work items via Bitbucket instead of assuming every repository has an Issues tab.
3. Describe how administrators link a **Bitbucket Cloud workspace ↔ Jira Cloud site** and verify permissions.
4. Use **Jira work items** inside the repository UI to search, filter, read, and track work.
5. Create a Jira work item from a **PR comment** when account permissions and integration support it.
6. Link issue keys across **branches, commits, and PRs**, and track Development panel details, CI/builds, and workflow status.
7. Explain differences on **Bitbucket Data Center**, where work lists appear via Jira integration rather than the retired Cloud tracker.
8. Handle cases lacking Jira integration or old docs mentioning Bitbucket Issues, and establish safe alternative tracking conventions.

## 2. Understanding "Integrated Work Tracking" Correctly

Before acting, identify which type of data you are looking at:

| Type | Where does it live? | Purpose | Status as of 12/2026 |
| --- | --- | --- | --- |
| **Bitbucket Cloud native Issues** | Legacy `Issues` tab in repository | Simple repo-scoped tracker: bugs, requests, milestones, components | **Removed since Aug 20, 2026**; no UI/API remains |
| **Jira work items in Bitbucket Cloud** | `Jira work items` tab when workspace is connected to Jira Cloud and visibility is enabled | View/search work items, link code, navigate to Jira | **Supported when connected** |
| **Jira issues/work items in Data Center** | Bitbucket Data Center `Your work`, issue key links, and detail dialogs per config | View assigned Jira work, link branches/commits/PRs | **Depends on Jira integration and permissions/license** |
| **Pull request tasks** | PR reviews in Bitbucket | Fixes required **during review of a single PR** | Does not replace Jira backlogs/tickets |
| **Docs in Git** | `README.md`, `docs/`, Markdown, and ADRs | Explain requirements, designs, operational guides | Has no native workflow, assignee, or issue status |
| **Other external tools** | Organization-selected tracker | Backlog/tickets independent of Jira | Needs separate integration to view from Bitbucket |

**Do not call a Jira work item a "Bitbucket native issue."** Jira owns work item data, workflows, permissions, and history; Bitbucket **surfaces/links** that information to give coders context.

For example, the **Create Jira work item** button on a PR comment does not revive the removed Bitbucket Cloud Issues tracker: it **creates a work item inside a chosen Jira site/space**, provided the user holds Jira permissions.

### Four Questions to Determine Availability

1. Is the project using **Bitbucket Cloud** or **Bitbucket Data Center**?
2. Does the workspace/repository have a **connected Jira Cloud/Jira Data Center** or an external tracker?
3. Does the account have permission to **read Jira work items**, **create work items**, **transition statuses**, or only read Git?
4. Does the repository show a **Jira work items** tab or issue key links? If the tab is missing, it might **simply have its display toggled off** or lack a connection; do not jump to assuming the feature is gone.

## 3. Timeline of Bitbucket Cloud Issues Changes

**April 2026:** Atlassian stopped allowing newly enabling native **Issues** and **Wikis** on repositories not already using them.

**August 20, 2026:** Atlassian announced **removal of the native Issue tracker and Wiki from Bitbucket Cloud**; users can no longer access either feature via **UI or API**. Corresponding API endpoints were removed per the Bitbucket Cloud changelog.

**December 2026 (current timeframe):** use **Jira/Confluence** or other approved tracking and documentation tools. Support pages with legacy titles such as "Create a work item in Bitbucket Cloud," "Issue tracker," "Enable issues," or "Wiki" may still show up in search engines or doc sidebars, but **they are not proof that legacy actions still work**.

### How to Proceed Based on Current Data State

| Situation you face | What can you do in 12/2026? | What NOT to do |
| --- | --- | --- |
| New repository needs bug/task tracking | Set up Jira work items via Jira integration, or an organization-approved tracker | Look for an enable native `Issues` button in Bitbucket Cloud |
| Team **exported Issues before Aug 20, 2026** | Inventory the export, check formats/attachments, follow Jira import/migration procedures | Assume legacy exports auto-sync with Jira |
| Previously migrated Issues to Jira | Verify issue ID mappings, owners, statuses, comments, and Git links | Recreate duplicate tickets |
| No export exists, only legacy issue URLs remain | Contact admins/Atlassian Support to ask about specific recovery possibilities; check separate backups if any | Promise old data is recoverable or keep calling removed APIs |
| Internal docs contain Bitbucket `/issues/123` links | Identify original docs and Jira mappings if migrated; update links via doc workflow | Guess and bulk-rewrite URLs |

Atlassian previously recommended **exporting native Issues or migrating to Jira before the August 2026 cutoff**. This is **not** a live export path still available after feature removal. For data recovery, only authorized administrators and the vendor can verify what is actually possible.

## 4. Jira – Bitbucket Integration Architecture

In the current model, **Jira holds the source of truth for work items**, while Bitbucket holds the source of truth for **Git code, PRs, and CI/CD**.

~~~mermaid
flowchart TD
    J["Jira Cloud: work items, assignee, status, backlog"] --> L["Jira ↔ Bitbucket Cloud Integration"]
    L --> T["Jira work items tab in repository"]
    L --> D["Development panel in Jira"]
    G["Bitbucket: branch, commit, PR"] --> L
    P["Bitbucket Pipelines / build / deploy"] --> L
    T --> A["Developer views ticket, creates branch and PR"]
    D --> M["PM/QA tracks code and progress"]
~~~

Linkage example:

~~~text
Jira site      : commerce-example.atlassian.net
Jira space     : PAY
Work item      : PAY-241 - Handle expired coupon
Bitbucket      : workspace commerce / repository checkout-api
Source branch  : feature/PAY-241-coupon-expiry
Commit message : PAY-241 feat: validate expiry of coupon
PR title       : PAY-241: handle expired discount coupon
~~~

When configured properly, Jira can display **branches, commits, pull requests, builds, and deployments** tied to `PAY-241`; Bitbucket can surface links and work item details wherever the issue key appears.

### Boundaries of Responsibility

- **Jira:** ticket creation, work item type, summary, description, assignee, priority, sprint, workflow, status, and permissions.
- **Bitbucket:** repository management, commits, branches, PRs, reviewers, merge checks, and pipeline execution.
- **Integration:** correlates development data using the **Jira issue key** together with site/repository permissions.
- **Jira Automation/Smart Commits:** can transition statuses or trigger actions when explicitly configured; **simply putting an issue key in a commit does not guarantee status transitions**.

Never treat Jira status "Done" as proof that merge checks passed, and never treat a merged PR as proof QA/release sign-off occurred unless the workflow includes an explicit verification step.

## 5. Connecting a Bitbucket Cloud Workspace to Jira Cloud

### 5.1. Prerequisites

- A Bitbucket Cloud workspace holding the repositories to link.
- A corresponding Jira Cloud site and space/project.
- The person setting it up has **workspace admin permission in Bitbucket** and appropriate Jira permissions; Atlassian recommends **Jira admin** when managing connections.
- OAuth/Grant access approvals must comply with organizational security policy.
- Regular users only need permissions to **view work items and repositories**; they **do not need admin rights** just to read tasks.

### 5.2. Official Configuration Steps (Administrator Role)

1. In Bitbucket Cloud, select the right **workspace**.
2. At the top of the workspace, open **Settings → Workspace settings**.
3. Under **Atlassian integrations**, select **Jira**.
4. Choose the **Jira Cloud site** to link and click **Connect**.
5. Follow Atlassian's prompts to **Grant access** for Jira to access the Bitbucket workspace.
6. **Grant access** for Bitbucket to access the Jira site.
7. Decide whether to enable **automatic repository synchronization** and **Smart Commits** per policy.
8. Click **OK** and verify connection status.
9. In Jira, admins can open **Settings → Products/Apps → DVCS accounts** to confirm the workspace and repositories are recognized.

Jira Cloud menu paths can vary between newer and older UI experiences. Use only **admin accounts** to modify links; individual employees should not spin up parallel OAuth connections when admins already manage the integration.

### 5.3. Connecting Does Not Grant Blanket Permissions

A private repository can be linked to Jira, yet users lacking repo read permission **cannot read private code automatically**. Likewise, someone with read access in Bitbucket **cannot automatically read every Jira ticket**, especially tickets under issue security schemes, restricted projects, or sensitive data rules.

Administrators should verify:

- **Account/site:** exact Jira site, avoiding mixing test and production environments.
- **Repository scope:** exact workspace/repositories synced.
- **Jira permissions:** Browse/View, Create work items, Edit, Transition, Assign as needed.
- **Bitbucket permissions:** Read/Write/Merge by role, never over-provisioning just to view a backlog.
- **Connection path:** OAuth, app configuration, security rules, and any webhooks/integrations.

## 6. Opening and Using the Jira Work Items Tab in Cloud Repositories

Once connected to Jira Cloud, Atlassian documents that **Jira work items** appears in the left sidebar of a Bitbucket Cloud repository.

### 6.1. Viewing and Filtering Lists

1. Open **Bitbucket Cloud → workspace → repository**.
2. In the sidebar, choose **Jira work items**.
3. Select the corresponding Jira **site/space/project** if multiple sites/spaces are linked.
4. Use **Search** or filters for **site, space, and status** to locate target work items.
5. Open an item to view accessible Jira details and follow the link to the canonical Jira page.
6. Before coding, inspect **summary, description, acceptance criteria, priority, assignee, and status** at the Jira source.

The list displays only work items belonging to Jira spaces considered **relevant** or **manually linked** to the repository. If the list is empty, check linkage configuration before concluding no work items exist.

### 6.2. When Is a Jira Space Linked Automatically?

Atlassian explains that a Jira space can be treated as relevant when an **issue key from that space appears in a commit message or pull request** of the repository. Example:

~~~text
PAY-241 feat: validate coupon expiry
~~~

or PR:

~~~text
PAY-241: add expired coupon handling
~~~

Once Git data syncs, the work item key can become clickable and the corresponding Jira space appears in the tab. Including keys in **every branch, commit, and PR** provides cross-tool traceability, though a key alone never creates a new Jira work item if the ticket does not yet exist.

### 6.3. Manually Linking a Jira Space

If a space has not appeared automatically, an administrator can:

1. Inside the repository, open **Jira work items**.
2. Click the **folder icon** at the top corner of the list area.
3. Choose **Manage linked spaces**.
4. Pick the right Jira space from the list and select **Link space**.
5. Return to the **Linked Jira Spaces** filter to verify.

To unlink, reopen **Manage linked spaces** and click **Unlink** on that space. Read-only users should not be expected to adjust link configs; Atlassian describes this as an administrative action.

**Linking/Unlinking a space on a repository does not delete the Jira space or underlying work items.**

### 6.4. When the Jira Work Items Tab Does Not Appear

There are at least three possibilities:

- The Bitbucket workspace is not connected to a Jira Cloud site.
- The **Show Jira work items tab on the repositories navigation** toggle was **turned off** in **Workspace settings → Atlassian integrations → Jira**.
- The current user/setup lacks permissions or capability; the UI may also differ.

Per Atlassian, **turning off the tab** only hides the navigation item; it **does not disconnect Jira ↔ Bitbucket**. Issue key links elsewhere may continue working. Therefore, do not click "Disconnect" on a site just to troubleshoot a hidden tab.

## 7. Creating a Jira Work Item from a Pull Request Comment

This is the way to **track follow-up work discovered during code review** while keeping the canonical ticket in Jira, instead of trying to use the discontinued native Bitbucket Issues.

### 7.1. When Is This Appropriate?

In PR `PAY-241`, a reviewer discovers:

- Missing test coverage for expired coupons.
- Need for safe logging that omits payment data.
- An independent UI bug to schedule into a later sprint backlog.

If the issue is a **blocking review task** that must be fixed **right inside the PR**, create a **PR task**. If it needs an assignee, priority, sprint, cross-repository tracking, or QA handoff, create a **Jira work item**.

### 7.2. Cloud UI Steps

1. Ensure the repository/workspace has a **connected Jira site**.
2. Ensure the account has **see and create** work item permissions in the target Jira space.
3. Open **repository → Pull requests → PR under review**.
4. Write a **comment** describing the bug or open an existing comment.
5. In the comment menu/options, choose **Create Jira work item**.
6. Select **work item type** (e.g., Bug/Task), Jira **site**, and **space/project**.
7. Fill in/verify summary, description, and any required Jira fields shown by the UI, then click **Create**.
8. Confirm the **issue key and title** appear beneath the comment.
9. Open the Jira work item to add **assignee, priority, labels, sprint, acceptance criteria**, or workflow-required fields.

The availability of Create Jira work item in PR comments **depends on "see and create" permissions, active integration, and current UI**. Not all repositories/staff will see this action. Do not confuse it with **Create task** during review; a task follows the review lifecycle, not a Jira Bug lifecycle.

### 7.3. Sample Work Item Content Created from a PR

~~~text
Jira space : PAY
Type       : Bug
Summary    : Expired coupon still applies discount when cache is stale
Description:
  Context: PR #42, commit <REAL_SHA>.
  Steps to reproduce:
    1. Create a coupon with expiresAt in the past.
    2. Populate the coupon in cache.
    3. Send a checkout payment request with that coupon code.
  Actual: system still applies the discount.
  Expected: reject expired coupon and return API contract error.
Acceptance criteria:
  - Unit/integration test reproducing the bug exists.
  - No tokens or sensitive payment data logged.
  - Regression tests pass before merge/release.
Links: PR #42 and relevant file/lines.
~~~

This template must be populated with real facts; never copy sensitive details or production customer data into Jira comments. Even for PR-created issues, check for **duplicates** before creating a ticket in case the bug already exists in the backlog.

## 8. Tracking Work from Branches, Commits, and PRs

### 8.1. Jira Issue Key Formatting Rules

To link code changes:

~~~text
Branch: feature/PAY-241-coupon-expiry
Commit: PAY-241 feat: reject expired coupons
PR: PAY-241: validate coupon expiry before checkout
~~~

Once Jira and Bitbucket sync, the `PAY-241` key enables navigation between the **work item** and **development artifacts**. You do not need Smart Commits configured merely to include issue keys in branch/commit/PR names; Smart Commits is for **triggering actions from commit messages** when enabled separately by an admin.

**Never place tokens, PII, payment secrets, or customer content in branch names, commit messages, or PR titles**, as these show up in Git history, webhook events, CI logs, and Jira links.

### 8.2. Git CLI Example from a Work Item

Inside an authorized clone with branch `main` and remote `origin`:

~~~bash
# Verify right repo and check for uncommitted changes
git remote -v
git status --short --branch

# Fetch latest remote data
git fetch origin

# Create a new branch from remote main
git switch -c feature/PAY-241-coupon-expiry origin/main

# Edit real files in your editor before staging/committing
git status --short
git add src/discount.ts tests/discount.test.ts
git diff --cached
git commit -m "PAY-241 feat: reject expired coupons"

# Push branch to Bitbucket so integration recognizes it
git push -u origin feature/PAY-241-coupon-expiry
~~~

Paths are illustrative only; `git add` requires the files to exist. Do not rerun `git switch -c` if the branch already exists; check `git branch -a` and switch to the existing branch.

`git commit`/`git push` does not create a new Jira ticket. Ticket `PAY-241` must already exist in the right Jira site/space with sync permissions active.

### 8.3. Verifying Development Links

**On Bitbucket:**

1. Open **Branches** or **Commits**, select the branch/commit carrying `PAY-241`.
2. Verify the issue key renders as a link.
3. Open the PR and inspect the title, description, diff, and linked Jira work items panel if present in the UI.

**On Jira:**

1. Open `PAY-241`.
2. Check the **Development** area: branches, commits, PRs, and builds/deployments if integrated.
3. Verify exact repository, commit SHA, and PR source/destination—do not rely only on counts.
4. If empty, check sync latency, the **View development tools** permission, and connection health.

### 8.4. Distinguishing Linked Items from Completed Work

| Signal | What you CAN conclude | What you CANNOT conclude |
| --- | --- | --- |
| Issue key in commit | Commit references the work item | Work is Done |
| Jira Development shows PR | PR is linked to the work item | PR is Approved/Merged |
| PR has one approval | One reviewer approved | Merge checks passed |
| Pipelines build succeeded | That job passed on that SHA | All requirements/QA are satisfied |
| PR is merged | Changes integrated into destination branch | Deployed to production |
| Jira status = Done | Work item transitioned | Automatically proves branch/PR/build passed |

**Integrated work tracking gives visibility into development traces**; it never replaces quality verification or merge authorization.

## 9. Transitioning Jira Work Items During a PR Merge

Bitbucket Cloud supports the **Transition Jira work items during a pull request merge** option when Jira is connected. This ties workflow transitions to merge time, unlike pushing commits with Smart Commits.

### How to Use When Supported

1. Open a PR linked to at least one Jira work item key.
2. Verify reviewer approvals, unresolved tasks, Pipelines/builds, and merge checks.
3. Once eligible, an authorized user clicks **Merge**.
4. In the merge dialog, if related Jira work items appear, select the work item and valid **workflow transition** to run.
5. Review selections and confirm **Merge**.
6. Verify the PR actually becomes **Merged** and Jira **History/Status** records the expected transition.

**Limitations:** the UI offers only **transitions** permitted by the workflow, not arbitrary destination status names. Atlassian notes that transitions requiring **screen fields to be filled** are not supported during this merge action. If required fields exist, transition directly in Jira or via official automation.

Do not transition Jira straight to **Done** if your team separates **merge, release, deployment, and QA acceptance**. Transitioning to **Ready for QA** or **In Review** is safer when workflows and policies align.

## 10. Connecting Work with Bitbucket Pipelines and Deployments

Jira–Bitbucket integration can display **build/deployment information** from Bitbucket Pipelines inside Jira work items to support progress and release tracking.

### 10.1. Example PR Validation Pipeline

Suppose a Node.js repository has `package-lock.json` and an `npm test` script:

~~~yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: Validate pull request
          script:
            - npm ci
            - npm test
~~~

This is an **illustrative example** requiring Pipelines enabled and matching project configuration. A green pipeline on a commit does not transition Jira status or authorize merging if **branch restrictions, reviewer change requests, or merge checks** remain unsatisfied.

### 10.2. Roles of Runners, Webhooks, and External CI

- **Self-hosted runner:** executes configured Pipelines steps; a runner is not a Jira tracker and does not decide when tickets are Done.
- **Webhook:** sends push/PR/build events to external systems; not identical to Jira work item data sync.
- **Jenkins/Bamboo:** can report build statuses and integrate when configured properly. Always check builds against the PR's **commit SHA**.
- **Jira Automation:** can transition statuses on PR merged, branch created, or build/deploy events; rules must be guarded against duplicate or conflicting transitions.

**Never grant production tokens to every PR test job just to update a tracker.** API permissions, secrets, and deployment environments must follow least privilege.

## 11. When Can You Create a Jira Work Item Directly from Test Results?

Atlassian also provides instructions for **Create Jira work items directly from a test** for repositories with the **Tests** UI enabled:

1. The Bitbucket workspace must be connected to at least one Jira site.
2. The user needs permission to create work items in the target Jira space.
3. Inside the repository, select **Tests** (when available on your workspace/plan).
4. Open the **Actions (…) → Create Jira work item** menu, or open a specific test and choose the corresponding action.
5. Fill in type, description, priority, and required Jira fields; click **Create**.
6. Verify the new work item links back to the test result; use the link back to Jira to track it.

**Do not assume every Cloud repository has the Tests tab**: availability depends on Pipelines feature rollout and plan at the time of use. If absent, creating a Jira ticket directly on the Jira site remains completely valid.

## 12. Bitbucket Data Center: Viewing Jira Work When Integrated

**Bitbucket Data Center** is a different product from Cloud, deployed as an organization-managed instance/project/repository. Atlassian Data Center docs describe **Jira integration**, not bringing back the retired Cloud native Issues.

### 12.1. Typical Features When Data Center Connects to Jira

- On Bitbucket Data Center's **Your work** page, you can see **Jira issues assigned to you** (subject to connection, permissions, and Data Center licensing).
- Open an issue key to inspect Jira details and optionally create a branch from the item.
- Keys placed in **branches, commits, and PRs** render as links to Jira.
- Jira issues show corresponding development data: commits, branches, PRs, and more.
- Admins can enable the **commit checker for Jira issues** to require commit messages to contain valid issue keys.

### 12.2. Setup and Usage

1. Admins link Bitbucket Data Center to Jira (Data Center/Cloud) following **Application Links/OAuth** guides for the instance version.
2. Users log into Bitbucket Data Center and open **Your work**.
3. If Jira issues appear, filter/select assigned items, view details, or create a branch from the action menu.
4. In a repository, open a commit/PR containing a key such as `PAY-241` and click the link to view the Jira issue.
5. If Your work shows no Jira issues, verify connection, licensing, user permissions, and version—never copy Cloud UI navigation paths verbatim.

Some capabilities require a **Data Center license** per Atlassian documentation. Jira still owns the work item; seeing it in Bitbucket does not grant permission to edit or transition the ticket.

### 12.3. Quick Comparison

| Aspect | Bitbucket Cloud 12/2026 | Bitbucket Data Center |
| --- | --- | --- |
| Bitbucket native issue tracker | **UI and API removed** | Do not infer from legacy Cloud docs; prefer Jira integration |
| Issue list in Bitbucket UI | **Jira work items** when Cloud workspace links Jira | **Your work → assigned Jira issues** when integration/version supports it |
| Key linkage with code | Branch, commit, PR title | Branch, commit, PR |
| Create Jira issue from PR comment | Available in Cloud with permissions | Verify feature per instance version/integration |
| Connection administration | Workspace settings → Atlassian integrations → Jira | Application Links/OAuth and instance config |
| API to create/edit issues | **Jira REST API**, not the removed Bitbucket Issues API | **Jira API** per version/site and permissions |

## 13. If Jira Is Absent or Integration Features Are Invisible

Not every organization using Bitbucket uses Jira. This lesson is titled "**when available**" precisely to provide **fallback options**, rather than forcing users to enable a non-existent feature.

### Option A — Organization Uses Another Tracker

For example, Azure Boards, Linear, YouTrack, or an internal service:

- Use the organization-approved system as the **ticket source of truth**.
- Enforce **issue IDs** in branch names, commits, and PRs (e.g., `TASK-412`), along with full links in PR descriptions.
- If automated sync is needed, use official secured integrations/webhooks/APIs.
- Do not assume Bitbucket automatically turns arbitrary third-party IDs into Jira smart links.
- Check separate tracker and Bitbucket permissions before posting private URLs in docs.

### Option B — Small Team Without a Tracker Yet

Start with a **clearly owned backlog table**, for instance inside an approved project tool. A version-controlled `TODO.md` or task list can look like:

~~~markdown
| ID | Title | Owner | Priority | Status | PR Link |
| --- | --- | --- | --- | --- | --- |
| TASK-001 | Add coupon validation | Dev A | High | In Progress | PR #42 |
| TASK-002 | Write integration tests | Dev B | Medium | To Do | - |
~~~

This is **not an integrated tracker**: it lacks per-item access control, comment threads, workflow history, SLAs, and development info sync. As team size or traceability needs grow, adopt Jira or a proper tracker.

### Option C — Want to Use Jira but Lack Permissions

Regular users can:

1. Contact **workspace admin/Jira admin** to ask whether a Jira site is already connected.
2. Specify the repository, Jira space, and need (view-only, create tickets, transition, CI integration).
3. Request **least-privilege** access rather than Admin access.
4. While unconnected, put **issue URLs/Jira keys** in PR descriptions per policy and keep running reviews/CI normally.
5. Once connected, verify Development sync rather than recreating existing tickets.

## 14. Writing Project Docs Without Depending on Removed Features

Since this belongs to **Project Documentation**, trackers and docs should complement each other. `README.md` and `docs/CONTRIBUTING.md` can explain where to report bugs and the ticket → branch → PR → review → merge flow. Do not leave stale instructions like "Click the Issues tab in Bitbucket Cloud" as if still valid in 2026.

### Sample "Bug Reporting and Work Tracking" Section for README

~~~markdown
## Bug Reports and Feature Requests

The team tracks work in Jira space PAY.
Do not create issues in Bitbucket Cloud's legacy Issues tab, as the feature has been discontinued.

1. Search for duplicate tickets in Jira before creating a new one.
2. For new bugs, pick Bug and record steps to reproduce,
   expected/actual results, environment, and secret-free evidence.
3. Include the Jira key in branch names, commits, and pull request titles.
4. PRs must pass code review, CI, and repository merge checks.
5. Transition tickets to Done only per approved QA/release workflow.

Branch pattern: feature/PAY-241-coupon-expiry
Commit pattern: PAY-241 feat: reject expired coupon
~~~

**This is a learning template only; do not paste into a real README without authorization.** Project owners may choose a system other than Jira, updating links and labels to match reality.

### Documentation Rules When Migrating from Bitbucket Issues

If docs previously pointed to `https://bitbucket.org/<workspace>/<repo>/issues/<id>`:

1. Inventory **affected links** in docs you own.
2. Look up the **old issue ID → Jira issue key** mapping from verified migration/export tables.
3. Rewrite to Jira URLs only when the mapping is trustworthy.
4. For links with no preserved data, label them "historical link unavailable" for owner verification.
5. Check Jira ticket view permissions; updating the URL does not solve access rights.
6. Retain migration logs per change-management policy; do not fabricate duplicate tickets purely from old link titles.

Do not call the Bitbucket native Issues REST API to perform new migrations after Aug 20, 2026: Atlassian removed those endpoints.

## 15. Security, Access Control, and Data Accuracy

### 15.1. Following Least Privilege

| Role | Bitbucket | Jira | Should restrict |
| --- | --- | --- | --- |
| Doc/code reader | Read repo if private | Browse/View related work | Do not auto-grant Write/Admin |
| Developer | Write feature branches per permission, open PRs | View/update assigned issues | Do not allow direct merge to main |
| Reviewer | View PR/approve per product | View ticket, acceptance criteria | Do not use Jira Admin rights just to comment on code |
| QA | View PRs/builds and relevant artifacts | File Bugs, update test status | Never expose customer data in tickets |
| Jira/Bitbucket admin | Configure integrations and permissions | Manage Jira site, permission schemes | Authorized administrators only |
| CI bot | Scoped permissions for pipeline/status | Integration if approved | Never pass production tokens into untrusted PRs |

**Never assume seeing an issue key in a commit grants permission to read the full Jira work item.** Links may be visible while ticket contents remain protected by permissions.

### 15.2. Minimizing Sensitive Data Exposure

- Never put passwords, tokens, secrets, customer data, or sensitive internal details in issue titles, branch names, commit messages, or PR comments.
- For Bugs, use **anonymized/masked** data, sanitized logs, and properly permissioned attachments.
- Avoid configuring Jira/Bitbucket webhooks to blast unfiltered payloads into public chat channels.
- For CI builds and deployments, attach only necessary links/metadata; never pass credentials in work item description fields.
- If a secret enters Git history, rotate/revoke per procedure; deleting it in a later commit is insufficient protection.

### 15.3. Never Auto-Sync Tickets from Ambiguous Signals

A bot spotting `PAY-241` in a PR title should not automatically:

- Mark the Jira item **Done** as soon as the PR opens.
- Grant approval on behalf of a human reviewer.
- Merge a PR when Pipelines fail.
- Deploy to production simply because issue status changed.

All automation requires explicit triggers, permissions, verification conditions, and deduplication. When using webhooks, query current state via API before critical actions rather than trusting delayed or stale notifications.

## 16. Hands-On Exercise: Filing a Bug from Code Review and Tracing to Jira

**Simulated scenario:** Team `commerce` owns private repository `checkout-api` on Bitbucket Cloud. The workspace is connected to a Jira Cloud site containing space `PAY`; the team enabled the **Jira work items** tab. PR `#42` fixes expired coupons, but a reviewer spots another issue involving caching.

### Step A — Search Before Creating

1. Inside the repository, open **Jira work items**.
2. Pick the right Jira site/space `PAY` and filter by **status**.
3. Search for "coupon cache," "expired coupon," or related keys.
4. If an equivalent Bug already exists, **link/reference the existing ticket** instead of creating a duplicate.
5. If none exists, proceed to Step B.

### Step B — Create Work Item from PR Comment

1. Open PR `#42` and read the diff around caching.
2. Leave a comment:

~~~text
When a coupon expires before the cache refreshes, the API still applies the discount.
We need a regression test and a clear invalidation strategy.
~~~

3. Select **Create Jira work item** from the comment (if supported).
4. Choose **Bug**, Jira space `PAY`, and fill summary/steps/expected/actual.
5. Confirm Jira generates a new key, e.g., `PAY-318` (illustrative only).
6. Open `PAY-318` and set assignee, priority, and acceptance criteria.

### Step C — Link Code to the New Ticket

The assignee creates a new branch from the team-approved base:

~~~bash
git fetch origin
git switch -c bugfix/PAY-318-coupon-cache origin/main

# Fix code and write tests in the real repo
git status --short
git add src/discount.ts tests/discount.test.ts
git diff --cached
git commit -m "PAY-318 fix: invalidate expired coupon cache"
git push -u origin bugfix/PAY-318-coupon-cache
~~~

Then open PR `PAY-318: evict expired coupons from cache` targeting `main`. Reviewers inspect the diff and Bitbucket Pipelines; authorized mergers verify merge checks.

### Step D — Verify from Jira

Open `PAY-318` in Jira:

| Item to verify | Expected result |
| --- | --- |
| Summary and description | Bug clearly states expected/actual |
| Assignee | Assigned to the right developer |
| Development → branch | `bugfix/PAY-318-coupon-cache` |
| Development → commit | Commit SHA carrying the key |
| Development → PR | New PR targeting `main` |
| Builds/Deployment | Status shown when Pipelines/integration supported |
| Workflow | Intentional status transitions; never auto-Done before QA |

**Pass criterion:** the learner establishes that **Jira is the work-item data source**, Bitbucket is the Git/PR source, and does not try to enable native Issues. No live action on a real repository is required to prove the lesson if you lack permissions.

## 17. Diagnosing When Integrated Tracking Cannot Be Used

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Old doc says open `Issues` tab, but it is missing | **Bitbucket Cloud native Issues removed Aug 20, 2026** | Use Jira or new tracker; update stale docs |
| Bitbucket Cloud `/issues` API fails | Native Issues endpoints removed | Do not build new integrations on old API; use Jira API per permissions |
| Cannot see `Jira work items` | Jira not connected or tab visibility toggle off | Check Workspace settings → Jira, ask admin |
| Jira tab exists but list is empty | No relevant spaces, not manually linked, key unsynced, or wrong filter | Check linked spaces, site/space/status filters, and sync |
| Needed Jira space missing | Repository not linked to space | Admin runs **Manage linked spaces → Link space** |
| Issue key in commit does not turn into link | Wrong key, missing integration, repo unsynced, or missing permissions | Verify Jira issue, connection, and sync delay |
| Key link opens Jira but item cannot be viewed | Restrictive Jira permission/security scheme | Ask Jira admin to check Browse/View and issue security |
| Can read PR but do not see Create Jira work item | Missing connection, missing create permission, or UI unavailable | Check "see and create" permissions; use Jira UI directly |
| Creating work item from PR comment fails | Jira requires mandatory fields, wrong site/space, or insufficient rights | Open Jira directly, fill required fields, and link the PR |
| Jira Development misses branch/PR | Wrong issue key, unpushed, sync lag, or missing View development tools | Check Git SHA, connection, permissions, and admin refresh |
| Jira status does not change on PR merge | Transition not enabled/configured or invalid workflow transition | Check Jira automation or merge-time transition |
| Jira moves to Done before release | Overly broad automation rule or premature transition | Fix rule/policy; separate merge from release/QA acceptance |
| No `Tests` tab | Feature unavailable on workspace/plan | File Bug in Jira or from PR comment if present |
| Seeing items from wrong Jira site | Workspace linked to wrong site or wrong filter | Admin verifies integration; user checks site/space |
| Duplicate Jira issues created | Failed to search existing tickets first | Merge/link duplicates per policy; improve search step |
| Old Bitbucket Issues URLs have no content | Legacy tracker removed, no redirect/mapping | Look up export/migration, ask admin/support; never guess data |
| Sensitive data appears in issue | Comment/log/attachment not sanitized | Restrict access, delete/redact per policy, run incident response if needed |

### Step-by-Step Debugging Order

1. **Confirm platform and timeframe:** Cloud 2026 has no native Issues; Data Center uses its own Jira integration.
2. **Confirm connection:** right workspace, Jira site, repository, and linked space.
3. **Confirm visibility:** is the Jira work items tab disabled? Are site/space/status filters set right?
4. **Confirm permissions:** does the user have Browse/Create Jira item, View development tools, and Read repo as required?
5. **Confirm references:** is the Jira key accurate in branch/commit/PR, and is the commit pushed to Bitbucket?
6. **Confirm sync:** are DVCS accounts/webhooks/integrations healthy and Jira Development updating?
7. **Confirm workflow:** are status transitions valid/approved and free of duplicate writes?
8. **Record outcome:** write a brief report with ticket, repo, SHA, timestamp, and non-sensitive evidence.

## 18. Self-Check Questions

1. **In 12/2026, can Bitbucket Cloud native Issues be re-enabled?** No. Atlassian removed the UI/API on Aug 20, 2026.
2. **Is the Jira work items tab inside Bitbucket a new native issue database?** No. Jira manages work items; Bitbucket displays and links them.
3. **What is required for the Jira work items tab to appear?** Workspace connected to Jira Cloud, tab visibility enabled, and user having matching capabilities/permissions.
4. **Does disabling the Jira work items tab disconnect Jira?** No; per Atlassian, hiding the tab toggle does not disconnect the site.
5. **When does a Jira space automatically become relevant to a repository?** When an issue key from that space appears in a linked/synced commit or PR.
6. **Who can create a Jira work item from a PR comment?** Users with see/create permissions in the connected Jira space when the UI supports it.
7. **Does a PR task replace a Jira Bug?** No; tasks handle PR review fixes, while Bugs live in Jira's backlog/workflow.
8. **Does putting `PAY-241` in a commit automatically create a Jira issue?** No. The ticket must exist; the key is only a reference/link.
9. **Does a green build mean the ticket passed QA approval?** No. CI and QA/acceptance are separate conditions.
10. **What work section does Atlassian document for Bitbucket Data Center?** `Your work` listing assigned Jira issues when integration and licensing/permissions support it.
11. **If only old native Issues links remain, can you export them via the 2026 Bitbucket REST API?** No; locate existing exports/migrations or ask admins/Support.
12. **When creating a Jira Bug from a PR, what should you do first?** Search for duplicates, verify permissions, and gather evidence stripped of sensitive data.

## 19. Checklist and References

**Operational checklist**

- [ ] Identify Cloud vs. Data Center; never confuse the retired native tracker with Jira.
- [ ] Do not attempt to enable native Issues in Bitbucket Cloud after Aug 20, 2026.
- [ ] Jira Cloud site and Bitbucket workspace are properly connected.
- [ ] Only authorized admins perform Grant access/Link space.
- [ ] Jira work items tab enabled when the team needs it.
- [ ] Search/site/space/status filters and linked spaces are accurate.
- [ ] Users hold required Jira Browse/Create/Transition rights and matching Git rights.
- [ ] Searched for duplicate work items before filing a new ticket.
- [ ] Issue keys appear properly in branches/commits/PRs.
- [ ] Jira Development receives branches/commits/PRs/builds/deployments when integrated.
- [ ] PRs still pass code review, merge checks, and CI before merge.
- [ ] Jira statuses transition only per workflow/QA/release policy.
- [ ] No secrets or sensitive data in tickets, comments, commits, or CI logs.
- [ ] Old internal docs referencing `/issues/` handled via verified mappings.

**Official Atlassian and Technical Documentation:**

1. [Atlassian Community — Announcing sunset of Bitbucket Issues and Wikis (updated Aug 20, 2026)](https://community.atlassian.com/forums/discussion/3193882/announcing-sunset-of-bitbucket-issues-and-wikis) — sunset dates, UI/API removal, and transition guidance to Jira/Confluence.
2. [Atlassian Developer — Bitbucket Cloud changelog](https://developer.atlassian.com/cloud/bitbucket/changelog/) — confirms removal of native Issue tracker API on **Aug 20, 2026**.
3. [Atlassian — Integrate Bitbucket and Jira](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-cloud-and-jira-together/) — overview of linking work items with code.
4. [Atlassian — Connect Bitbucket Cloud to Jira Cloud](https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-cloud/) — Workspace settings, Grant access, and DVCS accounts.
5. [Atlassian — Use Jira Cloud spaces in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-jira-software-projects-in-bitbucket/) — Jira work items tab, filtering, Manage linked spaces, and hide-tab toggle.
6. [Atlassian — Create Jira work items from Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/create-a-jira-issue-within-a-pull-request/) — creating work items from PR comments.
7. [Atlassian — Transition Jira work items during a pull request merge](https://support.atlassian.com/bitbucket-cloud/docs/transition-jira-issues-during-a-pull-request-merge/) — transitioning Jira statuses on merge when permitted by workflow.
8. [Atlassian — Use Jira Cloud with Bitbucket](https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-with-bitbucket/) — viewing Development panel and issue keys across Git objects.
9. [Atlassian — Reference work items in your development spaces](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/) — using issue keys and development view permissions.
10. [Atlassian — Integrate Jira and Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/integrate-jira-and-pipelines/) — showing build/deployment data per Jira work item.
11. [Atlassian — Create Jira work items directly from a test](https://support.atlassian.com/bitbucket-cloud/docs/create-jira-work-items-directly-from-a-test/) — applies when the Tests page is enabled.
12. [Atlassian — Jira integration, Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/jira-integration-776639874.html) — Your work, issue keys, branches/PRs, and commit checker.

*Version note:* This lesson reflects product capabilities and Atlassian documentation verified in **December 2026**. Older online articles may still describe the removed Bitbucket Cloud native Issues; availability of Jira work items, Tests, linkage UI, and permissions also depends on plan, version, and organization settings. Always verify against the live system and data policies before applying to production environments.
