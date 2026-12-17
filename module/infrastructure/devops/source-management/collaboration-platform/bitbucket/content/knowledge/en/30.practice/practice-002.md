# Creating a Repository and Executing the Branch-to-Pull-Request Workflow

## Practice Lab Objectives

In the **COLLABORATION_BITBUCKET** module, development teams use workspaces, projects, and Git repositories to organize source code; branches to develop changes independently; and pull requests (PRs) to discuss, review, and control code integration. This workflow connects repository access permissions, branch naming conventions, commits, code reviews, merge checks, and change history.

This lab guides you through completing an end-to-end collaboration cycle:

1. Create a dedicated project and repository for the lab.
2. Grant appropriate permissions to developers and reviewers.
3. Clone the repository locally and identify the default branch.
4. Create a feature branch, edit a file, commit, and push.
5. Open a pull request from the feature branch into the default branch.
6. Review the diff, exchange comments, update changes, and approve.
7. Check merge conditions, merge the PR, and synchronize the local repository.
8. Verify results in Bitbucket and Git.

Upon completion, you will be able to create a private Git repository in a workspace/project; distinguish repository creation permissions, read/write permissions, and merge permissions; perform the clone → branch → edit → commit → push cycle; select the right source branch and destination branch; write a PR description with sufficient context; review using comments, tasks, and approvals; address revision requests; recognize branch restrictions and merge checks; and verify that commits have been merged into the default branch.

> **Practice environment:** The primary guide uses Bitbucket Cloud. The final section highlights differences in Bitbucket Data Center. Practice on an authorized lab workspace/project/repository; keep the repository Private. Do not use production repositories, do not alter shared team branch policies, and never place tokens/passwords into URLs, scripts, commits, or logs. Workspace, project, repository, and user names in this guide are simulated examples.

## 1. Scenario and Roles

### 1.1. Scenario

A development team needs to create a repository to store collaboration guidelines. A developer creates a file describing the workflow on a separate branch. A reviewer inspects the change, leaves feedback, verifies the update, and approves the PR. An authorized merger integrates the change into the default branch.

~~~text
Workspace: learning-platform-lab
Project: COLLAB
Repository: team-handbook-lab
Default branch: main (or the existing default branch name)
Feature branch: feature/add-collaboration-workflow
Modified file: README.md

Roles:
  Repository admin: creates repository and grants permissions
  Developer: creates branch, commits, pushes, opens PR
  Reviewer: reads diff, comments, creates task, approves
  Merger: checks conditions and merges PR
~~~

One person may cover multiple roles in a small lab, but using two separate accounts for the developer and reviewer is recommended to properly experience the review flow.

### 1.2. Required Permissions

| Role | Minimum Permissions to Verify | Responsibilities |
| --- | --- | --- |
| Workspace/project admin | Appropriate workspace/project admin role | Create project or grant administrative permissions |
| Repository admin | Admin on the repository | Create repository, configure permissions and branch policies |
| Developer | Write on the repository | Clone, create branch, push, and open PR |
| Reviewer | Read or higher, with repository access granted | View diff, comment, and approve |
| Merger | Write or Admin on the repository, plus satisfying merge checks | Merge PR |

Reviewers must have repository access to be added as reviewers. An approver does not necessarily need merge permission; the person performing the merge needs Write or Admin permission and must satisfy repository policies.

### 1.3. Prerequisites

- A Bitbucket account and access to the lab workspace.
- Permission to create projects/repositories or an admin who pre-creates them.
- Git installed on your computer.
- Read/write access to the repository via HTTPS token or SSH key per organization policy.
- A second reviewer account, or another team member participating in the review.
- Knowledge of the repository's default branch name. Do not assume every repository uses main; some repositories may use master or another name.

Check Git:

~~~bash
git --version
git config --get user.name
git config --get user.email
~~~

If commit name/email are not yet configured, set them appropriately. You can configure them globally or only inside the lab repository:

