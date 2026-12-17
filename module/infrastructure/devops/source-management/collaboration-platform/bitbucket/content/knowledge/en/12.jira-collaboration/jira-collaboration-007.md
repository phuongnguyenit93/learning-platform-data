# Tracing Work Across Commits, Builds, and Deployments with Jira and Bitbucket

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the link chain **Jira work item → branch/commit → pull request → build → deployment** and its value for DevOps collaboration.
2. Use **Jira keys** consistently in branch names, commit messages, and pull request (PR) titles so Bitbucket and Jira can link development activity.
3. Distinguish **commit SHA**, **pipeline/build run**, **artifact**, **deployment event**, and **live environment**; never equate merging with a successful deployment.
4. Inspect development and release data in Jira, cross-referencing commit, build, and deployment details in Bitbucket Cloud.
5. Analyze why Jira may not show builds/deployments even when code is pushed or a pipeline ran, and execute an evidence-based investigation workflow.
6. Write traceability reports sufficient for code review, testing, production incidents, releases, and security reviews.

This lesson belongs to the **Jira and Collaboration** chapter of the **COLLABORATION_BITBUCKET** module. Bitbucket provides workspaces, Git repositories, permissions, branches, PRs, code review, merge checks, and Bitbucket Pipelines; Jira helps development teams track work. Connecting both platforms enables participants to answer not only "is this ticket done?" but also **"which code implements the ticket, how was it built, and which environment is it running in?"**.

> **Scope:** Examples focus on **Jira Software Cloud + Bitbucket Cloud + Bitbucket Pipelines**. Jira interfaces may use *work item* instead of *issue* and *space* instead of *project* depending on version; this lesson uses "work item/Jira work item" and "Jira key" to avoid confusion. Service plans, access permissions, external CI/CD systems, or Bitbucket Data Center may alter connection/display behavior. Workspace names, work item keys, commit hashes, builds, and deployments in examples are all **hypothetical**, not live system evidence.

## 1. What Does Work Traceability Mean?

A Jira ticket, e.g., `PAY-142`, describes "Reject invalid product quantities during order creation". The author may implement it on a feature branch, open a PR, await review, and merge into `main`. However, determining **how far the work has truly progressed** requires an end-to-end chain of evidence:

| Layer | Illustrative Object | Question Answered |
| --- | --- | --- |
| **Work item** | Jira `PAY-142` | Why is the change needed, and what are the acceptance criteria? |
| **Branch** | `feature/PAY-142-validate-quantity` | Which branch is the code being developed on? |
| **Commit** | SHA `a13f…`, message containing `PAY-142` | Which specific Git changes are involved? |
| **Pull request** | PR `#84` to `main` | Who reviewed it, what diff was proposed for merge, what is the merge status? |
| **Build** | Bitbucket Pipelines run `#213` | For which revision were tests/builds executed, and what was the outcome? |
| **Artifact** | Image tag or digest produced by pipeline | Which packaged build is intended for deployment? |
| **Deployment** | Staging run `#216`; production run `#227` | Which artifact/revision was pushed to which environment, and what was the event status? |
| **Operations** | Release tag, health checks, metrics | Is the system actually running properly after deployment and serving users? |

**Jira does not store every layer completely on its own.** Bitbucket/Pipelines can supply commits, builds, and deployments; registries or operations tooling hold artifact digests, runtime state, and observability results. Jira displays **links/metadata** forwarded by integrations, rather than replacing original evidence stores.

### 1.1. Link Diagram

```mermaid
flowchart LR
    J["Jira work item<br/>PAY-142"] --> B["Git branch<br/>feature/PAY-142-..."]
    B --> C["Git commit<br/>PAY-142 ... / SHA"]
    C --> P["Bitbucket PR<br/>review and merge"]
    C --> CI["Pipelines build<br/>run, commit, status"]
    P --> CI
    CI --> A["Artifact<br/>image digest / package"]
    A --> D["Deployment<br/>staging / production"]
    D --> O["Runtime verification<br/>health/metrics"]
    CI -. "integration metadata" .-> J
    D -. "integration metadata" .-> J
```

Arrows in the diagram depict **desired traceability relationships**, without assuming platforms automatically connect every piece accurately. For instance, a build may run on branch push before any PR exists; a deployment may pull an artifact from a different pipeline; and Jira requires proper integration, valid keys, and associated commit data to display results.

### 1.2. Forward and Backward Traceability

**Forward traceability:** Starting from Jira `PAY-142`, find related commits, PRs, builds, and check whether it has reached staging/production.

**Backward traceability:** When a production incident occurs, start from the latest deployment, identify the deployed artifact and commit, find the PR and Jira work item to know who requested the change, why, and what was tested.

Both directions must rely on **concrete identifiers**, not just branch names or phrases like "it's on the environment".

## 2. Prerequisites for Jira and Bitbucket to Link Data

### 2.1. Minimum Technical Prerequisites

Before looking for information on a Jira work item, verify:

1. **Jira Cloud is connected to Bitbucket Cloud** via an administrator-configured Atlassian integration. If unconnected, putting a Jira key in Git does not generate development data in Jira.
2. **The repository in the right workspace** is integrated and the app is permitted to read required metadata.
3. The Jira software space has the **Development** feature/development panel enabled where required by the product.
4. The viewer holds relevant permissions, such as **View development tools** in Jira, plus separate repository access in Bitbucket to open code details.
5. To see builds/deployments from Bitbucket Pipelines, the repository must have **Pipelines configured and executed**; deployment pipelines need valid deployment steps.
6. The Jira key must belong to an **existing** work item and be referenced correctly in branches, commits, or PRs.
7. Systems can experience **sync latency**; check push/pipeline timestamps before concluding the integration is broken.

