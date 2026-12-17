# Setting Up Custom Merge Checks with Forge in Bitbucket Cloud

> **Chapter:** Merge Policies  
> **Module:** `COLLABORATION_BITBUCKET` — organizing collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security.  
> **Scope:** Creating, installing, configuring, and testing a **custom merge check** using **Atlassian Forge** for pull requests on **Bitbucket Cloud**. App, workspace, and repository names in examples are hypothetical.

Bitbucket Cloud includes built-in merge checks such as minimum approvals, passing builds, and zero unresolved tasks. However, organizations often need custom conditions: a PR title must contain a work item key, a PR must not carry the label `DRAFT`, changes in a sensitive directory require extra sign-off, or merges are disallowed during a release freeze window.

When these rules cannot be expressed with built-in merge checks, a team can build a **Forge app** with the `bitbucket:mergeCheck` module. Bitbucket invokes the app's function on PR lifecycle events; the app evaluates the condition and returns a **pass/fail** result along with a message. Administrators select target branches and can mark the check **Required** to block merges if supported by their Bitbucket plan.

This lesson walks through rule design, Forge manifest structure, handler functions, deployment and enabling, and testing actual runtime behavior.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how a custom merge check differs from built-in merge checks, Pipelines build statuses, and webhooks.
2. Recognize the roles of the `bitbucket:mergeCheck` Forge module, function handler, triggers, event payload, and response payload.
3. Choose the right trigger (`on-code-pushed`, `on-reviewer-status-changed`, or `on-merge`) for a given rule.
4. Create a Forge app from the `bitbucket-merge-check` template, declare minimal scopes, and write a handler returning the expected response format.
5. Deploy/install the app into a shared Bitbucket workspace, enable Custom merge checks, and configure the check at repository, project, or workspace scope per permissions and plan.
6. Distinguish a **Required** check from an informational check; understand inheritance and independent evaluations across multiple levels.
7. Design actionable error messages, handle exceptions, test passing/failing cases, and diagnose blocked merges.
8. Apply security, reliability, and operational best practices to apps reading pull request data.

**Prerequisites:** An Atlassian account, a **shared Bitbucket team workspace** (Forge apps are not supported on personal workspaces), Node.js matching the Forge runtime, the Forge CLI, and access to a test workspace. Installing apps and enabling the feature require workspace admin permissions; configuring checks at repository/project scope requires the corresponding admin role. Setting a check to Required and configuring at project/workspace levels depend on the Bitbucket Cloud Premium plan.

## 2. What Problems Do Custom Merge Checks Solve?

### 2.1. When to Use Built-In Checks vs. Forge

| Requirement | Mechanism to Consider First | Rationale |
| --- | --- | --- |
| PR needs at least 2 approvals | Built-in merge check | Supported out of the box |
| Zero unresolved tasks | Built-in merge check | Built-in task condition exists |
| Green build on latest commit | Built-in merge check + CI/Pipelines | Build statuses are natively supported by Bitbucket |
| PR title must match a Jira key pattern | **Custom merge check with Forge** | Custom content rule |
| Block merging when title contains `DRAFT` | **Custom merge check with Forge** | Organization-defined condition |
| PRs into release branch only merge during allowed hours | **Custom merge check with Forge** | Release schedule rule |
| Changes to sensitive directory require extra approval | Forge check combining PR/reviewer data | Requires custom internal policy logic |
| Run unit tests and produce build artifacts | Bitbucket Pipelines or CI | That is build/test execution, not just merge-condition evaluation |
| Send notifications on push | Webhook or Forge event automation | That is an integration event, not a merge gate |

**Selection principle:** if Bitbucket already provides a suitable built-in merge check, use it. Custom checks should add genuinely needed business rules rather than reimplementing standard checks in an app and creating unnecessary operational overhead.

### 2.2. Overall Architecture

```text
Developer / Reviewer
        │
        ▼
Pull request in Bitbucket Cloud
        │
        ├── New commit pushed
        ├── Reviewer changes status
        └── User clicks Merge
                  │
                  ▼
       Forge: bitbucket:mergeCheck
                  │
           Matching trigger
                  │
                  ▼
        Forge function / endpoint
                  │
        Reads PR or external data needed
                  │
        Applies organization policy
                  │
                  ▼
       { success: true/false, message }
                  │
                  ▼
       Bitbucket stores and renders result
                  │
                  ▼
       Required? ── Yes ─► Block merge on fail
                  │
                  └─ No ──► Display result only
```

Forge executes the logic. Bitbucket orchestrates triggers, persists results, and displays the check on the PR. The app **does not need to call a separate merge-check submission API** once its function returns a valid response object.

### 2.3. Concepts Not to Confuse

