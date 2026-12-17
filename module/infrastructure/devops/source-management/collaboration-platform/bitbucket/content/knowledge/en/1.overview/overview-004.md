# Workflow from Change Request to Pull Request and Deployment

> **Module:** COLLABORATION_BITBUCKET — organizing development collaboration on Bitbucket via workspaces, Git repositories, permissions, branches, pull requests, and code reviews; combining merge checks, Bitbucket Pipelines, webhooks, runners, and security to manage team changes and releases.  
> **Example scope:** Bitbucket Cloud, an application service with main branch `main` and `staging`/`production` environments. Screen names, features, and limits may differ between Bitbucket Cloud and Bitbucket Data Center or across service plans.

## Learning Objectives

After this lesson, learners will be able to:

1. Describe the sequence of activities from a business requirement to a deployed and verified Git change.
2. Distinguish the roles of workspace, repository, branch, pull request (PR), merge check, pipeline, and deployment environment.
3. Practice creating a branch per requirement, committing, pushing, opening a PR, handling reviews, and merging safely.
4. Design automated and manual control gates before promoting a release to production.
5. Identify deliverables, owners, traceability methods, and recovery options when a release encounters an error.

## 1. Overview of a Controlled Change

A request such as "API returns a clear message when the payment service times out" is only complete when the source code is verified, integrated into the integration branch, deployed, and actual behavior is confirmed. A successful commit does not equate to a successful release.

In Bitbucket, a typical workflow consists of:

```mermaid
flowchart TD
    A["Change request / ticket"] --> B["Clarify acceptance criteria and risks"]
    B --> C["Create branch from main"]
    C --> D["Edit code, test locally, commit"]
    D --> E["Push branch, open pull request"]
    E --> F["Pipelines checks PR"]
    E --> G["Teammate code review"]
    F --> H{"CI passed, review passed, merge checks passed?"}
    G --> H
    H -- "No" --> I["Fix bugs / resolve comments"]
    I --> D
    H -- "Yes" --> J["Merge into main"]
    J --> K["Pipeline on main: build, test, create artifact"]
    K --> L["Deploy staging, run smoke tests"]
    L --> M{"Approved for release?"}
    M -- "No" --> N["Block release and remediate"]
    M -- "Yes" --> O["Deploy production"]
    O --> P["Monitor, verify, close ticket"]
    P --> Q{"Incident?"}
    Q -- "Yes" --> R["Rollback / remediate and report"]
    Q -- "No" --> S["Done"]
```

At every state transition, **evidence** is needed: the ticket has acceptance criteria, commits reference the ticket ID, the PR has reviewers, the pipeline has run results, the environment has a deployment history, and the release has monitoring results.

| Stage | Responsible Person / Team | Required Output | Condition to Proceed |
| --- | --- | --- | --- |
| Intake | Product owner, requester | Ticket, priority, acceptance criteria | Scope is clear, owner assigned |
| Implementation | Developer | Branch, commits, local tests | Change matches requirements, no leaked secrets |
| Review | Developer, reviewers | PR, discussions, approvals, CI status | No blockers remaining, merge policy met |
| Integration | User with merge permission | Commit on `main` | Protected target branch, appropriate CI |
| Deployment | Pipeline, release owner | Artifact, deployment record | Staging verification and production permissions met |
| Verification | QA, operations, requester | Smoke tests, logs/metrics, updated ticket | Functionality correct, recovery plan available |

### Where Do Bitbucket Components Fit?

- **Workspace** is the working space for managing members, groups, and resources.
- **Project** groups related repositories and can be used to manage group-based permissions.
- **Git repository** holds source code, commit history, branches, PRs, and Pipelines configuration.
- **Branch** isolates work in progress from the already-integrated branch.
- **Pull request** is where code between the source and destination branches is compared, discussed, revised, and approved for merging.
- **Branch restrictions/merge checks** govern who can push/merge and the conditions required to merge.
- **Bitbucket Pipelines** automatically runs builds/tests, creates packages, and deploys per configuration in `bitbucket-pipelines.yml`.
- **Deployment environment** ties a deployment step to an environment, configuration variables, and deployment history.
- **Webhook** sends events from Bitbucket to other systems; **runner** executes Pipelines jobs on team-managed infrastructure when needed.

## 2. Preparing a Repository for Team Collaboration

