# Connecting Jira Work Items to Commits and Pull Requests

A code change is only valuable when the team understands which work item it resolves, who owns it, and how far it has progressed in review. When Jira and Bitbucket are connected, an issue can display related branches, commits, pull requests, builds, and deployments. Developers can also create branches or pull requests directly from the issue. This linking relies on an **issue key** placed consistently in branch names, commit messages, and pull requests.

This practice lab follows a sample change from Jira to Bitbucket and back to Jira: picking up an issue, creating a branch, committing code, opening a pull request, reviewing/merging, and verifying the Development panel. Learners also configure the connection, test Smart Commits, inspect workflow automation, and troubleshoot cases where issues fail to display commits or pull requests.

This lab belongs to the **Practice** chapter of the **COLLABORATION_BITBUCKET** module. Its scope focuses on organizing collaborative development across workspaces, Git repositories, branches, pull requests, and code reviews, while applying permissions, merge checks, and CI to track code changes. The instructions separate Bitbucket Cloud with Jira Cloud from Bitbucket Data Center with Jira Data Center/Cloud, because setup paths and several features differ.

## 1. Practice Objectives

After completing this lab, learners will be able to:

1. Explain the relationship between a Jira issue, Git branch, commit, and pull request.
2. Recognize the issue key structure and place the key in branch names, commit messages, and PR titles.
3. Connect a Bitbucket Cloud workspace to Jira Cloud.
4. Set up an Application Link between Bitbucket Data Center and Jira.
5. Distinguish AppLinks, OAuth, and DVCS synchronization.
6. Create a branch from a Jira issue or via Git.
7. Create a commit containing an issue key and verify the link in Bitbucket.
8. Open a pull request with the issue key in the title/description and review changes.
9. Read the Development panel in Jira to track branches, commits, PRs, and builds.
10. Understand Smart Commits and the permissions required to comment, log work, or transition issues.
11. Configure workflow automation triggered by branch/commit/PR events.
12. Troubleshoot missing issue keys, mismatched user mappings, AppLink/OAuth errors, or missing permissions.
13. Gather evidence confirming the entire Jira–Bitbucket flow operates properly.

## 2. Jira and Bitbucket Linking Model

Jira manages work items and workflow states. Bitbucket manages source code and collaboration activities. The issue key is the shared reference enabling both systems to recognize which development activity relates to a work item.

~~~mermaid
flowchart LR
    A["Jira issue PAY-123"] --> B["Create branch"]
    B --> C["feature/PAY-123-idempotency"]
    C --> D["Commits with PAY-123"]
    D --> E["Pull request with PAY-123"]
    E --> F["Review and merge"]
    F --> G["Build / deployment"]
    C --> H["Jira Development panel"]
    D --> H
    E --> H
    G --> H
~~~

When connected and issue keys are recognized properly:

- In Jira, the Development panel can display related branches, commits, pull requests, and build information.
- In Bitbucket, users can click an issue key to view issue details or open the issue in Jira.
- Jira can create branches and pull requests from an issue.
- Workflows can react to development events such as branch created or pull request merged.
- With Bitbucket Pipelines, deployment information can appear in Jira's Releases area depending on the integration setup.

**An issue key does not replace code reviews or merge checks.** It establishes traceability between work items and code changes. Reviewers must still inspect the diff, builds, approvals, tasks, and branch policies before merging.

## 3. Issue Keys and Naming Conventions

An issue key usually consists of an uppercase project key, a hyphen, and an issue number. Examples:

~~~text
PAY-123
AUTH-48
PLAT-902
~~~

Bitbucket Data Center recognizes issue keys by default as two or more uppercase letters, a hyphen, and digits. Some Jira integrations rely on the default format in both applications. If an organization uses a custom key format, administrators must configure the corresponding pattern; never change the regex in production without testing and backing up first. <https://confluence.atlassian.com/bitbucketserver/use-custom-jira-issue-keys-776640410.html>

### 3.1. Where to Place the Key?

| Location | Example | Purpose |
| --- | --- | --- |
| Branch name | feature/PAY-123-idempotency | Identify the work item when starting development |
| Commit message | PAY-123 Add idempotency key to payment request | Link each code change to the issue |
| Pull request title | [PAY-123] Prevent duplicate payment submissions | Surface the issue directly in the PR list |
| Pull request description | Resolves PAY-123; explains implementation and tests | Provide context for reviewers |

