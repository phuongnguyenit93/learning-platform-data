# Git: Repositories, Staging Area, Commits, and History

When writing software, programmers frequently edit multiple files over many days, try out different implementations, and collaborate with others. If files are only saved with names like `main-final.py` or `main-final-v2.py`, it becomes hard to tell who changed what, why it was changed, and which version works reliably. **Git** solves a major part of this problem by managing **content versions** and the change history of a project.

This lesson belongs to the **Tools and Environments** chapter in the **COMPUTER_SCIENCE_FUNDAMENTALS** curriculum, where foundational computer science concepts connect with practical software development. Understanding Git helps learners see how state is represented via snapshots, how objects are identified using hash functions, how commits form a directed graph, and how tools track changes in the file system.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain repository, working tree, staging area (index), commit, and history.
2. Describe the path of a change from an edited file to a saved commit.
3. Use `git status`, `git diff`, `git add`, `git commit`, `git log`, and `git show` to inspect, select, and save changes.
4. Distinguish untracked files, tracked files, staged changes, and unstaged changes.
5. Explain commit IDs, parent–child relationships between commits, branches, and the `HEAD` pointer.
6. Recover or undo changes intentionally: unstaging, discarding local edits, reverting a commit, or viewing an older version.
7. Recognize risks such as accidentally committing secrets, rewriting shared history, or misunderstanding the effect of `.gitignore`.

## 2. What does Git manage?

**Git** is a distributed version control system. Each full copy of a Git repository usually contains the commit history needed to inspect past versions and work locally, even without a network connection. Git can be used on personal machines, servers, and alongside remote Git hosting services.

Concepts to keep distinct:

| Term | Meaning | Example |
|---|---|---|
| **Repository** | Where Git stores objects, references, and history management data | Typically inside the hidden `.git/` directory of a project |
| **Working tree** | The project files a programmer opens, edits, and runs | `src/main.py`, `README.md` on disk |
| **Index / staging area** | A temporary record of the **content to be included in the next commit** | Selecting specific files or partial edits to commit |
| **Commit** | An object storing a snapshot of the selected project state along with metadata and links to parent commits | `Add input validation` |
| **History** | Commits linked together via parent–child relationships | Viewed with `git log` |
| **Branch** | A movable reference pointing to the latest commit on a line of development | `main`, `feature/login` |
| **HEAD** | A reference indicating the currently checked-out commit/branch | Usually points to the current branch |
| **Remote** | A configured name for a Git repository located elsewhere, typically over a network | `origin` pointing to a Git URL |

**A repository is not the same as a Git hosting platform.** Git is the tool and history format; GitHub, GitLab, or an internal Git server provide remote storage and may include review UIs, access controls, and CI/CD.

For a regular (non-bare) repository, the `.git/` directory holds the object database, references, and local configuration. Do not manually edit files inside `.git/` without understanding the format. A **bare** repository is used primarily for exchanging history and does not have a working tree like a normal development repository.

## 3. Three states to remember: working tree → index → commit

A common misconception is thinking `git commit` always saves everything just edited. In reality, Git uses the **staging** area to decide the contents of the upcoming commit.

~~~mermaid
flowchart LR
    A["Working tree<br/>Files being edited"] -->|"git add"| B["Index / staging area<br/>Selected content"]
    B -->|"git commit"| C["Local repository<br/>Commits + history"]
    C -. "git switch / git restore<br/>(depends on command and state)" .-> A
~~~

- **Working tree:** where you edit code, run programs, and read documentation. Changes here are not automatically included in a commit.
- **Staging area:** where you choose the exact snapshot that will become the next commit. Staging can be updated multiple times before committing.
- **Repository:** where commits are durably stored via Git's object mechanism; after committing, the current branch usually advances to the new commit.

### 3.1. Demonstration with the same file

Suppose `README.md` is already tracked in the current commit:

1. You add sentence A to `README.md` in your editor. At this point A is in the working tree, not yet staged.
2. Run `git add README.md`. Git puts the current version of the file, containing sentence A, into the index.
3. You add sentence B as well, but **do not run `git add` again**.
4. Run `git commit -m "Update introduction"`.

The new commit contains **sentence A**, while **sentence B remains an unstaged change** in the working tree. This is why you should check `git diff --staged` right before committing: the index is a **content record**, not simply a checkbox meaning "this file will always be committed in its latest version."

### 3.2. Comparing the three states

