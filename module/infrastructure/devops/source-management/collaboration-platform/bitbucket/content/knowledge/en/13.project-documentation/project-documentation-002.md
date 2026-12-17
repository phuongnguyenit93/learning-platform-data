# Writing Markdown for Descriptions, Comments, and Documentation in Bitbucket

> **Module:** `COLLABORATION_BITBUCKET` — collaborating on development in Bitbucket via workspaces, Git repositories, permissions, branches, pull requests, and code reviews; using merge checks, Bitbucket Pipelines, webhooks, runners, and security to manage changes and team releases.  
> **Chapter:** Project Documentation  
> **Scope:** **Bitbucket Cloud**, not to be applied mechanically to Bitbucket Data Center or GitHub/GitLab Markdown. Extensions and rendering behavior may differ across READMEs, pull requests, comments, and Wikis.

## Learning Objectives

After this lesson, you will be able to:

1. Identify where Markdown is used in Bitbucket: `README.md`, `docs/*.md`, pull request (PR) descriptions, code review comments, and Wikis.
2. Write headings, lists, code blocks, tables, blockquotes, links, and images using syntax that is easy to review in Git.
3. Create a README guiding setup, local execution, testing, contributing, and links to project documentation.
4. Write a PR description that helps reviewers understand changes, test evidence, risks, and rollback.
5. Write precise comments, use `@mention`, link Bitbucket objects, and create PR tasks when mandatory work is required.
6. Distinguish standard Markdown syntax from extensions, HTML limitations, and plain-text checkboxes.
7. Update documentation via Git/PRs, inspect rendered output, troubleshoot issues, and prevent secret leaks.

## 1. Where Is Markdown Used in Bitbucket Cloud?

Markdown is structured plain text. Readers can understand the raw file, while Bitbucket renders headings, paragraphs, lists, code, and tables. `.md` files live inside the repository, giving them Git history, diffs, reviewers, and visibility per commit/branch.

**Not every input box in Bitbucket uses the exact same Markdown renderer.**

| Surface | What to write here? | How it is managed |
| --- | --- | --- |
| `README.md` | Introduction, environment requirements, setup, running tests, contributing | Git file in repository, reviewable via PR |
| `docs/*.md` | Architecture, APIs, runbooks, ADRs, onboarding | Git files, versioned alongside code |
| **PR Description** | Purpose of change, Jira key, tests, impact, rollback | PR content, can use a default template |
| **PR comment** | Questions, fix suggestions, feedback on a file or code line | Conversation and review history |
| **Repository Wiki** | Multi-page documentation when Wiki is enabled | Separate editing lifecycle |
| **Project/repository description** | Short summary for people finding the right project | Metadata; do not assume full Markdown support |

For example, the repository description can be "Payment processing API for Commerce"; the README explains how to run the application; the PR description explains why a timeout was adjusted; and a comment points out a retry block needing inspection.

A private repository can contain private documentation; **Markdown does not create access permissions by itself**. Users wanting to open docs, PRs, or Wikis still need appropriate permissions.

### Documentation Flow Alongside Code Changes

```mermaid
flowchart LR
    J["Jira / requirement"] --> B["Git branch"]
    B --> DOC["README + docs"]
    DOC --> P["Pull request Description"]
    P --> R["Comment / task / review"]
    R --> C["CI + merge checks"]
    C --> M["Merge"]
    M --> S["Docs aligned with code version"]
```

When changing an API, environment variable, or deployment procedure, update documentation **in the same PR** so reviewers see both the code and related instructions.

## 2. Basic Syntax: Headings, Paragraphs, and Emphasis

### 2.1. Headings

```markdown
# Checkout API
## Setup
### Environment Requirements
### Running the Application
## Testing
## Contributing
```

Use `#` followed by a space, then the heading text. A long README should have one H1 for the document title, followed by H2 and H3 following semantic hierarchy. Do not jump straight from H2 to H5 just because you prefer smaller text.

### 2.2. Paragraphs

```markdown
The service provides payment APIs for the Commerce system.

Local environments use test credentials only.
```

To separate two paragraphs, **insert a blank line**. Do not rely on a single Enter keypress to force a line break across all renderers. Write short sentences and keep one main idea per paragraph.

### 2.3. Bold, Italic, and Inline Code

```markdown
**Important:** Do not commit secret data.

*Hint:* Use the staging environment first.

Run `git status` before creating a commit.

The configuration file is located at `bitbucket-pipelines.yml`.
```

In real Markdown examples, command or file names are wrapped with **one backtick on each side**, such as `git status`. The sample above displays those characters. Use inline code for commands, branches, paths, and variable names; use bold selectively for mandatory items.

### 2.4. Escaping Characters

Characters `*`, `#`, `[`, `]`, and `_` have special meaning in Markdown. When you need to display the literal character, add a backslash according to supported syntax or wrap it in inline code.

