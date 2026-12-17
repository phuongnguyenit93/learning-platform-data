# Distinguishing Advisory Checks and Enforced Checks by Cloud Plan

When a developer clicks **Merge** on a pull request (PR), Bitbucket Cloud may display warnings that the PR **lacks two approvals**, **has open tasks**, or **its latest build has not succeeded**. However, **a warning does not always mean the system blocks the merge**. This is the essential difference between **recommended (advisory) merge checks** and **required/enforced merge checks**.

This lesson belongs to the **Merge Policies** chapter of the **COLLABORATION_BITBUCKET** module. Learners will apply merge checks within collaboration across workspaces, Git repositories, permissions, branches, pull requests, code reviews, Bitbucket Pipelines, webhooks, runners, and secure team release workflows.

> **Primary takeaway first:** On **Bitbucket Cloud Free/Standard**, built-in merge checks can **recommend and warn**; users with merge permission can still proceed with the merge even when conditions are unmet. On **Bitbucket Cloud Premium**, administrators can **enable "Prevent a merge with unresolved merge checks"** to block PR merges when checks remain unmet. **Upgrading to Premium alone does not automatically make all checks mandatory.**

## 1. Learning Objectives

Upon completing this lesson, learners will be able to:

1. Distinguish **merge checks**, **merge checklist**, **branch permissions/restrictions**, **build statuses**, and **merge access**.
2. Accurately compare **recommended (advisory)** and **required (enforced)** mechanisms across Bitbucket Cloud plans.
3. Recognize built-in checks: approval counts, default reviewers, Changes requested, tasks, last commit builds, and commits behind the destination branch.
4. Configure conditions for a **branch or branch pattern** at the repository level, and recognize project/workspace scopes for **custom merge checks**.
5. Verify enforcement using a test PR without merging improperly into `main` or bypassing policy.
6. Protect the destination branch against **merging locally in Git and pushing directly**, which can bypass PR merge checks.
7. Connect CI/CD, Pipelines, runners, webhooks, and approval resets to accurately evaluate the code about to be merged.

## 2. Terminology: What Happens Before a Merge?

| Concept | Explanation | Example |
| --- | --- | --- |
| **Pull request** | Proposal to integrate changes from a source branch into a destination branch | `feature/PAY-247-discount → main` |
| **Merge check** | Condition on reviews, tasks, builds, branch status, etc., evaluated prior to merge | Requires at least two approvals |
| **Merge checklist** | List of check results displayed on the PR or merge dialog | "1 of 2 approvals" |
| **Recommended check** | Unmet check generates a notice/warning; **does not block** authorized mergers | "Build not passing" yet Merge button remains usable |
| **Enforced / required check** | System-enforced check; when unmet, the PR merge action **is blocked** | Cannot merge until CI passes |
| **Branch restriction** | Limits who can push, delete, or merge into a branch/pattern | Only release maintainers can merge into `main` |
| **Build status** | Result of a build attached to a commit reported by Pipelines/another CI | Success, failed, in progress |
| **Reviewer approval** | Reviewer approved the code | Reviewer Lan selected Approve |
| **Custom merge check** | Custom check built via a Forge app, distinct from built-in checks | Requires an approved change ticket |

**Key distinction:** The **Merge** button belongs to the **pull request** workflow; meanwhile, `git push` can put commits onto the destination branch per Git permissions. Merge checks operating solely in the PR workflow **cannot protect** every ref update path on their own. Hence, **branch restrictions** and **merge checks** must be configured together.

### Three Layers of Control

~~~mermaid
flowchart TD
    A["Author pushes feature branch"] --> B["Open pull request into main"]
    B --> C["Layer 1: permissions/branch restrictions"]
    C --> D["Layer 2: merge checks - reviewers, tasks, builds"]
    D --> E{"Enforcement enabled in Premium?"}
    E -->|"No"| F["Show warning when checks unmet"]
    E -->|"Yes"| G["Block PR merge when checks unmet"]
    F --> H["Authorized user may choose to merge"]
    G --> I["Allow merge only once checks pass"]
    H --> J["Release workflow per policy"]
    I --> J
~~~

In this diagram, the permissions layer can **block unauthorized users from merging** on every plan. CI/review conditions are a separate layer; **do not assume configuring checks on Free/Standard becomes mandatory merely because branch write access is restricted**.

## 3. Comparison by Bitbucket Cloud Plan

Per Atlassian's **Suggest or require checks before a merge** documentation, all Cloud plans can **configure recommended (advisory) checks**. The ability to **require checks to pass before merging a PR** is a **Premium** feature.

