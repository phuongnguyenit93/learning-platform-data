# Roles of Developer, Reviewer, and Administrator

In the **`COLLABORATION_BITBUCKET`** module, Bitbucket is viewed as the place where a team collaborates on software development: organizing members by *workspace*, storing source code in Git *repositories*, managing *branches*, proposing changes via *pull requests* (PRs), reviewing code, and controlling the release process. Three roles regularly involved are **developer**, **reviewer**, and **administrator**. Understanding the responsibilities and permission boundaries of each role helps the team move code changes quickly while maintaining test evidence, approvals, and traceability.

> **Important distinction:** These are primarily **roles within a team's workflow**, not necessarily three fixed permission names in the Bitbucket UI. One person can hold multiple roles; the ability to view, push code, approve, merge, or modify configurations depends on effective permissions across the workspace, project, repository, branch, and merge policies. The examples below mainly follow **Bitbucket Cloud** organization; option names, merge check enforcement capabilities, and CI/CD integration methods may vary by service plan or between Cloud and Data Center.

## 1. Objectives and Collaboration Overview

After this lesson, learners will be able to:

- Distinguish between those who **create changes**, those who **evaluate changes**, and those who **manage the collaboration environment**.
- Explain the relationship among repository permissions, branch restrictions, reviewers, approvals, and merge checks.
- Execute a sample workflow from branch creation to PR, review, testing with Bitbucket Pipelines, and merge.
- Identify scenarios where a developer must fix code, a reviewer requests additional evidence, or an administrator adjusts policies.
- Apply least privilege, separation of duties, and audit-trail recording during team releases.

Key components to distinguish:

| Component | Purpose in Collaboration | Questions to Answer |
| --- | --- | --- |
| **Workspace** | Working space for managing users, groups, and collaboration resources. | Who can join, and who administers this space? |
| **Project** | Groups repositories related to a product or system. | Which repositories share the same management scope? |
| **Git repository** | Stores commit history, branches, tags, and PR sources. | Who can read, write, or configure the repository? |
| **Branch** | Isolated line of development for features, bug fixes, or releases. | Who can push code or merge into `main`? |
| **Pull request** | Space to propose, discuss, and verify changes between two branches. | Who is responsible for fixes? Who has reviewed and approved? |
| **Pipelines, runners, webhooks** | Execute tests/deployments and notify external systems of events. | Which automated results must pass before integration or release? |

Typical responsibility diagram:

```mermaid
flowchart TD
    A["Administrator: grants permissions and sets policies"] --> B["Developer: creates branch, commits, and PR"]
    B --> C["CI: runs tests and quality checks"]
    C -->|"Failed"| B
    C -->|"Passed"| D["Reviewer: reads, comments, and assesses risks"]
    D -->|"Requests changes"| B
    D -->|"Approves"| E["Checks merge permissions and merge checks"]
    E -->|"Conditions unmet"| B
    E -->|"Conditions met"| F["Merges and records change for release"]
```

The administrator establishes **conditions and guardrails**, the developer produces **change content**, and the reviewer provides **independent evaluation**. CI adds technical signals, but does not replace understanding business requirements and code impact.

## 2. Developer: Creating Verifiable Changes

### 2.1. Scope of Responsibility

A developer is responsible from receiving a requirement until the change contains enough information for others to evaluate:

1. Understand the requirement and acceptance criteria; locate relevant code before making edits.
2. Synchronize the repository and create a dedicated branch with a traceable name, such as `feature/PAY-142-validate-refund`.
3. Write code, add or update tests, and run appropriate linting/tests locally.
4. Make clear commits, push the branch to the remote, and create a PR against the target branch.
5. Describe the purpose, impact, testing approach, risks, and fallback path if deployment fails.
6. Monitor the pipeline, reply to comments, and push update commits when reviewers request changes; request re-review when needed.
7. Merge only when authorized, conditions are satisfied, and team workflow permits; monitor post-integration or post-deployment outcomes if assigned.

Example with a hypothetical repository in a team workspace:

```bash
git clone git@bitbucket.org:team-demo/payments-api.git
cd payments-api
git switch -c feature/PAY-142-validate-refund

# Edit code and add tests using the project's tooling.
git add src/refunds tests/refunds
git commit -m "Validate refund ownership before processing"
git push -u origin feature/PAY-142-validate-refund
```

The paths and directory names above are examples only; they must be replaced with the actual repository and structure. After pushing, the developer creates a PR from `feature/PAY-142-validate-refund` into `main` in Bitbucket. Do not push directly to the stable branch when the workflow requires a PR.

A quality PR should answer the following questions:

| PR Section | Example Content |
| --- | --- |
| **Problem** | The refund API does not yet verify whether the requester has rights to the transaction. |
| **Changes** | Added transaction ownership validation and appropriate response when unauthorized. |
| **Verification** | Unit tests for owner/non-owner; integration test for the refund flow; pipeline results. |
| **Impact / Risks** | May alter error codes for legacy clients; API docs and logs should be checked. |
| **Deployment / Rollback** | State configuration changes, migrations (if any), and revert/hotfix plan per process. |

A PR should be scoped small enough to review effectively. Mixing access-control fixes with reformatting hundreds of unrelated files makes it hard for reviewers to spot genuine risk. Never put tokens, passwords, personal data, or secret values into commits, CI logs, or PR descriptions.

### 2.2. Permission Boundaries of a Developer

Repository **write** permission generally allows contributing code within the granted scope; it **does not automatically mean** permission to modify all administrative settings, nor does it guarantee direct push or merge access to protected branches. Branch restrictions and merge checks may impose further limits. When a push to `main` is rejected, the proper response is to create a branch/PR or ask an administrator about the workflow—not to look for ways to circumvent policy.

If a pipeline fails, the PR author is responsible for investigating their changes, reproducing the failure where possible, and pushing a fix. For CI infrastructure failures, the author provides logs and context to the runner/pipeline owner instead of assuming every failure stems from source code.

## 3. Reviewer: Independent Evaluation and Actionable Feedback

### 3.1. What Does a Reviewer Check?

Reviewers read PRs to reduce risk when integrating code. Invited reviewers may be teammates, component owners, security specialists, or domain experts. Sufficient **read access** is required to review; commenting/approving and merging are distinct capabilities per system configuration and should not be inferred merely from the label "reviewer".

Good evaluation relies on requirement context, not just whether a diff looks tidy:

| Perspective | Guiding Questions |
| --- | --- |
| **Functional correctness** | Does the code meet acceptance criteria? Are error cases, empty data, duplicate requests, or concurrency edge cases missed? |
| **Security** | Are server-side authentication/authorization checks present? Are secrets exposed, sensitive data logged, or unvetted dependencies introduced? |
| **Stability** | Does it change API contracts, compatibility, transactions, retries, or performance? |
| **Testing** | Do tests prove both new behavior and failure cases? Does a green pipeline match the actual change? |
| **Maintainability** | Are naming, structure, documentation, error messages, and observability clear? |
| **Operations / Release** | Are there migrations, feature flags, permission changes, environment variables, or rollback procedures needing confirmation? |

For example, in the refund PR, a reviewer does not just confirm that the test "user A refunds A's transaction" passes. The reviewer must also ask: **can user B call the API to refund user A's transaction?** Such negative cases are often more critical than happy-path tests.

### 3.2. Feedback and Decisions

A useful comment pinpoints the location, risk, and condition to resolve:

> "The authorization check currently relies on `userId` from the request body. Can we use the server-authenticated identity and add a test where user B accesses A's transaction?"

Reviewers can ask questions, suggest improvements, request critical fixes, or signal approval once sufficient evidence is present. Button names and review states may vary by Bitbucket version. Distinguish between:

- **Comment:** discussion or observation; a comment alone does not necessarily block merging.
- **Change request / unresolved task:** defines required work; automatically blocks merging only if the corresponding check policy is configured and enforced.
- **Approval:** the reviewer indicates approval of the reviewed version; approval **does not automatically merge**, does not replace testing, and may need re-evaluation when commits change.

When spotting a serious issue, reviewers should explain the concrete consequence and ask the author to address it before merging. When technical disagreements arise, both sides rely on requirements, reproducible examples, performance data, coding standards, or component owner input—never turning review into personal conflict.

### 3.3. Responsibilities Outside the Reviewer's Scope

A reviewer is **not expected by default** to rewrite features for the author, administer repository permissions, or operate pipelines. Reviewers should also never approve an unread PR simply because the author says "CI is green". Conversely, reviewers should not hold up PRs indefinitely over personal formatting preferences not codified in team standards; comments should separate mandatory fixes from optional suggestions.

## 4. Administrator: Protecting the Collaboration Space and Release Integrity

### 4.1. Administrative Tiers

In Bitbucket, administrative scope is typically divided by where permissions are granted: **workspace**, **project**, and **repository**. Exact role names and permissions may vary across editions, but the permission principles remain consistent:

| Scope | Typical Responsibilities | Example Decisions |
| --- | --- | --- |
| **Workspace** | Manage members/groups and shared settings permitted across the workspace. | Which groups may join the development workspace? |
| **Project** | Apply organization, permission grants, or policies across repositories within a project, where supported. | Which repositories can the payments service team access? |
| **Repository** | Manage access permissions, branch restrictions, integrations, and PR/CI/CD settings within a repository. | Who has permission to merge into `main`? What are the approval conditions? |