```markdown
# This is a heading
\# This is just text with a hash sign
```

Do not rely on arbitrary HTML to force formatting; Bitbucket Cloud imposes its own HTML restrictions.

## 3. Lists, Checklists, and Procedural Structure

### 3.1. Bullet Lists

```markdown
Before running the application:

- Install the right runtime version.
- Clone the repository.
- Prepare test configuration.
- Run unit tests.
```

### 3.2. Ordered Lists

```markdown
1. Create a branch from `main`.
2. Edit code and update documentation.
3. Run tests.
4. Push the branch.
5. Open a pull request.
```

For step-by-step procedures, numbered lists clarify order. For independent conditions, use bullets.

### 3.3. Nested Lists

```markdown
- Environments
  - Local
  - Staging
- Testing
  - Unit
  - Integration
```

Use consistent indentation and avoid mixing tabs and spaces, which causes parsers to misread levels. A document with too many nested list levels should be split into headings instead of indenting endlessly.

### 3.4. Text-Based Checkboxes

```markdown
- [ ] Unit tests executed.
- [ ] No tokens leaked.
- [x] API documentation updated.
```

**Important limitation:** the `- [ ]` style is common across the Markdown ecosystem, but Bitbucket Cloud uses specific extensions, so you cannot assume it renders as an interactive checkbox everywhere. On some surfaces, the syntax may display as plain text. Even when rendered as a checkbox, **it is not a Bitbucket PR task** and is not counted toward "unresolved tasks" for merge checks. To assign mandatory work, use **Create task** inside the pull request.

## 4. Inline Code, Fenced Code, and Copyability

### 4.1. Short Commands

```markdown
Use `git fetch origin` to retrieve the latest remote state.
```

Inline code is not an automatically executed command: it simply helps readers identify the exact string to type.

### 4.2. Multi-Line Code Blocks

Bitbucket Cloud supports the `fenced_code` extension. Use three backticks, optionally adding a language name right after the opening fence:

```bash
git fetch origin
git switch -c docs/COM-210-readme
git status
```

```yaml
pipelines:
  pull-requests:
    "**":
      - step:
          name: Test
          script:
            - npm ci
            - npm test
```

```json
{
  "service": "checkout-api",
  "environment": "development",
  "port": 8080
}
```

Examples only apply if the repository has the corresponding tools and scripts. Language names like `bash`, `yaml`, and `json` enable syntax highlighting if supported by the renderer. Highlighting is not essential information: always accompany blocks with clear prose instructions.

### 4.3. When Presenting Markdown Syntax Itself

To illustrate a block containing three backticks, use a **longer outer fence**, or use indentation and explanation. Never nest two three-backtick pairs at the same level because the parser may close the block prematurely.

### 4.4. Safe Command Documentation

Do not put `git reset --hard`, force pushes, directory-deletion commands, or production actions into a "copy everything" block without stating preconditions, consequences, and recovery steps. Data-altering commands need warning headings and environment-check instructions first.

## 5. Linking Files, URLs, and Document Sections

### 5.1. Markdown Links

```markdown
[Git Documentation](https://git-scm.com/docs)

[Setup Guide](docs/setup.md)

[Back to README](../README.md)
```

The general pattern is `[display text](URL-or-path)`. Absolute links suit external pages; relative links suit files inside the same Git repository branch.

### 5.2. Cross-File Link Examples

```text
checkout-api/
├── README.md
├── docs/
│   ├── setup.md
│   ├── api.md
│   └── architecture.md
└── images/
    └── payment-flow.png
```

In `README.md`:

```markdown
- [Setup](docs/setup.md)
- [API contract](docs/api.md)
- [Architecture](docs/architecture.md)
```

In `docs/setup.md`:

```markdown
[Return to README](../README.md)
```

**Always test links on Bitbucket after pushing**, because PR comments, Wikis, and Source pages have different base URLs. A relative path that works inside a README is not guaranteed to work when pasted into a PR description.

### 5.3. Links to Jira and PRs

```markdown
- [COM-142: Payment timeout](https://example.atlassian.net/browse/COM-142)
- [PR #58](https://bitbucket.org/acme-engineering/checkout-api/pull-requests/58)
```

The addresses `example.atlassian.net` and `acme-engineering` are **hypothetical**; do not use them as real links. For private Bitbucket repositories, links are only accessible if the reader has permissions. Never put tokens in URLs.

### 5.4. Links to Headings

Internal links can use `#section-slug` fragments, though anchor generation can vary with Vietnamese headings and parsers. Do not guess important heading slugs; open the rendered view, copy the heading link if the UI provides one, and test it.

## 6. Embedding Images and Textual Explanations

Syntax:

```markdown
![Payment flow diagram](images/payment-flow.png)
```

