# Configuring Default Reviewers at Project and Repository Levels in Bitbucket

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the role of **default reviewers** in Bitbucket's pull request and code review workflow.
2. Distinguish reviewer configuration at **project** and **repository** levels, knowing when to use a shared scope versus repository-specific rules.
3. Identify required reviewers based on code ownership, domain expertise, risk level, and backup coverage; avoid naming individuals without handoff coverage.
4. Configure, verify, and update default reviewers in Bitbucket Cloud within granted administrative permissions.
5. Distinguish **being automatically suggested/added to a PR** from **being required to approve before merging**; combine merge checks, branch restrictions, and Bitbucket Pipelines.
6. Verify configuration using a test PR and handle cases where a reviewer lacks permissions, is duplicated, or leaves the team.

This lesson belongs to the **Code Review** chapter of the **COLLABORATION_BITBUCKET** module. In collaborative development on Bitbucket, workspaces, projects, and repositories define code scope, while branches, pull requests, and code reviews provide the workflow for integrating changes into main branches. Properly configuring default reviewers speeds up feedback and clarifies accountability, but must be paired with permissions, merge checks, CI/CD, webhooks, runners, and security controls to govern releases.

> **Scope:** Instructions focus on **Bitbucket Cloud**. Menu paths, availability of project-level default reviewers, branch-specific settings, and merge conditions vary by plan, account permissions, and UI version; Bitbucket Data Center may differ. People, groups, projects, and repositories in examples are all hypothetical. Never expand permissions or alter production policies without authorization.

## 1. What Are Default Reviewers?

In a pull request (PR), the author proposes merging changes from a **source branch** into a **destination branch**. Reviewers inspect the diff, evaluate requirements, ask questions, suggest fixes, and verify changes per team workflow. Administrators can configure **default reviewers** so appropriate people are added to the reviewer list automatically when a PR is created, rather than relying on the author to remember and select them manually each time.

For example, every PR targeting `checkout-api` may need Checkout team maintainers to review it. If the PR creator forgets to add reviewers, changes risk being overlooked or delayed. Default configuration standardizes the starting point.

**Default reviewer does not automatically mean "mandatory approver."** Being added to the reviewer list, having permission to submit an approval, and having the system **block merge** until enough approvals arrive are three separate things.

| Concept | Question it answers | Example |
| --- | --- | --- |
| **Default reviewers** | Who should normally be invited to inspect a PR? | Tech lead and Checkout maintainers. |
| **Reviewers selected on the PR** | Who is invited on the current PR? | Lan, Binh. |
| **Review / approval** | What feedback or decision did the reviewer submit? | Lan commented, Binh approved. |
| **Merge checks** | Which conditions must pass before merging, and are they enforced? | Minimum approval count and build results per policy. |
| **Branch restrictions** | Who may push or merge to the target branch? | Only authorized users on `main`. |
| **Pipelines / build status** | Which automated checks did the proposed code pass? | Unit tests and lint green on the PR commit. |

A PR can have default reviewers yet remain unread. Conversely, a PR with enough comments/approvals may still fail to merge if the pipeline fails or the target branch is restricted.

### 1.1. Illustrative Flow

```mermaid
flowchart TD
    A["Developer pushes feature branch"] --> B["Create PR to target repository"]
    B --> C["Project/repository default reviewers<br/>applied per configuration"]
    C --> D["Review reviewer list<br/>and add specialists if needed"]
    D --> E["Review diff, discuss, and revise"]
    E --> F["CI / Bitbucket Pipelines reports results"]
    F --> G{"Merge checks and merge permissions satisfied?"}
    G -- "No" --> H["Add tests, re-review,<br/>or resolve conflicts"]
    H --> E
    G -- "Yes" --> I["Merge per policy"]
```

This is a business workflow diagram: which settings actually add people, which merge conditions are enforced, and how the system handles PRs after each push must be verified in your real workspace.

## 2. Distinguishing Project Level and Repository Level

### 2.1. Resource Structure

Suppose a workspace has two projects and four repositories:

```text
Workspace: acme-engineering
├── Project: COMMERCE
│   ├── checkout-api
│   └── catalog-web
└── Project: PLATFORM
    ├── ci-templates
    └── infra-modules
```