| Command | What content does it compare? | When to use? |
|---|---|---|
| `git diff` | Working tree vs. index, by default for tracked file changes | View edits made but not yet staged |
| `git diff --staged` | Index vs. the commit at `HEAD` | Review exactly what will go into the commit |
| `git diff HEAD` | Working tree vs. `HEAD` for files tracked by Git | View total current changes since the current commit |
| `git status` | Overview of status across working tree, index, and `HEAD` | Know which files are staged, unstaged, or untracked |

**Note:** `git diff` by default does not show the contents of **untracked** files. You must stage a new file or open it directly to inspect its content. `--cached` is a common alias for `--staged` in `git diff`.

## 4. Creating and inspecting a Git repository

You can practice in an empty directory by entering these commands in a terminal:

~~~bash
mkdir git-lab
cd git-lab
git init -b main
git status
~~~

`git init -b main` creates a new repository and sets the initial branch name to `main` (supported in modern Git versions). Immediately after initialization, the repository **has no first commit yet**; the branch `main` has been chosen as the initial branch name, but does not yet point to an actual commit. Default branch names can vary across environments.

Git attaches author/committer name and email to commit metadata. When configuring identity specifically for a practice repository, you can use:

~~~bash
git config user.name "Example Developer"
git config user.email "dev@example.invalid"
git config --local --list
~~~

This example uses a `.invalid` address for illustration; in real work, use the identity required by project policy. `--local` configuration lives in the current repository; `--global` configuration applies across the user's repositories unless overridden by a more specific setting.

If you already have a project and want Git to manage it, run `git init` in that directory. If you want to obtain an existing repository from elsewhere, use `git clone <url>`; cloning usually downloads history and creates a working tree for the selected branch.

## 5. Practice: from a new file to the first commit

Open the `git-lab` folder in your editor and create `README.md` with the contents:

~~~markdown
# Git Lab

Practice repository for version control with Git.
~~~

Back in the terminal:

~~~bash
git status
git status --short
~~~

Git will indicate that `README.md` is **untracked** because the file exists on disk but has not yet been placed under Git tracking. In short format, the file may appear as:

~~~text
?? README.md
~~~

Select the file for the first commit:

~~~bash
git add README.md
git status
git diff --staged
~~~

In `git status`, the new file appears under **Changes to be committed**; in `git diff --staged`, you will see all the newly added lines. Once confirmed:

~~~bash
git commit -m "docs: add project introduction"
git status
git log --oneline
~~~

Git creates the first commit. If no other changes remain, status reports a clean working tree. `git log --oneline` displays shortened commit IDs along with commit messages.

### 5.1. A typical editing cycle

Suppose you add a new introductory paragraph to `README.md` and create another file `notes.md`.

~~~bash
git status --short
git diff
git add README.md notes.md
git diff --staged
git commit -m "docs: expand introduction and add notes"
git log --oneline -n 3
~~~

The basic workflow: **edit → check status → view diff → stage → review staged diff → commit → check history**.

Depending on the task, you do not need to stage every file. For example, a feature change and an unrelated documentation edit can become two separate commits so history is easier to read and revert.

## 6. File states: untracked, modified, staged, committed

Git distinguishes **tracked files** and **untracked files**.

- **Untracked:** the file exists in the working tree but is not in the index or tracked history; Git does not include it in commits automatically.
- **Tracked, unmodified:** the versions in the working tree and index match the state Git is tracking, with no changes to record.
- **Tracked, modified, unstaged:** content on disk has changed, but the index has not been updated accordingly.
- **Staged:** the index differs from the snapshot at `HEAD`; changes are ready for the next commit.
- **Committed:** the snapshot has been saved as a commit and can be looked up in history.

`git status --short` typically shows two status code columns: the first column describes **index vs. HEAD**, and the second column describes **working tree vs. index**.

| Common output | Meaning |
|---|---|
| `?? file.txt` | Untracked file |
| ` M file.txt` | Tracked file with **unstaged** modifications |
| `M  file.txt` | Content modification is staged |
| `MM file.txt` | A version was staged, then the working tree was modified again |
| `A  file.txt` | New file staged |
| ` D file.txt` | Tracked file deleted in working tree, deletion not yet staged |
| `D  file.txt` | File deletion staged |

Codes like `R` (rename), `C` (copy, when appropriate detection is active), and `U` (unmerged/conflict) can also appear. Read spaces in **both columns** carefully because ` M` differs from `M `.

