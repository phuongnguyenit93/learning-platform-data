# Organizing Small Pull Requests and Aligning Team Review Criteria

## 1. Objectives and Scope

In Bitbucket Cloud, a pull request (PR) is where teams **compare changes, discuss design and code, test, approve, and decide to merge** from a branch/fork into a target branch. Code review quality does not depend solely on reviewer skill: a PR that is too large, lacks context, or bundles unrelated tasks causes missed bugs, slow feedback, and painful rollbacks.

This lesson belongs to the **Code Review** chapter of the Bitbucket collaboration module. It focuses on designing **PRs that are small enough and focused on one goal**, alongside a **shared set of review criteria** so members know when a PR is ready, what to inspect, how to give feedback, and what conditions must pass before merging.

After this lesson, you will be able to:

1. Explain why small, self-contained, contextual PRs reduce review cost.
2. Distinguish diff size from **complexity and risk**; avoid imposing a rigid line limit on every PR.
3. Break large features into independently verifiable PRs, including migrations, feature flags, and dependencies.
4. Write clear PR descriptions and self-review before inviting reviewers on Bitbucket Cloud.
5. Align on a checklist covering correctness, testing, security, maintainability, performance, observability, and operations.
6. Use comments, tasks, approval statuses, default reviewers, CODEOWNERS, and merge checks per team workflow.
7. Track feedback, handle large/blocked PRs, and evaluate review outcomes using sound metrics.

> **Technical scope:** Bitbucket **Cloud** at https://bitbucket.org, Git CLI, and hypothetical repositories. Bitbucket configuration items may shift location across UI versions/plans. This guide does not grant write permissions on real repos; execute write/merge steps only in authorized test repositories.

## 2. What Makes a Small, High-Quality PR?

A good PR lets someone answer in one brief sentence: **"What exact problem does this change solve, and how can we verify it?"** Focusing on a single goal usually matters more than file or line counts.

| Trait | Easy-to-review PR | Hard-to-review PR |
| --- | --- | --- |
| **Goal** | One bug fix, one refactor step, one functional slice. | Bundles feature, dependency bumps, reformatting, and unrelated bug fixes. |
| **Diff** | Clear logic flow; modified files belong together. | Thousands of lines mixing real code with auto-generated files. |
| **Safety** | Relevant tests and a sound rollback approach. | Complex production code with no tests or evidence. |
| **Context** | Issue/design links, before–after summary, and rationale. | Only "update", "fix", or "please review". |
| **Risk** | Identifies public API, schema, auth, and deploy changes. | Mentions nothing about migrations, security, or compatibility. |
| **Independence** | Can be reviewed and merged without relying on unexplained edits. | PR B requires PR A without stating merge order or target branch. |

### 2.1. "Small" Does Not Mean "Fewest Lines at Any Cost"

A **15-line** PR changing authentication logic can be riskier than a **300-line** PR adding tests and docs. Conversely, whitespace edits across 1,000 files may barely alter behavior while creating a noisy diff. Teams should assess simultaneously:

- **Substantive lines/files:** which source, test, and doc files changed; generated files/lockfiles can be counted separately.
- **Number of goals:** one behavioral outcome, or multiple unrelated requests?
- **Risk level:** data, transactions, auth, authorization, APIs, migrations, production config.
- **Testability:** can reviewers rely on executable tests, examples, and run evidence?
- **Context-loading cost:** how many modules, design decisions, and downstream impacts must be read?

For early alerts, teams can try an **internal guideline** such as "PRs exceeding ~300 lines of logic changes or 10–15 files should explain why and consider splitting." This is **not a Bitbucket-enforced limit** nor a universal rule proven for every project. After a few sprints, tune it based on review time, escaped defects, and repository traits.

### 2.2. Overly Tiny PRs Have Drawbacks Too

Avoid splitting a bug fix into "one-line code change" and "add test" if the code PR temporarily breaks existing tests or lacks context to verify. **A small unit should be reviewable and testable as a coherent change**—not necessarily ready for standalone production rollout, yet clearly safe to merge.

**Pragmatic rule:** A PR has **one clear goal**, **a diff readable in a reasonable review session**, **appropriate tests**, and **identified impacts**. If not, split further or improve the description.

## 3. Breaking Large Requirements into Reviewable PRs

### 3.1. Splitting by Functional Slice

Suppose hypothetical ticket `PAY-218: prevent duplicate payment submissions`. Do not pack into one PR: API changes, payment client refactor, retry additions, library upgrades, UI edits, and marketing docs. Split instead:

| PR | Goal | Target and safety condition |
| --- | --- | --- |
| **A – Behavior-preserving refactor** | Extract duplicate-request handler for testability. | PR into `main`/`develop`; existing tests must stay green. |
| **B – Reproducing tests** | Tests demonstrating bug or expected behavior per approved strategy. | If tests fail initially, do not merge into a green-required branch unless safely isolated. |
| **C – Add idempotency mechanism** | Fix core behavior and verification tests. | Feature flag or backward-compatible rollout if needed. |
| **D – Add logs/metrics/ops docs** | Improve monitoring and release support. | Never log secrets or sensitive payment data. |

