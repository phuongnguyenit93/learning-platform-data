# Configuring Code Owners Using Bitbucket Cloud Syntax

> **Module:** `COLLABORATION_BITBUCKET` — learning software collaboration on Bitbucket across workspaces, Git repositories, permissions, branches, pull requests, and code reviews; combining merge checks, Bitbucket Pipelines, webhooks, runners, and security to manage code changes and team releases.  
> **Chapter:** Code Review  
> **Scope:** Bitbucket Cloud's **built-in Code owners** feature, not an Atlassian Marketplace Code Owners app or GitHub/GitLab CODEOWNERS syntax. Examples use hypothetical workspace `acme-engineering` and repository `checkout-api`.

## Learning Objectives

After this lesson, you will be able to:

1. Describe how Code owners suggest reviewers based on **modified file paths** in a pull request (PR).
2. Place the `.bitbucket/CODEOWNERS` file in the exact location and write owner rules using Bitbucket Cloud syntax.
3. Use email addresses, `@username`, workspace groups, and custom `@teams/...` groups.
4. Explain the **last matching line takes precedence** rule and how results combine when a PR edits multiple files.
5. Configure reviewer selection strategies `random`, `least_busy`, `all`, and `.bitbucket/teams.yaml`.
6. Verify CODEOWNERS on a new PR, distinguish automatic reviewer assignment from approval/merge checks, and troubleshoot missing reviewer assignments.

## 1. What Problem Do Code Owners Solve?

A real repository may hold frontend, backend, infrastructure, API schemas, and deployment configs. A developer editing payment-related files may not know who understands retries, idempotency, or provider contracts. When reviewers are chosen manually, PRs easily miss domain experts.

**Code owners** are configuration-as-code stored in the repository: each rule maps **a path pattern** to **one or more individuals/groups**. When a PR is opened, Bitbucket Cloud matches modified files against these rules to suggest and add appropriate reviewers.

```mermaid
flowchart LR
    PR["Create pull request"] --> DIFF["Changed file list"]
    TARGET["CODEOWNERS from destination branch"] --> MATCH["Match paths"]
    DIFF --> MATCH
    MATCH --> OWN["Select owners per rule"]
    OWN --> REVIEW["Reviewers suggested/added"]
    REVIEW --> DISCUSS["Review, comments, tasks, approve"]
    DISCUSS --> CHECK["Merge checks + CI + branch restrictions"]
    CHECK --> RESULT["Merge when policy is satisfied"]
```

For example, changes to `src/payments/gateway.ts` should be inspected by the payments team, while `infra/terraform/main.tf` should invite infrastructure owners. Automatic reviewer selection **does not replace** repository permissions, testing, branch protection, or merge governance.

### Distinguishing Related Mechanisms

| Mechanism | Purpose | Key point |
| --- | --- | --- |
| **Code owners** | Automatically suggest reviewers by changed file/path | Configured via `.bitbucket/CODEOWNERS` and optional `teams.yaml` |
| **Default reviewers** | Add default reviewers to every PR within configured scope | Default reviewers are **additive** alongside Code owners |
| **Repository/project permissions** | Govern who can read/write/administer code | Being listed in CODEOWNERS does not grant permissions |
| **Branch restrictions** | Restrict push/merge/branch deletion per policy | Cannot be replaced by a CODEOWNERS line |
| **Merge checks** | Check approvals, tasks, builds, or other conditions before merge | Must be configured separately and enforcement verified per plan |
| **Pipelines/runners** | Run builds/tests/deploys | Passing build does not mean owners approved |

References: [Atlassian — Set up and use code owners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-code-owners/) and [Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/).

## 2. File Location and Configuration Evaluation Rules

Bitbucket Cloud looks for configuration at the **exact** paths:

```text
checkout-api/
├── .bitbucket/
│   ├── CODEOWNERS
│   └── teams.yaml        # Optional if using @teams
├── src/
│   ├── payments/
│   └── catalog/
├── infra/
├── docs/
├── tests/
└── README.md
```

- Directory name: `.bitbucket`, located at the **repository root**.
- Filename: `CODEOWNERS`, uppercase; do not place in `.github/CODEOWNERS`, `docs/CODEOWNERS`, or `CODEOWNERS.md`.
- If using repository-defined teams, `teams.yaml` lives in the **same `.bitbucket` directory**.
- Both files are repository assets that can be reviewed, committed, and versioned with Git.