### 6.1. What does `git add` actually do?

`git add` updates the index based on the path and content at the **moment the command runs**. Common variants:

~~~bash
git add README.md      # Stage the specified file
git add src/           # Stage changes inside the src directory
git add -p             # Review changes hunk by hunk
git add -A             # Stage all changes within the current repository scope
~~~

`git add -p` is useful when one file contains both a bug fix and formatting edits: you can split them into meaningful commits. Even when staging hunk by hunk, make sure each commit represents an understandable state and, if the project has tests, is consistent enough to test.

**Be cautious with `git add -A`:** this command can stage new files, deletions, and data you did not intend to share. Check `git status` and `git diff --staged` before committing.

### 6.2. `.gitignore` does not untrack already-tracked files

A `.gitignore` file may contain:

~~~gitignore
# Files generated during runtime/builds
build/
*.log
.env
~~~

These patterns tell Git to **ignore matching untracked files**, so they do not keep showing up in `git status`. Adding an already-tracked file to `.gitignore` **does not** automatically stop tracking that file. To stop tracking while keeping the copy on disk, you can run `git rm --cached <path>` and commit the change; this operation does not remove the file from past commits.

`.gitignore` is not a security mechanism. If tokens, passwords, or keys have already been committed, ignoring them afterward **does not remove the secret from history**. Exposed secrets must be revoked/rotated and history handled according to project procedures.

## 7. Commit: snapshot, metadata, and identity

Each commit records **a snapshot of the tracked file tree**, along with information such as:

- A reference to a tree object representing the directory/file structure.
- One or more **parent commits**, except the initial commit which has no parent.
- Author, committer, timestamps, and commit message.

Git has basic object types:

| Object | What does it store? | Relationship |
|---|---|---|
| **Blob** | File contents | Referenced by a tree |
| **Tree** | Names, modes, and references to blobs/subtrees | Represents directory structure |
| **Commit** | Reference to a tree, parent(s), and metadata | Forms history |
| **Tag object (annotated tag)** | Metadata and reference to a tagged object | Marks versions/releases |

A commit ID is generated from a cryptographic hash applied to the **object content encoded in Git's format**, so changing the snapshot, parent, or metadata changes the commit ID. In a Git repository, the ID format may be SHA-1 or SHA-256 depending on repository configuration/format. Git often displays a shortened ID prefix for readability; the prefix must be long enough to uniquely identify objects in the repository.

**A commit is not a single patch file.** Git stores objects representing file contents and trees; `git show` typically displays the difference between a commit and its parent, leading people to mistakenly assume a diff is all a commit stores.

Two commits with identical file contents but different parent commits, author names, timestamps, or messages still carry different IDs. Thus, operations that rewrite history create new commit IDs even when the final source code does not change.

## 8. Commit history is a graph, not just a list

Commits linked to their parents form a **directed acyclic graph (DAG)**. Commit timestamps help observe workflow chronology, whereas parent links define ancestry relationships.

~~~text
A ---- B ---- C        main
        \
         D ---- E      feature/search
~~~

In this diagram:

- `A` is an ancestor of `B`; `B` is an ancestor of both `C` and `D`.
- `main` and `feature/search` are two **branch pointers** pointing to `C` and `E`.
- When creating a new commit on `feature/search`, that branch moves to the new commit; `main` stays unchanged.
- When merging via a merge commit, the new commit can have **two or more parents**. During a fast-forward merge, Git can simply move the branch pointer without creating a merge commit.

A branch name is not an independent copy of the entire directory inside Git's database. Conceptually, it is a reference to a commit; Git resolves file states via the history and tree of the corresponding commit.

### 8.1. HEAD is the current working position

In normal usage, `HEAD` is a symbolic reference to the current branch:

~~~text
HEAD → refs/heads/main → commit C
~~~

When running `git commit` on `main`, Git creates a new commit whose parent is `C` and moves `main` to the new commit. `HEAD` continues pointing through `main`.

There is also **detached HEAD** mode, where `HEAD` points directly to a specific commit, such as when checking out an older commit. You can inspect and experiment in this mode; if you make new commits and then switch away without creating a branch to keep them, those commits may no longer be referenced by any regular branch.

### 8.2. Commands for inspecting history

~~~bash
git log --oneline
git log --oneline --graph --decorate --all
git show HEAD
git show HEAD:README.md
git diff HEAD~1 HEAD
git blame README.md
~~~