| Behavior / Feature | Cloud Free | Cloud Standard | Cloud Premium |
| --- | --- | --- | --- |
| Create branches and pull requests | Yes | Yes | Yes |
| Configure built-in merge checks to **warn** | Yes | Yes | Yes |
| When built-in checks fail, is merge always blocked by default? | **No** | **No** | **No, unless enforcement is enabled** |
| Enable **Prevent a merge with unresolved merge checks** | No | No | **Yes** |
| Automatically reset approvals when source branch changes | Not included (Premium-only feature) | Not included (Premium-only feature) | **Yes (Premium option)** |
| Keep approvals if effective diff is unchanged | Not included (Premium-only feature) | Not included (Premium-only feature) | **Yes, paired with reset approvals** |
| Configure branch permissions restricting who pushes/merges | Yes per Cloud admin capabilities | Yes | Yes |
| Integrate CI/build status into PRs | Yes per integrations and plan limits | Yes | Yes |
| **Required** custom merge checks via Forge | No | No | **Yes** |
| Custom merge checks at **project/workspace** level | No | No | **Yes** |

**Dual requirement for built-in merge checks to be "mandatory":**

1. The workspace/repository is on **Premium**.
2. The relevant check is configured, AND **Prevent a merge with unresolved merge checks** is **enabled on the applicable rule**.

Satisfying condition (1) alone **is not enough**. Even on Premium, an admin may intentionally keep checks **recommended** so the team sees warnings without blocking. Always verify the actual saved settings rather than inferring from plan names or icon colors.

### Simple Example

Suppose PR `feature/PAY-247-discount → main` has:

~~~text
Required approvals: 2
Valid approvals: 1
Unresolved tasks: 1
Successful builds on last commit: 0
User attempting merge: has Merge access to main
~~~

- **Free/Standard, recommended only:** checklist warns on all three conditions; a user with merge permission **can still merge** via the PR.
- **Premium, Prevent a merge... disabled:** same behavior regarding check enforcement.
- **Premium, Prevent a merge... enabled:** PR **is blocked from merging** while any required check fails; the user sees the items to fix.
- **Regardless of plan**, if branch restrictions deny that user merge permission on `main`, they cannot merge **due to permissions**, not because of approval/build checks.

## 4. Built-In Merge Checks Catalog and Meaning

The names below follow Atlassian's **Suggest or require checks before a merge** documentation. When the Cloud UI changes, labels or positions may adjust; verify directly on the **Branch restrictions / Merge checks** page.

| Check / Option | What Bitbucket Evaluates | Common Misinterpretation |
| --- | --- | --- |
| **Minimum number of approvals** | PR has the required number of approvals | Counting the author's self-approval |
| **Minimum number of approvals from default reviewers** | Sufficient approvals from the configured default reviewers group | Assuming approvals from any random reviewer satisfy it |
| **No changes are requested** | No reviewer has active **Changes requested** status | Confusing an ordinary comment with Request changes status |
| **No unresolved pull request tasks** | Zero review tasks remain unresolved | Thinking replying to a comment closes a task automatically |
| **Minimum number of successful builds for the last commit with no failed builds and no in progress builds** | Latest commit satisfies successful build count with zero failed/in-progress builds per configuration | Relying on build status from an older commit or another branch |
| **Maximum number of commits behind destination branch** | Source is not behind destination beyond the limit | Assuming this check automatically rebases/merges the branch |
| **Reset requested changes when the source branch is modified** | Automatically resets **Changes requested** state when source changes | Assuming pushing automatically means the issue was fixed properly |
| **Allow automatic merge when builds pass** | Allows scheduling merge when other checks pass and builds are pending, per config | Thinking the tool will skip failed builds or unmet checks |

**Note:** Not every row is a pass/fail gate condition; for instance, **Reset requested changes...** is an option that **updates review state**. Meanwhile, **Allow automatic merge when builds pass** coordinates merge timing once eligible conditions hold. Do not lump all of them together as "8 independent blocking gates."

### 4.1. Approval Counting Rules

According to Atlassian, **a PR author can click Approve on their own PR**, but that approval **is not counted** toward **Minimum number of approvals**. For example, if two approvals are required:

~~~text
Author Minh: Approved own PR         -> not counted
Reviewer Lan: Approved               -> counts as 1
Reviewer Huy: Not yet reviewed       -> not counted
=> Minimum approvals check fails
~~~

If two qualified reviewers approved yet another reviewer still has **Changes requested**, the **No changes are requested** check can still fail. One passing check **does not automatically make other checks pass**.

### 4.2. Default Reviewers and Code Owners

**Minimum number of approvals from default reviewers** is a separate condition from total approval count. If your organization requires security, architecture, or module owners to sign off, configure the appropriate reviewer list, verify default reviewer/code owner mechanics, and avoid relying solely on total approval counts.

For example, a PR has **3 total approvals** but **0 approvals from default reviewers**. With a rule requiring "one approval from default reviewers," the PR still fails. Verify how Atlassian determines eligible reviewers for that repository.

