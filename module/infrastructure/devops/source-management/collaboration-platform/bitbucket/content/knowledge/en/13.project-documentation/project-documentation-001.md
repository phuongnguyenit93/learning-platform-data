# Designing a README to Help Newcomers Use a Repository on Bitbucket Cloud

A repository may contain very good source code and still be difficult to use if newcomers do not know **what the project does, what permissions are needed, how to set up the environment, what commands to run, and whom to ask when errors occur**. The **`README.md`** file is the starting point for answering those questions as soon as a reader opens the repository on Bitbucket Cloud or clones the code locally.

This lesson belongs to the **Project Documentation** chapter of the **COLLABORATION_BITBUCKET** module. A well-designed README helps members quickly join the collaboration workflow on a Git workspace/repository, create branches, open pull requests (PRs), conduct code reviews, and follow merge checks. The README should also direct readers to Bitbucket Pipelines, runner, webhook, security, and release documentation **when actually needed**, instead of cramming all operational documentation into one long page.

> **Scope:** This guide targets **Bitbucket Cloud** and Git repositories. The `acme-dev/order-api` example is only a hypothetical project; commands, files, and tool versions in examples must be adjusted for the real repository. Do not copy illustrative configurations into production without team confirmation.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify the **target audience** of a README and the questions newcomers must have answered.
2. Design a README structure including an introduction, prerequisites, quickstart, configuration, testing, collaboration, and support.
3. Write **concrete, verifiable** clone/install/run commands instead of just saying "install dependencies."
4. Distinguish **mandatory information in the README** from detailed documentation that should move to `docs/`, `CONTRIBUTING.md`, or operational pages.
5. Present private repository access instructions and environment variables **without exposing secrets**.
6. Create and update a README on Bitbucket Cloud via the UI or through a branch/PR.
7. Verify a README by re-running the steps on a clean environment.
8. Establish a checklist and process to maintain the README as code, tools, and release practices change.

## 2. The README Is the Repository's "Front Door," Not a Warehouse for Everything

Atlassian describes the README as reference documentation for visitors to a repository and the steps that help them get the application working. In Bitbucket Cloud, a README can be created right when creating a repository; the **`README.md`** file is interpreted as Markdown and can be edited from the Source view. Bitbucket also supports several other README formats, but Markdown fits most development teams because it is easy to read in Git and review via diffs.

### Three Common Reader Groups

| Reader | What they need to know in the first few minutes | What they usually need afterward |
| --- | --- | --- |
| **Developer new to the project** | What this repo does, clone permissions, tool versions, run and test commands. | Code structure, how to create branches/PRs, style, and review workflow. |
| **Reviewer or developer from another team** | Service purpose, how to verify changes, related APIs/contracts. | Architecture docs, testing conventions, and integration impact. |
| **QA, DevOps, or on-call support** | Environments, dependencies, health-check endpoints, CI/CD links. | Deployment guides, incident handling, logs, rollback, and ownership contacts. |

A good README creates **the shortest path for the common case**, then provides links to detailed guides. A newcomer should not have to read the entire architecture just to run a unit test.

### Observable Success Criteria

Someone granted appropriate permissions and with the necessary background knowledge can:

- Recognize which service/product this repository belongs to and what is **out** of scope.
- Clone the right repo and default branch, and know whom to contact if they lack permissions.
- Identify prerequisites, install dependencies, and apply minimal configuration.
- Run the service or at least run the supported test suite; understand the expected success output.
- Find the right documentation if they need additional secrets, supporting services, CI/CD permissions, or business context.
- Know how to propose code/documentation fixes via a branch and pull request.

A README cannot replace real access permissions: a link to a private repository does not help an unauthorized person read the code. Nor should a README hand out credentials to "help newcomers onboard faster."

## 3. Design Principles: Concise Up Front, Deep When Needed

