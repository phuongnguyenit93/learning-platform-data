# What is Bitbucket and Its Role in DevOps Source Management

## Learning Objectives

After this lesson, learners will be able to:

- Explain what Bitbucket is, the relationship between **Git** and **Bitbucket**, and why DevOps teams need a source code collaboration platform.
- Identify the roles of **workspace, project, repository, branch, pull request (PR)**, and **code review** in team-based development.
- Describe how **merge checks, Bitbucket Pipelines, webhooks, and runners** connect source code management with software testing, integration, and release.
- Build a basic collaboration workflow with access control, critical branch protection, and safe change handling.

## 1. What is Bitbucket?

**Bitbucket** is a Git repository management and software development collaboration platform provided by Atlassian. Bitbucket helps a team host repositories on a server, exchange code changes through pull requests, verify quality before merging, and connect source code to CI/CD pipelines.

Distinguish between two components that are often confused:

| Component | Primary Role | Example |
| --- | --- | --- |
| **Git** | Distributed version control system; records commits, branches, change history, and supports merging. | Commands `git commit`, `git branch`, `git merge` on a developer's machine. |
| **Bitbucket** | Service that organizes Git repositories on a server and provides collaboration, permissions, pull requests, and automation features. | Inviting users to a repository, requiring PR reviews, running a pipeline after each push. |

A developer can still use Git without a network connection. However, when multiple people develop a product together, they need a shared place to share commits, discuss changes, control who can introduce code into the main branch, and know which version has been tested. Bitbucket provides the environment for these activities.

**Product scope:** The UI and configuration examples in this lesson prioritize **Bitbucket Cloud**, the hosted platform operated by Atlassian. Bitbucket Data Center is deployed on organization-managed infrastructure; configuration methods, permission names, CI/CD capabilities, and merge check enforcement may differ. In actual deployments, refer to the documentation for the exact version and service plan.

## 2. Role of Bitbucket in DevOps

DevOps focuses on collaboration between Development and Operations, automating verification steps, and delivering changes to runtime environments in a repeatable, traceable manner. **The Git repository is the input source for many DevOps processes**: a single commit can trigger tests, produce a build, deploy to staging, and provide a trail for incident investigation.

In that chain of work, Bitbucket fulfills the following roles:

1. **A shared source of change history:** Commits, branches, and tags help the team identify code versions, authors, timestamps, and change contents.
2. **A work coordination hub:** Pull requests centralize the change objective description, discussions between author and reviewers, and test evidence.
3. **A quality control gate:** Access permissions, branch restrictions, and merge checks reduce the risk of unreviewed code going straight into critical branches.
4. **An automation trigger point:** Bitbucket Pipelines or external CI/CD systems can react to pushes, PRs, tags, or other events.
5. **A link between development and release:** Commits and pipeline runs help trace a release back to the exact changes and associated verification results.

```mermaid
flowchart LR
    A["Developer<br/>writes code and commits"] --> B["Push to<br/>Bitbucket repository"]
    B --> C["Pull request<br/>and code review"]
    C --> D["Merge checks<br/>and CI results"]
    D --> E["Merge into<br/>main branch"]
    E --> F["Build, test,<br/>deploy"]
    F --> G["Monitoring<br/>and feedback"]
    G -. "Further improvements" .-> A
```

Bitbucket does not replace all DevOps tools on its own. A system may still need artifact repositories, infrastructure management, monitoring, incident management, or other CI/CD tools. Bitbucket's value lies in providing a reliable coordination point between **source code, people, and the rules for delivering changes into production**.

## 3. Foundational Concepts

### 3.1. Workspace, Project, and Repository

With Bitbucket Cloud, you can visualize the organizational structure as follows:

```text
Workspace: nhom-san-pham
├── Project: Ecommerce
│   ├── Repository: checkout-service
│   └── Repository: catalog-service
└── Project: Platform
    ├── Repository: deployment-config
    └── Repository: shared-libraries
```

- **Workspace:** An organization/team-level collaboration space where members and collections of repositories are managed.
- **Project:** A grouping of repositories belonging to the same product, department, or objective; helps locate and organize resources.
- **Repository (repo):** A Git repository containing the code, configuration, commits, branches, and tags of a software unit.