### 4.3. Builds Must Belong to the Latest Commit

Build A passed on commit `abc123`, after which the source branch receives commit `def456` updating an API. A check requiring a passing build on the **last commit** evaluates `def456`; never treat `abc123`'s result as current evidence.

Builds can come from **Bitbucket Pipelines**, integrated CI systems, or the commit status REST API. Ensure webhooks/CI post statuses to the exact **repository and SHA**, rather than just sending a generic Slack notification.

## 5. Premium Options to Distinguish

### 5.1. Prevent a Merge with Unresolved Merge Checks

This is the primary **enforcement** toggle for built-in checks:

- **Off:** checklist may report unmet checks, yet authorized users can still merge via PR.
- **On in Premium:** Bitbucket prevents merging via PR while configured check conditions fail; checklist items must be resolved first.
- **Unavailable in Free/Standard:** treat checks as **warnings**, combining human discipline and branch permissions for anything requiring strict technical restriction.

**Do not confuse this option with** "Minimum number of approvals." Setting 2 approvals only defines the **threshold**; enabling **Prevent a merge...** defines the **blocking behavior** when thresholds are unmet in Premium.

### 5.2. Reset Approvals When the Source Branch Is Modified

Premium provides **Reset approvals when the source branch is modified**: when the source branch changes, prior approvals are cleared and reviewers must re-approve. This protects against an author pushing new commits after approval and merging code reviewers never read.

The companion option **Keep approvals if there is no change to the diff in the pull request** retains approvals when history changes without changing the **effective diff**—such as an empty commit or a rebase preserving the exact PR diff.

| Event | Reset Approvals Off | Premium Reset Approvals On |
| --- | --- | --- |
| Reviewer approves, no new commits | Approval remains visible | Approval remains visible |
| Push commit changing diff | Approvals may remain depending on other settings | Approvals are reset; re-review required |
| Rebase with unchanged diff | Approvals may remain | With **Keep approvals...** enabled, approvals can be kept |
| Reviewer selects Request changes | Separate status from approvals | Check **Reset requested changes...** separately |

Do not equate **reset approvals** with **reset requested changes**. Automatically clearing a request-changes status only changes a warning indicator—**it does not prove the defect was genuinely fixed**.

### 5.3. Custom Checks via Forge

Bitbucket Cloud also supports **custom merge checks** provided by **Atlassian Forge** apps. These are **not** built-in approval/build checks; using them requires an app implementing the check and appropriate administrative permissions.

- At the **repository** level, applicable custom checks can be added; on Premium, **required** can be selected to block merges on failure.
- **Project-level** and **workspace-level** custom merge checks are **Premium** features configured by administrators at those tiers per policy.
- Workspace/project custom checks can be **inherited** by child resources. A workspace-level required check cannot be arbitrarily disabled by a repository; checks across multiple levels may run independently.
- A check marked **not required** still runs and reports results, but **does not block merge** simply because it failed.
- Apps can define **pre-merge**, **on-merge**, or both; a failing required on-merge check can cause the merge to fail after the user triggers the action.

**Do not confuse the two enforcement mechanisms:** **Prevent a merge with unresolved merge checks** applies to built-in checks, whereas the **required** flag on a Forge custom check is configured on that custom check itself. Both require real testing and the appropriate plan.

## 6. Branch Restrictions Are Not Merge Checks

**Branch restrictions/permissions** define **who can do what to a branch**, whereas merge checks define **quality/workflow conditions before merging a PR**.

| Mechanism | Question Answered | Example |
| --- | --- | --- |
| Repository permissions | Can the user read/write/administer the repo? | New hire has Read only |
| Branch **Write access** | Who can push directly to `main`? | Only a maintenance group can write |
| Branch **Merge access via pull requests** | Who can merge PRs into `main`? | Only maintainers/release team |
| **Merge check approvals** | Have enough reviewers approved? | Requires 2 approvals |
| **Merge check builds** | Did the last commit's build pass? | 1 successful build, zero failed builds |
| **Premium enforcement** | Do unmet checks block PR merge or only warn? | Enable **Prevent a merge...** |

When **Merge access via pull requests** is restricted, users outside the permitted group are blocked **even if the checklist is completely green**. Conversely, users with merge access can override **recommended checks** on plans without enforcement. The two control layers serve different purposes.

### 6.1. Why Restrict Direct Pushes to `main`?

Atlassian documents a case where **a PR is marked Merged despite failing enforced merge checks**: someone performs a **local merge of two branches**, then **pushes the merge commit directly** to the destination branch. Because the changes are now on the destination branch, Bitbucket may recognize the PR as merged without going through the UI Merge action.

