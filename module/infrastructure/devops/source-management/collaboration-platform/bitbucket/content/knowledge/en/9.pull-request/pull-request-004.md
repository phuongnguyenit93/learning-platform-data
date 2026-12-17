# Writing Pull Request Titles and Descriptions with Purpose, Scope, and Test Evidence

## Learning Objectives

After this lesson, learners will be able to:

1. Write concise **pull request (PR) titles** that communicate meaningful changes to readers.
2. Draft a **PR description** answering three core questions: **Why is the change needed? What changed and to what extent? How was it verified?**
3. Attach trustworthy verification evidence: commands executed, actual results, Bitbucket Pipelines status, screenshots, or relevant test links.
4. Clearly state what is **out of scope**, risks, impacts on API/data/security, and deployment or rollback plans when needed.
5. Create and update PRs on Bitbucket so reviewers can cross-check **source branch, destination branch, diff, commits, tests, and merge checks**.
6. Distinguish a mere claim of "tested" from traceable verification evidence.

This lesson belongs to the **Pull request** chapter of the **COLLABORATION_BITBUCKET** module. Bitbucket enables team collaboration via workspaces, Git repositories, permissions, branches, PRs, and code reviews. When teams rely on merge checks, Bitbucket Pipelines, webhooks, and runners in a DevOps workflow, the PR title and description serve as the place to convey context and evidence so reviewers can make accountable decisions.

> **Scope:** Illustrated steps are based on standard **Bitbucket Cloud** pull request workflows. Button names, input fields, check statuses, and template availability may vary by UI, service plan, and organizational configuration. Never assume a well-written PR description substitutes for access permissions, reviews, or mandatory checks.

## 1. Why Are PR Titles and Descriptions Important?

A PR is not just a "request to merge a few commits." It is the **unit of discussion and evaluation for a source code change**. Reviewers typically need to understand the impact of a change without investigating every commit manually or repeatedly questioning the author.

Compare two PRs fixing the same product quantity bug:

| Component | Hard-to-Review PR | Reviewable PR |
| --- | --- | --- |
| Title | `Fix bug` | `fix(checkout): reject negative cart quantities` |
| Purpose | "Fixed per request." | "Orders accept negative quantities, causing invalid totals; must block at the input validation layer." |
| Scope | "Update code." | "Updated input validator and added unit tests; no database schema or UI changes." |
| Verification | "Test OK." | "`npm test -- --runInBand`: 28/28 tests pass on commit ...; PR pipeline ... passed." |
| Risks | Not mentioned | "May affect clients sending negative quantities; error message needs review." |
| Review Experience | Reviewer has to guess | Reviewer knows **why**, **which files to read**, and **what to check**. |

**A good PR description reduces guesswork costs.** It helps:

- Reviewers focus on key decisions instead of guessing the objective.
- Testers know the paths and edge cases to confirm.
- Operators assess impacts on configuration, pipelines, and releases.
- Future investigators tracing history understand the rationale via the PR link.
- Administrators identify security, permission, and data requirements before merging.

### 1.1. Three Layers of Information in a PR

```mermaid
flowchart TD
    A["Pull request"] --> B["Title: what is changing?"]
    A --> C["Description: why and scope?"]
    A --> D["Evidence: how was it verified?"]
    C --> E["Reviewers verify diff<br/>and design decisions"]
    D --> F["CI / manual test<br/>linked to commit"]
    E --> G["Review, merge checks,<br/>merge decision"]
    F --> G
```

These layers complement each other:

1. **Title** supports quick scanning of PR lists, notifications, and history.
2. **Description** provides hypotheses, technical choices, change boundaries, and risks.
3. **Evidence** lets others verify testing conclusions.

**Do not write descriptions as a substitute for code quality:** a PR still requires a clean diff, proper tests, and compliance with branch restrictions. A long description disconnected from the diff makes reviewing harder.

## 2. Preparing Before Writing a PR

An accurate description begins with an **accurate branch and diff**. Without checking commit scope first, authors easily omit details or misdescribe what changed.

### 2.1. Confirm Repository, Source Branch, and Destination Branch

Suppose the `checkout-api` repository belongs to workspace `acme-engineering`, with:

```text
Repository: acme-engineering/checkout-api
Destination branch: main
Source branch: fix/PAY-142-negative-quantity
```

In an authorized clone, run:

```bash
git status -sb
git remote -v
git branch --show-current
git fetch origin
git log --oneline --left-right origin/main...HEAD
git diff --stat origin/main...HEAD
```

Practical meaning:

| Command | Question Answered |
| --- | --- |
| `git status -sb` | Which branch is checked out, and are there uncommitted changes? |
| `git remote -v` | Does the remote point to the right working repo on Bitbucket? |
| `git branch --show-current` | Does the local branch match the intended PR source branch? |
| `git fetch origin` | Has remote destination branch information been updated? |
| `git log --oneline --left-right origin/main...HEAD` | Which commits exist on only one of the two sides? |
| `git diff --stat origin/main...HEAD` | Which files and volume of changes appear in the diff from the common base? |

