# Distinguishing Personal API Tokens and Resource-Scoped Access Tokens

## Lesson Objectives

In the **Authentication** chapter of the **COLLABORATION_BITBUCKET** module, development teams need to grant access for team members and automated components interacting with Bitbucket Cloud: cloning/pushing source code, opening pull requests, querying the REST API, running Pipelines, webhooks, runners, and deploying releases. Each task needs appropriate credentials so permissions can be governed, audited, and revoked safely.

Two of the most easily confused terms are **personal Atlassian API token** (*user-based API token*) and **resource-scoped Bitbucket access token** (*repository/project/workspace access token*). Both are secret strings usable for Git over HTTPS or the REST API, yet they differ in **owning identity, access scope, management model, and lifecycle**.

After this lesson, learners will be able to:

1. Distinguish API tokens bound to a **user** from access tokens bound to a **repository, project, or workspace**.
2. Choose the right token type for individual tasks versus shared CI/CD workloads.
3. Distinguish permission names (*scopes*) of personal API tokens from resource-scoped access tokens; grant minimum permissions for reading code, writing code, or working with pull requests.
4. Determine how to create, use, rotate, and revoke tokens safely.
5. Diagnose authentication, authorization, or resource-boundary errors without exposing tokens.

> **Scope:** This content applies to **Bitbucket Cloud** at https://bitbucket.org and is not identical to self-managed Bitbucket Data Center. Atlassian UI paths may change over time or by plan tier. Account names, workspaces, repositories, and placeholder tokens in examples are simulated data; never paste real tokens into docs, exercises, or logs.

## 1. Two Concepts to Distinguish

### 1.1. What Is a Personal API Token?

A **personal API token** is created by an individual in **Atlassian account settings** and is bound to that person's Atlassian identity. The token lets tools act on the user's behalf to access resources that **the user is permitted to access**, constrained by the **scopes chosen when creating the token**.

For example, Lan has Read access to repository `team-platform/orders-api` and creates a personal token with `read:repository:bitbucket`. A script using this token can read that repository; the token **does not automatically grant access** to other private repositories Lan has not been granted access to.

Personal API tokens suit tasks with clear individual accountability, such as testing REST API queries, running a personal tool, or using Git HTTPS when a tool requires a token. If a workload truly belongs to a continuously running service maintained by multiple people, consider a resource-bound credential instead of putting one developer's personal token into a shared pipeline.

An API token is not an **Atlassian account password**: it cannot sign in to the Bitbucket web UI in a browser and does not substitute for MFA/SSO codes.

### 1.2. What Is a Resource-Scoped Access Token?

A **resource-scoped access token** is created and managed on a specific Bitbucket Cloud entity:

- **Repository access token:** usable only for **one repository**.
- **Project access token:** usable for **one project** and the repositories inside it; a **Premium feature**.
- **Workspace access token:** usable within **one workspace** and the projects/repositories inside it; a **Premium feature**.

The token belongs to **the resource**, not to an individual developer's personal account. Users with appropriate administrative permissions create and manage them for a specific application or job. A repository access token cannot access a second repository merely because its creator happens to hold admin permissions there.

These tokens fit build systems, release jobs, bots, or integration services operating within a well-defined resource boundary. They cannot log into the Bitbucket website and cannot access resources outside their attached entity.

### 1.3. Quick Comparison Table

| Criterion | **Personal API Token** | **Resource-Scoped Access Token** |
| --- | --- | --- |
| **Bound to** | An **Atlassian account** | A **repository**, **project**, or **workspace** |
| **Who creates/manages it** | Account owner in Atlassian account settings | Administrator with permissions on the corresponding resource |
| **Scope** | What the user account is permitted to do, further restricted by scopes and optionally by workspace at creation | Only the selected resource and appropriate sub-levels, constrained by permissions/scopes |
| **Scope naming** | Form `read:repository:bitbucket`, `write:repository:bitbucket` | Form `repository`, `repository:write` |
| **Best suited for** | Personal tasks, integration testing, or Git HTTPS under a user identity | CI/CD, bots, jobs managing a repo/project/workspace |
| **Staff turnover management** | Depends on the token owner's permissions and identity lifecycle | Controlled by resource administrators independently of the creator |
| **Plan tier** | Account API token feature, selecting appropriate Bitbucket scopes | Repository tokens included; **project/workspace tokens require Premium** |
| **Quantity limits** | Subject to account token limits and Atlassian policies | Up to **25 tokens per repository**, **25 per project**, **25 per workspace** |
| **Bitbucket UI login** | No | No |
| **API / Git HTTPS auth** | Yes, with appropriate permissions/scopes | Yes, with appropriate permissions/scopes |
| **Revocation** | In the Atlassian account | On the resource's **Access tokens** page |
| **Sharing level** | Never share personal tokens across a team | One token per application; manage secrets via a secret manager, never share arbitrarily |