Configuration options may live in Jira Administration, development tool integrations, or Bitbucket connection settings. Only administrators may establish connections, re-authorize permissions, or change org-wide settings.

### 2.2. Jira Permissions Do Not Equal Private Repository Read Access

A team member may view issue `PAY-142` and see a PR link yet receive `403`/`404` when opening the Bitbucket link because they lack repository Read access. **Jira permissions and Bitbucket permissions are two separate systems.** Never "fix" this by sending tokens or screenshots of internal code to unauthorized people.

Conversely, a developer with repository read access may not necessarily have access to restricted work items in Jira. When auditing traceability, verify both **data sources** and access rights to each source.

### 2.3. Distinguishing Integration from Automatic Status Transitions

Linking development data to Jira is one thing. Automatically transitioning an issue from **To Do → In Progress → Done** on branch, PR, or deploy events is a **separate workflow/automation policy** requiring configuration and permissions. Never assume a commit containing a Jira key will auto-close a ticket; even less should **Done** status be equated with production deployment.

## 3. Jira Key: The End-to-End Identifier Link

A Jira key normally looks like `PAY-142` or `SHOP-27`: alphanumeric project space prefix, hyphen, and sequence number. Use the **exact key** issued by Jira; do not invent keys arbitrarily just because the format looks valid.

### 3.1. Recommended Team Conventions

| Placement | Example | Purpose |
| --- | --- | --- |
| Branch name | `feature/PAY-142-validate-quantity` | Links code work and supports linking **builds by branch**. |
| Commit message | `PAY-142 Reject negative quantity in order validation` | Ties commit to issue; vital for linking **deployments** containing the commit. |
| PR title | `PAY-142 fix(checkout): reject non-positive quantity` | Helps reviewers, Jira, and PR activity trace back to work item. |
| PR description | `Related: PAY-142` plus goal/tests | Supplies context, acceptance criteria, and evidence; does not replace commit keys. |
| Release/deployment | Jira/PR link and artifact SHA/digest | Supports matching work items to the real release package. |

Atlassian recommends **putting the Jira key in branch names** to link builds and **in commit messages** to link deployments to work items. Thus, the best convention is placing the key in **branch, commit, and PR** when company policy permits.

### 3.2. Step-by-Step Git Example

Suppose private Bitbucket repository `acme-engineering/checkout-api`, target branch `main`. After cloning the right repo:

```bash
git status -sb
git remote -v
git fetch origin
git switch main
git pull --ff-only origin main
git switch -c feature/PAY-142-validate-quantity
```

After editing code and tests, inspect files before committing:

```bash
git status
git diff
git add src/orders/order-validator.ts tests/order-validator.test.ts
git diff --cached
git commit -m "PAY-142 Reject invalid order quantities"
git log -1 --format="%H %s"
git push -u origin feature/PAY-142-validate-quantity
```

Paths like `src/...` are **illustrative only**; learners must substitute actual files. Never run `git add` if secrets, personal data, or unrelated changes remain. If the branch already exists, use `git switch` appropriately rather than duplicating it.

Open a PR to `main` with a title containing `PAY-142`. Clearly describe change scope, tests, risks, and issue link. Having a keyed PR **does not guarantee builds/deployments will link** if pipelines are unconfigured or deployed commits lack appropriate keys.

### 3.3. Why Record the Commit SHA?

Branch name `feature/PAY-142-validate-quantity` is a **mutable** pointer across pushes/rebases. A commit SHA uniquely identifies a specific Git revision. Reviewers may ask "which version was tested?" and operators must answer with a **SHA or artifact digest**, not merely a branch name.

```bash
git rev-parse HEAD
git show --stat --oneline HEAD
git log --oneline --grep="PAY-142" --all
```

`git log --grep` searches only **history present in the local clone and examined refs**, not across all forks/repositories reliably. Before comparing against Bitbucket remote, run `git fetch` on the right remote.

### 3.4. One Commit Carrying Multiple Jira Keys

A shared change might serve two Jira work items, e.g., `PAY-142` and `PAY-154`. When genuinely related to both, the author may include both keys per team convention. However:

- Never insert an extra key just to inflate "ticket has commits" metrics.
- If two objectives are independent, consider **splitting commits or PRs** for cleaner traceability.
- A deployment containing commits linked to multiple Jira keys does not imply every issue passed **QA or acceptance**.
- Reviewers must assess shared impact and clarify which ticket owns which change.

## 4. How Links Appear in Jira and Bitbucket

### 4.1. Viewing from a Jira Work Item

With an authorized Jira account:

1. Open Jira work item `PAY-142`.
2. Locate **Development** or the section showing related development data, depending on UI.
3. Inspect **Branches, Commits, Pull requests** links.
4. If Pipelines is connected and sending data, inspect **Builds** and **Deployments**, either in the Development dialog or the **Releases/Deployments** area.
5. Open the build/deployment to view details in the source tool, noting run ID, status, timestamp, and commit.
6. Verify whether the issue key truly corresponds to running code; check if the result is merely an old branch run.

Jira may display indicators/icons on boards, the Development page, or release views. Placement depends on version, software space configuration, and viewer permissions. Never treat the absence of one UI tab as sole proof that a system was not deployed.

### 4.2. Viewing from Bitbucket

In Bitbucket Cloud, inspect:

- **Commits:** SHA, message containing Jira key, author/committer, timestamp, diff.
- **Branches:** keyed branch, current head commit, and status.
- **Pull requests:** source/destination, keyed title, reviewers, approvals, merge checks, and post-review commits.
- **Pipelines:** run ID/number, branch/SHA, status, individual steps, and log links.
- **Deployments:** environment, run, trigger actor, timestamp, status, included commits, and linked Jira work items.

Bitbucket can show popovers or links to Jira when encountering keys if integration is connected. This is a **navigational link**, not verification that code reached a live environment.

### 4.3. Interpreting Indicators Accurately

| Indicator in Jira/Bitbucket | What Can Be Concluded | What Must **Not** Be Concluded Immediately |
| --- | --- | --- |
| Linked branch present | A branch with the Jira key was recorded by the system. | Code has been merged or deployed. |
| Linked commit present | A commit mentioning the issue exists within integration scope. | That commit is inside the production artifact. |
| PR Merged | Merge workflow completed in target repo/branch. | Deployment pipeline ran and production updated. |
| Build `SUCCESSFUL` | Configured build/test steps in that run reported success. | All business, security, and runtime checks passed. |
| Deployment `SUCCESSFUL` to staging | Pipeline recorded a successful staging deployment step. | Production was updated. |
| Deployment `SUCCESSFUL` to production | Deployment tool reported finishing a production step. | Users are definitely running the new code; runtime/rollout verification still needed. |
| Jira status `Done` | Jira workflow moved to Done. | Code traversed environments or reached end users. |

**Key takeaway:** Issue status, build status, and deployment status are **three independent dimensions**. Equating them to "complete" must follow the team's Definition of Done and factual data.

## 5. Tracing Commits and Pull Requests

### 5.1. From Work Item to Commit

On the Jira work item, open Commits, select a commit, and verify:

1. Does the repository holding the commit match the system needing changes?
2. Do the commit SHA and message have an accurate Jira key?
3. Does the diff actually satisfy ticket criteria or merely touch adjacent files?
4. Were follow-up bugfix, test, or post-review commits added later?
5. Are there commits in a fork/other branch not yet ancestors of the release branch?

Example seen by a reviewer:

```text
PAY-142 Reject invalid order quantities
Repository: checkout-api
Commit: a13f4c9...
Branch: feature/PAY-142-validate-quantity
```

Values are illustrative only. Reviewers must read the diff and tests rather than inferring from the commit subject.

### 5.2. From Commit to PR

Inspect the PR containing that commit:

- Is the PR **Open, Merged, or Declined**?
- Is PR **source** the branch with the commit, and **destination** the right release branch?
- Did reviewers inspect the latest version after subsequent commits were pushed?
- Have merge checks, build status, and blocking tasks passed?
- Was the merge strategy merge commit, squash, fast-forward, or rebase?

Specifically with **squash merge**, feature commit SHAs may **not be ancestors of `main`**, even though the code entered `main` via a **new squash commit SHA**. If the squash commit message drops the Jira key and commit linking is altered by the flow, deployment tracing through the issue may not reflect as expected. Cross-reference the PR, the squash commit on `main`, and integration config; keeping the Jira key in relevant commit messages is vital.

### 5.3. Checking Whether a Commit Is in the Target Branch

When the source commit SHA exists in your local clone, you can run:

```bash
git fetch origin
git merge-base --is-ancestor a13f4c9 origin/main
```

Exit code `0` means the specified commit is an ancestor of `origin/main`; `1` means it is not an ancestor. The command errors if the SHA does not exist in the clone. **Do not use "not an ancestor" to claim code never merged** when PRs use squash/rebase or changes arrived via cherry-pick; check the new commits and diff content.

### 5.4. Traces After Cherry-Pick or Rebase

Cherry-picking creates a new commit with a different SHA yet equivalent diff changes; rebasing can also change SHAs. To trace across such flows, teams should preserve:

- The Jira key in the new commit message.
- The PR link and rationale for moving the commit to another branch.
- The base/target branch and new SHA.
- Test/CI results on the revision actually used for release.

Do not equate **a commit referenced in Jira** with **the commit packaged for deployment**.

## 6. Tracing Builds with Bitbucket Pipelines

### 6.1. What Is a Build in This Context?

A build/pipeline run executes configured steps for an event/branch/commit. It may include:

- Checking out code at a specific revision.
- Installing dependencies, linting, unit/integration tests.
- Compiling and packaging.
- Dependency scanning or security analysis if configured.
- Producing a deployable artifact.
- Recording run status: successful, failed, in progress, or stopped.

Not every pipeline **creates an artifact** or **deploys**. A pipeline running only `npm test` provides test evidence, not a deployment.

### 6.2. Link from Branch Name to Jira

Atlassian instructs putting the Jira key in the branch name so builds link to the Jira work item. For example:

```text
feature/PAY-142-validate-quantity
```

When Pipelines runs on commits in this branch, the integration can send build status to `PAY-142`.

**Conditions:** Integration is active, Pipelines is enabled, YAML/triggers are valid, and the run actually occurred. If the branch lacks a Jira key, also verify commits/PRs and current linking rules; do not assume build data will appear automatically on the work item.

### 6.3. Illustrative Pipeline YAML

Hypothetical example for a Node.js repository that already has a `test` script:

```yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: PR unit tests
          script:
            - npm ci
            - npm test
  branches:
    main:
      - step:
          name: Main branch build
          script:
            - npm ci
            - npm test
            - npm run build
```

