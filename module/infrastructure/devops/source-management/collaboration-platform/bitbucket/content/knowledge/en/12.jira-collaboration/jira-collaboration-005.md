# Using Smart Commits with Comments, Time Logging, and Transitions

When a development team uses **Bitbucket** for Git management and **Jira** for work tracking, commits typically need to be associated with their corresponding requirements. **Smart Commits** further allow developers to perform specific Jira actions **directly from Git commit messages**: adding comments, logging work time, and executing a valid **workflow transition**. This lets implementers update progress right as code changes are authored, reducing repetitive data entry.

This lesson belongs to the **Jira and Collaboration** chapter of the **COLLABORATION_BITBUCKET** module. It connects development workflows across workspaces, repositories, branches, pull requests (PRs), code review, merge checks, Bitbucket Pipelines, webhooks, runners, and security with Jira issue/work item tracking. Content focuses on **Bitbucket Cloud connected to Jira Cloud**; a dedicated section explains conditional applicability to Bitbucket Data Center.

> **Important principle:** Recording an issue key in a commit to **link code to a task** differs from performing a **Smart Commit action**. Only when the repository is linked and has Smart Commits enabled, syntax is valid, the commit is synced, and the identified user holds appropriate Jira permissions can operations like `#comment`, `#time`, and `#start-progress` be processed. **A successful Git commit/push does not guarantee the Jira action succeeded.**

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the data flow from **Git commit → Bitbucket → Jira integration → Jira work item** and its prerequisites.
2. Write Smart Commits syntax with **issue key**, `#comment`, `#time`, and **workflow transition name**.
3. Create comments, record work logs, and transition Jira statuses using practical commit examples.
4. Combine multiple commands on a single line or across multiple lines without causing the parser to skip commands.
5. Distinguish a **workflow transition** from a target status and verify valid transition names before use.
6. Verify **commit author/committer email**, Jira permissions, time tracking, and outcomes after pushing.
7. Recognize limitations when using Smart Commits across branches, PRs, CI/CD, forks, and security-sensitive environments.
8. Diagnose situations where commits appear in Jira without comments, work logs, or status changes.

## 2. How Do Smart Commits Work?

**Smart Commits** use special syntax inside a **Git commit message** to instruct Jira to act on a work item/issue. Atlassian describes three action categories:

| Command Group | Typical Syntax | Effect in Jira |
| --- | --- | --- |
| **Comment** | `PAY-241 #comment Added tests for coupon codes` | Adds a **comment** on work item `PAY-241` |
| **Time logging** | `PAY-241 #time 1h 30m Added unit tests` | Creates a 1 hour 30 minute **work log** with description |
| **Transition** | `PAY-241 #start-progress` | Executes the transition named **Start Progress**, if permitted by workflow |

Not every token after `#` is a valid Smart Commits command. For the **transition** group, you must use **a transition action name existing in the issue's workflow**, as there is no universal `#transition In Progress` command valid for all projects.

### Processing Flow from Git to Jira

~~~mermaid
sequenceDiagram
    participant D as Developer / Local Git
    participant B as Bitbucket
    participant I as Jira integration / DVCS
    participant J as Jira work item
    D->>D: git commit -m "PAY-241 #comment ..."
    D->>B: git push to linked repository
    B->>I: Commit synced via connection
    I->>I: Locate issue key, parse Smart Commit
    I->>I: Map email and verify permissions
    I->>J: Comment / Work log / Transition if valid
    J-->>D: Inspect activity, work log, status
~~~

Branch `feature/PAY-241-coupon`, PR titles, or ticket links help Jira display **development information**. However, **putting an issue key in a branch name does not trigger `#time` or `#comment`**: Smart Commit actions are declared inside processed **commit messages**.

### Distinguishing Checkpoints

| Checkpoint | What Definitely Happened? | What Is Not Yet Guaranteed? |
| --- | --- | --- |
| Writing commit message locally | Only prepares text for Git to store | No Jira update yet |
| `git commit` succeeds | Local commit created | Jira may not have received commit |
| `git push` succeeds | Bitbucket remote received commit, if pushed to right repo | Smart Commits may be pending sync or failing |
| Jira shows commit in Development | Commit/issue key was linked | Comment, work log, or transition may not have executed |
| Jira displays new comment/work log/status | Corresponding action was processed | Does not mean code passed PR review/merge checks |

**Do not treat Jira auto-transitioning to Done/Resolved as proof the PR merged or the app deployed.** Smart Commits can be processed from commits pushed to a **feature branch** before anyone reviews the code.

## 3. Prerequisites: Connecting Bitbucket and Enabling Smart Commits

### 3.1. Bitbucket Cloud Connected to Jira Cloud

Per the official integration guide:

1. Ensure you have a **Bitbucket Cloud workspace** containing the repository to link and a **Jira Cloud site** tracking the team's work.
2. The setup account needs **workspace admin** rights on Bitbucket; **Jira administrator** rights are typically needed to manage links and DVCS accounts.
3. In Bitbucket, open workspace → **Settings → Workspace settings → Atlassian integrations → Jira**.
4. Select the Jira Cloud site to connect and click **Connect**; complete **Grant access** in both directions per the UI.
5. Confirm repository sync and **Enable Smart Commits** options during the linking flow.
6. Go to Jira admin → **DVCS accounts** to verify the Bitbucket workspace/repositories appear in the linked list.
7. Check the **Smart Commits** checkbox on **the exact repository** to use; new repositories in a linked workspace may be enabled by default, though a Jira admin can turn them off.