Jira Cloud and Bitbucket Cloud support linking work items by adding the key to the branch name, commit message, or pull request title. Bitbucket Data Center also links issues when the key appears in a commit, branch, or pull request. <https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-with-bitbucket/> <https://confluence.atlassian.com/bitbucketserver/jira-integration-776639874.html>

### 3.2. Branch Conventions

A readable template:

~~~text
<type>/<ISSUE-KEY>-<short-description>
~~~

Examples:

~~~text
feature/PAY-123-idempotency-key
bugfix/AUTH-48-refresh-token-expiry
hotfix/PLAT-902-runner-timeout
~~~

Team conventions should standardize:

- Keep the issue key uppercase.
- Use short descriptions; never put customer data or secrets in branch names.
- Attach only issues genuinely related to the change.
- If one branch addresses multiple issues, identify the primary issue and link secondary issues in the PR description.
- Avoid using one long-lived branch for multiple unrelated issues.

### 3.3. Commit Conventions

Commit messages should answer what changed and which issue it relates to:

~~~text
PAY-123 Add idempotency key to payment request
PAY-123 Reject duplicate payment submission
PAY-123 Add tests for repeated request identifiers
~~~

A commit should represent a meaningful, reviewable change. Do not just prepend an issue key to an empty-meaning commit message like "fix" or "update"; the description still needs to be clear enough for others to understand the intent.

### 3.4. Pull Request Conventions

Example title:

~~~text
[PAY-123] Prevent duplicate payment submissions
~~~

The PR description should include:

- Related issue and goal of the change.
- Root cause or technical context.
- Summary of implementation.
- Verification approach and CI results.
- Compatibility, migration, or rollout impacts if any.
- Risks, limitations, and rollback plan if needed.

Do not rely solely on the PR title for traceability. Keeping the issue key in branches and commits helps Jira link development steps end-to-end.

## 4. Preparing a Sample Issue

In this lab, use a test Jira issue:

| Attribute | Sample Value |
| --- | --- |
| Issue key | PAY-123 |
| Summary | Prevent duplicate payment submissions |
| Issue type | Story or Bug |
| Initial status | To Do |
| Assignee | Developer performing the lab |
| Repository | payment-api |
| Branch | feature/PAY-123-idempotency-key |
| PR title | [PAY-123] Prevent duplicate payment submissions |

Ensure the practitioner:

- Has Browse Projects permission and can view the issue in Jira.
- Has read permission on the repository and permission to create branches/push code in Bitbucket.
- Has permission to create pull requests and participate in reviews per policy.
- Uses an organization-permitted Jira/Bitbucket account.

If working with a production repository, never create test commits, Smart Commits, or issue transitions on real issues. Use a sandbox repository and issue dedicated to training.

## 5. Connecting Bitbucket Cloud to Jira Cloud

This section applies to a Bitbucket Cloud workspace and a Jira Cloud site.

### 5.1. Prerequisites

- A Jira subscription and a Bitbucket account.
- A Bitbucket workspace to connect.
- The operator holds Jira administrator privileges and Bitbucket workspace administration privileges.
- The Jira site and workspace belong to a supported environment.

### 5.2. Connecting from the Bitbucket Workspace

Per Atlassian guidelines:

1. Sign in to Bitbucket Cloud and open the workspace.
2. Click the Settings icon.
3. Open Workspace settings.
4. Select Jira under Atlassian Integrations.
5. Select the Jira Cloud instance to connect and click Connect.
6. Grant Jira permission to access the Bitbucket workspace.
7. Grant Bitbucket permission to access Jira.
8. Choose repository synchronization and Smart Commits options per policy.
9. Complete the connection.

After connecting, the Jira administrator can inspect the workspace/repositories on the DVCS accounts page. Sync and Smart Commits options can also be managed from that page. <https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-cloud/>

### 5.3. Verifying the Cloud Connection

- Workspace settings shows the Jira integration connected.
- The Jira administrator sees the Bitbucket workspace/repositories under DVCS accounts.
- Both sides have granted access within the proper scope.
- The target repository is synchronized.
- Smart Commits are enabled if the team intentionally uses them.
- Users have permission to view the relevant issues and repositories.

Do not grant broader workspace permissions than necessary just to make the Development panel show up. Use admin rights to establish the connection, then maintain repository/workspace permissions under least privilege.

## 6. Connecting Bitbucket Data Center to Jira

This section applies to Bitbucket Data Center with Jira Data Center or Jira Cloud via supported integration methods.

### 6.1. Application Links with Jira Data Center

Full integration between two Data Center applications requires a two-way Application Link:

