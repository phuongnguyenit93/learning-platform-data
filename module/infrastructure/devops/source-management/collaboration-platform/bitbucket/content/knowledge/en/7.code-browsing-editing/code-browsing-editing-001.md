# Browsing the Directory Tree and Switching Branches or Tags in the UI

When assigned to review a pull request or investigate a bug that appeared in a release, developers often need to **view the exact file at the exact source code version**. In Bitbucket, simply opening the repository name is not enough: the file `src/config.ts` on the `main` branch may differ from that on the `feature/new-checkout` branch or the `v1.2.0` tag. The Bitbucket Cloud **Source** page lets you browse the repository structure directly in the browser, open files, and select versions to inspect without having to clone the entire repository.

This lesson belongs to the **COLLABORATION_BITBUCKET** module on collaborative development using workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security. The main content targets **Bitbucket Cloud**; the UI and menu layout of **Bitbucket Data Center** may differ.

## 1. Learning Objectives

After this lesson, learners can:

1. Open the right repository and identify the components on the **Source** page.
2. Browse the directory tree, filter by file name, open file contents, and observe file paths and history.
3. Select a different branch in the UI and inspect structure/files that vary by branch.
4. Locate a release tag and read the source code state at the corresponding tag or commit.
5. Distinguish **branch**, **tag**, **commit**, and **default branch** states when viewing on the web.
6. Share links pointing to the exact code version, and recognize limitations due to access permissions and files not tracked by Git.

## 2. Understanding What Is Being Viewed

Git stores history as **commits**. Each commit identifies a snapshot of the repository content at that point in time; each **branch** is a reference that can move to new commits, while a **tag** is typically used to mark a specific release version. The Source page displays **the directory tree at the commit to which the selected reference points**, not the work-in-progress state on someone else's machine.

| Concept | Meaning when browsing in Bitbucket | Does it change with new commits? |
| --- | --- | --- |
| **Default branch** | The branch chosen by the repository as the default when opening Source, e.g. `main` or `develop`. | Yes; when the branch receives new commits, the default Source content changes. |
| **Feature branch** | A dedicated development branch, e.g. `feature/new-checkout`. | Yes; developers can push additional commits. |
| **Tag** | A version-named reference, e.g. `v1.2.0`, typically used to look up a release. | By convention it should remain stable; in Git terms it can still be replaced/moved or deleted if permissions and policies allow. |
| **Commit SHA** | The identifier of a specific commit, e.g. `9c2e7d1...`. | Does not change the content of the identified commit; suitable for creating stable reference links. |

> **Important:** Selecting a branch or tag in the browser only changes **the version currently being viewed on the web**. This action does not run `git switch`, does not switch branches in your local clone, does not create a commit, and does not trigger a merge or release.

```mermaid
flowchart LR
    A["Repository<br/>checkout-api"]
    B["Branch main<br/>→ commit C3"]
    C["Branch feature/new-checkout<br/>→ commit C4"]
    D["Tag v1.2.0<br/>→ commit C2"]
    E["File tree at C3"]
    F["File tree at C4"]
    G["File tree at C2"]
    A --> B
    A --> C
    A --> D
    B --> E
    C --> F
    D --> G
```

The diagram is a conceptual example. A file that only exists in commit C4 will appear when selecting the feature branch, but may **not exist** when selecting `main` or the `v1.2.0` tag.

## 3. Opening a Repository and Identifying the Source Page

Suppose a company has workspace `acme-eng`, project `PAYMENTS`, and private repository `checkout-api`. These names are for illustrative purposes only; learners should use real resources to which their team has granted access.

### 3.1. Opening the Right Repository

1. Sign in to **Bitbucket Cloud** at `https://bitbucket.org` with an authorized account.
2. Select your team's workspace, find the appropriate project, and open the `checkout-api` repository. If there are multiple repositories with similar names, verify **workspace + repository slug**.
3. In the repository navigation area, select **Source**. Depending on the UI version, the navigation item may be on the left or in the repository menu.
4. Check the repository name and the **currently selected branch/tag** above the file list before opening a path.

Hypothetical repository address:

```text
https://bitbucket.org/acme-eng/checkout-api
```

For a private repository, users without read permission may encounter a not-found or access-denied message. **Knowing the URL does not mean having permission to read the code.** Members typically need **Read** permission or higher on the repository or inherited permission from the project.

### 3.2. Common Areas on the Source Page

