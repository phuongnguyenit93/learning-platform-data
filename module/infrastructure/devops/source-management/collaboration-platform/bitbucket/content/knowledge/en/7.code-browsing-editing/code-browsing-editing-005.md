# Using Blame to Trace Changes Line by Line

## 1. Lesson Objectives

In Bitbucket Cloud, development teams collaborate through Git repositories, branches, pull requests (PRs), code reviews, and Bitbucket Pipelines. When a line of code causes a bug, unexpectedly changes behavior, or needs explanation, inspecting only the current version is often insufficient. **Blame** helps identify the most recent commit that put each line into the state being viewed, enabling you to find change context and discuss it with the team.

After this lesson in the **Code Browsing and Editing** chapter, you can:

- Explain how **Git blame** attributes a commit, author, and timestamp to each line in a file version.
- Open **Annotate/Blame** directly in the Bitbucket Cloud UI to find related commits.
- Use `git blame`, `git show`, `git log`, and appropriate options to investigate line by line.
- Distinguish blame from **History**, **Diff**, history search, and code review.
- Recognize cases where blame can be misleading: reformatting, renames, moving code across files, squash/merge, deleted lines, and incomplete Git history.
- Record evidence and ask respectful technical questions to owners instead of assigning personal blame.

> **Scope:** Examples use **Bitbucket Cloud** at https://bitbucket.org and the Git CLI. UI button names may change. Bitbucket Data Center has a different layout. Person, commit, and repository names in this lesson are illustrative only.

## 2. What Is Blame? What Can and Cannot It Answer?

`git blame` (also called **Annotate** in some interfaces) displays **the last commit that modified each line** of a file at a specific version. Output typically includes the commit ID, author name, timestamp, line number, and line content.

Illustrative example when investigating an access-control function:

```text
9a31ef0 (An    2026-09-12 10:25:00 +0700 28) if (!user.active) {
9a31ef0 (An    2026-09-12 10:25:00 +0700 29)   return false;
71b2c43 (Binh  2026-11-03 14:10:00 +0700 30) }
4d5e6f7 (Chi   2026-12-01 09:15:00 +0700 31) return user.role === 'admin';
```

Each line points to **one commit attributed by Git at trace time**, not a full list of every edit ever made to that line. Line 31 is attributed to commit `4d5e6f7`; this does not assert that Chi designed the entire function, introduced the bug, or was the last person to review/merge the commit.

| Tool | Primary Question | Limitations |
| --- | --- | --- |
| **Blame / Annotate** | From which commit did this line appear in the version being viewed? | Shows only the attributed edit for currently existing lines; does not show history of deleted lines. |
| **File History** | Which commits affected the file's history? | You must still open diffs to see exact changes; simplified history may skip some commits during merges. |
| **Commit diff / Show** | What did that commit add, edit, or remove? | Describes only changes in the selected commit. |
| **PR / Code review** | Why was the change proposed, discussed, and accepted? | Not every commit has a PR or complete comments. |
| **`git log -S` / `git log -G`** | In which commits was a code string or pattern added/removed? | Output is a history of commits matching the search condition, not line-by-line annotations of the current file. |

**Practical rule:** Blame is an **investigation starting point**. Always open the commit diff, commit message, PR, or linked ticket to understand **why** the change was made.

## 3. Preparing Before Tracing

For accurate analysis, identify all four pieces of information:

1. **Repository:** e.g., private repository `nhom-san-pham/api-service` where you have **Read** permission.
2. **Branch or commit:** e.g., `main`, `release/2.0`, or the commit ID of the failing release.
3. **File path:** e.g., `src/services/access-control.ts`; Git file names are case-sensitive.
4. **Lines or code snippet:** e.g., lines 28–35, function name `canAccess`, or the suspicious expression.

If a user reports a bug on an older release, **do not default to inspecting the latest `main` branch**. Use the commit or tag corresponding to the running version. Running blame on two different versions can attribute the same line to two different commits.

**Required permissions:** **Read** permission on a private repository is usually sufficient to view Source, commits, and blame in the UI or read Git history after cloning. Write/Admin permissions are not needed, and you do not need to test-push, create PRs, or edit pipelines to use blame.

