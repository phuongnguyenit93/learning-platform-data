# Branches, Merging, Conflicts, and Collaborating Through Changes

In software development, multiple people often edit the same system simultaneously: one person adds a feature, another fixes a bug, and a third improves tests. If everyone edits a single version directly without tracking, it becomes very hard to know who changed what, why it changed, and how to combine the work while keeping the program correct. **Version control systems**, exemplified by Git, solve this problem through change histories (commits), branches, and merge mechanisms.

This lesson belongs to the **Tools and Environments** chapter in **COMPUTER_SCIENCE_FUNDAMENTALS**. Beyond learning Git commands, the goal is to understand the computer science concepts behind them: state, references, history graphs, combining changes, consistency, and verifying program behavior.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Explain commits, branches, HEAD, remote-tracking branches, and ancestor relationships in Git history.
- Create branches, make commits, inspect diffs, and merge work in a controlled way.
- Distinguish fast-forward merges from merges that create a merge commit.
- Recognize, analyze, and resolve conflicts at both the text level and the program-semantics level.
- Follow a collaboration workflow via pull requests / merge requests, code review, and testing.
- Choose among merge, rebase, and squash based on goals and team conventions.

## 2. Foundational model: commits, branches, and the history graph

### 2.1. A commit is a snapshot with historical links

Git stores project states as **commits**. Each commit describes a state of the file tree, carries a message and author metadata, and references parent commits (except the root commit). In most cases, a commit has one parent; a merge commit usually has two or more parents. Because each commit links back to preceding commits, history forms a **directed acyclic graph** (DAG).

A commit is a unit of history identified by a cryptographic hash. Changing its content or parent history produces a new commit ID. This is why rebasing rewrites commit history even when the final program contents look identical.

### 2.2. A branch is a movable reference

A **branch** in Git is essentially a name pointing to a commit. When a new commit is created on the active branch, that branch reference advances to the new commit. Creating a branch does not mean copying the entire project folder into an independent duplicate.

Example:

```text
          C                 (main)
         /
A ------ B
         \
          D ------ E        (feature/search)
```

Both branches share history at `B`. Then `main` has commit `C`, while `feature/search` has commits `D` and `E`. We call `B` the **common ancestor**, and in this situation also the merge base.

**HEAD** is a reference indicating the currently checked-out location; normally HEAD points to the current branch. The **working tree** is the files visible on disk, while the **staging area** (index) is the set of changes selected for the next commit. Separating these three layers prevents the misconception that "editing a file" means "committed."

| Concept | Practical meaning |
| --- | --- |
| Working tree | File contents currently being edited; may contain unstaged changes. |
| Staging area | Contents planned for the next commit. |
| Commit | State recorded in history, with links to parents. |
| Branch | Reference name pointing to a branch's tip commit. |
| HEAD | The position Git considers currently checked out. |
| `origin/main` | Remote-tracking reference for `main` on remote `origin`, updated on fetch. |

> Git is a distributed version control system: each clone typically has a local commit history. GitHub, GitLab, or similar platforms provide shared hosting and review workflows; they are not Git itself.

## 3. Working on a separate branch

Suppose a team is developing an ordering system and needs to add search functionality. With an already-cloned repository, a basic workflow might be:

```bash
# Check status before switching branches.
git status

# Fetch updates from remote and fast-forward main.
git fetch origin
git switch main
git merge --ff-only origin/main

# Create a new branch from current main.
git switch -c feature/search

# After editing and checking files:
git diff
git add src/search.py tests/test_search.py
git diff --cached
git commit -m "Add product search"

# Push branch to remote to share.
git push -u origin feature/search
```

In this example, `src/search.py` and `tests/test_search.py` are illustrative paths to replace with real files. `git diff` shows unstaged changes; `git diff --cached` shows staged changes. Depending on tools and Git versions, `git switch` may be written as `git checkout`, though `switch` expresses branch-switching intent more clearly.

A few helpful guidelines:

1. Each branch should serve one clear goal, such as `feature/search` or `fix/empty-cart`.
2. Commit relatively small, meaningful changes with messages stating the outcome.
3. Never commit secret keys, passwords, unnecessary generated files, or private data.
4. Check `git status` before switching branches or merging. If incomplete edits exist, commit them sensibly or temporarily stash them with `git stash` after understanding its effects.

Branch naming and commit frequency are team conventions; Git does not require all teams to use the same naming style.

