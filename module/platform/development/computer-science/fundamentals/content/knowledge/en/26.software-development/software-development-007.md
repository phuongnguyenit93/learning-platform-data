# Version Control, Change History, and Root-Cause Investigation

A learning platform is running stably. After the development team deploys an update, learners start encountering a bug: they complete lesson L10, yet progress still displays "not started." Someone blames the API, another suspects caching, and someone recalls modifying the `progress` table schema last week. Without knowing **what changed, when, by whom, in what context, and which version is actually running**, the team easily resorts to guessing.

**Version control** records states and changes to source code, configuration, and documentation; **change history** enables comparison, review, and reconstruction; **root-cause investigation** combines historical evidence with logs, tests, data, environment state, and timelines to uncover the mechanism actually causing an incident.

This lesson **"Version Control, Change History, and Root-Cause Investigation"**, belonging to the **Software Development** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module, builds capability from computer science concepts such as **state, invariants, directed graphs, hash functions, search algorithms, complexity, and reproducibility**, connecting them to team coding workflows, CI/CD, operating systems, networking, databases, and real-world defects.

**Learning objectives:** After this lesson, learners can:
- Distinguish current state, versions, patches, commits, branches, tags, releases, deployments, and operational events.
- Explain Git's data model at an introductory level: working tree, index/staging area, commits, trees, blobs, hashes, parents, and the commit DAG.
- Use essential Git commands to create versions, inspect history, compare changes, collaborate, and recover safely.
- Understand merge, rebase, cherry-pick, conflicts, reset, restore, revert, and reflog by **actual effect**, avoiding data-loss pitfalls.
- Trace when a bug appeared using diffs, blame, log search, bisect, regression tests, and deployment evidence.
- Avoid mistaking the **most recent commit** for the **root cause**, or treating a Git hash as absolute proof of provenance and safety.
- Build traceability from requirement → issue → commit → review → build → artifact → deployment → observability/incident → fix.
- Apply an incident investigation workflow grounded in hypotheses, controls, reproducibility, and documented evidence.

**Scope:** Git serves as the concrete example due to its ubiquity and clear model; evidence-tracing principles apply to other version control systems too. Shell commands in this lesson are illustrative. Before modifying a real repository, verify your working status, branch name, permissions, and project workflow.

## 1. Why use version control?

### 1.1. A program does not have a single state over time

A program evolves through many steps:
- Initially it just reads one data file.
- Later it adds search, caching, and permissions.
- One optimization lowers latency.
- One bug fix changes edge-case behavior.
- A library upgrade alters the runtime environment.

Keeping only the current directory tells us "what exists right now," yet makes it hard to answer **"how did the previous version work?"**, **"which change just altered behavior?"**, and **"can we revert to a known-good state?"**

### 1.2. Copying folders does not replace version control

The manual approach:

~~~text
learning-platform/
learning-platform-final/
learning-platform-final-2/
learning-platform-final-really/
learning-platform-fix-nov/
~~~

causes many issues:
- Unclear which copy is authoritative.
- Hard to spot the exact 3 lines that changed.
- No clear record of who changed what or why.
- Hard to merge two people's work.
- Easy to drop files or copy secrets accidentally.
- Cannot rebuild the deployed build from a trustworthy identifier.

Version control turns the process into **organized sets of changes and history** instead of arbitrarily named copies.

### 1.3. Questions history should answer

| Question | Appropriate evidence |
| --- | --- |
| Where does this file differ from last week? | Diff between two commits or tags |
| Who introduced this permission check logic? | Commit history and review |
| Why was a 60-second cache TTL chosen? | Commit messages, ADRs, issues/PRs |
| When did this bug first appear? | Reproducible test + `git bisect` |
| What is inside the production build? | Commit ID, dependency lockfile, artifact digest |
| Can we undo a recently merged change? | Revert and impact checks |
| Why are users seeing stale data? | Deployment timeline, cache/replica logs, config |
| Who approved a sensitive change? | Review/approval audit per policy |
| Why do two builds from the same source differ? | Build environment, dependencies, and runtime config |

**No single tool answers every question.** Git tracks content history inside the repository; build systems, runtimes, logs, databases, and issue trackers supply the remaining layers of evidence.

### 1.4. Version control aids communication

A small, purposeful commit is more than a restore point. It explains:
- Which problem was fixed?
- What changed?
- Why was this design chosen?
- Which tests verify it?
- What compatibility risks exist?

In team collaboration, this lets others **read history as a sequence of engineering decisions**, not just a list of authors and timestamps.

### 1.5. Version control alone does not prove code is right

A cleanly saved commit can still:
- Contain bugs.
- Lack tests.
- Grant wrong permissions.
- Expose secrets.
- Rely on unpinned packages.
- Fail in production.

Version control supports **change tracking and auditing**; correctness requires validation, reviews, testing, design, and operational observability.

## 2. Version, change, history, and cause: four distinct concepts

### 2.1. State

At a point in time, a project consists of a set of files and contents. We can model this as:

\[
S_t = \{(p_1,c_1),(p_2,c_2),\ldots,(p_n,c_n)\},
\]

where \(p\) is a file path, \(c\) is content, and \(t\) is a logical timestamp label. This is a simplified model of a **source snapshot**, excluding file metadata, permissions, symlinks, external dependencies, or database state.

### 2.2. Change

A change can be viewed as a transformation:

\[
\Delta_t : S_t \rightarrow S_{t+1}.
\]

Examples:
- Modifying an `if` condition.
- Adding a validation function.
- Deleting a configuration file.
- Renaming a class or variable.
- Updating a dependency version.
- Adding a schema migration.

A **diff** describes differences between two states. Yet a diff alone does not reveal **intent** or prove the result is right.

### 2.3. Version

A version is an **identifiable reference** to a state or artifact bundle. In Git, a commit ID identifies a commit object and its referenced file tree snapshot under Git's model.

A release label like `v2.4.1` may be a tag pointing to a commit, yet a release can also include:
- Binary/container artifacts.
- Dependency locks and build options.
- Migration plans.
- Deployment configuration.
- Release notes and support docs.

**Product version names are not synonymous with commit IDs**, and a commit does not automatically mean "live in production."

### 2.4. History

History is not merely a chronological list of diffs. In distributed tools like Git, it is a **parent–child graph of commits**, which may contain parallel branches and merge commits.

History records:
- Recorded states.
- Lineage relationships.
- Author/committer metadata.
- Messages describing changes.
- Commit timestamps.
- Committed contents.

History **does not necessarily record every keystroke, every trial run, or uncommitted files**.

### 2.5. Cause

When investigating a bug's root cause, we ask:

> What mechanism produced the wrong behavior, under which conditions, and why did the system fail to detect or prevent it?

That is a **causal** question, distinct from "which commit touched this line?" A commit may be the **trigger**, while deeper underlying causes include:
- Flawed API contract assumptions.
- Missing tests for empty data.
- A cache lacking invalidation.
- Migrations deployed out of order.
- Production config differing from staging.
- A race condition across processes.

**Root-cause investigation requires evidence and hypothesis testing, not just naming a person or commit.**

### 2.6. Three kinds of time

Distinguish:

1. **Author time:** when the author originally made the change per Git metadata.
2. **Commit time:** when the commit object was created per Git metadata.
3. **Deploy/incident time:** when the artifact started running or users observed the error in production.

Clocks can skew; rebases and cherry-picks create new commits; deploys can occur hours or days after commits. Never identify when a bug began by grabbing "the commit timestamped closest to the bug report" without knowing **which version actually ran**.

## 3. Git is a distributed version control system

### 3.1. Centralized vs. distributed broadly

In a **centralized VCS**, a central server holds history and clients mostly interact with the server. In a **distributed VCS** like Git, a typical clone holds a local repository containing the objects and refs needed for fetched history, enabling offline viewing of commits, diffs, and branches.

This **does not guarantee every clone holds all history**: shallow clones, partial clones, or narrow fetches can omit needed objects or history.

### 3.2. Three common state areas

~~~text
             Working files on disk
                 WORKING TREE
                      |
                      | git add
                      v
                 INDEX / STAGING
                      |
                      | git commit
                      v
           LOCAL REPOSITORY (commits)
                      |
                      | git push
                      v
             REMOTE REPOSITORY
~~~

Meaning:
- **Working tree:** files currently being edited in the working directory.
- **Index/staging area:** proposed snapshot for the next commit, plus index-tracked metadata.
- **Local repository:** local objects and refs describing committed history.
- **Remote:** another repository used to share changes—not inherently an "absolute source of truth" in every workflow.

### 3.3. Staging selects what goes into a commit

Suppose you edit two files: one bug fix, one unfinished experiment. You can stage only the bug fix and commit it independently.

~~~text
Working tree:
  src/progress.py      (bug fix)
  src/recommend.py     (unfinished experiment)

Stage:
  src/progress.py      (included in commit)
  src/recommend.py     (unstaged)

New commit:
  contains only the staged snapshot
~~~

**`git commit` does not automatically grab every byte in the working tree.** It uses the snapshot in the index unless specific flags/commands override that behavior.

### 3.4. Git stores snapshots, not just patch lists

Conceptually, each commit points to **a tree of file states**. When file contents stay unchanged across commits, Git reuses existing objects; under the hood, packfiles may apply delta compression for storage efficiency.

Saying "Git is a series of snapshots" describes the **logical model**. Do not assume every commit copies every file physically on disk or that object storage avoids deltas.

### 3.5. Local and remote can diverge

You can commit five times locally without pushing. Teammates will not see those commits on the remote yet. Conversely, the remote may gain new commits you have not fetched locally.

Terms to separate:
- **Commit:** record snapshot/history in the local repository.
- **Push:** upload objects and update refs on the remote per permissions and policies.
- **Fetch:** retrieve selected objects/refs from the remote.
- **Pull:** typically combines fetch with merge or rebase depending on config/flags.
- **Deploy:** push artifacts into a runtime environment; **not** a built-in Git command.

### 3.6. When Git is not enough

Git excels at source code, text config, docs, and reviewable files. Yet a running system also involves:
- Live mutating databases.
- User-uploaded files.
- Secrets managed outside source control.
- Large build artifacts.
- Logs and telemetry.
- Container/cluster state.
- Object stores and external services.

These require dedicated **versioning, schemas, migrations, backups, and observability**. A commit never captures the entire runtime state of a system.

## 4. Git's object model, hashes, and commit graph

### 4.1. Introductory Git objects

Core objects:
- **Blob:** stored file content without its filename/path.
- **Tree:** entries mapping names/paths and modes to blobs or subtrees.
- **Commit:** points to a tree, parent commit(s), author/committer metadata, and message.
- **Tag object (annotated):** holds tag metadata, tagger, message, and target object reference.

Conceptual example:

~~~text
Commit C3
  tree -> T3
  parent -> C2
  message -> "Fix duplicate progress update"

Tree T3
  src/      -> Tree TS
  tests/    -> Tree TT
  README.md -> Blob BR

Tree TS
  progress.py -> Blob BP3
~~~

Because one blob can be referenced by many trees, the model avoids treating every commit as an independent physical directory copy.

### 4.2. Content-addressed storage

Git objects carry an **object ID derived from hashing** the object representation per Git's rules. Changing object contents produces a different ID.

Intuition:

\[
id = H(\operatorname{type}\ \|\ \operatorname{size}\ \|\ \operatorname{content}),
\]

a conceptual summary rather than the complete encoding spec for all Git hash formats/versions.

Traditional Git uses SHA-1, while modern Git supports SHA-256 repositories depending on configuration and compatibility. Do not assume hashes are always 40 characters in every repo, or that a hash is a digital signature proving who authored the content.

### 4.3. Why changing one byte changes multiple IDs

If `progress.py` changes:
1. Its blob gets a new ID.
2. Any tree referencing the new blob gets a new ID.
3. The commit pointing to the new tree gets a new ID.
4. Child commits pointing to rewritten parents also get new IDs if history is rewritten.

This forms a **Merkle DAG**: parent objects commit to the hashes of referenced child objects. Useful for detecting tampering/edits and verifying objects, within the assumptions of the hash algorithm and trusted data sources.

### 4.4. The commit DAG

A simple history:

~~~text
C0 --- C1 --- C2 --- C3
                    ^
                    |
                  main
~~~

A parallel branch:

~~~text
         F1 --- F2        feature
        /
C0 --- C1 --- C2          main
~~~

When merging creates commit `M` with two parents:

~~~text
         F1 --- F2 ------+
        /                 \
C0 --- C1 --- C2 -------- M
                          ^
                          |
                         main
~~~

Because commits can have one or multiple parents, history is a **directed acyclic graph (DAG)** under Git's parent links, not necessarily a single linear list.

### 4.5. What is a branch?

In Git, a regular branch is a **movable ref** pointing to the branch's current tip commit—not a separate copied folder.

~~~text
refs/heads/main    -> C3
refs/heads/feature -> F2
~~~

When committing on `feature`, the `feature` ref advances to the new commit. Older objects can remain in the repository even if no branch directly points to them.

### 4.6. What is `HEAD`?

`HEAD` indicates the current checkout state—usually a **symbolic reference to a branch**, or pointing directly to a commit in detached `HEAD` state.

Examples:
- `HEAD` → `refs/heads/main` → `C3`.
- Detached `HEAD` → `C2`.

Detached `HEAD` is not an error; it helps inspect or test old revisions. However, if you commit while detached and switch away, create a branch or tag to keep a convenient reference. Reflogs and object retention are bounded and do not preserve unreachable commits forever.

### 4.7. Tags are steadier workflow milestones than branches

Tags commonly mark releases such as `v2.4.1`. Unlike branches, which move as commits arrive, tags **are expected to stay fixed**, though actual immutability and protection depend on remote policies.

Types:
- Lightweight tag: a ref pointing straight to an object.
- Annotated tag: a tag object carrying metadata.

Never treat a tag name alone as absolute proof if the remote permits force-updates or lacks signature verification.

### 4.8. Git history is not a complete log of all human actions

Git records author and committer metadata, yet:
- Metadata can be configured or altered via Git mechanisms.
- Commits can be recreated via rebase or amend.
- The committer may differ from who wrote parts of the code.
- Commits can be imported from external repositories.
- Uncommitted edits never enter history.
- External deployment and config state live outside commits.

**Investigating accountability and root cause requires combining reviews, audits, and artifact provenance**, rather than treating author fields as self-authenticating forensic proof.

## 5. Daily Git workflow: inspect first, record deliberately

### 5.1. Initializing or cloning a repository

Example commands:

~~~bash
git init
git clone https://example.invalid/team/learning-platform.git
~~~