## 4. Using Annotate/Blame in Bitbucket Cloud

### Step 1 — Select the Right File Version

1. Sign in to Bitbucket Cloud with an Atlassian account authorized to access the repository.
2. Open the right **workspace → repository**.
3. In the repository menu, select **Source**.
4. Select the branch, tag, or commit to investigate in the version selector (e.g., `main` or `release/2.0`).
5. Browse the directory tree or find the file via the filter box, then open the source file.

If you only view PR **Files changed**, that is the diff of the proposed change. Bitbucket Cloud provides Annotate/Blame on the file's **Source** view; do not assume the same button is always available directly inside the PR diff screen.

### Step 2 — Enable Annotate/Blame Mode

On the file's **Source** view page, locate the **…** actions menu above the file content. Select **Annotate/Blame** (labeled **Annotate** or **Blame** in some older interfaces).

Bitbucket displays annotations per line or line group, typically showing the commit that modified the line, author, timestamp, and a link to the commit. You can click the commit ID to open details, view the diff, and trace back to the PR if linked.

> Atlassian renamed **Annotate** to **Annotate/Blame** to make this feature easier to recognize. If you do not see it, make sure you have **a file** open in Source, not a directory or a PR diff page. Menu positions and layouts may vary across UI updates.

### Step 3 — Trace Back from Line to Context

Example: the permission check line in `src/services/access-control.ts` has an annotation pointing to commit `4d5e6f7`. Perform:

1. Record the **commit ID**, path, line number, and **original branch/commit being viewed**.
2. Open the commit from the annotation, and read the **commit message** and **diff**.
3. Inspect other files edited in the same commit; many changes only make sense when examined together.
4. If a linked PR exists, read its description, review comments, Bitbucket Pipelines results, and merge checks at the time of the change.
5. Cross-check business requirements or tickets before concluding whether the line is right or wrong.

### Step 4 — Compare Between Two Versions

If line 31 belongs to commit A on `main` but to commit B on `release/2.0`, inspect the difference between the two branches. Blame reflects the history **of the selected version**, not the entire repository.

**UI fails to load blame?** In some cases, Bitbucket Cloud may display "Something went wrong" when opening Annotate/Blame. You can still use the Git CLI in a full clone to cross-check; do not immediately assume the repository is corrupted or that you lost permissions.

## 5. Tracing with the Git CLI

The Git CLI is helpful when focusing on a specific line range, ignoring whitespace-only edits, or finding the origin of code moved from another file.

### 5.1. Fetch Necessary History

With a cloned repository and valid access permissions:

```bash
# Run inside the cloned Git repository directory.
git status
git fetch origin
git branch -r
```

`git fetch origin` downloads commits and updates local remote-tracking refs without **pushing to Bitbucket**. This command requires network connectivity and read access. To keep your investigation context fixed, record the commit ID rather than relying solely on a branch name that can move over time.

### 5.2. Blame an Entire File or a Line Range

```bash
# Blame against the local repository's HEAD version:
git blame -- src/services/access-control.ts

# Blame against the fetched origin/main branch:
git blame origin/main -- src/services/access-control.ts

# View only lines 28 to 35 (inclusive):
git blame -L 28,35 origin/main -- src/services/access-control.ts

# Same range above, starting at line 28 for 8 lines:
git blame -L 28,+8 origin/main -- src/services/access-control.ts
```

In this syntax, `origin/main` must exist in the clone and the path must be valid in **the file tree of the version being viewed**. If the repository has not been fetched or is a partial/shallow clone, results may lack historical context.

> Do not confuse blame's `-L 28,35` with `git log -L`: both support investigating code segments, yet have different semantics and output formats.

### 5.3. Reading Blame Output

Given a line such as:

```text
4d5e6f7 (Chi 2026-12-01 09:15:00 +0700 31) return user.role === 'admin';
```

| Part | Meaning |
| --- | --- |
| `4d5e6f7` | Abbreviated hash of the commit attributed to the line. |
| `Chi` | **Author** name recorded in commit metadata; may differ from the merger or reviewer. |
| `2026-12-01 09:15...` | Author timestamp in the commit; not necessarily the production deployment time. |
| `31` | Line number in the displayed file version. |
| `return user.role...` | Line content in the version being viewed. |

