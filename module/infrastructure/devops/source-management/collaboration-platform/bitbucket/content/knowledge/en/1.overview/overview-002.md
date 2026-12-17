# Distinguishing Git, Repository Hosting Services, and Collaboration Platforms

When starting team-based work, learners often encounter three phrases: "using Git", "pushing code to Bitbucket", and "creating a pull request for review". These three activities are related, but they belong to **three different functional layers**. Making the right distinction helps teams know which tasks happen on a local machine, which require a server, and which require a collaboration workflow.

In the **Bitbucket** module, we will use Git to manage source code history, a remote repository to synchronize work, and Bitbucket features to coordinate through workspaces, repositories, permissions, branches, pull requests (PRs), code reviews, merge checks, Pipelines, webhooks, and runners.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the roles of **Git**, **Git repository hosting services**, and **software development collaboration platforms**, while pointing out where they overlap.
2. Distinguish `commit`, `branch`, `merge`, `push`, and `fetch` as Git operations from pull requests, reviewers, access permissions, and merge checks as platform-provided features.
3. Describe the workflow of two developers working with Bitbucket: local edits → push branch → open PR → review and test → merge.
4. Choose the right tool layer when needing to share code, protect the main branch, automate testing, or integrate other systems.

## 2. Three Functional Layers: Git → Hosting → Collaboration

| Layer | Nature | Questions It Answers | Examples | Do Not Confuse |
| --- | --- | --- | --- | --- |
| **Git** | Distributed version control system | "How did the code change, who created which commit, and how are branches created/merged?" | `git init`, `git add`, `git commit`, `git log`, `git switch`, `git merge` | Installing Git does not automatically create a workspace, PR page, reviewers, or CI/CD. |
| **Git repository hosting service** | Provides network-accessible remote Git repositories, typically with authentication, authorization, and server operations | "Where does the team keep the shared repository; who can read and push commits?" | Self-managed Git server, Git repos on Bitbucket/GitHub/GitLab | `origin` is just a remote name configured by Git, not the name of a service. |
| **Collaboration platform** | Combines repository hosting with team governance and development workflows | "Who can approve, when is merging allowed, where do tests run, and how are changes tracked?" | Bitbucket Cloud, Bitbucket Data Center, GitHub, GitLab | Pull requests and review comments are not native Git objects. |

These layers **have an inclusive service relationship, but are not conceptually identical**. Bitbucket is a collaboration platform that provides Git hosting; Git is the underlying version control technology used beneath it. A minimal Git server can still satisfy code synchronization needs without a PR interface. Conversely, a collaboration platform typically includes hosting, permissions, a review interface, and automation integration.

```mermaid
flowchart LR
    A["Developer A's machine<br/>Git and local repository"]
    B["Developer B's machine<br/>Git and local repository"]
    R["Remote Git repository<br/>stores commits, branches, tags"]
    P["Bitbucket<br/>PRs, reviews, permissions, merge checks"]
    C["Pipelines / runners<br/>build, test, deploy"]
    I["Webhooks / integrations<br/>Jira and other systems"]
    A <-->|"git push / git fetch"| R
    B <-->|"git push / git fetch"| R
    R --- P
    P --> C
    P --> I
```

In the diagram, the remote Git repository is a **component hosted by Bitbucket**; the Bitbucket block represents the collaboration services surrounding that repository. The diagram separates them to clarify each layer's responsibilities, not to imply two independent server systems are required.

## 3. What Does Git Actually Do?

### 3.1. The Local Git Repository Is Where History Is Created

Git stores project versions as linked **commits**. Each commit records a snapshot of files and references a parent commit; a `branch` is a movable reference pointing to a commit. This allows developers to work on feature branches, inspect diffs, revert, or merge history without passing directory copies back and forth.

A simple sequence of operations, without needing to log into Bitbucket yet:

```bash
mkdir demo-git
cd demo-git
git init -b main
echo "# Demo Git" > README.md
git add README.md
git commit -m "Initialize project"
git log --oneline
```

The `git commit` command creates a commit **in the local repository**. Without `git push`, the new commit is not sent to the server; even without a configured remote, this repository functions normally. The commit command requires Git to have author name and email configured beforehand; the name/email in metadata does not by itself prove the identity of the commit creator.

Core Git operations include:

- **Tracking changes:** `git status`, `git diff`, `git add`, `git commit`.
- **Managing history and branches:** `git log`, `git branch`, `git switch`, `git merge`, `git rebase`.
- **Exchanging with other repositories:** `git clone`, `git fetch`, `git pull`, `git push`.
- **Marking versions:** `git tag` (tags only appear on the remote when pushed if they are not already there).

Git is a **distributed** system: a standard clone has its own object store and history, sufficient to create commits and read downloaded history while offline. Git does not mandate a central server; however, teams usually designate a shared remote to coordinate work.