Suppose a team owns the `checkout-api` repository in workspace `acme-dev`. The `main` branch holds integrated code; each change is developed on a short-lived branch such as `feature/BIT-142-timeout-response` or `fix/BIT-142-timeout-response`. Other branching models can be used, but the examples below follow this model.

Before starting, administrators and the team should agree on:

1. **Access permissions:** grant permissions by group following least privilege. Read-only users do not need Write access; never share accounts or authentication keys.
2. **Protected branches:** restrict direct pushes to `main`, limit who can merge, and require changes to go through PRs.
3. **Reviewers:** set default reviewers or code ownership rules where appropriate; reviewers must have sufficient context and time to evaluate.
4. **Merge checks:** e.g., at least one or two approvals, no open tasks, passing build on the latest commit. **Note:** *blocking* merges when certain merge checks fail depends on the Bitbucket Cloud plan/options; some configurations only display warnings. Administrators must verify the actual enforcement mode.
5. **CI/CD and environments:** enable Pipelines, configure `staging`/`production`, deployment permissions, and secret storage. Protect the production environment separately from merge permissions.

Branch restrictions/merge check configurations are typically found in repository or project settings. Write permission on a repository **does not automatically** grant production deployment permission.

### Branch and Commit Conventions

| Element | Example | Meaning |
| --- | --- | --- |
| Ticket | `BIT-142` | Tracking ID for requirement/discussion |
| Branch | `fix/BIT-142-timeout-response` | Change type and purpose |
| Commit | `fix(api): return 504 on upstream timeout (BIT-142)` | Describes a verifiable change |
| PR | `BIT-142: Handle payment gateway timeout` | Proposal to integrate code |
| Destination branch | `main` | Where approved changes are consolidated |
| Artifact | `checkout-api:<commit-sha>` | Identifiable and redeployable build |

One rigid naming style is not mandatory. What matters is maintaining consistent linkage across **requirement → code → PR → release**.

## 3. Step 1 — Receiving and Clarifying the Requirement

Running scenario for this lesson:

> **BIT-142 — Handling unresponsive payment gateway:** Currently, when the payment service times out, the API returns a generic 500 error. The team needs to return an appropriate HTTP 504 status, log `requestId` for tracing, and avoid logging payment tokens.

A ticket can be managed in Jira or another work-tracking tool; Bitbucket provides PRs and Git history to link execution. Ticket IDs used in examples are illustrative only.

**Minimum ticket information:**

- **Problem and impact:** users struggle to distinguish transient errors from system errors; operations struggles to find logs.
- **Acceptance criteria:** when the dependency times out, the endpoint returns 504 and a standard error code; logs include `requestId` without tokens; success scenarios continue to work.
- **Scope:** modify the handler and tests; do not alter UI or other payment contracts.
- **Risks:** misclassifying errors may mask internal bugs; payment operations may require safeguards against duplicate execution.
- **Verification method:** unit tests, integration tests simulating timeout, smoke tests on staging.
- **Rollback path:** previous artifact available, redeployment procedure known; database changes (if any) must remain rollback-compatible.

Before writing code, developers should ask "When is the requirement considered complete?", "Who verifies the criteria?", and "Are there impacts on API clients, data, or security?". If answers are unclear, update the ticket before writing complex code.

## 4. Step 2 — Creating a Branch from the Base Branch

The following commands assume the learner has cloned the repository, configured Git, and has push permission to the repository.

```bash
# Sync remote info and ensure main is at the latest state
git fetch origin
git switch main
git pull --ff-only origin main

# Create a dedicated branch for BIT-142
git switch -c fix/BIT-142-timeout-response

# Confirm current branch and starting point
git branch --show-current
git status
```

Explanation: `git fetch` retrieves new remote refs; `git pull --ff-only` avoids unexpected merge commits on the local `main` branch; `git switch -c` creates and switches to the working branch. If the working tree has unsaved changes, handle them properly before switching branches; do not run destructive commands just to continue an example.

**Do not work directly on `main`:** when every feature is committed onto the shared branch, isolating changes, reviewing, or rolling back becomes much harder.

## 5. Step 3 — Small Changes, Local Testing, and Committing

The developer updates timeout handling, adds negative/positive tests, and inspects the diff. For a Node.js project, reference commands might be:

```bash
# Depends on actual scripts in package.json
npm ci
npm run lint
npm test

# Check modified files and whitespace errors
git status
git diff --check
git diff

# Stage only portions truly belonging to BIT-142
git add -p
git commit -m "fix(api): return 504 on upstream timeout (BIT-142)"
git push -u origin fix/BIT-142-timeout-response
```

