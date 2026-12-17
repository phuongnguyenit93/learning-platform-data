# Applying Restrictions by Branch Name or Name Pattern

In Bitbucket, development teams typically use multiple branch types: `main` for integrating code, `develop` for aggregating changes, `release/2026.12` for release preparation, `hotfix/INC-42` for urgent fixes, and `feature/PAY-142-refund` for daily work. Each type carries a different level of risk. If every member with `write` access can modify or merge into every branch, a single mistaken push can bypass pull requests (PRs), testing, and code review. **Branch restrictions** let you apply limits to **specific branch names** or **groups of branches matching a name pattern**, establishing a controlled change workflow.

This lesson belongs to the **Merge Policies** chapter of the **`COLLABORATION_BITBUCKET`** module. Learners will understand how to scope branches, set rules for writing/merging, coordinate with repository permissions and merge checks, and test actual configurations. These skills support collaboration across workspaces, Git repositories, access control, PRs, code reviews, Bitbucket Pipelines, webhooks, runners, and secure release workflows.

> **Product scope:** Examples are based on **Bitbucket Cloud** concepts and administrative flows. Action labels, available restriction types, wildcard pattern matching behavior, permission inheritance, and merge check enforcement levels may vary by version/plan. **Bitbucket Data Center** has its own UI and branch permissions model. When applying in practice, check the exact options and matching behavior supported by your environment; do not treat every example pattern here as an immutable syntax.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **exact branch name rules** from **name pattern rules**.
2. Choose appropriate restriction types for `main`, `develop`, `release/*`, and `hotfix/*`.
3. Explain the relationship between repository read/write permissions, branch restrictions, merge permissions, and merge checks.
4. Configure, re-read, and test the effect of rules using representative accounts/groups.
5. Identify mismatched patterns, overlapping rules, overly privileged bots, or CI/CD workflows improperly relying on branch names alone.
6. Establish a controlled process for rule changes and exception handling without losing traceability.

## 2. Three Distinct Control Layers

To determine whether someone is allowed to introduce code into a destination branch, evaluate at least three layers:

| Layer | Question Answered | Example |
| --- | --- | --- |
| **Repository permissions** | What baseline read, write, or admin access does the account/group have to the repository? | `PAY Developers` has `write` access to `payments-api`. |
| **Branch restrictions** | Are users with write access restricted **on selected branches**? | Only the release team can update `release/*`. |
| **Merge checks and PR workflow** | Does a PR into the destination branch satisfy required approvals, tasks, and CI/builds? | PRs into `main` require independent review and a passing build. |

No single layer replaces all the others. For instance, An has `write` access on the repository but cannot push directly to `main`; An can still create a `feature/...` branch and open a PR per policy. Even if An's PR is approved by two reviewers, if the operator lacks permission to merge into `main` or the build is still failing, the PR should not be integrated.

**Further distinction:** Prohibiting direct pushes to a branch **does not mean** PRs into that branch automatically require reviewers; review requirements are configured at the PR/merge checks layer. Conversely, having merge checks does not guarantee all direct write paths to the branch are blocked. Both must be verified together.

## 3. Exact Branch Names vs. Name Patterns

### 3.1. Exact-Name Rules

A rule for a specific branch name fits long-lived, stable branches such as:

- `main`: primary integration branch, often producing artifacts or triggering releases.
- `develop`: team integration branch if the project uses one.
- `production`: dedicated branch named by a project to coordinate releases.
- `support-lts`: long-term support branch requiring different controls than active working branches.

If you only want to protect `main`, matching **the exact name `main`** is clearer and easier to audit than a broad pattern. Do not use a pattern that might accidentally catch `main-old` or `main-backup`.

### 3.2. Name-Pattern Rules

Name patterns let you apply policies across **multiple branches sharing a naming convention** instead of creating a new rule for every release.

| Illustrative Pattern | Expected Branches in Group | Governance Meaning |
| --- | --- | --- |
| `release/*` | `release/2026.12`, `release/2.5` | Protects the release branch family. |
| `hotfix/*` | `hotfix/INC-42`, `hotfix/security-patch` | Limits urgent fixes to authorized teams. |
| `feature/*` | `feature/PAY-142-refund` | Can enforce policies on feature branches when needed. |
| `bugfix/*` | `bugfix/PAY-189` | Groups routine bug-fix branches. |
| `*` | Broad set of branches allowed by the environment's pattern rules. | Use only when scope is fully understood; high risk of unintended impact. |