1. Sign in to Bitbucket with an administrator account.
2. Open Settings → Application Links.
3. Enter the Jira URL and create the link.
4. Complete the wizard and allow creating the reciprocal link from Jira back to Bitbucket.
5. Confirm Jira also has a link pointing to Bitbucket.
6. Check the authentication mode on both ends.

Atlassian requires a link-back for full integration; the operator needs System Administrator privileges in the remote application to complete it. <https://confluence.atlassian.com/bitbucketserver/link-bitbucket-with-jira-776640408.html>

### 6.2. Preferring OAuth for Application Links

Atlassian recommends OAuth for Application Links; do not choose Trusted Applications or Basic authentication for new connections when an OAuth option is available. For Data Center versions supporting OAuth 2.0, administrators must complete incoming and outgoing links on both products, exchange Client ID/Client secret via the wizard, and grant only required scopes. <https://confluence.atlassian.com/applinks/link-atlassian-applications-to-work-together-785449117.html> <https://confluence.atlassian.com/enterprise/link-to-atlassian-products-using-oauth-2-0-1688928427.html>

### 6.3. Bitbucket Data Center with Jira Cloud

Bitbucket Data Center can link to Jira Cloud via Application Links and OAuth. If Bitbucket sits behind a firewall, Atlassian recommends evaluating an application tunnel. If not using a tunnel, the server needs a valid SSL certificate, reachable endpoints, and firewall rules permitting traffic according to current documentation/IP ranges. <https://confluence.atlassian.com/bitbucketserver/link-bitbucket-with-jira-776640408.html>

### 6.4. AppLink and OAuth Serve Two Directions of Data

In a Data Center-to-Jira Cloud integration, the AppLink allows Bitbucket to pull data from Jira; the OAuth connection adds the ability to send development information from Bitbucket to Jira Cloud. Depending on requirements, configure both according to the documentation for the running version. Never assume creating a single link automatically enables every panel, automation rule, and report.

### 6.5. Checking Plugins and Permissions

Bitbucket Data Center requires the corresponding Jira integration plugins to be enabled. Atlassian lists Atlassian Navigation Links Plugin and Bitbucket Dev Summary Plugin among related system plugins; they are usually enabled by default. If Development information is missing, check plugin status and application logs before altering other settings.

## 7. Creating a Branch from a Jira Issue

Once connected, users can create branches directly from an issue. Jira can suggest a branch type and branch name based on the issue type and summary.

### 7.1. Creating a Branch in Jira Cloud

1. Open issue PAY-123.
2. Open the Development panel.
3. Select Create branch.
4. Select repository `payment-api` if multiple repositories exist.
5. Verify the branch name contains issue key PAY-123.
6. Create the branch.
7. Open Bitbucket and verify the branch appears.

### 7.2. Creating a Branch with Git

If creating the branch locally:

~~~bash
git fetch origin --prune
git switch -c feature/PAY-123-idempotency-key origin/main
git push -u origin feature/PAY-123-idempotency-key
~~~

Replace `origin/main` with the team's actual base branch. After pushing, Bitbucket can associate the branch with the Jira issue thanks to the issue key in the branch name.

### 7.3. Verifying the Link

Inside the Jira issue:

- The Development panel lists the new branch.
- The branch link opens the correct repository and branch.
- The branch name preserves the exact issue key.
- The viewer has access permissions to the repository.

If the branch does not appear, check the key, workspace/repository connection, DVCS sync, permissions, and event processing delay.

## 8. Committing Changes with an Issue Key

Suppose a developer modifies the API to require an idempotency key for every payment request.

### 8.1. Creating the Commit

~~~bash
git status --short
git add src/payment/PaymentController.java
git commit -m "PAY-123 Require idempotency key for payment requests"
git push origin feature/PAY-123-idempotency-key
~~~

These are illustrative commands. Adjust file paths to match the lab repository. Before committing, inspect the staged diff and run appropriate tests.

### 8.2. Checking the Commit in Bitbucket

1. Open the repository and branch.
2. Select the newly pushed commit.
3. Confirm the commit message contains PAY-123.
4. Click the issue key if supported by the UI.
5. Verify the issue dialog opens the right Jira work item.

### 8.3. Checking in Jira

Open PAY-123 and inspect the Development panel:

- The branch is linked.
- The new commit appears.
- Clicking the commit opens the right Bitbucket page.
- Author/committer displays appropriately.