Projects group repositories by business domain or technical capability. Reviewers for **all of COMMERCE** may differ from those who specialize only in **checkout-api**.

### 2.2. Project-Level Default Reviewers

Configuring at the **project** level works well when multiple repositories in the same project share **a common reviewer group**, such as Commerce architecture owners:

- Establishes a consistent starting point across multiple repositories.
- Avoids repeating a shared list on every repository when the platform supports project-level settings.
- Simplifies maintaining project-wide responsibility changes.
- Can cause overload if everyone is invited to PRs outside their area of expertise.

**Important condition:** Verify whether your organization's Bitbucket Cloud displays and allows **Default reviewers** under **Project settings**. If project-level configuration is unavailable in your environment, do not guess workarounds by editing an arbitrary repository or file.

### 2.3. Repository-Level Default Reviewers

Configuring at the **repository** level fits when a repository has dedicated technical owners:

- `checkout-api`: reviewers familiar with APIs and payment/order domain logic.
- `catalog-web`: reviewers knowledgeable in UI, accessibility, and catalog interactions.
- `ci-templates`: reviewers specializing in Bitbucket Pipelines, runners, and deployment permissions.
- `infra-modules`: reviewers experienced in IaC, networking, and infrastructure-impacting changes.

In Bitbucket Cloud, locate **Default reviewers** under **Repository settings** using an account with sufficient permissions. When creating a PR, verify the suggested/added users match expectations.

### 2.4. Which Scope Should Manage What?

| Criterion | Project | Repository |
| --- | --- | --- |
| Goal | Apply shared guidance across multiple repos | Match domain expertise and specific ownership |
| Example | Commerce architecture group invited to project changes | Checkout maintainers invited for `checkout-api` |
| Pros | Consistent, reduces duplicate configuration when supported | Precise, minimizes unrelated reviewers |
| Risks | Easy to create noisy notifications or lack deep domain context | Can miss new repos or lag behind personnel changes |
| Maintainer | User with appropriate project admin rights | User with appropriate repository admin rights |
| Testing | Open test PRs across multiple repositories | Open a test PR in that repository |

**Never assume precedence rules** like "repository always overrides project" or "always merges all reviewers." When both levels have settings, verify actual behavior with a new PR in the target repository, as behavior depends on the feature and configuration type in use.

### 2.5. Default Reviewers Differ from Access Groups

A group like `bb-checkout-maintainers` may be used to **manage access permissions**, yet a group name does not automatically turn every member into a reviewer. Whether the UI supports selecting a group or only individual accounts in default reviewers must be checked against your UI and plan.

Therefore, maintain two separate layers:

1. **List of review roles** in internal process docs: technical owner, backup reviewer, security reviewer.
2. **List of actual identities added by Bitbucket to PRs**: accounts currently supported by the default reviewers feature.

When owners change, update both ownership records and any Bitbucket settings referencing old accounts.

## 3. Designing Reviewer Lists Based on Accountability

Never pick reviewers simply because they hold Admin rights, appear in the project, or have seniority. Reviewers need **the right expertise, time, and permission to view diffs**, plus awareness of when to consult other specialists.

### 3.1. Illustrative Reviewer Matrix

| Change | Standing reviewer | Who to consult on risk | Signals to check |
| --- | --- | --- | --- |
| Order API in `checkout-api` | Checkout Maintainer | API contract owner / QA | Client compatibility, boundary tests |
| Pricing/discount calculation | Checkout Maintainer | Finance/Product domain rep | Correctness and data impact |
| `catalog-web` UI | Catalog Maintainer | UX/Accessibility | Before/after screenshots, UI tests |
| `bitbucket-pipelines.yml` | CI/CD Maintainer | Security / Platform | Triggers, secrets, runners, deploy |
| Webhooks or external integrations | Service Maintainer | Receiving system owner | Payload, authentication, error handling |
| IaC and production config | Platform Maintainer | Security / On-call | Infrastructure diff, rollback, and testing |
| Minor README docs | Repo Maintainer | Documentation consumers if needed | Accuracy, links |

This matrix is an **organizational convention**, not an automatic file-path routing engine. If you want automatic reviewer selection by file path, branch, or change type, verify whether your product/integration supports such rules; do not treat standard default reviewers as a PR content analyzer.

