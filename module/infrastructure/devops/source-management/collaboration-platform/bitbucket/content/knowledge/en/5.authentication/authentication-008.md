# Choosing Repository, Project, or Workspace Access Tokens

In Bitbucket Cloud, automated tasks such as testing pull requests (PRs), exporting commit reports, creating webhooks, or deploying software often need Git and REST API access without an interactive user login. Using a personal password or issuing one overly broad credential to every system magnifies the blast radius if that credential leaks. **Access tokens bound to a repository, project, or workspace** allow granting an application access tailored to its exact job scope.

This lesson belongs to the **Authentication** chapter of the **COLLABORATION_BITBUCKET** module. It focuses on selecting the right token within team collaboration workflows across workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, and runners—protecting code changes and team release pipelines.

> **Selection principle:** Use the **lowest token level that covers the required resources** and the **smallest scopes sufficient for the operation**. A token that reads one repository should not be created at the workspace level; a bot that only clones code does not need write, admin, or repository delete permissions.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **Bitbucket Cloud** repository, project, and workspace access tokens from **personal API tokens**, OAuth tokens, and SSH access keys.
2. Evaluate resource scope, operation permissions, plan tier limits, and blast radius if a token leaks.
3. Create a token at the right resource level, set a clear name/expiry, and select required scopes.
4. Use tokens with **Git over HTTPS** and the **Bitbucket Cloud REST API**, verifying permissions via low-risk operations.
5. Store, rotate, revoke, and investigate authentication incidents in CI/CD.
6. Select appropriate tokens for real-world scenarios involving Jenkins, Bitbucket Pipelines, webhooks, runners, or PR review bots.

## 2. What Is an Access Token in Bitbucket Cloud?

A **repository/project/workspace access token** is a credential bound to a **Bitbucket resource**, intended for applications or scripts rather than tied to an individual user's personal account. When creating a token, an administrator selects permissions (**scopes**) matching the operations the application needs to run. The token can authenticate REST API requests and Git-over-HTTPS operations within its granted scope.

Such tokens share key characteristics:

- Created for **a single repository**, **a single project**, or **a single workspace**; the token cannot access resources outside its containing level.
- Carries a fixed set of **scopes** chosen at creation; effective access is constrained simultaneously by resource level, scopes, and relevant service policies.
- Is not a Bitbucket web UI login session and does not replace a user's identity when signing in at `bitbucket.org`.
- Designed for **one purpose/application**; never share a single secret across unrelated jobs.
- Its secret value is shown **only upon creation or rotation** and cannot be retrieved again from the token list.
- Supports expiration dates; workspace administrators can enforce expiry requirements across tokens in the workspace and its projects/repositories.
- Can be **revoked** to stop functioning; when scopes need changing, a new token with the right permissions must be created.

**Distinguishing two permission layers:** the *token level* determines **which resources the token can reach**; the *token scopes* determine **what the token may do** with those resources. For instance, a workspace token with only repository read scope still has broad read visibility (many repositories), yet cannot push. Conversely, a repository token with write permission can write only to that specific repository and remains subject to Bitbucket's restrictions.

## 3. Comparison of the Three Token Levels

| Criterion | Repository Access Token | Project Access Token | Workspace Access Token |
| --- | --- | --- | --- |
| Bound to | One specific repository | One project | One workspace |
| Accessible repositories | Only that repository | Repositories belonging to that project | Repositories belonging to that workspace |
| Bitbucket Cloud plan | Does not require Premium like the other two levels per Atlassian docs | **Premium** | **Premium** |
| Administrator | User with appropriate repository admin permission | User with appropriate project admin permission | User with appropriate workspace admin permission |
| Typical use cases | CI cloning/testing a single app; single-repo PR bot | Building/releasing multiple repos in one project | Approved automation spanning multiple projects in one workspace |
| Blast radius if leaked | One repo within granted scopes | Multiple repos in the project within granted scopes | Multiple projects/repos in the workspace within granted scopes |
| When access outside boundary is needed | Create another token or adjust integration design | Create another token outside the project | Create a separate token for the other workspace |
| Recommendation | **Default first choice** when only one repo is needed | Use when a tool genuinely needs multiple repos in one project | Use only after proving multi-project scope is necessary |