The `!` distinguishes an image from a link. Alt text should describe meaning rather than just saying "screenshot." If storing images in Git, use a valid relative path and commit the actual image before testing the README.

**Do not use** personal machine paths such as `C:\Users\Developer\Desktop\diagram.png`, because others cannot load the image. Never paste screenshots containing tokens, customer emails, or production data. For large images, optimize file size and consider representing data with tables/lists.

If you want Mermaid diagrams, do not assume Bitbucket READMEs/PRs render Mermaid identically to other platforms. Test on Bitbucket itself; if unsupported, use an approved image or text description. Important diagrams should have captions and summaries outside the image.

## 7. Tables, Blockquotes, and Markdown Extensions

### 7.1. Tables

```markdown
| Command | Purpose |
| --- | --- |
| `git status` | View working tree |
| `git fetch origin` | Update remote-tracking refs |
| `git push` | Send commits/branches to remote |
```

In real Markdown, strings between `...` in the example are wrapped in backticks. Bitbucket supports the `tables` extension; tables need a separator row and a reasonable number of columns. For short comments or narrow screens, overly wide tables can be hard to read.

### 7.2. Blockquotes

```markdown
> **Note:** Do not use personal tokens in shared pipelines.
```

The `>` marker can be used for quotes or callouts. Do not overuse it, because making every note equally prominent dilutes priority.

### 7.3. Horizontal Rules

```markdown
Instruction section.

---

Reference section.
```

`---` on its own line creates a divider in many renderers. However, meaningful headings are usually a better choice for dividing major sections.

### 7.4. Extensions and HTML

Bitbucket Cloud's Markdown documentation lists Python-Markdown extensions such as `codehilite`, `tables`, `def_list`, `del`, `footnotes`, `headerid`, `sane_lists`, `abbr`, `fenced_code`, `toc`, and `wikilinks`. Some extended syntax only works on surfaces supporting the corresponding parser.

Atlassian explicitly states that Bitbucket Cloud Markdown **does not support arbitrary HTML** such as `<table>` tags. Therefore use Markdown tables instead of HTML tables; do not expect `<script>`, `<iframe>`, or custom CSS to be accepted.

Always inspect content **as rendered in the exact place it is used**, not only in a local editor preview.

## 8. Referencing Bitbucket Objects in Comments

Bitbucket Cloud recognizes certain contextual references when you write comments or commit messages. Atlassian's **Markup comments** documentation describes the following forms:

| Type | Example in comment | Expected behavior |
| --- | --- | --- |
| Issue in repository | `issue #88` | Links to issue #88 of the current repository |
| Pull request | `pull request #58` | Links to PR #58 of the current repository |
| Commit hash | `9cc27f2` | Links to the corresponding changeset/commit |
| User | `@reviewer-a` | Mentions the recognized account |
| Emoji | `:mask:` | Displays emoji if supported by renderer |

References to issues, PRs, and commits **normally assume the current repository context**; `pull request #58` in repo A does not mean PR #58 of repo B. When referencing another repository, use a verified full URL. When linking Jira, use the proper work item key with an active connection or place an explicit Jira URL.

### Writing Purposeful Mentions

```text
@reviewer-a Please review the retry logic in src/payments/retry.ts.
I added a test for HTTP 429 in the latest commit.
```

Mentioning the right person notifies them, but does not automatically make them an approving reviewer. Do not tag a whole large group for a question relevant to one owner. Use the editor's account autocomplete to avoid mentioning the wrong person.

### Objects vs. Manually Created Links

- A filename such as `src/payments/retry.ts` is just inline text/code unless you create a link.
- Commit hashes are auto-linked by Bitbucket in certain contexts, provided it is a valid resolvable SHA.
- Links to external docs should use standard Markdown syntax and descriptive link text.
- Do not rely on another tool's syntax (e.g., GitHub auto-links) without testing in Bitbucket.

