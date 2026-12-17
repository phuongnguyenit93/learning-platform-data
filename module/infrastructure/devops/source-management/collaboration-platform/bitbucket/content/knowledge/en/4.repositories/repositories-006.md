# Configuring repository privacy and forking policies

## Objectives and scope

In the **COLLABORATION_BITBUCKET** module, a Git repository is not just a place to store code: it is also an access boundary for members, the source for branches, pull requests, and code reviews, and the input for merge checks, Bitbucket Pipelines, webhooks, runners, and release activities. Deciding **whether a repository is public or private** and **whether users are allowed to fork it** directly impacts how the team shares code, accepts contributions, and controls data.

This lesson belongs to the **Repositories** chapter and focuses on **Bitbucket Cloud** at https://bitbucket.org. After learning it, you can:

1. Distinguish public/private visibility, Read/Write/Admin permission levels, and the three repository forking options.
2. Configure **Access level** and **Forking** through the Bitbucket Cloud UI, while recognizing that workspace/project policies take precedence.
3. Choose appropriate policies for internal repositories, open libraries, and teams collaborating via pull requests.
4. Assess the security consequences of switching from private to public or allowing public forks.
5. Verify permissions and forking in a practice environment, document configurations, and troubleshoot common scenarios.

> **Effective date note:** Starting **July 1, 2026**, Bitbucket Cloud no longer supports creating **new forks into another workspace** and detaches parent–child links of existing forks located in different workspaces. New forks can only be created within the parent repository's workspace. The **Allow forks / Allow only private forks / No forks** options remain documented by Atlassian at the repository level and must be applied alongside current workspace restrictions. Official documentation: [Fork a repository](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/).

## 1. Understanding four concepts before configuring

### 1.1. Private vs. public repositories

| Property | **Private repository** | **Public repository** |
| --- | --- | --- |
| Who can read the code? | Only users/integrations granted valid permissions | Anyone, including unauthenticated users |
| Cloning via Git | Requires access permissions and proper authentication | Public code can be cloned |
| Collaboration permissions | Managed via users/groups, projects, and workspace | Still requires appropriate permissions to **write or administer**; public code does not mean anyone can push |
| Forking on Bitbucket | Depends on **Forking** and higher-level policies | Readers can fork; there is no repo-level option to block public forks while the repo remains public |
| Risk when toggling state | Narrows future viewers, but does not revoke already downloaded copies | Can expose code, commit history, and sensitive info previously committed to Git |

**Private does not mean only the repository owner can view it.** Users with permissions inherited from the workspace, project, or repository and authorized integrations can still read it. Conversely, **public does not mean anyone can modify it**; write permissions, branch restrictions, and merge rules are still managed separately.

When creating a repository in Bitbucket Cloud, leave it **Private** unless you intentionally intend to publish it. When changing privacy on a repository with history, you must review the **entire Git history**, not just files currently on the main branch. Switching back to private does not delete clones/forks that already exist outside the team's control.

### 1.2. How forks differ from clones and branches

- **Clone**: copies a repository from Bitbucket to a local machine, e.g., `git clone https://bitbucket.org/team-platform/payments-api.git`; a local clone does not appear as a fork on Bitbucket.
- **Branch**: a code branch inside the **same repository**, e.g., `feature/retry-payment`. Members with write access typically work via branches and pull requests.
- **Fork**: a **separate repository on Bitbucket Cloud** linked to the original repository (*upstream/parent*). Authorized users can develop in a fork and propose pull requests back to the parent repository, within current workspace and policy limits.

~~~mermaid
flowchart TD
    A["Parent repository<br/>team-platform/payments-api"] --> B["Branch feature/limit-retry<br/>inside same repository"]
    A --> C["Permitted fork<br/>within same workspace"]
    A --> D["Git clone on laptop"]
    B --> E["Pull request to target branch"]
    C --> E
    D -. "git push if authorized" .-> B
~~~

**Important limitation:** The **No forks** option only blocks *Bitbucket Cloud-managed forks*. It **does not prevent** users who already have read access from running `git clone`, downloading code, or copying files via other tools. Therefore, leak prevention must start with restricting **read access**, managing identities, and protecting data—not merely disabling the Fork button.