## 4. How does merging branches work?

**Merge** is the operation that combines history and content from a source branch into the currently checked-out branch. Running `git merge feature/search` while on `main` aims to bring `feature/search`'s changes into `main`.

### 4.1. Fast-forward merge

If `main` has no new commits of its own since the feature branch was created, Git can simply advance the `main` pointer to the latest commit of the feature branch:

```text
Before:
A --- B                  (main)
       \
        C --- D          (feature/search)

After fast-forward:
A --- B --- C --- D      (main, feature/search)
```

No new merge commit is needed because `main`'s old commit is already an ancestor of the target commit. You can enforce this merge style with:

```bash
git switch main
git merge --ff-only feature/search
```

`--ff-only` stops if the two branches have diverged instead of creating a merge commit automatically. This is useful when a team wants linear history and requires synchronizing before integration.

### 4.2. Three-way merge and merge commits

If both branches have new commits, Git must combine three states: the **common ancestor**, the tip of the current branch, and the tip of the branch being merged. When a standard merge succeeds, Git creates a **merge commit** with two parents:

```text
          C ---------- M        (main after merge)
         /            /
A ------ B           /
         \          /
          D ------- E            (feature/search)
```

`M` holds the integrated state and records both lines of history. Example:

```bash
git switch main
git merge feature/search
git log --oneline --graph --decorate --all
```

If a team wants to preserve a merge milestone even when fast-forward is possible, it can use `git merge --no-ff feature/search`. Whether to record merge commits belongs to the project's history policy.

### 4.3. When does automatic merging succeed?

Git can integrate automatically when changes do not conflict under its merge algorithm. For instance, one branch adds a new test suite while another edits documentation in a different file: usually these merge cleanly.

However, **a successful merge does not guarantee the software is correct**. Two branches may edit different files yet introduce a logic bug, an incompatible API contract change, or break an assumption in the system. Therefore, post-merge testing remains mandatory under a team's quality process.

## 5. Conflicts: when Git cannot automatically choose a result

A **merge conflict** arises when Git cannot automatically produce a valid merged result, typically because two branches modified the same region of content in incompatible ways. Conflicts can also happen when a file is deleted on one branch and edited on another, when files are renamed, or with binary files.

For example, starting from an initial shipping-fee function:

```python
def shipping_fee(total):
    return 30_000
```

Branch `feature/free-shipping` adds a free-shipping rule for orders from 500,000 VND. Branch `feature/express-shipping` adds express shipping with a 60,000 VND fee. When merging, Git may leave conflict markers in the unresolved region, such as:

```python
<<<<<<< HEAD
    if total >= 500_000:
        return 0
    return 30_000
=======
    return 60_000 if express else 30_000
>>>>>>> feature/express-shipping
```

In a normal merge, `HEAD` indicates the currently checked-out branch side; the section after `=======` represents the incoming side. This illustrates a conflict in the **function body**; the function signature also needs checking to include the `express` parameter properly. The markers `<<<<<<<`, `=======`, and `>>>>>>>` are not valid Python syntax and must be resolved before completing the merge.

### 5.1. Resolve by semantics, not just deleting conflict markers

You cannot pick one side merely because its code is shorter. Both business rules are valid. Suppose the team agrees that express shipping **does not** qualify for free shipping; the combined version can be:

```python
def shipping_fee(total, express=False):
    if express:
        return 60_000
    if total >= 500_000:
        return 0
    return 30_000
```

After editing, verify that important cases still work:

```python
assert shipping_fee(100_000) == 30_000
assert shipping_fee(500_000) == 0
assert shipping_fee(600_000, express=True) == 60_000
```

If business requirements instead dictate that large orders remain free even with express shipping, the result will differ. **Whoever resolves a conflict must understand the intent of both changes** and confirm rules with stakeholders when needed.

### 5.2. Safe conflict resolution workflow

Suppose you are on `feature/free-shipping` and merge from `feature/express-shipping`:

```bash
git switch feature/free-shipping
git merge feature/express-shipping

# If Git reports a conflict:
git status
git diff

# Open conflicted files, edit to the final intended result,
# remove conflict markers, and test the program.
git add src/shipping.py
git diff --cached
git diff --check
git commit
```

When conflicts occur, `git status` shows which files are unresolved. `git add` marks a file as resolved after editing; once all conflicts are resolved, `git commit` completes the merge. Before committing, also verify no conflict markers remain and no valid teammate logic was accidentally deleted.

