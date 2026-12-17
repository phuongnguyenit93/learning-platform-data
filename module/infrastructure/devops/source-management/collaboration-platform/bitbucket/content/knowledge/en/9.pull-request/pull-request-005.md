# Configuring Default Pull Request Descriptions

## 1. Lesson Objectives

In Bitbucket Cloud, a **pull request (PR)** brings changes from a source branch to a destination branch for teammates to inspect before merging. A quality PR description helps reviewers understand **why the change is needed**, **impact scope**, **testing approach**, and **deployment conditions**. If every author writes descriptions differently, critical details such as tests, screenshots, work links, or security impacts are easily missed.

Bitbucket Cloud supports configuring a **default description** to pre-populate content when creating a PR. This is part of the collaboration workflow across workspaces, Git repositories, branches, code reviews, and merge checks; description content also helps reviewers interpret Bitbucket Pipelines, webhooks, or runner results when changes involve them.

After this lesson in the **Pull request** chapter, you will:

- Understand how default PR descriptions work and how they differ from titles, commit messages, reviewers, or merge checks.
- Configure **Default description** in Repository settings using an account with admin permissions.
- Create a Markdown file `.bitbucket/pull_request_template.md` in Git to manage templates per branch.
- Design a template with clear prompts for purpose, changes, testing, risks, and rollback plan.
- Know how to use the `{{commit_messages}}` variable in repository settings and understand its limitations with file-based templates.
- Verify results on a test PR and troubleshoot cases where descriptions do not populate as expected.
- Combine templates with repository permissions, default reviewers, merge checks, and CI without confusing their functions.

> **Scope:** This lesson uses **Bitbucket Cloud** at https://bitbucket.org. Naming and menu locations may change with Atlassian UI updates. **Bitbucket Data Center** uses a different project/repository-level template configuration mechanism; do not apply Data Center paths directly to Cloud.

## 2. What Is a Default Description and When Does It Appear?

When creating a PR, Bitbucket displays a form with **Source repository/branch**, **Destination repository/branch**, **Title**, **Description**, and reviewer options. The **Description** field explains review context and supports Markdown, links, screenshots, and checklists. A **default description** is prefilled text inserted by Bitbucket into this field for the author to complete.

If **no template is configured**, Atlassian describes the default behavior as follows:

- PR with **one commit**: Description is usually empty.
- PR with **multiple commits**: Description auto-populates with a combined list of the relevant commit messages.
- Authors can edit the description in the PR creation form and edit it again after the PR is created.

If the repository uses a template, the prefilled content reflects the corresponding configuration. The PR creator must still fill in placeholders, remove non-applicable sections, and supply change-specific information.

| Component | Purpose | Replaced When Setting Default Description? |
| --- | --- | --- |
| **PR title** | Concise name of the change | No; title is set and edited separately. |
| **Default description** | Information framework for the author to complete | Can be prefilled into the Description field on PR creation. |
| **Commit messages** | Commit history and messages | Remain in the Commits tab; may be inserted into Description per mechanism. |
| **Default reviewers** | Automatically adds configured reviewers | No; a separate repository feature. |
| **Merge checks** | Verifies conditions prior to merge | No; template text does not become a mandatory check. |
| **Pipelines / build status** | Runs tests and provides CI status | No; template content does not trigger Pipelines. |

**Key point:** A default description is a **prompt and structure supporting review**, not a mechanism for granting permissions, blocking merges, generating approvals, or guaranteeing verified information. Authors must complete it; reviewers and CI systems must verify independently.

## 3. Two Configuration Approaches in Bitbucket Cloud

Bitbucket Cloud provides two main mechanisms:

| Method | Where Stored | Usually Configured By | When Suitable |
| --- | --- | --- | --- |
| **Default description** in Repository settings | Repository configuration on Bitbucket | Repository admin or user with corresponding admin rights | Want a default text template applied on PR creation without committing an extra file. |
| **File `.bitbucket/pull_request_template.md`** | Markdown file committed into Git | User permitted to modify branches through review workflow | Want to version-control the template like code, review changes via PR, and vary templates by source branch. |

For file-based templates, Atlassian documentation confirms that the **source branch** determines which content is loaded. When the source branch lacks the template file, Bitbucket falls back to the corresponding default description behavior; if both source and destination contain the file, the **source version** is used.

