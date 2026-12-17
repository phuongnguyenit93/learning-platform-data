# Applying Least Privilege and Separation of Duties Across Administration, Review, and Deployment

> **Module:** `COLLABORATION_BITBUCKET` — organizing development collaboration on Bitbucket via workspaces, Git repositories, permissions, branches, pull requests, and code reviews; using merge checks, Bitbucket Pipelines, webhooks, runners, and security measures to manage code changes and team releases.  
> **Chapter:** Security  
> **Scope:** **Bitbucket Cloud**, including workspaces, projects, repositories, pull requests, Pipelines, and deployment environments. Do not copy **Bitbucket Data Center** permissions or merge checks verbatim. Usernames, groups, repositories, environments, organizations, and commands in this lesson are **illustrative** and do not modify real systems.  
> **Reference date:** December 2026. Certain enforcement features, deployment permissions, access controls, and account structures depend on **Bitbucket Cloud Premium**, Atlassian Guard, or workspace type; verify your actual plan and UI before designing policies.

## Learning Objectives

By the end of this lesson, learners will be able to:

1. Explain **least privilege**, **need-to-know**, **separation of duties (SoD)**, **four-eyes review**, and the **fail closed** principle in source code collaboration.
2. Recognize **Workspace**, **Project**, **Repository**, **Branch**, **Pull request**, **Pipeline**, and **Deployment environment** as **distinct**, potentially overlapping permission scopes.
3. Distinguish repository **Read / Write / Admin** from project **Read / Write / Create / Admin**, as well as workspace permissions and group permissions.
4. Design a role matrix covering Developer, Reviewer, Repository Admin, Release Approver, Deployer, Security Auditor, and CI Bot; never grant Admin solely to review or deploy.
5. Configure **groups instead of individual permissions**, restrict inherited permissions from projects/workspaces, and avoid granting Write by default on every new repo.
6. Use **branch restrictions** to separate direct **Write access** from **Merge via pull request**, preventing direct-push bypasses.
7. Combine approvals, default reviewers, unresolved tasks, build status on the **latest commit**, and **Premium merge-check enforcement** aligned with plan capabilities.
8. Use **deployment variables**, `deployment: staging/production`, **manual steps**, **Premium custom deployment permissions**, and cloud IAM to restrict who can deploy.
9. Choose minimal credentials: repository access tokens, scoped API tokens, **read-only SSH access keys**, OIDC, or dedicated integration identities; understand the difference between token scopes and human permissions.
10. Apply 2SV/MFA, IP allowlisting, audit logs, periodic access reviews, offboarding, and audited emergency break-glass procedures.
11. Detect and mitigate the risk of "one person editing code, self-approving, and self-deploying" through process and tooling.
12. Complete a controlled lab demonstrating both **allowed actions** and **denied actions** without needing real production tokens or environments.

## 1. What Do Least Privilege and Separation of Duties Solve?

In a DevOps team, a single change may pass through the following chain:

```mermaid
flowchart LR
  AUTHOR["Developer\nWrites code & opens PR"] --> REVIEW["Independent Reviewer\nReviews changes"]
  REVIEW --> CI["CI / security checks\nVerifies latest commit"]
  CI --> MERGE["Maintainer\nMerges per policy"]
  MERGE --> STAGE["Staging Deployer\nValidates"]
  STAGE --> APPROVAL{"Release approval\nEvidence present?"}
  APPROVAL -- "No" --> STOP["Do not release"]
  APPROVAL -- "Yes" --> PROD["Prod Deployer\nAuthorized deployment"]
  PROD --> AUDIT["Audit & monitoring"]
```

If the **same account** can edit source code, alter branch/merge rules, self-merge, modify the pipeline, change deployment secrets, and execute production deploys, risks include:

- Bypassing reviewers, build checks, or security findings undetected.
- Accidentally or intentionally using production tokens inside an untrusted PR.
- Modifying branch restrictions during release prep and restoring them afterward.
- Running a release from an untested or unapproved SHA.
- Administrators changing their own permissions or granting Admin to other accounts outside process.
- Inability to determine who **proposed**, **approved**, **executed**, and **reconciled** the change.

**Least privilege:** grant only the actions, resources, duration, and environments strictly required.  
**Separation of duties:** conflicting tasks must be divided across **independent roles/personnel or independent controls**.  
**Four-eyes:** sensitive changes require review by at least **two independent principals**, not two clicks by the same person.

### 1.1. Three Critical Boundaries

| Boundary | Practical Question | Controls |
| --- | --- | --- |
| **Administration** | Who can change permissions, branch rules, variables, integrations? | Workspace/project/repository admin, approval, audit |
| **Review** | Who confirms code/CI/security findings are ready to merge? | Reviewers, PR approvals, merge checks, branch restrictions |
| **Deployment** | Who pushes **which artifact/commit** to staging/prod? | Deployment environment, deploy permissions, cloud identity, release sign-off |

A **reviewer with Read access** can comment on and approve PRs without needing Admin. A **deployer** may need Write to trigger a pipeline, yet does not need Admin across all repositories or permission to edit branch settings. An **Admin** can alter policies, so even though technically allowed, using Admin privileges for daily development work is a risk that should be minimized.

### 1.2. Bitbucket Alone Does Not Provide Absolute Separation

Bitbucket provides technical control layers, but does not replace:

- External release approval workflows (where required by audit).
- Organizational identity and group governance.
- Cloud IAM and runtime permissions of deployed services.
- Host/runner security controls for self-hosted CI.
- Configuration change management and incident governance.

**Strong separation** typically combines technical controls (**permissions, restrictions, checks**) with process controls (**independent review, temporary elevation, logging, dual control**).

## 2. Map of Permission Scopes in Bitbucket Cloud

```mermaid
flowchart TD
  ORG["Atlassian organization\nOrg / identity governance"] --> WS["Bitbucket workspace\nMembers, groups, settings"]
  WS --> PROJECT["Bitbucket project\nProject permissions / restrictions"]
  PROJECT --> REPO["Repository\nRead / Write / Admin"]
  REPO --> BRANCH["Branch main / release/*\nWrite & PR-merge rules"]
  REPO --> PR["Pull requests\nReview & merge checks"]
  REPO --> PIPE["Pipelines\nScript, variables, tokens"]
  PIPE --> ENV["Deployment environments\nstaging / production"]
  ENV --> CLOUD["External deployment target\nCloud IAM / cluster / secrets"]
```

The diagram illustrates **governance layers**. A user may receive permissions directly on a repo, through a group, from a project, or via workspace settings. Permissions do not simply stack into one obvious label, so you must inspect **effective permissions** for the real account and scope.

### 2.1. Repository: Read, Write, Admin

Per [Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/):

| Repository Permission | Typical Capabilities | Do Not Infer |
| --- | --- | --- |
| **Read** | View/clone/fork code, read PRs and review per UI capabilities | Cannot push source code; does not automatically permit running production |
| **Write** | Contribute code, push to branches **permitted by branch rules** | Cannot edit all repository settings; cannot push directly to `main` if restricted |
| **Admin** | Manage settings, repository access, branch restrictions, default reviewers; can delete repo | Should not be granted as default access for developers/deployers |

In a **public** repository, being able to view public source differs from having permission to modify it. Separate **visibility** from **Write/Admin**. In a **private** repository, even Read grants access to potentially sensitive IP and metadata, so it must be granted on a need-to-know basis.

### 2.2. Projects Have a Create Permission

Project permissions in Bitbucket Cloud support **Read / Write / Create / Admin** per documentation. **Create** allows creating repositories within the project and can grant Admin on newly created repositories. This is frequently overlooked when assessing who can spin up new source locations or assign initial permissions.

| Project Permission | Risk/Scope to Review |
| --- | --- |
| Read | Can view the project and covered repos depending on config |
| Write | Can contribute code in covered repos where applied |
| **Create** | Can create repos and become admin of the new repo; not merely a "read" role |
| Admin | Administers project settings and project permissions, affecting multiple repositories |

Even with the table above, **individual repositories** still hold their own grants and branch rules. Never infer from a single screenshot of Project permissions that all repositories underneath share identical effective access.

### 2.3. Workspace Members and Groups

- Workspace admins hold broad influence over workspace configuration and member management.
- Groups allow assigning permissions in bulk rather than per individual.
- Default group/repository access can cause **new repositories to inherit permissions** for many members; verify before creating a repo.
- Workspaces created/managed through **Atlassian Administration** may have different UI/default groups than traditional workspaces.
- If a member belongs to multiple groups, **do not** assume removing one group removes all access; inspect every grant.

**Source notes:** [Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/), [Configure project permissions](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/).

## 3. Role-Based Least-Privilege Permission Matrix

