# Reading File-by-File Diffs and Identifying Changes That Require Attention

## 1. Lesson Objectives

In Bitbucket Cloud, **code review** is the step of inspecting changes before integrating code through a **pull request (PR)**. Reviewers need to understand not only which lines of code were added or removed, but also their impact on business logic, security, data, compatibility, and the release workflow. A PR may contain application code, tests, Bitbucket Pipelines configurations, webhooks, runners, and dependency files; missing a small file can sometimes cause greater consequences than a long change.

After this lesson in the **Code Review** chapter, you will be able to:

- Read **file-by-file diffs** in the **Files changed** tab of Bitbucket Cloud.
- Understand `+`, `-`, context lines, `@@` hunks, old/new line numbers, and the meaning of different file change types.
- Use the file tree, filters, search, unified/side-by-side view, show/hide whitespace mode, and **Viewed** to review systematically.
- Prioritize high-risk changes: authorization, APIs, data, migrations, dependencies, CI/CD, secrets, logs, and concurrency.
- Cross-check diffs against **full source files**, commits, business requirements, tests, and build status.
- Write actionable line/file comments, create tasks when needed, and re-check modified parts after review.

> **Scope:** This guide applies to **Bitbucket Cloud**. Button names or layouts may vary by UI version. The reader is assumed to have at least **Read** permission on the assigned private repository. This lesson focuses on **diff analysis and issue detection**, not automatically concluding any change is a bug without sufficient context.

## 2. Understanding Diffs in a Pull Request

A **diff** is a representation of the difference between two states of code. In a PR, changes on a **source branch** are proposed to be merged into a **destination branch**. For example:

```text
Repository: nhom-san-pham/api-service

             A---B---C  main (destination)
                  \
                   D---E  feature/access-check (source)

PR: feature/access-check  -->  main
Review: the changes that the PR proposes compared to the destination branch
```

The first thing to check is the **correct repository, source branch, and destination branch**. If the author intended to bring changes from `feature/access-check` into `develop` but the PR points to `main`, the displayed diff may be larger than expected or contain changes outside the release scope.

### 2.1. A Diff Is Not the Entire File

A standard diff only shows the regions with changes and a few surrounding **context lines**. Two lines located far apart may belong to different **hunks**. Therefore, a line that looks correct in the diff can still be wrong when considering calling conditions, transactions, or permission checks elsewhere.

In Bitbucket Cloud, you can open **View entire file** from a file diff's menu to view the full contents, or **Open in source** to view the file in Source. For high-impact changes, read the broader context before commenting.

### 2.2. Common File Statuses

| Change type | Indicator / meaning | Questions a reviewer should ask |
| --- | --- | --- |
| **Added** | New file in the target version of the change | Is the file necessary, and does it contain secrets, copied code, or insecure configuration? |
| **Modified** | One or more lines or file metadata changed | How do logic, tests, permissions, and behavior differ before and after the change? |
| **Deleted** | File was deleted | Do any imports, jobs, documentation, or other configurations still depend on it? |
| **Renamed / Moved** | File path or name changed; Git may detect a rename based on similarity | Is this only a rename or accompanied by logic changes? Have imports and build paths been updated? |
| **File mode changed** | Executable permission or Git metadata changed; content may remain the same | Why did a script become executable or vice versa? |
| **Binary / generated / large file** | May not have a line-by-line readable diff in the UI | Should we inspect the artifact, generation source, size, license, sensitive data, and packaging impact? |

> Git does not store a "rename" action as a fixed entity; diff tools typically infer renames based on content similarity. Therefore, a large move may appear as **delete + add file**, depending on the extent of changes and how it is displayed.

## 3. Reading the Structure of a Line-by-Line Diff

Consider a hypothetical diff in a PR fixing an access control check:

```diff
diff --git a/src/security/access.ts b/src/security/access.ts
index 1a2b3c4..5d6e7f8 100644
--- a/src/security/access.ts
+++ b/src/security/access.ts
@@ -24,7 +24,7 @@ export function canRead(user, resource) {
   if (!user.active) {
     return false;
   }
-  if (user.tenantId !== resource.tenantId) return false;
+  if (user.tenantId === resource.tenantId) return false;
   return user.permissions.includes("read");
 }
```