`npm ci` uses the existing lockfile and suits repeatable installations in CI. The `lint`/`test` commands only run when the repository defines those scripts; for other languages, substitute the project's tooling.

**Commit quality:** separate behavioral changes, tests, and configurations if doing so helps reviewers understand; never include temporary files, secrets, logs with real data, or unrelated code in commits. If multiple iterations are needed, additional commits can be added; the team can squash upon merge per selected policy.

When new changes arrive on `main` while work is in progress, sync the working branch:

```bash
git fetch origin
git switch fix/BIT-142-timeout-response
git merge origin/main

# Resolve conflicts (if any), re-run tests, then push
git push
```

This is updating via merge. `rebase` is also valid if the team agrees on keeping linear history, but it rewrites commits on the branch and may require `git push --force-with-lease`; never rewrite history on a branch actively shared by multiple people without coordination.

## 6. Step 4 — Creating a Pull Request with Full Context

In the Bitbucket UI, open the repository, select **Create → Pull request** (depending on UI layout), and confirm:

- **Source:** `fix/BIT-142-timeout-response`.
- **Destination:** `main`.
- **Title:** `BIT-142: Handle timeout when calling payment gateway`.
- **Reviewers:** at least one person familiar with the API contract and, when appropriate, a security/operations owner.
- **Diff/commits:** contains only changes belonging to the ticket.

A good PR description answers "why this change?", "what changed?", "how was it tested?", and "what happens if it fails?". A template can be used:

```markdown
## Context
BIT-142: API currently returns HTTP 500 when the payment gateway times out.

## Changes
- Classify external service timeouts and return HTTP 504.
- Attach requestId to logs, strip sensitive tokens.
- Add unit/integration tests for timeout and happy path.

## Verification
- [x] Lint and unit tests on developer machine
- [x] Integration test simulating upstream timeout
- [ ] CI on PR passed
- [ ] QA confirmed on staging (after merge)

## Risks and rollback
HTTP handler code change, no schema changes.
If regression occurs: redeploy previous stable artifact.
```

Checkboxes about CI in the description are merely author-updated text; **Bitbucket's pipeline status** is the authoritative source of CI results. Ticket links, test results, screenshots/metrics, or request–response examples should be added when they help reviewers verify faster.

### How to Review?

Reviewers read the diff for behavior and risk, not just syntax. For BIT-142, key questions include: could 504 be returned for every kind of error; are timeout tests deterministic; could requests be processed twice; do logs leak payment details; do clients need API contract changes?

A practical review cycle:

1. Reviewers leave specific comments or tasks on code lines and may request changes.
2. The author responds with explanations, updates code, or adds tests, then pushes new commits to the branch.
3. The pipeline re-runs per its trigger; reviewers check the **latest commit version** before approving.
4. Outstanding tasks are resolved; approvals and merge checks must satisfy repository policy.

Do not treat approval as a rubber stamp. For payment logic, authentication, databases, or infrastructure, an owner from the corresponding domain may be needed.

## 7. Step 5 — Using Bitbucket Pipelines as a Technical Gate

Pipelines configuration resides at the repository root in `bitbucket-pipelines.yml`. The example below assumes a Node.js app with `package-lock.json`, `lint`/`test`/`build` scripts, an output `dist/` folder, and a `scripts/deploy.sh` script that deploys from the build output. **This is a template to adapt to each project, not a pipeline that runs verbatim on every repository.**

```yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: Verify pull request
          caches:
            - node
          script:
            - npm ci
            - npm run lint
            - npm test
            - npm run build

  branches:
    main:
      - step:
          name: Build and test main
          caches:
            - node
          script:
            - npm ci
            - npm run lint
            - npm test
            - npm run build
          artifacts:
            - dist/**
      - step:
          name: Deploy staging
          deployment: staging
          script:
            - sh scripts/deploy.sh staging dist
      - step:
          name: Deploy production
          deployment: production
          trigger: manual
          script:
            - sh scripts/deploy.sh production dist
```

**How to read the configuration:**

