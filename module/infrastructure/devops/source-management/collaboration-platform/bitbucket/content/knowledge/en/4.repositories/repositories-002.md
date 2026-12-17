# Initializing README, .gitignore, and documentation structure

> **Module:** `COLLABORATION_BITBUCKET` — learn how to organize collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, and code reviews; use merge checks, Bitbucket Pipelines, webhooks, runners, and security controls to govern changes and team releases.  
> **Chapter:** Repositories  
> **Scope:** Git repositories on **Bitbucket Cloud**, illustrated using a Node.js application named `checkout-api`. Structure and commands must be adapted to your actual language, tooling, and repository policies.

## Learning objectives

After this lesson, you can:

1. Explain why a repository should have `README.md`, `.gitignore`, and minimal documentation from day one.
2. Choose the right initialization approach when the **repo is brand new** or when **code/Git history already exists locally**.
3. Write a README that helps teammates understand the purpose, run the application, test, and contribute.
4. Write `.gitignore` rules with proper syntax, preserve template configuration files, and avoid committing sensitive data to Git.
5. Organize a documentation folder to support code review, operations, security, and CI/CD.
6. Commit, push, open a pull request, and verify how the content renders on Bitbucket.

## 1. Why should these three components exist from day one?

A brand-new repository might contain only a few code files. Once multiple people collaborate, three types of information reduce back-and-forth questions and mistakes:

- **`README.md`** is the entry point of the repository: what problem the project solves, what technologies it uses, how to run it, and who to contact.
- **`.gitignore`** declares *untracked* files to ignore: reinstalled dependencies, build directories, logs, personal machine configs, and local secrets.
- **The `docs/` directory and collaboration guides** hold longer content than the README: architecture, design decisions, API guides, operations, security, and contribution workflows.

```mermaid
flowchart TD
  W["Bitbucket workspace"] --> P["Product project"]
  P --> R["Repository: checkout-api"]
  R --> A["README.md: getting started and navigation"]
  R --> B[".gitignore: rules for files excluded from Git"]
  R --> C["docs/: architecture, API, operations"]
  R --> D["src/, tests/: code and tests"]
  R --> E["bitbucket-pipelines.yml: CI/CD when configured"]
  A --> F["Newcomers running the project"]
  C --> G["Reviewers, developers, operations"]
  B --> H["Clean Git status/commits, lower risk of data leaks"]
```

**Three distinctions to keep clear:**

1. Bitbucket hosts the **Git repository**, while `.gitignore` is processed by **Git** locally and during commit preparation. Bitbucket does not automatically infer every file to ignore.
2. `.gitignore` **is not a security mechanism**: previously committed files remain in Git history, and anyone with read access to the repository can view that content.
3. READMEs and documentation are guides for humans; they do not replace repository permissions, branch restrictions, merge checks, code review, testing, or protecting secrets in Pipelines.

## 2. Choosing how to initialize a repository on Bitbucket

Before writing files, identify the source of truth for code and commit history.

| Situation | How to start | Reason |
| --- | --- | --- |
| No source code or Git history yet | Create a Bitbucket repository, choose **Include a README? → Yes**, then clone | Bitbucket creates an initial commit for the team to build on |
| Already have a code folder **not yet using Git** | Create an empty remote (`Include a README? → No`), add README and `.gitignore` locally, then `git init`/commit/push | Easy to create a consistent initial history |
| Already have a local Git repository and history | Create an empty remote (`Include a README? → No`), add the remote, and push existing branches | Avoids creating an independent initial commit that causes non-fast-forward errors |
| Existing Bitbucket repository already in use | Clone/`git pull` the right branch, create a docs branch, and open a PR | Preserves history and respects the review process |

Per Atlassian's documentation, when creating a Bitbucket Cloud repository you can choose README creation options; if you already have files to upload, choose **No** under **Include a README?**. Options often include README templates and tutorials, though UI positions and labels may change across versions.

### Initializing a brand-new repository