Because an individual can receive permissions at multiple tiers, troubleshooting requires checking **effective permissions** along with target branch restrictions. "Being an admin on one repository" does not automatically mean "administering every workspace".

### 4.2. What Administrators Need to Configure

**Permissions and branch policies.** Grant access by group/role and revoke access when members change duties; restrict administrative and write permissions on critical repositories. Protect `main` and release branches with appropriate branch restrictions: limit who can push/merge and direct changes through PRs.

**Merge checks.** Define merge conditions: minimum approvals, resolved review tasks, build/test status, or other plan-supported checks. Verify the **actual enforcement level** of each condition in the live configuration: in some contexts a condition only warns, in others it blocks merging, and enforcement capability may depend on plan/options. Do not assume that merely displaying a check makes it impossible to bypass.

**Bitbucket Pipelines and runners.** Manage CI/CD execution capability, access to configuration variables/secrets, self-hosted runners if used, deployment policies, and environment access permissions. Pipelines are typically defined in `bitbucket-pipelines.yml` and run per branch, PR, or configured event. A runner is a job execution environment; administrators must watch its system privilege boundaries and lifecycle. A passing build serves as supporting evidence for a merge decision, not proof that the entire system is secure.

**Webhooks and integrations.** Configure events sent to work-tracking, notification, testing, or deployment systems. Use HTTPS, webhook authentication secrets/signatures where supported, restrict destinations, and monitor delivery failures. Never put access tokens in public URLs, commits, or logs.

**Security and recovery.** Apply least privilege, multi-factor authentication or organizational identity policies where available, manage access tokens and SSH keys, audit permissions periodically, review available activity logs, and prepare procedures for secret exposure or revert/hotfix scenarios. Auditing, SSO, and advanced controls also depend on the platform and deployment plan.

Administrators establish protective mechanisms, yet should not unilaterally certify the business correctness of every PR without performing an actual review. Technical permission to alter policies is not equivalent to team sign-off on an exception.

## 5. Distinguishing Job Roles from System Permissions

A common mistake is saying "reviewers can merge" or "developers cannot merge" as if these were fixed properties of Bitbucket. In reality, teams must design **both responsibility assignments and technical permissions**.

| Action | Developer | Reviewer | Administrator |
| --- | --- | --- | --- |
| Read code and history | Needs read permission to work. | Needs read permission to review. | Depends on granted scope. |
| Push to feature branch | Common when holding write access. | Can do so if also holding write access and assigned fixes. | Not a default responsibility. |
| Create PR | Usually the change author. | Can create PRs for their own work. | Can create PRs when participating in development. |
| Comment/approve PR | Can comment on others' PRs if permitted; should not self-approve own changes under separation of duties. | Core duty: read, comment, approve/request changes. | Only when genuinely reviewing and appropriately permitted. |
| Merge into protected branch | Only when authorized and required checks pass. | Approval does not automatically grant merge permission. | Depends on permissions and policy; exceptions must be controlled. |
| Modify permissions, branch restrictions, merge checks | Usually submits requests to an administrator. | Proposes added controls when risks are spotted. | Core administrative duty within granted scope. |
| Manage runners, webhooks, CI/CD secrets | Helps author and troubleshoot pipelines per granted permissions. | Reviews the impact of pipeline changes. | Manages infrastructure/integration configurations and access per assignment. |

A small team can be designed where the same person both develops and administers the repository. However, for production branches or sensitive changes, maintain an **independent reviewer**, a clear exception-granting process, and decision logs. If authors are allowed to self-merge, that must be an explicit policy choice, not an unintended default.

## 6. End-to-End Scenario: Updating the Refund API

Suppose the `Payments` team manages repository `payments-api` in Bitbucket. Requirement `PAY-142`: block refunds executed by anyone other than the transaction owner. The stable branch is `main`, the team runs tests via Bitbucket Pipelines, and PRs require review before merging.

**Step 1 — Administrator prepares the workflow.** The development team has permission to contribute to feature branches; `main` is protected. The administrator configures PR rules and merge checks supported by the plan, such as requiring at least one independent reviewer approval, resolving critical tasks, and passing CI. These rules are agreed upon before PRs arrive, avoiding ad-hoc changes just to push a merge through.

**Step 2 — Developer creates the PR.** The author creates a branch, adds server-side authorization checks, writes a test where user B attempts to refund A's transaction, pushes the code, and opens a PR. The PR description notes API response changes, tests run, and post-deployment error monitoring.