**Most importantly: Bitbucket reads CODEOWNERS and teams.yaml from the PR's *destination* branch.** If a PR targets `main`, the rules evaluated are those already on `main`, **not** edits only just added on the source branch. The very first PR introducing CODEOWNERS to `main` cannot yet use those new rules to pick reviewers; invite appropriate reviewers manually, merge safely, and then test with a **new PR**. <https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-code-owners/>

### Before You Start

1. Confirm the repository, typical destination branches, and owners for each code area.
2. Ensure permission to create branches and PRs; changes to configuration files must be reviewed like any other change.
3. Verify each reviewer's Bitbucket identity via email/username and confirm they have read access to the repository.
4. If using **workspace groups**, confirm the groups exist in the right workspace.
5. If using **@teams**, you can define groups inside `teams.yaml` without creating workspace groups.
6. Keep clear that Code owners handles **reviewer selection**, whereas required approvals are enforced via review workflows/merge checks.

## 3. Basic CODEOWNERS Syntax

Each non-comment line has the format:

```text
<path-pattern> <owner-1> [<owner-2> ...] [# comment]
```

Example:

```text
# Default owner for files not overridden by rules below
* lead@example.com

# Reviewer for TypeScript files
*.ts @backend-maintainer

# Sensitive file with two owners
/infra/terraform/main.tf sre@example.com sec@example.com
```

### 3.1. Comments

- Lines starting with `#` are comments.
- Comments can also appear at the **end of a line** to document a rule.
- Do not use `\#` to escape a pattern starting with `#` as in some `.gitignore` files: **Bitbucket Cloud CODEOWNERS does not support this escape syntax**.

```text
# This is a comment
*.md doc-owner@example.com # Documentation reviewer
```

### 3.2. Path Patterns

Patterns follow **most** `.gitignore` syntax, **not all**. The following are **not supported** in Bitbucket Cloud CODEOWNERS:

- Negation patterns starting with `!`, e.g. `!docs/generated/*`.
- Character ranges using `[ ]`, e.g. `file[0-9].ts`.
- Escaping a leading `#` with `\#` to treat it as part of a filename.

Recommended standard patterns:

| Pattern | Practical interpretation |
| --- | --- |
| `*` | Catch-all owner rule; typically placed at the **top of the file** as a fallback |
| `*.md` | Markdown files matching the pattern |
| `*.tf` | Terraform files matching the pattern |
| `/src/payments/` | Root `src/payments` directory and contents inside |
| `/docs/` | Root docs directory |
| `/infra/terraform/main.tf` | Specific file |
| `/.bitbucket/CODEOWNERS` | The code owners config itself |
| `/.bitbucket/teams.yaml` | The code owners teams file |

For complex patterns (e.g., deep nested directories or special characters), never assume every `.gitignore` rule works in CODEOWNERS. **Open a test PR** touching that exact path and confirm which reviewers are selected.

### 3.3. Valid Owners

Bitbucket Cloud accepts four reference forms:

| Form | Example | Notes |
| --- | --- | --- |
| **Email** | `alice@example.com` | Email identifying the reviewer's account |
| **Bitbucket username** | `@alice-dev` | Prefix username with a **single** `@` |
| **Workspace group** | `@acme-engineering/backend-reviewers` | `@<workspace-slug>/<group-slug>`; do not use arbitrary display names |
| **Repository team** | `@teams/payment` | Must define team `payment` in `.bitbucket/teams.yaml` |

A rule can list **multiple owners separated by spaces**. **Do not wrap a single rule's owners onto the next line**, as every new line is parsed as a separate rule. Never use GitHub-style `@org/team` unless it matches an actual Bitbucket Cloud workspace slug and group slug.

Valid example:

```text
/src/payments/ pay-owner@example.com @acme-engineering/payment-reviewers:least_busy(2)
```

This line specifies one individual and one group using a strategy picking the 2 members with the fewest active PR reviews. Selected users must be valid accounts with repository access, otherwise they cannot perform the review.

## 4. Precedence Rule: Last Match Wins