### 1.3. Read, Write, and Admin are not privacy modes

User/group permissions are configured separately from public/private visibility:

| Permission | Effective capabilities to remember |
| --- | --- |
| **Read** | View and clone authorized private repositories; can fork if policy permits; cannot push to the origin repository |
| **Write** | Can contribute code and push within allowed branch policies |
| **Admin** | Manage repository settings, permissions, and administrative actions permitted by Bitbucket |

A user with **Read** cannot automatically fork when the repository is set to **No forks**. A user with **Write** can still be blocked from pushing to `main` by branch restrictions or pull request policies. Access may originate from workspace, project, or user groups, so always evaluate **effective permissions**, not just a single row in the repository list.

## 2. Three repository-level forking policy options

For a **private** repository, go to **Forking** in Repository details to select:

| Displayed option | Meaning | When to consider |
| --- | --- | --- |
| **Allow forks** | Allows forking; forks can be set to **public** if higher-level constraints do not block it | Code is approved for broad release or workflow intentionally accepts public forks |
| **Allow only private forks** | Allows creating forks, but forks **must be private** | Team needs a fork-based contribution model while keeping code controlled |
| **No forks** | Disallows creating forks through Bitbucket | Sensitive internal repos or teams developing solely via branches in the same repo |

**Key point:** If a repository is **public**, anyone can read and fork it under Bitbucket's public repo rules. To enforce repository-level forking restrictions, the repository must first be set to **private**. A workspace may add policies blocking external forks, but hiding the fork button cannot turn public code into confidential code.

Example for an internal repository:

~~~text
Workspace: team-platform
Project:   BACKEND (private)
Repo:      payments-api (private)
Forking:   Allow only private forks
~~~

This setup fits when a team needs forks to isolate development work but does not want forks of `payments-api` to become public. After July 1, 2026, new Bitbucket Cloud forks must also reside in the **workspace containing the parent repo**, in addition to being private.

### 2.1. Choosing a fork policy by development workflow

| Context | Recommended visibility | Recommended forking | Collaboration flow |
| --- | --- | --- | --- |
| Internal payment service, sensitive code | Private | **No forks** | Feature branch on origin repo → PR → review/merge checks |
| Internal app with multi-branch teams needing forks to experiment | Private | **Allow only private forks** | Private fork in same workspace → PR to origin repo |
| Open-source SDK approved for publication | Public | Public forks inherently allowed | Fork/branch → public PR, perform code review |
| Research repository not yet approved for external sharing | Private | **No forks** initially | Only authorized users read and propose changes |

These are **suggested policy patterns** for team discussion, not always-correct Bitbucket defaults. Consider code ownership, licensing obligations, security compliance, and governance capacity.

## 3. Relationship between repository, project, and workspace

Configuration layers form access boundaries:

~~~mermaid
flowchart TD
    W["Workspace<br/>Forking / private content policies"] --> P["Project<br/>Public or private"]
    P --> R["Repository<br/>Private/Public + Forking"]
    R --> U["Users, groups, bots<br/>Read / Write / Admin"]
    R --> C["Branch restrictions + merge checks<br/>control code changes"]
~~~

### 3.1. Workspace forking policy takes precedence

Workspace administrators can enable:

`Do not allow forking of private repositories to other workspaces`

in Workspace settings and save with **Update workspace**. Although the option's name mentions *private repositories*, Atlassian documentation explains that enabling this policy blocks forking **to other workspaces** for both private and public repositories; forking **within the same workspace** still depends on the repository's policy. When a workspace policy blocking external forks is active, **Allow forks** may disappear from the repository-level dropdown; Atlassian requires reviewing repositories that previously used that option.

**2026 update note:** As of July 1, 2026, Bitbucket Cloud discontinued support for creating **cross-workspace forks** platform-wide. Thus, the checkbox above acts as an administrative policy layer **but is not a way to re-enable** discontinued cross-workspace forking. UI and option states may evolve; check current documentation and workspace policies before deciding.

### 3.2. Private projects restrict public repositories

- A **Public project** can contain private repositories.
- A **Private project** can only contain private repositories. To convert a project to private, you must first review and switch any repositories in the project to private as required by Bitbucket.
- While a project is private, a repository checkbox cannot be used to unilaterally make a repository public against the project's constraint.