### 3.2. Principles for Selecting Reviewers

1. **Tie to ownership:** People who know the module and maintain it should be in the review loop.
2. **Separate author and checker:** Never treat the author's self-approval as an independent review.
3. **Include backups:** When a primary reviewer is away, PRs still have an authorized backup reviewer.
4. **Avoid adding everyone to every PR:** More suggested reviewers does not raise quality; it can trigger a "someone else will look" bystander effect.
5. **Scale with risk:** A small guide update may need fewer reviewers than a change to deploy permissions, schemas, or infrastructure.
6. **Respect time zones and workload:** Adding overloaded reviewers stalls the PR queue.
7. **Keep handoffs simple:** When someone switches roles, audit every affected project/repo and open PR.

### 3.3. Role Responsibilities

| Role | Responsibility |
| --- | --- |
| **PR Author** | Pick right source/destination, explain goal and tests, ensure appropriate reviewers are invited. |
| **Reviewer** | Read diff, check logic/risks/tests, give specific feedback, and approve only with sufficient evidence. |
| **Repository maintainer** | Keep default reviewers sensible, verify configuration and reviewer lifecycle. |
| **Project administrator** | Coordinate project-level settings if available and authorized, avoiding permission conflicts with repos. |
| **Security / CI/CD owner** | Evaluate sensitive changes to secrets, tokens, pipelines, runners, webhooks, and deployments. |
| **Service owner** | Approve risk control levels and escalation paths when reviewers are unavailable. |

**Configuration admins are not necessarily the best reviewers.** Having permission to edit Default reviewers does not mean that person should review every PR or bypass merge checks.

## 4. Prerequisites Before Changing Settings

Before making changes in Bitbucket Cloud, verify:

- You are in the **right workspace/project/repository**, not a fork or similarly named sandbox repo.
- The repo has a clear default branch such as `main`; you know which branch PRs typically target.
- You have a vetted list of reviewers and backups who have agreed on responsibilities.
- Reviewers have active Bitbucket accounts and **sufficient access permissions to participate in reviews** per product rules.
- Your account has **admin permission at the level being edited**. Repository admins cannot automatically edit project-level settings.
- You know current branch restrictions, merge checks, and approval policies; avoid confusing invited reviewers with mandatory requirements.
- You have a demo repository/branch to verify impact without triggering unintended production CI/CD events.

### 4.1. Document Current Configuration

| Item | Example entry |
| --- | --- |
| Workspace | `acme-engineering` |
| Project | `COMMERCE` |
| Target repository | `checkout-api` |
| Target branch | `main` |
| Project default reviewers | Observed list / "not configured" / "option unavailable" |
| Repo default reviewers | Observed list / "not configured" |
| Merge checks | Whether approval count/build checks are enabled and enforced |
| Change approver | Service owner / authorized administrator |
| Contact channel | Checkout team, backup contact |

Do not infer current default settings from **an old PR's reviewer list**: the author may have manually added/removed reviewers on that PR, and settings may have changed since it was created.

## 5. Setting Up Default Reviewers at the Project Level

### 5.1. When to Use Project Level

Suppose both `checkout-api` and `catalog-web` follow `COMMERCE` project review rules. The team wants one or two product-quality coordinators invited to every PR in addition to repo-specific technical reviewers.

If your Bitbucket Cloud **supports project-level default reviewers**, you can manage the shared reviewer pool at the project level. Weigh notification noise carefully, as project-level reviewers may lack deep context for individual modules.

### 5.2. UI Configuration Steps

1. Open Bitbucket Cloud and navigate to the right **workspace**.
2. Select **project `COMMERCE`** from the Projects list.
3. Open **Project settings** and look for **Default reviewers** or the equivalent option in the current version.
4. If the option exists, confirm project admin permissions and check which repositories it applies to.
5. Select **approved reviewer identities** and save using the UI controls.
6. Reopen the page to confirm the list persisted. Record date, operator, and approver.
7. Open a **new test PR** in `checkout-api` and another in `catalog-web`, record who is actually added/suggested, and close the test PRs per policy.

**If the option is missing:** Do not assume repo Admin permission suffices; check plan/version, project permissions, and current admin documentation. If project-level configuration is not supported in your environment, keep the shared policy documented and configure default reviewers per authorized repository.