~~~bash
git config user.name "Lab Developer"
git config user.email "developer@example.com"
~~~

Use a simulated email address or an organization-permitted address. Never use someone else's identity.

## 2. Creating a Project and Repository on Bitbucket Cloud

### 2.1. Creating or Selecting a Workspace

1. Sign in to Bitbucket Cloud.
2. Switch to the workspace designated by the team.
3. Confirm you are in the right workspace before creating a repository.
4. If the workspace does not yet have a lab project, create a new project with an appropriate key and name, for example:
   - Project name: Collaboration Lab
   - Project key: COLLAB
5. If the project already exists, select it instead of creating a duplicate.

Projects help teams group related repositories and allow applying settings/permissions at the project level depending on the governance model.

### 2.2. Creating the Repository

Inside the workspace:

1. Select **Create → Repository**.
2. Select the right **Workspace**.
3. Select project **Collaboration Lab** or the assigned lab project.
4. Enter repository name: **team-handbook-lab**.
5. Set access level to **Private**.
6. For **Include a README?**, select **Yes** to initialize the repository with content.
7. Select **Git** as the version control system.
8. Select **Create**.

After creation, Bitbucket opens the repository's Source page. Verify:

- The repository is inside the right workspace/project.
- The repository is Private.
- README.md appears.
- The default branch has been created.
- The clone URL matches the right repository.

The repository name may be normalized into a slug in the URL. Always use the clone URL provided by Bitbucket instead of guessing the slug.

### 2.3. Granting Permissions to Developer and Reviewer

Inside the repository:

1. Open **Repository settings**.
2. Locate **User and group access** or the corresponding permissions section in the current UI.
3. Add the developer or developer group with **Write** permission.
4. Add the reviewer with **Read** permission or the appropriate level per team policy.
5. Reserve Admin permission for those who genuinely administer the repository.
6. Save changes.
7. Ask the developer and reviewer to confirm they can open the repository using their own accounts.

If permissions are inherited from the project or workspace, check effective access instead of adding a duplicate repository-level grant. Prefer groups managed by IAM/team owners so membership changes can be controlled centrally.

### 2.4. Recording Repository Details

| Field | Value to Record |
| --- | --- |
| Workspace | Lab workspace name |
| Project | Collaboration Lab / actual key |
| Repository | team-handbook-lab |
| Visibility | Private |
| Default branch | Value shown in Bitbucket |
| Repository URL | Clone URL provided by Bitbucket |
| Developer | Account/group granted Write |
| Reviewer | Account/group with access |
| Repository admin | Person responsible for configuration |

Do not record access tokens, app passwords, private keys, or passwords in this table.

## 3. Cloning the Repository Locally

### 3.1. Obtaining the Clone URL

1. Open the **team-handbook-lab** repository.
2. Select **Clone**.
3. Choose HTTPS or SSH per organization policy.
4. Copy the URL provided by Bitbucket.

HTTPS requires a token compatible with Bitbucket Cloud entered via credential manager/prompt. SSH requires a key registered to the account or appropriate access configuration. Never embed tokens in the URL.

### 3.2. Cloning

Replace the placeholder with the copied clone URL:

~~~bash
git clone <repository-clone-url>
cd team-handbook-lab
~~~

If the repository was cloned earlier, navigate into the existing directory instead of nesting clones.

Check the remote and status:

~~~bash
git remote -v
git status
git branch --show-current
git branch -a
git log -1 --oneline
~~~

Expected results:

- Remote origin points to the correct lab repository.
- Working tree is clean.
- Current local branch is the default branch or the branch initialized by Bitbucket.
- At least one initial commit exists if README was created during repository setup.

### 3.3. Identifying the Default Branch

In Bitbucket, open **Repository settings → Repository details** or the corresponding repository details section to view the default branch. Cross-check with the branches list and the branch marked as default.

Record the exact name. In the steps below, replace the placeholder DEFAULT_BRANCH with that name. If the default branch is master, use master; do not rename the branch just to match an example.