Per Atlassian documentation, **each repository can have up to 25 repository access tokens, each project up to 25 project access tokens, and each workspace up to 25 workspace access tokens**. This limit applies **per resource and level**, not 25 tokens shared across an entire workspace; the cap cannot be increased under current guidance. Verify plan eligibility and feature availability before creation.

A workspace token cannot cross into another workspace. If a pipeline needs to read repos across **two workspaces**, design **separate credentials per workspace/resource** or another appropriate integration mechanism; never broaden a workspace token and assume cross-workspace access.

### Visualizing Permission Boundaries

~~~mermaid
flowchart TD
    W["Workspace: commerce"] --> PA["Project: CHECKOUT"]
    W --> PB["Project: PLATFORM"]
    PA --> R1["Repo: checkout-api"]
    PA --> R2["Repo: checkout-ui"]
    PB --> R3["Repo: infra-config"]
    T1["Repository token"] -. "R1 only" .-> R1
    T2["Project token"] -. "R1 and R2" .-> PA
    T3["Workspace token"] -. "R1, R2, R3" .-> W
~~~

If automation only needs to clone `checkout-api`, issue **repository Read**. If it must read both `checkout-api` and `checkout-ui`, consider **project Read** (Premium) after weighing it against two separate repository tokens. All illustrative names assume private repositories.

## 4. Token Selection Decision Process

### 4.1. Five Questions Before Issuing a Credential

1. **Which resources does the app need?** One repository, all repos in one project, or multiple projects in the same workspace?
2. **Which operations does the app need?** Only `git clone`/`fetch`, pushing branches, reading/writing PRs, managing webhooks, calling Pipelines APIs, or managing runners?
3. **Who/what uses the token?** One Jenkins job, a deploy service, a review bot, or a runner? Is it being shared across applications?
4. **Does the Cloud plan permit that level?** Project/workspace tokens require **Premium**; check creation rights and expiry policies.
5. **If leaked, what is the impact?** One repo read, multiple repos modified, altered branch restrictions, or admin actions? Can tokens be split?

### 4.2. Decision Tree

~~~mermaid
flowchart TD
    S["Identify required repos"] --> A{"Only one repository?"}
    A -->|Yes| R["Repository access token"]
    A -->|No| B{"Same project?"}
    B -->|Yes| P{"Have Premium and need shared token?"}
    P -->|Yes| PT["Project access token"]
    P -->|No| RT["Separate repository tokens"]
    B -->|No| C{"Same workspace?"}
    C -->|Yes| WP{"Have Premium and broad scope approved?"}
    WP -->|Yes| WT["Workspace access token"]
    WP -->|No| TP["Split tokens by project/repository"]
    C -->|No| MT["Split tokens per workspace or evaluate OAuth"]
~~~

**Do not default to an oversized token just to reduce secret count.** One token covering many repositories reduces admin effort, yet a single leak compromises that entire boundary. Conversely, too many tokens for one job complicate rotation. Choose based on **application responsibility boundaries** and secret-management capability.

| Task | Suggested Level | Starting Scopes |
| --- | --- | --- |
| Jenkins cloning only `checkout-api` | **Repository** | Repository Read |
| Bot reading PRs of `checkout-api` | **Repository** | Repository Read + Pull requests Read (per API) |
| Job syncing two repos in project RELEASE | **Project** (Premium) or 2 repo tokens | Repository Read/Write as actually required |
| Bot aggregating metadata across multiple projects | **Workspace** (Premium) | Specific read scopes |
| Tool operating across two workspaces | **Two properly scoped tokens** | Per workload |
| Engineer using Git daily on a personal workstation | **SSH key / Git Credential Manager with personal API token** | Per user permissions |

## 5. Selecting Scopes: Token Level Alone Is Not Enough

In Bitbucket Cloud, resource access tokens support scope groups such as **Repositories**, **Pull requests**, **Webhooks**, **Pipelines**, and **Runners**; the project level also includes **Projects**, while workspace level includes additional scopes listed by Atlassian. Actual authorization depends on the **API endpoint** and **resource level**.

| Task | Relevant Scopes | Do Not Grant by Default |
| --- | --- | --- |
| `git clone` / `git fetch` over HTTPS | Repository Read (`repository`) | Write, Admin, Delete |
| `git push` by a bot | Repository Read + Repository Write (`repository:write`) | Admin, Delete |
| Reading PRs/reviewers | Pull requests Read, optionally Repository Read | Pull requests Write |
| Creating/updating PRs via API | Pull requests Write and endpoint-related permissions | Repository Admin |
| Managing webhooks | Webhooks at the level required by the endpoint | Delete repository |
| Calling Pipelines/runner APIs | Pipelines/Runners at the required level | Unrelated elevated permissions |
| Reading/writing multiple repos in a project | Project token + Repository Read/Write | Workspace token if only one project |