These examples show **naming intent**; exactly which characters `*` matches (especially `/`), support for other wildcards, and case sensitivity must be verified in your Bitbucket version. **Do not assume patterns are regular expressions (regex).** Notations like `^release/.*$` only work if the feature explicitly supports regex; do not paste them into a wildcard-only pattern field.

### 3.3. Scope Verification Table Before Creating a Rule

Before configuring `release/*`, prepare a list of branches that **must match** and **must not match**:

| Test Branch | Desired Behavior for `release/*` | Verification Action |
| --- | --- | --- |
| `release/2026.12` | **Match** | Test or verify effective rule. |
| `release/2027.01` | **Match** | Test with future branch name. |
| `release/fix-critical` | **Match** if convention permits | Decide whether this branch truly belongs in scope. |
| `main` | **No match** | Ensure only the `main` rule applies. |
| `feature/release-notes` | **No match** | Avoid mistakenly catching feature branches. |
| `releases/2026.12` | **No match** | Avoid confusing `release` and `releases`. |
| `release` | Needs clarification | If a root branch named `release` must also be protected, add an appropriate rule. |
| `Release/2026.12` | Needs clarification | Standardize on lowercase and test actual behavior. |

**Principle:** Never assume a rule is effective simply by glancing at branch names. Bitbucket's branch selector and field descriptions define the matching behavior; testing allowed/denied actions is the final confirmation step.

## 4. Designing a Risk-Based Restriction Matrix

Consider hypothetical workspace `acme-engineering` with project `PAY`, repository `payments-api`, and three groups: `PAY Developers`, `PAY Maintainers`, and `Release Operators`. Group names are policy examples, **not** built-in Bitbucket default groups.

| Branch / Branch Group | Who Typically Authors Changes? | Recommended Protection | How Code Enters |
| --- | --- | --- | --- |
| `main` | All product teams | Restrict direct pushes, history rewrites, and branch deletion; control merge actors. | PR with required reviews and passing builds. |
| `develop` | Development team | Restrict direct pushes if used as a shared integration branch. | PR from `feature/*` or `bugfix/*`. |
| `release/*` | Release owners | Allow only approved groups to update/merge; prevent arbitrary force-pushes or deletion. | PR or traceable release workflow. |
| `hotfix/*` | Incident response team | Restrict modifiers; define emergency exception path without skipping test evidence. | Logged PR/hotfix workflow. |
| `feature/*` | Assigned developers | Allow creating and updating feature branches per repository permissions; add specific rules if needed. | PR into protected integration branch. |

This is a **policy template for discussion**, not a table to copy blindly into the UI. If your team does not use `develop`, do not create that branch just to match the table. If releases are named `release-2026-12` instead of `release/2026.12`, `release/*` will not reflect your policy; align the convention or pattern before granting permissions.

### 4.1. Separating Authors, Reviewers, and Merge Actors

For example:

- **Developer:** holds `write` permission to push feature branches, but does not push directly to `main`.
- **Reviewer:** can inspect PRs and comment; approval does not grant permission to alter branch rules.
- **Repository maintainer:** configures authorized restrictions and checks while still following policy change governance.
- **Release operator:** permitted to merge/release within release scope; does not need workspace-wide admin rights.
- **CI bot:** holds only credentials to read source and post build statuses as needed; must not receive permissions that bypass branch protection by default.

One person may wear multiple hats, but independent approval controls should be maintained for sensitive changes. Holding repository admin permission does not procedurally justify disabling restrictions to merge your own PR.

## 5. Configuring Rules in Bitbucket Cloud

The operator must have permission to manage branch restrictions on the target repository. The typical UI path is:

**Repository → Repository settings → Branch restrictions → Add a branch restriction**.

Item names may vary across UI updates. If you lack permissions, escalate to a repository administrator; do not elevate a member to workspace admin just so they can protect a single branch.

### 5.1. Example Configuration for `main`

1. Open the correct workspace and repository, e.g., `acme-engineering/payments-api`.
2. Go to **Repository settings** and **Branch restrictions** (or equivalent section).
3. Choose to add a restriction; in the scope selector, choose **exact branch name** `main`.
4. Select the desired restriction types: control **who can write/push** or **who can merge** if supported by your plan; review branch deletion/history rewrite protections where available.
5. Assign only the intended users/groups to each restriction type where configurable. Avoid adding the entire developer group to direct-push exceptions.
6. Save, then **re-open** the configuration to verify the branch name, restriction types, and target users/groups.
7. Check **Merge checks** for the same repository/destination branch and configure approvals, tasks, or builds per supported policy.
8. Test with representative accounts on a **test repository** or a test branch designed to simulate the policy.