If a repository configures **both** **Default description** in settings and a **template file**, do not assume Bitbucket will automatically merge the two templates. Documentation for the two mechanisms does not exhaustively specify precedence across every UI variation. **Choose one canonical source** for the team; if operating both simultaneously, test on a draft PR in a sandbox repository and document results before rolling out broadly.

## 4. Method A — Configuring Default Description in Repository Settings

### 4.1. Prerequisites

Requires **Admin** permission or settings management rights on the destination repository. Members with Read/Write only can write and edit PR descriptions when permitted to create PRs, but generally **cannot** alter the repository-wide Default description setting.

Before configuring, agree as a team on mandatory sections to prompt (purpose, tests, impact, risks, rollback). Under security policies, never instruct users to insert secrets, tokens, passwords, customer data, or logs containing sensitive details.

### 4.2. UI Steps

1. Sign in to the correct Atlassian account and open the workspace/repository to configure, e.g., `nhom-san-pham/api-service`.
2. In the repository sidebar, select **More actions (…) → Settings** or **Repository settings** (depending on UI).
3. Locate the **Pull requests** settings section and open **Default description**.
4. Enter the Markdown template. Start with concise, clear sections so authors do not have to delete excessive boilerplate.
5. To include commit history, place the **`{{commit_messages}}`** variable where commit messages should appear.
6. Click **Save** if prompted by the UI and confirm the content is saved.
7. Create a test PR from an appropriate branch to verify the description prefills properly. Delete or decline the test PR per workflow if not meant to be kept.

According to Atlassian documentation, the `{{commit_messages}}` variable expands into an **unordered list** of commit messages upon PR creation. Do not assume arbitrary template syntax like `{{author}}`, `{{branch}}`, or conditional directives are supported. If extra data is needed, authors enter it manually or use organization-approved automation.

### 4.3. Recommended Template for Repository Settings

The content below is **Markdown to paste into the Default description field** (not a config file inside a working repo):

```markdown
## Purpose
<!-- Issue resolved, ticket link, or business requirement -->

## Key Changes
- 

## Testing
- [ ] Ran relevant tests.
- [ ] Verified error/edge cases.
- [ ] Checked Bitbucket Pipelines results (if applicable).

## Impact and Risks
<!-- API, database, config, security, backward compatibility? -->

## Deployment / Rollback Plan
<!-- Fill in if the change affects releases or operations -->

## Evidence
<!-- Redacted screenshots, sanitized logs, documentation -->

## Commits in PR
{{commit_messages}}
```

For small PRs, authors can write **"N/A"** for rollback or screenshots, rather than leaving all placeholders untouched. For PRs modifying webhooks, runners, pipelines, or secret handling, the impact and rollback sections must clearly explain configuration and recovery steps **without exposing secrets**.

## 5. Method B — Managing Templates via a Markdown File in the Repository

This is a strong choice when the team wants to **version control** the template, review guideline changes, and maintain different templates across active branches.

### 5.1. Exact Filename and Location

According to Bitbucket Cloud documentation, the exact path from the **repository root** is:

```text
.bitbucket/
└── pull_request_template.md
```

The filename uses lowercase letters, underscores, and the `.md` extension. Paths such as `PULL_REQUEST_TEMPLATE.md` in the root directory, `.github/pull_request_template.md`, or `.bitbucket/pull-request-template.md` are **not** the documented path for this feature in Bitbucket Cloud.

### 5.2. Creating the File via Git CLI

In a clone of a repository where you have permission to modify branches, work on a **feature branch** and open a PR to review the template change. Example:

```bash
# Inside a valid Git clone:
git fetch origin
git switch main
git pull --ff-only origin main

# Work on a dedicated branch:
git switch -c docs/pr-description-template

# Create directory (in shells supporting this syntax):
mkdir -p .bitbucket

# Use your editor to create:
# .bitbucket/pull_request_template.md

git add .bitbucket/pull_request_template.md
git commit -m "docs: add pull request description template"
git push -u origin docs/pr-description-template
```

`mkdir -p` is an example in Bash-style shells; on PowerShell you can run `New-Item -ItemType Directory -Force .bitbucket`. After pushing, open a PR so reviewers approve the template before merging into `main`. Never push directly to protected branches or modify repositories outside your assigned scope.

### 5.3. Template for `.bitbucket/pull_request_template.md`