In Bitbucket Data Center, after creating an Application Link to Jira, Bitbucket begins scanning commit messages for issue keys starting from the first push after the link is established; scanning may take some time. If the link was just created, do not immediately conclude there is an error if the first commit has not appeared yet. <https://confluence.atlassian.com/bitbucketserver/link-bitbucket-with-jira-776640408.html>

## 9. Opening a Pull Request Linked to the Issue

When the change is ready for review:

1. Open the repository in Bitbucket.
2. Select Create pull request.
3. Select source branch `feature/PAY-123-idempotency-key`.
4. Select destination branch per workflow, such as `main` or `develop`.
5. Set a title containing the issue key.
6. Write a description explaining the changes and testing approach.
7. Select reviewers.
8. Check merge checks and create the PR.

### 9.1. PR Example

~~~text
Title:
[PAY-123] Prevent duplicate payment submissions

Description:
Issue: PAY-123

Problem:
Repeated client requests can create duplicate payment records.

Change:
- Require an idempotency key for payment creation.
- Persist the request key with the payment operation.
- Return the original result for a repeated key.

Validation:
- Unit tests for first and repeated requests.
- Integration test for concurrent submissions.
- CI build: successful.

Review focus:
- Idempotency key uniqueness and retention.
- Behavior when the first request is still processing.
~~~

### 9.2. Verifying the Issue from the PR

- PR title contains PAY-123.
- The issue key in the PR opens the correct Jira issue.
- Jira's Development panel shows the pull request.
- PR status is Open, with accurate reviewers and source/destination branches.
- Build statuses display against the appropriate commit.

Bitbucket Cloud and Jira Cloud allow creating pull requests directly from a Jira issue once connected. Users can also view issue details from Bitbucket by clicking the linked issue key. <https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-with-bitbucket/>

## 10. Reviewing, Merging, and Updating Jira Status

Jira links PRs and development states; Jira workflows can be configured to react to Bitbucket events.

Example flow:

| Bitbucket Event | Configurable Jira Action |
| --- | --- |
| Branch created | Transition issue from To Do to In Progress |
| Commit created | Attach development info; optionally trigger automation |
| Pull request created | Transition issue to In Review |
| Pull request merged | Transition issue to Ready for QA or Done per workflow |
| Pull request declined | Return issue to an actionable state or request updates |

Specific events depend on the platform and workflow. For Data Center, Jira integration documentation lists Branch created, Commit created, Pull request created, Pull request merged, and Pull request declined. <https://confluence.atlassian.com/bitbucketserver/jira-integration-776639874.html>

### 10.1. Do Not Automatically Transition Issues to Done Just Because a Commit Exists

A new commit only indicates a code change occurred; it does not prove the code has been reviewed, tested, or released. A safer typical workflow:

- Branch created → In Progress.
- Pull request created → In Review.
- Pull request merged → Ready for QA.
- QA passed or deployment completed → Done.

Tailor statuses to your real process. Never use automatic transitions to bypass approvals or QA.

### 10.2. Pre-Merge Verification Before Completing

Before merging the PR:

- Required reviewers have approved.
- Requested changes have been addressed.
- Merge checks and build statuses pass.
- No mandatory incomplete tasks remain.
- Branch restrictions are respected.
- The PR remains linked to the right issue.

After merging, open the Jira issue and confirm the workflow status updated according to the configured automation.

## 11. Smart Commits

Smart Commits are special syntax in commit messages used to act on Jira issues. Depending on configuration and platform, developers can:

- Add a comment to an issue.
- Record time worked.
- Execute a workflow transition.

To use Smart Commits, Jira and the development tool must be linked, and Smart Commits must be enabled in Jira. With Bitbucket Cloud, Jira administrators can manage defaults and per-repository settings under DVCS accounts. With Bitbucket Data Center, Jira administrators can enable them per connected application account in App Links. <https://support.atlassian.com/jira-cloud-administration/docs/enable-smart-commits/>

### 11.1. Smart Commit Syntax in Data Center

Basic pattern:

~~~text
<text> ISSUE_KEY <text> #<COMMAND> <arguments>
~~~

Comment example:

~~~text
PAY-123 #comment Added idempotency validation and tests
~~~

Log work example:

~~~text
PAY-123 #time 2h 30m Implemented request deduplication
~~~

Transition example:

~~~text
PAY-123 #start-progress Implemented and ready for review
~~~

The transition name must match the Jira workflow. Supported syntax and commands depend on version; verify the actual issue transition names before using. Data Center documentation covers comment, time, and workflow transition commands. <https://confluence.atlassian.com/bitbucketserver/use-smart-commits-802599018.html>