In `git diff origin/main...HEAD`, the **three-dot** syntax compares from the merge base between the two branches to `HEAD`, which is usually suitable for viewing what the feature branch proposes. Meanwhile, `git log origin/main...HEAD` describes the set of differing commits between both sides. Do not treat these two commands as identical operations.

**Note:** These commands assume the PR targets `origin/main`. With forks, the destination may reside on remote `upstream`; with repositories using `develop` or a release branch, substitute the appropriate reference. Always inspect **source repository + source branch** and **destination repository + destination branch** when creating a PR in the UI.

### 2.2. Inspect Working Tree and Out-of-Scope Changes

```bash
git status
git diff --check
git diff --name-status origin/main...HEAD
git log --oneline origin/main..HEAD
```

Questions to answer before requesting review:

- Are any build files, logs, production data, or secret keys accidentally in the diff?
- Does the PR mix **bug fixes**, **large refactors**, and unrelated **infrastructure config changes**?
- Are there experimental commits or temporary files to clean up?
- Are there migrations, API changes, or deploy configs reviewers must know about?
- Do the diff and source branch contain the exact changes the title claims to describe?

`git diff --check` helps catch some whitespace issues in the diff; it **does not replace** linting, tests, security scans, or business logic review.

### 2.3. Pick One Primary Goal for the PR

A PR should have **one clear purpose** so everyone knows when it meets requirements. If a change grows too large, consider:

1. Separating behavior-preserving refactors from business bug fixes.
2. Separating data migrations/infrastructure reviews when different approvers are required.
3. Using sequential PRs with clearly documented dependencies to avoid out-of-order merges.
4. Keeping necessary shared code together if further splitting introduces risk, and explaining why.

There is no universal "standard" line count threshold for every team; **reviewability** depends on complexity, blast radius, and reviewer familiarity.

## 3. Writing the Title: Specific and Meaningful Change

### 3.1. Suggested Formula

A common pattern:

```text
<type>(<scope>): <action-or-outcome>
```

Examples:

```text
fix(checkout): reject negative product quantities
feat(catalog): add product filtering by status
docs(api): document pagination limits for orders endpoint
refactor(auth): extract token validation from controller
test(payment): add retry test cases on timeout
ci(pipelines): run unit tests on pull requests
```

This is an **optional internal convention**, not mandatory Bitbucket syntax. If your team uses Conventional Commits or issue tracker prefixes, follow the agreed convention; do not invent a custom format when the repository has an established policy.

The title should answer: **"When this PR is merged, what will change?"**

### 3.2. Characteristics of a Good Title

| Criterion | How to Apply | Example |
| --- | --- | --- |
| **Specific** | Name the subject and behavior | `fix(checkout): block quantity <= 0 before order creation` |
| **Accurate scope** | Do not promise features outside the diff | Only mention validating quantity if the PR only touches the validator. |
| **Action/outcome verb** | Use "add", "fix", "block", "extract", "limit" | `feat(auth): add MFA verification for admin portal` |
| **Short and scannable** | Avoid multi-clause titles and redundant info | `docs(runbook): update staging rollback steps` |
| **Link-friendly** | Prefix issue key per team convention if needed | `PAY-142 fix(checkout): reject negative quantities` |
| **No sensitive data** | Avoid embedding secrets, personal emails, customer data | Use generic business terms, not real tokens/orders. |

Titles do not necessarily have to describe **implementation details**. "Reject negative quantities" communicates impact better than "Edit line 48 of validator.ts."

### 3.3. Weak Examples and How to Fix Them

| Weak Title | Problem | Rewritten |
| --- | --- | --- |
| `Update` | Impossible to know what changed | `docs(checkout): add error code handling guide` |
| `Fix bug` | Unclear which bug | `fix(payment): prevent duplicate transactions on retry` |
| `Final changes v2` | Not tied to any behavior or issue | `refactor(cart): consolidate quantity validation logic` |
| `Changes from yesterday` | Time-dependent, hard to search later | `test(auth): add expired refresh token test cases` |
| `Improve code and infra` | Combines overly broad scopes | Split PR or explicitly name main component and dependency. |
| `Emergency! Customer 12345 password ...` | Leaks sensitive information | `fix(auth): prevent logging authentication credentials` |

### 3.4. PR Title Differs from Individual Commit Messages

A PR can contain multiple commits like `test: add invalid quantity cases`, `fix: validate quantity`, and `docs: update API errors`. The PR title should **summarize the overall goal** of the entire diff rather than simply copying the last commit message.

