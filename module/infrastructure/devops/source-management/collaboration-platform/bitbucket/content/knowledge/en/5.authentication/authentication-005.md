# Creating a Scoped API Token for Bitbucket Cloud

## 1. Lesson Objectives

In Bitbucket Cloud, development teams use Git repositories, branches, pull requests (PRs), and code reviews to coordinate source code changes. Automated tasks such as reading repository information, updating build statuses, controlling Bitbucket Pipelines, or managing webhooks and runners may need to authenticate with the API. A **scoped API token** enables a tool to perform only permitted actions without using an account login password.

After this lesson in the **Authentication** chapter, you will be able to:

- Distinguish user-bound API tokens, repository/project/workspace access tokens, and SSH keys.
- Create an API token for **Bitbucket Cloud** through the Atlassian account security page.
- Identify the exact scopes needed for Git HTTPS, Bitbucket REST API, and collaboration scenarios.
- Test a token with read-only operations and distinguish Git vs. REST API usernames.
- Store, control expiration, rotate, and revoke tokens safely.
- Diagnose common errors such as wrong scopes, wrong identity, missing repository permissions, or expired tokens.

> **Scope:** This content applies to **Bitbucket Cloud** at https://bitbucket.org and does not apply verbatim to Bitbucket Data Center. As of December 2026, Atlassian has replaced **app passwords** with API tokens; legacy app passwords were disabled starting **2026-06-09**. Workflows and UI labels may change, so prioritize the official Atlassian guide links at the end of the lesson.

## 2. API Tokens and Authorization Principles

An API token is a secret string representing an Atlassian account's identity for a designated task. The creator selects **scopes** describing what actions the token may perform, such as reading a repository or creating a PR. Tokens can be used for Git HTTPS, the Bitbucket REST API, and integration tools.

A request succeeds only when all of the following hold simultaneously:

1. The token is **valid** and sent via the proper authentication method.
2. The token **has the required scope** for the endpoint or Git operation.
3. The **account owning the token** has permissions on the target repository, project, or resource.
4. Other policies such as **branch restrictions** and **merge checks** permit the operation.

For example, if a token carries `write:repository:bitbucket` but the owner only has **Read** permission on a private repository, the token cannot grant push permission on its own. Similarly, a user with Write permission on a repository can still be blocked from pushing to `main` or merging a PR until review and Pipelines requirements are met.

### 2.1. Distinguishing Credential Types

| Type | Bound To | Best Suited For | Key Reminders |
| --- | --- | --- | --- |
| **Scoped API token** | A person's Atlassian account, optionally restricted further to a workspace if available. | Git HTTPS and calling the Bitbucket REST API under that user's permissions. | Scopes are chosen at creation; the token is shown only once and old token scopes cannot be edited. |
| **Repository access token** | A single repository; configured by someone with repository admin permission. | Automation needing only one repo. | Different scope model and governance than personal API tokens. |
| **Project/workspace access token** | A project or workspace; depends on feature/plan tier. | Integrations operating across multiple repositories within a defined boundary. | Do not substitute for personal tokens without assessing team permissions and policies. |
| **SSH key** | Public key attached to an account or configured access key. | Git over the SSH protocol. | Not an API token; cannot be used directly as a Bearer token for REST APIs. |
| **OAuth** | Application authorized by users/organizations. | Multi-user app integrations, where appropriate. | Atlassian recommends considering OAuth when building Bitbucket Cloud integrations. |

**Do not confuse personal API tokens with "Access tokens" in Repository settings.** The two mechanisms have different creation paths, owner scopes, and scope names. This lesson focuses on **Create API token with scopes** under **Atlassian Account → Security**.

## 3. Designing Scopes by Task

Scopes define a token's capabilities, not a workspace role name. Determine the required actions **before creating the token**. The table below uses the scope names for **user-bound API tokens** in Bitbucket Cloud.

| Task to Perform | Minimum Scopes to Consider | Explanation |
| --- | --- | --- |
| Clone/fetch a repository via Git HTTPS; read files and commits via REST API | `read:repository:bitbucket` | Grants read access to repositories the account can already access; **does not automatically grant PR read access**. |
| Clone/fetch **and** push via Git HTTPS | `read:repository:bitbucket` **and** `write:repository:bitbucket` | Write scope **does not imply** Read. User Write permissions and branch restrictions still apply. |
| View PRs via REST API | `read:pullrequest:bitbucket` | PR scopes are separate from repository scopes; per Bitbucket docs, PR Read scope also covers PR comments. |
| Create/update/approve/merge PRs via REST API | `write:pullrequest:bitbucket` plus related Read scopes if the app needs to read data | PR Write scope **does not imply** repository Write; merge policies remain enforced. |
| View Pipelines info, logs, or artifacts | `read:pipeline:bitbucket` | Intended for dashboards or checking CI status. |
| Trigger/stop Pipelines per workflow | `write:pipeline:bitbucket`; add Read if checking status is needed | Can impact CI execution; grant only when genuinely required. |
| Manage Pipelines variables | `admin:pipeline:bitbucket` | Sensitive privilege; unnecessary for users who only view builds. |
| Read or manage webhooks | `read:webhook:bitbucket` / `write:webhook:bitbucket` | Depending on the endpoint, additional repository or other permissions may be needed. |
| View or manage runners | `read:runner:bitbucket` / `write:runner:bitbucket` | Grant runner management only to staff responsible for CI infrastructure. |