> **Key point:** "Resource-bound" does not mean all administrative actions on the resource are allowed. The permissions chosen at creation and API limits still apply; for example, access tokens cannot be used to perform workspace-level admin tasks beyond what Bitbucket explicitly supports.

## 2. Effective Authorization Decision Model

Even when a token is created successfully, requests may still return `401` or `403`.

For a **personal API token**, effective permission depends on both **user permissions** and **token scopes**:

~~~text
Is the user permitted to access the repository?
              AND
Does the token have the scope for that operation?
              AND
Do repository/branch policies allow it?
              ↓
        Operation is permitted
~~~

For a **resource-scoped access token**, effective permission depends on the **resource boundary** and the **token's own permissions**:

~~~text
Is the target within the repository/project/workspace
the token was created for?
              AND
Does the token have the permission for that operation?
              AND
Do API/repository/branch policies allow it?
              ↓
        Operation is permitted
~~~

~~~mermaid
flowchart LR
    U["Lan<br/>Atlassian account"] --> A["Personal API token<br/>Bitbucket scope"]
    A --> R1["Repo Lan has access to"]
    A -. "Does not grant access" .-> R2["Repo Lan lacks access to"]

    X["Repo orders-api"] --> T["Repository access token<br/>permission read"]
    T --> X
    T -. "Out of scope" .-> Y["Repo billing-api"]
~~~

**Example:** A personal token with repository write scope owned by someone who only has **Read** on `orders-api` **cannot push**. A repository access token with write permission on `orders-api` still cannot read `billing-api`, unless it is a token at a covering resource level with matching permissions.

**Note on branches:** Write scope does not override branch restrictions, merge checks, pull request requirements, or release policies. Never grant `Admin` scope just to work around a push rejection on a protected branch.

## 3. Comparing Scopes: Similar Meanings, Different Syntax

A common mistake is copying personal API token scope names into a resource access token's permission list (or vice versa).

| Need | **Personal** API Token | **Resource-Scoped** Access Token |
| --- | --- | --- |
| Read code / clone | `read:repository:bitbucket` | Repository Read: `repository` |
| Write code / push | `read:repository:bitbucket` **and** `write:repository:bitbucket` | Repository Read `repository` **and** Repository Write `repository:write` |
| Read pull requests via API | `read:pullrequest:bitbucket` | Pull requests Read: `pullrequest` |
| Create/edit/merge PR via API | `write:pullrequest:bitbucket` plus related read/resource scopes if required by endpoint | Pull requests Write: `pullrequest:write` plus related permissions if required by endpoint |
| Access Pipelines operations | Dedicated scopes, e.g., `read:pipeline:bitbucket`, `write:pipeline:bitbucket` | Dedicated permissions, e.g., `pipeline`, `pipeline:write` where supported by the token level |
| Call webhook APIs | Endpoint-specific scopes, e.g., `read:webhook:bitbucket` | Webhook permissions matching the token type and endpoint |

**Never implicitly assume scopes:** In the scoped API token model, `write:repository:bitbucket` **does not automatically include** `read:repository:bitbucket`. Likewise, having repository read permission does not imply reading pull request contents via separate endpoints. When building bots for code reviews, merge checks, runners, or webhooks, check the scope list for the **exact endpoint** before granting permissions.

Analysis examples:

- A job that **only clones source to run tests**: a repository access token only needs **Repository Read** (`repository`); it does not need PR, Pipelines Admin, or Delete permissions.
- A job **pushing release tags/commits**: typically needs Repository Read and Write, while respecting branch restrictions and team commit signing policies.
- A bot **commenting, approving, or merging PRs**: needs PR scopes/permissions per endpoint; Repository Write alone is insufficient.
- A bot **triggering pipelines or reading runner info**: evaluate Pipelines/Runners scopes independently; avoid adding Admin or Delete when unnecessary.