These serve distinct scenarios: `init` creates a local repo in the chosen folder; `clone` fetches a remote repo and checks out per configuration. `example.invalid` is strictly illustrative and cannot be cloned.

Before running mutating commands on a real repo, confirm **your working directory** and the project's branching/review policies.

### 5.2. Inspect state before acting

~~~bash
git status
git branch --show-current
git log -1 --oneline
~~~

Three questions:
1. Which files are modified, staged, or untracked?
2. Which branch am I on?
3. What is the current `HEAD` commit?

Building the habit of **inspecting before changing** prevents accidental commits, lost unsaved work, and edits on the wrong branch.

### 5.3. Compare unstaged vs. staged changes

~~~bash
git diff
git diff --staged
~~~

By default:
- `git diff` compares working tree against index for tracked contents.
- `git diff --staged` compares index against `HEAD` in typical usage.

Untracked files **do not appear in `git diff`** until added to the index; check `git status`. This explains why "I edited the file, why isn't it in my commit?" often comes down to forgetting to stage.

### 5.4. Selective staging

~~~bash
git add src/progress.py
git add -p
git diff --staged
~~~

`git add -p` inspects hunks interactively so you choose what enters the index. Benefits:
- Split one work session into focused commits.
- Keep temporary debug logs out of commits.
- Help reviewers follow each logical change.

Still, one small hunk may depend on another. Before committing, verify the staged snapshot **builds, passes tests, and stays semantically consistent**.

### 5.5. Creating commits

~~~bash
git commit -m "fix(progress): avoid double-counting lesson completion"
~~~

Commit messages should explain **intent and effect**, not just "update file." After committing, inspect:

~~~bash
git status
git log -1 --stat
git show --stat HEAD
~~~

Do not assume a clean working tree means the project builds. Git manages content and history; run tests per project workflow.

### 5.6. Review files before indexing

Files that generally do not belong in commits:
- Secrets and tokens.
- Local credential files.
- Large auto-generated build artifacts, unless project policy dictates otherwise.
- Temporary caches.
- Unrelated editor/OS files.
- Personal data or production dumps.

**`.gitignore`** stops Git from auto-tracking *untracked* files, yet never removes previously committed files or scrubs sensitive data already in history.

### 5.7. Status does not replace diff

A status line:

~~~text
modified: src/progress.py
~~~

shows only that content differs from baseline—not **what changed** or whether it belongs to the intended fix. Inspect diffs; if changes touch DBs or APIs, verify tests and contracts too.

### 5.8. A good commit has a coherent purpose

For example, a "fix progress calculation" commit should contain:
- Required logic changes.
- Specific regression tests.
- Related metadata/docs if needed.

Mixing a login UI redesign, repo-wide reformatting, and unrelated deletions into one commit makes future root-cause analysis far harder.

**Atomic commit** here means a coherent, single-purpose unit of change—not a distributed database transaction, nor necessarily a one-line edit.

## 6. Reading history: log, show, diff, and comparison ranges

### 6.1. Compact logs and graphs

~~~bash
git log --oneline --decorate -n 15
git log --graph --oneline --decorate --all
~~~

- `--oneline` displays short IDs and subjects.
- `--decorate` displays refs and tags.
- `--graph` renders parent relationships in text.
- `--all` traverses refs selected by the option; it does not display every unreachable object that ever existed.

When history branches and merges, **graphs prevent inferring false linear orderings** from flat commit lists.

### 6.2. Inspecting commit details

~~~bash
git show HEAD
git show --stat HEAD
git show --format=fuller HEAD
~~~

Inspect patches, file lists, and metadata. `--format=fuller` separates author date from commit date. That metadata reflects repository history, **not proof of when code began running in production**.

### 6.3. Comparing two states

~~~bash
git diff C1 C2
git diff C1..C2
git diff main feature
~~~

In basic diff usage, two commit names specify comparison endpoints. Learn **explicit two-endpoint naming** before complex range syntax.

Another question compares `feature` against its **merge base** with `main`:

~~~bash
git diff main...feature
~~~

Three dots in `git diff` typically compare the merge base against `feature`, **differing from** `git log`'s three-dot symmetric range. Never assume identical range syntax behaves identically across all commands.

### 6.4. Viewing changes to one file

~~~bash
git log --oneline -- src/progress.py
git log -p -- src/progress.py
git diff C1 C2 -- src/progress.py
~~~

Everything after `--` is a **pathspec**, separating paths from revisions/options in supporting commands. If a file was renamed, rename-detection options and deeper checks may be needed because Git does not store a dedicated primitive "rename event" object.

### 6.5. Log ranges and parent reachability

~~~bash
git log C1..C2
~~~

Typically means commits **reachable from `C2` but not reachable from `C1`**, distinct from "line-by-line differences between two snapshots." Graphs with merges can make commit ranges and content diffs answer different questions.

During investigations, separate:
- **Which commits are in the range?**
- **What content differs between the endpoints?**
- **What ran in the deployed artifact?**

### 6.6. Short hashes and ambiguity

Short hashes are handy in logs yet can collide in large repos. For provenance/releases, store **full commit object IDs**, repository identity, and artifact digests. Never truncate hashes arbitrarily into short strings as external primary keys.

### 6.7. Clear history supports review and incident response

Example log:

~~~text
a12b... fix(progress): count unique lesson completions
b34c... test(progress): cover retry of completion request
c56d... refactor(api): extract completion repository
d78e... feat(progress): add summary cache
~~~

These IDs are illustrative. Commit subjects yield hypotheses, yet confirming bugs requires **reading patches, tests, configs, and deployed versions**. Log subjects are not root-cause conclusions.

## 7. Branches, merges, and collaborative history

### 7.1. Branches support parallel development

Suppose one team maintains progress while another builds course recommendations:

~~~text
A --- B --- C                main
       \
        D --- E              feature/recommendations
~~~

Each branch is a ref to a commit enabling independent progress. This helps:
- Keep incomplete work off release branches.
- Review before integrating.
- Test multiple experiments from a shared baseline.
- Isolate testing for specific changes.

Branches **do not isolate file permissions or databases**; developers still need proper environments, reviews, and CI.

### 7.2. Creating and switching branches

~~~bash
git switch -c feature/progress-summary
git branch --show-current
~~~

`git switch -c` creates a new branch from the current commit and switches to it. Older Git setups may use `git checkout` variants; newcomers should understand **branch-switching behavior** before running commands.

With uncommitted working-tree edits, Git may block switching to avoid overwriting work or carry edits over depending on overlap. **Never wipe edits blindly just to switch branches faster.**

### 7.3. Fast-forward merge

If `main` has no new commits since the branch diverged:

~~~text
A --- B                  main
       \
        C --- D          feature
~~~

Merging `feature` into `main` can simply advance `main` to `D` without a merge commit:

~~~text
A --- B --- C --- D      main, feature
~~~

This is a **fast-forward**. Commits `C` and `D` remain, with no special commit marking integration time. Projects may mandate merge commits (`--no-ff`) to record review/branch context.

### 7.4. Three-way merge

When both branches have new commits:

~~~text
        C --- D          main
       /
A --- B
       \
        E --- F          feature
~~~

Git locates **merge base** `B`, computes changes from `B` to `D` and `B` to `F`, and combines them into a merged tree `M`:

~~~text
        C --- D ----+
       /             \
A --- B              M       main
       \             /
        E --- F ----+
~~~

`M` is a two-parent merge commit (octopus merges can have more). Git does not naively pick "whichever file has a newer timestamp"; it merges contents and metadata algorithmically.

### 7.5. Merging cleanly does not prove zero bugs

Two branches edit non-overlapping lines and auto-merge cleanly. Yet:
- Branch A renames an API.
- Branch B still calls the old API name.
- Non-overlapping lines avoid textual conflicts.
- The build or test suite still fails.

**Clean merges do not prove semantic correctness.** Run tests, static analysis, and review integrated behavior.

### 7.6. Merge commits and historical evidence

A merge commit shows two lines of work converged. It may link to PRs, reviews, and CI, though Git objects alone lack hosting platforms' full approval audits.

To trace end-to-end:
- From merge commit to PR/issue.
- From PR to reviewed diff.
- From merge commit to CI results.
- From commit to artifact and deployment.

**These links must be preserved by tooling and process**, not assumed to exist solely inside Git objects.

### 7.7. No single merge strategy fits everyone

Teams vary in preferences:
- Merge commits: preserve branch topology and context.
- Squash merge: collapses each PR into one commit on `main`.
- Rebase/fast-forward: keeps linear, tidy history.

Trade-offs:
- Squash reduces noise yet loses granular commit structure on `main`.
- Merge preserves topology yet makes graphs busier.
- Rebase makes logs easy to scan yet mints new commit IDs.
- All strategies require **PR/issue/review links** to maintain traceability.

Pick conventions by team size, audit needs, and CI tooling—not purely aesthetics.

## 8. Conflicts: resolving textual and semantic differences

### 8.1. When do textual conflicts happen?

Two branches modify the same region in ways Git cannot merge unambiguously, e.g.:

~~~text
Base:
  cache_ttl = 60

Branch A:
  cache_ttl = 30

Branch B:
  cache_ttl = 120
~~~

Git cannot know whether product policy calls for a 30 s or 120 s TTL. That is a **business decision**, not an algorithmic guess.

### 8.2. Conflict markers

Files can display markers like:

~~~text
<<<<<<< HEAD
cache_ttl = 30
=======
cache_ttl = 120
>>>>>>> feature/cache-policy
~~~

This illustrates the standard format. Resolving means replacing markers with the **intended final value** and removing all markers. Never blindly choose "ours" or "theirs" without understanding both edits.

### 8.3. Controlled conflict resolution workflow

1. Read both change intents and the common base.
2. Inspect related tests and issues.
3. Decide the combined behavior needed.
4. Edit files to the right state; combine logic if needed.
5. Run formatters, linters, and relevant tests.
6. Inspect the diff and confirm zero leftover markers.
7. Stage resolved files.
8. Complete the merge per Git prompts and team rules.

Git considers conflicts resolved once markers vanish and files stage; **that does not prove business logic is right**.

### 8.4. Semantic conflicts are subtler than textual ones

Example:
- Branch A changes `completedLessons` from a count to a set of lesson IDs.
- Branch B adds displaying `completedLessons / totalLessons`.
- Git auto-merges cleanly across different files.
- Runtime breaks on type mismatch.

Catch these with **integration tests, contracts, and architectural reviews**. Version control supports but never replaces software engineering.

### 8.5. Conflicts in generated files

Two branches both update a lockfile or generated code. Often specialized tools must **regenerate** after resolving the source manifest, rather than hand-editing lines blindly.

Strategy:
- Merge the source manifest cleanly.
- Run the generator/package manager per lockfile policy.
- Inspect the resulting diff.
- Run build and compatibility tests.

Never delete lockfiles just to silence conflicts when reproducibility matters.

### 8.6. Never run `git checkout --` or `reset --hard` to "clear conflicts fast" blindly

Those commands can discard uncommitted changes. In shared repositories, avoid destructive commands without backups and full clarity on state.

Use merge/rebase abort commands to return to pre-operation state cleanly, while staying mindful of working-tree/index state present beforehand.

### 8.7. Binary files and conflicts

For images, videos, spreadsheets, or binaries, Git cannot line-merge meaningfully like source text. Options include:
- Process-enforced file locking.
- Picking one version and re-applying edits manually.
- Storing merge-friendly source formats.
- Git LFS or asset storage as needed.

Git can store binaries, yet **review/merge ergonomics and repo size impacts differ from text code**.

## 9. Rebase, cherry-pick, amend, and rewriting history

### 9.1. What does rebase do?

A `feature` branch branched from `B` while `main` advanced to `D`:

~~~text
A --- B --- C --- D       main
       \
        E --- F           feature
~~~

Rebasing replays commits onto `D`, creating **new commits `E'` and `F'`**:

~~~text
A --- B --- C --- D       main
                   \
                    E' --- F'    feature
~~~

Change intent may match, yet commit objects and parents change, so **new commit hashes differ from originals**.

### 9.2. Rebase vs. merge

| Property | Merge | Rebase |
| --- | --- | --- |
| Topology handling | May add multi-parent merge commit | Replays commits onto new base |
| Original commit IDs | Preserves source commits | Replayed commits get new IDs |
| Resulting history | Shows parallel branches | Linearized sequence |
| Conflicts | Resolved once for the merge | May resolve per replayed commit |
| Shared-history risk | Avoids rewriting shared commits | Rewriting causes divergence and force-pushes |
| Use case | Integrating reviewed branches | Updating unshared local branches, tidying pre-PR |

Never use rebase as a magic fix without reviewing patches. Step-by-step conflict resolution during rebase can subtly shift semantics.

### 9.3. Safety rules for shared branches

**Avoid rebasing and force-pushing branches others base work on** unless agreed and guarded. Teammates holding old commit IDs face duplicate history or lost refs on sync.

If rewriting a shared branch is unavoidable:
- Coordinate with the team.
- Save backup refs/tags if appropriate.
- Check whether remote refs moved.
- Use safer checks like `--force-with-lease` per workflow rather than blind `--force`.
- Respect branch protection and reviews.

### 9.4. `--force-with-lease` is not an absolute guarantee

`git push --force-with-lease` checks whether the remote ref matches your local expectation before overwriting. Still, effectiveness depends on accurate local expectations and background fetches/automation. It **lowers accidental-overwrite risk** compared to raw `--force`, yet never replaces understanding history and team coordination.

Never use it to bypass branch protection or rewrite approved history uninvited.

### 9.5. Cherry-pick

**Cherry-pick** applies a specific commit's patch onto the current branch, creating a new commit.

~~~bash
git cherry-pick <commit-id>
~~~

Use case: porting a fix from `main` to a release branch. Caveats:
- If the fix depends on earlier commits, cherry-picking alone may omit needed logic.
- Conflicts can alter semantics.
- The new commit ID differs from the source commit.
- Unchecked release branches risk double-applying or missing fixes.

Record links to source fixes, test the release branch, and run CI.

### 9.6. Amend

~~~bash
git commit --amend
~~~

Amend creates a **new commit replacing the tip commit**, updating messages or staged changes. If the prior commit was already pushed and shared, amending is also **rewriting history**.

Rule of thumb: great for unshared local commits; exercise caution on pushed or reviewed commits.

### 9.7. Rewriting history vs. fixing bugs

Separate two ideas:
- **Rewriting history:** minting new commits to present past changes differently; changes IDs.
- **Correcting behavior:** adding changes so code works right, typically backed by regression tests.

Dropping a commit from a branch does not automatically make production safe if artifacts already deployed or DB state mutated.

### 9.8. Rebase and origin tracing