This is distinct from group **Read/Write/Admin** permissions. A non-hidden project does not automatically grant everyone in the workspace permission to view every repository inside that project.

### 3.3. Workspace Premium can block all public content

On the **Bitbucket Cloud Premium** plan, administrators can enable `Do not allow public content inside this workspace`. This setting enforces private visibility across the workspace. If existing public content is present, the system guides administrators to review and convert affected projects/repositories to private before completing the change.

Effective policy evaluation can be viewed as:

~~~text
Does the workspace disallow public content?
  Yes → Cannot make repository public.
  No:
    Is the project private?
      Yes → Repos in the project must be private.
      No  → Repo admin may choose private/public within permission limits.

Repo is private and needs forking?
  No  → No forks.
  Yes:
    Must all forks be private? → Allow only private forks.
    Are public forks allowed and permitted above? → Allow forks.
  Always check current Bitbucket Cloud same-workspace fork limits.
~~~

## 4. Configuring repository privacy

**Who performs this:** Someone with repository administration rights or appropriate administrative permissions at the workspace/project level. If you only have Read/Write and do not see the settings menu, ask an administrator to handle it.

### 4.1. Steps in the UI

1. Open https://bitbucket.org and log in with the appropriate Atlassian account.
2. Navigate to the target **workspace → project → repository**.
3. In the repository sidebar, select **More actions (…) → Settings**; open **Repository details** if not already selected.
4. Locate **Access level** and inspect the **This is a private repository** checkbox.
5. **Check the box** to restrict viewing to authorized users only. **Uncheck it** to make it public if approved.
6. Select **Save repository details** and wait for Bitbucket to confirm.
7. Reopen **Repository details** to verify the saved state; for approved public repos, you can use a private/incognito browser window to verify anonymous read access.

| Before saving | Expected outcome |
| --- | --- |
| `This is a private repository` **checked** | Private repository |
| `This is a private repository` **unchecked** | Public repository, if project/workspace policies allow |

**Never test switching to public on a repository containing real company code just for practice.** Even brief public exposure allows others to download Git history, which cannot necessarily be recalled by switching back to private.

### 4.2. Checks before approving a private → public switch

This change has far greater impact than editing a repository description. Administrators should confirm:

- **Release rights:** Has the code owner approved publication? Are there constraints from third-party code, licenses, client data, or contracts?
- **Git history:** Have passwords, tokens, private keys, `.env` files, database dumps, personal data, internal endpoints, or sensitive data ever been committed?
- **CI/CD configuration:** Are Bitbucket Pipelines, webhook, and runner secrets properly managed outside the repo and not printed to artifacts/logs?
- **Accompanying content:** Have the README, runbooks, test files, fixtures, internal paths, and issues/PRs been reviewed for the actual visibility scope?
- **Access safety:** Group permissions, branch restrictions, merge checks, and branch protection rules must still be verified because public only changes who can *read* code.

If a secret is found in history, **revoke/rotate the secret immediately** and remediate history following security procedures. Simply deleting the file in a new commit does not remove old secrets from history or already downloaded clones.

## 5. Setting up the Forking policy

### 5.1. Steps in Repository details

1. Open the repository to configure with an account holding admin permissions.
2. Select **More actions (…) → Settings → Repository details**.
3. Ensure **This is a private repository** is checked if you want to restrict forking.
4. Find the **Forking** dropdown and choose:
   - **Allow forks**,
   - **Allow only private forks**, or
   - **No forks**.
5. Select **Save repository details**.
6. Reopen settings to confirm the choice persisted, then verify with a Read-only test account if permitted.

If **Forking** does not appear, check whether the repository is currently public. If **Allow forks** does not appear even though the repo is private, check workspace-level policies. If settings fail to save or options are locked, project/workspace constraints or insufficient admin rights may apply.

### 5.2. Enabling workspace-level fork restrictions

This requires a **workspace admin** and can affect many repositories, so align on scope beforehand:

1. Open **Workspace settings** for the workspace owning the repository.
2. Locate **Repository forking policy**.
3. Select `Do not allow forking of private repositories to other workspaces` when available and when the team wants to restrict external forks.
4. Select **Update workspace** to save.
5. Audit repositories previously set to `Allow forks` and verify the effective option after the new policy takes effect.
6. Test the **same-workspace** fork/PR flow using an appropriate test repository.

Do not assume unchecking that box enables cross-workspace forks after July 1, 2026; the product-level restriction applies regardless of the workspace toggle.

### 5.3. Permitted fork workflow for collaboration

Suppose `team-platform/payments-api` is **private** with policy **Allow only private forks**:

1. A member with read access and permission to create repositories in the workspace opens the parent repository page.
2. Select **More actions → Fork this repository**.
3. Select the **parent repository's workspace**, an allowed project to hold the fork, and a new fork name, e.g., `payments-api-experiment`.
4. Verify **Access level = Private**. In the fork dialog, Bitbucket may inherit user/group permissions from the parent repository; inspect the permission list and remove inappropriate access before saving.
5. Select **Fork repository**. Once created, copy the fork's Git URL from the **Clone** button.
6. Work inside the fork, push to permitted branches, and open a pull request to the parent repository; reviewers verify code, pipelines, and merge checks.

~~~bash
# Illustrative URLs; run only if you have access on a real repo.
git clone https://bitbucket.org/team-platform/payments-api-experiment.git
cd payments-api-experiment

# Check remotes of the fork.
git remote -v

# Optionally register the parent repository as a remote to fetch updates.
git remote add upstream https://bitbucket.org/team-platform/payments-api.git
git remote -v
~~~

**Note:** `git remote add upstream` only adds a remote to local Git; it **does not alter** permissions or fork policies on Bitbucket. This lesson does not require pushing to any real repository during practice.

### 5.4. Cross-workspace fork changes from July 1, 2026

Atlassian announced that effective **July 1, 2026**:

- **New forks** cannot be created into another workspace; new forks live in the parent repository's workspace.
- **Legacy fork–parent links** across different workspaces are detached; Atlassian does not automatically move forks to the parent's workspace.
- **Existing cross-workspace pull requests** created earlier remain viewable and mergeable. Once old fork links are detached, **new PRs** cannot be created from a fork in another workspace back to the parent under that model.

Organizations previously using personal forks in separate workspaces should transition workflows to **branches in the origin repo** (when granted write access) or **private forks in the same workspace** (when granted repo creation rights), and then test PRs, reviews, Pipelines, and permissions in the new model.

Do not casually invoke **Detach fork** as a troubleshooting experiment: Atlassian describes it as a **one-way, irreversible** operation.

## 6. Rules for choosing configuration for a development team

A practical policy must define **code classification**, **authorized readers**, **how contributions are accepted**, **merge approvers**, and **workspace policy**.

| Question | If the answer is "yes" | Configuration direction |
| --- | --- | --- |
| Does the code contain confidential logic or proprietary internal code? | Need to restrict readers | **Private** repo and group-based permissions |
| Is there an obligation to publish code / open source? | Approved and data-audited | **Public** repo, accepting public reads/forks |
| Does the team only need feature branches in the origin repo? | Have PR/merge check workflows | Private repo and **No forks** is the simplest choice |
| Does the team need forks for independent experimentation? | Users have rights and workspace allows | **Allow only private forks** |
| Do you want external users to create public forks from currently private code? | Publication risk assessed | **Allow forks**, if available under higher-level policies |
| Is the workspace required to have zero public content? | Organizational policy exists | Workspace Premium private-content enforcement; audit projects/repos |

**Example 1 — Internal transaction service:** Repo `payments-core` must be private; the team uses only branches and PRs; policy **No forks**. Testers get Read, developers get Write, and only a few maintainers hold Admin. Merge checks require reviews and green pipelines before merging into release branches.

**Example 2 — Shared library across multiple teams:** Repo `shared-sdk` is private and teams need isolated forks to experiment. Use **Allow only private forks**, inspect permissions on forks, and open PRs within the same workspace. Do not assume private forks automatically make Pipelines secrets or package publishing rights safe: evaluate those separately.

