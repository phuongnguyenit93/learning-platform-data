# Using API Tokens with Git over HTTPS and the REST API in Context

A developer may be able to sign in to Bitbucket in a browser yet receive `Authentication failed` when running `git push`, or call the REST API with `curl` and consistently get HTTP 401. Usually the repository is not broken: each communication channel requires its **own way of identifying the caller and sending the API token**.

In the **COLLABORATION_BITBUCKET** module, teams use Bitbucket to manage Git repositories, branches, pull requests, code reviews, merge checks, Pipelines, webhooks, and runners. An API token is one of the authentication methods for users or tools performing Git-over-HTTPS operations and REST API calls. Choosing the right method, right permissions, and protecting the token are prerequisites before automating code changes.

> **Scope:** This lesson applies to **Bitbucket Cloud** using **Atlassian account scoped API tokens**. Personal Cloud API tokens are not identical to repository/project/workspace access tokens, OAuth access tokens, or Bitbucket Data Center personal access tokens. All workspace names, repository names, and emails in the examples are hypothetical.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish authentication for **Git over HTTPS**, the **REST API**, **Git over SSH**, and Bitbucket web UI login.
2. Create an API token with appropriate scopes, lifetime, and usage boundaries.
3. Use an API token for `git clone`, `fetch`, `pull`, and `push` over HTTPS without exposing the token in the remote URL.
4. Call the Bitbucket Cloud REST API using **Basic authentication** or **Bearer authentication** with the right identifier.
5. Diagnose HTTP 401/403 errors, Git authentication errors, and failures caused by scopes, repository permissions, or cached credentials.
6. Apply least privilege, secret storage, and token revocation when integrating Pipelines, webhooks, or external tools.

## 2. Same API Token, Different Usage Contexts

Bitbucket Cloud supports API tokens **bound to a user account**, with permissions (scopes) selected at creation. A token grants access within the limits of both the owning account's permissions **and** the assigned scopes; a token cannot bypass that user's repository permissions or branch restrictions.

| Context | Channel / Endpoint | Identifier for Authentication | Secret Used |
| --- | --- | --- | --- |
| Git over HTTPS | `https://bitbucket.org/<workspace>/<repo>.git` | Case-sensitive **Bitbucket username**, or fixed username `x-bitbucket-api-token-auth` | API token with appropriate Git scopes, entered at the password prompt |
| REST API using Basic auth | `https://api.bitbucket.org/2.0/...` | **Atlassian account email** linked to the token | API token used in place of the Basic auth password |
| REST API using Bearer auth | `https://api.bitbucket.org/2.0/...` | No username/email needed in header | `Authorization: Bearer <API_TOKEN>` |
| Git over SSH | `git@bitbucket.org:<workspace>/<repo>.git` | SSH key and account linked to the key | **Do not use an API token** in the SSH protocol |
| Browser login | `https://bitbucket.org` | Atlassian/SSO login flow and corresponding verification | **Do not log in with an API token** |

**Most common mistake:** Git over HTTPS uses your **Bitbucket username** or an Atlassian-supported static username; the REST API uses your **Atlassian email** with Basic auth. The name you gave the token (token label) is not a username. An Atlassian account's email may differ from its Bitbucket username.

```mermaid
flowchart TD
    T["Atlassian API token<br/>bound to account and scopes"]
    G["Git HTTPS<br/>bitbucket.org"]
    R["REST API<br/>api.bitbucket.org/2.0"]
    S["Git SSH<br/>SSH key, no API token"]
    T -->|"Bitbucket username or static username<br/>and token at password prompt"| G
    T -->|"Basic: Atlassian email + token<br/>or Bearer: token"| R
    S -.->|"Separate auth method"| G
```

### 2.1. API Tokens Replace App Passwords in Bitbucket Cloud

Atlassian stopped allowing creation of **new app passwords on September 9, 2025** and disabled existing app passwords starting **June 9, 2026**. Therefore, as of this lesson, do not follow legacy guides instructing you to create an app password for Git operations or REST API calls; use a scoped API token or an Atlassian-supported authentication method for the scenario.

**An API token is not an account password:** a token can restrict scopes and lifetime, and if lost or exposed, it must be revoked independently. API tokens do not bypass MFA for browser login sessions, though commands using tokens typically do not require an MFA code on every request.