~~~text
Intended PR flow:
feature -> PR -> evaluate approvals/builds/tasks -> Merge into main

Bypass risk if Write access is too broad:
feature + main -> merge locally -> push main -> Bitbucket marks PR merged
                            (bypasses PR Merge checks)
~~~

**Mitigation:** configure **branch restrictions limiting direct pushes to protected branches**, while also limiting who can merge via PR. Audit access tokens, service accounts, bots, and CI systems holding Write access; never leave a credential able to push directly to `main` merely "for release convenience."

**Do not assume merge checks automatically apply to every Git command.** Even on Premium, verify direct write paths to the branch. This guide does not ask learners to attempt bypasses on real repositories; verification is conducted safely in training repositories.

### 6.2. Defense-in-Depth Configuration Model

~~~mermaid
flowchart TD
    U["Developer with Write on feature"] --> P["Open PR into main"]
    P --> A["2 valid approvals"]
    P --> T["0 unresolved tasks and 0 changes requested"]
    P --> CI["Latest commit build/tests pass"]
    A --> G["Merge checklist"]
    T --> G
    CI --> G
    G --> E["Premium enforcement"]
    E --> M["Maintainer authorized to Merge PR"]
    D["Direct push to main"] --> R["Branch Write restriction"]
    R -->|"Unauthorized"| X["Reject push"]
~~~

This is an **architectural model**, not a rule saying every plan enforces those checks by default. Without Premium, the review/build conditions in the diagram are **advisory**, requiring human accountability and proper access controls.

## 7. Configuring Built-In Checks in a Bitbucket Cloud Repository

### 7.1. Preparation

Suppose the training repository has:

~~~text
Workspace ID : training-commerce
Repository   : checkout-api
Destination  : main
Source       : feature/PAY-247-discount
Merge group  : release-maintainers
Conditions   : 2 approvals, 0 open tasks, 1 passing latest build
Plan         : Tested on both Free/Standard and Premium
~~~

Configuring requires appropriate **repository administration** permissions; modifying production policies also requires team approval. Determine upfront who is allowed to **push directly** and who is allowed to **merge via PR**.

### 7.2. Cloud UI Steps

1. Open the target **workspace → repository**.
2. In the sidebar, select **More actions (…) → Settings**.
3. Under **Workflow**, select **Branch restrictions**.
4. Select **Add a branch restriction**.
5. Under **Branch or pattern**, enter `main`. Verify the rule applies to the right branch; for patterns like `release/*`, verify actual wildcard behavior.
6. Under **Branch permissions**, restrict **Write access** on `main` and **Merge access via pull requests** to approved groups.
7. Open **Add merge checks** or **Merge settings**, depending on the UI.
8. Select **Minimum number of approvals = 2**.
9. Select **No unresolved pull request tasks**; add **No changes are requested** if required by workflow.
10. Select **Minimum number of successful builds for the last commit = 1**, requiring zero failed/in-progress builds per available options.
11. **If on Premium** and the goal is **mandatory blocking**, enable **Prevent a merge with unresolved merge checks**.
12. Select **Save**, re-open the rule to **verify each setting**, and confirm you did not create duplicates or conflicts with other rules.

On **Free/Standard**, step 11 is absent: the approvals/tasks/build items in steps 8–10 are **advisory**. Never tell the team the server guarantees blocking merges simply because thresholds were saved.

**UI navigation note:** Atlassian pages sometimes label this area **Add merge checks** and sometimes **Merge settings tab**. Always verify the rule title and target branch after saving.

### 7.3. Merge Permissions vs. Direct Write Permissions

For real protection:

- **Write access on `main`**: restrict as tightly as possible; disallow direct pushes for all developers if requiring PRs.
- **Merge access via pull requests**: grant to maintainers or an approved group.
- **Developer Repository Write**: still allows pushing to feature branches when branch restrictions permit.
- **Admin and service accounts**: inventory separately, as automated accounts can receive overly broad privileges.

**Never test policies by running `git push --force` on `main`.** Use a test branch and test accounts; for production rules, verify through admin review and approved tests.

## 8. How to Verify: Warning vs. Blocked Behavior

Configuration is one thing; verifying **behavior on a test PR** is what shows whether conditions are truly enforced.

### 8.1. Preparing a Test PR Without Touching Production Code

1. In a **dedicated training repository**, create a `feature/test-merge-check` branch from `main`.
2. Create a small documentation commit, e.g., updating a test README.
3. Push to Bitbucket and open a PR into `main`.
4. Leave the PR with zero approvals, or intentionally leave **one unresolved task**.
5. Open the PR page and observe the **Merge checklist** using an account with **valid merge permission**.

Example commands to create a branch and local commit in a **training repo**:

~~~bash
git status --short --branch
git fetch origin
git switch -c feature/test-merge-check origin/main