| Principle | How to apply | Avoid |
| --- | --- | --- |
| **State the purpose clearly** | Describe the project in 2–4 sentences, including users and the problem solved. | "This is Team A's repo" without saying what the app does. |
| **Quickstart before details** | Place a copyable fast path near the top of the README. | Putting 20 pages of design ahead of the first run command. |
| **Each step has preconditions and results** | State "requires Node LTS per `.nvmrc`", the command, and where to check success. | "Install the latest Node and run as usual." |
| **Separate required vs. optional dependencies** | Mark "unit tests run without DB", "integration tests require Docker." | Forcing everyone to install the entire production stack for simple tasks. |
| **Link details in the right place** | Use `docs/setup.md`, `docs/architecture.md`, `CONTRIBUTING.md` when those files exist. | Copying the same long content across multiple places where it easily drifts. |
| **Secure by default** | Use dummy values and `.env.example`; point to the secret provisioning workflow. | Pasting tokens, passwords, or sensitive internal URLs into the README. |
| **Tested like code** | Re-run commands on a clean environment and review the README in PRs. | Leaving commands that worked a year ago without updating them. |

### README Reader Journey Diagram

```mermaid
flowchart TD
    A["Newcomer opens repository"] --> B["README: What is the project?"]
    B --> C["Access permissions and prerequisites"]
    C --> D["Clone + install dependencies"]
    D --> E["Local config using sample data"]
    E --> F["Run application / run tests"]
    F --> G{"Matches expected output?"}
    G -->|"Yes"| H["Work on feature branch and PR"]
    G -->|"No"| I["Troubleshooting + support channel"]
    I --> E
    H --> J["Deep docs: docs/, CI/CD, architecture"]
```

This diagram is for learning purposes; **do not assume Bitbucket Cloud will render every type of Mermaid diagram inside a README**. In a real README, use links or diagrams/images with verified rendering support.

## 4. Sections a Repository README Should Have

There is no single template that fits every project. For an application or service that others need to run locally, the following structure is usually clear enough:

| Order | Section | Essential content |
| --- | --- | --- |
| 1 | **Name and Introduction** | Official name, purpose, value, status, or scope. |
| 2 | **Quickstart** | Shortest path from clone to a successful result. |
| 3 | **System Requirements** | Git, runtime, package manager, Docker/database if mandatory, required permissions. |
| 4 | **Local Configuration** | Environment variables, sample file, how to obtain secrets via an approved channel. |
| 5 | **Common Commands** | Run, test, lint, build, format; explain when to use each. |
| 6 | **Structure Overview** | Key directories and starting points for reading code. |
| 7 | **Contributing Workflow** | Branch/commit conventions, PRs, reviewers, merge checks, and CI. |
| 8 | **Troubleshooting** | Most frequent errors, causes, and safe verification steps. |
| 9 | **Related Documentation** | Architecture, API, deployment, security, operations, and ADRs when present. |
| 10 | **Contacts and Ownership** | Responsible team, support channel, how to report bugs or propose changes. |

**Prioritize the information needed for first-time success**; for example, a library that only provides an SDK can replace "run the server" with "install the library and run the first example." A repo containing only IaC should not pretend to have an `npm run dev`; replace it with format checks, cloud permissions, and how to run safely against an environment.

### The README Is Not the Right Place for Every Detail

| Document | What should it contain? | Relationship to the README |
| --- | --- | --- |
| `README.md` | Introduction, quickstart, main commands, links to details. | **Starting page** for newcomers. |
| `CONTRIBUTING.md` | Branch, commit, PR, review, test, and code quality conventions. | README points here for contribution details. |
| `docs/setup.md` | Full cross-OS guide, supporting services, sample data. | README only gives quickstart and links to advanced setup. |
| `docs/architecture.md` | Architecture, components, data flow, design decisions. | README only summarizes in 1 paragraph and links. |
| `docs/runbook.md` | Deployment, monitoring, alerts, rollback, incident handling. | README notes where to find it, without putting sensitive data in public pages. |
| `SECURITY.md` or internal policy | How to report vulnerabilities and security principles. | README only points to the right channel; never disclose vulnerabilities/secrets. |
| `bitbucket-pipelines.yml` | Declaration of Bitbucket Pipelines CI/CD steps. | README explains corresponding local commands and links builds if available. |
| Jira / Confluence / Wiki | Business requirements, team decisions, cross-functional documentation. | README provides owned links, avoiding scattered core information. |

It is not necessary to create all of these files for a small project. **Only link to paths that actually exist** or clearly state that the doc is under construction; broken links usually cause more confusion than not having the section yet.