## 3. Creating a Purpose-Built API Token

### 3.1. Preparing Before Creation

Identify four factors:

1. **Consumer:** a developer running Git, a repository-reading script, or a CI/CD tool.
2. **Action:** read-only code access, pushing, viewing pull requests, or controlling Pipelines.
3. **Resource boundary:** workspaces/repositories the account already has permission to access; you can restrict the token to a single workspace if that option is offered.
4. **Lifecycle:** expiration date, responsible owner, rotation plan, and revocation process.

Examples of manageable token names: `laptop-git-readwrite-2026q4` for a developer's machine or `ci-read-commits` for a tool that only fetches commit history. Never share one token across both a laptop and a runner; if one environment leaks it, scoping the blast radius becomes difficult.

### 3.2. Steps on Your Atlassian Account

1. Sign in to the Atlassian account that holds the required Bitbucket permissions.
2. Open the token management page at `https://id.atlassian.com/manage-profile/security/api-tokens`, or go to **Account settings → Security → Create and manage API tokens**.
3. Select **Create API token with scopes**.
4. Enter a name describing the intended purpose and choose an appropriate expiration date.
5. Select the **Bitbucket** application, then choose the exact **scopes** needed.
6. Review the details, create the token, and **copy it immediately into a secure secret store**. The token value is displayed only upon creation; afterward, you cannot view it again or edit the old token's scopes.

Per Atlassian account policy, an API token's lifetime can be selected between **1 and 365 days**. When new permissions are needed or a token expires, create a replacement token, update consumers, and revoke the old token. Never take screenshots, send via chat, or write tokens into source files to "reuse later."

### 3.3. Selecting Minimum Scopes

| Requirement | Bitbucket Cloud API Token Scopes | Notes |
| --- | --- | --- |
| `git clone`, `fetch`, `pull` over HTTPS | `read:repository:bitbucket` | Also requires appropriate repository read permissions. |
| Git HTTPS read and `push` | `read:repository:bitbucket` **and** `write:repository:bitbucket` | Write scope does not imply Read. Branch restrictions still apply. |
| GET commit list or code contents via REST API | `read:repository:bitbucket` | Check each endpoint's specific requirements. |
| GET PR list via REST API | `read:pullrequest:bitbucket` | Repository read scope **does not grant** pull request API read access. |
| Create/edit/approve/merge PR via API | `write:pullrequest:bitbucket` plus additional scopes per endpoint | Account permissions and merge checks still constrain operations. |
| View Pipelines status or logs | `read:pipeline:bitbucket` | No pipeline edit permission needed just to read results. |
| Run or control Pipelines via API | `write:pipeline:bitbucket` plus other required scopes | Write scope does not automatically grant Read. |

**Do not infer scopes from their names.** API token Read, Write, and Admin scopes can be independent; for example, `write:repository:bitbucket` does not automatically grant `read:repository:bitbucket`. The REST API documentation for the **specific endpoint** is the authoritative source for required scopes. Scopes restrict the token itself and do not replace account permissions on repositories, projects, workspaces, or branches.

## 4. Using an API Token with Git over HTTPS

### 4.1. Cloning a Repository and Entering the Token When Prompted

Suppose the learner has access to private repository `checkout-api` in workspace `acme-eng` and holds a token with `read:repository:bitbucket`.

```bash
git clone https://x-bitbucket-api-token-auth@bitbucket.org/acme-eng/checkout-api.git
cd checkout-api
git remote -v
```

Git or its credential helper may display a password prompt. **Enter the API token in the Password field**, not your Atlassian account password. The static username `x-bitbucket-api-token-auth` is supported by Bitbucket; if you do not use the static username, substitute your **exact, case-sensitive Bitbucket username**.

If your Git environment opens a browser or uses Git Credential Manager (GCM), follow the authentication flow provided by the credential manager. The goal is to store the token in the OS's secure credential vault rather than letting the token appear in command history or repository config files.

### 4.2. Updating the HTTPS Remote of an Already Cloned Repository

If a repository uses an unsuitable remote URL, replace it with an HTTPS URL **containing no token**:

```bash
git remote -v
git remote set-url origin https://x-bitbucket-api-token-auth@bitbucket.org/acme-eng/checkout-api.git
git remote -v
git fetch origin
```