```markdown
## Context
<!-- Why is this change needed? Link to ticket or issue -->

## Summary of Changes
- 

## Testing Performed
- [ ] Unit tests
- [ ] Integration tests / manual testing if appropriate
- [ ] Verified CI / Bitbucket Pipelines status

## Impact and Compatibility
<!-- Any changes to public API, data, migrations, webhooks, runners? -->

## Risks and Rollback Plan
<!-- How to detect issues and revert safely -->

## Notes for Reviewers
<!-- Files to focus on, design decisions, and open questions -->
```

This is a **static template**. Per Atlassian staff guidance on Markdown templates, this file has no confirmed mechanism to auto-insert commit messages like the `{{commit_messages}}` variable in **Repository settings**. Do not copy that variable into the file expecting it to interpolate reliably; if commit history is needed, reviewers can view the **Commits** tab or the author can note key commits manually.

### 5.4. Common Confusion: Templates Load from the Source Branch

Suppose `main` has template version A, while `feature/payment` has template version B:

```text
Repository: nhom-san-pham/api-service

main
  .bitbucket/pull_request_template.md  (template A)
           |
           |  create branch and edit template
           v
feature/payment
  .bitbucket/pull_request_template.md  (template B)

PR: feature/payment  -->  main
Template populated: template B from SOURCE branch
```

If the source branch **does not have the file** (e.g., an older branch created before the template was added to `main`), the template file is not used and Bitbucket falls back to the applicable default description behavior. Therefore, after merging a new template into `main`, older branches must pull in the corresponding commit so the file exists in their source branch if they want the same template.

**Do not edit the template directly on `main` just to change the description of an already-open PR.** Already-created PR descriptions do not automatically sync when the template file changes. To update an existing PR's content, open the PR and use **Edit** to adjust it directly.

## 6. Designing Templates for Effective Code Review

A template serves to remind authors to provide information, so prioritize **concise, verifiable, and repository-appropriate** prompts. A hundred-line template full of meaningless checkboxes leads users to copy-paste or leave blanks, making it harder for reviewers to find facts.

| Section | What the PR Author Should Answer | How the Reviewer Benefits |
| --- | --- | --- |
| **Purpose / ticket** | What problem is solved and what is the requirement scope? | Determines whether the change meets the goal. |
| **Change summary** | Which files/behaviors/APIs changed? | Targets areas needing close review instead of guessing from commit messages. |
| **Testing** | Which tests ran, results, and build links? | Cross-checks real results against Pipelines status. |
| **Impact / compatibility** | Any migrations, schema edits, breaking changes, new permissions? | Catches integration risks and compatibility issues. |
| **Risks / rollback** | If deployment fails, how do we return to a stable state? | Evaluates merge and release safety. |
| **Images / docs** | UI illustrations or shareable documentation? | Reduces back-and-forth questions in code review. |
| **Reviewer notes** | Which technical choices are open for discussion? | Focuses questions and valuable feedback. |

### 6.1. Tailoring Templates to Change Types

For **bugfix PRs**, emphasize: error symptoms, reproduction steps, root cause, regression tests, and behavioral change. For **security update PRs**, emphasize: blast radius, altered permissions, and safety verification; never include secrets or undisclosed exploit details. For **infra/CI PRs**, state changes to `bitbucket-pipelines.yml`, runners, webhooks, environment variables, deployment scope, and rollback steps.

Ask only what reviewers need: e.g., a copy-edit PR does not need an elaborate rollback plan, whereas a database migration PR requires rollback and data-loss analysis.

### 6.2. Markdown Checklists and Formatting Conventions

In the Description field and `.md` file, you can write:

```markdown
## Testing
- [x] Unit tests
- [ ] Testing on staging environment

Link: [Work ticket](https://example.invalid/issues/ABC-123)

Example path: `src/payments/service.ts`
```

Replace illustrative URLs with your organization's actual systems. With checklists, **checkmarks are author-supplied claims**; they do not prove CI passed or approvals were granted. Reviewers must still check build status, diffs, and merge checks in Bitbucket.

### 6.3. What to Do with Multi-Commit Descriptions?

When a repository uses **Default description** in Settings, include `{{commit_messages}}` only if the team genuinely benefits from listing commits. If commit messages lack meaningful detail, never use them as a substitute for **Purpose** and **Summary**.