In teams using squash merges, the PR title is sometimes used as the suggested merge/squash commit message; therefore, accuracy matters. Post-merge commit generation depends on the merge strategy and repository settings, so do not assume every PR automatically creates a squash commit.

## 4. PR Description: Purpose, Scope, and Evidence

A practical structure follows **WHY – WHAT – HOW VERIFIED – RISK**.

| Block | Question to Answer | Suggested Depth |
| --- | --- | --- |
| **Purpose (WHY)** | What is the problem or need? What is the user/system impact? | 2–5 sentences, linked to ticket if available. |
| **Scope (WHAT)** | Which files/functional blocks changed? What is before/after behavior? | Bullet points, explicitly listing out-of-scope items. |
| **Verification (HOW VERIFIED)** | Which tests ran, where, on which commit, and with what result? | Specific commands + results + authorized CI/artifact links. |
| **Risks & Operations (RISK/OPS)** | Are there migrations, API changes, configs, secrets, rollout/rollback? | Brief if low risk; detailed when affecting operations. |
| **Dependencies & Reviewer Notes** | Are there other PRs, issues, test limits, or design decisions needed? | Include only when genuinely relevant. |

### 4.1. Purpose: State the Problem Before the Solution

Instead of:

> "Fix validation."

Write:

> "The order creation API currently accepts `quantity = -1` and calculates a negative total in one input path. This PR rejects invalid quantities at the validation layer before creating an order so clients receive an input error instead of writing corrupted data."

A strong purpose states the **current situation**, **impact**, and **expected outcome**. Even with an issue key linked to a ticket, the PR description should be **self-contained enough** that reviewers do not have to read the ticket just to understand the change.

If a PR only improves structure without altering behavior, state it explicitly:

```text
Purpose: Extract token validation from the controller to simplify unit testing.
No changes to API contract or error response behavior.
```

Never write "no behavior change" if the PR actually alters responses, execution paths, or validation logic.

### 4.2. Scope: List What Is Included and Excluded

A helpful scope section includes:

- **Primary changes:** e.g., added `quantity > 0` check in `OrderValidator`.
- **Supporting changes:** added unit tests for `0`, `-1`, and valid values.
- **Surface impact:** `POST /orders` endpoint returns `400` on invalid input (illustrative example; depends on current API).
- **Out of scope:** no changes to database schema, inventory logic, or UI.
- **Dependencies:** whether related PRs, library versions, migrations, or feature flags exist.

Scope must **match the diff**, not just reflect the initial plan. If review leads to additional edits, update the scope section after pushing new commits.

### 4.3. Verification Evidence: What Was Tested and What Happened?

A single line saying "Tested" does not tell anyone **which tests ran**, **the actual status**, **code revision**, or **what remained untested**.

Include:

1. **Check type:** unit, integration, API, end-to-end, lint, static analysis, security scan, manual smoke test, etc.
2. **Command/scenario:** e.g., `npm test -- --runInBand` or project test suite.
3. **Environment:** local machine, staging, CI runner; container/runtime version if significant.
4. **Observed results:** pass/fail/skipped; number of tests or scenarios executed if reported by the tool.
5. **Evidence links:** Build/Pipeline run, test report, UI screenshots/videos, log links redacted of sensitive info.
6. **Commit SHA:** ensures results match the PR revision reviewers are inspecting.
7. **Limitations:** performance not tested, E2E not run, pipeline pending, or staging environment unavailable.

**Never write "PASS" if it has not actually been run.** If an exercise only asks to draft a hypothetical PR, label all results as *illustrative*, never presenting them as real verification.

### 4.4. Risks and Deployment Plan

Not every PR needs a lengthy rollback plan, but authors should proactively answer:

- Does it alter an **API contract** or response structure for older clients?
- Does it add database migrations, one-way operations, or data state changes?
- Are there new configurations, secrets, Bitbucket permissions, branch restrictions, or deployment permissions?
- Does pushing/merging trigger Bitbucket Pipelines, webhooks, or runners with deployment privileges?
- Are there feature flags, phased rollouts, observability metrics, and stop conditions?
- If a release fails, can you **revert the commit**, disable a feature flag, or must a separate data recovery procedure run?

**Reverting code does not automatically undo all data changes**, especially destructive migrations. Only claim "reverting the PR is enough" if verified against the actual system.

## 5. Writing Verification Evidence Reviewers Can Trust

### 5.1. Distinguishing Local Results from CI Results

