# Reading Commit History and Identifying Change Authors in Bitbucket Cloud

When a line of code causes an error, a configuration changes, or an unexpected feature appears, the common question is: **"When was this change introduced, by whom, and why?"** In Bitbucket Cloud, you can start from the **commit history**, inspect each commit's **diff**, and cross-reference **pull requests** (PRs), reviews, and related checks. However, you must distinguish **the author recorded in Git** from **the person who actually pushed the code to the server** or **the person who approved the merge**.

This lesson belongs to the **Code Browsing and Editing** chapter of the **COLLABORATION_BITBUCKET** module. Change-tracing skills support team collaboration through workspaces, Git repositories, branches, pull requests, code reviews, and merge checks, while also helping read Bitbucket Pipelines, webhooks, runners, or release history during incident investigations.

> **Scope:** Examples use **Bitbucket Cloud** and the Git CLI. UI button names may change, and Bitbucket Data Center has its own UI and administrative mechanisms. Company, repository, account, and commit names in this lesson are illustrative.

## 1. Learning Objectives

After completing this lesson, you can:

- Open the commit list of the right **repository** and **branch** in Bitbucket Cloud.
- Read **commit hash, author, committer, timestamp, message, parent, and diff**.
- Use `git log`, `git show`, `git blame`, and single-file history to trace changes.
- Understand why **Author** or **Committer** metadata in Git is not enough to conclusively determine who performed an action in Bitbucket.
- Distinguish **author, committer, pusher, PR creator, reviewer, and merger**.
- Explain the effect of **merge commits, squash, rebase, cherry-pick, and revert** on observable history.
- Present an investigation conclusion with **clear evidence and explicit limitations**.

## 2. What Information Does a Commit Contain?

A **commit** is a logical snapshot of the source code state at a point in Git history, attached to metadata and linked to parent commits. One commit can modify multiple files; one file can span many commits.

| Field / Information | Meaning | Interpretation Notes |
| --- | --- | --- |
| **Commit hash / SHA** | Identifier of the commit object in Git. | Usually displayed in abbreviated form; use the full hash for exact verification. |
| **Author** | Name and email of the person recorded as the **author** of the change. | Stored in commit metadata, can be declared/overridden; does not by itself prove real identity. |
| **Author date** | Timestamp recorded when the author wrote the change. | May differ from commit date; stored in Git metadata and not inherently as trustworthy as server logs. |
| **Committer** | Name and email of the person/process that created the **current commit object**. | May differ from Author when applying patches, rebasing, or cherry-picking. |
| **Commit date** | Timestamp when the current commit was created. | May be newer than Author date; timezones and history-rewriting operations affect this value. |
| **Message** | Description of the change and its intent written by the committer. | Useful during investigation, but does not replace reading the diff or linked PR. |
| **Parent(s)** | Preceding commit(s) in the history graph. | Merge commits usually have two or more parents; the root commit has no parent. |
| **Diff / changed files** | Additions, deletions, and edits compared to the selected parent state. | A merge commit's diff must be read against the right parent and display mode. |

Illustrative metadata example:

```text
commit 8f2a1c9... (full hash is longer)
Author:     An Nguyen <an.dev@example.org>
AuthorDate: 2026-12-10 09:15:00 +0700
Commit:     Binh Tran <binh.dev@example.org>
CommitDate: 2026-12-12 16:30:00 +0700

    fix(api): validate pagination limit
```

In this example, **An is recorded as Author** and **Binh is recorded as Committer**; from this alone **you cannot deduce that Binh was the pusher**, the PR approver, or that the email in the commit has been verified by Bitbucket as belonging to that person. Those are questions requiring additional evidence.

### Diagram: History and Roles

```mermaid
flowchart LR
    A["Content change"] --> B["Git commit\nAuthor / Committer"]
    B --> C["Branch in Bitbucket"]
    C --> D["Pull request\nPR author / reviewer"]
    D --> E["Merge per permissions and merge checks"]
    E --> F["Destination branch and release history"]
    G["Push command / audit event"] -. "separate activity evidence" .-> C
    H["Pipelines / runner"] -. "checks and deploys per config" .-> D
```

**Important:** Git provides commit metadata. Bitbucket provides additional collaboration activity data, such as PRs, reviews, and check results. To answer "who did what," place each piece of data in its proper context and do not conflate roles.

