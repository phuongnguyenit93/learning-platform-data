# Searching Source Code Using Scopes and Supported Modifiers in Bitbucket

## Learning Objectives

After this lesson, learners can:

1. Open **Code Search** in Bitbucket Cloud and select the right search scope: a single repository or accessible repositories within a workspace.
2. Use keywords, phrases, and supported modifiers such as `repo:`, `path:`, `extension:`, `lang:`, and `forks:true` to locate declarations, usages, or related configuration files.
3. Combine conditions using **AND, OR, NOT** operators, group conditions with parentheses, and distinguish modifier wildcards from keyword wildcards.
4. Explain important limitations of Code Search, especially that it **searches only the default branch** and **returns only content the user has permission to view**.
5. Transition from search results to reading code, checking branches/commits, pull requests, and Git history, and use local search tools when web features fall short.

This lesson belongs to the **Code Browsing and Editing** chapter of the **COLLABORATION_BITBUCKET** module. Finding the right code helps learners understand a repository before creating branches, fixing bugs, opening pull requests, conducting code reviews, and checking impacts on Bitbucket Pipelines, webhooks, runners, or team releases.

> **Scope:** The following examples target **Bitbucket Cloud** and the Code Search interface described by Atlassian in the references at the end of this lesson. Bitbucket Data Center, newer UI iterations, or AI/Rovo search features may have different syntax and scopes. Workspace, repo, file, and function names below are **hypothetical**; use resources you are authorized to access. This lesson does not require modifying production code.

## 1. Choosing the Right Type of Search

Suppose an e-commerce system has repositories `checkout-api`, `catalog-api`, and `shared-libraries`. The team wants to know **which function validates order quantity before checkout**, but does not yet know which repo contains it.

Several actions are broadly referred to as "search," yet serve different goals:

| Need | Appropriate Tool | Scope / Output |
| --- | --- | --- |
| Find a repository by name | Bitbucket search bar or **Repositories** page | List of matching repositories accessible to the user. |
| Find strings/functions in source code | Bitbucket **Code Search** | Files containing the term within the selected workspace/repo scope, primarily on the default branch. |
| Find file or directory names | In-repo file finder or query by file name/`path:` | File locations by name/path. |
| Find changed snippets in a PR | **Files changed → Search changes** | Code lines appearing in the **PR diff**, not the entire codebase. |
| Search on a feature branch or in Git history | `git grep`, `git log`, `git blame` on a clone | Content at a specific revision/branch or change history. |
| Search in the working tree with editor tools | IDE search or `rg` if installed | Includes uncommitted local content, depending on tool and ignored files. |

**Good workflow:** Start with the narrowest reasonable scope; expand to the workspace if the repo is unknown; after finding a file, confirm the **branch and commit** before drawing conclusions about current system behavior.

```mermaid
flowchart TD
    A["Need to find a function,<br/>string, or file"] --> B{"Know the repository yet?"}
    B -- "Yes" --> C["Search Code within the repository"]
    B -- "No" --> D["Search across accessible workspace"]
    C --> E["Add repo/path/<br/>extension/lang"]
    D --> E
    E --> F{"Matching results?"}
    F -- "Yes" --> G["Open file and inspect<br/>branch, commit, context"]
    F -- "No" --> H["Check permissions, indexed<br/>branch, keywords"]
    H --> I["Try another query or<br/>search local Git"]
    I --> G
    G --> J["Cross-check with PRs,<br/>tests, and DevOps impact"]
```

## 2. Search Scopes in Bitbucket Cloud

### 2.1. Searching from a Workspace

Within your team's workspace, the search box can return code from **repositories in that workspace that the account has permission to view**. This is useful when you do not yet know which component holds the target logic, such as `OrderValidator` possibly being defined in a shared library.

Basic steps:

1. Sign in to Bitbucket Cloud with an authorized account.
2. Switch to the **right workspace**.
3. Select the **Search Bitbucket** box in the navigation bar, or press `/` when keyboard shortcuts are enabled.
4. Enter relevant keywords; observe repo suggestions, result types, and the active scope.
5. Use `repo:` or `path:` modifiers to narrow results when too many matches appear.

When the repository is unknown, do not specify `repo:` upfront using a guessed name. Search keywords first, inspect the list of repos in the results, and then restrict to likely repos.

### 2.2. Searching Inside a Single Repository