| Component | Role | Example |
| --- | --- | --- |
| **Built-in merge check** | Native condition provided by Bitbucket | Minimum approvals |
| **Custom merge check** | Custom condition provided by a Forge app | PR title does not contain `DRAFT` |
| **Forge app** | Bundles manifest, functions, and app permissions | `pr-policy-checker` |
| **Trigger** | Event causing Bitbucket to invoke the function | `on-code-pushed` |
| **Function handler** | Handler processing the event and returning a result | `index.run` |
| **Response payload** | Pass/fail outcome plus message | `{ success: false, message: "..." }` |
| **Required** | Setting making the check mandatory before merge | Required on the Premium plan |
| **Pipelines build** | Runs build/test commands and publishes build statuses | `npm test` |

A custom merge check does not replace repository permissions, branch permissions, branch restrictions, or code reviews. It adds a condition to the PR workflow.

## 3. Lifecycle of a Custom Merge Check

### 3.1. Bitbucket Invokes the App via Triggers

The Forge module declares one or more triggers. When a PR generates a matching event and the check is enabled for that repository/destination branch, the Forge function is invoked with an event payload.

Three triggers are currently documented for Bitbucket custom merge checks:

| Trigger | Type | When Is It Invoked? | Suitable Example |
| --- | --- | --- | --- |
| `on-code-pushed` | Pre-merge | Whenever a new commit is pushed or the source branch is updated | Validating PR title, metadata, or code policy after updates |
| `on-reviewer-status-changed` | Pre-merge | When a reviewer's review status changes (`Approved` or `Changes Requested`) | Re-evaluating approval or reviewer rules |
| `on-merge` | On-merge | When a user/API initiates a Merge operation, before merge completes | Checking release windows, titles, or final gates |

A single module can subscribe to multiple triggers, allowing one check to run pre-merge, on-merge, or both.

**Detail on `on-reviewer-status-changed`:** this trigger responds to review status changes; it is not invoked merely because a reviewer is added to or removed from the reviewers list. Documentation also notes cases where status resets due to source branch changes under certain Premium settings.

### 3.2. Choosing Triggers by the Moment Requiring Protection

- Choose **`on-code-pushed`** when the condition should update immediately after new commits land on the source branch—for example, checking PR title/metadata or confirming the PR isn't marked draft.
- Choose **`on-reviewer-status-changed`** when the outcome depends on approve/changes-requested state—for example, re-evaluating reviewer rules whenever a reviewer changes their decision.
- Choose **`on-merge`** when the condition must be verified at the exact moment someone attempts to merge—for example, blocking merges during a release freeze window.
- Choose **multiple triggers** only with clear justification. A check registering both `on-code-pushed` and `on-merge` executes at both points; accept the invocation cost and keep logic consistent.

**Do not use triggers at the wrong moment:** a check that only matters at merge time does not need repeated API calls on every commit push. Conversely, checks needing early developer feedback should not wait until they click Merge.

### 3.3. Difference Between Pre-Merge and On-Merge

```text
Pre-merge:
PR Open ── push / review status change ──► Forge check
                                            │
                                            ▼
                                       Pass / Fail
                                            │
                                   PR displays result

On-merge:
User clicks Merge ──► Forge check ──► Pass?
                                       │
                         ┌─────────────┴─────────────┐
                         ▼                           ▼
                       Pass                         Fail
                         │                           │
                   Proceed merge             Abort merge if Required
```

- **Pre-merge:** invoked while the PR is open. If marked Required, a passing result must exist before merging.
- **On-merge:** invoked as part of the merge execution. If it fails and is Required, the merge fails. The user must retry the merge to rerun a failed on-merge check.

### 3.4. Triggers Only Fire When the Check Is Enabled

Forge does not automatically run every merge check module on every PR in a workspace. A module runs when the PR's repository has that check enabled and the event matches a declared trigger. This avoids unnecessary function invocations.

Target branch conditions are configured by admins on the Custom merge checks page—for example, applying only to PRs targeting `main` or `release/*`; PRs targeting other branches do not trigger that configuration.

## 4. Event Payload: Data Received by Forge

When invoked, the function receives an event payload identifying the workspace, repository, pull request, and trigger.

| Property | Meaning | Usage |
| --- | --- | --- |
| `event.workspace` | Workspace containing the PR | Read `uuid` |
| `event.repository` | Repository containing the PR | Read `uuid` |
| `event.pullrequest` | PR being evaluated | Read `id` |
| `event.trigger` | Trigger that fired this invocation | Check `type` |
| `event.mergeProperties` | Details about the merge operation | Present only on `on-merge` triggers |

Abbreviated `on-code-pushed` payload example:

```json
{
  "workspace": {
    "uuid": "{workspace-uuid}"
  },
  "repository": {
    "uuid": "{repository-uuid}"
  },
  "pullrequest": {
    "id": 123
  },
  "trigger": {
    "type": "on-code-pushed"
  }
}
```

For `on-merge`, the payload can additionally include:

```json
{
  "mergeProperties": {
    "commitMessage": "Merge payment change",
    "commitMessageTruncated": false,
    "mergeStrategy": "merge_commit",
    "closeSourceBranch": true
  }
}
```

`mergeProperties` includes the commit message (potentially truncated at a 1,000-character limit), a boolean indicating truncation, the merge strategy, and whether the source branch will close. This field is provided only in `on-merge` payloads.