You can inspect the full commit:

```bash
# Replace the illustrative hash with the actual hash from blame.
git show --stat 4d5e6f7
git show 4d5e6f7 -- src/services/access-control.ts
```

`git show` reveals what the commit modified. If the commit only renamed a variable or reformatted code, continue tracing earlier history instead of attributing the entire business decision to this commit's author.

## 6. Useful Blame Options During Investigations

| Option | Usage | When to Use |
| --- | --- | --- |
| `-L 28,35` | Restricts to lines 28–35 | Only need to trace a specific region, reducing output. |
| `-w` | Ignores whitespace differences when attributing origin | File recently changed indentation, spaces, or underwent bulk formatting. |
| `-M` | Detects lines/blocks moved **within the same file** | Functions or code blocks were reordered. |
| `-C` | Finds code moved/copied **across files** | Refactoring split modules or moved functions to another file. |
| `-C -C` or `-C -C -C` | Expands search for copied code across history | When a single `-C` still stops at the file creation/split commit. |
| `--ignore-revs-file=<file>` | Skips listed commits when attributing blame | Team ran a repo-wide formatter pass. |
| `-e` | Displays author email instead of name | Only when inspecting metadata in compliance with privacy policies. |
| `--line-porcelain` | Structured per-line output for scripts | Automated blame parsing requiring a more stable format than the default table. |

### Ignoring Formatting Changes

```bash
# Ignore whitespace:
git blame -w -L 28,35 origin/main -- src/services/access-control.ts

# Find origin when code blocks moved:
git blame -w -M -C origin/main -- src/services/access-control.ts
```

`-w` only ignores whitespace differences when comparing lines; it **does not** automatically restore edited content. `-M` and `-C` increase analysis work, may run slower on large histories/files, and are not guaranteed to catch heavily rewritten code.

### Ignoring Team-Approved Formatter Commits

If the repository already maintains a file listing agreed-upon formatter commits to skip, such as `.git-blame-ignore-revs`:

```bash
# .git-blame-ignore-revs contains one full commit hash per line.
git blame --ignore-revs-file=.git-blame-ignore-revs \
  origin/main -- src/services/access-control.ts
```

This parameter is only useful **when the ignore file exists** and contains valid hashes. Never unilaterally ignore a suspect commit just to get a more "comfortable" conclusion; align with the team. Sometimes a line cannot be reliably attributed to an earlier commit after ignoring revisions, and Git marks it according to blame configuration.

### Tracking Across Renames or File Moves

Git blame **automatically follows whole-file renames** in history when sufficient information exists for detection. If code was only **partially copied or moved** to another file, use `-M`, `-C`, and cross-check with `git log`:

```bash
# View file history, including across renames:
git log --follow --oneline -- src/services/access-control.ts

# Find why a code string was added or removed:
git log --oneline -S'canAccess' -- src/services/access-control.ts

# Find commits modifying lines matching a regex:
git log --oneline -G'user\.role' -- src/services/access-control.ts
```

`--follow` applies to the history of **a single file path** in `git log`, not as a required option for `git blame`. `-S` searches for changes in the occurrence count of a string in diffs; `-G` finds added/removed lines matching a regular expression. Both searches can return different commit sets.

## 7. Example: Investigating a Bug After Refactoring

**Context:** The API rejects valid users after the team pushes new changes to `main`. In `src/services/access-control.ts`, the `canAccess` function contains:

```typescript
export function canAccess(user: User): boolean {
  if (!user.active) {
    return false;
  }
  return user.role === 'admin';
}
```

You want to know **why the current role check accepts only admin**, rather than immediately asking "who wrote this line?"

### Tracing Workflow

1. Identify the **commit or tag of the failing version**, the file path, and the line number containing the `role` condition.
2. In Bitbucket Cloud, open **Source → file → … → Annotate/Blame**; select the annotation on `return user.role === 'admin';`.
3. Save the displayed commit hash, then open the **commit diff** and linked PR (if any). Inspect the business description, reviewers, and build status.
4. If the latest commit only reformatted the entire file, try `git blame -w`. If the function was moved from another module, try `git blame -M -C`.
5. Run `git log -S` or `git log -G` to find commits adding/removing the role condition. Compare against existing tests to understand intended behavior.
6. Write an objective summary including the release version, file/line, relevant commits, suspected cause, and a reproduction example. Discuss in the PR or issue with the module owner.