Do not assume every screen exposes all restriction types or behaves identically across every plan. If delete or force-push protection is unavailable, document the gap and consider compensating controls approved by governance.

### 5.2. Example Configuration for `release/*`

1. Agree on a **naming convention**: `release/<version>`, e.g., `release/2026.12`.
2. Create a new restriction and choose the **branch name or pattern** field or equivalent.
3. Enter `release/*` once matching behavior is verified on your Bitbucket version.
4. Select appropriate restrictions: who can write, who can merge, and protections against destructive actions if available.
5. Assign `Release Operators` or `PAY Maintainers` according to responsibility; avoid using a single full-access bot account.
6. Save and verify **both existing release branches and future planned branches**.
7. Audit general rules and exceptions applying to the same branch names before considering the setup safe.

Name patterns carry forward to future releases without editing rules each time, **provided** new branches follow the convention and actually match the pattern. That is the core value of pattern-based restrictions.

### 5.3. Policy Specification Sheet Before Entering UI Settings

A standardized specification document might capture the intent as follows:

~~~yaml
# POLICY specification example, NOT a YAML file importable into Bitbucket.
repository: acme-engineering/payments-api
rules:
  - match_type: exact
    branch: main
    direct_push: restricted
    merge_group: PAY-Maintainers
    prevent_history_rewrite: desired
    prevent_delete: desired
    pull_request_checks:
      - independent_review
      - passing_build
      - review_tasks_resolved
  - match_type: pattern
    branch: "release/*"
    direct_push: restricted
    merge_group: Release-Operators
    prevent_history_rewrite: desired
    prevent_delete: desired
notes:
  - "Verify actual enforcement capabilities in the active Bitbucket plan."
  - "Do not store secrets or sensitive personal account lists here."
~~~

Do not mistake this specification document for `bitbucket-pipelines.yml` or a config file read automatically by Bitbucket. Administrators must configure the **actually supported** options in the UI, test them, and record the results.

## 6. Verifying Patterns and Effective Rules

An unverified configuration can lead administrators to **believe a branch is protected** when in reality the pattern fails to match or an exception is overly broad.

### 6.1. UI Verification

After saving, verify:
- Are the branch name or pattern entered accurately?
- Does this rule belong to the **correct repository**, or did the administrator open the wrong repo?
- Is the restriction type **write/push**, **merge**, **delete/history rewrite**, or another type?
- Is the allowed user/group list accurate, free of departed members or overly broad bots?
- Do any other rules also apply to `main` or `release/2026.12`?
- Are **merge checks** configured separately and actually enforced?
- Are future branch names enforced by convention, or could someone create `rel/2027.01` and accidentally bypass `release/*`?

**Overlapping rules:** If the same branch matches `release/*`, `*`, and an exact-name rule, do not guess which rule "wins." Read the combined behavior in your version's documentation and test with a user outside exception lists. Simpler policies with minimal overlap are easier to audit.

### 6.2. Testing Across Different Identities

Set up a **test repository** with an administrator and at least two representative accounts or groups. Create `main` and `release/test-policy` branches containing dummy data, then verify:

| Test Case | Identity | Action to Test | Expected |
| --- | --- | --- | --- |
| A | Regular developer | Direct push to a protected branch | **Blocked** per configured policy. |
| B | Regular developer | Push `feature/test-policy` branch | **Allowed** with write permission and no other restrictions. |
| C | Regular developer | Open PR from `feature/test-policy` to `main` | **Allowed to propose**, does not imply permission to merge. |
| D | Reviewer/maintainer | View and review PR into `main` | Works per permissions and review process. |
| E | User with merge permission | Merge PR missing required checks | **Blocked** if corresponding checks are configured and enforced. |
| F | User with merge permission | Merge PR meeting all checks | **Allowed** with sufficient permissions and no conflicts. |
| G | Regular developer | Push to `release/test-policy` | **Blocked** if `release/*` pattern is applied properly. |
| H | Release operator | Operate on `release/test-policy` | Only authorized actions **allowed**; other checks still apply. |