In the example, `checkout-service` and `catalog-service` may belong to the same e-commerce product yet be developed, tested, and released independently.

You should not assume every workspace member needs write access to every repository. Access permissions can be granted by role, group, and scope supported by the platform. Administrators must verify effective permissions at each level before applying them to production environments.

### 3.2. Commit, Branch, Tag, and Remote

| Concept | Meaning | Common Usage |
| --- | --- | --- |
| **Commit** | An identified snapshot of a set of changes in Git history. | Tracing a bug fix or a configuration change. |
| **Branch** | A pointer to a line of development; allows working separately and merging later. | `main`, `feature/order-validation`, `fix/payment-timeout`. |
| **Remote** | A reference name pointing to a remote repository; usually `origin`. | `git push origin main`, `git fetch origin`. |
| **Tag** | A label attached to a commit; commonly used to mark a release. | `v1.4.0`. |
| **Pull request** | A proposal to integrate changes from a source branch into a destination branch, accompanied by discussion and checks. | PR from `feature/order-validation` into `main`. |

**A branch is not synonymous with a deployment environment.** A branch such as `main` stores a line of code; an environment such as `staging` or `production` is where the application runs. The CI/CD pipeline governs which commit is deployed to which environment.

### 3.3. Roles in a Change

The **author** develops the code and creates the PR. The **reviewer** reads, discusses, and confirms that the change meets requirements. The **maintainer** is responsible for keeping the main branch stable and configuring permissions and merge rules. **CI/CD** automatically checks what can be machine-verified. In a small team, one person may wear multiple hats, but the independence of the review step should be preserved for risky changes.

## 4. Git Collaboration Workflow on Bitbucket

Suppose the team is developing `checkout-service` and needs to add order validation before checkout. A common workflow has the following steps.

### Step 1 — Fetch Source Code and Create a Working Branch

```bash
# Hypothetical URL, replace with your team's repository path
git clone git@bitbucket.org:demo-team/checkout-service.git
cd checkout-service

git switch main
git pull --ff-only origin main
git switch -c feature/order-validation
```

`git pull --ff-only` helps avoid creating unintended merge commits when updating the local branch. The `git switch` syntax requires a relatively recent Git version; with older Git, you can use `git checkout -b`. Use HTTPS or SSH to connect depending on the team's authentication policy.

### Step 2 — Edit, Test, and Commit

```bash
# After updating code and corresponding tests
git status
npm test
git add src tests
git diff --cached
git commit -m "Validate order data before checkout"
```

The `src` and `tests` directories are only examples; replace them with your project's structure. Inspect `git diff --cached` before committing to avoid accidentally adding files containing secrets, personal data, or generated tool artifacts. A commit should have a clear purpose and a message informative enough for others to understand.

### Step 3 — Push the Branch and Open a Pull Request

```bash
git push -u origin feature/order-validation
```

On Bitbucket, create a PR with **source branch** `feature/order-validation` and **destination branch** `main`. The PR description should include:

- **Why the change is needed:** The system currently allows orders missing required data.
- **What changed:** Added input validation and error messages; added unit tests.
- **How it was tested:** Local test results, link to pipeline run if available.
- **Risks and rollback:** May affect older clients; revert the commit/PR if needed.

Attach issue IDs, screenshots, or documentation when they help reviewers understand the new behavior. Choose reviewers who understand the affected code area.

### Step 4 — Review, Address Feedback, and Merge

Reviewers read the diff and evaluate logic, potential bugs, security, test sufficiency, and operational impact. Reviewers can comment inline or on the PR as a whole. The author makes updates directly on the PR branch:

```bash
# After addressing review comments
git add src tests
git commit -m "Handle invalid order quantities"
git push
```

Once merge conditions are satisfied, an authorized user performs the **merge** through the Bitbucket UI. How commits are created during a merge (merge commit, squash, or fast-forward) depends on the repository policy. Delete the feature branch after completion if the team no longer needs it.

**Principle:** Do not push directly to `main` to bypass review; do not treat a green CI status as proof that business logic is definitely correct. CI complements human review.

