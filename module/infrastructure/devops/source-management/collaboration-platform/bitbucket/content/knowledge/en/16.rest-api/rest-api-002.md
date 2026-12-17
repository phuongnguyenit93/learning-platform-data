# Choosing Authentication Methods and Permission Scopes per Endpoint

An internal tool needs to read the list of pull requests (PRs) in Bitbucket; another bot needs to create PRs; a CI system needs to inspect Pipelines results and occasionally trigger a pipeline. All three call the **Bitbucket REST API**, yet they **must not share a single credential with workspace-wide admin permissions**. The right approach starts from the **target endpoint**, checks the **scope family for the authentication mechanism**, and grants the exact **identity and resource boundary** required.

This lesson belongs to the **REST API** chapter of the **COLLABORATION_BITBUCKET** module: organizing collaboration across workspaces, Git repositories, permissions, branches, pull requests, code review, merge checks, Bitbucket Pipelines, webhooks, runners, and security controls. Primary examples use **Bitbucket Cloud REST API 2.0** at `https://api.bitbucket.org/2.0`. **Bitbucket Data Center has its own endpoints and token/permission mechanisms**, so consult that product's documentation before applying them. Workspace and repository names in this lesson are fictional data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between **authentication**, **authorization**, and **scope**.
2. Distinguish **account-bound API tokens**, **OAuth 2.0 access tokens**, and Bitbucket Cloud **repository/project/workspace access tokens**.
3. Recognize the two scope naming systems — **OAuth/Connect style like `repository`** and **API token/Forge style like `read:repository:bitbucket`** — and avoid substituting them for one another.
4. Accurately read scope requirements on **each endpoint's** documentation page, including endpoints requiring **multiple scopes**.
5. Choose credentials for reading repositories, reading/creating PRs, viewing/running Pipelines, managing webhooks, or managing branch restrictions.
6. Execute safe GET calls using `curl` with appropriate Bearer or Basic authentication without exposing secrets.
7. Distinguish API token scopes from **repository permissions**, **branch restrictions**, and **merge checks**; troubleshoot 401, 403, and 404 errors methodically.
8. Design credential provisioning, revocation, rotation, and monitoring following the **least-privilege** principle.

## 2. Successful Authentication Does Not Mean Permission to Act

Three questions must be answered **separately**:

1. **Who are you?** A Bitbucket user, an authorized OAuth app, or a token representing a repository/project/workspace?
2. **Which API categories may the credential call?** **Scopes** such as `read:pullrequest:bitbucket`, `write:pipeline:bitbucket`, `repository:admin`.
3. **Which resources may that identity act upon, and under what conditions?** Is access granted to a private repository? Is the `main` branch protected by a branch restriction? Does the PR satisfy merge checks?

```mermaid
flowchart TD
    A["Choose business task<br/>e.g., read PRs"]
    B["Look up exact endpoint<br/>GET /pullrequests"]
    C["Choose auth mechanism<br/>API token / OAuth / access token"]
    D["Grant scope in right naming system<br/>read:pullrequest or pullrequest"]
    E["Check identity and<br/>repository boundary"]
    F["Send HTTPS request"]
    G{"Allowed by API?"}
    H["Handle response<br/>without leaking secrets"]
    I["401/403/404<br/>diagnose layer by layer"]
    A --> B --> C --> D --> E --> F --> G
    G -->|"Yes"| H
    G -->|"No"| I
```

**Example:** An API token with `read:repository:bitbucket` can read source code that the identity has access to, but **does not thereby gain permission to read pull requests**. On Bitbucket Cloud, pull requests have **separate scopes**. Conversely, adding `read:pullrequest:bitbucket` alone does not grant arbitrary viewing access to every private repository in the organization.

### 2.1. Core Terms

| Concept | Meaning | Example |
| --- | --- | --- |
| **Credential** | Secret/authentication artifact sent with the request. | API token, OAuth access token. |
| **Principal** | Bitbucket identity bound to the credential. | User An, repository access token named `ci-readonly`. |
| **Scope** | Group of API operations requested by or granted to a credential/app. | `read:pullrequest:bitbucket`. |
| **Resource boundary** | Set of objects the credential can access. | Only repository `checkout-api`; entire project or workspace if granted. |
| **Repository permission** | Actual access level on the repo, possibly via membership or group. | Read, Write, Admin. |
| **Branch restrictions** | Action limits on specific branches/patterns. | Disallow direct pushes to `main`. |
| **Endpoint** | Specific combination of HTTP method and path. | `GET /repositories/{workspace}/{repo_slug}/pullrequests`. |

Do not confuse **HTTP method** with scope: `POST` does not always need `write:repository:bitbucket`; for example, creating a PR usually requires **PR scopes**, whereas calling an administrative endpoint can require **Admin** even when the HTTP method is `GET`.

## 3. Common Authentication Methods in Bitbucket Cloud

### 3.1. Comparison Table for Selection

| Method | Who does it represent? | Resource boundary | Suitable use cases | Important notes |
| --- | --- | --- | --- | --- |
| **Scoped Atlassian API token** | **One user account**. | Resources that user actually has permission to access, further constrained by token scopes. | Personal scripts, testing, small tools running under a user identity. | For REST: Basic uses **Atlassian email + API token** or Bearer per guidance; tokens expire and must not be used like a web login password. |
| **OAuth 2.0 authorization code** | User authorizing an app. | User's access and granted consumer scopes. | Multi-user integrations, apps requiring consent, acting on behalf of the active user. | Bearer access token, short-lived; refresh tokens must be protected. |
| **OAuth 2.0 client credentials** | OAuth consumer owner's identity per Bitbucket's mechanism. | Consumer scopes and principal permissions. | Backend-to-backend using a properly configured consumer. | Not synonymous with Admin rights; avoid overly broad consumers. |
| **Repository access token** | Token bound to **one repository**, not an individual. | That repository only. | CI/bot needing only one repository to read code or act on PRs per scopes. | Uses resource-token/legacy scope naming, not granular API token scope names. |
| **Project access token** | Token bound to one project. | One project and its repositories. | Services managing multiple repositories within one project. | **Bitbucket Cloud Premium** feature; broader scope than a repository token. |
| **Workspace access token** | Token bound to one workspace. | One workspace and its resources per scopes. | Workspace-level integrations with clear ownership. | **Premium**; larger blast radius, do not use by default for a single repo. |