`git remote -v` confirms no token appears in the URL. `git fetch origin` tests reading data from the remote; for private repositories, actual access must align with token scopes and account permissions.

If the remote uses SSH (`git@bitbucket.org:...`), Git will use an **SSH key**. To use an API token as shown here, the remote must be switched to **HTTPS**. Switching protocols is a configuration choice, not mandatory if the team already uses SSH keys securely in compliance with policy.

### 4.3. Pushing over HTTPS

To push commits/branches to Bitbucket, the token needs **both** `read:repository:bitbucket` and `write:repository:bitbucket`; the user must also hold Write permission and satisfy branch restrictions:

```bash
git switch -c feat/cart-validation
# Edit files and save changes before running the commands below
git add .
git commit -m "Validate cart before checkout"
git push -u origin feat/cart-validation
```

`git commit` runs locally; `git push` is what requires remote authentication. Having push permission on a token does not mean you can push directly to `main` if that branch is restricted. Pull requests, reviewers, merge checks, and code review workflows remain managed separately by Bitbucket.

### 4.4. Avoiding Token-Embedded URLs

**Never use** patterns like the following in internal guides, shared terminals, CI logs, or Git configs:

```text
# INSECURE ILLUSTRATION - DO NOT RUN
https://USERNAME:REAL_API_TOKEN@bitbucket.org/acme-eng/checkout-api.git
git remote set-url origin https://USERNAME:REAL_API_TOKEN@bitbucket.org/acme-eng/checkout-api.git
```

A token embedded directly in a URL can show up in `git remote -v`, `.git/config`, terminal history, build logs, error reports, or process monitoring tools. Although Atlassian documents certain cases of passing tokens in URLs from CI secret managers, that pattern should be evaluated case by case based on the runner and argument/log masking; never use it as a default on personal workstations.

On developer machines, prefer a **secure credential helper** (such as Git Credential Manager and the OS credential store); do not configure `credential.helper store`, which saves secrets in plaintext files. If entering the token interactively at prompts, never paste the token into the command line for convenience.

## 5. Calling the Bitbucket Cloud REST API with an API Token

The standard Bitbucket Cloud REST API base URL starts with:

```text
https://api.bitbucket.org/2.0/
```

Example endpoint retrieving the latest commits of a repository:

```http
GET /2.0/repositories/acme-eng/checkout-api/commits?pagelen=5 HTTP/1.1
Host: api.bitbucket.org
Accept: application/json
```

This is **GET List commits**. The response is typically JSON containing a `values` array and optionally a `next` link for pagination. Holding a token with `read:repository:bitbucket` is still insufficient if the account lacks read permission on the private repository.

### 5.1. Basic Authentication: Using the Atlassian Email

With Basic auth, the credential pair must be:

```text
username = Atlassian account email (e.g., dev@example.com)
password = API token with appropriate Bitbucket scopes
```

Command using `curl` (Bash, Git Bash, WSL, or macOS/Linux):

```bash
curl --user "dev@example.com" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/acme-eng/checkout-api/commits?pagelen=5"
```

When invoked without an inline password, `curl --user` prompts for the password; **enter the API token at the prompt**. On Windows PowerShell, use `curl.exe` instead of `curl` if `curl` is aliased to a PowerShell cmdlet. This example keeps the token off the command line. Do not replace `dev@example.com` with your Bitbucket username, token label, or an email address not linked to the token.

Basic auth sends a header formatted as `Authorization: Basic base64(email:token)`. **Base64 is only an encoding format, not encryption**; always use HTTPS and never print the Authorization header to logs.

### 5.2. Bearer Authentication: No Email Needed

The Bitbucket Cloud REST API also supports this header:

```http
Authorization: Bearer <API_TOKEN>
Accept: application/json
```

With Bearer auth, the token itself serves as the credential; no Atlassian email is placed in the header. When writing your own client, load the token from a secret store into the **HTTPS request header** rather than appending it to the URL. The Python 3 example below reads the token hidden via a prompt without printing it or passing it as a CLI argument:

```python
from getpass import getpass
from urllib.request import Request, urlopen
import json

api_token = getpass("Bitbucket API token: ")
url = (
    "https://api.bitbucket.org/2.0/repositories/"
    "acme-eng/checkout-api/commits?pagelen=5"
)
request = Request(
    url,
    headers={
        "Authorization": f"Bearer {api_token}",
        "Accept": "application/json",
    },
    method="GET",
)

with urlopen(request, timeout=15) as response:
    data = json.load(response)

for commit in data.get("values", []):
    print(commit.get("hash", "")[:12], commit.get("message", "").splitlines()[0])
```