**Rule order matters.** For **a single changed file**, if multiple patterns match, the **last matching rule** wins; owners from earlier matching rules are **not automatically accumulated for that file**.

Example:

```text
* general@example.com
*.ts @acme-engineering/backend-reviewers:random(1)
/src/payments/ @acme-engineering/payment-reviewers:least_busy(2)
/src/payments/gateway.ts security-owner@example.com
```

Expected results:

| Changed file | Last matching rule | Who is selected by CODEOWNERS? |
| --- | --- | --- |
| `README.md` | `*` | `general@example.com` |
| `src/catalog/service.ts` | `*.ts` | 1 random person from backend reviewers |
| `src/payments/timeout.ts` | `/src/payments/` | 2 people with fewest open reviews from payment reviewers |
| `src/payments/gateway.ts` | `/src/payments/gateway.ts` | `security-owner@example.com` |
| `infra/deploy.yml` | `*` | `general@example.com` |

**Common trap:** since `gateway.ts` also matches `*.ts` and `/src/payments/`, learners might assume backend, payment, and security all become owners. Incorrect: the **last rule** for that file wins. If you need both payment and security to review it, list **both** owners on that **same final rule**:

```text
/src/payments/gateway.ts security-owner@example.com @acme-engineering/payment-reviewers:all
```

### When a PR Modifies Multiple Files

Bitbucket evaluates **each changed file** and aggregates reviewers from the winning rules across those files. For instance, a PR modifying both `README.md` and `src/payments/timeout.ts` yields the fallback `*` reviewer for README plus payment group reviewers for the timeout file. It does not pick only one last rule for the **entire PR**.

```mermaid
flowchart TB
    PR["PR edits 3 files"] --> F1["README.md"]
    PR --> F2["src/catalog/service.ts"]
    PR --> F3["src/payments/timeout.ts"]
    F1 --> R1["Fallback: general"]
    F2 --> R2["Backend reviewers"]
    F3 --> R3["Payment reviewers"]
    R1 --> ALL["Combined reviewers for PR"]
    R2 --> ALL
    R3 --> ALL
```

The `*` fallback rule prevents files from having no owner, but never place it at the bottom of the file or it will override every specialized rule above it. If you want a reviewer to **always appear on every PR** alongside specialized owners, use repository **Default reviewers** or include them in each relevant rule instead of expecting `*` to always accumulate.

## 5. Complete Example for a Multi-Component Repository

Suppose `checkout-api` contains payment backend, catalog, IaC, and documentation under workspace `acme-engineering`, with workspace groups:

- `backend-reviewers`
- `payment-reviewers`
- `platform-reviewers`
- `security-reviewers`

`.bitbucket/CODEOWNERS` configuration:

```text
# .bitbucket/CODEOWNERS — Bitbucket Cloud native Code owners

# Fallback for files without a specific rule
* general-reviewer@example.com

# Documentation
*.md @teams/docs:random(1)

# General backend code
*.ts @acme-engineering/backend-reviewers:least_busy(2)

# Sensitive payments area; overrides the *.ts rule above
/src/payments/ @acme-engineering/payment-reviewers:least_busy(2)

# Gateway contract changes require both payment and security teams
/src/payments/gateway.ts @acme-engineering/payment-reviewers:random(1) @acme-engineering/security-reviewers:all

# IaC and pipeline
*.tf @acme-engineering/platform-reviewers:least_busy(2)
/bitbucket-pipelines.yml @acme-engineering/platform-reviewers:all

# Reviewer config changes must be reviewed by governance/security
/.bitbucket/CODEOWNERS @acme-engineering/security-reviewers:all
/.bitbucket/teams.yaml @acme-engineering/security-reviewers:all
```

**This is a sample configuration**, not pre-existing accounts or groups. In real usage, replace `acme-engineering`, group names, and emails with verified identities. If a repo has no TypeScript, Terraform, or pipeline files, keep only rules relevant to the actual codebase.

### Points to Verify