For operations modifying permissions, repository access, or webhooks, check both resource admin privileges and required API permissions. A syntactically valid scope still cannot perform actions unsupported by that token type or API.

## 4. Creating a Personal API Token with Bitbucket Scopes

Current Atlassian documentation outlines:

1. Sign in to your own Atlassian account.
2. Open avatar/profile → **Account settings** → **Security** tab.
3. Select **Create and manage API tokens** → **Create API token with scopes**.
4. Enter a purpose-oriented name (e.g., `lan-local-git-read`), choose an expiration date, and click **Next**.
5. Choose **Bitbucket** as the application and select needed scopes (e.g., `read:repository:bitbucket`).
6. Review permissions, expiration date, and workspace restriction if provided in the UI, then create the token.
7. **Copy the secret immediately upon creation** and save it into an approved secret management tool; the token will not be shown again once you leave the screen.

A personal API token can be **restricted further to a single workspace** if you configure that scope option. Even when unrestricted by workspace, the token works only with resources that **the account owner is permitted to access**.

**Never store tokens in:** source code, READMEs, shell history, Git remote URLs, tickets/chat, screenshots, committed `.env` files, CI/CD logs, or shared config files. For daily Git workflows, Atlassian recommends **SSH keys** or **Git Credential Manager** to minimize manual handling of raw secrets.

### Git HTTPS Example with a Personal API Token

In a terminal, copy the clone URL of a repository you are authorized to access:

~~~bash
# Enter only your exact Bitbucket username, never put the token in the URL.
git ls-remote https://BITBUCKET_USERNAME@bitbucket.org/team-platform/orders-api.git HEAD
~~~

When Git prompts for **Password**, enter the API token with repository read scope. Bitbucket usernames used with Git are case-sensitive. Per Atlassian docs, you can also use the fixed username `x-bitbucket-api-token-auth`:

~~~bash
git ls-remote https://x-bitbucket-api-token-auth@bitbucket.org/team-platform/orders-api.git HEAD
~~~

`git ls-remote` only reads references from the remote and creates no commits or pushes. This example illustrates authentication; `team-platform/orders-api` is a placeholder. If Git Credential Manager is configured, prompts and credential storage behavior may vary by machine.

## 5. Creating Access Tokens Bound to a Repository, Project, or Workspace

### 5.1. Repository Access Token

Someone with repository admin permission can perform:

1. Open the target repository in Bitbucket Cloud.
2. Select **More actions (…) → Settings**.
3. Under **Security**, select **Access tokens** → **Create access token**.
4. Name it by **purpose + tool**, e.g., `jenkins-orders-clone`; select an expiration date per policy.
5. Select **only genuinely needed permissions**; e.g., Repository Read for a clone-only job.
6. Confirm creation and copy the token **once** into the CI/CD secret store; record metadata (owner, app, expiration date) in governance records, but **never store the token value** in shared docs.

This token works only within **the target repository**. If a job must clone both `orders-api` and `billing-sdk` from two separate repositories, a repository access token on `orders-api` cannot access `billing-sdk`. Design permissions accordingly—for example, separate tokens per repo or a project token if both reside in the same project and Premium fits.

### 5.2. Project Access Token (Premium)

Created from **Project settings → Security → Access tokens** by an authorized user. Token permissions apply to **repositories within that exact project**, without extending to other projects in the workspace.

Example: an SDK packaging job uses two repositories in project `SHARED`. A project token with repository read scope for that project simplifies management compared to maintaining two separate repository tokens, though its blast radius is broader. Use it only when genuinely needed, limiting permissions and lifetime.

### 5.3. Workspace Access Token (Premium)

Created under **Workspace settings → Security → Access tokens** by a workspace admin. The token belongs to **one workspace** and can apply across its projects/repositories per granted permissions, making it the broadest of the three resource-scoped token levels.

Example: an internal reporting app needs read-only access across repositories throughout a workspace. A workspace token with appropriate read permissions may make sense, provided the broad blast radius is accepted and tightly governed. If only one repository is needed, prefer a repository token.