After rebases, cherry-picks, or squashes, a line of code lives in a newer commit even though originally written earlier. When investigating:
- Check PRs and original commits.
- Search for equivalent patches.
- Inspect commit messages and trailers.
- Search by content changes.
- Never rely solely on commit timestamps or author fields.

**Git history is a graph of ref-organized changes, not an immutable audit log of every human action.**

## 10. Remotes, fetch, pull, push, and sync limits

### 10.1. A remote names another repository

Projects commonly configure a remote named `origin`:

~~~bash
git remote -v
git fetch origin
~~~

Remotes may be hosted services or private Git servers. **`origin` is merely a convention**, not automatically the sole authoritative or writable copy.

### 10.2. Fetch does not touch your working tree

Fetching downloads objects and updates remote-tracking refs like `origin/main` per configuration. It normally **does not merge those commits into your checked-out local branch**.

~~~text
main:           A --- B       (local branch)
origin/main:    A --- B --- C (remote-tracking ref after fetch)
~~~

Inspect diffs and logs before deciding how to integrate. This is safer when seeing what changed upstream.

### 10.3. Pull combines operations

`git pull` typically fetches and integrates via merge or rebase per config and flags. Thus `pull` does more than "download files"; it **can rewrite branch history and alter your working tree**.

Newcomers can inspect first:

~~~bash
git status
git fetch origin
git log --oneline --graph --decorate main..origin/main
git diff main origin/main
~~~

then integrate per project rules. Avoid configuring `pull` to rebase blindly before understanding merge vs. rebase.

### 10.4. Push and ref-update rules

Pushing uploads needed objects and asks the remote to update a ref. Remotes can:
- Accept or reject non-fast-forward updates.
- Require passing CI checks.
- Require code review approvals.
- Block force-pushes.
- Restrict who may update `main` or release tags.

**Creating a local commit does not mean peers reviewed, approved, or released it.**

### 10.5. Remote-tracking branches are not live server mirrors

Local `origin/main` reflects your last fetch, not live server pushes by teammates. Before `--force-with-lease` or release decisions, verify **ref freshness and sync rules**.

This illustrates a small distributed-systems reality: replicas of history diverge until synchronized.

### 10.6. Clones are not always complete

With shallow clones:

~~~bash
git clone --depth 1 <repository-url>
~~~

only truncated history downloads initially. `git bisect` and deep `git log` may lack commits needed to investigate. Partial clones fetch objects on demand.

When tracing months-old bugs, confirm your clone holds **sufficient history depth and objects**.

### 10.7. Git servers guard processes, not final correctness

Branch protection and required checks prevent many workflow errors, yet:
- Tests may be incomplete.
- Reviews can miss semantic bugs.
- Secrets can slip into commits.
- Pipelines may pull unpinned dependencies.
- Release/hotfix branches may have distinct rules.

Policies act as **process defense in depth**, not correctness certificates.

### 10.8. Simple branching workflow

A small team can use:
1. `main` stays expected to build and pass tests.
2. Changes flow through feature/fix branches.
3. PRs explain the problem, fix, tests, and risks.
4. CI runs automatically pre-merge.
5. Accountable reviewers approve.
6. Merge per agreed strategy.
7. Release artifacts tie to commits and tags.

Avoid complex branch hierarchies just for "more branches." The goal is **traceability and quality control**, not branch count.

## 11. Pull requests, code review, and CI: annotated history

### 11.1. Pull requests are more than diffs

A PR/MR should answer:
- Problem or goal.
- Scope of change.
- Affected invariants/contracts.
- Tests added and executed.
- Migrations, backward compatibility, or flags involved?
- Required deployment order?
- Rollback strategy?
- Who holds approval authority?

Diffs evidence **which lines changed**; PRs capture rationale and verification.

### 11.2. Review for correctness and risk

Reviewer checklist:
- Did API contracts change?
- Does logic handle nulls, empties, and concurrency?
- Do data edits preserve uniqueness/transaction invariants?
- Were new races, latency, or side effects introduced?
- Do tests fail on old code and pass on new code?
- Could code leak data or skip authorization?
- Do logs/metrics aid incident debugging?
- Are multi-environment configs affected?

Do not review solely naming, formatting, or line counts. Style helps, yet **never proves a change is safe**.

### 11.3. CI and build status

**Continuous Integration (CI)** runs:
- Unit tests.
- Integration/contract tests.
- Static analysis.
- Type checking.
- Lint/format checks.
- Security/dependency scans.
- Artifact builds.
- Migration validation or schema compatibility tests.

CI must bind results to the **exact commit/merge candidate**. If new commits land while tests run, old results do not clear the updated candidate. Merge queues may test final combined states rather than isolated branches.

### 11.4. "Green CI" is scoped evidence

Passing CI proves **the executed checks succeeded** in that environment. It does not prove:
- Zero bugs remain.
- No production race conditions exist.
- All browsers/networks are supported.
- Production DB data matches fixtures.
- Authorization is bug-free.
- External dependencies stayed unchanged.

Design coverage by risk rather than treating CI green as absolute certainty.

### 11.5. Traceability across issues, PRs, and commits

A clean link chain:

~~~text
Issue LP-318:
  "Completion retry increments progress twice"
            |
            v
PR #842:
  solution: uniqueness + idempotency
            |
            v
Commit:
  fix(progress): deduplicate completion events
            |
            v
CI run:
  unit + concurrency tests passed
            |
            v
Release v2.4.1
            |
            v
Deployment:
  production, artifact digest ...
~~~

Issue/PR IDs are illustrative. What counts is **bidirectional traceability**: from production incident back to source change, and from source change forward to artifacts and deployments.

### 11.6. How review discussions disappear outside Git

Git commits do not automatically store hosting-platform review threads. For long-term audits, export/retain threads or link to issues/ADRs. Migrating repository hosts **keeps commit history while often leaving PR comments behind**.

Never store vital architectural rationale solely in ephemeral chat threads. Record big decisions in **ADRs or repository docs**.

### 11.7. Small changesets verify easier

An 8,000-line PR spanning unrelated goals reviews poorly compared to a focused PR. Still, splitting must never create broken intermediate states or unsafe partial migrations.

A good slice is defined not merely by "few lines," but by **one coherent contract and clear tests**.

### 11.8. Merging does not mean deployed

In many setups:
- Merging to `main` does not deploy automatically.
- Release branches build separately.
- Environments run older artifacts.
- Canaries or blue-green cutovers lag.
- Feature flags turn on later.
- DB migrations apply separately.

To debug production, verify **deployed artifact digests, configs, flags, and migrations**, never assuming "`main` HEAD equals production."

## 12. Commit messages and recording traceable rationale

### 12.1. Purpose of commit messages

A strong message tells future readers:
- **What:** primary changes.
- **Why:** problem or constraint requiring the edit.
- **Scope:** impacted components.
- **Verification:** tests or evidence where useful.
- **Related work:** issue/ADR/PR links.

Example:

~~~text
fix(progress): prevent duplicate completion count

Completion requests may be retried after a timeout. Counting
every request increments progress twice for the same lesson.

Insert a unique completion record and derive the aggregate
from accepted records. Add a regression test for concurrent
retries.

Refs: LP-318
~~~

This beats "fix bug" by explaining the **bug mechanism and fix choice**.

### 12.2. Short subject, explanatory body

A common convention:
- Concise, purposeful subject line.
- Blank line.
- Body detailing rationale and trade-offs.
- Trailers for issues, co-authors, or process tags as needed.

Exact formatting need not be identical across every project, yet messages should stay **consistent and searchable**.

### 12.3. Never write unprovable claims

Avoid messages like:
- "Fix all bugs."
- "100% secure."
- "Performance improved everywhere."
- "Fully backward-compatible" when untested.

Record what **was actually changed** and which tests **ran**. Commit messages are engineering logs, not marketing copy.

### 12.4. Separate symptoms from mechanisms

Example:
- Symptom: UI shows 12/20 after completing lesson 13.
- Mechanism: API commits completion yet summary cache builds pre-transaction and misses invalidation.
- Fix: emit post-commit invalidation or attach read-path version checks.
- Tests: immediate read-after-completion test plus concurrent retry test.

Recording mechanisms helps future investigators distinguish **symptom band-aids** from **fixing root conditions**.

### 12.5. Breaking changes

If changing `completedCount` field semantics:
- State old vs. new contracts.
- Provide migration plan.
- Define compatibility/deprecation window.
- Identify consumers needing updates.
- Address historical data impacts.

Commit subjects may flag breaking changes per convention, yet **message tags never replace versioning and migrations**.

### 12.6. Keep secrets and personal data out of commit messages

History gets cloned, forked, and backed up. Never write:
- Access tokens.
- Private keys.
- Passwords.
- Full private learner submissions.
- Unneeded personal data.

Reference sensitive incidents by **access-controlled issue/doc IDs** rather than pasting raw data into commit history.

### 12.7. A commit is not a blame invoice

Author/committer metadata tracks work, yet many people shape outcomes:
- Requirement authors.
- Reviewers.
- Implementers.
- Feature flag operators.
- Schema designers.
- Test authors.
- Operators.

Root-cause tracing aims to **fix systemic conditions and learn from incidents**, not assign personal blame to whoever last touched a line.

## 13. Searching changes by content: log search, pickaxe, and path history

### 13.1. Search commits by message

~~~bash
git log --oneline --grep="progress"
git log --oneline --grep="LP-318"
~~~

Good starting point when messages/issue IDs are disciplined. Limits:
- Messages might omit exact keywords.
- Terminology drifts over time.
- Fixes may be squashed/rebased.
- Authors might omit root causes.

Message search is therefore only one tool among several.

### 13.2. File history

~~~bash
git log --oneline -- src/progress.py
git log -p -- src/progress.py
~~~

Path-scoped logs narrow scope. Yet if files were renamed, copied, split, or refactored across modules, single-path logs **miss earlier lineage**.

### 13.3. Rename detection infers from similarity

Git infers renames from content similarity across snapshots rather than storing standalone "rename objects." Trace across renames with:

~~~bash
git log --follow -- src/progress.py
~~~

`--follow` works for a single path and has edge limits across complex merges. Never treat "Git detected a rename" as indisputable identity proof when files share boilerplate or split heavily.

### 13.4. Pickaxe: finding commits changing occurrence counts

~~~bash
git log -S"completedCount" --oneline
git log -S"completedCount" -p
~~~

`-S` locates commits where the **occurrence count** of the target string changed between states within Git's search scope. Handy for finding when identifiers or expressions appeared or vanished.

Note: if a line is edited while total occurrences stay constant, `-S` may skip it.

### 13.5. Diff regex search

~~~bash
git log -G"completedCount.*\+" --oneline
~~~

`-G` matches added/removed diff lines against a regex per Git's rules. Unlike `-S`, it finds commits where the string remained present while the **expression changed**.

Quote regexes properly for your shell. Commands are illustrative; verify syntax, escaping, and Git version locally.

### 13.6. Diffs can hide context

A patch showing:
~~~text
- cache.invalidate(course_id)
+ cache.invalidate_later(course_id)
~~~

leaves crucial context off-screen:
- Async event queue processing.
- DB transaction ordering.
- Unbounded replica lag.
- Frontend version polling.
- Production-only feature flags.

Inspect **callers, tests, configs, and timelines**, not just isolated diff hunks.

### 13.7. File changes do not equal behavior changes

A formatter touching thousands of lines preserves semantics; a 3-line lockfile bump can alter runtime behavior dramatically.

Therefore:
- Evaluate patches semantically.
- Check dependency graphs.
- Seek behavioral/test evidence.
- Never equate lines changed with causal likelihood.

### 13.8. When no commit explains the bug

Incidents can originate outside the Git history under inspection:
- Console-edited environment variables.
- Database state mutations.
- External service response shifts.
- Cache or queue backlogs.
- Timezone/clock shifts.
- Release binaries built from unexpected commits.
- Per-environment feature flags.
- Data growth crossing performance thresholds.

Widen evidence gathering to **deployment logs, audits, configs, DB schemas, metrics, and external dependencies**.

## 14. `git blame`: who changed this line, and why that is not enough

### 14.1. What blame does

~~~bash
git blame src/progress.py
git blame -L 50,90 src/progress.py
~~~

Blame attributes each selected line in a snapshot to the commit that last modified it under Git's history traversal. Use it to **jump from a code line to an explanatory commit**, never to assign fault automatically.

### 14.2. A single line's history can be layered

Example:
- Developer A wrote a valid algorithm initially.
- Developer B moved it into a new file.
- Developer C ran a formatter.
- Developer D changed config so the algorithm hits previously unseen inputs.

Blame on the current line may point to C or B depending on formatting/move heuristics, even though the **triggering condition** stems from D's config or an old assumption.

### 14.3. Ignoring whitespace edits

~~~bash
git blame -w src/progress.py
~~~

`-w` ignores certain whitespace changes when attributing lines, helpful after formatter passes.

Projects may also use `ignore-revs-file` to skip mass formatting commits in blame; maintain those lists carefully and never ignore commits that actually alter semantics.

### 14.4. Tracking moved or copied lines

Options like `-M` and `-C` let Git attempt detecting moved or copied lines by similarity. Because identifying "the same logical line" across splits, renames, and edits is heuristic, treat results as leads rather than absolute proof.

### 14.5. Workflow from blame to evidence

1. Pinpoint a line genuinely tied to the symptom.
2. Run blame at the **exact failing commit/artifact**.
3. Open the blamed commit.
4. Read the full patch, message, and PR.
5. Check tests and contracts from that time.
6. Verify data/config conditions during the incident.
7. Reproduce before/after on controlled baselines if possible.
8. Document the **failure mechanism**, not merely an author's name.

### 14.6. Blaming the wrong branch misleads

If production runs `release/2.4` while you blame `main` HEAD three months ahead, current lines may bear little resemblance to the failing build.

Identify the failing artifact's source commit first:

~~~bash
git blame <production-commit> -- src/progress.py
~~~

Adjust paths if moved across revisions; the rule is blaming the **exact version under investigation**.

### 14.7. Blame misses runtime triggers

A line like:

~~~python
if cache_enabled:
    return cache.get(progress_key)
~~~

may sit dormant and harmless while `cache_enabled=false`, failing only once a tenant flag flips on. Blame shows when the line arrived; **config rollout audits** show when execution conditions changed.

**Tracing code origin and tracing bug activation are two distinct questions.**

## 15. `git bisect`: binary search across history to isolate commits

### 15.1. The problem

A known-good build sits at commit `G`, and a known-bad build sits at commit `B`. Suppose there are `N` candidate commits along a suitably linear segment of history.

Testing commits sequentially takes `O(N)` checks. With **binary search** and a deterministic/monotonic predicate, checks drop to roughly:

\[
O(\log_2 N)
\]