### 11.2. Execution Prerequisites

- The committer email must match a unique Jira user.
- The user must have corresponding view/comment/log work/transition permissions.
- Time tracking must be enabled when logging work.
- The transition must exist in the workflow and be unambiguous.
- Smart Commits must be enabled for the repository/account.

In Data Center, a single Smart Commit command cannot span multiple commit message lines; multiple commands may be used per the documented syntax. Do not assume syntax is identical across every version of Jira Cloud and Data Center.

### 11.3. Security Considerations

Smart Commits can change issue statuses or log work from a commit message. Atlassian warns that Git allows commits to be attributed to a user different from the person pushing; consequently, Smart Commits can result in higher-than-expected execution privileges if author identity and Jira permissions are not controlled. If this capability is unnecessary, administrators can disable Smart Commits. Do not put sensitive transition commands into commit messages without team approval. <https://support.atlassian.com/jira-cloud-administration/docs/enable-smart-commits/>

## 12. Automating Jira on Bitbucket Events

Once connected, Jira receives branch, commit, PR, and build information. Workflow triggers/automation can respond to events to reduce manual updates.

### 12.1. Example Rules

| Trigger | Condition | Action |
| --- | --- | --- |
| Branch created | Branch contains a valid issue key | Transition issue to In Progress |
| Pull request created | PR is linked to the issue | Transition to In Review |
| Pull request merged | PR targets the right release branch | Transition to Ready for QA |
| Pull request declined | Issue is not yet complete | Add comment or transition back to In Progress |

### 12.2. Designing Controlled Rules

1. Define the incoming event and issue key to match.
2. Scope rules only to the necessary projects/issue types.
3. Check the current status and valid transitions.
4. Avoid loops where automation updating an issue triggers another rule.
5. Record audit logs and monitor rule failures.
6. Test on sandbox issues before rolling out broadly.

Jira Cloud can configure workflow triggers to respond to development tool events; for instance, creating a branch from an issue can transition the status from Open to In Progress. <https://support.atlassian.com/jira-software-cloud/docs/configure-development-tools/>

## 13. The Development Panel in Jira

The Development panel is where development progress is inspected from the context of an issue.

| Data | What to Verify |
| --- | --- |
| Branches | Related branch and correct repository |
| Commits | Commit message contains issue key and right SHA |
| Pull requests | PR title, status, reviewers, and link |
| Builds | Build status attached to the commit being checked |
| Deployments | Environment and release outcome if provided by integration |

Jira can display branches, commits, pull requests, and builds from connected development tools; deployment information can appear in the Releases panel depending on integration, such as Bitbucket Pipelines. <https://confluence.atlassian.com/jirasoftwarecloud/visor-the-development-information-for-an-issue-777002795.html>

### 13.1. Reading Statuses Accurately

- Having a branch does not mean code has been committed.
- Having a commit does not mean a PR has been opened.
- An Open PR does not mean it has been approved.
- A Merged PR does not mean it has been deployed to production.
- A passing build must be matched to the commit SHA.
- Deployment status must be matched to the environment and release.

The Development panel aids traceability; it does not replace detailed screens in Bitbucket, CI, or the deployment platform.

## 14. Distinguishing Cloud and Data Center

| Topic | Bitbucket Cloud + Jira Cloud | Bitbucket Data Center + Jira |
| --- | --- | --- |
| Primary connection | Workspace settings → Atlassian Integrations → Jira | Application Links between applications |
| Authorization | Grant Jira access to Bitbucket and Bitbucket access to Jira | Link-back, authentication, and OAuth depending on version |
| Repository sync | DVCS accounts in Jira | AppLinks and Jira integration |
| Issue key | Branch name, commit message, PR title | Branch, commit, and PR |
| Smart Commits | Enabled by default for new repositories after connecting; admins can change | Jira admin enables per connected app account |
| Development panel | Branches, commits, PRs, builds; deployments may appear in Releases | Branches, commits, PRs, builds; extended OAuth sends data to Jira Cloud |
| Workflow events | Jira workflow triggers/automation via connection | Jira integration events like branch/commit/PR |
| Commit checker | Depends on Cloud features and active policy | Data Center has Commit checker for Jira issues, requiring proper license |

Never use Cloud menu paths to configure Data Center or vice versa. Verify the active version and current documentation before deploying in an enterprise environment.

## 15. Commit Checker and Mandatory Issue Keys in Data Center

