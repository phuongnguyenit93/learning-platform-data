# Creating Branches and Tracking Development Activity from Jira Work Items

> **Module:** `COLLABORATION_BITBUCKET` — organizing development collaboration across workspaces, Git repositories, permissions, branches, pull requests, and code review; combining merge checks, Bitbucket Pipelines, webhooks, runners, and security controls to manage code changes and team releases.  
> **Chapter:** Jira and Collaboration  
> **Scope:** **Jira Cloud** connected to **Bitbucket Cloud**. In newer Jira interfaces, "issue" is often called **work item** and "project" may be called **space**. This lesson uses these terms interchangeably so learners can recognize the UI; do not apply mechanically to Jira/Bitbucket Data Center.

## Learning Objectives

After this lesson, you will be able to:

1. Describe the flow from **Jira work item → Git branch → commit → pull request (PR) → build → deployment** and the limits of automatic linking.
2. Identify Jira Cloud–Bitbucket Cloud integration prerequisites, required permissions, and where administrators check the connection.
3. Create a branch directly from **Development → Create branch** inside a Jira work item, check it out locally, and push changes safely.
4. Create a branch via Git CLI, using the **Jira work item key** in the branch name, commit message, and PR title so Jira recognizes it.
5. Read **Branches, Commits, Pull requests, Builds, Deployments** information on a Jira work item and navigate to details in Bitbucket.
6. Distinguish **linking development information** from **automatically transitioning Jira workflow status** using automation, workflow triggers, or Smart Commits.
7. Diagnose work items not showing branches/PRs/builds and follow a verifiable team workflow.

## 1. The Big Picture: How Does a Jira Work Item Move Through Git?

Suppose the Commerce team is developing the `checkout-api` service. Jira has a work item:

- **Key:** `COM-142`.
- **Title:** "Add bounded timeout and retry for payment gateway".
- **Assignee:** Developer A.
- **Acceptance criteria:** no infinite wait; timeout tests pass; no payment data leaked in logs.

The development team creates a branch bearing key `COM-142`, commits code fixes referencing the key, opens a pull request for review, and lets CI run tests. Once Jira is connected to Bitbucket, Jira can aggregate this activity directly on the work item.

```mermaid
flowchart TD
    J["Jira work item COM-142"] --> B["Create branch in Jira or Git CLI"]
    B --> G["Bitbucket: feature/COM-142-payment-timeout"]
    G --> C["Commits with key COM-142"]
    C --> P["Pull request to main"]
    P --> R["Code review + merge checks"]
    R --> T["Build via Bitbucket Pipelines/CI"]
    T --> M{"Merge conditions met?"}
    M -- "No" --> F["Fix code, push, re-review"]
    F --> C
    M -- "Yes" --> ME["PR MERGED"]
    ME --> D["Deploy per release process"]
    B --> DEV["Jira Development: Branches"]
    C --> DEV
    P --> DEV
    T --> DEV
    ME --> DEV
    D --> DEV
```

Key points:

- **Jira** manages requirements, assignees, progress, and workflow status.
- **Bitbucket** manages source code, branches, commits, PRs, permissions, and merge rules.
- **Pipelines/CI** provides test status; **deployments** provide deployment evidence when supported by the integration.
- **The work item key** is the connector between work data and development data.
- Jira displaying a `MERGED` PR **does not automatically mean** Jira transitioned the work item to `Done` or production has been deployed. Workflow updates require separate setup.

### Why Is Key-Based Linking Better Than Just Pasting a URL?

| Approach | Benefit | Limitation |
| --- | --- | --- |
| Pasting a branch/PR URL in a Jira comment | Readers can open a specific link | Does not automatically generate full development signals without key/connection |
| Putting the key in the branch name | Jira can recognize the related branch | Requires connection, branch creation/push, and sync |
| Putting the key in commit messages | Traces commits tied to the work item | Key must be accurate; commits in unconnected repos will not appear as desired |
| Putting the key in the PR title | Locates and cross-references PRs across both tools | Does not replace reviewers, merge checks, or permissions |
| Using Jira **Create branch** | Automatically includes key in branch name, reducing typos | Requires integration and permissions; still must check out locally to write code |

## 2. Prerequisites: Connection, Identity, and Permissions

Before practicing, check four groups of prerequisites:

### 2.1. Jira Cloud Connection to Bitbucket Cloud Workspace

A **Jira administrator** or organization-authorized admin needs to connect Jira to Bitbucket; a **workspace admin** in Bitbucket holds authority to grant connection access to the workspace. Merely having admin rights to a single Jira space/project does not necessarily allow linking DVCS accounts for the entire site.

Once connected, Jira can gather activity from repositories in the synchronized workspace per configuration. A repository existing in Bitbucket **is not enough** for all Jira sites to see that activity; verify it belongs to the active workspace and connection.

### 2.2. Developer Permissions

- In **Jira**, the account needs permission to view the work item. To see the Development panel, the space/project **View development tools** permission may be required.
- In **Bitbucket**, users need repository read access; to create branches directly on the remote and push code, appropriate write access and compliance with branch restrictions are needed.
- Reviewers must have permission to view PRs and work within granted permissions; being named on a Jira work item **does not grant Bitbucket permissions**.
- SSO, MFA, SSH keys, or HTTPS credentials used for Git authentication are an authentication layer separate from Jira linking.

### 2.3. Standard Work Item Data

A work item should have:

| Attribute | Example | Role |
| --- | --- | --- |
| Key | `COM-142` | Identifier used in branches, commits, PRs |
| Summary | Add timeout for payment gateway | Provides technical context |
| Assignee | Developer A | Person coordinating delivery |
| Acceptance criteria | Bounded retry, unit tests included | Basis for review and acceptance |
| Target release | Sprint 24 / hypothetical version | Release tracking if used by team |
| Expected repository | `acme-engineering/checkout-api` | Avoids creating branches in the wrong place |

Not every Jira work item requires Git changes, but a work item involving code changes should have a clear key and enough description for reviewers to understand.

### 2.4. Local Machine Tools

```bash
git --version
ssh -V

# Inside an already cloned repository:
git remote -v
git status
```

If cloning over SSH, the Bitbucket account must have a registered **personal public SSH key** and repository access. If cloning over HTTPS, use the authentication mechanism permitted by the organization. Do not include tokens, private keys, or confidential data in commits or PRs.

## 3. Recognizing Jira Work Item Keys and Linking Rules

A Jira key normally has the form **PROJECTKEY-123**, e.g., `COM-142`: project letters/key followed by a hyphen and a number. Always take the **actual key** from the open work item; a standalone number `142`, an assignee name, or an external UUID is not a Jira key here.

**Important recommendation:** keep the key **uppercase and in proper order**. E.g., `COM-142`, not `com-142`, `COM_142`, or `COM 142`. Jira documentation warns that branch/commit names with malformed keys may not be recognized.

### Linking Locations Supported by Jira

| Activity | How to Use the Key | Example |
| --- | --- | --- |
| Branch | Key in branch name | `feature/COM-142-payment-timeout` |
| Commit | Key in commit message | `COM-142: add timeout unit tests` |
| PR | Key in **title** or **source branch name**; Bitbucket Cloud also supports keyed commits in the PR (excluding merge commits) | `COM-142: Add bounded payment retry` |
| Bitbucket Pipelines Build | Key in **branch name** to link builds per Jira guidance | Pipeline on `feature/COM-142-payment-timeout` |
| Deployment | Commit associated with deployment contains key in **commit message** | `COM-142: add payment timeout` deployed |

**A key in one of the supported locations may suffice to link the corresponding activity type; using the key consistently across branch + commit + PR improves traceability.** Do not treat mentioning the key in an ordinary comment as a substitute for all development data types.

### Good and Bad Branch Name Examples

| Branch Name | Assessment | Reason |
| --- | --- | --- |
| `feature/COM-142-payment-timeout` | Good | Has key, work type, and brief description |
| `bugfix/COM-155-order-status` | Good | Easy to find by Jira key |
| `COM-142-timeout` | Usable | Has key, though missing branch type if required by team |
| `feature/payment-fix` | Not recommended for Jira work | Missing key, hard to link branch |
| `feature/com-142-timeout` | Avoid | Lowercase key may not be recognized |
| `feature/COM-142/timeout?` | Avoid | Contains invalid/awkward characters for Git refs and shells |
| `main` / `release/2026-q4` | Serves separate policy | Do not use as per-ticket working branches |

Atlassian recommends avoiding special characters in branch names; common characters include letters, numbers, periods, hyphens, underscores, and `/`. When creating through the UI, Bitbucket may replace invalid characters with valid ones. Always **check the final name** before cloning/checking out.

## 4. Connecting Bitbucket Cloud to Jira Cloud: Guide for Administrators

New learners do not need to connect a company workspace themselves if they lack permissions. The steps below explain why **Create branch** or the Development panel might not appear.

### 4.1. Starting from Bitbucket Cloud

According to **Connect Bitbucket Cloud to Jira Cloud** documentation:

1. Log in to Bitbucket with an account holding admin rights for the workspace to connect.
2. Select the workspace (from your avatar or **All workspaces**).
3. Go to **Settings → Workspace settings**.
4. Under **Atlassian integrations**, select **Jira**.
5. Choose the exact **Jira Cloud site** to integrate and click **Connect**.
6. Approve **Grant access** prompts according to account permissions; Bitbucket and Jira require bidirectional consent in the connection flow.
7. Review automatic **Sync repositories** and **Enable Smart Commits** options for repositories; choose per policy.
8. Confirm and verify the repository list under **DVCS accounts** in Jira.

Do not pick another Jira site just because the name looks similar: there may be dev/staging/production sites or sites belonging to different organizations. Granting a connection affects access to development metadata; only authorized administrators should perform it.

### 4.2. Starting from Jira Cloud

In Jira software spaces that have a **Development** section:

1. An administrator enables **Development** for the space if needed.
2. Open **Development → Connections**.
3. Select **Connect Bitbucket** or the corresponding connection/`Code` management item.
4. Select the authorized Bitbucket workspace to connect; approve permissions.
5. Verify the connection and synchronized repositories.

In some UIs/sites, administrators open **Settings → Products/Jira apps → Integrations → DVCS accounts** and then **Link Bitbucket Cloud account/workspace**. Atlassian docs show multiple paths depending on space type and UI version; prefer the path used by your organization.

**Do not make this mistake:** creating a **repository shortcut** in Jira only aids navigation in certain scenarios; you must choose **Integrate Bitbucket**/proper DVCS connection for development data to sync completely. If you hit permission errors or need to change connections, stop and consult a Jira admin.

### 4.3. How to Verify the Connection

Administrators check:

- Which Jira site is linked to which Bitbucket workspace?
- Does `checkout-api` appear in the synchronized list under **DVCS accounts**?
- Which repositories have Smart Commits enabled? If disabled, commit message commands will not run.
- Does the Jira work item show the Development panel and do users hold the View development tools permission?
- Does a new branch with a valid key appear after **push/sync**?

