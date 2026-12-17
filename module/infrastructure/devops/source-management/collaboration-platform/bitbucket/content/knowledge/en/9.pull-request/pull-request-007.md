# Adding Reviewers and Managing Participants

## Lesson Objectives

In the **COLLABORATION_BITBUCKET** module, a pull request (PR) is where the team discusses and evaluates changes before integrating code into the destination branch. A PR can involve the author, reviewers, commenters, approvers, watchers following notifications, and automated systems such as Bitbucket Pipelines, webhooks, runners, or Jira.

Choosing the right reviewers ensures code is evaluated by people who understand the modified area. Tracking participants properly tells the team who is actively contributing feedback and what the review status is. These two concepts are related, yet not synonymous.

After this lesson, you will be able to:

1. Distinguish **author**, **reviewer**, **participant**, and **watcher** on a PR.
2. Add or remove reviewers both during PR creation and on an already-open PR in Bitbucket Cloud.
3. Configure **Default reviewers** at the repository/project level and use **CODEOWNERS** to suggest reviewers based on modified files.
4. Track participants, comments, tasks, approval statuses, and notifications within a PR.
5. Combine reviewers with merge checks, branch restrictions, and CI/CD to verify changes before merging.
6. Troubleshoot cases where an intended reviewer does not appear, fails to receive notifications, or cannot be removed from the reviewer list.

> **Scope:** This lesson applies to **Bitbucket Cloud** at https://bitbucket.org. Bitbucket Data Center has its own UI and REST APIs. Workspace, repository, branch, and user names in examples are fictitious. Menu placements may change with UI updates; locate the equivalent feature if display labels differ.

## 1. Distinguishing Roles in a Pull Request

### 1.1. Author, Reviewer, Participant, and Watcher

| Role / Concept | Meaning | How It Appears |
| --- | --- | --- |
| **Author** | Person who created the PR, responsible for describing changes and responding to reviews | Author field of the PR |
| **Reviewer** | Person explicitly assigned to inspect changes, comment, and approve | **Reviewers** list |
| **Participant** | Person who took part in the PR exchange; may be an assigned reviewer or someone unassigned who commented/approved | **Participants** list/field |
| **Watcher** | Person subscribed to updates to receive notifications | Can choose **Unwatch** to stop following |

**Reviewers are a subset within PR collaboration activity.** Someone added as a reviewer becomes a participant; someone who only comments or approves without being assigned as a reviewer may also appear in the participants list.

Distinguish clearly:

- **Reviewer assignment** is an explicit review task assignment. Assigned users appear in the Reviewers list and receive notifications.
- **Participant** describes anyone who has participated in discussion/review. This list is broader than reviewers.
- **Watcher** is a notification subscription; watching a PR does not automatically make someone a reviewer.
- **Repository permission** governs source code access. Being mentioned or appearing on a PR does not automatically grant read access to a private repository.

### 1.2. Required Access Permissions

Anyone selected as a reviewer must have access to the corresponding repository. For private repositories, confirm they have been granted permissions via workspace, project, group, or repository settings.

According to Bitbucket Cloud documentation, users with **Read permission or higher** can view, comment on, and approve PRs. The ability to write code or merge still depends on Write permissions, branch restrictions, and merge policies.

Therefore, **being able to review does not equal having merge permission**. A team can assign review to a specialist with Read-only access while reserving merge authority for maintainers.

### 1.3. Example of a PR with Multiple Reviewers and Participants

~~~text
PR: payments-api#42

Author:
  Minh Nguyen

Reviewers:
  Lan Tran       — Backend reviewer
  An Pham        — Security reviewer

Participants:
  Lan Tran       — Reviewer, approved
  An Pham        — Reviewer, reviewing
  Hoa Le         — Commented on API contract, not assigned as reviewer
  Minh Nguyen    — Author, replied to comments

Watchers:
  Release team   — Subscribed to notifications
~~~

The example illustrates activity organization. The actual participant list is recorded by Bitbucket from PR interactions; watcher is a separate notification subscription state.

## 2. Adding Reviewers When Creating a Pull Request

### 2.1. Preparing Before Choosing Reviewers