## 4. Creating a Feature Branch

### 4.1. Naming Conventions

Branch names should be short, meaningful, and indicate the type of work. Examples:

| Prefix | Purpose | Example |
| --- | --- | --- |
| feature/ | New feature | feature/add-collaboration-workflow |
| bugfix/ | Bug fix | bugfix/fix-readme-link |
| hotfix/ | Emergency fix | hotfix/restore-build |
| docs/ | Documentation change | docs/update-contribution-guide |
| chore/ | Maintenance task | chore/update-tooling |

Prefer Latin letters, digits, hyphens, underscores, and slashes. Avoid spaces and special characters so branch names stay compatible with Git, shells, and CI tools.

### 4.2. Synchronizing the Default Branch

Before creating a branch:

~~~bash
git fetch origin
git switch DEFAULT_BRANCH
git pull --ff-only origin DEFAULT_BRANCH
~~~

Replace DEFAULT_BRANCH with the actual branch name. Pulling with --ff-only updates only when fast-forwarding is possible; if the local branch has diverged, Git stops so you can handle it explicitly.

### 4.3. Creating the New Branch

~~~bash
git switch -c feature/add-collaboration-workflow
~~~

Verify:

~~~bash
git branch --show-current
git status
~~~

The expected result is that the current branch is named **feature/add-collaboration-workflow** and the working tree has no changes yet.

Diagram:

~~~mermaid
gitGraph
    commit id: "Initial README"
    branch feature/add-collaboration-workflow
    checkout feature/add-collaboration-workflow
    commit id: "Add workflow guide"
~~~

A feature branch splits off from the default branch so the developer can commit and push changes while the rest of the team continues working on the main branch.

## 5. Making Changes and Creating a Commit

### 5.1. Editing README.md

Open README.md in an editor. Keep existing content and append the following section at the end of the file:

~~~markdown
## Collaboration Workflow

1. Create a feature branch from the latest default branch.
2. Make changes on the feature branch.
3. Inspect the diff and run appropriate checks.
4. Commit with a message clearly describing the change.
5. Push the branch to Bitbucket.
6. Open a pull request and assign reviewers.
7. Address comments, update commits, and wait for approval.
8. Merge the pull request when conditions are met.

### Conventions

- Do not commit directly to the default branch.
- Each pull request should focus on a single goal.
- The pull request description must state purpose, scope, and verification steps.
- Do not commit passwords, API tokens, private keys, or confidential data.
~~~

Save the file. If the editor prompts for encoding, keep UTF-8.

### 5.2. Inspecting Changes Before Staging

~~~bash
git status --short
git diff --check
git diff -- README.md
~~~

Verify:

- Only the expected file is modified.
- No whitespace errors exist.
- No tokens, passwords, keys, or personal files exist.
- README content did not accidentally delete initial information.
- The diff shows only the intended additions.

### 5.3. Staging and Committing

~~~bash
git add README.md
git diff --cached
git commit -m "docs: add collaboration workflow"
~~~

The commit message should clearly state the change. Examples:

- docs: add collaboration workflow
- feat: add repository setup guide
- fix: correct clone instructions

Avoid vague messages like update, changes, or test.

Verify the commit:

~~~bash
git status
git log -1 --oneline
git show --stat --oneline HEAD
~~~

Expected result: the new commit is on the feature branch; the working tree is clean.

## 6. Pushing the Feature Branch to Bitbucket

Run:

~~~bash
git push -u origin feature/add-collaboration-workflow
~~~

The -u option sets up upstream tracking so subsequent pushes/pulls on the current branch do not require specifying the remote and branch explicitly.

Verify:

~~~bash
git branch -vv
git ls-remote --heads origin
~~~

Open the repository in Bitbucket, go to **Branches**, and confirm branch **feature/add-collaboration-workflow** appears.

If the push is rejected:

- Confirm the remote URL.
- Check the token/SSH key and credential helper.
- Check that the developer has Write permission.
- Check whether a branch restriction applies to this branch name.
- Read any pre-receive hook message if present.

Do not elevate permissions to Admin to bypass a push error. Find the actual root cause and respect the team's branch policy.

## 7. Creating a Pull Request

### 7.1. Opening the PR Form

Inside the repository:

1. Select **Create → Pull request**.
2. Verify **Source** is the lab repository and branch **feature/add-collaboration-workflow**.
3. Verify **Destination** is the same repository and the default branch recorded in step 3.
4. Preview the commit list and diff.
5. Enter title and description.
6. Select reviewers who have been granted repository access.
7. If not ready for review yet, use a Draft pull request if supported by the UI/version.
8. Select **Create pull request**.

Do not swap source and destination. Source holds the changes; destination is the branch that will receive the changes upon merging.

### 7.2. Writing the PR Title and Description

Example:

~~~text
Title:
docs: add collaboration workflow to README

Description:
## Purpose
Add basic guidelines so developers understand the branch, commit, and pull request workflow.

## Changes
- Add steps to create a feature branch.
- Describe how to commit and push.
- Document review and merge rules.
- Remind contributors not to put secrets into the repository.

## Verification
- Reviewed README.md on the feature branch.
- Ran git diff --check.
- No files outside documentation scope were modified.

## Notes for Reviewers
Please check the ordering of steps and clarity of conventions.
~~~

A PR description should answer: why the change is needed, which files/parts changed, whether any behavior or workflow is affected, how it was verified, and what reviewers should focus on.

If the PR relates to an issue/ticket, include the reference key per team convention.

### 7.3. Checking the PR Before Requesting Review

Inside the PR:

- **Overview:** title, description, author, reviewers, and status.
- **Commits:** list of commits belonging to the PR.
- **Files changed/Diff:** modified lines.
- **Activity:** comments, tasks, and related events.
- **Builds/Checks:** pipeline results or build status if the repository has integration enabled.

Ensure the diff contains only changes from the feature branch. If the PR reports no commits or an empty diff, check the source branch, destination branch, and pushed commits.

## 8. Performing Code Review

### 8.1. Reviewer Workflow

The reviewer opens the PR and inspects in order:

1. Read the title and description to understand the goal.
2. Check source/destination branches.
3. Open **Files changed** and read the entire diff.
4. Inspect commits to understand the scope of changes.
5. Check logic, completeness, maintainability, and coding/documentation conventions.
6. Check build/test results if available.
7. Ask questions or comment on the specific file/line needing discussion.
8. Create tasks if there are items the author must address.
9. Choose the appropriate review status: approve or request changes per team workflow.

A good comment describes the issue, the reason, and a concrete suggestion. Example:

~~~text
Comment:
This section does not clearly state that the branch should be created from the latest default branch.
Suggest adding a fetch/pull step before creating the feature branch to reduce
the risk of developing on top of an outdated commit.
~~~

Do not approve just because a PR was created. Reviewers must read the diff and confirm the changes meet requirements.

### 8.2. Differences Between Comment, Task, and Approval

| Action | Meaning | Result |
| --- | --- | --- |
| Comment | Discuss or explain | Starts discussion |
| Inline comment | Feedback attached to a specific file/line | Keeps feedback tied to the diff |
| Task | Record an action item to complete | Tracks open items |
| Approve | Confirm reviewer accepts the changes | Increases approval count for merge checks |
| Request changes | Indicate the PR needs fixes before acceptance | PR requires addressing feedback/policy |

A comment does not automatically substitute for an approval. Unfinished tasks may fail a merge check if the repository requires zero open tasks.

### 8.3. Reviewing on Bitbucket Cloud

1. Open the PR from notifications or the pull requests list awaiting review.
2. Read the **Files changed** tab.
3. Click the comment icon on the line where feedback is needed.
4. Write concrete feedback.
5. If leaving multiple comments, use **Start review** to batch comments/tasks and then **Finish review** per the UI.
6. Select **Approve** once inspection is complete and changes are acceptable.
7. If revisions are needed, leave feedback and select the review status matching team workflow.