**App passwords are deprecated**, and Atlassian directs users to API tokens. Starting **09/06/2026**, according to Atlassian support documentation, **API tokens are the option for Basic authentication with Bitbucket Cloud REST APIs**; do not design new integrations based on app passwords. OAuth 2.0 and resource access tokens remain distinct mechanisms with dedicated purposes. **Never use a regular Atlassian/SSO password** in place of an API token for APIs.

### 3.2. Personal API Tokens

An API token is a credential with scopes set at creation time, tied to an Atlassian account:

- When calling the **REST API with Basic**, **username is the Atlassian email** and **password is the API token**. Do not put a Bitbucket username or **token name** in the email field.
- Bitbucket Cloud also supports **`Authorization: Bearer {api_token}`** per API token support documentation. With Bearer, no email is needed in the request.
- In **Git HTTPS CLI**, identity input differs from REST: use the **Bitbucket username** and API token per Atlassian's Git guide. Do not mix up the two.
- The token secret is only visible at creation time; scopes cannot be edited afterward. If a scope is missing or the token leaks, create a new token with the right scopes, migrate, and revoke the old token.
- API tokens have an **expiration date**; Cloud documentation notes a maximum lifetime of one year at creation time.

**When to choose:** a developer needs a script to list PRs on repositories they already have access to. **When not to choose:** a long-running centralized CI service using **a team lead's personal API token**, because token lifecycle and permissions depend on a human account.

### 3.3. Repository/Project/Workspace Access Tokens

These access tokens are **bound to a resource** rather than a user account and are generally better suited for automation:

- **Repository token** is restricted to one specific repo; preferred starting point for CI working only with `checkout-api`.
- **Project token** is restricted to a project; choose only when genuinely needing multiple repos in the same project.
- **Workspace token** is broadest; use only when an integration truly needs workspace scope under strict controls.
- Tokens can have an expiry and **their secret/scopes cannot be viewed or edited after creation**; they can be rotated/revoked per provided capabilities.
- Bitbucket displays the resource token's name as a distinct principal when it creates comments, commits, or merges, helping distinguish it from human accounts.
- These access tokens use **scopes like `repository`, `pullrequest`, `pipeline`, `webhook`** on their corresponding UI/REST APIs; they are not identical to API token scopes like `read:repository:bitbucket`.

**Functional limitations:** Resource access tokens cannot arbitrarily query/modify repository/project/workspace permissions like an administrator, even with seemingly equivalent scopes; Atlassian also notes certain APIs such as deploy key operations do not support these access tokens. If an endpoint does not support the token being used, **do not escalate to Admin** — check the endpoint's authentication mechanism support.

### 3.4. OAuth 2.0 for Applications

An OAuth consumer has a **client ID/key**, **client secret**, a list of scopes, and an access token issuance flow:

- **Authorization code:** the app redirects the user to Bitbucket for consent and exchanges the authorization code for a token; suitable for user-facing integrations.
- **Client credentials:** a backend service exchanges client credentials for an access token under the consumer owner's permissions; suitable for certain server-to-server integrations.
- Access tokens are sent with `Authorization: Bearer ...` to `https://api.bitbucket.org`. Per updated documentation, starting **04/05/2026**, OAuth 2.0 authenticated API requests must target that host with a **Bearer header**.
- OAuth access tokens are short-lived (support docs note roughly **two hours**); store and use the **refresh token** properly when issued.
- Scopes are configured on the **OAuth consumer**. Bitbucket does not treat requesting a token with a scope subset as a way to dynamically trim scopes already granted to the consumer per call; separate consumers or design another permission boundary if you need lower effective privileges.

**Do not use the OAuth 2.0 Resource Owner Password Credentials grant**: Bitbucket Cloud has discontinued support for this grant. For new applications, choose a flow currently supported by Atlassian that matches the identity model.

## 4. Two Scope Naming Systems to Distinguish

Bitbucket Cloud REST API documentation pages currently categorize endpoint scopes into two groups:

1. **OAuth 2.0 / Connect app scopes:** e.g., `repository`, `pullrequest`, `pullrequest:write`, `repository:admin`.
2. **Forge app / API Token scopes:** e.g., `read:repository:bitbucket`, `read:pullrequest:bitbucket`, `write:pullrequest:bitbucket`.

Repository/project/workspace access tokens use the **legacy/resource scopes** shown in the **Access tokens** documentation, such as `repository`, `pullrequest`, `pipeline`. When selecting scopes for a resource token, consult the list provided for that specific token type; do not paste granular names from the API Token section into legacy scopes assuming equivalence.

| Business task | Corresponding OAuth/Connect or resource-token legacy scope | Corresponding Forge/API-token granular scope |
| --- | --- | --- |
| Read repository/source | `repository` | `read:repository:bitbucket` |
| Write repository/source | `repository:write` | `write:repository:bitbucket` |
| Administer branch restrictions | `repository:admin` | `admin:repository:bitbucket` |
| Read PRs | `pullrequest` | `read:pullrequest:bitbucket` |
| Create/update/merge PRs | `pullrequest:write` | Often requires **both** `read:pullrequest:bitbucket` **and** `write:pullrequest:bitbucket` depending on endpoint. |
| View Pipelines | `pipeline` | `read:pipeline:bitbucket` |
| Trigger/edit Pipelines | `pipeline:write` | Some endpoints require **both** `read:pipeline:bitbucket` and `write:pipeline:bitbucket`. |
| Read webhooks | `webhook` | `read:webhook:bitbucket` |
| Create webhook | `webhook` (and scopes for subscribed events) | `read:webhook:bitbucket` and `write:webhook:bitbucket`; also check event requirements. |