**Step 3 — Automated checks run.** The pipeline can run lint, unit tests, integration tests, dependency checks, or build steps. If a test fails, the author inspects logs, identifies the cause, and updates the branch. If a runner loses connectivity, the CI owner troubleshoots the runner; reviewers must not treat an unexecuted build as a passing build.

**Step 4 — Reviewer evaluates.** The reviewer reads the diff and context, verifying unauthorized cases, race conditions, error responses, and test sufficiency. Finding missing negative tests, the reviewer leaves a clear comment specifying the behavior to prove; the author adds the tests and requests re-review. The reviewer approves once risks are addressed.

**Step 5 — Merge and release.** An authorized merger checks the PR status at merge time: the latest commit has been reviewed, relevant CI passed, and required conditions are met. After merging, deployment can proceed via Pipelines/runners or another configured system. The team monitors error metrics, links the PR to the requirement, and keeps a revert plan ready if an incident arises.

Example of an **illustrative policy** (not a configuration file to paste directly into Bitbucket):

```text
Repository: payments-api
Protected branch: main
Direct push: allowed only for authorized principals per workflow
Pull request: used to discuss and integrate changes into main
Review: minimum 1 independent approval before merge
Checks: required tasks completed; CI tests passing
Deployment: secrets provided only to environments/jobs that need them
Exception: owner confirms, logs rationale, and conducts post-incident review
```

Every organization must verify desired policies against actual permissions, check statuses, and capabilities **truly enforced** in the Bitbucket edition in use.

## 7. When Workflow Issues Arise, Who Handles Them?

| Situation | Primary Owner | Appropriate Handling |
| --- | --- | --- |
| PR lacks tests for error-handling branch. | Developer, upon reviewer request. | Add tests, re-run CI, reply to comment with evidence. |
| Reviewer finds an authorization bug. | Reviewer flags risk; developer fixes. | Withhold approval until behavior is fixed and verified. |
| Author pushes directly to `main` despite PR policy. | Administrator and repository owners. | Verify effective permissions, configure/adjust branch restrictions, and handle commit per policy. |
| Pipeline fails because runner is offline. | CI/runner owner, often coordinating with administrator. | Check connectivity, permissions, config, and runner logs; re-run once environment stabilizes. |
| Reviewer approved, yet PR still cannot merge. | Author or authorized merger checks; admin assists if configuration-related. | Check for unmet checks, unresolved tasks, missing permissions, or new commits needing re-review. |
| Secret accidentally appears in commit/logs. | Discoverer reports immediately; admin/security coordinates with author. | Revoke or rotate secret, restrict access, remediate history/logs per security runbook; do not merely delete lines in a new commit. |
| Emergency release must bypass standard flow. | Incident commander and authorized approvers per policy. | Use logged hotfix/exception workflow, restrict operators, run minimum essential tests, and conduct post-incident review. |

## 8. Practical Checklists by Role

**Developer — before requesting merge**

- [ ] Branch and PR are linked to a requirement, with a clearly scoped diff.
- [ ] Tests cover both normal paths and critical error/risk cases.
- [ ] No secrets, personal data, or production configs exposed in commits/logs.
- [ ] Impact, verification, and failure-handling plan described.
- [ ] Actionable comments addressed; pipeline status for the commit to be merged is valid.

**Reviewer — before approving**

- [ ] Understand business requirements and data flow of the changed code.
- [ ] Inspect edge cases, authorization, compatibility, and data safety.
- [ ] Evaluate tests and CI results; never assume "green CI" means bug-free.
- [ ] Leave clear, actionable comments; separate merge blockers from optional suggestions.
- [ ] Approve the exact version reviewed; request re-inspection if the diff changes significantly.

**Administrator — periodic review**

- [ ] Permissions granted per actual need; accounts leaving the team are revoked.
- [ ] Critical branches have appropriate branch restrictions and merge checks, with enforcement verified.
- [ ] Tokens, SSH keys, pipeline secrets, runners, and webhooks have owners, scoped permissions, and rotation mechanisms.
- [ ] Ability exists to inspect PR, build, merge, configuration change, and exception-handling history when needed.
- [ ] Recovery, hotfix, and secret-exposure response procedures are assigned and suitably tested.

## 9. Takeaways

**Developers** are responsible for change quality and evidence; **reviewers** provide independent scrutiny to catch issues before code reaches shared branches; **administrators** grant permissions, protect branches, and maintain safe collaboration tooling. In Bitbucket, workflow roles take full effect only when paired with right-sized repository permissions, branch restrictions, merge checks, reliable Pipelines/runners, and a traceable exception process. Clearly separating who **creates**, who **verifies**, and who **governs policy** is the foundation for sustainable team code collaboration and release.