## 3. Reading History in the Bitbucket Cloud UI

Suppose workspace `acme-dev` has project `PORTAL` and repository `customer-api`. The team is investigating why input validation changed.

### Step 1 — Open the Right Repository and Branch

1. Sign in to Bitbucket Cloud and select **workspace → project → repository**.
2. Confirm the repository is `customer-api`, avoiding confusion with a similarly named `customer-ui`.
3. Locate **Commits** in the repository menu (some layouts place it under **Source** or the code navigation group).
4. Select the **branch** to inspect, such as `main` or a development branch. If the UI has a branch filter, double-check the filter scope.

A commit on `feature/validate-input` **may not yet appear in `main` history** until the change is integrated into that branch. The commit list also does not necessarily include changes from deleted branches or rewritten history.

### Step 2 — Inspect the Commit List

The list typically displays the **commit message**, **abbreviated hash**, author info, and timestamp. Select a commit near the time the issue occurred; if there are many commits, use the branch filter or look in the history of the relevant file.

When clicking a commit, read:

- **Commit hash** to uniquely identify the object under investigation.
- **Author/Committer and timestamp** (if displayed by the UI; can be cross-checked with Git CLI).
- **Message**, list of changed files, and **diff**.
- Links to **related PRs**, if provided by Bitbucket or if you find the PR via issue key/branch name.

Diffs highlight **added**, **removed**, and **context** lines. A single commit may contain changes across multiple files, so do not rely solely on a `fix bug` message to conclude the cause; examine the actual content and impact.

### Step 3 — Check the History of a File / Line

From **Source**, open a file path such as `src/validation/pagination.ts`. Depending on the UI, select **History** or the file history option to see commits that modified that file. If **Blame** is available, use it to identify the most recent commit associated with each line; otherwise, run `git blame` locally.

**Note:** Blame answers "which commit most recently touched this line in the selected history," **not** "who originally wrote the logic" or "who is responsible for the incident." A formatting change or code move can also affect the output.

### Step 4 — Cross-Reference with Pull Requests

Open **Pull requests** and find the PR that brought the commit/change into the destination branch. Review **Commits**, **Diff/Files changed**, **Activity**, reviewers, approvals, and check results according to your granted permissions.

A PR created by An and approved by Binh **does not mean** Binh authored every commit. The person who performed the merge may also differ from the PR creator; the merge strategy used affects how commits appear on the destination branch.

## 4. Reading History with the Git CLI

Using Git lets you inspect full metadata fields, filter accurately by file or branch, and verify information that the UI summarizes or omits.

### 4.1. Sync References Before Investigating

Inside an authorized repository directory:

```bash
cd customer-api
git remote -v
git status
git fetch origin
git branch -a
```

`git fetch origin` updates configured remote-tracking references, but **does not merge** into the current branch or alter the working tree. It requires network connectivity and read access to the repository. If investigating an exact historical point, remember that `fetch` can update `origin/main`; record the current hash before updating when building evidence.

### 4.2. View the Latest Commits on the Destination Branch

```bash
# View the 10 latest commits referenced by origin/main
git log origin/main -n 10 --oneline --decorate

# View graph history, including local remote-tracking branches
git log --graph --oneline --decorate --all -n 25
```

Hypothetical output example:

```text
8f2a1c9 fix(api): validate pagination limit
32a74bc feat(api): add pagination
db05ee0 docs: update usage examples
```

`--oneline` only provides **short hash + message**; it is useful for locating commits, but insufficient to verify full identities and impact. `--all` means all Git refs that the local copy **currently knows about**, not a guarantee of covering every commit that ever existed on Bitbucket.

### 4.3. Display Full Author and Committer Details

```bash
git show --no-patch --format=fuller 8f2a1c9

# Custom summary including both identities and both timestamps
git log origin/main -n 10 --date=iso-strict \
  --format='%h | author: %an <%ae> | committer: %cn <%ce> | author-date: %ad | commit-date: %cd | %s'
```

Key placeholders:

| Placeholder | Content |
| --- | --- |
| `%H` / `%h` | Full / abbreviated commit hash. |
| `%an` / `%ae` | Author name / author email. |
| `%cn` / `%ce` | Committer name / committer email. |
| `%ad` / `%cd` | Author date / committer date, formatted per `--date`. |
| `%s` | Subject line of the commit message. |