**Example of an appropriate conclusion:**

> "On release version X, the permission check in `canAccess` at `src/services/access-control.ts` accepts only `admin`. Blame leads to commit A; the diff shows commit A introduced this condition after a refactor. The linked PR states the goal of blocking guest users. Requirements for `editor` users must be verified before modifying the logic."

What **cannot be concluded** from blame alone: "The author of commit A caused the bug," "this ran in production since the commit date," "all changes before A are irrelevant," or "merge checks/Pipelines thoroughly tested this business case."

### Extension: Can Deleted Lines Be Traced with Blame?

Blame on the current version **does not show deleted lines**. If you suspect an old check was removed, use:

```bash
# Find commits changing the occurrence count of a specific string:
git log --oneline -S'user.active' -- src/services/access-control.ts

# Inspect the suspect commit's diff after finding the hash:
git show <commit-hash> -- src/services/access-control.ts
```

In the last command, replace `<commit-hash>` with the actual hash; angle brackets are instructional notation, not literal characters to run. If the code was deleted in a very old version, you may need to trace the file under its old name or run against full history.

## 8. Limitations of Blame and Common Misconceptions

1. **The last commit is not the sole responsible party.** Author metadata can be set arbitrarily, commits can be squashed/rebased/cherry-picked, and reviewers/mergers also participated in the decision.
2. **Formatters obscure origin.** A commit changing spaces or line breaks can appear on many lines even though the logic was written long ago. Compare with `-w` or team-approved ignore-revs.
3. **Code moved across files.** When code is moved or copied, regular blame may point to the refactoring commit. Try `-M -C` and `git log --follow` along the relevant paths.
4. **Deleted lines no longer appear.** Use `git log -S/-G`, `git show`, and diffs between commits to locate deletions or replacements.
5. **Wrong version.** Blame on latest `main` does not reliably explain bugs in an older build/tag. Record the exact release hash/tag.
6. **Incomplete clone history.** A shallow clone lacking ancestor commits causes blame to stop at the history boundary; fetch deeper history if authorized and permitted.
7. **Do not infer intent from author name.** Blame does not reveal ticket context, business requirements, code review decisions, or runtime impact.
8. **Blame does not replace testing.** When fixing a line, you still need tests, PR reviews, merge checks, and Pipelines aligned with team workflows.

In team communication, ask **"What requirement was this change introduced to address?"** rather than **"Who broke the code?"** The goal is to restore context and fix bugs quickly and accurately.

## 9. Common Troubleshooting

| Symptom | Possible Cause | Check / Action |
| --- | --- | --- |
| Cannot find **Annotate/Blame** in a PR | Feature lives on **a file's** Source page, not necessarily on the PR diff | Open the file in Source at the corresponding branch/commit, then use the `…` menu. |
| Bitbucket reports **Something went wrong** when opening blame | Temporary UI/service error | Retry later, check read permission, and run `git blame` in a clone to cross-check. |
| `fatal: no such path ... in HEAD` | Wrong path, wrong casing, file does not exist at viewed commit, or untracked | Check `git ls-tree -r --name-only <revision>`, pick the right revision and path. |
| `fatal: not a git repository` | Terminal is outside a Git directory | Open terminal inside a valid clone, confirm `git status` works. |
| Blame shows only a recent commit after formatting | Whitespace or code reordering altered attribution | Try `-w`, `-M`, and ignore-revs where appropriate. |
| Blame attributes the entire file to a new-file commit | Refactoring split files or commit history is incomplete | Try multiple `-C` flags, check `git log --follow` and shallow clone status. |
| `origin/main` does not exist | Remote/branch has a different name or hasn't been fetched | Check `git branch -r`, `git remote -v`, then use the right ref. |
| Cannot view private repo or clone is rejected | Missing Read permission, wrong SSH/HTTPS authentication | Verify account, URL, repository permissions, and credentials with an admin. |
| Results differ between Bitbucket and local machine | Viewing two different commits, local hasn't fetched, or uncommitted edits | Record exact viewed hash, fetch if appropriate, and run `git blame <revision> -- <path>` to compare. |
| Cannot find a deleted line | Blame examines only lines still present in the target version | Use `git log -S/-G`, commit diffs, and older revisions. |