### 4.1. When You Need More PR Details

The payload provides PR identifiers; if your rule needs the title, description, or other attributes, the app can call the Bitbucket Cloud REST API using the Forge API.

Example endpoint to fetch a pull request:

```text
GET /2.0/repositories/{workspace_uuid}/{repository_uuid}/pullrequests/{pull_request_id}
```

The Forge function can call:

```javascript
const response = await api
  .asApp()
  .requestBitbucket(
    route`/2.0/repositories/${workspaceUuid}/${repoUuid}/pullrequests/${prId}`
  );
```

`workspaceUuid`, `repoUuid`, and `prId` come from the event. Call the API using **asApp** under the app's declared scopes; never embed a developer's personal token in source code.

## 5. Response Payload: How Bitbucket Receives Results

A `bitbucket:mergeCheck` handler must return an object matching:

```typescript
interface MergeCheckResponse {
  success: boolean;
  message?: string;
}
```

| Field | Required? | Meaning |
| --- | --- | --- |
| `success` | Yes | `true` if condition passes; `false` if unmet |
| `message` | No | Explains outcome, remediation steps, or failure reason |

Passing example:

```json
{
  "success": true,
  "message": "PR title follows the required format."
}
```

Failing example:

```json
{
  "success": false,
  "message": "PR title must contain a work item key such as PAY-123."
}
```

**Never return a bare string or boolean.** Always return an object matching the schema. Bitbucket displays the check name from `name` in the manifest, status from `success`, and guidance text from `message`.

### 5.1. Forge Persists Results on the App's Behalf

After each invocation, Forge infrastructure processes and stores the outcome. The app does not need to save results or call a separate "submit merge check result" API. The function's responsibility is solely:

1. Receive the event.
2. Fetch required data.
3. Evaluate the condition.
4. Return a valid response.

If the function throws an exception or returns an invalid payload, the run is recorded as a **failure**. Users can rerun failed checks individually from the PR UI per product capabilities.

### 5.2. Required vs. Not Required

- **Required:** if the check fails, Bitbucket blocks the merge. Marking a custom merge check Required is a **Premium** feature.
- **Not required:** the check still runs and displays its outcome on the PR, yet failure does not block merging.
- If the app errors, times out, or throws an exception, the check can report failure. When marked Required, app outages can prevent PRs from merging until a passing result is obtained.

**Do not equate "check ran" with "check blocks merge."** Verify both the function output and the Required flag in admin settings.

## 6. Designing Rules Before Writing a Forge App

A good custom check has a clear rule, deterministic inputs, and an actionable message.

### 6.1. Policy Design Template

Before creating the app, fill out these fields in your team's design doc:

| Item | Example |
| --- | --- |
| Check name | `PR title policy` |
| Purpose | Prevent merging PRs whose title still contains `DRAFT` |
| Scope | PRs into `main` and `release/*` |
| Execution timing | `on-merge` |
| Data to read | PR title |
| Pass condition | Title does not contain `DRAFT` |
| Fail condition | Title contains `DRAFT` or data cannot be read |
| Failure message | `Remove DRAFT from the title before merging.` |
| Policy owner | Engineering governance |
| App owner | Platform engineering |
| Enforcement level | Required on Premium, after pilot testing |

The specification should note valid exceptions. For instance, an actual draft PR should not be mergeable; a title `DRAFT` check can be a simple safeguard. If Bitbucket's native Draft PR status already satisfies your need, evaluate built-in functionality before building custom logic.

### 6.2. Useful Custom Check Ideas

| Rule | Data Needed | Typical Trigger |
| --- | --- | --- |
| Title matches `PAY-123: ...` | PR title | `on-code-pushed` or `on-merge` |
| Block merging PRs with `DRAFT` in title | PR title | `on-merge` |
| Block merging outside release hours | Current time, timezone, destination branch | `on-merge` |
| Release PR must have release tag/notes | PR metadata | `on-merge` |
| Changes to sensitive paths need dedicated review | Changed files and reviewer statuses | `on-code-pushed`, `on-reviewer-status-changed`, optionally re-checked `on-merge` |
| PR stays under internal file count/diff size cap | Diffstat or file list | `on-code-pushed` |
| PR links to a valid work item | PR title/description and issue tracker API | `on-code-pushed` or `on-merge` |

These are design suggestions. Before coding, verify the actual REST API returns the required fields under available scopes. Never assume every field visible in the PR UI exists directly inside the event payload.

### 6.3. Write Messages Telling Users How to Fix Failures

The `message` should not simply say "Failed." A helpful message states:

- Which condition failed.
- What the PR author needs to fix.
- A link to policy or guidance docs if helpful.
- How to contact owners or retry if failure stems from a downstream outage.

Example:

```text
Cannot merge: PR title must contain a work item key like PAY-123.
Update the title and wait for the custom merge check to rerun.
```

Never place tokens, unnecessary personal data, secrets, or stack traces into messages visible to everyone viewing the PR.