1. The rule for `src/payments/gateway.ts` appears **after** `*.ts` and `/src/payments/`, so it takes precedence.
2. `*.md` assigns docs reviewers to Markdown files without keeping the fallback reviewer on every Markdown-only PR.
3. The final rules for `.bitbucket/CODEOWNERS` and `teams.yaml` ensure security reviews changes to owner configs.
4. Keeping CODEOWNERS under version control does not prevent authorized writers from modifying it. To protect policy changes, combine **branch restrictions**, **merge checks**, proper reviewers, and additional risk-based controls.
5. If `payment-reviewers` or `security-reviewers` lacks members with sufficient permissions, reviewer assignment can fail expectations. Always verify when opening PRs.

## 6. Selecting Reviewers from Workspace Groups

When using `@workspace-slug/group-slug`, CODEOWNERS can control **how members are picked** from the group via a strategy suffix.

| Syntax | Meaning |
| --- | --- |
| `@acme-engineering/backend-reviewers` | Default: randomly pick 1 person |
| `@acme-engineering/backend-reviewers:random` | Randomly pick 1 person |
| `@acme-engineering/backend-reviewers:random(2)` | Randomly pick 2 people |
| `@acme-engineering/backend-reviewers:least_busy` | Pick 1 person with fewest open PR reviews |
| `@acme-engineering/backend-reviewers:least_busy(3)` | Pick 3 people with fewest open PR reviews |
| `@acme-engineering/backend-reviewers:all` | Pick all eligible members of the group |

**Three strategies:**

- **`random(N)`**: picks N people randomly from the group; helpful when reviewers share equivalent expertise and can rotate.
- **`least_busy(N)`**: prioritizes the N members assigned to the fewest open PRs according to system counts; this metric does not measure task complexity or time off.
- **`all`**: invites every group member; useful for tiny groups or sensitive configurations, though noisy for large groups.

If `(N)` is omitted on `random` or `least_busy`, the default is **1**. Do not pass `(N)` to `all`. Selection strategies **do not guarantee** selected members will approve, nor does `least_busy` guarantee picking the most qualified expert for a specific change.

### Workspace Groups and Permissions

- Being named in CODEOWNERS **does not grant Read/Write/Admin**.
- Grant group membership and appropriate repository/project access **before** expecting them to review.
- Users authorized to edit CODEOWNERS may not have permission to manage workspace groups; to control reviewer groups right inside the repo, use `teams.yaml`.
- When staff switch teams or leave, update group memberships, then audit owner rules and new PRs to prevent stale accounts.
- For private repositories holding sensitive code, check security requirements before adding external accounts to reviewer groups.

## 7. Defining Custom Teams in .bitbucket/teams.yaml

Bitbucket Cloud lets you declare **reviewer teams inside the repository itself** using `.bitbucket/teams.yaml`, next to CODEOWNERS. This is especially useful when repo maintainers cannot create or manage workspace groups.

Example:

```yaml
# .bitbucket/teams.yaml
docs:
  contributors:
    - "@alice-docs"
    - "bob@example.com"
  reviews:
    strategy: random
    select: 1

payments:
  contributors:
    - "@pay-a"
    - "@pay-b"
    - "pay-c@example.com"
  reviews:
    strategy: least_busy
    select: 2

security:
  contributors:
    - "@security-a"
    - "security-b@example.com"
  reviews:
    strategy: all
```

**YAML syntax notes:**

- Each top-level key is a **team name**, e.g. `docs`, `payments`, `security`.
- `contributors` lists accounts via email or Bitbucket username.
- Usernames starting with `@` must be **quoted in YAML**, e.g. `"@pay-a"`, for safe, valid syntax.
- `reviews.strategy` is `random`, `least_busy`, or `all`.
- `reviews.select` sets the number of reviewers picked for `random` or `least_busy`; omit `select` for `all`.
- Reference teams in CODEOWNERS via `@teams/<team-name>`.

Corresponding CODEOWNERS example:

```text
* @teams/docs
/src/payments/ @teams/payments
/src/payments/gateway.ts @teams/payments:all @teams/security:all
```

The `/src/payments/` rule uses `payments`'s defaults from `teams.yaml`: selecting **2** `least_busy` reviewers. In the gateway rule, `:all` **overrides** the `least_busy` strategy defined in `teams.yaml`. The strategy written in CODEOWNERS **takes precedence over** the team's default config.