1. Go to Bitbucket Cloud → **Create** → **Repository**.
2. Select the right **Workspace** and **Project** for the team; enter the repository name, e.g., `checkout-api`.
3. Set the access level to **Private** for internal code. Making a repository public must follow organizational policy.
4. Under **Include a README?**, select a **Yes** option to generate an initial file.
5. Select **Git** if the UI includes a Version control system field, then click **Create**.
6. From the repository page, copy the **actual** clone URL displayed by Bitbucket (HTTPS or SSH matching your authentication method).

Example SSH clone command (URL is illustrative only):

```bash
git clone git@bitbucket.org:acme-engineering/checkout-api.git
cd checkout-api
git status
git log --oneline -3
```

To clone/push, your machine needs Git and an appropriate authentication method (such as an SSH key or Git Credential Manager/token per account policy). Never copy a token into a URL in documentation or shell history.

If you already have local Git code, **do not auto-create a README on a new empty remote**. See the dedicated workflow in section 7.

## 3. Designing a README as a project starting page

A README should quickly answer: what the project is, who uses it, where it runs, what needs to be installed, how to run/test it, how to configure it safely, and where to find detailed documentation.

| Section | What to answer | Priority |
| --- | --- | --- |
| Name and purpose | What part of the system is this repo responsible for? | Required |
| Environment requirements | Supported runtime, tools, and versions? | Required |
| Getting started | Installing dependencies, creating local config, running the service? | Required |
| Tests and lint | Verification commands before opening a PR? | Required |
| Configuration | Which variables must be set and where to safely obtain values? | Required |
| Architecture/API | Key components, related docs? | Recommended |
| CI/CD | How does the pipeline check PRs/build/deploy? | Recommended when used |
| Contributing | Branch, commit, reviewer, and PR conventions? | Recommended |
| Ownership and support | Which team handles incidents/questions? | Recommended |

### 3.1. Sample README for `checkout-api`

This is an **illustrative template**. Keep only commands and paths that actually exist in the real repository; do not let hypothetical commands become inaccurate documentation.

```markdown
# Checkout API

Service handling order creation and coordinating payment requests.
Repository belongs to the Commerce project in the acme-engineering workspace.

## Key Capabilities
- Validate order payload data.
- Invoke the payment service through an adapter.
- Record processing state and request trace IDs.

## Prerequisites
- Git
- Project-supported Node.js version (see .nvmrc or package.json)
- Access to development services per internal guidelines

## Running Locally
git clone <ACTUAL-REPO-CLONE-URL>
cd checkout-api
npm ci
cp .env.example .env
npm run dev

Windows PowerShell: Copy-Item .env.example .env

Do not commit .env. Obtain secret configuration via the secrets management tool.

## Testing
npm run lint
npm test
npm run build

## Configuration
See .env.example for variable names.
Do not place real passwords, API tokens, or secrets in the example file.

## Structure
- src/: application source code
- tests/: test suites
- docs/architecture.md: architecture and dependencies
- docs/api.md: API contract
- docs/runbook.md: operations and recovery

## Contributing
Create a branch from the integration branch, open a pull request, run CI,
request code review, and satisfy repository merge checks.
See CONTRIBUTING.md.

## Ownership and Support
Owning team: Commerce Backend.
Contact: team's internal technical support channel.
```

**Note on the template:** `npm ci` requires the corresponding lockfile; `npm run dev`, `lint`, `test`, and `build` should only be used if the corresponding scripts exist in `package.json`. The `cp` command in the example is for Unix environments; PowerShell users use `Copy-Item` as suggested. If the project uses Java, Go, Python, or .NET, replace the command block to fit that ecosystem.

### 3.2. Writing a concise, usable README

