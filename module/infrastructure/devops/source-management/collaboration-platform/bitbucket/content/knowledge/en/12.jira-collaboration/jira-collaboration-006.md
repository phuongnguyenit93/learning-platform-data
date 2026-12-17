# Configuring Jira Status Transitions on Pull Request Merge

In a development team using **Bitbucket Cloud** and **Jira**, a requirement typically moves through stages: intake → in development → in review → integrated → deployed. For example, issue `PAY-142` requires fixing a refund authorization bug, while the pull request (PR) holds the code fix. When the PR is merged into the target branch, the team wants Jira to reflect progress without forcing developers to remember manual updates after every merge. This can be done via **transitioning directly in Bitbucket's merge dialog**, **Jira Automation**, or **workflow triggers** depending on the environment.

This lesson belongs to the **Jira and Collaboration** chapter in the **`COLLABORATION_BITBUCKET`** module. It bridges workspaces, Git repositories, branches, pull requests, code review, merge checks, Bitbucket Pipelines, webhooks, runners, and release policies: a merged PR is a **development event**, whereas Jira status is a **work management decision** governed by active workflows and permissions.

> **Scope:** This lesson focuses on **Bitbucket Cloud connected to Jira Cloud**, while also explaining differences when Jira is **Jira Data Center**. Modern Jira interfaces may call issues *work items* and projects *spaces*. Step names, permissions, automation features, workflows, and event handling depend on version/plan/configuration. Do not assume "PR merged = work deployed to production".

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Git merge**, **Jira issue status transition**, **approval**, and **deployment**.
2. Ensure Jira recognizes PRs via issue keys in branches, commits, or PR titles.
3. Choose among three mechanisms: **Bitbucket Merge dialog selection**, **Jira Cloud Automation**, or **workflow triggers**.
4. Design appropriate transitions from `In Review` to `Ready for QA` or `Done` per business workflow.
5. Verify workflow conditions, actor/rule actor permissions, validators, required screens, and automation limits.
6. Verify the setup using a test PR, audit logs, the Development panel, and negative test cases.
7. Prevent mis-transitioning issues when a PR contains multiple Jira keys, targets a non-main branch, or relates to multiple PRs.

## 2. Concepts That Must Stay Separate

| Concept | When Does It Happen? | What Must **Not** Be Inferred Automatically? |
| --- | --- | --- |
| **PR approved** | Reviewers accept the inspected changes. | Does not guarantee the PR merged; CI checks or tasks may remain unmet. |
| **PR merged** | Changes are integrated into the **target branch** in the repository. | Does not mean the artifact deployed or users see the feature. |
| **Jira issue transitioned** | Jira executes a valid **workflow transition**. | Does not verify code quality or production state. |
| **Build/test succeeded** | CI ran and passed specific conditions for a revision. | Does not replace approval, merge rights, or successful deployment. |
| **Deployment succeeded** | The deployment system recorded an artifact pushed to an environment. | Does not automatically confirm all business criteria are met. |

Example: PR `PAY-142` merges into `main` at 10:00, yet the production deployment pipeline runs later. A sound policy might transition Jira from `In Review` to **`Ready for QA`** or **`Ready for Deployment`** upon merge, moving to **`Done`** only after testing or deployment succeeds. Only if the team considers work truly finished at merge time should they select `Done`.

### 2.1. Draw the Workflow Before Building Automation

~~~mermaid
flowchart LR
    A["To Do"] --> B["In Progress"]
    B --> C["In Review"]
    C -->|"PR merged"| D["Ready for QA"]
    D -->|"QA accepted"| E["Done"]
    C -->|"PR declined / needs changes"| B
~~~

This is an **illustrative workflow**, not a set of Jira statuses present in every project. Jira only allows status changes through **transitions** defined in the active workflow, subject to conditions, validators, and permissions. If a project lacks `In Review → Ready for QA`, configuring a rule trying to jump straight to `Ready for QA` can fail.

## 3. Preparing Development Data and Access Permissions

### 3.1. Verify the Bitbucket – Jira Link

Before configuring status transitions:

1. Identify the **Bitbucket workspace** owning the repository and the **Jira site/instance** holding the issues to update.
2. For **Jira Cloud**, verify the workspace is connected to Jira via **Workspace settings → Jira** (or equivalent path), and the repository appears in the connections/DVCS area.
3. For **Jira Data Center**, verify the **DVCS connector** linked the Bitbucket Cloud workspace using an authentication mechanism supported by Jira DC.
4. Open a test Jira issue and its **Development** section; verify related branches/commits/PRs are recognized.
5. Agree on the Jira workflow admin, automation creator, and owner responsible for rule changes.

