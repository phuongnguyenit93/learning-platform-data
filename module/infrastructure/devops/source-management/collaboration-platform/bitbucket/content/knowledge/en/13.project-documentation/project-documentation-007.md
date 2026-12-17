# Linking Documentation to Commits and Source Code Update Workflows

## 1. Lesson Objectives and Scenario

In a **Bitbucket Cloud** project, the exact same API guide might be accurate for `v2.4.0` yet wrong once the team releases `v2.5.0`. If documentation lives only in Slack messages, personal drives, or an independently edited page, readers struggle to answer: **"Which code version does this doc describe, who approved it, and since when has it changed?"**

The common solution is **docs-as-code**: store project documentation in Markdown or another suitable text format **inside the Git repository** and route documentation updates through **commits, branches, pull requests (PRs), code reviews, merge checks, and CI** just like source code. When referencing a fixed point in time, use a **commit SHA** or **release tag** to open the exact documentation version.

This lesson belongs to the **Project Documentation** chapter of the Bitbucket collaboration module, combining workspaces, repositories, Jira, branches, PRs, Bitbucket Pipelines, webhooks/runners, and security principles when preserving team knowledge.

After this lesson, you will be able to:

1. Distinguish documentation inside the repository, README, repository wiki, and external documentation systems.
2. Explain why Git commits let you bind **documentation versions and source code versions** for traceability.
3. Construct Bitbucket links to docs **by branch**, **by commit SHA**, or **by release tag**, choosing the right link type for each purpose.
4. Gather evidence from `git log`, `git show`, `git diff`, and the Source/Commits/PR UI.
5. Organize a PR updating code **together with related docs**, reviewers, Jira work items, tests, and checklists.
6. Define doc checks in CI/Pipelines, understanding what is purely syntax checking versus what needs domain review.
7. Resolve broken links, version-mismatched docs, default branch changes, private repos, renamed files, and sensitive content.
8. Complete a hands-on exercise producing verifiable commits, PRs, and corresponding documentation versions.

> **Scope:** Uses **Bitbucket Cloud** at https://bitbucket.org and Git. All workspaces, repositories, Jira keys, commit SHAs, and versions in examples are hypothetical. Practice only on lab repositories you are authorized to modify; never add secrets or customer data to docs or screenshots.

## 2. Which Documentation Should Follow Source Code History?

### 2.1. Where Should Documentation Live?

| Storage location | Example | Suitable when | Things to note |
| --- | --- | --- | --- |
| **README in repository** | `README.md` | Startup instructions, repo structure, how to test, links to detailed docs. | Keep concise with clear paths; overly long READMEs hide information. |
| **Docs folder in the same Git repo** | `docs/architecture.md`, `docs/api.md`, `docs/runbooks/deploy.md` | Content changing alongside code: API contracts, architecture, build/release guides. | Flows through the same PR, records commit history, and supports SHA links. |
| **Bitbucket repository wiki** | `Home` page, support guides | Collaboration guides or knowledge loosely coupled to a specific code commit. | Wikis have separate history/editing; **do not assume** a wiki edit lives inside source repo commits/PRs. |
| **Jira** | `APP-317`, requirements/acceptance criteria | Work decisions, scope, execution status, and development linkage. | Tickets do not replace versioned technical documentation. |
| **Confluence or external system** | Operational policies, cross-team architecture | Content co-managed across multiple teams, not owned by a single repo. | External docs can drift independently; track links, owners, review dates, and release applicability. |

Bitbucket Cloud can render multiple README formats, with **`README.md` parsed as Markdown**; READMEs can be created/edited directly on Bitbucket or locally via Git. <https://support.atlassian.com/bitbucket-cloud/docs/readme-content/>

**Selection principle:** If a code change can immediately make a guide **wrong**, keep that guide **in the same repository and update it in the same PR**. Cross-organization policies can stay in a dedicated system, while README/docs point to the canonical source and note applicability scope.

### 2.2. Reference Structure

~~~text
checkout-api/
├── README.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── src/
│   └── payment/
├── test/
│   └── payment/
├── docs/
│   ├── index.md
│   ├── architecture.md
│   ├── api.md
│   ├── decisions/
│   │   └── 0001-idempotency-keys.md
│   ├── guides/
│   │   └── local-development.md
│   └── runbooks/
│       └── release.md
└── bitbucket-pipelines.yml
~~~

These are **team conventions**, not mandatory Bitbucket structures. Documentation filenames should reflect **audience and purpose**:

- `README.md`: "What is this repo, how do I run it, and where do I start reading?"
- `CONTRIBUTING.md`: branch, commit, PR, and review criteria workflows.
- `docs/api.md`: endpoints, input/output, errors, compatibility, and examples.
- `docs/architecture.md`: components, data, dependencies, design limits.
- `docs/decisions/`: Architecture Decision Records (ADRs) capturing context, choices, and consequences.
- `docs/runbooks/`: operations, monitoring, deployment, incident handling, and rollback.
- `CHANGELOG.md`: user/operator-facing changes per release policy.