Depending on the Jira Cloud UI version, the path may appear under **Administration → Applications/Products → DVCS accounts** or the **Development / Connections** page. Menu label variations do not alter the core requirement: **valid connection + synced repo + Smart Commits enabled**.

### 3.2. Toggling per Repository

In **DVCS accounts**:

- Jira admins can select an account/workspace to configure the default **Enable Smart Commits on new repositories**.
- For existing repositories, **Smart Commits can be checked or unchecked** per repository row.
- **Changing the default setting** for new repositories does not mean all older repositories automatically adopt the same state; inspect each needed repo individually.
- If a repository moves workspaces or loses its link, re-verify sync and permissions.

**Do not enable in production** merely to test syntax: Smart Commits alter Jira data using commit identities. Administrators must assess risk and authorize per organizational policy.

### 3.3. Specific Jira Permissions per Command

| Operation | Minimum Prerequisites to Check |
| --- | --- |
| Display commit in Jira | Connection/sync active, recognizable issue key, accessible work item |
| `#comment` | Commit email maps uniquely to a Jira user who has **comment** permission on the work item |
| `#time` | **Time tracking** enabled; user has **Log work** permission, work item permits work logging |
| Workflow transition | User has **Transition issues/work items** permission, transition valid from current status, not blocked by conditions/validators |
| Sync from private repository | Jira–Bitbucket connection properly authorized; no reason to make the repo public |

**Commit identity is a critical prerequisite.** Atlassian requires the **committer email address in Git metadata** to match **exactly one Jira user** authorized to perform the action. Misconfigured Git users, masked/hidden emails, or multiple Jira users sharing an email can cause Smart Commits to fail even when code pushes cleanly.

## 4. General Syntax and Parser Rules

Atlassian pattern:

~~~text
<optional text> <ISSUE_KEY> <optional text> #<COMMAND> <optional arguments>
~~~

Simple examples:

~~~text
PAY-241 #comment Added tests for coupon codes
PAY-241 #time 45m Review expired coupon edge cases
PAY-241 #start-progress
~~~

| Component | Meaning | Rule |
| --- | --- | --- |
| `PAY-241` | Jira issue/work item key | Standard uppercase letters, hyphen, and number |
| `#comment` | Add comment | Comment text follows on the **same line** |
| `#time` | Log time | Duration value and work log description follow |
| `#start-progress` | Status transition | **Workflow transition** name, not an arbitrary display status name |
| Text before/after issue key | Normal commit description | Does not become an action without command syntax |

**A standard issue key** per Smart Commits documentation consists of **at least two uppercase letters**, `-`, and numbers, e.g., `PAY-241` or `OPS-73`. Do not rely on lowercase `pay-241` or non-standard key formats.

**Line rule:** a **Smart Commit command must not span multiple lines**. You can place **multiple commands on one line** or **one command per line**; if starting a new line for a new command, **repeat the issue key** at the start of the new line so the parser recognizes it.

~~~text
# Correct: every line has an issue key
PAY-241 #comment Added unit tests
PAY-241 #time 30m Write tests for error case

# Error-prone: second line lacks the issue key
PAY-241 #comment Added unit tests
#time 30m Write tests for error case
~~~

Comment lines starting with `#` in the example above are **explanatory only**, not commit text to copy verbatim. In real commits, use lines like `PAY-241 ...` above.

### One Issue Key, Multiple Commands

~~~text
PAY-241 #time 1h 15m Add tests and update service #comment Handled expired coupon case #start-progress
~~~

Per Atlassian documentation, each new command begins with a valid `#...` token; the parser recognizes a sequence of commands on the same line. In practice, **splitting lines and repeating the issue key** is generally easier to read and inspect for impact.

## 5. Using `#comment` to Update Jira

### 5.1. Purpose and Syntax

~~~text
ISSUE-KEY #comment <comment text>
~~~

Example:

~~~text
PAY-241 #comment Added validation and unit tests for expired coupons.
~~~

After the commit is pushed/synced and the command is valid, Jira adds a **comment** to work item `PAY-241` under the Jira identity mapped from the commit email. Write comments explaining **what was done, why, evidence, or remaining tasks**.

Another example:

~~~text
PAY-241 #comment Updated API contract. Integration tests still awaiting staging environment.
~~~

**Avoid abusing commit comments** to paste long logs, tokens, user data, or stack traces containing sensitive details. Commit messages can persist indefinitely in Git history, appear in PRs, changelogs, repository clones, and Jira records.

### 5.2. Permissions and Common Errors

If the commit appears in Jira Development but no comment is added:

1. Check that the commit message has **`PAY-241 #comment ...` on a single line**.
2. Check the committer email in Git metadata (section 9).
3. Confirm the mapped Jira user has permission to comment on that work item.
4. Confirm Smart Commits is enabled on the repository.
5. Inspect error notification emails or sync admin info if Jira could not resolve the user.