| Evidence | What It Proves | What It Does Not Automatically Prove |
| --- | --- | --- |
| `npm test` on author's machine | A test suite ran locally if logs/results are provided | That the same suite will pass in CI or production. |
| Green Bitbucket Pipelines build | Steps declared in that pipeline succeeded for a specific run | That all business logic and security aspects are correct. |
| New unit tests | Tested cases behave as expected when tests pass | That all integration/deployment flows have been verified. |
| Staging smoke test | A few main flows worked in staging at check time | That all users, production data, and high load are safe. |
| UI screenshot | Observed UI looks right in the captured context | That there are no accessibility, responsive, or backend bugs. |
| Security scan | Tool scanned according to configured rules/scope and recorded output | That zero other vulnerabilities remain. |

On Bitbucket, pipelines may run on push or PR creation/updates per `bitbucket-pipelines.yml`. **Build status must correspond to the relevant commit**; a green run from an earlier commit is insufficient if new commits were pushed to the PR.

### 5.2. Recording Actual Commands and Results Without Exaggeration

Example *illustrating presentation format*:

```text
Local (Node.js 22, development environment):
- npm ci                        -> PASS
- npm run lint                  -> PASS
- npm test -- --runInBand       -> PASS (28/28)
- npm run build                 -> PASS

Manual:
- quantity = -1                 -> HTTP 400
- quantity = 0                  -> HTTP 400
- quantity = 2                  -> HTTP 201

Bitbucket Pipelines:
- PR build: see run link for commit <actual-SHA>.
- Status: PASS / FAIL / PENDING (fill in actual result).
```

The numbers and HTTP statuses in this example are **hypothetical lesson data**. In a real PR, use the project's actual scripts, observed output, and real run URL; never copy illustrative results.

### 5.3. When Tests Have Not Run Yet or Are Failing

Be transparent:

```markdown
## Checks
- [x] Unit tests for negative inputs: pass locally.
- [ ] Integration tests: not yet run because sandbox environment is unavailable.
- [ ] PR Pipeline: waiting for runner.

## Risks / Support Needed
- Do not request merge until integration job runs or
  an authorized exception is approved per team process.
```

A PR can be opened for early review **before all tests finish**, provided limitations are marked and status is kept up to date. If the platform supports draft status, use it to signal the PR is not ready; **draft does not replace** merge checks and is not a technical guarantee that every action is blocked.

### 5.4. Manual Evidence Should Include Reproduction Steps

For a bugfix/API change:

```markdown
## Manual Verification Steps
1. Run the service in the team's sandbox environment.
2. Send POST /orders with quantity = -1.
3. Expect input validation error response.
4. Send quantity = 2 and verify valid request succeeds.
5. Verify no order record is persisted for invalid requests.
```

If results were observed, note the status code/relevant logs and test run link. Do not write "tested the entire API" if you only sent two requests.

For UI changes, include **before/after** images, device/browser info, and tested scenarios. Redact customer data, tokens, and internal secrets in images. Do not ask reviewers to open public links containing sensitive data.

## 6. Short PR Template for Small Changes

For documentation PRs or minor bug fixes, a compact template prevents reviewers from wading through empty sections:

```markdown
## Purpose
Problem/context: ...
Expected outcome: ...

## Scope
- Changed: ...
- Unchanged: ...

## Verification
- Commands/scenarios: ...
- Actual results: ...
- CI/pipeline and commit (if any): ...

## Risks / Reviewer Notes
- ...
```

**What to keep:** Purpose, scope, and evidence. If there is no significant deployment risk, state "Documentation update only; no runtime code or deployment config changed," rather than deleting the section and forcing reviewers to guess.

### 6.1. Documentation PR Example

```markdown
**Title:** docs(checkout): document invalid input errors for POST /orders

## Purpose
The integration guide currently omits invalid quantity cases,
causing confusion when clients receive HTTP 400.

## Scope
- Updated docs/orders.md: error examples and handling guidance.
- No changes to endpoints, schemas, runtime logic, or deployment.

## Verification
- Checked internal Markdown links: PASS
  (include exact command/output if the team has a link-checker script).
- Cross-checked content against current API contract: manually verified
  (attach reference source in an actual PR).

## Risks
- Low operational risk; need reviewer to confirm docs match current API.
```

*Example illustrates content structure only; hypothetical PASS results are not test outputs from an actual repository.*

## 7. Full PR Template for Service-Impacting Changes

For changes involving APIs, data, permissions, CI/CD, or releases, use a template with extra details for maintainers and operations:

```markdown
## Purpose / Problem
- Current state:
- Impact on users or system:
- Related ticket/design:
- Expected outcome:

## Change Scope
- [ ] Business logic:
- [ ] Tests:
- [ ] Documentation:
- [ ] API/schema/config (if applicable):

## Out of Scope
- ...

## Before and After Changes
| Case | Before | After |
| --- | --- | --- |
| ... | ... | ... |

## Verification Evidence
- [ ] Unit: command + actual result
- [ ] Integration/E2E: environment + actual result
- [ ] Lint/build/scan: command or run link
- [ ] Manual: test steps + observed outcome
- [ ] Bitbucket Pipeline: run link + commit SHA + status
- Untested / limitations: ...

## Risks and Operations
- Breaking change / backward compatibility:
- Migration or data impact:
- Config, permission, secret, webhook, runner:
- Feature flag/rollout/monitoring:
- Rollback or remediation plan:

## Focus Areas for Reviewers
- Design decisions to examine:
- Priority files/functions to review:
- Dependent PRs or issues:
```

