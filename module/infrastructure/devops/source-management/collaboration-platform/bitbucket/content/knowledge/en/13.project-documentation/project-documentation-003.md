# Using a Wiki When Supported by the Workspace and Repository

A **wiki** is where a project's living knowledge is collected: getting-started guides, architecture, working conventions, APIs, operational runbooks, and FAQs. When properly connected to a Git repository, a wiki helps developers understand *why* the code is structured as it is, gives reviewers a baseline for evaluating pull requests (PRs), and gives operators incident-handling procedures without digging through old chat threads.

This lesson belongs to the **Project Documentation** chapter of the **`COLLABORATION_BITBUCKET`** module. Learners will choose how to maintain documentation based on actual workspace/repository capabilities, use access permissions, branches, and PRs to manage documentation changes, and link documentation with Jira, Bitbucket Pipelines, webhooks, runners, and team security policies.

> **Important Product Update — December 2026:** Atlassian **discontinued Bitbucket Cloud's built-in Wiki feature starting August 20, 2026**. The native Wiki UI and API have been removed; users can no longer enable or edit Cloud Wikis as described in historical tutorials. Therefore, this lesson distinguishes **historical wiki workflows**, **wikis hosted by other systems/apps**, and **the two currently viable options: Confluence or Markdown docs stored in Git**. Do not interpret the phrase "when supported by the workspace and repository" as claiming Bitbucket Cloud still has an Enable Wiki button.