Users with Read permission or higher can comment on and approve PRs in Bitbucket Cloud. The person merging still needs Write or Admin permission and must satisfy merge conditions.

## 9. Addressing Feedback and Updating the PR

### 9.1. Developer Reads Feedback

The developer returns to the PR and reads comments and tasks. Categorize them:

- Must be fixed before merge.
- Needs clarification via reply.
- Can be tracked as separate follow-up work.
- Disagreement: explain with technical reasons and discuss with the reviewer.

Do not close tasks or resolve comments just to make the PR look clean. Resolve them only after addressing the issue or reaching agreement with the reviewer.

### 9.2. Updating on the Same Feature Branch

Switch back to the branch:

~~~bash
git switch feature/add-collaboration-workflow
git pull --ff-only
~~~

Update README based on feedback, for example adding a sentence requiring synchronization of the default branch before creating a feature branch. Then:

~~~bash
git diff --check
git diff -- README.md
git add README.md
git commit -m "docs: clarify branch preparation"
git push
~~~

Because the branch already has an upstream from the first push, you can run `git push` without re-specifying remote and branch.

### 9.3. Confirming the PR Updated

Return to the PR:

- The new commit appears in the Commits tab.
- The diff reflects the fix.
- Reviewers can see previous comments and the updated section.
- Addressed tasks are resolved as agreed.
- Approvals are re-evaluated according to active policy.

If the repository requires resetting approvals when the source branch changes, reviewers may need to re-review and re-approve. Never assume a previous approval always stays valid after new commits arrive.

## 10. Checking Merge Conditions

### 10.1. Pre-Merge Verification

Before merging, confirm:

- Source and destination are correct.
- The PR has no unresolved conflicts.
- Reviewers have completed their review.
- Required approval count is met.
- No open tasks remain if required by policy.
- Build/Pipeline status satisfies requirements if integrated.
- No out-of-scope changes exist.
- The merger has Write/Admin permission.

### 10.2. Branch Restrictions and Merge Checks

Repository admins can configure policies for the default branch or branch patterns.

Sample lab policy:

| Rule | Goal |
| --- | --- |
| Branch pattern: main | Applies to the default branch if named main |
| Restrict direct writes | Developers submit changes via PR |
| Merge access via PR | Only authorized users/groups can merge |
| Minimum approvals: 1 | At least one reviewer approves |
| No unresolved pull request tasks | No open tasks remain |
| Successful build required | Latest commit build must succeed if CI is integrated |

In Bitbucket Cloud, the ability to **enforce** merge checks depends on the plan. Some checks may only warn/suggest on non-Premium plans; blocking merges when checks fail may require Premium. Check the workspace's features and plan before treating a check as a hard barrier.

Branch restrictions and merge checks must be configured together. If developers still have direct push access to main, they can update the branch without going through the PR merge flow. For critical branches, restrict direct writes per policy and test using a developer account in the sandbox.

### 10.3. Configuring Policy in the Lab (Optional, Requires Repository Admin)

Only perform this if you have admin permission on the lab repository:

1. Open the repository.
2. Select **More actions (…) → Settings**.
3. Open **Branch restrictions**.
4. Add a restriction for the exact default branch.
5. Configure write/merge permissions by role.
6. Add merge checks suitable for the plan and lab goals.
7. Save and verify the rule applies to the right branch.
8. Sign in with a developer account to verify blocked/allowed behaviors.

If the workspace has project-level branch restrictions, check inherited rules before adding repository rules to avoid overlapping policies.

## 11. Merging the Pull Request

When all conditions are satisfied:

1. An authorized merger opens the PR.
2. Re-check the diff and approvals.
3. Select **Merge**.
4. Choose the merge strategy per team convention.
5. Check the option to close the source branch after merging.
6. Confirm the merge.
7. Record the PR URL/ID and merge commit in the ticket/lab evidence.