These Git commands only read metadata; **you do not need to check out a commit** to inspect it. When pasting output into tickets or team chats, consider redacting personal emails if not needed to resolve the issue.

### 4.4. Inspect Changed Files and Code Snippets

```bash
# Summary of added/removed line counts and changed files
git show --stat 8f2a1c9

# List file names and statuses in the commit
git show --format=fuller --name-status 8f2a1c9

# View the diff of a specific file in the commit
git show 8f2a1c9 -- src/validation/pagination.ts
```

For merge commits, how Git displays diffs may differ from regular commits; inspect the parents and use appropriate comparison options when needed. Do not treat an empty diff in one display mode as proof that the merge brought no changes.

### 4.5. Find Commits That Modified a File

```bash
# History of commits affecting this path on origin/main
git log origin/main --oneline -- src/validation/pagination.ts

# Track the file across renames (in cases Git can detect)
git log origin/main --follow --oneline -- src/validation/pagination.ts

# Find commits whose diff adds or removes occurrences of a specific string
git log origin/main -S 'MAX_PAGE_SIZE' --oneline -- src/validation/pagination.ts
```

`--follow` helps track across renames, but **is not guaranteed to find every case of code copying or moving**. `-S` searches for changes in the occurrence count of a string in the diff, so it may miss edits where the count did not change; in those cases, inspect diffs directly or use `-G` with an appropriate regular expression.

### 4.6. Use Blame to Find the Most Recent Commit Touching a Line

```bash
# View person/commit associated with lines 20-40 of the file on origin/main
git blame -L 20,40 origin/main -- src/validation/pagination.ts

# Ignore whitespace differences when tracing line origin
git blame -w origin/main -- src/validation/pagination.ts
```

Output typically includes **commit hash**, **author**, **date**, **line number**, and line content. Pick a hash of interest and run `git show --format=fuller <hash>` to inspect the full context. If code was moved, you may need `-M` or `-C` during analysis; consult Git documentation before relying on advanced results.

**Do not edit files during an investigation just to test blame.** You can run `log`, `show`, and `blame` against specific branches/refs without modifying code.

## 5. Who Might Be Involved in a Change?

To identify responsibilities accurately, separate the roles:

| Role | Common Information Source | Valid Conclusion |
| --- | --- | --- |
| **Commit Author** | `git log`, `git show`, commit UI. | Name/email **recorded** as author in commit metadata. |
| **Committer** | `git show --format=fuller`. | Identity **recorded** as creator of that commit object. |
| **Pusher** | Activity/audit events/server logs, if available and authorized to view. | Account that performed the Git operation to the server at the logged time. Do not infer directly from Author. |
| **PR Creator** | PR metadata in Bitbucket. | Account that opened the change proposal; did not necessarily write every commit. |
| **Reviewer / Approver** | PR Reviewers, approvals, comments, Activity. | Person who commented on or approved the PR according to recorded activity. |
| **PR Merger** | PR activity / merge metadata. | Person or mechanism that completed the merge according to Bitbucket records. |
| **Pipelines/runner** | Build logs, Pipelines status, credential config, audit if available. | Tooling that ran checks/deployments; do not equate a bot with the author of all changes. |

### Git Config Does Not Self-Verify Identity

```bash
git config user.name
git config user.email
```

These two values are merely **default metadata** used when creating local commits. Anyone can set any name/email; an email address inside a commit **is not verified proof** that the mailbox owner logged in and wrote the code.

Bitbucket can link a commit to an account when the email address or identity setup matches. However, **avatars, display names, or account links in the UI do not replace activity-origin verification** when investigating sensitive incidents.

Some workflows use **signed commits** and signature verification to increase confidence. A "verified" badge (if supported/displayed by Bitbucket in the active configuration) must be interpreted according to **keys, identity, and trust policy**; it still does not prove who reviewed the logic or clicked merge.

### Different Author and Committer Is Normal

For example, An writes a patch, and Binh cherry-picks that patch onto a release branch. The new commit may record **An as Author**, **Binh as Committer**, and have a **new hash** because its parent/metadata changed. Similarly, rebasing usually preserves Author while creating new commits and potentially changing Committer/CommitDate.

This is not necessarily suspicious behavior; examine the **operation history** and **collaboration workflow** before drawing conclusions.