Before creating a PR, the author should prepare:

- **Source repository/branch:** where the commits to review reside.
- **Destination repository/branch:** where changes will be integrated.
- **Title and description:** purpose, scope, testing approach, risks, and ticket links.
- **Diff/Commits:** the changes reviewers need to inspect.
- **Appropriate reviewers:** people who understand the modified component, have repo access, and have availability to review.

Do not add reviewers just to pad numbers. One reviewer who understands the code and has ownership is far more valuable than many reviewers lacking context.

### 2.2. Adding Reviewers During PR Creation

Steps on Bitbucket Cloud:

1. Open the repository containing the branch with changes.
2. Select **Create → Pull request** under **This repository**.
3. Verify **Source** and **Destination** to confirm the right repository/branch.
4. Enter **Title** and **Description**. The description should state the goal, key changes, testing, risks, and areas for reviewers to focus on.
5. In the **Details** section on the right sidebar, locate **Reviewers** and select **Add reviewer**.
6. Search by name/username of the workspace member, select the right person, and verify the added list.
7. Re-check **Diff** and **Commits** to ensure no unintended edits are present.
8. Select **Create pull request** to create the PR.

When a PR is created with reviewers, Bitbucket sends email notifications to assigned reviewers. They can also find review requests under **Your work → Pull requests to review**.

### 2.3. Adding or Removing Reviewers on an Open PR

If a PR already exists and you need to add or replace a reviewer:

1. Open the PR on Bitbucket Cloud.
2. Look at the **right sidebar** on the main PR page.
3. Under **Reviewers**, choose **Add reviewer** to add someone new.
4. Search and select a member who has repository access.
5. To unassign a reviewer, use the remove action next to their name in the reviewer list.
6. Verify the updated reviewer list and review statuses afterward.

**UI note:** Bitbucket Cloud removed the separate **Update pull request** page in 2024. Adding and removing reviewers is now done directly on the main PR page in the sidebar's Reviewers section. If following older guides referencing Update/Edit PR pages, use the current PR sidebar instead.

**Do not confuse removing a reviewer with deleting a participant:** someone who already commented or approved may remain in history/participants after being unassigned as a reviewer. Removing the assignment does not delete prior comments, tasks, approvals, or recorded activity.

## 3. Selecting Reviewers by Change Type

### 3.1. Suggested Assignment Matrix

| Change Type in PR | Reviewers to Consider | What to Inspect |
| --- | --- | --- |
| API/service logic | Service maintainer | Business logic, error handling, API compatibility |
| Authentication & authorization | Security owner or identity lead | Access control, authentication, sensitive data |
| Database/schema/migration | Database owner | Backward compatibility, migration, rollback, data safety |
| UI/frontend | Frontend owner or design-system maintainer | UI behavior, accessibility, shared components |
| `bitbucket-pipelines.yml`, build scripts | DevOps/build owner | Triggers, secrets, runners, artifacts, deployments |
| Webhooks/integrations | Integration owner | Payloads, retries, idempotency, API scopes |
| Documentation | Documentation owner or product maintainer | Accuracy, followability, links |

Assign reviewers based on **modified files and scope**. A PR altering Pipelines configuration may need a DevOps reviewer even if most of the diff lives in a Backend repository.

### 3.2. Reasonable Number of Reviewers

There is no single number that fits every PR:

- Small, low-risk PR: one reviewer familiar with the modified area.
- PR affecting multiple components: primary reviewer plus domain specialist for risky sections.
- Security, data, or release changes: add responsible governance reviewers per organizational policy.

More reviewers do not automatically improve quality. Assigning too many reviewers can diffuse responsibility or introduce unnecessary wait times. Distinguish **those who must approve** from **those who only need to be informed or join discussion**.

## 4. Automatically Adding Reviewers via Default Configurations

When a repository sees frequent PRs or always requires the same maintainer group to inspect changes, configuring **Default reviewers** lets Bitbucket add reviewers automatically instead of relying on authors to select them manually every time.

### 4.1. Default Reviewers at the Repository Level

A user with repository admin rights can:

1. Open the repository.
2. Select **Repository settings**.
3. Under **Pull requests**, open **Default reviewers**.
4. Enter the username or member name and select **Add**.
5. Confirm the added user has access to the repository.
6. Create a test PR to verify default reviewers are added automatically.

Repository default reviewers apply to new PRs in that repository. This is a default reviewer assignment mechanism—**not** a new access grant, and it does not force that person to approve.

### 4.2. Default Reviewers at the Project Level

If multiple repositories in the same project share a common reviewer group:

1. In the sidebar, locate the project name.
2. Select **More actions (…) → Settings**.
3. Under **Pull Requests**, open **Default reviewers**.
4. Select **Add reviewers**.
5. Add appropriate workspace members.
6. Verify repositories inside the project inherit default reviewers as configured.

Project-level reviewers must be **members of the workspace containing the project** and have at least **Read project permission**. Project default reviewers apply to PRs in repositories belonging to the project unless overridden by repository settings.

### 4.3. Comparing Manual and Automated Configurations

| Mechanism | Scope | When to Use |
| --- | --- | --- |
| Manually added reviewers on PR | One specific PR | PR needs a subject-matter expert based on its content |
| Repository Default reviewers | New PRs in one repository | Every PR requires repository maintainers |
| Project Default reviewers | PRs across repositories in a project | Project shares common reviewers across multiple repos |
| CODEOWNERS | Reviewers based on changed file paths | Repository has multiple teams owning different code areas |

**Default reviewers and CODEOWNERS complement each other:** reviewers from both mechanisms can appear together on a PR. If the same person is selected by multiple rules, inspect the effective list to avoid miscounting required reviewers.

## 5. Using CODEOWNERS to Suggest Reviewers by File Path

### 5.1. How Does CODEOWNERS Work?

Bitbucket Cloud supports a **`.bitbucket/CODEOWNERS`** file mapping source paths to individual owners or groups. When a PR is created, Bitbucket reads rules from the PR's **destination branch** and adds matching reviewers based on the modified files.

This works well when a repository spans multiple ownership areas:

- `src/payments/` belongs to the Payments team.
- `src/identity/` belongs to the Identity team.
- `bitbucket-pipelines.yml` belongs to the DevOps team.
- `docs/` belongs to the Documentation team.

### 5.2. CODEOWNERS Example

Create `.bitbucket/CODEOWNERS` in the repository:

~~~text
# Default reviewers for the entire repository
* @team-platform/backend-reviewers

