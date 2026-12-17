# Migrating Legacy Integrations from App Passwords to API Tokens in Bitbucket Cloud

Older Bitbucket Cloud integrations may still use **app passwords** to authenticate Git over HTTPS, call the REST API, sync source code, or run CI/CD tasks. Atlassian has replaced app passwords with **scoped API tokens**. Therefore, when a previously working system starts failing authentication, you must inventory where legacy credentials are used, create new tokens with appropriate scopes, and update each integration.

This lesson belongs to the **Authentication** chapter of the **COLLABORATION_BITBUCKET** module. It is an essential skill when collaborating across workspaces, Git repositories, branches, and pull requests while operating code reviews, merge checks, Bitbucket Pipelines, runners, webhooks, and team release workflows.

> **Timeline context (December 2026):** Atlassian stopped allowing new app password creation on **2025-09-09**. Per the transition schedule updated on 2026-06-03, planned brownouts ran **2026-06-09–2026-07-27**, and app passwords reached end of life on **2026-07-28**. Some older support pages still mention the 2026-06-09 disablement milestone; when checking execution dates, rely on [Atlassian's updated brownout and end-of-life notice](https://community.atlassian.com/forums/discussion/3237429/deprecation-notice-bitbucket-cloud-app-password-brownout-schedule-and-next-steps). As of this lesson, **do not continue relying on app passwords**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Locate integration points still using app passwords without exposing secret values.
- Distinguish **app passwords**, **personal API tokens**, **repository/project/workspace access tokens**, SSH keys, and OAuth.
- Create API tokens with appropriate scopes and lifetimes, understanding that scopes **do not grant extra repository permissions**.
- Properly migrate **Git HTTPS**, **REST API**, **Sourcetree**, scripts, and CI/CD setups.
- Execute a **test → switch credential → verify → revoke legacy credential** workflow with auditability and rollback planning.
- Diagnose `401`, `403`, Git errors, and expired tokens after migration.

## 2. Why Migrate?

An **app password** used to be a per-account credential in Bitbucket Cloud shared across many apps and scripts. The replacement API token is also user-bound, yet created through the Atlassian account, selecting **Bitbucket** as the app, declaring **scopes**, an expiration date, and (where supported) restricting to a specific workspace.

| Attribute | App Password (Legacy) | Scoped API Token (Replacement) |
| --- | --- | --- |
| Status | End of life; cannot be used for new integrations. | Current mechanism for Git HTTPS and the Bitbucket Cloud REST API. |
| Where created/managed | Bitbucket Personal settings → App passwords (legacy). | Atlassian Account → Security → Create and manage API tokens. |
| Permission model | Legacy app password permissions. | Scopes like `read:repository:bitbucket`, `write:pullrequest:bitbucket`… |
| Lifetime | Legacy mechanism. | Select an expiration date at creation; requires a renewal/replacement schedule. |
| Identity | Bound to a user. | Bound to the creator's Atlassian account; effective access remains bounded by account permissions. |
| Can value be viewed again? | Do not expect to retrieve old secrets. | New tokens **display only once** upon creation; cannot be re-read or have scopes edited afterward. |
| Web UI login? | No. | **No.** API tokens do not replace password/SSO when signing into the Bitbucket UI. |

**Simply swapping one secret string is not enough.** With API tokens, declaring the username differs between **Git HTTPS** and **REST API** calls; scopes also separate read/write access across repositories, pull requests, pipelines, and webhooks.

## 3. Identifying the Right Credential Type Before Migrating

| Need | Suitable Option | Notes |
| --- | --- | --- |
| Git HTTPS on developer workstations | Git Credential Manager or dedicated API token | SSH can also replace HTTPS if permitted; app passwords are no longer an option. |
| Script calling Bitbucket REST API under a user identity | Scoped API token, or OAuth if app design fits | API tokens are bounded by the owning account's permissions. |
| Sourcetree / third-party tools supporting API tokens | Upgrade version and enter API token | May require changing the username field to your **Atlassian email** inside the app. |
| External CI/CD cloning or pushing Git | Tool-supported credential stored in secret store | Separate Read and Write permissions; never hardcode tokens in source. |
| Automated app interacting with one repository/project/workspace | Consider **resource-bound access tokens** | This token type **differs** from user-bound API tokens; permissions, syntax, and plan requirements differ. |
| Integration needing consent on behalf of multiple users | **OAuth** if supported by solution | Atlassian recommends OAuth for apps/integrations where feasible; avoid sharing personal API tokens. |
| Git over SSH already working | Continue using SSH keys per policy | Migrating away from app passwords does not require moving SSH keys to API tokens. |

Never take one employee's personal API token and place it into every runner or webhook. Analyze each workload and pick a sustainable identity model, especially for when staff change roles or leave the organization.

## 4. End-to-End Safe Migration Workflow

```mermaid
flowchart TD
    A["Inventory where app passwords are used"] --> B["Group by Git / REST / apps / CI"]
    B --> C["Identify owners and required permissions"]
    C --> D["Create scoped API tokens with expiry"]
    D --> E["Store in secret vault / credential helper"]
    E --> F["Test connectivity and real operations"]
    F --> G{"Meets test criteria?"}
    G -->|"Not yet"| H["Check username, scopes, permissions, and tool"]
    H --> F
    G -->|"Pass"| I["Cut over production config"]
    I --> J["Monitor runs, verify safe logs"]
    J --> K["Revoke old credential and update docs"]
```

### Step 1 — Inventory Every Place Using an App Password

Create a **metadata** tracking table without recording real tokens or app passwords:

| Hypothetical Integration | Legacy Form | Purpose | Secret Storage | Owner |
| --- | --- | --- | --- | --- |
| Developer workstation | HTTPS + app password | Fetch/push `portal-api` | Credential Manager | An |
| PR inspection script | REST + Basic Auth | Read PRs, post comments | Job secret store | Binh |
| Jenkins code sync | HTTPS + app password | Clone private repository | Jenkins Credentials | DevOps team |
| Sourcetree | App password saved in account | Clone/push/pull | App credential store | Chi |
| Pipeline controller tool | REST + Basic Auth | Trigger and check build status | Service secret vault | Release team |

Inspect **configurations** without opening or exporting secret contents unnecessarily. Commonly overlooked spots: Git credential helpers, Jenkins credentials, GitHub Actions/GitLab CI variables, Bitbucket Pipelines variables, self-hosted runners, Docker/Kubernetes secrets, cron schedules, review/mirroring tools, internal runbooks, and integrated apps.

Classify each entry by answering: Does it call Git or the REST API? Does it need read or write? Repository, PR, or pipeline permissions? Does it run as a personal identity or a service? Should it use OAuth or a resource-bound access token?

### Step 2 — Map Legacy Permissions to New Scopes

Do not migrate permissions assuming `write` automatically includes `read`. With API tokens, many scopes are **independent**; for instance, `write:repository:bitbucket` does not implicitly add `read:repository:bitbucket`.

| Task to Perform | Typical API Token Scopes Needed | Key Caveats |
| --- | --- | --- |
| Clone/fetch/pull private repository over Git HTTPS | `read:repository:bitbucket` | Account must still hold repository Read permission. |
| Push over Git HTTPS | `read:repository:bitbucket`, `write:repository:bitbucket` | Branch restrictions may block pushes to protected branches. |
| Read repository metadata or contents via REST | `read:repository:bitbucket` | Specific endpoints may require extra scopes. |
| Read/list pull requests via REST | `read:pullrequest:bitbucket` | PR permissions differ from repository permissions. |
| Create, update, approve, or merge pull requests via REST | `write:pullrequest:bitbucket` plus endpoint-specific scopes | `write:pullrequest` does not imply `read:repository`; merge checks still apply. |
| View Bitbucket Pipelines info | `read:pipeline:bitbucket` | Does not implicitly grant permission to run pipelines. |
| Trigger/stop pipelines via REST | `write:pipeline:bitbucket` plus required permissions | Check endpoint scopes, repository permissions, and policies. |
| Manage pipeline variables | `admin:pipeline:bitbucket` if supported by endpoint | Sensitive privilege; grant only when genuinely needed. |
| Read webhooks / create, update webhooks | `read:webhook:bitbucket` / `write:webhook:bitbucket` | Some webhook APIs require additional related scopes. |

For example, a script that **only reads pull requests** normally does not need `admin:repository:bitbucket` or `write:pipeline:bitbucket`. Open **each REST endpoint's documentation** to determine its exact scope set; the table above is a starting point and does not replace endpoint specs.

### Step 3 — Create New Scoped API Tokens

In Bitbucket Cloud:

1. Click your account avatar → Atlassian **Account settings**.
2. Select **Security → Create and manage API tokens**.
3. Click **Create API token with scopes** (do not use unscoped tokens for Bitbucket Git/API).
4. Name it by purpose, e.g., `jenkins-portal-api-read` or `pr-bot-review`, and pick an **expiration date** for rotation.
5. Choose **Bitbucket** as the application and select the identified scopes. If the UI supports workspace restriction, apply an appropriate restriction.
6. Review, click **Create token**, and **save the token value once** into an appropriate secret store. Once closed, the token cannot be viewed again.

**An API token cannot have its scopes edited or its value recovered after creation.** If a scope is missing, create a replacement token following the test/cutover flow and revoke the unused one. Never solve every failure by issuing broad Admin-scoped tokens.

### Step 4 — Prepare Credential Storage

- Local Git: prefer Git Credential Manager or a credential helper backed by a secure store.
- Jenkins/GitHub Actions/Bitbucket Pipelines: use the platform's **Secrets/Credentials/secured variables** features; restrict who can view or modify secrets.
- Kubernetes/containers/runners: use existing secret stores, restrict access, and never print secrets to logs.
- Never commit tokens into `bitbucket-pipelines.yml`, `config.js`, real `.env` files, Dockerfiles, or scripts. Never hardcode tokens into persistent Git remotes.
- Each application should have its own credential with minimum needed scopes to simplify revocation and blast-radius tracking if leaked.

### Step 5 — Test Before Cutting Over Production

Define pass criteria per integration: Git must clone/fetch and push to allowed branches; REST scripts must return expected data; CI jobs must execute build/check steps without leaking credentials. Record **outcome**, **timestamp**, **integration**, and **HTTP status** where helpful, without recording secrets.

### Step 6 — Switch Configurations and Revoke

In each integration, swap the legacy credential for the tested token. Monitor the next run and scheduled jobs. Once certain nothing depends on the app password, mark the inventory entry as migrated and revoke any legacy credential still listed in management UIs.

Because app passwords have reached end of life, **never treat an app password as a rollback option**. If a new token fails, recover using a valid tested replacement token, fix scopes/permissions, or move to a supported authentication method. If a third-party product cannot migrate because it is too old, upgrade the product or replace the integration approach.

## 5. Case A — Migrating Git HTTPS on Developer Workstations

### Understanding the Right Username with API Tokens

Git HTTPS with an API token accepts your case-sensitive **Bitbucket username** or a static username such as `x-bitbucket-api-token-auth`. When Git prompts for **Password**, enter the **API token**, not your Atlassian password.

The example below uses a hypothetical repository with no real credentials:

```bash
# Check current Git remote URL
git remote -v

# Set HTTPS remote without embedding any token value
git remote set-url origin \
  https://x-bitbucket-api-token-auth@bitbucket.org/acme-engineering/portal-api.git

# Test remote read access; Git may prompt for the API token at the password prompt
git ls-remote origin
```

When testing push, use a team-permitted test branch and ensure the token has **both read + write repository scopes** and the account has Write permission.

**Never place** `https://username:TOKEN@bitbucket.org/...` in commands, `.git/config`, or docs. Token-embedded URLs can persist in shell history, `git remote -v`, runner logs, or config copies. If a credential helper caches a legacy app password, delete **only the Bitbucket credential entry** in your OS secure store and enter the new token. Do not wipe all user credentials.

If Git already uses an **SSH URL** and SSH keys work normally, there is no app password on that channel to replace. Still check whether other tools separately use Git HTTPS or the REST API.

## 6. Case B — Migrating REST API Scripts

Unlike Git HTTPS, the **Bitbucket Cloud REST API uses your Atlassian account email for HTTP Basic authentication with an API token**; do not use your Bitbucket username, token label, or an email belonging to a different account. Aside from Basic, API tokens can also be sent via a **Bearer** header.

### Testing Basic Auth Without Printing the Token

The example below uses a terminal with `curl` (Bash/Git Bash) and a hypothetical URL:

```bash
# Only the email appears in the command; curl prompts for the token at the password prompt
curl --fail-with-body --request GET \
  --user 'bot-owner@example.com' \
  --header 'Accept: application/json' \
  'https://api.bitbucket.org/2.0/repositories/acme-engineering/portal-api'
```

Replace `bot-owner@example.com` with the **Atlassian email of the account that created the token**. Enter the API token value when `curl` prompts for a password; `read:repository:bitbucket` and repository access must be valid.

Note: `curl --fail-with-body` requires a `curl` version supporting this flag; older versions can use `--fail`. In **Windows PowerShell 5.1**, `curl` may alias `Invoke-WebRequest`; use `curl.exe` or Git Bash for the sample commands.

### Using Bearer in Automated Jobs

For automated jobs, let the platform inject the API token into a secret variable `BITBUCKET_API_TOKEN`; Bash/Git Bash example:

```bash
# BITBUCKET_API_TOKEN is supplied by the secret store; never hardcode a real value in scripts
curl --fail-with-body --request GET \
  --header "Authorization: Bearer $BITBUCKET_API_TOKEN" \
  --header 'Accept: application/json' \
  'https://api.bitbucket.org/2.0/repositories/acme-engineering/portal-api'
```

Never enable `set -x` or debug logging that prints HTTP headers in jobs handling tokens. Environment variables do not automatically guarantee secrecy if other jobs, processes, or system users can inspect them; pair them with execution-environment secret governance.

Different REST API endpoints require different scopes. For example, PR-reading tools must check `read:pullrequest:bitbucket` and endpoint-specific permissions; pipeline-control tools may need `write:pipeline:bitbucket`. **Never assume** a token used for `git clone` suffices for every REST API.

## 7. Case C — Sourcetree and Third-Party Applications

Atlassian documents migrating app passwords in Sourcetree by creating an API token and updating the account inside the app:

1. Upgrade Sourcetree to a version supporting API tokens. Per Atlassian docs, at least **4.2.14 on macOS** or **3.4.24 on Windows**, and preferably the latest supported release.
2. Create an API token with the scopes the app needs. For browsing accounts/workspaces, cloning, pushing, and pulling, you may need `read:user:bitbucket`, `read:workspace:bitbucket`, `read:repository:bitbucket`, and `write:repository:bitbucket`; PR scopes depend on usage.
3. Windows: **Tools → Options → Authentication**; macOS: **Sourcetree → Preferences/Settings → Accounts**.
4. Select host **Bitbucket** and auth type **API Token**; enter your **Atlassian email** in User Email and the new token in API Token.
5. Save and verify listing repositories, cloning/fetching, and pushing within permitted bounds.

For third-party apps using Basic Auth, Atlassian's general guidance is to replace the **old username with your Atlassian email**, and replace the **app password with the new API token**. However, check that specific app's documentation/version: Git CLI interfaces and API/integration interfaces may expect different usernames, and outdated tools may not accept API tokens until upgraded.

**Another example:** Renovate bot integrating with Bitbucket can receive tokens via tool-supported secrets/environment variables. Never place raw tokens into a committed `config.js`. Check required variable names, scopes, and auth flows for the exact Renovate version in use.

## 8. Case D — CI/CD, Runners, and Release Integrations

### Replacing Secrets at Each Integration Point

A pipeline often has more than one authentication point: jobs may clone other repos, post commit statuses, auto-create PRs, trigger Bitbucket Pipelines, or read artifacts. Inventory **every command and endpoint**, then assign appropriate tokens/scopes.

Example cutover flow in an external CI system:

1. In the system's secret vault, create a new secret entry such as `BITBUCKET_API_TOKEN` (marked secret) holding the tested API token.
2. Update Git/API client configuration to consume this entry via supported protocols while keeping URLs and logs secret-free.
3. Run a test job verifying repository reads, PR actions, or pipeline triggers in an authorized environment.
4. Roll the new configuration into the main workflow; monitor scheduled runs and critical release branches.
5. Retire the legacy app password entry; revoke unneeded tokens/credentials and track expiration dates in operations.

Bitbucket Pipelines provides platform-managed authentication/identities for certain built-in job operations. **Do not add an extra API token if built-in features already cover the task**; use API tokens or access tokens only when jobs act outside built-in credential boundaries.

### User-Bound API Tokens vs. Resource-Bound Access Tokens

| Type | Bound To | Best Suited When |
| --- | --- | --- |
| **API token** | Personal/integration-owner Atlassian account | Scripts requiring actions under a user identity and scopes. |
| **Repository access token** | Single repository | Service job needing access to only one repository. |
| **Project access token** | Single project | Integration operating within an approved project scope. |
| **Workspace access token** | Single workspace | Integration permitted to operate at workspace scope per product/plan capabilities. |

Resource-bound access tokens are a **separate mechanism**; you cannot assume identical creation paths, username syntax, scopes, or plan rules as account API tokens. When a job only needs Git read access, consider a **read-only** SSH repository access key if aligned with policy and product capabilities.

### Do Webhooks and Runners Need API Tokens?

- **Outbound webhooks** are HTTP notifications pushed from Bitbucket to your endpoint. Webhook verification secrets, where supported/configured, address **verifying incoming events**; they are not app passwords for Git login. An API token is needed only if a component calls the REST API to **read, create, or modify Bitbucket webhooks/objects**.
- **Runners** are agents executing build steps. Runners have their own registration/authentication mechanism; when commands **inside a runner** invoke Git or the REST API using a legacy app password, only those command credentials need migrating. Do not blindly replace runner registration credentials with an API token.

## 9. Troubleshooting After Migration

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Git HTTPS `401`, "Invalid username or password" | Old/wrong token, credential helper caching app password, mistyped Bitbucket username. | Check remote, Git username or `x-bitbucket-api-token-auth`, token expiry, and credential vault. |
| REST API `401 Unauthorized` | Using Bitbucket username instead of Atlassian email for Basic; wrong/expired token; auth config bug. | Check **Atlassian email + token** or Bearer; never use account password. |
| REST `403 Forbidden` | Missing scopes or account lacks permission. | Compare endpoint scopes, repository/project permissions, and target action. |
| `git clone` works, `git push` fails | Granted only `read:repository:bitbucket` without `write:repository:bitbucket`, missing Write permission, or branch restriction. | Check token and branch permissions; test on a permitted feature branch. |
| API reads repo but cannot read PRs | Repo read scope does not cover PR read scope. | Issue a new token adding `read:pullrequest:bitbucket` where endpoint requires it. |
| Sourcetree fails to connect after token swap | Outdated version, cached old credential, wrong User Email/Auth Type. | Upgrade app, choose API Token, enter Atlassian email, refresh credential. |
| CI job fails after running smoothly for a while | Token expired or revoked, owner permissions changed, or secret not updated in job. | Check expiration date, token notices, permissions, and secret path. |
| Automated job still sends app password and stops completely | App passwords have reached end of life. | Locate remaining configs and replace with supported API token/access token/OAuth. |

Distinguish clearly: **`401`** usually points to failed authentication; **`403`** usually points to authorization or policy denial. Actual status codes depend on the endpoint and Bitbucket's handling, so always read the full response rather than concluding solely from the status code.

### Scenario: New Token Reads the Repository but Cannot Trigger Pipelines

A token holding only `read:repository:bitbucket` can read code, yet does not automatically gain rights to control Bitbucket Pipelines. Check:

1. Are the **endpoint** and HTTP method for triggering the pipeline correct?
2. Were `write:pipeline:bitbucket` and any other endpoint-required scopes granted?
3. Does the token's owning account hold actual permissions on the repository and pipeline?
4. Do branch, environment, and deployment policies permit the action?
5. If scopes are missing, create a replacement token with the right scopes and update the secret rather than trying to edit the old token.

## 10. Recommended Safe Operations After Migration

**One token per purpose:** e.g., `read-repo-mirror`, `pr-commenter`, `pipeline-trigger`; avoid sharing one token across unrelated systems.

**Lifecycle governance:** record owner metadata, boundaries, consuming systems, creation/expiry dates, rotation plan, and permission approvers. Never store **the token value** in the inventory table.

**Rotation:** create a new token, place it in the secret store, verify it, cut over configs, monitor, and revoke the old token. Failure recovery plans must rely on issuing/switching to a new valid token, never on rolling back to an app password.

**Revoke immediately upon suspected leak:** deleting the token from a file is not enough. Revoke the token in Atlassian Account, inspect related logs and permissions, and purge copies from insecure stores. If a token was ever committed, investigate Git history and execute secret incident procedures.

**Layered permissions:** scopes are only one layer. Repository permissions, branch restrictions, merge checks, CI/CD rules, and workspace limits must still be checked independently.

## 11. Hands-On Exercise: Team Migration Plan

**Hypothetical scenario:** Workspace `acme-engineering` contains private repository `portal-api`. The team finds three places previously using app passwords: one developer's Git setup, a REST script reading pull requests, and a Jenkins job cloning code. Use only authorized learning environments/accounts; never publish credentials.

### Task 1 — Design the Migration Matrix

Fill out the table before making changes:

| System | Activity | Recommended Credential | Scopes | Success Criteria |
| --- | --- | --- | --- | --- |
| Git HTTPS | Fetch and push feature branch | API token or GCM | Repository Read + Write | `git ls-remote` and push to allowed branch succeed. |
| REST Script | Read PR list | API token / suitable OAuth | PR Read plus endpoint-required scopes | API returns expected PR list/metadata. |
| Jenkins | Clone private repository | Minimal API token or matching access key/token | Repository Read | Job code checkout succeeds. |

### Task 2 — Safe REST Migration Simulation

1. With valid permissions, create an API token named `practice-pr-reader` with minimal scopes and a suitable expiration date.
2. Save the token in your practice environment's secret manager without putting it into code or screenshots.
3. Configure a REST client using **Atlassian email + API token** or Bearer where supported; test an authorized PR-read endpoint.
4. Record the HTTP status and test result without recording headers containing the token.
5. Verify whether read-only repository/PR tokens suffice; never add Admin permissions unless required.
6. After the exercise, revoke the token if it is no longer needed.

### Task 3 — Answer the Questions

1. Why can replacing an app password string directly with an API token still fail on the REST API?
2. Which **username** values do Git HTTPS and REST Basic use when authenticating with an API token?
3. Is a token with `write:repository:bitbucket` enough to clone and push?
4. Why might a job working today fail a few months later even with no code changes?
5. When a Jenkins job only needs to clone a repository, why should you not grant `admin:repository:bitbucket`?
6. Is an app password still a viable rollback option after 2026-07-28?

**Hints:** (1) different username, scopes, permission boundaries, and app support; (2) Git: Bitbucket username or static username, REST Basic: Atlassian email; (3) no, also need Read and repository permissions; (4) token expired/revoked or permissions changed; (5) exceeds required privilege; (6) no.

## 12. Atlassian Documentation for Reference

- [Deprecation notice: Bitbucket Cloud app password brownout schedule and next steps](https://community.atlassian.com/forums/discussion/3237429/deprecation-notice-bitbucket-cloud-app-password-brownout-schedule-and-next-steps) — brownout schedule 2026-06-09–2026-07-27 and end of life 2026-07-28.
- [API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens) — characteristics, limits, and user-bound token mechanism.
- [Create an API token](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token) — creation steps and choosing scopes.
- [Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/) — usage with Git HTTPS and the Bitbucket Cloud REST API.
- [API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/) — repository, pull request, pipelines, webhook permissions, and scopes.
- [Add an API token to Sourcetree or another application](https://support.atlassian.com/bitbucket-cloud/docs/add-an-api-token-to-sourcetree-or-another-application/) — supported versions, email, and app authentication setup.
- [Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/) — distinguishing resource-bound tokens from personal API tokens.
- [Bitbucket Cloud REST APIs](https://developer.atlassian.com/cloud/bitbucket/rest/) — checking exact scopes per endpoint.

## Conclusion

Migrating from **app passwords to API tokens** is an **authentication, authorization, and credential-operations** change, not merely a password string swap. Inventory legacy integrations, distinguish Git HTTPS from REST/API clients, choose minimal scopes, store tokens in secret vaults, test real actions, cut over credential consumers one by one, and govern the lifecycle of the new tokens. Applied properly, teams continue collaborating safely across repositories, pull requests, Pipelines, webhooks, and release workflows on Bitbucket Cloud.