The matrix below is a **design blueprint**, not built-in Bitbucket roles. Roles such as `Release Approver`, `Security Auditor`, and `Prod Deployer` are **organization-defined business roles** implemented via groups, repository permissions, branch restrictions, deployment permissions, and approval systems.

| Business Role | Repository | PR Review/Merge | Pipelines/Deploy | Admin & Secrets |
| --- | --- | --- | --- | --- |
| **Developer** | Write on relevant repo | Open PRs, peer review; cannot self-merge without checks | Build/test without prod secrets | No repo/workspace Admin |
| **Independent Reviewer** | Read or Write as needed | Review, approve/request changes; cannot bypass checks | Can view CI, no need for prod deploy | No Admin required |
| **Repository Maintainer** | Write; Admin only if truly administering | Merge to protected branch per rules & approvals | Build/release per policy, does not own prod cloud role | Admin tightly restricted |
| **Repo Admin** | Admin on specific assigned repo | Configure reviewers/branch restrictions; rule edits peer-approved | Manage CI settings per assignment | Not the "sole release signer" |
| **Workspace/Project Admin** | Manage groups/projects within scope | Does not need to be permanent reviewer on every PR | No default production credentials | Sensitive privilege; audit regularly |
| **Release Approver** | Read; Write only if required to trigger per policy | Confirm SHA, artifact, test results, changes | Approve via workflow/ticket/control gate | No Admin required |
| **Staging Deployer** | Write on repo hosting pipeline | Not the self-approver of their own PR | Allowed to deploy staging | Dedicated staging identity |
| **Production Deployer** | At least Write if running Pipelines deploy | Follows independent release decision | Listed in production environment allowlist (Premium) | Minimal prod token/role; cannot alter policy |
| **Security/Audit Reviewer** | Read within scope; may need audit visibility | Read findings, review exceptions | View redacted logs/reports | No permission to alter variables or source |
| **CI Bot / Integration** | Appropriately scoped repo token | Post build status/reports if needed; no default merge | Only assigned pipeline/action | Dedicated credential, expiry, never shared admin account |

### 3.1. Permission Combinations to Avoid on the Same Principal

- Someone who edits **branch restrictions/merge checks** can also **bypass** them without audit or approval.
- The PR code author also acts as the **sole independent approver**.
- Someone who creates/revokes **production cloud roles** is also the **sole deployer** without review.
- A bot holds `repository:admin` just to read source code or post commit statuses.
- A workspace runner executing untrusted PRs also holds network routes and tokens for production.
- Someone viewing security findings can also **delete/suppress any finding** without justification.

**Not all of these combinations are automatically blocked by Bitbucket.** Organizations can use policy and auditing to compensate in smaller teams with clear accountability.

### 3.2. Task-Driven Permission Rule

Before granting access, fill out:

```text
Task:
Specific resource: workspace / project / repository / environment
Required action: read / create / write / merge / deploy / manage
Scope: one repo, one project, one environment, or all?
Reason / ticket:
Approver:
Duration / expiry:
Account or token owner:
Evidence of effective access:
How to revoke:
```

If the request is "view PR results and leave comments," do not grant Admin. If the request is "deploy staging," do not grant production cloud Admin.

## 4. Designing Groups to Avoid Individual Grants

Suppose workspace `acme-engineering` has project `commerce` and two repos: `checkout-api` and `order-service`. The team can create:

| Suggested Group | Proposed Permissions | Notes |
| --- | --- | --- |
| `commerce-dev-checkout` | Repo `checkout-api` Write, `feature/*` branches | Does not inherit Write on `main` |
| `commerce-reviewers` | Read on reviewed repos | Reviewing does not require Admin |
| `commerce-maintainers` | Merge via PR on `main` per restrictions | Cannot disable checks unless Admin |
| `commerce-repo-admins` | Admin on selected repos | Small membership; changes reviewed/audited |
| `commerce-security-audit` | Read and view reports/logs per access rules | Do not grant Write just to view |
| `commerce-release-staging` | Write + staging deployment allowance | Dedicated staging credentials |
| `commerce-release-prod` | Write + production deployment allowance | Eligible personnel only; Premium if enforced |
| `workspace-admins` | Workspace management | Limited headcount and 2SV/MFA |
| `external-contractors` | Very narrow Read/Write, time-bound | Does not inherit workspace-wide access |

### 4.1. Group Configuration Steps

For a workspace admin:

1. Open the target Bitbucket Cloud workspace.
2. Go to **Workspace settings → Access management → User groups** (or the equivalent page in Atlassian Administration depending on workspace type).
3. Create groups by **function**, not by individual names.
4. Set **Default repository access** to the minimum; if inheritance is unnecessary, choose **None**.
5. Add only members who truly need access and verify the roster.
6. Under **Project settings → Project permissions** and **Repository settings → Repository permissions**, add the appropriate groups and grant matching roles.
7. Verify effective permissions on the **target repo**; do not look only at group settings.
8. Record the owner, next review date, and ticket for sensitive groups.

### 4.2. The Default Access Pitfall

Atlassian notes that groups can be applied automatically when a new repository is created. If a default `Developers` group carries Write, a newly created sensitive repo may inherit broader access than intended.

**Before creating a sensitive repository:**

- Check workspace default groups.
- Check inherited project permissions and inherited settings.
- Select **private** repository visibility unless code is meant to be public.
- Remove unneeded grants and confirm with a low-privilege test account.
- Only then add production-related secrets or integrations.

### 4.3. The Permission Revocation Pitfall

A person may hold permissions through multiple paths:

```text
Project group "commerce-dev" -> Write
Repository direct grant -> Admin
Workspace default group -> Read
Extra reviewer group -> Read
```

If you only remove the person from `commerce-dev`, their **direct** Admin grant persists. During offboarding or role changes, inspect **all permission sources** along with related tokens and SSH keys.

## 5. Separating Direct Write from Merge via Pull Request with Branch Restrictions

Repository `Write` allows contributors to push to **unrestricted branches**. To protect `main`/`release/*`, Bitbucket Cloud provides **Branch restrictions**.

### 5.1. Two Permissions Are Not One

| Action | Separate Rule Available | Why It Matters |
| --- | --- | --- |
| `git push origin feature/COM-142` | Repo Write and feature branch rule | Normal daily developer work |
| `git push origin main` | **Write access** on branch `main` | Must prevent direct pushes bypassing PR checks |
| Merge PR into `main` | **Merge access via pull requests** | Restrict to maintainers/release integrators |
| Change branch restrictions | Repository/project Admin | Risk of altering policy right before merge |
| Force push/delete branch | Additional branch restrictions | Prevent history rewrites/branch deletion |
| Bot/Pipelines push version bump | Pipelines write access or designed exception | Avoid granting `main` Write to all bots |

### 5.2. Configuring for `main` (in a Lab Repo)

For a repository admin:

1. Open the repository → **Repository settings**.
2. Go to **Workflow → Branch restrictions**.
3. Select **Add a branch restriction**.
4. Target branch `main` by **exact name**—do not confuse `Main` or `master`.
5. Under **Write access**, grant only a very narrow list or block direct writes per policy.
6. Under **Merge access via pull requests**, select the `commerce-maintainers` group or authorized individuals.
7. Enable restrictions against branch deletion and force pushes where appropriate and supported.
8. Check for other overlapping restrictions matching `main` (`*`, `release/*`).
9. Save, and ask a low-privilege account to test an action that **makes no production changes**.
10. Document the policy link, owner, approver, and readback result.

**Important note on overlapping rules:** multiple branch restrictions can apply to the same branch simultaneously; do not intuitively assume "the most specific rule always wins." Atlassian publishes conflict examples. Verify effective permissions and test in a lab branch before modifying a real `main` branch.

### 5.3. Direct Git Merges Can Bypass PR Checks

Atlassian documents a KB scenario for this:

```bash
# EXAMPLE TO ILLUSTRATE THE RISK—DO NOT RUN ON A REAL MAIN BRANCH:
git switch main
git merge feature/COM-142
git push origin main
```

If direct pushes to a protected destination are **permitted**, Bitbucket may detect the merged commit and mark the PR as MERGED even if the PR's merge checks failed. Therefore, **enabling merge checks without locking down direct writes** is an incomplete control.

Combine:

1. Branch write restrictions blocking direct pushes.
2. PR merge restrictions limiting who can merge.
3. Approvals and build checks on the latest commit.
4. Premium enforcement if the goal is to **block** merges when checks fail.
5. Auditing of direct pushes and exception grants.

### 5.4. Pipelines Write Access Is Not a "Bot Admin"

Atlassian supports **Pipelines write access** from trusted source branches for certain automated pushes to protected destinations, using appropriate Git scopes (`read:git:bitbucket` and `write:git:bitbucket` per current docs). Prefer this capability for automated version/changelog commits rather than creating a global bot with `repository:admin`.