**Important note on scopes:** Read, Write, and Admin levels across many scope groups **do not implicitly include each other**. If a workflow needs both read and write capabilities, select all matching scopes required by the API/Git calls. Never check every permission just to avoid a 403 error; open the endpoint docs and identify the exact scopes.

### Three Permission Examples

**Example A — Read-only source inspection tool.** A script lists commits to generate a release report for repository `api-service`. Select only `read:repository:bitbucket`; Write, Admin, Delete, webhook, and runner scopes are unnecessary.

**Example B — Developer using Git HTTPS.** The user needs to clone/fetch and push feature branches to repositories permitted by the team. Select both `read:repository:bitbucket` and `write:repository:bitbucket`. Merging PRs may require PR scopes and still must comply with branch restrictions/merge checks.

**Example C — CI monitoring dashboard.** The dashboard only reads Pipeline status, logs, and artifacts. Select `read:pipeline:bitbucket`, adding repository scopes if the specific endpoint requires them. Do not grant permission to rerun pipelines or edit variables just to view results.

## 4. Preparing Before Token Creation

1. Sign in to the exact **Atlassian account** granted access to Bitbucket Cloud and confirm access to the target repository.
2. Document the token's purpose, e.g., "read api-service commits for reporting" or "Git HTTPS on work laptop."
3. List every endpoint, Git command, or action the tool must execute; derive the minimal scope set from that list.
4. Choose an expiration date matching the task lifecycle. Atlassian supports lifetimes of **1–365 days** when creating API tokens; pick an appropriately short lifetime per organization policy.
5. Prepare a secure secret store: password manager, CI/CD secrets store, or OS credential manager. Never prepare a source file to paste the token into.

Each integration or device should have its **own** token with a descriptive name, making identification and revocation straightforward when needed. If your organization mandates service accounts, repository tokens, or OAuth for long-lived automation, follow that mechanism.

## 5. Steps to Create a Scoped API Token

### Step 1 — Open the Atlassian API Token Management Page

In Bitbucket Cloud:

1. Select your avatar/profile icon in the top-right corner.
2. Open **Account settings** to go to your Atlassian account page.
3. Go to the **Security → Create and manage API tokens** tab.

You can also go directly to the official page once signed in: **https://id.atlassian.com/manage-profile/security/api-tokens**. Verify the exact domain before entering credentials. Depending on your login method, Atlassian may require identity verification via a one-time code or SSO.

### Step 2 — Choose the Right Token Type

Click **Create API token with scopes**. For Bitbucket APIs or Git usage, you must use the **scoped** token type. A token without scopes will not satisfy current Bitbucket Cloud authentication requirements.

### Step 3 — Set Name and Expiration Date

Give a name describing **app + purpose + environment**, for example:

- `dev-laptop-git-https-feature-branches`
- `release-report-read-repository`
- `ci-dashboard-read-pipelines`

Select an expiration date and click **Next**. The token name helps search and revoke it later; it is neither a Git username nor a password.

### Step 4 — Select the Bitbucket Application

In the app selection step, choose **Bitbucket** and click **Next**. Do not choose Jira or Confluence if your goal is interacting with Bitbucket Cloud.

### Step 5 — Select Minimum Scopes

Select the permissions identified in Section 3. For example, for a clone/fetch-only token, select `Repositories → Read`, corresponding to `read:repository:bitbucket`. If push is needed, add `Repositories → Write`; if only viewing PRs, select `Pull requests → Read`.

If the UI offers an option to restrict the token to **a single workspace**, select the target workspace where appropriate; even so, the token can only do what its owning account is already permitted to do. Sensitive scopes like Admin, Delete, Pipelines Write, Runners Write, or Webhooks Write require a clear business justification.

### Step 6 — Review and Create the Token

Perform a final check of **name, expiration date, Bitbucket app, and scopes**. Click **Create token**. Bitbucket/Atlassian displays the new token string **only once**; copy and save it immediately into an approved secret store.

**Do not take screenshots of the token, paste it into tickets/chat, share via email, write it in READMEs, commit it to Git, or print it to logs.** If you close the page without saving, there is no way to view the old secret again: create a new token and revoke the unused one.