Auto-refreshing repository lists or data may experience latency. Per Jira documentation, synchronization after a push can take several minutes. Do not immediately declare the integration broken just seconds after pushing.

## 5. Method A: Creating a Branch Directly from a Jira Work Item

This is the preferred flow when a team wants to reduce naming mistakes and link the right ticket from the start.

### Step 1 — Open the Work Item

1. In Jira Cloud, open work item `COM-142`.
2. Read the Summary, Description, Acceptance criteria, assignee, and linked tickets.
3. Locate the **Development** area in work item details; in some UIs it sits among the right-hand fields or under development activity.
4. Select **Create branch**. If multiple Git tools are connected, choose **Bitbucket Cloud** with the right organization/workspace.

If **Create branch is missing**, check section 13 regarding permissions, connection, and whether Development is enabled/visible. Do not ask for broader Admin rights just to use this button; you can switch to CLI using a properly keyed branch if you already have repository write access.

### Step 2 — Choose Repository and Create Branch

Bitbucket opens the branch creation screen:

1. Select target **workspace and repository**: e.g., `acme-engineering/checkout-api`.
2. Select **Branch type** per the branching model if available, e.g., Feature, Bugfix, or Hotfix.
3. Check **Branch name**: Jira may insert key `COM-142` automatically; it may suggest a string like `feature/COM-142-payment-timeout`.
4. Confirm the **starting point/base branch** if selectable in the UI; usually `main`, `develop`, or the branch agreed by team workflow.
5. Click **Create branch** and confirm the branch actually exists in Bitbucket.

**Branch type** in the UI assists naming/conventions; **it does not automatically guarantee the branch starts from the right base** if you do not check. For example, a hotfix must branch from the production branch per release workflow, not necessarily from `develop`.

### Step 3 — Check Out the Branch Locally

Creating a branch in the Bitbucket UI **does not switch branches on your laptop**. Once the remote branch exists, open a terminal in your local cloned repository:

```bash
git remote -v

# Fetch new branch info from origin
git fetch origin

# List actual remote branches
git branch -r

# Check out the branch from remote, creating a tracking local branch
git switch --track origin/feature/COM-142-payment-timeout

# Verify you are on the right branch and tracking remote
git branch -vv
git status
```

**Replace the branch name with the actual name Bitbucket created**; `git switch --track` normally creates a local branch with the same name tracking the remote. If the local branch already exists, do not recreate it with this command; use `git switch <branch-name>` and check tracking. If Git is too old to support `switch`, you can use `git checkout -b ... origin/...`.

### Step 4 — Modify, Commit, Push

```bash
# Inside branch feature/COM-142-payment-timeout
git status

# After editing actual files:
git add src/payments/timeout.ts tests/payment-timeout.test.ts

# Commit with Jira key
git commit -m "COM-142: add bounded payment timeout and tests"

# Push to the tracked branch
git push origin feature/COM-142-payment-timeout
```

File names are illustrative and must exist in the actual repository. Before `git add`, inspect `git diff` to ensure no secrets, private keys, `.env` files, or customer data are added. After pushing, open the Jira work item and check the Development panel.

## 6. Method B: Creating a Branch via Git CLI While Linking to Jira

If the team creates branches in the terminal or IDE, Jira can still detect them as long as **the branch name contains the exact key**, the repository is connected, and the branch is pushed.

### Step 1 — Sync the Base Branch

```bash
git clone git@ssh.bitbucket.org:acme-engineering/checkout-api.git
cd checkout-api

git fetch origin
git switch main
git pull --ff-only origin main

# Create local branch carrying the Jira key
git switch -c feature/COM-142-payment-timeout
```

Only run `git clone` if you do not yet have a clone of the repository; if already cloned, navigate into the existing repo directory. The URL `acme-engineering/checkout-api` is an example: use **Clone → SSH** from the exact repository. `git pull --ff-only` may refuse if local `main` has diverged commits; resolve history cleanly according to workflow, do not force/reset recklessly.

### Step 2 — Commit and Publish the Branch

```bash
git status
git diff

# After editing files for the work item:
git add src/payments/timeout.ts
git commit -m "COM-142: set timeout for payment gateway"

# First push of the local branch
git push -u origin feature/COM-142-payment-timeout
```

After pushing, Bitbucket has the remote branch and Jira can link the activity by key. If others need to collaborate on the branch, send them the Jira work item link and branch/PR URL rather than asking them to copy private keys or share Git accounts.

### Working on Multiple Tasks in One Branch

A branch carrying key `COM-142` whose commits also implement work for `COM-155` can cause Jira to link differently across branch name and commits. Try to keep **each branch/PR focused on one clear goal**; if multiple tickets are needed, put accurate keys in the respective commits/PR and explain the relationship in the PR description.

### Usable Naming Conventions

```text
feature/COM-142-payment-timeout
bugfix/COM-155-order-status
chore/COM-172-update-docs
hotfix/COM-181-retry-rollback
```

These are **suggested team conventions**, not mandatory Jira prefixes. Bitbucket's branching model can configure how names are generated; what is required for automatic linking is a valid key meeting integration conditions.

## 7. Attaching Commits and Pull Requests to Jira Work Items

Putting the key in the branch is a good step, but commits and PRs should also carry the key to preserve traceability if the branch is renamed or the PR spans multiple branches.

### 7.1. Commit Messages

```bash
git commit -m "COM-142: reject retry after timeout budget"
git commit -m "COM-142: add integration test for upstream timeout"
```

Jira recognizes keyed commits when they are pushed to a connected repository. Commit messages should describe **actual changes**, rather than containing a bare key like `COM-142`.