## 6. How Merge Strategies Change History Reading

| Method of Integrating Changes | Typical History Shape | Impact on Traceability |
| --- | --- | --- |
| **Merge commit** | Creates a merge commit with multiple parents, keeping source branch commits in the graph. | Original author commits and the merge commit can be viewed separately; read the PR to see who approved/merged. |
| **Squash merge** | Combines changes from multiple commits into a single commit on the destination branch. | The new commit has its own hash and metadata; source commits may not appear on the main history path. Read the PR for detailed origin. |
| **Rebase / fast-forward** | History may become a linear sequence with few or no merge commits. | Rebase can rewrite hashes/committers; fast-forward can preserve original commits. |
| **Cherry-pick** | Copies changes from a commit onto another branch as a new commit. | Hash and Committer can change; Author is usually preserved, though code and context still need cross-checking. |
| **Revert** | Creates a new commit reversing an earlier change. | The original commit remains in history; do not assume all of its lines are still active. |
| **Force push / rewrite** | Moves a branch reference to a different commit chain. | Old hashes may no longer be referenced in visible history; audit/logs/PRs and saved copies are needed to trace older changes. |

Diagram illustrating two integration styles:

```text
Merge commit:                    Squash merge:
main:     A---B---------M        main:    A---B---S
               \       /                    (S combines changes)
feature:        C---D            feature:       C---D
```

In a **squash** merge, do not attribute the entire contribution of `C` and `D` solely to the person shown on commit `S`; the PR, source commits, and review activity provide a more accurate picture.

## 7. Practical Investigation Workflow: Who Changed the Pagination Limit?

**Scenario:** After a release, an API returns an error when `pageSize` is greater than 50. The team suspects a change in `src/validation/pagination.ts`. The goal is to find **evidence from change history**, not speculate on blame by name alone.

### Step 1 — Identify the Exact Faulty Version

Record the environment, release time, repository, branch, or deployed tag/commit. If Pipelines has a build/deployment ID linked to a commit, record that hash to narrow the scope. The current `main` branch **may have moved past** the version running in production.

### Step 2 — Find Relevant Commits

```bash
git fetch origin
git log origin/main --oneline -- src/validation/pagination.ts
git log origin/main -S 'MAX_PAGE_SIZE' --oneline -- src/validation/pagination.ts
git blame origin/main -- src/validation/pagination.ts
```

Suppose you find abbreviated hash `8f2a1c9`. Record the **full hash** and inspect:

```bash
git show --no-patch --format=fuller 8f2a1c9
git show --stat 8f2a1c9
git show 8f2a1c9 -- src/validation/pagination.ts
```

### Step 3 — Find Collaboration Context

In Bitbucket, locate the PR containing the change by branch, commit hash, or issue link (if any). Read the **description, review discussions, approvals, merge check results, and Pipelines** associated with the commit or PR. Check whether the change was squashed or cherry-picked before matching hashes.

### Step 4 — Write a Fact-Based Report

Example of an appropriate conclusion:

> Commit `8f2a1c9` on the `main` branch changed the `pageSize` validation from 100 to 50 in `pagination.ts`. Git records **Author: An** and **Committer: Binh**. The corresponding PR records that Binh merged it after review. Audit data on who ran the push command is not yet available, so it cannot yet be concluded who directly pushed the commit to Bitbucket. The released build must be checked to confirm whether this commit is present in the failing environment.

The report separates **what was observed**, **what is inferred**, and **what remains unverified**. The goal is to fix the bug, improve tests, and strengthen review processes—not assign personal blame just because a name appears in `git blame`.

## 8. Common Mistakes and Misconceptions

| Claim / Issue | Why It Is Incorrect or Incomplete | How to Handle |
| --- | --- | --- |
| "The Author name in Git is definitely who pushed." | Author is commit metadata; push is a separate action. | Check PR/activity and push logs/audit if available. |
| "Two commits with the same message are the same commit." | Messages do not identify objects. | Compare full hashes, parents, and diffs. |
| "The commit isn't on main, so it never existed." | The commit may be on another branch, a deleted branch, or rewritten history. | Check accessible refs, PRs, and available audits. |
| "Blame points to An, so An caused the bug." | Blame reflects the last commit touching a line under the inspected ref/mode. | Read the diff, PR, original design, and sequence of changes. |
| "Commit date is the date the author wrote the code." | AuthorDate and CommitDate can differ; metadata timestamps can be altered. | Inspect `--format=fuller`, timezones, and PR/audit activity. |
| "After a squash, only one contributor was involved." | Squash combines multiple commits; contributor details in the PR/source branch may be richer. | Read the PR, source commits, reviewers, and merge activity. |
| "Review approval proves all tests ran." | Approval is a review action; test results live in a separate check system. | Check Pipeline status, merge checks, and build version. |
| "Commit name/email doesn't match the account, so it's forged." | May be due to email config, aliases, bots, or rebase/cherry-pick. | Check configuration, workflow, and evidence before concluding. |