## 6. Verifying the Token Safely

Pick a **read-only** operation to confirm the token actually works. The paths and identities below are examples: replace them with a repository you have access to, and never put a real token string into sample commands.

### 6.1. Testing Git HTTPS

For **Git HTTPS**, Atlassian requires your **Bitbucket username** (case-sensitive), found under **Personal Bitbucket settings → Bitbucket profile settings**. Do not use the token name as the username. You can also use the special username `x-bitbucket-api-token-auth`.

Example read-only command:

```bash
# Replace username/workspace/repository with your valid values.
# DO NOT put the token in the URL.
git ls-remote https://bitbucket_username@bitbucket.org/nhom-san-pham/api-service.git HEAD
```

When Git prompts for a password, enter the newly created **API token** into the secure prompt or approved credential manager. If an older credential is already cached, Git may reuse it without asking; make sure you are actually testing the new token rather than relying blindly on command success.

With a repository-read token, you can run:

```bash
git clone https://bitbucket_username@bitbucket.org/nhom-san-pham/api-service.git
```

Cloning creates a local copy without modifying the repository on Bitbucket. There is no need to test pushing just to verify a Read-only token. If the repository is empty, `git ls-remote ... HEAD` may return no `HEAD` ref; check the exit code and repository state in the UI.

> **Do not** use URLs of the form `https://username:TOKEN@bitbucket.org/...` in documentation, shell history, `git remote -v`, or Git config. While this syntax may work, it easily leaks secrets via command history, logs, screenshots, and remote configs.

### 6.2. Testing the Bitbucket REST API

For the **REST API**, one Basic authentication method supported by Atlassian is **Atlassian account email + API token**. Unlike Git HTTPS, the REST API example below uses the **Atlassian account email** as the username. Because `curl -u` includes only the email, it prompts for the password; enter the API token when prompted:

```bash
# Read-only example, run with curl on a personal machine that has curl installed.
curl --fail-with-body --silent --show-error \
  --user 'dev@example.com' \
  --header 'Accept: application/json' \
  'https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service'
```

The token must have `read:repository:bitbucket`, and its owner must have Read access to the repository. The command calls `GET /2.0/repositories/{workspace}/{repo_slug}`, returning repository metadata as JSON on success; it creates no commits, branches, webhooks, or pipelines.

The Bitbucket REST API also supports the `Authorization: Bearer <API_TOKEN>` header, which is useful when tools fetch secrets from a secret manager. When writing scripts, avoid leaking the token in command arguments, output, logs, or tracing. For multi-user integration apps, consider OAuth rather than distributing one individual's token to an entire team.

### 6.3. Interpreting Test Results

| Result | Common Meaning | What to Check |
| --- | --- | --- |
| HTTP **200** or Git reads the private repository | Authentication and read scope match the tested resource. | Confirm which identity/token was actually used if the machine caches multiple credentials. |
| HTTP **401** | Authentication failed: wrong, expired, or revoked token, or sent incorrectly. | Verify Atlassian email for Basic REST, Bitbucket username for Git, token validity, and credential cache. |
| HTTP **403** | Identity recognized, but action denied; possibly missing scope or permission. | Compare endpoint requirements against scopes; check the token owner's permissions on the repository. |
| HTTP **404** on a private repository | Wrong workspace/repository slug, or resource hidden due to missing access. | Verify URL in browser, access permissions, and repository name. |
| Git reports `remote: Invalid username or password` | Wrong Git username, stale cached credential, revoked/expired token, or missing scope. | Check case-sensitive Bitbucket username, scoped token, and local credential manager. |
| Can read repo, but push fails | Token lacks Write scope, account lacks Write permission, or branch is protected. | Check both `read:repository:bitbucket` + `write:repository:bitbucket`, repo permissions, and branch restrictions. |

**Do not react by granting every scope.** Identify authentication errors, account permission errors, and scope errors first. A token never elevates the inherent permissions of its owner.

## 7. Storage, Limits, and Token Lifecycle

### 7.1. Storing Tokens

- Use a password manager, credential manager, or CI/CD secret store. When using Bitbucket Pipelines, use variables marked as secured and avoid printing values to logs.
- Never place tokens in source code, committed `.env` files, shared scripts, screenshots, internal docs, or remote configs containing token-embedded URLs.
- Never send tokens to coworkers. A token is bound to **a single personal identity**; sharing prevents accurate attribution to the responsible individual.
- Separate tokens by purpose: a repository-reading token and a Pipelines-running token should have distinct names, scopes, and lifetimes.
- API tokens **cannot log into the web UI** at bitbucket.org, and their scopes cannot be viewed or edited after creation.

### 7.2. Expiration, Replacement, and Revocation