Explanation:

- `git log --oneline`: view compact history from `HEAD`.
- `git log --oneline --graph --decorate --all`: draw branches and reference labels in the terminal.
- `git show HEAD`: view metadata and displayed diff for the current commit.
- `git show HEAD:README.md`: view the **file content** at commit `HEAD` without modifying the working tree.
- `git diff HEAD~1 HEAD`: compare the current commit with its first parent (only works when a parent exists).
- `git blame README.md`: view which commit each line is attributed to in the examined version; this is a clue for investigating history, not proof of who caused a bug.

Common notation: `HEAD^` is the first parent, `HEAD~2` steps back two generations along first parents. For a merge commit with multiple parents, `HEAD^2` selects the second parent.

## 9. Quality commits make history useful

A good commit should describe one clear, purposeful change, for example:

~~~text
fix: reject empty usernames
docs: explain local setup
refactor: extract parsing function
test: cover timeout behavior
~~~

Commit messages can follow team conventions; Git does not enforce the syntax above. What matters is that the description tells readers **what changed and why**.

Before committing, a helpful cadence is:

~~~bash
git status
git diff
git add -p
git diff --staged
git commit -m "fix: reject empty usernames"
git status
~~~

If a change is too large and spans multiple unrelated goals, consider splitting commits. A history made of small, understandable commits makes code review, bug hunting, and selective reversion more convenient.

**Distinguishing similar options:**

- `git commit -a -m "message"` automatically stages **modified or deleted tracked files**, but does not add untracked files.
- `git commit --amend` replaces the last commit with a new commit (usually with a different ID); suitable when fixing an unshared local commit, but requires caution if already pushed.
- Committing creates **local history**; it does not mean the changes have been pushed to a server, reviewed, or deployed.

## 10. Undoing changes: choosing the right operation

Git has several commands that look like "going back," yet affect different data layers. Always check `git status` and determine whether you want to change the **working tree, index, or commit history**.

| Goal | Example command | Main effect |
|---|---|---|
| Unstage while keeping current edits | `git restore --staged README.md` | Updates index to match `HEAD`; working tree retains edits |
| Discard unstaged edits of a tracked file | `git restore README.md` | Working tree is replaced by the version in index; **loses** unstaged edits to that file |
| View a committed version without changing current files | `git show HEAD~1:README.md` | Read-only |
| Create a new commit undoing an older commit's effect | `git revert <commit-id>` | Preserves the old commit in history and adds a reverting commit |
| Move branch pointer to previous commit (local case) | `git reset --soft HEAD~1` | Moves branch/HEAD, preserves index and working tree |
| Undo last commit, move changes back to unstaged | `git reset HEAD~1` | Default `--mixed`: updates HEAD and index, preserves working tree |
| Reset HEAD, index, and working tree to a commit | `git reset --hard <commit-id>` | Can discard local changes and drop references to subsequent commits |

For beginners, **prefer `git restore --staged`** when merely removing a file from staging and **prefer `git revert`** to undo a shared commit. `git reset` can rewrite a local branch; pushing rewritten history to a remote can disrupt others. `git reset --hard` risks data loss and should only be used when you understand and are certain about what is being discarded.

### 10.1. Unstaging example

You accidentally staged `notes.md` in a commit meant only for README:

~~~bash
git add README.md notes.md
git restore --staged notes.md
git status
git diff --staged
~~~

`notes.md` still exists in the working tree. If the file was previously tracked, the edits return to the unstaged list; if it is a new file, it returns to untracked.

### 10.2. Reverting a shared commit example

Suppose commit `abc1234` introduced a faulty change:

~~~bash
git revert abc1234
git log --oneline -n 4
~~~

Git attempts to create a new commit reversing the effect of the selected commit. Conflicts can arise if the code changed further later; in that case resolve conflicts and continue per Git's instructions. Unlike reset, revert preserves shared history so teammates can follow the correction process.

### 10.3. Reflog vs. log

`git log` inspects commits reachable from a chosen reference; `git reflog` displays the **local reference movement history** (such as `HEAD`) still recorded by Git. Reflog can sometimes help locate a commit after an accidental reset or branch switch:

~~~bash
git reflog
~~~

Reflog **is not a permanent backup and is not shared by default**: entries can expire and unreferenced objects can be garbage-collected. Therefore never intentionally run destructive commands assuming reflog can always rescue everything.