**Avoid unintended Smart Commits:** `COM-142: add timeout tests` only links the commit. Special hashtag syntax like `#comment`, `#time`, or `#transition-name` can trigger actions on Jira **if Smart Commits are enabled and permissions allow**. If you do not want to modify issues automatically, do not include these commands in commit messages.

### 7.2. Pull Requests

After pushing the branch, go to Bitbucket Cloud:

1. Open repository → **Pull requests → Create pull request**.
2. **Source:** `feature/COM-142-payment-timeout`.
3. **Destination:** `main` or the team's designated release branch.
4. **Title:** `COM-142: Add bounded timeout for payment gateway`.
5. Describe **What / Why / How tested / Risks / Rollback**, linking the Jira work item and tests.
6. Choose appropriate reviewers (or rely on Default reviewers/Code owners if configured), then create the PR.
7. Verify the PR links to `COM-142` in the Jira Development panel after synchronization.

Jira Cloud can link a PR when **at least one** of the following holds: key in title, key in source branch name, or (specific to Bitbucket Cloud) a **non-merge commit** in the PR contains the key in its commit message. Placing the key in multiple spots helps readers understand quickly, even if not strictly required three times over.

### 7.3. PR States: OPEN, MERGED, DECLINED

| PR State | Meaning for Jira Work | Next Step |
| --- | --- | --- |
| **OPEN** | Change awaiting/undergoing review; not yet integrated into destination | Address comments/tasks, CI, merge checks |
| **MERGED** | PR integrated by Bitbucket into destination | Check build/deploy, acceptance; consider transitioning Jira status per workflow |
| **DECLINED** | Proposal was not merged | Record reason, update ticket; create new PR if continuing |

**PR MERGED does not automatically mean work item DONE.** Whether Jira moves to `In Review`, `Done`, or another status depends on workflow triggers, automation, Smart Commits, or assignee action. Merging into `main` also does not prove the application is running in production.

## 8. Monitoring the Development Panel in Jira Cloud

Once Jira–Bitbucket are connected and data has valid keys, **Development** and activity counts can appear on the Jira work item.

### 8.1. On the Work Item Detail Page

1. Open Jira work item `COM-142`.
2. Locate the **Development** area.
3. Review metrics (depending on integration): counts of **branches**, **commits**, **pull requests**, **builds**, **deployments**.
4. Select an item, such as **1 pull request**, to open the detail dialog and PR status.
5. Select a branch/commit/PR link to navigate to Bitbucket or the build/deployment tool.
6. If data does not appear right away, wait briefly for sync and refresh; otherwise troubleshoot per section 13.

Jira may display summary data even if a user **lacks permission to open details** in Bitbucket. Jira view permissions and private repository access are two separate layers; users must sign in with the right account in the linked tool.

### 8.2. On the Jira Board

On boards supporting development icons, work item cards can show icons for branches, commits, PRs, or deployments. Hover or click an icon to inspect details. Icon display may depend on UI, data conditions, and board size. **Do not treat the absence of a card icon as definitive proof that no development activity exists**; check the work item detail view and connection first.

### 8.3. On Jira's Development Page

In a software space with the **Development** page enabled, the team can view development activity from connected tools, such as:

- Links to pull requests and deployments.
- Highlights helping locate work awaiting code review or blocked.
- Aggregate metrics like PR cycle time and deployment frequency (depending on plan, configuration, and available data).

Do not use review latency or single PR counts as individual productivity metrics. A complex task naturally takes longer to review.

### 8.4. What Jira Can Display

| Data | Key Linking Signal | Question Jira Helps the Team Answer |
| --- | --- | --- |
| **Branches** | Key in branch name | Are there any branches serving `COM-142`? |
| **Commits** | Key in commit message | Which specific code changes have been pushed? |
| **Pull requests** | Key in title/source branch/eligible commit | Is the review open, merged, or declined? |
| **Builds** | Right CI and link; Pipelines uses key in branch name | How was the related code tested? |
| **Deployments** | Integrated deployment tool, deployed commit contains key | Which environments have deployment evidence for the change? |

**Do not equate:** "Branches = 1" does not tell whether the branch was merged; "Builds = 1" does not tell whether the build passed; "Pull requests = 1" does not tell whether the PR was approved; "Deployment = production" requires checking success/failure status and the release process.

## 9. Viewing the Jira Work Item Back from Bitbucket Cloud

Bidirectional linking saves reviewers from constantly switching tabs to understand requirements.

When Bitbucket Cloud is connected to Jira:

- In **Commit details**, if a commit message contains a key like `COM-142`, viewers can click the key to inspect the Jira work item.
- In **PR title/description/comments** with a recognized key, Bitbucket can display links or contextual info about the Jira work item.
- In the repository's **Jira work items** area, if provided by the UI, users can view related work items and navigate back to Jira.

This does not mean everyone has permission to view full details of the Jira work item; user permissions and integration settings still apply.

### Good Review Habits

A reviewer opening PR `COM-142: Add bounded timeout` should verify:

1. Acceptance criteria in Jira: what is the timeout, is there retry, how should logging behave?
2. Diff in Bitbucket: are payment-related files strictly within scope?
3. Tests: are there unit/integration tests for timeout paths?
4. CI: did the build run on the latest source commit?
5. Merge checks: have approvals, unresolved tasks, and builds passed?
6. Release risks: feature flags, rollback, environment configuration?
7. Jira: who is responsible for acceptance testing after merge?

Key linking gives requirement traceability; **it does not guarantee quality**, so combine it with code review, branch permissions, and CI/CD.

## 10. Builds and Deployments: Tracking the Right Data Sources