## 5. Designing a Quickstart: From a Clean Environment to the First Result

This is the most important section for newcomers. A useful quickstart includes **entry preconditions, exact commands, expected output, and where to troubleshoot**.

### Step 1 — State Prerequisites Explicitly

Do not just write "environment installed." A better example:

```text
Development environment requirements:
- Git: to clone the code and submit pull requests.
- Node.js: use the version declared in .nvmrc/package.json.
- npm: use with the committed package-lock.json.
- Git Credential Manager (HTTPS) or an SSH key registered in Bitbucket.
- Read repository permission to clone; Write permission to push branches.
```

**Distinguish clearly:**

- **Required versions:** cite the exact source of truth (`.nvmrc`, `engines`, toolchain file, or project docs). Do not write "latest Node" if the project only supports a specific version line.
- **Software used only for advanced tests:** mark as optional; for example, Docker is needed for integration tests but not for running unit tests.
- **Accounts and permissions:** who gets invited to the workspace/repository, whether VPN/SSO is required; avoid describing opening public access as a workaround for permission errors.

### Step 2 — Guide Cloning the Right Repository

Bitbucket Cloud has a **Clone** button inside the repository. The README should tell readers to **copy the URL from the Clone button** or provide a URL consistent with the current workspace/repo:

```bash
# HTTPS example: suitable when Git Credential Manager is set up
git clone https://bitbucket.org/acme-dev/order-api.git
cd order-api

# Or SSH: use instead of HTTPS if your machine has an SSH key configured
# git clone git@bitbucket.org:acme-dev/order-api.git
```

The two URLs above are **examples**, not real repositories. For private repos, users need Read permission. Being logged into Bitbucket in a browser **does not automatically authenticate Git CLI over SSH/HTTPS**: HTTPS may use Git Credential Manager/API tokens; SSH requires a private key matching a registered public key.

### Step 3 — Install Dependencies from the Lockfile

For a **Node.js project using npm with `package-lock.json`**:

```bash
node --version
npm --version
npm ci
```

`npm ci` uses the dependency tree from the lockfile and is generally suited for reproducible installs. If the project uses pnpm, Yarn, Gradle, Maven, Python, or Go, the README must specify the **exact tool and commands of that project**. Do not copy `npm ci` into a repository that does not use npm or has no lockfile.

### Step 4 — Configure from a Sample File

If the app needs environment variables, provide a sample file safe to commit, such as `.env.example`, and document the path clearly:

```bash
# macOS/Linux/Git Bash
cp .env.example .env

# Windows PowerShell (run one of the two commands, not both)
# Copy-Item .env.example .env
```

Sample for a demo app **requiring no secrets**:

```dotenv
PORT=3000
LOG_LEVEL=info
```

In a real README, each variable should have a table:

| Variable | Required? | Non-sensitive example | Purpose |
| --- | --- | --- | --- |
| `PORT` | No, if a default exists | `3000` | HTTP port of the application. |
| `LOG_LEVEL` | No | `info` | Local logging level. |
| `DATABASE_URL` | Depends on architecture | `<local-db-connection-string>` | DB connection string; never commit real values. |
| `API_TOKEN` | Only when integration needs it | `<provided-securely>` | Secret that must be obtained via a separate provisioning mechanism. |

**Security:** Do not put real secrets in `.env.example`, the README, commit messages, screenshots, PRs, or CI output. `.env` containing secrets must stay out of Git (usually protected via `.gitignore`); updating `.gitignore` after a secret has already been committed **does not remove the secret from history**, so the secret must be revoked/rotated per procedure.

### Step 5 — Run the Application and Verify Output

In a **hypothetical Node.js application example** with a `dev` script in `package.json` and a `GET /health` endpoint:

```bash
npm run dev
```

In another terminal:

```bash
curl http://localhost:3000/health
```

Expected output of the **illustrative** application:

```json
{"status":"ok"}
```

So readers know they succeeded, a real repository's README must describe **actual observable output**: URL, startup logs, HTTP code, endpoint, or verification command. If there is no health endpoint, replace it with real test/CLI output. Do not write `{"status":"ok"}` when the system does not implement it.

### Step 6 — Run Minimal Tests

```bash
# Only use when the repository's package.json defines these scripts
npm test
npm run lint
```