# Payment files
/src/payments/** @team-platform/payments-reviewers

# Authentication files
/src/identity/** @team-platform/identity-reviewers

# CI/CD configuration
/bitbucket-pipelines.yml @team-platform/devops-reviewers

# Documentation
/docs/** @team-platform/docs-reviewers
~~~

Group references use the `@workspace-slug/group-slug` format. Individual usernames or emails can also be specified per Atlassian-supported syntax.

**Important rules:**

- CODEOWNERS must reside inside the `.bitbucket` directory at the repository root.
- Rules are read from the **destination branch**; e.g., for a PR targeting `main`, Bitbucket reads CODEOWNERS from `main`.
- Rule order matters; the **last matching rule takes higher precedence** for a given path.
- If a PR modifies multiple file groups, multiple rules may match and add different reviewer groups.
- Reviewers from Default reviewers and Code owners are combined per policy; do not treat CODEOWNERS as a complete replacement for default reviewers.

### 5.3. Example Determining Reviewers from Diff

Suppose a PR modifies:

~~~text
src/payments/retry.ts
bitbucket-pipelines.yml
docs/retry-policy.md
~~~

Corresponding ownership areas:

| Modified File | Suggested Reviewer Group |
| --- | --- |
| `src/payments/retry.ts` | `payments-reviewers` |
| `bitbucket-pipelines.yml` | `devops-reviewers` |
| `docs/retry-policy.md` | `docs-reviewers` |

The PR can receive reviewers from multiple groups because the diff touches several ownership zones. Authors should still verify the final list to ensure suitable reviewers are included and no unauthorized users gain access.

### 5.4. Reviewer Groups and Selection Strategies

CODEOWNERS can reference workspace groups; Bitbucket Cloud supports member selection strategies such as:

- `all`: adds every eligible member in the group.
- `random(N)`: picks N members randomly.
- `least_busy(N)`: prioritizes members currently carrying fewer open review requests.

If no strategy is specified, the default selection may pick one member from the group. Choose a strategy based on whether the whole team must review or workload should be distributed. Avoid `all` on large groups if every PR does not truly need the entire group.

## 6. Managing Participants During Review

### 6.1. Participants Is Not a Second Reviewer List

In Bitbucket Cloud, PR metadata keeps two separate lists:

- **Reviewers:** people explicitly assigned as reviewers.
- **Participants:** people who have interacted with the PR. This list can include both assigned reviewers and unassigned users who commented or approved.

For example, a QA engineer not chosen as a primary reviewer jumps into the PR to comment on test cases. That person can appear in participants after joining the discussion, even though their name is not in Reviewers.

Participants is not a permission group and does not grant repository access.

### 6.2. Tracking Activity and Discussions on the PR

Open the PR and use these areas:

| Area | Used For |
| --- | --- |
| **Overview / Activity** | Tracking comments, updates, commits, statuses, and participant actions |
| **Files changed** | Inspecting file-by-file diffs and commenting directly on code lines |
| **Reviewers** | Checking assigned reviewers and approval statuses |
| **Comments** | Finding unresolved, resolved, or outdated comments |
| **Tasks** | Tracking required fixes before merging |
| **Commits** | Verifying the latest commit on the source branch and change history |

Comments can be made at three levels:

1. **Overall PR:** general feedback on design or implementation approach.
2. **File:** remarks on the contents of a single file.
3. **Code line:** pinpointing a specific issue at an exact line.

Use `@mention` to draw the right person's attention. Mentioning provides notification and discussion context; it **does not automatically add that person to Reviewers**. If you need to assign formal review responsibility, add them to the Reviewers list.

### 6.3. Creating Tasks to Track Feedback

When a reviewer discovers an issue that must be fixed:

1. Comment on the PR or code line.
2. Create a **Task** linked to the required change.
3. State clear requirements and completion criteria.
4. Author updates code and pushes new commits.
5. Reviewer verifies the change and resolves the task when satisfied.

Tasks are useful for separating conversational feedback from mandatory pre-merge fixes. Repository admins can configure merge checklists requiring all tasks to be resolved prior to merging.

### 6.4. Notifications and Unwatch

When a workspace member is added as a reviewer, Bitbucket sends an email notification. After the initial notice, reviewers may continue receiving emails when:

- The author updates the PR.
- Someone adds a comment.
- Another reviewer approves.
- The PR is merged.

If someone wants to stop receiving follow-up notifications, they can choose **Unwatch** on the PR. Keep in mind:

- **Unwatch** only changes notification tracking.
- Unwatching does not automatically remove the user from the reviewer list.
- Removing a reviewer does not delete recorded comments or activity.
- Someone simply watching a PR is not necessarily a reviewer.

## 7. Performing Reviews and Managing Approval Status

### 7.1. Reviewer Workflow

A reviewer should:

1. Open the PR from **Your work → Pull requests to review** or the repository's PR page.
2. Check source branch, destination branch, description, and latest commit.
3. Open **Files changed** to read the diff.
4. Inspect logic, edge cases, error handling, security, performance, and tests.
5. Comment directly on the PR/file/line; create tasks when concrete action is required.
6. Use **Start review** to batch multiple comments/tasks into a single review pass.
7. Review pending comments/tasks, then choose **Finish Review** and the appropriate review status.
8. Select **Approve** once satisfied with the changes and critical items are resolved.

When a reviewer approves, an approval checkmark appears beside their name in Reviewers. If the PR receives new commits after a review, reviewers should re-inspect modified parts and confirm their approval still applies to the latest commit.

### 7.2. Reviewer Assignment Does Not Automatically Enforce Merge Rules

Adding a reviewer to a PR only designates who is requested to review. It **does not automatically guarantee** the PR must receive approval before merging.

To enforce merge conditions, repository admins must configure **merge checks** and **branch restrictions**:

- Minimum required approvals.
- Zero unresolved tasks.
- Successful builds/tests on the latest commit.
- Restrictions on who can merge or push directly to the target branch.

Bitbucket Cloud Premium lets repository admins block merging if a PR lacks the configured number of approvals. If checks only display warnings or suggestions without enforcement enabled, reviewer assignment alone cannot prevent merging. Always verify actual blocking capability based on service plan and repository settings.

### 7.3. Distinguishing Three Common States

| Situation | Meaning |
| --- | --- |
| **Reviewer added** | The person has been assigned to review; does not mean they have read or approved |
| **Reviewer approved** | The person confirmed the changes meet requirements from their review perspective |
| **PR eligible to merge** | Approvals, tasks, builds, branch policies, and merge permissions all satisfy repository requirements |

Never infer a PR is eligible to merge just because all reviewers were added or one reviewer approved.

## 8. Inspecting Participants via Bitbucket Cloud REST API

### 8.1. Reading Details of a PR

The Bitbucket Cloud REST API returns both **`reviewers`** and **`participants`** fields inside a pull request object. The endpoint to read PR details is:

~~~http
GET https://api.bitbucket.org/2.0/repositories/WORKSPACE/REPO_SLUG/pullrequests/PR_ID
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
~~~

Replace `WORKSPACE`, `REPO_SLUG`, and `PR_ID` with actual values. The token must hold appropriate pull request read scope; never embed tokens in source code, URLs, or logs.

When inspecting the response:

- `reviewers` lists users assigned as reviewers.
- `participants` lists users who participated in the PR.
- `author` holds PR author information.
- `state` shows PR status such as OPEN, MERGED, or DECLINED.

This is useful for reporting or auditing PRs in automation. To retrieve full participant/reviewer details for a specific PR, call the PR detail endpoint rather than relying solely on summary list endpoints.

### 8.2. Distinguishing Cloud and Data Center REST APIs

Bitbucket Data Center exposes separate REST APIs to read or assign participant roles. Do not copy endpoints like `/projects/{projectKey}/repos/{repoSlug}/pull-requests/{id}/participants` into Bitbucket Cloud.

In **Bitbucket Cloud**, participants and reviewers are represented inside the PR object; adding/removing reviewers follows Cloud's own UI and API workflows. Do not treat participants as a workspace account needing permission grants or as a user list that can be independently scrubbed from PR history.

### 8.3. Checking Effective Default Reviewers

When a PR auto-adds unexpected reviewers, inspect both repository and project configurations. The Cloud REST API provides an **effective default reviewers** endpoint showing repository-level default reviewers combined with those inherited from the project:

~~~text
GET /2.0/repositories/{workspace}/{repo_slug}/effective-default-reviewers
~~~

This is a read-only configuration inspection endpoint. Modifying default reviewers via API requires appropriate repository admin permissions; never grant an Admin-scoped token to a job that only needs to read reviewer lists.

## 9. Real-World Scenarios

### Scenario A — PR Changing Payment Logic

PR `payments-api#42` updates transaction retry logic and adjusts several tests:

- **Author:** Minh, developer responsible for the change.
- **Primary reviewer:** Lan, Payments maintainer.
- **Additional reviewer:** An, responsible for security checks.
- **Other participant:** Hoa, QA, commenting on test cases; Hoa can appear in participants without being assigned as a reviewer.
- **Watcher:** release team subscribed to notifications.

Appropriate workflow:

1. Minh creates the PR, adding Lan and An to Reviewers.
2. Lan inspects retry logic and comments on the diff.
3. An inspects data handling and access controls.
4. Hoa joins to comment on test cases.
5. Minh adds tests and pushes a new commit.
6. Reviewers inspect the new commit, resolve tasks, and approve.
7. Merge checks verify approvals/builds/tasks; an authorized maintainer performs integration.

### Scenario B — PR Touching Multiple Code Areas

PR `platform-api#58` modifies:

~~~text
src/payments/retry.ts
src/identity/token.ts
bitbucket-pipelines.yml
docs/release.md
~~~

If the repository uses CODEOWNERS, Bitbucket can suggest reviewers from Payments, Identity, DevOps, and Documentation groups. The author should verify the final list to confirm appropriate reviewers and ensure no out-of-scope users gain unintended access.

### Scenario C — Reviewer No Longer Appropriate

A reviewer was initially added as the area owner, but after opening the PR, the team determines another specialist is needed:

1. Open the PR and check Reviewers in the sidebar.
2. Add the replacement reviewer who has repository access.
3. Clearly communicate the scope needing review and what was already reviewed.
4. If the previous reviewer already commented/approved, preserve discussion history for the audit trail.
5. Remove the previous reviewer if appropriate and hand off remaining review work to the replacement.

If Bitbucket blocks removing a reviewer due to existing review state, check the approval/request-changes status and coordinate with the reviewer or administrator per support workflow. Never view removing a reviewer's name as a way to erase approval history.

## 10. Troubleshooting Common Errors

| Symptom | Possible Cause | Check / Resolution |
| --- | --- | --- |
| Cannot find person in **Add reviewer** | User lacks repository access, is not a workspace member, or wrong account selected | Verify Atlassian account and Read permission on repository/project |
| Default reviewer does not appear | Default reviewers not configured, user lacks permission, or PR belongs to another repo/project | Check Repository settings and Project settings; inspect effective default reviewers |
| CODEOWNERS does not suggest reviewers | File not at `.bitbucket/CODEOWNERS`, syntax error, or missing from destination branch | Check file location, patterns, and PR destination branch |
| Mentioned user does not appear in Reviewers | Mention only adds notification/discussion context, does not assign reviewer | Add the person under Reviewers if assigning formal review |
| Commenter is missing from Reviewers | Commenting can add them to participants without assigning them as reviewer | Distinguish participant from reviewer; manually add reviewer if needed |
| Reviewer does not receive email | Notifications filtered, email settings, or user clicked Unwatch | Check email/notification preferences and watch status |
| Removing reviewer fails | Reviewer holds review state or PR state disallows the edit | Check approval/request-changes status and handle through proper review flow |
| PR has reviewers yet merges without enough approvals | Required merge check disabled or plan does not support enforcement | Inspect merge checks, branch restrictions, and Bitbucket plan |
| Participants and Reviewers show different people | Participants includes unassigned commenters/approvers | Read each list for its intended purpose; do not treat as a sync bug |
| Reviewer cannot open private PR | Mentioned or listed in PR metadata without repository permissions | Grant appropriate access via workspace/project/repository before assigning review |
| Reviewer approved an older commit | Source branch received new commits after review | Inspect new diff, ask reviewer to re-check edits and confirm current state |

## 11. Practice Exercise: Adding Reviewers and Tracking Participants

### Preparation

Use a **sandbox** repository with a test branch and a learner account plus at least one other member holding Read permission. Never modify live PRs serving real releases.

### Part A — Create PR and Add Reviewer

1. Create branch `feature/reviewer-lab` and commit a small documentation update.
2. Open the repository → **Create → Pull request**.
3. Choose source `feature/reviewer-lab` and destination as the sandbox target branch.
4. Enter title `docs: practice reviewer assignment` and a purpose description.
5. Under **Details → Reviewers**, add a member with Read permission.
6. Create the PR and verify the member appears in Reviewers.
7. Check email/notifications or ask the reviewer to confirm the PR appears under **Pull requests to review**.

### Part B — Add Participant Through Review Activity

1. Another member with Read access opens the PR.
2. Open **Files changed** and comment on a changed line.
3. Optionally use `@mention` to ask the author for clarification.
4. Create a task describing an item to check, e.g., `Add example for timeout error case`.
5. Author replies and pushes an additional commit.
6. Check Reviewers and participants: the commenter can appear in participants even without being assigned as a reviewer.

### Part C — Configure Default Reviewers

If the learner holds sandbox admin rights:

1. Open **Repository settings → Pull requests → Default reviewers**.
2. Add a maintainer with repository access.
3. Create a new PR from another branch.
4. Verify the default reviewer is added automatically.
5. If a sandbox project is available, try configuring Project default reviewers and compare scope against repository default reviewers.

If lacking admin rights, simply read the configuration and explain the expected outcome; do not request Admin privileges solely to finish the lab.

### Part D — CODEOWNERS (Optional)

1. Create `.bitbucket/CODEOWNERS` on the sandbox destination branch.
2. Add a rule for a documentation or test code directory.
3. Commit the file to the destination branch per team workflow.
4. Create a new PR modifying a file matching the specified path.
5. Verify Bitbucket suggests reviewers based on CODEOWNERS.

### Expected Results to Verify

| Item | Pass Criterion |
| --- | --- |
| New PR | Accurate source/destination, clear title/description |
| Reviewer | Member with Read permission added to list |
| Participant | Commenter appears in participants without needing reviewer assignment |
| Activity | Comments/tasks display on the PR |
| Notification | Reviewer receives notification or locates PR in Pull requests to review |
| Default reviewer | New PR auto-adds users per configuration |
| CODEOWNERS | Reviewers suggested based on modified files and destination branch |
| Merge policy | Knows how to inspect approval/build/task requirements before merging |

### Self-Check Questions

1. Does someone `@mentioned` in a comment automatically become a reviewer?
2. Can a user with Read-only permission comment on and approve a PR? Does that mean they can merge?
3. How do Participants differ from Reviewers?
4. If you remove a reviewer who already commented and approved, is their activity history deleted?
5. How do Project Default reviewers differ from Repository Default reviewers?
6. Why must CODEOWNERS exist on the PR's destination branch?
7. Does having a default reviewer added guarantee the PR must receive approval before merging?
8. Does Unwatch remove a user from the Reviewers list?
9. When the API returns both `reviewers` and `participants`, why can the two lists differ?
10. When a PR lacks approvals yet can still be merged, which merge checks and branch restrictions should you check?

### Completion Checklist

- [ ] I can distinguish Author, Reviewer, Participant, and Watcher.
- [ ] I know how to add/remove reviewers when creating a PR and on an open PR page.
- [ ] I know reviewers require repository access permissions.
- [ ] I understand participants can include unassigned commenters/approvers.
- [ ] I know how to track Activity, comments, tasks, notifications, and Unwatch.
- [ ] I know how to configure Repository Default reviewers and Project Default reviewers.
- [ ] I understand the location and usage of `.bitbucket/CODEOWNERS`.
- [ ] I know default reviewers do not automatically enforce approval on merge.
- [ ] I know how to inspect reviewer/participant lists via the Bitbucket Cloud PR detail REST API.
- [ ] I know how to distinguish Bitbucket Cloud APIs from Bitbucket Data Center participant APIs.

## Official References

- [Atlassian — Create a pull request](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/): creating PRs, selecting source/destination, and preparing content.
- [Atlassian — Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/): authors, reviewers, notifications, approvals, Default reviewers, and CODEOWNERS.
- [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/): Activity feed, diff, comments, tasks, reviews, and approvals.
- [Atlassian — Add default reviewers to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-default-reviewers-to-a-project/): project-level default reviewers and member/permission prerequisites.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): repository-level Default reviewers and PR settings.
- [Atlassian — Set up and use code owners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-code-owners/): CODEOWNERS, groups, teams, and reviewer selection strategies.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): approval, build, and merge condition requirements.
- [Atlassian Developer — Bitbucket Cloud REST API: Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/): PR detail, reviewers, participants, and default reviewers APIs.
- [Atlassian — Event payloads](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/): reviewers and participants fields in Pull Request payloads.
- [Atlassian — Bitbucket Cloud is removing the Update pull request page](https://community.atlassian.com/forums/Bitbucket-articles/Bitbucket-Cloud-is-removing-the-Update-pull-request-page/ba-p/2730344): announcement removing the separate Update page and moving reviewer edits onto the main PR page.

> **Takeaway:** A reviewer is assigned to inspect; a participant has engaged in the exchange; a watcher follows notifications. **Assign reviewers explicitly, use Default reviewers/CODEOWNERS for automated suggestions, track participants via PR activity, and rely on merge checks to enforce code integration conditions.**