- Start with a concrete purpose; avoid vague descriptions like "API repository".
- Put setup/run instructions before lengthy architecture sections; newcomers need to get the application running first.
- Put commands in code blocks with appropriate languages (`bash`, `powershell`); verify them whenever dependencies or runtimes are updated.
- Move lengthy content into `docs/` and link to it from the README so readers do not have to scroll through hundreds of lines.
- Use relative paths for documents in the repo, e.g., `[Architecture](docs/architecture.md)`.
- Never expose sensitive internal URLs, credentials, operational accounts, or sample data containing personal information in the README.
- Pipeline badges can be used if they provide real value; badge status does not replace checking specific builds and commits.

Bitbucket Cloud supports rendering README content in Markdown and several other formats. Placing `README.md` at the repository root is the standard way to display its content on the source page.

## 4. Understanding how Git processes .gitignore

The `.gitignore` file usually sits at the **repository root** and must itself be **committed** so all members apply the same rules. You can place `.gitignore` inside a subdirectory if specific rules are needed; patterns are then interpreted relative to that file's location.

`.gitignore` only affects paths that are **not yet tracked by Git**. It **does not automatically delete** already committed files and **does not prevent** users from explicitly adding files via other mechanisms (e.g., `git add -f`).

### 4.1. Important syntax

| Pattern | Meaning at the root `.gitignore` level |
| --- | --- |
| `# comment` | Comment line |
| `*.log` | Ignore files ending with `.log` at all directory levels |
| `node_modules/` | Ignore directories named `node_modules` at all levels |
| `/dist/` | Ignore only the `dist` directory directly at the repo root |
| `.env` | Ignore files named `.env` |
| `.env.*` | Ignore files prefixed with `.env.`, e.g., `.env.local` |
| `!.env.example` | Exception: allow `.env.example` to be tracked again |
| `docs/generated/` | Ignore the `generated` directory inside `docs`, relative to the root ignore file |

Two common pitfalls:

1. `node_modules/` and `/node_modules/` are not completely identical: a **leading** `/` anchors the path relative to `.gitignore`; a **trailing** `/` indicates a directory.
2. `!` can re-include a path, **but it cannot rescue a file inside a parent directory that is completely ignored** unless the parent directory is un-ignored first. Therefore, to version a template file inside an excluded directory, you must redesign the pattern or re-include the parent directory properly.