**Two common pitfalls:**

- **Repository Read does not include Pull requests permissions.** If a bot can clone code yet `GET` PR returns `403`, inspect Pull requests scopes and endpoint requirements.
- **Repository Write does not equal Repository Admin.** Admin scope can manage permissions, branch restrictions, and webhooks; Delete permission carries major risk. Grant only when administrative automation genuinely requires it.

Examples `repository` and `repository:write` above apply to **resource access tokens**. **Personal API tokens** on Atlassian use a different scope scheme, such as `read:repository:bitbucket` and `write:repository:bitbucket`. Never copy scopes verbatim from one token type to the other.

Some endpoints require multiple scopes or restrict credential types; always check the **Scopes/Authentication** section in API docs before creating a new token or escalating privileges.

## 6. Comparison with API Tokens, OAuth, SSH, and App Passwords

| Mechanism | Bound To | Used For | Note |
| --- | --- | --- | --- |
| Repository/project/workspace **access token** | Bitbucket Cloud resource | Automation with fixed boundaries | Cannot log into UI; cannot exceed token level |
| **Personal API token** | Atlassian account | Scripts acting under a user's identity/permissions | Lifecycle tied to user account; avoid sharing for bots |
| **OAuth access token** | Application and consent flow | Integrations requiring user consent | Features OAuth flow, token expiry/refresh, and scopes |
| **Account SSH key** | User account | Everyday Git CLI | Permissions follow user; manage key lifecycle |
| Repository/project **SSH access key** | Key attached to a resource | Clone/fetch over SSH | Distinct from HTTPS tokens; write rights depend on access key type |
| **Legacy App password** | Bitbucket Cloud account | Previous-generation auth mechanism | **Retired in 2026**, replaced by API tokens |
| **Bitbucket Data Center** credentials | Self-managed server/instance | Internal instance Git/API | Never substitute Cloud tokens for Data Center tokens |

The three token levels discussed in this lesson are **Bitbucket Cloud resource access tokens**. Bitbucket Data Center has its own personal/HTTP access tokens and version-specific settings. Do not apply Cloud menu paths or scope formats directly to Data Center.

Per Atlassian's 2026 updates, Bitbucket Cloud **App passwords** were retired in favor of **API tokens**. Personal API tokens replace App passwords for user-bound integrations, whereas repository/project/workspace access tokens are **resource-bound** credentials better suited for long-lived automation without tying to an individual user.

## 7. Creating a Repository Access Token

Suppose the service **jenkins-checkout-tests** only needs to clone private repository `commerce/checkout-api` to run tests.

### Preparation

- Confirm the exact **workspace ID** and **repository slug** (both illustrative names).
- Jenkins needs **read** only—no pushing commits, editing PRs, or managing webhooks.
- Hold repository admin permission and token-creation rights per workspace policy.
- Define lifetime and owner, e.g., 90 days per internal rules.
- Prepare Jenkins's credential store or secret manager before clicking create.

### Steps

1. Open the repository on `bitbucket.org`.
2. Go to **More actions (…) → Settings** or **Repository settings** depending on the UI.
3. Under **Security**, select **Access tokens → Create access token**.
4. Name it `jenkins-checkout-tests-ro`, reflecting the app and access level.
5. Select an expiration date compliant with workspace expiry policy.
6. Grant only **Repository → Read**; do not select Write/Admin/Delete.
7. Click **Create**; copy the token value **once** into your secret store.
8. Record internal inventory: token name, boundary, scopes, owner, expiration date, consuming job (**never record the secret**).
9. Test Git/API access and confirm the token cannot read private repos outside its boundary.

If you discover missing permissions later, you cannot arbitrarily edit the old token's scope list. Create a new token with the right scopes and replace it via a new-issuance/rotation workflow.

## 8. Creating a Project Access Token

**Requirements:** Bitbucket Cloud **Premium**, project admin permission, and governance policies permitting token creation.

Example: project `CHECKOUT` contains three repos: `checkout-api`, `checkout-ui`, and `checkout-contract-tests`. An integration test job needs to clone all three:

1. Open **project CHECKOUT** in Bitbucket Cloud.
2. Go to **Project settings → Security → Access tokens** (or equivalent **More actions (…) → Settings**).
3. Click **Create access token** and name it `checkout-integration-tests-ro`.
4. Choose an expiry date and **Repository Read** or other read permissions needed by actual APIs.
5. Create the token, store the secret in CI, and verify all three repos clone successfully.
6. Attempt to read a private repo **outside the project** in a test environment: it must be denied.

**Trade-off:** A project token lets one job share a credential across multiple repos, but if leaked, every repo in that project accessible to the token is exposed. If only two repos are needed in a project packed with sensitive repos, two separate repository tokens may be safer.

## 9. Creating a Workspace Access Token

**Requirements:** Bitbucket Cloud **Premium** and appropriate workspace admin permissions. The token binds to **one workspace**, not every workspace under an Atlassian organization.

Example: bot `workspace-activity-report` needs to aggregate repository/PR metrics across multiple projects in workspace `commerce`:

1. Open the right Bitbucket Cloud workspace.
2. Go to **Settings → Workspace settings → Security → Access tokens**.
3. Select **Create access token** and name it `commerce-activity-report-ro`.
4. Pick an expiry date and grant only **repository/PR read** scopes (add others only if the API strictly requires them).
5. Create the token and save the secret in a secret manager.
6. Test reading data within scope; verify the bot cannot write or administer anything beyond requirements.
7. Verify the script does not assume the token works on other workspaces or grants arbitrary workspace admin actions.

A workspace token carries the **largest blast radius** among the three levels, requiring approval, expiry governance, and consumer audits. If two project tokens suffice, weigh the impact boundary if a token leaks.

## 10. Using Access Tokens with Git over HTTPS

**Never place secrets into Git URLs saved in `.git/config` or command history.** For interactive usage, use a URL without the token value and let Git prompt for the password or invoke an organization-approved credential helper.

~~~bash
# URL contains only the technical username, NEVER the token value
git clone https://x-token-auth@bitbucket.org/commerce/checkout-api.git

# When Git prompts for password, enter the access token at the credential prompt.
# Use a trusted credential helper per organization policy.
~~~

In this example:

- `x-token-auth` is the fixed technical username Atlassian documents for **resource access tokens** over Git HTTPS.
- `commerce/checkout-api.git` consists of workspace ID and repository slug, **not** project key.
- Git uses **HTTPS Basic authentication**, with the access token as the password; this is not Git over SSH.
- A successful clone proves **Read** permission, not push permission.

For an existing clone:

~~~bash
git remote set-url origin https://x-token-auth@bitbucket.org/commerce/checkout-api.git
git remote -v
git ls-remote --heads origin
git fetch origin
~~~

Atlassian provides examples with `x-token-auth:TOKEN_VALUE` URLs for automation, yet you should never save raw URLs like that into Git configs, docs, chat, logs, or recorded CLI commands. In non-interactive pipelines, use CI-supported **secret injection/credential helpers** and suppress process argument/log exposure.

### Git Read/Write Permissions

When only cloning/fetching, use **Repository Read**. If a bot must push, resource token guidance requires **Repository Read + Repository Write**. Never grant Admin just to push. **Branch restrictions and merge checks** remain enforced; having Git Write does not automatically allow pushing directly to `main`. Test pushes on an allowed test branch, never using `--force` just to "check permissions."

### Bot Email and Commit Author

Atlassian assigns a **bot email** formatted as `<id>@bots.bitbucket.org` for resource tokens. This address neither sends nor receives email and is not the token name. If a job generates commits, set Git identity to the bot email shown by the management UI:

~~~bash
# The address below is illustrative only, not a real bot address
git config user.name "CI Checkout Bot"
git config user.email "bot-id-from-bitbucket@bots.bitbucket.org"
~~~

**Git commit author metadata** is a local config setting; **push authentication** is performed by the credential. Never treat `user.email` as proof of successful authentication.

## 11. Using Access Tokens with the REST API

Resource access tokens can be placed in the **`Authorization: Bearer`** header to call the Bitbucket Cloud REST API. Example GET request reading metadata:

~~~bash
# BITBUCKET_ACCESS_TOKEN is injected from the CI secret manager.
# Disable shell tracing and never print secret variables.
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BITBUCKET_ACCESS_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/commerce/checkout-api"
~~~