**Regular comments** in Jira and **inline code review comments** in a Bitbucket PR are two separate systems. `#comment` posts to the **Jira work item**, not as an inline code review comment on a Git diff line.

## 6. Using `#time` to Log Work Time

### 6.1. Time Format

~~~text
ISSUE-KEY #time <value>w <value>d <value>h <value>m <description>
~~~

Units:

| Symbol | Unit | Example |
| --- | --- | --- |
| `w` | Work week | `1w` |
| `d` | Work day | `2d` |
| `h` | Hour | `1h` |
| `m` | Minute | `30m` |

Multiple units or decimal values can be combined per supported syntax. **Work hours/days convert according to Jira's time tracking configuration**, so do not assume one day equals 24 hours or one week equals seven calendar days.

~~~text
PAY-241 #time 45m Read requirements and design validation
PAY-241 #time 1h 30m Write discount tests
PAY-241 #time 1w 2d 4h 30m Implement cross-sprint feature
~~~

Per Atlassian, text following the duration is recorded in the issue's **Work Log**. **`#time` already carries a work log note** without needing `#comment`. To post a **separate comment** visible in the comment stream, use `#comment` as an additional action.

### 6.2. Time Tracking Must Be Enabled

Merely writing `#time 1h` **does not enable Jira time tracking**. An admin must enable this feature, the user must hold the corresponding **Log Work** permission, and issue/workflow settings may impose further restrictions.

When the command succeeds, check the work item's **Time tracking / Work log**:

- Are the logged units and values accurate?
- Is the logged author the right Jira user?
- Do the date and work description match?
- Was it duplicated from another commit or manual entry?

**Duplication risk:** if someone logs time manually in Jira and also includes the same duration in a Smart Commit, time reports can be double-counted. Pick one time-entry source per piece of work and check the work log before adding entries.

### 6.3. When Should You Avoid Logging Time via Commits?

- The team has no per-task time tracking policy or time tracking is not configured.
- One commit bundles work by multiple people; a single committer email does not reflect all contributors.
- You need to log time against specific past dates, cost centers, or custom worklog fields not expressible in Smart Commits.
- Writing `#time` messages on branches that are repeatedly cherry-picked/rebased can make auditing execution counts difficult.

In these cases, updating the **Work log** directly in Jira or via a deduplicated tracking tool is clearer.

## 7. Transitioning Status Using Workflow Transition Names

### 7.1. No Generic `#transition In Progress` Command

Smart Commits use **`#<transition_name>`**, where the transition name must exist and be **available from the current status** of the Jira issue.

For example, a workflow has steps:

~~~mermaid
flowchart LR
    A["To Do"] -->|"Start Progress"| B["In Progress"]
    B -->|"Start Review"| C["In Review"]
    C -->|"Resolve"| D["Done / Resolved"]
    C -->|"Reopen"| B
~~~

Commit messages can then use:

~~~text
PAY-241 #start-progress
PAY-241 #start-review
PAY-241 #resolve
~~~

**These examples occur at different times/statuses**; one person cannot arbitrarily run all three when the issue is in To Do. Each transition depends on the **actual workflow, current status, conditions, and permissions**. If the team's workflow has no `Resolve`, `#resolve` will not execute.

### 7.2. Finding Valid Transition Names

1. Open work item `PAY-241` in Jira.
2. Check the **Status** field and the transition actions your account is permitted to run.
3. If provided by the UI, open **View Workflow** to see **transition** names between statuses.
4. Identify the exact **action/transition** name, not merely the destination status name.
5. If two names share a prefix, write the **full hyphenated name** to avoid ambiguity.
6. Check whether the workflow has **required fields, validators, conditions, or permissions** that require UI interaction.

For example, the workflow has **Start Progress** and **Start Review**. `#start` is **ambiguous**; Atlassian recommends:

~~~text
PAY-241 #start-progress
PAY-241 #start-review
~~~

If a transition name contains spaces, use **hyphens `-`** for multi-word names when disambiguating the action. E.g., `Finish Work` may accept `#finish-work` (if matching the workflow name); do not use `#finishwork` or guess from status `Done`.

### 7.3. Limitations of Transitions via Smart Commits

- The commit-identified user must hold Jira **Transition work items/issues** permission for the project and workflow.
- A transition only succeeds if valid from the **current status**.
- Additional required fields on a transition screen can cause Smart Commits to **fail silently** per Atlassian docs, as commits have no mechanism to populate those fields.
- Atlassian notes that cases where a **comment is a required field on the transition** need special handling; docs state **do not add `#comment`** to the transition command in that scenario. For workflows requiring extra fields, it is best to execute the transition via the **Jira UI** or an appropriate automation tool.
- With `#resolve`, **the Resolution field cannot be set directly** via Smart Commits. That must be handled by workflow/default configuration/Jira.

**Do not use `#resolve` or `#close` to mark Done right on the first commit** if the team requires PR review, builds/tests, or deployment before completion. Transition only to **In Progress** via a valid transition; marking Done should follow merge/release confirmation policy.

## 8. Combining Comments, Time, and Transitions

### 8.1. Multiple Commands on One Issue