Bitbucket Pipelines can send build and deployment data to Jira when properly integrated. However, **linking conditions differ between builds and deployments**.

### 10.1. Builds from Bitbucket Pipelines

Per Jira Cloud documentation, with **Bitbucket Pipelines**, simply having the **work item key in the branch name** links build information. An illustrative configuration for a Node.js service:

```yaml
# bitbucket-pipelines.yml (example for repository with package-lock.json)
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Validate COM branch
          caches:
            - node
          script:
            - npm ci
            - npm run lint
            - npm test
            - npm run build
```

Use this example only if the repository has `package.json` and matching npm scripts/lockfile. Using custom runners or deployment environments requires separate configuration per infrastructure policy.

**Important:** Jira may display an associated build, yet merge check results in Bitbucket must still be verified on **the latest source commit**. A green older build does not prove the newly pushed commit passed tests.

### 10.2. Deployments from Keyed Commits

According to Jira, deployments via Bitbucket Pipelines/Bamboo are linked when commits involved in the deployment **have the key in their commit message**. During deployment, verify:

- Which pipeline ran, and which commit SHA was deployed.
- Which target environment (development/test/staging/production).
- Whether deployment status succeeded or failed.
- Whether the work item key is properly present in the relevant commits.
- Whether required release approvals have passed.

**Example:** branch `feature/COM-142-payment-timeout` has commit `COM-142: set timeout budget`. When the PR merges into `main` and a build containing that commit is deployed, deployment info can be linked by Jira to `COM-142` if integration and deployment data support it.

Do not treat the deployment record in Jira as the sole source of truth for operating production: check CI/CD dashboards, deploy logs, and monitoring tools as well.

### 10.3. If Using External CI

Jenkins, GitHub Actions, or other systems can report builds/deployments to Jira if properly integrated. Having a Bitbucket repository and Jira connected **does not mean every external CI automatically sends data**. Check plugins, webhooks, API permissions, and payload formats per that tool's documentation.

## 11. Automatically Transitioning Jira Status: Must Be Configured Separately

Development activity diagrams and Jira **workflows** are two separate systems.

| Bitbucket Event | Can Jira Display Development Info? | Does Work Item Auto-Transition? |
| --- | --- | --- |
| Create branch with `COM-142` | Yes, if integrated/synced properly | **Only if** an appropriate trigger/automation is configured |
| Push commit with `COM-142` | Yes | **Only if** a valid rule or Smart Commit exists |
| Open PR with `COM-142` | Yes | Not by default; can build a rule to move to `In Review` |
| Merge PR | Yes, shows `MERGED` | Not by default; can build a rule to move to `Done` if criteria suffice |
| Decline PR | Yes, shows `DECLINED` | Not by default; should distinguish from cancelling requirement |
| Build/Deploy | Yes when connection provides data | Does not imply `Released` without policy |

### 11.1. Workflow Triggers and Jira Automation

A Jira administrator can configure **development triggers** or **Jira Automation**. Illustrative example:

```mermaid
flowchart LR
    B["Branch created + key COM-142"] --> A1["Automation: check conditions"]
    A1 --> PROG["Jira: In Progress"]
    PR["Pull request created + key"] --> A2["Automation: check conditions"]
    A2 --> REV["Jira: In Review"]
    M["Pull request merged"] --> A3["Automation: check acceptance/deploy policy"]
    A3 --> DONE["Jira: Done or Ready for QA"]
```

**Do not apply blindly:** for many teams, merging a PR should only transition to `Ready for QA`, not `Done`, because integration testing, acceptance, and deployment may still be incomplete. A single work item can also be linked to **multiple PRs** or repositories; marking Done when **one** PR merges can be wrong.

Available Jira Automation triggers include **Branch created**, **Commit created**, **Pull request created/merged/declined**, and build/deployment events depending on data source. When configuring, admins should condition accurately on project, work item type, branch, current status, and approvers.

### 11.2. Smart Commits

**Smart Commits** are special commands inside commit messages when Jira–Bitbucket are connected, Smart Commits are enabled on the repository, the committer has a matching identity/email, and they hold sufficient Jira permissions.

Common forms:

```text
COM-142 #comment Added unit tests for timeout case
COM-142 #time 1h 30m Write retry tests
COM-142 #start-progress
```

These lines **illustrate syntax that can modify Jira**, so only test them on lab work items when authorized. Transition names like `#start-progress` **depend on the actual workflow**; they are not default commands present in every Jira site.

**Distinction:**

- `COM-142: add timeout tests` → links commit to Jira, requests no Smart Commit action.
- `COM-142 #comment ...` → can add a Jira comment if Smart Commits is enabled, committer has permission, and email maps cleanly.
- `COM-142 #time ...` → can log work when time tracking is enabled and user has permission.
- `COM-142 #transition-name` → can execute a valid workflow transition.

Smart Commits typically require **the commit author email to match a unique Jira account** plus corresponding Comment/Log work/Transition permissions. Avoid committing unintended commands since processing can run after push and apply real changes in Jira.

### 11.3. Recommended Operating Practices

- Use **development data** for visibility.
- Use well-designed/tested **workflow automation** to transition statuses.
- Use **Smart Commits** only if the team genuinely wants to issue commands from Git.
- Keep **reviews, merge checks, branch restrictions, and release approvals** independent of Jira status transitions.
- For critical automations, log actions, prevent loops, and handle duplicate/late events.

## 12. Permissions, Security, and Visibility Boundaries

Jira–Bitbucket linking increases traceability but also expands metadata exposure surfaces.

### 12.1. Two Permission Systems Do Not Substitute for Each Other

**In Jira:**