| UI Area | Purpose | What to Check |
| --- | --- | --- |
| **Workspace / repository name** | Confirms the repository being viewed. | Avoid confusing repositories with similar names. |
| **Branch selector** | Switches branches and, depending on the UI, selects other references. | Does the currently selected branch match the requirement? |
| **Directory tree / file list** | Opens folders and views files at the selected version. | Which path and version does the file belong to? |
| **Filter files** | Filters by **file name** while browsing. | Do not confuse name filtering with searching for strings inside code content. |
| **Breadcrumb / path** | Shows the current directory level and allows returning to parent directories. | Is the path pointing to the right location to inspect? |
| **File content** | Views code, text, or supported previews. | Is the file plain text and tracked by Git? |
| **History / Diff / Commits** | Looks up file changes or commits. | Do you want to view a single snapshot or compare changes? |

The names and positions of some buttons may be adjusted by Atlassian. Rely on the **function** and nearest label in the live UI rather than memorizing button coordinates from an old screenshot.

## 4. Browsing the Directory Tree and Opening Files

The example repository has the following structure on the `main` branch:

```text
checkout-api/
├── README.md
├── package.json
├── package-lock.json
├── bitbucket-pipelines.yml
├── docs/
│   ├── architecture.md
│   └── api-contract.md
├── src/
│   ├── index.ts
│   ├── config.ts
│   └── checkout/
│       ├── calculate-total.ts
│       └── validate-cart.ts
└── test/
    └── checkout.spec.ts
```

### 4.1. Navigating from the Root Directory to the Target File

1. Open **Source** and select `main` in the branch selector.
2. At the root directory, click `src` to open its subdirectory list.
3. Click `checkout`, then select `validate-cart.ts`.
4. Read the path/breadcrumb to confirm the file: `src/checkout/validate-cart.ts`.
5. Read the displayed content, using line numbers if you need to discuss a specific code snippet.
6. Use the breadcrumb or navigation path to return to `src` or the repository root.

These steps are **read-only code inspection**; they do not modify commits or create pull requests. When clicking into a folder, you are moving within the **same snapshot**; when selecting a different branch/tag, you are requesting to display a **different snapshot**.

### 4.2. Filtering File Names and Searching Code Content Are Two Different Tasks

If you know the file name but do not remember its directory, use the **Filter files** field on Source to search by name. For example, search for `validate-cart.ts` or `package.json`. File name filtering is useful when a repository has many directories.

If you need to search for **characters inside the content** such as `calculateTotal`, use Bitbucket's **Code search** capability when available in the UI and within your permissions/plan scope. Bitbucket Cloud may allow selecting **Files** or **Code** search types in the search box. Search results and indexing capabilities may differ from what the Source page currently displays.

| Need | Appropriate Approach |
| --- | --- |
| Know `README.md`, want to open it quickly. | Source → Filter files → select the file name. |
| Want to see what `src/checkout` contains. | Source → open the directory and inspect its subtree. |
| Want to find call sites of `calculateTotal(` in the code. | Code search; verify the returned branch and file. |
| Want to view only the files changed by a PR. | Pull requests → target PR → **Files changed**; this is a diff, not the full code tree. |
| Want to view the repository content at a specific commit. | Use the commit on the Commits page or a Source URL referencing the commit SHA. |

### 4.3. Files That May Not Appear or Cannot Be Previewed

- **Uncommitted or unpushed files:** Files only on a personal machine are not yet in Bitbucket Source.
- **Files excluded from Git:** Directories like `node_modules/`, `.env` files, or files in `.gitignore` typically do not appear if they have never been tracked by Git. `.gitignore` itself may be present in the repository.
- **Empty directories:** Git does not track empty directories independently, so a directory containing no committed files will not appear.
- **Binary files, very large files, or Git LFS files:** The preview viewer may not render the full content; seeing an LFS pointer or a download option does not mean binary data has been lost.
- **Git submodules:** May be presented as a reference to another repository/commit rather than a regular directory of files in the current repository.
- **Files deleted on the selected branch:** May still exist at an earlier commit/tag; switch versions to look them up.

When a file is not found, check **path → branch/tag → commit → access permissions** before concluding that the file does not exist.

## 5. Switching Branches in the Source UI

This is the most common use case when wanting to verify code that a team member recently pushed but has not yet merged into `main`.

### 5.1. Branch Selection Workflow

1. On the repository's **Source** page, open the **branch selector** above the file list.
2. Check the currently selected branch, e.g. `main`.
3. Find/select the branch to inspect, e.g. `feature/new-checkout`. If there is a search box, enter part of the branch name.
4. Wait for the Source page to re-render; verify the selected branch label.
5. Navigate again to `src/checkout/validate-cart.ts` and observe the content on the **feature branch**.
6. Select `main` again if you want to return to the directory tree of the main branch.