Once you know the repo, open that repository and select the search box. According to Bitbucket Cloud documentation, inside the repo search UI, the dropdown often defaults to **Files**; select **Code** to search inside code content. Label names may vary by UI iteration.

Example while inside `checkout-api`:

```text
OrderValidator
```

Results are restricted to the **currently open repository**. If you want to search the same name across multiple repositories, switch back to workspace scope or use a multi-repo filter.

**Do not confuse "Files" with "Code":** Files mode focuses on matching file names/paths; Code Search searches for terms occurring inside file contents and can also help find files by name.

### 2.3. Scope Does Not Equal Access Permission

Workspace-wide search **does not bypass repository permissions**. Private repos where you lack Read access will not appear simply because you know the workspace name or typed an exact keyword. If you know a colleague found a file that you cannot see, check:

- Are you in the right workspace/account?
- Does the repo belong to that workspace, and do you have **Read** permission?
- Does the target string exist on the **default branch** indexed by Code Search?
- Is that file supported/indexed, and has it updated since the latest push?

Never ask for or share someone else's account/token to broaden search results. Code read access must follow workspace policy and job requirements.

## 3. Searching by Keywords and Exact Phrases

### 3.1. Single Keyword

If you remember a class or function name, start with a highly distinctive term:

```text
OrderValidator
```

Or a related constant name:

```text
INVALID_QUANTITY
```

Specific keywords are generally more useful than `order` because they reduce irrelevant files. In some cases, a term may appear in a file name, comment, or doc: open the result to determine whether it is actually a **definition**, a **call site**, or an illustrative example.

### 3.2. Multiple Words and Phrases

Under current syntax, plain words placed next to each other require all words to appear in the file, **without requiring them to be adjacent**:

```text
retry payment
```

If you need words to appear in exact order as a phrase, use double quotes:

```text
"payment failed"
```

Do not treat phrase search as semantic function analysis. A file containing `payment failed` inside a comment can also match; read the code to verify actual handling.

### 3.3. Searching by File Name

A query like:

```text
package.json
```

can help locate files with that name. However, a file name query can also match code content; a result does not prove a file named `package.json` resides in the expected folder. Combine with `path:` or open the result to inspect the path.

## 4. Supported Modifiers

In Bitbucket Cloud, a search modifier has the form **`key:value`**. The `key` name is case-sensitive, so use `repo:`, not `REPO:`. According to current Code Search guidance, the following groups are supported:

| Modifier | Example | Meaning |
| --- | --- | --- |
| `repo:` or `repository:` | `repo:checkout-api OrderValidator` | Only the repo with slug `checkout-api`. |
| `path:` | `path:src OrderValidator` | Only files whose path matches the segment `src`. |
| `extension:` | `extension:ts OrderValidator` | Only files with the `.ts` extension. |
| `lang:` or `language:` | `lang:javascript retry` | Only files belonging to the recognized language. |
| `forks:true` | `forks:true payment` | Includes results from forked repos; forks are excluded by default. |

**Important limitation:** Bitbucket Cloud documentation for the new search experience notes that **the project-level modifier is being rebuilt**. Do not treat `project:COMMERCE` as a modifier guaranteed to be supported. If you need to search within a project, identify its repos via the Repositories/Project UI and search using one or more appropriate `repo:` filters.

### 4.1. Filtering the Exact Repository

```text
repo:checkout-api OrderValidator
```

Searches inside the repository whose slug **exactly matches** `checkout-api`. Without wildcards, `repo:checkout` does not automatically match `checkout-api`.

To search repositories prefixed with `checkout-`:

```text
repo:checkout-* OrderValidator
```

For identically named results across different workspaces, start in the **right workspace** and verify the result path. `repo:` uses the repository slug, not the project's display name.

### 4.2. Filtering by Path

Example:

```text
path:src OrderValidator
```

Finds files with a **path segment** matching `src` and containing `OrderValidator`. If you only want files in paths with two consecutive segments:

```text
path:src/main OrderValidator
```

**Standard matching is not arbitrary substring matching:** `path:mai` does not match segment `main`; for file names, specify the full name and extension, e.g., `path:OrderValidator.ts`. When you want an approximate pattern, use valid `path:` wildcards:

```text
path:*/src/*/handlers/* validate
```

In `path:` wildcard patterns, `*` matches a character sequence that may include `/`; `?` matches exactly one character. Review patterns carefully to avoid accidentally excluding files.