Restrict it to the **exact trusted source branch and reviewed pipeline**—never wildcard all feature branches. A job authorized to write to a protected branch can affect releases; protect its YAML, runner, and credentials.

## 6. Separating PR Author, Reviewer, and Merger

### 6.1. Four-Eyes Model

A PR from Developer A should have at least one Reviewer B **different from the author** to:

- Verify change intent, tests, and dependency/security risks.
- Inspect sensitive files such as `bitbucket-pipelines.yml`, IaC, and policies.
- Confirm builds/scans passed on the **current source commit**.
- Request changes or open PR tasks when needed.
- Record who reviewed and when.

**Atlassian note:** A PR author can click Approve on their own PR in certain UI flows, but that self-approval **does not count toward minimum approvals** in merge checks. Still, never rely on a single approve click to prove independent review when the organization requires two distinct people.

### 6.2. Default Reviewers Are Not Automatically "Required Approvals"

Repository/project admins can configure **Default reviewers** so Bitbucket automatically adds reviewers to matching PRs.

- This prevents forgetting to invite a reviewer.
- **It does not automatically ensure the reviewer approved.**
- To enforce requirements, configure merge checks such as **Minimum number of approvals** or **Minimum number of approvals from default reviewers** where supported.
- Account for reviewers on leave, team transfers, or users lacking repo view access.
- For sensitive code, consider **Code Owners**/specialist review workflows if supported by your plan and syntax; do not equate having a `CODEOWNERS` file with an enforced approval gate.
- If a reviewer only holds Read, do not grant Write/Admin just so they can view and comment on PRs.

### 6.3. Approvals Become Stale After New Commits

Suppose A opens a PR at commit SHA `a1b2c3`, and B approves. Then A pushes commit `d4e5f6` modifying a Dockerfile or secret handling.

If policy requires reviewing new code, the **new changes must be re-reviewed**; check settings that require fresh approvals when the source branch changes (especially Premium merge checks). Never treat an earlier approval as proof that a new commit was reviewed.

### 6.4. Can the Reviewer and Maintainer Be the Same Person?

In small teams, a maintainer may both review and merge, **provided the reviewer is different from the author** when independence is required. If organizational policy demands "two approvers + an independent deployer," design **three principals or compensating controls**; Bitbucket does not inherently know business sign-off org charts.

### 6.5. Risk-Based Review Principles

| Change Type | Recommended Reviewer | Evidence to Inspect |
| --- | --- | --- |
| Routine feature code | Peer developer | Tests, diff, ticket |
| Authentication/authorization | App security/maintainer | Threat model, negative tests |
| `bitbucket-pipelines.yml` | CI owner + independent reviewer | Token/runner/deployment scopes |
| IaC/network firewall | Platform/security reviewer | Plan, least-privilege ACL |
| Database migration | DB owner + app reviewer | Backward compatibility, rollback |
| Dependency security upgrade | Maintainer/security reviewer | Advisory, lockfile, scan |
| Release policy/branch rule | Another repo admin + security/governance owner | Change request, before/after policy |

## 7. Merge Checks Must Match the Enforcement Level

**Merge checks** evaluate conditions before merging a PR, but **"having a check configured" differs from "requiring it to pass"** on Bitbucket Cloud.

### 7.1. Common Checks

Per [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/):

| Merge Check | What to Verify | Risk if Ignored |
| --- | --- | --- |
| Minimum number of approvals | Sufficient approvals per policy | PR lacks peer review |
| Minimum approvals from default reviewers | Designated reviewers approved | Code owners bypassed |
| No changes requested | No active "Changes requested" status | Merging despite reviewer objections |
| No unresolved PR tasks | Actionable tasks are closed | Unresolved findings/action items ignored |
| Minimum successful builds for **last commit**, with no failed/in-progress builds | CI ran on **latest commit** and passed | Merging an untested new commit |
| Max commits behind destination | Not overly stale relative to target branch | High integration risk, stale tests |
| Custom merge checks (if supported by config) | Forge/integration conditions | Custom rules unenforced |

**Example metrics** such as "2 approvals, 1 successful build" are organizational policy choices, not universal Bitbucket defaults.

### 7.2. Advisory vs. Required

- Bitbucket Cloud supports **suggesting/recommending merge checks** across multiple plans.
- With **Premium**, you can enable **Prevent a merge with unresolved merge checks** to strictly block merges until conditions are met.
- Seeing a warning like "2 checks not met" does not guarantee the Merge button is locked on every plan.
- Verify actual behavior using a lab account **without admin/bypass rights**, not just settings screenshots.
- If a repository lacks Premium/enforcement, document explicitly that checks carry **advisory-only risk**, and compensate with review process, branch restrictions, and release approvals; never claim the system automatically prevents every unverified merge.

### 7.3. Green Build on an Old Commit

```text
Commit A: tests PASS, security PASS
Developer pushes commit B with pipeline change
Current PR source HEAD: B

If checks only look at A:
  --> B has not been verified.

Correct policy:
  --> CI runs for B; no failed/in-progress builds; all required checks pass.
```

Verify that:

1. The PR pipeline was triggered by source commit B.
2. Scanners/tests actually executed per rule rather than being skipped via path conditions.
3. CI/commit status is PASS on SHA B.
4. If the source branch updated after approval, re-review policy applies.
5. No direct-write bypass exists into the destination branch.

### 7.4. Multiple Builds: Count Does Not Guarantee Check Type

The `minimum number of successful builds` merge check **does not automatically enforce** a **specific named security scan** desired by the organization. A PR could show one successful build while the scanner never ran.

Recommended design:

- Group mandatory steps into **one pipeline gate** that only passes when both tests and security scans succeed.
- Or use checks capable of requiring specific statuses/custom rules per Bitbucket Cloud/plan capabilities.
- Handle **missing/failed/pending** states explicitly—never treat a missing report as a pass.
- Always evaluate conditions against the **current SHA**.

Do not assume a Code Insights report showing `result: FAILED` blocks merging if the build status is SUCCESSFUL and no corresponding required check enforces it.

## 8. Separating Pipeline Editing Rights from Secret Usage

`bitbucket-pipelines.yml` is **executable code controlling pipeline behavior**. Anyone allowed to edit it can alter commands executed after code is merged. When a step holds deployment secrets or a cloud IAM role, editing the pipeline can affect infrastructure outside Git.

### 8.1. Three Assets to Protect

| Asset | Risk | Control |
| --- | --- | --- |
| **CI YAML and scripts** | Modifying commands to leak tokens or skip scans | PR review, branch restrictions, protected pipeline code |
| **Pipelines variables** | A repo/step sees overly broad secrets | Repo/workspace/deployment scopes, Secured, rotate |
| **Runner / cloud credentials** | Job accesses LAN, registry, or production IAM | Runner isolation, OIDC/IAM, ACLs, and deploy permissions |

A token marked **Secured** is masked by Bitbucket in logs, **but malicious code can still read and exfiltrate the secret** if that step receives the variable and egress is open. Therefore, avoid running PRs from untrusted sources on runners holding production privileges.

### 8.2. Choosing Variable Scopes

| Variable | Appropriate Scope | Avoid |
| --- | --- | --- |
| `SERVICE_NAME` | Repository | Hardcoding across many files if frequently changed |
| `ORG_NAME` (non-sensitive) | Workspace if shared across many repos | Workspace-wide defaults when only one repo needs it |
| `TEST_API_URL` | Repository or test deployment | Pointing unit tests at production endpoints |
| `STAGING_DEPLOY_TOKEN` | Deployment `staging`, Secured | Making it workspace-wide across many repos |
| `PROD_DEPLOY_TOKEN` | Deployment `production`, Secured or OIDC | Putting it in PR pipelines or general repo variables |
| `BUILD_VERSION` | Non-sensitive metadata/output variable | Using output variables to pass secrets |
| `BITBUCKET_COMMIT` | Built-in | Creating user variables/tokens with the same name to override |

Atlassian documents runtime precedence as: **Pipeline > Deployment > Repository > Workspace** for identically named variables in applicable scopes. A deployment variable **is not automatically injected into an ordinary step** just because the branch is named `production`; the step or stage must specify `deployment: production` per docs.

### 8.3. Why Pipeline Configuration Needs Review

In a pull request, reviewers must inspect changes to:

- `bitbucket-pipelines.yml`: what steps are added, was `deployment: production` introduced?
- `scripts/deploy.sh`, `.npmrc`, Terraform/Kubernetes manifests: are secrets passed into commands or logs?
- `image:`, `pipe:`, and build scripts: do they reference untrusted images?
- `runs-on`: does it redirect a job from cloud runners to a **self-hosted runner on an internal network**?
- `output-variables`: is it attempting to pass secrets across steps?
- Custom pipeline variables: do they let runners supply overrides for production endpoints/tokens?
- `trigger: manual`: was it removed so production deploys run automatically?