If you decide to abandon an in-progress merge, you can usually run `git merge --abort`. Start merges from a clean working tree so backing out is safer. For complex conflicts, three-way comparison tools (base, ours, theirs) help you view both the original ancestor and the two competing changes.

### 5.3. Textual conflicts vs. semantic conflicts

| Scenario | Can Git report a conflict? | What the team must do |
| --- | --- | --- |
| Two people edit the same expression in different ways | Usually yes | Choose or combine the right rule, then test. |
| One person changes a return type; another edits a caller in another file | Possibly no | Run integration tests, verify API contracts. |
| Both branches add a feature with colliding names | Depends on change layout | Decide final design and avoid duplicate functionality. |
| One branch modifies a file, the other deletes it | Possibly yes | Decide whether the file is still needed. |
| Both branches modify a binary file | Possibly yes | Use appropriate tooling or agree which version to keep. |

Conflicts detected by Git are technical signals about combining data; semantic conflicts are issues of software behavior and requirements, which can exist even when a merge reports no errors.

## 6. How do merge, rebase, and squash differ?

`git rebase` replays the current branch's commits onto a new base commit by reapplying the sequence of changes. This usually creates **new commits with new hashes**, making history appear linear. `squash` combines multiple commits into a single integrated change; many platforms support squashing when merging pull requests.

| Integration method | History characteristic | Suitable when |
| --- | --- | --- |
| Fast-forward merge | Moves pointer, no new merge commit. | Target branch has not diverged; team wants simple history. |
| Merge commit | Preserves both history lines and two-parent integration point. | Wanting to retain collaboration milestones or branch history. |
| Rebase then merge | Recreates feature branch commits on a new base. | Wanting linear history before merging. |
| Squash merge | Turns multiple change commits into one commit on target branch. | Wanting each pull request to appear as one readable history unit. |

Example of updating a feature branch with `main`:

```bash
git fetch origin
git switch feature/search
git rebase origin/main

# If a conflict occurs during rebase:
# fix files, git add resolved files, then:
git rebase --continue

# Or abort the entire ongoing rebase:
git rebase --abort
```

Only run `--continue` once Git has paused for a conflict and fixes are complete. For branches shared by multiple contributors, coordinate before rebasing because published commits will be replaced by commits with new hashes. Never force-push rewritten history onto a shared branch recklessly.

**Merge and rebase can yield the same final contents while producing different histories.** No single strategy is always best for every project; what matters is that the whole team agrees on integration conventions and can trace changes.

## 7. Collaborating via pull requests and reviewable changes

In Git, `git diff` shows the difference between two states. On repository hosting platforms, a **pull request (PR)** or **merge request (MR)** turns that change into a unit of discussion: containing a purpose description, diff, line-by-line comments, test results, and an integration decision.

A common team workflow:

1. **Update base and create a branch** from a stable version of `main`; define the issue or requirement the branch will solve.
2. **Edit code and test locally**: run relevant tests, inspect diffs, avoid including unrelated files.
3. **Push branch and open a PR/MR** with a clear title, context, impact, how to test, and areas reviewers should check.
4. **Review and respond**: verify behavior, design, security, and edge cases; update per feedback and push additional commits to the branch.
5. **Automated checks (CI)**: build, lint, unit tests, and integration tests per project config; address any reported failures.
6. **Sync with target branch if needed**, resolve conflicts, and re-test the combined version.
7. **Merge according to team policy**, verify the target branch state, and clean up the feature branch as appropriate.

If a PR is open and new commits land on `main`, one way to update the feature branch via merge is:

```bash
git fetch origin
git switch feature/search
git merge origin/main

# After resolving any conflicts, run tests then:
git push origin feature/search
```

Note: `git fetch` only retrieves new objects and references from the remote; it does not modify your working branch. `git pull` essentially performs fetch followed by integration per configuration (merge or rebase). Understanding this difference helps control when conflicts can occur.

### 7.1. What should a reviewer check?

A good review does more than check formatting. Ask: does the change solve the right requirement, how does it affect existing execution paths, how are error cases handled, and are tests strong enough to catch regressions? For database or API changes, verify backward compatibility, migrations, and deployment order. A valuable review also evaluates readability and maintainability of the solution.