Bitbucket Data Center provides the Commit checker for Jira issues feature. When licensed and configured appropriately, administrators can require commit messages to contain a valid issue key. Pushing commits without a key can warn or block depending on configuration. <https://confluence.atlassian.com/bitbucketserver/jira-integration-776639874.html>

Before enabling:

1. Verify all repositories and automation already use valid issue keys.
2. Check commit messages from merge bots, release bots, and import scripts.
3. Check custom issue key formats if the organization uses them.
4. Pilot the rule on a test repository.
5. Communicate the convention to developers.
6. Enable enforcement after a transition period.

If enforcement is turned on immediately, bots or hotfix commits that do not follow the convention may be blocked. Maintain a controlled exception process for changes not tied to an issue.

## 16. Troubleshooting: Issue Does Not Display Branch/Commit/PR

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Jira lacks Development panel | Development tool not connected or missing permissions | Check connection and admin permissions |
| Issue does not recognize branch | Branch missing or has wrong issue key | Put exact key in branch name and push |
| Issue does not recognize commit | Commit message lacks key or not yet scanned | Create a new commit with key; check first push after AppLink |
| PR not linked to issue | PR title/branch lacks key | Add key to title and branch, check repository connection |
| Key opens wrong issue | Duplicate project keys across multiple Jira sites | Check primary link and project links |
| Issue dialog fails to open | User lacks Jira permissions | Check Browse Projects and issue security |
| Jira does not show commit details | User mapping/email mismatch | Check author/committer email vs. Jira account |
| Cloud workspace does not appear | Grant access incomplete | Grant two-way access and inspect DVCS accounts |
| Data Center one-way link | Link-back not created | Complete reciprocal Application Link |
| OAuth connection error | Wrong URL, client credentials, scopes, or redirect | Check incoming/outgoing links on both applications |
| Smart Commit does not run | Disabled, wrong syntax, or missing permissions | Check DVCS/AppLinks settings and Jira permissions |
| Smart Commit transition fails | Invalid or ambiguous transition | Inspect workflow transitions and use exact name |
| Build does not appear | CI has not published status or SHA differs | Check build status and commit SHA |
| Deployment does not appear | Deployment reporting not enabled/integrated | Check Pipelines deployment and Jira release view |
| Workflow does not auto-transition | Trigger/rule disabled or wrong condition | Check rule audit log and event conditions |

### 16.1. Checking the Issue Key

- Does the key have the right uppercase letters, project key, and issue number?
- Does the key use a valid separator character?
- Does the issue exist and does the viewer have permission?
- Does Bitbucket support that custom key pattern?
- Was the commit pushed to a connected repository?

In Data Center, the default key format is two or more uppercase letters, a hyphen, and digits. For custom keys, the pattern must be configured by an administrator and tested before use. <https://confluence.atlassian.com/bitbucketserver/use-custom-jira-issue-keys-776640410.html>

### 16.2. Checking the Data Center Connection

- Do Bitbucket and Jira have links pointing in both directions?
- Do authentication modes match?
- Are Jira integration system plugins enabled?
- Are Base URL, context path, TLS, and reverse proxy configured properly?
- If Bitbucket is behind a firewall, is an application tunnel or firewall allowlist configured?
- Does the Jira user have permission to view issues or execute transitions?

### 16.3. Checking the Cloud Connection

- Does Workspace settings show the Jira connection?
- Was Grant access completed on both sides?
- Can the Jira admin see the workspace/repositories under DVCS accounts?
- Is the repository synced and are Smart Commits enabled if needed?
- Does the user have permission to view both the issue and the repository?

## 17. End-to-End Practice Runbook: PAY-123

Goal: move an issue from unstarted to a reviewed PR while verifying development details appear in Jira.

### Step 1 — Open Issue and Verify Permissions

1. Open Jira issue PAY-123.
2. Confirm Summary, Assignee, and workflow status.
3. Confirm permission to view the issue.
4. Confirm repository `payment-api` is connected.

### Step 2 — Create Branch

From the Development panel select Create branch or run:

~~~bash
git fetch origin --prune
git switch -c feature/PAY-123-idempotency-key origin/main
git push -u origin feature/PAY-123-idempotency-key
~~~

Confirm the branch appears in Bitbucket and Jira.

### Step 3 — Make Changes and Commit

~~~bash
git status --short
git add src/payment/PaymentController.java
git commit -m "PAY-123 Require idempotency key for payment requests"
git push
~~~

Confirm the commit appears in Bitbucket and on the Jira issue.