**Test write/destructive actions only on controlled test repositories or test branches**; never push dummy commits, force-push, or delete production `main` to "test." Record UI states and server messages in the test environment. A single `git push --dry-run` is insufficient proof that all server-side restrictions will execute on a real write.

### 6.3. Read-Only Git Commands to Inspect Branch Names

~~~bash
# Confirm remote before operating.
git remote -v

# Fetch actual branch list on the server.
git ls-remote --heads origin

# Update remote-tracking refs and list branches named release.
git fetch origin
git branch -r --list 'origin/release/*'

# Verify a branch name is valid Git ref syntax.
git check-ref-format --branch release/2026.12
~~~

These commands help detect **naming or remote mistakes**, but **do not check or prove Bitbucket policies are enforced**. In fact, a syntactically valid Git branch name can still be blocked from creation or push by Bitbucket permissions and branch restrictions.

If Git reports `remote rejected` or `pre-receive hook declined` on push, inspect the specific message, account permissions, and branch restrictions. Never assume having `release/` in a branch name automatically grants release permissions.

## 7. Combining Merge Policies with PRs and Merge Checks

Branch restrictions primarily govern **who can do what on the destination branch**; PRs and merge checks govern **the conditions required before integrating changes into that branch**.

~~~mermaid
flowchart TD
    A["Developer pushes feature/PAY-142"] --> B["Open PR into main"]
    B --> C{"Permitted to view/create PR?"}
    C -->|"No"| X["Adjust repository permissions to proper scope"]
    C -->|"Yes"| D["Reviewers inspect diff and tasks"]
    D --> E["CI runs tests on required revision"]
    E --> F{"Approvals, tasks, builds pass?"}
    F -->|"No"| G["Fix code or provide evidence"]
    G --> D
    F -->|"Yes"| H{"Operator permitted to merge into main?"}
    H -->|"No"| Y["Hand off to maintainer/release operator"]
    H -->|"Yes"| I["Merge per configured policy"]
~~~

Remember that **merge checks may be advisory or enforced depending on plan/configuration**. Before relying on them as a security gate, administrators must test a **non-compliant** PR in a test environment to confirm whether the system actually blocks it.

### 7.1. Why Blocking Direct Pushes Is Not Enough

A PR might:
- Lack review by an engineer with domain expertise.
- Still have unresolved security tasks.
- Have a failed pipeline or one that hasn't run on the final commit.
- Contain high-risk secret or runner configuration changes.
- Conflict with the destination branch.

If a team only prohibits direct pushes without establishing a review process, a maintainer could merge low-quality PRs into `main`. Conversely, if reviews are required without restricting direct pushes, anyone with write access could push code directly (unless blocked by policy). Both layers must work together.

### 7.2. Source Branch vs. Destination Branch

A common mistake is placing restrictions on `feature/*` because PRs are opened **from** `feature/*`, when the actual intent is to protect `main` where PRs **merge into**. Choose based on your objective:

- To **protect code in `main`**: target the rule at `main`.
- To **prevent developers from pushing to any `release/*`**: use a pattern matching release branches.
- To **restrict creating or editing feature branches**: apply dedicated `feature/*` rules only with clear justification; avoid disrupting normal development.

A PR from a **fork** must also obey the **destination repository's** rules upon merge. Push permission on a fork does not grant merge permission on the upstream repository, and merge checks still evaluate.

## 8. Protecting Pipelines, Webhooks, and Runners by Branch

Branch names are frequently used in CI/CD conditions; therefore, branch naming and branch restrictions directly affect release safety.

Example pipeline selection by branch in `bitbucket-pipelines.yml`:

~~~yaml
# Illustrates Bitbucket Pipelines branch selection syntax.
# Actual scripts and deployment steps must match the project.
pipelines:
  branches:
    main:
      - step:
          name: Test main
          script:
            - ./scripts/test.sh
    'release/*':
      - step:
          name: Validate release
          script:
            - ./scripts/test-release.sh
~~~

This is a **pipeline trigger condition**, **not a branch restriction**, and grants no merge permissions. Pattern matching in Pipelines may differ from branch restrictions; never assume they are identical. Before relying on this in production, verify which branches actually trigger which pipelines.

For deployment steps:
- **Separate credentials by environment**: test, staging, and production variables should not share scope.
- **Control who can edit pipeline files**: anyone with write access to `release/*` who can edit the pipeline file could attempt to alter how runners handle secrets.
- **Restrict runner privileges**: OS, network, cloud IAM, and container runtime privileges may exceed Git permissions; branch restrictions do not shrink those privileges.
- **Verify deployment permissions** where supported by your Bitbucket Cloud plan; a branch name alone does not prove the requester is authorized to deploy.
- **Authenticate webhooks**: push/merge events can trigger downstream deployments. Receivers must verify signatures, source repository, event type, commit, and release authorization before executing sensitive actions.