- Users need permission to view the work item and (where required) **View development tools**.
- Permission to modify Jira status is controlled by workflow/space permissions.
- Jira admins manage DVCS connections/automations.

**In Bitbucket:**

- Workspace/project/repository permissions govern who reads/pushes/administers code.
- Branch restrictions and merge checks govern branch modifications.
- SSH keys/tokens authenticate Git/API operations.
- CI credentials and runners carry separate permissions; do not use personal secrets for shared pipelines.

A reviewer seeing key `COM-142` in Bitbucket does not mean they can view all Jira details; someone viewing a Jira work item also cannot automatically clone a private repository.

### 12.2. Preventing Sensitive Data Exposure

- Do not put passwords, tokens, private keys, or PII into **branch names**, commit messages, PR titles, ticket keys, or Jira comments.
- Do not name branches like `feature/COM-142-customer-email-example-com` as that leaks metadata and is hard to alter.
- Do not paste production logs containing customer data into Jira if the audience exceeds authorized permissions.
- Do not grant overly broad workspace/repository rights just so "the Development panel has data".
- When connecting another Jira site or sharing with partners, check data policies and access controls beforehand.
- Do not assume that **deleting a branch** deletes all linked info already displayed in Jira; development data governance must follow organizational policy and product support behavior.

### 12.3. Audit and Traceability

For work requiring auditing, you can record:

- Jira work item key and owner.
- Bitbucket repository/branch/PR links.
- Commit SHA and review/merge check results.
- CI build status of the final commit.
- Deployment link and environment.
- Who confirmed acceptance and when the work item transitioned.

A single "COM-142 Done" line **does not replace** technical review and release evidence.

## 13. Troubleshooting: Jira Does Not Display Development Activity

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Cannot see **Development** in Jira | Site/space not connected to Bitbucket, Development hidden, or user lacks **View development tools** | Check Jira permissions and connection with admin; test a work item that has data |
| Has Development but lacks **Create branch** | Repo not connected/selected, account lacks Bitbucket access, different UI/space | Check connection, repository, and permissions; use Git CLI with valid key if authorized |
| Created branch from Jira but local machine doesn't see it | Branch was created on **remote**, local hasn't fetched | `git fetch origin`, `git branch -r`, check out tracking branch |
| Created local branch with Git CLI but Jira has no Branches | Not pushed to Bitbucket or key missing | `git push -u origin <branch>`; check key and sync |
| Branch `feature/com-142-fix` did not link to Jira | Key lowercase/malformed | Use exact key `COM-142` and create an appropriate branch per workflow |
| Commit does not appear in Jira | No key in commit message, commit not pushed, or repo not synced | Check `git log`, remote, key, and connection |
| PR appears in Bitbucket but does not link to Jira | PR title/source branch/commits lack valid key or sync incomplete | Add valid key to title per workflow, check data, and refresh |
| PR #42 on Jira shows unexpected status | Multiple PRs, fork PR, stale data, or wrong filter | Open PR details, confirm source/destination, refresh |
| Build does not appear in Jira | Pipeline did not run, key missing in branch, or CI tool not integrated | Check Pipelines, branch name, project connection, and build status |
| Jira sees build but not deploy | Missing deployment integration, deployed commit lacks key, or pipeline doesn't publish data | Check commit SHA, deployment tool, and configuration |
| Work item didn't auto-move to `In Progress` on branch create | Workflow trigger/automation not configured | Check admin automation; do not expect link alone to change status |
| Smart Commit has `#comment` but didn't add comment | Smart Commits off, email mismatch, lacking permission, or bad syntax | Check DVCS settings, author email, permissions, and syntax |
| Jira shows link but clicking Bitbucket is denied | Private repo permissions differ from Jira permissions | Sign in with right account, request least-privilege access from repo owner |
| New repository missing in DVCS accounts | Not refreshed/synced or repo belongs to another workspace | Jira admin checks DVCS account → **Refresh repositories**, connected workspace |
| Newly pushed data doesn't appear immediately | Sync latency | Wait a reasonable time, refresh, then verify key/connection |
| Links show duplicate data | Development dialog may show duplicates from integrated sources | Open details, compare PR URL/commit SHA; do not manually sum counts |
| Wrong Jira site | Workspace connected to dev site instead of current ticket site | Admin verifies correct site/workspace and permissions |

### Layered Diagnostic Flow

```mermaid
flowchart TD
    A["Jira doesn't see branch/commit/PR"] --> B{"Jira - Bitbucket connected?"}
    B -- "No" --> C["Jira admin/Bitbucket workspace admin connects right site"]
    B -- "Yes" --> D{"Repository in synced workspace?"}
    D -- "No" --> E["Check DVCS accounts and Refresh repositories"]
    D -- "Yes" --> F{"Uppercase Jira key in right place?"}
    F -- "No" --> G["Fix branch name/new commit/PR title per workflow"]
    F -- "Yes" --> H{"Data pushed and synced?"}
    H -- "No" --> I["Push to Bitbucket, wait for sync, refresh"]
    H -- "Yes" --> J{"User has view permission?"}
    J -- "No" --> K["Check View development tools and repo access"]
    J -- "Yes" --> L["Check integration errors, logs, and admin support"]
```

**Do not arbitrarily rewrite Git history** just to add a key to a shared commit. In multi-contributor repositories, changing commit messages via rebase/force-push changes SHAs, disrupting PR reviews and CI. Prefer adding the key to the **PR title** or a suitable new commit after checking team policy and how Jira links items.

## 14. Recommended Team Collaboration Conventions

To keep the Jira development panel trustworthy, teams should agree on minimum conventions:

### Naming and Commit Conventions

| Component | Recommended Convention | Purpose |
| --- | --- | --- |
| Branch | `feature/COM-142-payment-timeout` | Ticket code + change |
| Commit | `COM-142: add timeout test` | Links commit and describes diff |
| PR title | `COM-142: Add bounded payment timeout` | Links PR and makes searching easy |
| PR description | Jira link, acceptance criteria, tests, risks, rollback | Helps reviewers understand context |
| Review | Write specific questions and tasks, approve only inspected version | Ensures quality |
| Merge | Merge checks, pipeline, protected branch | Reduces integration failure risk |
| Deployment | Record environment, artifact/commit, and status | Release traceability |
| Ticket status | Per approved automation or manual update | Avoids confusing code merge with business completion |

### Example Pull Request Description Template

```markdown
## Jira
- Work item: COM-142 (organization Jira link)

## Changes
- Add maximum timeout for requests sent to payment gateway.
- Add bounded retry.
- Do not log sensitive data.

## Testing
- Unit tests: PASS
- Integration tests: PASS
- Bitbucket Pipelines on latest commit: PASS

## Risks / Rollback
- May affect timeout behavior on slow providers.
- Rollback via revert PR/feature flag per procedure.

## Checklist
- [ ] Acceptance criteria cross-checked
- [ ] Appropriate reviewers invited
- [ ] No unresolved PR tasks
- [ ] Merge checks and branch restrictions satisfied
```

Criteria in the template must reflect actual data; do not mark "PASS" without inspecting CI. Internal Jira links can be added when used inside the organization; do not copy private data into public repositories.

### Scenarios Requiring Flexible Principles

- One Jira work item modifying **multiple repositories**: there may be multiple branches/PRs carrying one key, each with its own owner and review.
- One PR resolving **multiple work items**: clearly document scope and avoid missing acceptance verification for secondary tasks.
- A release/hotfix branch covering multiple tickets: do not assume the branch name can express them all; commit messages and PR titles should carry the respective keys.
- **Forks** from upstream: Jira and Bitbucket may need permission and connection checks on the source repo; distinguish fork branches from upstream branches when inspecting data.
- Production incident fixes: still require tickets, review evidence, and release adherence per incident policy; do not use Smart Commits to bypass approvals.

## 15. Real-World Scenario: `COM-142` from Backlog to Deployment

**Context:** the Commerce sprint needs to add a timeout for `checkout-api`. Jira work item `COM-142` has clear acceptance criteria, and the Bitbucket workspace is connected to Jira.

| Step | Jira | Bitbucket/Git | Verifier |
| --- | --- | --- | --- |
| 1. Prepare | `COM-142` in To Do status, has assignee and AC | Repository with Write access | Developer/PM |
| 2. Create branch | Development → Create branch | `feature/COM-142-payment-timeout` from `main` | Developer |
| 3. Write code | Development shows Branches | Local checkout, edit code, keyed commit | Developer |
| 4. Push & CI | Development shows Commits/Builds after sync | Push, unit/integration test pipeline | Developer/CI maintainer |
| 5. Open PR | Development shows Pull requests | `COM-142: Add payment timeout` → `main` | Developer |
| 6. Review | Can use automation `In Review` if configured | Reviewers, comments, tasks, merge checks | Reviewers |
| 7. Merge | Development sees PR MERGED | Merge into `main` per team strategy | Maintainer |
| 8. Deploy | Development shows Deployments when supported | Pipelines/deployment flow | Release owner |
| 9. Accept | QA verifies AC, updates Done when valid | Inspect deployed commit and test results | QA/PM |

**Expected result:** any appropriately authorized member can start from `COM-142` and locate the related branch, commits, PR, CI, and deployment. If the PR merged but staging tests fail, the work item should reflect needing fixes rather than remaining Done solely due to merge.

### Lessons from the Scenario

1. The Jira key should travel through development, not just appear in a chat link.
2. Creating a branch from Jira is convenient, but the **local** branch still needs to be checked out.
3. PRs are for review and merging; Jira is for describing goals/progress.
4. CI/builds and deployments are **separate evidence**, which can arrive later than merge.
5. Automation must be based on team business rules rather than a single event alone.

## 16. Comprehensive Lab Exercise and Evaluation Criteria

**Environment:** Organization-authorized test Jira Cloud and Bitbucket Cloud. Do not use production repositories or execute Smart Commits affecting live tickets without approval.

### Part A — Preparation

1. Create or receive practice work item `TRAIN-201` (use a real key from your lab Jira; do not invent keys in live environments).
2. Verify the user has permission to view Development and clone the lab repository.
3. Confirm an administrator connected the Bitbucket Cloud workspace to the right Jira site.
4. Select the test repository and target branch; note the owner and acceptance criteria.

### Part B — Creating a Branch from Jira

1. Open work item → **Development → Create branch**.
2. Select repository, Branch type, and Branch name containing the key.
3. Verify the branch exists in Bitbucket.
4. Locally, run `git fetch origin` then `git switch --track origin/<branch-name>`.
5. Edit a non-sensitive file, commit with a keyed message, push to remote.
6. Refresh Jira; record where Branches/Commits appear and the sync time.

### Part C — Creating and Tracking a PR

1. Open a PR with the key in the title, keyed source, destination per team workflow.
2. Assign appropriate reviewers; create a practice comment/task if allowed.
3. Check build status on the latest commit.
4. View the PR from Jira Development, and navigate back to Bitbucket.
5. Merge only when authorized and merge checks pass; record `MERGED` status.
6. Check **whether the Jira work item auto-transitioned** and why (whether automation exists).
7. If the lab has Pipelines deployments, verify deployment data; otherwise clearly record **no data** instead of faking success.