- `pull-requests: '**'` runs the verification step when a matching PR is created/updated. PR pipelines can run **concurrently** with branch pipelines if rules overlap; avoid waste by reviewing triggers.
- `branches: main` defines the job sequence when a new commit lands on `main`, typically after a merge.
- `npm ci`, lint, test, and build catch bugs before release. Integration tests, dependency/secret scanning, type checking, or quality gates can be added as needed.
- `artifacts: dist/**` passes build outputs from the first step to subsequent steps within the **same pipeline**. Pipelines artifacts have a retention limit; for workflows with long approval windows, push immutable versioned artifacts to a registry/object storage for later redeployment.
- `deployment: staging` and `deployment: production` link steps to environments in Bitbucket Deployments; environment-specific variables are injected per repository settings.
- `trigger: manual` requires an authorized user to explicitly trigger the production deployment step. Typically, the first step of a pipeline cannot be manual; this example has an automated step preceding it.

**Distinguish two control gates:** a *merge check* decides whether a PR can be merged, while a *deployment gate* decides whether an integrated build can be promoted to an environment. A passing pipeline does not replace review of requirements, security risks, or release decisions.

To enforce merge checks in Bitbucket Cloud, administrators configure branch restrictions/merge checks such as minimum approvals, zero unresolved tasks, and successful builds. A Premium plan may be required to **strictly block merges** rather than only warn; verify actual permissions and plan.

## 8. Step 6 — Controlled PR Merging

Once CI passes, review is complete, and there are no branch conflicts, the authorized merger performs a final check:

- Ticket and acceptance criteria still match what was implemented.
- Diff contains no unrelated changes or secrets.
- Build results correspond to the **latest commit**, not just an earlier commit that passed.
- Approval count, open tasks, and branch restrictions are satisfied.
- The release owner knows the release window, configuration changes, and rollback path.

Bitbucket can offer **merge commit**, **squash**, or **fast-forward** strategies depending on repository settings. A merge commit preserves merge boundaries in history; squash collapses multiple PR commits into one commit; fast-forward keeps history linear when eligible. Teams should choose a consistent strategy that balances traceability and ease of rollback.

After merging, short-lived branches can be deleted when no longer needed. Never run `git push --force` or `git reset --hard` on shared branches to "fix" released history. If a PR is rejected, document the reason and handle it through the proper process rather than bypassing control gates.

## 9. Step 7 — Deploy to Staging First, Then Production

### On Staging

The `main` pipeline builds, deploys to staging, and provides the build for QA verification. For BIT-142, smoke tests should cover three cases:

1. Upstream succeeds → API still returns a success response adhering to the contract.
2. Simulated upstream timeout → API returns 504 with a consistent error code.
3. Log lookup by `requestId` → event is found; contains no tokens, passwords, or sensitive payment data.

Additionally, test client compatibility, latency, health checks, and migrations if any. If staging fails, halt the release pipeline, fix via a new PR or controlled change, and re-run.

### Gate to Production

A release owner reviews staging results, impact scope, and recovery plans. A `trigger: manual` production step is one operational control option; for stricter systems, configure per-environment deployment permissions and approvals outside the pipeline. Bitbucket Cloud offers capabilities to restrict who/which branches can deploy depending on the plan; do not mistake a manual button for a multi-stage approval workflow.

During deployment, prioritize:

- **A uniquely identified artifact** by commit SHA or digest; deploy the exact version verified on staging.
- **Isolated environment variables:** never mix staging and production URLs, resources, or credentials. Store secrets in dedicated secret management/secured variables, never commit them to Git, and never print them in logs.
- **Backward-compatible changes:** data migrations and API changes need expand/contract strategies or feature flags when rollback carries risk.
- **Post-deployment observation:** monitor health endpoints, 5xx rates, latency, logs, and alerts over an observation window proportional to risk.

The example above uses pipeline artifacts to illustrate passing builds between steps; in production, a registry with immutable versions generally makes re-releasing/rollback and traceability more durable.

### Closing the Ticket

Only mark "Done" after obtaining evidence that production behavior meets acceptance criteria or agreed acceptance rules. Record the PR/merge commit, artifact version, deployment, smoke test results, and release decision. If an incident occurs, link the incident and remediation actions to the ticket.

## 10. When Errors Happen: Stop, Recover, and Investigate

| Symptom | Priority Action | What to Verify |
| --- | --- | --- |
| Red CI on PR | Inspect failed step logs, fix code/tests, push again | New build is tied to the latest commit |
| PR has conflicts | Update branch from destination branch, resolve conflicts, re-test | Teammates' changes are not lost |
| Missing approvals | Invite the right reviewers, provide context, resolve tasks | Merge policy is not bypassed |
| Wrong behavior on staging | Stop release, collect logs, fix via PR | No unrecorded environment changes exist |
| Production errors spike | Trigger incident response, consider redeploying previous stable artifact | Database/API state allows rollback |
| Wrong logic already merged | Create a fix PR or revert commit according to merge type | CI, review, and pipeline re-verified |