Atlassian supports multiple commands on a single line:

~~~text
PAY-241 #time 1h 15m Write unit tests and fix coupon handling #comment Covered expired coupon case #start-progress
~~~

If Jira processes it successfully per workflow/permissions, the result is:

1. Logs **1 hour 15 minutes** with the worklog description.
2. Adds a **comment** explaining what was completed.
3. Executes **Start Progress** if the issue is in a permitted state.

For clearer code review, teams can use multiple lines; be sure to **repeat the issue key**:

~~~text
PAY-241 feat: add discount expiry validation

PAY-241 #time 1h 15m Write unit tests and fix coupon handling
PAY-241 #comment Covered expired coupon case
PAY-241 #start-progress
~~~

**Do not break one command across lines**:

~~~text
# Avoid: comment text wraps across lines and new command lacks key
PAY-241 #comment Added unit tests for the
expired coupon case
#time 1h Write tests
~~~

The parser might only process `Added unit tests for the`, and ignore `#time` because that line lacks an issue key.

### 8.2. One Command Affecting Multiple Jira Issues

Atlassian also supports multiple issue keys separated by **spaces or commas**:

~~~text
PAY-241 PAY-242 #comment Added shared tests for payment flow
~~~

The command can post **the same comment** to **both** issues if the account has permission. Similarly, multi-issue syntax with `#time` can log **the full duration to each issue**, rather than splitting the time across tickets.

**Be cautious:**

- Do not write `PAY-241 PAY-242 #time 2h` if total actual time was **2 hours across both** and you only wanted 1 hour allocated per issue.
- Do not run `#resolve` across a batch of issues if their workflows/target states differ.
- For clean auditing, on important time/status updates **split lines per issue**, so each command reflects exact responsibility.

~~~text
PAY-241 #time 1h Write validation
PAY-242 #time 1h Write integration tests
~~~

### 8.3. Cases Where the Parser Is Easily Misunderstood

| Commit Content | Evaluation |
| --- | --- |
| `PAY-241 fix: handle expiry` | Carries **issue key** only, links development, no Smart Commit command |
| `PAY-241 #comment Added tests` | Valid comment syntax if integration/permission conditions met |
| `PAY-241 #time 90m Write tests` | Valid syntax logging 90 minutes |
| `PAY-241 #start-progress` | Valid only when Start Progress transition is available |
| `PAY-241 #transition In Progress` | **Not** generic transition syntax documented by Atlassian |
| `pay-241 #comment ...` | Does not match standard issue key format supported in Smart Commits docs |
| `PAY-241 #comment Line one` followed by `#time 30m` | Second line lacks issue key and may be ignored |
| `PAY-241 PAY-242 #resolve` | May transition **both issues**, risking broad unintended impact |

## 9. Git CLI Practice: Creating and Pushing a Smart Commit

**Simulated context:** private repository `commerce/checkout-api` connected to Jira Cloud; issue `PAY-241` is in **To Do** status, workflow has transition **Start Progress**, time tracking is enabled. Learner holds appropriate Jira permissions and the repository has branch `main`.

### 9.1. Check Git Identity Before Committing

~~~bash
# Inside the cloned repository
git status --short --branch
git remote -v

# Check the email Git will use in the current repository
git config --get user.name
git config --get user.email

# Inspect latest commit metadata, including committer email
git log -1 --format="%H%nAuthor: %an <%ae>%nCommitter: %cn <%ce>%nSubject: %s"
~~~

**Distinguish author and committer:** Git can store two different identities, especially during cherry-picks, amends, or CI-created commits. Atlassian docs emphasize that the **committer email** must uniquely match an authorized Jira user. Read actual metadata on the pushed commit, not just the Bitbucket logged-in username.

If you need to configure **your own authentic** Git identity for the repository:

~~~bash
# Illustrative only; use your exact Jira name and email
git config user.name "Developer Example"
git config user.email "developer@example.com"
~~~

This is a **repository-local** setting; do not copy the example email verbatim. Changing `git config` **does not update metadata of previously created commits**.

### 9.2. Create a Feature Branch and Commit a Comment

~~~bash
git fetch origin
git switch -c feature/PAY-241-discount origin/main

# Edit real files in an editor, then stage files to commit
git status --short
git add src/discount.ts tests/discount.test.ts
git diff --cached

# Second -m creates the body containing the Smart Commit
git commit -m "PAY-241 feat: handle expired coupons" \
           -m "PAY-241 #comment Added validation and unit tests for expired coupons."

# Verify message and committer before pushing to server
git log -1 --format=fuller
git show -1 --format=%B --no-patch
git push -u origin feature/PAY-241-discount
~~~

Source paths are illustrative only and must be replaced with real files. If the source branch already exists, use `git switch <branch>` instead of creating a duplicate. Ensure no out-of-scope uncommitted changes are lost when switching branches.