### 2.3. "Same Commit" vs. "Same PR" Have Different Meanings

**A commit** is a Git snapshot of the **entire tracked file tree**. If commit `C` holds new code and its matching `docs/api.md`, both can be inspected together at `C`.

**A PR** is a review/integration process that can span **multiple commits**. For example, commit 1 updates code, commit 2 updates tests, and commit 3 updates docs; once merged, a commit on the destination branch holds the **combined final state**. You do not need to cram everything into a single commit, but **related** changes belong in the **same PR** so reviewers verify consistency.

Never equate "pushed commit" with "published documentation": only once the PR merges into the right branch and a release/deployment actually picks that commit does the doc serve as valid evidence for the running version.

## 3. Understanding the Relationship Between Docs, Commits, Branches, and Tags

### 3.1. A Commit Is a Fixed Point; a Branch Is a Moving Reference

Git identifies a commit by its SHA hash (commonly a hex string, often shown abbreviated). As history advances, the `main` branch points to newer commits, while an older commit's SHA continues identifying the old snapshot as long as the object remains retained and accessible.

~~~mermaid
flowchart LR
    A["Commit A: API v1 + docs v1"] --> B["Commit B: add response field + updated docs"]
    B --> C["Commit C: fix + tests + docs"]
    C --> D["main — points to latest commit"]
    B --> T["tag v2.4.0 (release milestone, example)"]
    A -. "Link by SHA A" .-> H1["Read docs at snapshot A"]
    C -. "Link by SHA C" .-> H2["Read docs at snapshot C"]
~~~

| Link target | Result after branch updates | Best used for |
| --- | --- | --- |
| **Branch** such as `main` | Content changes whenever new commits merge. | README "read current docs," active development onboarding. |
| **Commit SHA** | Content stays fixed at that snapshot while the commit/file remains retained and accessible. | Postmortems, audits, bug reports, release validation, historical code reviews. |
| **Release tag** such as `v2.4.0` | Points to a named commit; **published tags should be treated as immutable**. | Guides scoped specifically to a published release. |
| **PR URL** | Points to review discussion and decisions (new commits may arrive while Open). | Tracing why/how docs changed; never replaces a SHA file link. |
| **Jira work item** | Points to requirements/business context and work status. | Tracing rationale and acceptance criteria. |

**Tags are not technically immutable by default:** Users with sufficient permissions can move or delete tags depending on settings. For audit/release integrity, teams must enforce a rule **never to move published release tags**, protect credentials, and record commit SHA/artifact evidence.

### 3.2. Choosing Link Type by Reader Question

| Question | Appropriate link |
| --- | --- |
| "Where is the guide to run current development code?" | Link README/docs by `main` or the active development branch. |
| "How did docs describe the API when v2.4.0 released?" | Link to **tag `v2.4.0`** and verify the tag's SHA. |
| "Which exact code/doc line caused confusion in yesterday's incident?" | Link **commit SHA + file + line**, copied from Bitbucket UI. |
| "Who approved this API change?" | Link PR, reviewers/comments, and ADR; tie to the merged commit. |
| "Why was it changed?" | Jira issue and versioned decision record. |

## 4. Constructing Documentation Links on Bitbucket Cloud

### 4.1. Source Path Structure

Atlassian documentation describes the URL pattern to a source file:

~~~text
https://bitbucket.org/<workspace>/<repository_slug>/src/<commitish>/<file_path>
~~~

Where:

- `workspace`: workspace identifier owning the repository.
- `repository_slug`: repo slug, **not always identical to display name**.
- `commitish`: branch name, tag name, or commit SHA.
- `file_path`: path to the file in the chosen snapshot, e.g., `docs/api.md`.

Illustrative examples:

~~~text
By branch main:
https://bitbucket.org/engineering-demo/checkout-api/src/main/docs/api.md

By release tag:
https://bitbucket.org/engineering-demo/checkout-api/src/v2.4.0/docs/api.md

By hypothetical commit SHA:
https://bitbucket.org/engineering-demo/checkout-api/src/0123456789abcdef0123456789abcdef01234567/docs/api.md
~~~

**Paths are templates only, not live resources.** When copying for use, replace with the real repo URL and real SHA from Bitbucket/Git. For branch names containing slashes `/` such as `feature/APP-317-docs`, Atlassian notes limitations in encoding `commitish` in source URLs: **do not hand-assemble URLs with slash-containing branch names** and assume they work. Open the file in Bitbucket UI and **copy the actual URL**, or use the **commit SHA** for a stable link.

Official source: [Hyperlink to source code in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/hyperlink-to-source-code-in-bitbucket/).

### 4.2. Grabbing Links from the Bitbucket UI