### 5.3. Avoid Three Wrong Assumptions

- **"Project changes automatically update already-open PRs."** Do not assume this: open PRs retain their own reviewer state. Test on a **new** PR and update existing open PRs manually if needed.
- **"Project reviewers mean everyone in the project can approve."** No; review participation depends on individual accounts and specific repository permissions.
- **"Project reviewers are automatically required to approve."** No; mandatory approvals belong to a separate merge checks/control layer.

## 6. Setting Up Default Reviewers at the Repository Level

### 6.1. Basic Configuration

For example, `checkout-api` needs dedicated maintainers invited:

1. Open `acme-engineering/checkout-api`.
2. Go to **Repository settings** with an appropriately authorized account.
3. Locate **Default reviewers** (position/label may vary).
4. Review the existing list and verify those members still own the repo.
5. Add or update authorized reviewer accounts per ownership records.
6. Save and verify the updated configuration.
7. Create a demo PR to `main` to check who is actually added; do not rely solely on a Save confirmation toast.

In another repository such as `ci-templates`, the list needs people who understand Pipelines and runners. Do not blindly copy `checkout-api` reviewers into an infrastructure repo with different responsibilities.

### 6.2. Repository Level vs. Project Level

If both project shared reviewers and repo-specific reviewers exist, **verify both levels together in a new PR**:

| Scenario | What to do |
| --- | --- |
| Both project shared reviewers and repo reviewers appear | Check whether total count is reasonable, avoiding duplicates or overload per tool behavior. |
| Only repo reviewers appear | Check project feature availability/conditions, permissions, and target branch. |
| Only project reviewers appear | Check saved repo settings, reviewer permissions, and selection rules. |
| No reviewers appear | Check it is a new PR, target repo, access permissions, feature support, and saved config. |

Do not conclude "one level overrides the other" solely from menu names or UI layout. **A new PR's actual behavior** is the direct evidence for your specific environment.

### 6.3. Selecting Reviewers for Major Changes

A PR in `checkout-api` might modify `bitbucket-pipelines.yml`, API endpoints, and deployment configs simultaneously. Repo default reviewers form the baseline, yet **the PR author must still add security/CI/CD specialists** as required by policy.

If policy requires a specific role to approve, evaluate **merge checks/required reviewer rules** or equivalent controls supported by your product/organization. Do not treat the author manually adding a reviewer as proof that reviewer has participated.

## 7. Verifying with a Test Pull Request

Default reviewers setup is operationally complete **only once verified working in practice**.

### 7.1. Create a Test Branch

In a **sandbox repository with write access**, use a fresh branch to avoid affecting production:

```bash
git status -sb
git remote -v
git fetch origin
git switch main
git pull --ff-only origin main
git switch -c test/default-reviewers
```

Create a harmless file `reviewer-check.md` using an editor:

```markdown
# Default reviewer check

Test PR verifying the suggested reviewer list
when creating a PR to the main branch.
```

Then:

```bash
git add reviewer-check.md
git diff --cached
git commit -m "test: verify default reviewers setup"
git push -u origin test/default-reviewers
```

Commands assume the repo uses `main` and the file was created. If branch restrictions block pushing/creating branches, do not bypass them: use a sandbox or ask a maintainer.

### 7.2. Open the PR in Bitbucket

1. In the sandbox repository, select **Create pull request**.
2. Verify **source repository + branch** is `test/default-reviewers` and **destination repository + branch** is `main`.
3. Inspect the automatically added or suggested reviewer list.
4. Note which reviewers came from project settings and which from repository settings (if distinguishable).
5. Verify their permissions and identify backups if someone is unavailable.
6. Add a specialist reviewer manually **only if required by the test**, and record that it was a manual addition, not default reviewers.
7. Create the test PR; observe the reviewer list, review status, and active checks. Do not merge into a real branch just to "complete the test".

**Measurement note:** Both the reviewer list on the PR creation screen and the saved list on the PR matter; if you manually edit before creating, distinguish default additions from manual edits.

### 7.3. Acceptance Table