Exactly 4 PRs are not mandatory. If tests and fix belong together to keep the branch green, merge B into C. If refactoring is risky, defer it until after the incident fix. **Dependency order is dictated by safety, not a quota of PRs.**

### 3.2. Common Splitting Techniques

1. **Separate mechanical edits from behavioral edits:** move/rename files, standardize names, or extract functions in one PR with tests intact; change logic in the next PR.
2. **Layered compatible changes:** add APIs/schemas via "expand", switch code to the new path, then remove the old path via "contract" in a later PR.
3. **Small vertical slice:** complete one end-to-end functional path from input to verifiable output, instead of pushing all UI first and all backend later without testable checkpoints.
4. **Feature flags:** merge new code disabled for end users; include toggle plans, flag cleanup, and tests for both states.
5. **Split by bug root cause:** fix one root cause with regression tests, avoiding bundling similar symptoms with distinct causes.
6. **Separate code and docs when sensible:** documentation explaining the same behavioral change can live in the same PR; lengthy unrelated docs can follow separately.

**Migration warning:** When altering database schemas, release ordering must preserve compatibility between old and new app versions; never follow "one file per PR" blindly if it creates an unsafe database state. Include a dependency diagram, rollback plan, and migration tests in an appropriate environment.

### 3.3. Diagram of Splitting PRs by Dependency

~~~mermaid
flowchart TD
  I["PAY-218: large requirement"] --> A["PR A: behavior-preserving refactor"]
  A --> C["PR C: idempotency fix + tests"]
  C --> D["PR D: metrics + runbook"]
  I --> B["PR B: behavior docs or independent tests"]
  B --> Z["Can merge per independent policy"]
  D --> R["Review + CI + release"]
~~~

Arrows depict **potential dependencies**, not Bitbucket automatically chaining PRs. If reviewers receive PR C before A, clearly state "Depends on PR A" and set the right destination branch so A's commits are not mixed into C's review.

## 4. Checking Size and Scope with Git Before Opening a PR

Suppose you are on `feature/PAY-218-idempotency`, planning a PR to `main`. Fetch first to compare against current remote state:

~~~bash
git fetch origin
git branch --show-current
git status
git log --oneline origin/main..HEAD
git diff --stat origin/main...HEAD
git diff --numstat origin/main...HEAD
git diff --check origin/main...HEAD
~~~

Explanation:

- `origin/main..HEAD` with `git log` lists commits on the current branch not yet in `origin/main`.
- `origin/main...HEAD` with `git diff` compares from the **merge base** to the current branch, matching "changes the PR brings into destination"; triple-dot notation behaves differently between `git diff` and `git log`.
- `--stat` summarizes files and lines; `--numstat` outputs per-file added/deleted counts; binary files may show `-` instead of numbers.
- `--check` catches certain whitespace errors in the diff, **not replacing tests/lint/security scans**.

Inspect actual content:

~~~bash
git diff origin/main...HEAD
git diff --name-only origin/main...HEAD
~~~

**Never judge a "small PR" solely by `--stat`.** A PR touching one short YAML file that accidentally alters production permissions carries massive risk. If a diff includes a lockfile from dependency bumps, examine auto-generated deltas separately and verify why dependencies updated.

### 4.1. Catching Out-of-Scope Changes Yourself

Before pushing, authors should ask:

- Are any debug files, scratch code, unrelated formatting, generated outputs, or secrets accidentally staged?
- Did commits from another branch sneak in from branching off the wrong point?
- Are there code edits missing matching tests or config guidance?
- If the PR targets `develop`, am I comparing against **`origin/develop`** rather than assuming `main`?
- Is there a huge indentation-only commit obscuring logic diffs?

Fix uncommitted or out-of-scope edits on permitted branches. On shared branches, avoid rewriting history via careless force-pushes; coordinate with reviewers when commit graphs must change.

## 5. Standard Lifecycle: From Small Task to Ready PR

~~~mermaid
flowchart LR
  A["Pick one goal"] --> B["Create small branch"]
  B --> C["Code + tests + self-review"]
  C --> D["Push branch"]
  D --> E{"Enough context and tests?"}
  E -- "No" --> F["Create as draft"]
  F --> C
  E -- "Yes" --> G["PR Ready + reviewers"]
  G --> H["Review + tasks + CI"]
  H --> I{"Criteria met?"}
  I -- "No" --> C
  I -- "Yes" --> J["Merge per permissions + checks"]
~~~

### 5.1. Branches and Commits

Example in a cloned lab repository using `main` as default branch:

~~~bash
git switch main
git pull --ff-only origin main
git switch -c feature/PAY-218-idempotency
# Edit source and tests in your editor.
git status
git diff --check
git add src/payment/idempotency.ts test/payment/idempotency.test.ts
git diff --cached
git commit -m "fix: prevent duplicate payment request (PAY-218)"
git push -u origin feature/PAY-218-idempotency
~~~

Filenames are examples; use actual files and never commit secrets. If the team integrates into `develop`, use `develop` instead of `main` when creating branches, updating, and targeting the PR.

### 5.2. Creating the PR in Bitbucket Cloud

1. Open the right workspace and repository.
2. Select **Create → Pull request**.
3. Verify **Source repository/branch** and **Destination repository/branch**. In the example, source is `feature/PAY-218-idempotency`, destination is `main`.
4. Write a **Title** describing the behavior and issue key if applicable; fill in Description per Section 6.
5. Add reviewers with expertise and access; verify suggested Default reviewers/CODEOWNERS.
6. Preview **Diff** and **Commits**. If incomplete, select **Create as draft**; if ready, create a normal PR.
7. Open the PR to verify target branch, description, builds, and attached reviewers.

**Draft vs. Ready:** Draft allows early discussion yet **cannot merge** until switched with **Mark as ready**. Per Bitbucket Cloud docs, reviewers added to a draft are notified when the PR becomes Ready; they can still comment or review drafts beforehand. Never flip Draft to Ready merely to satisfy KPIs.

Sources: [Create a pull request](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/), [Draft pull requests](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/).

## 6. Standardized Team PR Description Template

Simple 1–2 file PRs do not need essays, but must show reviewers **why** it changed and **how to verify** it. Teams can keep templates in internal guides or use Bitbucket's default description feature if available. Copyable Markdown template for Description:

~~~markdown
## Goal
- Issue / Jira key: PAY-218
- Expected outcome: payment requests sharing the same idempotency key do not create duplicate transactions.

## Changes
- Added idempotency handling on the payment call path.
- Added tests repeating the same request ID.
- Out of scope: checkout UI left unchanged.

## Testing
- [ ] Unit tests: command + result
- [ ] Integration tests: scenario / environment used
- [ ] Error / edge cases: description

## Risks / Operations
- API/schema/config/migration impact:
- Security or sensitive data:
- Feature flag / rollout / rollback:
- Logs/metrics to monitor post-merge:

## Dependencies
- Related PR/issue: ...
- Must merge before this PR: No / Link + reason

## Guide for Reviewers
- Start reading at file/function:
- Design questions to discuss:
- Redacted screenshots or video (if UI changed):
~~~

In practice, check a test box only after **actually running it**. If tests could not run, mark "NOT RUN" and explain why; never turn template examples into false green claims.

### 6.1. Specific Titles and Content

| Poor | Better | Why? |
| --- | --- | --- |
| `fix bugs` | `fix: reject duplicate payments (PAY-218)` | States behavior and issue. |
| `update code` | `refactor: isolate token validation helper` | Clarifies non-behavioral edit. |
| `feature` | `feat: add filter by order status (APP-317)` | Tells reviewers feature scope. |
| `tests` | `test: cover expired checkout session` | Explains tested scenario. |

Never place customer data, credentials, or undisclosed security incidents into PR titles, branch names, or screenshots. Include Jira keys only when linking is authorized and matches the work.

## 7. Team Code Review Criteria Checklist

A shared checklist is a **thinking aid**, not a mechanical checkbox ritual. Teams should tailor these items to application type and risk level.

### 7.1. Core Criteria Table

| Category | What reviewers ask | Expected evidence |
| --- | --- | --- |
| **Goal and scope** | Does the PR solve the right issue? Any out-of-scope edits? | Description, diff, issue link, design rationale. |
| **Correctness** | Does logic hold for normal, edge, and failure inputs? | Tests, behavior summary, failure cases. |
| **API/compatibility** | Does it break API contracts, schemas, old clients, or migrations? | Contract tests, compatibility plan, API docs. |
| **Security/privacy** | Any leaked secrets/PII, authz/authn flaws, injection, or unsafe deserialization? | Trust boundary review, secret scan, permission tests. |
| **Reliability** | Are retries, timeouts, idempotency, transactions, and rollbacks sound? | Failure tests, load/concurrency tests where relevant, failure design. |
| **Performance** | Any N+1 queries, memory leaks, blocking calls, or costly loops? | Profiling/benchmarks for performance-sensitive paths. |
| **Maintainability** | Are naming, structure, complexity, and duplication acceptable? | Readable code, clear responsibilities, minimal hidden behavior. |
| **Testability** | Do new tests cover changes? Are tests deterministic and reproducible? | Appropriate unit/integration/e2e tests, CI status. |
| **Observability** | Sufficient logs/metrics/traces to diagnose failures without logging secrets? | Safe log examples, dashboards/alerts if needed. |
| **Operations** | Feature flags, migrations, deploy order, rollback, runbooks covered? | Release plan, runbook, test environment. |
| **Review hygiene** | Small PR, sufficient description, clean diff, right target branch? | `git diff`, description, file list. |