| Component | How to read it |
| --- | --- |
| `diff --git a/... b/...` | File paths in the before/after versions. |
| `--- a/...` | The **old** side (before). |
| `+++ b/...` | The **new** side (after). This is a metadata line, not a newly added line of code. |
| `@@ -24,7 +24,7 @@` | A hunk: starting at line 24 of the old version for 7 lines; starting at line 24 of the new version for 7 lines. |
| Line starting with `-` | A line removed or replaced from the old version. |
| Line starting with `+` | A line newly added or replacing an old line in the new version. |
| Line starting with a space | A **context** line, unchanged in this hunk. |

In the example, only one character changed: the condition **`!==`** became **`===`**. Yet the impact is huge: the new code may reject users in the same tenant and allow users from a different tenant to proceed to the `permissions` check. A reviewer who only looks at "2 lines changed" or "1 file changed" can easily misjudge the risk level.

**Practical reading approach:** Identify before/after, restate the behavior in natural language, list true/false cases, and locate corresponding tests. For authorization condition changes, prioritize checking the **denial cases** alongside the allowed cases.

### 3.1. Line Numbers and Both Sides of a Diff

In **side-by-side** mode, the left column is usually the old code and the right column is the new code; each side has its own line numbers. In **unified** mode, both versions are interleaved with `-`/`+` prefixes. Comments on an old line and a new line can address two different questions: *why the old logic was removed* versus *why the new logic was added*.

When reporting a bug, quote a brief snippet of the new code and point to the **new line in the PR**, along with a reproduction scenario. Do not rely on fixed diff line numbers as permanent identifiers: after a new commit, line positions can shift.

### 3.2. Whitespace and Formatting Changes

A diff can become large due to tab/space changes, line endings, or reformatting a file. In Bitbucket, the **Whitespace changes** option controls whether whitespace changes are shown. Turning it off can help focus on logic, but do not ignore whitespace where it is **semantically significant**, such as YAML, Python, Makefiles, or multiline strings.

When suspecting an empty diff caused by formatting changes, turn **Whitespace changes** back on before concluding the file is unchanged.

## 4. Opening and Navigating Files Changed in Bitbucket Cloud

### Step 1 — Confirm PR Context

1. Sign in to the right Atlassian account and open the repository containing the PR.
2. Select **Pull requests** and open the assigned PR.
3. Read **Title, Description, Source, Destination**, linked work items, author, and PR status.
4. Open the **Files changed** tab to inspect file diffs. Use the **Commits** tab when you need to inspect individual updates; check **Overview → Activity** to read discussions and status.

If the PR targets an unexpected destination branch or the changes do not match the ticket, clarify before doing a detailed review.

### Step 2 — Use the File Tree and Filters

The **Files changed** tab has a **file tree** to jump quickly to each file. You can:

- Select a filename in the tree to jump to its diff.
- Use **Filter files** to filter by file name/path. Prefix with `!` to exclude files matching the search keyword.
- Use **Search changes** to search within changed lines; select a result to jump to the corresponding line.
- Sort by tree order or recent comments depending on UI options.
- Select **Comments** to quickly navigate to unresolved or resolved comments.

For example, a security reviewer can search for `auth`, `permission`, or `token` in filenames and use Search changes to find `role` or `tenantId` in the diff. This is a navigation aid and **does not guarantee finding every issue**: code can alter behavior through config files, renamed functions, or files without those keywords.

### Step 3 — Choose an Appropriate Display Mode

In **Files changed**, open **Settings** at the top corner of the page to set diff preferences:

| Option | When to use it |
| --- | --- |
| **Unified** | Read changes in a single flow; suitable for narrow screens and commenting by block. |
| **Side-by-side** | Compare before/after in detail; useful for condition edits or structural changes. |
| **Syntax highlighting** | Makes code syntax easier to recognize; does not replace logic evaluation. |
| **Whitespace changes** | Enable when you need to see whitespace/indentation changes; temporarily disable when formatting noise obscures diffs. |
| **Word diff** | Highlights the exact characters/words modified within a line. |
| **Color accessibility** | Improves differentiation of changed regions for users needing color assistance. |
| **Load files: All at once / Individually** | View all files or one file at a time; especially useful for large PRs. |
| **File view: Tree / List** | Choose a file listing layout that makes navigation easy. |

Each file diff's **More options (…)** menu may also offer **View side-by-side**, **View entire file**, **Open in source**, **Add comment**, and **Collapse/Expand**. When you need to check how changes interact with unchanged parts, open the **entire file**.