on simple linear history. `git bisect` applies graph-based search to narrow the change window, though real merge graphs do not behave identically to halving a flat array.

### 15.2. Defining clear good and bad predicates

Example predicate:
- **Good:** run test "completion retry does not increment `completedCount` twice" and it passes.
- **Bad:** test exhibits double-counting.

Avoid fuzzy predicates like "good = feels fast" and "bad = occasionally sluggish" lacking measurable thresholds. Ambiguous predicates steer `bisect` to wrong conclusions.

### 15.3. Preparing before bisecting

Before hopping rapidly across commits:
- Ensure the working tree has no unsaved edits or stash/back them up safely.
- Note your starting branch and commit.
- Prepare an automated test script if feasible.
- Pin dependencies and test environments where possible.
- Verify the `good` and `bad` baseline commits actually pass/fail your predicate.
- Check whether schema/migration incompatibilities break older builds.

**Never run bisect in a workspace holding precious uncommitted work while ignoring Git warnings.**

### 15.4. Manual workflow example

~~~bash
git bisect start
git bisect bad <bad-commit>
git bisect good <good-commit>

# Git checks out a candidate commit.
# Run the exact same check and record the outcome.

git bisect good
# or
git bisect bad

# Repeat as guided until a suspect commit is reported.
git bisect reset
~~~

Placeholders must be replaced with real commit IDs. Afterward, **`git bisect reset`** returns you to your prior state per Git's workflow; verify with `git status`.

### 15.5. Automated bisecting via script

~~~bash
git bisect start <bad-commit> <good-commit>
git bisect run ./scripts/check_progress_regression.sh
git bisect reset
~~~

Bisect test scripts follow exit-code conventions:
- `0`: good.
- `1..127` except `125`: bad under supported conventions.
- `125`: skip (commit cannot be tested).
- Other codes carry special meanings; check Git docs to prevent misattribution.

Never let scripts rely on randomness or hit live production. They should **reproduce one verifiable criterion in an isolated environment**.

### 15.6. Assumptions behind bisect's "first bad commit"

For strong conclusions, assumptions roughly require:
- The good/bad predicate is deterministic on every tested state.
- Test environments stay equivalent.
- The bug entered once and persisted across the tested range.
- No alternating fix/rebreak cycles violate monotonicity on the path.
- Tested commits still have buildable dependencies and compatible schemas.

If a bug surfaced only when a feature flag turned on later, code bisect may locate the commit that added dormant code, **not the activation event**.

### 15.7. Flaky tests derail bisect

If a test fails 20% of the time from a race condition, one unlucky run marks a good commit bad and sends bisect down the wrong half.

Mitigations:
- Repeat runs per stability criteria.
- Isolate external network/clock dependencies.
- Use seeded fixtures and pinned environments.
- Capture logs on failure.
- When inconclusive, mark `skip` rather than guessing `good`/`bad`.
- Stabilize test reliability before trusting bisect outputs.

### 15.8. Unbuildable commits

An intermediate commit might fail to compile because an old registry vanished, migrations mismatch, or toolchains shifted. In bisect, mark **`skip`**, noting that long runs of skips blur the exact culprit commit.

Never mistake an old commit's **build failure** for "the production regression" when your predicate tests duplicate progress. Those are separate failures.

### 15.9. Bisect results still need mechanism analysis

Suppose bisect flags commit `F`, where:
- A new cache was added.
- Tests began failing.
- Yet the cache works as designed when the write path emits invalidations.

The root cause may be a **missing invalidation contract between two services** or misordered deploys. `F` is **evidence of the change flipping the test**, not automatically the full explanation.

### 15.10. Commit graphs and multiple branches

With merge histories, `git bisect` walks reachable commits in the DAG rather than halving `git log --oneline` line counts. Merge commits, reverts, and cherry-picks complicate interpretation.

If a bug appears only during **branch integration**, inspect merge commits, merge-candidate CI, and patch interactions.

### 15.11. When not to bisect right away

- Production's running version is still unknown.
- No reliable regression predicate exists yet.
- The bug depends on production data absent from tests.
- The bug hinges on dates, networks, load, or external outages.
- History is shallow or old commits lack runnable environments.

First **collect evidence, build a reproducer, and verify good/bad baselines**. Bisect accelerates diagnosis **only after framing a crisp test question**.

## 16. Reproducing bugs and gathering evidence: test before guessing

### 16.1. Symptoms are observations, not causes

Suppose a learner reports:

> "After completing L10, progress still shows 12/20 instead of 13/20."

Possible hypotheses:
- Completion request never reached the server.
- DB transaction rolled back.
- Record persisted, yet summary query is buggy.
- Cache serves stale state.
- Read replica lags behind.
- Frontend displays cached client state.
- Logic excludes unpublished lessons.
- Deployment rolled out unevenly across regions.

**One symptom can stem from many mechanisms.** Investigation means designing tests that distinguish hypotheses, not grabbing a plausible commit name and stopping.

### 16.2. Minimal reproduction conditions

A strong report records:
- API/artifact version.
- Input DB state and schema.
- Learner role/permissions.
- Request sequence with IDs and relative timings.
- Feature flags and configuration.
- Cache/replica/queue state if relevant.
- Expected vs. observed outcome.
- Reproduction frequency.

Example:

~~~text
Given:
  Student U42 enrolled in Course C7
  Completed lessons = {L01..L12}
  Lesson L13 published and not completed
  API version = release 2.4.1

When:
  POST completion(U42,L13) -> HTTP 200
  GET progress(U42,C7) immediately

Expected:
  count = 13

Observed:
  count = 12 on one API region

Notes:
  Retry GET after 60 seconds -> count = 13
~~~

This supports **read freshness/cache staleness**, yet does not distinguish caching from replica lag without further checks.

### 16.3. Vary one factor to separate hypotheses

Controlled checks:
- Query the authoritative source directly vs. the API.
- Bypass cache in a test environment.
- Read from primary vs. replica per policy.
- Verify whether the event was consumed.
- Toggle the feature flag on staging.
- Compare request routing before and after deployment.
- Inspect DB state at valid checkpoints.

Remember **never bypass production authorization** to debug; investigate using proper operational tooling and permitted data.

### 16.4. Regression tests for real bugs

A good regression test should:
1. Fail on the buggy version under identical conditions.
2. Pass on the fixed version.
3. Verify business behavior rather than internal implementation quirks.
4. Run deterministically, mocking live clocks where feasible.
5. Carry a name explaining the past failure.
6. Avoid real personal data.
7. Exercise concurrency/timing if caused by a race.

Regression tests exist to **prevent the entire defect class from returning**, not just check one sample and get deleted afterward.

### 16.5. DB state must be controlled

Tests sharing a dirty DB from prior runs yield erratic outcomes. Use per-test transaction rollbacks, isolated DB containers, or reproducible fixtures and migrations.

Version input fixtures where appropriate; **checking out an old Git commit never restores production's DB state from that day**.

### 16.6. Reproducibility and determinism

Sources of non-determinism include:
- Randomness.
- Timezone/clock.
- Thread scheduling.
- Network timeouts.
- Runtime hash iteration order.
- External API responses.
- CPU architecture / floating-point behavior.
- DB query plans and data state.

When debugging:
- Seed randomness.
- Inject/mock clocks where appropriate.
- Minimize live external dependencies.
- Record versions and feature flags.
- Capture request and trace IDs.
- Loop tests when suspecting flaky races.

**Environment reproducibility is part of causal reasoning**, not just a testing convenience.

## 17. Deployment and incident timelines

### 17.1. Commit time is not deploy time

Illustrative timeline:

~~~text
08:00  Commit F merges into main
08:20  CI builds image digest D1
09:10  Staging runs image D1
10:00  DB migration M12 applied in production
10:15  Production canary rolls out 20% image D1
10:18  Progress errors appear for some users
10:25  Rollout halted
10:30  Feature flag cache_v2 turned off
10:33  Error rate drops
~~~

Looking only at commit time 08:00 misses the migration, canary, and feature flag. Incidents often stem from **multiple changes deployed at different moments interacting**.

### 17.2. Data sources to correlate

| Source | Question |
| --- | --- |
| Git commits/tags | Where did source code change? |
| PR/ADR/issues | Why was it changed and who reviewed it? |
| CI build records | Built from which commit, toolchain, dependencies? |
| Registry artifact digests | Which exact artifact was deployed? |
| Deployment events | When, where (env/pod/region)? |
| Feature flag audits | Which logic turned on for which cohort? |
| Migration history | How did schemas and data change? |
| App logs/traces | Which code paths did requests traverse? |
| Metrics | Where and at what rate did anomalies start? |
| DB/queue/cache metrics | Replica lag, backlogs, locks, cache misses? |
| Incident tickets | Recorded hypotheses, actions, and decisions? |

Never reconstruct an entire incident from one source alone.

### 17.3. Correlation is not causation

Errors began when `D1` deployed. That shows **temporal correlation**, not proof `D1` caused the bug.

Concurrent factors might include:
- Traffic spikes from a campaign.
- Slowed external APIs.
- Cache cluster config changes.
- An independent migration running simultaneously.
- `D1` merely exposing a latent older bug.
- Delayed dashboard reporting.

Run discriminating tests: does rolling back `D1` clear errors, do only `D1` cohorts fail, does `D1` fail under matching test data, and what mechanism explains the outcome?

### 17.4. Maintaining an audit trail

Incident timelines should log:
- Timestamps in a unified timezone with clock reliability noted.
- Who or what system acted.
- Environment changes.
- Evidence and metrics.
- User impact.
- Mitigation decisions.
- Measurements after each action.

Keep passwords, tokens, and unnecessary private info out of incident tickets. **Request IDs and artifact digests** aid debugging far more than pasting sensitive raw payloads.

### 17.5. One source commit can yield multiple artifacts

If builds are non-reproducible or dependencies unpinned, two builds of commit `C` differ. Even identical artifacts behave differently under differing runtime configs.

Deployment records should therefore save:
- Source repository + full commit ID.
- Build run ID.
- Immutable artifact digest.
- Runtime/config/flag versions per policy.
- Relevant migration/schema versions.

"Deployed commit `C`" is incomplete without knowing **which binary/container and environment**.

### 17.6. Canaries and cohort comparisons

Canaries route new artifacts to a subset of traffic. If only the canary cohort errors, that strongly implicates **the delta between cohorts**. Still verify:
- Do cohorts differ in user characteristics?
- Differing cache or DB shards?
- Differing routing or regions?
- Identical feature flags?

Canaries are practical operational experiments, not strictly randomized controlled trials in every setup.

### 17.7. Rollbacks and re-verification

If flipping a flag or rolling back an artifact drops error rates, you gain a strong narrowing signal. Yet:
- Errors might also have faded as cache TTLs expired.
- Corrupted data already written may still need repair.
- Rolling back binaries may clash with newer schemas.
- Queues may hold messages formatted for newer versions.

**Confirm recovery via metrics and invariants**, not merely a green deploy banner.

### 17.8. Incidents are not always code bugs

A learning platform can suffer from:
- DNS/network outages.
- Disk/inode exhaustion.
- Exhausted connection pools.
- Expired certificates.
- Slow queues.
- Read-replica lag.
- Query plan shifts as data grows.
- Botched secret rotation.
- Storage or API rate quotas.

Git logs help when config/IaC lives in source control, yet actual causes may reside **outside Git**. Never force every incident onto a culprit commit.

## 18. Root-cause analysis: from hypotheses to verified mechanisms

### 18.1. Triggers, direct causes, and systemic causes

A layered breakdown:
- **Trigger:** what initiated the failure—e.g., enabling `cache_v2`.
- **Direct mechanism:** read path returns stale summaries because cache keys lack versions and invalidation arrives late.
- **Contributing factors:** missing read-after-write tests, unmonitored replica lag, absent rollout guardrails.
- **Systemic cause:** API/cache change workflow lacks consistency contract and integration test gates.

Few incidents have a single isolated "root." Most stem from a **web of contributing conditions** requiring multi-layered prevention.

### 18.2. Verifiable "why?" chains

Example:
1. Why did progress show stale counts? → API read stale cache values.
2. Why was stale cache still present? → Invalidation event had not reached the worker.
3. Why had the event not arrived? → Queue backlog spiked as consumers errored.
4. Why did consumers error? → New event schema was incompatible.
5. Why wasn't it caught? → Missing producer/consumer contract tests and lag alerts.

This is an **evidence-backed causal chain**, not storytelling. Anchor every link in logs, tests, schema versions, or metrics.

### 18.3. Strong vs. weak evidence

Weak evidence:
- "Looks like the latest commit did it."
- "Whoever wrote this module probably messed up."
- "Restarting fixed it, so it was RAM."
- "I couldn't repro it, so it's gone."

Stronger evidence:
- Minimal test failing on artifact `D1` and passing on `D0`.
- Traces showing the request hitting a lagging replica.
- Code patch pinpointing missing invalidation.
- Replaying events pre/post migration demonstrating consumer errors.
- Controlled mitigation removing the bug consistently across repeated trials.

### 18.4. Root cause does not mean "find someone to blame"

Evidence-based investigation aims to **prevent recurrence**, not single out someone to fault. A developer may write code matching requirements at the time; later environmental or contract shifts break old assumptions.

A helpful postmortem records:
- Impact.
- Timeline.
- Technical mechanism.
- Contributing factors.
- What went well and what didn't.
- Action items with owners and completion criteria.
- Remaining uncertainties.

### 18.5. From root cause to prevention

If missing cache invalidation caused the bug, a sound plan might add:
- Fix read/write contracts.
- Add read-your-writes and concurrent-retry tests.
- Add summary version tokens.
- Monitor projection/cache lag.
- Set canary/rollback triggers.
- Document consistency SLOs.
- Reconcile affected data.

Fixing one line and closing the ticket **without upgrading detection** invites the same bug class in another service.

### 18.6. Root causes and unknowns

When logs expired, artifacts vanished, builds are unreproducible, or caches evicted evidence, state **what could not be proven**. Never upgrade the likeliest guess to established fact.

Classify confidence explicitly:
- `Confirmed`: directly verified by tests/evidence.
- `Strongly supported`: multiple independent sources align.
- `Plausible`: reasonable yet unverified.
- `Ruled out`: eliminated by controlled tests.

Calibrated certainty elevates engineering report quality.

### 18.7. Questions before declaring a cause

1. Which exact artifact version failed?
2. Was the bug reproduced in a controlled environment?
3. Is there a verified good baseline?
4. Did data, configs, or traffic shift simultaneously?
5. What would look different if my hypothesis were false?
6. Is evidence consistent across replicas/regions?
7. Does the fix address the mechanism or merely mask symptoms?
8. Are tests and monitors in place to catch recurrence?