**Source:** [Atlassian — Markup comments](https://support.atlassian.com/bitbucket-cloud/docs/markup-comments/).

## 9. Writing `README.md` for a Repository

The README is the **front door** for newcomers, QA, reviewers, and operators. Quality documentation does not just say "what the project does"—it must show how to verify the application works in the right environment.

### 9.1. Recommended Structure

1. **Name and purpose:** who the project serves and what functions it provides.
2. **Prerequisites:** required runtime, tools, and permissions.
3. **Setup:** how to fetch source and dependencies.
4. **Running locally:** command names and sample environment variables.
5. **Testing:** unit/integration/lint/build, pass conditions.
6. **Repo structure:** where code and related docs live.
7. **Additional docs:** API, architecture, deployment, rollback.
8. **Contributing:** branches, PRs, code review, and merge checks.
9. **Owner/support:** responsible team and approved support channel.

### 9.2. Sample README Template

````markdown
# Checkout API

API service handling payment transactions for Commerce.
Use mock data only when developing locally.

## Requirements

- Git and repository access permissions.
- Node.js at the project-supported version.
- Test environment variables from an approved secret manager.

## Local Run

1. Clone the repository and install dependencies.
2. Create `.env` from `.env.example` containing no secrets.
3. Fill in test values per the environment guide.
4. Run the application.

```bash
npm ci
npm run dev
```

## Testing

```bash
npm test
npm run lint
```

## Documentation

- [Setup](docs/setup.md)
- [API contract](docs/api.md)
- [Deployment runbook](docs/runbooks/deploy.md)

## Contributing

Create a branch with a Jira key, open a PR targeting the designated branch,
run CI, and comply with merge checks.
````

**Note when copying the sample:** the outer Markdown example uses four backticks so it can contain Bash code blocks using three backticks inside. This is illustrative content, not runnable commands for every app. `.env.example` contains only variable names and non-sensitive values; never commit `.env` containing secrets.

### 9.3. Creating and Editing a README on Bitbucket

Per [Atlassian — README content](https://support.atlassian.com/bitbucket-cloud/docs/readme-content/):

1. When creating a repository, you can check **Include a README?**.
2. If the repository has no README yet, on the **Source** page you can select **Create a README**.
3. For an existing README, choose **Edit README** or open the file and use the editor.
4. After editing, save/commit and inspect the rendered view.
5. For repositories with review policies, create a docs branch, push, and open a PR instead of editing a protected branch directly.

Bitbucket recognizes `README.md` as Markdown; other README formats may be reStructuredText, Textile, or plain text based on extension. If a repository has multiple README files in different formats, Bitbucket applies filename/extension precedence rules; maintain **one easy-to-find primary README** and put other pages in `docs/`.

### 9.4. Links and Images in the README

Place supplementary docs in `docs/` and image assets in `docs/assets/` or `images/`. In the README, use relative links and then open the Bitbucket UI to verify on the actual branch.

Do not store screenshots containing account details, pipeline tokens, sensitive infrastructure addresses, or payment data. When images require special access, use an approved internal system and verify whether README readers hold the same permissions.

## 10. Writing Markdown in Pull Request Descriptions

A PR description helps reviewers answer: **what changed, why it changed, how it was tested, where the risks are, and how to roll back?**

### 10.1. Effective Description Template

```markdown
## Jira / Requirement
- [COM-142: Payment timeout](https://example.atlassian.net/browse/COM-142)

## Changes
- Added timeout for outbound requests.
- Bounded maximum retry attempts.
- Added unit tests for HTTP 429.

## Testing
- Unit tests: PASS on reviewed commit.
- Integration tests: PASS in test environment.
- Pipeline link: see actual CI results.

## Risks / Compatibility
- Slow providers may hit timeout sooner.
- No changes to the public API contract.

## Deployment / Rollback
- Verify on staging first.
- Follow the approved rollback runbook.

## Reviewer Notes
- Retry logic in `src/payments/retry.ts`.
- Do not include payment payloads in logs.
```

The PASS results in the template are **illustrative only**. The author must replace them with verifiable data from the real pipeline/commit; typing "test pass" in Markdown is not evidence of CI success.

### 10.2. Creating a PR with a Description

1. Go to repository → **Create → Pull request** or the **Pull requests** section.
2. Check the **source repository/branch** and **destination branch**.
3. Set a title with the Jira key, e.g., `COM-142: Add bounded timeout`.
4. Fill out the Description with appropriate headings, lists, links, and images.
5. Use the editor/preview or inspect the PR after saving to check rendering.
6. Select reviewers, create the PR, and update the Description whenever scope/tests change.
7. Track approvals, unresolved tasks, merge checks, and build status **separately** from the Markdown description.

[Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) notes that the Description is where screenshots, links, reviewer guidance, and review context live; this content may also appear in notifications sent to others.

### 10.3. Common Mistakes

| Weak description | Better description |
| --- | --- |
| "Fix bug." | "COM-142: handle gateway timeout and add HTTP 429 unit test." |
| "Tested." | List commands, commit/build, results, and test limitations |
| "No risk." | Explain main risks and why the risk level is acceptable |
| "Deploy immediately." | Environment, timing, approver, and rollback |
| "See chat." | Link to durable, properly permissioned ticket/documentation |

A MERGED PR does not mean it is deployed to production. Documentation with deployment notes should separate merge status, build status, and release status.

## 11. Code Review Comments: Clear Location, Impact, and Action

Bitbucket Cloud supports comments at three levels: **PR-wide**, **file**, and **code line/selection**.

### 11.1. High-Quality Comments

A handy pattern is **Location → Issue → Impact → Resolution Criteria**:

```markdown
**Location:** `src/payments/retry.ts`, HTTP 429 handling branch.

**Issue:** The retry loop has no maximum cap.

**Risk:** Increases load on the provider and makes requests wait too long.

**Suggestion:** Limit to 3 attempts using appropriate backoff.

**Verification:** Add a unit test when the provider keeps returning 429.
```

This is far better than "Fix this" because the author understands the requirement and can verify it.

### 11.2. Choosing the Right Comment Level

- **PR-level:** overall design, requirement questions, risks, and release notes.
- **File-level:** file structure or module-wide behavior.
- **Line-level:** specific logic, boundary conditions, or a security issue at a single spot.

In the PR Diff, you can click the **+** next to a line, select a block of lines, or use the file's comment action. When making multiple review comments, the UI may offer **Start review / Finish review** to batch feedback and send it together. Review the diff on the latest commit before evaluating.

### 11.3. Comments vs. Tasks

| Type | What is it for? | Counted by the unresolved tasks merge check? |
| --- | --- | --- |
| Comment | Questions, suggestions, discussion | Not a standalone task |
| Unresolved comment thread | Open conversation thread | Not equivalent to a PR task |
| **PR task** | Action item that must be fixed/verified, with open/resolved status | Yes, when the check is configured |
| `- [ ]` in Description | Plain Markdown text checklist | Does not create a task automatically |
| Review approval | Reviewer decision | Evaluated separately by the approvals merge check |

Per [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/), users with appropriate permissions can **Create task** from a comment. After the author fixes the code, the responsible person must verify the diff/tests and then **Resolve** it. Replying "fixed" does not automatically close the task.

### 11.4. Mentions and Information Security

Use `@reviewer-a` to call on someone with relevant expertise, and avoid tagging too many people unnecessarily. Never paste credentials, access tokens, customer data, logs containing cookies, or production configs into comments; content may be emailed and persisted in review history.

## 12. Multi-Page Documentation: `docs/` and Wiki

The README provides an overview; detailed guides should live in an easy-to-find location with clear ownership.

### 12.1. Reference `docs/` Structure

```text
checkout-api/
├── README.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── docs/
│   ├── index.md
│   ├── setup.md
│   ├── api.md
│   ├── architecture.md
│   ├── runbooks/
│   │   ├── staging-deploy.md
│   │   └── rollback.md
│   └── adr/
│       ├── 0001-timeout-policy.md
│       └── 0002-retry-strategy.md
└── bitbucket-pipelines.yml
```

These names are **team conventions**, not mandatory files required for Bitbucket to function.

| Document | Suggested owner | When to update |
| --- | --- | --- |
| `README.md` | Repo maintainer | Changes to installation or startup |
| `docs/api.md` | API owner | Changes to schemas, endpoints, error codes |
| `docs/architecture.md` | Tech lead | Changes to components or data flows |
| `docs/runbooks/rollback.md` | SRE/release owner | Changes to deployment or rollback procedures |
| `CONTRIBUTING.md` | Maintainer | Changes to branches, PRs, merge checks |
| `CHANGELOG.md` | Release owner | Publishing versions or user-facing changes |
| `docs/adr/*.md` | Technical decision-makers | New architectural decisions |

### 12.2. Repository Wiki

Bitbucket Cloud includes a **Wiki** feature for multi-page documentation when Wiki is enabled on the repository.

Per [Atlassian — Create or edit a wiki page](https://support.atlassian.com/bitbucket-cloud/docs/create-or-edit-a-wiki-page/):

1. Go to repository → **Wiki** in the sidebar.
2. If Wiki is not visible, ask an administrator to check availability and permissions.
3. Select **Create page** to create a page.
4. Select a page → **Edit** to update it.
5. Enter a **Message** describing the change and **Save**; the message is stored in the page edit history.

Wiki has its own versioning and permissions model; it is **not** the `docs/` folder of the application repository. When docs evolve with code and need PR review, prefer `docs/`; when general multi-section knowledge is needed and Wiki is properly governed, consider Wiki.

### 12.3. Choosing Storage by Lifecycle

| Criterion | `docs/*.md` | Wiki |
| --- | --- | --- |
| Synchronized with code versions | Convenient | Requires checking applicability by version |
| Reviewed via code repo PRs/merge checks | Directly supported | Separate update workflow |
| Controlled release/rollback guides | Best kept per commit/tag | Can link additionally |
| General knowledge not tied to one release | Usable | Can be suitable |
| Access permissions | Follows repo/project permissions | Check Wiki permissions |

## 13. Standardizing PR Descriptions with Templates

To ensure every PR consistently captures purpose, testing, and rollback details, repository admins can configure a **Default pull request description** or use a Markdown template stored inside the repository.

### 13.1. Default Description in Repository Settings

Open **Repository settings → Default description** (the label may vary by UI). Create default content:

```markdown
## Jira / Goal
- Work item:
- Problem to solve:

## Changes
-

## Testing
- Unit:
- Integration:
- Build on latest commit:

## Risks / Rollback
- Risks:
- Rollback conditions:

## Reviewer Notes
-
```

Atlassian documents the special variable `{{commit_messages}}` in default descriptions to populate a list of the PR's commit messages upon creation. This is a **Bitbucket feature placeholder**, **not** general Markdown syntax for READMEs or comments.

### 13.2. Template Stored in Git

Bitbucket Cloud documents creating the file:

```text
.bitbucket/pull_request_template.md
```

Inside the file is Markdown content, for example:

```markdown
## What
- Changes:

## Why
- Jira key:
- Reason:

## How to verify
- Unit/integration tests:
- Build link:

## Risk / Rollback
- Risks:
- Rollback plan:
```

Commit changes via a pull request so everyone can review. **Distinguish branch selection mechanics:** per Atlassian docs, `.bitbucket/pull_request_template.md` is **branch-dependent** and prioritizes the version from the PR's **source branch** when present; if the source lacks a template, fallback behavior depends on remaining configuration. **This is not CODEOWNERS**: Bitbucket Cloud CODEOWNERS is read from the destination branch.

If the repo just added a template to `main`, a feature branch created earlier may not have the template yet. Update the branch per workflow before testing a PR; do not assume the UI always picks the newest template from `main`.

### 13.3. Templates Remind Authors, Not Verify for Them

- A line already reading "PASS" is just text until CI is verified.
- A `- [ ]` list does not create PR tasks.
- A Jira link does not prove acceptance criteria are complete.
- A blank "Rollback" section is a risk needing completion, not formal approval.
- Reviewers and merge checks must still verify actual state.

Sources: [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) and [Pull Request templates in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/pull-request-templates-in-bitbucket-cloud/).

## 14. Maintaining Docs as Code and Staying Secure

### 14.1. Write So Others Can Follow

Every guide should answer:

1. Who is the reader: developer, reviewer, QA, SRE, or admin?
2. What tools, permissions, or test data are required?
3. What are the exact steps to perform?
4. How is a correct result recognized?
5. If an error occurs, where are diagnostics and who is the owner?
6. Which code version/environment does the doc apply to?

"Run as usual" does not help newcomers. Specify commands, supported versions, sample output when needed, and environment limits.

### 14.2. Documentation Change Workflow

```mermaid
flowchart TD
    A["Change API / CI / config"] --> B["Update README/docs"]
    B --> C["Review diff, test commands/links, check secrets"]
    C --> D["PR with description and right reviewers"]
    D --> E["Markdown check / technical review"]
    E --> F["Merge per branch policy"]
    F --> G["Maintain alongside releases"]
```

A change to `bitbucket-pipelines.yml` or runners should update the corresponding CI docs. Public API changes should update `docs/api.md` and request/response examples. An inaccurate rollback runbook can cause consequences just as severe as faulty code.

### 14.3. Security

Do **not** place the following data in Markdown, PR comments, images, or templates:

- Private SSH keys, access tokens, API keys, app passwords, cookies, passwords.
- Real `.env` file contents; use `.env.example` with non-sensitive placeholders.
- Payment data, PII, or unauthorized customer information.
- Confidential infrastructure IPs/paths or production details beyond access scope.
- Logs containing `Authorization` headers or session data.

In code examples, use `<TOKEN_PLACEHOLDER>` or simulated environment variable names. **Never place tokens in URLs** since URLs appear in history, screenshots, and logs. If a secret has been committed or posted in a PR, **revoke/rotate the credential** and follow incident security procedures; deleting a line in a new Markdown revision **does not remove Git history, email notifications, or already-created copies**.

### 14.4. Accessibility and Longevity

- Order headings H1/H2/H3 without arbitrary level jumps.
- Link text should state the destination clearly; avoid "click here."
- Images need alt text, and tables need a moderate column count.
- Do not rely solely on color or emoji to mark dangerous steps.
- Use code blocks for commands to aid reading/copying, stating preconditions before the command.
- Prefer canonical docs directly in the repository; external images and links can break.
- Record the reviewer/owner responsible for key docs and the applicable version.
- For public `README.md` files, remember that the full commit history and images can be viewed externally.

## 15. Common Issues and Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| README displays as plain text | Wrong extension or heading syntax | Use `README.md` and `# Title`; reopen Source |
| Two READMEs resolved inconsistently | Multiple names/extensions; Bitbucket has precedence rules | Keep one main README, move secondary pages to `docs/` |
| File link returns 404 | Wrong relative path or file not pushed | Check branch, file location, and rendered URL |
| Image does not display | Wrong path, uncommitted file, or image URL needs permissions | Check filename/case sensitivity and permissions |
| Code block breaks | Missing closing fence or improper nesting | Use balanced triple backticks, longer outer fence if needed |
| No syntax highlighting | Missing language name or unsupported renderer | Add `bash`/`yaml`/`json` after opening fence and check UI |
| Table does not render | Missing `| --- |` separator row or column count mismatch | Standardize header row/separator row |
| HTML table does not show | Bitbucket Markdown does not support arbitrary HTML | Use Markdown tables |
| `- [ ]` checklist not clickable | Not an interactive task or unsupported extension | Use a PR task if mandatory state is needed |
| Comment says "Fixed" but task remains | Task was not actually Resolved | Verify diff and resolve from PR UI |
| Wrong person mentioned | Wrong username/email or did not select from autocomplete | Select the right account and verify repo permissions |
| `pull request #58` link points to wrong repo | Short reference only applies to current repo context | Use absolute URL of target repo/PR |
| Jira link does not work | Jira not connected or wrong site/key | Use full Jira URL and check permissions |
| Default PR description misses expectations | Template on source branch takes precedence | Inspect `.bitbucket/pull_request_template.md` on source |
| README edited locally does not appear | Not committed/pushed or viewing wrong branch | Check `git status`, push, and selected branch |
| Wiki missing from sidebar | Wiki disabled or insufficient permissions | Ask repository admin and check settings |
| PR says "Build PASS" but check is red | Text does not reflect latest commit build status | Open Pipelines/Builds and fix CI |
| Markdown copied from another platform breaks | Different parser/extensions | Use Atlassian-documented features and test in UI |
| Image/command contains secret | Unredacted or real log copied | Stop sharing, rotate secret, notify security team |

**Effective debugging:** inspect raw Markdown, check syntax/paths, then verify the rendered result on the **exact target surface** (Source README, PR Description, comment, or Wiki). Do not rely solely on a local editor preview.

## 16. Practical Scenario: Documenting COM-142

The Commerce team is deploying timeout/retry changes for `checkout-api`. Previously, the README only said "Run npm start" and the PR description said "Fix payment issue." Reviewers did not know what to test, and QA and SREs had no rollback path.

### 16.1. Update Plan

| Location | Content to add | Benefit |
| --- | --- | --- |
| `README.md` | Environment requirements, run instructions, links to docs | Clear onboarding |
| `docs/setup.md` | Test configuration, test commands | Reproducible locally |
| `docs/api.md` | Timeout, 429/504 errors, response contract | QA and reviewer reference |
| `docs/runbooks/rollback.md` | Rollback conditions, owner, post-deploy checks | SRE has a runbook |
| PR Description | Ticket, scope, tests, risks, rollback | Contextual review |
| PR Comment | Fix request pinned to the retry line | Clear action for author |
| PR Task | "Add HTTP 429 unit test" | Tracked until resolved |

### 16.2. Creating the Documentation Branch

```bash
git fetch origin
git switch main
git pull --ff-only origin main

git switch -c docs/COM-142-payment-timeout

# Edit README.md and assigned documentation files
git status
git diff --check
git add README.md docs/api.md docs/runbooks/rollback.md
git diff --cached
git commit -m "COM-142: document payment timeout and rollback"
git push -u origin docs/COM-142-payment-timeout
```

Use the paths above only when those files already exist or have been created in your **practice** repository. Adjust branch and remote names for your real repository. `git diff --check` catches basic whitespace errors; it does **not** prove links, CI, or technical content are correct.

### 16.3. Illustrative PR Description

```markdown
## Jira
[COM-142 – Payment timeout](https://example.atlassian.net/browse/COM-142)

## What
- Bounded provider wait timeout.
- Added tests for HTTP 429 retries.
- Updated README and rollback runbook.

## How to verify
- Unit tests: verify actual results.
- Integration tests: verify actual results.
- Bitbucket Pipelines: build link for current commit.

## Risk / Rollback
- Slow providers may time out sooner.
- Roll back per approved runbook.

## Reviewer Notes
- Retry logic at `src/payments/retry.ts`.
- Do not log payment payloads.
```

Replace demo links with real Jira links; preview the rendered Markdown, have a domain reviewer verify, create tasks for mandatory items, and merge only after policy-required merge checks pass.

### 16.4. Expected Outcomes

Newcomers reading the README understand how to run tests; reviewers understand scope and tests; QA has a contract for acceptance; SREs have a versioned runbook. Jira and Bitbucket link the PR to the requirement, though text stating "test pass" never replaces real pipeline status.

## 17. Comprehensive Hands-On Exercise

**Environment:** practice Bitbucket Cloud repository with appropriate permissions; do not modify production documentation or Wikis containing sensitive data without authorization.

### 17.1. Tasks

1. Create branch `docs/TRAIN-301-markdown` from an authorized base branch.
2. Create `README.md` with an H1, at least three H2s, paragraphs, lists, and inline code.
3. Write `docs/setup.md` with Bash commands, a two-column table, and a link back to `README.md`.
4. Add a non-sensitive image under `docs/assets/` and embed it in the README with meaningful alt text.
5. Push the branch and inspect the rendered README and docs in Bitbucket **Source**.
6. Open a PR with a Markdown Description: hypothetical Jira link, purpose, tests, risks, rollback, and reviewers.
7. Add a comment on the `README.md` diff with a concrete suggestion; use `@mention` on a lab account when appropriate.
8. Create a **PR task** from the comment, fix the file, push a commit, and resolve it after verification.
9. Compare `- [ ]` in the Description against a real PR task to explain why they differ.
10. If Wiki is enabled, try writing a lab page and compare its lifecycle with `docs/setup.md`.
11. If permitted by the lab admin, test a default PR description or `.bitbucket/pull_request_template.md` using a new PR.
12. Check all links, images, code blocks, tables, view permissions, and secrets before finishing.

### 17.2. Completion Criteria

| Criterion | Evidence |
| --- | --- |
| Markdown structure | Proper heading hierarchy, lists, code blocks, and tables |
| Navigation | Links between README ↔ docs work |
| Images | Image loads with meaningful alt text |
| PR Description | Includes goal, test evidence, risks, rollback |
| Review comments | Placed accurately, states issue and resolution criteria |
| PR task | Opened then resolved after verification |
| Security | No tokens, secrets, or customer data |
| UI verification | Verified rendered on Bitbucket, not just local editor |
| History | Proper branch, commit, PR, and review trail |

### 17.3. Self-Check Questions

1. Why does repository description metadata not replace a README?
2. For documentation tightly tied to a release, should you prefer `docs/` in Git or a Wiki? Why?
3. How do Markdown links differ from image links?
4. Why can a relative path in a README break if pasted verbatim into a PR comment?
5. When should you use inline code vs. a fenced code block?
6. What separator row does a Markdown table require?
7. Why should you avoid HTML `<table>` tags in Bitbucket Cloud Markdown?
8. Does `- [ ]` in a PR Description create a real unresolved PR task?
9. In what order does a reviewer create a task from a comment and close it?
10. Does `pull request #58` in repo A automatically point to PR #58 in repo B?
11. Why does an `@mention` not mean the reviewer has Approved?
12. What is the standard path for a PR description template?
13. How do PR templates and CODEOWNERS differ in reading source vs. destination branches?
14. Why does `{{commit_messages}}` not work as a general Markdown command?
15. What must be done if a screenshot exposes a token?
16. When an API timeout changes, which docs should be updated in the same PR?
17. Why does Markdown text saying "CI pass" not replace the build status on the latest commit?
18. Why should you inspect the rendered output **in the exact surface where it is used** before finishing?

## 18. Official References

- [Atlassian — README content](https://support.atlassian.com/bitbucket-cloud/docs/readme-content/): creating/editing READMEs, Python-Markdown extensions, tables, fenced code, and HTML limits.
- [Atlassian — Markup comments](https://support.atlassian.com/bitbucket-cloud/docs/markup-comments/): Markdown in comments, issue/PR references, commit SHAs, mentions, and emoji.
- [Atlassian — Add, edit, and commit to source files](https://support.atlassian.com/bitbucket-cloud/docs/add-edit-and-commit-to-source-files/): editing source files from UI or Git, committing documentation.
- [Atlassian — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/): source/destination, title, description, and reviewers.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): Default description, `{{commit_messages}}` variable, and PR settings.
- [Atlassian — Pull Request templates in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/pull-request-templates-in-bitbucket-cloud/): `.bitbucket/pull_request_template.md`, Markdown, and source branch precedence.
- [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/): PR/file/line comments, toolbar, Create task, and Resolve.
- [Atlassian — Create or edit a wiki page](https://support.atlassian.com/bitbucket-cloud/docs/create-or-edit-a-wiki-page/): creating Wiki pages, editing, commit messages, and history.
- [Atlassian — Create a project](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/): project description metadata and visibility scope.
- [Atlassian — Create a repository](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository/): creating repos, private/public permissions, and README option.
- [Git — git-diff](https://git-scm.com/docs/git-diff): inspecting changes before commit.
- [Git — git-status](https://git-scm.com/docs/git-status): inspecting untracked, staged, and uncommitted files.

> **Key Takeaway:** Markdown in Bitbucket should help people **read, execute, review, and trace**. Use README/docs for versioned knowledge, PR Descriptions for change context, comments and **real PR tasks** for review work, and Wikis for multi-page docs when appropriate. Always verify rendered output on the exact target surface and never expose secrets in docs, comments, screenshots, or Git history.