| Check | Expected outcome |
| --- | --- |
| Right scope | PR points to the right target repository and branch. |
| Project reviewers | Suggested/added if project configuration exists and applies. |
| Repository reviewers | Suggested/added per current repository settings. |
| PR view permission | Reviewers can open the diff under their own accounts. |
| Approval mechanism | Clearly shows who approved and which conditions (if any) block merge. |
| Pipeline | If CI exists, build status attaches to the PR commit properly. |
| Test cleanup | Test PR and branch are cleaned up per rules without deleting shared branches. |

If someone lacks permission to view diffs in a private repository, having their name on the PR **does not enable review**. Fix permissions per policy or pick another authorized reviewer; never copy code into unauthorized channels.

### 7.4. When a PR Originates from a Fork

For fork PRs, source and destination may belong to two different repositories. Which settings apply usually relates to the **target repository receiving the changes**, though actual Bitbucket Cloud behavior for cross-repository PRs must be verified directly.

Before testing, verify:

- Are forks permitted under workspace data policies?
- Do invited reviewers have permission to view diffs and the destination repository?
- Which review/merge rules apply to the destination branch?
- Does CI/Pipelines restrict permissions or secrets for forked PRs?

Never let assumptions about default reviewers expose internal code in public forks or grant permissions to unauthorized accounts.

## 8. Default Reviewers and Merge Checks: Two Distinct Mechanisms

### 8.1. An Example Worth Getting Right

Suppose `checkout-api` has default reviewers Lan and Binh. An author opens a PR and Bitbucket adds both to the list. Lan comments on the PR, while Binh has not read it yet.

If the repository **has no merge check requiring approvals** or only displays warnings, having two names in the reviewer list **does not block** merging. Users with merge permission can still merge depending on branch restrictions and other conditions.

To enforce approval policies properly, admins must check:

1. Which **merge checks** are available in the workspace plan.
2. Whether **minimum approval count** or specific approval types can be configured.
3. Whether the rule is **enforced** or merely displays a warning.
4. Whether **bypass** roles or permissions are controlled.
5. Whether the conditions apply to PRs targeting `main` as intended.

**Approval count does not equal the right reviewer identity.** If Security review is needed when secrets/runners change, requiring "at least one approval" does not guarantee that approval came from Security. You need policy rules, specialized settings where available, or extra controls tested for effectiveness.

### 8.2. Comparison Table

| Mechanism | What does it configure? | Proves the PR is safe by itself? |
| --- | --- | --- |
| **Default reviewers** | People invited/added when creating a PR | No |
| **Minimum approvals** (if supported/enforced) | Number of approvals needed to merge | No; must inspect approval quality and scope. |
| **Required reviewers** (if supported by feature) | Roles/people required to review per policy | No; content must still be evaluated. |
| **Branch restrictions** | Permissions to act on a branch | No; it is an access boundary layer. |
| **Build/CI merge checks** | Check status conditions | No; tests only cover what was executed. |
| **External owner sign-off** | Risk acceptance decision by accountable owner | Must record evidence and follow process. |

Do not toggle merge checks arbitrarily while testing default reviewers. Those two setting groups serve separate purposes and can impact active release pipelines.

### 8.3. Do Not Turn Defaults into Bottlenecks

Too many default reviewers lengthen PR queues, while too few risk missing domain oversight. How to balance:

- Keep the default list **small enough** and close to actual owners.
- Maintain backup reviewers and handoff practices during absences.
- Add specialized reviewers for high-risk PRs using a checklist.
- Track **review response time** and stalled PRs rather than just counting accounts added.
- Periodically audit default reviewers alongside repository permissions and ownership.

## 9. Relationship with Pipelines, Webhooks, Runners, and Security

### 9.1. Reviewers Are Human; CI Provides Automated Evidence

Bitbucket Pipelines runs tests/builds as configured. Reviewers can verify:

- Did `bitbucket-pipelines.yml` change?
- Which pipelines run on branch pushes or PR creation?
- Does the run match the exact PR commit?
- Did critical jobs actually run and succeed?
- Do deployment steps use elevated permissions, secrets, runners, or production environments?

Having the right default reviewers does not excuse the author from documenting test evidence. **Green CI does not prove independent human review occurred**, just as approval does not guarantee all tests passed.

### 9.2. PRs Changing Webhooks or Runners

A PR in `ci-templates` might alter triggers, callbacks, or runner scripts. General project reviewers may not foresee the consequences of duplicate webhook deliveries, leaked tokens, or overly broad runner network access.