**Never treat reviewing only application files as sufficient.** A small edit to pipeline YAML can carry more deployment impact than a routine feature PR.

### 8.4. Segregating Runners by Trust Level

```text
Runner pool public-pr:
  no production network, no deploy tokens.

Runner pool internal-ci:
  build/test only with required dependency network routes.

Runner pool release:
  tight network ACL to artifact registry/production deploy target,
  accepts jobs only from trusted branches/pipelines,
  uses minimal cloud role.
```

This is an **architectural pattern**—runner labels do not create ACLs by themselves. Labels like `release.runner` only guide scheduler **runner selection**; they cannot stop malicious code if callers can freely modify YAML/labels without controls.

## 9. Separating Staging and Production Deployment Rights

### 9.1. Manual Trigger Does Not Equal Independent Approval

A step configured with `trigger: manual` only means a user must **manually click to start it**; it **does not automatically ensure the clicker received approval from an independent release approver**, nor does it minimize cloud IAM.

To govern production, you need:

1. A properly defined `production` environment.
2. `deployment: production` on the step/stage.
3. **Production deployment variables** scoped strictly to that environment (or OIDC per policy).
4. **Custom deployment permissions** restricting users/groups/branches where supported by plan and permissions.
5. Business release approval before clicking, recording ticket/SHA/artifact digest.
6. Cloud IAM/service accounts restricted strictly to allowed operations.
7. Audit logs + deployment dashboard + rollback plan.

### 9.2. Custom Deployment Permissions (Premium)

Per [Set custom deployment permissions for your environments](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/):

- Available only on **Bitbucket Cloud Premium**.
- The repository must have **Pipelines** enabled and a **deployment environment** configured.
- Modifying deployment permissions requires **Repository Admin**.
- Clicking/triggering the pipeline/deployment requires **at least repository Write**.
- You can restrict allowed **users/groups** and **source branches** permitted to deploy to the environment.
- A user listed in allowed deployers **who only holds repo Read** cannot trigger the deploy.
- Behavior when blocked/paused can vary by trigger type; verify UI and runner permissions.

### 9.3. Environment Management Steps

Repository admin (in a lab repo):

1. Go to **Repository settings → Pipelines → Deployments**.
2. Select `test`/`staging`/`production` or add the needed environment.
3. Confirm the **environment type** (Test/Staging/Production) and **exact name matching YAML**.
4. Add environment variables and mark secrets as **Secured**.
5. If on Premium, open **Deployment permissions** for production.
6. Grant permission to the `commerce-release-prod` group rather than individuals where appropriate.
7. Restrict allowed branches, e.g., `main`/`release/*` per policy.
8. Save and test with both an **authorized** and an **unauthorized** Write account.
9. Record pass/deny evidence, owner, and next review date.
10. Never loosen production permissions just to bypass a permission error; investigate the exact scope.

### 9.4. Pipeline Example: Build → Staging → Production

Assume the lab repo has two reviewed scripts: `./scripts/deploy.sh` and `./scripts/smoke-test.sh`. **Bitbucket does not generate these scripts automatically.**

```yaml
image: atlassian/default-image:4

pipelines:
  pull-requests:
    "**":
      - step:
          name: PR checks without deployment secrets
          script:
            - ./scripts/test.sh
            - ./scripts/security-check.sh

  branches:
    main:
      - step:
          name: Verify release candidate
          script:
            - ./scripts/test.sh
            - ./scripts/build.sh

      - stage:
          name: Deploy and verify staging
          deployment: staging
          steps:
            - step:
                name: Deploy staging
                script:
                  - test -n "$STAGING_DEPLOY_TOKEN"
                  - ./scripts/deploy.sh staging
            - step:
                name: Smoke test staging
                script:
                  - ./scripts/smoke-test.sh staging

      - step:
          name: Deploy production after independent approval
          deployment: production
          trigger: manual
          script:
            - test -n "$PROD_DEPLOY_TOKEN"
            - ./scripts/deploy.sh production
```

**Conditions and limitations of this example:**

- Not a complete production YAML: test scripts, images, artifacts, and cloud integrations must be built separately.
- The production step is **not** the first step of the branch pipeline, aligning with manual-step restrictions.
- Never place production tokens in repository or workspace scope if only needed for production deploys.
- `trigger: manual` is an operational gate; **it does not replace Premium deployment permissions and independent approval**.
- `deployment: production` injects environment variables only when the step is authorized and executed at runtime.
- If two staging steps share the same environment variables, use a **deployment stage** rather than one deployment step and a regular step that lacks access to those secrets.
- **Deployment type order** must follow Test → Staging → Production when multiple environments exist in a pipeline.
- PR pipelines should hold zero production credentials; PR scripts and runners handle code that is not yet fully trusted.
- Never allow developers to alter `scripts/deploy.sh` on a protected branch outside PR approval.

### 9.5. "Who Does What" Release Matrix

| Role | Propose Release | View CI Results | Edit Prod Variables | Trigger Prod Deploy | Approve Business Release |
| --- | --- | --- | --- | --- | --- |
| Developer | Yes | Yes | No | No | No |
| Reviewer | Optional | Yes | No | No | Reviews code; does not replace release sign-off |
| Release Approver | Yes | Yes | No | Per policy; ideally separate from deployer | **Yes** |
| Prod Deployer | Per workflow | Yes | No | **Yes**, per allowlist | Does not self-approve own proposal |
| Repo Admin | Not by default | Yes | Yes, per duties | Should not be sole deployer | Does not grant self-exceptions |
| Security Auditor | No | Yes | No | No | Audits/assesses risk; does not self-deploy |

Small teams cannot always staff six distinct individuals, so choose **compensating controls** such as cross-team peer approval, signed release tickets, and periodic audits.

## 10. Tokens, SSH Keys, and Service Identities: Grant as Little as Possible

### 10.1. Choosing Credentials by Task

| Need | Appropriate Credential | Minimal Scope |
| --- | --- | --- |
| Human user working via Git/HTTPS | User **Atlassian API token** + scopes | Only permissions that user holds + needed scopes |
| External CI cloning **one repo** | **Repository access token Read** or read-only SSH access key | Single repository |
| Integration only reading PRs | Repo/project access token with PR Read scope if supported by API | No Write/Admin needed |
| CI updating Code Insights/build status | Token with status/report write scopes matching endpoint | Specific repo, dedicated identity |
| Release bot committing version bump to restricted branch | Branch push permissions / Pipelines write feature where supported | Exact branch/source; never workspace Admin |
| CI managing multiple repos in a project | Project access token (Premium) if truly needed | Single project, narrow scopes |
| Tool managing multiple projects | Workspace access token (Premium) if no narrower option exists | Workspace, specific operations |
| Deploying to cloud | **OIDC federation** + short-lived IAM role where available | Role scoped to repo/branch/environment |
| Accessing private registry | Registry token with read-only or publish scope | Exact registry/image path |

### 10.2. Repository, Project, and Workspace Access Tokens

[Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/) notes:

- **Repository access tokens** bind to **one repo**, best when only a single repo is needed.
- **Project access tokens** (Premium) can affect repositories inside that project.
- **Workspace access tokens** (Premium) span the workspace.
- Tokens are created with **limited scopes**, can have expiration dates, and their secret value cannot be viewed again after creation; changing permissions requires replacing/recreating per docs.
- Tokens cannot be used to sign in as a human user in the Bitbucket UI.
- Atlassian enforces per-scope token limits (current docs state 25 per workspace/project/repo).
- Tokens do not have interactive 2FA/2SV like humans; protect them via **narrow scopes, secure storage, expiration, rotation, and runtime policies**.

**Advice:** never use a project/workspace token just to GET one repo. Broader scope increases the blast radius if the token leaks.

### 10.3. Token Scopes Differ from Human Roles

Repository access-token permissions docs distinguish:

- `repository` / repository Read: read source.
- `repository:write`: modify source.
- `repository:admin`: administer configuration.
- Pull request scopes are separate; **do not assume repository Read automatically includes all PR API permissions**.
- Webhooks/Pipelines/Runners/API also carry distinct scopes depending on token type.

**Never copy scope strings from one API token type to another** without checking the corresponding contract. User Atlassian API tokens, OAuth scopes, and resource access tokens can differ in naming and granularity. Before creating a token, consult the docs for the **specific API endpoint** and grant only the minimal scopes required.

### 10.4. Read-Only Repository Access Key for Cloning

A **Repository Access Key** is a public SSH key added to a repository to permit **read-only clone/pull** via SSH; it is not a user SSH key with push rights.

Appropriate uses:

- A build server that only checks out source code.
- Tooling reading dependencies/source from a specific repo.
- A deployment process that pulls source without writing back.