### 5.4. Comparing Coverage Boundaries

~~~mermaid
flowchart TD
    W["Workspace team-platform"] --> P["Project BACKEND"]
    W --> Q["Project SHARED"]
    P --> A["Repo orders-api"]
    P --> B["Repo payments-api"]
    Q --> C["Repo client-sdk"]

    RT["Repository token"] -. "Exact repo" .-> A
    PT["Project token (Premium)"] -. "One project" .-> P
    WT["Workspace token (Premium)"] -. "One workspace" .-> W
~~~

Atlassian documentation enforces limits of up to **25 repository tokens per repository**, **25 project tokens per project**, and **25 workspace tokens per workspace**. Do not share one token across multiple applications merely to save token slots, as doing so hinders targeted revocation and access auditing.

Workspace administrators can enforce a **maximum expiration date** for workspace-, project-, and repository-level access tokens; Atlassian recommends a maximum limit around **365 days**. When policy enforces expiration, the token creation screen disables the `No expiry` option.

## 6. Using Resource-Scoped Access Tokens with Git and the REST API

### 6.1. Git over HTTPS with a Repository Access Token

For the Git CLI, Atlassian docs specify using the fixed username `x-token-auth`. Example read-only connection check:

~~~bash
# Do not paste the token into the URL; Git will prompt for the password.
git ls-remote https://x-token-auth@bitbucket.org/team-platform/orders-api.git HEAD
~~~

When prompted for **Password**, enter the **repository access token** carrying Repository Read (`repository`). If the tool needs to push, the token must hold appropriate write permissions (`repository:write` alongside Repository Read), though target branch rules and Git policies can still block pushes.

In automation, inject the token into jobs via a **secret manager or secret variable** and ensure it is never printed to terminals, logs, or artifacts. Never store tokens permanently inside remote URLs such as:

~~~text
DO NOT USE IN REAL CONFIGURATIONS:
https://x-token-auth:<TOKEN_SECRET>@bitbucket.org/team-platform/orders-api.git
~~~

Token-embedded URLs can leak into `.git/config`, shell history, Git logs, stack traces, or debug config dumps.

### 6.2. REST API: Sending a Bearer Token

Both personal API tokens and resource-scoped access tokens can authenticate Bitbucket Cloud REST API requests via the **`Authorization: Bearer`** header when carrying matching scopes:

~~~http
GET /2.0/repositories/team-platform/orders-api HTTP/1.1
Host: api.bitbucket.org
Accept: application/json
Authorization: Bearer <TOKEN_PROVIDED_BY_SECRET_MANAGER>
~~~

This is an **HTTP template**, containing no real token and not meant as a terminal command. Applications must inject the secret into the header at runtime securely, never logging headers or hardcoding secrets in source code.

When using **HTTP Basic** with a **personal** API token for the REST API, Atlassian specifies using **Atlassian account email + API token**. For **Git HTTPS**, use **Bitbucket username + API token** (or a supported static username).

For **resource access tokens** over Git, the fixed username is typically **`x-token-auth`**; for the REST API, prefer the Bearer header. Do not confuse Git username, account email, and token name: they are distinct values.

### 6.3. Commit Author Identity When Using Resource Tokens

Repository access tokens use a Bitbucket-generated bot identity. If a job creates **Git commits** or tags, set commit author metadata intentionally:

~~~bash
# Run only in repositories where the job is authorized to write code.
git config user.name "Release Automation"
git config user.email "BOT_ID@bots.bitbucket.org"
~~~

`BOT_ID@bots.bitbucket.org` is a **placeholder**. The real bot email address is shown in the repository's access token details and associates Git actions with that token; do not guess it from the token's display name. Setting `git config user.email` **does not replace** authentication and grants no push rights.

For personal API tokens, commit history still draws `user.name` and `user.email` from Git config; the personal token only authenticates remote access. Distinguishing **who authenticated the operation** from **the author declared in the Git commit** matters during audits and code reviews.

## 7. Tokens, SSH Keys, OAuth, and App Passwords: Do Not Mix Them Up