**Rollback is not always as simple as undoing Git.** Reverting introduces a new commit to invert code changes; redeploying restores the environment to an older artifact; both have limits if data schemas, events, or external side effects have changed. Never run history-rewriting commands on `main`. For merge commits, the revert procedure differs from squash commits; identify the exact commit and parent before acting.

After stabilizing, document root cause, impact window, detection method, and preventive actions (new tests, alerts, merge checks, runbooks) so incidents improve the workflow.

## 11. Webhooks, Runners, and Security in the Same Flow

### Webhooks: Connecting Other Systems

If an organization uses notification services, change management systems, or CI outside Bitbucket, webhooks can send events such as push or PR created/updated/merged to that system's endpoint. A webhook is an **event notification**; it does not prove code is safe or deployment succeeded.

When receiving webhooks:

1. Select exact events and an HTTPS endpoint; restrict permission to configure webhooks.
2. Use a webhook secret and validate the HMAC signature on the **raw request body** before processing.
3. Design idempotent handling, log event IDs, and avoid re-triggering deployments on duplicate deliveries.
4. Never allow webhooks from arbitrary branches to auto-deploy to production without authentication, branch conditions, and appropriate permissions.

### Runners: Running Pipelines on Team Infrastructure

Bitbucket Pipelines can use Bitbucket-managed execution environments or a **self-hosted runner** on company machines/infrastructure. Runners are useful when build steps need internal resources, private networks, or specialized tooling. However, runners execute repository code: isolate jobs, limit system and network privileges, keep runners updated, and prevent untrusted PR code from accessing production secrets. Linux Shell runners and container-based runners have different isolation characteristics; do not assume identical security properties.

### Cross-Cutting Security Principles

- Grant role-based permissions: reviewers/mergers/deployers hold distinct responsibilities; separate production deployment rights when needed.
- Protect `main` and release branches with branch restrictions and verify effective permissions.
- Store secrets in dedicated secret stores or secured/deployment variables; restrict token scope and lifetime.
- Never expose secrets in commits, PR descriptions, build logs, comments, or webhook payloads.
- Prefer short-lived, narrow-scoped identities for cloud integrations; manage and rotate credentials.
- Ensure traceability: who requested, who approved, which commit, which pipeline, which artifact, which environment.

## 12. Integrated Role-Based Practice

**Exercise:** create a small change tagged `BIT-142` in a test repository; deploying to real infrastructure is unnecessary if no environment is available. Split roles into Developer, Reviewer, and Release owner (one person can simulate multiple roles in a lab, while keeping responsibilities distinct).

| Step | Tasks to Perform | Evidence to Submit |
| --- | --- | --- |
| 1 | Write a ticket with bug description, three acceptance criteria, and risks | Ticket URL or text |
| 2 | Create a branch from `main` and add illustrative code/tests | Branch name, commit hash, test results |
| 3 | Push, open a PR with correct source/destination and template description | PR URL, screenshot, or description text |
| 4 | Reviewer leaves at least one reasoned comment; developer addresses it | Discussion and update commit |
| 5 | Trigger CI, check status, configure policy per permitted access | Pipeline results and merge checklist |
| 6 | Merge then simulate/staging deployment | Commit on main, build, deployment record |
| 7 | Run smoke tests and describe rollback approach | Test result table, recovery version |

**Self-assessment:**

1. Why is a green build before a review-fix commit insufficient for merging?
2. The team has one approval and a passing pipeline, yet an open task remains; should it be merged, and which policy decides?
3. Why shouldn't production passwords be stored in `bitbucket-pipelines.yml`?
4. What is the difference between a successful merge, a successful deploy, and user confirmation that the feature works correctly?
5. When production fails after a non-backward-compatible schema change, why might redeploying the old artifact be insufficient?

**Completion criteria:** ability to trace from ticket to commit, PR, CI, and deployment; explain who approves each gate; know when to halt a release if a condition is unmet; and identify a rollback approach appropriate to the change's risk.

## 13. Official References

The documentation and features below describe **Bitbucket Cloud**; before configuring Bitbucket Data Center, consult documentation for the exact product and version.

- [Atlassian — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/)
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/)
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/)
- [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