# Create or edit a documentation file in the training repo, then:
git add README.md
git diff --cached
git commit -m "docs: verify merge policy behavior"
git push -u origin feature/test-merge-check
~~~

These commands are **illustrative**—they will not succeed if `README.md` does not exist or has no changes; make a safe real edit in the test repo. Do not switch branches when uncommitted work exists without saving it first.

### 8.2. Expectations per Configuration

| Test PR Configuration | Approvals | Latest CI | Expected Result |
| --- | --- | --- | --- |
| Free/Standard, recommended | 0/2 | No build yet | Shows warning; authorized user can still merge |
| Premium with enforcement **off** | 0/2 | No build yet | Shows warning; not blocked by built-in checks |
| Premium with enforcement **on** | 0/2 | No build yet | PR merge **is blocked** |
| Premium enforced | 2/2 | Build failed | PR merge **is blocked** by build |
| Premium enforced | 2/2 | Build passed, task open | PR merge **is blocked** by task |
| Premium enforced | 2/2 | Build passed, no tasks/Changes requested | Checks may pass; still requires permission and no conflicts |
| Any plan, user blocked from merge by branch restriction | All checks green | Build passed | Cannot merge due to **permissions**, not checks |

**Do not perform an actual merge** solely to prove Free/Standard permits improper merges. Use the training repository's UI/checklist to inspect the button/dialog state and stop before confirming Merge; if your organization requires an end-to-end merge test, use a dedicated test branch, reversible commits, and an explicitly assigned owner.

### 8.3. Recording Verification Evidence

~~~text
Test repository:
Confirmed Cloud plan:
Target branch/pattern:
Branch restrictions Write/Merge:
Minimum approvals:
No changes requested:
No unresolved tasks:
Minimum successful builds for last commit:
Prevent a merge with unresolved merge checks: ON/OFF/unavailable
Tester has merge permission?: Yes/No
PR status and last commit SHA:
Actual checklist:
Merge button: warning or blocked?
Conclusion: recommended / enforced / blocked by permission
~~~

Evidence must record the **actual plan and toggle state**, rather than merely writing "merge checks exist." Never store tokens, passwords, sensitive info, or private source code in reports.

## 9. Connecting Bitbucket Pipelines, External CI, and Runners

### 9.1. Build Checks Read Statuses; They Do Not Run Tests

A "**Minimum number of successful builds**" merge check **does not trigger test jobs on its own**. It only reads build/commit statuses posted to Bitbucket by a CI system.

Build status sources can be:

- **Bitbucket Pipelines** running tests in the cloud.
- **Jenkins/Bamboo** or external CI posting build statuses to Bitbucket.
- An integration using the **commit status REST API** with required permissions.

If no build status exists for the **last commit**, "at least 1 successful build" will fail. Likewise, a failed build status must be addressed per active rules; never cite a green status on an older SHA as proof the PR is green.

### 9.2. Pipelines Example for PRs

Suppose a Node.js repo has `package-lock.json` and an `npm test` script:

~~~yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: Validate pull request
          script:
            - npm ci
            - npm test
~~~

When a PR updates and matches the trigger, Pipelines runs and attaches a build status to the commit via Bitbucket's mechanism. With a merge check requiring **1 successful build on last commit**, verify:

1. Pipelines is **enabled** and the configuration file is valid.
2. The current PR triggers the right pipeline, not just a pipeline on another branch.
3. The build status attaches to the **latest commit** Bitbucket evaluates.
4. No **failed** or **in progress** build remains that causes the check to fail.
5. Self-hosted runners (if used) are online, match labels, and have required permissions/network access to dependencies.

**Runners do not decide merge permissions.** Runners only execute jobs; **merge checks** evaluate the returned build results. If CI hits a network outage, Premium-enforced rules can stall PR merges, so establish a CI fix workflow or approved exception path—never disable the entire policy just to relieve temporary congestion.

### 9.3. Spoofed Build Statuses or Wrong-SHA Statuses

When integrating external CI:

- Grant build-status update credentials only to trusted CI systems.
- Verify webhook URL, repository ID, branch, and **commit SHA**.
- Prevent untrusted actors from posting "SUCCESS" statuses to arbitrary commits.
- Name build status/CI keys clearly so reviewers know which tests ran.
- If changes require production deployment, check deployment permissions and separate approvals; never treat a green build as deployment authorization.

## 10. Reviews, Draft PRs, and Source Branch Updates

### 10.1. Draft Is Not a Merge Shortcut

**Draft PRs** indicate code is not ready to be reviewed for merging. Switching a draft to **Ready for review** does not create approvals, resolve tasks, or turn CI green. Once Ready, applicable merge checks must be satisfied prior to merging per plan and rule behavior.