According to Atlassian documentation, branches pushed to the repository can be selected via the **branches dropdown** on the Source page. If the list is long, you can go to **Branches** in the repository navigation to filter, search, and open branch details. See also: [Atlassian — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/).

### 5.2. Example: A File Exists on a Feature Branch but Not Yet on main

Suppose on `main`:

```text
src/checkout/
├── calculate-total.ts
└── validate-cart.ts
```

But on `feature/new-checkout`:

```text
src/checkout/
├── calculate-total.ts
├── validate-cart.ts
└── checkout-controller.ts
```

After selecting the feature branch, the learner sees `checkout-controller.ts`. When switching back to `main`, that file is no longer in the displayed tree if it has not been merged yet. This is the expected result of viewing **two different Git snapshots**.

**Do not confuse with local operations:** Selecting a branch in Source does not update your local clone. When you want to run or edit code from that branch locally, you still need Git:

```bash
git fetch origin
git switch --track origin/feature/new-checkout
```

The commands above are **illustrative only**, assuming a local branch with the same name does not exist yet and the remote is named `origin`; if the branch already exists, use `git switch feature/new-checkout` after fetching. This lesson focuses on **viewing on the web**, so running Git commands is not required.

### 5.3. Relationship Between Source and Pull Requests

A pull request typically proposes bringing a **source branch** into a **destination branch**. For example:

```text
Source branch      feature/new-checkout
Destination branch main
```

- Opening Source at `feature/new-checkout` lets you view **the entire file tree of the source branch**.
- Opening Source at `main` lets you view **the entire file tree of the destination branch**.
- Opening **Pull requests → Files changed** lets you view **the diff between PR states computed in the PR context**, convenient for reviewing changed lines.

The two pages answer different questions. If you need to assess the impact of changes, use the PR diff; if you need to read related files that were not modified in the PR, browse the Source tree of the appropriate branch.

## 6. Selecting Tags and Viewing Source Code at a Release Version

### 6.1. What Point Does a Tag Mark?

Suppose the team created tag `v1.2.0` upon release. Afterward, the `main` branch received several more commits for `v1.3.0`. To find the **code of the released version**, you need to view the commit that tag `v1.2.0` points to, rather than reading the latest `main` by default.

| When viewing... | Content retrieved |
| --- | --- |
| `main` today | The current tip commit of `main`; may include post-release modifications. |
| `feature/new-checkout` | The tip commit of the active development branch; may contain unreviewed code. |
| `v1.2.0` | The commit pointed to by that version tag; suitable for verifying the release. |
| Specific commit SHA | The exact snapshot of the commit identified by the hash. |

Best practice: use **annotated tags** for releases when team processes require author, date, and message information. Although typically treated as stable milestones, **Git tags can still be deleted or moved** by an authorized Git operation; for strict traceability, also record the commit SHA and check your team's tag protection policy.

### 6.2. Finding a Tag in Bitbucket Cloud

According to official Atlassian guidance, there is a reliable way to locate a tag directly from the commit history:

1. Open the repository in Bitbucket Cloud.
2. Select **Commits** in the repository navigation.
3. Open the filter above the commit list.
4. Select the **Tags** tab; search for `v1.2.0`.
5. Select the tag to inspect. The commit list updates to that tag; open the target commit to determine the **commit SHA** and inspect details.
6. To view the entire tree at the release point, use the UI's ability to open Source by commit/ref or a Source URL referencing the commit SHA as shown in section 7.

If the current Source UI has a **Tags tab** in the ref selector, you can select `v1.2.0` directly there and verify the selected label. On UI versions without that tab, use **Commits → Tags** and then open the commit/Source as above. Menu layouts may change; do not confuse the Tags tab on the Commits page with the Branches page.

**Selecting a tag merely to view content** differs from **Create tag** (creating a new ref) or **Create branch from tag** (creating a new branch). For this lesson, only reading is needed, so do not create or modify tags.

### 6.3. Comparing Two Versions

If you want to know how `v1.2.0` differs from `v1.3.0`:

1. From the repository, open the **More actions (...)** menu or equivalent option.
2. Select **Compare branches or tags** if provided by the UI.
3. In the two ref selectors, choose `v1.2.0` and `v1.3.0` (or compare a tag with `main`).
4. Select **Compare**, and read the diff and commit list in the results.
5. Clearly note the **direction of the two comparison sides** before concluding which files were added or deleted.

Comparing versions helps evaluate changes between two releases. However, **a tag does not by itself prove that the code was deployed to production**: you must cross-check Pipelines results, release records, or your team's deployment system to confirm what version is actually running.

## 7. Sharing Links to the Exact File and Version