### Step 4 — Distinguish All Changes from New Changes

In Files changed, Bitbucket Cloud lets you select **All changes**, **Changes since last review**, or a specific commit/commit range from the **Commits** list. When re-reviewing after the author makes updates from feedback, start with **Changes since last review** to inspect the new additions, then cross-check the **full diff** before concluding.

Mark **Viewed** on the file header after you finish reading it. Bitbucket collapses that file and remembers its state; if a new commit modifies a viewed file again, the file's Viewed status is reset so the reviewer knows to re-inspect it.

> **Viewed does not mean Approve.** Marking a file as viewed does not confirm the PR is safe or replace approvals and merge checks.

## 5. File-by-File Review Workflow: Purposeful Reading

An effective approach is **two-level reading**: first map out the impact of the entire PR, then read each file deeply according to risk level.

### 5.1. Pass 1 — Scan the Entire File List

Before reading line by line, read the **PR Description**, file list, added/removed line counts, paths, and change types. Group files by role:

| File group | Examples | Risks to watch for |
| --- | --- | --- |
| **Business logic** | `src/order/pricing.ts`, `src/auth/permissions.ts` | Boundary conditions, error handling, access control, data correctness. |
| **API / contract** | Controllers, JSON schemas, OpenAPI, protobuf | Breaking changes, error codes, validation, client compatibility. |
| **Database** | SQL migrations, ORM schemas, seed scripts | Data loss, locks, irreversible migrations, query performance. |
| **Authentication / authorization** | JWT validation, roles, scopes, ACLs | Bypasses, cross-tenant data exposure, excessive privileges. |
| **Secrets / configuration** | `.env.example`, config, IAM policies | Exposed tokens, insecure defaults, overly broad permissions. |
| **CI/CD and infrastructure** | `bitbucket-pipelines.yml`, Dockerfile, runner, webhook config | Deploying to wrong environment, secret access, pipeline not running, untrusted code sources. |
| **Dependencies** | Package manifests, lockfiles | Version changes, unused libraries, supply-chain risks. |
| **Tests** | Unit, integration, contract tests | Do tests accurately cover the new behavior, including failure and regression cases? |
| **Documentation / generated** | README, generated code, snapshots | Incorrect instructions, hard-to-review diffs, generated changes hiding real edits. |

Files with only a few lines like `bitbucket-pipelines.yml` or authorization policies should usually receive **high priority** despite a small diff size. Conversely, a lockfile with thousands of lines should be cross-checked against the manifest and expected dependency updates rather than reading every hash line-by-line once clear evidence of how it was generated is present.

### 5.2. Pass 2 — Read Each File Using Six Questions

For each file, answer:

1. **Why did this file have to change?** Does it belong to the PR goal and ticket?
2. **What is the before/after behavior?** Read the `-`/`+` line pairs and surrounding calls/functions.
3. **What inputs could cause failures?** Null, empty, malformed data, very large numbers, race conditions, insufficient permissions.
4. **What else is affected elsewhere?** Callers, API consumers, schemas, caches, configurations, backward compatibility.
5. **Are there tests for critical scenarios?** Happy path, errors, boundaries, authorization, migrations, or rollback when needed.
6. **Are there operational and security impacts?** Secrets, logs, permission changes, releases, webhooks, runners, Pipelines.

If you can only answer 1–2 questions, open **View entire file**, look up callers via Source, or check commits/docs instead of approving on gut feeling.

### 5.3. Pass 3 — Cross-Check Against PR Metadata and CI

From **Overview/Description**, review how the author describes the purpose, tests, and risks. In **Commits**, check the update history and which commits addressed feedback. Compare Bitbucket Pipelines results with the types of tests that actually ran; a green build only proves that the configured checks succeeded.

**Merge checks** may require approvals, successful builds, or resolved PR tasks. These requirements depend on repository/plan configuration. Human review and CI complement each other; neither alone guarantees the entire new behavior is safe.

## 6. Identifying Changes That Need Attention by Risk Level

Not every diff warrants the same amount of time. Carefully inspect changes that can break **business invariants** or widen access scope.

### 6.1. Logic Conditions and Access Control

Indicators that typically require deep inspection: replacing `&&` with `||`, `===` with `!==`, changing default values, removing negation conditions, changing check order, changing `return`/`throw`, or adding a catch block that swallows errors. For security logic, ask: "Can an **unauthorized user** pass through the new branch?"