Confirmed sources: [Atlassian announces sunset of Bitbucket Issues and Wikis, updated Aug 20, 2026](https://community.atlassian.com/forums/discussion/3193882/announcing-sunset-of-bitbucket-issues-and-wikis) and [Atlassian Cloud changes, Sep 2026](https://confluence.atlassian.com/cloud/blog/2026/09/atlassian-cloud-changes-sep-14-to-sep-21-2026).

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain which types of documentation a wiki serves, and how it differs from a README and inline code comments.
2. Verify whether **a wiki is actually available** on the platform being used rather than relying on outdated UI tutorials.
3. Recognize how Bitbucket Cloud repository wikis **used to** operate before deprecation.
4. Select the right replacement: **Confluence** or **docs-as-code** using Markdown inside the repository.
5. Design documentation structure, read/write permissions, ownership, review cycles, and links from Jira/PRs.
6. Migrate legacy wiki content from preserved backups into a new system, verifying links and attachments.
7. Apply branch restrictions, merge checks, CI, secret protection, and update processes so docs never go stale.
8. Build a verification checklist ensuring documentation is usable during onboarding, code review, and incident response.

## 2. What Is a Wiki and Where Does It Sit in the Bitbucket Ecosystem?

A wiki is a collection of **interlinked knowledge pages** featuring navigation structure, edit history, and platform-managed access permissions. Wiki content typically includes text, images, diagrams, command examples, checklists, links, and technical decisions.

Not every product using the word **wiki** offers the same features:

| Component | Suitable content | Storage / control |
| --- | --- | --- |
| **README.md** | Entry point: project overview, quick setup, doc links. | Git repository, per branch and PR. |
| **`docs/` in Git** | Design, configuration, build guides, runbooks, ADRs, and APIs. | Markdown files; versioned per commit/release and protected by Git permissions. |
| **Confluence** | Team docs, product wikis, processes, cross-repo knowledge, and non-coders. | Spaces/pages; permissions and page history managed by Confluence. |
| **Bitbucket Cloud native Wiki (historical)** | Per-repository wiki pages supporting page creation/editing in the legacy UI. | Removed from Bitbucket Cloud on Aug 20, 2026; do not use for new projects. |
| **Other tool/plugin wikis** | Depends on deployed tool, e.g., internal wiki, portal, or docs plugin. | Use only if admins confirm support, permissions, and clear backup policy. |

**Distinguish scope:** Bitbucket Cloud's former wiki was tied to each **repository**, not a single default workspace-wide wiki. A workspace organizes repositories and members; each documentation asset may require separate permissions in the wiki tool or its storage repository. Do not assume someone can view all internal pages simply because they are a workspace member.

### 2.1. When Does a Wiki Deliver Value?

- **Onboarding:** new members find how to clone, set up environments, run tests, and open PRs.
- **Architecture:** service boundaries, API contracts, data flows, security boundaries.
- **Processes:** branch naming standards, review tasks, merge checks, hotfixes, releases.
- **Operations:** runbooks for pipeline failures, offline runners, or broken webhooks.
- **Historical knowledge:** why a decision was chosen and which alternatives were evaluated.
- **Jira collaboration:** links to acceptance criteria and related issue documentation.

Never turn a wiki into a store for **passwords, access tokens, private keys, recovery codes**, raw customer data, or copies of secrets from Git history.

## 3. Verifying Support Before Instructing Usage

The prerequisite is not "being logged into Bitbucket," but that **the current platform actually provides a governed wiki mechanism**.

### 3.1. Selection Decision Tree

~~~mermaid
flowchart TD
    A["Team needs a place to store project docs"] --> B{"Bitbucket Cloud today?"}
    B -->|"Yes, after 20/08/2026"| C["Native Wiki discontinued: DO NOT look for Enable Wiki"]
    B -->|"No / different deployment"| D{"Admin confirms wiki/plugin still supported?"}
    D -->|"Yes"| E["Check version, permissions, backups, and specific guides"]
    D -->|"No"| C
    C --> F{"Content tightly coupled to code and releases?"}
    F -->|"Yes"| G["README + docs/*.md in Git, via PR"]
    F -->|"No, cross-team docs"| H["Confluence or permissioned knowledge portal"]
    E --> I["Use supported wiki per system policy"]
    G --> J["Assign owners, reviews, and link checks"]
    H --> J
    I --> J
~~~

This tree is a **governance guide**, not an automated feature-detection script. If using Bitbucket Data Center or a plugin wiki, consult documentation and administrators for that **exact product/version**. Do not apply historical Bitbucket Cloud Wiki URLs or permissions to Data Center without verification.

### 3.2. Minimum Verification Table

| Question | What to verify | Action |
| --- | --- | --- |
| Using **Bitbucket Cloud** or **Data Center**? | Deployment URL, version, and operator. | Choose the matching guide; never mix menus. |
| Is an official wiki present in that product **today**? | Vendor announcements, current UI, version docs. | If not, choose docs-as-code or Confluence. |
| Are docs shared by **one repo** or **multiple repos**? | Readers, owners, update scope. | Repo docs for a single codebase; doc space for cross-team needs when appropriate. |
| Who can view/edit? | Repo access, Confluence space/page restrictions, or alternative tool ACLs. | Grant least privilege; verify with a representative account. |
| Must docs be versioned per release? | Need to match docs against production commits. | Prefer Git docs tied to tags/SHAs, or state version explicitly on the page. |
| Is there legacy wiki content to preserve? | Saved clone/export, image files, Git history, usage rights. | Plan migration and verify before publishing. |

**Practical takeaway:** For a new repository in **Bitbucket Cloud as of December 2026**, do not search for `Repository settings → Wiki → Enable`. That is an obsolete workflow. Start with a README + `docs/` folder or Confluence.

## 4. Understanding the **Historical** Bitbucket Cloud Wiki to Read Old Docs and Aid Migration

Before discontinuation, Bitbucket Cloud's native wiki provided a **Wiki** item in repository navigation. Older Atlassian docs described **Home**, **Create page**, and **Edit** screens; editors entered content, added a **Message**, and clicked **Save** to record changes. Wiki content was stored in a separate Git repository under the legacy model.

The legacy workflow looked like this:

1. Open a repository that previously had its wiki enabled.
2. Select **Wiki** in the navigation bar.
3. Use **Create page** for a new page or **Edit** on an existing page.
4. Write content in a supported editor format.
5. Enter a change description (Message), save, and check history.
6. Link to other wiki pages using that version's syntax and URLs.

**These steps are historical context, not instructions executable on Bitbucket Cloud today.** Legacy support pages may still appear in search engines, leading learners to believe the feature still works. When encountering pages like [Create or edit a wiki page — legacy Atlassian doc](https://support.atlassian.com/bitbucket-cloud/docs/create-or-edit-a-wiki-page/), cross-check the 2026 sunset notice at the top of this lesson.

### 4.1. What Happened to Legacy Wikis?

Per Atlassian's announcements:
- Starting **April 2026**, new wikis/issue trackers could no longer be enabled on repositories not already using them.
- Starting **August 20, 2026**, native Wiki and Issue tracker were removed from the Bitbucket Cloud UI/API.
- Atlassian recommended **cloning the wiki locally before the cutoff** to preserve content, while directing users toward Confluence and Jira.

Because that milestone has passed, **do not promise that Cloud Wikis can still be cloned directly**. If no copy was saved, check internal backups or contact Atlassian Support to learn feasible options; do not assume a recovery tool or old endpoint exists. Preserve existing evidence before attempting operations on historical data.

### 4.2. A Wiki Was Not the Source Code Repository

Under the legacy mechanism, a wiki was managed as a **separate** data store from source code. Running a normal `git clone` of `payments-api.git` did not automatically include historical wiki content. When inventorying assets to migrate, inventory **wiki pages, attachments, links, and history** independently of the code repo.

Do not guess wiki clone paths like `/<workspace>/<repo>/wiki` and put them into current pipelines: after sunset, the UI/API were removed. Only use official clone URLs saved while still supported, if they point to an organization-verified, accessible backup/remote.

## 5. Current Option A: Markdown Documentation Inside the Repository (Docs-as-Code)

**Docs-as-code** means documentation is stored like source code: written in Markdown, versioned with Git, proposed via branches and PRs, reviewed per workflow, and link-checked before merging.

This option fits when:
- Documentation must **travel alongside the code version** of each release.
- Developers are the primary maintainers.
- Content covers build/test procedures, API configs, and technical troubleshooting guides.
- The team already uses branch restrictions, review tasks, and Bitbucket Pipelines.

### 5.1. Suggested Structure for the Payments Repository

~~~text
payments-api/
├── README.md
├── docs/
│   ├── README.md
│   ├── getting-started.md
│   ├── architecture/
│   │   ├── overview.md
│   │   └── refund-flow.md
│   ├── api/
│   │   └── refund.md
│   ├── decisions/
│   │   └── ADR-0001-refund-authorization.md
│   ├── operations/
│   │   ├── pipelines.md
│   │   ├── runner-recovery.md
│   │   └── webhook-troubleshooting.md
│   └── contributing.md
└── src/
    └── ...
~~~

Purpose of each group:
- **Root `README.md`:** short entry point, quickstart, and link to `docs/README.md`.
- **`getting-started.md`:** guide to cloning, configuring environments, and running tests.
- **`architecture/`:** diagrams, data flows, service boundary decisions.
- **`api/`:** contracts and sanitized request/response examples.
- **`decisions/`:** Architecture Decision Records (ADRs), preserving context and rationale.
- **`operations/`:** CI runbooks, branch/release workflows, runner/webhook incidents.
- **`contributing.md`:** standards for branches, PRs, reviewers, merge checks, and proposing doc edits.

This is **a suggestion**, not a Bitbucket-mandated structure. Teams can simplify based on project size, but should keep **one clear index and clear ownership**.

### 5.2. README as the Homepage of an "In-Git Wiki"

Example `docs/README.md`:

~~~markdown
# Payments API Documentation

## Getting Started
- [Environment setup](getting-started.md)
- [Contributing guidelines](contributing.md)

## Design
- [Architecture overview](architecture/overview.md)
- [Refund flow](architecture/refund-flow.md)
- [Authorization decision](decisions/ADR-0001-refund-authorization.md)

## Operations
- [Bitbucket Pipelines](operations/pipelines.md)
- [Runner recovery](operations/runner-recovery.md)
- [Webhook troubleshooting](operations/webhook-troubleshooting.md)

## Contacts
- Owning team: Payments Platform.
- Business issues: tracked in Jira project PAY.
~~~

Relative links like `(architecture/overview.md)` help documentation resolve inside the repo across branches/tags as long as the file layout stays intact. Write relative paths from the location of the file containing the link; absolute links pointing to `main` may show the latest version rather than the release version.

### 5.3. Writing an Executable Runbook

A runbook is much more useful than "if CI fails, try rerunning." It should specify:
1. **Symptoms:** which pipeline, which logs, and impact thresholds.
2. **Scope:** repository, branch, environment, and customer impact.
3. **Permissions:** who is allowed to read logs, restart runners, or rerun pipelines.
4. **Diagnosis:** read-only checks first; how to distinguish Git authentication, offline runners, network errors, and test failures.
5. **Remediation:** controlled action steps, stop conditions, and rollback plan.
6. **Verification:** pipeline/build and business functionality passing again.
7. **Escalation:** owner, on-call, and Jira ticket.
8. **Review status:** update date and effective commit/version.

Never put secrets into a runbook "to save lookup time"; reference **paths in the secret manager or permissioned procedures** instead of secret values.

### 5.4. Example: Creating Docs via Git and Pull Request

The illustrative commands below apply only when you **have been granted permission** to work in a practice repo:

~~~bash
git clone git@bitbucket.org:acme-engineering/payments-api.git
cd payments-api
git fetch origin
git switch -c docs/PAY-142-refund-runbook origin/main

# Create/edit docs in your editor, e.g., docs/operations/refund-runbook.md.
git status
git diff --check
git add README.md docs/
git commit -m "PAY-142 Document refund runbook and security checks"
git push -u origin docs/PAY-142-refund-runbook
~~~

Next, go to **Bitbucket → Pull requests → Create pull request**, choose source `docs/PAY-142-refund-runbook` and destination `main`. The PR should be checked by a technical reviewer and an operations owner. Never push directly to `main` just because the change is documentation: a wrong command in a runbook or a link leaking data can cause a real incident.

### 5.5. Reviewing Documentation Like Code

A PR updating docs should answer:

| Review question | How to verify |
| --- | --- |
| Does the content **match the software revision**? | Compare against commits/releases and actual configs. |
| Are the commands **safe**? | Classify read-only, mutating, and destructive; avoid dangerous examples without warnings. |
| Are permission preconditions missing? | Document which roles may run commands and approval requirements. |
| Do links and images still open? | Run link checks and test with an appropriately permissioned account. |
| Is sensitive data exposed? | Review diff, scan for secrets, inspect images/logs. |
| Does the doc serve the right reader? | Walk through onboarding steps or rehearse the runbook. |
| Must the change be reflected in Jira/Confluence? | Update indexes and corresponding links. |

When reviewers find flaws, create a **review task** with verifiable criteria instead of writing "docs look off." For example: "`refund-runbook.md` lacks a step verifying data wasn't refunded twice; add idempotency checks and rollback scenarios, then dry-run on staging."

## 6. Automating Documentation Checks with Bitbucket Pipelines

Markdown stored in Git can be checked in CI to catch issues before merging. Checks to consider:

- **Markdown lint:** headings, lists, code fences, whitespace, prose conventions.
- **Link check:** relative paths, external links, image links; private links need proper credential policies.
- **Secret scan:** prevent committing tokens, passwords, private keys, and sensitive data.
- **Build preview:** build a static documentation site if using MkDocs/Docusaurus or equivalent.
- **Review tasks/merge checks:** prevent bypassing critical failures when the Bitbucket plan supports enforcement.

Illustrative `bitbucket-pipelines.yml` snippet **only when the project already defines doc-check scripts**:

~~~yaml
image: node:20

pipelines:
  pull-requests:
    '**':
      - step:
          name: Validate Markdown documentation
          script:
            - npm ci
            - npm run docs:lint
            - npm run docs:links
~~~

The two scripts `docs:lint` and `docs:links` are **team-defined conventions in `package.json`**, not built-in Bitbucket commands. If the project does not use Node, substitute appropriate check steps. Never assume adding this YAML automatically creates scripts or passes checks.

**CI security:** PRs from forks or untrusted branches must not receive production deployment secrets. Self-hosted runners may have broader network/filesystem/cloud IAM permissions than Git permissions; isolate and constrain documentation jobs just like any other job.

## 7. Current Option B: Confluence as a Collaborative Wiki

**Confluence** is the right fit when documentation serves multiple teams, requires direct web editing, tracks page history, grants read access beyond developers, or integrates with Jira.

### 7.1. Designing a Product Documentation Space

Example space `PAY — Payments Engineering`:

~~~text
Payments Engineering (Confluence space)
├── Home / Start here
├── Onboarding Guide
├── System Architecture
│   ├── Service Diagram
│   ├── Refund Flow
│   └── Architecture Decisions (ADR)
├── Development Standards
│   ├── Git and Branch Conventions
│   ├── PRs, Review Tasks, and Merge Checks
│   └── CI/CD, Runners, and Deployment
├── Runbooks
│   ├── Pipeline Failures
│   └── Webhook Handling
└── Jira / Bitbucket Repositories Index
~~~

Every critical page needs:
- **Owner** and a backup owner when unavailable.
- **Scope of applicability** (service, repo, environment, version).
- **Last verified date/commit**.
- **Backlinks** to relevant Jira issues, Bitbucket PRs, or commits.
- **Change proposal method** and approvers for sensitive content.

Templates can help teams write consistent runbooks/ADRs. Never assume everyone in the organization can view every space; Confluence has **space permissions/page restrictions** that must be configured explicitly.

### 7.2. Linking Between Confluence, Jira, and Bitbucket

A "Payments PR Rules" page can link to:
- The `payments-api` repository and related repos.
- Jira pages holding development requirements, e.g., issue `PAY-142`.
- Guidelines for creating PRs, reviewers, merge checks, and branch restrictions.
- Permalinks to `docs/contributing.md` pinned by commit SHA or pointing to `main` noted as "latest version."
- Related pipeline builds, dashboards, or incident runbooks.

**Choose links by need:** `main` links are handy for living docs always staying current; permalinks by **commit SHA** suit release postmortems and reviewed evidence. Readers following links from Confluence still need **Bitbucket permissions** to open private repositories.

### 7.3. Avoiding Two Conflicting Sources of Truth

If both Confluence and `docs/` contain full deployment instructions, they can drift apart after a few releases. Set clear rules:

| Content type | Suggested primary source | How to link |
| --- | --- | --- |
| Quick setup, build/test commands, version-exact config | **Repository `docs/`** | Confluence links to the Git docs. |
| Team directory, cross-system onboarding, collaboration policies | **Confluence** | README links to the corresponding Confluence page. |
| Progress, tasks, bugs, and acceptance requirements | **Jira** | Doc pages cite issues/tickets. |
| Code changes, reviews, merge outcomes | **Bitbucket** | Runbooks/ADRs link to PRs/commits. |
| Test status and deployment artifacts | **Pipelines / CI/CD systems** | Jira/Confluence only link appropriate metadata. |

You do not have to follow this exact split, but **every category of data needs one primary place responsible for updates** to avoid "the wiki says one thing while the code does another."

## 8. Migrating from Saved Legacy Wikis to Git or Confluence

Because Cloud's native Wiki was discontinued, this process applies to **wiki data the organization backed up beforehand** or validly extracted from another still-supported system. Do not assume old wiki URLs/APIs remain accessible.

### 8.1. Inventory Source Documentation

Before migrating, build a table:

| Item | What to record |
| --- | --- |
| Source | Legacy repo/wiki, backup timestamp, custodian holding the copy. |
| Content | List of pages, Markdown files, images, attachments, diagrams. |
| Links | Relative links, cross-wiki links, old permalinks, and Jira/Bitbucket links. |
| Status | Active pages, outdated pages, duplicates, pages requiring secret triage. |
| Permissions | Who could view/edit previously; whether restricted data exists. |
| Destination | Confluence space/page or `docs/` location and corresponding owner. |
| Evidence | Commit/backup hash, migration date, and verification results. |

Do not import every outdated page verbatim and treat it as current documentation. Classify content into **active**, **needs update**, **archived**, and **sensitive requiring special handling**.

### 8.2. Reading an Existing Git Wiki Backup

If the legacy wiki was cloned separately, you can inventory **on the saved local copy**:

~~~bash
# The path below represents an organization-verified backup location.
cd /path/to/archived-wiki

# Inspect repo state and history without writing changes.
git status
git log --oneline -n 10

# List files in the saved revision.
git ls-tree -r --name-only HEAD

# View contents of a page present in the backup.
git show HEAD:Home.md
~~~

These are **read-only** commands on an existing Git wiki backup. `Home.md` is only an illustrative name; check actual filenames with `git ls-tree`. Do not run `git push` to a sunset Bitbucket Cloud Wiki and do not attempt to re-enable the feature via unsupported APIs.

### 8.3. Moving to Markdown Inside the Repository

1. Create a docs branch in the authorized target repository and set up `docs/`.
2. Select still-accurate pages and map them to stable filenames such as `docs/architecture/refund-flow.md`.
3. Update relative internal links, image paths, and attached docs.
4. Replace legacy wiki links with links to the new locations or commit/release permalinks.
5. Audit permissions for sensitive data before adding to the repository, because anyone with repo access can read committed content.
6. Create `docs/README.md` as an index, marking archived or retired pages clearly.
7. Open a PR, request business/technical owner reviews, and run Markdown/link/secret checks.
8. After merging, verify from the root README, Jira/Confluence, and a newcomer walkthrough to ensure complete navigation.

**Never copy secrets from an old wiki into Git** just because the new repo is private. Git history is persistent; if a backup contains secrets, revoke the credentials and decide on separate storage.

### 8.4. Moving to Confluence

1. Create/select a space whose permissions match the source wiki.
2. Migrate pages in groups following the agreed structure; Markdown formatting, tables, code blocks, and images may require manual cleanup.
3. Preserve titles, owner details, validity status, and context from the original.
4. Check images/attachments, cross-links, and page-level permissions.
5. Point links from README/Jira to the new Confluence pages; avoid circulating broken legacy links.
6. Test view/edit behavior using developer, reviewer, and support accounts per permissions.
7. Document items that could not convert cleanly, formatting issues, and pages needing rewrites.

Atlassian previously noted there was **no single one-step automated tool** migrating Bitbucket Cloud native wikis to Confluence; content copying/conversion must be executed and verified by the organization. Do not promise that Confluence preserves full wiki Git history when pasting content onto pages.

### 8.5. Migration Done Criteria

- [ ] Pages, images, and attachments inventoried from the preserved source.
- [ ] A destination index exists with working links.
- [ ] Critical content confirmed accurate by owners.
- [ ] No credentials or restricted data exposed.
- [ ] Authorized users can open destination pages; unauthorized users are blocked.
- [ ] Links from Jira, PR templates, README, and onboarding updated.
- [ ] Source backup retained per retention policy with an assigned custodian.
- [ ] Verification date and method recorded; legacy wiki links are not assumed working.

## 9. Permission Policies and Security for Documentation

### 9.1. View Access Differs from Edit Access

| Role | Common need | Appropriate control |
| --- | --- | --- |
| Developer | Read architecture, update technical docs via PR. | Role-based repo Read/Write, branch restrictions. |
| Reviewer/Tech Lead | Approve design docs and procedures. | Review permissions and PR criteria. |
| SRE/Operations | Read runbooks, propose fixes, verify operations. | Repo/Confluence space permissions, ops ownership. |
| PM/QA | Read business guides, APIs, and test checklists. | Confluence or read-only pages; Git write not strictly required. |
| External parties | Read approved shareable documentation. | Dedicated approved public docs; never expose private repos. |
| CI bot | Run Markdown/link/secret checks or build previews. | Read-only credentials when possible; no workspace admin needed. |

**Important:** **Jira issue**, **Confluence page**, and **Bitbucket repository** permissions do not inherit from one another. Someone able to view Jira ticket `PAY-142` cannot automatically view private `payments-api`; someone with Read access to `payments-api` cannot automatically view a restricted Confluence space.

### 9.2. Avoiding Exposure of Secret Information

Never store in wikis/docs:
- Access tokens, API tokens, SSH private keys, passwords, and webhook secrets.
- Real customer data, card numbers, encryption keys, or unnecessary PII.
- Network diagrams, internal admin endpoints, bypass policies, or privilege-escalation commands on public pages.
- CI logs containing environment variables or `Authorization` headers.

Substitute unusable placeholders like `<TOKEN_FROM_SECRET_MANAGER>`, or describe how authorized personnel retrieve credentials from the organization's secret management system. If a secret is found committed or published, **revoke/rotate** it, assess impact, and remediate history/logs per procedure; deleting it from the newest revision alone is insufficient.

### 9.3. Verifying External Links and Rendered Data

Documentation pages may link to dashboards, webhook endpoints, PRs, artifacts, or external tools:
- Verify real domains; never mix test and production domains.
- Never embed tokens inside URL query strings.
- Do not link to docs valid only on an experimental branch when readers need release docs.
- Check whether images/attachments contain sensitive data or metadata.
- When linking Git by commit SHA, confirm recipients hold repository permissions.
- If a system allows embedded content/HTML, comply with content security policies and page governance permissions.

## 10. Keeping Documentation Aligned with the Code and Release Lifecycle

A wiki or docs directory is only useful when updated alongside the system.

### 10.1. The "Code Changes Trigger Docs Review" Rule

When opening a PR, a checklist can require checking:
- API/CLI changed? Update guides and examples.
- Added/changed environment variables? Update configuration docs **without secret values**.
- Changed branch restrictions/merge checks? Update contribution procedures.
- Changed how Pipelines or runners execute? Update recovery runbooks.
- Added webhooks/Jira integrations? Update integration diagrams, owners, and event verification steps.
- Changed error behavior? Update FAQs/ops docs and test scenarios.

Not every PR requires doc edits, but **every PR should evaluate doc impact**. Reviewers can create tasks if important documentation is missing.

### 10.2. Tying Doc Versions to Software Versions

With docs-as-code, you can use:
- **`main`:** docs for the latest code on the integration branch.
- **Release tag/commit SHA:** docs matching a known published release.
- **Release branch:** docs for a maintenance branch when used by the organization.
- **Confluence:** explicitly state version scope and permalink to the relevant commit/tag.

Example in a postmortem report:
`PAY-142` → fix PR → merged commit SHA → pipeline build → runbook at that exact SHA. Pointing to `docs/operations/refund-runbook.md` on current `main` can invalidate the report if the runbook changed after the incident.

### 10.3. Review Cadence

| Document | When to review? | Reviewer |
| --- | --- | --- |
| Getting started | When build tools, runtimes, or configs change. | Developer + newcomer onboarding test. |
| API contract | When endpoints/requests/responses change. | API owner + QA/client integration. |
| Architecture | When adding services, queues, or data flows. | Tech Lead/Architect. |
| CI/CD, runner, webhook runbooks | When changing pipelines, runners, permissions, or integrations. | DevOps/SRE. |
| Branch/PR/review policies | When changing merge checks, roles, or strategy. | Maintainer/repository admin. |
| Security/incident runbooks | After drills or real incidents. | Security + ops owner. |

"Last updated date" does not substitute for "last verified date": typos might be fixed today while technical steps have been outdated for months. Prefer tagging high-risk guides with **which version they were verified against**.

## 11. Hands-On Exercise: Building a Payments Docs Portal Without Native Wiki

### 11.1. Scenario

The illustrative workspace `acme-engineering` has repository `payments-api`, Jira project `PAY`, and a team of developers, reviewers, and SREs. The organization previously kept some internal wiki pages, but Bitbucket Cloud no longer has native Wiki. The team needs onboarding, refund architecture, and CI/CD runbooks easy to find, peer-reviewed, and free of secrets.

### 11.2. Tasks

1. **Verify platform:** Acknowledge Bitbucket Cloud has no native Wiki since Aug 20, 2026; decide explicitly between Confluence and docs-as-code.
2. **Inventory knowledge:** At minimum include Getting started, Architecture, Refund API, Branch/PR policy, Pipelines/Runner, and Webhook troubleshooting.
3. **Choose primary source:** Version-dependent code guides go in `docs/`; cross-team processes go in Confluence if available and authorized.
4. **Create index:** Write `docs/README.md` with relative links to doc pages and add a link from the root README.
5. **Write a runbook:** Describe a Bitbucket Pipelines outage caused by an offline runner, with detection, diagnosis, recovery, and safe verification steps.
6. **Add Jira links:** Reference issue `PAY-142` and related PRs, avoiding confusing Jira access with repo access.
7. **Open docs PR:** Branch `docs/PAY-142-runbook`, reviewers including a developer and an SRE, with tasks stating clear acceptance criteria.
8. **Run CI checks:** Run lint/link checks and secret scans using team-configured tools; never pass production secrets into PR jobs.
9. **Verify permissions:** Users without private repo access cannot view code just via a Confluence link.
10. **If a wiki backup exists:** Trial-migrate one approved page, inspect images and links, and log source/destination status.
11. **Periodic review:** Record owners for each doc group and triggers requiring updates when releases/runners change.

### 11.3. Completion Criteria

| Criterion | Met when |
| --- | --- |
| **Understands feature state** | Does not attempt to enable the sunset Bitbucket Cloud native Wiki. |
| **Primary doc source chosen** | Repo docs or Confluence selected with rationale and owner. |
| **Discoverable** | README/index leads directly to the right docs. |
| **Reviewed** | Docs-as-code changes go through PR with feedback/checks. |
| **Versioned** | Technical docs carry clear commit/tag or release scope. |
| **Secure** | Stores no secrets and grants no excess permissions. |
| **Verifiable** | Runbook rehearsed or reviewed with a representative user. |
| **Evidenced migration** | Legacy backup pages verified for content/images/links before publishing. |

## 12. Common Issues and Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| **Wiki** missing in Bitbucket Cloud. | Native feature removed on Aug 20, 2026. | Switch to docs-as-code/Confluence; stop looking for Enable. |
| Online guide says enable Wiki in Repository settings. | Documentation is outdated relative to product lifecycle. | Cross-check official sunset notices. |
| Cannot download old wiki via UI/API. | Feature sunset; legacy endpoints no longer exist. | Locate saved backups/clones and contact support if needed; do not assume restore exists. |
| Cloned repo lacks old wiki docs. | Legacy wiki was a separate data repository. | Inventory separate wiki backups; do not confuse code repo with wiki repo. |
| Link from README to `docs/` returns 404. | Wrong relative path or file not merged yet. | Check file path, branch, case sensitivity; run link check. |
| QA views Confluence but cannot open private code. | Confluence/Jira permissions differ from Bitbucket permissions. | Grant scoped repo permissions if genuinely needed; never make repo public. |
| Runbook in Confluence and Git conflict. | No single source of truth responsible for updates. | Establish source of truth; link instead of duplicating content across places. |
| Docs page contains password or token. | Real log/config used in example. | Revoke credential, remediate history, and replace with placeholder. |
| CI fails on docs but author thinks "it's just docs." | Markdown/link/secret check or docs script failed. | Read logs on the PR commit and fix the real error; never bypass merge checks casually. |
| Ops page works on `main` but breaks on old release. | Dynamic link points to current version. | Link to release tag/commit SHA and add version notes. |
| External user edits replacement wiki page. | Overly broad Confluence/page permissions or bot account. | Audit groups, restrictions, service accounts, and audit logs. |
| Runbook contains data-loss command. | Missing specialist review and warning/rollback steps. | Require ops reviewer, rehearse on staging, and restrict execution permissions. |

## 13. Pre-Publication Project Documentation Checklist

**Platform suitability**
- [ ] Verified Bitbucket deployment type and current Wiki availability.
- [ ] Noted that Bitbucket Cloud native Wiki is **unsupported since Aug 20, 2026**.
- [ ] If using an external/plugin wiki, verified version, owner, and real feature availability.
- [ ] Chose Confluence, Markdown in Git, or an approved tool without relying on legacy UI.

**Structure and quality**
- [ ] Root README/homepage serves as entry point.
- [ ] Pages declare goal, audience, owner, version scope, and needed links.
- [ ] Technical guides include safe commands, permission preconditions, and verification methods.
- [ ] Images, attachments, and relative/external links verified.
- [ ] Important decisions include context or ADRs rather than "just tradition."

**Collaboration and security**
- [ ] Doc editors hold appropriate permissions and changes are reviewed.
- [ ] No tokens, passwords, private keys, or customer data present.
- [ ] Jira/Confluence links are not mistaken for private repo read access.
- [ ] Bitbucket Pipelines/runbook/runner/webhook docs have owners and are reviewed with code changes.
- [ ] Legacy doc retention and migration plan exists without assuming Cloud Wiki will return.

**Operations**
- [ ] Docs checked per release or process change.
- [ ] Clear responsibility for handling feedback and updating stale content.
- [ ] Linked from onboarding and PR/issue templates where appropriate.
- [ ] Team has dry-run a runbook or onboarding flow.
- [ ] Backup/retention and recovery responsibilities clearly assigned.

## 14. References

1. [Atlassian — Announcing sunset of Bitbucket Issues and Wikis (updated Aug 20, 2026)](https://community.atlassian.com/forums/discussion/3193882/announcing-sunset-of-bitbucket-issues-and-wikis). Confirms Bitbucket Cloud native Wiki/Issue tracker removal, directing users to Confluence/Jira; recommended backing up wikis before cutoff.
2. [Atlassian Cloud changes — Sep 14 to Sep 21, 2026](https://confluence.atlassian.com/cloud/blog/2026/09/atlassian-cloud-changes-sep-14-to-sep-21-2026). Notes removal of Wiki entry points from navigation and settings.
3. [Atlassian — Create or edit a wiki page](https://support.atlassian.com/bitbucket-cloud/docs/create-or-edit-a-wiki-page/). **Historical documentation, obsolete for current Bitbucket Cloud**; useful only for understanding page formats in saved backups.
4. [Atlassian — Create a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-in-bitbucket-cloud/). Creating Git repositories to store READMEs and Markdown docs.
5. [Atlassian — Configure repository settings](https://support.atlassian.com/bitbucket-cloud/docs/configure-repository-settings/). Access controls, branch restrictions, and merge checks supporting documentation review workflows.
6. [Atlassian — Migration Assistant: What gets migrated](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/). Data/wiki limitations during environment migrations; check separate backup sources.
7. [Atlassian Confluence Support](https://support.atlassian.com/confluence-cloud/). Latest guidance on administering spaces, pages, permissions, and exports.

## 15. Key Takeaways

**A wiki is effective when it has supported storage, clear ownership, and a content verification workflow.** On **Bitbucket Cloud since August 20, 2026**, native wikis are discontinued; enabling a wiki per legacy guides no longer exists. For another wiki tool used by your organization, verify exact version and permissions before acting. The two common paths today are **Markdown in Git (docs-as-code)** so docs follow branches/commits and go through PRs, or **Confluence** for cross-team knowledge sharing. Whichever you choose, maintain **an index, owners, least-privilege access, Jira/Bitbucket links, peer reviews, CI checks, and an update cadence**. Good documentation is not merely written—it must be discoverable, aligned with the software version, and safe for others to follow.
