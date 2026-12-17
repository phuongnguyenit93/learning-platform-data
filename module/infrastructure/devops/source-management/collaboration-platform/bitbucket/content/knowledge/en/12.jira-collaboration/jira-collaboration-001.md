# Connecting Bitbucket Cloud to Jira Cloud or Jira Data Center

In a software development team, **Bitbucket Cloud** stores and manages source code, while **Jira** tracks business requirements, bugs, tasks, and work assignment workflows. If the two systems are disconnected, managers only see issue `PAY-142` without knowing which branch is fixing it, which pull request (PR) is awaiting review, and which commits have been integrated. Conversely, developers read a PR without the context of requirements and acceptance criteria. **Connecting Bitbucket Cloud to Jira** creates a linked information flow between work items and development activity so stakeholders can track changes in the same context.

This lesson belongs to the **Jira and Collaboration** chapter in the **`COLLABORATION_BITBUCKET`** module. It combines workspace management, Git repositories, branches, PRs, code review, merge checks, Bitbucket Pipelines, webhooks, runners, and security with how development information is displayed in Jira. Two connection targets are clearly distinguished: **Jira Cloud** and **Jira Data Center**, because they have different administration paths and authorization mechanisms.

> **Scope:** Examples use Bitbucket Cloud and Atlassian guides for Jira Cloud/Jira Data Center. UI labels, `issue/work item` naming, DVCS connector versions, OAuth types, permissions, and features may change. In particular, older Jira Data Center documentation mentions OAuth 1.0; for Jira DC versions that support the modern option, prioritize **OAuth 2.0** according to the documentation for **the exact Jira version running**, rather than copying legacy connection instructions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what information is synchronized between Bitbucket Cloud and Jira, as well as the limitations of the synchronization mechanism.
2. Distinguish **Bitbucket Cloud → Jira Cloud** from **Bitbucket Cloud → Jira Data Center** in terms of prerequisites, UI, and OAuth.
3. Connect a Bitbucket workspace to a Jira Cloud site using authorized administrative permissions.
4. Describe how to configure an OAuth consumer and DVCS accounts so Jira Data Center receives development activity from Bitbucket Cloud.
5. Include issue keys in branches, commits, and PR titles so Jira accurately associates changes.
6. Verify the connection and diagnose scenarios where repositories do not sync, issues do not display code, or webhooks cannot reach Jira.
7. Identify necessary security controls for OAuth permissions, webhooks, secrets, runners, and releases.

## 2. Integration Model: What Does Jira Need to Know?

The two products serve two different data sources:

| Source | Managed Data | Role in Collaboration |
| --- | --- | --- |
| **Jira Cloud / Jira Data Center** | Issues/work items, sprints, work status, assignees, acceptance criteria. | Answers "what needs to be done, why, and who is responsible?". |
| **Bitbucket Cloud** | Workspaces, repositories, branches, commits, PRs, reviewers, code changes. | Answers "what code was changed, who reviewed it, and how far along is the change?". |
| **Bitbucket Pipelines and CI/CD integrations** | Builds, tests, artifacts, and possibly deployments. | Provides testing/release evidence when supported by connected data. |
| **DVCS connector / integration** | Repository links and development metadata between both products. | Helps Jira associate Git/PR activity with the corresponding issue key. |

Once connected and issues are referenced properly, a Jira page can display related **branches, commits, and pull requests**. With Jira Cloud, builds/deployments can also appear when connected to a compatible CI/CD source, such as Bitbucket Pipelines, and when metadata meets the linking conditions.

~~~mermaid
flowchart LR
    DEV["Developer: branch/commit/PR PAY-142"] --> BB["Bitbucket Cloud workspace"]
    BB --> CODE["Git repositories"]
    BB --> CI["Pipelines / build"]
    BB --> SYNC{"Jira target?"}
    SYNC -->|"Jira Cloud"| JC["Link workspace and Jira site"]
    SYNC -->|"Jira Data Center"| DC["DVCS connector + OAuth"]
    JC --> ISSUE["Jira work item PAY-142"]
    DC --> ISSUE
    CI -. "Development metadata if integrated" .-> ISSUE
~~~

The diagram depicts the **general data flow**; it does not mean a webhook automatically authorizes merges or deployments. Jira records the association between work and code; **Git write permissions, branch restrictions, reviewer approvals, merge checks, and deployment permissions** remain separate control layers.

### 2.1. The Issue Key Is the Critical Bridge

Suppose Jira has issue `PAY-142`. This identifier consists of project key `PAY` and issue number `142`. When the team uses the issue key in Git activity, Jira has the basis to correlate data:

~~~text
Branch:         feature/PAY-142-refund-authorization
Commit message: PAY-142 Verify refund owner before creating refund
PR title:       PAY-142 Validate authenticated refund ownership
~~~

These are examples. Merely adding `PAY-142` to the **PR description or comments** may **not be enough** for every Jira/Bitbucket linking mode to recognize; place the key in the **branch name, commit message, or PR title** per Atlassian's support guidance. Verify the key actually exists on the connected Jira site, and do not confuse two different Jira projects that share the same key across sites.

### 2.2. What the Integration Does Not Do

- Connecting Jira does not automatically grant read access to private repositories to users who only have permission to view Jira issues.
- Jira displaying a PR does not automatically approve the review or pass merge checks.
- An issue changing status does not by default prove that code passed tests, was merged, or was released.
- Development information integration is not a Git backup mechanism, repository recovery mechanism, or full issue migration tool.
- Automatic issue transitions/Smart Commits require configuration, permissions, and a valid Jira workflow; they **do not happen by default** just because a connection exists.

## 3. Choosing the Right Connection Process

| Criterion | **Jira Cloud** | **Jira Data Center** |
| --- | --- | --- |
| **Where is Jira hosted?** | SaaS site operated by Atlassian. | Self-managed instance/cluster operated by the organization. |
| **Common mechanism** | Connects **Bitbucket workspace ↔ Jira Cloud site** via the integrations section and access grant consent. | **DVCS connector** in Jira DC connects to a Bitbucket Cloud workspace/account via an OAuth consumer. |
| **Starting point** | Bitbucket Cloud Workspace settings → Jira, or the Development/DVCS integrations page in Jira Cloud. | Create an OAuth consumer in Bitbucket Cloud, then Jira DC Administration → Applications → DVCS accounts. |
| **Administrative prerequisites** | Workspace admin in Bitbucket; Jira site admin should participate. | Bitbucket workspace admin permissions and authorized **Jira DC system/application administrator**. |
| **Credentials/authorization** | Typically authorized via an interactive connection flow between both products; no need to manually create an OAuth consumer like the DC process. | Requires a **private** OAuth consumer and Key/Secret for the DVCS connector; OAuth 2.0 option depends on DC version. |
| **Displayed data** | Branches/commits/PRs and other development data depending on integrated sources. | Branches/commits/PRs via DVCS synchronization; other CI/CD data depends on separate integrations. |
| **Management and diagnostics** | Jira Cloud DVCS accounts, Bitbucket Workspace settings → Jira. | Jira DC DVCS accounts, sync status, OAuth, webhooks, and network connectivity. |

**Do not confuse** Jira Data Center with **Bitbucket Data Center**. This lesson keeps **Bitbucket in Cloud** in both scenarios; only **Jira** changes its deployment location. Connecting **Bitbucket Data Center → Jira** may use different mechanisms such as Application Links and is outside the Cloud DVCS process covered here.

## 4. General Preparation Before Connecting

### 4.1. Identify the Exact Workspace, Jira Site, and Repository Scope

Example test environment:

| Component | Illustrative Value | Must Confirm |
| --- | --- | --- |
| Bitbucket workspace | `acme-engineering` | Exact workspace owning the repositories to sync. |
| Repository | `payments-api`, `payments-web` | Exact repos; avoid bringing unrelated repos into broad scope. |
| Jira Cloud site | `https://acme-example.atlassian.net` | Correct site for the team, containing project/issue `PAY-142`. |
| Jira Data Center | `https://jira.example.internal` | Organization-published Jira DC URL; version and DVCS connector are supported. |
| Admin accounts | Authorized admins on both sides | Sufficient permissions to establish the connection; has an owner and approver. |

These domains and paths are examples only. **Do not use dummy URLs for a real connection.** Verify which repositories are sensitive, what ownership they have, which Jira site is permitted to receive metadata, and who manages the connection long-term.

### 4.2. Check Technical Prerequisites

- **Jira Cloud:** Appropriate site/subscription, Bitbucket workspace admin permissions, and participation of a Jira administrator; login account sees the correct Jira site.
- **Jira DC:** **DVCS accounts** feature available in the running Jira Software/Data Center version, network connectivity for Jira to call Bitbucket Cloud APIs over HTTPS; proxy, DNS, TLS, and webhook configuration must be verified by the infrastructure team.
- **Both:** The team uses issue keys consistently in branches/commits/PRs; reviewers and end users have permission to view development information in Jira per project/application permissions.
- **Security:** Connection creator is approved; there is a place to store secrets, a rotation schedule, and a revocation process when systems are decoupled.