## 11. Distributed Git and remote history

Most `git add`, `git commit`, `git log`, and branching operations are **local**. When working in a team, a remote repository enables exchanging commits:

~~~bash
git remote -v
git fetch origin
git log --oneline --graph --all --decorate
git push origin main
~~~

- `git remote -v` displays configured remotes; a freshly `git init`-ed repo usually has no remotes.
- `git fetch origin` downloads needed objects/references from the remote, updating remote-tracking references like `origin/main` according to configured refspecs, **without automatically merging into the working branch**.
- `git push origin main` attempts to update the `main` branch on the remote from the local branch. It can be rejected due to insufficient permissions, branch protection rules, or if remote history has moved ahead.

`git pull` generally combines `fetch` with an integration step (merge or rebase, depending on config/options), so it can modify the working branch and trigger conflicts. Beginners should practice inspecting fetched commits before integrating them.

**Git history is not a complete backup.** Git primarily tracks committed files; untracked files, database contents, uncommitted configurations, and files outside the repository are not automatically protected. Maintain a separate backup strategy for important data.

## 12. Worked exercises

### Exercise 1 — Determining commit contents

At `HEAD`, `hello.py` has one line `print("A")`. You edit it to `print("B")`, run `git add hello.py`, then edit it further to `print("C")` and run `git commit -m "Update greeting"`.

**Question:** Does the new commit contain B or C? What might `git status --short` display after the commit?

**Answer:** The commit contains **B** because the index captured the file at the time of `git add`. **C** remains in the working tree, so after committing Git can display ` M hello.py`.

### Exercise 2 — Choosing commands to inspect each change type

`app.py` was staged and then edited further. You want to distinguish what will enter the commit from the newer edits.

**Answer:** Use `git diff --staged` to inspect the index vs. `HEAD`; use `git diff` to inspect the working tree vs. the index. `git status --short` can show `MM app.py`.

### Exercise 3 — Avoiding accidental commits

You have `src/main.py`, `README.md`, and `.env` in your working tree. You only want to commit the code change.

**Suggested answer:** Use `git status`, `git add src/main.py`, `git diff --staged`, then commit with a message describing the code change. Put an appropriate `.gitignore` rule for untracked `.env`, while remembering `.gitignore` does not remediate secrets committed previously.

### Exercise 4 — Choosing how to undo

A buggy commit has been pushed to a shared branch and teammates have already pulled it. You want to undo its effects while keeping history visible to everyone.

**Answer:** Consider `git revert <commit-id>`. Avoid resetting and force-pushing shared history without an explicit coordination process.

### Exercise 5 — Explaining branching history

From commit `B`, person A creates `C` on `main`; person B creates `D` on `feature`. Why can both branches exist within the same repository?

**Answer:** Two branches are two references pointing to different commits. Both `C` and `D` have `B` as an ancestor, so they coexist in Git's DAG without duplicating the entire repository for each branch.

## 13. Misconceptions to avoid

| Misconception | Correct understanding |
|---|---|
| `git add` creates a commit | `git add` updates the **index**; `git commit` saves the commit |
| `git commit` always saves all open changes | A commit saves the **index state**, while unstaged edits remain in the working tree |
| A commit only stores a diff | A commit references a **snapshot**; Git computes diffs when comparing states |
| A branch is a copied project folder | A branch is a **reference to a commit**; Git reconstructs file states on checkout |
| A SHA/commit ID guarantees changes are safe or trustworthy | Hashes identify objects and check integrity per Git's mechanism, but do not authenticate authors, ensure code safety, or replace review |
| Deleting a secret in a newer commit is enough | Already-committed secrets can remain in history and other clones; revoke the secret and handle history per policy |
| Every commit is already sent to the server | Local commits exist independently of `push` |
| `git reset --hard` can always be recovered | Uncommitted data can be lost; reflog does not guarantee rescuing everything |

## 14. Practical summary

When learning Git, always picture the **three places where state lives**: the working tree is what you are editing; the index is the intended snapshot to record; the repository is the saved commit history. `git add` updates the index, `git commit` creates a commit and advances the branch reference, while `git log` and `git show` trace snapshots and the reasons behind changes.

From a computer science perspective, Git is a practical example of **content-based addressing**, **tree and directed-graph data structures**, and modeling state transitions over time. Mastering reading status and reviewing the index before committing helps learners control source code accurately, investigate bugs, and collaborate effectively in software projects.