The README should state **which commands must pass before opening a PR**, quick unit test commands, integration test commands needing supporting services, and how to view Bitbucket Pipelines. If a command can delete data, migrate schemas, or touch production, do **not** put it in the quickstart as a default action.

## 6. Complete Minimal README Example

Below is a **sample `README.md` for a hypothetical Node.js application** named `order-api`. It assumes a real repo has `package-lock.json`, `.env.example`, a `package.json` with `dev`, `test`, and `lint` scripts, a `/health` endpoint, and files under `docs/`. This sample is a design skeleton, **not a verified README for an existing project**.

````markdown
# Order API

Internal service that processes and validates orders before persisting them to the system.
This repository contains the API and unit tests; the web UI lives in another repository.

## Quickstart

Requirements: Git; Node.js per `.nvmrc`; npm; Read permission on the repository.

1. Clone the code:

   ```bash
   git clone https://bitbucket.org/acme-dev/order-api.git
   cd order-api
   ```

2. Install dependencies:

   ```bash
   npm ci
   ```

3. Create local configuration:

   ```bash
   cp .env.example .env
   # PowerShell: Copy-Item .env.example .env
   ```

   Do not put real secrets into `.env.example` or Git.

4. Run the service:

   ```bash
   npm run dev
   ```

5. In another terminal, verify:

   ```bash
   curl http://localhost:3000/health
   ```

   Expected: HTTP 200 and `{"status":"ok"}`.

## Development Commands

| Command | Purpose |
| --- | --- |
| `npm run dev` | Start the application locally. |
| `npm test` | Run unit tests. |
| `npm run lint` | Check style/static analysis rules. |

## Configuration

| Variable | Default | Notes |
| --- | --- | --- |
| `PORT` | `3000` | Local HTTP port. |
| `LOG_LEVEL` | `info` | Log level during development. |

See also the [setup guide](docs/setup.md) when an advanced environment is needed.

## Structure

- `src/`: API code and business logic.
- `test/`: unit tests.
- `docs/`: architecture and detailed guides.
- `bitbucket-pipelines.yml`: CI configuration.

## Contributing

1. Create a branch `feature/<jira-key>-short-description` from the integration branch.
2. Commit within scope and run `npm test` / `npm run lint`.
3. Push the branch and open a PR on Bitbucket targeting the right destination branch.
4. Invite reviewers, resolve comments/tasks, and wait for merge checks.

See [contributing guidelines](CONTRIBUTING.md).

## Troubleshooting

- `npm ci` fails: check Node version and `package-lock.json`.
- Port 3000 already in use: change `PORT` or stop the existing process.
- Cannot clone private repository: verify Read permission and SSH/HTTPS credentials.

## Support and Documentation

- [Architecture](docs/architecture.md)
- [Advanced local setup guide](docs/setup.md)
- [Runbook](docs/runbook.md) — internal authorized personnel only.
- Owner: Order Platform team; reach out via the internally published support channel.

Before sending a support request, provide the command name, redacted error output,
runtime version, and commit hash (do not send tokens or `.env` contents).
````

### Why Is This Sample Accessible?

- The two opening sentences answer **what this project is and what it does not contain**.
- Commands follow the actual workflow order; newcomers do not have to guess commands.
- Each step has inputs and expected outputs for self-verification.
- Uses sample environment variables without providing real credentials.
- Offers next steps to contribute via PR or read architecture/deployment docs.
- Newcomers know where to ask when hitting errors and what information to include when requesting support.

**Critical step before using this sample:** Verify every script, branch name, file, endpoint, permission, and documentation link in the real repository. If `docs/runbook.md` does not exist yet or is not meant for everyone with Read access, fix the link/wording; do not use placeholder URLs as official documentation.

## 7. Writing Readable Markdown on Bitbucket

Bitbucket Cloud can parse and render `README.md` as Markdown. For readability both in the browser and in Git, stick to standard Markdown syntax:

### Clear Heading Hierarchy

```markdown
# Service Name
## Quickstart
### Windows Setup
### macOS/Linux Setup
## Contributing
```

Use only one level-1 heading for the project name in a typical structure. Independent major sections use `##`, and subsections use `###`. Avoid skipping levels or using bold text instead of headings, as readers find navigation harder.