## 7. Creating a Forge App from the Custom Merge Check Template

### 7.1. Prerequisites

- Use a **shared Bitbucket team workspace**; Forge apps do not support personal workspaces.
- Install a Node.js version compatible with the runtime declared in your manifest.
- Install the Forge CLI and log in with an Atlassian developer account.
- Hold permission to install apps into the test workspace.
- Identify app name, owner, and development/production environments.
- Never use production tokens or secrets in exercises.

### 7.2. Scaffolding with the Official Template

In your app workspace directory:

```bash
forge create --template bitbucket-merge-check
```

Give it a name such as `pr-title-validator`, then enter the created directory:

```bash
cd pr-title-validator
```

The template scaffolds the basic structure for a Bitbucket custom merge check, including manifest, function handler, and source files. Directory names and paths may differ based on choices made during creation.

### 7.3. Sample App Structure

```text
pr-title-validator/
├── manifest.yml
├── package.json
├── src/
│   └── index.js
└── ...
```

- `manifest.yml`: declares modules, triggers, functions, and scopes.
- `src/index.js`: contains PR evaluation logic.
- `package.json`: app dependencies, including `@forge/api`.
- Additional template-generated files for building, deploying, and configuring Forge.

Avoid building app structure from scratch when the official template provides it; using the template prevents typos in module or handler names.

## 8. Declaring `bitbucket:mergeCheck` in the Manifest

Minimal `manifest.yml` example checking titles when a user clicks Merge:

```yaml
permissions:
  scopes:
    - read:pullrequest:bitbucket

modules:
  bitbucket:mergeCheck:
    - key: check-pr-title
      function: check-pr-title-function
      name: Validate pull request title
      description: Prevent merging a PR whose title contains DRAFT
      triggers:
        - on-merge

  function:
    - key: check-pr-title-function
      handler: index.run

app:
  runtime:
    name: nodejs24.x
  id: '<your-app-id>'
```

Replace `'<your-app-id>'` with the actual Forge app ID managed by the Forge CLI.

### 8.1. Explaining Each Property

| Property | Meaning |
| --- | --- |
| `bitbucket:mergeCheck` | Forge module specifically for custom merge checks in Bitbucket |
| `key` | Module identifier key, unique in the manifest and compliant with Forge naming rules |
| `function` | References the `key` of the handling function |
| `name` | Check name displayed in the UI |
| `description` | Check description shown on configuration screens |
| `triggers` | One or more triggers subscribed to by the check |
| `function.handler` | Handler path in `file.export` format, e.g., `index.run` |
| `permissions.scopes` | Permissions required by the app to read PR data |
| `app.runtime` | Forge runtime, e.g., `nodejs24.x` in current tutorials |

### 8.2. Minimal Scope for This Example

This custom merge check requires:

```yaml
permissions:
  scopes:
    - read:pullrequest:bitbucket
```

The `read:pullrequest:bitbucket` scope lets the module register triggers and read PR data via authorized APIs. Because this example only inspects the PR title, it does not request repository write or PR modification scopes.

**Principle of least privilege:** declare only scopes the app genuinely requires. If a check needs to read issues or call external services, verify scopes separately for those sources; never add broad admin scopes just to silence permission errors.

### 8.3. Choosing Triggers in the Manifest

To run on every new commit:

```yaml
triggers:
  - on-code-pushed
```

To re-evaluate when reviewers change status:

```yaml
triggers:
  - on-reviewer-status-changed
```

To check only right before merging:

```yaml
triggers:
  - on-merge
```

Multiple triggers can be declared:

```yaml
triggers:
  - on-code-pushed
  - on-merge
```

When doing so, the function runs at both points. Logic must be safe to run repeatedly without creating unwanted side effects.

## 9. Writing the Custom Merge Check Handler Function

The example below ensures the PR title does not contain `DRAFT` (case-insensitive). The app fetches the PR via Bitbucket's API and returns a properly structured response.

### 9.1. Installing `@forge/api`

Inside the app directory:

```bash
npm install @forge/api
```

Import the API and route helper:

```javascript
import api, { route } from "@forge/api";
```

### 9.2. Example `src/index.js`

```javascript
import api, { route } from "@forge/api";

export const run = async (event) => {
  const workspaceUuid = event.workspace.uuid;
  const repoUuid = event.repository.uuid;
  const prId = event.pullrequest.id;

  const response = await api
    .asApp()
    .requestBitbucket(
      route`/2.0/repositories/${workspaceUuid}/${repoUuid}/pullrequests/${prId}`
    );

  if (!response.ok) {
    return {
      success: false,
      message: `Unable to read pull request (HTTP ${response.status}). Check app permissions and retry.`
    };
  }

  const pr = await response.json();
  const title = String(pr.title ?? "");
  const valid = !/\bDRAFT\b/i.test(title);

  return {
    success: valid,
    message: valid
      ? "Pull request title is valid."
      : "Cannot merge while title contains DRAFT. Please update the title."
  };
};
```