### 7.2. Criteria by PR Type

- **UI/frontend:** keyboard navigation, loading/error states, responsiveness, accessibility, i18n, redacted screenshots.
- **Backend/API:** validation, authz, versioning, concurrency/idempotency, timeouts, retries, observability.
- **Database/migration:** two-way compatibility during rolling deploys, indexes, locks, large table impact, recovery plan.
- **IaC/CI/CD:** permission scope, secret scope, runner trust, artifact integrity, environment isolation, rollback, cost.
- **Dependency update:** version rationale, related CVEs, lockfiles, transitive dependencies, compatibility tests.
- **Refactor:** confirm **no behavioral change** or list explicit exceptions; avoid mixing in functional edits.
- **Docs/tests:** accurate examples, reproducibility, official links, no real tokens or production hosts in docs.

Do not force every PR through performance benchmarks or pen-testing when irrelevant. However, PRs touching access control, money handling, or private data deserve **stricter** expert inspection regardless of how tiny the diff looks.

### 7.3. Feedback Severity Levels

Teams should distinguish:

| Internal label | Meaning | How to handle |
| --- | --- | --- |
| **BLOCKER** | Incorrect logic, security risk, broken compatibility, missing vital tests, or unmet mandatory requirement. | State risk and fix criteria clearly; create a Task when appropriate. |
| **MAJOR** | Weak maintainability/performance/testability that could cause notable issues. | Discuss, request fixes, or record reasoned decisions. |
| **SUGGESTION** | Helpful improvement, not required before merging. | Phrase clearly as "non-blocking suggestion" with rationale. |
| **NIT** | Minor style point already covered by formatters/linters or team conventions. | Prefer automated tools; avoid dragging out reviews over personal taste. |
| **QUESTION** | Need to understand logic/decision, not asserting a bug yet. | Ask neutrally with examples so the author can clarify. |

These are **team communication conventions**, not native Bitbucket review statuses. Bitbucket provides separate review statuses and Tasks; only properly configured merge checks automatically affect mergeability.

## 8. How Reviewers Execute an Effective Review Session in Bitbucket

### Step 1 — Read the Story Before Line-by-Line Code

Open the PR from **Your work → Pull requests to review** or the repo's **Pull requests** page. Check Title, Description, Jira/issue, source/destination, diff size, and test reports. If key info is missing, ask the author to add it before reviewing details.

### Step 2 — Choose a Diff Reading Path

In **Files changed**, Bitbucket Cloud provides a file tree, per-file diffs, filters, and display settings. Reviewers can:

- Read core logic edits first, tests and docs afterward—or read tests first if that clarifies requirements faster.
- Toggle **unified/side-by-side**, syntax highlighting, and whitespace visibility.
- Check **Commits** to follow change history and inspect changes since the last review.
- Use **Mark as viewed** to track checked files. When a new commit modifies a file, Bitbucket **resets its Viewed status** to signal re-inspection is needed.
- Inspect **resolved/unresolved/outdated** comments if diff updates shifted old comment anchors.

Marking Viewed **is not PR approval**; submit an explicit review decision separately.

### Step 3 — Give Specific, Actionable Feedback

In **Files changed**, select lines or files to comment. With multiple points, use **Start review**, add comments and Tasks, and click **Finish Review** to submit them in one batch instead of fragmented emails.

Example of helpful feedback:

> **BLOCKER —** The request timeout handler retries without an idempotency key. Two concurrent requests could record duplicate payments. Can we add a test sending the same key twice and assert only one transaction persists?

Ineffective feedback:

> "This part is terrible. Rewrite it."

Strong comments state **location, observation, impact, reproduction case, and concrete action**. When expressing a style preference, mark it "Suggestion/Nit" instead of sounding merge-blocking.

### Step 4 — Use Tasks for Mandatory Fixes

Bitbucket lets you create **Tasks** from comments or at the PR level. For mandatory issues, create a task stating a clear **expected outcome**; the author fixes code and reports back for confirmation. Exploratory comments do not necessarily need tasks.

Always inspect **unresolved tasks** before merging if "No unresolved pull request tasks" applies. Never mark resolved merely to clear warnings; an accountable reviewer must verify the fix actually landed.

### Step 5 — Conclude the Review

Depending on status and UI:

- **Approve** when confident the PR meets criteria, even if minor non-blocking suggestions remain.
- **Request changes** when fixes are required before readiness; attach Tasks and re-verification criteria.
- **Comment/discuss** when lacking enough info to decide or asking the author questions.

When the author pushes new commits, inspect **modified files and build results on the latest commit**. Earlier approvals do not automatically vouch for new code. Teams should define when reviewers must re-review or when approvals reset per active settings.

Sources: [Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/), [Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/).

