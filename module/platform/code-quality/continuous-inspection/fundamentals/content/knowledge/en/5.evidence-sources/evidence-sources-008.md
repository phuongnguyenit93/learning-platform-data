# Git Information for Identifying Changes and Code Line Origins

When an analysis tool detects an issue, the team needs to know which code version contains the finding, in which commit the code line was changed, and which pull request (PR) introduced the change. Git provides evidence on history and relationships across versions: commits, branches, diffs, file history, and blame information. These data help teams isolate changes, link warnings to PRs, find context for a code line, and verify whether analysis results match the right version.

Git information is historical evidence stored in the repository. It supports investigation and traceability, yet does not by itself prove code is correct, that the person named in a commit actually wrote the code, or that a line carries a specific business intent. Read metadata alongside diffs, commit contents, PRs, tests, and technical context before drawing conclusions.

## What Types of Evidence Does Git Provide?

Git elements commonly used in continuous inspection workflows include:

| Data | What does it show? | Usage in quality inspection |
|---|---|---|
| **Commit ID (SHA)** | Identifies a specific commit object in the repository. | Ties analysis results, tests, and warnings to the exact code version. |
| **Parent commit** | Parent commit upon which the current commit is built; merge commits may have multiple parents. | Understands historical relationships and establishes comparison points. |
| **Branch and ref** | Named references pointing to commits, e.g., PR source branch or main branch. | Identifies the branch being analyzed and the target branch for comparison. |
| **Diff** | Changes between two file tree states. | Identifies files and lines added, modified, or deleted in a PR. |
| **Git log** | Sequence of commits, messages, authors, timestamps, and changed files. | Finds related commits and context of a change. |
| **Git blame** | Commit assigned by Git as the most recent change for each current line. | Traces the commit and credited person in a line's history. |
| **File history** | Commits that modified a file or path. | Finds prior fixes, regression changes, and rename history. |
| **Tag** | Named reference typically used to mark versions or releases. | Compares quality across release milestones. |

These data complement one another. Diff answers “what changed between two versions”; log answers “which commits took place”; blame answers “which commit is attributed to the current line”; and commit ID links all results to a definite version.

## Commit ID and Metadata: Identifying the Exact Version

A commit is an object in Git history containing a reference to a file tree, parent commits, a message, and author/committer metadata. Commit IDs are typically displayed as SHA strings. Repositories may use different object hash formats; in all cases, use the ID provided by the repository itself and CI system rather than inferring from branch names.

Useful commands:

```bash
# Current commit in workspace
git rev-parse HEAD

# Metadata of current commit
git show --no-patch --format=fuller HEAD

# Recent commits and changed files
git log --oneline --decorate -n 10
git log --stat -n 5

# Contents and changes of a specific commit
git show <commit-sha>
```

When investigating a warning, record at least the analyzed commit and the commit the PR points to. If the two values differ, understand why: CI might be analyzing an aggregated merge commit, the branch may have been updated after the run, or a report was saved from a previous run. Do not attach warnings to a PR based solely on branch name because branches can move to new commits.

### Author and committer are not the same concept

Git stores metadata for **author** (person credited as the author of the change content) and **committer** (person who created the commit object in current history). These two fields can differ, for example when a change is cherry-picked, reapplied, or integrated by someone else. Names and emails in metadata are supplied by whoever creates the commit; by themselves, they are not proof of identity authentication.

Commits can be signed with digital keys. When workflows require signature verification, `git verify-commit <commit-sha>` and key trust configuration can be checked. A valid signature confirms the commit was signed with the corresponding key and contents were not altered after signing; associating that key with an individual still depends on how the organization manages and verifies key identity. Not every repository requires signed commits.

Therefore, when documenting change origin, distinguish “Git records author as…” from “verified this person is the author.” Precise wording avoids misattributing responsibility when investigating bugs or vulnerabilities.

## Diff and Merge Base: Pinpointing Exact Changes

To see what a PR changed, compare the source branch against the target branch. For a PR branch whose latest commit is `HEAD`, the merge base is the nearest common ancestor between the source branch and target branch. Three-dot diff is typically used to view changes on the source branch since the merge base:

```bash
# Update target branch refs before comparing
git fetch origin main

# Identify common ancestor of target branch and HEAD
git merge-base origin/main HEAD

# View changes on current branch since merge base
git diff --find-renames origin/main...HEAD

# View changed file names and statuses only
git diff --name-status --find-renames origin/main...HEAD

# View changes for a specific file
git diff origin/main...HEAD -- src/orders/OrderService.java
```

In the example, `origin/main` is the fetched target branch ref; replace with the repository's actual ref. The `A...B` syntax in `git diff` compares the merge base of A and B against B. It is suitable for viewing PR branch changes since the common point. The `A..B` or `A B` syntax compares two tree states directly; these two comparison forms answer different questions when the target branch has moved forward.

When reading diffs, inspect added, modified, deleted, and renamed files alike. A deleted file may remove a protective check; a renamed file may cause systems to display changes as delete-plus-add if renames are not detected. For large changes, check statistics first and then drill into individual files:

```bash
git diff --stat origin/main...HEAD
git diff --check origin/main...HEAD
```

`git diff --check` detects certain whitespace formatting issues in diffs, such as trailing whitespace. This is a supporting check, not a replacement for lint, tests, or reviews.

### Why does merge base matter?

Suppose the main branch received new commits after a feature branch was created. If comparing only against an old commit stored in config, the PR may be credited with extra or missing changes. If the target branch updates, or the PR is rebased or merged, the comparison point can shift. Analysis tools need the right target branch and source commit to determine new code, changed files, and new issues.

In CI, record both the source SHA and base SHA used for PR analysis. If the pipeline runs on a temporary merge commit generated by the PR platform, know which commit that is and which merge operation it represents. Do not confuse the test merge commit SHA with the PR source branch SHA.

## Git Blame: Tracing Code Line Origins

`git blame` displays the commit Git assigns to each line in the current file version. This command is useful when a warning appears on a specific line and the reviewer wants to know which commit introduced or last modified that line.

```bash
# View origins of lines in a file
git blame src/orders/OrderService.java

# View only a range of lines
git blame -L 40,65 -- src/orders/OrderService.java

# Open commit assigned to a line
git show <commit-sha>
```

A common investigation workflow is:

1. Open the warning and note file, line, rule, and analyzed commit.
2. Run blame on the exact file version of that commit or check out the exact commit before running.
3. Note the commit assigned to the line and inspect its contents via `git show`.
4. Read the commit diff along with neighboring lines to understand the change and rationale stated in the message.
5. Check earlier history and related PRs if broader context is needed.

**Blame does not definitively identify who first wrote a line of code.** It usually points to the most recent commit Git attributes to the current line. A line may have been copied, moved, reformatted, or rewritten; the last commit may be a refactoring commit rather than where the original idea or bug appeared. Commit messages are also only details supplied by the committer and do not necessarily explain full design decisions.

### Tracking moved or copied code lines

When a function is moved or copied to another file, default blame may attribute lines to the move or copy commit. Git provides options to detect certain moves and copies to trace history further back:

```bash
# Find lines moved within the same file
git blame -M src/orders/OrderService.java

# Attempt to detect lines copied from other files
git blame -C src/orders/OrderService.java
```

These options rely on content matching and heuristics; they are useful for investigation yet do not guarantee exact recovery of semantic origin. For large refactors, combine blame with `git log`, `git show`, file history, and PRs. Do not treat heuristic output as definitive conclusions about ownership or personal responsibility.

## File History and Tracing Prior Changes

`git log -- <path>` lists commits affecting a path. When a file is renamed, `--follow` can help trace the file's history across renames:

```bash
# History of a path
git log --oneline -- src/orders/OrderService.java

# Trace history across renames for a single file
git log --follow --oneline -- src/orders/OrderService.java

# Find commits adding or removing a content string
git log -S'calculateTotal' --oneline -- src/orders/OrderService.java

# View diff of a located commit
git show <commit-sha> -- src/orders/OrderService.java
```

The `-S` option searches for changes in the occurrence count of the specified string; it helps locate where a text snippet or function name was added or deleted. It does not understand program semantics, so it can miss equivalent changes rewritten differently. When searching for more complex patterns, consider `-G` to find diffs with lines matching a regular expression.

Git stores history by commit and path; renames are not always stored as separate rename events. Git usually infers renames from content similarity in diffs. Therefore, `--follow` is helpful yet not a flawless tracking mechanism for every sequence of file moves, splits, or merges.

## Connecting Git Information with Code Quality Analysis Results

To make warnings investigable, analysis results should tie to the following information:

| Information to store | Purpose |
|---|---|
| Repository or project key | Know which project the result belongs to. |
| Source commit SHA | Identify the exact code version analyzed. |
| Base commit or target branch | Determine how diffs and new code scope are calculated. |
| PR ID and source/target refs | Link results to the specific review request. |
| File path and warning location | Guide reviewers to the right code snippet. |
| Rule, severity, and issue type | Understand the issue category and priority level. |
| Test and coverage results on same commit | Verify behavioral evidence comes from the same version source. |
| Execution timestamp and pipeline status | Distinguish current results from stale reports or re-runs. |

When an author pushes a new commit, warnings may shift lines or vanish as content and positions change. An old result retains historical value yet must not be displayed as the current result of the new commit. CI and quality management systems must clearly link results to SHAs while marking old results stale when the PR changes.

For new code analysis, SCM helps tools separate pre-existing issues from issues introduced in changed code. If history is missing, target branch is wrong, or merge base is incorrect, “new issue” classification can be wrong. Therefore, verify Git metadata before using new issue counts or Quality Gates as merge criteria.

## Limits and Risks When Interpreting Origin

Git is a strong evidence source for content and historical relationships, yet the following limits must be understood:

- **History can be rewritten:** rebase, amend, squash, and force-push can create new commit IDs or alter the observable commit chain on a branch. Old SHAs may remain in reflogs or repository copies, yet are not necessarily referenced by the current branch.
- **Squashing merges history:** a PR with many commits may be combined into one commit. Subsequent blame may attribute many lines to the squash commit, losing per-commit detail from the discarded branch.
- **Cherry-picking creates new commits:** change contents may be similar while commit ID, parents, and committer differ. Do not identify a change by SHA alone once it has been cherry-picked to another branch.
- **Renames and copies are inferred:** Git detects moves based on content and similarity thresholds; results can vary by how diffs are generated.
- **Identity metadata can be self-declared:** author name/email do not self-authenticate who made the change. Digital signatures are meaningful only when keys and identities are verified per policy.
- **Blame assigns the latest commit:** formatting changes or refactors can alter attribution even when original logic stayed unchanged.
- **Auto-generated and externally imported code:** their history may reflect code generation tools or sync processes rather than the original logic designer.

When investigating incidents or security warnings, use Git to find leads and context. Determining root cause requires combining requirements, code reviews, tests, runtime logs, design docs, and discussions with people who know the system. Avoid using blame as a tool for personal blame assignment.

## Ensuring CI Has Sufficient Git History

Some pipelines check out only the current commit or use shallow clones to save time. This may suffice for builds and tests, yet is insufficient for tasks needing history, blame, merge base, or new code analysis.

When configuring CI, check requirements of the scanner and Git platform:

1. Check out the exact PR source commit and fetch the target branch ref to compare against.
2. Fetch enough history to determine merge base and required blame details. If using shallow clones, verify depth covers analysis scope; fetching additional history may be needed.
3. Ensure submodules or dependent content are fetched if they lie within analysis scope.
4. Pass proper PR metadata, source branch, target branch, and commit SHA per platform integration mechanisms.
5. Run the scanner inside a workspace holding the right source files and SCM metadata.
6. Inspect logs to confirm the scanner recognized repository, branch, commit, and blame info; address missing SCM data warnings.

Example of basic Git commands in a CI job:

```bash
# Confirm checked-out version
git rev-parse HEAD

# Fetch target branch to compute merge base
git fetch origin main
git merge-base origin/main HEAD

# Check PR diff
git diff --stat origin/main...HEAD
git diff --name-status --find-renames origin/main...HEAD

# View origins of a line range in current file
git blame -L 40,65 -- src/orders/OrderService.java
```

These are command examples, not full configuration for every CI platform. Some systems pre-checkout a merge ref or provide variables holding base SHA and head SHA; use the job's official values and verify via `git rev-parse` instead of assuming ref names. Avoid fetching full history unnecessarily; choose a depth meeting scanner requirements and repository policy.

## Example: Investigating a Warning on a PR

Suppose the scanner reports an access control check that might be bypassed in `src/orders/OrderService.java` on a line within a PR. The reviewer needs to determine whether the warning is newly introduced or pre-existing and understand change context.

One investigation approach:

1. Record source SHA, base SHA, PR ID, file, line, rule, and severity from scanner results.
2. Check the diff between target branch and source commit to determine whether that line was added or modified in the PR.
3. Run blame on the exact source commit to find the commit attributed to the current line.
4. Open the commit with `git show` and read the relevant diff, including neighboring lines.
5. Use `git log --follow` if the file was renamed; use `git blame -M` or `-C` if there are signs code was moved or copied.
6. Read the PR and related tests to understand change goals, business conditions, and tested scenarios.
7. Confirm the warning on the latest commit after the author updates code.

For instance, blame may point to the conditional line recently edited in a refactoring commit. Opening that commit, the reviewer sees permission check logic was moved from the controller into the service. The refactoring PR may not be where the vulnerability first originated; it is simply the last change making the warning visible. The team must trace earlier history and inspect actual data flow before pinpointing the cause.

If the line does not appear in the current PR's diff, the warning may be a legacy issue newly surfaced, or the tool is evaluating scope broader than the changed lines. That does not strip the warning of value. The team must classify it per new code policy and risk level, while documenting why the issue is handled in the current PR or spun off into separate work.

## Conventions for Recording Git Evidence

So others can reproduce the investigation, record concise evidence with sufficient identifiers:

- Repository and file path.
- Source SHA and base SHA used during analysis.
- Related PR or ticket.
- Git commands or operations used, e.g., diff, log, blame.
- Located commit SHA and relevant diff snippet.
- Known limits, such as shallow clone, squash merge, or auto-generated files.
- Technical conclusion and next verification steps, such as which tests were added or which reviewer verified.

Do not copy entire commit histories into PRs. Link to specific commits or PRs and quote only needed details. Do not include tokens, private keys, or confidential data in commit messages or investigation reports.

Git provides the foundation for tracing changes and code line origins in continuous quality inspection workflows. Commit ID identifies the version; diff and merge base identify changed code; log and file history show progression; blame helps trace to the commit attributed to the current line. When CI checks out sufficient history and ties results to exact source/base SHAs, teams can investigate warnings consistently. Combine this evidence with PRs, tests, and technical context, while understanding metadata and blame limits, to reach accurate and fair conclusions.