This is an educational example. In production apps, add type validation, policy-compliant error handling, and unit tests. Never log full PR payloads or secrets.

### 9.3. Execution Flow Inside the Function

1. Bitbucket sends the event to `run`.
2. The function extracts workspace UUID, repository UUID, and PR ID.
3. `api.asApp().requestBitbucket(...)` reads PR metadata using app permissions.
4. The function inspects the HTTP response; if the API fails, it returns fail with an actionable message.
5. The function reads `title` and evaluates the rule.
6. The function returns `{ success, message }`.
7. Forge persists the result and Bitbucket renders it on the PR.

**Do not invent a custom API call to submit results:** Forge captures the object returned by the function automatically.

### 9.4. Handling API or Function Failures

A check can fail due to:

- Missing app scopes or unapproved permissions.
- Unreadable PR/repository.
- Bitbucket REST API errors.
- Missing fields in returned data.
- Function exceptions or runtime failures.
- External service timeouts when checks depend on outside APIs.

If the check is **Required**, function errors block merging. That fits strict security policies, though it can impact operations if the app relies on unstable dependencies.

Therefore:

- For mandatory security gates, design **fail closed**: if verification fails, do not report pass.
- For advisory checks, keep them Not required so users see errors without locking merges.
- Messages should clarify whether the error is a policy/data issue or a system error.
- Users can rerun failed checks; never rely on rerunning to mask recurring bugs.
- Monitor errors and assign clear app ownership.

## 10. Deploying, Installing, and Enabling Custom Merge Checks

Creating and deploying the app **is not enough** for checks to run automatically. You must install the app into the workspace, enable Custom merge checks, and add the check to target branches.

### 10.1. Deploying and Installing the App

Inside the app directory:

```bash
# Validate manifest and Forge configuration.
forge lint

# Deploy app version.
forge deploy

# Install app into an Atlassian/Bitbucket site.
forge install
```

During `forge install`:

1. Choose **Bitbucket** when the CLI prompts for a product.
2. Enter the workspace URL, e.g., `https://bitbucket.org/commerce-team/`.
3. Confirm the environment and complete installation per CLI prompts.

Forge apps are not supported on personal workspaces. Installing into a personal workspace can fail with insufficient permissions; use a shared team workspace.

After updating code or the manifest, deploy a new version following your environment promotion process. Confirm the app is installed on the target workspace before configuring checks.

### 10.2. Enabling the Feature at Workspace Level

With **Workspace admin** role:

1. Open Bitbucket Cloud and select the target workspace.
2. Go to **Settings → Workspace settings**.
3. Under **Workflow**, open **Custom merge checks**.
4. Select **Enable** to turn on the feature.
5. Verify checks exposed by installed Forge apps appear in Custom merge checks configuration pages.

If no check table appears, typically no Forge app providing a `bitbucket:mergeCheck` module has been installed in that workspace yet. Inspect app installation and manifest before changing permissions.

### 10.3. Adding the Check at the Repository Level

With **Repository Admin** permission:

1. Open the target repository.
2. Select **More actions (…) → Settings**.
3. Under **Workflow**, select **Custom merge checks**.
4. Locate the Forge app in the list.
5. Click **Add check**.
6. Pick the check, e.g., `Validate pull request title`.
7. Choose the **target branch** to protect, e.g., `main`, `release/*`, or All branches if appropriate.
8. Click Save.
9. If using Bitbucket Premium, check **Required** when merges must be blocked on failure.

At the repository level, enabled checks run on PRs in that repository whose destination branch matches the configuration.

### 10.4. Configuring at Project and Workspace Levels

| Level | Configured By | PR Scope | Plan Requirement |
| --- | --- | --- | --- |
| **Repository** | Repository Admin | PRs in this repository matching target branch | Can enable check; Required needs Premium |
| **Project** | Project Admin | PRs across all repositories in the project matching target branch | Project config and Required need Premium |
| **Workspace** | Workspace Admin | PRs across all repositories in all projects of the workspace matching target branch | Workspace config and Required need Premium |

Navigation at project/workspace levels is analogous: open Settings on that resource → **Workflow → Custom merge checks** → Add check → choose check name and target branch → mark Required if plan supports → Save.

**Role distinction:** Workspace admin enables the overall feature; Repository Admin manages repo checks; Project Admin manages project checks (Premium); Workspace Admin manages workspace checks (Premium). Forge app developers do not automatically hold policy administration rights across workspaces.

## 11. Inheritance and Results Across Multiple Configuration Levels

Custom merge checks can be configured at all three resource levels. Settings follow **inheritance**, and each configuration's evaluation is handled independently.

### 11.1. Higher-Level Required Settings Cannot Be Turned Off Below

If a workspace sets a check to **Required**, child projects or repositories cannot disable that requirement. This allows organizations to enforce baseline standards consistently.

```text
Workspace: PR title policy = Required
       │
       ├── Project PAYMENTS
       │       └── Repo payment-api
       │             Cannot disable inherited Required
       │
       └── Project STOREFRONT
               └── Repo storefront-web
                     Cannot disable inherited Required
```