**Falsification thinking**—seeking observations that would disprove your theory—outperforms hunting solely for confirming clues.

## 19. Recovering changes: restore, revert, reset, reflog, and rollback

### 19.1. Before running any recovery command

Ask:
- Are changes in the working tree, index, or already committed?
- Was the commit pushed, merged, or depended on by teammates?
- Do we need to undo **file edits**, undo **a specific commit**, or undo **a deployment**?
- Are there valuable uncommitted changes or untracked files?
- Have production DB migrations or data writes occurred?

These are distinct questions; **no single reset command fits every situation**.

### 19.2. `restore`: selectively restoring file contents

Example:

~~~bash
git restore -- src/progress.py
~~~

In default usage, this restores the working-tree file from the index, **discarding unstaged edits in that file**. Run only when you genuinely intend to drop those changes.

To pull content from a specific commit, specify `--source` and explicitly choose `--staged`/`--worktree` as needed. Never guess defaults during high-stakes recovery.

### 19.3. Unstaging differs from discarding

To remove a staged file from the index while preserving working-tree edits:

~~~bash
git restore --staged -- src/progress.py
~~~

Used to **unstage** safely without losing edits. It differs sharply from `git restore` without `--staged`. Inspect `status`/`diff` immediately afterward to verify.

### 19.4. `revert`: canceling effects via a new commit

~~~bash
git revert <commit-id>
~~~

Revert creates a new commit **inverting the target commit's patch** relative to current history. It preserves audit trails on shared branches without erasing prior commits.

Caveats:
- Conflicts arise if later commits modified the same lines.
- Does not undo DB or external side effects.
- Merge commits require specifying mainline parent rules.
- Subsequent code depending on the reverted patch may break.

**`git revert` is not equivalent to a full-system rollback.**

### 19.5. `reset`: moving `HEAD`/branch refs and optionally index/working tree

Common modes:

| Conceptual command | Branch/`HEAD` | Index | Working tree |
| --- | --- | --- | --- |
| `reset --soft TARGET` | Moves ref to target | Kept as before | Kept untouched |
| `reset --mixed TARGET` | Moves ref to target | Updated to target | Kept untouched |
| `reset --hard TARGET` | Moves ref to target | Updated to target | Overwritten to target; can lose edits |

This summarizes typical usage on regular branches; other forms exist. **`reset --hard` can destroy uncommitted tracked edits**, so never run it blindly to "tidy up" without checking `status` and backing up work.

### 19.6. Revert or reset on shared history?

- For commits already merged to `main` and fetched by others, **revert** is usually safer because it avoids rewriting shared history.
- For unpushed local commits being tidied up, `reset`/`rebase`/`amend` may fit once effects are clear.
- For release branches, follow hotfix and tagging policies.

Never force-push to scrub bug evidence from main history just to make logs "pretty." Audit trails are vital for incident response.

### 19.7. Reflog: local history of ref movements

Git reflog tracks local updates to `HEAD` and branch refs, such as:
- Commits.
- Checkouts/switches.
- Resets.
- Rebases.
- Other ref moves.

View it with:

~~~bash
git reflog
~~~

After accidentally resetting past a local commit, reflog often reveals the old ID so you can create a recovery branch. Limitations:
- Reflog is strictly **local**, never pushed or shared.
- Entries expire per retention config.
- Garbage collection eventually prunes unreachable objects.
- Never rescues uncommitted edits or non-repo data reliably.

**Reflog is a bounded safety net, not durable backup.**

### 19.8. Stash: temporary storage, not clear commit discipline

~~~bash
git stash push -m "WIP before checking release"
git stash list
~~~

Stashes temporarily set aside working-tree/index state per flags, yet:
- Untracked/ignored files are skipped by default.
- Applying/popping can conflict.
- Stashes are easy to forget or lose on cleanup.
- Lack review/audit suitability for real work.

For important changes, **WIP commits on safe branches** or controlled backups trace far better.

### 19.9. Application rollbacks span multiple layers

Suppose `v2.4.1` breaks:
- Switching images back to `v2.4.0` restores old code.
- New DB migrations may be incompatible with old binaries.
- Rows written under the new schema may need handling.
- Queue messages in flight may carry new formats.
- Caches/projections may hold new-version state.
- Feature flags and secrets remain in newer states.

Thus "`git revert` + deploy" is not a complete rollback plan. Address **compatibility, migrations, data recovery, and verification**.

### 19.10. Expand–migrate–contract for schemas

Risk-reducing sequence:
1. **Expand:** add new schema structures while keeping compatibility with older clients/builds.
2. **Migrate:** backfill and gradually switch read/write logic.
3. **Verify:** check data and metrics, ensuring consumers are ready.
4. **Contract:** drop legacy schema once confirmed unneeded.

This lets old and new binaries coexist safely during rollouts, avoiding traps where DB state blocks rolling back.

### 19.11. Roll-forward is sometimes safer than rollback

Once production holds data written under a new schema, reverting to older binaries can corrupt or misread records. A hotfix (roll-forward) may be safer when:
- Root cause is isolated quickly.
- Targeted tests/mitigations exist.
- Consumers already depend on the new schema.
- Rollback risks data loss or misinterpretation.

There is no rule that "rollback is always right"; decide based on **compatibility and data-loss risk**.

## 20. Tags, releases, SemVer, and compatibility management

### 20.1. Tags mark historical milestones

~~~bash
git tag -a v2.4.1 -m "Release 2.4.1"
git show v2.4.1
~~~

Annotated tags store messages, metadata, and target object links. Tags clarify **source milestones** for releases without replacing artifact digests or build records.

### 20.2. Releases differ from commits and tags

A release typically encompasses:
- Source commit/tag.
- Binary/container artifact.
- Dependency/toolchain versions.
- Notes: features, fixes, breaking changes.
- Migration and deployment instructions.
- Compatibility matrix.
- Known issues and rollback guidance.

Not every project ships binaries, yet a release represents **a distributable target version** with explicit contracts—not merely a Git ref.

### 20.3. Introductory Semantic Versioning

**Semantic Versioning (SemVer)** uses:

\[
MAJOR.MINOR.PATCH
\]

for systems declaring a **public API** and honoring:
- **MAJOR:** backward-incompatible public API changes.
- **MINOR:** backward-compatible new public API functionality.
- **PATCH:** backward-compatible bug fixes.

For `2.4.1`: `major=2`, `minor=4`, `patch=1`. This reflects SemVer's standard meaning—**not every three-number version string follows SemVer strictly**.

### 20.4. What belongs to the public API?

Beyond REST endpoints:
- Exported library functions/types.
- CLI flags and outputs.
- Event schemas.
- Database contracts if external consumers query directly.
- Configuration keys.
- Documented behavior.
- Protocols or file formats.

When changing behavior consumers rely on, verify whether it belongs to the **published public contract**. Labeling a breaking change as `patch` merely because the diff was small violates SemVer.

### 20.5. Major version `0` and prereleases

Under SemVer, **`0.y.z`** marks initial development where public APIs are not yet considered stable.

Prerelease identifiers append after a hyphen, e.g.:

~~~text
2.5.0-alpha.1
2.5.0-rc.2
2.5.0
~~~

SemVer defines precedence ordering for prereleases. Never assume from tags or timestamps alone that two release builds share identical semantics without checking build provenance.

### 20.6. SemVer and DB migrations

An API may bump from `2.4.0` to `2.4.1` while also running DB migrations. Adding a column can stay backward-compatible, whereas dropping one immediately breaks older binaries even on a `patch` release.

Separate:
- API compatibility.
- Schema compatibility.
- Data compatibility.
- Deployment compatibility.
- Message/event compatibility.

**A single version number does not verify compatibility across every layer.**

### 20.7. Changelogs

Changelogs commonly group:
- Added.
- Changed.
- Deprecated.
- Removed.
- Fixed.
- Security.

Key habits:
- Write for consumers and operators, not raw commit subjects.
- Highlight breaking changes and migrations.
- Link issues/PRs where useful.
- Avoid disclosing unpatched sensitive vulnerability details prematurely.
- Record release dates and clear tags/artifacts.

Commit messages serve developers; **release notes serve upgraders and operators**—distinct audiences.

### 20.8. Release rollback contracts

A well-prepared release answers:
- Can it coexist alongside the prior version?
- Are migrations reversible?
- Do on-disk data formats change?
- Which feature flags default on?
- Which backups and checkpoints are needed?
- Can we roll back via artifact swap alone?
- If roll-forward is needed, what is the minimal fix path?

Never wait until an outage to learn **older code cannot read newer data**.

## 21. From commit to artifact: provenance and verifiable releases

### 21.1. Why commit IDs are insufficient

The identical source commit `C` can be built:
- With different JDK/Python/Node versions.
- With newer unpinned dependencies.
- With differing build flags.
- On differing CPU architectures.
- With differing environment variables.
- With differing code-generation outputs.

Resulting binaries/containers can diverge. Hence we need a **provenance chain** from source to real artifacts.

### 21.2. A deployment evidence chain

~~~text
Repository + full commit ID
             |
             v
Build workflow (id, parameters, toolchain)
             |
             v
Dependency lock / resolved package digests
             |
             v
Build and test results
             |
             v
Immutable artifact digest
             |
             v
Signature/attestation (if in workflow)
             |
             v
Deployment event (environment/region/percent)
             |
             v
Runtime config + feature flag version
             |
             v
Request traces / incident metrics
~~~

During debugging, tracing backward from a **running pod/container** to its artifact digest and source commit beats guessing from `main` HEAD.

### 21.3. Artifact digests vs. tags

A container tag like:

~~~text
learning-api:2.4.1
~~~

can be repointed in registries if policy permits. **Content digests** derived from artifact bytes identify exact manifests per protocol.

Reproducible deployments record **digests** rather than trusting mutable tags alone.

### 21.4. Build reproducibility

**Reproducible builds** aim to recreate identical outputs under defined output rules given pinned sources and build environments.

Sources of drift:
- Embedded build timestamps.
- Build host paths.
- Random IDs.
- Unpinned dependencies.
- Non-deterministic file ordering.
- Compiler/linker flags and versions.
- Timezone/locale.
- Shifting network downloads.

Reproducibility aids verification, yet **does not prove source code is vulnerability-free**.

### 21.5. Source provenance and identity

A commit hash binds repository object contents under hash/format assumptions, yet **does not prove who approved it, who built it, or whether build runners were clean**.

Strengthen provenance with:
- Signed commits/tags per policy.
- Protected branches and required reviews.
- Hardened, controlled CI runners.
- Artifact signing and attestations.
- Dependency SBOMs.
- Audited release approvals.

Controls require **trust roots, key governance, and active verification**—not just a UI "Verified" badge.

### 21.6. Software Bill of Materials (SBOM)

An **SBOM** catalogs software components and dependencies in a defined scope/format, helping:
- Identify libraries inside an artifact.
- Trace affected versions when advisories drop.
- Track licensing and compliance.
- Correlate dependency shifts with incidents.

SBOMs may miss dynamic runtime downloads if pipelines omit them, so understand **record scope and completeness**.

### 21.7. Retain release provenance long enough

Months later, old CI logs or artifacts may expire. When recurring bugs return, missing build metadata blocks root-cause tracing.

Establish policies to:
- Retain release artifacts, digests, and SBOMs for required windows.
- Store CI build IDs and source mappings.
- Protect attestations against tampering/deletion.
- Back up and verify artifacts.
- Keep secrets out of logs.

**Long-lived Git history fails if artifact provenance expires in days.**

### 21.8. Provenance is not blind trust

Even with signatures, check:
- Who owns the signing key?
- Was it ever leaked or revoked?
- Who is authorized to sign?
- What payload does the signature cover?
- Is metadata guarded against replay/tampering?
- Are build policies enforced technically or only on paper?

Strong provenance rests on **end-to-end verification chains and consistent controls**, not a bare security label.

## 22. Source history differs from data, schema, and config history

### 22.1. Independent state lifecycles

A live system spans distinct versioned layers:

~~~text
Source commit:         C241
Container artifact:    digest D721
Database schema:       migration 042
Application config:    config revision 18
Feature flags:         cache_v2 enabled for cohort B
Data state:            completion records at time T
Queue protocol:        event schema version 3
Client application:    mobile 2.3.8
~~~

Even with an unchanged source commit, any sibling layer can shift. Production investigations need the **relevant state tuple**, not one hash.

### 22.2. Database migrations

Migrations can:
- Add columns/indexes.
- Backfill fields.
- Enforce unique constraints.
- Alter column types.
- Split or merge tables.

Version **migration scripts** in Git, while tracking **which migrations actually executed** per DB/environment.

Git history shows how migration files changed; **migration history tables/audits** show what each DB instance applied and whether it succeeded.

### 22.3. Schemas and data cannot roll back like text files

Suppose a migration transforms:

~~~text
Before:
  completedCount = 12

After:
  completedLessonIds = ["L01", ..., "L12"]
~~~

Once new records add L13/L14 and old code understands only counters, "`git revert` migration file" will not reconstruct clean counters everywhere. Design **data transition and compatibility plans**, noting irreversible information loss where applicable.

### 22.4. Data lineage

**Data lineage** tracks how derived data arises from sources and transformations:

~~~text
Completion events
      |
      | deduplicate by (studentId, lessonId)
      v
Canonical completion records
      |
      | aggregate by course
      v
Progress summary
      |
      | cache with version + TTL
      v
Student dashboard
~~~

If summaries go wrong, Git identifies the aggregation algorithm version, yet you also need:
- Actual input events.
- Schema versions.
- Job/queue watermarks.
- Deduplication rules.
- Cache/version states.
- Execution/reprocessing timings.

**Data lineage and source history complement one another.**

### 22.5. Event sourcing and audit logs

An **event-sourced** system stores business events to reconstruct state, e.g.:
- `StudentEnrolled`.
- `LessonCompleted`.
- `CertificateIssued`.

Yet event sourcing does not automatically mean:
- Every event is valid.
- Zero duplicates exist.
- Events can replay endlessly unchanged.
- Data never needs deletion per privacy policy.
- Read models update instantaneously.

Define event schemas/versions, idempotency, ordering, retention, permissions, and reconciliation. Git never replaces event stores, nor do event stores replace source history.

### 22.6. Auditing is more than logging

Audit trails for permission or grade changes require:
- Who acted and via which authentication method.
- Target resource.
- Before/after states per policy.
- Timestamp and request ID.
- Accepted/denied outcome.
- Tamper-resistant storage and strict access controls.

Local text logs can rotate away or be altered by privileged accounts. Real auditing needs **protection, retention, and verification policies**, not just `logger.info`.

### 22.7. Configuration as Code and its limits