API tokens have an expiration date chosen at creation. Before expiration, schedule credential replacement for dependent scripts or applications. Since you cannot re-view a secret or modify scopes on an existing token, when requirements change:

1. Create a **new** token with minimal scopes and an appropriate lifetime.
2. Update the secret in the application/tool and re-test with a read-only operation.
3. Once the integration uses the new token, **Revoke** the old token.

To immediately revoke a token that is no longer needed or suspected of compromise: **Atlassian account → Security → Create and manage API tokens → select token → Revoke → confirm**. After revocation, tools using that token lose access immediately; review logs and regenerate secrets if needed.

If a token is exposed in Git history or CI logs, treat the secret as compromised: revoke it immediately, issue a new token with minimal scopes, update references, and remediate exposed copies per organization security procedures. Simply deleting the secret line in a newer source commit does not make the secret safe.

### 7.3. Comparing API Tokens and Legacy App Passwords

Atlassian stopped **creating new app passwords on 2025-09-09**; **existing app passwords were disabled on 2026-06-09**. Therefore, legacy tutorials instructing you to create an app password for Git HTTPS cloning or REST API calls no longer apply to current Bitbucket Cloud. Create a **scoped API token**, configure the protocol-specific username, and re-test authentication.

## 8. Guided Hands-On Scenario

**Context:** Your team develops `api-service` in workspace `nhom-san-pham`. You are tasked with writing a script that only reads repository metadata for release reporting; the tool does not need to push commits, create PRs, modify webhooks, manage runners, or trigger Pipelines.

**Design requirements:**

| Attribute | Decision |
| --- | --- |
| Purpose | Reporting repository metadata and commit history |
| Example name | `release-report-read-repository` |
| App | Bitbucket |
| Scope | `read:repository:bitbucket` |
| Lifetime | Per reporting cycle or org policy, within the supported 1–365 day range |
| Owning identity | Atlassian account granted Read access to the repo |
| Secret storage | Password manager / tool secret store |
| Verification | Read-only REST API GET repository or `git ls-remote` |

**Execution steps:**

1. Verify your work account can open the private repository in the Bitbucket UI.
2. Open Atlassian's API tokens management page and select **Create API token with scopes**.
3. Name it `release-report-read-repository`, select an expiration date, and select app **Bitbucket**.
4. Select only **Repositories → Read**, review the scope list, and create the token.
5. Save the token in a secret store; never include the real token in submissions or screenshots.
6. Use the REST API `GET /2.0/repositories/{workspace}/{repo_slug}` example from Section 6 to verify read access. Record the HTTP status and endpoint without recording the token string.
7. Confirm the script has no write requirements. If running pipelines or updating PRs is needed later, design a **separate token** with matching scopes rather than over-privileging the existing one.
8. Once the reporting cycle ends, revoke the token if no longer needed.

**Expected outcome:** The token works strictly for the read operation, has a clear name and expiration, and cannot be used for pushing, merging, or administration. You understand that the account must still hold repository access permissions.

### Self-Check Questions

1. Why can a token with `write:repository:bitbucket` still fail to push if the account only has Read permission?
2. Which scope does a Git HTTPS clone/fetch-only token need? Which scopes are added when pushing is needed?
3. Why is `read:repository:bitbucket` insufficient to guarantee reading all pull request endpoints?
4. Between Git HTTPS and Basic REST API, how does the username used with an API token differ?
5. If you lose a created token string, can you reopen it to view the secret or change its scopes?
6. When a token is leaked in pipeline logs, what action must be taken first?

## 9. Completion Checklist

- [ ] I can distinguish personal API tokens, repository/project/workspace access tokens, SSH keys, and OAuth.
- [ ] I clearly define purpose, resources, scopes, and lifetime before creating a token.
- [ ] I navigate to **Security → Create and manage API tokens** and choose **Create API token with scopes**.
- [ ] I select the **Bitbucket** app and verify scopes following least privilege.
- [ ] I understand Read/Write/Admin scopes can be independent and do not elevate the owning account's permissions.
- [ ] I store secrets securely and know a token is displayed only once.
- [ ] I know how to test via **read-only** Git HTTPS or REST API and distinguish the corresponding usernames.
- [ ] I know how to check 401/403/404 errors, credential caches, and branch restrictions.
- [ ] I know how to create replacement tokens, update apps, and revoke old/compromised tokens.

Once completed, you have a secure authentication baseline for interacting with Git repositories, PRs, and Bitbucket Pipelines in team collaboration workflows. Permissions for merge checks, webhooks, runners, and releases should only be granted once concrete requirements are established.

## Official References

- [Create an API token — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token/)
- [API token permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/)
- [Using API tokens — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/)
- [API tokens — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens/)
- [Revoke an API token — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-api-token/)
- [Manage API tokens for your Atlassian account — Atlassian Support](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/)
- [Revoke an App password — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/)