This is a **learning configuration**, valid in practice only when the repository has `package.json`, matching scripts, and Pipelines permissions. These steps **do not deploy** to staging/production.

A run on a feature branch can differ from the post-merge run on `main`. With squash or merge commits, the `main` SHA is new; reviewers must ensure the inspected run tested **the exact revision** required by policy.

### 6.4. How to Verify a Build

1. From Jira `PAY-142`, open **Builds** if available and select the relevant run.
2. In Bitbucket, record the **pipeline number/ID** and **repository**.
3. Confirm the run's **branch, commit SHA, and trigger**.
4. Read each key step (test, build, scan) and its actual status.
5. On failure, inspect permission-scoped logs; never copy secrets/tokens into Jira.
6. When completed, record finish time, status, and generated artifacts.
7. If new commits were pushed after the run, compare SHAs; **green tests on an old commit do not prove the new commit is tested**.

Recording template:

```text
Jira: PAY-142
Repository: checkout-api
Branch: feature/PAY-142-validate-quantity
Commit: <actual-full-SHA>
Pipeline run: <actual-link/ID>
Result: SUCCESSFUL/FAILED/IN_PROGRESS (per actual data)
Steps: lint, unit test, build (record what actually ran)
Artifact: <actual-tag/digest-if-any>
```

**Never fabricate test counts or PASS statuses.** If using a simulated example, clearly mark it as simulated.

## 7. Tracing Deployments and Environments

### 7.1. Deployment Differs from Build

A **build** can produce artifacts or validate code, whereas a **deployment** delivers an application/artifact into a specific environment (staging, production, etc.). Bitbucket Pipelines provides **deployment environments** and steps marked `deployment:` tracked on the Deployments dashboard.

Verification requirements:

- Target environment `staging`, `production`, or custom name configured by the repo.
- Which artifact and revision were deployed.
- Which pipeline run/step ran, and who triggered it if manual.
- Deployment event status and timestamp.
- Post-deployment checks: health checks, smoke tests, metrics observation.

**A successful deployment status only reflects what the tool reported/recorded**, without proving live traffic has shifted to the new version when using blue/green, canary, or feature flags.

### 7.2. Sample Pipelines with Deployment

**Illustrative** example assuming a `staging` environment is configured in Bitbucket and the team's deploy scripts exist:

```yaml
image: node:22

pipelines:
  branches:
    main:
      - step:
          name: Build and test
          script:
            - npm ci
            - npm test
            - npm run build
      - step:
          name: Deploy to staging
          deployment: staging
          script:
            - ./scripts/deploy-staging.sh
            - ./scripts/smoke-staging.sh
```

`deploy-staging.sh` and `smoke-staging.sh` must be **authored and tested separately** in authorized environments; they do not exist by default in Bitbucket. Deployment permissions, sensitive environment variables, and runners must be configured separately. Avoid attaching production permissions to experimental pipelines.

If adding a production deploy step, require appropriate policies for manual approvals, branch restrictions, environments, and CI/CD ownership; **do not copy staging YAML and paste production secrets directly**.

### 7.3. Link from Commit Message to Jira Deployment

In the Jira–Bitbucket Pipelines integration, Atlassian instructs putting the Jira key in the **commit message**. For example:

```bash
git commit -m "PAY-142 Enforce positive order quantities"
```

When a deployment includes that linked commit, deployment metadata can appear on Jira work item `PAY-142`. Do not put the key only in the branch name and assume the deployment will definitely show up.

**Common pitfall:** If the commit containing the Jira key is **not reachable from the commit used for deployment** under Bitbucket's calculation rules, Jira may omit the deployment even if you pushed the commit and the pipeline succeeded. Check this carefully after cherry-picks, squashes, rebases, or when deploying artifacts built from a different commit.

### 7.4. Checking on the Deployments Dashboard

In Bitbucket Cloud:

1. Open the right repository and the **Deployments** page.
2. Select the environment to check, e.g., `staging`.
3. Inspect deployment **history** and select the relevant execution.
4. Record **status, time, actor/trigger, pipeline run**, and associated commits.
5. Compare the diff between this deployment and the previous one (if supported).
6. Inspect **linked Jira work items** in the deployment summary when integration is active.
7. From the Jira issue, open the matching deployment and verify bidirectional linking.

Per Atlassian docs, the deployment summary can display environment, history, status, trigger actor, commits, diff, and linked Jira work items. A redeploy or re-run does not necessarily produce a new diff set; inspect **the displayed deployment** and actual timeline.

### 7.5. From Successful Deployment to "Running in Production"

Confirming a bug fix is active for users requires operational data as well:

| Evidence | Purpose |
| --- | --- |
| `production` deployment record | Tool recorded deployment action and status. |
| Artifact digest/release tag | Identifies **the exact package** deployed. |
| Runtime version/commit endpoint, if available | Confirms the service actually booted the expected artifact. |
| Health checks and smoke tests | Confirms service responsiveness post-deploy. |
| Sanitized metrics/logs/traces | Observes errors, latency, and user impact. |
| Feature flag/traffic rollout | Shows who has the new version enabled and at what percentage. |

Thus, **"deployed to production" and "feature available to every customer" are not automatically equivalent**.

## 8. Bidirectional Analysis Using a Complete Example

### 8.1. Context

The commerce team has Jira work item `PAY-142`: "Reject negative quantities during order creation". Service `checkout-api` is managed by the Checkout team in workspace `acme-engineering`.

Hypothetical timeline:

| Time | Event | Trace to Preserve |
| --- | --- | --- |
| T1 | Create branch `feature/PAY-142-validate-quantity` | Repository, branch, Jira link |
| T2 | Commit `a13f4c9…` fixes validator | SHA, message with `PAY-142`, diff |
| T3 | Commit `bc218d0…` adds unit tests | SHA, message, and tests |
| T4 | PR `#84` opened to `main` | Source/destination, reviews, checks |
| T5 | PR build `#213` passes | Run ID, tested SHA, steps, result |
| T6 | PR merged via squash | PR result, **new squash commit SHA** on `main` |
| T7 | Main build `#218` creates artifact | Main SHA, artifact digest/tag |
| T8 | Staging deployment `#220` completes | Environment, run, SHA/artifact |
| T9 | Production deployment `#227` completes | Environment, run, artifact, time |
| T10 | Smoke tests and monitoring | Actual results, release owner |

Numbers `#213`, `#220`, SHAs, and statuses in this table are **simulated** to practice reading event chains. They are not live system data.

### 8.2. Forward Traceability from `PAY-142`

A quality manager opens `PAY-142` and then:

1. Confirms the issue shows the branch, commits, and PR in the right repo.
2. Opens PR `#84`, checking **Merged**, merge method, and target commit.
3. Confirms the PR build passed on the reviewed revision.
4. For squash merge, locates the **squash commit SHA** and checks whether the Jira key was preserved properly in the commit message.
5. Locates the **main build** attached to the squash commit rather than substituting a feature branch build.
6. Opens Deployments; cross-references staging/production and actual artifacts.
7. If Jira omits the deployment, investigates commit ↔ deployment association (section 10) instead of recording "not deployed".
8. Reads smoke tests and monitoring results if the ticket requires production verification.

**A complete conclusion** distinguishes "code merged", "build passed tests", "deployed to staging", "deployed to production", and "business verified".

### 8.3. Backward Traceability from a Production Incident

Suppose at T11, production alerts show an abnormal spike in HTTP `400` errors. On-call executes:

1. Inspect the latest production deployment and record the timestamp.
2. Identify the artifact digest, image tag, pipeline run, and commit SHA of that deployment.
3. Compare the list of commits/PRs between the previous and current deployment.
4. Identify linked Jira work items, which may include `PAY-142`.
5. Inspect `PAY-142`'s business goal and API contract changes.
6. Correlate telemetry to verify whether the errors stem from the new validation.
7. If rollback is needed, follow an authorized runbook, considering data and artifact impacts; do not edit YAML or bypass environment gates directly.
8. Record investigation findings in the Jira/incident record with authorized evidence links.

The goal of backward traceability is **finding evidence-backed correlation**, not automatically blaming the latest commit or its author.

## 9. Traceability Report Template for a Jira Work Item

DevOps teams can use the following template in internal tickets or release reports:

```markdown
## Work Item Information
- Jira: PAY-142
- Purpose / acceptance criteria: [...]
- Service owner: [...]
- Repository: acme-engineering/checkout-api

## Source Control
- Branch: [...]
- Related commits: [SHA + link + message]
- PR: [link + source/destination + status]
- Merge strategy / post-merge commit: [...]

## Build and Artifact
- PR pipeline: [run + revision + actual status]
- Target branch pipeline: [run + revision + actual status]
- Tests/scans executed: [...]
- Artifact: [tag/digest or state none]

## Deployment
| Environment | Run/event | Revision / artifact | Status | Timestamp |
| --- | --- | --- | --- | --- |
| Staging | [...] | [...] | [...] | [...] |
| Production | [...] | [...] | [...] | [...] |

## Post-Deployment Verification
- Smoke tests: [...]
- Health checks / telemetry: [...]
- Feature flag / rollout: [...]
- Unchecked limitations: [...]

## Conclusion
- Code merged? [...]
- Target revision built/tested? [...]
- Staging / production deployment? [...]
- Runtime verified? [...]
- Verifier and evidence links: [...]
```

Never write **PASS** when only a test plan exists. Wherever data is missing, write `UNKNOWN` or "unverified", along with the person responsible for supplying it.

### 9.1. Minimum Evidence Matrix

| Question | Preferred Evidence Source |
| --- | --- |
| Were commits made for the ticket? | Git commit SHA/diff; linked Jira Development. |
| Was the PR reviewed and merged? | Bitbucket PR, merge result, approvals/checks. |
| Did code pass testing? | Pipeline run on exact SHA and logs/artifact result. |
| Did code reach staging? | Bitbucket Deployments staging or integrated CD system. |
| Did code reach production? | Production deployment + artifact/revision + runtime check. |
| Was there a rollback? | Deployment history, release/runbook, current status. |
| What if Jira does not show links? | Check keys, integration, permissions, and the source-of-truth tool. |

## 10. Troubleshooting Missing Builds or Deployments in Jira

### 10.1. Diagnostic Table