### Code Blocks with Language Identifiers

````markdown
```bash
npm ci
npm test
```
````

Tag blocks with `bash`, `powershell`, `json`, `yaml`, `dotenv`, etc., when appropriate to improve code readability. Do not include a `$` terminal prompt prefix on lines meant to be copied if it causes copy-paste errors.

### Tables and Relative Links

For documents inside the same repository:

```markdown
[Setup guide](docs/setup.md)
[Contributing guidelines](CONTRIBUTING.md)
```

Relative links help documentation follow branches or forked repositories; however, **click and verify links in the Bitbucket UI** after committing, especially links containing spaces, special characters, renamed paths, or files existing only on one branch.

If a link points to Jira, Confluence, or an internal CI dashboard, state clearly that it is a **resource requiring login/access permissions**, so readers do not assume the page is broken upon seeing a 403 error. Never put tokens into a documentation link's URL or query string.

### Images, Badges, and Diagrams

- Only use images when visual explanation adds more value than text; store image files in a managed location in the repo, include short alt text, and ensure they contain no credentials.
- Build, coverage, and release badges are useful **only if the link/value actually updates**. Do not use static green badges to create the impression that Pipelines passed.
- For complex architecture diagrams, provide the diagram source and a text explanation. Do not assume every diagram type or Markdown extension renders the same way on Bitbucket as on GitHub.
- Limit overly wide tables, huge images, or long log excerpts; place detailed logs in supplementary docs/CI if needed.

## 8. Creating and Updating a README in Bitbucket Cloud

### Method A — Create a README When Creating the Repository

Per Atlassian documentation, when creating a new repository in Bitbucket Cloud there is an **Include a README?** field; you can choose to create a README from a **tutorial/template** or skip creating one. For a new repository with no code yet, a README gives visitors on the Source page initial orientation.

**If you already have a local Git repository with commits**, consider carefully before creating a remote README: letting Bitbucket create an initial README commit causes remote and local histories to diverge from different roots, potentially requiring extra sync steps before pushing. In that case, you can create an empty repository and add the README via a branch/commit on top of existing history.

### Method B — Add/Edit a README Directly on Bitbucket

1. Open the right workspace → repository → **Source**.
2. If the repository has no README yet, look for the **Create a README** action.
3. If one already exists, select **Edit README** when you have permission.
4. Write or edit `README.md` and preview the rendered output.
5. Save/commit the change according to your permissions and the current UI; inspect the rendered content afterward.

Editing directly in the UI can work for small changes on repositories where it is allowed. However, for repositories requiring **PRs, reviewers, merge checks, or branch restrictions**, follow the branch/PR workflow; users with Read access cannot arbitrarily edit the README, and protected branches may block direct writes.

### Method C — Update the README via Git and Pull Request

This is usually the best option for multi-person teams because reviewers see the exact documentation lines changed:

```bash
# In an authenticated clone with branch write permission
git fetch origin
git switch main
git pull --ff-only origin main

# Create a docs branch; use the real repository's base branch
git switch -c docs/improve-readme-onboarding

# Edit README.md with your editor, then:
git diff -- README.md
git add README.md
git commit -m "docs: explain local setup for new contributors"
git push -u origin docs/improve-readme-onboarding
```

After pushing, create a PR `docs/improve-readme-onboarding → main` **if `main` is the right integration branch**; state clearly what issue the README solves, which commands were tested, which OSes were verified, and whether onboarding/Pipelines are affected.

If `main` is protected, opening a PR does not allow self-merging without permissions or passing merge checks. For organizations using Jira, you can include the issue key in the branch/commit/PR per convention, but never invent a non-existent key.

## 9. Verifying a README via a "First-Time Setup" Test

**Do not judge a README solely because the prose looks nice.** Test it like someone unfamiliar with the project.

### Three-Level Verification

| Level | How to perform | PASS criteria |
| --- | --- | --- |
| **Static** | Read the README, check headings, and verify paths, commands, and filenames exist. | No broken links, conflicting versions/paths, secrets, or unresolved placeholders. |
| **Execution** | Re-clone into a clean directory/environment and run every step strictly per README. | Commands run with the documented prerequisites and produce observable results. |
| **Newcomer** | Hand the README to a teammate unfamiliar with the project to follow without verbal guidance. | That person completes the quickstart or pinpoints specific gaps in the documentation. |