In the command above, the **trailing `\`** is Bash line-continuation syntax. In **Windows PowerShell**, you can write the `git commit` command on **one line** or use standard PowerShell continuation:

~~~powershell
git commit -m "PAY-241 feat: handle expired coupons" -m "PAY-241 #comment Added validation and unit tests for expired coupons."
~~~

### 9.3. Commit Adding a Work Log

Once testing is complete, you can create a **new commit with real code changes** and log work:

~~~bash
git add tests/discount.test.ts
git diff --cached
git commit -m "PAY-241 test: cover discount boundaries" \
           -m "PAY-241 #time 45m Added and ran boundary tests"
git push origin feature/PAY-241-discount
~~~

**Do not create empty commits solely to log time** if your team's Git workflow disallows them. You can log work directly in Jira. Do not reuse the same `#time` entry on another commit without checking prior work logs first.

### 9.4. Intentional Status Transitions

If the Jira issue is still in **To Do** and **Start Progress** is available, a commit containing:

~~~text
PAY-241 #start-progress
~~~

can move the issue to **In Progress** once processed. If the issue is already In Progress, that transition may no longer be available; **do not create dummy commits** to force Jira to re-run. Before using the command, check current Jira status and team workflow.

To start review, a team may use `#start-review` **if the actual workflow has a Start Review transition**, but should avoid prematurely marking Done/Resolved before code review and merge.

## 10. Verifying Outcomes in Bitbucket and Jira

After pushing, do not conclude Smart Commits succeeded solely from `git push` output.

### 10.1. Verify in Bitbucket

1. Open the right **workspace → repository → Commits**.
2. Select the branch containing the pushed commit.
3. Open the commit by actual SHA, verifying **commit message**, committer, and issue key.
4. If using a PR, verify the commit appears in the PR's **Commits** tab.

This proves **the commit reached Bitbucket**, not yet that Jira executed the command.

### 10.2. Verify in Jira

1. Open Jira work item `PAY-241`.
2. Under **Development**, check the corresponding commit/repository/branch link.
3. Under **Activity / Comments**, confirm the `#comment` text appeared.
4. Under **Time tracking / Work log**, check the `#time` duration and description.
5. Under **Status / History**, check whether the transition occurred and which account executed it.
6. If any item is missing, check sync latency and the troubleshooting table in section 13.

**Three independent actions:** A commit may succeed in adding a comment yet fail to transition status due to workflow rules; or appear in Development without a work log because time tracking is off. Verify **each effect**, not just one general indicator.

### 10.3. Operating Rules When Sync Is Slow

- Allow the integration time to process under actual sync mechanisms; do not spam new commits to retry before knowing the error.
- If the commit is missing from Development, a Jira admin can inspect **DVCS accounts → Refresh repositories / re-sync** per the UI.
- If the commit appears but the action is missing, check **Jira permissions, email, command format, and workflow** before retrying.
- If the action already happened but the screen hasn't refreshed, reload/check History or Work log; avoid accidentally double-logging.

## 11. Combining Smart Commits with PRs, Pipelines, and Code Review

### 11.1. Smart Commits Do Not Replace PR Review

A team flow should stay clearly separated:

~~~mermaid
flowchart TD
    A["Jira issue PAY-241 in To Do"] --> B["Create feature/PAY-241-discount"]
    B --> C["Commit with issue key and needed commands"]
    C --> D["Push branch to Bitbucket"]
    D --> E["Jira updates comment/time/status if valid"]
    D --> F["Open PR to main"]
    F --> G["Reviewer reads diff + Pipelines/build"]
    G --> H{"Merge checks pass?"}
    H -->|"No"| I["Fix code / push new commit"]
    I --> G
    H -->|"Yes"| J["Merge per permissions"]
    J --> K["Confirm Jira status per policy"]
~~~

**A Smart Commit moving an issue to In Progress** does not mean **the PR is approved**. Jira status, PR status, and Pipelines results are distinct signals. If a team wants to close issues **after PR merge**, look into the **Transition Jira work items during a pull request merge** integration feature or Jira Automation depending on model; `#resolve` in a coding-stage commit is not required.

### 11.2. Pipelines and Runners

**Bitbucket Pipelines** can run unit tests/security scans on push or PR per config, yet Pipelines itself **does not process Smart Commit commands**. Jira processes commands via **DVCS/Smart Commits integration**. Therefore:

- A **green** pipeline does not prove `#time` logged successfully.
- A **successful** Smart Commit does not prove unit tests or builds passed.
- A self-hosted **runner** is merely where CI steps execute; it does not grant Jira transition permissions.
- If a CI bot creates commits, the bot's committer email may not match a Jira user/permissions; do not give a bot broad Jira rights just so all Smart Commits run.

### 11.3. Webhooks and Notifications

Bitbucket **webhooks** send repository/commit/PR events to external apps, whereas **Smart Commits** is Jira's process parsing synced **commit messages**. Both can operate together, yet **they are not the same**:

| Event | Scope |
| --- | --- |
| Bitbucket push webhook | Notifies that changes occurred in repository |
| Smart Commit `#comment` | Requests adding a comment on a Jira issue |
| Smart Commit `#time` | Requests logging Jira work time |
| Smart Commit `#start-progress` | Requests running a Jira workflow transition |
| Jira automation rule | Actions configured per rule's own triggers/conditions |

To avoid duplicate updates, do not configure a webhook bot **and** Smart Commits to both auto-log work for the same commit without deduplication controls.