**Bottom line:** Never rename a branch to `release/prod` and treat that name as deployment authorization. A branch name alone is not an authorization signal; combine branch restrictions, secrets management, deployment permissions, PR/CI gates, and audit evidence.

## 9. Changing, Exempting, and Recovering Rules

### 9.1. Changing Rules Under Change Control

When a team changes branch strategy (e.g., from `release/2026.12` to `stable/2027.01`):
1. Inventory existing branches and currently active patterns.
2. Document the planned policy, allowed users/groups, and CI/CD impact.
3. Obtain approval from an authorized decision-maker.
4. Test the new pattern in a test repository; ensure there is no **coverage gap** before removing the old rule.
5. Update settings on the correct repository, recording operator and timestamp.
6. Re-verify push/PR/merge, Pipelines, webhooks, and release permissions.
7. Update team documentation, checklists, and notify responsible owners.

Do not delete the `release/*` rule before confirming `stable/*` is configured and active if legacy release branches still need protection during the transition.

### 9.2. Emergency Hotfixes and Exception Access

During severe production incidents, speed matters, yet bypassing every control can trigger a second outage. A sound hotfix process:

- Creates a hotfix branch following the naming standard from the exact commit/release base.
- Limits who can edit, performing an expedited yet expert review.
- Runs the minimal test suite relevant to the bug and security risks.
- Requires approval, exact scope, expiration time, and audit trail if temporary privileges are needed.
- Revokes exceptions, backports fixes to development branches, and conducts a post-incident review afterward.

Do not recommend turning all branch restrictions off and back on casually. If a special emergency path is mandatory, the organization must explicitly define **who** may use it, **when**, **what evidence** is required, and **when access is revoked**.

### 9.3. Documenting Configuration and Auditing

Maintain an auditable policy record:
- Workspace, project, repository, branch/pattern names.
- Restriction types and allowed groups/accounts.
- PR, reviewer, task, CI/merge check requirements.
- Requester, approver, change timestamp, and rationale.
- Verification test evidence showing rules work.
- Exceptions and expiration dates.
- Process owner responsible for periodic reviews.

Evidence may include configuration snapshots, change tickets, test results on a test repo, or built-in audit logs. Never record tokens, private keys, or secret values in audit records.

## 10. Troubleshooting Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Developer can still push directly to `main`. | Rule missing/unapplied, overly broad exception list, or operating on a different repo. | Verify repository, exact branch, restriction type, and account effective permissions. |
| `release/2026.12` is not restricted as expected. | Typo in pattern, matching works differently than assumed, or policy restricts merge only rather than write. | Check pattern and restriction type; re-test with a non-exempt identity. |
| Some release branches are blocked while others are not. | Inconsistent naming like `release-*`/`releases/*` or capitalization differences. | List real branch names, standardize naming convention, and test a match table. |
| Cannot push `feature/...` branches. | Overly broad wildcard rule, missing write access, or unexpected branch restriction. | Inspect all rules and identity; narrow unnecessary patterns. |
| PR is approved yet the Merge button remains disabled. | Missing merge permission, open tasks, failed build, conflict, or unmet check. | Inspect PR status and individual checks instead of deleting rules. |
| An administrator still cannot perform the action. | Effective permissions, branch policy, or product behavior differs from assumption. | Check admin scope, groups, settings, and version docs; never assume automatic bypass. |
| Merge succeeds yet production pipeline does not run. | Branch trigger mismatch, edited config, or runner failure. | Check pipeline file, revision, branch selector, and runner status. |
| Bot push/tag is rejected. | Read-only credential, missing scope, or unauthorized branch/tag operation. | Separate token scopes from branch restrictions; grant minimal scope only if genuinely required. |
| Unauthorized user has access to a protected branch. | Residual access via groups, tokens, access keys, or service accounts. | Audit all identities and repository permissions; revoke unused credentials. |
| After renaming convention, new branches lack protection. | Pattern not updated or scope untested. | Design and test the new pattern before changing branch creation conventions. |