With **Git file** templates, keep the template static and ask authors to highlight notable commits manually. Official guidance does not confirm general-purpose template variables capable of dynamically rendering arbitrary PR fields inside the file.

## 7. Testing the Configuration Before Team Rollout

Perform tests in a **sandbox repository or permitted branch** to avoid noisy PRs in production repositories before the team agrees:

1. Choose either **Repository settings** or the **Markdown file** as the single template source.
2. With Settings, save the template and test `{{commit_messages}}` using a multi-commit PR if needed.
3. With the file approach, confirm `.bitbucket/pull_request_template.md` **exists in the source branch** of the intended PR.
4. Prepare a feature branch with a minor change, check source/destination, and open the **Create pull request** form.
5. Verify the **Description** field displays the expected headings and prompts matching the source branch's template. Fill in blank items.
6. Check **Markdown preview** (if available), links, checklists, and screenshots; ensure no sensitive data is exposed.
7. To test the full lifecycle, create a test PR per policy, edit its description with **Edit**, and finally decline/delete the test branch when permitted.
8. Ask a reviewer to review the template: what is redundant, what is missing, and is completion time reasonable?

**Expected outcome:** New PRs automatically present an appropriate description structure; authors easily supply complete details; reviewers have facts to verify code, Pipelines results, business requirements, and merge checks.

> **Note:** Adding a template is not retroactive and does not alter descriptions of existing PRs. Notify the team whenever template changes affect review expectations.

## 8. Combining with Permissions, Reviews, and Security

Default PR descriptions affect **communication quality**, whereas other mechanisms handle **permissions and enforcement**:

| Mechanism | Primary Function | Difference from Default Description |
| --- | --- | --- |
| **Repository permissions** | Who gets Read/Write/Admin on a private repo. | Controls PR viewing or settings edits; template text grants no permissions. |
| **Branch restrictions** | Who can push directly or merge into specific branches. | Adding a template does not unlock `main` pushes or PR merges. |
| **Default reviewers** | Auto-assigns reviewers on PR creation. | Configured separately; listing reviewer names in Description does not replace this setting. |
| **Merge checks** | Enforces review, build, and task rules before merging. | Checking a box in Description does not replace real builds/approvals. |
| **Bitbucket Pipelines** | Executes builds/tests/deploys. | A "tested" field lets the author explain, not trigger a pipeline. |
| **Webhooks / runners** | Calls external systems or runs jobs on suitable infrastructure. | Templates only help document impact and protect secrets; they do not create webhooks/runners. |

If an organization wants to **enforce** that every PR contains specific Description sections, a template alone **cannot enforce it**. Evaluate configurable merge checks, custom merge checks, or automated review workflows suited to your service plan's capabilities; verify actual limits before committing to a policy. Never equate "checked the checklist" with "PR is eligible to merge."

## 9. Common Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Cannot see **Default description** in Repository settings | Account lacks admin rights, wrong repo, or UI changed. | Confirm repo and Admin role, check **… → Settings**; ask an admin to verify. |
| PR description still shows old commit list | Template not saved, set on different repo, source branch lacks template, or different mechanism active. | Check Settings, file path, source/destination, and test a new PR. |
| File committed on `main`, but PR from old branch ignores it | File template **depends on source branch**; old branch lacks the file. | Inspect file tree on source branch, update branch per workflow, then reopen PR form. |
| Source and destination have different templates | Bitbucket prioritizes the template file in the **source branch** per documentation. | Open `.bitbucket/pull_request_template.md` on the source branch and compare content. |
| Variable `{{commit_messages}}` renders literally in file template | Variable is documented for Default description in Settings, not confirmed for Markdown files. | Move commit listing to Settings, use the Commits tab, or add manually. |
| Existing PR does not change when admin updates template | Templates only **prefill upon PR creation**. | Open the existing PR, select **Edit**, and update description to the new template. |
| Duplicated sections or unexpected content when both mechanisms exist | Both configurations exist simultaneously; precedence is not fully documented. | Pick one canonical source, test on a dedicated PR, and remove the unused config. |
| Checkboxes are ticked, but merge is still blocked | Merge checks require approvals, builds, or resolving other tasks. | Check merge checks, reviewers, and Bitbucket Pipelines status on the PR. |
| PR lacks default reviewers | Default reviewers is separate from Description. | Check **Repository settings → Default reviewers** and reviewer access rights. |
| Markdown renders improperly | Syntax error, line breaks, broken links, or inaccessible images. | Use Preview, adjust headings/lists/code fences, test on a sample PR. |