### 11.1. Choosing a Merge Strategy

| Strategy | Characteristics | When Suitable |
| --- | --- | --- |
| Merge commit | Creates a merge commit, preserves branch topology | Want clear branch history |
| Squash | Combines multiple commits into one commit on destination | Feature branch has many small commits, want clean history |
| Fast-forward | Advances destination branch to new commit if history permits | Team wants linear history |
| Rebase (in pre-merge workflow) | Replays feature branch commits onto updated base | Team enforces linear history conventions; requires following process |

Strategy names and options may vary by Bitbucket version/repository configuration. Use the team-mandated strategy. Do not force-push or rewrite history on shared branches without authorization.

### 11.2. Verifying on Bitbucket

After merging:

- The PR displays **Merged** status.
- The commit or merge commit appears on the destination branch.
- README on the default branch contains the “Collaboration Workflow” section.
- The source branch is closed or retained according to the chosen option.
- Post-merge build/pipeline runs properly if configured on the repository.

## 12. Synchronizing the Local Repository After Merge

On the developer machine:

~~~bash
git fetch origin
git switch DEFAULT_BRANCH
git pull --ff-only origin DEFAULT_BRANCH
git log --oneline --decorate -5
git status
~~~

Replace DEFAULT_BRANCH with the actual branch name. Confirm README contains the merged changes and the working tree is clean.

If you want to delete the local feature branch after confirming the merge:

~~~bash
git branch -d feature/add-collaboration-workflow
~~~

If the remote branch was kept and the team agreed to delete it:

~~~bash
git push origin --delete feature/add-collaboration-workflow
~~~

Delete a feature branch only after confirming the PR has merged and the branch is no longer needed for other work. Never delete the default branch or branches currently used by others.

## 13. End-to-End Workflow

~~~mermaid
flowchart TD
    A["Create Private project/repository"] --> B["Grant developer and reviewer permissions"]
    B --> C["Clone repository"]
    C --> D["Identify default branch"]
    D --> E["Create feature branch"]
    E --> F["Edit file and inspect diff"]
    F --> G["Commit and push branch"]
    G --> H["Create pull request"]
    H --> I["Reviewer reads diff, comments, and creates tasks"]
    I --> J{"Revisions needed?"}
    J -->|Yes| K["Developer updates, commits, and pushes"]
    K --> I
    J -->|No| L["Reviewer approves"]
    L --> M{"Merge checks pass?"}
    M -->|No| N["Address build, approvals, tasks, or conflicts"]
    N --> I
    M -->|Yes| O["Authorized person merges PR"]
    O --> P["Sync default branch and verify"]
~~~

This flow illustrates the core feedback loop: reviews may require multiple update rounds; each new commit pushed to the source branch updates the same PR.

## 14. Bitbucket Data Center Variations

Git and PR concepts are identical, though menu locations may differ from Cloud.

### 14.1. Creating a Repository

1. Open the project on Bitbucket Data Center.
2. Select **Create repository**.
3. Enter repository name and slug per conventions.
4. Choose appropriate initial access settings.
5. Create the repository.
6. Grant project/repository permissions to developers and reviewers per policy.
7. Use the HTTPS or SSH clone URL provided by the instance.

Data Center may include a context path in the URL, such as **/scm/PROJECT/repository.git**. Always copy the URL from the instance UI.

### 14.2. Branches and PRs

Branches can be created from the Bitbucket UI or Git CLI. To create a PR:

1. Open the repository.
2. Select **Create pull request** in the sidebar.
3. Choose the source branch and destination branch.
4. Inspect Diff and Commits.
5. Enter title/description and reviewers.
6. Create the PR.
7. Reviewers comment/approve; developer pushes new commits to the source branch to update the PR.
8. Merge when policy and permissions allow.

Different Data Center versions may support different draft PR features, reviewer rules, merge checks, and merge strategies. Check the documentation for the exact running version.