In this example, `BITBUCKET_ACCESS_TOKEN` is a secret environment variable, **not** a real token embedded in documentation. Bearer headers apply to the REST API; Git over HTTPS normally uses username/password as in Section 10. Never store tokens in code, images, logs, or config files, and prevent leaks via shell tracing or process arguments. If your CI tool offers variable masking, enable it per policy.

Reading metadata is a low-risk check; **do not grant Write/Admin just to run GET calls**. Different API endpoints require different scopes; for example, reading PRs may require **Pull requests Read** while cloning only needs **Repository Read**. Check exact scopes on the REST API reference page.

Example endpoint to read PRs:

~~~text
GET https://api.bitbucket.org/2.0/repositories/commerce/checkout-api/pullrequests
~~~

If a script clones code yet PR API calls return `403`, inspect **Pull requests scopes** rather than immediately creating a workspace token or granting Admin.

**Personal API tokens** can also use Bearer auth, though they bind to an Atlassian account and carry different scopes. Whenever software asks for a "token," verify **which token type the software expects** before choosing a credential.

## 12. Relationship to Bitbucket Pipelines, Runners, and Webhooks

### Bitbucket Pipelines

When Pipelines run inside the same repository, jobs normally have built-in checkout credentials. **Do not create a new token just to check out the current repository** if built-in access already suffices. Tokens become useful when a job must:

- Clone a **different** private repository, perhaps in the same project or workspace.
- Call the REST API to read/write PRs, build statuses, or repo metadata.
- Trigger other automation where default checkout permissions fall short.

Use **secured repository/workspace/deployment variables** or a secret manager. Never commit tokens into `bitbucket-pipelines.yml`. Separate testing Read credentials from release Write credentials, and never expose Write credentials to jobs running untrusted PR code.

### Self-Hosted Runners

Runners execute jobs on corporate infrastructure while Bitbucket Cloud continues hosting repositories. Resource access tokens authorize **Git/API actions inside the job**, not runner registration itself. Secure the runner's filesystem, logs, process environment, and network; avoid exposing over-privileged credentials to every pipeline step or untrusted code.

### Webhooks and Review Bots

**Webhooks** are Bitbucket **pushing events outward** to an endpoint; bots typically need a separate credential when **calling back** into the REST API. A receiver simply ingesting push/PR events **does not necessarily need an access token** to read incoming HTTP webhooks. Bots fetching diffs or posting PR comments are what need matching scopes.

~~~mermaid
sequenceDiagram
    participant B as Bitbucket Cloud
    participant H as Webhook receiver
    participant A as Review bot
    B->>H: Event pullrequest:created
    H->>A: Request check
    A->>B: GET /pullrequests/... (Bearer token)
    B-->>A: PR data if authorized
    A->>B: POST comment if Write scope granted
~~~

Never give a single token permissions to create webhooks, write PRs, and delete repos when a bot only needs to read PRs. Separate responsibilities by API and issue narrowly scoped tokens.

## 13. Lifecycle Management: Create, Rotate, and Revoke

~~~mermaid
flowchart LR
    I["Request and approval"] --> C["Create token at lowest level"]
    C --> S["Store secret safely"]
    S --> T["Test permissions"]
    T --> M["Monitor expiry"]
    M --> R["Rotate / reissue"]
    R --> V["Test new job"]
    V --> X["Revoke old credential"]
~~~

### Creation

- Name by application and scope, e.g., `jenkins-checkout-ro`.
- Set expiry and owner. Atlassian lets workspace admins enforce a **maximum expiry period** across token levels; docs note a 365-day default and recommend at most one year.
- Copy the secret once into a secret store and enable masking; never paste secrets into tickets, chat, logs, or code.
- Maintain a **secret-free inventory**: token name, level, scopes, creation/expiry dates, owner, consuming job, and review schedule.

### Rotation

1. Inventory all jobs and secret references using the old token.
2. Open the corresponding **Access tokens** page, use the **Rotate** action menu, and pick a new expiry.
3. Copy the **new secret** into your secret manager and update all affected jobs.
4. Re-run Git/API smoke tests and representative pipelines/runners.
5. Confirm the old token is invalidated and clean up stale references.