However:

- One key can be added to multiple repositories, so assess blast radius if the private key leaks.
- Never try to use a read-only key for push/merge, as it is not designed for writing.
- Protect the private key, `known_hosts`, runner environment, and rotation schedule.
- If a service only needs a deployable artifact, prefer a **read-only package registry** over cloning full source.

Source: [Set up Repository Access keys on Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-linux/).

### 10.5. API Tokens Replace App Passwords: 2026 Milestones

Atlassian stopped **creating new app passwords on September 9, 2025**; remaining app passwords **were disabled on June 9, 2026**. Therefore, as of **December 2026**, do not build new integrations using app passwords. Use **scoped API tokens** or resource access tokens/OIDC per use case.

Distinguish authentication syntax:

- Git over HTTPS and the REST API may require **different usernames** when using an API token. Check the separate docs for Git and REST.
- Never use a personal Atlassian account password as an automation credential.
- Never embed tokens inside clone URLs committed to scripts or pipelines.
- When encountering legacy systems referencing old app passwords, investigate and migrate per documentation—**never grant broader Admin** to "fix 401."

Sources: [Revoke an App password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/), [Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/).

### 10.6. OIDC for Cloud Deployments

Instead of storing long-lived AWS/GCP/Azure access keys in repository variables, you can use **Bitbucket Pipelines OIDC** where supported by the cloud provider:

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Validate release metadata
          script:
            - test -n "$BITBUCKET_COMMIT"
      - step:
          name: Production role exchange (outline)
          deployment: production
          trigger: manual
          oidc: true
          script:
            - test -n "$BITBUCKET_STEP_OIDC_TOKEN"
            - echo "OIDC identity available; cloud role exchange follows approved policy"
```

**Illustrates token presence check only**; does not grant a cloud role or perform deployment. The cloud provider needs a tight **trust policy** constrained by repository, environment, and supported claims. `oidc: true` does not grant IAM Admin and does not replace release approval procedures.

## 11. 2SV/MFA, IP Allowlisting, and Private Content Restrictions

Repository permissions are one layer. Bitbucket Cloud also provides private-content access controls:

| Measure | Typical Requirement | Purpose |
| --- | --- | --- |
| **Personal 2SV/MFA** | Recommended for users on all plans | Reduce account takeover risk |
| **Enforce 2SV for workspace private content** | **Premium access control** | Block users without 2SV from private repos |
| **IP allowlisting** | **Premium access control** | Restrict source networks accessing private content |
| **SSO/Atlassian Guard** | Per organization/subscription | Manage identities and access policies |
| **Repository privacy** | Private/public repo | Control source visibility |
| **Token scopes** | Per token | Restrict automation actions |
| **Cloud IAM/network ACL** | Deployment infrastructure | Restrict external targets outside Bitbucket |

### 11.1. Enabling 2SV and IP Restrictions

For a Premium workspace admin:

1. Verify the workspace and subscription support **Access controls**.
2. Enable 2SV on **your own admin account first** to avoid locking yourself out.
3. Open **Workspace settings → Access management → Access controls**.
4. Enable **Require two-step verification** for private content once onboarding is ready.
5. If using an allowlist, add IPs/CIDRs from networks/VPNs **verified by the network team**.
6. Test access from both authorized and unauthorized networks using lab accounts.
7. Maintain an approved **break-glass** path for VPN/IdP outages so incident response is not blocked.
8. Log and audit changes; never add `0.0.0.0/0` and call it a security allowlist.

**Limitation:** Atlassian warns that IP/2SV access controls protect **private source/Git data**; certain metadata such as PR titles, comments, and repo names **are not necessarily restricted identically**. Never place secrets or customer data in PR titles or comments.

### 11.2. 2SV Does Not Replace Token Governance

Bot/resource tokens do not sign in interactively with MFA like humans. The goal is to minimize permissions and lifetimes, govern secret storage, cloud IAM, credential rotation, and audits; never cite MFA on developer accounts as proof that CI tokens cannot leak.

## 12. Audit Logs, Evidence, and Auditing Limitations

### 12.1. Distinguishing Evidence Sources

| Source | Type of Information | Do Not Infer |
| --- | --- | --- |
| **Bitbucket workspace audit log** | Supported workspace, project, and repo permission/config events | Not full Git commits/diffs |
| **Atlassian Guard audit** | Enterprise-level logs/events per plan and org-linked workspace | Not guaranteed identical event coverage/retention everywhere |
| **Git history/commit API** | Who committed, SHA, diff content | Does not prove who approved deployment |
| **PR activity** | Author, reviewers, comments, approvals, merge events | Does not capture complete IAM state |
| **Pipelines/deployments** | Build run, commit, environment, trigger, outcome | Does not replace cloud deployment logs |
| **Cloud IAM/registry audit** | Who assumed role/token, pushed/deployed resource | Cannot be inferred completely from Bitbucket UI |

### 12.2. Workspace Audit Log

Per [Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/):

- **Workspace Settings → Security → Audit Log** provides general audit logging for several events; an Atlassian Guard subscription is not necessarily required for all general events.
- **Enterprise-level audit** may require **Atlassian Guard** and linking the workspace to the right Atlassian organization.
- Audit events are **rolled out incrementally**, so not every tenant sees identical coverage.
- Workspace audit logs may retain **30 days by default** per docs; retention for Guard and other log types must be verified separately.
- Logs can record group membership, repository/project permissions, branch restrictions, access keys, webhook changes, and many administrative actions.
- They do **not** provide complete commit history or every repository content change; use Git/REST APIs and additional tooling when audit requires it.

### 12.3. Permission Changes Worth Monitoring

- Workspace admin/group additions or removals.
- Project/repository access elevated from Read → Write/Admin.
- Default access for newly created repos modified.
- `main` branch restrictions relaxed or deleted.
- Merge checks disabled or approval/build thresholds lowered.
- Default reviewers changed.
- Repository visibility switched from Private → Public.
- Repository access keys or workspace/project/repo access tokens created/revoked (within supported log coverage).
- Pipelines variables, deployment permissions, or runner settings altered; **verify exact log sources**, as not every field is audited on every plan.
- External apps/webhooks added with source read access or outbound data delivery.

### 12.4. Access Change Evidence Template

```text
Change ID: SEC-LAB-142
Time (UTC and timezone):
Requested by:
Approved by (independent person):
Executor:
Scope: workspace/project/repo/branch/environment
Previous access:
New access:
Reason & expiry:
Affected groups/tokens:
Verified by:
Access denied tests:
Audit event link / timestamp:
Rollback/revocation plan:
```

**Never include private tokens, recovery codes, or sensitive user identifiers in public audit tickets.** Evidence should use lab accounts or redacted IDs per policy.

## 13. Access Grant, Review, and Revocation Lifecycle

### 13.1. Role-Based Onboarding

1. Verify identity/SSO and 2SV per policy.
2. Identify the specific team, project, and repos needed.
3. Add to **task-based groups**; never assign workspace Admin automatically.
4. Grant minimal repo Read/Write; never grant direct Write to protected branches.
5. For reviewers, add to default/code owner processes as needed without elevating to Admin.
6. For deployers, grant repo Write **only if needed to trigger Pipelines**, then allowlist the target environment under Premium.
7. Brief new joiners on protected branches and finding reporting rules.
8. Run **positive and negative access tests** with a low-privilege account.
9. Set review expiration dates for contractors or temporary access.

### 13.2. When Changing Teams or Roles

- Remove old group access **before or simultaneously** with granting new group access.
- Check direct grants, multiple groups, project permissions, and personal tokens/SSH keys.
- Audit ownership of webhooks, external CI integrations, package registry credentials, and cloud IAM.
- Ensure departed members do not remain reviewers or approved deployers for old apps.
- For staff newly taking on production operations, require release process training before permitting deploys.

### 13.3. Offboarding and Incidents

1. Disable/remove membership per organizational process and SSO policy.
2. Revoke direct repo/project/workspace grants.
3. Check other groups the person still belongs to.
4. Revoke **personal API tokens**, associated SSH public keys, app grants, and owned service credentials as required by policy.
5. Transfer bot and external integration ownership to durable service identities rather than leaving them tied to departing accounts.
6. Rotate secrets if shared or potentially copied.
7. Review deployment permissions, branch exemptions, and code owners/default reviewers.
8. Preserve audit evidence and verify the **departed user can no longer clone/push/merge/deploy** via approved checks.
9. Audit historical activity for anomalies if compromise is suspected.

### 13.4. Periodic Review Cadence

| Example Frequency | Scope | Responsible Owner |
| --- | --- | --- |
| On every onboarding/transfer/offboarding | Groups, direct grants, tokens/SSH, deployers | Team owner + IT/security |
| Before every major release | Reviewers/maintainers/deployers and artifact SHA | Release owner |
| Monthly | Branch rules, prod deployment allowlist, bot scopes | Repo/platform admin |
| Quarterly | Workspace/project/repo roles, admin count, orphan accounts | Governance/security |
| Post-incident | Policies, audit coverage, credential rotation | Incident commander |

Cadences in this table are **illustrative recommendations**, not universal Atlassian mandates or compliance standards. Actual intervals depend on risk tier, contract terms, and enterprise standards.

## 14. Exceptions, Emergency Access, and Compensating Controls

### 14.1. When Headcount Is Too Small for Strict Role Separation

A three-person team cannot always separate repo admin, maintainer, security reviewer, and production operator into four people. In that case:

- One person may hold **two business roles**, provided their sensitive actions require **peer review from another person**.
- Use release tickets and external approvers outside the repo if needed.
- Minimize standing Admin rights; elevate temporarily during incidents and revoke afterward.
- Capture clear audit evidence of reason, duration, and before/after permissions.
- Conduct post-incident reviews whenever break-glass is invoked.

### 14.2. Break-Glass Is Not a Daily Shortcut

Emergency action template:

```text
Incident severity: SEV-1 (hypothetical)
Reason: production outage, rollback required
Requestor: on-call engineer
Independent approver: incident commander / security owner
Temporary permission: deploy production environment only
Allowed artifact: last-known-good immutable digest
Expires at:
Observability: deployment log + cloud IAM audit
After-action: revoke temporary access, incident review
```

Never turn a break-glass account into a daily driver, nor store emergency tokens in pipeline YAML. Maintain proper approval and traceability workflows for when normal approval systems are experiencing an outage.

### 14.3. Procedure for Modifying Branch Restrictions/Merge Checks

1. Document the objective and impact of the change.
2. Export/record current config (without exposing secrets).
3. One admin proposes; a second admin/governance reviewer confirms.
4. Test in a lab repository/branch if possible.
5. Execute within the approved change window.
6. Verify both **blocked actions** and **allowed actions** with appropriate accounts.
7. Monitor audit and CI logs during the sensitive window.
8. If misconfigured, roll back to prior config and document the reason.

**Never disable a protected branch just because a CI check is failing.** Investigate the scan/runner/merge status and use an owned, time-boxed exception if permitted by policy.

## 15. Frequently Misunderstood Security Pitfalls

| Misconception | Reality |
| --- | --- |
| "Developers with repo Write can always push to `main`." | Branch restrictions can block direct writes per branch. |
| "A Read-only reviewer cannot approve a PR." | Reviewing is distinct from pushing; verify UI/permissions separately. |
| "Default reviewers guarantee PRs get approved." | They only auto-add reviewers; proper checks and enforcement are needed. |
| "A PR author approving their own PR satisfies a required approval." | Atlassian states self-approvals **do not count** toward required minimum approvals. |
| "Having a merge check means merges are blocked if it fails." | Many plans are advisory; Premium enforces per configuration. |
| "A green CI build means all security scans ran." | Must verify the **exact gate and latest commit**. |
| "Blocking PR merges prevents bypassing via Git push." | If direct-write is allowed, pushing a merge commit can bypass PR checks. |
| "Deployers only need repo Read if listed in the deployment allowlist." | For Bitbucket Pipelines, users need at least **Write** to trigger pipelines. |
| "A manual trigger equals two-person release sign-off." | Manual is an execution step; independent approval must be designed explicitly. |
| "A deployment token stored as workspace Secured is visible only to prod." | Workspace scope is broad and does not restrict by environment. |
| "Code cannot read a Secured variable." | Any script granted the variable can still access and exfiltrate it. |
| "A repository SSH access key can push if created by a server admin." | Repository access keys are **read-only**. |
| "Project/Workspace access tokens are always better than repo tokens." | Broader scope generally brings a **larger blast radius**, plus Premium requirements. |
| "App passwords still work as before." | App passwords were disabled after **09/06/2026**; use API tokens. |
| "2SV on human accounts protects CI bot tokens too." | Tokens carry independent risk and need scopes/expiry/secrets management. |
| "IP allowlisting makes all PR metadata secret." | Atlassian distinguishes private Git data from certain metadata. |
| "Removing a user from one group strips all their permissions." | Direct, project, or other group grants may remain. |
| "Bitbucket audit logs store every commit and source diff." | No; use Git/REST plus other audit sources for code tracing. |
| "A `prod` runner label acts as a network firewall." | Labels only select runners; they do not restrict egress/IAM. |
| "Having prod cloud IAM secrets requires repo Admin." | Deployment uses narrow roles and does not require standing repo Admin. |

## 16. Case Study: Commerce Team Separates Coder, Reviewer, and Deployer

### 16.1. Context

Assume a Bitbucket Cloud workspace:

```text
Workspace: acme-engineering
Project: commerce
Repository: checkout-api
Protected branch: main
Developer branch: feature/COM-142