### Technical Verification Checklist

1. **Start from a clean state:** do not rely on global packages or stale config files incidentally present on the author's machine.
2. **Required permissions:** for private repos, test using a newly provisioned developer role rather than using an Admin account as the sole baseline.
3. **Operating systems:** if the team uses both Windows and macOS/Linux, test key command differences (especially `cp`/PowerShell, shell scripts, and paths).
4. **Versions:** match the actual runtime, package manager, and lockfile; avoid testing only on a machine with a different version than the README states.
5. **App and tests:** run the exact documented scripts, note expected output, and verify how to stop the app.
6. **Links:** open links to Jira, Confluence, `docs/`, and CI using an appropriately scoped role account to spot permission requirements.
7. **Security:** inspect `git status` after the config step; files containing secrets must not show up ready to be committed.

If the quickstart only works after a colleague sends two extra commands in chat, the README is missing those two commands or missing a pointer to the right guide. **Record the gap** and open a PR to update the README.

### Sample README Verification Results Table

| Step | Environment | Expected result | Actual result | Action |
| --- | --- | --- | --- | --- |
| Clone | Git + SSH on Windows | Clone authorized private repo | PASS / FAIL | Check permissions/SSH if failing. |
| Dependencies | Node per `.nvmrc` | `npm ci` completes | PASS / FAIL | Check lockfile/Node. |
| Local config | PowerShell | Create `.env` from sample file | PASS / FAIL | Document `Copy-Item` command clearly. |
| Run | Local | App listens on documented port | PASS / FAIL | Check `PORT` and supporting dependencies. |
| Test | Local/CI | Unit tests run and pass | PASS / FAIL | Fix tests or inaccurate instructions. |

## 10. Common Onboarding Errors and How the README Should Help

| Newcomer issue | Common cause | What the README should explain |
| --- | --- | --- |
| Clone rejected even though Bitbucket opens in browser. | SSH key/GCM not configured; missing Read permission on private repo; wrong workspace. | Exact clone link, supported auth methods, where to request access; never tell them to make the repo public. |
| `npm ci` reports lockfile error. | Missing `package-lock.json`, wrong npm version, repo uses another package manager. | Standard tool and version, how to recognize the lockfile; never delete the lockfile arbitrarily. |
| `npm run dev` reports "Missing script." | README lists an old command or repo lacks that script. | Read `package.json` and update the README alongside code changes. |
| Command copying `.env.example` fails on Windows. | Bash syntax used inside PowerShell. | Provide a `Copy-Item` example or team-supported cross-platform script. |
| App starts but fails to connect to DB. | Supporting service not started, wrong URL/secret. | List local dependencies, how to obtain config values safely, and a secret-free connection check command. |
| Port 3000 already in use. | Another process is using the port. | Show how to change `PORT` and identify the active port from logs. |
| Link to Jira/Confluence returns 403. | Newcomer lacks resource access, not necessarily a broken link. | State permission requirements, owner, and access request channel. |
| README mentions `develop` branch but repo only has `main`. | Stale documentation or copied from another repo. | Use the current integration branch; update README via PR. |
| Local tests pass but Pipelines fail. | Differences in environment variables, lockfile, OS, or tools. | Pipelines link, equivalent test commands, where to find logs, and what info to share when reporting issues. |
| README has broken images/badges after moving repo. | Old absolute URLs, missing permissions, or deleted resource. | Prefer appropriate relative links; re-verify after workspace/repo moves. |

A README does not need to cover every rare error. For common issues, provide **one or two safe diagnostic steps and a link to detailed troubleshooting**. If logs must be analyzed, remind users to redact sensitive data before sharing.

## 11. Maintaining the README Alongside Code and Release Workflows

A README quickly goes stale if written only when the repo is created. Teams should treat onboarding documentation as part of the **Definition of Done** for changes that affect repository users.

### When Must the README Be Reviewed?

- Changing runtime, package manager, or lockfile versions.
- Renaming run/test scripts, folder structures, or config paths.
- Adding supporting services, required environment variables, or secret-request flows.
- Changing the default branch, PR creation flow, reviewers, merge checks, or branch permissions.
- Modifying Bitbucket Pipelines/runner setups that impact local verification commands.
- Changing health-check APIs/endpoints or moving the repo to another workspace.
- Changing team ownership, support channels, or documentation paths.