### 3.2. Local Branch, Remote-Tracking Branch, and Remote

Three concepts that are easily mixed up:

| Concept | Example | Meaning |
| --- | --- | --- |
| Local branch | `main`, `feat/validate-cart` | A branch reference on the machine of the person working. |
| Remote-tracking branch | `origin/main` | A local reference reflecting the state of the branch from the remote as of the most recent fetch; not a "branch running on the server." |
| Remote | `origin` | A configured name pointing to another repository's address, typically used with `fetch`/`push`; can be named something other than `origin`. |

`git fetch origin` updates remote-tracking references without automatically merging them into the current working branch. `git pull` performs a fetch and then integrates changes (merge or rebase depending on configuration/options). `git push` sends the appropriate objects/references to the remote if permitted by the server; this operation **does not automatically equate to a code review or a release**.

## 4. What Does a Repository Hosting Service Provide?

For multiple people to exchange commits, a team needs a shared Git repository address accessible via **SSH or HTTPS**. A hosting service handles many operational needs that Git running on an individual machine cannot solve on its own:

- **Availability and storage:** maintains remote repositories, server infrastructure, backups, and recovery capability according to the provider's or administrator's operational plan.
- **Authentication and authorization:** verifies which users, keys, or tokens may read or write to the repository; configures permission scopes by repository, project, or group depending on the product.
- **Shared repository addressing:** enables the entire team to clone and synchronize the same repository; supports conventions for shared branches or tags.
- **Network operations:** handles `clone`, `fetch`, and `push` requests over supported protocols.

Example URLs for a repository on Bitbucket Cloud:

```text
git@bitbucket.org:acme-eng/checkout-api.git
https://bitbucket.org/acme-eng/checkout-api.git
```

`acme-eng` and `checkout-api` are merely **hypothetical names** for illustration. The first URL uses SSH; the second uses HTTPS. Whether each URL can be used depends on access permissions and configured authentication methods. Making a repository private prevents public access per service policy, but does not replace permission management, secret protection, or verified backups.

Git itself does not require Bitbucket: a team can still operate a "bare" repository on a server with SSH or sync through other Git mechanisms. The difference is that a **hosting service** gives that repository stable addressing, access control, and reliable operation for the entire team.

## 5. How Does Bitbucket Add the Collaboration Layer?

In the context of this module, Bitbucket serves as a **development collaboration platform**. Beyond storing Git commits, Bitbucket organizes people, code merge rules, and workflow automation.

| Team Need | Role of Bitbucket | Boundary with Git |
| --- | --- | --- |
| Organizing multiple products/teams | Bitbucket Cloud organizes resources by **workspace → project → repository**. | `git init` does not create a workspace or project. |
| Controlling who can read/write | Repository, project, and group permissions, plus branch operation restrictions. | The server/platform enforces permissions; the Git client only sends requests. |
| Proposing to integrate a branch into the main branch | **Pull request** with source branch, destination branch, title, description, reviewers, and discussions. | Git has `merge`, but no standard PR object. |
| Checking before merging | **Code review, branch restrictions, merge checks** such as required approvals or build status depending on configuration. | Git has no built-in rule mandating reviewers by default. |
| Automating build/test/deploy | **Bitbucket Pipelines** on Bitbucket Cloud; runners can execute jobs on self-managed infrastructure per configuration. | Git does not automatically launch a pipeline on commit. |
| Notifying external systems | **Webhooks, APIs, Jira integration, or CI/CD tools**. | These are service events/features, not Git commands. |

### 5.1. Workspace, Project, and Repository Are Not Branches

In **Bitbucket Cloud**, a workspace is the space that owns and organizes projects/repositories; a project groups repositories by system or purpose; a repository is the unit containing the Git repository and related configurations. Example:

```text
Workspace: acme-eng
└── Project: PAYMENTS
    ├── Repository: checkout-api
    └── Repository: billing-worker
```

Branches like `main` or `feat/validate-cart` exist **inside a Git repository**, not at the same level as a workspace or project. A project in the Bitbucket UI should not be equated with a Git directory or a branch.

**Version note:** Bitbucket Cloud is a service operated by Atlassian; Bitbucket Data Center is an infrastructure self-managed product with differences in governance model and integration capabilities. Bitbucket Pipelines is the built-in CI/CD service of **Bitbucket Cloud**; instructions for enabling Cloud Pipelines should not be assumed to apply to a Data Center server. Permissions, settings menus, and specific merge checks may also depend on the product, service plan, and organizational policies.

### 5.2. A Pull Request Is a Collaboration Workflow, Not a Git Command