**Do not confuse `@teams/payments` with workspace group `@acme-engineering/payment-reviewers`.** The first is defined in a repository file; the second is managed at the workspace level. Changes to `teams.yaml` must go through PRs like any other change; reviewers of config edits should check that unauthorized users are not added or controls weakened on sensitive paths.

## 8. Creating, Committing, and Activating the Configuration

Practice on a **practice repository** where you have edit access and permission to open PRs. Suppose the target branch is `main`.

### Step 1 — Create a Configuration Branch

```bash
git clone <actual-clone-URL-from-Bitbucket>
cd checkout-api
git fetch origin
git switch main
git pull --ff-only origin main

git switch -c chore/REV-101-codeowners
mkdir -p .bitbucket
```

The `git clone` command is illustrative: replace the placeholder with the real URL. `mkdir -p` works in Unix/Git Bash; in PowerShell use `New-Item -ItemType Directory -Force .bitbucket`. Do not overwrite existing configuration; if the repo already has `CODEOWNERS` or `teams.yaml`, read and edit them via PR per team policy.

### Step 2 — Create the CODEOWNERS File

Create `.bitbucket/CODEOWNERS` with an editor, for example:

```text
* core-owner@example.com
/src/payments/ @acme-engineering/payment-reviewers:least_busy(2)
/docs/ @teams/docs:random(1)
/.bitbucket/CODEOWNERS @acme-engineering/security-reviewers:all
/.bitbucket/teams.yaml @acme-engineering/security-reviewers:all
```

If using `@teams/docs`, create `.bitbucket/teams.yaml` per Section 7. Confirm groups and usernames exist with repo access; never commit configs containing customer emails or external accounts just for testing.

### Step 3 — Verify Files Before Committing

```bash
git status --short
git diff --check
git add .bitbucket/CODEOWNERS .bitbucket/teams.yaml
git diff --cached --stat
git diff --cached
git commit -m "chore: define path-based code reviewers"
git push -u origin chore/REV-101-codeowners
```

Include `...teams.yaml` in `git add` only if that file exists; if you do not use custom teams, omit that path. Inspect the full diff, pattern ordering, and reviewer identities. Never include scripts, tokens, or unnecessary personal info in the configuration.

### Step 4 — Open the Configuration PR to main

In Bitbucket Cloud:

1. Open repository → **Pull requests → Create pull request**.
2. Source: `chore/REV-101-codeowners`; destination: `main`.
3. Describe path coverage, new owners, selection strategies, and how to roll back the config.
4. **Select reviewers manually** (e.g. maintainer/security owner) for this initial PR; `main` does not yet have the new CODEOWNERS version so new rules will not auto-assign yet.
5. Run CI if configured and ensure merge checks and reviews pass.
6. Merge into `main` when permitted, verifying the files appear at `main:.bitbucket/CODEOWNERS` and `main:.bitbucket/teams.yaml`.

### Step 5 — Open a New PR to Verify the Feature

Create a **new PR after the configuration is on the destination branch**, e.g. editing `src/payments/timeout.ts` or `docs/guide.md`. When opening the PR, verify the expected reviewers are suggested/selected per the owner rules.

**Do not push extra commits into the bootstrap PR to "test" the new CODEOWNERS**, because the config is still not on the destination branch. If a PR was opened before the owner file was updated, the cleanest verification is opening a **new PR** once the config sits on the destination branch.

## 9. Testing Matching Rules with a Verification Matrix

Once CODEOWNERS is merged into `main`, use a practice repo to open small PRs modifying specific files. No production edits or secrets are needed; docs or test code files work fine.

| Test scenario | Change in PR | Expected reviewers | What to verify |
| --- | --- | --- | --- |
| Fallback | `README.md` with no Markdown override | Default owner from `*` rule | PR picks general owner |
| Path-specific | `src/payments/timeout.ts` | Payment team per specified strategy | Count, identities, repo permissions |
| File override | `src/payments/gateway.ts` | Owners on final gateway rule | Does not auto-add owners from earlier `*.ts` rule |
| Mixed | `docs/guide.md` and `src/payments/timeout.ts` | Union of reviewers from both winning rules | No domain group omitted |
| Editing CODEOWNERS | `.bitbucket/CODEOWNERS` | Security/config reviewers from **config on main** | Does not evaluate the source branch's draft edit |
| Adding team | `.bitbucket/teams.yaml` | Config owners specified on main | Reviewers inspect new memberships |
| Target other than main | PR to `release/1.x` | Rules from `release/1.x` | Does not automatically use `main` rules |