Do not open firewalls or grant workspace admin permissions to every member just to fix a sync error. You must identify whether the issue lies in **OAuth**, **network/webhooks**, **repository scope**, **issue keys**, or **Jira view permissions**.

## 5. Option A — Connecting Bitbucket Cloud to Jira Cloud

### 5.1. Connecting from Bitbucket Cloud

According to the Atlassian procedure for Bitbucket Cloud:

1. Log in to Bitbucket with a **workspace admin** account and open the correct workspace, e.g., `acme-engineering`.
2. Select **Settings → Workspace settings** (or the corresponding menu structure in the UI).
3. Under **Atlassian Integrations**, open **Jira**.
4. Select the Jira Cloud site to connect; verify the domain before clicking **Connect**.
5. Follow the **Grant access** flow to grant Jira access to the Bitbucket workspace.
6. Complete the reverse authorization direction for Bitbucket to access Jira when prompted by the UI.
7. Review the **automatically sync repositories** and **Smart Commits** options; per Atlassian documentation, these options may be enabled by default. Determine team policy before confirming.
8. Save/finish and verify the connection appears on the integration screen.

Being able to open a Jira site with the same Atlassian account **does not mean** that site is already connected to the right workspace. Verify the workspace name and Jira site URL during the authorization step. For repositories containing sensitive data, evaluate metadata exposure scope before allowing whole-workspace synchronization.

Official documentation: [Connect Bitbucket Cloud to Jira Cloud](https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-cloud/).

### 5.2. Connecting from Jira Cloud

You can also start from Jira Cloud if the administrator is working inside Jira:

1. Log in to Jira Cloud with an account holding appropriate **Jira admin** permissions.
2. For software spaces, go to **Development → Connections** or the corresponding development tool connection area.
3. Select **Connect Bitbucket**, choose the workspace, and complete the Connect/Grant access flow.
4. In other administration areas, you can go to **Jira settings → Products → Integrations → DVCS accounts**, then link the Bitbucket Cloud workspace.
5. Verify the connected workspace and the list of discovered repositories.

Jira Cloud paths may vary across **software/business/service spaces** and Jira UI updates, so do not insist on finding the exact same menu label on every site. If the connection section cannot be found, check the Jira product type, admin role, and current UI documentation.