Under Atlassian's updated rotation behavior: an unexpired token with **more than 30 minutes** remaining is shortened to roughly **30 minutes** after rotation; a token with 30 minutes or less retains its remaining lifetime; already-expired tokens do not revive. Cut over secrets within this practical window and prepare to handle failing jobs. **Rotation preserves existing scopes**; to change scopes, create a brand-new token.

### Revocation

If a token leaks, is no longer needed, or has been superseded:

1. Locate the token at the right repository/project/workspace level.
2. Choose **Revoke** on the corresponding **Access tokens** page.
3. Retry against a private resource: the old token can no longer access it, while any new token keeps working.
4. Remove the credential from CI/secret stores and update inventory.

When secret exposure is suspected, prioritize rotating/revoking per incident response procedures and inspect audit logs where available. Deleting a secret from a newer commit **does not remove it from Git history**; any token that appeared in Git must be treated as compromised.

## 14. Troubleshooting Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| REST API returns `401 Unauthorized` | Missing, expired/revoked token, or malformed header | Check secret injected into job, expiry, token type, Bearer header; never print value |
| REST API returns `403 Forbidden` | Missing scope or wrong token boundary | Check endpoint requirements and resource level; do not immediately grant Admin |
| Private repository returns `404` | Wrong workspace/slug or insufficient read permission | Copy URL from Clone button and check Repository Read |
| HTTPS Git authentication failed | Legacy password, wrong credential helper, or wrong token type | Use `x-token-auth` with resource tokens per docs |
| Clone works, push fails | Read-only token, different push URL, or branch restrictions | Check Write scope, `git remote -v`, and branch policies |
| Clone works, PR API fails with `403` | Repository Read does not include Pull requests Read | Create a token with sufficient scopes on the right repo |
| Pipeline suddenly fails | Token expired, rotated, or wrong secret | Check expiry, rotate/revoke status, and CI variables |
| Project/workspace token option missing | Not on Premium or lacking admin permissions | Check plan tier/permissions; consider repository tokens |
| Repo A token cannot read repo B in same project | Token is scoped to one repository | Use repo B's token or a project token if justified |
| Runner has credential yet does not run | Runner offline, wrong labels, or network issue | Check runner configuration independently of tokens |
| Webhook arrives, bot cannot read PR | Receiver works, API token lacks permission | Debug webhook reception and REST API calls separately |

**Never "fix" errors by making repos public, printing secrets to logs, disabling branch restrictions, or granting workspace Admin.** Diagnose boundaries and scopes before changing permissions.

## 15. Comprehensive Scenario

An e-commerce team runs workspace `commerce` structured as:

~~~text
Workspace commerce
├── Project CHECKOUT
│   ├── checkout-api
│   └── checkout-ui
└── Project PLATFORM
    └── infra-config

Automation:
1. jenkins-checkout: clone checkout-api and run unit tests
2. integration-checkout: clone checkout-api and checkout-ui
3. quality-report: read PRs across multiple projects in the workspace
4. infra-deployer: push release branches to infra-config
5. vendor-audit: read checkout-api for two weeks
~~~

Suppose the workspace uses **Bitbucket Cloud Premium**, all repositories are private, and blast radius upon token exposure must be minimized:

| Automation | Recommended Token | Scope / Lifecycle |
| --- | --- | --- |
| `jenkins-checkout` | Repository token for `checkout-api` | Repository Read, stored in Jenkins |
| `integration-checkout` | Project token for `CHECKOUT` or 2 repository tokens | Read; two separate tokens if tighter isolation is desired |
| `quality-report` | Workspace token for `commerce` | Repository/Pull requests Read, no Write |
| `infra-deployer` | Repository token for `infra-config` | Repository Read + Write, keeping branch protections |
| `vendor-audit` | Repository token for `checkout-api` | Read, short lifetime (e.g., 14 days), revoke once complete |

Using **a single Write workspace token** for all five services would allow an issue in one test job to compromise many repositories. Splitting tokens by function enables revoking/rotating one integration without breaking other systems.

### Permission Testing

1. Token `jenkins-checkout` runs `git ls-remote` against `checkout-api`: **succeeds**.
2. Same token tries to read private repository `infra-config`: **rejected**.
3. Token `infra-deployer` tries to read `checkout-api`: **rejected** unless granted elsewhere.
4. Bot `quality-report` calls GET PR per endpoint/scope: **succeeds**.
5. When the audit finishes, **revoke** token `vendor-audit` and confirm the old token can no longer access private content.