This example is meant to **run on a learner's workstation**, assuming the repository exists and the token is valid; it is not a CI script. In CI, retrieve tokens from a secret manager or protected secret variables instead of interactive `getpass`. When paginating across pages, follow the returned `next` URL and verify the trusted HTTPS domain before forwarding headers containing the token.

### 5.3. How Basic Differs from Bearer

| Attribute | REST Basic Auth | REST Bearer Auth |
| --- | --- | --- |
| Header | `Authorization: Basic <base64(email:token)>` | `Authorization: Bearer <token>` |
| Atlassian email required? | Yes | No |
| Where does the token go? | Password portion of Basic auth | Bearer token value |
| Scopes and repository permissions | Still must be valid | Still must be valid |
| What to avoid | Writing `email:token` directly in commands or logs | Printing header values or leaking tokens in logs |

Do not infer from REST Bearer headers that the Git CLI over HTTPS automatically uses Bearer. Standard Git relies on HTTP credentials and credential helpers; the Git workflow in this lesson uses username + API token at the password prompt.

## 6. An API Token Is Not Equivalent to Every Access Token Type

Bitbucket Cloud provides multiple authentication options. Choose based on who owns the credential, which resources need access, and governance needs:

| Credential Type | Typical Scope and Owner | When to Consider |
| --- | --- | --- |
| **Atlassian account scoped API token** | Bound to a single Atlassian user; can restrict scopes and workspace. | Personal Git HTTPS, scripts, or tools acting under that user's permissions. |
| **Repository/project/workspace access token** | Bound to the corresponding Bitbucket Cloud resource level, with a **different** permission/scope system from personal API tokens. | Automated integrations needing a service identity or clear repository/project/workspace boundaries. |
| **OAuth access token** | Issued to an OAuth app/integration; has its own lifecycle and scopes. | User-authorized apps and multi-user integrations; Atlassian recommends OAuth where suitable. |
| **SSH key** | Key attached to an account or supported scope. | Git over SSH; not used directly for REST APIs. |
| **App password (Bitbucket Cloud)** | Deprecated legacy mechanism. | **Do not use for new integrations**; existing app passwords were disabled starting June 9, 2026. |
| **Personal access token (Bitbucket Data Center)** | Specific to self-managed Data Center instances. | Follow Data Center documentation and rules; do not apply Cloud steps verbatim. |

**Do not mix scope names.** For instance, personal API tokens use `read:repository:bitbucket`, whereas repository access tokens may use `repository`. The two credential types have different origins and authorization models; never copy scopes or usernames from one type to the other without checking documentation.

## 7. Using API Tokens in CI/CD and Team Integrations

On a personal workstation, interactive prompts and credential managers work well. In Bitbucket Pipelines, runners, or external automation tools, entering tokens manually is impractical. A sound workflow:

1. Define the task: clone only, push release branches, read PRs, update commit status, or trigger pipelines.
2. Prefer credentials bound to resource/app scopes with least privilege; if using a personal API token, ensure an owner is responsible for maintenance when that person's permissions change or they leave the organization.
3. Create a dedicated token for the integration, select exact scopes, set the shortest practical lifetime, and establish a rotation schedule.
4. Store it in a **secret manager or secured variable** provided by the CI/CD platform. Restrict who can view/edit variables, and prevent jobs running untrusted code from accessing high-privilege credentials.
5. Pass credentials only through tool-supported channels, ensuring they never print to logs, artifacts, or recorded commands.
6. When replacing a token, deploy the new token, verify the integration works, and then revoke the old token.

In Bitbucket Pipelines, distinguish **secured variables** from **runners**: a runner is simply the job execution environment and will not automatically protect a token if a script prints secrets to logs or writes them to disk. Similarly, webhooks typically require verifying incoming event authenticity at the receiving endpoint; an API token for calling REST APIs does not replace webhook verification controls.

For example, a reporting tool that only reads build statuses and commit lists should receive read scopes only, not `write:repository:bitbucket` or admin privileges. A bot pushing to release branches needs Git write access and must remain constrained by branch restrictions, automated tests, and code review.