## 15. Common Error Scenarios

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Cannot see workspace/project | Signed into wrong account or not granted access | Verify account and workspace access |
| Cannot create repository | Lacks project/repository creation permission or slug conflict | Ask admin for permission or pick another name/slug |
| Clone reports repository not found | Wrong URL or missing Read permission | Re-copy Clone URL and check permissions |
| Clone/push reports authentication failed | Expired token, wrong username, or stale credential cache | Verify token type, scope, and credential helper |
| Push reports permission denied | Missing Write permission or branch restriction | Check repository permissions and branch policy |
| Branch already exists | Duplicate branch name | Fetch and use existing branch or choose a different name after checking |
| PR has no commits | Commits not pushed or wrong source branch chosen | Check git log, remote branch, and source/destination |
| PR diff includes unexpected files | Branch contains unrelated commits/changes | Check base branch, diff, and separate commits/branches |
| Cannot add reviewer | User lacks repository access or wrong account | Grant access and select the right account |
| Reviewer cannot see PR | Notifications/filters/workspace or permissions | Open PR list and check reviewer/account |
| Insufficient approvals | Merge check requires more approvals | Add appropriate reviewers and wait for approvals |
| Merge blocked | Conflicts, open tasks, failed build, or unmet checks | Read each check status and resolve the root cause |
| PR marked merged outside workflow | Direct push/merge commit to destination branch | Restrict direct writes and require merging via PR |
| Local still shows old code after merge | Default branch not fetched/pulled | Fetch and pull the right branch |
| Cannot delete local branch | Branch not merged or currently checked out | Switch to default branch, verify merge, then delete |
| Pipeline does not run | YAML/trigger/permission/runner misconfigured | Check Pipelines config and runner/integration |

## 16. Extended Practice — Enabling Merge Controls for the Default Branch

**Perform only on a lab repository and when you have repository admin permission.**

### Objective

Verify that changes to the default branch must go through a PR, undergo review, and satisfy configured merge conditions.

### Tasks

1. Open Repository settings → Branch restrictions.
2. Create a rule for the default branch.
3. Restrict direct writes by role.
4. Configure merge access via pull requests for authorized groups.
5. If the plan supports enforcement, require at least one approval.
6. If CI is present, require the latest commit build to succeed.
7. If policy includes a task check, require zero open tasks.
8. Create a test branch and a PR without enough approvals.
9. Verify merging is warned or blocked as expected by the plan.
10. Approve and satisfy the remaining conditions.
11. Merge the PR through the UI.
12. Confirm the default branch receives the commit.

### Expected Results

- Developers cannot push directly to the default branch if the rule is configured and applied.
- The PR displays approval/build/task statuses.
- The merger must hold appropriate permissions.
- Merge succeeds only when enforcement conditions for the plan and repository are satisfied.

If the Cloud workspace lacks Premium, some merge checks may only display warnings and still allow merging. Record results accurately based on the plan; do not conclude a policy is enforced just because a check is displayed.

## 17. Submission and Evaluation Criteria

### 17.1. Required Evidence

| Evidence | Content |
| --- | --- |
| E1 — Repository | Repository page showing workspace/project, name, and Private visibility |
| E2 — Permissions | List of developers/reviewers with granted permissions; mask sensitive emails if needed |
| E3 — Git clone | Redacted output of remote, branch, and repository status |
| E4 — Feature branch | Branch visible in Bitbucket and local Git |
| E5 — Commit | Commit message and changed files |
| E6 — Push | Branch on remote |
| E7 — Pull request | Source, destination, title, description, and reviewers |
| E8 — Review | Comments/tasks and approvals |
| E9 — Merge | PR in Merged state and commit appearing on default branch |
| E10 — Local verification | Git log and working tree after synchronization |

Do not capture or submit tokens, Authorization headers, passwords, private keys, or URLs containing secrets.

### 17.2. Rubric