### 10.2. Request Changes and Tasks

Reviewers can select **Request changes**, open **tasks**, or post ordinary comments. Commenting "Please fix" alone **does not create** a `Changes requested` review status. **No changes are requested** checks reviewer status, whereas **No unresolved pull request tasks** checks the task list. Enable **both** to avoid missing formal action items.

### 10.3. When the Source Branch Receives New Commits

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant B as Bitbucket Cloud
    participant CI as CI / Pipelines
    participant R as Reviewer
    D->>B: Push new commit to feature
    B->>CI: Trigger pipeline per config
    B-->>R: Diff updates
    CI-->>B: Build status for new SHA
    B->>B: Re-evaluate merge checks & reset approvals per config
    R->>B: Re-review/Approve once code passes
    B-->>D: Updated checklist
~~~

**Verification needed:** after a PR receives new commits, inspect **current approvals**, **Changes requested**, **tasks**, and **last commit build**. Never rely solely on a green icon in the PR list and ignore the checks panel.

## 11. Custom Merge Checks at Workspace, Project, and Repository Levels

When built-in checks cannot express an enterprise policy, you can build an **Atlassian Forge custom merge check**. Examples:

- Require a release ticket in **Approved for Release** status.
- Block changes to sensitive files without sign-off from a security owner.
- Verify API contract compatibility or dedicated security test reports.
- Check that version/manifest files match release artifacts.

**High-level workflow:**

1. Build and install a **Forge app** providing the custom merge check per Atlassian documentation.
2. Go to **Custom merge checks** under Workflow settings for the target resource.
3. Select the check exposed by the app and bind it to a **target branch/pattern**.
4. Choose the configuration scope: **repository**, or on Premium **project/workspace**.
5. If blocking merges is needed and the workspace uses Premium, toggle **required** on the check.
6. Test one failing PR and one passing PR in a training repository.

### Inheritance Scope and Operational Impact

| Level | Scope of Impact | Notes |
| --- | --- | --- |
| Repository | PRs targeting branches matching the rule in that repo | Can select checks provided by the Forge app |
| Project (Premium) | PRs across repositories within the project | Managed by project administrators |
| Workspace (Premium) | PRs across projects/repositories in the workspace | Very wide blast radius; requires change management |

A **required** check at the workspace level is inherited and cannot be disabled at lower levels. A **not required** check still executes and reports results but **does not block merges**. Enabling the same check at multiple levels can generate independent evaluations; avoid unintentional duplicate configurations.

For **pre-merge** checks, evaluation runs on PR update events; for **on-merge** checks, evaluation may run when the user triggers Merge. Never design CI assuming all custom checks execute at the same lifecycle moment.

## 12. Permission Rollout and Safe Policy Changes

In production environments, enabling enforcement can pause many PRs lacking reviews or builds. Plan the rollout:

1. **Inventory:** audit repositories/destination branches, open PRs, CI health, build latency, and admin/service account permissions.
2. **Design:** choose approval counts, default reviewers, tasks, Changes requested, last commit builds, and behind limits based on real risk.
3. **Test:** use a training repository or test branch; verify warning vs. blocked behavior matches expectations.
4. **Configure permissions:** restrict direct pushes and Merge via pull requests; audit bots and tokens.
5. **Configure checks:** select built-in checks; enable Premium enforcement if blocking is intended.
6. **Communicate:** document approvers, valid exceptions, CI owners, and how to handle failed builds.
7. **Roll out:** monitor blocked PR rates, review turnaround, flaky builds, and support requests.
8. **Review:** after one release cycle, tune thresholds without baselessly lowering security standards.

### Reference Policy Template

~~~text
Policy name: Protected-main
Required plan to enforce: Bitbucket Cloud Premium
Target: main
Direct push: restricted via branch restriction
Merge via PR: release-maintainers group
Minimum approvals: 2 (author self-approval excluded)
Default reviewer approvals: >= 1 (if needed by team structure)
No changes requested: ON
No unresolved PR tasks: ON
Successful builds on last commit: >= 1, zero failed/in progress
Maximum commits behind destination: per approved threshold
Reset approvals on source modification: ON (Premium)
Keep approvals if no diff changes: per risk and policy
Prevent a merge with unresolved merge checks: ON (Premium)
Exceptions: via formal approval workflow and audit log
~~~

**This is a template policy, not a mandatory configuration for every repository.** A simple documentation repo may need a different build rule; payment-handling code or critical infrastructure may need extra approvals, security scans, and change approvals.

## 13. Practical Case Study: Same Checks, Two Different Outcomes

**Context:** Team `team-commerce` runs private repo `checkout-api`. PR `feature/PAY-247-discount → main` has:

~~~text
Configured:
  Minimum approvals = 2
  No changes requested = true
  No unresolved PR tasks = true
  Successful builds on last commit >= 1