## 8. Systematic Troubleshooting

### 8.1. Git HTTPS Errors

| Symptom | Common Cause | Check and Resolution |
| --- | --- | --- |
| `remote: Invalid username or password` | Using Atlassian password/legacy app password, wrong Bitbucket username, or stale cached credential. | Use a scoped API token, verify exact Bitbucket username or static username, and update the credential in your vault. |
| `git clone` succeeds but `git push` fails | Token only has Read scope or user lacks Write permission; possible branch restrictions. | Check both `read:repository:bitbucket` and `write:repository:bitbucket`, repo permissions, and target branch rules. |
| Git still tries SSH even after creating an API token | Remote URL is `git@bitbucket.org:...`. | Check `git remote -v`; if intending to use a token, switch the remote to HTTPS. |
| Same error persists after rotating token | Credential helper or Git GUI still caches the old token. | Delete **only the relevant** Bitbucket entry in Credential Manager/Keychain/credential helper, then re-authenticate. |
| Suddenly breaks after working previously | Token expired, revoked, account lost access, or repository renamed/moved workspace. | Check token expiration, account permissions, and remote URL; rotate token if needed. |

Use only commands that do not display secrets when checking:

```bash
git remote -v
git status
git fetch origin
```

Do not enable verbose HTTP tracing or share logs containing Authorization headers unless secret redaction is reliably in place. If a token was ever placed in a remote URL, replace the remote with a clean URL and treat the token as potentially exposed.

### 8.2. REST API Errors

| Code / Situation | Interpretation | Action |
| --- | --- | --- |
| **HTTP 401 Unauthorized** | Missing, wrong, expired credential, or incorrect Basic/Bearer format. | For Basic use **Atlassian email + API token**; for Bearer use the token. Check token validity and Bitbucket app selection. |
| **HTTP 403 Forbidden** | Authenticated, but missing scope or permission; possibly blocked by policy. | Check endpoint docs for required scopes and verify account/repository/branch permissions. |
| **HTTP 404 Not Found** | Wrong workspace/repo slug/path; private objects may be hidden from unauthorized users. | Verify URL and Read access using an authorized account; do not immediately assume the repository was deleted. |
| **HTTP 400 Bad Request** | Invalid request payload, parameters, or malformed JSON. | Verify HTTP method, body, query params, and endpoint docs. |
| **HTTP 429 Too Many Requests** | API rate limit reached. | Respect rate limit headers and implement retry backoff. |

When debugging, **never include real tokens or Authorization headers** in issue trackers, pull requests, support tickets, or shared logs. Collecting the method (Git/REST), redacted endpoint, HTTP status, expected scopes, timestamp, and masked token info is enough for most diagnostics.

## 9. Scenario Walkthrough

Suppose a team has a private repository `acme-eng/checkout-api`. Team member An needs to pull code locally, push a feature branch, and inspect the latest five commits via the REST API.

**Step 1 — Choose scopes.** An needs `read:repository:bitbucket` and `write:repository:bitbucket` for Git; `GET` commits reuses the Read permission. Because read and write permissions are distinct, add Write only if pushing is truly needed.

**Step 2 — Create the token.** An creates a token named `checkout-dev-https`, selects the Bitbucket app, the scopes above, and a reasonable expiration, then saves it into a personal credential manager/secret store. Never put the token into READMEs or repositories.

**Step 3 — Clone.**

```bash
git clone https://x-bitbucket-api-token-auth@bitbucket.org/acme-eng/checkout-api.git
cd checkout-api
```

An enters the token when Git prompts for a password.

**Step 4 — Create a branch and push.**

```bash
git switch -c feat/cart-validation
# After making the required file edits:
git add .
git commit -m "Add cart validation"
git push -u origin feat/cart-validation
```

If team policy requires review before merging, An opens a pull request in Bitbucket; an API token does not bypass reviews or merge checks.

**Step 5 — View commits via REST API.** An uses the **Atlassian email**, not the Bitbucket username, for Basic auth:

```bash
curl --user "an@example.com" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/acme-eng/checkout-api/commits?pagelen=5"
```

An enters the **same API token** at the prompt to read the output. If migrating to a script using Bearer auth, send the token in a protected HTTPS header without placing it in URLs or printing it to logs. Both examples succeed only if the token and account genuinely have repository permissions.