Infrastructure as Code (IaC) and Git-stored configs enable reviews and diffs. Still:
- Secrets live in secret managers.
- Dynamic flags flip via dashboards.
- Runtime parameters inject at deploy time.
- Network/IAM policies may be edited outside pipelines.
- External services store config remotely.

Unless production enforces one authoritative config source, IaC commits may diverge from live reality. Add **drift detection and change audits**.

### 22.8. Clocks, versions, and event ordering

A record timestamped near a bug may misrepresent causal order due to clock skew, queue delays, or replays. For tracing:
- Use event IDs and aggregate versions.
- Attach causal/correlation IDs.
- Separate ingest time from event time where needed.
- Understand stream offsets/watermarks.
- Never trust bare timestamps alone for distributed causal order.

This bridges **repository change history** and **distributed timeline consistency**.

### 22.9. Trace IDs and request IDs

An API call traverses:

~~~text
Browser
  -> Gateway
    -> Progress API
      -> Database
      -> Queue
        -> Aggregation worker
          -> Cache
~~~

Shared **trace/request IDs** link logs across hops. Caveats:
- Async events may execute long after the HTTP request finishes.
- Propagate and validate correlation IDs properly.
- Never use trace IDs as authorization tokens.
- Redact sensitive fields and enforce log retention.

Trace IDs connect clues—they **never prove the bug started in whichever service appeared first in the trace**.

## 23. Dependencies, environments, and version reproducibility

### 23.1. Git versions source, not external dependencies

Suppose a repo holds:

~~~text
requirements.txt:
  some-library>=1.0
~~~

Installs a month apart can resolve different library versions depending on registries and resolvers, making identical commits behave differently.

Hence projects need **dependency versioning and lockfiles** matching their tools.

### 23.2. How lockfiles help

Lockfiles capture:
- Resolved dependency versions.
- Transitive dependency graphs.
- Package sources/registries.
- Integrity checksums where supported.

They improve repeatability over bare range constraints, yet still depend on:
- Platform/CPU architecture.
- Runtime/toolchain version.
- Registry availability.
- Native system libraries.
- Install-time scripts.
- Package manager behavior/version.

**Lockfiles alone do not guarantee bit-for-bit reproducible builds.**

### 23.3. Containers are versioned artifacts too

Dockerfiles live in Git, yet `FROM` mutable tags or unpinned package downloads cause builds to drift over time.

Prefer:
- Pinned base-image digests where policy calls for it.
- Locked dependencies.
- Recorded build toolchains.
- Minimized unpinned network fetches.
- Testing the exact image destined for deployment.
- Recording image digests in deployment logs.

### 23.4. Same commit, different test outcomes

Commit `C` passes on a laptop yet fails in CI:
- Differing runtime version?
- Locale/timezone?
- Filesystem case sensitivity?
- Line endings?
- Parallelism/scheduling?
- Database driver?
- Transitive dependency?
- Unseeded randomness?
- External API behavior?

Build an **environment matrix** and gather facts rather than blaming Git for "losing code."

### 23.5. Data fixtures and seeds

If progress tests rely on:
- Learner `U42`.
- Course `C7`.
- Lessons `L01..L20`.
- Completion events.
- Feature flags.

Generate fixtures via versioned scripts or definitions with **explicit expected outputs**. Never copy raw production dumps holding real personal data onto laptops just to reproduce quickly.

### 23.6. Build caches as sources of divergence

CI caches packages or compiled outputs for speed. If cache keys omit crucial inputs, builds reuse stale artifacts.

For elusive issues, run a **controlled clean build** and compare artifact digests and cache metadata. Do not treat clean builds as the permanent fix; repair cache keys and invalidation.

### 23.7. Reproducible tests for environment bugs

Tests calling live clocks:

~~~python
def is_expired(expires_at):
    return current_time() > expires_at
~~~

flake near boundaries. Inject clocks instead:

~~~python
def is_expired(expires_at, now):
    return now > expires_at
~~~

Fixed `now` values verify exact boundaries deterministically. Apply the same principle to randomness, networks, and filesystems: **isolate unstable dependencies to build repeatable experiments**.

### 23.8. Software supply chain and dependency updates

A minor dependency bump can:
- Patch a security flaw.
- Change APIs/behavior.
- Pull new transitive packages.
- Grow binary sizes.
- Introduce compatibility regressions.

Inspect lockfile diffs, changelogs, security advisories, and tests. **Historical root-cause checks must inspect dependency shifts**, not just files under `src/`.

## 24. Security and version-history governance

### 24.1. Git keeps history: committed secrets linger across clones

If someone commits an API token, deleting it in the next commit **never purges older copies** from Git history. Old commits stay reachable via tags, branches, PR refs, and teammates' clones.

Proper response:
1. **Revoke/rotate the secret** at the issuing authority.
2. Audit exposure scope and access logs.
3. Add secret scanning to prevent recurrence.
4. Coordinate history rewriting/purging where warranted.
5. Check caches, mirrors, and CI logs.
6. Log the incident without pasting the secret into reports.

History rewrites **never substitute for revocation**, since you cannot guarantee every external clone purged the secret.

### 24.2. `.gitignore` does not erase committed history

Adding `.env` to `.gitignore` keeps Git from tracking new untracked files matching the pattern, yet:
- Already-tracked `.env` files stay tracked until removed from the index.
- Prior contents remain in commit history.
- Copies may persist in CI logs and artifacts.
- Exposed secrets still demand rotation.

Secret protection requires **proper storage, issuance, revocation, and access controls**, not `.gitignore` alone.

### 24.3. Least privilege for repositories

Repositories hold valuable business logic and infra manifests. Enforce appropriate access:
- Readers need not push.
- Feature contributors cannot push directly to `main`.
- Production/release edits require reviews.
- CI tokens hold minimal scopes.
- Branch protection and release-tag rules are enforced.
- Access and approval logs are retained per policy.

**Git lets anyone craft local objects, while server permissions govern who updates shared refs.**

### 24.4. Signed commits, tags, and signature verification

Signing commits and tags helps verify an object was signed by a given key. Still:
- Keys require lifecycle management and owner verification.
- Signatures never prove code logic is right.
- Compromised keys can forge signatures.
- Reviews, CI, and authorization remain essential.
- Receiving systems must actively verify signatures against trust policies.

Hosting platforms' "Verified" badges reflect **that platform's verification policy**, not proof of source safety.

### 24.5. Dependency confusion and package sources

Fetching packages from uncontrolled registries can let dependency names resolve to unintended artifacts. Safeguards:
- Declare registries/sources explicitly.
- Pin versions and integrity hashes.
- Use private registry mirrors/policies where suitable.
- Restrict build-script permissions.
- Monitor dependency updates and provenance.

Git records declared inputs, yet **does not automatically control external network downloads**.

### 24.6. Licenses and origin attribution

When reusing external code:
- Check licenses and distribution terms.
- Preserve required attribution.
- Never strip author history to hide origins.
- Verify usage rights for snippets and binaries.
- Track dependency licenses via SBOMs.

Origin traceability supports **governance, security, and compliance**, not just debugging.

### 24.7. Personal data in commit metadata

Author names and emails in Git metadata can constitute personal data. Organizations need clear policies on:
- Commit email addresses.
- Repository access.
- Retention and exports.
- External repository transfers.
- Quoting logs in reports.
- Applicable legal/HR obligations.

Avoid pasting raw `git log` dumps with personal emails into public reports unnecessarily.

### 24.8. Supply-chain incidents need not touch the main repo

A tampered dependency or compromised build runner can produce poisoned artifacts without modifying any source commit. Root causes may reside in:
- Published packages.
- Registries.
- Build environments.
- Artifact signing/verification.
- CI secret scopes.
- Deployment credentials.

That is why **artifact provenance and pipeline hardening** must accompany Git history.

### 24.9. Force-pushing breaks traceability

Rewriting primary branches causes:
- Shifted refs.
- Divergent PR refs and local clones.
- Deployed commits vanishing from `main` history.
- Investigators losing links from artifacts to source.

Protect `main`/release tags and retain immutable artifact references so **history cannot be rewritten retroactively post-deployment**.

### 24.10. Repository security is defense in depth

A minimal baseline combines:
- Branch protection.
- Required reviews/checks.
- Secret scanning.
- Dependency scanning.
- Least-privilege CI tokens.
- Signed release artifacts.
- Backups/retention.
- Audits and incident response.
- Reproducible builds/tracing.

**No single control secures the entire development pipeline alone.**

## 25. A traceable team workflow

### 25.1. Where does a new requirement go?

Example requirement:

> "When a learner completes a lesson, the system must display updated progress immediately in the same session, even if the user clicks again."

The team produces:
1. Requirement/issue with crisp acceptance criteria.
2. API/consistency design and unique constraints.
3. Working branch.
4. Tests failing on legacy code.
5. Code/migration changes.
6. PR with test evidence.
7. CI checks and review.
8. Merge and release.
9. Canary and monitoring.
10. Bidirectional links from issue to artifact and deploy.

This chain later answers **not just which lines changed**, but **why, how verified, and when shipped**.

### 25.2. Testable acceptance criteria

Avoid vague statements like:
~~~text
Progress should work better.
~~~

Prefer:

~~~text
Given learner U42 has completed L01..L12
When U42 submits completion for L13 twice with same intention
Then exactly one completion for (U42,L13) exists
And the read-after-write progress summary for U42 returns 13
And cross-user progress remains inaccessible
~~~

Given/When/Then prose is not itself an executable language, yet converts requirements into **verifiable behavior**.

### 25.3. Small, independent changes with migration strategy

A clean sequence:
- Commit A: add unique constraint and tests.
- Commit B: deduplicate completion writes.
- Commit C: versioned progress summary.
- Commit D: UI handles pending/read-your-writes.

Every commit—or at least every merge candidate—must stay buildable and deploy-safe. If unique constraints need data backfill first, never enforce constraints before cleaning legacy duplicates.

### 25.4. Keep fixes isolated from unrelated churn

A retry hotfix should never bundle:
- Unnecessary mass dependency upgrades.
- Fresh UI redesigns.
- Renaming 50 packages.
- Resolving unrelated formatter warnings.
- Adding course recommendation features.

Large changesets are not inherently wrong, yet **broad scope multiplies hypotheses during regressions**.

### 25.5. Ownership and multi-discipline review

Changes may require sign-off from owners of:
- API contracts.
- Database migrations.
- Security/authorization.
- Operational rollouts.
- User/domain behavior.

A primary code owner routes reviews, yet **multiple specialties often must concur**.

### 25.6. Feature flags decouple code deployment from activation

Code can deploy dark before activation:
~~~text
Code release: v2.4.1 deployed
Flag: progress_cache_v2 = off

Later:
Flag: progress_cache_v2 = on for 5% learners
~~~

If errors surface only after toggling the flag, code commit timestamps mislead. Keep **versioned flag audits and cohort mappings**. Flags never replace data/schema rollback plans.

### 25.7. Traceability must survive history policies

If teams squash, rebase, or force-push:
- PR IDs must remain linked to resulting commits.
- CI must verify exact merge candidates.
- Release tags/manifests must store artifact IDs.
- Incident tools must resolve deployed builds even after `main` moves on.

Teams need not ban squashing or rebasing outright—just **preserve the evidence chain the organization actually requires**.

### 25.8. Postmortems feed back into process

If an incident exposes missing read-after-write tests:
- Add contract tests to CI.
- Add mandatory cache-change checklists.
- Monitor lag metrics.
- Track rollout indicators.
- File owned remediation tickets with deadlines.
- Track fixes to completion rather than filing and forgetting.

Postmortem value lies in **learning and lowering systemic risk**, not archiving incident narratives.

## 26. End-to-end case study: miscounted progress after a release

### 26.1. Hypothetical setup

A platform includes:
- Progress API.
- Database with `lesson_completions` table.
- Per-student/course summary cache.
- Background worker consuming `CompletionRecorded` events.
- Frontend displaying `completedCount`.

Learner `U42` completes `L13`. The API returns success, yet the page still shows `12/20`.

### 26.2. Relevant change history

Hypothetical history:

~~~text
C100  feat(progress): initial completion endpoint
C101  test(progress): initial happy path
C102  refactor(progress): introduce summary repository
C103  feat(cache): add progress summary caching
C104  feat(event): invalidate summary after completion
C105  feat(queue): process invalidation asynchronously
C106  fix(progress): handle duplicate completion requests
~~~

Commit IDs are **illustrative milestones**, not a real repository. Remember: production might run `C105` even though `main` sits at `C106`.

### 26.3. Step 1 — Identify the running artifact

From deployment records:
- Region A runs image digest `D105` built from `C105`.
- Region B runs `D104`.
- Feature flag `async_invalidation` is on in Region A.
- Migration `progress_cache_schema_v2` has run.

Crucial finding: behind the same API endpoint, **two regions run different versions** mid-rollout.

### 26.4. Step 2 — Isolate differences

Controlled checks:
- Same test input, `POST` then `GET` in Region B: progress updates immediately.
- In Region A: immediate `GET` returns stale count; updates after ~30 seconds.
- Authoritative DB read post-`POST`: `L13` completion exists once cleanly.
- Region A queue lag spiked simultaneously.

These facts strengthen **summary cache/invalidation lag** and weaken DB-write failure—yet require deeper confirmation.

### 26.5. Step 3 — Inspect the diff between builds

~~~bash
git diff C104 C105 -- src/progress/
git show C105
~~~

Suppose `C105` moved invalidation from synchronous calls onto a queue:

~~~text
Before:
  commit_completion()
  invalidate_progress_cache()

After:
  commit_completion()
  enqueue_cache_invalidation()
~~~

That shift threatens **read-your-writes**, though we must still check worker throughput and cache version checks.

### 26.6. Step 4 — Inspect contracts and event workers

Published API contract:
- After `HTTP 200`, `GET` progress in the same session must reflect the new completion.
- Admin dashboards may be eventually consistent.

Queue worker inspection:
- Some v2 events were rejected by older consumers.
- Dead-letter queue grew.
- Cache lacked version guards.
- Region A `GET` served stale cached values.

This chain plausibly explains the observed symptom.

### 26.7. Step 5 — Controlled reproduction

In staging:
1. Load `U42`/`C7`/`L13` fixtures.
2. Run `C104`: read-after-write passes.
3. Run `C105` with `async_invalidation=on`, intentionally delaying workers.
4. Immediate read fails.
5. Let workers catch up; read after 30 s passes.
6. Re-test with a version-guard fix; immediate read passes per contract.

Verify tests assert **commit response, cache version, and DB state**—not merely HTTP status.

### 26.8. Step 6 — Bisect if the commit window was unclear