| Symptom | Possible Cause | Inspection and Fix |
| --- | --- | --- |
| Missing Development panel | App unconnected/feature off or lacking Jira permissions | Ask admin to verify integration, feature toggle, and `View development tools`. |
| PR present but no linked commits | Jira key missing/wrong in commit or data unsynced | Inspect actual commit message, integration status, and push time. |
| Jira shows branch but no builds | Pipelines disabled, no run yet, or branch/trigger mismatch | Inspect Pipelines runs, Jira key in branch name, and YAML config. |
| Build appears in Jira but deployment missing | Missing deployment step or keyed commit outside deployed ancestry | Check deployment history, `deployment:`, SHA/artifact, and relevant commit messages. |
| Jira shows staging but no production | No linked production event or different permissions/environment | Inspect exact production environment, runs, and logs. |
| Production pipeline green yet issue lacks deployment | Key missing from commits counted for deployment or link unsynced | Compare deployed revision and commit key reachability. |
| PR merged yet Jira issue remains In Progress | No status transition automation or workflow disallows | Check automation/workflow; do not conclude code integration broke. |
| PR link in Jira opens `404` | Lacking Bitbucket private repo permission or URL/resource changed | Verify permissions and URL; request Read via admin process. |
| Build `#100` PASS yet PR has new commits | Run attached to older SHA | Find the newer pipeline run; do not cite old PASS as evidence. |
| Deployment event succeeded yet runtime unchanged | Rollout/flag/cache, different artifact, or missing health check | Compare artifact digest, runtime version, rollout, and telemetry. |
| Jira shows old deployment after redeploy | History/redeploy display behavior or initial success prioritized | Inspect Bitbucket **Deployments history** and real timeline; do not rely solely on one Jira card. |
| PR sought in wrong workspace/fork | Different source/destination repository | Check remote URL, repository slug, and PR target. |

### 10.2. Effective Investigation Sequence

1. **Verify exact issue key** and viewer permissions.
2. **Verify integration:** Jira software space is connected to Bitbucket Cloud, repository is included, and info syncs.
3. **Verify Git:** branch/commit/PR have matching key, SHA, repository, and revision.
4. **Verify build:** run actually exists, matches branch/SHA, and expected test steps ran.
5. **Verify deployment:** accurate deployment step and environment exist, and run executed.
6. **Verify reachability:** commit bearing Jira key belongs to the commit set associated with deployment.
7. **Verify permissions/latency:** if event exists in Bitbucket but not Jira, check integration permissions and sync status; only admins edit app connections.
8. **State findings clearly:** "not visible in Jira" differs from "no deployment event occurred".

### 10.3. Checking Commit Reachability

In an authorized clone:

```bash
git fetch origin
git log --oneline --grep="PAY-142" origin/main
git merge-base --is-ancestor <ISSUE_COMMIT_SHA> <DEPLOYED_COMMIT_SHA>
```

Replace both placeholders with real SHAs and **ensure the Git objects exist locally**. Exit code `0` denotes an ancestor relationship between the two supplied commits; that is a necessary signal in many ancestry-based flows, **not an absolute guarantee** of how Jira/Bitbucket computes deployment association.

After squash/rebase, the source commit may no longer be an ancestor. Inspect the new target commit and the Jira key in the **message of the actually deployed commit**. Never rewrite production history to "make the panel look nice"; restore traceability via accurate records and consistent practices on future PRs.

## 11. Tracking Multiple Work Items with Jira JQL and Release Reports

Once development and CI/CD integrations hold data, Jira may support searching via **JQL** on development, build, or deployment states. Available syntax depends on Jira Cloud type, feature version, and fields synced by the app.

Atlassian documentation includes example fields:

```text
development[pullrequests].open
development[commits].all
development[builds].failing
```

Example query for failing builds (where supported by the product):

```jql
development[builds].failing > 0
```

When using JQL for Sprint/Epic/Release dashboards:

- Test queries in **Advanced issue search** in your current Jira site.
- Do not assume JQL field names for deployments mirror commit/build fields identically.
- Separate **event counts** from **latest revision status**; an issue with an old failed build and a new passing build can have multiple events.
- Verify whether empty results mean no events or incomplete integration/permissions.
- Release reports should rely on deployment events and artifacts, not merely closed issue counts.

On Jira's release/version page, when configured, teams can review commits, PRs, builds, and deployment statuses across work items in a release. This is a **useful overview screen**, yet decisions require clicking through to original details.

## 12. Traceability Data Quality and Complex Scenarios

### 12.1. Multiple Repositories Implementing One Issue

For example, `PAY-142` requires changes in `checkout-api` and `checkout-web`. Both repos can contain commits/PRs referencing `PAY-142`, yet each repo has its own pipelines and artifacts.

To avoid false conclusions:

1. List **all repositories** containing related changes.
2. Identify deployment events for **each service**; never treat backend deployment as proof frontend reached production.
3. Document dependencies between both deployments if API compatibility must align.
4. Use release plans/feature flags to coordinate deployment ordering.

### 12.2. One Deployment Containing Multiple Jira Issues

A pipeline deploying from `main` may carry 15 commits across 5 Jira work items. That is **one deployment event** involving **multiple business changes**. Never assume "one Jira issue = one deployment" or treat all issues as having identical QA status.

### 12.3. Branch Deleted After Merge

Branch `feature/PAY-142-...` may be deleted once the PR merges. Git commits, PRs, builds, and deployments can remain within system retention limits, yet do not assume every historical link persists forever. Recording SHA, PR ID, and deployment records keeps audits independent of live branches.

### 12.4. Artifacts Without Direct Source Code

Container images, packages, or binaries can be built across multiple jobs, pipelines, or external CI tools outside Bitbucket. A commit containing a Jira key may not be the revision actually deployed if a build pulled an older artifact or a tag was overwritten.

Therefore:

- Prefer **immutable digests** over mutable tags where supported.
- Embed build provenance/SHA into artifact metadata if a process exists.
- Compare the deployed artifact against the tested build artifact.
- If using CI/CD outside Bitbucket, verify that tool is connected to Jira and emits proper events; never assume Jira automatically knows every deployment.

### 12.5. Smart Commits and Automation Are Separate Layers