### 11.2. Configuring the Same Check at Multiple Levels Produces Independent Results

One check can be configured at both workspace and repository levels simultaneously. Bitbucket runs the check for each configuration; each result is evaluated independently. If any Required configuration fails, the merge is blocked even if another configuration of that same check is Not required.

Therefore, avoid adding the same check at multiple levels without a clear reason. Duplication creates multiple check entries on PRs and multiplies function invocations.

### 11.3. Scoped Policy Example

| Level | Check | Branch | Required? | Purpose |
| --- | --- | --- | --- | --- |
| Workspace | PR title policy | `main`, `release/*` | Required | Organization-wide PR title standard |
| Project PAYMENTS | Payment release evidence | `release/*` | Required | Mandatory release evidence for payment products |
| Repository payment-api | No DRAFT title | `main` | Not required | Informational reminder during pilot |

In this example, once the workspace policy is Required for `main`, the repository cannot downgrade that requirement to Not required. Evaluate checks per configuration row rather than looking at a single row on the repository page.

### 11.4. PRs Created Before Enabling a Check

For PRs opened **before** a custom merge check was enabled, the UI may not show a check result immediately. Per Atlassian documentation, attempting to merge can be blocked because the corresponding result is missing; at that point, the check is queued and executed, bringing the PR in sync with the check.

Hence, after rolling out a policy, review open PRs and verify check statuses. Do not conclude the app is broken simply because pre-existing PRs don't display results instantaneously upon activation.

## 12. Testing Custom Merge Checks

A check is only verified once you test **passing**, **failing**, system-error, and Required-enforcement paths.

### 12.1. Testing the Title Validator

In a sandbox repository:

1. Create a PR titled `DRAFT: Add payment retry`.
2. Wait for the check to run according to its declared trigger.
3. Confirm a failing result and message instructing to remove `DRAFT`.
4. Update the title to `PAY-123: Add payment retry`.
5. If the trigger is `on-merge` only, click Merge in the sandbox to invoke the check; if using `on-code-pushed`, push a new commit or trigger the push event as designed.
6. Confirm the check passes.
7. Test both Required and Not required behaviors if your plan permits.

### 12.2. Minimum Test Matrix

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| T1 | Valid PR title | `success: true` |
| T2 | PR title contains `DRAFT` | `success: false`, guiding message |
| T3 | PR title contains lowercase `draft` | Fails if rule is case-insensitive as in the example |
| T4 | Get PR API returns 401/403 | Must not return pass; displays permission error |
| T5 | Get PR API returns 404 | Fails with appropriate message |
| T6 | Function throws an exception | Check recorded as failed |
| T7 | Not-required check fails | Result displays; merge can still proceed |
| T8 | Required check fails | Merge is blocked |
| T9 | PR target branch does not match pattern | Check does not apply for that configuration |
| T10 | Old PR created before enabling check | Verify first merge attempt triggers the missing check |
| T11 | Trigger `on-reviewer-status-changed` when only adding a reviewer | Check does not fire merely from adding/removing reviewers |
| T12 | `on-merge` check fails and user retries merge | Check runs again on the new merge attempt |

### 12.3. Inspecting in the PR UI

On the sandbox PR, inspect the **Merge checks** panel:

- Check name matches `name` in the manifest.
- Status reflects pass/fail matching `success`.
- Message displays matching `message`.
- Branch and resource level indicate where the check is configured.
- If Required and failing, merge must be blocked.
- If Not required and failing, warning displays without blocking merge.

If the check does not appear, inspect app installation, workspace feature enablement, target branch pattern, triggers, and permissions before editing code.

## 13. Security and Operational Reliability

Custom merge checks can become part of release governance. If an app breaks or is altered improperly, teams can block valid merges or let unwanted changes pass.

### 13.1. Principle of Least Privilege

- Request only needed scopes, e.g., `read:pullrequest:bitbucket` for PR-reading checks.
- Do not grant repository write permissions if the check is read-only.
- Restrict who can deploy/install Forge apps and who can toggle Required settings.
- Use a development environment to test before deploying to production.
- Protect the app's own source repository and review process.
- Never store external access tokens, private keys, or secrets inside the manifest or source code.

### 13.2. When Checks Depend on External Services

Some rules require reading Jira, change-management tools, or internal registries. When doing so:

1. Identify the exact APIs and minimal fields needed.
2. Configure external authentication in Forge via supported mechanisms.
3. Store secrets in secure environment settings; never commit them to repositories.
4. Define behavior when external services time out, rate-limit, or go down.
5. Implement timeouts/retries within Forge runtime limits; avoid unbounded API loops.
6. Emit clear error messages without leaking credentials or sensitive payloads.

If a check is Required, external outages can block merges across teams. Assign an owner, alerting, and recovery runbook; never silently turn authentication failures into passes.

### 13.3. Designing Functions Safe for Repeated Execution

One PR can emit multiple triggers, and users can rerun checks. Functions should therefore be:

- **Idempotent:** identical inputs and underlying state produce consistent outputs.
- **Side-effect-free on PRs:** never auto-merge PRs, edit titles, add reviewers, or alter branch permissions inside a check.
- **Noise-free:** avoid sending duplicate external notifications unnecessarily.
- **Stateless:** do not rely on global variables or local state across invocations.
- **Log-minimal:** avoid dumping entire PR objects to logs unnecessarily.
- **Explicit on errors:** handle API failures and missing fields cleanly.
- **Concise:** return brief, actionable `message` strings.

### 13.4. Fail Closed vs. Fail Open

| Policy | When App Cannot Verify | Suitable When |
| --- | --- | --- |
| **Fail closed** | Returns fail; Required blocks merge | Mandatory compliance, security, or release gates |
| **Fail open** | Does not block merge, e.g., Not required check or formal exception flow | Advisory checks rather than core safety controls |

Never automatically pass on API timeouts or exceptions when guarding a mandatory requirement. If an exception path is needed, define approvers, duration, and audit evidence rather than hiding bypasses in code.

## 14. Common Troubleshooting

| Symptom | Possible Cause | What to Check | Resolution |
| --- | --- | --- | --- |
| Custom merge checks missing in Settings | No Forge app with `bitbucket:mergeCheck` installed | Verify app installed in workspace | Deploy/install app into the right workspace |
| `forge install` fails with insufficient permissions | Installing into personal workspace or lacking admin rights | Confirm workspace is a shared team workspace | Use a shared workspace and workspace admin |
| App installed yet check absent | Workspace feature not Enabled or wrong manifest module | Workspace settings → Workflow → Custom merge checks | Enable feature; check manifest/deployment |
| Check doesn't run when PR opens | Target branch mismatch or wrong trigger | Inspect branch config and `triggers` | Set exact target branch and trigger |
| Get PR API returns 401/403 | Missing scope or app authorization | `permissions.scopes`, installation, response status | Add minimal required scope and redeploy/re-approve per process |
| Check always fails even on valid PRs | Validation logic, field lookup, or case sensitivity | Inspect function logic and test payloads | Write unit tests for edge cases |
| PR blocked even though check is Not required | Another Required configuration exists at project/workspace/repo | Audit all three levels and independent evaluations | Adjust policy at the authoritative level |
| Repo admin cannot see Required toggle | Not on Premium or lacking permissions | Verify plan and admin role | Confirm plan/permission requirements |
| Old PR doesn't show check | PR opened before check was enabled | Test merge flow in sandbox and observe initial run | Let check run/sync; do not ignore warnings |
| On-merge check fails yet shows no function message | Unhandled exception or malformed response | Check app logs and return value | Return `{ success, message }` with explicit error handling |
| User reruns yet check still fails | Underlying condition still unmet or external dependency down | Inspect PR data and relevant logs | Fix root cause instead of endlessly rerunning |
| Check runs multiple times per PR | Multiple triggers or configured at multiple levels | Manifest and workspace/project/repo settings | Trim triggers or remove duplicate configs |
| Check passes yet merge stays blocked | Built-in check, permissions, conflicts, or another custom check failed | Merge panel, branch restrictions, permissions | Resolve remaining unmet conditions |
| Updated app code yet PR uses old logic | New version not deployed to installed environment | Forge deployment/environment | Deploy to right environment and verify version |
| App bug blocks merges across entire workspace | Broadly scoped Required check with failing function | Identify Required check, app health, and blast radius | Restore app; handle exceptions under approved governance |

## 15. Real-World Scenario: Enforcing a Work Item Key in PR Titles

The Platform team requires every PR into `main` or `release/*` to include a work item key matching `PAY-123: ...`. Without keys in titles, reviewers lose traceability to requirements and change records.

### 15.1. Rule Definition

```text
Check name:       PR title contains work item key
Target branches:  main, release/*
Trigger:          on-merge
Pass condition:   title matches ^[A-Z][A-Z0-9]+-[0-9]+:
Fail message:     Add a work item key, e.g. PAY-123: Fix payment timeout
Required:         Yes (Premium)
Owner:            Platform engineering
```

### 15.2. Illustrative Validation Logic

```javascript
const title = String(pr.title ?? "");
const valid = /^[A-Z][A-Z0-9]+-\d+:\s+\S/.test(title);

return {
  success: valid,
  message: valid
    ? "PR title contains a valid work item key."
    : "Use the format PAY-123: Short description."
};
```

This snippet covers only the validation step after fetching the PR. The regex should be agreed by the team; if projects use multiple keys like `PAY`, `WEB`, `OPS`, restrict prefixes to an approved list if needed.

### 15.3. Rollout Steps