| Mechanism | Role | Remember |
| --- | --- | --- |
| **Personal API token** | REST/Git operations under a user account identity, per scopes | Cannot be used as a website login password |
| **Repository/project/workspace access token** | Machine-to-machine operations scoped to resource permissions | Ideal for bots/CI/CD; scopes and boundaries are fixed at creation |
| **Personal SSH key** | Developer Git over SSH | Not equivalent to a REST API token |
| **Repository/project/workspace access key (SSH)** | SSH key granting Git access to systems/resources per key type | Different from string **access tokens** used with HTTPS/Bearer |
| **OAuth** | Authorization flow for apps acting on behalf of users | Preferred for multi-user integrations or dynamic consent flows |
| **App password (legacy)** | Bitbucket Cloud's older user token mechanism | No new creation since **2025-09-09**; remaining app passwords disabled since **2026-06-09** |

Do not build new features on legacy app passwords; migrate to **scoped API tokens**, **resource access tokens**, OAuth, or SSH as appropriate. Standard Atlassian account passwords also cannot authenticate Git HTTPS.

**Note on MFA:** Atlassian docs note that tokens are designed for automation without requiring 2SV on every API call. That **does not** mean you should disable MFA on Atlassian accounts or relax access controls on token creators.

## 8. Practical Rules for Choosing Token Types

| Scenario | Suggested Auth Method | Why? |
| --- | --- | --- |
| Developer using Git daily | **Personal SSH key** or **Git Credential Manager**; API token if needed | Avoids handling raw tokens in the terminal and ties activity to the individual |
| Script run by one member to read repos they have Read access to | **Personal API token** with Read and needed scopes | Ties accountability to the individual; bounded by account permissions |
| Jenkins cloning **one repository** only | **Repository access token** (Read) | Smallest boundary, easy to revoke per job |
| Release bot pushing to **one repository** only | **Repository access token** (Read + Write), combined with branch policy | Limits blast radius; avoids relying on an employee's user token |
| CI app accessing multiple repos in **one project** | **Project access token (Premium)** with minimum permissions | Single secret along project boundary; requires evaluating broader scope |
| Reporting aggregating repos across **one workspace** | **Workspace access token (Premium)**, read permissions only | Appropriate when workspace-wide data is required |
| Service where multiple users grant individual consent | **OAuth / suitable app integration** | Avoids collecting and sharing personal tokens across users |
| Bot only exposing a webhook endpoint to receive events | Usually **no Git token needed** just to receive events | Verifying incoming webhooks and calling follow-up APIs are separate concerns |

**Least privilege principle:** Pick the **smallest** resource boundary, **fewest** permissions, an **appropriate** lifetime, and separate tokens per application. Before granting Pipelines, Runners, Pull requests, or Webhooks permissions, verify which exact scopes the endpoint requires.

## 9. Token Lifecycle Management: Create, Monitor, Rotate, Revoke

### 9.1. Recording Metadata While Keeping Token Values Secret

An administrative record should include fields such as:

| Field | Illustrative Value |
| --- | --- |
| Name | `jenkins-orders-clone` |
| Token type | Repository access token |
| Resource | `team-platform/orders-api` |
| Purpose | Jenkins clone-only |
| Permissions | Repository Read (`repository`) |
| Owner / team | DevOps team |
| Secret location | Jenkins credential store |
| Expiration date | Per organization policy |
| Next review date | Per operational cadence |
| Revocation path | Repository Settings → Security → Access tokens |

**Never** store the token string in the governance table; store only metadata and a reference to the vault/secret manager. When a pipeline needs the token, inject it at runtime, restrict who can view/edit the secret, and ensure forked PRs or untrusted code cannot access the secret.

### 9.2. Rotating and Revoking

**Personal API token:**

1. The account owner opens **Atlassian account → Security → Create and manage API tokens**.
2. When replacing a secret, create a new token for the same purpose after reviewing its scopes.
3. Update the tool/credential store using the token and test required operations.
4. **Revoke** the old token after cutover, or immediately if exposure is suspected.

**Resource access token:**

1. An administrator opens the **Access tokens** page of the repository/project/workspace owning the token.
2. Select **Rotate** to generate a new secret per Bitbucket's supported flow, or create a replacement token.
3. Update the application's secret store and verify CI/CD or API calls use the new token.
4. Confirm the old token has expired or revoke it if no longer needed.