## 5. Quality Control with Pull Requests and Merge Checks

A pull request is a **reviewable unit of change**, not merely a Git operation. It records who proposed it, who reviewed it, why the change was needed, test results, and the merge decision.

### How Do Branch Restrictions and Merge Checks Differ?

| Mechanism | What Does It Control? | Example |
| --- | --- | --- |
| **Branch restrictions** | Who can push, edit, or perform specific operations on a branch or group of branches. | Only the maintainer group can write directly to `main`. |
| **Merge checks** | Conditions that must be met before allowing or confirming a PR merge. | Require reviewer approval, no unresolved review tasks, successful build. |
| **Pipeline checks** | Automated testing that produces results for the team and merge checks to use. | Unit tests, linting, dependency checks, build. |

The types of merge checks, their ability to **block** merges, and how they are administered depend on Bitbucket Cloud/Data Center and the active plan/features. You must verify the actual policy and bypass permissions; displaying a warning is different from actually blocking a merge.

A minimum policy for the main branch might include:

1. Developers create a PR instead of pushing directly to `main`.
2. At least one appropriate reviewer approves, preferably someone who did not author the change.
3. Required test pipelines complete successfully on the exact commit version to be merged.
4. Critical review comments or tasks have been resolved.
5. Only authorized members can merge; emergency changes require an exception-logging process.

Do not mechanically increase the required number of approvals. The goal is to verify quality and accountability while keeping review turnaround fast enough for the team to release frequently.

## 6. Bitbucket Pipelines: From Commit to CI/CD

**Bitbucket Pipelines** is the CI/CD capability integrated with Bitbucket Cloud. Teams define automated steps in the `bitbucket-pipelines.yml` file at the repository root. Pipelines can run when code is pushed, on pull requests, on specific branches, or when triggered manually depending on configuration.

Common stages:

- **Continuous Integration (CI):** Install dependencies, lint, run unit tests, perform security checks, and build to catch errors early when integrating changes.
- **Continuous Delivery:** Prepare release-ready artifacts, allowing deployment when a decision is made.
- **Continuous Deployment:** Automatically deploy when conditions are met; requires appropriate controls and rollback capability.

Illustrative example for a Node.js project that already has `lint`, `test`, and `scripts/deploy-staging.sh`:

```yaml
# bitbucket-pipelines.yml (example; only works when the project has the corresponding scripts)
image: node:22

pipelines:
  default:
    - step:
        name: Lint and unit test
        caches:
          - node
        script:
          - npm ci
          - npm run lint
          - npm test

  branches:
    main:
      - step:
          name: Verify main
          caches:
            - node
          script:
            - npm ci
            - npm run lint
            - npm test
      - step:
          name: Deploy staging
          deployment: staging
          script:
            - ./scripts/deploy-staging.sh
```

In this example, the default pipeline checks branches that do not match a specific configuration; `main` specifically has two steps for verification and staging deployment. The deployment script is something the project must provide; the configuration above does not automatically grant access to the staging environment. A real-world system also needs strategies for artifact storage, environments, access permissions, approval timing, and rollback.

**Note on secrets:** Do not hardcode tokens, passwords, private keys, or production connection details directly in YAML or the repository. Use the supported secret variable management mechanism, grant least-privilege permissions, and restrict secret read access on runners. For critical builds, consider pinning image/dependency versions to improve reproducibility and reduce supply-chain risk.

### What is a Runner?

A **runner** is the environment/component that executes jobs. With Pipelines, teams can use execution infrastructure provided by Atlassian or a **self-hosted runner** when internal network access, environment control, or dedicated resources are needed, depending on platform and configuration.

For example, a pipeline that needs to connect to a test system accessible only inside a corporate VPN can run on a self-hosted runner in an authorized network. Runners must be kept updated, monitored, have jobs isolated, and have credentials protected. **Placing a runner inside an internal network does not mean all pipelines should be allowed to access every internal system.**

## 7. Webhooks: Connecting Bitbucket to Other Systems

**Webhooks** allow Bitbucket to send HTTP notifications to an endpoint when subscribed events occur, such as a repository push or a PR status change. They are suitable when a team uses Jenkins, a policy-checking service, a chat system, or an external deployment platform.