1. Developer scaffolds a Forge app with template `bitbucket-merge-check`.
2. Declares `read:pullrequest:bitbucket`, module `bitbucket:mergeCheck`, and trigger `on-merge`.
3. Implements the handler fetching the PR and validating title against regex.
4. Runs `forge lint`, `forge deploy`, and installs into the sandbox workspace.
5. Workspace admin enables **Workspace settings → Workflow → Custom merge checks**.
6. Repository admin adds the check to `main` and `release/*`.
7. If on Premium, marks Required after testing pass/fail and getting approval.
8. Opens PR `DRAFT: Fix timeout` and confirms fail.
9. Updates title to `PAY-123: Fix timeout` and confirms pass.
10. Verifies built-in checks, approvals, and branch permissions remain intact.

### 15.4. Expected Outcomes

- Invalid PR titles show a clear, actionable message.
- Valid PR titles pass the check.
- Check executes only on configured destination branches.
- If Required, failing blocks merge; if Not required, failing stays informational.
- App requires no repository write scope merely to validate titles.

## 16. Exercises and Self-Assessment Questions

### Exercise A — Read and Explain a Forge Manifest

Using the sample manifest in this lesson:

1. Locate the `bitbucket:mergeCheck` module.
2. Identify the module key and function handler.
3. Explain the `read:pullrequest:bitbucket` scope.
4. State when the function executes when the trigger is `on-merge`.
5. Explain the purpose of `success` and `message`.

### Exercise B — Build a Custom Merge Check in a Sandbox Workspace

Scaffold app `pr-title-validator` from the official template and implement a check blocking PR merges with `DRAFT` in the title:

- Scaffold app and inspect template structure.
- Declare scope and trigger.
- Write function fetching PR via REST API.
- Return `{ success, message }`.
- Deploy and install the app.
- Enable Custom merge checks at workspace level.
- Add the check to `main` in a sandbox repository.
- Verify pass/fail with two test PRs.
- If on Premium, enable Required and confirm merge-blocking behavior.

Do not run against production repositories or enable Required workspace-wide without owner approval.

### Exercise C — Select the Right Trigger

| Requirement | Recommended Trigger | Rationale |
| --- | --- | --- |
| Check new commits follow metadata rules | `on-code-pushed` | Needs feedback after every push |
| Re-evaluate when reviewer switches from Approved to Changes Requested | `on-reviewer-status-changed` | Condition depends on review state |
| Block merges during freeze hours | `on-merge` | Evaluated at merge time |
| Check early after push and re-verify at merge time | `on-code-pushed` + `on-merge` | Two distinct protection moments |

Explain the cost and why you should not subscribe to every trigger on every check.

### Exercise D — Error Analysis

A `release-policy` check was enabled at the workspace level as Required. A repository admin goes into Settings and configures the same check as Not required, yet PRs are still blocked.

Explain:

1. Why cannot the repository setting disable the workspace's inherited requirement?
2. Why can the same check display multiple independent results?
3. Who has authority to modify workspace-level policy?
4. What should be audited before proposing a policy change?

### Self-Check Questions

1. Which Forge module declares a custom merge check?
2. Why must the Forge app be installed into a shared team workspace?
3. What minimal scope is used in the pull-request-reading example?
4. How do `on-code-pushed` and `on-merge` differ?
5. Why does `on-reviewer-status-changed` not fire merely when adding a reviewer?
6. Which identifiers does the event payload contain?
7. What structure must the function return in its response?
8. Does the app need to call an API to save the merge check result?
9. When does a failing check show only a warning, and when does it block merge?
10. Why can a workspace-level Required check not be disabled at the repository level?
11. How does configuring the same check at multiple levels affect PR results?
12. If a function throws an exception, how does Bitbucket record the outcome?
13. Why check target branch patterns when a check does not appear to run?
14. What happens if an older PR does not show the check right after enabling it?
15. Why should an app that only reads PRs not be given repository write scope?

**Passing criteria:** Learners can build a Forge custom merge check in a sandbox workspace, configure triggers and target branches properly, test pass/fail, distinguish Required from Not required, and explain policy inheritance across workspace/project/repository scopes.

## 17. Official References

Official Atlassian documentation for **Bitbucket Cloud** and Forge:

- [Set up and use custom merge checks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/)
- [Bitbucket custom merge check — Forge manifest reference](https://developer.atlassian.com/platform/forge/manifest-reference/modules/bitbucket-merge-check/)
- [Build a pull request title validator with custom merge checks — Forge tutorial](https://developer.atlassian.com/platform/forge/build-a-pull-request-title-validator-with-custom-merge-checks/)
- [Bitbucket modules — Forge](https://developer.atlassian.com/platform/forge/manifest-reference/modules/index-bitbucket/)
- [Integrating with Bitbucket Cloud — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Pull request and merge settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Merge a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/)
- [Forge CLI — Atlassian Developer](https://developer.atlassian.com/platform/forge/cli-reference/)
- [Forge app security and scopes — Atlassian Developer](https://developer.atlassian.com/platform/forge/manifest-reference/permissions/)

**Remember:** The Forge app provides the **logic**; `bitbucket:mergeCheck` declares the **triggers**; the function returns `{ success, message }`; Bitbucket renders the outcome and enforces **Required** per configuration and plan. Always test in a sandbox—including app errors and admin scopes—before enforcing mandatory policies on release branches.