Without knowing `C105` beforehand:
- Pick `C104` as `good` and `C106` (or a verified failing commit) as `bad` **after confirming behavior**.
- Bisect using the regression test.
- Mark `skip` where migrations block running an intermediate commit.
- Once bisect isolates `C105`, inspect the patch and underlying mechanism.

**Bisect only locates where a predicate flips**; it never explains queue backlogs or overlooked contracts by itself.

### 26.9. Step 7 — Mitigate impact

Options to weigh:
- Disable `async_invalidation` flag if legacy sync path stays compatible.
- Route `GET` progress to an up-to-date source per contract.
- Add cache version checks with fallback.
- Fix consumers for the event schema.
- Drain/limit queue backlogs.
- Roll forward a hotfix or roll back artifacts if schema-compatible.

Evaluate **DB migration risks, traffic, and persisted data** before acting. Flushing caches alone offers only temporary relief if invalidations keep failing.

### 26.10. Step 8 — Fix and regression tests

Hypothetical fix:
- Write path returns post-commit progress version.
- Same-session `GET` requires version >= written value; if cache lags, fall back to authoritative source or return pending state per contract.
- Event consumers handle versions compatibly and idempotently.
- Add queue/projection lag alerts.

Tests:
- Same-session read-after-write.
- Duplicate completion retries.
- Delayed/out-of-order queue events.
- Cache misses and staleness.
- Cross-tenant authorization.
- Schema/migration compatibility across two API versions.

### 26.11. Step 9 — Trace release and rollback

Hotfix merges via PR, CI verifies the merge candidate, builds digest `D107`, canaries in A, then rolls out broadly. Deployment records link:
- Issue.
- PR.
- Fix commit.
- Release tag.
- Image digest.
- Feature flag revision.
- Migration status.
- Monitoring metrics.

If the bug returns months later, teams trace straight **from pod metrics/traces back to exact source and rationale**.

### 26.12. Step 10 — Blameless postmortem

Sample summary:

~~~text
Impact:
  Roughly 8% of progress GETs during Region A canary
  returned stale summaries after successful completions.

Trigger:
  async_invalidation enabled for cohort A.

Mechanism:
  Consumers dropped certain new schema events;
  read path lacked cache version checks.

Contributing factors:
  Contract tests checked read-after-write only with instant workers.
  Queue lag alerts were unconfigured.
  Canary cohort carried more complex data than staging.

Remediation:
  Version-aware reads; consumer compatibility;
  delayed-event regression tests; queue lag alerts;
  rollout guardrails and documented consistency SLOs.

Verification:
  Reproducer failed pre-fix, passed post-fix;
  p95 and stale-read metrics returned inside targets.
~~~

Numbers are hypothetical examples, not a real incident report. Structure focuses on **mechanism, evidence, and systemic fixes**.

### 26.13. Key takeaways from the case study

- Git diffs pinpoint **code edits**.
- CI/tests verify **behavior in controlled settings**.
- Deployment/audit logs show **what actually ran and when**.
- Logs/metrics reveal **runtime mechanics**.
- DB/queue/cache state reveals **what data was actually read/written**.
- Postmortems weave evidence into **testable causal explanations**.

The best conclusion is not "commit C105 broke it," but **"moving invalidation async broke the read-your-writes contract because consumer lag went unhandled and reads lacked version checks."**

## 27. Common misconceptions

| Misconception | Why it is wrong or incomplete | Accurate understanding |
| --- | --- | --- |
| "Git is just a code backup tool" | Git structures history and collaboration | Leverage commit DAG, diffs, reviews, refs |
| "Git saves every editor keystroke" | Only explicitly committed/stashed edits enter | History excludes unrecorded actions |
| "Working tree and index always match" | Files can be edited without staging | Check `status`, `diff`, and `diff --staged` |
| "`git commit` grabs all modified files" | Commits snapshot the index | Stage selectively |
| "Untracked files show in `git diff`" | Diff normally inspects tracked content | Check `git status` and add intentionally |
| "Each commit copies the whole directory on disk" | Git uses objects and tree pointers | Separate logical model from pack storage |
| "Git stores only patches" | Commits point to tree snapshots | Understand snapshots and content addressing |
| "Hashes prove who wrote the code" | Hashes identify content, not authorship | Pair with signatures, provenance, reviews |
| "Git uses SHA-1 forever" | SHA-256 object formats are supported | Check repository config |
| "Branches are separate folders" | Branches are refs pointing to commits | Graph-based branching |
| "Tags and branches are identical" | Tags mark releases; branches advance on commit | Apply proper ref policies |
| "`HEAD` always names a branch" | Detached `HEAD` points directly to a commit | Distinguish direct vs. symbolic refs |
| "Every clone holds full history" | Shallow and partial clones omit history | Verify history depth |
| "Remote-tracking refs are live server views" | Reflects last fetch only | Fetch/verify before acting |
| "`git pull` only downloads files" | Fetches and merges/rebases | Understand integration strategy |
| "Successful push means released" | Merge, push, and deploy are separate events | Track deployment mappings |
| "Conflict-free merge means bug-free" | Semantic conflicts still happen | Run integration tests |
| "Merges always create merge commits" | Fast-forwards move refs directly | Know topology and repo policy |
| "Rebase keeps commit IDs" | Replaying mints new commit IDs | Avoid rewriting shared history casually |
| "Squash keeps full branch topology on `main`" | Collapses into one new commit | Preserve PR/source commit links |
| "Cherry-pick moves the original commit" | Creates a new commit on target branch | Track source commit links |
| "Amend edits the old commit in place" | Replaces it with a new commit | Careful with published commits |
| "`--force-with-lease` is 100% foolproof" | Relies on local ref state and fetch timing | Coordinate and protect shared refs |
| "Clearing markers guarantees right logic" | Text merges can break semantics | Test and review merged code |
| "Formatting commits with huge diffs caused the bug" | Line count ≠ causal impact | Inspect semantics and dependencies |
| "Newest commit caused newest bug" | Configs, data, deploys, flags shift too | Build timelines and reproduce |
| "Commit timestamp equals deploy time" | Builds, canaries, and flags lag commits | Log artifact and deployment events |
| "`git blame` identifies who is guilty" | Lines move/reformat; triggers live elsewhere | Blame is a clue, never a verdict |
| "Blaming `main` HEAD explains old releases" | Deployed versions differ | Blame the exact deployed commit |
| "`git bisect` always finds root cause" | Finds where a predicate flips under assumptions | Analyze mechanism afterward |
| "Bisect works with flaky tests" | Random failures misclassify commits | Stabilize predicates, repeat/skip |
| "Every old commit still builds today" | Old dependencies/toolchains vanish | Use reproducible environments or `skip` |
| "Bisect good/bad covers overall quality" | Predicates test one specific behavior | Define crisp predicates |
| "Every bug comes from one bad commit" | Latent bugs meet config/traffic shifts | Investigate multiple conditions |
| "`git revert` deletes the original commit" | Creates a new inverting commit | Preserves audit trails |
| "`git reset --hard` just cleans branches" | Discards uncommitted tracked changes | Check scope and back up first |
| "`restore --staged` equals plain `restore`" | One edits index, the other edits working tree | Confirm target before running |
| "Reflog is permanent backup" | Local, expires, subject to GC | Bounded recovery aid only |
| "Stash is long-term task storage" | Conflicts, forgotten, expires | Prefer intentional branches/commits |
| "Code rollback reverts all DB changes" | Data/migrations may stay incompatible | Plan compatibility and data recovery |
| "Tag names guarantee immutable artifacts" | Mutable tags can move if allowed | Store digests and protect refs |
| "1 commit = 1 release = 1 deployment" | Multiple builds, configs, and flags exist | Map across every layer |
| "SemVer patch means zero migrations" | Compatibility spans multiple contracts | Separate API/schema/data/deploy |
| "SemVer is three arbitrary numbers" | Governed by public API contracts | Apply major/minor/patch rules |
| "Green CI proves zero bugs" | Test suites have finite coverage | Combine reviews, observability, canaries |
| "PR diffs hold all design rationale" | Reviews, ADRs, issues live outside Git | Maintain links and retention |
| "Lockfiles make all builds identical" | Toolchains, OS, sources, timestamps vary | Build holistic reproducibility policies |
| "Image tags identify unique artifacts" | Tags can repoint | Record immutable digests |
| "Commit hashes ensure secure supply chains" | Runners or dependencies may be compromised | Provenance, signing, CI isolation |
| "`.gitignore` removes committed secrets" | History and clones retain them | Revoke/rotate and scrub history |
| "Rewriting Git history revokes leaked secrets" | Copied clones may still hold them | Rotate secrets at source authorities |
| "Replicas count as backups" | Accidental deletes replicate too | Maintain backups and test restores |
| "Git history tracks DB transaction history" | Separate state lifecycles | Keep migration/audit/event logs |
| "Log timestamps guarantee causal order" | Clock skew, queue delays, replays | Use request IDs and versions |
| "Time correlation proves causation" | Concurrent shifts occur | Use controlled tests and falsification |
| "Restart fixed it, so RAM caused it" | Restarts clear caches, pools, routing | Gather deeper evidence |
| "Service recovered so skip postmortem" | Latent causes and detection gaps remain | Fix mechanisms and guardrails |
| "Root cause is always the coder" | Failures emerge from systemic conditions | Blameless, evidence-based RCA |
| "Every incident ends with one certain cause" | Missing logs/artifacts limit certainty | State confidence levels honestly |

### 27.1. Reading "saved," "released," and "deployed" accurately

These three statements are not equivalent:

~~~text
Commit created locally.
Commit merged to main.
Artifact containing commit deployed to production.
~~~

Even the last requires checking **region, cohort, feature flags, and config**. Confusing these states causes countless debugging detours.

### 27.2. Never treat history as one-way proof

A suspect commit yields only a hypothesis. Require:
- Before/after tests.
- Known environment.
- Input data.
- Deployed artifact ID.
- Ruling out alternative causes.
- Documenting remaining unknowns.

**Technical root-cause analysis is hypothesis testing, not a race to find the fastest hash.**

## 28. Change-tracing and incident-investigation checklist

### 28.1. Before editing code

- [ ] Recorded symptom, impact, and reproduction conditions?
- [ ] Identified running release, artifact digest, and source commit?
- [ ] Checked working tree before running Git commands?
- [ ] Verified current status, refs, and branch?
- [ ] Separated data, API, cache, DB, network, and config failure modes?
- [ ] Captured request/trace IDs correlating with logs?
- [ ] Scoped affected data, tenants, and versions?
- [ ] Avoided unnecessary real personal data in tests?

### 28.2. Inspecting history

- [ ] Used `log`/`diff` to inspect true change scope?
- [ ] Searched by path, message, or pickaxe against hypotheses?
- [ ] Checked merge bases and branch topology?
- [ ] Reviewed related PRs, ADRs, issues, and tests?
- [ ] Inspected dependency/lockfile and config edits?
- [ ] Ran `blame` against the exact deployed commit when needed?
- [ ] Accounted for squashes, rebases, or cherry-picks altering commit IDs?
- [ ] Verified clone depth is sufficient, not a truncated shallow clone?

### 28.3. Building reproducers

- [ ] Verified good and bad baselines?
- [ ] Crisp pass/fail predicate?
- [ ] Reproducible test data and environment?
- [ ] Locked dependencies/runtime and controlled clocks/randomness?
- [ ] Test fails on buggy build and passes on fix?
- [ ] Repeated flaky runs and recorded probability?
- [ ] Covered relevant transaction/concurrency cases?
- [ ] Distinguished old build failures from the target bug?

### 28.4. Bisecting and history operations

- [ ] Working tree clean or unsaved work backed up?
- [ ] Confirmed `bad` and `good` commits?
- [ ] Clear on `revert`/`reset`/`restore`/`rebase` differences?
- [ ] Avoided rewriting shared branches?
- [ ] Ran `git bisect reset` after finishing?
- [ ] Used `skip` for untestable intermediate commits?
- [ ] Recorded suspect commits with evidence rather than jumping to conclusions?
- [ ] Avoided out-of-process force-pushes?

### 28.5. Mitigating production impact

- [ ] Evaluated binary rollback compatibility with DB/schemas?
- [ ] Safe feature flags, canaries, or traffic routing available?
- [ ] Checked retry risks for duplicates or data loss?
- [ ] Verified permissions and privacy post-mitigation?
- [ ] Backups and recovery ready if migrations broke?
- [ ] Metrics confirm symptom dropped?
- [ ] Assessed need for data cleanup/reconciliation?
- [ ] Executed severity-appropriate communications?

### 28.6. Shipping the fix

- [ ] Regression tests added?
- [ ] PR explains mechanism and trade-offs?
- [ ] Required CI/reviews ran on exact candidate?
- [ ] Recorded source commit, build ID, and artifact digest?
- [ ] Added user-facing changelog/release notes?
- [ ] Migration, compatibility, and rollback plans documented?
- [ ] Alerts and dashboards added for the failure mechanism?
- [ ] Release/approval audits completed per org policy?

### 28.7. Writing postmortems

- [ ] Separated symptom, trigger, direct mechanism, and systemic causes?
- [ ] Timeline states sources and timezones clearly?
- [ ] Listed ruled-out hypotheses?
- [ ] Stated remaining uncertainties?
- [ ] Avoided blaming individuals without systemic context?
- [ ] Action items carry owners, success criteria, and priorities?
- [ ] Reviewed test, rollout, and monitoring gaps?
- [ ] Set appropriate retention for logs and artifact evidence?

### 28.8. Simple decision workflow

~~~text
New regression observed?
        |
        v
Identify artifact/env and symptom
        |
        v
Reliable reproducer test exists?
     /              \
   Yes               No
    |                 |
    v                 v
Pick good/bad     Gather logs,
baselines         data, configs,
    |             build reproducer
    v                 |
Inspect diff/log      |
& bisect if apt       |
    |                 |
    +--------+--------+
             |
             v
    Verify mechanism via controls
             |
             v
    Mitigate/rollback/roll-forward
             |
             v
    Regression tests + provenance
             |
             v
    Postmortem & prevent recurrence
~~~

Investigations frequently loop back to gather more evidence. **Bisect is optional** when metrics or logs already pinpoint the cause.

## 29. Practice exercises and guided answers

### Exercise 1 — Git's three areas

You edit `src/progress.py`, run `git add src/progress.py`, then add one more line without running `git add` again. If you commit now, what gets saved?

**Answer:** `git commit` snapshots the **index/staging area**. Edits from the first `git add` enter the commit, while the newer unstaged line stays in the working tree **outside the commit**. Use `git diff` for unstaged edits and `git diff --staged` for staged edits.

### Exercise 2 — Untracked files