### Step 4 — Open Pull Request

Create the PR:

~~~text
Title: [PAY-123] Prevent duplicate payment submissions
Source: feature/PAY-123-idempotency-key
Destination: main
Reviewers: payment-api maintainers
~~~

Describe the problem, implementation, and test results. Confirm Jira's Development panel shows the PR.

### Step 5 — Review and Merge

1. Reviewer reads the diff.
2. Check build status and merge checks.
3. Address comments/changes requested.
4. Approve per policy.
5. Merge the PR when eligible.

### Step 6 — Verify in Jira

Open PAY-123 and check:

- Branch is linked.
- Commit is linked.
- PR shows Merged status.
- Build status matches the commit.
- Workflow transitions occurred only if rules were configured.
- Deployment appears if deployment integration is active.

## 18. Lab 1: Tracing an Issue from Branch to PR

**Inputs:** sandbox Jira issue PAY-123 and sandbox repository `payment-api`.

Steps:

1. Connect workspace/repository to Jira or verify the existing AppLink.
2. Create branch `feature/PAY-123-idempotency-key`.
3. Modify a file and run tests.
4. Commit with a message starting with PAY-123.
5. Push the branch.
6. Create a PR with a title containing PAY-123.
7. Review and merge per lab policy.
8. Open the Jira issue and inspect the Development panel.

**Evidence to submit:**

- Jira issue URL.
- Branch name.
- Commit SHA and message.
- PR URL/title/status.
- Screenshot or capture of the Development panel showing the branch, commit, and PR.

## 19. Lab 2: Smart Commits and Jira Permissions

**Inputs:** sandbox issue PAY-123; Smart Commits enabled by an administrator.

Steps:

1. Confirm committer email matches the Jira user.
2. Create a commit message with a comment command targeting the issue.
3. Push the commit.
4. Check the comment inside the Jira issue.
5. If time tracking is enabled, test a log work command with a small value per lab instructions.
6. Only test workflow transitions on a sandbox issue after confirming valid transition names.
7. Record results and required permissions.

**Evidence to submit:** commit message, Jira comment/work log/transition, and user permissions. Never run Smart Commits against production issues without authorization.

## 20. Lab 3: Jira Workflow Automation

**Inputs:** sandbox Jira project, sandbox Bitbucket repository.

Create test rules:

1. When a branch containing an issue key is created, transition the issue from To Do to In Progress.
2. When a PR is created, transition the issue to In Review.
3. When a PR is merged, transition the issue to Ready for QA.
4. When a PR is declined, add a comment requesting updates.
5. Inspect the rule audit log.
6. Create a test branch/PR and verify each event triggers only the expected action.

**Evidence to submit:** trigger configuration, conditions, actions, audit log, and final issue status.

## 21. Operations Checklist

**Connections and permissions**

- [ ] Correct Jira site and Bitbucket workspace/instance.
- [ ] Two-way connection completed per platform.
- [ ] AppLinks/OAuth or Cloud Grant access verified.
- [ ] Jira and Bitbucket users have appropriate permissions.
- [ ] Required repositories are synced/connected.

**Issue traceability**

- [ ] Issue key is valid and exists.
- [ ] Branch name contains the issue key.
- [ ] Commit message contains the issue key.
- [ ] PR title/description contains the issue key.
- [ ] Branch, commit, and PR open the correct issue.

**Review and workflow**

- [ ] PR has reviewers and a complete description.
- [ ] Build status is attached to the exact commit.
- [ ] Merge checks and approvals pass.
- [ ] Jira automation transitions statuses only on valid events.
- [ ] Smart Commits are enabled intentionally with controlled permissions.

**Evidence**

- [ ] Jira Development panel displays the branch.
- [ ] Jira Development panel displays the commit.
- [ ] Jira Development panel displays the PR.
- [ ] Build/deployment information displays if supported by the integration.
- [ ] Audit logs and lab results are saved.

## 22. Self-Check Questions