```typescript
// Before: only allows reading resources within the same tenant.
if (user.tenantId !== resource.tenantId) return false;

// After: inverted condition, risking cross-tenant access.
if (user.tenantId === resource.tenantId) return false;
```

This is a signal that requires **tests for both same-tenant and cross-tenant cases**, not a reason to immediately conclude the author caused an incident: sometimes business requirements actually change. Reviewers should ask for explanation and evidence.

### 6.2. APIs, Data, and Transactions

Inspect closely when a PR modifies:

- Schemas or data types; risk of older clients failing to parse the new response.
- Validation, default values, HTTP status codes, pagination, or timestamp formats.
- SQL migrations dropping columns/changing data types, creating heavy indexes, or performing backfills without a safe strategy.
- Transaction boundaries, idempotency, retries, timeouts, and concurrency.
- Serialization/deserialization of user data, escaping, encoding handling, or file paths.

For example, adding a `NOT NULL` column to a large table may require a backfill plan and phased rollout. The diff only shows the SQL command added; the reviewer should ask about **existing data** and the **rollout procedure**.

### 6.3. Pipelines, Runners, Webhooks, and Secrets

For `bitbucket-pipelines.yml` or deployment files, check:

- Which triggers changed: `default`, `branches`, `pull-requests`, `tags`, deployments.
- Which runner is selected, network access permissions, images, and shell commands executed.
- Whether sensitive variables are properly referenced from **secured variables**/secret stores; whether they could be printed to logs or written into artifacts.
- **Which environment** deployment commands target, and whether required branch/tag conditions are enforced.
- Which endpoints webhooks send events to, and whether signature/source verification matches the receiving system.
- Whether a PR from an untrusted source could trigger code execution with privileged credentials.

Never paste tokens, passwords, private keys, or log contents containing secrets into PR comments. If a committed secret is discovered, report it through your organization's secret incident process; merely deleting it in a newer version does not remove it from Git history.

### 6.4. Dependencies, File Modes, and Generated Code

When a manifest such as `package.json` or `pom.xml` changes, check whether the lockfile matches and why the version was bumped. A new executable file may open unexpected execution paths. For generated/minified files, inspect the source generator and reproduction steps rather than "blindly approving" just because the diff is hard to read.

If a file was deleted or renamed, check imports, scripts, pipeline paths, Docker build contexts, config references, and tests. Renamed files can also break builds on case-sensitive operating systems.

## 7. Writing Context-Appropriate Review Comments

Bitbucket Cloud supports comments at three levels: **entire PR**, **single file**, and **one or more lines**. In the Files changed tab, select the **`+`** icon next to the line you want to comment on, or drag across multiple lines if the UI supports it. For whole-file issues, use **Add comment** on the file header; for architectural or PR-wide concerns, comment in **Overview → Activity**.

### 7.1. Comments Should Be Specific and Actionable

A good comment follows **observation → risk → question/suggestion → verification method**.

Example:

> "The `===` condition here appears to invert the previous tenant restriction logic. For a user in another tenant who has the `read` permission, this function could return `true`. I suggest keeping the `!==` check or adding tests for both tenants and clarifying the business requirement change."

Avoid purely subjective remarks like "Wrong" or "This code is bad", or forcing style preferences unrelated to team standards. If something is a preference and does not affect correctness, state clearly that it is an **optional suggestion**.

### 7.2. Comments, Tasks, and Code Suggestions

| Review tool | When to use it | Result |
| --- | --- | --- |
| **Comment** | Asking for rationale, suggesting improvements, or discussing | Thread supports back-and-forth discussion and can be resolved/reopened. |
| **Task** | Concrete work required such as fixing a bug or adding tests/docs | Tracked in the Tasks panel; merge checks can require tasks to be resolved. |
| **Code suggestion** | Short, self-contained fix snippet with sufficient context | The author or a user with Write access can apply the suggestion and commit if appropriate. |
| **Approve / Changes requested** | Submitting a review status after inspection | Records the reviewer's decision; merge impact depends on check configuration. |

When batching multiple pieces of feedback, select **Start review**, add your comments/tasks, and then click **Finish Review** to submit them together. When creating a task, state clear completion criteria, such as "Add test rejecting cross-tenant access" instead of "Review this part".

### 7.3. Tracking Outdated Feedback