## 9. Defining Roles and Choosing the Right Reviewers

### 9.1. Responsibilities of Authors, Reviewers, and Mergers

| Role | Before review | During review | Before merge |
| --- | --- | --- | --- |
| **Author** | Scope properly, self-review, describe, test, pick right target and reviewers. | Reply, update code, keep Tasks and docs current. | Confirm target branch, build, migration/rollback. |
| **Reviewer** | Check context, access, and PR scope. | Evaluate correctness, security, design; give actionable feedback. | Approve only after checking relevant edits; call out remaining risks. |
| **Domain owner** | Define code areas needing specialized oversight. | Review edits within owned scope. | Confirm API/schema/auth/infra choices follow standards. |
| **CI/DevOps owner** | Configure appropriate checks. | Diagnose build failures, flaky tests, runner permissions. | Verify build/deploy gates, secrets, and release plans. |
| **Merge/release owner** | Know branch policy and merge strategy. | Track checks, clear blockers. | Merge per permissions/strategy; record SHA/release notes if needed. |

Avoid "anyone can review" when PRs touch security, databases, or high-risk operations. One reviewer with full context often beats adding multiple unfamiliar reviewers; conversely, major architectural changes benefit from the right domain owners.

### 9.2. Default Reviewers and CODEOWNERS in Bitbucket Cloud

Per Atlassian:

- **Default reviewers** can be configured in **Repository settings** to auto-suggest/add regular PR reviewers.
- **CODEOWNERS** is declared in **`.bitbucket/CODEOWNERS` at the repository root** to suggest reviewers based on changed file paths. Rules are read from the PR's **destination branch**.
- Default reviewers and code owners can **work together**, neither strictly replacing the other.
- Suggested users still need proper access permissions; auto-adding reviewers never replaces approval merge checks or expert sign-off.

**Illustrative idea:** Backend owns `src/payment/`, DevOps owns `infra/`. A PR editing both areas should first be checked for **whether its scope should be split** before simply adding both groups as reviewers.

When configuring CODEOWNERS in practice, use exact Bitbucket Cloud syntax and identifiers per documentation; rule ordering affects which rule wins. Never blindly copy CODEOWNERS files from another Git platform without verifying syntax compatibility.

Source: [Set up and use code owners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-code-owners/).

## 10. Standardizing with Branch Restrictions, Merge Checks, and Pipelines

Having a manual checklist does not guarantee everyone follows it. Teams can encode objective requirements directly into Bitbucket settings.

### 10.1. Two Easily Confused Tools

| Mechanism | Purpose | Example |
| --- | --- | --- |
| **Branch restrictions** | Restrict **who can push, merge, delete, or rewrite** branches via permissions and rules. | Block direct developer pushes to `main`; allow only maintainers to merge. |
| **Merge checks** | Evaluate **PR state conditions** before merging. | Minimum approvals, no open Tasks, green build, no requested changes. |

In Bitbucket Cloud, open **Repository settings → Branch restrictions** or the equivalent project section to pick branches/patterns, permissions, and merge checks. Across multiple repos sharing standards, consider project-level policies under proper admin authority.

### 10.2. A Practical Set of Merge Checks for a Lab Repo

| Check | Meaning | Limitation to understand |
| --- | --- | --- |
| **Minimum number of approvals** | Requires minimum reviewer approvals. | **PR author's self-approval does not count** toward meeting the check. |
| **Minimum approvals from default reviewers** | Requires feedback from default reviewers. | Ensure default reviewers are set accurately and hold access. |
| **No changes requested** | No reviewer currently requests edits. | Author must address issues and request re-review if needed. |
| **No unresolved tasks** | No open mandatory PR tasks remain. | Never resolve tasks cosmetically just to pass. |
| **Successful builds for latest commit** | CI checks the latest revision, not stale commits. | Requires real Pipelines/CI status; watch pending/failed builds. |
| **Maximum commits behind destination** | Limits how stale the branch can be relative to target. | Syncing requires resolving conflicts and re-running tests. |

**Distinguish recommend from enforce:** Atlassian notes merge checks may only **warn** on plans/settings lacking mandatory blocking. On supporting plans with enforcement enabled—such as **Premium + Prevent a merge with unresolved merge checks**—they actually block incomplete merges. Never mark a system "protected" simply because a checkbox is ticked; test behavior in a lab repo.

Source: [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/).

### 10.3. Pipelines and Runners Support—Not Replace—Review

Bitbucket Pipelines or external CI can run:

- **Lint/format/type checks:** catch syntax/style issues reviewers shouldn't hunt manually.
- **Unit/integration tests:** verify logic, edge cases, and cross-module contracts.
- **Security/dependency scans:** flag known risks without replacing trust-boundary and business review.
- **Migration/contract tests:** check data/API compatibility on risky edits.
- **Build/container scans:** validate artifacts and dependencies per policy.