### 4.3. Filtering by Extension and Language

```text
extension:ts OrderValidator
```

**Do not include a dot** in the extension value: write `extension:go`, not `extension:.go`.

Filtering by language:

```text
lang:typescript OrderValidator
```

Languages are detected by the system and mapped to file extensions; the `lang:` filter **is unrelated to the "Language" field shown in repository settings**. One language may map to multiple extensions. If you are unsure whether a language alias is supported, start with the specific file `extension:`.

### 4.4. Forks

```text
forks:true retry
```

According to current documentation, `forks:true` is a **top-level modifier**, accepts only `true`, and cannot be grouped with other modifiers via `AND`, `OR`, or negation. If you do not need code from forked repositories, leave the default behavior that excludes forks to reduce noise.

## 5. Combining Modifiers and Operators

### 5.1. Multiple Modifiers Implicitly Combine with AND

```text
repo:checkout-api path:src extension:ts OrderValidator
```

Meaning: find files **belonging to `checkout-api`**, having a path matching `src`, having extension `.ts`, and containing `OrderValidator`.

You can write `AND` between modifiers, though it is optional:

```text
repo:checkout-api AND extension:ts OrderValidator
```

Key distinction: `AND`/`OR`/`NOT` are used with **modifiers**, not placed arbitrarily between plain keywords like Boolean expressions in a grep tool.

### 5.2. OR Across Multiple Repositories

Valid query:

```text
OrderValidator (repo:checkout-api or repo:shared-libraries)
```

This searches in **either** repo. Writing:

```text
repo:checkout-api repo:shared-libraries OrderValidator
```

will not produce expected results, because the implicit condition requires a file to simultaneously belong to **two different repositories**.

Combining multiple OR groups:

```text
OrderValidator (repo:checkout-api or repo:shared-libraries) (extension:ts or extension:js)
```

Meaning: code containing `OrderValidator` inside either of the two repos and in either `.ts` or `.js` files. Inside parenthesized conditions, write operators explicitly; `(repo:A repo:B)` is not valid grouping.

### 5.3. Excluding with NOT or Minus Sign

To search code while excluding files with path `test`:

```text
OrderValidator repo:checkout-api NOT path:test
```

Conceptually equivalent to:

```text
OrderValidator repo:checkout-api -path:test
```

To exclude two repositories:

```text
OrderValidator -(repo:old-checkout or repo:checkout-sandbox)
```

**Do not write `NOT OrderValidator`** intending to negate a keyword, because negation operators in this syntax apply to **modifiers**, not free-text keywords.

### 5.4. Distinguishing Modifier Wildcards from Keyword Wildcards

Valid inside modifiers:

```text
repo:payment-* retry
path:*/styles/*.css class
```

Not supported to expand keyword content:

```text
retr*
val?date
```

Bitbucket Code Search does not support regular expressions in code query strings. If you need regex or complex multi-pattern searches, consider `rg`/`git grep` on an authorized local clone.

### 5.5. Quick Reference: Valid Syntax and Common Mistakes

| Query | Assessment | Reason |
| --- | --- | --- |
| `repo:checkout-api validate` | Valid | Restricts to one repo, searches keyword. |
| `extension:ts path:src validate` | Valid | Combines two modifiers with AND. |
| `validate (repo:checkout-api or repo:catalog-api)` | Valid | OR between two modifiers of the same type. |
| `validate -extension:md` | Valid | Excludes Markdown files from results. |
| `REPO:checkout-api validate` | Invalid | Modifier keys are case-sensitive. |
| `extension:.ts validate` | Invalid value | Use `extension:ts`, without the dot. |
| `validate OR retry` | Not supported this way | OR is not used directly between two plain keywords. |
| `repo:A repo:B validate` | Usually yields unexpected results | Implicit AND requires the file to belong to both repos. |
| `project:COMMERCE validate` | Should not be relied on as guaranteed | Project modifier was not implemented in the new search experience at the time of reference. |

## 6. Practical Workflow: Finding Where Order Quantity Is Validated

### Context

A bug is reported: some orders with quantity `-1` bypass input validation. The team does not yet know whether the fix belongs in `checkout-api` or the `shared-libraries` library. You have Read permission on both repositories and are asked to **locate the code**, not edit it directly.

### Step 1 — Search Meaningful Keywords