In some integrations, **Smart Commits** allow commit message syntax to update work items, log time, or change status under supported rules. That is **not required** for basic commit/build/deployment linking, and may require separate enablement/permissions. This lesson focuses on **traceability**, not auto-transitioning tickets; avoid putting Smart Commit commands into production code before understanding Jira configuration.

## 13. Security, Access Permissions, and Data Governance

### 13.1. Protecting Secrets in Commits, Logs, and Issues

- **Never place secrets in commit messages, code, PRs, or Jira tickets** for easy lookup; a Jira key and identifier link are enough.
- Pipeline logs can contain internal URLs, accidentally printed tokens, and test data; when referencing in Jira, share only **permission-scoped links** and sanitized results.
- Deployment variables/credentials should reside in supported secret mechanisms, separated by environment with least privilege.
- Webhook consumers must verify event origin and enforce replay/idempotency protections; never trust a stranger's request just because it carries a Jira key.
- Self-hosted runners have access to private networks/servers: a green CI status **does not prove the runner is securely configured**.

### 13.2. Controlling Production Impact

Someone with repository Write access does not automatically hold production deploy rights. Inspect **deployment permissions**, branch restrictions, merge checks, and service/automation account permissions.

If a production deployment pipeline carries Jira keys, record who approved it, which run executed, and which artifact was used. When rollback or redeploy is needed, follow authorized runbooks and permissions; **never edit Jira status to substitute for operational actions**.

### 13.3. Principles of Verifiable Reporting

Write:

> "PAY-142 is linked to PR #84; build #218 on main SHA X succeeded. Deployment #227 reported success in production with artifact digest Y. Smoke test Z is awaiting verification."

Do not write:

> "PAY-142 is Done so all users have the feature."

The phrasing above illustrates **precision of expression**, without asserting runs #84/#218/#227 actually exist. If events or evidence are missing, write **UNKNOWN / unverified**.

## 14. Hands-on Exercise: Tracing from Jira to Staging

**Lab context:** Jira Software Cloud sandbox has work item `SHOP-27`: "Add quantity input validation". Bitbucket sandbox workspace `devops-lab` has repository `order-api`, main branch `main`, Pipelines, and `staging` environment. Learner holds appropriate permissions; do not deploy to production in this exercise.

### Part A — Verify Integration

1. Open Jira `SHOP-27` and verify whether Development/Builds/Deployments appear in the lab environment.
2. Note which permissions are required in Jira and Bitbucket to view links.
3. If no integration exists, **do not connect using someone else's admin credentials**; model the chain in a table and note the limitation.

### Part B — Create and Link Code Changes

1. Clone an authorized sandbox repo and run `git remote -v`.
2. Create branch `feature/SHOP-27-validate-input` from the designated base branch.
3. Write a harmless illustrative edit along with a small unit test.
4. Commit with a message **containing `SHOP-27`** and record the SHA.
5. Push the branch and open a PR with the key in the title targeting `main`.
6. Record branch, commit, and PR links/IDs in the report template.

### Part C — Verify Build

1. If Pipelines is enabled, wait for the branch/PR run per lab config.
2. Open the run and record ID, branch, SHA, status, and executed steps.
3. Check whether the build appears on Jira `SHOP-27`; if not, use section 10's checklist to find why.
4. Never mark "pass" when a run is pending or skipped.

### Part D — Verify Staging Deployment

**Only when permitted by the lab and safe deployment scripts already exist:**

1. After approved review/merge, run the pipeline containing the `deployment: staging` step.
2. Open Bitbucket Deployments staging and record run, environment, SHA/artifact, and status.
3. Check whether Jira `SHOP-27` displays the linked deployment.
4. If the link is missing, inspect commit messages of the deployed revision and ancestry (especially under squash).
5. Record staging smoke test results; do not infer production also updated.

If the lab **lacks a real staging environment**, analyze only a hypothetical deployment; do not build deploy scripts into live environments or add production credentials to complete the exercise.

### Part E — Backward Traceability

The instructor supplies a lab deployment event. Students must identify:

- Associated pipeline/build and commit SHA.
- Matching repository, PR, branch, and Jira work items.
- Which tests were recorded for that revision.
- Which artifact/tag was deployed and to which environment.
- What information is still missing to conclude safe operation.

### Completion Criteria

| Criterion | Passing Evidence |
| --- | --- |
| **End-to-end identifier** | Accurate Jira key in branch, commit, PR; SHA recorded. |
| **Layer separation** | Knows commit, build, artifact, deployment, and runtime are distinct objects. |
| **Forward tracing** | From work item to Git, PR, CI run, and staging event. |
| **Backward tracing** | From deployment to artifact/SHA, PR, Jira key, and change rationale. |
| **Result verification** | Build/deploy status tied to exact run and revision; no fake PASS. |
| **Diagnostics** | Knows why a deployment might be hidden due to key, integration, or ancestry. |
| **Security** | No sharing tokens/secrets or exceeding repo/deployment permissions. |

## 15. Evaluation Scenario: Jira Reports Done Yet Production Unchanged

Suppose `PAY-142` transitioned to Done as soon as the PR merged. Testers report staging shows the new validation, while production still accepts negative inputs.

**Do not immediately blame Jira/Bitbucket integration.** Check in order:

1. Was Jira Done set manually or via PR automation? Does the "Done" criterion include production deployment?
2. Into which branch did the PR merge? What are the source/merge SHAs?
3. Which SHA is the main build tied to, and which artifact was produced?
4. Do staging and production share **the exact same artifact digest**?
5. Which production deployment is latest, with what run and timestamp? Was there a new event after PR merge?
6. Which revision is production runtime actually running? Is there a feature flag, canary, cache, or rollback?
7. Do deployments link back to the Jira issue? If not, it might still have deployed without properly connected metadata.
8. If production has not updated, accurately report "not deployed to production" or "runtime unverified", rather than altering Jira without evidence.

### Sample Conclusion

```text
PAY-142:
- PR: Merged to main, code included in main build.
- Build: Succeeded on recorded SHA.
- Staging: Deployed artifact X, smoke tests passed in lab.
- Production: No evidence of artifact X deployment; runtime still
  exhibits old behavior.
- Decision: Do not treat feature as released to production; coordinate
  with release owner to review rollout and rollback plans.
```

This conclusion separates **Jira work status** from **operational state**, helping the team act accurately instead of arguing over a Done label.

## 16. Self-Check Questions

**1. Why put the Jira key in both branch names and commit messages?**  
A branch key helps link code activity, especially branch builds, to the work item; a commit key is the vital anchor for linking deployments containing that commit. Using both makes traceability more resilient.

**2. Does a merged PR mean code is in production?**  
No. Merging only updates the target branch; builds, artifacts, production deployments, and runtime checks are still required per workflow.

**3. What does a green build prove?**  
That configured steps in a run tied to a specific revision succeeded. It does not prove every business case, security requirement, or production readiness passed.

**4. Does a successful deployment mean every user is on the new code?**  
Not necessarily. You must verify runtime version, artifacts, rollout/feature flags, and health checks.

**5. Why might Jira omit a deployment even though Pipelines ran successfully?**  
There may be no deployment step, integration errors/missing permissions, missing keys in commit messages, or keyed commits unreachable from the deployed revision.

**6. With squash merge, why might feature commit SHAs disappear from `main` history?**  
Squash creates a new combined commit with a different SHA; cross-reference the PR/squash commit and keep the Jira key in the new message for traceability.

**7. What if Jira displays a PR link but viewers get 404 in Bitbucket?**  
Check private repository permissions separately in Bitbucket; Jira permissions do not grant code read access.

**8. Does a Jira issue marked Done automatically reflect production deployment?**  
No. Done is governed by separate workflows/automations; deployment is a CI/CD event requiring evidence.

**9. Why record artifact digests rather than commit SHAs alone?**  
Because multiple differing builds/artifacts can stem from the same source or tags can be overwritten; digests uniquely identify the exact deployed package.

**10. When one deployment covers multiple Jira issues, how should status be recorded?**  
Record one deployment event listing the related work items, while evaluating each issue against its own criteria and tests; do not assume all passed QA.

**11. If a pipeline uses CI/CD outside Bitbucket, will Jira automatically see all deployments?**  
Not by default. That tool must be connected, configured to emit events, and receive proper Jira keys.

**12. Where should you start when backward-tracing a production bug?**  
From the active production deployment and actual artifact/revision, then trace builds, commits, PRs, Jira work items, and test evidence.

**13. Why check permissions when sharing logs and Jira links?**  
Because logs can contain sensitive data; Jira links do not grant Bitbucket permissions, and exposing code/credentials to unauthorized people creates risk.

**14. What is the difference between "not visible in Jira" and "not deployed"?**  
Not visible in Jira can simply mean missing link/integration data. Concluding something was not deployed requires checking deployment history and runtime state at the authoritative source.

## References

1. [Integrate Bitbucket with Jira — Atlassian Support](https://support.atlassian.com/jira-cloud-administration/docs/integrate-bitbucket-with-jira/) — Connecting Jira Cloud and Bitbucket Cloud to display branches, commits, PRs, builds, and deployments.
2. [Integrate Jira and Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/integrate-jira-and-pipelines/) — Using Jira keys in branches/commits and syncing build/deployment statuses.
3. [View development information for a work item — Atlassian Support](https://support.atlassian.com/jira-software-cloud/docs/view-development-information-for-an-issue/) — The Development panel and required permissions to view development tools.
4. [Reference work items in your development work — Atlassian Support](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/) — Linking work items to branches, commits, and PRs.
5. [Set up your deployment integration — Atlassian Support](https://support.atlassian.com/jira-cloud-administration/docs/set-up-your-deployment-integration/) — Pipeline, integration, and Jira key configuration requirements for displaying deployments.
6. [Set up and monitor deployments — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/) — Viewing environments, deployment history, commits, diffs, and related Jira work items.
7. [JQL developer status — Atlassian Support](https://support.atlassian.com/jira-software-cloud/docs/jql-developer-status/) — JQL fields for commit, PR, and build statuses.
8. [Bitbucket Cloud deployments missing under Jira issue key — Atlassian KB](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-deployments-are-missing-under-a-jira-issue-key/) — Cases where deployments fail to link because commits bearing Jira keys are unreachable in ancestry from the deployed revision.

## Summary

Work traceability across Jira and Bitbucket must connect **business intent → branch/commit/PR → build → artifact → deployment → runtime verification**. The Jira key acts as the shared identifier, yet placement matters: **branches** link builds, while **commit messages** are especially critical for linking deployments. Learners must cross-check **commit SHAs, pipeline runs, artifacts, and environments** rather than relying solely on Done, Merged, or SUCCESSFUL statuses. When information is absent from Jira, verify integrations, permissions, keys, revisions, and Git ancestry before concluding code was not deployed. A clear evidence chain makes code review, releases, change governance, and DevOps incident investigations far more trustworthy.