You create `tests/test_retry.py`, yet `git diff` omits it. Was the file lost?

**Answer:** Not necessarily. New **untracked** files appear in `git status`, not in `git diff` between tracked working-tree files and the index. Check `git status` and `git add` only if it belongs in the commit. Never run `reset --hard` or delete files just because `diff` looks empty.

### Exercise 3 — Finding when an identifier entered

You need the commit that introduced `completedCount`. Which commands make good starting points?

**Answer:** Try:

~~~bash
git log -S"completedCount" --oneline
git log -p -- src/progress.py
~~~

`-S` finds commits changing the occurrence count of that string per Git rules; inspect resulting patches/PRs. If edits modified expressions while keeping occurrence counts unchanged, try `-G` or path logs.

### Exercise 4 — Branches and the commit DAG

Given:

~~~text
A --- B --- C           main
       \
        D --- E         feature
~~~

Identify the nearest merge base of `main` and `feature`, and how many parents a normal merge commit has when merging `E` into `C`.

**Answer:** Merge base is **`B`**; a standard merge commit `M` has **two parents** pointing to `C` and `E`. (Fast-forward happens only if `main` has not diverged from `B`; since both advanced here, a regular merge is needed.)

### Exercise 5 — Fast-forward

`main` sits at `A—B`, and `feature` sits at `A—B—C—D`. Since `main` has no other edits, can `main` fast-forward to `D`?

**Answer:** Yes, because `D` descends from `B` and if repo policy/flags allow fast-forwards. `main` simply moves to `D` without a merge commit. Neither `C` nor `D` is lost—both remain in `main` history.

### Exercise 6 — Conflict-free merge means zero bugs?

Two branches edit separate files. Git auto-merges cleanly. Can CI and reviews be skipped?

**Answer:** No. **Semantic conflicts** can still lurk: branch A changed an API while branch B calls the old signature. Clean text merges prove only snapshot combination; run integration tests and behavioral reviews.

### Exercise 7 — Does rebase change commit IDs?

`feature` has `E`/`F` off `B`. `main` moved to `D`. Rebasing `feature` onto `D` yields `E'`/`F'`. Do `E`/`F` and `E'`/`F'` share identical commit IDs?

**Answer:** Usually **no**, because parent links and commit objects change. `E'`/`F'` are brand-new commits. On shared branches, rewriting history causes divergence; coordinate and avoid casual force-pushes.

### Exercise 8 — Cherry-picking a hotfix

Fix `H` on `main` must reach `release/2.4` without pulling newer `main` features. What operation fits and what needs checking?

**Answer:** **`git cherry-pick H`** applies `H`'s patch as a new commit on the release branch. Check `H`'s dependencies, conflicts, release-branch tests, schema compatibility, and keep PR/source commit links. Never assume the commit ID stays unchanged.

### Exercise 9 — One commit with too many goals

A PR simultaneously fixes progress counting, redesigns login UI, and bumps 30 dependencies. Why is tracing harder later?

**Answer:** When regressions occur, mixing unrelated mechanisms complicates diffs, reviews, and bisects. Split independent work into focused changesets with matching tests—**without leaving broken intermediate states** just to shrink diff sizes.

### Exercise 10 — Diff vs. log range

Someone claims `git log A..B` and `git diff A B` always convey identical information. Correct?

**Answer:** No. Log ranges list **commits reachable from `B` but not `A`**, whereas diffs compare **content between two snapshots**. Merges and reverts mean commit lists and net content diffs do not map one-to-one.

### Exercise 11 — Commit timestamps

Commit `C` was created Monday. A bug surfaces Thursday afternoon. Can we conclude the bug started existing Monday?

**Answer:** No. Code may not have built/deployed until Thursday; flags or migrations may have toggled later; runtime data may have shifted. Check **artifact digests, deploy/flag/audit timelines**, and repro conditions.

### Exercise 12 — Does `git blame` assign fault?

Blame attributes an `if` line to Developer A, yet the bug surfaced only after B enabled a feature flag. Who caused it?

**Answer:** Neither fact alone answers causation. Identify the **technical mechanism**: how the `if` behaved under the flag, prior specs/tests, and contributing conditions. Blame is a historical pointer, not personal guilt.

### Exercise 13 — Counting bisect steps

An ideal linear history has 128 candidate commits, deterministic testing, and monotonic good/bad behavior. Roughly how many halving steps does binary search need in the ideal case?

**Answer:** Since \(128=2^7\), roughly **7 halving checks** narrow 128 candidates to 1 in the ideal model, plus baseline endpoint checks per workflow. Real `git bisect` on merge DAGs with skips may vary.

### Exercise 14 — Flaky tests

A bug test fails 20% of runs on unchanged code. Should one failure mark a commit `bad`?

**Answer:** No, if reliable bisect results matter. Stabilize environments, run repeated trials, log runs, or `skip` uncertain commits. **Bisecting noisy predicates misidentifies commits.**

### Exercise 15 — Untested "good" baselines

A team picks an early-month commit as `good` because no bug tickets existed then, without running the reproducer on it. Risk?

**Answer:** That commit may **already carry the bug**, merely untriggered by data or traffic yet. Always execute the regression predicate on `good` candidates. "Zero tickets" is not passing test proof.

### Exercise 16 — Revert vs. reset?

Commit `H` merged into `main` and teammates fetched it. The team wants to undo `H` while keeping an audit trail. Which option fits?

**Answer:** **`git revert H`** beats rewriting shared history via reset/force-push because it adds a new inverting commit preserving history. Check conflicts, dependent edits, and external side effects; reverting code **never rolls back databases automatically**.

### Exercise 17 — Losing uncommitted edits

A developer prepares to run `git reset --hard HEAD` to "clean up" while `progress.py` holds two hours of uncommitted work. What can happen?

**Answer:** `--hard` can **wipe uncommitted tracked changes** in working tree/index to match the target. Inspect `git status`/`diff` and commit, stash, or back up intentionally first. Never trust reflog to rescue uncommitted edits.

### Exercise 18 — Unstaging without losing work

You accidentally `git add` a local config file and want to unstage it while keeping working-tree edits. What command fits?

**Answer:** Use:

~~~bash
git restore --staged -- path/to/config
~~~

It resets the index entry while preserving the working tree. Inspect `git status` afterward and verify no secrets were committed earlier in history.

### Exercise 19 — Reflog and orphaned commits

You reset a branch past a recent local commit, and `git log` no longer shows it. Can it be recovered?

**Answer:** Check **`git reflog`** for the prior `HEAD`/ref entry and point a branch/ref back to that commit if intact. Note local reflogs expire and garbage collection eventually prunes unreachable objects; recovery is not guaranteed forever.

### Exercise 20 — Rollback after migrations

A release switched `completedCount` to `completedLessonIds` and wrote rows under the new schema. Deploying old binaries alone to roll back causes what issue?

**Answer:** Older binaries **may fail to read or write the new schema/data**. Check expand–migrate–contract compatibility, backups, data transitions/roll-forward plans, and tests. Rolling back source artifacts never reverts migrations or data.

### Exercise 21 — SemVer

A library exposes a stable public API at `v2.4.1`. The next release adds a backward-compatible public function without breaking old contracts. Under SemVer, which segment increments?

**Answer:** Normally **MINOR**, becoming `v2.5.0` (absent other changes). Backward-compatible bug fixes bump `PATCH`; breaking public API changes bump `MAJOR`. Versioning follows **public contracts**, not diff line counts.

### Exercise 22 — Tags vs. artifact digests

Tag `v2.4.1` points to commit `C`, yet two images built from `C` carry distinct digests `D1` and `D2`. When debugging a live pod, is knowing the tag sufficient?

**Answer:** No. Identify the **exact deployed artifact digest**, build ID, toolchain, dependencies, and config. Identical source commits do not guarantee identical binaries if build inputs vary. Protect mutable tags on remotes.

### Exercise 23 — `.gitignore` and secrets

A developer accidentally commits a token, adds `.env` to `.gitignore`, and deletes the token in the next commit. Is the token safe?

**Answer:** No. The secret persists in older commits, clones, CI logs, and artifacts. **Revoke/rotate the token**, audit access, enforce secret scanning, and consider history purging per process. Deleting from `HEAD` never revokes exposed credentials.

### Exercise 24 — Green CI yet production breaks

A PR passes unit tests and builds cleanly. Post-deploy, production fails because queue consumers expect an older event schema. Was "CI green" wrong?

**Answer:** CI accurately passed **the checks configured**, yet lacked producer/consumer contract and rollout compatibility tests. Add contract/integration tests, schema versioning, canaries, lag monitors, and migration plans. Never equate green CI with whole-system proof.

### Exercise 25 — Data lineage

A progress summary reads `12` even though `lesson_completions` holds `13` records. Git logs show aggregation code stayed unchanged. Can we rule out bugs completely?

**Answer:** No. Inspect **event processing, cache lag, query filters, read replicas, data corruption, or deployment configs**. Unchanged source never guarantees accurate live dataflows. Trace data lineage and job watermarks alongside Git history.

### Exercise 26 — Correlation vs. causation

Errors spiked at 10:18 following a 10:15 canary deploy. Can we conclude with certainty the canary caused them?

**Answer:** Not yet. Temporal correlation is strong, yet migrations, traffic surges, flags, external outages, or cache expirations could coincide. **Compare cohorts, artifacts, metrics, reproducers, and controlled tests**, stating confidence levels honestly.

### Exercise 27 — Reproducibility

A regression fails only on one developer's laptop and passes on CI. Name at least four environmental variables to compare.

**Answer:** Runtime/compiler version, dependency lockfile, OS/architecture, timezone/locale, filesystem case sensitivity, build flags, DB/fixture state, random seeds, concurrency, external API responses, environment variables, and feature flags. Pinned containers/test environments and seeds help narrow discrepancies.

### Exercise 28 — Source provenance

A production image is tagged `learning-api:latest`. The team wants the matching commit, yet the tag already moved. What should future deployments record?

**Answer:** Record **immutable artifact digests**, source repo/full commit IDs, CI build runs, toolchain/dependency metadata, environment/config/flag versions, and deployment events. Mutable tags never suffice for traceable evidence.

### Exercise 29 — Postmortem

A report states: "Developer A broke a line causing the whole outage. Restarted service and issue resolved." What is missing?

**Answer:** Missing impact/symptoms, timeline, artifact/config versions, direct mechanism, contributing factors, reproduction/control evidence, why restarting worked, data needing reconciliation, detection gaps, regression tests, action items, and uncertainty levels. Practice **blameless, evidence-based analysis**, never blaming individuals from `blame`.

### Exercise 30 — Comprehensive workflow design

A learning platform has 20 developers, dev/staging/prod environments, frequent DB migrations, CI/CD, feature flags, and cache/queue services. Goal: **trace any regression to the exact running build, recover safely, and curb recurrence**. Propose a workflow from requirements to incident response.

**Reference solution:**

**1. Requirements:** Every feature/fix ticket states behaviors, invariants, acceptance criteria, and impacts. Link ADRs for architectural shifts.

**2. Source control:** Feature branches, clear commits, PR approvals, API/DB/security reviews. Keep secrets out of Git; enable secret scanning.

**3. Testing:** Regression/unit/integration/contract suites tied to commits and merge candidates; concurrency, flag, and migration tests on critical paths. Lock dependencies and record test configs.

**4. History:** Govern refs, merge policies, and tags/release branches. Restrict rebases/force-pushes while preserving PR→commit mappings.

**5. Build:** CI produces immutable artifacts recording full commit ID, build ID, digest, dependency locks/SBOMs, and test outcomes. Retain artifacts long enough for investigations.

**6. Deployment:** Log environment, region, cohort, image digest, migration version, flag revision, and timestamp. Monitor canary metrics prior to full rollout.

**7. Operations:** Propagate trace IDs across API/DB/cache/queue; monitor replica/queue/cache lag, error rates, latency, and business invariants. Retain protected audit logs.

**8. Incidents:** Scope impact and running build; gather logs/metrics/configs; build a reproducer; apply diff/log/blame/bisect as warranted; distinguish triggers from direct/systemic causes; test falsifying hypotheses.

**9. Mitigation:** Roll back artifacts, disable flags, or roll forward hotfixes per schema/data compatibility. Check transactions, retry/idempotency safety, impacted rows, and post-action recovery.

**10. Prevention:** Add regression/contract tests, monitors, review checklists, rollout guardrails, ADRs, and blameless postmortems with tracked action items.

**Success criteria:** Any production failure request traces cleanly **artifact digest → build/source commit → PR/issue → tests/decisions → mitigation**, and any commit maps forward to **where, when, and with what config it deployed**. Maintain honesty around unknowns rather than pretending one commit explains everything.

## 30. Summary

**Version control** organizes source states over time; **change history** provides evidence on contents and lineage; **root-cause investigation** combines that history with runtime conditions, data, and experiments to explain observed behavior.

At the computer science level:
- Git operates on **objects, content addressing, and a commit DAG**.
- Branches and tags are **refs** to states, not isolated folder copies.
- Diffs describe **content differences**, while log ranges describe **graph reachability**.
- Bisect leverages **binary search** given deterministic good/bad predicates.
- Root-cause analysis demands **hypotheses, controls, and reproducibility**, never stopping at temporal coincidence.

At the software engineering level:
- Selective staging and focused commits aid review and recovery.
- Merge, rebase, cherry-pick, reset, revert, and reflog carry **distinct effects**—verify scope before running.
- PRs, CI, issues, and ADRs preserve rationale, verification, and accountability.
- Tags, SemVer, and changelogs frame releases and compatibility, while deployments demand **artifact digests plus live configs**.
- Database schemas, data, queues, and feature flags carry **histories separate from Git source**.
- Security controls, dependency locks, signed artifacts, SBOMs, and audits extend traceability across the **software supply chain**.

When facing a regression, follow a trustworthy workflow: **identify the actual artifact → capture symptoms and data → build a reproducible test → narrow changes with logs/diffs/bisect → confirm the mechanism via controls → choose safe mitigation → add regression tests → record postmortem learnings and strengthen guardrails**.

Commits answer **"how did code change?"**; deployment records answer **"what actually ran?"**; metrics, traces, and tests answer **"why did users see that behavior?"** Connect all three instead of conflating them.

Keep asking: **"Am I inspecting the right version?", "Is this file staged or only in the working tree?", "Will this merge keep semantics intact?", "Does my test truly separate good from bad?", "Are off-Git data or configs involved?", "Will rolling back code break new schemas?", "Do I have causal evidence or just correlation?"**

Mastering these questions enables teams to **collaborate with control, reproduce defects reliably, trace changes with evidence, and recover systems without sacrificing correctness or data safety**.