At the workspace scope, try:

```text
INVALID_QUANTITY
```

If nothing turns up, try the function/type name:

```text
OrderValidator
```

Do not type dozens of broad keywords at once. Use known error codes, functions, endpoints, or user messages to improve your odds of identifying relevant code.

### Step 2 — Narrow Down Repositories

Once results cluster around two repos:

```text
OrderValidator (repo:checkout-api or repo:shared-libraries)
```

Read the repo slugs in the results; avoid confusing example code in `checkout-tests` with the active definition in `checkout-api`.

### Step 3 — Filter Path and Extension

If the service uses TypeScript:

```text
OrderValidator repo:checkout-api path:src extension:ts
```

If you need to see tests referencing the same symbol:

```text
OrderValidator repo:checkout-api path:test
```

Getting no results from `path:test` could happen because the repo uses `tests` or `__tests__`. Observe the actual directory layout before concluding "there are no tests."

### Step 4 — Open the File and Inspect Context

For the located file, record:

1. **Workspace, repository slug, and file path**, e.g., `src/orders/order-validator.ts`.
2. **Viewed branch**; standard Code Search indexes the default branch.
3. Function/class name and role: declaration, call site, error handling, or test.
4. **Call sites** and input edge cases to examine.
5. Commit SHA or link to the specific revision when sending evidence to reviewers.

Do not read only a single matched line and immediately assume it is the bug site; the function could be a wrapper, a comment, or unused code.

### Step 5 — Cross-Check PRs and CI/CD

If you find that `OrderValidator` resides in a file recently edited in an unmerged PR:

- Open the PR, inspect **Files changed** and **source/destination** branches.
- Use **Search changes** if you need to find a string inside the **PR diff**.
- Read review discussions, test status, and the latest related commits.
- If the change affects pre-checkout validation paths, check unit/integration tests, Bitbucket Pipelines results, and staging environment impact.

For production bug reports, cross-check the commit/tag **actually deployed**; code on the default branch does not necessarily match the running artifact.

### Step 6 — Record Investigation Findings

A note can include:

| Field | Illustrative Example |
| --- | --- |
| Repository | `checkout-api` |
| File | `src/orders/order-validator.ts` |
| Symbol | `OrderValidator.validateQuantity` |
| Revision | Checked commit SHA or link |
| Finding | Function is called from order creation flow; verify tests for negative values |
| PR Link | Validation fix PR (if any) and CI status |
| Limitation | Production running version not yet verified |

Recipients of the note can open the exact code, test hypotheses, and decide on changes via branch, PR, and review.

## 7. Limitations to Understand Before Trusting "No Results"

According to the referenced Bitbucket Cloud Code Search guide:

| Limitation | Practical Consequence | Mitigation |
| --- | --- | --- |
| **Searches default branch only** | Code only on a feature branch does not appear in standard Code Search. | Select the branch in the UI to view files or search by revision in local Git. |
| **Indexes files smaller than 512 KB** per current docs | Large files may be skipped in results. | Open the file directly or search in a clone; verify actual version limits. |
| **No `*`/`?` wildcards on keywords** | `handl*` cannot substitute for trying distinct keywords. | Use full terms or local tools supporting patterns. |
| **No regular expressions** | Cannot use `[A-Z]+` or complex grep-like expressions in queries. | Use `rg` or `git grep`. |
| **Case-insensitive for most terms** | Results may include casing variants. | Inspect matched locations; note that `repo:`/`path:` wildcards are case-sensitive. |
| **Restricted by view permissions** | No results from private repos without granted access. | Request valid Read permission or ask the owner to look up. |
| **Index updates may not be instant** | Recently pushed commits may not appear immediately. | Inspect the branch/commit directly, then retry later. |
| **Forks excluded by default** | May miss code in forked repositories. | Use `forks:true` only if searching forks is genuinely needed. |

**Do not conflate limits across documentation versions:** If an older Knowledge Base article cites different file sizes, query lengths, or rules, prioritize current Code Search docs and verify behavior in your live workspace.

### 7.1. No Results Does Not Mean Code Does Not Exist

Suppose you search for `feature/payment-retry` in Code Search before the new feature is merged into `main`. Failing to find `retryPayment` may stem from the **default branch limitation**, not because the feature branch lacks that code.