With **Rotate**, Atlassian describes a short overlap window: already-expired tokens remain invalid, while valid tokens are shortened to roughly **30 minutes** at most to update configs before stopping work. Never rely on this window as a guarantee for long-running jobs or use it to delay action when a token is compromised. **Revoke** immediately breaks applications still using the old token.

When an employee leaves the team, administrators must review both personal API tokens tied to that user and any resource tokens they created or maintained. Operational ownership must be handed over explicitly so tokens are never left "orphaned."

### 9.3. Responding to Token Exposure

1. Assess the token type and blast radius: what can a personal token access? Which repository/project/workspace does a resource token belong to?
2. **Revoke the exposed token** at its management page. If it runs in a critical system, issue a replacement secret via emergency procedures.
3. Audit API, Git, CI/CD, and artifact logs for anomalous activity where audit data is available.
4. Remove the token from controllable code/configs/logs and purge insecure copies. If committed to Git, deleting it in a new commit **does not erase it from Git history**.
5. Re-run workloads with the new token and tighten scopes/risk exposure based on investigation findings.

Never send a real token to support staff to "test it for you"; sharing the token name, resource, scopes, timestamp, and redacted error code is sufficient for most troubleshooting.

## 10. Troubleshooting Common Errors and Misconceptions

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Git HTTPS reports `Invalid username or password` | Using Atlassian password, legacy app password, wrong Bitbucket username, or wrong/expired token | Use the right new token type; verify Git username or `x-token-auth`; clear stale OS credential cache entries |
| API returns `401 Unauthorized` | Missing token, expired/revoked token, or malformed header | Check Bearer/Basic format, token source, and secret store without printing token to logs |
| API returns `403 Forbidden` | Insufficient user/token permissions, missing scope, or policy denial | Compare permissions against endpoint docs, effective permissions, and token type |
| API returns `404 Not Found` | Wrong workspace/repo slug or API hides resources lacking read access | Verify path and read access with an authorized account |
| Can clone, cannot push | Read-only scope; missing Write; branch restrictions/merge checks | Check scopes and branch policies; do not arbitrarily escalate to Admin |
| Personal API token reads repo A but fails on repo B | Token owner lacks access to repo B or token is workspace-restricted | Check owner's permissions and token's workspace restriction |
| Repository token cannot read another repo | Token is bound to a single repository | Use another repo token or a broader token level if justified |
| Project/workspace token option missing | Workspace lacks **Premium** plan or user lacks appropriate admin role | Check Bitbucket plan tier and admin permissions |
| Token has Repository Write, yet PR API returns 403 | Separate **Pull requests** scope was not granted | Check PR permissions for that token type and endpoint |
| Job stops working after rotation | Secret store not updated yet or old token expired during transition | Update token value, re-run job, verify rotation runbook |
| Cannot create another resource token | Reached the **25-token** limit on that entity | Audit unused tokens and revoke per governance process |
| Wrong bot commit identity | Git `user.email` not set properly or token name confused with bot email | Check bot email on the access token page and local Git config |

**Separate three questions when debugging:** Is the token **still valid** (authentication)? Does the token/user **hold the right permission** (authorization)? Is the target **within the resource boundary**? Only then check branch restrictions and task-specific rules.

## 11. Safe Practice Exercises

### Exercise 1 — Choosing the Right Token Type

A team owns three repositories: `orders-api` and `billing-sdk` in project `BACKEND`; `docs-site` in project `DOCS`. Choose the authentication approach for each requirement:

| Requirement | Recommendation | Reason |
| --- | --- | --- |
| An uses CLI to inspect a repository An has Read access to | Read-only personal API token; or SSH/GCM for daily Git | Personal identity; no team token needed |
| Jenkins clones only `orders-api` | Repository access token + Repository Read | Limited to one repository |
| Job reads both `orders-api` and `billing-sdk` | Project access token (Read) if Premium; or two separate repository tokens | Both repos belong to project `BACKEND` |
| Bot reports across all repos in workspace | Workspace token (Read) if Premium, or OAuth/suitable mechanism | Needs workspace boundary; assess risk |
| Bot creates PRs on `docs-site` | Token with appropriate repository and PR permissions; scoped to that repo or service | PR permissions are separate from basic Git read/write |