A PR typically consists of a source branch and destination branch, the diff to review, reviewers, comments, change requests, and test status. Teams can require a minimum number of approvals, completion of review tasks, or a successful build before merging, depending on configuration and administrative settings.

Key point: **commit/branch contents are stored in Git; comments, approvals, PR status, and merge check settings are managed by Bitbucket**. Therefore, `git clone` brings Git history to your machine, but does not copy the entire pull request comment history. A PR can be merged through the UI, yet the underlying Git operation still modifies branch history and references in the repository.

**Branch restrictions** and **merge checks** are also not entirely the same. Restrictions can limit **who can push/merge to which branch**; merge checks determine **the conditions that must be met when merging a PR**. When a branch is protected against direct pushes, developers push to their own branch and open a PR. Merely "asking everyone to review" without configuring appropriate policies does not create an enforced control mechanism.

### 5.3. Where Do Pipelines, Runners, and Webhooks Fit in the Architecture?

- **Pipelines:** defines build, test, or deployment steps via `bitbucket-pipelines.yml` stored in the repository; Bitbucket Cloud reads the configuration and orchestrates runs according to configured triggers.
- **Runner:** an option to use team-managed execution environments for suitable Pipelines jobs, such as when internal resource access is needed; runners do not replace the Git repository or pull requests.
- **Webhook:** when an event occurs (such as a push or PR update), Bitbucket sends an HTTP request to a configured endpoint. A webhook is a notification/integration mechanism; the receiving endpoint must authenticate and handle events properly, rather than trusting every incoming request.

A simple CI example for a Node.js project on **Bitbucket Cloud** (assuming the repository has `package-lock.json` and an `npm test` script):

```yaml
# bitbucket-pipelines.yml at the repository root
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Run unit tests
          script:
            - npm ci
            - npm test
```

This file is configuration code tracked by Git; **the Pipelines service** is what receives events and executes the work. To use it, the team must enable/configure Pipelines, hold appropriate permissions, and meet the workspace's execution conditions. A green build also does not automatically mean enough reviews occurred or that merging is permitted; PR policies govern the relationship between those states.

## 6. End-to-End Example: Two People Building a Cart Feature

Suppose a development team has a private repository `checkout-api`, a main branch `main`, and a rule that feature changes must be reviewed before merging.

**Step 1 — Administrator prepares on Bitbucket.** Organizes the repository inside project `PAYMENTS` of workspace `acme-eng`, grants permissions to two members, and configures `main` branch protection and merge rules according to team requirements. This belongs to the **service/platform**, and cannot be accomplished with `git init` alone.

**Step 2 — Developer A works with Git.** After configuring SSH access, A runs:

```bash
git clone git@bitbucket.org:acme-eng/checkout-api.git
cd checkout-api
git switch -c feat/validate-cart

# After editing and saving the feature files:
git status
git add .
git commit -m "Validate cart before checkout"
git push -u origin feat/validate-cart
```

`git clone` downloads the repository to the machine; `git switch -c` creates a local branch; `git commit` saves changes **on A's machine**; `git push` updates the remote repository and sets the upstream for this branch. The comment about editing files represents an action the learner performs manually, not a command that generates functionality.

**Step 3 — A creates a PR in Bitbucket.** A selects source branch `feat/validate-cart`, destination branch `main`, writes a change description, links the related work item, and invites B to review. Pushing a branch with Git **does not automatically create a PR**, unless the team has custom automation doing so.

**Step 4 — B reviews; the system tests.** B reads the diff in the PR and leaves comments requesting changes if needed. If Pipelines is configured, the test job runs per its trigger. A updates the code, commits, and pushes again to the same branch; the PR displays the new commits without needing to open another PR.

**Step 5 — Merge when conditions are met.** An authorized user confirms that reviews and builds satisfy the rules, resolves Git conflicts if any arise, and merges the PR. The other member updates the main branch:

```bash
git switch main
git pull --ff-only origin main
```

The last command assumes a clean working tree and that local `main` history can be fast-forwarded. If not, Git reports the issue for the learner to resolve; do not force a merge without understanding the repository state.

Reviewing the workflow across the three layers:

| Specific Situation | Primary Responsible Tool / Layer |
| --- | --- |
| A creates a commit while offline. | Local Git. |
| A pushes the branch to an address B can fetch from. | Git data exchange + Git hosting service. |
| B is requested to review, leaves inline comments, and approves. | Bitbucket platform. |
| Blocking merges to `main` until required approvals/builds pass. | Permission/merge check configuration on Bitbucket; build results sourced from CI. |
| B pulls the new commit locally after the PR is merged. | Git (fetch/pull) connecting to the remote. |

## 7. Choosing the Right Solution for Each Problem

**Problem 1: "I want to save history and revert to older versions when working alone."** Start with local Git. You can add a remote for backup/sharing, but there is no need to set up a PR workflow if collaboration is not yet needed.