### Part D — Creating a Branch from CLI

1. Create another lab work item with its own key.
2. In Git CLI, create `feature/<KEY>-small-change` and push to Bitbucket.
3. Add commit message `<KEY>: update documentation`.
4. Check whether the Development panel links activity similarly to the Jira-created branch.
5. Compare pros and cons of both branch creation methods.

### Evidence Form

| Item | Illustrative Data | Conclusion to State |
| --- | --- | --- |
| Jira key | `TRAIN-201` | Valid key present on work item |
| Repository | `acme-engineering/checkout-api-training` | Connected to right workspace |
| Branch name | `feature/TRAIN-201-readme` | Contains uppercase key |
| Commit | `TRAIN-201: update readme` | Contains key in message, pushed |
| PR | `TRAIN-201: Update README` | Contains key in title, right source/destination |
| Builds | 1 pipeline SUCCESSFUL | Results match appropriate commit |
| Deployments | Not configured in lab | Do not assume deployed |
| Jira status | `In Progress` or `In Review` per actual config | Explain whether rule/automation ran |
| Sync time | Actual observed time | Refresh/waiting for sync may be required |

**Submit only links, branch names, commit SHAs, and screenshots with internal info masked per policy.** Do not attach tokens, SSH private keys, customer info, or private source code to reports outside authorized systems.

### Completion Criteria

- Created a branch via **Jira Development** and checked it out locally.
- Able to create a branch via **Git CLI** containing the key and link it to the work item.
- Commits/PRs have accurate keys and display in Jira after sync.
- Can explain the Development panel, builds/deployments, and access permissions.
- Distinguish development info synchronization from automatic Jira status transitions.
- Can diagnose at least two cases where Development/branch/PR is missing.
- Maintain proper code review, merge check, and security workflows.

### Self-Check Questions

1. What integration conditions are needed to use the **Create branch** button from a Jira work item?
2. When Jira creates a branch in Bitbucket, does the developer's laptop automatically check out that branch?
3. In which places should a key like `COM-142` appear for solid traceability?
4. Must the key appear simultaneously in branch, commit, and PR title for Jira to recognize a PR?
5. Why might a newly created local branch not appear in Jira yet?
6. If a commit message is `COM-142: add retry test`, is this a Smart Commit that alters workflow status?
7. Why might a Smart Commit fail to run even though a commit containing `#comment` was pushed?
8. Does Jira showing a MERGED PR prove the work item is Done or production release succeeded?
9. How does Jira's **View development tools** permission differ from repository Read permission in Bitbucket?
10. When a user sees development summary counts but cannot view PR details, what could the cause be?
11. Why does Jira not show builds if Bitbucket Pipelines has not run or the key is missing from the branch name?
12. In what situations can the automation rule "PR merged → Done" be wrong?
13. If multiple PRs/repositories relate to `COM-142`, how should acceptance and status tracking be handled?
14. When a new repo is added to the workspace but does not appear in Jira, where should the administrator check?

## 17. Official Reference Documentation

The documents below apply to **Jira Cloud + Bitbucket Cloud**. Menu labels may vary by Jira space type, permissions, and UI updates; check Atlassian's guide pages at the time of configuration.

- [Atlassian — Connect Jira to Bitbucket](https://support.atlassian.com/jira-cloud-administration/docs/connect-jira-cloud-to-bitbucket/): connection prerequisites, paths in Jira, and site/workspace administration.
- [Atlassian — Connect Bitbucket Cloud to Jira Cloud](https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-cloud/): connecting from Workspace settings → Jira, bidirectional consent, DVCS accounts, and repository sync.
- [Atlassian — Reference work items in your development spaces](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/): linking work items via keys in branches, commits, PRs, builds, deployments, and sync timing notes.
- [Atlassian — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/): creating branches from Bitbucket, Jira, or Git CLI, verifying branch names and checkout.
- [Atlassian — View development information for a work item](https://support.atlassian.com/jira-software-cloud/docs/view-development-information-for-an-issue/): Development panel, View development tools permission, links to tools, and visibility limits.
- [Atlassian — Use Jira Cloud with Bitbucket](https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-with-bitbucket/): bidirectional integration, work item keys, PRs, and workflows.
- [Atlassian — Configure development tools](https://support.atlassian.com/jira-software-cloud/docs/configure-development-tools/): connections, work item development, and workflow triggers.
- [Atlassian — Jira automation triggers](https://support.atlassian.com/cloud-automation/docs/jira-automation-triggers/): Branch created, Commit created, Pull request created/merged/declined, and DevOps events.
- [Atlassian — Enable Smart Commits](https://support.atlassian.com/bitbucket-cloud/docs/enable-smart-commits/): configuring Smart Commits per DVCS account/repository.
- [Atlassian — Use Smart Commits](https://support.atlassian.com/bitbucket-cloud/docs/use-smart-commits/): `#comment`, `#time`, workflow transitions, Jira permissions, and email requirements.
- [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): pipeline examples and triggers for PR testing.
- [Atlassian — Integrate Bitbucket and Jira](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-cloud-and-jira-together/): integration overview, managing work items in Bitbucket, and development linking.

> **Remember:** Connect Jira Cloud–Bitbucket Cloud, use valid **Jira work item keys** in branches/commits/PRs, and **push** code to a synchronized repository to see development activity in Jira. **Development data reflects only technical activity**; transitioning Jira workflows, approving PRs, merge checks, and production deployments must be managed through separate workflows/automations.