## 12. Bitbucket Data Center and Jira Data Center

Smart Commits can also be used when repositories live on **Bitbucket Data Center** with Jira properly connected, though **connection administration differs** from Cloud:

1. Administrators establish an appropriate **Application Link (AppLinks)** between Bitbucket Data Center and Jira per version documentation.
2. In Jira administration, enable **Smart Commits for the linked account/application** per Jira capabilities and configuration.
3. Verify committer email maps to a Jira user with comment/log work/transition permissions on the project.
4. Test commit message syntax using a test issue in a test repository.
5. Inspect the Jira issue UI and relevant logs to confirm each action.

**Do not copy Cloud paths verbatim** such as `Workspace settings → Jira` to Data Center. Data Center is a **self-managed organizational instance** with its own versions, AppLinks settings, workflows, audits, and plugins. General syntax like **`#comment`, `#time`, `#<transition>`** may look alike, but setup steps and permissions must follow the exact deployed Jira/Bitbucket product and version.

## 13. Common Errors and Diagnostic Workflow

| Symptom | Possible Cause | Inspection and Resolution |
| --- | --- | --- |
| Commit missing in Jira Development | Workspace/repository not linked, not synced, wrong issue key, or not pushed | Check DVCS accounts, repository, issue key, Bitbucket Commits, refresh/sync if appropriate |
| Commit appears in Jira, `#comment` fails | Smart Commits disabled, email mismatch, or lacking Comment permission | Check Smart Commits toggle, committer email, issue permissions |
| Git push succeeds but Jira unchanged | Git and Jira are two independent steps; action can fail | Verify each aspect in Jira, never equate push success with action success |
| Jira reports **User not found by email** | Committer email does not match a unique Jira account | Check `git log`/`git config`, Jira users, duplicate emails; re-sync after fixing |
| `#time` does not create work log | Time tracking off, lacking Log Work, wrong time syntax | Admin enables time tracking, check permissions and `1h 30m` format |
| Work log created but no regular comment | `#time` writes a **work log description**, not a Jira comment stream entry | Add `#comment` separately if actually needed |
| Duplicate time logged in Jira | Entered via both Jira UI and Smart Commit, or re-logged in another commit | Check work log first, standardize on one entry source |
| `#start` fails to change status | Multiple transitions start with Start, ambiguous syntax | Use full name like `#start-progress` |
| `#resolve` fails to run | Workflow lacks valid Resolve, issue in wrong status, or lacking permission | Inspect View Workflow, Transition permission, conditions/validators |
| Transition fails silently | Workflow requires extra field/validator, invalid email/permissions | Test via Jira UI on test issue, ask Jira admin to inspect workflow |
| First line processed, second `#time` line ignored | New line missing issue key | Repeat `PAY-241` before every command |
| Multiple issues transitioned unintentionally | Listed multiple keys before a single `#resolve` | Separate commands by issue, avoid batch effects |
| Jira issue not found | Wrong key, moved project, user lacks view access, unsupported format | Confirm exact key and access permissions |
| Commit by CI bot has no Jira effect | Bot email matches no Jira user or lacks permission | Separate commit attribution/CI identity; avoid over-privileging Jira rights |
| Fixed Git `user.email` yet old commit still fails | Metadata baked into commit does not auto-update | Inspect commit SHA and metadata; avoid rewriting shared history just to fix Jira |
| Fork contains same commit but action doesn't repeat | DVCS Connector processes Smart Commit **first time** commit is encountered | Check work item and fork connection; do not expect every fork to re-trigger |

### Safe Ordered Resolution Steps

1. **Git evidence:** does the commit SHA exist in Bitbucket? Does the message have valid issue key and command?
2. **Connection evidence:** does Jira DVCS accounts include the repository with Smart Commits enabled?
3. **Identity:** does the committer email correspond to a single Jira user?
4. **Permissions:** does the user hold Comment/Log Work/Transition permissions on the issue?
5. **Syntax:** is the command on the same line as the issue key? Exact transition name? Time tracking enabled?
6. **Jira state:** have comments, work log, and History actually updated?
7. **Remediation:** fix config/permissions or update manually via Jira UI; **do not repeatedly create empty commits or rewrite history** to "retry" on shared repos.

## 14. Security Risks and Governance Rules

### 14.1. Commit Metadata Can Be Spoofed

Git lets users set arbitrary **author/committer identities** in commit metadata. Atlassian includes a security warning that because Smart Commits rely on commit emails to map Jira users, **effective privilege escalation in Jira** can occur if an organization allows spoofed commits to be processed. Therefore:

- Do not rely on `user.email` alone as strong identity proof.
- Tightly govern **push permissions**, branch restrictions, code review requirements, and commit source policies.
- Consider signed commits, verified contributors, and bot/CI controls per organizational needs and platform support.
- If the risk model is unacceptable, Atlassian recommends considering **disabling Smart Commits** in Jira/repositories.
- Never grant broad Jira Transition/Log Work rights to automated accounts.

**Signed commits can aid commit provenance**, yet do not change how Smart Commits map emails or replace Jira permission policies and repository controls.

### 14.2. Commit Messages Persist Long-Term

Never include in commit messages:

- Passwords, API tokens, SSH private keys, access tokens, or webhook secrets.
- Sensitive customer or employee personal information.
- Particularly sensitive internal paths, payment data, or confidential content.
- Fabricated work hours/metrics just to pad reports.

If a secret enters a commit, **rotate/revoke the secret** per incident procedure; removing the line in a subsequent commit does not erase the secret from shared Git history.

### 14.3. Do Not Treat Jira Status Transitions as Merge/Deploy Approval

A Smart Commit can transition a Jira issue to "Ready for Review" or "Resolved" before **merge checks** are satisfied. Establish clear policy:

| Scenario | Appropriate Action |
| --- | --- |
| Starting implementation | Smart Commit transitions **In Progress** if workflow has transition |
| Code written, tests pending | Comment progress update, keep issue in active work status |
| PR ready for review | Use review transition if matching workflow, open PR and assign reviewers |
| Reviewer requests changes | Update Jira/comments/tasks per responsibility, do not force Done |
| Merge and release confirmed | Transition issue per policy, possibly via Jira Automation/PR merge integration |
| CI fails or runner offline | Fix CI/runner, do not "resolve" via `#resolve` |

## 15. Integrated Scenario: From Requirement to Approved PR

**Context:** the payments team manages repository `commerce/checkout-api` on Bitbucket Cloud and Jira issue `PAY-241: Handle expired coupons`. Assumed conditions:

~~~text
Jira Cloud: connected to Bitbucket workspace.
DVCS accounts: Smart Commits enabled on checkout-api.
Jira Time tracking: enabled.
Developer: commit email matches a unique Jira user.
Permissions: Browse, Comment, Log Work, Transition Issues.
Workflow: To Do --Start Progress--> In Progress --Start Review--> In Review.
Branch: feature/PAY-241-discount.
PR target: main; CI and merge checks per team policy.
~~~

### Phase 1 — Starting the Requirement

1. Developer opens the issue and confirms no duplicate work log exists.
2. Checks permissions, commit email, and workflow.
3. Creates branch and commit containing **Start Progress** transition:

~~~text
PAY-241 feat: start coupon expiry handling

PAY-241 #comment Agreed on validation and failure cases to test.
PAY-241 #start-progress
~~~

4. Pushes commit to Bitbucket; opens Jira to verify comment and status. Never treat Git push success as Jira success.

### Phase 2 — Logging Time and Results

After adding unit tests:

~~~text
PAY-241 test: cover expired coupon cases

PAY-241 #time 1h 30m Write and run expired coupon unit tests
PAY-241 #comment Tested valid, expired, and malformed coupon cases.
~~~

Jira should record a **1 hour 30 minute work log** and a **separate comment**, not just one of the two. Developer verifies each item independently.

### Phase 3 — Opening PR and Readying for Review

1. Open PR `feature/PAY-241-discount → main`.
2. Check code diff, reviewers, Bitbucket Pipelines, and merge checks.
3. If the workflow has a **Start Review** transition and policy allows, use a Smart Commit with `#start-review` on a valid commit, or transition status directly in Jira.
4. If reviewers request fixes, continue pushing commits and updating the issue; **do not use `#resolve` prematurely**.
5. Once the PR is merged and released per policy, confirm the final Jira status via the team workflow.

### Result Verification Table

| Check | Where to Look | Expected Result |
| --- | --- | --- |
| Branch and commit | Bitbucket → Branches/Commits | Correct feature branch and SHA |
| Task link | Jira → Development | Commit appears under `PAY-241` |
| Comment | Jira → Activity/Comments | Progress update with accurate text |
| Time | Jira → Time tracking/Work log | 1h 30m, not duplicated |
| Status | Jira → Status/History | Transitions only when workflow/permissions allow |
| Code quality | Bitbucket → PR Diff/Review | Reviewers assessed code |
| Test/build | Bitbucket Pipelines/CI | Build on latest commit passes per rule |
| Merge | PR merge checklist | Approvals, tasks, branch restrictions met |

## 16. Practice Exercises

Assume Jira and Bitbucket Cloud are connected, Smart Commits are enabled, committer email is valid, and the user has sufficient permissions unless the question states otherwise.

### Questions

1. Will commit message `PAY-241 fix: handle expiry` automatically create a comment or work log?
2. Write a one-line Smart Commit to add comment "Verified expired coupon edge cases".
3. Write a line to log **1 hour 45 minutes** with description "Write integration tests".
4. A workflow has two transitions **Start Progress** and **Start Review**. Why should `#start` not be used?
5. To move an issue from To Do to In Progress, must you always use `#in-progress`?
6. Why might a commit appear in Jira Development yet fail to log time?
7. In a multi-line commit, what is the line `#time 30m Write tests` missing to be recognized?
8. Does `PAY-241 PAY-242 #time 2h ...` automatically split 2 hours evenly across both issues?
9. If the user's Git email does not match a Jira user, will `git push` still succeed?
10. Before a PR merges, should you use `#resolve` to move an issue to Done?
11. Why does relying solely on committer email pose a security risk?
12. When a workflow transition requires mandatory fields beyond Smart Commits capabilities, what should you do?

### Reference Answers