If Jira has not received PR metadata, a **PR merged** trigger cannot know which issue to transition. Never build a rule and then mask failures by granting full workspace permissions to a bot.

### 3.2. Include the Issue Key Properly from the Start

Jira associates development activity with an issue when the key appears in supported locations:

~~~text
Jira issue:      PAY-142
Branch:          feature/PAY-142-refund-authorization
Commit message:  PAY-142 Validate refund ownership
PR title:        PAY-142 Check authorization before refund
Destination:     main
~~~

When opening a PR, **put the issue key in the title or commit/branch from the outset**. Do not put `PAY-142` solely in the description or comments: detection and linking in some Bitbucket flows may not trigger just from a key in the description. If you edit the title to add the key **after PR creation**, do not assume the linking event re-processes either. Check the live Development panel before using a PR to test transitions.

Atlassian reference: [Jira issue keys do not show on Pull Request Jira tab](https://support.atlassian.com/bitbucket-cloud/kb/jira-issue-keys-do-not-show-on-pull-request-jira-tab/).

### 3.3. Permissions and Workflow Conditions

| Person/System | What to Check |
| --- | --- |
| **PR author** | Git permissions needed to create/push source branches and open PRs. |
| **Merger** | Merge permission on destination branch and compliance with branch restrictions/merge checks. |
| **User transitioning from Bitbucket** | Jira issue permissions, valid workflow transition, and product connection. |
| **Jira automation rule actor** | **Browse** issue permission, **Transition** permission, plus workflow conditions/validators for that action. |
| **Jira admin** | Permissions to create/edit workflows or automations in the required scope. |
| **Result viewer** | Jira issue and Development panel view permissions; private repo links still enforce Bitbucket permissions. |

A rule created by an admin **does not mean** the executing actor has all permissions. Jira may reject a transition if the actor lacks permissions, is blocked by a workflow condition, or the transition requires additional input.

## 4. Three Transition Mechanisms: Choosing by Need

| Option | When Is It Controlled? | Best Fit When | Key Limitation |
| --- | --- | --- | --- |
| **A. Select transition in Bitbucket Merge dialog** | The merger chooses Jira work item(s) and transition **at merge time**. | The team wants manual, context-aware decisions knowing the right status. | Acts only on linked issues; omits transitions requiring input screens. |
| **B. Jira Cloud Automation: Pull request merged** | Rule runs **after the PR merged event** arrives from the integration. | Want consistent sync, conditions, and audit logs with minimal manual work. | Must configure exact trigger, workflow, actor, conditions, and project scope. |
| **C. Jira workflow trigger** | The PR merged event is bound to **a transition inside the workflow**. | Want rules tied to the status workflow; especially useful for company-managed Jira Cloud or Jira Software Data Center. | Requires matching transition and dev tool link; less flexible than multi-branch automation rules. |

Multiple mechanisms can coexist, yet **never enable all of them for the same status change** without designing deduplication. For example, if Bitbucket Merge dialog moves an issue to `Ready for QA` while Jira Automation expects `In Review → Done`, the rule may fail because the current status already changed, or skip QA altogether.

## 5. Option A — Transitioning During PR Merge in Bitbucket Cloud

Per Bitbucket Cloud documentation, when a Jira site is linked to a Bitbucket workspace and the PR connects to a Jira work item, **the merge dialog can allow choosing work items and workflow transitions**. This is a **deliberate** action at merge time, not an auto-transition applied unconditionally to every PR.

### 5.1. Execution Steps

1. Open the Bitbucket Cloud repository and select the PR ready to merge, e.g., `PAY-142 Check authorization before refund`.
2. Inspect the **Jira work items** panel on the right and confirm issue `PAY-142`. If missing, check Jira linking and issue keys first.
3. Verify **Files changed**, review tasks, reviewer approvals, merge checks, and builds on the commit being integrated.
4. Once authorized and conditions pass, click **Merge** to open the merge dialog.
5. In the dialog, inspect the **list of linked Jira work items** and check the issues you want to transition.
6. Select a valid **workflow transition** for each issue, e.g., `Ready for QA` if that is a **transition name** offered by Jira.
7. Double-check source/destination and merge options, then confirm **Merge**.
8. Open the Jira issue and History/Activity to confirm status updated properly; keep links to the PR and merge commit.

**Important Atlassian note:** The merge screen dropdown lists **workflow transitions**, not arbitrary Jira statuses. Transitions that **require a field input screen** will not be available in this flow, regardless of whether those fields are mandatory or optional. If the desired transition is missing, inspect the workflow or transition the issue inside Jira per standard process; do not force it using admin privileges or by removing validators.

Source: [Transition Jira work items during a pull request merge](https://support.atlassian.com/bitbucket-cloud/docs/transition-jira-issues-during-a-pull-request-merge/).

### 5.2. When a PR Links Multiple Issues

A PR might relate to `PAY-142`, `PAY-155`, and `SEC-41`. Do not blindly move all three to `Done`. Before merging, the operator must evaluate whether each issue actually meets criteria:

- `PAY-142`: code complete, moved to `Ready for QA`.
- `PAY-155`: only partially fixed, remains `In Progress`.
- `SEC-41`: vulnerability discovered requiring independent sign-off; may stay `In Review`.

This is the advantage of manual selection: the merger avoids accidentally closing unfinished tasks via one PR. Conversely, it relies on **the merger performing the steps correctly**; if the team needs uniform enforcement, consider Jira Automation with strict conditions.

## 6. Option B — Jira Cloud Automation on Pull Request Merge

Jira Cloud Automation provides the **Pull request merged** trigger when Jira is integrated with a compatible source management tool. You can combine this trigger with **conditions** and the **Transition work item** action to update relevant issues.

### 6.1. Designing Rules with Safe Conditions

Example Payments team policy:

~~~text
WHEN:
  Pull request merged (development event from connected Bitbucket Cloud)

IF:
  Work item belongs to project PAY
  AND current status = In Review
  AND destination PR/branch satisfies team policy
  AND issue lacks labels/conditions forcing manual review

THEN:
  Transition work item via workflow transition: Ready for QA

AUDIT:
  Record PR, issue key, timestamp, and automation outcome
~~~

This is **policy pseudocode**, not an importable Jira YAML/JSON file. Filtering by **destination branch/repository** should only be configured if Jira Automation exposes the corresponding field/smart value in trigger context and you have verified that payload in the rule audit log. Do not guess property names inside `{{pullRequest}}`. If destination branches cannot be reliably checked in the rule, use an intermediate workflow or another verified mechanism rather than auto-closing all issues.

### 6.2. Steps in Jira Cloud

1. Sign in to Jira Cloud with permissions to configure automation for project/space `PAY`.
2. Open **Project/Space settings → Automation** (or the equivalent Automation admin page in the active UI).
3. Select **Create rule / Create automation**.
4. Select **Trigger → DevOps → Pull request merged**; confirm Jira is connected to the corresponding Bitbucket Cloud workspace.
5. Add **conditions** to restrict scope:
   - Issue belongs to project `PAY`;
   - Current status is `In Review`;
   - Other business conditions supported by the rule and verified.
6. Add **Action → Transition work item** and choose a **valid transition** to `Ready for QA` per project workflow.
7. Inspect **rule actor**, project/global scope, transition permission, and issue read permission.
8. Name it clearly, e.g., `PAY - PR merged to Ready for QA`, adding owner and condition details in the description.
9. Enable the rule after testing in a test project; open the **Audit log** to observe triggered events, condition matches, and transition outcomes.
10. Document how to disable/rollback the rule if erroneous transitions are detected.

Sources: [Jira Automation triggers](https://support.atlassian.com/cloud-automation/docs/jira-automation-triggers/), [Jira Automation actions](https://support.atlassian.com/cloud-automation/docs/jira-automation-actions/).

### 6.3. Cannot Skip Statuses Disallowed by Workflow

Suppose a workflow only has:

~~~text
To Do → In Progress → In Review → Ready for QA → Done
~~~

If an issue is in `To Do` and the rule tries jumping directly to `Ready for QA`, no valid transition may exist. The solution is not always adding a **global transition** from every status to `Done`, as that can bypass review gates.

Instead:
- Restrict the condition: run only when the issue is in `In Review`.
- Design the `In Review → Ready for QA` transition with clear conditions.
- Check whether the transition has screens/validators requiring fields or permissions.
- Check the **Audit log** when an action is rejected; a "No transitions to specified status" message usually points to a workflow or actor mismatch.
- If multiple steps must be traversed, consider **updating the workflow properly** or handling via supervised steps instead of "forcing Done".

Source: [Transition a work item with automation](https://support.atlassian.com/cloud-automation/docs/transition-an-issue-with-automation/).

### 6.4. Keeping Rules Idempotent

Integration events can arrive late, be retried, or be processed after a user manually transitioned the issue. Ensure:

- The rule **acts only on the expected source status** (e.g., `In Review`).
- It does not overwrite `Reopened`, `Blocked`, or `Ready for Deployment` once inappropriate.
- A PR linking multiple issues has per-issue evaluation conditions and completion controls.
- If two PRs exist for the same issue, merging the first PR must not mark the issue complete while work remains on the second PR.
- Do not treat comments/webhook retries as independent completion signals without verifying the PR actually merged.

The rule actor needs least-privilege access, and audit logs must be monitored for errors. Do not use a personal admin account as the shared actor for all automations just to sidestep permission schemes.

## 7. Option C — Workflow Triggers in Jira Cloud

Besides Automation, **company-managed Jira Cloud software spaces/projects** support configuring triggers directly on **workflow transitions**, including the **Pull request merged** event from connected development tools.

### 7.1. Preparing the Workflow

Example from `In Review` to `Ready for QA`:

1. Identify the issue type and **actual workflow** applied to project `PAY`.
2. Verify an `In Review → Ready for QA` transition exists; create/edit the transition if authorized through change approval.
3. Check whether the workflow is **shared across multiple projects/spaces**: editing a shared workflow affects other teams.
4. Confirm Bitbucket Cloud is connected via Development tools.

### 7.2. Adding the Trigger and Updating the Workflow

1. Open workflow administration and launch the **Workflow editor** for the right workflow.
2. Select the **transition** to run on PR merge.
3. In the properties pane, select **Triggers** and add the **Pull request merged** event.
4. Save per the UI, then click **Update workflow** to publish changes.
5. Test on a test issue in `In Review` with a PR carrying a valid issue key.
6. Check issue Activity/History, Development tools connection, and workflow status after merge.

Atlassian notes that workflow triggers in this manner apply only to **company-managed** spaces in Jira Cloud; they do not apply identically to all team-managed spaces. Do not attach triggers to global all-status transitions without impact assessment.

Sources: [Configure workflow triggers](https://support.atlassian.com/jira-cloud-administration/docs/configure-workflow-triggers/), [Use workflow triggers for company-managed spaces](https://support.atlassian.com/jira-cloud-administration/docs/use-workflow-triggers-for-company-managed-projects/).

### 7.3. Choosing Automation vs. Workflow Trigger?

- **Workflow triggers** fit when the event → transition relationship is a **fixed part of the workflow**, governed alongside status policies.
- **Jira Automation** fits when you need **rich conditions**, accompanying actions, logging, notifications, or filtering on supported development fields.
- **Bitbucket Merge dialog** fits when the merger needs to **pick issues and statuses case-by-case**, especially when PRs span multiple work items.

Do not run two automatic mechanisms for the same transition without deduplication conditions. Favor **one clear owner** for the status policy and prove it works on test data before rollout.

## 8. Jira Data Center: Workflow Triggers Differ from Jira Automation Cloud

When **Bitbucket Cloud** connects to **Jira Data Center**, clearly distinguish two Jira Data Center products/features:

1. **Jira Software Data Center workflow triggers:** Atlassian documentation describes the **Pull request merged** event received by Jira from integrated development tools via the DVCS connector. Administrators can attach this trigger to an appropriate **workflow transition**.
2. **Jira Data Center Automation:** DevOps triggers like `Pull request merged` from **Jira Cloud Automation** **are not available** in Automation DC's corresponding trigger list per compatibility documentation. Therefore, do not search for a Cloud rule and assume the exact same option exists in Data Center.

This is **not a contradiction**: they are **two different configuration mechanisms** in Jira DC. In this lesson, the preferred path in Jira DC is **workflow triggers** if supported by your Jira Software DC and DVCS connector versions.

### 8.1. Jira DC Setup Procedure

1. Verify the running **Jira Software Data Center** version and the **Bitbucket Cloud → DVCS accounts** connection state.
2. In **Administration → Issues → Workflows**, open the workflow for the target issue type and project.
3. Locate the target transition, e.g., `In Review → Ready for QA` or `In Review → Done` per policy.
4. Select **Triggers → Add trigger** and the **Pull request merged** event if available in the integrated environment.
5. Save/publish the workflow per Jira admin process; mind impacts on shared projects.
6. Create a test PR with an issue key in commit/branch/title, merge in the test repo, and observe the corresponding Jira issue.
7. Check **trigger diagnostics**, DVCS synchronization, and transition history if no change occurs.
8. Evaluate cases where the actor maps to **anonymous** or lacks permissions/validators; verify user mapping and workflow conditions.

**Sources:** [Jira Data Center — Configuring workflow triggers](https://confluence.atlassian.com/adminjiraserver111/configuring-workflow-triggers-1652462114.html), [Automation Data Center — Compatibility of DevOps templates](https://confluence.atlassian.com/automation101/use-the-jira-automation-template-library-1456179602.html).

### 8.2. User Mapping and Webhook Scenarios

When Bitbucket sends a PR event, the DVCS connector can map the actor to a Jira account using synced user/email info; unmapped cases may be processed as **anonymous**. If a transition has a condition/post-function requiring an authenticated identity, it can be rejected.

Furthermore, a working outbound connection from Jira DC to Bitbucket **does not prove** inbound webhooks and synchronization work. You must verify:
- DVCS account OAuth/credentials.
- Repository linked and synced.
- DNS, TLS, proxy, firewall for required traffic directions.
- Workflow trigger diagnostics and transition errors.
- Presence of the Jira issue key in PR fields recognized by the connector.

Never expose all of Jira DC to the Internet or disable TLS/validators to fix trigger errors; coordinate with infrastructure administrators.

## 9. Designing Statuses Aligned with the Release Lifecycle

A single business problem may require multiple PRs: backend, frontend, IaC, and tests. Merging one PR does not mean the entire issue is complete.

| Event | Appropriate Jira Status *by Example* | Reason |
| --- | --- | --- |
| Create feature branch | `In Progress` | Code work has started. |
| Create backend PR | `In Review` | Patch awaits review. |
| Backend PR merges to `main` | `Ready for QA` **if full dev scope is done** | Integration or acceptance testing needed. |
| PR merged but frontend still missing | Keep `In Progress`/`In Review` reflecting reality | Issue unfinished even though one repo merged. |
| Build/tests complete | Can log results and advance per policy | Passing tests does not equal deployment. |
| Staging deployment succeeds | `Ready for Acceptance` if in workflow | Needs QA/UAT or business validation. |
| Deployment and acceptance succeed | `Done` | Meets Definition of Done. |
| PR declined | Return to `In Progress` if per workflow | Declining should not mark work complete. |

**Recommendation:** Start by transitioning `In Review → Ready for QA` on merge to reduce risk, unless the team defines merge itself as work completion. If `Done` is desired after deployment, base the trigger on **successful deployment** or a dedicated org-supported confirmation step rather than letting PR merged stand in for deployment.

### 9.1. Multiple Issues on One PR

Suppose a PR carries `PAY-142` and `SEC-41`. If Automation runs across all linked work items, it may transition both. Before enabling broad rules, decide:
- Only the primary issue or all linked issues?
- Which issue types qualify (Bug, Story, Task)?
- Does the issue belong to the right project and sit in the source status?
- Is sign-off required from security reviewers or QA?
- If one issue is only partially addressed, what prevents premature transition?

Without reliable automated gating, prefer **manual transition selection** in the Merge dialog or split PRs/issues by scope.

### 9.2. PR Merged into Non-`main` Branches

A PR merging into `feature/integration` or `release/2026.12` may not carry the same meaning as merging into `main`. Do not transition to `Done` for every `Pull request merged` event if policy recognizes only the final integration branch.

When using Jira Cloud Automation, check filtering capabilities on **destination branch/repository** and actual smart values. If the trigger/workflow cannot filter reliably, use intermediate statuses and a separate verification process instead of relying on the word `main` appearing in PR titles or comments.

## 10. End-to-End Testing Procedure in a Test Environment

### 10.1. Preparation

Create a test Jira project with issue `PAY-142` in `In Review`, a test Bitbucket repository `acme-engineering/payments-api`, and a dedicated PR `feature/PAY-142-refund-authorization → main`. Ensure:
- The PR has the issue key from creation, not added only in a comment.
- The Jira Development panel already shows the right PR and repository.
- Required reviewers, branch restrictions, and merge checks are in place.
- Rules/triggers are configured in **test scope**, without altering production workflows before evaluation.
- Participants know who holds merge permissions and who can transition statuses.

### 10.2. Test Steps

1. **Pre-merge check:** Jira is `In Review`; PR is open, unmerged; Development link is accurate.
2. **Permission check:** Users without merge permission cannot integrate the PR. Authorized users merge only once checks pass.
3. **Wrong source status test:** Move the test issue to an out-of-scope status such as `Blocked`, then verify the rule skips the event as designed.
4. **Happy path test:** With the issue in `In Review`, merge a valid PR into `main`.
5. **Jira check:** Issue moves to `Ready for QA` via valid transition, History logs the action, and Audit log/diagnostics show no errors.
6. **Other destination branch test:** Merge a PR into a non-`main` branch to verify branch conditions block mis-transitions, if designed that way.
7. **Multi-issue test:** PR contains two test keys; verify only eligible issues transition.
8. **Not-yet-deployed test:** Verify merging does not mark production as deployed.
9. **Idempotency check:** Trigger an appropriate test event or manually advance status prior to event to confirm the rule does not regress progress.
10. **Document:** Save/summarize logs free of secrets, rule owner, issue key, PR URL, commit, and outcome.

### 10.3. Test Matrix

| Scenario | What to Observe | Expectation |
| --- | --- | --- |
| PR has `PAY-142`, merged to `main`, issue `In Review` | Development event + transition | Moves to `Ready for QA`. |
| PR lacks linked issue key | Development panel | Does not mis-transition another issue. |
| PR declined | No merged event | Merge transition does not run. |
| PR only approved | No merged event yet | Approval alone does not auto-transition. |
| PR merges into another branch | Destination condition | Skipped if policy accepts `main` only. |
| Issue is `Blocked` | Condition/source status | Does not bypass workflow by jumping statuses. |
| PR links two issues | List of processed issues | Only transitions issues meeting business conditions. |
| Actor lacks Transition permission | Audit log/diagnostics | Rule failure is logged, not silently treated as done. |
| Workflow has required transition screen | Transition option in Bitbucket Merge dialog | Transition unavailable in dialog; requires Jira handling path. |
| CI failing | Bitbucket merge checks | Merge blocked when check policy is enforced. |

Only perform merges and transitions on organization-approved test data; do not create invalid PRs or disable branch protections on production repositories to test.

## 11. Diagnosing When Jira Fails to Transition Status

| Symptom | Possible Cause | Inspection and Fix |
| --- | --- | --- |
| Bitbucket Merge dialog doesn't show Jira issue | PR unlinked, key wrong/added too late, missing Jira connection. | Check key in branch/commit/PR title at creation; Development panel and Workspace settings → Jira. |
| Dropdown lacks `Done` transition | `Done` is a status name, not a transition name; transition has a screen or invalid workflow. | Check valid workflow transitions; complete in Jira if mandatory fields are needed. |
| Jira Automation lacks PR merged trigger | Compatible dev tool unconnected, wrong Jira type, or incompatible scope/plan. | Verify Jira **Cloud** and DevOps triggers; use workflow triggers for Jira DC. |
| Trigger runs but issue stays unchanged | Actor lacks permission, condition mismatch, or workflow disallows transition from current status. | Check Audit log, actor, workflow conditions/validators, and action. |
| Automation mis-transitions all issues | Missing project/status filter, PR contains multiple issue keys. | Add strict conditions, use intermediate statuses, or manual selection. |
| PR merged cleanly but event arrives late | Sync/webhook delay or transient connection error. | Check DVCS status, logs, and retry behavior; avoid duplicate rules causing mis-updates. |
| Jira DC trigger fails to fire | DVCS account missing repo link, OAuth/webhook error, anonymous user mapping. | Check workflow trigger diagnostics, DVCS sync, and infrastructure logs. |
| Jira Cloud workflow trigger missing in team-managed | Above workflow triggers apply to company-managed only. | Choose Jira Cloud Automation if appropriate. |
| Double transition occurs after merge | Merge dialog, Automation, and workflow trigger configured for same goal. | Pick one primary policy, add source conditions, disable duplicate mechanism. |
| Issue moves to `Done` yet deploy failed | Policy equated "merged" with "deployed". | Move to `Ready for QA/Deployment`, base completion flow on deployment/QA. |
| PR missing in Jira despite key in branch | Wrong Jira site/workspace, metadata unsynced, viewer lacks permission. | Check connection, repo discovery, issue key, Dev panel, and user permissions. |

**Diagnostic order:** Did the PR actually merge? → Did Jira recognize the PR? → Which mechanism owns the transition? → Did the trigger fire? → Did conditions match? → Did workflow/actor allow it? → Did another rule interfere?

## 12. Security and Governance of Automated Changes

- **Never grant overly broad Bitbucket/Jira admin rights** to automation just because a transition was rejected; fix the specific permission/workflow cause.
- **Never treat PR merged as a safety guarantee:** merges can happen before business requirements finish or if CI is not enforced. Check merge checks in Bitbucket.
- **Do not skip reviews:** rules only react to PR merged events; they do not independently verify approvals.
- **Control rule scope:** avoid global automations affecting unrelated Jira projects, especially projects sharing key conventions or different workflows.
- **Protect webhooks/connectors:** verify source, HTTPS/TLS, OAuth scopes, and Jira DC inbound access; never log tokens/secrets.
- **Isolate CI/CD credentials:** runners and Bitbucket Pipelines hold independent network/secret permissions; Jira status does not grant deployment rights.
- **Monitor Audit logs:** transition failures, abnormal run spikes, rule actor changes, and duplicate event runs must be watched.
- **Maintain owner and rollback:** document transition rationale, approver, procedure to disable rule/trigger, and remediation steps for mis-transitioned issues.
- **Review when editing workflows:** adding or changing conditions, validators, statuses, or screens can break live automations; re-test before broad rollout.

### 12.1. Configuration Record Template

~~~yaml
# ILLUSTRATIVE governance record - NOT an importable Jira YAML.
name: PAY - PR merged to Ready for QA
owner: payments-platform
source: connected-bitbucket-cloud
jira_project: PAY
event: pull-request-merged
expected_source_status: In Review
target_transition: Ready for QA
destination_policy: main-only-if-verifiable
mode: jira-cloud-automation
test_issue: PAY-142
audit:
  - jira-automation-audit-log
  - jira-issue-history
  - bitbucket-pr-url
rollback: disable-rule-and-review-affected-issues
~~~

Never store access tokens, OAuth secrets, webhook secrets, or customer data in the record. Names like `event`, `mode`, and `destination_policy` merely express **policy**; they are not executable Jira config.

## 13. Hands-on Exercise: `PAY-142` from Review to QA

### 13.1. Context

The Payments team has repository `acme-engineering/payments-api` and Jira issue `PAY-142` for verifying transaction ownership on refunds. The issue is in `In Review`. The PR is titled `PAY-142 Validate refund owner`, source `feature/PAY-142-refund-authorization`, and destination `main`.

Team requirement: When the PR merges after review/tests, Jira moves the issue to **`Ready for QA`**, not `Done`. QA has permission to test the API and will move it to Done after acceptance.

### 13.2. Implementing via All Three Methods

**Group A — Bitbucket Merge dialog:** Verify the issue appears in the PR's Jira panel; once merge checks pass, open Merge, select work item `PAY-142` and the appropriate transition if offered by the workflow; merge, then check Jira history.

**Group B — Jira Cloud Automation:** In a test project, build a rule with trigger `Pull request merged`, conditions issue belongs to `PAY` and status `In Review`, action transition `Ready for QA`. Test a valid merge, inspect the Audit log, test a non-`main` destination branch, and verify no mis-transition occurs.

**Group C — Jira Data Center workflow trigger:** Verify the DVCS connection to Bitbucket Cloud, open a test workflow, bind the `Pull request merged` trigger to transition `In Review → Ready for QA`, save/publish, and inspect trigger diagnostics after merging a keyed PR.

**Common requirement:** Only **one** mechanism executes the same transition per test run to prevent duplicate rules. Each group records permissions, conditions, positive outcomes, and rejected cases.

### 13.3. Evaluation Criteria

| Criterion | Passes When |
| --- | --- |
| Connection | Jira accurately identifies the Bitbucket repository/PR. |
| Issue key | `PAY-142` appears in the right place and Development linking works. |
| Status transition | Uses an actual valid workflow transition permitted for the actor. |
| Right timing | Fires only upon merge, not on approve/decline. |
| Right scope | Does not mis-transition other issues or projects. |
| Quality process | PR still requires reviewers, merge checks, and CI per policy. |
| Release separation | `Ready for QA` remains distinct from `Done` and production deployment. |
| Traceability | Saves Jira History/Audit log, Bitbucket PR, and related commits. |

## 14. Deployment Checklist

**Before configuring**
- [ ] Verified Bitbucket Cloud connection to Jira Cloud or Jira DC.
- [ ] Issue key present in branch, commit, or PR title at PR creation.
- [ ] Jira Development panel identifies the right repository and PR.
- [ ] Workflow includes a transition from source status to target status.
- [ ] Decided whether merge means Done or only Ready for QA/Deployment.
- [ ] Assigned an owner and approver for the transition configuration.

**While configuring**
- [ ] Explicitly chose Bitbucket Merge dialog, Jira Cloud Automation, or workflow trigger.
- [ ] Did not enable two mechanisms updating the same issue without deduplication conditions.
- [ ] Checked merger permissions, rule actor, and workflow conditions/validators.
- [ ] Scoped project, source status, and repo/branch where verifiable.
- [ ] Did not expose secrets, tokens, or unnecessarily expand admin permissions.

**After configuring**
- [ ] Tested an actual PR merge in an authorized test environment.
- [ ] Tested negative cases: approved unmerged PR, declined PR, missing issue key, wrong source status.
- [ ] Jira issue history and Audit log/diagnostics reflect exact expected actions.
- [ ] No mis-transitions when PR contains multiple issues or merges to other branches.
- [ ] Documented disable/rollback steps and connection permission review process.
- [ ] Scheduled periodic checks whenever workflows, branching strategies, or Jira integrations change.

## 15. Atlassian Reference Sources

- [Bitbucket Cloud — Transition Jira work items during a pull request merge](https://support.atlassian.com/bitbucket-cloud/docs/transition-jira-issues-during-a-pull-request-merge/): selecting transitions right inside the Merge dialog; limitations on workflow transitions and field screens.
- [Jira Cloud — Automation triggers](https://support.atlassian.com/cloud-automation/docs/jira-automation-triggers/): DevOps trigger **Pull request merged**.
- [Jira Cloud — Automation actions](https://support.atlassian.com/cloud-automation/docs/jira-automation-actions/): **Transition work item** action.
- [Jira Cloud — Transition a work item with automation](https://support.atlassian.com/cloud-automation/docs/transition-an-issue-with-automation/): workflow and rule actor permissions.
- [Jira Cloud — Configure workflow triggers](https://support.atlassian.com/jira-cloud-administration/docs/configure-workflow-triggers/): creating triggers on workflows in company-managed spaces.
- [Jira Cloud — Use workflow triggers for company-managed spaces](https://support.atlassian.com/jira-cloud-administration/docs/use-workflow-triggers-for-company-managed-projects/): triggers featuring the PR merged event.
- [Jira Data Center — Configuring workflow triggers](https://confluence.atlassian.com/adminjiraserver111/configuring-workflow-triggers-1652462114.html): workflow triggers with Bitbucket development and DVCS.
- [Jira Data Center — Automation template compatibility](https://confluence.atlassian.com/automation101/use-the-jira-automation-template-library-1456179602.html): Automation Cloud DevOps triggers are unavailable in corresponding Automation DC.
- [Bitbucket Cloud — Jira issue keys do not show on Pull Request Jira tab](https://support.atlassian.com/bitbucket-cloud/kb/jira-issue-keys-do-not-show-on-pull-request-jira-tab/): placement and timing of Jira issue key recognition.

## 16. Key Takeaways

**Transitioning Jira status on PR merge** can be done **manually in the Bitbucket Merge dialog** or **automatically via Jira Cloud Automation/workflow triggers**, whereas **Jira Data Center** follows a workflow trigger path with capabilities distinct from Automation Cloud. To work, it requires a Bitbucket–Jira connection, a **valid issue key**, a **valid workflow transition**, and permissions for the executor or rule actor. More importantly, **merging does not equal tested, accepted, or deployed**: pick a Jira status suited to the product lifecycle, scope multi-PR/multi-issue cases carefully, inspect audit logs, and keep branch restrictions, code review, merge checks, Pipelines, runners, and deployments independent.