For effective reviews, a PR should have a focused scope. A PR mixing a major upgrade, bulk renames, and a new feature makes it hard to spot where a new business-logic bug slipped in.

### 7.2. Shared version control rules

Teams can protect `main` by requiring approved PRs, passing CI, and forbidding direct pushes. These are **platform/collaboration process rules**, not fixed properties of the `git merge` command. Specific rules should match team size and system criticality.

## 8. Habits that reduce conflicts and integration bugs

- **Define clear change scopes:** independent features reduce regions edited by multiple people at once.
- **Agree early on shared interfaces:** function names, data structures, API contracts, and business behaviors need alignment before branches drift too far apart.
- **Integrate frequently:** long-lived branches become harder to review and merge as distance from the target branch grows.
- **Keep commits meaningful:** readable messages and diffs help pinpoint bug causes with `git log`, `git blame`, and `git bisect` when appropriate.
- **Run tests after integration:** prioritize scenarios where features intersect, not just testing each branch in isolation.
- **Check status and history before acting:** use `git status`, `git log --graph`, and `git diff` to know exactly where you stand.
- **Avoid resolving conflicts by blindly picking one entire side:** choosing `ours` or `theirs` can drop features; in a rebase context, the meaning of those two sides also reverses relative to a normal merge.

Key scenario: two branches both update a shared data type, yet make edits in different files so Git auto-merges cleanly. Only when running tests or exercising the full flow does the bug surface. That is why version control and quality assurance must work hand in hand.

## 9. Hands-on exercise: creating divergence and resolving a conflict

This exercise can be completed in a new Git repository without needing a GitHub or GitLab account.

**Setup:** create an empty repository, branch `main`, a file `shipping.py` containing a `shipping_fee` function returning 30,000 VND, and commit the initial state. If Git prompts for author name and email, configure them with `git config user.name` and `git config user.email` inside the practice repository.

**Experiment:**

1. From `main`, create `feature/free-shipping`. Edit the function to return 0 when `total >= 500_000`, then commit.
2. Return to `main` and create `feature/express-shipping`. Add the `express=False` parameter and 60,000 VND fee for express shipping, then commit.
3. Switch back to `feature/free-shipping` and run `git merge feature/express-shipping`. Observe `git status` and conflict regions if Git reports them.
4. Combine both requirements into the function following the rule agreed upon in section 5; run the three `assert` checks; finish the merge.
5. Run the following commands to observe the result and explain why history has two branches sharing one ancestor:

```bash
git status
git log --oneline --graph --decorate --all
git diff main...feature/free-shipping
```

In `git diff main...feature/free-shipping`, the triple-dot syntax of `git diff` compares the feature branch against the **merge base** of the two branches, which is often useful to inspect the changes introduced by the feature branch. This differs from comparing the two branch tips directly with `git diff main feature/free-shipping`.

**Completion criteria:** you can point out the common ancestor commit, see the merge commit after resolving the conflict, have no unmerged files remaining, and verify both standard and express shipping tests pass. If Git auto-merges without conflict due to how edits were placed, intentionally modify the same line on both branches and retry so you can observe conflict markers.

## 10. Self-check questions

**Question 1.** Why does creating a branch not require copying the entire history into a new folder?

*Suggested answer:* A branch is a reference name pointing into an existing commit DAG; branches can share the same ancestor commits.

**Question 2.** When can Git perform a fast-forward merge?

*Suggested answer:* When the target branch's current commit is an ancestor of the source branch's tip commit, so Git only needs to move the reference rather than combining two diverged history lines.

**Question 3.** If a merge finishes cleanly without reporting conflicts, can we conclude the program is correct?

*Suggested answer:* No. Git does not verify business-logic correctness; integration bugs and semantic conflicts can still exist.

**Question 4.** Why does rebasing a branch used by multiple people require caution?

*Suggested answer:* Rebasing recreates commits with different hashes, causing local branch history and already-published history to diverge.

**Question 5.** If a PR has passing automated tests, does it still need code review?

*Suggested answer:* Usually yes. Automated tests only cover cases encoded as checks; reviewers also evaluate design, requirements, maintainability, and untested risks.

## 11. Takeaways to apply

Branches separate lines of work while sharing history; merging integrates states based on ancestor relationships; conflicts require human judgment when Git cannot decide automatically. PRs/MRs turn technical changes into a collaborative workflow with description, discussion, testing, and review accountability. Effective Git users always check both the **change history** and the **final software behavior**.