### Command Summary List

```bash
git log origin/main -n 10 --oneline                    # Recent commits
git log --graph --decorate --all --oneline             # Graph of known refs
git show --no-patch --format=fuller <commit>            # Author/Committer/dates
git show --stat <commit>                                # Changed files and line counts
git show <commit> -- path/to/file                       # Diff on a single file
git log origin/main -- path/to/file                     # File history
git log origin/main --follow -- path/to/file            # Track across renames
git blame origin/main -- path/to/file                   # Commit per line
git remote -v                                           # Verify the right remote
```

Placeholders `<commit>` and `path/to/file` are **values to replace**, not literal strings to type. These commands assume the local copy has `origin/main`; if the repository uses `master` or another branch, substitute the appropriate ref.

## 9. Self-Check Lab Exercise

Use a Bitbucket Cloud repository that you are **authorized to read**. If no practice environment is available, create your own sample repo with a few simulated commits and a test PR according to your team's policy.

1. In Bitbucket, open the **Commits** list of the default branch. Record the hashes and messages of the three most recent commits.
2. Select a commit that modifies a source file. View the changed files list and diff to describe the change accurately.
3. In the Git CLI, run `git show --no-patch --format=fuller <hash>`. Compare **Author/AuthorDate** with **Committer/CommitDate**; explain if they differ.
4. Run `git log <branch> -- <file>` and `git blame <branch> -- <file>` to find the most recent commit modifying a line. Record the inspected branch/ref and path.
5. Find the related PR (if any). Identify the PR author, reviewers, and merger from Bitbucket activity; distinguish them from the commit Author.
6. Write a 4–6 sentence report stating the **hash, changed lines/files, Git metadata, PR data, and unverified items**.

### Review Questions

1. How do `Author` and `Committer` differ? What scenarios cause them to differ?
2. Why is `git blame` insufficient to conclude who caused a bug?
3. Why might a commit be visible on a feature branch but not yet on `main`?
4. If a PR used **squash merge**, where can you find the source commits?
5. If you want to know **who pushed** a change to Bitbucket, what additional data sources are needed beyond `git log`?
6. When investigating a production bug, why must you identify the **commit/tag of the running version** rather than only checking current `main`?

**Hints:** (1) Author is the author recorded in metadata, Committer is the person/process that created the commit object; rebase/cherry-pick can change Committer; (2) blame only shows the most recent commit associated with a line; (3) different branches; (4) the PR's Commits tab or surviving source refs/branches; (5) push events/audits/logs if provided; (6) branch history may advance after a release.

## 10. References

- [Git — git-log](https://git-scm.com/docs/git-log): filtering history and formatting metadata.
- [Git — git-show](https://git-scm.com/docs/git-show): inspecting commit contents, metadata, and diffs.
- [Git — git-blame](https://git-scm.com/docs/git-blame): identifying the commit associated with each line.
- [Git — gitrevisions](https://git-scm.com/docs/gitrevisions): how to reference commits, branches, and parents.
- [Atlassian Bitbucket Cloud documentation](https://support.atlassian.com/bitbucket-cloud/): guides for Source, Commits, Pull requests, and features in the active Cloud version.

## Summary

When reading history in Bitbucket, identify the **exact repository, branch, or release commit**, then inspect the **hash, Author/Committer metadata, message, and diff**. Use **file history** and **blame** to narrow down the code, then cross-reference **pull requests, reviews, merge checks, Pipelines**, and activity records when needed. Git tells you **the identity recorded inside the commit**; to determine who performed actions in Bitbucket and assess responsibility, additional appropriate evidence is required. A good conclusion always states clearly what has been verified and the limitations of the data.