**Problem 2: "Three people need to pull and push source code together."** You need a shared Git repository and an authentication/authorization mechanism. Git provides clone/fetch/push operations; the hosting service provides the address and repository operations.

**Problem 3: "Code entering `main` must have two approvals and passing tests."** This is a rule at the **collaboration platform layer**. Use PRs, configure branch permissions, merge checks, and appropriate CI integration; merely writing a convention in README provides no technical enforcement.

**Problem 4: "After merging, the deployment system needs to be notified."** Consider Pipelines or webhooks/integrations appropriate for the deployment workflow. Git is the source of version data, while triggers and deployment belong to the automation system.

**Problem 5: "The team wants to switch Git hosting providers."** Commits, branches, tags, and most Git history can be exchanged via the Git protocol. However, PRs, comments, permissions, pipeline logs, webhooks, merge check settings, and integration links are platform-specific metadata/configurations; a separate migration plan is required, not just `git push --mirror`.

## 8. Common Confusions and Safety Notes

| Statement | Accurate Assessment |
| --- | --- |
| "Having Git means having Bitbucket." | False. Git runs independently; Bitbucket is a service that uses Git. |
| "Once committed, teammates can see the changes." | False. Local commits must be transferred via a remote or another sharing mechanism. |
| "Push opens a PR." | False. Push updates references on the remote; a PR is a collaboration object created on the platform. |
| "Merging can only be done in Bitbucket." | False. Git supports local merging; Bitbucket adds the review workflow and permissions. |
| "Branch restrictions, merge checks, and CI are all the same thing." | False. They respectively focus on operation permissions, merge conditions, and running tests/builds. |
| "A private repository or commit author name/email is enough for security." | False. Identity, permissions, tokens/SSH keys, secrets, history, and branch protection workflows must all be controlled. |

Key principles to remember in practice:

- Grant only the **minimum required permissions**; restrict direct pushes to release or main branches per team rules.
- Never commit passwords, API keys, or tokens into Git. Removing them in a new commit does not guarantee secrets are gone from **commit history** or old clones.
- Use organization-approved authentication mechanisms (such as SSH keys or appropriate tokens), protect CI/CD secrets using the platform's variable/secret management, and consider commit signing when policy requires it.
- Ensure reviewers with approval permissions and test results are trustworthy; "someone clicked approve on the PR" does not by itself guarantee bug-free software.
- When revoking remote access, clones that a member has already downloaded are **not automatically deleted**. This is why data and access permissions must be managed properly from the start.

## 9. Self-Check

**Question 1.** Your machine is offline. Which option can you still perform: (a) create a commit and view logs, (b) open a PR on Bitbucket Cloud, (c) push commits to a remote?  
**Answer:** (a), if the repository and required data are already on the machine. (b) and (c) require connectivity to the corresponding service.

**Question 2.** A team has a bare Git repository on an SSH server, and everyone can clone and push. Does that give them PR-style code review?  
**Answer:** No. A remote repository fulfills Git history sharing; having PRs, reviewers, comments, and merge conditions requires an additional platform/workflow.

**Question 3.** `bitbucket-pipelines.yml` has been committed. Does running `git log` execute the pipeline?  
**Answer:** No. The file only stores configuration. Bitbucket Cloud must be configured to execute Pipelines according to appropriate triggers, permissions, and environments.

**Question 4.** After cloning a Git repository to another service, why don't old review comments show up?  
**Answer:** PR comments and status are platform data, not part of the Git object history downloaded by `git clone`.

**Question 5.** A team wants to block direct pushes to `main` while requiring green CI and approved reviews. Identify the responsible layers.  
**Answer:** Configure branch restrictions/permissions and merge checks on Bitbucket, combined with a CI tool (such as Pipelines with Bitbucket Cloud). Git continues to handle commits, branches, and change exchange.

## 10. Takeaways

**Git manages versions. A Git hosting service stores and shares repositories. Bitbucket organizes collaboration around Git repositories.** In practice, a single development task can pass through all three layers: committing with Git, pushing to a Bitbucket-hosted remote, then discussing and verifying through a pull request before merging.

### References

- [Git — About Version Control](https://git-scm.com/book/en/v2/Getting-Started-About-Version-Control): fundamentals of distributed version control.
- [Atlassian — What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/): workspace structure in Bitbucket Cloud.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): branch restrictions, reviewers, and merge settings on Cloud.
- [Atlassian — Get started with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/): how Pipelines and its configuration file work.
- [Atlassian — Checks for merging pull requests (Data Center)](https://confluence.atlassian.com/bitbucketserver/checks-for-merging-pull-requests-776640039.html): merge checks in Bitbucket Data Center.