1. Open the right **workspace → repository → Source**.
2. Pick the branch or tag in the current ref selector.
3. Navigate to `docs/api.md`.
4. To link the **currently viewed snapshot**, get the ref's commit SHA or open the related commit under **Commits**, then browse source at that commit if supported by the UI.
5. To link **specific lines**, select line numbers per Atlassian guidance and copy the **browser URL**; never guess fragments/anchors.
6. Open the copied URL in another tab using an **authorized account** to confirm the exact file, commit, and lines.

Bitbucket supports selecting single or multiple lines in source view to generate range links. Depending on the page's selection interactions, Shift/Ctrl on Windows or Shift/Command on macOS may apply. Line links must pin a **commit** when reports need stable line references, since lines shift as branches advance.

### 4.3. Branch Links: Convenient but Mutable

A README can point to active documentation:

~~~markdown
## Getting Started

- [System architecture](docs/architecture.md)
- [API contract](docs/api.md)
- [Local run guide](docs/guides/local-development.md)
~~~

Relative paths suit intra-repo navigation so workspace/repo names aren't repeated in every file; **always click and test rendering** on Bitbucket and in your actual publishing target. Relative link and anchor handling can vary across Markdown renderers, wikis, and static site generators.

If you embed a `main`-branch link into documentation for production `v2.4.0`, a new merge on `main` makes that link show **future code** instead of what is running. For audits/incidents/releases, prefer verified **tags/SHAs**.

### 4.4. Commit SHA Links: Built for Traceability

Example written in a change report:

~~~markdown
API communication documentation at approved commit:
[docs/api.md — release snapshot v2.4.0](
https://bitbucket.org/engineering-demo/checkout-api/src/0123456789abcdef0123456789abcdef01234567/docs/api.md
)
~~~

If a Markdown renderer rejects line breaks inside link syntax, keep the URL and brackets on **the same line** in real docs:

~~~markdown
[API at fixed commit](https://bitbucket.org/engineering-demo/checkout-api/src/0123456789abcdef0123456789abcdef01234567/docs/api.md)
~~~

**Practical nuance:** With SHA links, advancing `main` does **not** change what the link points to. However, if the file didn't exist at that commit, the path moved, the repository changed slug/permissions, or the commit was removed from accessible history, the link can still break. "Permalink by commit" means **fixed content target**, not a guarantee the URL stays live forever.

### 4.5. Release Tag Links

A guide can point directly to a released version:

~~~markdown
- [API docs v2.4.0](https://bitbucket.org/engineering-demo/checkout-api/src/v2.4.0/docs/api.md)
- [Deployment runbook v2.4.0](https://bitbucket.org/engineering-demo/checkout-api/src/v2.4.0/docs/runbooks/release.md)
~~~

Before publishing links, verify the tag exists, points to the exact **commit of the released artifact**, and has not been moved. When `v2.5.0` ships, add new links instead of silently moving `v2.4.0` to another commit.

### 4.6. Read Permissions Still Apply to Links

A Bitbucket link **grants zero permissions**. Users without permission to view a private repository may receive the URL yet still fail to access the file/commit/PR. Never move sensitive repo content onto a public wiki just so "everyone can read it"; request proper permissions or create approved external docs.

## 5. Finding Commits Related to a Documentation Change

### 5.1. Viewing File History in Git CLI

Assuming you cloned the repo and sit on the right branch:

~~~bash
git remote -v
git status
git fetch origin
git log --oneline -- docs/api.md
git log --follow --oneline -- docs/api.md
~~~

- `git log -- docs/api.md`: commits touching this path in observable history.
- `git log --follow -- docs/api.md`: follows history across **some file renames**, though rename detection relies on content/heuristics and is not guaranteed across complex moves/splits.
- `git remote -v` and `git status`: verify you are in the intended repo/branch/working tree.

To inspect a specific commit's change:

~~~bash
git show --stat <commit-sha>
git show <commit-sha> -- docs/api.md
git show <commit-sha>:docs/api.md
~~~

**The last two forms are not identical:**

- `git show <sha> -- docs/api.md` shows the diff in that commit for that file (if touched).
- `git show <sha>:docs/api.md` prints the **entire file contents at that snapshot** (if it existed), useful for comparing docs against a built API.

In normal Git CLI usage, pass a real SHA (retrievable via `git rev-parse HEAD`). Do not run literal `<commit-sha>` placeholders in the shell; substitute an actual commit hash.

### 5.2. Inspecting Versions by Release Tag

~~~bash
git fetch origin --tags
git tag --list 'v2.4.*'
git rev-list -n 1 v2.4.0
git show v2.4.0:docs/api.md
git show v2.5.0:docs/api.md
~~~

Run `git show` only for tags that **actually exist**. `git rev-list -n 1 v2.4.0` resolves the commit SHA that the tag ultimately references—crucial for **annotated tags**, whose tag object SHA differs from the underlying commit SHA.

To diff documentation between two releases:

~~~bash
git diff v2.4.0 v2.5.0 -- docs/api.md
git log --oneline v2.4.0..v2.5.0 -- docs/api.md
~~~

If code changed between two tags while docs stayed untouched, that is **not automatically an error**, though you should check whether the change affected documented behavior. For migrations, auth, API contracts, or ops workflows, unchanged docs are usually a review red flag.

### 5.3. Resolving SHAs and Checking File Existence at a Snapshot

~~~bash
git rev-parse HEAD
git rev-parse origin/main
git cat-file -e origin/main:docs/api.md
git ls-tree -r --name-only origin/main -- docs/
~~~

`git cat-file -e` exits 0 if the object exists at that expression; non-zero usually indicates a wrong path/ref or missing object. Useful in scripts checking doc presence at a snapshot, though it never proves technical accuracy.

### 5.4. Inspecting in the Bitbucket UI

1. Open **Commits** and locate the commit by abbreviated SHA, timestamp, or author from Git.
2. Open the commit to view changed files, commit message, and PR/Jira links if present.
3. If you need the **full file at that commit**, open Source at the commit SHA ref or use a verified `/src/<sha>/docs/api.md` URL.
4. If the file was renamed, locate its path at that commit and trace Git history.
5. Record the **full commit SHA** in audit records; PRs/comments may use abbreviated SHAs for readability, but never guess truncated characters.

## 6. Workflow for Updating Documentation Alongside Code

### 6.1. "Definition of Done" Must Account for Doc Impact

Before coding, the ticket assignee should identify **which readers are affected by the change**:

| Source code change | Documentation to evaluate | Reviewer |
| --- | --- | --- |
| Add/modify REST endpoint | `docs/api.md`, request/response examples, errors, permissions. | API owner + backend reviewer. |
| Change config/env variable | `README.md`, local setup, deployment runbook. | DevOps/maintainer. |
| Change schema/migration | Architecture, migration plan, rollback, data contract. | Database owner + release owner. |
| Change login or authorization | Security notes, admin guide, threat model/test cases. | Security/domain reviewer. |
| Add feature flag | Enable/disable guide, flag removal timeline, rollback. | Product/ops owner. |
| Internal-only bug fix | Release note if needed; related tests/explanations. | Author + reviewer. |
| Refactor without behavior change | External docs may not change; update ADR if design shifts. | Reviewer evaluates skip rationale. |
| Change Pipelines/runners/webhooks | CI config, secret permissions, runbooks, release impact. | CI/DevOps owner. |

**Suggested team convention:** In every PR, the author states **"Docs updated" or "No docs change needed" with a reason**. That lets reviewers verify documentation impact instead of overlooking missing Markdown diffs.

### 6.2. Workflow from Jira to Commit and PR

~~~mermaid
flowchart TD
    J["Jira APP-317: API change"] --> B["Create branch feature/APP-317-api"]
    B --> C["Edit code + tests + docs"]
    C --> L["Self-review git diff and links"]
    L --> P["Push and open PR"]
    P --> R["Code review + docs review"]
    R --> Q["Pipelines/merge checks"]
    Q --> M["Merge to authorized destination branch"]
    M --> V["Record commit SHA / release tag"]
    V --> D["Publish version-matched doc links"]
~~~

In Bitbucket Cloud, teams must configure **Jira ↔ Bitbucket integration** for Jira's Development panel to display branches, commits, and PRs automatically. Per Atlassian, placing the **Jira work item key** in branch names, commit messages, or PR titles enables linkage, provided integration is active and users hold permissions.

### 6.3. Example: Updating API and Docs on the Same Branch

Suppose the repo has `main` and ticket `APP-317` asks to add a `request_id` field to the response:

~~~bash
git clone git@bitbucket.org:engineering-demo/checkout-api.git
cd checkout-api
git switch main
git pull --ff-only origin main
git switch -c feature/APP-317-request-id
~~~

**Hypothetical URL only;** clone the real Bitbucket URL and authenticate with your personal SSH key/token, never shared unauthorized credentials. If the repo is already cloned with an active Git worktree, do not re-clone just to create a branch.

After updating source, tests, and `docs/api.md` in your editor, verify:

~~~bash
git status
git diff -- src/ test/ docs/api.md
git diff --check
git add src/ test/ docs/api.md
git diff --cached --stat
git diff --cached
git commit -m "APP-317 Document request_id in API response"
git push -u origin feature/APP-317-request-id
~~~

If your repo lacks `test/` or `src/` as shown, substitute real paths; avoid staging entire folders before checking for secrets, generated artifacts, and out-of-scope files. **Do not copy/paste examples and assume commands succeed in every repository.**

When opening the PR on Bitbucket:

~~~text
Title:       APP-317 Add request_id to API response and documentation
Source:      feature/APP-317-request-id
Destination: main
Summary:     API contract and example responses updated together
Docs:        docs/api.md (new field + migration guidance)
Validation:  unit/integration test results; examples reviewed
~~~

Reviewers verify **actual API implementation** matches the docs, not just Markdown rendering. If the PR needs revisions, update code/docs on the same source branch; after merging, check the **commit on the destination branch** because Squash strategies generate a different SHA than the feature branch's original commits.

### 6.4. Can You Open a Docs-Only PR?

**Yes.** A mistake in a README or runbook can be fixed via a docs-only PR; no code edits are required when the code is already right. Still, the PR should answer:

- From which version/commit does this doc apply?
- Is it a typo fix or an operational guide change affecting users?
- Are there examples/commands that must be tested?
- Does the old guide appear in published release docs needing backporting or notes?
- Has a system owner confirmed technical accuracy?

Docs-only PRs must not claim exemption to push directly to `main` just because "no code changed"; still follow branch restrictions and review policies.

## 7. Deliberately Linking Jira, Commits, PRs, and Docs

### 7.1. Traceability Chain

~~~text
Jira work item APP-317
        |
        v
Branch feature/APP-317-request-id
        |
        v
Commit(s): code + tests + docs
        |
        v
Bitbucket PR #57: diff, reviewers, approvals, build
        |
        v
Commit on main after merge (final SHA)
        |
        v
docs/api.md at that commit or corresponding release tag
~~~

An audit- or release-grade record can include:

| Field | Example value | Function |
| --- | --- | --- |
| Issue | `APP-317` | Business trigger/requirement. |
| PR | `checkout-api/#57` | Discussion and review. |
| Destination | `main` | Merge target. |
| Merge commit SHA | `01234567…` | Final approved snapshot. |
| Docs path | `docs/api.md` | File to trace. |
| Release tag | `v2.5.0` | Release marker when present. |
| Build/artifact digest | Per live CI/CD | Identifies built/deployed package. |
| Validation | API tests/docs link checks + reviewers | Quality evidence. |

For Jira Cloud to display development activity, admins must connect developer tools and users need view permissions for that info. Use **exact uppercase/numeric** issue keys like `APP-317`. Adding a key to a branch name **is insufficient** if integration is unconfigured.

Source: [Reference work items in your development spaces](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/).

### 7.2. Do Not Use Issue IDs as Documentation Versions

One Jira issue can span multiple commits/PRs, and one commit can touch multiple related modules. Hence `APP-317` locates **why something changed**, whereas **SHA/tag** identifies the versioned doc snapshot. Never write "see documentation in Jira APP-317" without an exact doc URL when readers need exact commands for a deployed version.

### 7.3. Where to Point Links in PRs, Issues, or Runbooks

Preferences:

1. **In current README:** relative links into `docs/` for navigation.
2. **In PR:** link changed files in the PR or reviewed source branch; post-merge, add SHA/tag to release records if needed.
3. **In Jira:** link PR/commit for traceability, link SHA/tag doc URLs for version scope.
4. **In incident runbooks:** link the exact SHA of code and docs active during the incident.
5. **In release notes:** link version tag, commit SHA, and approved artifacts.

Never require readers to open Git links pointing to feature branches deleted after merge; links to **destination commits** or release tags endure much better in long-term records.

## 8. Reviewing Documentation Like Code

### 8.1. Author Pre-PR Checklist

- **Version-accurate:** do commands, file paths, and outputs match the proposed branch/commit?
- **Domain-accurate:** do terminology, API fields, error codes, authN, authZ, and migrations match the code?
- **Followable:** do new readers have prerequisites, real examples, and expected output?
- **Valid links:** do README, relative links, tag/SHA links, and anchors open cleanly for permissioned accounts?
- **No secret leaks:** no API keys, tokens, private SSH keys, production data, or sensitive PII.
- **Accurate OS/shell guidance:** do Git/Git Bash commands differ from PowerShell? Specify OS and environment when material.
- **No overclaiming:** PR merged does not mean deployed; green pipeline does not replace security review.
- **Long docs:** structured with headings/indexes/anchors, without duplicating unowned content across files.
- **Maintainable:** identifies owner, update triggers, and version applicability where needed.

### 8.2. Reviewer Checklist

| Criterion | Review question |
| --- | --- |
| **Purpose** | Do docs address everything the code change affects? |
| **Accuracy** | Do commands, URLs, statuses, schemas, flags, permissions, and examples match implementation? |
| **Reproducibility** | Can someone else follow steps in a lab environment with valid permissions? |
| **Security** | Any leaked credentials or advice to disable auth, force-push, or skip merge checks? |
| **Versioning** | Should links use branch, commit SHA, or release tag? |
| **Related docs** | Do README/index/changelog/runbook need coordinated updates? |
| **Operational impact** | Are old runbooks, rollouts, rollbacks, and incident workflows still valid? |
| **PR hygiene** | Are doc diffs unfocused, cluttered with generated output, or linking unapproved sources? |

Never approve a PR solely because the prose "looks clean": faulty rollback steps, SQL migrations, or permission settings can be more dangerous than typos. For production systems, require **system or domain owners** to verify content.

### 8.3. Docs-as-Code PR Description Template

Bitbucket Cloud supports PR description templates via **`.bitbucket/pull_request_template.md`** per Atlassian docs. The template comes from the **source branch** when present; verify the template version when updating review rules.

~~~markdown
## Purpose
- Jira/work item:
- Code changes:

## Documentation Impact
- [ ] README / docs / runbook / changelog updated
- [ ] No docs update needed (explain):
- Doc file paths:
- Applicable version/branch:

## Verification
- [ ] Code/API tests executed
- [ ] Doc examples/commands tested on suitable environment
- [ ] Links/anchors tested and point to the right version
- [ ] No credentials/private data in docs

## Review & Release
- Code reviewer:
- Docs/domain owner reviewer:
- Requires migration/rollback/changelog:
- Dependent PRs or releases:
~~~

**Distinction:** PR templates remind authors not to skip doc declarations, yet **are not automated merge checks**. Checkboxes can stay unchecked even when pre-populated. Mechanical enforcement requires proper CI/custom checks, admin rights, and plan support.

Source: [Pull Request templates in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/pull-request-templates-in-bitbucket-cloud/).

## 9. Using Bitbucket Pipelines to Verify Documentation

### 9.1. What CI Can Check

| Check layer | Example | Cannot conclude |
| --- | --- | --- |
| **File presence** | `README.md` and `docs/index.md` exist. | That file contents are accurate. |
| **Markdown syntax/lint** | Headings, code fences, lists, style. | That described commands or architecture work. |
| **Internal link check** | Doc/file paths exist at the built commit. | That external links are reachable by all readers. |
| **External link check** | Endpoints return valid status if network/auth permits. | That external content stays accurate; sites may rate-limit or block bots. |
| **Examples test** | Sample scripts, JSON schemas, or snippets execute. | That production matches lab environment. |
| **API/schema compatibility** | Diff OpenAPI/contract against implementation/tests. | Does not automatically cover every business rule. |
| **Docs build preview** | Static site generator renders cleanly. | That readers understand it or all secrets were scrubbed. |

### 9.2. Minimal Illustrative Pipeline

Example `bitbucket-pipelines.yml` on a **lab** repo adding a doc presence check step. Runs no deployments:

~~~yaml
pipelines:
  pull-requests:
    "**":
      - step:
          name: Check documentation presence
          script:
            - test -s README.md
            - test -s docs/index.md
            - echo "Basic documentation files exist"
~~~

Preconditions for this example: Pipelines enabled; container/runner shell supports `test`, repository contains the named files, and the YAML passes organizational policy. **This only checks file existence/non-emptiness**; it neither lints Markdown, detects broken links, nor guarantees docs were updated when code changed.

For real projects, teams can add **version-pinned** link checkers/linters and example runners; never install unapproved packages or send private repo content to public link-checking services.

### 9.3. Inspecting PR Diffs and Merge Checks

In a PR, reviewers should check:

1. Source/destination branches and whether doc files changed alongside code.
2. Whether test/lint/docs pipeline checks ran on the **latest commit**.
3. Reviewers and unresolved tasks.
4. Branch restrictions on the destination branch and authorized mergers.
5. Integration state if the destination branch advanced, avoiding semantic drift between code and docs.

**Merge checks** in Bitbucket Cloud can be purely **advisory**; blocking merges when checks fail depends on plan/features such as Premium. Never say "docs are enforced" just because a warning checkbox exists. Blocking direct pushes bypassing PRs requires separate branch restrictions.

Source: [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/).

### 9.4. When to Use Runners or Webhooks?

- **Self-hosted runners** fit when docs need internal build tools or data cannot leave managed infrastructure; constrain secrets/network and never run untrusted code alongside production credentials.
- **Webhooks** can notify a docs site/deployment pipeline of PR merges or build statuses. Endpoints must validate platform-supported signatures/auth, handle retries/duplicates, and keep private payloads out of public logs.
- **Automated doc publishing** should trigger only from authorized branches/tags, produce SHA-traceable artifacts, and have a rollback plan; merging a docs PR does not automatically mean the public doc site is published.

## 10. Handling Versioned Docs During Releases

### 10.1. Preventing "`main` Docs" from Masquerading as Production Docs

Suppose production runs `v2.4.0`, while `main` holds commits adding new un-deployed APIs. If customer support points to `src/main/docs/api.md`, users will see response fields missing from production.

**Better approach:**

- Use **release tag `v2.4.0`** or a **SHA** permalink when supporting that release.
- On doc sites, provide a **version selector** if maintaining multiple API versions.
- In current READMEs, state clearly that they describe the active development branch.
- When `v2.5.0` ships, switch to the new tag while keeping `v2.4.0` accessible per policy.

### 10.2. Pre-Release Checkpoints

| Checkpoint | Evidence |
| --- | --- |
| Code, tests, and docs merged to right branch | PR URL + destination SHA. |
| Release candidate tested | Pipeline/build report pinned to exact SHA. |
| Release tag points to right commit | `git rev-list -n 1 <tag>` matched against release record. |
| Version-matched API/runbook docs | Tag/SHA links opened and reviewed. |
| Artifact matches commit | Verified build metadata or digest. |
| Clear rollback procedure | Runbook and owner confirmed. |
| Public/internal links match audience | Permissions checked; no private data leaked. |

A tag is a **reference marker**, not proof of successful deployment. If a release fails, preserve the tag/commit history for investigation and record deploy/rollback state clearly; never silently move a published tag.

## 11. Common Mistakes When Linking Documentation

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| README link always shows newest docs when older release is needed | Links to `main` are **dynamic**. | Switch to tag/SHA links matching the target version. |
| `/src/<sha>/docs/api.md` returns not found | Path absent at snapshot; wrong repo/sha/permissions. | Run `git show <sha>:docs/api.md`; check URL and access. |
| Link using branch `feature/APP-317-api` breaks | Slash in ref name creates URL ambiguity when hand-built. | Copy URL from UI or use SHA instead of guessing URLs. |
| File renamed, old links fail | Path changed in newer commits. | Update indexes/READMEs and links; use `git log --follow` to trace history. |
| Line-specific link highlights wrong block | Lines shifted on a moving branch. | Copy link by commit SHA and select lines in source view. |
| Link opens for author but 404/denied for others | Private repo, missing access, or moved workspace/repo. | Check reader permissions; never make private docs public to dodge ACLs. |
| README renders differently than local preview | Different renderer, anchor/relative link rules, or extensions. | Inspect on Bitbucket and target publish platform; stick to portable syntax. |
| Docs present in PR but missing from release | PR merged elsewhere, tag points to older commit, or release branch lacks docs. | Check SHA/tag and `git show <tag>:<path>`. |
| Code PR green yet API examples are wrong | CI checks code/file presence only, not doc semantics. | Add contract/example tests and domain reviewers. |
| Duplicated docs across README, wiki, and Confluence | No defined source of truth/owner. | Pick canonical source, link copies, and note review date/version. |
| Jira issue has PR but Development panel is blank | Jira–Bitbucket disconnected, wrong key, or missing permission. | Check integration, issue key, and Development panel permissions. |
| Commit SHA link missing file after history rewrite | Commit unreachable or repo moved/permissions changed. | Rely on approved release artifacts/archives, record SHAs, avoid rewriting audit branches. |
| Docs build on self-hosted runner fails permissions | Runner lacks resources, scopes/secrets, or right environment. | Check sanitized logs, runner identity, and project config. |
| URL with token or cookie pasted into Markdown | Accidentally copied sensitive URL or auth log. | Revoke/rotate exposed credential, edit content, and audit exposure history. |

### When Documentation and Code Disagree

Never assume "code is always right" or "docs are always right." **Business contracts, approved tests, and the running release** determine truth. Either the code has a regression or the docs are outdated. File an issue/PR to fix whichever is wrong, updating both tests and guides as needed.

## 12. Hands-On Exercise: Updating an API Contract and Proving Doc Versioning

**Scenario:** Private **lab** repository `training-team/checkout-lab` contains a mock API returning:

~~~json
{
  "order_id": "ORD-001",
  "status": "confirmed"
}
~~~

Hypothetical requirement `APP-317`: add a `request_id` field to support request correlation. The team wants readers of the old version to see the old response, while the new version's docs reflect the new field.

### Part A — Preparation

1. Confirm read/write access on the lab repository, destination branch, and PR/merge check policy.
2. Create `README.md`, `docs/index.md`, and `docs/api.md` with initial contents (do not duplicate if pre-seeded by the lab).
3. Commit the initial snapshot and record **SHA A**. If the lab uses tag `v1.0.0`, verify the tag points to A.
4. Run `git show A:docs/api.md` to confirm old docs describe the response without `request_id`.

### Part B — Update Code and Docs in the Same PR

1. Create branch `feature/APP-317-request-id` from the updated destination branch.
2. Update mock code/tests so the response includes `request_id`.
3. Update `docs/api.md`: add the field, meaning, valid example, and compatibility notes if applicable.
4. If the README explicitly lists response fields, update its text/relative links accordingly.
5. Run tests and `git diff --check`; inspect files about to be staged.
6. Commit with `APP-317` and push the branch. Open a PR with Title, change summary, docs checklist, tests, and reviewers.
7. In the Bitbucket PR, reviewers confirm code, tests, and docs match; resolve comments/tasks and CI before merging.

**Desired new example response:**

~~~json
{
  "order_id": "ORD-001",
  "status": "confirmed",
  "request_id": "req-lab-001"
}
~~~

### Part C — Reconcile History and Links

1. After merging, identify **SHA B** on the destination branch; never assume the old branch SHA equals the merge SHA, since Squash may be used.
2. Run `git show A:docs/api.md` and `git show B:docs/api.md`; note the difference.
3. Construct Bitbucket source links by **SHA A** and **SHA B** to `docs/api.md` using exact URLs; test opening both.
4. Construct a link by the current destination branch and compare after merging another docs-only commit.
5. If the lab has a release tag, compare `git rev-list -n 1 <tag>` against the version's SHA.
6. Open the PR and Jira Development panel if a site is connected; confirm issue/commit/PR links.
7. If Jira is not integrated, record **NOT RUN** for the Jira step rather than claiming it linked.

### Part D — Monitoring and Quality

1. Check the PR for doc files and related CI checks.
2. Test internal relative links from the README on Bitbucket.
3. Try an intentionally broken path in lab docs and document how broken links are detected.
4. If an external docs publishing pipeline exists, verify commit SHA/tag and build; **never deploy to production**.
5. Record the doc owner and update rule for the next API change.

### Report Template

~~~text
Workspace / Repository: ...
Jira work item: APP-317 / Not integrated
Source -> destination branch: ...
PR URL / status: ...
Commit SHA A (old docs): ...
Commit SHA B (new docs on destination): ...
Documentation path: docs/api.md
Link by branch: ...
Link by SHA A: ...
Link by SHA B: ...
Verified tag (if any): ...
Content comparison A vs. B: ...
Actual code/API tests: PASS / FAIL / NOT RUN
Link rendering and access check: PASS / FAIL / NOT RUN
Pipelines/merge checks: ...
Docs/domain reviewer: ...
Any sensitive info present: ...
Owner and next update trigger: ...
Blockers and next actions: ...
~~~

### Completion Criteria

| Criterion | Met when |
| --- | --- |
| **Same version source** | Code, tests, and updated docs reviewed together in a proper PR. |
| **Accurate links** | Branch link and two SHA links provided, proving expected content differences. |
| **Traceability** | Issue/PR, SHA A/B, destination branch, and tag (if any) recorded. |
| **Doc review** | Appropriate reviewer confirms requests/responses, commands, and examples are accurate. |
| **CI/checks** | Understands limits of file-presence/lint checks and tests actual behavior when required. |
| **Release applicability** | Distinguishes development docs from released version docs. |
| **Security** | Uses no production repo, leaks no secrets, and grants no out-of-scope access. |
| **Auditability** | Defines owner, broken-link remediation, and doc update triggers when code changes. |

## 13. Key Takeaways

- **Docs-as-code** routes documentation and source code together through **Git commits, PRs, reviews, and CI**; any snapshot can be retrieved by SHA.
- **Branch links** suit current guides though **content shifts**; **commit SHA links** pin fixed snapshots, while **tags** serve released versions when kept immutable.
- Bitbucket Cloud's source URL pattern uses **`/src/<commitish>/<file_path>`**; for branches with slashes, **copy the URL from the UI or use a SHA** instead of guessing.
- PRs should include **code + tests + docs** when behavior changes affect readers; docs-only PRs still follow full review workflows.
- Jira keys aid **work traceability** when Bitbucket integrates with Jira, but **never replace commit SHAs/tags** in version records.
- Pipelines catch missing files, syntax issues, and broken links, yet **domain reviewers** must still verify technical, operational, and security accuracy.
- A merged PR or doc on `main` **does not mean** that version is deployed to production; always reconcile release tags/SHAs and artifacts.

## Official References

- [Atlassian — README content](https://support.atlassian.com/bitbucket-cloud/docs/readme-content/)
- [Atlassian — Add, edit, and commit to source files](https://support.atlassian.com/bitbucket-cloud/docs/add-edit-and-commit-to-source-files/)
- [Atlassian — Hyperlink to source code in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/hyperlink-to-source-code-in-bitbucket/)
- [Atlassian — Create or edit a wiki page](https://support.atlassian.com/bitbucket-cloud/docs/create-or-edit-a-wiki-page/)
- [Atlassian — Pull Request templates in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/pull-request-templates-in-bitbucket-cloud/)
- [Atlassian — Use Jira Cloud with Bitbucket](https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-with-bitbucket/)
- [Atlassian — Reference work items in your development spaces](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Git — git-show](https://git-scm.com/docs/git-show)
- [Git — git-log](https://git-scm.com/docs/git-log)
- [Git — git-rev-parse](https://git-scm.com/docs/git-rev-parse)