Checkboxes are merely suggestions for organizing information. Authors **must not check boxes as done** without evidence. Do not keep irrelevant fields in every PR; small changes can use the template in Section 6.

### 7.1. Does a PR Description Have to Be a Long Design Doc?

Not necessarily. For major changes, you can link an approved ADR, design doc, or issue; the PR itself should still **summarize what reviewers need to know**:

- Which decision is being implemented?
- Are there deviations from the design?
- Are there new impacts on APIs, data consistency, or security?
- Which tests prove critical behavior?
- Do recipients have permission to access the linked documents?

Avoid pasting an entire lengthy design doc into the description when a link and concise summary communicate more clearly.

## 8. Case Study: Writing a PR to Fix Negative Quantity Validation

### 8.1. Hypothetical Context

Repo: `acme-engineering/checkout-api`. Destination branch `main`, source branch `fix/PAY-142-negative-quantity`.

**Problem:** The service accepts `quantity = -1` from the order creation API, leading to invalid totals. The goal is to reject values not greater than 0 at the input validation point and add tests.

### 8.2. Minimal Diff Illustration

Suppose the pre-fix code has illustrative logic:

```typescript
function isValidQuantity(quantity: number): boolean {
  return Number.isInteger(quantity);
}
```

After the change:

```typescript
function isValidQuantity(quantity: number): boolean {
  return Number.isInteger(quantity) && quantity > 0;
}
```

Expected cases:

| Input | Before (Assumed) | After | Required Test |
| --- | --- | --- | --- |
| `-1` | Accepted | Rejected | Negative number test |
| `0` | Accepted | Rejected | Zero boundary test |
| `1` | Accepted | Accepted | Minimum valid test |
| `2.5` | Rejected | Rejected | Decimal number test |
| Non-numeric invalid value | Rejected if API parses properly | Rejected | Input validation/serialization test |

This is simplified illustrative logic: a real system must handle parsing, upper bounds, inventory stock, and API error mapping. Do not treat this snippet as a production-verified design.

### 8.3. Complete Sample Title and Description

```markdown
**Title:** fix(checkout): reject quantities not greater than 0

## Purpose
The POST /orders API currently allows negative or zero quantities past
the integer check. This can create orders with invalid total amounts.
This PR adds a quantity > 0 constraint prior to business processing.

Related: PAY-142 (illustrative ticket).

## Scope of Changes
- Updated OrderValidator to enforce quantity as a positive integer.
- Added unit tests for -1, 0, 1, and decimal values.
- Added input error documentation in API docs if contract update is required.

## Out of Scope
- No changes to database schema or inventory calculation logic.
- No changes to shopping cart UI.

## Before / After Behavior
| Case | Before | After |
| --- | --- | --- |
| quantity = -1 | Accepted | Returns input error |
| quantity = 0 | Accepted | Returns input error |
| quantity = 1 | Valid | Remains valid |

## Verification Evidence
- Validator unit tests: [record command, test count, and actual result].
- API integration tests: [record environment and actual result].
- Bitbucket Pipelines: [run link matching commit SHA].
- Manual check: [reproduction steps and observed response].
- Untested: [limitations if any].

## Risks / Rollout
- Clients sending quantity <= 0 will receive an input error instead of being processed.
- No data migration in this change (verify against actual diff).
- During staging deployment, monitor validation error rates.
- If unintended impact occurs, follow code rollback workflow
  and separately assess any previously generated data.

## Please Review
- Does the quantity > 0 constraint align with the API contract?
- Are there any other order processing paths bypassing the validator?
- Do unit/integration tests cover negative, zero, and valid flows?
```

In a **real PR**, remove the word "illustrative" and replace tickets, tests, and statuses with verifiable facts. Specifically, never leave `[record ...]` placeholders in place when marking a PR ready to merge.

### 8.4. What Can Reviewers Do with This Description?

Reviewers do not need to guess the change objective:

1. Cross-check the ticket/expected behavior.
2. Inspect the validator and all call sites.
3. Read boundary tests for `-1`, `0`, `1`, and non-integer values.
4. Check API error responses and client compatibility.
5. Verify pipeline run, commit SHA, testing limits, and staging rollout.
6. Approve only once important items are resolved per team workflow.

## 9. Creating a PR in Bitbucket and Keeping the Description Synced with the Diff

### 9.1. From Local Branch to PR

Common workflow:

```bash
git switch -c fix/PAY-142-negative-quantity
# Edit and test in your repository.
git status
git add src/ tests/
git diff --cached
git commit -m "fix(checkout): validate positive quantities"
git push -u origin fix/PAY-142-negative-quantity
```

**Attention:** `src/` and `tests/` are illustrative folder names only. Before running `git add`, check actual files and unrelated edits. If the branch already exists, do not run `git switch -c` with the same name; check out the existing branch.

After pushing:

1. Open the right repository on Bitbucket and select **Create pull request** (or the corresponding PR creation button).
2. Verify **source** is the newly pushed branch; **destination** is the desired integration branch (e.g., `main`).
3. With forks, verify **both source and destination repositories** since the PR crosses repo boundaries.
4. Enter a **title** matching the objective; paste the description from the template and replace placeholders with real data.
5. Select appropriate **reviewers** by responsibility/ownership; link related issues if supported by workflow.
6. Inspect files changed/commits, pipeline status, and access permissions to attached links.
7. Create the PR, or use draft status if supported and the change is not yet ready.

Do not assume Bitbucket automatically generates a complete description from the branch/ticket name or verifies every condition on its own. Read the PR content after creating it.

### 9.2. Syncing Description with New Pushes

A PR is a **living** entity during review. After feedback, the author may edit code and push additional commits to the source branch. When doing so, re-check:

- Does the title still accurately describe the objective?
- Have files or scope changed?
- Does old test evidence still correspond to the new commit SHA?
- Did new tests fail or need rerunning?
- Did migrations, CI/CD configs, webhooks, secrets, or runners enter the new diff?
- Which decisions agreed upon with reviewers need to be recorded?

If the PR's objective changes significantly, it may be better to **split into a new PR** rather than merely editing the title to fit.

### 9.3. When to Request Re-Review?

Notify reviewers when:

- Core logic, API contracts, or data behavior changed after a previous approval.
- The author addressed comments and needs contributors to confirm.
- A valid rebase/force-with-lease altered the diff or commit SHA.
- A pipeline transitioned from fail/pending to pass on a new commit.
- Deployment risk changed or operational input is needed.

Do not assume an old approval proves reviewers inspected new commits. **Approval resets**, merge checks, and blocking behavior depend on settings/service plans; observe the actual PR status.

## 10. Writing PRs for Different Types of Changes

The three-part purpose–scope–evidence pattern applies across tasks, though evidence and risk details must fit the change type:

| PR Type | Purpose to Emphasize | Scope to Clarify | Appropriate Evidence |
| --- | --- | --- | --- |
| **Feature** | New user value or scenario | Endpoints/UI/feature flags, out-of-scope | Unit + integration + manual/E2E, screenshots if UI |
| **Bugfix** | Observed defect, root cause, expected outcome | Fix location, reproduction testcase | Before/after failure test, regression test, CI |
| **Refactor** | Hard-to-maintain structure and behavior-preservation criteria | Extracted/renamed code; no API changes | Unit/integration regression, static analysis |
| **Documentation** | Missing/inaccurate guidance | Files and target audience; no runtime change | Link check, accuracy review, preview |
| **Test-only** | Coverage gap or flaky tests | Test files/fixtures; no production code changes | Test results and stability across runs |
| **CI/CD** | Missing pipeline step, build/deploy failure | `bitbucket-pipelines.yml`, scripts, runners, secret references | CI run link, config validation, staging test |
| **Security** | Privilege reduction/data exposure/security issue | Affected layers, access policies | Security tests, permission audit, confidential handling |
| **Database migration** | Data model changes needed | Migrations, application read/write compatibility | Migration test on sample data, rollback/forward fix |
| **Dependency update** | Bug/security/feature update | Packages/versions/lockfile | Build, tests, scans, and breaking-change assessment |

### 10.1. PRs Changing Bitbucket Pipelines

A PR modifying `bitbucket-pipelines.yml` should never have a description like "Update YAML." It should state:

- **Why:** e.g., PR pipeline is not yet running unit tests.
- **What changed:** added unit test step to appropriate trigger conditions; does not auto-enable production deployment.
- **How verified:** specific PR build, step statuses, and commit SHA; note which runner the job requires.
- **Risks:** build duration, secret access, caching, runner costs, deployment conditions, or webhook effects.
- **Security:** no tokens or secret values in diff/logs; sensitive variables stored in approved secret management.

This helps reviewers distinguish "YAML looks valid" from "the pipeline actually ran successfully."

### 10.2. PRs Related to Webhooks and Runners

When code may affect integrations:

```markdown
## Integration Impact
- Webhook: changes expected event types, payload, or endpoint?
- Runner: does the job switch to a self-hosted runner?
- Secret: any new permissions/variables? Who manages lifecycle?
- Permissions: do service accounts/SSH keys/tokens need new scopes?
- Verification: which events/jobs were tested in a safe environment?
```