1. **What is an issue key used for?** Linking a Jira work item to branches, commits, and pull requests.
2. **What is the structure of a sample issue key?** Project key, hyphen, and issue number, e.g., PAY-123.
3. **Where should the issue key be placed?** Branch name, commit message, and pull request title.
4. **Why should a branch name contain the key?** Enables traceability from the very start of development.
5. **Why does a commit message still need a change description?** The key only links the issue; the description helps reviewers understand the commit contents.
6. **What does the Jira Development panel display?** Branches, commits, pull requests, and build information; deployments depending on integration.
7. **Can a branch be created from Jira?** Yes, when the development tool is connected and the user has permission.
8. **Where is Bitbucket Cloud connected to Jira Cloud?** Workspace settings → Atlassian Integrations → Jira.
9. **Which permissions does a Cloud connection require?** Jira access to the Bitbucket workspace and Bitbucket access to Jira.
10. **What are DVCS accounts used for?** Managing accounts/repositories synchronized with Jira Cloud.
11. **What does Data Center need for full integration with Jira Data Center?** A two-way Application Link.
12. **What role does OAuth play?** Grants scoped permission for applications to exchange data.
13. **When does Bitbucket Data Center start scanning commit issue keys after creating an AppLink?** Starting from the first push after the link is created; it may take some time.
14. **What can Smart Commits do?** Comment, log work, and perform workflow transitions if enabled and permitted.
15. **Do Smart Commits work automatically before being enabled?** No; connection and enabling in Jira are required.
16. **What is the critical email requirement for Smart Commits?** The committer email must match the exact Jira user with the corresponding permissions.
17. **Why must Smart Commits be used cautiously?** Commit attribution can differ from the pusher, creating a risk of executing actions with unexpected Jira privileges.
18. **Does a merged PR always mean the issue is Done?** No; transitions must follow the team's workflow and QA/release gates.
19. **Why might an issue fail to show a commit even after pushing?** Wrong key, unconnected repository, missing user permissions, or incomplete scan/sync.
20. **What does Data Center's Commit checker do?** Can require commit messages to contain a valid issue key depending on configuration and license.
21. **Should a PR title contain the issue key?** Yes, it helps identify the issue and creates links in Jira/Bitbucket.
22. **What should build status be matched against?** The tested commit SHA.
23. **Which Bitbucket events can Jira workflows react to?** Branch created, commit created, PR created, merged, or declined depending on integration.
24. **When should Application Links be checked?** When the Development panel is missing, issue links fail, or systems do not exchange data.
25. **When is the Jira–Bitbucket flow considered complete?** When the issue links the branch, commit, and PR, and review/build/merge states are accurately reflected.

## 23. Official Atlassian Documentation Referenced

1. [Connect Bitbucket Cloud to Jira Cloud](https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-cloud/) — connecting workspaces, two-way grant access, and DVCS sync.
2. [Use Jira Cloud with Bitbucket](https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-with-bitbucket/) — issue keys in branches, commits, PRs, and Smart Commits.
3. [Configure development tools](https://support.atlassian.com/jira-software-cloud/docs/configure-development-tools/) — Development panel, creating branches/PRs from issues, and workflow triggers.
4. [Viewing the development information for an issue](https://confluence.atlassian.com/jirasoftwarecloud/visor-the-development-information-for-an-issue-777002795.html) — development panel details by connected tool.
5. [Link Bitbucket with Jira — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/link-bitbucket-with-jira-776640408.html) — Application Links, OAuth, issue key scanning, and Jira Cloud connection.
6. [Jira integration — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/jira-integration-776639874.html) — branches/commits/PRs, Development panel, workflow events, and commit checker.
7. [Link Atlassian applications to work together](https://confluence.atlassian.com/applinks/link-atlassian-applications-to-work-together-785449117.html) — Application Links and OAuth recommendations.
8. [Link to Atlassian products using OAuth 2.0](https://confluence.atlassian.com/enterprise/link-to-atlassian-products-using-oauth-2-0-1688928427.html) — incoming/outgoing links and OAuth 2.0 scopes.
9. [Enable Smart Commits](https://support.atlassian.com/jira-cloud-administration/docs/enable-smart-commits/) — enabling Smart Commits for Bitbucket Cloud/Data Center and security notes.
10. [Use Smart Commits — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver/use-smart-commits-802599018.html) — comment, time, and workflow transition syntax.
11. [Use custom Jira issue keys — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver/use-custom-jira-issue-keys-776640410.html) — default issue key pattern and custom configuration.
12. [Troubleshoot application links](https://confluence.atlassian.com/applinks061/troubleshoot-application-links-867188763.html) — verifying reciprocal links and authentication.

*Version and permission note:* Menu steps, authentication types, Smart Commits, and the Development panel may vary across Jira Cloud, Jira Data Center, Bitbucket Cloud, and Bitbucket Data Center versions. Use sandbox issues/repositories for practice. Never run Smart Commit transitions, work logs, or comments on production issues without permission. Always check user permissions, issue keys, and workflows before enabling automation.