Staging environment: staging
Production environment: production

Business flow:
  PR -> peer review + CI -> merge main
     -> staging smoke tests -> release approval
     -> production deployment -> monitoring
```

The team has seven people/accounts:

| Persona (Hypothetical) | Role | Intended Actions |
| --- | --- | --- |
| An | Developer | Implement COM-142, open PR |
| Bình | Peer Reviewer | Review An's code, approve when ready |
| Chi | Repository Maintainer | Merge qualifying PRs into `main` |
| Dũng | Repo Admin | Manage permissions/branch checks |
| Em | QA/Staging Deployer | Run staging and verify smoke tests |
| Giang | Release Approver | Verify release plan and artifact |
| Hà | Production Deployer | Run prod deploy when authorized |
| `bot-checkout-ci` | CI service identity | Build/test/report; never alters policies |

These personas may belong to different groups. In smaller teams, one person may wear multiple hats, yet **independent approval/compensating controls** remain required when duties conflict.

### 16.2. Simple RACI Responsibility Matrix

Abbreviations:
- **R – Responsible:** person executing the task.
- **A – Accountable:** person with final accountability.
- **C – Consulted:** person providing input.
- **I – Informed:** person kept updated.

| Task | Developer An | Reviewer Bình | Maintainer Chi | Admin Dũng | QA Em | Approver Giang | Deployer Hà |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Write code and tests | **R/A** | C | I | I | C | I | I |
| Review PR | C | **R/A** | C | I | I | I | I |
| Run checks | I | C | I | I | C | I | I |
| Merge after checks | I | C | **R/A** | I | I | I | I |
| Change branch policy | I | C | C | **R** | I | **A** | I |
| Deploy staging | I | I | C | I | **R/A** | I | I |
| Approve release | I | C | C | I | C | **R/A** | C |
| Deploy production | I | I | I | I | I | **A** | **R** |
| Post-release audit review | I | C | I | C | I | **A** | C |

**RACI is an organizational design**, meaning Bitbucket Cloud does not add `A/R/C/I` roles to Settings. Map these onto groups/permissions and approval processes.

### 16.3. Actual Permission Configuration

1. Repo `checkout-api`: **Private**.
2. An belongs to `commerce-dev-checkout` → repository **Write** (feature branches, no direct write to `main`).
3. Bình belongs to `commerce-reviewers` → repository **Read** (or Write if also contributing code).
4. Chi belongs to `commerce-maintainers` → **Merge via pull request** on `main` per branch restrictions.
5. Dũng belongs to a small repo-admins group → **Admin** settings, not default merger/deployer.
6. Em has repo **Write** if needed to trigger Pipelines and is allowlisted for **staging**.
7. Hà has repo **Write** to run deployments and is allowlisted for **production** (if **Premium**).
8. Giang is the business release approver, potentially holding only Read to inspect evidence, with **no** permissions to modify code or production variables.
9. The CI bot holds appropriately scoped credentials to clone/report, never `repository:admin`.

### 16.4. A Compliant Change Flow

```mermaid
flowchart TD
    A["An pushes feature/COM-142"] --> PR["Opens PR into main"]
    PR --> B["Bình performs independent review"]
    PR --> CI["CI runs on latest HEAD"]
    B --> DECISION{"Approve + no unresolved tasks?"}
    CI --> GATE{"Build/security gate PASS?"}
    DECISION -- "No" --> STOP["Request changes, do not merge"]
    GATE -- "No" --> STOP
    DECISION -- "Yes" --> MERGE{"Chi allowed to merge & checks enforced?"}
    GATE -- "Yes" --> MERGE
    MERGE -- "No" --> STOP
    MERGE -- "Yes" --> STAGE["Em deploys staging"]
    STAGE --> QA{"Smoke tests PASS?"}
    QA -- "No" --> STOP
    QA -- "Yes" --> APPROVAL["Giang approves release + digest"]
    APPROVAL --> PROD["Hà triggers production deploy"]
    PROD --> AUDIT["Audit & monitoring"]