When diagnosing, follow this order: **correct workspace/repository → correct branch name → pattern match → restriction type → account/group permissions → merge checks → CI/CD**. This prevents confusing local Git errors with permission errors or accidentally widening permissions to "fix" a bad pattern.

## 11. Lab: Protecting Payments Release Branches

### 11.1. Scenario

Test repository `acme-engineering/payments-api` has branches:
- `main`: stable integration branch.
- `feature/PAY-142-refund`: working branch.
- `release/2026.12`: release planning branch.
- `hotfix/INC-42`: incident fix branch.

Group `PAY Developers` can work on feature branches; `PAY Maintainers` handles `main` review and merge; `Release Operators` is authorized for release operations. The goal is to **prevent direct pushes to critical branches** without **preventing developers from opening PRs**.

### 11.2. Exercises

1. **Classify branches:** Document purpose, owner, allowed editors, and merge process for each branch group.
2. **Select names and patterns:** Create an exact rule for `main`; select patterns matching `release/2026.12` and `hotfix/INC-42` based on actual wildcard mechanics.
3. **Configure restrictions:** Use Repository settings to restrict push/merge permissions and destructive actions where supported.
4. **Configure PR/merge checks:** Set review and CI requirements for protected branches per policy and current plan.
5. **Test Developer identity:** In the test repo, confirm pushing `feature/...` succeeds while direct pushing to protected branches is denied.
6. **Test Maintainer identity:** Confirm reviewing/merging a PR into `main` succeeds only when permissions and checks actually pass.
7. **Test release pattern:** Create `release/test-policy` and verify the restriction applies; also verify `feature/release-notes` is not caught by mistake.
8. **Test CI/CD:** Verify `main` and `release/*` pipelines trigger as intended; never place production credentials in test jobs.
9. **Record evidence:** Save test results, configuration details, plan/version limitations, and accountable owners.
10. **Review exceptions:** Describe how the team handles urgent hotfixes without losing traceability or leaving temporary permissions behind after an incident.

### 11.3. Completion Criteria

| Criterion | Expected Outcome |
| --- | --- |
| **Branch scope** | Exact `main` and release/hotfix patterns are clearly defined and tested. |
| **Git permissions** | Developers can push feature branches but are blocked on critical branches. |
| **Merge permissions** | Only authorized roles can merge into target branches per policy. |
| **PR quality** | PRs missing reviews/tests are held when checks are configured and enforced. |
| **Unintended impact** | Wildcard patterns do not mistakenly block unrelated branches. |
| **Releases** | Pipelines/runners and deployments are verified independently rather than inferred from branch names. |
| **Auditability** | Policy specification, test evidence, and owners are documented. |

## 12. Branch Restrictions Deployment Checklist

**Design**
- [ ] Agreed branch list and naming convention across the team.
- [ ] Long-lived branches distinguished from short-lived branches.
- [ ] Clear decisions made on push/write, merge, and delete/rewrite restrictions per supported features.
- [ ] Wildcard patterns tested against both **must-match** and **must-not-match** cases.
- [ ] Overlapping rules and exceptions audited.
- [ ] Users/groups granted permissions following least privilege.

**Implementation**
- [ ] Correct workspace and repository opened.
- [ ] Exact/pattern rules have exact names and intended restriction types.
- [ ] Configuration saved and re-read rather than blindly trusting a Save click.
- [ ] Merge checks, review tasks, builds, and branch restrictions checked as distinct layers.
- [ ] Effectiveness tested with Developer/Reviewer/Maintainer accounts in a test environment.
- [ ] No force-pushing, deleting production branches, or disabling protection to test.

**Operations**
- [ ] Branch-related Pipelines, runners, webhooks, and deployment permissions verified.
- [ ] Process in place for changing branch conventions without introducing protection gaps.
- [ ] Owners, approvers, and emergency exception logging defined.
- [ ] Groups, bots/tokens, and authorized identities reviewed periodically.
- [ ] Plan in place for revoking temporary permissions and running post-incident audits.

## 13. Key Takeaways

Restrictions by **exact branch name** protect critical branches such as `main`; restrictions by **name pattern** apply consistent policies across branch families such as `release/*` and `hotfix/*`. Rules only have value when **patterns match accurately, restriction types are right, and effective permissions have been verified**. Do not confuse repository permissions, branch restrictions, and merge checks; combine layers so changes are reviewed, tested, and merged by authorized operators. Also govern Pipelines, runners, webhooks, secrets, and deployment permissions, because **a branch name is not an independent release authorization mechanism**.