**Testing note:** `random` can pick different people across PRs, so verify picked users belong to the expected group and match the expected count. If default reviewers are also configured, they appear **alongside** CODEOWNERS reviewers; do not mistake that for a bug of "too many" reviewers.

### Rule Comparison Table as Test Cases

Suppose you have:

```text
* general@example.com
*.ts @teams/backend
/src/payments/ @teams/payments
/src/payments/gateway.ts @teams/payments:all security@example.com
```

| File | Winning rule |
| --- | --- |
| `README.md` | `*` |
| `src/catalog/item.ts` | `*.ts` |
| `src/payments/service.ts` | `/src/payments/` |
| `src/payments/gateway.ts` | `/src/payments/gateway.ts` |

If results differ from expectations, check the CODEOWNERS file on the **destination branch**, rule order, exact paths, and referenced accounts/groups before assuming a parser bug.

## 10. Do Code Owners Require Approval?

**Not by default.** The core purpose of CODEOWNERS in Bitbucket Cloud is **automatically picking/adding appropriate reviewers** when creating a PR. Being listed in CODEOWNERS **does not mean**:

- That user has approved.
- That user holds Write or Admin permissions.
- The branch is automatically protected.
- The PR will be blocked unless that specific code owner approves.
- Builds/tests will run or pass automatically.
- Changes are safe for production deployment.

Per Atlassian documentation, **Default reviewers and Code owners are two additive reviewer sources**. **Merge checks** must be configured separately to control approval counts, builds, tasks, and supported conditions; **mandatory enforcement** of checks depends on plan and settings. Never claim Code owners automatically enforces "every sensitive file must be approved by that exact owner" unless an explicit enforcement mechanism is in place.

### Example Complete Review Policy

| Component | Configuration | Value |
| --- | --- | --- |
| CODEOWNERS | `/src/payments/ @acme-engineering/payment-reviewers:least_busy(2)` | PRs touching payment files invite right experts |
| Default reviewers | Repository settings → Default reviewers | Shared maintainers appear on all PRs |
| Branch restrictions | Protect `main`, block direct pushes | Changes flow through PRs |
| Merge checks | Require reviews, resolved tasks, and CI per plan capability | Merge only when supported checks pass |
| Pipelines | Tests/builds on PRs and latest commit | Proves changes pass automated technical checks |
| Operations | Release process, secret management, webhook/runner permissions | Does not equate merge with deployment |

If legal or security compliance mandates **specific owners** approve specific files, evaluate whether **built-in merge checks** satisfy that requirement; if not, design an approved **custom merge check/app** or governed review process. Never infer enforcement from an auto-populated reviewer field.

## 11. Safely Managing CODEOWNERS Changes

CODEOWNERS determines who gets invited to review future changes; therefore it is **source governance configuration**, not merely an informational doc.

### Maintenance Rules

1. Designate **governance owners** for `.bitbucket/CODEOWNERS` and `teams.yaml`.
2. Assign clear specialist reviewers for infrastructure, security, auth, payments, deployment, and CI/CD files.
3. Place fallback `*` at the top and more specific rules further down.
4. Avoid overly broad workspace groups with `:all` that ping dozens of people per PR.
5. Audit group memberships and identities during onboarding/offboarding; remove stale emails or unprivileged accounts.
6. Never use CODEOWNERS to share tokens, credentials, production secrets, or unauthorized external emails.
7. Have maintainers and accountable teams review config edits; protect the target branch with proper permissions and merge checks.
8. When refactoring directories, moving modules, or renaming files, update rules and add matching verification tests.
9. On long-lived maintenance branches like `release/1.x`, check the CODEOWNERS file **present on that exact target branch**.
10. Keep the goal clear: invite the right experts and reduce misrouted reviews without removing author or QA accountability.

### Sample Update Workflow

```mermaid
flowchart LR
    CHANGE["Module scope or staff changes"] --> INVENTORY["Audit paths/groups/owners"]
    INVENTORY --> EDIT["Edit CODEOWNERS / teams.yaml on branch"]
    EDIT --> REVIEW["Config PR with manual specialist reviewers"]
    REVIEW --> MERGE["Merge to destination branch"]
    MERGE --> VERIFY["New PR tests relevant paths"]
    VERIFY --> DOC["Update docs and owner records"]
```