```

On Premium, restrict the production deployment step solely to the prod-deployer group and enforce merge checks. Without Premium, explicitly document which controls are **advisory only**, supplement with independent approvals and cloud IAM roles, and never claim the product blocks everything automatically.

### 16.5. Four Negative Tests

Before considering a policy "done," run these in an **authorized lab repository**:

| Test | Expected Result | If It Fails |
| --- | --- | --- |
| An attempts direct push to protected `main` using lab account | **Denied** | Fix branch write rule, inspect other grants |
| An opens PR without Bình's approval; Chi tries to merge | **Blocked** under Premium required checks; if advisory-only, record risk | Enable enforcement or strengthen process controls |
| Em has Write, allowed on staging, excluded from prod deploy allowlist | Staging **succeeds**, production **denied** on Premium | Inspect deploy environment/permissions |
| Hà is in prod allowlist but lacks Repo Write | **Cannot trigger** deploy via allowlist alone | Grant exact Repo Write as needed, not Admin |

Never run potentially harmful `git push`/`deploy` tests against production. Use lab branches and environments, confirming test accounts carry no real credentials.

### 16.6. When an Incident Occurs

Suppose Hà deploys the wrong image digest:

- Do not edit `bitbucket-pipelines.yml` directly on `main` to redeploy without review.
- Use the authorized rollback/redeploy workflow with a valid artifact.
- Giang or the incident commander confirms the decision and retains evidence.
- Cross-check Pipeline run, deployment event, digest, and cloud audit logs.
- If production tokens appear exposed, isolate/rotate/revoke within scope.
- Post-incident, inspect whether permissions and approvals were configured properly or bypassed.

## 17. Lab Exercise: Designing and Verifying Least-Privilege Permissions

### 17.1. Lab Environment

**Use only a sandbox workspace/repository** or paper simulation if you lack admin privileges. Never create real production tokens/groups, alter another team's protected branches, or attempt bypasses on production repos.

```text
Lab workspace: acme-sod-lab
Lab project: commerce-lab
Lab repository: checkout-api-training
Primary branch: main
Source branch: feature/COM-142
Environments: staging, production (lab names only)
Sample roles: developer, reviewer, maintainer, deployer
```

Preparation:
- An authorized private repo.
- Lab workspace/project/repo admin access if modifying permissions.
- At least two test accounts with distinct permission tiers, or a simulation table.
- Zero production secrets or credentials.
- Sample Pipelines `build`/`staging`/`production` config if supported by plan.
- Record subscription tier and enable Premium/enforcement **only if the tenant actually has it**.

### 17.2. Exercise A — Define Individual Permissions

1. Confirm developers need repository **Write** to push to personal branches.
2. Give reviewers **Read** if only reviewing; never grant Admin.
3. Grant maintainers **Merge via PR** on `main`, avoiding direct Write unless required.
4. Separate repo admins managing settings from business release approvers.
5. Configure prod deployers with **Repo Write + production deployment permissions** if on Premium.
6. Define a bot that only clones/updates status and pick the exact token/read-only key.
7. List permissions **explicitly withheld** from each role and why.

### 17.3. Exercise B — Configure Groups

1. Create `lab-developers`, `lab-reviewers`, and `lab-maintainers`.
2. Set default repository access to minimal.
3. Assign groups to the exact project/repo rather than workspace-wide.
4. Test with a trial user holding multiple grants to demonstrate effective permissions.
5. Record before/after permissions with timestamps in a table (no secret/token screenshots).
6. Revoke one grant and verify **other grants may still persist**.

### 17.4. Exercise C — Protected Branch and Merge Checks

1. Create a **branch restriction** for `main` in the lab repo.
2. Separate Write access from Merge via PR.
3. Add a default reviewer different from the PR author.
4. Require test/build checks on the **latest commit**.
5. If Premium, enable required enforcement; otherwise record **advisory**.
6. Verify visually who is blocked from pushing `main` and who may conditionally merge.
7. Push commit B after commit A was approved and verify review/CI policies apply accordingly.
8. Check for overlapping wildcard restrictions.

### 17.5. Exercise D — Staging/Production Separation

1. Create `staging` and `production` as **lab environments**.
2. Define a **non-sensitive** variable such as `API_BASE_URL` with different values per environment.
3. Verify the `deployment: staging` step receives staging's value and `deployment: production` receives production's value.
4. Place `trigger: manual` on the production step **after** a build/verify step.
5. If Premium, assign different allowed staging/prod deployers and record test results.
6. Have a lab user with Repo Write **outside** the prod allowlist attempt to trigger production **in the lab**; record the denial.
7. Explain why a manual step **is not** a two-person sign-off.
8. Keep all real tokens and cloud credentials out of the lab.

### 17.6. Exercise E — Credentials and Access Review

1. Compare a Read repository access token with a workspace access token in terms of blast radius.
2. Explain why a repository **SSH access key** can clone but cannot push.
3. Select appropriate API token/scopes and expiry for an automation that only reads PRs.
4. Draft a permission revocation checklist for team transfers.
5. Identify where to view audit logs for group/branch changes.
6. Distinguish permission audit logs from Git commits and deployment events.
7. Document how to rotate tokens and who owns secret custody.

### 17.7. Assessment Rubric

| Criterion | Evidence |
| --- | --- |
| Least privilege | Every permission maps to an exact task, resource, and duration |
| SoD separation | No single person proposes, approves, and deploys unchecked |
| Workspace/project/repo | Distinguishes scopes and inheritance |
| Groups | Avoids scattered individual grants where groups fit |
| Branches | Direct Write and Merge via PR separated |
| Review | Independent reviewer and latest-commit verification |
| Merge checks | Understands advisory vs. Premium enforcement |
| CI | Gate fails on current build, never relies on stale status |
| Deployment | Manual ≠ approved; staging/prod roles separated |
| Tokens | Minimal scopes, no shared admin tokens |
| Secured variables | Secrets properly scoped, never printed to logs |
| 2SV/IP | Plan verified and private content protected |
| Audit/offboarding | Evidence captured and direct grants revoked |
| Positive access | Authorized users succeed |
| Negative access | Unauthorized users are denied |
| Honesty | Records UNKNOWN when lacking permissions/plan features to verify |

## 18. Diagnosing Permission and Separation-of-Duties Errors

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Non-dev user still has Write | Direct grant, another project/workspace group | Trace all permission sources |
| Removed from group but can still clone | Read remains via another group/direct grant/token | Check effective access, revoke tokens |
| Read-only user cannot run Pipelines deploy | Requires at least repository Write to trigger | Grant Write on target repo only if task requires it |
| User with Write cannot push `main` | Branch write restriction | Use feature branch + PR; do not blindly remove rule |
| Maintainer cannot merge PR | Merge via PR restriction or unmet approvals/checks | Inspect role + branch rules + CI state |
| PR author self-approves yet merge check still lacks approval | Self-approval does not count | Add an independent reviewer |
| Default reviewer hasn't approved yet PR merges | Approval not required or advisory only | Configure checks/enforcement |
| "Minimum builds" enabled yet scanner skipped | Check only counts successful builds | Use composite gate or custom required check |
| Merge checks red yet Merge remains clickable | Plan lacks enforcement or policy misconfigured | Check Premium / Prevent merge settings |
| PR shows MERGED despite failing checks | Direct Git push/merge bypass | Lock down direct Write on protected branch |
| Build PASS on commit A while PR is at B | CI has not run on latest commit or stale status | Re-run on B and update review |
| Prod step runs automatically | Forgot `trigger: manual` or pipeline misstructured | Review YAML after PR; do not rely solely on manual |
| Prod step manual yet anyone can click it | Missing deployment permissions or not Premium | Check plan, allowed users/branches, cloud IAM |
| User in prod allowlist cannot deploy | Holds only repo Read; needs Write | Check both layers |
| Staging receives prod token | Secret scoped to workspace/repo or name collision | Move to deployment scope and rotate |
| CI bot allowed to edit branch settings | Token has overly broad Admin scope | Revoke and recreate with narrow scopes |
| App password returns 401 after 06/2026 | App passwords retired | Switch to proper API token type/scopes |
| Repo access key clones but push fails | SSH access key is Read-only | Use controlled Write mechanism if needed |
| Token has Read scope yet PR API returns 403 | PR scopes differ from repository scopes | Check API endpoint required scopes |
| Cannot enable 2SV access controls | Not Premium or admin lacks personal 2SV | Check plan/account |
| User from unfamiliar IP cannot clone private repo | Workspace Premium IP allowlist | Verify valid VPN/NAT/allowlist |
| Audit log missing commits/diffs | Audit log is not Git commit history | Combine Git/REST and PR activity |
| Certain audit events missing | Rollout or subscription differences | Check tenant/Guard docs and retention |
| Departed employee still listed as deployer | Separate deployment allowlist/group, service identity | Complete full offboarding |
| Reviewer granted Admin to handle a PR | Confusing review rights with config rights | Strip Admin; grant appropriate Read/Write |
| Nobody can merge/deploy during PTO | Too few eligible people or missing backup | Designate backups and audited break-glass |
| Runner has `prod` label, yet jobs reach whole LAN | Network ACL unrestricted | Isolate runner pools; enforce network/IAM |
| Secured variable hides value in UI | Intended protection behavior | Do not try to reveal; replace/rotate if needed |

### 18.1. Lowest-Risk to Highest-Risk Remediation Workflow

1. Identify **who** has missing/excess access, **at which scope**, and **which action**.
2. Inspect repo/project/workspace levels, groups, and direct grants first.
3. If `main` is involved, inspect branch restrictions and overlaps before relaxing controls.
4. If PR-related, inspect author/reviewer, latest SHA, build/approval/task states, and plan enforcement.
5. If deployment-related, inspect Repo Write, allowed env users/branches, `deployment:` in YAML, and cloud IAM.
6. If bot/API-related, inspect token type, scopes, expiry, and identity without printing credentials.
7. If remote network access fails, check 2SV, Premium IP controls, and SSO.
8. Record reason/time and reproduce allowed/denied results using **lab/test accounts**.
9. For real defects, apply the **least privilege fix**—never open global Admin.
10. Read back config/evidence, update the ticket, and schedule a review date.

## 19. Pre-Production Permissions Checklist

| # | Check | Verifier | Status |
| --- | --- | --- | --- |
| 1 | Correct workspace/project/repo; repo privacy approved | Workspace/repo owner | PASS/FAIL/UNKNOWN |
| 2 | Workspace admins minimized and protected with 2SV | Security/governance | PASS/FAIL/UNKNOWN |
| 3 | Default groups/repo access not overly permissive | Workspace admin | PASS/FAIL/UNKNOWN |
| 4 | Project Create/Admin granted only to managers | Project owner | PASS/FAIL/UNKNOWN |
| 5 | Developers hold Write only on required repos/branches | Repo owner | PASS/FAIL/UNKNOWN |
| 6 | Independent reviewers added without Admin | Tech lead | PASS/FAIL/UNKNOWN |
| 7 | `main`/release branches block direct pushes and force pushes | Repo admin | PASS/FAIL/UNKNOWN |
| 8 | Merge via PR restricted to authorized maintainers | Repo admin | PASS/FAIL/UNKNOWN |
| 9 | Build/approval/task checks match latest commit | CI owner | PASS/FAIL/UNKNOWN |
| 10 | Advisory vs. Premium-enforced status clearly documented | Repo admin | PASS/FAIL/UNKNOWN |
| 11 | Prod deployment restricted to authorized users/branches if Premium | Release owner | PASS/FAIL/UNKNOWN |
| 12 | Prod credentials/roles excluded from PR builds | Platform/security | PASS/FAIL/UNKNOWN |
| 13 | Manual trigger + independent release approval in place | Release owner | PASS/FAIL/UNKNOWN |
| 14 | Bots/tokens/SSH keys have restricted scopes and expiry/rotation | Integration owner | PASS/FAIL/UNKNOWN |
| 15 | Runners/networks segmented from sensitive environments | Platform owner | PASS/FAIL/UNKNOWN |
| 16 | Audit logs/PR/build/deploy evidence meets requirements | Security/auditor | PASS/FAIL/UNKNOWN |
| 17 | Offboarding/backup approvers/break-glass defined | Governance owner | PASS/FAIL/UNKNOWN |
| 18 | **Positive and negative access** tested with lab accounts | Independent tester | PASS/FAIL/UNKNOWN |

**PASS** requires evidence; record **UNKNOWN** when lacking permissions or plan features to verify. Never flip UNKNOWN to PASS because "Bitbucket ought to block it."

## 20. Self-Check Questions

1. How do least privilege and separation of duties differ?
2. Why does repository Write not guarantee permission to push to `main`?
3. What privileges does Repo Admin carry that typical reviewers do not need?
4. What risk does the project `Create` permission introduce?
5. Why check default group access before creating a private repo?
6. What happens if someone in multiple groups is removed from only one group?
7. How does branch **Write access** differ from **Merge access via PR**?
8. Why can't PR merge checks completely replace branch restrictions?
9. Why can a PR become MERGED after a direct Git push even with failing checks?
10. Should a bot be granted repository Admin just to update build statuses?
11. How do default reviewers differ from minimum approval requirements?
12. Does a PR author's self-approval count toward minimum approvals?
13. Why might a new commit after approval require re-review?
14. Does a green build check on commit A guarantee commit B is safe?
15. Why doesn't "one passing build" guarantee SAST/SCA ran?
16. How do merge checks differ between Standard/Free and Premium?
17. Is `trigger: manual` an independent approval mechanism?
18. Which plan includes custom deployment permissions?
19. Can a user with Repo Read in the prod allowlist run a Pipelines deployment?
20. Is a deployment variable automatically available in a normal PR step?
21. Why shouldn't production tokens be stored in workspace variables?
22. Does a Secured variable prevent malicious scripts from exfiltrating the secret?
23. Can a repository SSH access key push to a repo?
24. How do repo, project, and workspace tokens differ in blast radius?
25. Why must API token scopes be chosen per specific endpoint?
26. Do app passwords still work after 09/06/2026?
27. Which plan condition governs 2SV and IP allowlisting for private content?
28. Does IP allowlisting make PR titles and comments confidential?
29. Do Bitbucket audit logs provide full Git commit history?
30. Why combine PR/Pipelines/deployments with cloud IAM audits during release investigations?
31. When someone leaves a team, which permission sources must be revoked?
32. When staff are too few to separate roles strictly, what compensating controls apply?
33. Why is a runner label not a firewall rule?
34. Which two test outcomes—positive and negative—must permission testing cover?
35. When a policy is advisory only, what status must governance reports record?

## 21. Official References

### Workspace, Project, and Repository Permissions

- [Atlassian — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/): repository Read/Write/Admin.
- [Atlassian — Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/): workspace members and groups.
- [Atlassian — Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/): default access, group membership, and repository inheritance.
- [Atlassian — Configure project permissions](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/): Read/Write/Create/Admin and managing project access.
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): direct Write vs. PR Merge, branch patterns, and overlapping restrictions.
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/): project-level branch restrictions and Pipelines write access.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): default reviewers, merge restrictions, and custom checks.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): approvals/builds/tasks, latest commit, Premium enforcement.
- [Atlassian — Why a PR is merged despite failing merge checks](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/): direct Git merge/push bypass if Write is unrestricted.

### Pipelines, Deployments, and Credentials

- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/): Test/Staging/Production environments, vars, and dashboard.
- [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/): Premium, repo Admin config, users need Repo Write to run.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): secured variables and workspace/repo/deployment scopes.
- [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): YAML, branch/PR, manual steps, and deployments.
- [Atlassian — Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/): repository/project/workspace token scopes/expiry/Premium.
- [Atlassian — Repository access-token permissions](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions/): granular read/write/admin scopes, PR/webhooks/Pipelines.
- [Atlassian — Repository access keys on Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-linux/): SSH read-only clone/pull.
- [Atlassian — Revoke an app password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/): transition to API tokens and 2025/2026 milestones.
- [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/): short-lived tokens/cloud trust policy.

### 2SV/MFA, Access Controls, and Auditing

- [Atlassian — Control access to private content in a workspace](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/): Premium 2SV/IP allowlisting, private source protection limits.
- [Atlassian — Manage two-step verification](https://support.atlassian.com/atlassian-account/docs/manage-two-step-verification-for-your-atlassian-account/): personal 2SV and recovery.
- [Atlassian — Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/): workspace/admin audits, Guard, event coverage, and retention.
- [Atlassian — Audit log activities database](https://support.atlassian.com/security-and-access-policies/docs/audit-log-activities-database/): Atlassian/Bitbucket event log taxonomy.
- [Atlassian — What activities does the audit log include?](https://support.atlassian.com/security-and-access-policies/docs/accessing-audit-log-activities/): permissions and log scope by product/license.
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): combining branch restrictions with review/merge checks in workflows.

> **Remember:** **Least privilege** means each person or bot can only perform the exact task on the exact resource for the required duration. **Separation of duties** means policy administration, code approval, and production release have independent controls. On Bitbucket Cloud, you must combine **groups + repository/project access + branch restrictions + independent review + latest-commit CI + Premium enforcement where available + deployment permissions + scoped secrets/IAM + auditing/offboarding**. Configured permissions are trustworthy only after verifying both **allowed actions** and **denied actions**; never use a manual step or PR warning as proof that a control is enforced.