Similarly, an overly strict query like `repo:checkout-api path:test extension:go retry` may return empty because the repo uses `tests` and TypeScript. Relaxing modifiers step by step helps identify **which condition eliminated results**.

## 8. Searching Code on Other Branches and in Git History

When you need to inspect an unmerged feature branch or a released revision, clone the authorized repository and use local tools. This is **explicit revision-referenced search**, distinct from Code Search on the default branch.

### 8.1. Preparing a Clone

```bash
# Example URL; replace with the actual clone URL of your authorized repository
git clone git@bitbucket.org:devops-lab/checkout-api.git
cd checkout-api
git fetch origin
git branch -a
git status -sb
```

Use SSH/HTTPS according to team policy. `git fetch` updates remote-tracking references without auto-merging code into the checked-out local branch. Before searching, verify the right repo and confirm `origin/feature/payment-retry` actually exists.

### 8.2. Searching Strings on Default or Feature Branches

```bash
# Search a fixed string on the origin/main snapshot
git grep -n -F "retryPayment" origin/main -- src/

# Search on a feature branch if the remote-tracking branch exists
git grep -n -F "retryPayment" origin/feature/payment-retry -- src/
```

`-F` searches a **fixed string**, `-n` shows line numbers. `-- src/` restricts search to the `src` directory if it exists at that revision. When given a revision, `git grep` searches the tree of that specified revision, allowing comparisons across branches without checking them out.

If the directory is unknown, omit the `src/` filter:

```bash
git grep -n -F "retryPayment" origin/feature/payment-retry
```

For regex pattern searches supported by Git:

```bash
git grep -n -E "retry(Payment|Order)" origin/main -- src/
```

Check regex meaning carefully and quote strings appropriately for your shell. These are **local Git commands**, not Bitbucket web search syntax.

### 8.3. Searching in the Working Tree with ripgrep

If `rg` is installed:

```bash
rg -n "retryPayment" src
rg -n -g "*.ts" "retryPayment" src
```

`rg` is convenient for searching code **currently on disk** (which may include uncommitted edits) and supports regular expressions. Results depend on existing files, ignored files, and ripgrep configuration. `rg -g "*.ts"` filters local file globs, **different** from Bitbucket Code Search's `extension:ts` modifier.

### 8.4. Finding Commits That Added or Removed a String

```bash
git log --oneline -S"retryPayment" -- src/
```

`git log -S` finds commits where the **number of occurrences** of a string changed within the inspected history/path scope. It is useful for finding when a symbol was added or deleted, though not every edit containing the string appears if the occurrence count stayed the same.

If you know the target file to investigate:

```bash
git log --oneline -- src/payments/retry-service.ts
git blame -- src/payments/retry-service.ts
```

`git blame` links code lines to historical commits; always read diffs, PRs, and context before concluding root cause or responsibility.

> **DevOps Note:** When correlating with a production incident, search the exact **commit SHA/tag of the deployed artifact**, not only current `main`.

## 9. Searching Inside Pull Requests vs. Code Search

In a Bitbucket Cloud PR, the **Files changed** tab serves **code review**. Two useful operations are:

1. **Filter files:** Filters the file or directory list in the PR's file tree by name/path text; the UI may allow `!` to exclude matching files.
2. **Search changes:** Searches a string within **changed code lines of the PR diff**; select a result to jump to the corresponding line.

These two operations differ from workspace-wide Code Search:

| Question | What to Use |
| --- | --- |
| "Which repo declares this function?" | Code Search with workspace scope, `repo:`, and `path:`. |
| "Which file in this PR is named `validator`?" | Filter files inside the PR. |
| "Does this PR edit lines containing `retryPayment`?" | Search changes inside the PR. |
| "Does the function exist on an unmerged feature branch?" | Select the branch in the repo or run `git grep` on the branch revision. |
| "Who added a specific condition and in which commit?" | `git log -S`, `git blame`, then cross-reference PRs. |

Finding a line in a diff does not prove the destination branch already contains that change; check the PR status (open, merged, or declined) and the relevant SHA.

## 10. Security and Effectiveness When Searching Code

Searching is primarily a **read and trace** activity, yet directly relates to source governance:

- **Permissions:** Results reflect only repositories your identity can read. If cross-repo triage is needed, ask the appropriate maintainer to grant proper permissions.
- **Secrets:** Do not copy access tokens, private keys, or sensitive content into queries, public tickets, or result screenshots. If a secret is discovered in code, report through the right security channel to revoke and handle it; do not repost the secret value.
- **Branches and reviews:** Code Search may not yet include code in open PRs. When evaluating merge checks and tests, inspect the PR's source branch and commits.
- **Pipelines and configuration:** Finding `bitbucket-pipelines.yml`, job names, or deployment scripts is a starting point to understand CI/CD; do not conclude a pipeline succeeded from the config file alone.
- **Webhooks/runners:** Endpoint names, script files, or runner labels may appear in code, while execution permissions and secrets are usually managed outside the repository. Cross-check against the corresponding service settings.
- **Releases:** Tie findings to commit SHAs, test statuses, and deployed artifacts to avoid investigating the wrong version.

### 10.1. Checklist for Reliable Results

Before reporting "found the place to fix," verify:

1. Is the query in the **right workspace/repository** and using the right Code/Files mode?
2. Do you know the **branch and commit** of the opened file?
3. Is the file executable code, test, config, or merely documentation/comment?
4. Have you located **call sites** and related tests to evaluate impact scope?
5. Are there open PRs/commits currently modifying the same code section?
6. If production is impacted, have you cross-checked the deployed revision and pipeline results?
7. Do notes/evidence exclude sensitive data and stay restricted to authorized recipients?

## 11. Troubleshooting Common Search Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Searching `OrderValidator` yields nothing, yet a colleague sees it | Different workspace, different permissions, or code only on another branch | Check identity, repo, default branch, and Read permission. |
| `repo:checkout` fails to find `checkout-api` | Modifier requires exact slug when no wildcard is present | Use `repo:checkout-api` or `repo:checkout-*`. |
| `extension:.go` returns no results | Extra leading dot | Change to `extension:go`. |
| `REPO:checkout-api` produces an error | Modifier names are case-sensitive | Use `repo:checkout-api`. |
| `path:valid` misses `validator.ts` | Path segments do not match arbitrary substrings | Use the exact segment or an appropriate `path:` wildcard. |
| `repo:A repo:B` returns empty | Two repo conditions are implicitly ANDed | Use `(repo:A or repo:B)`. |
| `foo OR bar` does not work as expected | OR does not apply between free-text keywords | Search separately or combine supported modifiers. |
| Recently pushed code on feature branch is missing | Code Search indexes only the default branch | Open the branch directly or run `git grep` on that revision. |
| Very large file does not appear | Exceeds indexing limit | Open the file directly or search in an authorized local clone. |
| Searching a file name returns unrelated code | Name queries can also match file contents | Switch to Files mode or add `path:`, inspect paths. |
| Searching immediately after merge shows nothing | Indexing delay may occur | Confirm the commit is on the default branch, retry once index updates. |
| `project:` modifier does not work | Project modifier is unavailable in the new search experience | View the project's repo list and use `repo:` or workspace search. |

### Step-by-Step Diagnostic Procedure

1. Remove all modifiers and search **a single distinctive term** in the right workspace.
2. If results appear, add `repo:` then `path:`/`extension:` one modifier at a time; note which modifier drops results.
3. If no results appear, check Read permission, the default branch, and inspect the file directly in the Bitbucket UI.
4. If the file is on a non-default branch or requires regex/history, use a Git clone with the specified revision.
5. If the file is on the default branch, permissions and size limits are satisfied, and it still fails to index after waiting appropriately, provide verified details to an admin or Atlassian Support for investigation.

Do not alter repository permissions or disable branch protections just because Code Search returns no results.

## 12. Practice Lab: Finding Code Related to a Bug and Preparing Code Review

**Context:** A team has a sandbox workspace containing two hypothetical repositories: `checkout-api` and `shared-libraries`, holding TypeScript files illustrating an order processing flow. Learners are granted read access; code modifications are performed only on a demo branch if permitted.

### Part A — Determining Scope

1. Open Bitbucket Cloud and select the right workspace.
2. Search the keyword `OrderValidator` across workspace scope.
3. Open `checkout-api` specifically, selecting **Code** search rather than only filtering Files.
4. Compare the scope and results of both searches; explain when workspace-level search is necessary.

### Part B — Filtering and Explaining Queries

Run or analyze the following queries (adjust terms to fit sandbox code):

```text
OrderValidator
OrderValidator repo:checkout-api
OrderValidator repo:checkout-api path:src
OrderValidator repo:checkout-api extension:ts
OrderValidator (repo:checkout-api or repo:shared-libraries)
OrderValidator repo:checkout-api NOT path:test
```