### 4.1. Do Not Assume One Scope Includes Another

In the **legacy OAuth** system, `repository:write` may imply `repository`, and `pullrequest:write` relates to `pullrequest` per the scopes documentation. **However, this does not mechanically apply to granular scopes.**

In the **granular API token/Forge** system:

- `write:repository:bitbucket` **does not automatically include** `read:repository:bitbucket`.
- `admin:repository:bitbucket` **does not automatically include** source read or code write permissions.
- `read:repository:bitbucket` **does not grant** Pull Request API read access.
- `write:pullrequest:bitbucket` **does not imply** `write:repository:bitbucket`.

If an endpoint lists **two scopes**, grant **both scopes**, rather than seeing `write` and assuming `read` is included. Also, even with the right scopes, the API still checks the principal's actual permissions and repository/branch rules.

## 5. How to Read an Endpoint's Scope Requirements

**Standard workflow before requesting a token:**

1. Open the [Bitbucket Cloud REST API reference](https://developer.atlassian.com/cloud/bitbucket/rest/).
2. Locate the exact **resource and operation**: e.g., *Pullrequests → List pull requests*, not just "Pull request API".
3. Check **HTTP method + path**. `GET /pullrequests` differs from `POST /pullrequests`, and `POST /pullrequests/{id}/merge` differs again.
4. Find the **Scopes** section inside that specific operation.
5. Pick the right **scope system column** for the credential you plan to use: OAuth/Connect, Forge/API token, or the supported resource access token list.
6. Inspect **Request body**, **HTTP responses**, and any operation-specific limitations.
7. Confirm the user/token has repository permissions, target branch access, and workflow eligibility (such as branch restrictions/merge checks) before calling.
8. Grant only **genuinely needed** scopes, validate with a read-only API first, and document the justification.

### 5.1. Endpoint Matrix Verified Against Cloud Documentation

| Task and operation | Method + path (after `/2.0`) | OAuth/Connect scopes | API token/Forge granular scopes |
| --- | --- | --- | --- |
| Get repository info | `GET /repositories/{workspace}/{repo_slug}` | `repository` | `read:repository:bitbucket` |
| Get a single commit | `GET /repositories/{workspace}/{repo_slug}/commit/{commit}` | `repository` | `read:repository:bitbucket` |
| List pull requests | `GET /repositories/{workspace}/{repo_slug}/pullrequests` | `pullrequest` | `read:pullrequest:bitbucket` |
| Create pull request | `POST /repositories/{workspace}/{repo_slug}/pullrequests` | `pullrequest:write` | `read:pullrequest:bitbucket` + `write:pullrequest:bitbucket` |
| Merge pull request | `POST /repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/merge` | `pullrequest:write` | `read:pullrequest:bitbucket` + `write:pullrequest:bitbucket` |
| List Pipelines | `GET /repositories/{workspace}/{repo_slug}/pipelines` | `pipeline` | `read:pipeline:bitbucket` |
| Trigger PR Pipeline per matching operation | `POST /repositories/{workspace}/{repo_slug}/pipelines` | `pipeline:write` | `read:pipeline:bitbucket` + `write:pipeline:bitbucket` |
| List branch restrictions | `GET /repositories/{workspace}/{repo_slug}/branch-restrictions` | `repository:admin` | `admin:repository:bitbucket` |
| View repository webhooks | `GET /repositories/{workspace}/{repo_slug}/hooks` | `webhook` | `read:webhook:bitbucket` |
| Create repository webhook | `POST /repositories/{workspace}/{repo_slug}/hooks` | `webhook` + scope matching event type | `read:webhook:bitbucket` + `write:webhook:bitbucket`; also check event requirements. |

**Note when reading the table:** Scope names and certain scope pairs depend on the **token type**. The table focuses on typical examples and does not guarantee every token with a matching scope works on every endpoint. Specifically, **resource access tokens** have their own restrictions on permissions APIs and certain operations.

### 5.2. GET Does Not Mean Read Scope Suffices

`GET /branch-restrictions` is an important example: reading branch protection settings requires the **`repository:admin`** or `admin:repository:bitbucket` scope. This is administrative information, not ordinary repository content.

Therefore, **do not grant `admin:repository:bitbucket`** to every dashboard just because they all use GET; a PR-reading dashboard may need only `read:pullrequest:bitbucket`. If operators genuinely need to inspect branch policies, design a dedicated administrative app/credential or an authorized report.

### 5.3. POST Does Not Always Require Repository Write

`POST /pullrequests` and `POST /pullrequests/{id}/merge` use **PR scopes** and do not require `write:repository:bitbucket` in the operation scope list by default. However, creating/merging PRs **still requires the corresponding permissions and business conditions**:

- Accounts without access to the private repository/project are still blocked.
- Branch restrictions may limit who can merge to `main`.
- Merge checks may warn or block merges depending on plan/configuration.
- If the repository has an active merge queue, the merge PR API may **enqueue the PR** and return `202 Accepted`, which does not mean the merge has completed.

Do not use broad scopes to bypass code review processes.

## 6. Choosing Credentials by Work Scenario

| Scenario | Preferred option | Minimum scopes and boundary to review | Avoid |
| --- | --- | --- | --- |
| Developer testing repo/PR GET in terminal | **Personal API token** with appropriate scopes. | `read:repository:bitbucket` for repo; add `read:pullrequest:bitbucket` if reading PRs. | Admin token, legacy app passwords. |
| Bot reading PRs in **one** repo | **Repository access token** if supported by endpoint. | `pullrequest` and single-repository boundary. | Workspace token for a small task. |
| Bot automatically opening PRs in **one** repo | Repository access token or permitted automation principal with appropriate PR rights. | `pullrequest:write` in resource-token system; repo permissions and applicable policies. | Token of a departing individual, pushing/merging outside workflow. |
| Multi-user web application | **OAuth 2.0 authorization code**. | Consumer scopes matching user workflow. | Sharing one personal API token across all customers. |
| CI monitoring pipelines across multiple repos in one project | **Project access token** on Premium if supported by endpoint, or approved OAuth/service integration. | `pipeline` within project, no need for workspace-wide. | `repository:delete` or `pipeline:write` scopes when read-only. |
| Tool managing branch restrictions | **Approved administrative credential**. | Endpoint requires `repository:admin` / `admin:repository:bitbucket` and actual permissions. | Embedding an Admin token in every PR pipeline. |
| System creating webhooks subscribed to new events | Credential with webhook management permission and event-required scopes. | `webhook` or `read:webhook:bitbucket` + `write:webhook:bitbucket`. | Granting webhook management to a bot that only receives webhooks. |
| Webhook **receiver** receiving Bitbucket payloads | **Webhook secret** to verify HMAC of incoming events. | No REST token needed solely for signature checks. | Using the webhook secret as `Authorization: Bearer` to call REST APIs. |
| Pipeline needing to read code and push commits | Repo/branch-scoped credential and trusted CI mechanism. | `repository` + `repository:write` or granular read+write if using an API token. | Granting Write on `main` to every PR build. |

**Narrow-to-broad selection rule:** If a repository token can accomplish the task, do not use a project token; if a project token suffices, do not open up the entire workspace. For user-specific access apps, OAuth authorization code generally helps control who is authorizing the app to use permissions.

## 7. Hands-On: Provisioning a Properly Scoped API Token

### 7.1. Preparation

Assume a test repository with:

```text
Workspace: acme-eng
Repository: checkout-api
API base: https://api.bitbucket.org/2.0
```

The learner needs an account with read access to that repository. The names above are **examples only**; there is no requirement to connect to a real repository while reading this article.

For **read-only repository and PR** work, choose granular scopes:

- `read:repository:bitbucket` to view repo info/source.
- `read:pullrequest:bitbucket` to view PRs.

Do not add `write:repository:bitbucket`, `admin:repository:bitbucket`, `write:pullrequest:bitbucket`, or `delete:repository:bitbucket` since they are unnecessary.

### 7.2. Creating the API Token

1. In Atlassian account settings, locate **Security / API tokens**.
2. Create a token named to identify its purpose, e.g., `bb-pr-reader-lab`.
3. Select the Bitbucket Cloud scopes above and set an expiration date per policy.
4. Copy the secret **immediately upon creation** and place it into a secret manager or secure test environment.
5. Verify the token works with a **GET** request before attempting operations with side effects.

An account without read permission on a private repository will not gain access simply by creating an API token with Read scope. Scopes do not grant workspace membership or repository permissions.

### 7.3. Testing GET with Bearer

Example run in a Bash-style shell on an authorized test machine; `BB_API_TOKEN` is injected from a secret manager (do not put real tokens in documentation):

```bash
export BB_API_BASE="https://api.bitbucket.org/2.0"
export BB_WORKSPACE="acme-eng"
export BB_REPO="checkout-api"

# BB_API_TOKEN must be pre-configured securely.
test -n "$BB_API_TOKEN" || { echo "Missing token" >&2; exit 1; }

curl --silent --show-error --fail \
  --request GET \
  --url "$BB_API_BASE/repositories/$BB_WORKSPACE/$BB_REPO" \
  --header "Authorization: Bearer $BB_API_TOKEN" \
  --header "Accept: application/json"
```

This **read-only** call does not push, merge, or create webhooks. If the token has the right scope and the identity has access, the API returns repository info. If the repository does not exist or is hidden due to missing permissions, the response may be 404; do not conclude the token is wrong from that status alone.

**Do not enable `set -x`**, `curl -v`, or print raw headers in shared logs, as that can expose `Authorization`. When debugging, log only the status code, secret-free endpoint, request correlation ID when available, and sanitized error messages.

### 7.4. Testing GET Pull Requests

With the same token that has `read:pullrequest:bitbucket`:

```bash
curl --silent --show-error --fail \
  --request GET \
  --url "$BB_API_BASE/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests?state=OPEN" \
  --header "Authorization: Bearer $BB_API_TOKEN" \
  --header "Accept: application/json"
```

The result is a **paginated collection**; an empty PR list does not mean the credential failed. There may simply be no Open PRs. To read Merged or Declined PRs, check the `state` parameter in the endpoint documentation.

### 7.5. Basic with Atlassian Email and API Token

When environment policy requires Basic HTTP Auth for the REST API, use the **Atlassian email**, not the Bitbucket Git username. Example prompting for the token via `curl`:

```bash
# ATLASSIAN_EMAIL is the email of the account that created the API token.
# Never pass tokens directly on the command line, in URLs, or in shell history.
curl --silent --show-error --fail \
  --user "$ATLASSIAN_EMAIL" \
  --request GET \
  --url "$BB_API_BASE/repositories/$BB_WORKSPACE/$BB_REPO" \
  --header "Accept: application/json"
```

`curl` will prompt for the password; the user enters the **API token**, not the Atlassian password. This suits interactive testing; automation should prefer a secret manager and appropriate credential model. **Basic should only be used over HTTPS**; Base64 in a Basic header **is not secret encryption**.

## 8. Mutating REST API Example: Dedicated Scopes Needed

To create a PR, Bitbucket Cloud uses:

```http
POST /2.0/repositories/{workspace}/{repo_slug}/pullrequests
```

With a **granular API token**, this operation requires **both** `read:pullrequest:bitbucket` **and** `write:pullrequest:bitbucket`. With **OAuth/Connect legacy**, the operation lists `pullrequest:write`. With a repository access token, select the appropriate Pull requests permission on that exact repo and verify endpoint support.

**Theoretical payload example** for a sandbox environment:

```json
{
  "title": "PAY-184: Validate cart quantities",
  "description": "Validate non-positive quantities before checkout.",
  "source": {
    "branch": {
      "name": "feature/PAY-184-cart-validation"
    }
  },
  "destination": {
    "branch": {
      "name": "main"
    }
  }
}
```

If you need to test the write operation in an **approved sandbox** repository, you can save this JSON to a file and call:

```bash
# ONLY RUN on a sandbox repository when authorized to create PRs.
curl --silent --show-error --fail \
  --request POST \
  --url "$BB_API_BASE/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests" \
  --header "Authorization: Bearer $BB_PR_WRITER_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data-binary @create-pr.json
```

**Do not use a read-only token to test POST hoping it "might still work"**. If permissions are lacking, note the 401/403/response and re-check scopes rather than escalating the token to Admin. If you want to test the API without creating data, use **GET** with a Read token and discuss POST structure using sample payloads only.

### 8.1. When Does Merge PR Require Additional Policies?

`POST /pullrequests/{id}/merge` shares the write PR scopes listed above, but must also satisfy:

- Target branch and actual merge permissions.
- Branch restrictions on merge via pull request.
- Configured reviewers, approvals, tasks, and merge checks.
- Active merge queue: the API may return **`202 Accepted`** and a **Location header** to track the task, which **does not prove the PR has finished merging**.

Do not build automation on the naive assumption that "HTTP 2xx = PR is done." For asynchronous operations, inspect the task result and final PR state.

## 9. OAuth 2.0: Multi-User Apps and Short-Lived Tokens

### 9.1. Conceptual Authorization Code Flow

```mermaid
sequenceDiagram
    participant U as User
    participant APP as Application
    participant BB as Bitbucket Cloud
    U->>APP: Request Bitbucket connection
    APP->>BB: Redirect to /site/oauth2/authorize
    BB->>U: Display consent
    U->>BB: Approve consumer scopes
    BB->>APP: Redirect + authorization code
    APP->>BB: Exchange code for access token
    BB-->>APP: Access token / refresh token if issued
    APP->>BB: API request with Bearer token
    BB-->>APP: Data per scopes and permissions
```

In production implementations, use `state` for CSRF protection, validate the redirect URI, store the client secret and refresh token in a secure backend, and use only flows/options supported by Bitbucket Cloud. Never embed the client secret in browser-side JavaScript or mobile apps that cannot keep secrets confidential.

### 9.2. OAuth Endpoints

```text
Authorize:
https://bitbucket.org/site/oauth2/authorize

Token exchange/refresh:
https://bitbucket.org/site/oauth2/access_token

Call Bitbucket API:
https://api.bitbucket.org/2.0/...
```

Token exchange uses the OAuth consumer credentials and appropriate grant; **REST API requests use `Authorization: Bearer`**, avoiding passing access tokens in query strings whenever possible. Protect the refresh token as a secret that can extend access.

### 9.3. OAuth Scopes Are Selected When Configuring the Consumer

In Bitbucket Cloud, the OAuth consumer's scopes define what permissions the app can request. Do not rely on the `scope` parameter during each token exchange to guarantee narrowed tokens when the consumer already holds broad scopes. Create separate consumers for read-only integrations and write integrations when the organization needs clear separation.

## 10. Automation Tokens: Choosing Between Repo, Project, and Workspace

### 10.1. Scoping Rules by Boundary

Suppose an organization has:

```text
Workspace: acme-eng
Project:   PAYMENTS
Repos:     checkout-api, billing-worker, payment-webhooks
```

| Bot need | Token to consider | Why |
| --- | --- | --- |
| Read PRs only in `checkout-api` | Repository access token | Limits blast radius of a token leak to one repo. |
| Read CI of three repos in `PAYMENTS` | Project access token (if Premium) | One project, without granting the whole workspace. |
| Manage multiple projects with explicit approval | Workspace access token (if Premium) | Sufficient boundary, but requires strict controls. |
| App serving many users across different workspaces | Per-user OAuth 2.0 | Avoids using a single workspace's resource token for everyone. |

A repository access token is usually a **good starting point** for a bot needing only one repository. Expand scope only with an explicit list of endpoints, business requirements, and clear approval.

### 10.2. Creating a Repository Access Token

In the current Bitbucket Cloud UI:

1. Open the target repository.
2. Select **More actions (…) → Settings**.
3. Under **Security**, select **Access tokens**.
4. Select **Create access token**.
5. Name it after its task, e.g., `checkout-pr-reader`, choose minimal scopes and an expiration date per policy.
6. Store the token value in a secret manager at creation time; test with a read endpoint.

On the resource token permission screen, categories like **Repositories**, **Pull requests**, **Webhooks**, **Pipelines**, and **Runners** may offer Read/Write/Admin levels depending on category. Read each scope and endpoint description; **do not assume Repo Admin includes all PR permissions**.

### 10.3. Identity Binding and Actual Permissions

A **repository access token** is not a human user. A comment posted by a bot may appear under that token's name. This helps trace automation, while also requiring management of naming, ownership, rotation procedures, and revocation once the tool is retired.

If the organization wants only specific people to merge into `main`, branch restrictions and merge permissions must be configured independently. A bot is not automatically allowed to merge into a protected branch merely because it holds a token with `pullrequest:write`.

## 11. Handling Responses, Pagination, and Rate Limiting

### 11.1. Common HTTP Statuses

| HTTP code | Practical meaning | Check first |
| --- | --- | --- |
| **200 OK** | Read/return-data operation succeeded. | Schema, right object, pagination. |
| **201 Created** | New object created. | ID/Location, creator, new state. |
| **202 Accepted** | Request accepted, may be processing asynchronously. | Task/status URL, bounded polling, final result. |
| **204 No Content** | Operation succeeded with no response body. | Do not try to parse empty JSON. |
| **400 Bad Request** | Invalid payload, query, or field name. | API schema, Content-Type, URL encoding. |
| **401 Unauthorized** | Missing/wrong/expired credential or wrong auth scheme. | Header, Basic email, token expiry, OAuth refresh. |
| **403 Forbidden** | Identity authenticated but lacks scope/permission, or denied by policy. | Endpoint scopes, repo/branch permissions, token type. |
| **404 Not Found** | Wrong URL/resource, or private resource hidden due to permissions. | Workspace slug, repo slug, ID, access — do not assume deleted. |
| **409 Conflict** | Object state does not allow current operation. | PR/branch state, merge status, or conflict. |
| **429 Too Many Requests** | Rate-limited. | Retry/backoff and Atlassian rate limit guidelines. |
| **5xx** | Server or downstream service error. | Bounded retries, idempotency for write operations, monitoring. |

Never write tokens, Authorization headers, or sensitive payloads to logs while diagnosing issues. **403 is not proof that an API token is "broken"**; it may authenticate fine while lacking authorization to act.

### 11.2. Pagination

Listing endpoints like `GET /pullrequests` and `GET /pipelines` typically return JSON with a `values` array, `pagelen`, and a `next` link when more data exists:

```json
{
  "pagelen": 2,
  "values": [
    {"id": 41, "title": "Fix checkout"},
    {"id": 42, "title": "Add tests"}
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/acme-eng/checkout-api/pullrequests?page=2"
}
```

**This is illustrative data**. Do not assume every endpoint uses `page=2`; for API pagination, prefer following the **server-returned `next` URL** and cap page/item counts as needed. When using server-returned URLs in a client, send `Authorization` only to trusted API hosts and prevent redirects or unexpected URLs from leaking tokens.

### 11.3. Proper Retries

- GET/read-only requests can retry on 429/5xx with exponential backoff and `Retry-After` guidance if present.
- POST/PUT/DELETE need **idempotency** or pre-retry state checks; for instance, retrying PR creation can create duplicates.
- Expired OAuth access tokens should be refreshed via the OAuth mechanism, **not** stuck in an infinite exchange loop or repeating 401 calls.
- Limit automation concurrency to prevent a bot with a broad-scope token from spamming the API and affecting the entire workspace.

## 12. Securing Tokens in Pipelines, Runners, and External Integrations

A REST API credential often grants access to read code, inspect PRs, or perform writes — treat it as a secret:

- **Store in secured variables or a secret manager**; never commit to `bitbucket-pipelines.yml`, tracked `.env` files, scripts, container images, or artifacts.
- **Do not put tokens in URLs** like `https://TOKEN@...`: they risk appearing in logs, browser history, or process listings.
- **Do not enable shell tracing** (such as `set -x`) in steps holding tokens. Avoid printing request headers when debugging.
- **Do not let pipelines running on untrusted PR code access Write/Admin tokens**. Isolate read-only jobs, review Pipelines files, and use runners with minimal network reach.
- **Do not share personal API tokens** among multiple people; long-lived bots should have their own principal and lifecycle.
- **Set expiry/rotation**, remove tokens from CI when no longer needed, and revoke immediately upon suspected exposure.
- **Maintain a credential inventory**: name, owner, endpoints used, scopes, repo/project/workspace boundary, expiry date, storage location, and rotation plan.
- **Do not create one "do-everything" secret**: webhook signature secrets, OAuth client secrets, API tokens, and repository tokens serve distinct purposes.

### 12.1. A Webhook Secret Is Not a REST Access Token

A webhook secret is used to **verify the HMAC signature of requests Bitbucket sends to your endpoint**. A REST API token/OAuth access token is used when **your application calls the Bitbucket API**. A webhook receiver that only validates `X-Hub-Signature` and enqueues events **does not need** a REST token; only when a worker calls back to confirm PR or branch state does it need a REST credential with matching scopes.

This reduces risk: a public webhook endpoint should not carry an Admin token if event ingestion does not need that authority.

### 12.2. Periodic Permission Reviews

Each time a new endpoint is added to a bot, repeat the cycle:

1. Check the exact operation and scopes.
2. Evaluate whether a narrower job token can be split out instead of expanding the old credential.
3. Assess the new permissions and resource boundary.
4. Test in a sandbox.
5. Update the permission inventory, owner, and monitoring.

## 13. Troubleshooting: Wrong Scope or Wrong Permission?

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| `GET /repositories/...` succeeds, `GET /pullrequests` returns 403. | Token has repository Read but lacks PR Read. | Add `read:pullrequest:bitbucket` in a new granular token or `pullrequest` in the resource/OAuth model. |
| API token Basic returns 401 though token is valid. | Using Bitbucket username instead of Atlassian email, wrong token, or expired. | Verify Basic uses Atlassian email + token; do not try SSO password. |
| Git clone with API token fails while REST GET works. | Git uses **Bitbucket username** and corresponding Git scopes; differs from REST Basic. | Check Git username, repo permission, and repository read/write scopes. |
| Token has `write:repository:bitbucket` but cannot read source. | Granular Write **does not implicitly include** granular Read. | Grant `read:repository:bitbucket` too if required by the endpoint. |
| Token has `admin:repository:bitbucket` but PR read is denied. | Repository Admin scope does not grant PR Read by default. | Grant `read:pullrequest:bitbucket` and check object permissions. |
| `POST /pullrequests` returns 403 with a token having only `write:pullrequest:bitbucket`. | Endpoint needs **both** granular PR Read and Write. | Create a new token with the full scope pair. |
| Repository token tries viewing another repo and gets 403/404. | Token is bound to a single repository. | Not a bug; select a project/workspace token only if required and authorized. |
| OAuth Bearer returns 401 after running for a while. | Access token expired. | Use refresh token/appropriate grant, update securely, and retry with limits. |
| Bot can open PRs but merging to `main` is blocked. | Branch restrictions, approvals, tasks, CI, or merge queue. | Inspect branch/PR policy; do not grant Admin to bypass. |
| GET branch restrictions returns 403 even though repo Read works. | Operation requires dedicated Admin scope. | Use an approved administrative credential; do not grant Admin to PR-reading tools. |
| Create webhook returns 403. | Missing webhook write/read or event scope, or repo permission. | Check the operation and event types; verify scopes, not just `repository:write`. |
| `curl` returns 404 on a private repo. | Wrong URL/slug or resource hidden due to missing permissions. | Verify workspace/repo slug, token principal, and permissions; avoid leaking sensitive resource names. |
| API returns 429 during batch bot runs. | Rate limit. | Respect `Retry-After`, backoff, pagination, and concurrency limits. |
| Resource access token with repo Admin still cannot call permissions API. | Access token type has **its own endpoint restrictions**. | Check auth support and designate an authorized admin principal; do not work around with uncontrolled tokens. |

### 13.1. Five-Question Check Sequence

When the API rejects a call, check in exact order:

1. **Right host/method/path?** Cloud REST 2.0 uses `https://api.bitbucket.org/2.0`.
2. **Right auth scheme?** Basic email+API token, or Bearer token/OAuth as appropriate?
3. **Is the token unexpired and holding the operation's scope?** Pick the right legacy OAuth or granular API token family.
4. **Does the principal have permissions on the repo and branch?** Token scopes do not create repo membership.
5. **Are there additional policies?** Merge checks, branch restrictions, active merge queue, resource-token limitations.

Only adjust permissions after pinpointing what is missing. Do not escalate everything to Admin just because you saw a 403.

## 14. Scenario Exercise: One System with Three Tasks

### 14.1. Context

Suppose team `PAYMENTS` manages repository `checkout-api` and has three needs:

- **Dashboard A** needs to read all Open PRs, displaying author, title, and incomplete task count.
- **Bot B** needs to open version-bump PRs from an already-pushed feature branch, without being able to merge on its own.
- **Service C** needs to view recent pipeline runs; it must not trigger or delete pipelines.

There is no requirement to manage repository permissions, delete source code, create webhooks, or write directly to `main`.

### 14.2. Credential Design

| Service | Primary endpoints | Recommended credential | Reasonable scope |
| --- | --- | --- | --- |
| Dashboard A | `GET /pullrequests`, `GET /pullrequests/{id}/tasks` | Read-only PR repository token, or narrow OAuth/API token if user-scoped. | Resource token `pullrequest` or API token `read:pullrequest:bitbucket`. |
| Bot B | `POST /pullrequests` | Bot-bound repository access token if supported by endpoint, scoped to repo. | `pullrequest:write` resource scope; if granular API token, PR Read + Write required. |
| Service C | `GET /pipelines` | Pipeline read-only repository access token. | `pipeline` resource scope or API token `read:pipeline:bitbucket`. |

**Why not use one Admin token?** If Dashboard A's credential leaks, an attacker should not be able to merge PRs or edit branch restrictions. Separating tokens limits blast radius; rotating or revoking one token does not break the other two services.

### 14.3. Sandbox Verification Process

1. Create credentials matching each endpoint's scopes.
2. For Dashboard A, call GET PR list; verify 200 and paginated data.
3. For Service C, call GET Pipelines; verify 200 and do not attempt POST/DELETE.
4. For Bot B, prepare a **sandbox PR** from a test branch; only when authorized, test POST and confirm the PR is Open.
5. Test token A on an **out-of-scope read-only operation**, such as `GET /pipelines` if it lacks Pipeline Read; verify denial in the test environment.
6. Record permission results and secret-redacted evidence; do not execute real merges or branch administration.

### 14.4. Result Matrix to Record

| Case | Expectation | Evidence |
| --- | --- | --- |
| Dashboard A views Open PRs | Succeeds in authorized repo. | Endpoint, HTTP status, item count, scope. |
| Dashboard A views Pipelines without Pipeline Read | Denied if the endpoint requires that scope. | HTTP status and token scope. |
| Bot B creates test PR | Succeeds if permissions and branch are valid. | PR ID, source/destination, and audit trail. |
| Bot B merges `main` | **Not permitted by design**; do not test on production. | Branch policy, credential/scope, and actual merge controls. |
| Service C reads pipelines | Succeeds. | Pipeline ID and result, no secret logs leaked. |
| Service C triggers pipeline | Not granted in design. | Scope list, denial test if sandbox permits. |
| Token expires or is revoked | API no longer accepts credential. | Verification result and rotation plan. |

Do not mark `PASS` just for "having a token": verify actual scopes, operations, and repository permissions.

## 15. Per-Endpoint Permission Checklist

- [ ] Recorded exact **HTTP method + path**, not just API group name.
- [ ] Opened the **Scopes** section of that specific endpoint in the latest Cloud documentation.
- [ ] Identified the exact **token type**: API token, OAuth consumer, or resource access token.
- [ ] Did not mix `repository` with `read:repository:bitbucket` or `pullrequest` with `read:pullrequest:bitbucket`.
- [ ] If the endpoint requires **multiple scopes**, granted every required scope.
- [ ] Verified the principal has access to the target **workspace/repository**.
- [ ] Verified actual permissions and **branch restrictions/merge checks** if the operation has side effects.
- [ ] Chose a repository token when only one repo is needed; avoided opening project/workspace without justification.
- [ ] Used personal API tokens only for suitable tasks; did not share across long-lived services.
- [ ] Did not use deprecated app passwords or regular Atlassian passwords for APIs.
- [ ] Secrets reside only in secret managers/secured variables; absent from Git/logs/URLs.
- [ ] Tokens have an owner, expiry, rotation, and revocation procedure on leak.
- [ ] Tested **safe GET** first and only tested POST/PUT/DELETE on an approved sandbox.
- [ ] Handled **401/403/404/429/202** according to each status meaning, without self-escalating privileges.
- [ ] Checked differences between Cloud and Data Center REST APIs.

## 16. Self-Check Questions

**Question 1.** Does a token with `read:repository:bitbucket` guarantee reading PRs?  
**Answer:** No. PRs have a separate `read:pullrequest:bitbucket` scope; the principal must also have appropriate repository permissions.

**Question 2.** When calling the REST API with Basic auth using a personal API token, what should the username be?  
**Answer:** **Atlassian account email**, not Bitbucket Git username or token name. Password is the API token.

**Question 3.** Using that same API token for Git HTTPS, is the username the same as REST Basic?  
**Answer:** Not necessarily; Git documentation with API tokens uses the **Bitbucket username** with the token, while REST Basic uses the Atlassian email.

**Question 4.** Does a granular API token with `write:repository:bitbucket` automatically include `read:repository:bitbucket`?  
**Answer:** No. Granular scopes do not implicitly nest like legacy scopes; check the endpoint and grant Read as well when required.

**Question 5.** If an OAuth consumer only needs to read PRs, which scope family should it use?  
**Answer:** Legacy OAuth scope `pullrequest`; do not enter granular API token scope names directly into consumer configuration.

**Question 6.** Which granular scopes does an API token need for `POST /pullrequests`?  
**Answer:** `read:pullrequest:bitbucket` and `write:pullrequest:bitbucket` per the operation documentation.

**Question 7.** A dashboard only runs GET on branch restrictions; why is Repository Read insufficient?  
**Answer:** This endpoint requires repository administration permissions: `repository:admin` / `admin:repository:bitbucket`.

**Question 8.** Can a repository access token with PR read scope read repos in another project?  
**Answer:** No. The token is bound to one repository; scopes do not widen the resource boundary.

**Question 9.** A system needs to read three repos in one project; should we just issue a Workspace Admin token?  
**Answer:** No. Consider a project access token (if Premium and supported by the endpoint) or an OAuth/integration with needed permissions; use workspace-wide only when genuinely required.

**Question 10.** An API token has the right scopes, yet PR merge is blocked. Can branch restrictions be skipped?  
**Answer:** No. Scopes do not override branch permissions, reviews, merge checks, or merge queues. Identify which condition is unmet.

**Question 11.** What error code does an expired OAuth access token typically cause, and how is it handled?  
**Answer:** It can cause **401**. Refresh via the OAuth mechanism if a refresh token exists, without exposing secrets.

**Question 12.** Can a webhook secret be used as a Bearer token to call the Bitbucket REST API?  
**Answer:** No. A webhook secret verifies HMAC on **incoming** requests to the receiver; a REST token/OAuth calls **outgoing** APIs to Bitbucket.

**Question 13.** `POST /pullrequests/{id}/merge` returns `202` with an active merge queue. Is the PR definitely Merged?  
**Answer:** Not yet. 202 means the request was accepted; monitor the task and PR state.

**Question 14.** Does using a token with `admin:repository:bitbucket` automatically grant source/PR read access?  
**Answer:** No. Granular Admin does not include repository Read or PR Read by default.

**Question 15.** If `GET /pullrequests` returns 404 on a private repo, can you conclude the repo was deleted?  
**Answer:** No. 404 can result from an invalid URL/resource or missing permissions hiding the resource. Check repo slug, token principal, scopes, and permissions.

**Question 16.** Why must a new token be created when adding a scope?  
**Answer:** Atlassian API tokens are created with fixed scopes; scopes on an old token cannot be modified. Create a suitable new token, migrate, and revoke the old one.

## 17. Key Takeaways

Choosing permissions for the Bitbucket REST API must start from the **specific operation**, not from an API group name or a habit of granting Admin. On Bitbucket Cloud: **personal API tokens** use granular scopes `read:...:bitbucket` / `write:...:bitbucket`; **OAuth 2.0 and resource access tokens** use their mechanism's scope system, typically named `repository` and `pullrequest`. Correct scopes still require a **principal with permissions on the repository/branch** and compliance with review and merge checks. For automation, prefer **narrowly scoped credentials with clear expiration stored in a secret manager**, test read-only calls first, never confuse REST auth with Git auth or webhook secrets, and consult the exact endpoint reference page as product capabilities evolve.

### Official Reference Documentation

- [Atlassian Developer — Bitbucket Cloud REST API: Authentication methods and scopes](https://developer.atlassian.com/cloud/bitbucket/rest/intro/): token types, OAuth/Connect and API Token/Forge scopes, scope relationships, and access token limitations.
- [Atlassian Developer — Bitbucket Cloud REST API: Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): GET repository, repository webhooks, and per-operation scopes.
- [Atlassian Developer — Bitbucket Cloud REST API: Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/): GET PR, POST PR, merge PR, granular scopes, and 202 merge queue behavior.
- [Atlassian Developer — Bitbucket Cloud REST API: Pipelines](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pipelines/): viewing and triggering Pipelines, scope requirements.
- [Atlassian Developer — Bitbucket Cloud REST API: Branch restrictions](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-branch-restrictions/): Admin permission required even for GET branch restrictions.
- [Atlassian Support — Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/): Basic with Atlassian email, Bearer token, Git username, and scopes.
- [Atlassian Support — Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/): resource-bound access tokens, limitations, and Premium capabilities.
- [Atlassian Support — Access tokens for a repository](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-tokens/): repository token permissions and lifecycle.
- [Atlassian Support — Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud/): OAuth consumers, authorization code, client credentials, and refresh tokens.
- [Atlassian Developer — Bitbucket Cloud REST API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/): details on scope relationships and least-privilege principle.
- [Atlassian Support — Getting 401 HTTP error with Basic authentication](https://support.atlassian.com/bitbucket-cloud/kb/getting-401-http-error-while-authenticating-to-bitbucket-cloud-rest-apis/): differences between API tokens and deprecated app passwords.