Actual state:
  Lan: Approved
  Huy: Changes requested
  Open tasks: 1
  Build on last commit: failed
  Operator: member with Merge via PR access
~~~

### 13.1. Case A: Cloud Standard

The admin saved the merge checks, but Premium enforcement is absent. The PR shows **warnings** for approvals, Changes requested, tasks, and builds. Because the operator holds merge permission, built-in checks **do not block the Merge action**.

**Assessment:** technically **unsafe to merge**. If the team needs server-enforced blocking on these conditions, they need Premium enforcement or another supported control; **never claim Standard blocks policy violations simply because a checklist exists**.

### 13.2. Case B: Cloud Premium, Enforcement Disabled

Even when the workspace is Premium, if **Prevent a merge with unresolved merge checks** is not enabled on the applicable rule, unmet checks remain **warnings**, behaving identically to Case A for built-in checks.

**Lesson:** verify **actual configuration state**, never assume from a plan label.

### 13.3. Case C: Cloud Premium, Enforcement Enabled

The admin enables enforcement for `main`; the PR must resolve:

1. Author fixes the issue Huy flagged and pushes a new commit.
2. CI reruns on the new commit; the build must **pass** per threshold.
3. The task is resolved with verification.
4. Reviewers inspect the diff; Huy clears Changes requested or approves once satisfied.
5. Sufficient valid approvals exist per check and approval-reset settings.
6. The authorized merger inspects the final checklist before clicking Merge.

If the PR stays blocked after all visible items turn green, inspect **branch permissions, other active rules, conflicts, required custom checks, draft state, and user permissions**. Never delete rules arbitrarily just to "make the Merge button appear."

### 13.4. Case D: A User Still Has Direct Push Access to `main`

Even with Premium enforced, someone merging locally in Git and pushing to `main` can cause Bitbucket to **mark the PR merged without going through the PR Merge flow**. Therefore, restrict **Write access on `main`** and govern CI/service account credentials.

## 14. Configuration Troubleshooting Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| PR missing approvals can still merge | Free/Standard, or Premium enforcement off | Check plan and **Prevent a merge...** on the active rule |
| Premium has checks yet only shows warnings | Active rule lacks Prevent a merge..., or check targets wrong branch | Re-open **Branch restrictions** and inspect settings |
| Cannot see Prevent a merge... toggle | Not on Premium, lacking permissions, or UI differences | Verify plan/permissions and consult Cloud docs |
| PR has enough approvals yet cannot merge | Changes requested, open tasks, build failure, behind limit, custom check, or branch permission | Inspect every item of the merge checklist and branch restrictions |
| Author self-approves yet 2-approval check stays red | Self-approval excluded from minimum approvals | Ask an eligible independent reviewer to review |
| Feature branch build is green yet check stays red | Commit status doesn't match last PR SHA, another failed/in-progress build exists, or CI integration error | Open PR **Commits/Builds**, inspect last commit and job statuses |
| No build status present | Pipelines disabled, trigger mismatch, runner offline, or CI didn't post | Fix CI/config; never post fake success statuses |
| Approvals vanish after a push | Premium reset approvals is enabled | Request re-review on the new diff |
| Task replied to yet remains unresolved | Comments do not resolve tasks automatically | Reviewer/author resolves the task per workflow |
| Check requires zero Changes requested yet bot thinks it passed | Bot read stale event, reviewer status stale, or API cache | Query current PR state and inspect review status |
| Custom check warns without blocking | Check set to **not required** or non-Premium plan | Check config scope, required attribute, and Forge app |
| Workspace policy missing on repo | Custom check branch selector mismatch, permissions, or inheritance needs review | Check workspace/project/repository scopes |
| PR marked merged despite red checks | Likely merged locally and pushed directly to destination | Inspect commit graph/audit logs and restrict `main` Write access |
| User cannot merge despite all green checks | Missing Merge via pull requests; blocked by branch restriction | Check permissions rather than disabling checks |
| Draft PR cannot merge | Draft has not been marked Ready | Mark as ready once complete, then evaluate checks |
| Many PRs blocked by flaky tests | Unstable CI or poorly scoped check threshold | Fix flakiness/runners; adjust policy with approval |

## 15. Self-Check Questions

1. Cloud Standard configured "Minimum number of approvals = 2." When a PR has only one approval, is an authorized merger **always blocked**?
2. Cloud Premium configured checks, but **Prevent a merge with unresolved merge checks** is off. Does a failed build block merging via built-in checks?
3. How do "Require 2 approvals" and "only maintainers can merge" differ?
4. Why is restricting **direct pushes** to `main` still necessary when Premium enforcement is active?
5. Does a PR author's approval count toward Cloud minimum approvals?
6. When the source branch receives a new commit, are approvals automatically reset on every plan?
7. If Pipelines ran on an older commit while the latest commit has no build status, does **successful builds on last commit** pass?
8. Does a failing **not required** custom Forge check block merging on its own?
9. On Premium, can a child repository unilaterally disable a workspace-level required custom check?
10. Why is **No changes are requested** different from **No unresolved pull request tasks**?