**Example 3 — Public library:** Repo `open-utils` is approved for public visibility and uses public repository policies. Contributors can read/fork public code, but merging into the origin repository still requires permissions and review/merge checks; code submitted in PRs from external contributors must be treated as untrusted input.

## 7. Verifying results and acceptance evidence

### 7.1. Testing access permissions without altering code

Use a **test repository** containing non-sensitive data, suitable test accounts, and a private browser window:

| Test | How to perform | Expected outcome |
| --- | --- | --- |
| **Private** | Logged out, open repo URL | Cannot read private code |
| **Read** | Log in with Read-only test user | Can view/clone if granted; cannot push |
| **Public** | Logged out, open sample public repo URL | Can read public content |
| **No forks** | Read-only test user checks Fork action | Cannot fork via Bitbucket UI feature |
| **Allow only private forks** | Authorized user creates fork in same workspace | Fork must be private; cannot be switched to public against policy |
| **Allow forks** | On a workspace-permitted private repo, check fork options | Fork options and visibility scope follow effective policy |
| **Project/workspace** | Test when upper level blocks public/forks | Repository cannot override higher-level policy |
| **PR/merge checks** | Open a practice PR on a test branch | Review/merge check workflow still applies as expected |

**Do not test private permissions using an admin's own session:** admins normally have read access. Use an unprivileged test account and logged-out sessions to verify clearly.

### 7.2. Checking configuration via REST API (read-only)

Bitbucket Cloud REST API exposes matching repository properties:

- `is_private`: Boolean indicating private vs. public.
- `fork_policy`: forking policy; values such as `allow_forks`, `no_public_forks`, `no_forks`.

Example of an **illustrative JSON snippet**, not data to write to Bitbucket:

~~~json
{
  "full_name": "team-platform/payments-api",
  "is_private": true,
  "fork_policy": "no_public_forks"
}
~~~

These `fork_policy` values correspond to the three UI choices. If an organization uses the API for reporting, authenticate with least privilege, query the current value from the repository endpoint, and also inspect **workspace/project-level policies**. These two attributes **do not by themselves prove** a fork can be created: user permissions and cross-workspace limits still govern the actual outcome.

Endpoint reference: [Bitbucket Cloud REST API — Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/).

### 7.3. Configuration record template

~~~text
Check date: 2026-12-15
Workspace: team-platform
Project: BACKEND
Repository: payments-api
Purpose: Internal service code

Repository visibility: Private
Repository forking: No forks
Project visibility: Private
Workspace public-content policy: [Verify actual state]
Workspace fork restriction: [Verify actual state]

Configuration approver: [Team admin]
Evidence: [Link or screenshot of settings page with sensitive info redacted]
Verification: [Unprivileged account cannot read code]
Impact on CI/PR: [Checked / Not checked]
~~~

This is a template for recording results and **does not reflect the real state of any repository**.

## 8. Common mistakes and troubleshooting

| Situation | Causes to check | Resolution |
| --- | --- | --- |
| **Forking** dropdown not visible | Repository is currently public | Switch to private if permitted and fork restriction is genuinely needed |
| **Allow forks** is hidden | Workspace policy blocks this option | Check Workspace settings and select a compatible policy |
| Cannot uncheck **Private** | Private project or workspace private-content policy | Check upper-level constraints; do not force public |
| User has Read but cannot fork | Repo is set to No forks; user lacks repo/fork creation permission in workspace; upper-level policy | Verify effective permissions and policy; redesign branch/fork workflow |
| Forks restricted to same workspace | Bitbucket Cloud rule effective July 1, 2026 | Use branches or same-workspace forks; review legacy contribution model |
| Existing cross-workspace fork cannot open new PR to origin | Legacy cross-workspace link was detached | Switch to supported workflow, e.g., branch/PR or same-workspace fork |
| Private fork unexpectedly visible to many users | Fork inherited user/group permissions selected in creation dialog | Review permissions during creation and audit periodically |
| Set **No forks** but code still copied | Users still have Read/clone access; downloaded files do not depend on the Fork button | Review read access, security procedures, token/device controls, and data |
| Switched repo back to private but secret remains exposed | Secret already exists in history or copies | Revoke/rotate secret, investigate exposure scope, remediate history per procedure |
| Enabled public and see unfamiliar PRs or contributor pipelines | Repo is open for contributions, but PR code may be untrusted | Design reviews, enforce merge checks, and avoid exposing secrets to untrusted code |