When encountering such changes:

1. Add the proper CI/CD or Security owner if required by policy.
2. Inspect configs/secrets **without exposing secret values**.
3. Record test results on permitted environments and a rollback plan.
4. Cross-check deployment permissions, branch restrictions, and merge checks.
5. Never disable merge checks or share tokens to "push the PR through quickly".

### 9.3. Reviewer Permissions

**Read/Write/Admin** permissions at workspace, project, or repository levels and PR action permissions must be evaluated separately. If a default reviewer cannot view a private repository or participate per policy, fix the underlying permission properly or pick someone else; never share someone else's password or SSH key.

Broad administrative access does not make someone the ideal reviewer for every repo. The goal of a default list is **matching expertise**, not concentrating every role into one person.

## 10. Maintaining Lists and Handoffs During Staff Changes

### 10.1. When a Reviewer Leaves the Team

Suppose Binh transfers to another project while remaining a default reviewer on `checkout-api`. If you update ownership records without checking Bitbucket:

- New PRs keep inviting Binh, slowing responses.
- Binh may lose repository access and be unable to complete reviews.
- Already-open PRs may still keep Binh listed even after default settings change.
- The team may assume PRs are "assigned to a reviewer" when no one is actually accountable.

Maintenance procedure:

1. The service owner confirms a replacement, e.g. Mai.
2. An admin audits every **project and repository** where Binh was configured as default reviewer.
3. Update lists at the right level and verify Mai's permissions.
4. Open a new PR to verify the updated setup; audit **open PRs** to reassign reviewers if needed.
5. Announce in team channels and update ownership/runbooks.
6. Audit Binh's repo/project access and related integration accounts if their role changed.
7. Record timestamp, operator, and verification outcome.

### 10.2. Periodic Audit Guidelines

Review periodically (quarterly/operational cycles) or during org changes:

| Question | Warning sign requiring action |
| --- | --- |
| Do default reviewers still maintain the repo? | Account offboarded, changed teams, or lost access. |
| Is there backup coverage? | Only one person invited; PRs stall whenever they are out. |
| Do project settings over-invite people to repos? | Tiny PRs ping multiple unrelated groups. |
| Do reviewers have the expertise and bandwidth? | PRs pile up, slow replies, feedback misses logic issues. |
| Are merge checks protecting `main` properly? | Merges succeed despite missing required approvals or failing builds. |
| Do CI/CD reviewers see Pipelines/runner edits? | Infrastructure PRs lack reviewers who understand operational risk. |
| Are there duplicates or redundant entries? | Same person listed in multiple places or hard-to-maintain lists. |

Metrics like time to first review, stalled PR count, and manual reviewer reassignments can guide policy tuning, but never score individual performance purely from comment/approval counts.

## 11. Real-World Scenario: Coordinating Project and Repo Reviewers

### Context

Project `COMMERCE` contains two repositories:

- `checkout-api`, technical owner is Checkout Engineering.
- `catalog-web`, technical owner is Catalog Engineering.

The team wants consistent review across the project while keeping domain expertise. An and Binh oversee Commerce architecture; Lan is Checkout maintainer; Mai is Catalog maintainer.

### 11.1. Initial Design

| Scope | Intended reviewers | Rationale |
| --- | --- | --- |
| Project `COMMERCE` | An (general review), Binh (backup) | Check cross-service impact, fitting when project-level feature exists. |
| Repo `checkout-api` | Lan | Knows APIs, validation, backend tests. |
| Repo `catalog-web` | Mai | Knows UI, front-end state, and accessibility. |
| PR changing `bitbucket-pipelines.yml` | CI/CD owner added manually/per policy | Checks runners, secrets, and deployment. |

Do not configure everyone on every repo and require everyone's approval. Separate **the suggested invite list** from **actually required approval rules**.

### 11.2. Testing and Findings

The team opens two sandbox PRs:

| PR | Expectation | Actual observation to record |
| --- | --- | --- |
| `test/checkout-readme` → `checkout-api:main` | Applicable project reviewer and Lan invited if feature applies | Actual list added by Bitbucket |
| `test/catalog-readme` → `catalog-web:main` | Applicable project reviewer and Mai invited if feature applies | Actual list added by Bitbucket |