When someone leaves, revoke account/group permissions through your identity workflow **independently** of updating CODEOWNERS; editing CODEOWNERS alone does not disable accounts or access tokens.

## 12. Common Errors and Fixes

| Symptom | Likely cause | How to inspect and fix |
| --- | --- | --- |
| New PR adds no reviewers | Missing `.bitbucket/CODEOWNERS` on **destination branch** | Open file on target branch; merge config, then open a new PR |
| File named `.github/CODEOWNERS` | Using another platform's path | Move to `.bitbucket/CODEOWNERS` via PR |
| Rule looks right, yet general owner appears instead of specialist | `*` rule placed at the bottom | Move fallback to top and specific rules to bottom |
| Expected both first and last matching rules for **one file** to add owners | Misunderstood precedence | List all needed owners on the single winning rule |
| PR edits multiple files, yet only one group is invited | Unmatched file/path or invalid identity | Check each file and its last-match rule; verify groups |
| `!docs/generated/*` does not work | Negation `!` is unsupported | Restructure rules with explicit scopes and test via PR |
| `file[0-9].ts` does not work | Character ranges `[ ]` are unsupported | Use supported patterns or explicit rules |
| `@payment-reviewers` not recognized as workspace group | Missing workspace slug | Use `@acme-engineering/payment-reviewers` with exact slugs |
| `@teams/payments` selects nobody | Undefined team, malformed `teams.yaml`, or missing permissions | Inspect `.bitbucket/teams.yaml` on target branch, syntax, and contributors |
| `teams.yaml` parsing error | Unquoted `@username` or wrong indentation | Quote `"@username"` as YAML string and check `contributors/reviews` nesting |
| Group has 20 members and PR adds 20 reviewers | Used `:all` on a large group | Switch to `least_busy(N)`/`random(N)` if appropriate |
| Just edited CODEOWNERS on feature branch, no effect yet | Config is read from destination | Merge reviewed config to destination, then create a **new** test PR |
| Default reviewers still appear | Default reviewers are **additive** with Code owners | Inspect default reviewers settings; do not treat as override |
| Owner added, yet cannot review | Account lacks repo access, is deactivated, or wrong identity | Check group membership, Read permission, and username/email |
| Code owners configured, yet PR merges without owner approval | Code owners is not a mandatory merge check by itself | Configure and verify appropriate merge checks/branch restrictions |
| Different reviewer picked than last time | `random` or `least_busy` varies dynamically | Confirm picked user belongs to the right group rather than hardcoding one name |

## 13. Hands-on Exercise: Routing Reviewers by Code Area

**Context:** Commerce team uses repository `checkout-api` in workspace `acme-engineering`. The codebase has four areas:

- `src/payments/`: payment gateway, timeouts, retries.
- `src/catalog/`: product lookup.
- `infra/`: Terraform and Bitbucket Pipelines.
- `docs/`: technical documentation.

Desired reviewers: backend maintainer for general TypeScript, payment team for payment logic, platform team for Terraform and pipelines, security team for the sensitive gateway and ownership config files.

### Tasks

1. Specify the standard location of CODEOWNERS in Bitbucket Cloud.
2. Write at least 6 rules: fallback, Markdown, TypeScript, payment, sensitive gateway, Terraform, and CODEOWNERS/teams.yaml.
3. Use at least one email, one `@username`, one workspace group, and one `@teams/name`.
4. Create `teams.yaml` with `docs` and `payments` groups using different strategies.
5. Explain **why rule ordering matters** for `src/payments/gateway.ts`.
6. Open a bootstrap PR, confirming reviewers according to config **currently on the destination branch**.
7. After merging, open a **new** PR touching only `src/payments/timeout.ts`; verify selected reviewers.
8. Open a second PR editing both `docs/guide.md` and `infra/main.tf`; verify reviewers come from **both winning rules**.
9. Predict what happens if the `*` fallback rule is moved to the bottom on a practice branch, then restore it before merging.
10. Explain why CODEOWNERS alone is insufficient to enforce that the exact owner approves before merging.