### Reference Answers

1. **No.** On Standard, built-in merge checks warn without blocking users who have merge permission.
2. **No**, if enforcement on the rule is off; Premium does not automatically enforce checks.
3. The approvals check is a **review condition**; branch Merge permission defines **who is authorized to act**.
4. Because someone can merge locally and push directly to the destination, causing Bitbucket to mark the PR merged without traversing PR Merge checks.
5. **No**—author self-approval does not count toward the minimum approvals threshold.
6. **No.** Reset approvals on source branch modification is a Premium option that must be enabled per policy.
7. **No.** The check evaluates passing builds on the **last commit**, not a pass on an earlier SHA.
8. **No**; not required still runs but does not block merge solely on failure.
9. **No**; a required check inherited from the workspace cannot be arbitrarily disabled at the repository level.
10. One evaluates **reviewer status**, while the other evaluates **unresolved tasks**; comments, tasks, and review statuses are separate data types.

## 16. Bitbucket Cloud Implementation Checklist

**Policy and Plan Checks**

- [ ] Verified workspace's actual **Free, Standard, or Premium** plan.
- [ ] Inspected **Branch restrictions** matching the exact branch or pattern.
- [ ] Distinguished **recommended warning** from **Premium enforced blocking**.
- [ ] If mandatory blocking is needed, verified **Prevent a merge with unresolved merge checks = ON**.
- [ ] Audited other inherited checks or required custom checks.

**Permissions and Security Checks**

- [ ] Restricted **direct Write/push** to critical destination branches.
- [ ] Explicitly designated users/groups allowed to **Merge via pull requests**.
- [ ] Inventoried service account, bot, token, and Jenkins/Bamboo/runner permissions.
- [ ] Avoided treating merge checks as a substitute for branch, secret, or production deployment controls.

**PR Quality Checks**

- [ ] Approvals meet threshold and default reviewer requirements if needed.
- [ ] Zero **Changes requested** and zero unresolved blocking tasks.
- [ ] **Last commit** build statuses are complete and passing per check.
- [ ] Source is not behind destination beyond the configured limit.
- [ ] No Draft status, conflicts, or other merge blockers.
- [ ] After new commits, re-checked approval resets and CI statuses.

**Practical Verification**

- [ ] Tested with a sample PR in a training repository to observe warning vs. blocked behavior.
- [ ] Never test-merged on production branches or intentionally bypassed policies.
- [ ] Saved records listing rule name, plan, permissions, checklist, and test results (excluding secrets).

## 17. Summary and References

**Advisory (recommended)** and **mandatory (enforced)** are two distinct enforcement modes for merge checks:

- **Free/Standard:** built-in merge checks provide signals/warnings to reviewers and mergers; **they do not guarantee every condition is enforced**.
- **Premium:** can **enforce** when the proper option is enabled; also provides approval reset options and scoped **required custom Forge checks**.
- **No toggle replaces branch permissions:** if direct push to `main` stays open, authorized users can bypass the PR Merge flow.
- **CI and code review must evaluate the last commit**; a green build on an older commit, an author self-approval, or an open task must never be treated as satisfied.
- **Confirm policy status only after testing:** check plan, rule target, enforcement toggle, Merge checklist, and actual permissions.

Official reference documentation:

1. [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — built-in checks table, warning vs. Premium enforcement, configuration steps.
2. [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/) — restricting push and merge by branch/pattern.
3. [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/) — permissions, checks, and project-level configuration.
4. [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) — locating Branch restrictions and merge strategies.
5. [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/) — Merge checklist and merge action limits.
6. [Atlassian — Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/) — per-commit build status and Premium requirements.
7. [Atlassian — Set up and use custom merge checks](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/) — Forge, required/not required, workspace/project/repository scopes.
8. [Atlassian — Why a PR can merge despite failing enforced merge checks](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/) — local merge plus direct push bypass note, updated **21/04/2026**.
9. [Atlassian — Differences administering Bitbucket Data Center and Cloud](https://support.atlassian.com/migration/docs/differences-administering-bitbucket-data-center-and-cloud/) — differences when migrating platforms.
10. [Atlassian — Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/) — configuring and triggering CI checks.

*Currency note:* Content was verified against Atlassian documentation in **December 2026**. Product policies, configuration permissions, menu names, and plan capabilities may change; when applying to production, verify directly on your active workspace/repository and current Atlassian documentation.