Record only non-secret token names, boundaries, results, and timestamps in verification logs; never record secret values.

## 16. Self-Check Questions and Answers

1. A script only reads `orders-api`. **Which token type should be chosen?** Repository token with Repository Read scope.
2. A bot must read the entire `ORDERS` project, and the workspace has Premium. **Which level fits?** Project token—narrower than workspace; multiple repo tokens can also isolate risk further.
3. Jenkins needs to push a feature branch. **Is Repository Read enough?** No; it needs Read + Write, without needing Admin. Respect branch restrictions.
4. A bot clones successfully, yet the PR API returns `403`. **What should be checked?** Pull requests scope, endpoint requirements, and token boundary.
5. Can a single workspace token access two different workspaces? **No**, separate credentials or another integration approach must be used.
6. A new token works, yet the old token is still active. **What should be done?** Verify consumers of the new token, revoke the old token, clean up references and inventory.
7. How do resource access tokens differ from personal API tokens? **Resource tokens bind to resources; personal API tokens bind to user accounts**, with distinct governance and scopes.
8. Does having a self-hosted runner automatically grant access to every repository? **No**; a runner is merely where jobs execute—credentials and scopes determine Git/API access.

## 17. Operational Checklist

- [ ] Identify the **exact repo/project/workspace** and applications needing access.
- [ ] Pick the **smallest** level; verify Premium when choosing project/workspace tokens.
- [ ] Check scopes for Git and each PR/webhook/Pipelines/runner endpoint.
- [ ] Never grant Write/Admin/Delete when only Read is needed.
- [ ] Name tokens by application, assign owner and expiry.
- [ ] Check existing token counts against limits and workspace expiry policies.
- [ ] Store secrets in a secret manager; never put tokens in remote URLs, Git, or logs.
- [ ] Test intended operations and verify a private out-of-scope resource is denied in a test environment.
- [ ] Check branch restrictions and merge checks whenever a bot has push rights.
- [ ] Schedule rotation/revocation and maintain a compromised-credential playbook.
- [ ] Maintain a secret-free inventory.

## 18. Summary and References

**Repository tokens** are best when an application needs a single repo. **Project tokens** fit multiple repos within the same project, and **workspace tokens** fit workflows spanning multiple projects in one workspace; the latter two are **Bitbucket Cloud Premium** features. Every level requires exact scopes, secure secret storage, appropriate expiry, and rotation/revocation processes.

Atlassian docs to consult during practice:

1. [Access tokens – Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/) — boundaries, 25-token limit per resource, and Premium requirements.
2. [Access tokens for a repository](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-tokens/) and [Create a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-access-token/).
3. [Access tokens for a project](https://support.atlassian.com/bitbucket-cloud/docs/project-access-tokens/) and [Create a project access token](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project-access-token/).
4. [Access tokens for a workspace](https://support.atlassian.com/bitbucket-cloud/docs/workspace-access-tokens/) and [Create a workspace access token](https://support.atlassian.com/bitbucket-cloud/docs/create-a-workspace-access-token/).
5. [Repository token permissions](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions/), [Project token permissions](https://support.atlassian.com/bitbucket-cloud/docs/project-access-token-permissions/), and [Workspace token permissions](https://support.atlassian.com/bitbucket-cloud/docs/workspace-access-token-permissions/).
6. [Using access tokens for a repository](https://support.atlassian.com/bitbucket-cloud/docs/using-access-tokens/), [project](https://support.atlassian.com/bitbucket-cloud/docs/using-project-access-tokens/), and [workspace](https://support.atlassian.com/bitbucket-cloud/docs/using-workspace-access-tokens/).
7. [Require access token expiry](https://support.atlassian.com/bitbucket-cloud/docs/require-access-token-expiry/) and [Rotate a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/).
8. [Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/) — distinguishing from personal API tokens.
9. [Bitbucket Cloud REST API](https://developer.atlassian.com/cloud/bitbucket/rest/intro/) — endpoint permission scopes.
10. [Atlassian Community – App password deprecation update, 2026](https://community.atlassian.com/forums/discussion/3237429/deprecation-notice-bitbucket-cloud-app-password-brownout-schedule-and-next-steps).

*Time note:* Information was cross-checked against Atlassian documentation in **December 2026**. UIs, plan tiers, scopes, and token lifetime rules may change; before applying to production, verify live product docs and your organization's security policies.