If the change does not affect integrations, you can state "No changes to webhook/runner configuration or deployment permissions" after checking the diff, rather than adding unnecessary operational details.

### 10.3. PRs with Sensitive Security Content

Avoid describing detailed exploit mechanics, passwords, real tokens, or user data directly inside a PR if information classification policies prohibit it. Use appropriate security coordination channels and restrict who receives evidence. The public repository description should give authorized reviewers enough context to understand the **risk category, mitigation, and checks** without leaking secrets.

## 11. Common Mistakes When Writing PRs

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Title `Update` or `Fix` | Impossible to guess the change in the PR list | State the target and behavior. |
| Description contains only a ticket link | Reviewers lack context if ticket access is restricted | Summarize context and requirements in the PR, using the ticket as supplemental detail. |
| Missing out-of-scope section | Reviewers cannot tell if omissions are intentional or oversights | Explicitly list untouched features/systems. |
| Description says "Test OK" | Unclear which tests ran or what happened | Record commands, environment, results, and CI evidence. |
| Copying old PASS results | Creates false confidence for new commits | Link test run matching the current SHA and update after pushes. |
| Omitting API breaking changes | Clients may fail after merge/deploy | Document impact, versioning, rollout, and rollback. |
| Writing "No risk" for migrations | Overlooks rollback and data impact | Analyze concrete risks and mitigation steps. |
| Attaching raw logs/tokens | Risk of leaking secrets or personal data | Filter/redact, use access-controlled links. |
| Mixing production config edits into small fix | Hard to review; deployment risk goes unnoticed | Split PR or justify why both must change together. |
| Not checking source/destination | May merge into wrong branch or repository | Verify repo + branch names in UI before requesting review. |
| Pinging reviewers in chat without updating PR | Context gets lost later | Record key decisions in PR description/comments. |
| Merging while build is pending because "tested locally" | Violates quality policy | Respect merge checks; verify builds on the actual commit. |

### 11.1. Spotting Phrases That Need Revision

- **"Done per task."** → What problem does the task solve? What is the user outcome?
- **"Tweaked some code."** → Which files/functions and what is before/after behavior?
- **"Tested everything."** → Which specific suites, where, what results, what limitations?
- **"Does not affect production."** → Did you verify deploy configuration, runtime behavior, and migrations?
- **"Please review quickly."** → Which decisions or risks should reviewers focus on?

## 12. Checklist Before Clicking Create Pull Request

### 12.1. Author Checklist

- [ ] In the **correct workspace and repository**; source/destination branches verified.
- [ ] Title clearly states behavior/target without ambiguity or sensitive data.
- [ ] Description explains **why**, **what changed**, and **what did not change**.
- [ ] Diff contains only goal-relevant commits/files; no unintended edits.
- [ ] Tests/checks list **commands, environment, and actual results**.
- [ ] Build/Pipeline link matches the **current commit SHA**, or clearly marks pending/fail.
- [ ] Bug reproduction and regression tests exist for important bug fixes.
- [ ] Before/after images/videos included when UI changes require visual proof.
- [ ] API/data/permission/secret/CI/CD/deployment risks noted if applicable.
- [ ] Rollout, monitoring, and incident handling steps included when production is affected.
- [ ] Appropriate reviewers selected; no logs or links containing secrets shared.
- [ ] Not asking to bypass branch restrictions or merge checks solely because the PR has a description.

### 12.2. Reviewer Checklist

- [ ] Does the PR purpose match the reported issue and the diff?
- [ ] Is the scope limited to necessary changes without mixing unrelated work?
- [ ] Do tests cover main cases, edge cases, and regressions?
- [ ] Does the latest Pipelines/CI status correspond to the right commit/PR?
- [ ] Are there impacts on APIs, schemas, data, configs, permissions, or pipelines?
- [ ] Are there missing tests or design decisions requiring discussion?
- [ ] Have untested limitations been documented and handled per policy?
- [ ] Are source/destination accurate, especially for forks or release branches?
- [ ] Have all critical comments been addressed or risks formally accepted?

**Approval is not a substitute for testing.** Reviewers evaluate design and changes; Bitbucket Pipelines and manual verification supply evidence across other scopes. Merge checks may enforce certain conditions depending on plan/configuration, but they do not replace the responsibility of reading the diff.

## 13. Lab Exercise: Writing a Reviewable PR

**Hypothetical Context:** The Checkout team manages `checkout-api` on Bitbucket. Ticket `PAY-142` reports an API bug accepting negative order quantities. You have permission to create feature branches and PRs targeting `main` in a sandbox repository.

### Part A — Preparation