```mermaid
sequenceDiagram
    participant D as Developer
    participant B as Bitbucket
    participant W as Webhook receiver
    participant C as External CI/CD
    D->>B: Push commit
    B->>W: HTTP POST push event
    W->>W: Authenticate and validate event
    W->>C: Trigger job for commit
    C-->>B: Report check status (if integrated)
```

Quick comparison:

| Mechanism | When to Use? |
| --- | --- |
| **Pipelines** | You want to define and run CI/CD steps directly within the Bitbucket Cloud ecosystem. |
| **Webhook** | You want to notify an external service of events so that service decides what action to take. |
| **Self-hosted runner** | You want to execute Pipelines jobs using organization-managed resources. |

A secure webhook requires HTTPS, verification of the source/request using an authentication mechanism supported by the Bitbucket version, validation of the event type, and handling of duplicate event deliveries. The receiving service should respond quickly, offload heavy work to a queue, and log selectively so sensitive payloads are not leaked.

## 8. Permissions and Source Code Security

Bitbucket often stores high-value assets: application code, infrastructure configuration, pipelines, and release process details. Therefore, security must be present from workspace creation through deployment.

| Risk | Recommended Mitigation |
| --- | --- |
| Members have excessive permissions | Apply **least privilege**; assign role-based access, review periodically, and revoke promptly when no longer needed. |
| Account compromise | Enable multi-factor authentication and centralized identity management if supported by the organization/plan; protect devices and login sessions. |
| Unreviewed code enters the main branch | Configure branch restrictions, merge checks, and limit bypass permissions. |
| Token or key leakage via commits/pipelines | Use secret stores/secured variables, restrict token scope and expiration, scan for secrets; rotate keys upon incident. |
| CI runs untrusted code with high privileges | Separate runner permissions and environments; restrict secrets for PRs from untrusted sources; do not grant production deploy access to every job. |
| Vulnerable libraries or images | Scan dependencies, apply patches, and use controlled versions. |
| Lack of deployment traceability | Record the commit SHA, pipeline run, artifact, and approver for every release. |

Practical guidelines:

- **Credentials:** Use SSH keys or access tokens currently supported by Bitbucket; choose the right permission scope and store them in a secret vault. Do not share individual accounts among multiple people.
- **Deployment permissions:** Separate repository edit permissions from production deployment permissions; verify which people or systems can trigger privileged jobs.
- **Secret exposure incidents:** Merely deleting a string in a new commit is not enough because the secret may remain in Git history. You must revoke/rotate the exposed secret and assess impact according to incident response procedures.
- **Logging:** Collect sufficient information to investigate failed PRs and pipelines while stripping tokens, passwords, and sensitive data from logs.

## 9. Real-World Scenario: Releasing a Change for a Payment Service

Suppose a team consists of three developers, one application reviewer, and one operations engineer. They need to add a rule to reject orders with negative quantities in `checkout-service`.

| Stage | Activity on Bitbucket / Git | Verification Outcome |
| --- | --- | --- |
| 1. Prepare | Create branch `fix/negative-quantity` from the latest `main`. | Branch splits from the right commit and contains no unrelated changes. |
| 2. Develop | Add validation and tests for negative, zero, and positive quantities. | Clear commits; tests pass locally. |
| 3. Propose | Push branch, create PR linked to issue, describe the bug scenario. | Reviewer understands before/after behavior and change risks. |
| 4. Verify | Pipeline runs lint, tests, and build; reviewer checks error messages and related payment flows. | Tests pass, review comments addressed. |
| 5. Integrate | Merge after passing branch policy and merge checks. | `main` contains the exact approved commits. |
| 6. Release | Pipeline deploys to staging, runs smoke tests; promotes to production per team approval process. | Record commit SHA, build, timestamp, and approver. |
| 7. Observe | Monitor API error rates, logs, and customer feedback. | Early anomaly detection, with rollback/revert plan ready. |

If a critical bug is discovered after deployment, the team must identify the **exact commit or artifact causing the bug** from the release history. Depending on the architecture, you can roll back to a verified artifact or create a `git revert` commit and go through the verification and redeployment process again. **Reverting source code does not automatically undo database changes**; migrations must be designed and handled separately.