| Criterion | Points |
| --- | ---: |
| Create correct project/repository, keep Private, and record default branch | 10 |
| Grant accurate permissions for developer/reviewer/admin | 10 |
| Clone and verify remote/working tree | 10 |
| Create branch following conventions and from latest default branch | 10 |
| Edit, inspect diff, and create clear commit | 15 |
| Push branch and verify remote | 10 |
| Create PR with correct source/destination and full description | 10 |
| Perform review, comments/tasks, and approval | 10 |
| Check merge conditions and merge with proper permissions | 10 |
| Synchronize local and provide safe evidence | 5 |
| **Total** | **100** |

Suggested passing score: **80/100**, with no critical errors involving access control or credential exposure.

### 17.3. Reflection Questions

1. Why should development not happen directly on the default branch?
2. How do the source branch and destination branch differ?
3. Why must a reviewer have access to the repository?
4. How does a comment differ from an approval?
5. Why might a new commit require re-reviewing an existing approval?
6. What good are merge checks if a branch still allows direct pushes?
7. When fetch succeeds but push fails, which permissions should you check?
8. After merging, why must you fetch/pull the local repository?
9. In a multi-developer team, why are branch naming and commit message conventions necessary?
10. Why should tokens never be stored in remote URLs or README files?

## 18. Lab Completion Checklist

### Repository and access

- [ ] Correct workspace and project selected.
- [ ] Repository created with Git and set to Private.
- [ ] Initial README exists.
- [ ] Default branch identified.
- [ ] Developer has Write permission.
- [ ] Reviewer has repository access.
- [ ] Only necessary individuals have Admin.

### Git workflow

- [ ] Cloned using the correct URL.
- [ ] Remote origin verified.
- [ ] Fetched and updated default branch.
- [ ] Created feature branch from latest default branch.
- [ ] Edited files within scope.
- [ ] Ran `git diff --check`.
- [ ] Commit message clearly describes the change.
- [ ] Pushed branch and verified on remote.

### Pull request and review

- [ ] Source/destination branches are correct.
- [ ] Title and description provide sufficient context.
- [ ] Added reviewers with access.
- [ ] Read diff and commits.
- [ ] Reviewer left comments/tasks as needed.
- [ ] Developer addressed feedback.
- [ ] Reviewer approved.
- [ ] Build and merge checks verified if present.

### Merge and verification

- [ ] Merger has Write/Admin permission.
- [ ] PR has no conflicts or unmet mandatory conditions.
- [ ] Merge strategy chosen per convention.
- [ ] PR displays Merged.
- [ ] Changes exist on the default branch.
- [ ] Local repository fetched/pulled.
- [ ] Working tree is clean.
- [ ] Evidence saved without exposing secrets.

## Official Atlassian Documentation

- [Create a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-in-bitbucket-cloud/): creating repositories, choosing workspace/project, visibility, and README.
- [Create and push a branch](https://support.atlassian.com/bitbucket-cloud/docs/create-and-push-a-branch/): creating branches, checkout, commit, and push.
- [Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/): branch conventions and creating branches via UI/Git.
- [Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/): choosing source/destination, PR description, and reviewers.
- [Review a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-a-pull-request/): viewing diffs, commenting, and approving/declining.
- [Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/): inline comments, tasks, review status, and marking files as viewed.
- [Merge a pull request in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request-in-bitbucket-cloud/): merge strategies, handling behind branches, and conflicts.
- [Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): branch restrictions, default reviewers, merge strategies, and PR descriptions.
- [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): approvals, tasks, successful builds, and Premium requirements.
- [Create a pull request — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/create-a-pull-request-776640384.html): PR workflow on Data Center; cross-check with instance version.
- [Pull requests — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/pull-requests-776639997.html): branch workflow, review, and merging on Data Center.

> **Expected outcome:** The lab repository now has a feature branch and a pull request that was reviewed, approved, and merged into the default branch. Learners must be able to explain the permissions of each role, the Git steps performed, and the conditions verified before merging.