### Docs-as-Code Workflow

```mermaid
flowchart LR
    A["PR changes setup / build behavior"] --> B["Update README / related docs"]
    B --> C["Test quickstart on suitable environment"]
    C --> D["Reviewer checks code and docs"]
    D --> E["Pipelines and merge checks"]
    E --> F["Merge PR"]
```

For example, a PR updating `package.json` to rename `npm run dev` to `npm run start:dev` must update the README at the same time. Otherwise, anyone cloning the latest commit hits "Missing script." Updating docs in the **same PR** generally makes it easier for reviewers to spot inconsistencies.

### Who Is Responsible?

Assign an **owner** for the README just like a code component owner: the development team owns technical accuracy, reviewers verify commands and security, and newcomers provide onboarding feedback. Do not assign ownership solely to someone "writing docs" who does not actively use the project.

For large multi-OS projects, periodically have someone other than the author re-test the quickstart. What matters is **evidence that the documentation still works**, not a low-value "Updated 2026" line.

## 12. README Design Anti-Patterns to Avoid

| Anti-pattern | Why it hurts | How to improve |
| --- | --- | --- |
| README has only the project name and "contact admin." | Newcomers cannot get started on their own. | Add purpose, prerequisites, clone, quickstart, and support channels. |
| Pasting the entire production deploy runbook at the top of the README. | Hides getting-started steps; increases risk of running wrong commands. | Summarize the release flow and link to a properly scoped runbook. |
| Using `curl ... | bash` without explaining source/verification. | Can execute unvetted code. | Prefer team-reviewed package manager/script commands and explain sources. |
| Copying another project's README and forgetting to update branch names, files, and endpoints. | Documentation looks complete but is factually wrong. | Test every command, link, and path in the new repository. |
| Putting a shared token directly in the README to "save time." | Leaks secrets and makes attribution impossible. | Explain how to request access and use a secret manager or individual credentials. |
| Writing "see Confluence" without a specific page/channel. | Newcomers do not know where to look. | Provide the exact permissioned link and describe what questions it answers. |
| Putting all information inside screenshots. | Hard to search/copy, goes stale quickly, images can leak data. | Use text and code blocks; use images only for supplemental context. |
| Not distinguishing local, test, and production. | Newcomers can easily run dangerous commands against the wrong environment. | Clearly state each command's scope and permission requirements. |
| README says "build green" using a static non-updating badge. | Creates false confidence in CI/CD. | Only use live-backed badges, or link to the Pipelines page. |
| Links that do not exist on the default branch. | Readers hit 404s or outdated pages. | Verify after merge and whenever files are renamed/moved. |

## 13. Hands-On Exercise: Designing a README for Someone Unfamiliar with the Project

**Scenario:** A hypothetical Bitbucket Cloud repository `acme-dev/inventory-service` holds an inventory management service. The team has new developers on Windows and macOS; testing runs on Bitbucket Pipelines. Currently the README contains only the project name.

### Part A — Identify Needs

Write short answers to the following questions:

1. What does this service do, who uses it, and what is **out** of scope?
2. What Git, runtime, and tools do newcomers need? Where is the standard version declared?
3. Is the repo public or private; how do newcomers request Read/Write access and configure SSH/HTTPS?
4. What is the minimal step to see the service working? Is a database required?
5. Which tests must run before opening a PR? Which Pipeline reflects them?
6. If stuck during setup, which person/team provides support and what information must be sent?

### Part B — Write a Proposed README

Create a hypothetical Markdown draft containing: a 2–4 sentence description; Quickstart; Prerequisites; Configuration; Run/Test; Contribution; Troubleshooting; Ownership. You may use the skeleton in Section 6, **but you must adapt commands/filenames to match your exercise's actual technology stack** rather than keeping Node.js if the repository does not use Node.js.

Include at least:

- One clone code block using a hypothetical Bitbucket URL;
- One secret-free configuration instruction;
- One test command with expected success output;
- One relative link to a supplementary doc **existing** in the hypothetical repository;
- One error scenario and a safe verification step.