**Step 6 — End of lifecycle.** When no longer using the machine/tool or if potential exposure is detected, An opens the API tokens management page and revokes the corresponding token; Git and REST API calls using that token lose access. Expired tokens must be replaced in a controlled manner to avoid disrupting dependent tools.

## 10. What Not to Do

- Do not enter your **Atlassian account password** instead of an API token into Git HTTPS or REST Basic auth.
- Do not use your Atlassian email as the Git username when using an API token; likewise, do not use your Bitbucket username instead of your email for REST Basic auth.
- Do not assume Write scope includes Read scope; do not use unscoped tokens for Git/REST.
- Do not put tokens into Git remote URLs, source code, committed `.env` files, READMEs, pull requests, screenshots, or CI/CD logs.
- Do not hand personal tokens to teammates or share a single broad token across all jobs and runners.
- Do not use a Bitbucket Cloud API token to sign in to the web UI, and do not apply Cloud steps verbatim to Bitbucket Data Center.
- Do not leave legacy app passwords in automation configs: Bitbucket Cloud app passwords were disabled starting June 9, 2026.
- Do not treat a powerful token as a reason to skip branch restrictions, PR approvals, merge checks, tests, and least-privilege principles.

## 11. Self-Check

**Question 1.** You are using an API token in `git clone https://...`. Do you enter your Atlassian email or your Bitbucket username in the username field?  
**Answer:** Your Bitbucket username (case-sensitive) or the static username `x-bitbucket-api-token-auth`, and then enter the API token in the password field.

**Question 2.** You call `GET /2.0/repositories/{workspace}/{repo}/commits` using HTTP Basic. What is the username field?  
**Answer:** The Atlassian account email owning the API token; the password is the token. Do not use your Bitbucket username or token name.

**Question 3.** Is a token with only `write:repository:bitbucket` enough to `git clone` and `git push`?  
**Answer:** No. `git clone` requires `read:repository:bitbucket`; cloning and pushing require **both Read and Write**. The account must also have repository/branch permissions.

**Question 4.** Which REST API method can use a token without sending an Atlassian email in the header?  
**Answer:** Bearer auth with the `Authorization: Bearer <API_TOKEN>` header. HTTPS must be used and the header must not be leaked.

**Question 5.** Can an old Bitbucket Cloud app password be reused for a CI job in December 2026?  
**Answer:** No. Bitbucket Cloud app passwords were disabled on June 9, 2026; use a scoped API token or another supported authentication method.

**Question 6.** Why can a token with full Write scope still fail to push to `main`?  
**Answer:** Bitbucket also enforces account permissions and branch restrictions. The team may require pushing to a feature branch, opening a PR, and passing merge checks.

**Question 7.** A token was pasted into a remote URL and appeared in CI logs. Is deleting the URL from documentation enough?  
**Answer:** No. Treat the token as compromised, revoke/rotate it, update consumers, audit permissions, and handle logs/credentials containing the secret per incident response procedures.

## 12. Summary

**Git over HTTPS:** Bitbucket username or `x-bitbucket-api-token-auth` + API token entered at the password prompt. **REST Basic:** Atlassian email + API token. **REST Bearer:** token in the header, no email needed. All three require **matching scopes and resource permissions**, HTTPS transport, and secret protection throughout the token lifecycle. In organizations using Bitbucket to coordinate Git, PRs, code reviews, merge checks, and Pipelines, a token is solely an authentication mechanism: authorization and change-control policies continue to apply independently.

### Official References

- [Atlassian — Using API tokens (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/): usernames for Git HTTPS, emails for REST Basic, Bearer support.
- [Atlassian — Create an API token](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token/): creating scoped tokens.
- [Atlassian — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): list of scopes and independence between Read/Write/Admin permissions.
- [Atlassian — Manage API tokens for your Atlassian account](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/): lifetimes, management, and revoking tokens.
- [Atlassian — Bitbucket Cloud REST API: Commits](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commits/): GET list commits endpoint and permission scopes.
- [Atlassian — Revoke an app password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/): app password deprecation timeline on September 9, 2025 and June 9, 2026.
- [Atlassian — Using access tokens for a repository](https://support.atlassian.com/bitbucket-cloud/docs/using-access-tokens/): distinguishing repository access tokens from personal API tokens.