When requesting support, share workspace, repository, source branch, destination branch, template path or settings section, the new form output, and screenshots **redacted of sensitive data**. Never send access tokens, SSH private keys, cookies, personal data, or CI secrets.

## 10. Guided Lab Exercise

**Context:** The backend team manages private repository `nhom-san-pham/api-service`. Recent PRs lacked test details and API impact notes. The administrator wants a standard description template so reviewers quickly grasp context.

### Option A — Configure via Settings

1. Administrator opens **Repository settings → Default description**.
2. Paste a template containing **Purpose, Summary, Testing, Impact, Rollback**.
3. Add `{{commit_messages}}` if the team wants to retain the commit list.
4. Save and open a test PR form from `feature/auth-validation` into `main`.
5. Verify the description renders cleanly, the author fills all sections, and a reviewer confirms readability.

### Option B — Configure via Git

1. On branch `docs/pr-description-template`, create `.bitbucket/pull_request_template.md` with similar sections.
2. Commit and open a PR so the team reviews the template file itself.
3. Merge the change complying with active branch restrictions and merge checks.
4. Create a source branch **containing the template file** (e.g., a new branch off `main` post-merge), then open a test PR form.
5. Verify the description populates from the source branch's template. If branch-specific template edits are needed, update the file and retest.

You do not need to run both options on the same repository in the lab. If intentionally testing both for study, record observed behavior and standardize on one prioritized source.

### Results Log

| Check Item | What to Record |
| --- | --- |
| Repository and account | Sandbox repo, account permissions |
| Template source | Repository settings **or** Markdown file |
| Source/destination branches | Branch names used to create the PR |
| Description sections rendered | Which sections matched, missed, duplicated, or differed from template |
| Commit messages | Inserted according to chosen mechanism? |
| Usefulness | Does the reviewer get sufficient context to evaluate the change? |
| Security risk | Any sensitive content or internal links that should not be shared? |

### Self-Check Questions

1. Does a default PR description replace merge checks or default reviewers?
2. What is the exact path for a Markdown template in Bitbucket Cloud?
3. When both source and destination contain the template file, which branch's file is used?
4. Why might a branch created before adding the template file to `main` not receive the new description?
5. Which mechanism supports the `{{commit_messages}}` variable? Should it be used in a file template?
6. Why do already-open PRs not auto-update their Description when the template changes?
7. What are three essential items in a production-impacting bugfix PR description?
8. If every PR must require a green CI run, where must that be configured?

## 11. Completion Checklist

- [ ] I can explain the role of Description during PR creation and default behavior when no template exists.
- [ ] I can distinguish **Default description** in settings from `.bitbucket/pull_request_template.md`.
- [ ] I know Admin permission is needed to edit repository settings and Write permission to propose file edits.
- [ ] I can write a concise Markdown template giving reviewers sufficient information.
- [ ] I understand that file templates are loaded **from the source branch**.
- [ ] I know how to use `{{commit_messages}}` in Default description and its limits in file templates.
- [ ] I know how to verify the Description field on a new PR, edit existing PRs, and troubleshoot common issues.
- [ ] I understand templates do not replace repository permissions, default reviewers, Pipelines, or merge checks.
- [ ] I do not include secrets, sensitive data, or unsanitized logs in PR descriptions.

When a PR description template is well-designed and properly tested, team members provide consistent review context; code reviews, merge checks, and Bitbucket Pipelines can also be easily cross-checked before code changes enter release branches.

## Official References

- [Pull request and merge settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Pull Request templates in Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/pull-request-templates-in-bitbucket-cloud/)
- [Understanding the Default Pull Request Title, Description and Merge Commit Message — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/understanding-the-default-pull-request-title-description-and-merge-commit-message/)
- [Create a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/)
- [Review code in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Save time with default pull request descriptions — Atlassian](https://www.atlassian.com/blog/bitbucket/save-time-with-default-pull-request-descriptions)
- [Where is the documentation for the pull request template syntax? — Atlassian Community, Bitbucket Cloud Support reply](https://community.atlassian.com/forums/discussion/3000899/where-is-the-documentation-for-the-pull-request-template-syntax)