1. Verify local branch, remote URL, destination branch, and intended commits.
2. Run `git diff --stat origin/main...HEAD` and `git diff --name-status origin/main...HEAD` to identify modified files.
3. List at least three test cases covering negative, zero, and valid values.
4. Determine whether the PR changes any API contract, database, or pipeline; if unknown, explicitly note it needs verification.

### Part B — Write the Title

Write two versions:

1. A poor title (e.g., `Fix`) to illustrate its weaknesses.
2. An improved title stating the new behavior and scope.

Explain why the second title helps reviewers understand the goal directly from the PR list.

### Part C — Write a Complete Description

Draft a PR based on the template in Section 7, requiring:

- **Purpose:** Current bug, impact, and expectation.
- **Scope:** Changed logic/tests/docs; out-of-scope items.
- **Before/after:** At least three input cases.
- **Evidence:** Test commands run and actual results, or explicitly state it is illustrative if simulated only.
- **Risks:** Potential impact on clients sending invalid quantities; note need to check API contract.
- **Reviewer focus:** Two questions for reviewers to evaluate.

If the lab lacks runnable code/tests, **do not fabricate PASS results**. Write "Not run – simulated PR content" and describe the intended verification plan.

### Part D — Simulate Post-Review Changes

Suppose a reviewer asks to add a `quantity = null` testcase and update the error response. Perform:

1. Update the scope of changes and before/after behavior.
2. Add the test scenario to run and update results for the new commit.
3. Clarify whether changing the response affects backward compatibility.
4. Mark the comment as addressed and ask the reviewer to confirm the point.
5. Re-verify merge checks after the new push if using a live Bitbucket environment.

### Acceptance Criteria

| Criterion | Meets Standard When |
| --- | --- |
| **Title** | Specific, accurate to goal, contains no sensitive data. |
| **WHY** | Reviewers understand the current problem and value of the change. |
| **WHAT** | Distinguishes modified code/tests/docs and out-of-scope items; matches diff. |
| **Evidence** | Includes commands/scenarios, honest results, CI/SHA links when available. |
| **Risks** | Mentions API, data, CI/CD/deployment if relevant; makes no unsupported rollback promises. |
| **Reviewability** | Readers know which files, tests, and design questions to inspect. |
| **Updates** | After feedback, description is updated alongside diff and check statuses. |

## 14. Self-Check Questions

**1. What information is missing from the title `Fix bug`?**  
It lacks the affected component and fixed behavior. A title like `fix(checkout): block negative cart quantities` indicates both scope and outcome.

**2. If a PR has a complete ticket link, does it still need a purpose description?**  
Yes. A brief purpose in the PR helps reviewers understand immediately and preserves context if the ticket changes or readers lack ticket access.

**3. Why should "out of scope" be documented?**  
So reviewers distinguish intentional omissions from oversights, preventing unbounded scope creep in a single PR.

**4. Is "`npm test` PASS" sufficient evidence?**  
Not necessarily. Specify environment, actual results, test suite, and link to the current commit; include integration/manual checks if the change requires them.

**5. Does a green pipeline guarantee all behavior is correct?**  
No. It shows the steps configured in that pipeline run succeeded. The tests/scans may not cover risks outside that check suite.

**6. After the author pushes additional commits, should the testing section be updated?**  
Yes. Tests and CI links must correspond to the latest PR revision; reviewers need to know which changes were verified.

**7. Does a PR description replace branch restrictions or merge checks?**  
No. It is information aiding review; push/merge permissions and mandatory conditions are enforced by Bitbucket and team policies.

**8. Why must source and destination of a PR be verified?**  
Because PRs can originate from another branch or fork; picking the wrong merge target can corrupt integration lines and release workflows.

**9. What evidence should a CI/CD PR include?**  
Modified configs/triggers, actual jobs/runs, check statuses, commit SHA, secret permission risks, runners, and deployment impact.

**10. If integration tests were not run because staging is unavailable, what should be written?**  
Explicitly state not run, the reason, unverified areas, and remediation plan; never mark pass or ask to bypass policy.

**11. Why is "revert PR" insufficient for every migration?**  
Because reverting code does not automatically restore altered or deleted data; separate migration/recovery procedures are needed.

**12. If a PR description gets too long, what should you do?**  
Keep purpose, scope, and checks easy to scan; place deep design details in access-controlled links/appendices while highlighting what reviewers need to evaluate.

## Summary

A well-reviewable pull request needs a **title stating a specific change** and a **description clearly answering purpose, scope, and verification evidence**. Purpose explains why the change is needed; scope defines what was edited and intentionally left untouched; evidence records how it was tested, actual results, environment, and related commits. For risky changes, add backward compatibility, CI/CD, webhook, runner, deployment, and incident handling plans. When a PR is updated after feedback, the author must also update the description and check statuses. This habit helps teams use Bitbucket for controlled reviewing, merging, and releasing rather than merely moving commits between branches.