When discussing in PRs, Jira, design docs, or bug reports, a link pointing to `main` may change meaning after new pushes. Bitbucket Cloud has Source URLs with a structure that references a version (ref or commit SHA):

```text
https://bitbucket.org/<workspace>/<repo>/src/<commitish>/<path/to/file>
```

Where `commitish` can be a **branch**, **tag**, or **commit SHA**, and `path/to/file` is the path inside the repository. Hypothetical examples:

```text
# By branch: content may change when the branch receives new commits
https://bitbucket.org/acme-eng/checkout-api/src/main/src/checkout/validate-cart.ts

# By tag: usually stable when the team does not move tags
https://bitbucket.org/acme-eng/checkout-api/src/v1.2.0/src/checkout/validate-cart.ts

# By commit: illustrative hash example, not a real commit
https://bitbucket.org/acme-eng/checkout-api/src/9c2e7d1a/src/checkout/validate-cart.ts
```

**Prefer linking to the full commit SHA** when reviewing a bug requiring high traceability or writing audit documentation. Short hashes in examples are illustrative only; in practice, copy the link generated by the UI from the specific commit. For branches containing slashes (such as `feature/new-checkout`), **do not manually construct the URL string**; open the branch in the UI and copy the displayed URL to avoid encoding or path-parsing errors.

Bitbucket also allows linking to **one or more lines of a file** by selecting line numbers in the code view and copying the browser URL. When logging a bug:

```text
Repository: checkout-api
Ref: v1.2.0
Commit SHA: <actual SHA of the tag>
File: src/checkout/validate-cart.ts
Lines: 48-62 (if applicable)
Symptom: quantity validation logic allows negative values
```

Links remain subject to repository permissions; recipients **must have read access** if it is a private repository. Do not copy sensitive source code content into public documents just because a recipient cannot open the link.

## 8. Practice: Finding a File Across Three Source Code Milestones

**Context.** Team `PAYMENTS` has repository `checkout-api`. Release `v1.2.0` exhibits a cart total calculation bug. A developer has branch `feature/new-checkout` to fix the bug; the `main` branch has changed and may not match the code currently running in production.

### 8.1. Preparation

To perform this on a real repository, you need:

- An account with **Read permission** or higher on the repository;
- A repository with at least two branches and an appropriate tag/commit;
- Prior knowledge of the repository name and a path to inspect.

If your team does not have these refs yet, learners may practice **read-only** browsing on another authorized repository. Do not create branches/tags or edit files solely to satisfy this exercise without authorization.

### 8.2. Execution and Recording

**Task A — View current code on main.**

1. Open the repository and select **Source → main** (or the actual default branch).
2. Browse to `src/checkout/validate-cart.ts`.
3. Record the path, ref, displayed commit, and the logic to inspect.

**Task B — Inspect unmerged changes.**

1. In Source, switch the branch to `feature/new-checkout`.
2. Open the exact same path again.
3. Record whether the file still exists and how it differs from `main`.
4. If reviewing a specific PR, also open the PR's **Files changed** tab to see the diff of changes.

**Task C — Look up the released version.**

1. Go to **Commits → Tags**, and find `v1.2.0`.
2. Select the tag and identify the corresponding commit SHA.
3. Open the Source tree for that ref/commit; locate the same file.
4. Record the findings and share a link pinned to the commit SHA if filing a bug report.

Recording template table:

| Ref Viewed | Actual Commit SHA | File Exists? | Differences or Notes |
| --- | --- | --- | --- |
| `main` | Record during practice | Yes/No | Content on the main branch |
| `feature/new-checkout` | Record during practice | Yes/No | Unmerged changes |
| `v1.2.0` | Record during practice | Yes/No | Code at the release milestone |

**Expected outcome:** The learner locates a file across each ref, explains why the same path can contain different contents, and creates a link containing a commit SHA so teammates open the exact source code state.

## 9. Common Issues When Browsing Code

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| File found on feature branch but missing on main. | Not yet merged, path renamed, or file deleted on one branch. | Confirm the selected ref; check commits/PR diff to find the change. |
| Newly created local branch is not visible. | Branch exists only locally and was not pushed to remote; or viewing the wrong repository. | Check the creator's `git push` and verify workspace/repository; check Branches. |
| Release tag does not appear in Source selector. | Different UI filtering or tag not yet on remote. | Go to **Commits → Tags** to search; confirm the tag was pushed. |
| File disappears when selecting an old tag. | File did not exist at the tag's commit or was at another path. | Inspect the tag's snapshot and file history rather than assuming data loss. |
| Filter files cannot find a function name in content. | Filter files primarily filters by **file name**. | Use Code search to search inside code content. |
| Clicking a link fails to open a file in a private repo. | Recipient lacks permission or link points to a non-existent ref/path. | Check Read permission, commit SHA, repository slug, and path. |
| Page does not display a file preview. | Binary/too-large file, LFS, or browser error. | Check download availability and LFS info; try another browser or Git tooling when authorized. |
| Switched branch on the web, but terminal is still on main. | Selecting a branch in **Source** does not alter your local clone. | Use separate Git fetch/switch commands if you need to work locally. |
| Link pointing to main now shows different lines than during review. | The branch has advanced with new commits. | Share a permalink with the commit SHA and line numbers. |