Official documentation: [Connect Jira Cloud to Bitbucket](https://support.atlassian.com/jira-cloud-administration/docs/connect-jira-cloud-to-bitbucket/).

### 5.3. Checking in DVCS Accounts

After connecting, in Jira Cloud, the administrator checks **DVCS accounts**:

- Is the Bitbucket workspace listed with the exact name?
- Do the repositories needing sync appear in the list?
- Does the auto-link new repositories option match policy?
- In what scope are Smart Commits enabled/disabled?
- Is there a **Refresh repositories** option to update the repository list when needed?
- Are there any repositories that should not appear on this Jira site?

**Scope note:** A workspace can have many repositories; connecting a workspace and auto-syncing can bring development metadata from many repositories into Jira. If a team needs to separate scope for security requirements, review workspace design before connecting; do not assume permissions can always be granted per single repository in every UI.

### 5.4. Disconnecting and Relinking

If you need to detach a Jira site from a workspace:

1. Record the reason, impact scope, and any automations/workflows depending on the integration.
2. Check the link in **Workspace settings → Jira** or Jira **DVCS accounts**.
3. Perform **Disconnect** using the official function, with approval and a post-change verification plan.
4. Revoke redundant credentials or connections if any exist.
5. If connecting to another Jira site, execute the new authorization process and re-verify issue keys, repositories, and metadata.

Disconnecting and reconnecting can disrupt development data, affecting visibility and automations; do not treat it as a universal "refresh button" for every error.

## 6. Option B — Connecting Bitbucket Cloud to Jira Data Center

**Jira Data Center** typically uses the **DVCS connector** to link Bitbucket Cloud. Unlike Jira Cloud, this method usually requires creating an **OAuth consumer** in Bitbucket Cloud and entering those details into Jira DC.

> **OAuth Update:** Recent Jira Data Center documentation states that **OAuth 1.0 has been marked deprecated** as of Jira 9.12.31, 10.3.16, and 11.3.1; organizations should migrate to **OAuth 2.0** before OAuth 1.0 support ends. Older guides may only describe OAuth 1.0. Identify **your Jira DC version** and follow the corresponding official procedure, especially when migrating a production connection.

### 6.1. Step 1 — Create an OAuth Consumer in Bitbucket Cloud

Performed by an authorized workspace administrator:

1. Open Bitbucket Cloud and go to **Workspace settings** for the workspace to sync.
2. Under **Apps and features**, open **OAuth consumers**.
3. Select **Add consumer**.
4. Give it a descriptive name like `Jira DC DVCS - Payments`, clearly noting the system and owner.
5. Enter the URL/callback URL as required by your **Jira DC version** and configure it as a **private consumer** for the compatible OAuth 2.0 mechanism. Per recent Jira DC documentation, the callback URL is a required field even though that value is not used in the described DVCS authentication flow; still follow security procedures and current documentation.
6. Select the permissions specified by Atlassian for the DVCS connector version in use.
7. Save, open the consumer, and record the **OAuth Key/Client ID** and **OAuth Secret/Client Secret** in a managed secret channel; do not place secrets into source code, tickets, PRs, chat, or logs.

For Jira DC 11.3/10.3 guides covering OAuth 2.0, Atlassian lists the consumer permission groups as follows:

| OAuth Consumer Permission Group per Jira DC Docs | Permission Required by Docs | Notes |
| --- | --- | --- |
| **Account** | **Write** | Service permission needed by the connector; does not imply Jira intends to write code content. |
| **Repositories** | **Admin**; docs note not to select **Repository: Write** alone as a substitute | Required by the DVCS connector mechanism; evaluate the impact of this scope before granting. |
| **Pull requests** | **Read** | Reads PR metadata to link with issues. |
| **Webhooks** | **Read and write** | The connector can manage webhooks for synchronization. |

This table lists **the permissions stated by Atlassian for the connector**, not a recommendation to grant broad admin rights to every bot. An OAuth consumer serving Jira must be managed separately, with restricted access to the secret, a designated owner, and a revocation plan. Do not grant extra permissions beyond what the connector version requires just to "make sure it works".

Official documentation: [Jira DC — Linking Bitbucket Cloud accounts](https://confluence.atlassian.com/adminjiraserver/linking-bitbucket-cloud-accounts-938846899.html).

### 6.2. Step 2 — Link the Account in Jira DC

Performed by a user with Jira Data Center administration permissions:

1. Log in to **the correct Jira DC instance**.
2. Go to **Administration → Applications → DVCS accounts** or the equivalent path in the running version.
3. Select **Link an account**.
4. In the Host field, select **Bitbucket Cloud OAuth 2.0** when supported by the Jira DC version and approved as the mechanism.
5. Enter the **Client ID** and **Client Secret** obtained from the corresponding workspace's OAuth consumer.
6. Review **Auto Link New Repositories** and **Enable Smart Commits**. Enable only per organizational policy; you must understand Jira permissions and workflows before allowing Smart Commits.
7. Confirm **Add/Connect** and complete any authorization steps requested by the UI.
8. Wait for system synchronization and verify the workspace/repositories appear in the DVCS accounts list.

For **older** Jira DC versions, the screen may read `Bitbucket Cloud` instead of `Bitbucket Cloud OAuth 2.0`, or require adding a workspace/account and a Grant access step. Do not randomly pick a Host option different from your version's documentation just to bypass OAuth errors.

### 6.3. Step 3 — Verify Network, Webhooks, and Sync

The DVCS connector needs to communicate with Bitbucket Cloud; the update mechanism may use webhooks alongside Jira synchronization.

**Infrastructure checklist:**
- Jira DC/proxy can reach required Bitbucket Cloud endpoints over **HTTPS** with valid DNS and certificates.
- Webhook endpoints that Bitbucket needs to call are designed to **receive valid traffic** per the Jira DC version guide, without arbitrarily exposing the entire instance to the Internet.
- Reverse proxies, WAFs, and firewalls do not inadvertently block callbacks/webhooks or alter request bodies in ways that break verification.
- **Webhook security/signature** mechanisms per Jira DC version documentation are enabled when supported; avoid blindly trusting unauthenticated requests.
- System time, TLS/proxy configuration, and consumer permissions are verified.
- OAuth secrets are not exposed in logs, ticket screens, or command lines.
- The connector account can see the repositories that need syncing and does not hold excessive permissions for other purposes.

Outbound network connectivity from Jira DC to Bitbucket **does not guarantee** inbound webhooks from Bitbucket to Jira DC work. Both directions and the update mechanism must be tested separately. For internal instances unable to receive webhooks by policy, consult officially supported solutions instead of building an unprotected custom endpoint.

### 6.4. Jira DC Connections Still Using OAuth 1.0

If the organization configured a connection on an older version:

1. Identify the Jira DC version, OAuth 2.0 support status, and linked systems/repositories.
2. Document a change/rollback plan, maintenance window, and list of dependent automations.
3. Prepare a compatible OAuth 2.0 consumer in Bitbucket and necessary details.
4. Execute the procedure to **remove the OAuth 1.0 connection and create the OAuth 2.0 connection** per the corresponding Jira DC documentation; manage re-sync risks and Jira development data impact.
5. Verify webhooks/repositories/issue associations after the new connection is active.
6. Revoke old credentials that are no longer used.

Do not recommend deleting the old connection before approval and a rollback plan are in place. Support deprecation **does not mean** a running connection will stop on a single fixed day immediately; check release announcements and version documentation to confirm support milestones.

## 7. Associating Git Activity with Jira Issues After Connecting

Setting up the connection **is not enough**: contributors must use issue keys properly so Jira can match branches/commits/PRs.

### 7.1. Creating a Branch with an Issue Key

Suppose Jira has issue `PAY-142` for checking refund authorization:

~~~bash
git clone git@bitbucket.org:acme-engineering/payments-api.git
cd payments-api
git fetch origin
git switch -c feature/PAY-142-refund-authorization origin/main
~~~

After editing code and testing:

~~~bash
git diff --check
git add -p
git commit -m "PAY-142 Validate refund ownership on server"
git push -u origin feature/PAY-142-refund-authorization
~~~

This is an example Git workflow for a **team that already has repo write access**. If access is read-only or uses a fork, push the branch to the fork and open a PR to the upstream repository per Bitbucket policy. Connecting Jira does not automatically grant push permissions.

### 7.2. Creating a Pull Request with the Key

Illustrative PR:

~~~markdown
# PAY-142 Validate authenticated refund ownership

## Goal
Prevent users from refunding another user's transaction.

## Changes
- Verify transaction owner using the authenticated identity.
- Add tests for unauthorized refund requests.

## Testing
- Unit/integration tests and Bitbucket Pipelines status on the latest commit.
~~~

Place `PAY-142` **in the PR title**, source branch name, or commit message; do not rely solely on the PR description. After creation, Jira can link the PR to the corresponding issue based on data collected by the connector.

### 7.3. Viewing the Development Panel in Jira

1. Open Jira issue `PAY-142` on **the connected site**.
2. Locate the **Development** area or equivalent development information section.
3. Check whether branches, commits, and PRs from `payments-api` are displayed.
4. Follow the link back to Bitbucket to confirm the exact repository/commit/PR.
5. When Bitbucket Pipelines or a compatible tool is present, also check builds/deployments if those data types are integrated and viewing permissions allow.

Do not conclude "not seeing the Development panel" means the connection is broken: the user might lack the **View development tools** permission or be in a different Jira space/project type. Test with a test account that has appropriate permissions before drawing conclusions.

Official documentation: [Jira Cloud — Reference work items in development](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/).

### 7.4. Smart Commits as an Additional Capability

**Smart Commits** can allow logging time, adding comments, or transitioning Jira issues using prescribed syntax in a commit message, for example:

~~~text
PAY-142 #comment Added authorization test for refund
~~~

This is an **example of Smart Commit syntax**, which only takes effect when the feature is enabled, the user is mapped, and they have appropriate permissions on the issue. Transition commands depend on the Jira workflow and the actor's permissions; using Smart Commits to close an issue before review/merge/checks complete is not recommended. For teams with strict control workflows, Smart Commits can be disabled or restricted to an approved set of commands.

**Note:** A normal commit message containing `PAY-142` for linking **does not mean** Smart Commits is triggered; Smart Commits uses additional command keywords like `#comment` and must satisfy separate processing conditions.

## 8. Verifying the Connection End to End

Success should not be judged solely by a "Connected" button. Use an **approved test issue and test repository** to perform an end-to-end check.

~~~mermaid
flowchart TD
    A["Bitbucket workspace connected"] --> B{"Repo appears in Jira DVCS?"}
    B -->|"No"| X["Check workspace scope, permissions, OAuth, and sync"]
    B -->|"Yes"| C["Branch/commit/PR contains issue key PAY-142"]
    C --> D{"Development panel shows activity?"}
    D -->|"No"| Y["Check key, viewer permissions, webhooks, and sync"]
    D -->|"Yes"| E["Open back-link to exact Bitbucket PR"]
    E --> F["Check build/deployment if supported by tools"]
    F --> G["Record results, owner, and observation limits"]
~~~

### 8.1. Integration Test Matrix

| Check | Action | Expected Result |
| --- | --- | --- |
| **Connection** | Open Workspace settings → Jira or corresponding DVCS accounts. | Correct Jira site/instance and workspace are linked. |
| **Repository discovery** | View the repository list on the Jira side. | `payments-api` appears if the repo is within approved scope. |
| **Issue key** | Create branch `feature/PAY-142-...`, commit with `PAY-142`, and PR with key in title. | Metadata contains sufficient signals for Jira to link. |
| **Commit/PR sync** | Open issue `PAY-142` after synchronization. | Development shows commits/PRs from the right repository. |
| **Back-link** | Open PR/commit from Jira. | Navigates to the right Bitbucket repository, not a wrong workspace. |
| **Access permissions** | Test with users with/without repo permissions per policy. | Jira does not grant view access to private repo content to unauthorized users. |
| **CI/CD** | Run tests on PR and check build. | Appropriate build data appears if supported by the source and configured. |
| **Smart Commits (if enabled)** | Use an allowed test command on a test issue. | Command is processed per workflow/permissions, without affecting production issues. |
| **Security** | Inspect webhooks/secrets/proxy and consumer list. | No exposed credentials; connection has proper owner and permissions. |

Synchronization may **not be instantaneous**. If data does not appear immediately, inspect logs and sync status before recreating the entire connection. For Jira DC, verify network and webhooks separately per admin docs; for Jira Cloud, DVCS accounts has a repository list refresh function.

## 9. Permissions, Security, and Integration Scope

### 9.1. Permission to Connect Differs from Permission to View Code

| Scenario | Permissions or Controls to Consider |
| --- | --- |
| Admin sets up workspace ↔ Jira link. | Appropriate admin permissions on each system; owner approval. |
| Jira DC DVCS connector reads Bitbucket data. | OAuth consumer and official connector scopes; Key/Secret protected. |
| Developer pushes branch and creates PR. | Bitbucket Git/repository permissions and branch restrictions. |
| Reviewer approves PR. | Access permissions, review process, and corresponding checks. |
| Member views Development in Jira. | Jira project/space permissions and permission to view development tools. |
| User views private repository content. | Independent Bitbucket permissions; Jira issue link does not substitute. |
| Pipeline deploys to production. | Runner, secret, and deployment environment permissions, not inferred from Jira status. |

**Least privilege security** does not mean arbitrarily lowering OAuth scopes below what the connector genuinely needs and dropping controls. For Jira DC, if the connector requires broad scopes like Repositories Admin and Webhooks Write, you must manage a **dedicated consumer for the connection**, restrict who holds the secret, monitor, and review periodically.

### 9.2. Webhooks, Network, and Secrets

- Use only valid HTTPS/TLS; avoid disabling certificate verification to "fix" errors.
- For Jira DC, consider inbound webhook and outbound API boundaries; use managed reverse proxies and firewalls rather than exposing the entire system.
- Prioritize webhook verification mechanisms supported by Atlassian/Jira DC; do not trust unauthenticated payloads to trigger sensitive workflows.
- Store OAuth client secrets in a secret management system; do not embed them in `git remote`, build scripts, logs, or Jira issues.
- When an administrator leaves the team, audit connection ownership and credentials; ensure a clear successor and revocation method.
- Do not use a personal workspace admin account as an "integration bot" for other tasks like builds/deployments unnecessarily.
- Review the scope of repositories exposed in Jira; PR/commit metadata can contain sensitive branch names or descriptions even without revealing full source code.

### 9.3. Integration Is Not a Release Approval Gate

A Jira issue transitioning to `Done` may carry business meaning, but does not by default prove:
- The PR was approved by an independent reviewer.
- Merge checks and branch restrictions were enforced.
- Pipelines tests/builds passed on **the exact commit**.
- Production runners and secrets are properly isolated.
- Deployment notification webhooks were verified.
- The deployment succeeded and has operational evidence.

Identify the **source of truth** for each decision. Jira tracks work; Bitbucket and CI/CD control modifying/testing/merging/releasing code within their respective permission boundaries.

## 10. Troubleshooting Common Integration Issues

| Symptom | Common Causes | Resolution |
| --- | --- | --- |
| Jira site not visible when connecting from Bitbucket. | Logged into wrong org/site, lacking Jira admin rights, or site not authorized. | Identify the right Jira Cloud site and coordinate with administrators. |
| Missing Workspace settings → Jira option. | Lacking admin permissions or Bitbucket UI changed. | Verify workspace permissions and current UI documentation. |
| Jira DVCS accounts does not list `payments-api`. | Wrong workspace, repo out of scope, auto-link off, or sync not updated. | Check repo owner and scope; use Refresh repositories where available. |
| Jira issue does not show commits/PRs. | Missing issue key in branch/commit/PR title, key on wrong site, not synced, or lacking view permissions. | Verify key `PAY-142`, workspace and account, Development permissions, and sync status. |
| Jira Cloud PR does not pick up issue key after editing description. | Key only added to description/comment, or key added to PR title after creation in some flows. | Put key in source branch/commit/title at PR creation; check support guidance for the specific case. |
| Jira DC reports OAuth authentication/authorization failure. | Wrong Key/Secret, consumer not private, missing scopes, wrong Host/OAuth mechanism for version. | Check Jira version, OAuth 2.0, consumer, permissions, and official documentation. |
| Jira DC initial sync succeeds then stops updating. | Webhooks blocked, reverse proxy changed, DNS/TLS error, or consumer lost permissions. | Check DVCS/webhook status, inspect inbound/outbound flows, verify credentials per procedure. |
| Jira DC still uses OAuth 1.0. | Legacy connection has not been upgraded. | Plan migration to OAuth 2.0 per Jira DC version docs; do not recklessly delete a production connector. |
| User sees issue but does not see Development panel. | Missing View development tools permission or different Jira project/space config. | Check permissions and test with a representative authorized account. |
| Smart Commit does not update Jira. | Feature disabled, wrong syntax, missing issue permissions, or transition invalid for workflow. | Check Smart Commits setting per repo, user permissions, and supported commands. |
| Builds/deployments not shown even though PR appears. | CI/CD data not properly integrated or missing issue key/metadata. | Check Bitbucket Pipelines, revision, configuration, and build linking conditions. |
| Connection points to old Jira site after URL change. | Old link not updated in sync. | Plan disconnect/reconnect per site URL change docs and verify post-change. |

**Suggested diagnostic order:**

1. Correct Jira site/instance and Bitbucket workspace?
2. Valid admin permissions and OAuth/Grant access?
3. Repository present in DVCS accounts?
4. Issue key present in branch/commit/PR title and issue actually exists?
5. Viewer has required Jira/Bitbucket permissions?
6. Sync and webhooks processing new activity?
7. Builds/Smart Commits enabled and meeting their own conditions?

Do not rush to grant broad admin permissions or disconnect production before identifying the failing layer.

## 11. Hands-on Exercises for Both Environments

### 11.1. Context

The Payments team has workspace `acme-engineering`, repository `payments-api`, and issue `PAY-142`: *Verify transaction ownership before refunding*. The goal is that when opening Jira, managers see related branches, commits, and PRs, while reviewers in Bitbucket can trace back to business requirements.

### 11.2. Exercise A — Jira Cloud

1. In an authorized test environment, log in as a Bitbucket workspace admin and a Jira admin.
2. Connect the workspace to **the exact Jira Cloud site** via Workspace settings → Jira or the connection path provided by Jira.
3. Verify the workspace and `payments-api` in Jira DVCS accounts.
4. Create branch `feature/PAY-142-refund-authorization`; commit with message `PAY-142 ...` and push.
5. Open a PR with a title starting with `PAY-142`, assign reviewers, and run tests via Pipelines.
6. On Jira issue `PAY-142`, verify branch, commit, and PR; follow the link back to Bitbucket and inspect test results if supported by the integration.
7. Test with a user lacking repository permissions: Jira can display permitted metadata, but private source must not be viewable beyond permissions.
8. Record sync time, connection owner, and revocation steps upon completing the test.

**Pass criteria:** connected to the right Jira site and workspace; issue links to the right repo/PR; users do not gain Git write access merely from Jira permissions.

### 11.3. Exercise B — Jira Data Center

1. Identify the test **Jira DC version** and read the corresponding OAuth 2.0 guide.
2. The Bitbucket administrator creates a dedicated private OAuth consumer for the DVCS connector with scopes per the version docs.
3. Transfer Client ID/Secret over an approved secure channel; do not paste them into submitted documentation.
4. The Jira DC administrator opens Applications → DVCS accounts and connects Bitbucket Cloud OAuth 2.0 per the guide.
5. Verify discovered repositories, sync activity, and webhook/network configuration.
6. Use issue `PAY-142` along with a keyed branch/commit/PR to verify display in Jira DC.
7. Test a case without an issue key and identify the difference; add the key in the right place, then evaluate the result.
8. Describe the consumer revocation plan and impact of disconnecting; do not test disconnecting production.

**Pass criteria:** Jira DC DVCS account points to the right workspace, OAuth is compatible, repository syncs, issue shows code data, and secret/webhook security measures are in place.

### 11.4. Discussion Questions

- If two Jira sites have issues with duplicate key `PAY-142`, how do you avoid connecting the wrong workspace to a site?
- When `payments-api` does not appear in DVCS accounts, should you check repository ownership or the issue key first? Why?
- Why must Jira DC manage a dedicated OAuth consumer, especially when the connector requires read/admin and webhook permissions?
- If a PR from a fork has approvals but Pipelines fails, is transitioning the Jira issue to Done sufficient for release?
- When a team only needs metadata from a few repositories, what security impact of connecting the entire workspace must be assessed?

## 12. Safe Deployment Checklist

**Before connecting**
- [ ] Know the exact workspace, Jira site/instance, and repositories to integrate.
- [ ] Determined whether the target is **Jira Cloud** or **Jira Data Center**.
- [ ] Executor holds properly scoped admin rights and owner approval.
- [ ] Have a plan for handling private repository metadata.
- [ ] If using Jira DC, verified version, OAuth type, and network/webhook setup.

**While connecting**
- [ ] For Jira Cloud, checked both directions of Grant access and auto-sync/Smart Commits options.
- [ ] For Jira DC, private consumer and Client ID/Secret created/stored securely per version-specific guide.
- [ ] Verified correct workspace/repositories in DVCS accounts.
- [ ] Did not record secrets in Git, tickets, chat, or logs.
- [ ] Did not grant broad account/group permissions just to work around configuration errors.

**After connecting**
- [ ] Tested issue keys in branch, commit, and PR title.
- [ ] Jira Development shows accurate metadata and links back to Bitbucket.
- [ ] Verified Jira view permissions are separate from Bitbucket Git permissions.
- [ ] Verified sync/webhooks and CI/CD status as required.
- [ ] Documented owner, audit schedule, credential rotation plan, and safe disconnection procedure.
- [ ] Distinguished issue status from merge checks and deployment permissions.

## 13. Official Reference Documentation

- [Atlassian — Connect Bitbucket Cloud to Jira Cloud](https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-cloud/): workflow starting in Bitbucket workspace, Grant access, managing DVCS accounts.
- [Atlassian — Connect Jira Cloud to Bitbucket](https://support.atlassian.com/jira-cloud-administration/docs/connect-jira-cloud-to-bitbucket/): connection paths from Jira Cloud.
- [Atlassian — Connect Bitbucket Cloud to Jira Data Center](https://support.atlassian.com/bitbucket-cloud/docs/connect-bitbucket-cloud-to-jira-software-server/): DVCS connector, consumer, sync, and webhooks.
- [Atlassian — Jira Data Center: Linking Bitbucket Cloud accounts](https://confluence.atlassian.com/adminjiraserver/linking-bitbucket-cloud-accounts-938846899.html): OAuth 2.0 connection method, consumer permissions, and OAuth 1.0 upgrade guidance by version.
- [Atlassian — Jira Cloud: Reference work items in development](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/): conditions for linking issue keys to branches, commits, PRs, builds, and deployments.
- [Atlassian — Jira Cloud: View development information](https://support.atlassian.com/jira-software-cloud/docs/view-development-information-for-an-issue/): permissions and viewing the Development panel.
- [Atlassian — Smart Commits](https://support.atlassian.com/jira-software-cloud/docs/process-issues-with-smart-commits/): syntax and conditions for processing commit commands.

## 14. Key Takeaways

**Bitbucket Cloud with Jira Cloud** typically connects a **workspace** directly to a **Jira Cloud site** via an authorization flow and manages the repository list in **DVCS accounts**. **Bitbucket Cloud with Jira Data Center** uses the **DVCS connector** and a Bitbucket **OAuth consumer**; choose the right OAuth method for the DC version, prioritizing OAuth 2.0 when supported. After connecting, place the **issue key** in the branch, commit message, or PR title so Jira links development activity to work items. Finally, verify **repository discovery, the Development panel, access permissions, synchronization, and webhooks**, while keeping Git, review, merge checks, Pipelines, and deployment controls separate. A successful technical connection is only the foundation for a traceable collaboration workflow; it does not automatically guarantee that code has been tested or authorized for release.