## 9. Scenario labs and self-assessment

### Scenario A — Internal repository with customer data

The team owns private repository `customer-ledger`. Members need to view code and work on branches via PRs; the company does not want Bitbucket-managed forks created.

**Task:** Propose visibility, fork policy, member permissions, and three acceptance checks.

**Suitable solution:** `Private`, `No forks`, grant `Read/Write` by role; restrict Admin to few managers. Test that unauthorized accounts cannot read code, Read-only members cannot create Bitbucket forks, and Write contributors still obey branch restrictions and merge checks. Internal workflows can use branches instead of forks.

### Scenario B — Multiple teams contributing to a shared library

Repository `shared-client` belongs to a workspace shared by several teams. Each team wants its own fork to experiment, then send PRs to the origin repository. Code is not approved for public release.

**Task:** Choose the fork policy and explain how to prevent forks from leaking code.

**Suitable solution:** `Private` and `Allow only private forks`, creating forks **within the same workspace**, reviewing inherited permissions, and limiting read groups; run PR review/merge checks on the origin repository. This policy does not replace controlling Git clones and member device security.

### Scenario C — Preparing to open-source code

The team plans to switch `metrics-tool` from private to public to accept community contributions. Earlier Git history contains a token once used for testing.

**Task:** Can you simply uncheck Private and publish immediately?

**Answer:** No. You must revoke/rotate the token, audit commits and all publishable content, verify copyright/licensing obligations, release rights, and CI/CD configs, and only then approve switching to public. Switching to public with an unhandled token can cause hard-to-revoke data leaks.

### Completion checklist

- [ ] Distinguish **private/public repo** from **Read/Write/Admin permissions**.
- [ ] Understand all three fork policies: **Allow forks**, **Allow only private forks**, **No forks**.
- [ ] Know where to configure **Access level** and **Forking** in Repository details.
- [ ] Know how to check **project/workspace** policies and the same-workspace fork limit from July 1, 2026.
- [ ] Explain why **No forks does not block cloning** and why private does not guarantee nobody copies data.
- [ ] Drafted a proposed configuration for at least one scenario plus three test criteria.
- [ ] Know how to test permissions with an unauthorized test account and verify after saving.

**Review questions:**

1. Can a public repository use the **No forks** dropdown to stop everyone from forking? Why or why not?
2. Can someone with **Read** permission on a private repository automatically fork it in every case?
3. Between repo-level `Allow forks` and a workspace policy blocking cross-workspace forks, which takes precedence?
4. Why must workflows using forks in personal workspaces be adjusted after July 1, 2026?
5. Before publishing source code, why must **Git history** be audited rather than only current files?
6. In an organization developing strictly via branches + PRs, which fork policy minimizes extra repositories to manage?

## Official references

- [Atlassian — Set repository privacy and forking options](https://support.atlassian.com/bitbucket-cloud/docs/set-repository-privacy-and-forking-options/): Steps for configuring **Access level**, **Forking**, the three choices, and workspace policy precedence.
- [Atlassian — Fork a repository](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/): Fork creation workflow, inherited permissions, and July 1, 2026 cross-workspace fork changes.
- [Atlassian — Join or create a workspace](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/): **Repository forking policy** and workspace privacy requirements.
- [Atlassian — Create a project](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/): Private vs. public projects; private projects contain only private repositories.
- [Atlassian — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/): Read, Write, and Admin permission levels.
- [Atlassian — Control access to private content in a workspace](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/): Workspace Premium admin option for private content and access conditions.
- [Atlassian Developer — Bitbucket Cloud REST API: Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): `is_private` and `fork_policy` properties for verifying configuration.
- [Atlassian — Branch or fork your repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-or-fork-your-repository/): When to use branches vs. forks.

> **Key takeaway:** Privacy determines **who can read the code**; fork policy determines **who can create forks on Bitbucket**; write permissions and merge checks determine **who can modify origin code**. Safe configuration requires evaluating repository, project, workspace policies, and actual team workflows together.