### 9.1. Limitations to Remember

- The Source tree is a **snapshot of Git-tracked files** at the selected ref; it is not a file browser of the server running the application.
- A branch's state in Bitbucket reflects commits already **on the remote**, excluding unpushed local changes.
- A tag typically represents a release milestone, **not proof of deployment**.
- Read permission allows viewing code but does not grant permission to push or modify repository settings.
- Opening folders/files and switching refs to view are read operations; **Edit**, **Commit**, **Create branch**, **Create tag**, and PR actions may write changes and require dedicated permissions/workflows.
- `bitbucket-pipelines.yml` in Source shows **the configuration stored at that ref**; to know whether a job succeeded, check Pipelines at the exact commit/branch/tag.

## 10. Self-Check Questions

**Q1.** In Bitbucket Source, you are viewing `main` and switch to `feature/new-checkout`. Has local Git switched branches as well?  
**Answer:** No. This action only switches the snapshot displayed on the web and does not affect your local working tree.

**Q2.** You see `src/new-handler.ts` on the feature branch but not on main. What is the best conclusion?  
**Answer:** The two refs point to different Git states; the file may not be merged yet or may have been renamed/deleted on one branch. Check commits and PRs before concluding.

**Q3.** To find tag `v1.2.0` when the Source selector has no Tags tab, what navigation path is documented for Cloud?  
**Answer:** **Commits → filter → Tags → find and select `v1.2.0`**, then identify the commit SHA and open Source at that ref/commit.

**Q4.** To share code for a bug so that six months later it still points to the exact version, should you use a `main` link or a commit SHA link?  
**Answer:** A **commit SHA** link identifies the exact snapshot more reliably than a branch link, which can advance with new commits.

**Q5.** When typing a function name into `Filter files` and getting no results, what should you do?  
**Answer:** `Filter files` filters by file name. Use **Code search** when you need to search content inside the code.

**Q6.** Can a member with only Read permission view the directory tree of an authorized private repository and switch refs on the web?  
**Answer:** Yes, provided those refs and files exist and permissions allow reading the repository. Read does not allow pushing to the source repository.

**Q7.** Tag `v1.2.0` shows a `bitbucket-pipelines.yml` configuration. Can you conclude that this exact commit was deployed to production?  
**Answer:** No. You must inspect Pipelines logs, the release system, and actual deployment records.

**Q8.** When reviewing a PR, should you use Source or Files changed?  
**Answer:** Use **Files changed** to inspect the PR diff; use **Source** on the appropriate branch to read full files, including files unchanged in the PR.

## 11. Key Takeaways

**Open the right repository → select the right branch/tag/commit → browse the right path → verify the version → share a link with the commit SHA.** The Source page lets you read the full file structure, while Branches and Commits/Tags help select the historical point to inspect. When reviewing changes, also use pull request diffs; when verifying a release, cross-check the commit/tag with Pipelines and deployment information. All web code browsing remains governed by access permissions managed at the workspace, project, and repository levels.

### Official References

- [Atlassian — Add, edit, and commit to source files](https://support.atlassian.com/bitbucket-cloud/docs/add-edit-and-commit-to-source-files/): how to open Source, select files, Filter files, History, and Diff.
- [Atlassian — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/): how to view branches in the Source branch dropdown.
- [Atlassian — List branches in a repository](https://support.atlassian.com/bitbucket-cloud/docs/list-branches-in-a-repository/): the Branches section and branch filtering capabilities.
- [Atlassian — Repository tags](https://support.atlassian.com/bitbucket-cloud/docs/repository-tags/): tags, how to find tags in Commits, and comparing branches/tags.
- [Atlassian — Hyperlink to source code in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/hyperlink-to-source-code-in-bitbucket/): Source URL structure by ref/commit SHA and linking to code lines.
- [Atlassian — Search in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/search-in-bitbucket-cloud/): distinguishing file search and code search by scope.
- [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/): changed files tree and pull request diffs.