If project-level reviewers do not appear, first verify **whether project configuration is actually supported and saved**, rather than adding extra Admin permissions. If all three are repeatedly pinged on trivial PRs and reviews slow down, trim shared reviewers and rely on repo owners; base adjustments on test observations and accountability.

### 11.3. Sensitive Change Scenario

A third PR in `checkout-api` modifies a validator and the deployment pipeline. Even though Lan is added by default, the author must check whether policy requires CI/CD owner and Security review. Merge checks must be verified against the **target branch and current commit**. The PR may need to stay draft/not ready until tests pass, depending on tool support.

**Conclusion:** Shared project reviewers preserve product-wide perspective; repo-specific reviewers ensure technical rigor. Still, **how both levels interact must be tested**, and sensitive reviews still require risk-based coordination.

## 12. Troubleshooting Common Errors and Misconceptions

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| No Default reviewers option in Project settings | Plan/UI does not support it or insufficient permissions | Verify permissions, feature availability, and product docs; use repo-level if needed. |
| Cannot see Repository settings | Account has only Read/Write or wrong repo | Check URL, permissions, and ask an authorized maintainer. |
| Reviewers saved, yet older PRs lack them | Open PRs keep independent reviewer state; new settings apply to new PRs | Create a new PR to test; update older PRs manually if appropriate. |
| Reviewer cannot view private repo diff | Missing repo access, inactive account, or wrong user selected | Check account and grant minimal valid permission. |
| Reviewer lacks domain expertise | Selected by Admin role/broad group instead of ownership | Audit responsibility matrix and backups. |
| Too many reviewers per PR | Overlapping levels/overly broad list | Check actual PRs, slim down baseline list, and add specialists by risk. |
| Project reviewers missing in target repo | Feature condition not met, unsaved, or different version behavior | Check scope and test a new PR; avoid assuming override precedence. |
| 2 default reviewers exist, yet PR merges with 0 approvals | Default reviewers are not merge checks, or checks are unenforced | Inspect rules and enforcement in your current plan. |
| Approved, yet merge remains blocked | Pipeline failed, unresolved tasks, branch restriction, or other checks | Read PR status and satisfy real conditions without bypassing. |
| Security not invited when secrets/runners change | Relied only on repo default list | Follow risk-based reviewer checklist and extra review policies. |
| Former employee still invited to review | Project/repo settings and old PRs not maintained | Update configs, permissions, and open PRs. |
| Fork PR has unexpected reviewers | Different source/destination repo or permissions | Inspect target repository and fork setup; verify directly. |

### Short Diagnostic Procedure

1. Verify the **target PR**: which repository, which project, which branch?
2. Inspect default reviewer settings at both **project and repository** levels you can view.
3. Verify invited accounts are active and permitted to review.
4. Create a **new** PR in sandbox to observe the system-added list.
5. Check merge checks/branch restrictions **independently** of the reviewer list.
6. Update configuration at the right level, re-test, and record evidence.

## 13. Hands-on Exercise: Designing a Default Reviewers Policy

**Context:** Hypothetical workspace `devops-lab` has project `SHOP` and two private repositories:

- `order-api`: order intake and processing service.
- `storefront-web`: customer storefront web UI.

Learners are asked to design the review configuration. If you have a Bitbucket sandbox and valid admin rights, apply it; otherwise build a simulated table without altering real resources.

### Part A — Design

1. Propose **two shared project reviewers**: one primary and one backup.
2. Propose **repo-specific technical reviewers** for `order-api` and `storefront-web`.
3. Explain why an API maintainer should not automatically be considered the best reviewer for every UI change.
4. Define rules for adding reviewers when a PR modifies `bitbucket-pipelines.yml`, webhooks, runners, deploy permissions, or sensitive data.
5. Separate **who gets invited** from **which conditions must pass to merge**.

### Part B — Configuration Verification (If Authorized)

1. Open `SHOP` in the sandbox workspace and check whether project-level default reviewers exist.
2. If supported, add the approved shared reviewers at the project level.
3. Open `order-api` and `storefront-web` and set repo-specific reviewers for each.
4. Create two small PRs targeting `main` across the two repos; record the actual reviewer lists.
5. Verify reviewers can open the PRs with their own accounts and whether merge is blocked when approvals/tests are missing.
6. Do not merge test PRs into `main` or alter merge checks unless permitted by the lab.