### Reference Solution

Example `.bitbucket/CODEOWNERS`:

```text
* general@example.com
*.md @teams/docs:random(1)
*.ts @backend-maintainer
/src/payments/ @teams/payments:least_busy(2)
/src/payments/gateway.ts @teams/payments:all security@example.com
*.tf @acme-engineering/platform-reviewers:random(2)
/bitbucket-pipelines.yml @acme-engineering/platform-reviewers:all
/.bitbucket/CODEOWNERS @acme-engineering/security-reviewers:all
/.bitbucket/teams.yaml @acme-engineering/security-reviewers:all
```

Example `.bitbucket/teams.yaml`:

```yaml
docs:
  contributors:
    - "@docs-a"
    - "docs-b@example.com"
  reviews:
    strategy: random
    select: 1

payments:
  contributors:
    - "@payment-a"
    - "@payment-b"
    - "payment-c@example.com"
  reviews:
    strategy: least_busy
    select: 2
```

For `src/payments/gateway.ts`, the specific rule near the bottom assigns **the whole payments team and security@example.com**, without automatically adding `@backend-maintainer`. For a PR modifying `docs/guide.md` and `infra/main.tf`, Bitbucket evaluates each file and combines reviewers from both winning rules. Final results depend on valid accounts/groups and their repository permissions.

### Passing Criteria

| Criterion | Required evidence |
| --- | --- |
| Right file location | `.bitbucket/CODEOWNERS` present on the destination branch |
| Valid syntax | Each rule has pattern and owners on one line; no `!` or `[ ]` |
| Right order | Fallback first, specific rules later; demonstrated with gateway |
| Valid identities | Valid email, username, workspace group, and team references |
| Valid teams.yaml | `contributors` and `reviews` properly structured, usernames quoted |
| Understands strategies | Explains `random(N)`, `least_busy(N)`, and `all` |
| Proper testing | Opens a new PR after config resides on destination |
| Distinguishes protection | Points out merge checks/branch restrictions differ from Code owners |

### Self-Check Questions

1. Why is a `CODEOWNERS` file placed at the repo root or in `.github` not used as Bitbucket Cloud's built-in config?
2. If `*` is placed after `*.ts`, what happens to TypeScript files?
3. How do you make the **same winning rule** invite both payment and security owners?
4. Why can a PR modifying two different files add reviewers from two different rules?
5. How does `@acme-engineering/payments` differ from `@teams/payments`?
6. When `@workspace/group` omits a strategy, how many people does Bitbucket select and how?
7. In `teams.yaml`, why must `"@alice"` be quoted?
8. If a team has `reviews.strategy: least_busy` and `select: 2`, what effect does appending `:all` in CODEOWNERS have?
9. Why does a PR that only adds CODEOWNERS on the source branch not automatically apply the new rules to assign reviewers?
10. Does CODEOWNERS grant Read/Write access to listed individuals?
11. Why can Default reviewers and Code owners both add reviewers to the same PR?
12. Why are branch restrictions and merge checks still needed even when CODEOWNERS works?

## 14. Official References

- [Atlassian — Set up and use code owners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-code-owners/): `.bitbucket/CODEOWNERS` path, path/owner syntax, rule precedence, selection strategies, `teams.yaml`, and evaluation from destination branch.
- [Atlassian — Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/): reviewer workflow, approvals, and how Default reviewers add alongside Code owners.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): default reviewer settings and merge conditions.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): approvals, builds, tasks, and merge check enforcement scope.
- [Atlassian — Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/): managing workspace groups and members.
- [Atlassian — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/): required repository permissions to participate in reviews.
- [Atlassian Blog — Automatically assign code owners as pull request reviewers](https://www.atlassian.com/blog/bitbucket/code-owners): official examples of built-in Code owners in Bitbucket Cloud.

> **Key takeaway:** In Bitbucket Cloud, place `.bitbucket/CODEOWNERS` at the repository root; declare `pattern owner...` with **last matching line taking precedence**, and use `@workspace/group` or `@teams/team` to distribute reviews. Configuration is always read from the **PR's destination branch**. Code owners helps invite the right reviewers, while **permissions, approvals, merge checks, CI/CD, and security** must still be managed separately.