1. **No.** It only contains an issue key and ordinary commit text, without a Smart Commit command.
2. `PAY-241 #comment Verified expired coupon edge cases`.
3. `PAY-241 #time 1h 45m Write integration tests`.
4. Because **two transitions share the prefix**; you must use `#start-progress` or `#start-review` per the active workflow.
5. **No.** Use the real **transition** name, e.g., `#start-progress`, rather than guessing from the target status name.
6. Time tracking may be disabled, **Log Work** permission missing, email mismatch, or `#time` syntax invalid.
7. **The issue key on that very line**, e.g., `PAY-241 #time 30m Write tests`.
8. **No.** The command can log the full 2 hours on **each issue**; separate and allocate accurately.
9. **Yes.** Git and Jira operations are two separate steps; the Smart Commit action can fail independently.
10. Only if **team workflow and policy** permit it; normally review/merge/release are required before Done.
11. Git metadata can be inaccurately declared/spoofed; push rights/Jira permissions must be restricted or the feature disabled if risk is unacceptable.
12. Transition via the **Jira UI** or suitable automation/API, satisfying required fields and validators rather than forcing Smart Commits.

## 17. Pre- and Post-Smart Commit Checklist

**Before committing**

- [ ] Correct Jira site, Bitbucket workspace/repository, and DVCS connection.
- [ ] Smart Commits enabled for **the exact repository**.
- [ ] Standard issue key, work item exists, and user holds access rights.
- [ ] Committer email uniquely matches an authorized Jira user.
- [ ] Time tracking enabled and user holds Log Work if using `#time`.
- [ ] Workflow transition name and current status verified.
- [ ] Message uses valid syntax, with every command line containing an issue key.
- [ ] Content contains no secrets, sensitive data, or overly long comments.
- [ ] Not inadvertently issuing batch commands across out-of-scope issues.

**After pushing**

- [ ] Commit reached the right branch/repository on Bitbucket.
- [ ] Jira Development shows the commit linked to the issue.
- [ ] Comment appears in Jira Comments when using `#comment`.
- [ ] Work log shows right duration, description, and author; no duplication.
- [ ] Jira Status/History updated properly if a transition was used.
- [ ] No email/permission/workflow errors or abnormal sync delays.
- [ ] PR review, Pipelines, branch restrictions, and merge checks remain enforced.
- [ ] If errors occur, troubleshoot in order: connection → identity → permissions → syntax → workflow, without uncontrolled Git history rewrites.

## 18. Summary and Reference Documentation

**Smart Commits link Jira tasks with actions inside Git commits**, yet each command's success depends on **repo connection, Smart Commits configuration, committer email, Jira permissions, and syntax**. Remember the three groups:

- **`#comment`** adds a comment to a Jira issue.
- **`#time`** creates a work log in `w/d/h/m` units with an optional work log description.
- **`#<transition_name>`** runs a **specific workflow transition**, such as `#start-progress` or `#resolve` when the transition exists and is permitted.

**Do not confuse** "commit linked to Jira", "Smart Commit executed", "PR approved", and "code released". These are independent stages requiring separate verification. For teams requiring high integrity, mind the risk of **committer email spoofing** and govern permissions alongside Git policies.

**Cross-referenced official Atlassian sources:**

1. [Use Smart Commits — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-smart-commits/) — syntax for comments, time logging, transitions, multiple commands, and email conditions.
2. [Enable Smart Commits — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/enable-smart-commits/) — enabling per DVCS repository, AppLinks, and commit attribution security notes.
3. [Connect Bitbucket Cloud to Jira Cloud](https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-cloud/) — workspace connection, Grant access, Smart Commits, and DVCS accounts.
4. [Connect Jira to Bitbucket — Jira Cloud administration](https://support.atlassian.com/jira-cloud-administration/docs/connect-jira-cloud-to-bitbucket/) — connection flows from the Jira side.
5. [Process work items with Smart Commits — Jira Software Cloud](https://support.atlassian.com/jira-software-cloud/docs/process-issues-with-smart-commits/) — syntax and issue processing conditions.
6. [Enable Smart Commits — Jira Cloud administration](https://support.atlassian.com/jira-cloud-administration/docs/enable-smart-commits/) — settings for Jira admins.
7. [Use Smart Commits — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver102/use-smart-commits-1791788147.html) — equivalent mechanism on Data Center instances.
8. [Processing issues with Smart Commits — Jira Data Center](https://confluence.atlassian.com/jirasoftwareserver/processing-issues-with-smart-commits-938845602.html) — Jira Data Center rules.
9. [DVCS Smart Commits not working due to User not found by email — Atlassian KB](https://support.atlassian.com/jira/kb/dvcs-smart-commits-are-not-working-due-to-user-not-found-by-email/) — diagnosing email mapping errors.
10. [Git — git-commit](https://git-scm.com/docs/git-commit) and [git-log](https://git-scm.com/docs/git-log) — commit message syntax and commit creator metadata.

*Currency note:* Documentation was cross-referenced against Atlassian and Git in **December 2026**. Jira UI (issue/work item, project/space), menu names, workflows, permissions, and sync behavior may vary by version/configuration; verify on your actual workspace/Jira site before applying to production data.