After the author pushes new commits, line positions can shift and mark a comment as **outdated**. Use **Comments** to find unresolved/resolved comments or open comment threads from earlier revisions. A file's **Viewed** mark may be reset after the file changes; re-inspect the new diff and confirm tasks were genuinely addressed.

Reviewers should only **Approve** once they understand the significant changes and merge-blocking issues have been resolved or accepted according to team policy.

## 8. Cross-Checking with Git CLI When Needed

The Bitbucket UI is convenient for discussion, while Git CLI is useful when diffs are large, when inspecting file modes, checking whitespace, or analyzing a specific file scope. The commands below only **read** from a clone, except `git fetch` which downloads additional Git data locally.

```bash
# Inside a clone of a repository you are permitted to read:
git fetch origin

# List file statuses (A/M/D/R...) and diff statistics:
git diff --name-status origin/main...origin/feature/access-check
git diff --stat origin/main...origin/feature/access-check

# Diff of a single file, limiting scope:
git diff origin/main...origin/feature/access-check -- src/security/access.ts

# Warn about whitespace errors in the diff:
git diff --check origin/main...origin/feature/access-check

# Ignore whitespace changes when analyzing logic (use carefully):
git diff -w origin/main...origin/feature/access-check -- src/security/access.ts
```

In `git diff A...B`, the triple dot compares from the **merge base of A and B** to `B`, which is typically useful for viewing changes introduced by the feature branch. This is **close to the intent of a PR review**, though it is not guaranteed to match the UI at every moment: Bitbucket may compute diffs based on current branch states and options, and local remote-tracking refs might be stale.

If the PR comes from a **fork**, the remote may not be named `origin/feature/access-check`. Check `git remote -v` and `git branch -r` to identify the right source, add/fetch the remote only when permitted, or use the appropriate commit hashes.

To inspect file mode metadata:

```bash
# Replace the placeholder commit ID with an actual hash from the Commits tab:
git show --summary <commit-hash>
git show --stat <commit-hash>
```

In the last two commands, `<commit-hash>` is a placeholder and must be replaced with a real hash before running. If Bitbucket displays "The diff for this file is empty", the cause may be **whitespace-only changes currently hidden** or a **file-mode-only change**; `git show` helps confirm which it is.

Never run `git reset --hard`, force-push, or modify protected branches just to inspect a diff. Never run untrusted scripts or builds that have access to secrets solely because a PR requests review.

## 9. When a Diff Is Incomplete or Too Large

Bitbucket Cloud enforces display limits on diff data to ensure performance. According to current documentation, limits typically include **up to 2,000 changed lines or 100 KB of raw diff per file**, **8,000 changed lines across the entire diff**, and **200 files in a diff**. When exceeded, the UI may switch to loading **files individually** or omit rendering all content at once.

Cases to watch out for:

| Symptom | What to do |
| --- | --- |
| Diff is too large; files do not load together | Select **Load files → Individually**, navigate via the file tree; ask to split the PR by concern if it is too hard to review. |
| File appears in the tree but has no diff content | Check repository **Excluded files**, whitespace settings, file mode, or display limits. |
| Generated/minified files dominate the diff | Inspect the source generator and generation process; request separating formatting/generated commits where appropriate. |
| Binary files or images cannot be diffed as text | Look for previews, build outputs, and appropriate test criteria. |
| Diff fails to render in the browser | Retry loading, try another browser, or inspect via Git CLI; do not conclude "no changes". |

Repository admins can configure **Excluded files** using patterns to suppress **diff content** for matching files; those files **may still appear in the file tree**. Thus, "no diff shown" does not mean "no changes" or "already reviewed". If an important file is excluded from view, reviewers should inspect it via Source/CLI or coordinate with an admin.

When a PR is too large, ask the author to split it by **single change goal** (e.g., separate migration, behavior-preserving refactor, and feature), each with appropriate tests and PRs. Do not split tightly coupled changes in a way that leaves individual PRs unable to build.

## 10. Hands-on Exercise: Catching Small, High-Risk Changes

**Context:** A backend team is reviewing PR `feature/access-check` → `main` in the private repository `api-service`. The PR description states "Optimize access check and improve pipeline". The PR modifies:

```text
M src/security/access.ts
M src/security/access.test.ts
M bitbucket-pipelines.yml
M package.json
M package-lock.json
M docs/access-control.md
```