If the repository uses Git LFS or contains binary files, line-level blame may not be suitable: choose source text files or specialized analysis tools. Do not push commits or alter protected branches just to "fix" the blame view.

## 10. Guided Practice Lab

**Scenario:** In a test repository or authorized readable repo, `src/services/access-control.ts` contains the `canAccess` function. You want to know which commit most recently modified the permission check condition on `main`.

### Tasks

1. In Bitbucket Cloud, open **Source**, select `main`, and open the target file.
2. Open **Annotate/Blame**, find the `role` condition line, and record **commit hash + author + timestamp + line number**.
3. Open the commit diff; record related files and any linked PRs.
4. In a local clone, run the equivalent commands below with your actual path and line range:

   ```bash
   git fetch origin
   git blame -L 20,35 origin/main -- src/services/access-control.ts
   git blame -w -M -C -L 20,35 origin/main -- src/services/access-control.ts
   git log --oneline -S'canAccess' -- src/services/access-control.ts
   ```

5. Compare the hash shown in default mode against the result with `-w -M -C`. If they differ, explain the possibility of a formatting or code-move commit; if identical, note that no difference was observed in the checked range.
6. Write a 4–6 sentence conclusion separating **facts from Git** from **root-cause hypotheses**. Propose next steps such as reading the PR, checking tests, or consulting the owner.

**Investigation Report Template**

| Field | Information to Fill |
| --- | --- |
| Repository / version | Workspace, repo name, hash/tag/branch viewed |
| File / line | Exact path, line(s), or function |
| Commit from blame | Hash, author, timestamp |
| Commit diff | Relevant change content |
| PR / issue / CI | Contextual links if available |
| Verification evidence | UI and CLI results; if they differ, state possible reasons |
| Conclusion / next steps | What is known, what is uncertain, person/team to contact |

### Self-Check

1. How does `git blame` differ from `git log --follow`?
2. Why might a commit that reformats a file appear as the author of many lines?
3. When moving a function from `auth.ts` to `access-control.ts`, which options should you try?
4. Why must you select the exact hash/tag of the failing version before running blame?
5. If an old code line was deleted, why is blame on the current version insufficient?
6. Does blame prove that the person listed in the author column caused the production bug?

## 11. Completion Checklist

- [ ] I know the purpose and limitations of blame.
- [ ] I can identify the repository, branch/commit, file, and lines to analyze.
- [ ] I know how to open **Source → file → Annotate/Blame** in Bitbucket Cloud.
- [ ] I can read the hash, author, timestamp, and line content in the output.
- [ ] I can use `git blame -L` and `git show` to verify changes.
- [ ] I know when to try `-w`, `-M`, `-C`, and ignore-revs.
- [ ] I know how to find deleted-line history using `git log -S/-G`.
- [ ] I do not confuse blame with PR review, actual authorship, or incident root cause.
- [ ] I can present an evidence-backed conclusion on the right version with next verification steps.

Blame delivers the greatest value when used as a **context-finding tool**. Combining line-level annotations with commit diffs, PRs, code reviews, and Bitbucket Pipelines status helps teams investigate accurately while preserving proper collaboration and branch protection workflows.

## Official References

- [Git blame — Git Documentation](https://git-scm.com/docs/git-blame)
- [Git log — Git Documentation](https://git-scm.com/docs/git-log)
- [Git show — Git Documentation](https://git-scm.com/docs/git-show)
- [Improving discoverability of the git blame functionality on Bitbucket Cloud UI — Atlassian](https://www.atlassian.com/blog/bitbucket/improving-discoverability-of-the-git-blame-functionality-on-bitbucket-cloud-ui)
- [Add, edit, and commit to source files — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/add-edit-and-commit-to-source-files/)
- [Commits missing from file's history dropdown on Bitbucket Cloud UI — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/commits-missing-from-files-history-dropdown-on-bitbucket-cloud-ui/)