Through this example, Bitbucket provides traceability from the bug-fix idea to the merged code and verification jobs. Safe deployment also depends on pipeline quality, runtime environments, and the organization's operational procedures.

## 10. Common Misconceptions

**"Since we already have Git, we don't need a repository platform."** Git handles version history; Bitbucket adds member management, change discussion, merge rules, and automation integration. Small teams can start very simply, but must standardize collaboration as headcount and systems grow.

**"As long as the pipeline is green, it's safe to merge."** A test suite may not cover business logic, security issues, or compatibility. Reviewers must understand test coverage and evaluate what machines cannot verify.

**"Blocking direct pushes to `main` is enough."** Branch rules are only one layer of protection. You still need appropriate permissions, PR policies, CI checks, secret management, and clarity on who can bypass the process in emergencies.

**"Having an internal runner gives the pipeline permission to deploy."** A runner is an execution environment; access to target services must still be granted separately and scoped by task, environment, and trusted code source.

**"Once a webhook is sent, the receiver only needs to process it once."** Receivers should be designed for idempotent handling, verify authenticity, and avoid triggering duplicate releases when events are redelivered.

## 11. Suggested Hands-On Exercise

**Context:** A two-person team manages a demo repository for a Node.js application on Bitbucket Cloud. The goal is to take a small change through the proper collaboration workflow.

**Preparation:** A demo workspace/repository the team is authorized to use, permissions to create branches and PRs, a Node.js environment with npm, and one person available to review. Do not use a production repository for practice.

1. Create a demo repository and commit a minimal codebase with one working test command. Observe the repository structure and commit history.
2. Create branch `feature/add-health-check`; add a health-check endpoint or function and appropriate tests.
3. Push the branch, open a PR into `main`, describe the goal, how to run tests, and risks; request a review from another person.
4. Add `bitbucket-pipelines.yml` with a step running `npm ci` and `npm test`; enable Pipelines following workspace instructions and verify the result. Adapt the example to fit your project.
5. With appropriate administrative permissions, try configuring main branch protection and merge checks supported by your current plan. Test the behavior when a PR lacks reviews or fails tests.
6. Address feedback, push a new commit, re-verify the pipeline, and merge the PR according to policy.
7. Record the merged commit SHA, PR link, pipeline status, and approver. If you lack permissions to configure merge checks, describe the proposed policy instead of modifying permissions in a shared repository.

**Deliverables:** Link to the demo repository, a reviewed PR, the pipeline file, evidence of test results, and a brief explanation of the branch protection configuration rationale.

**Completion criteria:** The learner can explain why the change was accepted, who was responsible for reviewing, which tests ran, and which commit ultimately landed on the main branch.

## 12. Self-Check Questions

1. **Where do Git and Bitbucket differ?** Git is a version control tool; Bitbucket is a platform for hosting Git and enabling collaboration, change control, and CI/CD integration.
2. **Why does a pull request need both review and tests?** Tests verify the automated conditions that were designed; review evaluates logic, context, risks, and quality aspects that tests may miss.
3. **How do branch restrictions differ from merge checks?** One restricts actions on a branch, while the other defines conditions required to merge a PR.
4. **When should webhooks be used instead of only Pipelines?** When events need to be reported to systems outside Bitbucket, such as external CI/CD or custom automation services.
5. **What problem does a self-hosted runner solve, and what risks does it bring?** It moves job execution onto infrastructure controlled by the team, meeting internal network/resource needs; in return, the team must manage the runtime environment, permissions, and secrets.
6. **How do you trace a running version?** Tie the deployment to its commit SHA, artifact, pipeline run, and approval/release history.

## Summary

Bitbucket turns a collection of Git repositories into a **controllable, traceable DevOps collaboration workflow**. Workspaces, projects, and repositories organize code; branches and pull requests provide spaces for development and review; merge checks protect critical branches; Pipelines, webhooks, and runners connect code changes to verification and release. Effectiveness comes from designing **processes, permissions, and quality evidence** suited to the product's risk, not merely from toggling tool features.