The reviewer is assigned to evaluate **authorization**, **tests**, and **deployment risk**.

### Task A — Map the Impact

1. Open the PR and confirm the **source/destination** branches are correct.
2. Go to **Files changed**, review the file list, and identify priority files.
3. Open `src/security/access.ts` and locate the modified tenant condition as in Section 3.
4. Read `access.test.ts`: do tests cover cross-tenant and inactive-user cases?
5. Read `bitbucket-pipelines.yml`: were triggers, images, runners, deployment scripts, or secret access modified?
6. Compare `package.json` and the lockfile: is the new package needed for access control logic, or did it appear from an unrelated operation?
7. Read `docs/access-control.md`: does the documentation describe before/after behavior and affected users?

### Task B — Actionable Feedback

Write at least two comments:

- **On logic:** point out the `!==`/`===` difference, request confirmation of intent, and ask for cross-tenant tests.
- **On CI:** if the Pipelines file changes triggers or execution permissions, ask for an explanation of the impact on PR checks and deployments rather than guessing from the branch name alone.

For mandatory fixes, create a **task** with clear completion criteria. Mark each file Viewed after reviewing it. When the author pushes a new commit, open **Changes since last review** and re-inspect the modified files.

### Task C — Review Decision

Write a short review summary:

| Element | What to record |
| --- | --- |
| PR | URL/ID, source branch, destination branch |
| Scope | Which files changed and overall goal |
| High risks | Affected lines or files, before/after behavior |
| Evidence | Tests, commits, requirement description, Pipelines status |
| Feedback | Specific line or file questions/suggestions |
| Outcome | Ready to approve, changes needed, or insufficient info; state the reason |

**Expected outcome:** The reviewer does not stop at confirming "6 files viewed", but demonstrates that they identified the authorization impact, checked relevant tests, understood the CI changes, and stated clear action items before approving.

### Self-Check Questions

1. In a diff, what is the difference between `+++ b/file` and an added line starting with `+`?
2. Why can changing `!==` to `===` be more dangerous than changing hundreds of lines of documentation?
3. When should you use **View entire file** instead of reading only the hunk?
4. Is **Viewed** equivalent to **Approve**? What happens when a new commit modifies a file already marked Viewed?
5. If a diff has no content but the file still appears in the tree, what causes should you check?
6. Why does a green build not guarantee that authorization conditions in the code are correct?
7. When re-reviewing a PR after the author pushes a new commit, which filter should you start with?
8. For `bitbucket-pipelines.yml`, what impacts should a reviewer check beyond YAML syntax?

## 11. Completion Checklist

- [ ] I verify the repository, source, and destination of a PR before reading the diff.
- [ ] I know how to read `+`, `-`, `@@` hunks, context lines, and before/after line numbers.
- [ ] I distinguish added, modified, deleted, renamed, file mode, binary, and generated files.
- [ ] I use Files changed, the file tree, Filter files, Search changes, and commit filters.
- [ ] I know how to switch unified/side-by-side, toggle whitespace, and view the entire file when needed.
- [ ] I prioritize the file list by risk rather than diff size alone.
- [ ] I have checked logic, tests, data, APIs, permissions, CI/Pipelines, webhooks/runners, or secrets where relevant.
- [ ] I write line/file comments with evidence and actionable suggestions.
- [ ] I know how to use comments/tasks, Viewed, and Changes since last review.
- [ ] I understand diff display limits and know how to cross-check with Source or Git CLI.
- [ ] I only approve after reviewing critical changes and evaluating the appropriate review/CI results.

Systematic file-by-file diff reading helps Bitbucket teams catch issues before merge, reduce release risk, and get the most out of code review, merge checks, and Bitbucket Pipelines. A reviewer's goal is to understand the **actual impact of the changes** and communicate clear evidence, not merely check off every file as viewed.

## Official References

- [Review code in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Use pull requests for code review — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/)
- [Review a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/review-a-pull-request/)
- [Limits for viewing content and diffs — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/limits-for-viewing-content-and-diffs/)
- [Exclude files from pull request diffs — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/exclude-files-from-pull-request-diffs/)
- [Pull request diff is not shown or shown as empty — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/pull-request-diff-is-not-shown-or-shown-as-empty/)
- [Create a pull request for review — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/)
- [Git diff — Git Documentation](https://git-scm.com/docs/git-diff)