Patterns are evaluated according to Git rules; the last matching rule can determine the status within the same priority level. Standard reference: [gitignore — Git reference](https://git-scm.com/docs/gitignore).

### 4.2. Sample .gitignore for a Node.js project

```gitignore
# Dependencies reinstalled from package.json and lockfile
node_modules/

# Build / test / cache outputs
dist/
build/
coverage/
.nyc_output/
.cache/

# Logs and temporary files
*.log
*.tmp

# Local configuration containing secrets or machine-specific settings
.env
.env.*
!.env.example

# IDE and OS files
.idea/
.vscode/
.DS_Store
Thumbs.db
```

**Adapt to reality:** a repository publishing a static site might need to commit `dist/`; a VS Code project might intentionally version certain files in `.vscode/` such as `extensions.json`; polyglot projects must add appropriate rules. Do not copy a massive ignore template without knowing what it excludes.

**Files typically worth tracking:** `README.md`, `.gitignore`, `package.json`, `package-lock.json` (or the chosen lockfile), source code, tests, `docs/`, `.env.example` stripped of secrets, and `bitbucket-pipelines.yml` if using CI/CD. The lockfile is critical for CI to install dependencies consistently and should not be ignored automatically.

### 4.3. .env.example vs. .env

To show teammates which configuration values are needed, create **`.env.example` containing placeholder values**:

```dotenv
PORT=3000
PAYMENT_API_URL=https://example.invalid
PAYMENT_API_TOKEN=replace-with-value-from-secret-manager
LOG_LEVEL=info
```

Learners copy the template file to `.env` and fill in real parameters through a secure channel. `.env` is ignored; `.env.example` is committed thanks to the `!.env.example` exception.

**Never use real data in template files.** The `example.invalid` URL is reserved for unreachable examples, helping avoid accidentally pointing to real systems. In Bitbucket Pipelines, secret configuration should be stored via secured variables or a secret manager scoped appropriately to the repo/deployment. Never print tokens to build logs or PR comments.

### 4.4. How to verify ignore rules

After creating the file, run at the repository root:

```bash
git status --short
git status --ignored --short

# Shows which rule is ignoring these files, if any
git check-ignore -v .env
git check-ignore -v node_modules/example.js

# .env.example should remain trackable
git check-ignore -v .env.example
```

When `.env.example` is re-included via a negation rule, `git check-ignore -v` may display the negated rule; to verify whether it will be staged, check `git status` and `git add -n .env.example` (dry-run). Running the check against nonexistent paths can still be useful, though some output depends on file/path state; you can use `git check-ignore -v --no-index <path>` to test patterns without considering tracked files.

**Mandatory pre-commit check:** `git diff --cached --name-only` must show only files you actually intend to commit to the repository.

### 4.5. What if a file is already tracked by Git?

Suppose `config/local.json` was previously committed. Adding a pattern to `.gitignore` **does not make Git stop tracking it**. If you only want to untrack the file while keeping the local copy:

```bash
# First add "config/local.json" to .gitignore
git rm --cached -- config/local.json
git add .gitignore
git status
git commit -m "chore: stop tracking local configuration"
```

`git rm --cached` removes the file from the **Git index** so the next commit removes it from the branch, while keeping the file in the user's working directory. It **does not erase history**.

If the file ever contained a **real secret**, treat it as exposed to everyone with read access to the history: revoke/rotate the secret immediately, assess logs and usage, and follow incident response procedures. Removing the file in a new commit does not make the secret disappear from old commits. Rewriting history should only be done in coordination with the repository owner and security procedures, as it can affect branches, clones, and pull requests.

## 5. Documentation structure for a multi-contributor repository

An initial structure should be small enough to maintain, yet informative enough for development, testing, and operations.

```text
checkout-api/
├── README.md
├── .gitignore
├── .env.example
├── package.json
├── package-lock.json
├── bitbucket-pipelines.yml       # once Bitbucket Pipelines is configured
├── CONTRIBUTING.md               # contribution and pull request workflow
├── SECURITY.md                   # security reporting channel, no secrets
├── src/
│   └── ...
├── tests/
│   └── ...
└── docs/
    ├── README.md                 # documentation index (optional)
    ├── architecture.md           # components, dependencies, data flow
    ├── api.md                    # API contract and safe examples
    ├── runbook.md                # operations, monitoring, recovery
    └── adr/
        └── 0001-api-versioning.md # architecture decision record (ADR)
```

Lines with `...` are illustrative; do not create dummy files just to fill out the tree. Not every project needs every file on day one. A small library might start with README, `.gitignore`, and `CONTRIBUTING.md`; a system heading to production should have a runbook and incident guide early on.

### Role of each document

| File | Recommended content | Beneficiaries |
| --- | --- | --- |
| `README.md` | Overview, setup/run/test, docs links, owning team | Newcomers, reviewers, support engineers |
| `CONTRIBUTING.md` | Branch/commit conventions, pre-PR tests, reviewers, and merge checks | Contributors |
| `docs/architecture.md` | Components, request flows, dependencies, system limits | Developers, architects, reviewers |
| `docs/api.md` | Endpoints, auth, request/response, errors, versioning | Integration teams, QA |
| `docs/runbook.md` | Environments, safe diagnostic commands, metrics, alerts, rollback | Operations, on-call |
| `docs/adr/*.md` | Context, decision, options considered, consequences | Anyone needing to understand design rationale |
| `SECURITY.md` | How to report security issues and supported scope, no credentials | Security issue reporters |

**Documentation conventions:** use stable filenames, lowercase with hyphens where convenient; maintain a single entry point in `README.md`; link relatively between files; verify links after every rename or move. If there is sensitive internal documentation, store it in a space with appropriate access permissions rather than copying confidential data straight into the repository.

Example of a short `docs/README.md` index:

```markdown
# Checkout API Documentation

- [Architecture and data flow](architecture.md)
- [API contract](api.md)
- [Operations and recovery](runbook.md)
- [Architecture decision records](adr/)
```

Linking directly to the `adr/` **directory** may not render a clear index in every viewer; it is better to create `docs/adr/README.md` if there are many ADRs and link to that file instead.

### Architecture Decision Record (ADR) template

```markdown
# ADR 0001 — API Versioning Convention

- Status: Accepted
- Date: 2026-12-15
- Context: Multiple clients need compatibility when the API evolves.
- Decision: Maintain backward-compatible changes under /v1.
- Alternatives: Create /v2 for every change.
- Consequences: Compatibility testing is required; only bump major version on breaking contract changes.
```

The date and context above are examples, not real decisions of a project. When creating real documentation, the architecture owner must validate the content.

## 6. Integrating documentation into the team's Bitbucket workflow

Changes to the README, `.gitignore`, and docs directly affect others, so they should follow the standard Git workflow:

```mermaid
flowchart LR
  A["Create/update docs"] --> B["Verify ignore rules, links, commands"]
  B --> C["Commit to branch"]
  C --> D["Push, open pull request"]
  D --> E["Code review + CI/merge checks"]
  E --> F["Merge into main branch"]
  F --> G["Newcomers use README; ops team uses docs"]
```

Recommended branch `docs/BOOT-001-repo-baseline` and PR title **BOOT-001: Initialize README, .gitignore, and baseline documentation**. Reviewers should verify:

- Commands in the README match the application's actual scripts and runtime versions.
- `.gitignore` does not accidentally exclude critical files such as lockfiles, approved test fixtures, or configs that must be versioned.
- `.env.example` contains no real secrets, production data, or personal information.
- Links inside README and `docs/` work.
- The documentation structure has an owner responsible for updating it when APIs/processes change.
- PR pipelines, branch restrictions, and merge checks (if configured) pass requirements.

**Documentation is part of code changes:** when updating an API, build method, or deployment behavior, update the relevant documentation **in the same PR** to prevent code and guides from drifting out of sync.

## 7. Git operations by scenario

### 7.1. Scenario A — Bitbucket repository already has an initial README

After cloning as described in section 2, create a branch to update the README and add files:

```bash
git switch -c docs/BOOT-001-repo-baseline

# Create/edit README.md, .gitignore, .env.example, and docs/ in your editor
git status
git diff --check

# Before staging, review filenames and sensitive data
git add README.md .gitignore .env.example docs/
git diff --cached --stat
git diff --cached

git commit -m "docs: establish repository README and contribution guide"
git push -u origin docs/BOOT-001-repo-baseline
```

The paths `docs/` and `.env.example` must actually exist before running `git add`. If there is no `.env.example` or `docs/` has not been created yet, omit those paths from the command; Git does not track **empty directories**, only files.

Create a PR from `docs/BOOT-001-repo-baseline` into the actual target branch (e.g., `main`), assign reviewers, and inspect the diff and CI. Do not assume every repo allows direct pushes or merges into `main`.

### 7.2. Scenario B — Local code not yet using Git

Create an **empty repository** on Bitbucket (`Include a README? → No`). Inside the existing code directory, before running `git add`:

```bash
git init
git branch -M main

# Create README.md, .gitignore, .env.example before staging
git status --short
git add README.md .gitignore .env.example src/ tests/ package.json package-lock.json
git diff --cached --stat
git diff --cached
git commit -m "chore: initialize checkout API repository"

git remote add origin git@bitbucket.org:acme-engineering/checkout-api.git
git push -u origin main
```

These are **illustrative commands**; folders, files, and URLs must be replaced to match your actual repository. `git branch -M main` renames **the current branch**; it does not erase commit history. If the remote repository already has branch protection or a policy disallowing direct pushes to `main`, follow your admin's instructions to establish the initial branch or push an allowed branch. Never bypass permissions just to make an example work.

### 7.3. Scenario C — Local code is already a Git repository

Preserve local history and prepare the README/ignore rules with a regular commit. Create an **empty** remote on Bitbucket, then run:

```bash
git status
git log --oneline -3

# Ensure README, .gitignore, and docs have been reviewed
git add README.md .gitignore
git diff --cached
git commit -m "docs: add repository overview and ignore rules"

# Run only when no remote named origin exists yet
git remote add origin git@bitbucket.org:acme-engineering/checkout-api.git
git remote -v
git push -u origin HEAD
```

`git push -u origin HEAD` pushes the **current branch** to a branch of the same name on the remote without forcing history rewrites or branch renames. If `origin` already exists, verify its URL and configuration instead of adding it again. If `git commit` reports "nothing to commit", the files may already be tracked or unchanged; inspect `git status` before deciding the next step.

**When the remote accidentally already has a README commit:** local push may be rejected because the two sides have divergent histories. Never use `--force` to overwrite someone else's commits. The safe approach is to coordinate with an administrator, clone the remote and import the code via controlled commits/PRs, or agree on a strategy to merge the histories before proceeding.

## 8. Quality checks before opening a pull request

You can use the following checklist in the initialization PR:

| Check | How to verify | Expected result |
| --- | --- | --- |
| README states purpose and owner | A newcomer reads the README in Bitbucket | Knows what the repo does and who to ask |
| Setup/run/test steps work | Run commands on a clean machine matching requirements | No missing steps or files |
| Ignore rules are accurate | `git status --ignored --short`, `git check-ignore -v` | Dependencies/logs/local env are not staged |
| Template config is safe | Review `.env.example` and staged diff | No real passwords or tokens |
| Required files are versioned | `git diff --cached --name-only` | Includes README, .gitignore, lockfile, required docs |
| Doc links are valid | Click relative links from README/Bitbucket | No broken links |
| PR changes only doc baseline | Inspect diff in Bitbucket | No unrelated feature changes mixed in |
| Team quality gates | CI + reviewers + merge checks | Meets repository policy |
| Post-merge | Check Source page and re-clone if needed | README renders, documentation is accessible |

**Final check commands:**

```bash
git status
git diff --check
git diff --cached --check
git diff --cached --name-only
git log -1 --oneline
```

If the project already has Markdown, formatting, or link checks, run them in the PR's CI. For documentation-only changes in a repository without CI yet, manually verify at minimum the commands, paths, and exclusion of sensitive files. Do not conclude safety solely because a pipeline is green.

## 9. Common errors and troubleshooting

| Symptom | Why it happens | Resolution |
| --- | --- | --- |
| README shows Bitbucket's sample guide instead of the project | Initial template content was not replaced | Rewrite the README for the repository and review via PR |
| `.env` still appears in `git status` | Pattern missing, file outside scope, or already tracked | Use `git check-ignore -v`; if already tracked, see `git rm --cached` and audit history |
| `.env.example` gets ignored | `.env.*` pattern lacks exception or parent directory is ignored | Add the proper exception and verify with `git add -n` |
| Build or tests miss important files | `.gitignore` is too broad, excluding configs/fixtures by mistake | Narrow patterns, commit required files, and re-verify CI |
| `git push` fails with non-fast-forward on first push | Remote already has its own README/initial commit | Inspect remote history and integrate safely; do not force-push |
| New repo does not show `docs/` folder on Bitbucket | Folder contains no tracked files yet | Add a README or real doc files inside `docs/` |
| README has `npm run dev` but running it fails | Scripts/runtime/dependencies do not match reality | Sync README with `package.json` and lockfile; test on a clean machine |
| Documentation links return 404 | File renamed, wrong casing, or wrong path | Check relative links and paths on Bitbucket |
| Committed token was deleted from working tree | Secret still exists in old commits | Revoke/rotate immediately, notify security team, and remediate history per procedure |
| New hires do not know who to send PRs to | Missing owner/CONTRIBUTING and default reviewers | Add contacts, review rules, and appropriate default reviewers |

## 10. Comprehensive hands-on lab

**Context:** Your team develops `checkout-api` in the `acme-engineering` workspace, `COMMERCE` project. The repository uses Node.js and has `src/` and `tests/` but lacks standard documentation. The team wants fast onboarding, protection for local config, and documentation reviewed via PR.

### Requirements

1. Create or update `README.md` with sections for purpose, environment prerequisites, local execution, testing, configuration, contributing, and support contact.
2. Create `.gitignore`, ignoring at minimum `node_modules/`, `dist/`, `coverage/`, `.env`, and `*.log`, while still allowing `.env.example` to be tracked.
3. Create `docs/architecture.md` (components and a simple diagram), `docs/api.md` (at least one hypothetical endpoint), and `docs/runbook.md` (health check, where to view logs, incident handling).
4. Use `git status`, `git check-ignore`, and `git diff --cached` to verify files before committing.
5. Put the changes on a dedicated branch and open a PR describing the purpose, doc tests, and risks.
6. After merging, open the **Source** page on Bitbucket, read the README, and navigate to all three docs files via links.

**Suggested snippet for `docs/architecture.md`:**

```markdown
# Checkout API Architecture

## Components
- HTTP API: receives checkout requests.
- Payment adapter: calls the payment gateway.
- Order store: persists order state.

## Primary Flow
Client → Checkout API → Payment adapter
                     → Order store

## Dependencies
- Payment gateway: timeouts, retries, and idempotency require explicit policy.
- Data store: migrations must remain compatible with the running version.

## Contact
Commerce Backend is responsible for reviewing architectural changes.
```

### Passing criteria

- Someone outside the team can follow the startup steps in the README on the defined environment.
- `.env` is not accidentally staged, while `.env.example` can be committed and contains no real secrets.
- There are working links from the README to the appropriate detailed documents.
- All changes reside in a PR with a clear purpose; reviewers inspect the content and pipeline/merge checks if configured.
- The team can explain why `.gitignore` does not remove secrets from Git history.

### Self-check

1. Why should you select **Include a README? → No** if you already have a local Git repository and plan to push its entire history?
2. How does `.gitignore` differ from `README.md` in terms of audience and function?
3. What problem can the `.env.*` pattern cause for `.env.example`, and how do you handle it?
4. Why should `package-lock.json` not be ignored in a typical Node.js project?
5. Does deleting `.env` in a new commit make a token that appeared in an earlier commit safe?
6. When build command configurations change, which parts of the documentation need to be updated?
7. Why should `docs/runbook.md` be validated by an operations reviewer before being used during an incident?

## 11. References

- [Atlassian Support — Create a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-in-bitbucket-cloud/): choosing workspace/project, repository, privacy, and README creation options.
- [Atlassian Support — README content](https://support.atlassian.com/bitbucket-cloud/docs/readme-content/): adding, editing, and rendering READMEs in the Bitbucket UI.
- [Atlassian Support — Add unversioned code to a repository](https://support.atlassian.com/bitbucket-cloud/docs/add-unversioned-code-to-a-repository/): initializing local Git and pushing to Bitbucket.
- [Atlassian Support — Reduce repository size](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/): avoiding committing build artifacts, dependencies, and unnecessary files.
- [Git Documentation — gitignore](https://git-scm.com/docs/gitignore): pattern syntax, precedence, and limitations with tracked files.
- [Git Documentation — git rm](https://git-scm.com/docs/git-rm): untracking files using the `--cached` option.

> **Remember:** The README helps teammates **get started**, `.gitignore` helps Git **track only what should be versioned**, and `docs/` helps the entire team **understand, modify, and operate** the project. All three should be maintained alongside source code through pull requests and code reviews.