For each query, record its **goal, scope, actual count/locations**, and the reason if no results appear. Do not fabricate match counts; results depend on your class repository contents.

### Part C — Cross-Checking Revisions

1. Select a relevant file, recording its path and commit SHA.
2. Check whether a demo feature branch contains related changes.
3. If a clone is available, run `git grep -n -F` on `origin/main` and the demo branch; note differences.
4. Open a demo PR if one exists, and use **Search changes** to see whether the PR edits that symbol.
5. Describe tests to verify before merging and how to confirm the commit was deployed (if the lab includes a demo pipeline).

### Part D — Investigation Summary

Write a short note for reviewers containing:

- Checked repo, path, branch/commit.
- Declaration/call-site locations and why they appear relevant.
- Related PRs or tests (if any).
- Unverified items: production code, live data, tests, or access permissions.
- Do not attach secrets or code screenshots that recipients are not authorized to view.

### Completion Criteria

| Criterion | Indicator of Completion |
| --- | --- |
| Accurate scoping | Distinguishes workspace, repository, and PR diff search. |
| Modifier syntax | Correctly uses `repo:`, `path:`, `extension:`/`lang:`; knows OR/NOT apply to modifiers. |
| Limitation awareness | Accurately states default branch indexing, read permissions, and indexing limits. |
| Code tracing | Records path, branch, SHA, and function context rather than pasting a single matched line. |
| Alternative tooling | Knows to use `git grep`/`rg` for other branches or regex. |
| Safe collaboration | Provides sufficient evidence for reviewers/CI without exposing secrets. |

## 13. Self-Check Questions

**1. How does workspace search differ from single-repository search?**  
At the workspace level, search finds code across repositories your account can access within that workspace; inside a repository, scope is limited to that open repo and its paths.

**2. Which syntax restricts code to the `checkout-api` repo and TypeScript files?**  
Example: `repo:checkout-api extension:ts OrderValidator`.

**3. Why does `repo:checkout-api repo:catalog-api foo` usually return no results?**  
Because modifiers combine with AND by default. Use `foo (repo:checkout-api or repo:catalog-api)` to search either repo.

**4. Does `path:main` match the `src/main` directory?**  
Yes, because `main` is a complete path segment; however, `path:mai` will not match `main`.

**5. Can `OR` be used between two keywords like `login OR logout`?**  
Not in the documented Code Search syntax; `OR` is used between modifiers. Search the two terms separately or adjust modifiers appropriately.

**6. Why are files existing only on a feature branch not returned by Code Search?**  
Because standard Code Search in Bitbucket Cloud indexes the repository's default branch, not all branches automatically.

**7. When you need to search a string on a specific revision, which Git command is helpful?**  
`git grep -n -F "string" origin/branch-name` on an authorized, fetched clone.

**8. Is `Search changes` in a PR the same as repository-wide Code Search?**  
No. It searches only within the current PR's diff; Code Search searches code across workspace/repo scope and Bitbucket's index.

**9. Are empty search results enough to conclude code does not exist?**  
No. It could be due to wrong scope, insufficient permissions, wrong modifiers, oversized files, another branch, or an unrefreshed index.

**10. Why must you verify the commit SHA before describing a production bug?**  
Because the default branch may have changed, whereas production runs an artifact built from a different commit/tag.

## References

- [Search in Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/search-in-bitbucket-cloud/) — Workspace/repository scopes, `repo:`, `path:`, `extension:`, `lang:`, `forks:true` syntax, operators, and search limits. Primary reference for current syntax.
- [Review code in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/) — Finding files and searching changes in a PR's Files changed tab.
- [Keyboard shortcuts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/keyboard-shortcuts/) — Keyboard shortcuts available in the Bitbucket UI.

## Summary

To search code effectively in Bitbucket, **choose the right scope**, start with a meaningful keyword, and add supported modifiers like `repo:`, `path:`, `extension:`, and `lang:`. When combining multiple repos or file types, use **OR between modifiers** and watch out for the default AND rule. Always remember that standard Code Search searches the **default branch** and returns only content you are authorized to view; empty results do not prove code is absent. For feature branches, regex, or history, use local Git and record **path, branch, commit SHA, PR, and test evidence** to support safe code reviews and releases.