If using self-hosted runners, confirm runners hold right permissions and run in trusted isolation; PRs from forks or untrusted contributors pose risks if run alongside production secrets or credentials. Never run a production deployment pipeline merely to make a PR green.

**Webhooks** can notify external tools when PRs open, update, approve, or merge, but never let a single webhook become proof that "the PR was properly reviewed." Dashboards should cross-check live Bitbucket state and handle duplicate/retried events.

## 11. Coordinating Reviews: Priority, Response Time, and Reducing Bottlenecks

### 11.1. Setting Reasonable Response Expectations

Teams should set internal **service level objectives** for reviews. Internal examples (**not Bitbucket defaults**):

| PR type | Reference priority | Handling |
| --- | --- | --- |
| Production hotfix | Urgent per incident process | Prioritize domain expert; assign backup; record exceptions. |
| Release-blocking PR | High | Notify release owner; check tests and blockers early. |
| Small Ready feature PR | Normal | First response by next business day if team schedule permits. |
| Draft PR | Excluded from formal review backlog | Author updates readiness; reviewers may give early input if invited. |
| Non-blocking refactor/docs | Per sprint plan | Assign right reviewer without interrupting hotfixes. |

**Never measure review turnaround starting from Draft creation** and blame reviewers for being slow. Track from Ready time while accounting for time zones, workdays, leave, and reviewer load.

### 11.2. Coordination Rules When Reviewers Are Busy

1. Invite the **needed number of people** by ownership and risk instead of habitually tagging the whole team.
2. If an assigned reviewer is out, ask a maintainer to swap in someone with matching expertise.
3. Before review, the author provides context, tests, and a reading order rather than asking reviewers to guess.
4. For tricky PRs, hold a quick call to clarify design, then **document decisions and tests in the PR**.
5. When replying, clearly distinguish which comments are fixed versus justified design choices.
6. Never spam mentions or add extra reviewers just to farm approvals; ensure approvers actually read the content.

### 11.3. Metrics Worth Tracking

| Metric | What it helps improve | What NOT to infer |
| --- | --- | --- |
| **PR size distribution** | Spotting consistently oversized PRs or stray files. | Never judge code quality from line counts alone. |
| **Time to first meaningful review** | Responsiveness after a PR becomes Ready. | Never criticize individuals from raw numbers. |
| **Review cycle count** | Missing tests/descriptions causing repeated rework? | Many rounds do not automatically mean harsh reviewers. |
| **PR age / stale count** | Finding forgotten PRs or stalled decisions. | Never mix Draft PRs with Ready PRs. |
| **Escaped defects** | Seeing whether post-merge bugs could be prevented by tests/reviews. | Never blame all bugs on the approving reviewer. |
| **Rework/rollback** | Improving scope, testing, and release planning. | Never use as an individual developer ranking. |

Evaluate trends **at team level with change context**, since security/migration PRs naturally differ from doc edits. Review speed must never be bought with rubber-stamp approvals.

## 12. Dependent PRs (Stacked PRs) and Preventing Diff Bloat

### 12.1. What Is a Stacked PR?

When PR C depends on refactoring in unmerged PR A, authors sometimes branch C **from branch A** instead of `main`. If PR C targets `main`, Bitbucket shows **both A's and C's commits**, causing duplicate review or scope confusion. The solution is **planning dependencies ahead and setting the right destination branch**.

Example:

~~~text
main
  └── feature/PAY-218-refactor          (PR #101 -> main)
          └── feature/PAY-218-idempotency  (PR #102 -> feature/PAY-218-refactor)
~~~

**PR #102 should explicitly state "Depends on PR #101"**. When inspecting the diff, reviewers see only branch C's incremental changes over parent branch A while both share history and the right target is set.

### 12.2. Illustrative Git Workflow

~~~bash
git switch main
git pull --ff-only origin main
git switch -c feature/PAY-218-refactor
# Edit/commit refactor, then:
git push -u origin feature/PAY-218-refactor

git switch -c feature/PAY-218-idempotency
# Edit/commit behavior and tests, then:
git push -u origin feature/PAY-218-idempotency
~~~

In Bitbucket:

1. **PR #101:** Source `feature/PAY-218-refactor` → Destination `main`.
2. **PR #102:** Source `feature/PAY-218-idempotency` → Destination `feature/PAY-218-refactor`.
3. In PR #102, note the dependency and link PR #101; reviewers inspect **the incremental delta** while still weighing combined effects.
4. Merge #101 first; then **retarget #102's destination to `main` per Bitbucket's actual UI/state**, and re-verify diff, commits, and tests.

### 12.3. Watch Out When the Parent PR Uses Squash Merge

When PR #101 is **Squash merged**, `main` gets one new commit differing from branch A's original commits. Branch C still carries old A commits in its history, so after retargeting destination, diffs or commit lists may look as if A is being re-introduced. **Never assume C will merge cleanly automatically.**

Ways to handle this:

- If the parent merged with a strategy preserving original commits cleanly, try updating destination and inspect the diff carefully.
- When history diverges after squash, in a local clone of your **personal branch**, consider branching fresh from `main` and **cherry-picking only C's commits** by verified SHA; open a new PR if updating the old PR is risky.
- You can rebase branch C onto `main` if the team is comfortable with history rewrites, though coordinate first on branches shared with reviewers/teammates and never force-push carelessly.
- After any base change, re-run tests, verify source/destination, and re-inspect modified lines.

**Never build an overly deep stack** merely to keep every PR tiny. If 5–6 PRs require complex merge choreography and reviewers lose context, combine some into a more meaningful unit.

## 13. Full Applied Example: Duplicate Payment Fix PR

**Context:** Team owns private repository `engineering-demo/checkout-api`. A bug lets customers submit two concurrent payment requests. A developer wants to add idempotency but finds the payment module overly tangled.

### 13.1. Team Review Plan

| Phase | PR | Review criteria | Reviewers |
| --- | --- | --- | --- |
| 1 | `refactor: isolate payment request handler` | No behavior change; existing tests green; no API/schema edits. | Backend owner. |
| 2 | `fix: deduplicate payment requests (PAY-218)` | Correctness, concurrency, idempotency, test with 2 concurrent requests. | Backend owner + payment domain reviewer. |
| 3 (if needed) | `ops: add safe payment dedup metrics` | No PII/token logging, sound alerts and rollback. | Backend + DevOps owner. |

If the refactor is unreviewed during an urgent hotfix, the team can prioritize a **minimal fix PR independent of the refactor**. Splitting PRs supports reviews—it must never delay incident response.

### 13.2. Sample Review Checklist for the Main PR

~~~text
PR: fix: deduplicate payment requests (PAY-218)
Source: feature/PAY-218-idempotency
Destination: main

[ ] Description explains how requests with the same key are handled.
[ ] Inspected diff, commits, config files, and out-of-scope edits.
[ ] Includes tests for first request, repeated request, and two concurrent requests.
[ ] Handles DB errors/timeouts/retries safely; does not double side effects.
[ ] No payment secrets, tokens, or sensitive personal data logged.
[ ] CI tests on latest commit pass; no open mandatory tasks remain.
[ ] Assigned reviewers have backend/payment expertise.
[ ] Rollout/rollback and post-release error monitoring plan noted if needed.
[ ] Destination and merge strategy match repository policy.
~~~

### 13.3. An Effective Review Exchange

**Reviewer:** "If two requests with the same key enter before the first transaction commits, this check-then-insert can race. That's a blocker since it can record two payments. Suggest enforcing a unique constraint and adding a concurrency test."

**Author:** "Added a unique constraint on the business key, caught duplicate-key exceptions, and added a concurrent execution test. Pushed new commit; please re-check the SQL and service code."

**Reviewer:** "Inspected the new commit and test results; no blockers remain. Approved; the suggestion to rename the metric can go into a follow-up issue."

This is an **illustrative dialogue**, not a universal DB recipe; constraints, transactions, and idempotency must fit your real stack and system.

## 14. Common Anti-Patterns

| Situation | Symptom | How to improve |
| --- | --- | --- |
| PR mixes thousands of formatter lines with logic | Reviewers struggle to spot key code. | Split mechanical formatting into its own PR; automate formatting via tools. |
| One PR bundles three unrelated Jira issues | Long description, many reviewers, risky rollback. | Split by goal and dependency; keep matching tests. |
| Tiny PR that cannot run | Broken tests, new schema incompatible with old code. | Bundle into a safe working slice or use expand/contract and feature flags. |
| PR titled "update" | Reviewers must guess the purpose. | Fill Description using template; link issue and tests. |
| Reviewers comment only on style | Logic and risks go unchecked. | Move lint/format into CI; use correctness/security checklists. |
| Task resolved before code fix | Merge checks pass while bug persists. | Read updated diff, verify fix, then resolve. |
| Approval granted on stale commit | Author pushed edits after review. | Inspect files changed since last review and verify build again. |
| Too many default reviewers | Waiting on many people with diluted accountability. | Pick true owners, tune CODEOWNERS and review load. |
| Drafts counted as slow PR reviews | Skewed review turnaround metrics. | Separate Draft/Ready; measure SLO from Ready time. |
| Stacked PR retargeted wrongly | Diff shows duplicate commits or stray files. | Inspect commit graph/diff; handle squash/rebase/cherry-pick carefully. |
| Green build yet authorization flaw remains | CI lacks trust-boundary/authorization tests. | Add domain tests and domain reviewers; never treat builds as absolute proof. |
| Disabling branch restrictions to merge fast | Team controls weakened. | Follow approved incident exception process with evidence. |
| Reviewer lacks repo access | Cannot open PR or comment. | Check memberships/permissions; never share credentials. |
| PR screenshots/logs expose secrets | Sensitive data leakage risk. | Revoke/rotate exposed secrets, scrub per process, and audit history. |

## 15. Hands-on Exercise: Turning a Large PR into Reviewable PRs

**Environment:** A **lab** repository in Bitbucket Cloud, e.g. `training-team/payment-lab`, with a stable `main` branch and hypothetical requirement `PAY-218`. Instructor prepares a diff containing three parts: renaming a payment function, fixing duplicate-payment prevention logic, and adding metrics/logs.

### Part A — Assess Scope

1. Inspect `git diff --stat origin/main...HEAD` and `git diff origin/main...HEAD`.
2. List which files/commits belong to refactor, behavior change, and observability.
3. Describe risks for each group and specify which tests must accompany the code.
4. Propose two or three independently reviewable PRs with dependency order if needed.
5. Explain when tests must ship alongside code so the target branch stays green.

### Part B — Create Small PRs

1. Create a branch for the **refactor PR** from the right base, touching only relevant files and behavior-preserving tests.
2. Push the branch, create the PR on Bitbucket, and fill Description from the template.
3. Self-review Files changed, record changed file/line counts, and justify why the PR is small enough.
4. If the follow-up PR depends on the unmerged refactor, branch from the refactor branch and open a PR targeting the **refactor branch**; document the dependency clearly.
5. Complete behavioral changes and tests; transition the PR to Ready once criteria are met.

### Part C — Reviewer Applies Checklist

1. A permitted team member opens **Your work → Pull requests to review**, reading Description and diff.
2. Mark viewed files, add at least one **QUESTION** comment and one valid **BLOCKER** Task **only if the lab actually contains a real bug**.
3. Author replies, pushes commits, and runs tests; reviewer inspects changes since last review.
4. Check merge checks for approvals, unresolved tasks, and builds. Distinguish warnings from enforcement.
5. Merge in the lab repo only when permissions and checks pass, or record **NOT MERGED – unmet conditions**.

### Part D — Evaluate and Improve Conventions

1. Record time from Ready to first meaningful review and review cycle count in the lab.
2. Identify one item in the Description/checklist that still triggered back-and-forth questions.
3. Propose one improvement: template, lint, tests, CODEOWNERS, or scoping.
4. Never use single-exercise data to rank individual reviewers or developers.

**Report template:**

~~~text
Workspace / Repository: ...
Issue / goal: ...
Source / destination branches: ...
PR list and dependency relations: ...
Substantive file/line stats per PR: ...
Rationale for split: ...
Tests executed and actual status: ...
Domain reviewers: ...
High-risk criteria: ...
Comments / Tasks created: ...
Outcome after author updates: ...
Merge checks: recommend / enforce / N/A
Ready time / first meaningful review: ...
Merge result: Merged / Not merged / Blocked
Lessons or conventions to update: ...
~~~

### Evaluation Criteria

| Criterion | Passing when |
| --- | --- |
| **Scope** | PR has one goal, drops unrelated edits, and provides sufficient context. |
| **Size** | Explains why the diff is reviewable, beyond citing raw line counts. |
| **Safety** | Appropriate tests/behavior/rollout without dangerous intermediate states. |
| **Description** | Includes goal, tests, risks, dependencies, and reviewer guidance. |
| **Review** | Uses actionable comments and Tasks, separating blockers from suggestions. |
| **CI and permissions** | Verifies right builds/checks/branch restrictions; no bypassing on failures. |
| **Dependencies** | For stacked PRs, target comparison makes sense and avoids parent diff noise. |
| **Post-check** | Records decisions and process improvements without sharing sensitive data. |

## 16. Summary

- **Small, contextual, verifiable PRs** beat PRs that merely have "few lines" yet lack tests or split unsafely.
- Split requirements by **goal, risk, functional slice, and dependencies**; separate refactors from behavioral edits when helpful.
- Authors must **self-review**, document tests/risks/rollback in Description, and use **Draft** before Ready.
- Reviewers should align on **correctness, security, compatibility, tests, performance, maintainability, and operations**; give specific, respectful, severity-tagged feedback.
- Bitbucket offers **Files changed, Viewed, comments/tasks, Start review/Finish Review, CODEOWNERS/default reviewers, and merge checks** to support the workflow; verify which rules are enforced per plan and actual settings.
- With stacked PRs, check **destination branch, diff after parent merge, and Squash strategy** to avoid bundling unintended edits.
- Use review metrics to **improve team workflow**, never treating PR count, line count, or isolated response times as individual scorecards.

## Official References

- [Atlassian — Create a pull request](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/)
- [Atlassian — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/)
- [Atlassian — Draft pull requests](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/)
- [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Atlassian — Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/)
- [Atlassian — Set up and use code owners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-code-owners/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/)
- [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/)
- [Git — git-diff documentation](https://git-scm.com/docs/git-diff)