### Part C — Evaluate with a Rubric

| Criterion | 0 points | 1 point | 2 points |
| --- | --- | --- | --- |
| Purpose | Unclear | Present but vague | Clear service, scope, and users |
| Prerequisites | Missing | Listed but missing versions/permissions | Includes tools, versions, permissions, and environment |
| Quickstart | Cannot run | Has steps but missing expected results | Clear steps with verifiable results |
| Security | Leaks secrets or suggests bypassing permissions | No secret leak but lacks guidance | Safe sample and clear instructions for requesting access/secrets |
| Collaboration | Missing | Only says "send PR" | Covers branches, tests, reviewers, and merge checks |
| Maintainability | Missing | Has links but unverified | Valid links, owner, and update process |

Maximum total **12 points**. Target **10 points** or higher with **zero secret-exposure defects**. A high-scoring README with wrong commands must still be fixed before use in real onboarding.

### Part D — Self-Check Questions

1. Which question should a README answer first: overall architecture or how to run the first step? Why?
2. When should content move out of the README into `docs/setup.md`?
3. Why does having `.env.example` not mean it is acceptable to commit a real `.env`?
4. Why should you avoid writing "latest Node" instead of the project-supported version?
5. Is logging into Bitbucket in a browser enough to clone a private repo over SSH?
6. When changing build commands in `package.json`, must the README be updated in the same PR?
7. How do you verify a README genuinely helps a newcomer rather than just looking well formatted?

**Hints:** (1) Brief purpose then quickstart, linking deep architecture afterward; (2) when setup instructions are long/multi-environment and unnecessary for the first path; (3) `.env` may contain credentials, whereas the sample uses placeholders; (4) risk of runtime/lockfile incompatibility; (5) no, proper SSH keys/credentials and repo permissions are needed; (6) yes, to prevent "Missing script"; (7) clean clone, run through steps, check links, and have a newcomer follow independently.

## 14. Pre-Merge README Review Checklist

- [ ] Repository name and purpose are accurate with clear scope.
- [ ] Newcomers see Quickstart near the top of the page.
- [ ] Clone URL matches the workspace/repository, and authentication guidance is accurate.
- [ ] Prerequisites specify the project's exact runtime/package manager/version/lockfile.
- [ ] Every command in the README exists in code/scripts and has been tested.
- [ ] Windows PowerShell vs. Bash differences are explained where needed.
- [ ] Environment variables, secrets, and access permissions are described safely.
- [ ] Clear expected output is provided for the first run/test.
- [ ] README points to `docs/`, `CONTRIBUTING.md`, runbooks, and internal tools only when links are valid.
- [ ] Content matches the current default branch and branch/PR strategy.
- [ ] Reviewer rules, Pipelines, and merge checks are accurately summarized or linked.
- [ ] No broken links, fake badges, secret-leaking images, or leftover content from another repo.
- [ ] Responsible person/team and support channel are clearly stated.
- [ ] Someone unfamiliar with the repo can follow along without verbal instructions from the author.

## 15. References

- [Atlassian Bitbucket Cloud — README content](https://support.atlassian.com/bitbucket-cloud/docs/readme-content/): creating, editing, how Bitbucket interprets READMEs, and markup formats.
- [Atlassian Bitbucket Cloud — Create a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-in-bitbucket-cloud/): Include a README option when creating a repository.
- [Atlassian Bitbucket Cloud — Clone a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/): cloning over SSH/HTTPS and authentication requirements.
- [Atlassian Bitbucket Cloud — Create a pull request](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/): proposing README changes through the review workflow.
- [Git — gitignore](https://git-scm.com/docs/gitignore): excluding local/sensitive files from Git tracking before commit.

## Summary

**A good README is a verifiable getting-started guide**, not just a repository introduction. Explain **what the project is for**, provide a **quickstart with prerequisites, commands, and expected output**, describe configuration safely, and then link to contributing, architecture, CI/CD, and support docs. In Bitbucket Cloud, the README should be maintained alongside code via branches/PRs and re-tested by newcomers on appropriate environments. When a README takes an authorized member from "just opened the repo" to "running/testing and knowing how to open a PR" without asking basic questions, the documentation has achieved its real onboarding goal.