### Part C — Handling Personnel Changes

Suppose `order-api`'s primary reviewer takes a two-week leave:

1. Identify the backup reviewer and how to notify them.
2. Determine whether to edit **repo settings**, **project settings**, **open PRs**, or all three.
3. Define verification criteria after swapping reviewers.
4. Explain how to restore configuration after the leave without dropping open PRs.

### Part D — High-Risk Review Scenario

A PR edits `bitbucket-pipelines.yml` to change the runner and reference a deployment secret. List:

- Which default reviewers are invited from project/repo settings (observed or simulated with notes)?
- Which additional specialist reviewers must be included?
- Which parts of the pipeline, deploy permissions, and secrets must be inspected?
- What test/CI evidence must exist before merging?
- Which merge checks must be verified to see if they actually enforce blocking?

### Acceptance Criteria

| Criterion | Passing evidence |
| --- | --- |
| **Correct scope** | Distinguishes shared project reviewers from repository domain experts. |
| **No feature assumptions** | Explicitly notes if project-level default reviewers are absent or unsupported. |
| **Backup coverage** | Identifies replacements when primary owners are away. |
| **Separates review and merge** | Does not equate default reviewers with required approvals. |
| **Practical verification** | Includes a new sandbox PR with observed reviewer list, or clearly labeled simulation. |
| **Security and DevOps** | Includes risk-based reviewers for Pipelines, webhooks, runners, secrets, and deployment. |
| **Handoff** | Covers updating configs, permissions, open PRs, and accountable owners. |

## 14. Self-Check Questions

**1. Why configure default reviewers?**  
So new PRs automatically invite/suggest appropriate reviewers, reducing the risk of forgetting reviewers and speeding up initial coordination.

**2. When should reviewers be placed at the project level?**  
When multiple repositories need common reviewers and project-level support actually exists in the current environment; still weigh notification/overload impact.

**3. When should reviewers be placed at the repository level?**  
When a repo has dedicated domain expertise and ownership, such as Checkout API, Catalog UI, or CI templates.

**4. If both project and repo have settings, which level definitely "wins"?**  
Never assume a universal precedence rule. Check applicable UI/product docs and open a new PR to verify which reviewers are actually added.

**5. Does having two default reviewers mean two approvals are required to merge?**  
No. The invited reviewer list differs from merge check conditions; approval rules and enforcement must be configured and verified separately.

**6. Why might an added reviewer still be unable to read a PR?**  
They may lack access to the private repository, have an inactive account, or the wrong identity was selected. Fix permissions properly or pick another reviewer.

**7. After changing default reviewers, do open PRs update automatically?**  
Not by default. Audit open PRs separately and update their reviewer lists if needed.

**8. For a PR editing Pipelines and runners, is a business-logic maintainer's review enough?**  
Not necessarily. Depending on organizational policy, CI/CD owners, Platform, and Security may need to inspect permissions, secrets, runners, and deployment impact.

**9. Why verify reviewer permissions before adding them by default?**  
Users without permission to view/review a repository cannot perform accountable reviews even if their name appears on the list.

**10. When a reviewer leaves the company, what needs updating?**  
Ownership records, default reviewers at every level used, related access permissions, and reviewer lists on open PRs.

**11. Do invited reviewers plus green pipelines guarantee a PR has no bugs?**  
No. Reviewers must inspect logic, design, tests, and impact; Pipelines only confirm configured checks passed for a specific run.

**12. What is the most reliable way to verify configuration?**  
Record settings on the target project/repo, create a **new PR in a sandbox**, inspect the reviewer list under a valid account, and test merge conditions independently.

## Summary

**Default reviewers** help Bitbucket suggest or add the right people when a pull request is created. **Project-level** settings fit shared review roles where supported by your environment; **repository-level** settings fit domain-specific owners per codebase. Both levels can coexist, yet how they apply must be verified with a new PR rather than assumed. The invited list **does not imply** mandatory approvals or merge blocking; merge checks, branch restrictions, Bitbucket Pipelines, and access permissions must still be configured and checked separately. Maintaining backups, updating lists during staff changes, and adding specialists for sensitive changes makes code review reliable and DevOps releases safer.