**Analysis question:** If An's personal API token is used in Jenkins, what happens when An's permissions change, An leaves the organization, or An revokes the token? Why can a team-managed repository token be simpler here?

### Exercise 2 — Filling In Minimum Scopes

Write down the required permissions without creating real tokens:

| Task | Personal API Token | Resource Access Token |
| --- | --- | --- |
| Clone repository | `read:repository:bitbucket` | `repository` |
| Clone and push code | `read:repository:bitbucket` + `write:repository:bitbucket` | `repository` + `repository:write` |
| Read PR content via API | `read:pullrequest:bitbucket` (plus any endpoint-required scopes) | `pullrequest` (plus any endpoint-required permissions) |
| Create PR | `write:pullrequest:bitbucket` and related scopes | `pullrequest:write` and related permissions |

Explain why **Repository Write** does not automatically include PR API permissions, and why you still need to check permissions on the repository/branch itself.

### Exercise 3 — Incident Response Simulation

A CI job receives `403` when querying PRs. The job uses a **repository access token** with `repository` and `repository:write`, but lacks PR permissions.

1. Inspect the endpoint and check whether it requires `pullrequest` or `pullrequest:write`.
2. Confirm whether the job genuinely needs to interact with PRs or only clone source.
3. If needed, an administrator creates/replaces the token via supported procedures with minimum PR permissions, updates the secret store, and retries on an authorized repo.
4. Do not add `repository:admin` just to "see if the error goes away."

### Completion Checklist

- [ ] I can distinguish **user-based API tokens** from **repository/project/workspace access tokens**.
- [ ] I know project/workspace access tokens are a Premium feature and are capped at 25 tokens per entity.
- [ ] I know a **personal API token** operates only within the creator's permissions and granted scopes.
- [ ] I know a **resource token** operates only within its attached resource boundary and granted permissions.
- [ ] I do not confuse `read:repository:bitbucket` with `repository`.
- [ ] I know how to use HTTPS for Git with the proper username, or a Bearer header for the REST API, without hardcoding secrets.
- [ ] I distinguish repository, pull request, Pipelines, webhook, and runner scopes.
- [ ] I know where to create/revoke tokens and how to rotate, store secrets, and monitor expiration dates.
- [ ] I understand why **read-only**, **least privilege**, and **revoking unused tokens** reduce risk.

## Official References

- [Atlassian Support — API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens): definition, scopes, and limits of personal API tokens.
- [Atlassian Support — Create an API token](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token): creating API tokens with Bitbucket scopes.
- [Atlassian Support — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions): `read:repository:bitbucket`, `write:repository:bitbucket`, pull requests, Pipelines, and other scopes.
- [Atlassian Support — Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/): using Git HTTPS and the REST API with API tokens.
- [Atlassian Support — Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/): distinguishing repository/project/workspace tokens, scopes, and quantity limits.
- [Atlassian Support — Create an access token for a repository](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-access-token/): creation UI, expiration dates, and resource token permissions.
- [Atlassian Support — Repository-level access token permissions](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions): `repository`, `repository:write`, `pullrequest`, and `pullrequest:write` scopes.
- [Atlassian Support — Using access tokens for a repository](https://support.atlassian.com/bitbucket-cloud/docs/using-access-tokens/): sending Bearer headers, Git username `x-token-auth`, and bot emails.
- [Atlassian Support — Access tokens for a project](https://support.atlassian.com/bitbucket-cloud/docs/project-access-tokens/) and [for a workspace](https://support.atlassian.com/bitbucket-cloud/docs/workspace-access-tokens/): boundaries and Premium requirements.
- [Atlassian Support — Require access token expiry](https://support.atlassian.com/bitbucket-cloud/docs/require-access-token-expiry/), [Rotate an access token for a repository](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/), and [Revoke an API token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-api-token/).
- [Atlassian Support — Revoke an App password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/): app password retirement timeline in 2025–2026.

> **Remember:** A personal API token is evaluated as **user permissions ∩ token scopes**. A resource-scoped access token is evaluated as **resource boundary ∩ token permissions**. Choose the token type based on accountability, job scope, and secret lifecycle governance.
