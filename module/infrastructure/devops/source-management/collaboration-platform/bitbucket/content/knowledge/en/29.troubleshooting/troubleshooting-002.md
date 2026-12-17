# Troubleshooting HTTPS Errors Caused by Expired Tokens, Wrong Scopes, or Credential Cache

## Lesson Objectives

In the **COLLABORATION_BITBUCKET** module, development teams use Git over HTTPS to clone, fetch, pull, and push repositories on Bitbucket. Git CLI, Sourcetree, IDEs, Jenkins, and Bitbucket Pipelines can store credentials to authenticate automatically on subsequent runs.

When a token expires, is revoked, lacks required scopes, or Git continues sending an old cached credential, HTTPS operations commonly fail with messages such as **Authentication failed**, **Invalid credentials**, **401 Unauthorized**, or **403 Forbidden**. These errors may look similar, yet their root causes and resolutions differ.

This lesson focuses on three cause groups:

1. **Expired or revoked tokens:** the credential is no longer valid in Bitbucket.
2. **Wrong scope or wrong identity:** the token is valid, but lacks permission for the operation/repository, or the client uses the wrong username/authentication scheme.
3. **Credential cache:** Git Credential Manager, Windows Credential Manager, macOS Keychain, Linux Secret Service, or another helper continues returning an old credential.

After this lesson, you will be able to:

- Distinguish API tokens, access tokens, and HTTP access tokens across Bitbucket Cloud and Data Center.
- Identify the correct username and authentication scheme for each token type.
- Check expiry, revocation, token scopes, and effective user/service account permissions.
- Separate authentication errors from TLS, DNS, proxy, repository URL, branch permission, and merge check errors.
- Remove the exact old credential from Git helpers/caches and prompt Git to re-authenticate.
- Issue new tokens with least privilege, update consumers, test, and revoke old tokens safely.
- Build a runbook to troubleshoot incidents on developer machines, CI/CD, and production environments.

> **Scope and version:** Applies to Bitbucket Cloud and Bitbucket Data Center. Data Center examples reference 11.0 documentation; menu paths and token policies may vary in older versions. As of **December 15, 2026**, Bitbucket Cloud has retired App passwords: new ones could not be created since September 9, 2025, and remaining App passwords were disabled on June 9, 2026. Use API tokens or resource access tokens per current documentation. Hostnames, projects, repositories, usernames, and tokens in examples are fictitious. Never place real tokens in URLs, shell history, logs, screenshots, chat, or repositories.

## 1. Understanding the Git over HTTPS Authentication Flow

### 1.1. How Does Git Send Credentials?

When a remote uses HTTPS, Git needs credentials to send HTTP requests to Bitbucket. Git typically retrieves them from:

- A configured Git credential helper.
- Git Credential Manager (GCM).
- Windows Credential Manager.
- macOS Keychain.
- Linux Secret Service/libsecret or other helpers.
- A terminal prompt or IDE dialog.

Basic flow:

~~~mermaid
sequenceDiagram
    participant U as Developer / CI
    participant G as Git client
    participant H as Credential helper
    participant B as Bitbucket HTTPS
    U->>G: git fetch / pull / push
    G->>H: get credential for host/path
    H-->>G: stored username + token (if present)
    alt No matching credential
        G->>U: Prompt username and password/token
        U-->>G: Enter credential
    end
    G->>B: HTTPS request + Authorization
    B-->>G: Allow or reject
    alt Authentication succeeds
        G->>H: approve/store credential
    else Credential rejected
        G->>H: reject/erase credential
    end
    G-->>U: Git operation result
~~~

An old credential can be returned automatically. Therefore, generating a new token in Bitbucket is insufficient if Git continues sending the old token from its helper.

### 1.2. Distinguishing Authentication and Authorization

A Git operation may pass through multiple verification layers:

1. **Authentication:** Bitbucket identifies the user or access token.
2. **Token scope/permission:** is the token allowed to perform that type of operation?
3. **User/repository access:** does the identity have Read/Write permission on the project or repository?
4. **Branch restrictions:** is the user allowed to update the target branch?
5. **Server-side policy:** do hooks, merge checks, or other policies accept the change?

Example:

~~~text
git push origin feature/fix-timeout

Authentication:
  Token accepted

Token scope:
  Has repository write permission

Repository permission:
  User has Write

Branch policy:
  feature/fix-timeout allowed to push

Result:
  Push succeeds
~~~

If the token is valid but the user only has Read, the push still fails. If the user has Write but the branch is protected from direct pushes, creating a broader token will not resolve the error.

### 1.3. HTTPS Tokens Do Not Apply to SSH Remotes

Check the remote before modifying tokens:

~~~bash
git remote -v
~~~

HTTPS examples:

~~~text
https://bitbucket.org/workspace/orders-api.git
https://bitbucket.example.internal/scm/CORE/orders-api.git
~~~

SSH examples:

~~~text
git@bitbucket.org:workspace/orders-api.git
ssh://git@bitbucket.example.internal:7999/CORE/orders-api.git
~~~

If the remote starts with **git@** or **ssh://**, Git is using an SSH key/agent. Changing an HTTP token will not fix an SSH error. Switch to the corresponding SSH key, `known_hosts`, and SSH agent troubleshooting guide.

Note: `git remote -v` can expose a token if someone embedded it in the URL. Do not paste raw output into tickets/chat. If a credential appears in the URL, replace the URL with a secret-free form and evaluate revoking the exposed token.

## 2. Distinguishing Bitbucket Token Types

Naming and credential submission differ between Cloud and Data Center. Do not apply a single username/authentication pattern across all tokens.

### 2.1. Bitbucket Cloud: User-Bound Atlassian Account API Tokens

An API token is tied to a user account with scopes chosen at creation. It can be used for Git HTTPS and REST APIs.

**For Git CLI:**

- Username is the account's Bitbucket username, not the Atlassian login email.
- The username is case-sensitive and must match the value in Bitbucket account settings exactly.
- The API token is entered at the Password prompt.
- Static usernames **x-bitbucket-api-token-auth** or **x-token-auth** may be used per Atlassian's Git documentation.

Basic scopes:

| Git operation | Required scope |
| --- | --- |
| Clone/fetch/pull | **read:repository:bitbucket** |
| Clone and push | **read:repository:bitbucket** + **write:repository:bitbucket** |

A Pull Request scope does not grant repository read access. A **write:pullrequest:bitbucket** scope does not replace **write:repository:bitbucket**.

**For REST API:** Atlassian API tokens use the Atlassian account email with the token for Basic authentication, or Bearer authentication per API documentation. Do not confuse the Git username with the email used for API Basic authentication.

### 2.2. Bitbucket Cloud: Repository/Project/Workspace Access Tokens

These tokens are bound to a resource rather than a user account:

| Token type | Access scope |
| --- | --- |
| Repository access token | One repository |
| Project access token | One project and repositories within that project |
| Workspace access token | Workspace and projects/repositories within token scope |

These tokens have dedicated scopes, can have an expiry, and are designed for a specific integration or automation. Project and workspace access tokens require Bitbucket Cloud Premium; repository access tokens are managed at the repository level.

For Git CLI:

- Username is **x-token-auth**.
- Password is the access token.
- Git needs Repository Read (**repository**) to read and Repository Write (**repository:write**) to push.
- The token cannot access repositories/projects/workspaces outside its created scope.

Example clone with prompt:

~~~bash
git clone https://x-token-auth@bitbucket.org/<workspace>/<repository>.git
~~~

When Git prompts for Password, enter the resource access token. Never place the token directly inside the remote URL in `.git/config` without an appropriate secret injection mechanism.

Some resource access tokens provide a bot email to associate Git operations with the token. When required by Atlassian, use the bot email displayed on the token page:

~~~bash
git config user.email "<bot_email>"
~~~

This is a bot email tied to the token, configured as Git `user.email` so Git operations associate with the token; it is neither a Basic authentication username nor a developer's Atlassian account email.

### 2.3. Bitbucket Data Center: Personal HTTP Access Token

In Bitbucket Data Center, users can create a **personal HTTP access token** and use it in place of a password when Git connects over HTTPS.

Example:

~~~bash
git clone https://<username>@bitbucket.example.internal/scm/CORE/orders-api.git
~~~

When Git prompts:

- Username: Data Center username.
- Password: personal HTTP access token.

The token cannot be used to log in to the web UI. Token permissions are bounded by the user's permissions and the permissions granted to the token. Select the minimum permissions needed for the task.

Expiry:

- Users can set an expiry when creating the token.
- System administrators can enforce mandatory token expiry and cap the maximum number of days.
- Once an expiry is set, the expiration date cannot be edited after creation.
- Admins can adjust permissions or revoke a user's token per governance procedures.

### 2.4. Bitbucket Data Center: Project/Repository HTTP Access Token

Project/repository HTTP access tokens are created for teams or automation at the project/repository level instead of an individual user.

According to Bitbucket Data Center 11.0 documentation, project/repository tokens use **Bearer authentication** for Git and REST APIs; do not send them as **username:token** Basic authentication.

Git example:

~~~bash
git -c http.extraHeader="Authorization: Bearer <TOKEN>" ls-remote https://bitbucket.example.internal/scm/CORE/orders-api.git
~~~

REST API example:

~~~bash
curl -H "Authorization: Bearer <TOKEN>" https://bitbucket.example.internal/rest/api/latest/projects/CORE/repos/orders-api
~~~

Do not substitute `<TOKEN>` with a real value in commands saved to shell history or tickets. The examples above only illustrate the header to send; in automation, inject the token from a secret manager into a temporary process configuration, do not write `http.extraHeader` into repository/global Git config, and do not expose secrets in process arguments or runner logs.

**Git LFS note:** Data Center 11.0 documentation notes a known issue using Bearer authentication with Git LFS and recommends Basic authentication for LFS workflows. If a repository uses LFS, check which token/authentication types are supported by your version; a personal HTTP access token may be the more appropriate choice.

### 2.5. Token Identification Matrix

| Environment | Token type | Username in Git HTTPS | Password/Authorization |
| --- | --- | --- | --- |
| Cloud | User API token | Exact Bitbucket username or supported static username | API token at Password prompt |
| Cloud | Repo/project/workspace access token | **x-token-auth** | Resource access token at Password prompt |
| Data Center | Personal HTTP access token | Data Center username | Personal token at Password prompt |
| Data Center | Project/repository HTTP token | No Basic username | Authorization: Bearer token |

Using the wrong token pattern—such as sending a Data Center project token as a Basic user token—causes the server to return authentication errors even if the token has not expired.

## 3. Important Cloud Token Changes in 2026

### 3.1. App Passwords Are Retired

Atlassian replaced App passwords with API tokens:

- Effective **September 9, 2025**, new App passwords could no longer be created.
- Effective **June 9, 2026**, existing App passwords were disabled.

As of December 15, 2026, if any script or IDE still uses an App password, replace it with an appropriate API token or resource access token. Do not try to create a new App password or keep using an old one.

### 3.2. API Tokens Have Expiry

Per Atlassian API token management documentation:

- New tokens expire after one year by default.
- At creation, an expiry between 1 and 365 days can be selected.
- API tokens created prior to December 15, 2024 had a one-year lifetime applied during 2025; that cohort expired between March 14 and May 12, 2026.

If an integration suddenly stops working in 2026, inspect older tokens before modifying pipelines or repository permissions.

### 3.3. Tokens Cannot Be Retrieved After Creation

API tokens and resource access tokens display their secret only once at creation/rotation. If a secret is lost, there is no way to view the old value. Create/rotate a new token, update consumers, and revoke the old token after confirming the cutover.

Do not share one token across multiple systems. Separate tokens by application, environment, and scope so a single integration can be revoked without disrupting others.

## 4. Identifying Errors from Messages

Messages from Git, IDEs, or reverse proxies may omit the full HTTP response. The table below is a diagnostic guide, not an absolute rule for all versions.

| Symptom | Common cause group | First verification step |
| --- | --- | --- |
| **Authentication failed** | Expired/revoked token, wrong username/token, or stale credential cache | Verify token and clear old credential |
| **401 Unauthorized** | Server rejected credential or invalid token | Check expiry, revocation, username, and auth scheme |
| **403 Forbidden** | Token/user recognized but insufficient scope/permission or policy block | Check scopes, repository permissions, IP/security policy |
| **404 Not Found** | Wrong workspace/project/repository slug or private repo hidden from unauthorized user | Verify remote URL and read permission |
| **Repository not found** | Wrong URL or current identity lacks read access | Open repo in web UI with same account and compare URL |
| **pre-receive hook declined** | Server-side hook, branch restriction, or policy rejected push | Check branch policy/hook; do not create a broader token |
| **not authorized to push** | Missing repository Write, write scope, or branch permission | Check user/token permissions and branch rules |
| **SSL certificate problem** | CA/certificate chain or TLS proxy | Check trust store/certificates |
| **Could not resolve host** | DNS or wrong hostname | Check URL/DNS |
| **Failed to connect / timeout** | Network, firewall, proxy, service availability | Check HTTPS connectivity |
| **429 Too Many Requests** | Rate limit or throttling | Check Retry-After and request frequency |

**Do not infer token expiration solely from a 403.** A token may be valid while lacking permission. Conversely, some Git servers/proxies return generic messages for multiple failures. When needed, inspect server logs, audit logs, reverse proxy logs, or REST endpoint responses using the same credential.

## 5. Ordered Diagnostic Procedure

### 5.1. Step 1 — Confirm Remote and Connection Type

Inside the repository:

~~~bash
git remote -v
git config --show-origin --get-all credential.helper
git config --show-origin --get credential.useHttpPath
git --version
~~~

Check:

- Whether the remote is HTTPS or SSH.
- Whether the host is Bitbucket Cloud or Data Center.
- Whether the workspace/project/repository slug is accurate.
- Whether a Data Center URL has the proper `/scm/` context path and port.
- Whether a token/password is embedded in the URL.
- Which helper Git uses and whether it stores credentials by host or by path.

Do not share `git remote -v` output if the URL contains a credential. Replace sensitive parts with **<REDACTED>** before sharing.

### 5.2. Step 2 — Separate Network/TLS Errors from Authentication Errors

Test the HTTPS endpoint with a browser or HTTP tool in an authorized environment:

~~~bash
curl -I https://bitbucket.org
~~~

For Data Center, substitute the instance's actual base URL.

If the error is DNS, TCP timeout, proxy, or certificate chain, resolve the network/TLS layer first. A new token cannot fix a certificate error.

Do not disable TLS verification using commands like:

~~~bash
git config --global http.sslVerify false
~~~

Do not enable **GIT_SSL_NO_VERIFY** as a "quick fix." Disabling certificate checks allows Git to send credentials to a spoofed endpoint.

### 5.3. Step 3 — Inspect the Token at the Management Console

Identify token name/ID and owner, token type, creation/expiry dates, revoked/active status, resource scope, scopes/permissions, active consumers, and whether the credential was recently rotated.

If the token is expired or revoked, stop retrying repeatedly. Create or rotate the token with the proper type and update consumers.

### 5.4. Step 4 — Verify Scopes and Identity Permissions

Verify four conditions:

1. Does the token carry the scope for the Git operation?
2. Is the token bound to the right resource scope?
3. Does the user or access token have permissions on the repository?
4. Does the target branch have a policy blocking the operation?

Examples:

~~~text
Scenario A:
  Cloud API token has read:repository:bitbucket
  git ls-remote succeeds
  git push fails

Explanation:
  Read scope suffices to read refs.
  Push additionally requires write:repository:bitbucket.
~~~

~~~text
Scenario B:
  Cloud repository access token has Repository Read + Write
  Token created for orders-api
  Git push to payments-api fails

Explanation:
  Operation scopes are correct, but the token lacks resource scope for payments-api.
~~~

### 5.5. Step 5 — Clear Stale Credential Cache

If the token in Bitbucket is valid yet Git still reports authentication failure, remove the old credential by host and username.

Do not wipe every credential on the machine if only one repository is failing. Identify the helper and storage scope first.

### 5.6. Step 6 — Re-Test with a Read-Only Operation

Run:

~~~bash
git ls-remote origin
~~~

If the command returns refs without authentication errors, Git has authenticated and has read permission on the repository.

Next run:

~~~bash
git fetch origin
~~~

If read operations succeed while push fails, check Write scope, repository permissions, branch restrictions, and server-side hooks.

Never test a new token with a production push. Use a sandbox repository or an authorized test branch.

## 6. Handling Expired or Revoked Tokens

### 6.1. Cloud API Token

Steps:

1. Sign in to the Atlassian account in a browser.
2. Open **Account settings → Security → Create and manage API tokens**.
3. Choose an API token with scopes.
4. Create a new token with a descriptive name for the app and environment, e.g., **orders-api-local-dev**.
5. Choose an expiry matching rotation policy; do not pick a longer lifetime than needed.
6. Select Bitbucket and the required scopes.
7. Copy the secret once and store it in a password manager/secret manager.
8. Update Git Credential Manager or the CI secret store.
9. Test clone/fetch/push in a sandbox.
10. Revoke the old token after all consumers have migrated.

For Git, enter the exact Bitbucket username (case-sensitive) and the token at the Password prompt. For REST API, use the Atlassian account email per API documentation.

### 6.2. Cloud Resource Access Token

Tokens bound to a repository/project/workspace can be rotated from the resource's access token management page.

Procedure:

1. Open the resource's Access tokens page.
2. Identify the token and its consumers.
3. Choose Rotate per the UI workflow.
4. Save the new secret immediately when displayed.
5. Update CI/CD, automation, and credential helpers.
6. Run read/write tests.
7. Confirm no consumers remain on the old value.

A resource access token cannot access resources outside its created scope. If automation requires multiple repositories, consider a project/workspace token with least-privilege scopes on an eligible plan, or use separate tokens per repository.

### 6.3. Data Center Personal HTTP Access Token

For Bitbucket Data Center:

1. Open **Profile picture → Manage account → HTTP access tokens**.
2. Check token expiry and permissions.
3. If expired, create a new token with minimum permissions.
4. If an expiry date was set, the old token's expiration date cannot be changed.
5. Update credential helper/CI secrets.
6. Test Git HTTPS.
7. Revoke the old token once no consumers rely on it.

If a user does not see the token menu or cannot create tokens, check policy/version/license and account permissions with the Bitbucket administrator.

### 6.4. Data Center Project/Repository Token

Project Admins or Repository Admins manage tokens at:

- **Project settings → HTTP access tokens**, or
- **Repository settings → HTTP access tokens**.

Verify token validity, expiry, permissions, and resource scope. Create/rotate a new token with least privilege. For Git/API, use Bearer authentication per version 11.0 documentation; do not use a personal username with a project/repository token under Basic authentication.

### 6.5. Exposed or Suspected Compromised Tokens

If a token is leaked in a remote URL, shell history, CI log, screenshot, or repository:

1. Revoke the token immediately per incident procedure.
2. Identify the host, account, resource, and token scope.
3. Check audit/access logs for the relevant time window.
4. Identify repositories, pipelines, webhooks, and deployments potentially affected.
5. Generate a replacement token with minimal scopes.
6. Update secret stores and consumers.
7. Inspect Git history/logs to locate where the secret appeared.
8. Perform secret removal and incident reporting per organizational procedures.

Removing a token from a remote URL does not invalidate the old token. The exposed token must be revoked.

## 7. Fixing Wrong Scopes or Wrong Permissions

### 7.1. Cloud API Token: Scopes by Task

| Git operation | Relevant minimal scope |
| --- | --- |
| Clone | **read:repository:bitbucket** |
| Fetch/pull | **read:repository:bitbucket** |
| Push | **read:repository:bitbucket** + **write:repository:bitbucket** |

Independent scopes:

| Scope | Effect | Does not replace |
| --- | --- | --- |
| **read:pullrequest:bitbucket** | View PRs and comments per scope | **read:repository:bitbucket** |
| **write:pullrequest:bitbucket** | Create/update/approve/decline/merge PRs per scope | **write:repository:bitbucket** |
| **read:pipeline:bitbucket** | Read pipeline data | **read:repository:bitbucket** |
| **write:pipeline:bitbucket** | Run pipelines and send test/Code Insights data | **write:repository:bitbucket** |

Do not grant all scopes just to fix a single Git error. Add only the required scope and re-test.

### 7.2. Cloud Resource Access Token: Both Scope and Resource Matter

For Git CLI read/write, an access token needs:

- Repository Read (**repository**).
- Repository Write (**repository:write**) if pushing.

Then check whether the token was created at the repository, project, or workspace level. A repository token accesses only that repository. A project token accesses only that project and its repositories. A workspace token accesses that workspace within granted permissions.

### 7.3. Data Center Personal Token: Cannot Exceed User Permissions

A personal HTTP access token is bounded by both the user and the token's permissions. If a user lacks Repository Write, creating a token with Write does not turn the user into a Repository Admin.

Check whether the user is still active, has Read/Write on the project/repository, whether the token was granted the right permissions, whether project/repository access changed recently, and whether external directories/LDAP/SSO sync users/groups accurately.

### 7.4. Data Center Project/Repository Token

Team tokens must carry permissions matching their scope:

- Project tokens can inherit repository permissions from project permissions.
- Repository tokens are scoped solely to the repository where created.
- Repository tokens cannot be assigned project-level permissions.
- A token's repository permission cannot be lower than its project permission in documented supported combinations.

If a token has the right scope yet operations are still denied, inspect project permissions and repository permissions rather than adjusting only the token.

### 7.5. Push Blocked by Branch Permissions or Merge Policy

If **git ls-remote** and **git fetch** succeed while **git push** is rejected:

1. Verify the token has Write scope.
2. Verify the user/token has Repository Write.
3. Check whether the target branch has *Prevent changes without a pull request* or a similar restriction.
4. Check server-side hooks and repository policies.
5. Use a PR workflow if direct push is forbidden.

Do not elevate a token to Admin to bypass branch policies. Branch permissions and merge checks protect the code change workflow.

## 8. Handling Credential Cache on Windows, macOS, and Linux

### 8.1. Inspect Git Credential Helpers

Run inside the repository:

~~~bash
git config --show-origin --get-all credential.helper
git config --show-origin --get credential.useHttpPath
~~~

Common results:

| Helper | Storage location |
| --- | --- |
| **manager** or **manager-core** | Git Credential Manager and OS credential store |
| **osxkeychain** | macOS Keychain |
| **libsecret** | Linux Secret Service/keyring |
| **cache** | Memory of the credential-cache daemon |
| **store** | Credential file on disk; may store plaintext |

If multiple helpers exist, Git may invoke several in sequence. **git credential reject** sends a deletion request to configured helpers.

### 8.2. Remove Credentials by Host Using Git

**PowerShell on Windows:**

For a Bitbucket Cloud access token using **x-token-auth**:

~~~powershell
@"
protocol=https
host=bitbucket.org
username=x-token-auth

"@ | git credential reject
~~~

For a user-bound API token, replace username with the exact Bitbucket username:

~~~powershell
@"
protocol=https
host=bitbucket.org
username=<bitbucket_username>

"@ | git credential reject
~~~

For Data Center, replace host and username:

~~~powershell
@"
protocol=https
host=bitbucket.example.internal
username=<dc_username>

"@ | git credential reject
~~~

**macOS/Linux:**

~~~bash
printf 'protocol=https\nhost=bitbucket.org\nusername=x-token-auth\n\n' | git credential reject
~~~

Substitute the host and username per the actual remote.

If **credential.useHttpPath=true**, credentials are keyed by path. To clear a specific repository, include the path line:

~~~text
path=scm/CORE/orders-api.git
~~~

If **credential.useHttpPath** is false, helpers may store credentials by host rather than per repository. When multiple accounts share one host, verify scope before deleting.

### 8.3. Clear In-Memory Cache

If Git uses **credential.helper cache**, run:

~~~bash
git credential-cache exit
~~~

This terminates the cache daemon and clears credentials held in that daemon's memory. It does not revoke tokens in Bitbucket and does not necessarily clear credentials stored in GCM/Keychain/Windows Credential Manager.

### 8.4. Windows Credential Manager

1. Open **Control Panel → User Accounts → Credential Manager**.
2. Select **Windows Credentials**.
3. Locate credentials associated with **bitbucket.org** or the Data Center hostname.
4. Identify the right account/host.
5. Remove the old entry.
6. Re-run **git ls-remote origin** so Git prompts for the new credential.

If using GCM, **git credential reject** can ask the helper to remove the matching credential. Avoid removing entries for other accounts if the machine uses multiple Bitbucket accounts.

### 8.5. macOS Keychain

1. Open **Keychain Access**.
2. Search for **bitbucket.org** or the Data Center hostname.
3. Inspect the Internet password and corresponding account.
4. Delete the old entry to be replaced.
5. Re-run a Git operation to enter the new token.

### 8.6. Linux Secret Service/libsecret or GCM

Credentials may reside in GNOME Keyring, KDE Wallet, Secret Service, or GCM's credential store.

- Identify the helper from **git config --show-origin --get-all credential.helper**.
- Remove the exact host/account entry in the active password manager.
- Or run **git credential reject** with the exact protocol/host/username.
- Re-run **git ls-remote origin**.

Do not wipe the entire keyring to troubleshoot a single Bitbucket token.

### 8.7. If Git Does Not Prompt After Removal

Check whether the IDE, Sourcetree, or terminal uses a separate helper. Try a read operation in a fresh terminal, or temporarily bypass helpers for a single test:

~~~bash
git -c credential.helper= ls-remote origin
~~~

This tells Git not to use any configured helper for that single invocation. Git may re-prompt depending on terminal and askpass configuration.

Do not use **git credential fill** to test by printing credentials to the screen; that command can output the username/password/token.

### 8.8. Multiple Accounts on the Same Host

If multiple Atlassian accounts share **bitbucket.org** on one machine, Git may reuse an old host-level credential for a different repository.

In a repository that needs credentials separated by URL path:

~~~bash
git config credential.useHttpPath true
~~~

This setting applies to the local repository. Then clear the old credential by host/path and re-authenticate. Assess impact before changing global configuration across all repositories on the machine.

## 9. Safely Fixing Remote URLs

### 9.1. Strip Tokens from URLs

Never store tokens in the form:

~~~text
https://username:secret-token@bitbucket.org/workspace/repository.git
~~~

If a remote already contains a token, replace it with a secret-free URL:

~~~bash
# Cloud user-bound API token:
git remote set-url origin https://<bitbucket_username>@bitbucket.org/<workspace>/<repository>.git

# Cloud resource access token:
git remote set-url origin https://x-token-auth@bitbucket.org/<workspace>/<repository>.git

# Data Center personal HTTP token:
git remote set-url origin https://<dc_username>@bitbucket.example.internal/scm/CORE/orders-api.git
~~~

Git will prompt for the token or retrieve the new token from the credential helper.

### 9.2. Do Not Store Tokens Long-Term via Git Config

Do not run:

~~~bash
git config --global credential.helper store
~~~

as a "quick fix" on machines holding sensitive data. The **store** helper saves credentials on disk in readable form. Prefer Git Credential Manager or the OS keychain/secret service.

Never write tokens into **.git/config**, **.git-credentials**, **.bash_history**, PowerShell history, or shared scripts.

## 10. Testing After Remediation

### 10.1. Read Tests

~~~bash
git ls-remote origin
git fetch origin
~~~

Expected result:

- Git no longer sends the old credential.
- The token is accepted.
- Refs are read.
- No authentication/TLS/network errors occur.

### 10.2. Write Permission Test on Sandbox

If push permissions must be confirmed, use a sandbox repository or an approved test branch. You can pre-check with dry-run:

~~~bash
git push --dry-run origin HEAD:refs/heads/auth-check
~~~

Dry-run validates the push request without updating the ref. However, server policies/hooks and Git version behavior may differ; do not treat dry-run as a complete substitute for an approved sandbox test.

### 10.3. Testing the API Independently of Git Helpers

For a Cloud user API token, use the Atlassian account email for API Basic authentication. To avoid saving the token in command history, let `curl` prompt for the password:

~~~bash
curl --user "<atlassian_email>" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/<workspace>/<repository>"
~~~

For a Data Center personal HTTP access token:

~~~bash
curl --user "<dc_username>" \
  --header "Accept: application/json" \
  "https://bitbucket.example.internal/rest/api/latest/projects/CORE/repos/orders-api"
~~~

For resource/project/repository tokens, use Bearer authentication per token type and version. When the API test succeeds while Git still fails, focus on the Git credential helper, remote URL, and Git client's auth scheme.

## 11. Troubleshooting Matrix by Scenario

| Scenario | Symptom | Possible cause | Resolution |
| --- | --- | --- | --- |
| Token expired | Previously worked, then 401 one day | Expiry policy or token lifetime | Create/rotate token and update consumers |
| Token revoked | Multiple machines/jobs fail simultaneously | Admin/user revocation or incident response | Create new token; update all consumers |
| Old App password | Cloud Git stopped authenticating after 09/06/2026 | App passwords were disabled | Migrate to API token/access token |
| Wrong Cloud username | Token valid yet 401 | Email used instead of Bitbucket username, or wrong case | Use exact Bitbucket username or supported static username |
| Wrong auth scheme | Resource-bound token sent as user token | Wrong username/Basic/Bearer | Use x-token-auth for Cloud resource token; Bearer for DC project/repo token |
| Missing read scope | Clone/fetch rejected | No repository read scope | Add minimal read scope |
| Missing write scope | Fetch works, push fails | Read scope only | Add write scope if workflow permits |
| Token wrong resource | Repo A token used on repo B | Resource boundary mismatch | Create token for the right repository/project/workspace |
| User lacks Write | Token valid yet push rejected | Missing repository permission | Grant permission to right user/group per policy |
| Protected branch | Only push to main rejected | Branch permissions/hooks | Open a PR per workflow |
| Stale credential cache | New token created yet Git does not prompt | GCM/Keychain/helper returns old token | `git credential reject`, delete entry or clear cache |
| Multiple accounts on one host | Repo A works, repo B uses wrong account | Shared host-level credential | Use right username and consider `credential.useHttpPath` |
| Remote URL holds old secret | Every attempt still sends old token | Token embedded in URL | Remove secret from URL, revoke if exposed |
| SSH remote | HTTPS tokens have no effect | Remote uses SSH | Check SSH key/agent/known_hosts |
| SSL certificate error | Git reports CA/certificate error | Trust chain or TLS proxy | Install proper CA, fix proxy/certificate |
| Repository 404 | Web UI and Git differ | Wrong slug or user lacks access | Verify URL and identity |
| DC Bearer + LFS error | Regular Git works but LFS fails | Known Bearer/LFS issue | Consider Basic with personal token or version-supported option |
| Proxy strips Authorization | Browser works but Git HTTPS fails | Reverse proxy/WAF does not forward header | Check proxy config and logs |
| CI fails only on runner | Local works, pipeline fails | Secret variable not updated or runner uses different cache | Update secret at right scope and test runner |

## 12. Token Operations Workflow for Developers and CI/CD

### 12.1. Token Issuance Rules

- One token per integration or service account.
- Minimal scopes for the exact operation.
- Scope down to repository/project/workspace whenever possible.
- Set expiry per rotation policy.
- Record owner, purpose, consumer, expiry, and secret storage location.
- Do not use an employee's personal token for long-lived automation when a resource access token/service account is more appropriate.
- Do not share tokens across developers or across dev/test/prod environments.

### 12.2. Zero-Downtime Rotation Flow

~~~mermaid
flowchart TD
    A["Identify expiring token"] --> B["Create or rotate new token"]
    B --> C["Save new secret in secret manager"]
    C --> D["Update CI / IDE / automation"]
    D --> E["Test read and write in sandbox"]
    E --> F{"All consumers working?"}
    F -->|No| G["Keep old token if still valid; investigate failing consumer"]
    G --> D
    F -->|Yes| H["Revoke old token"]
    H --> I["Update inventory and expiry reminder"]
~~~

If a token is exposed, revoke immediately per incident process; do not wait for normal rotation completion.

### 12.3. CI/CD and Bitbucket Pipelines

When a pipeline hits a token error:

1. Determine whether the pipeline uses a workspace, repository, or project token.
2. Check the secret variable at the right scope.
3. Check whether a secured variable was renamed or deleted.
4. Check token expiry and scopes.
5. Check whether the runner pulls the right secret environment.
6. Check the Git remote URL inside the pipeline.
7. Check credential helper/cache inside self-hosted runners.
8. Re-test with a pipeline that does not alter production.
9. Scrub the token from logs if exposed; revoke the token.
10. Record owner and next rotation date.

Never echo secrets to debug:

~~~bash
# Do not do this:
echo "$BITBUCKET_TOKEN"

# Check presence without printing value:
test -n "$BITBUCKET_TOKEN" && echo "Token variable is present"
~~~

### 12.4. Tracking Expiry

Maintain an inventory:

| Field | Example |
| --- | --- |
| Token ID/name | orders-ci-read |
| Token type | Cloud repository access token |
| Owner | CI Platform |
| Resource | CORE/orders-api |
| Scope | Repository Read |
| Consumer | Jenkins production |
| Secret reference | vault/bitbucket/orders-ci-read |
| Created date | 2026-10-01 |
| Expiry date | 2027-03-01 |
| Rotation owner | platform-oncall |
| Last verified | 2026-12-10 |
| Status | Active |

Never store the token secret in the inventory. Use automation/alerting to notify owners ahead of expiry with enough lead time to test and update consumers.

## 13. Troubleshooting Runbooks

### 13.1. Developer Runbook

1. Confirm the remote uses HTTPS.
2. Confirm hostname and repository slug.
3. Identify the token type and correct username.
4. Check that the token is unexpired and unrevoked.
5. Confirm matching read/write scopes.
6. Clear old credentials by host/username.
7. Run `git ls-remote origin`.
8. If read succeeds while push fails, check Write permission/branch policy.
9. If TLS/network fails, hand off to the network/platform team.
10. If the token is exposed, revoke and notify Security/owner.

### 13.2. Bitbucket Administrator Runbook

1. Collect host, version, project/repository, account, and timestamp.
2. Check token state/expiry/revocation in the management console.
3. Check user/project/repository permissions.
4. Check token scope and resource boundary.
5. Check branch permissions and server-side hooks.
6. Check reverse proxy, SSO, WAF, IP allowlist, and Authorization header forwarding.
7. Check application/access logs by request ID and timestamp.
8. Determine whether credential caching exists only on the client or also on runners/IDEs.
9. Coordinate token issuance/rotation with the owner.
10. Verify with read tests and sandbox write tests.
11. Record incident root cause, impact scope, and preventive actions.

### 13.3. Information to Provide on Escalation

Provide redacted information:

- Bitbucket Cloud or Data Center; version/build if Data Center.
- Redacted hostname and remote path.
- Git version, OS, and IDE/runner.
- Failing operation: clone, fetch, pull, or push.
- Timestamp and timezone.
- HTTP status or Git error message.
- Token type, expiry status, and scope names (do not send the token).
- Partially masked username/service account if needed.
- Active credential helper.
- Results of `git ls-remote` and API test.
- Results of clearing credential cache.
- Whether proxy, SSO, VPN, or self-hosted runner is involved.

Never send tokens, passwords, Authorization headers, cookies, private SSH keys, or outputs containing secrets.

## 14. Lab A — Fixing an Expired Cloud API Token

**Use a sandbox repository or authorized lab account.**

### Context

~~~text
Host: bitbucket.org
Workspace: learning-lab
Repository: orders-api

Developer:
  Bitbucket username: dev-lab

Token:
  Type: Atlassian API token
  Expiry: expired
  Old credential: still cached in Git Credential Manager

Symptom:
  git fetch origin
  fatal: Authentication failed
~~~

### Tasks

1. Explain why a successful web login does not prove the Git token is still valid.
2. Create a new API token with read scope.
3. Verify the exact case-sensitive Bitbucket username.
4. Add write scope if the lab requires pushing.
5. Clear the old credential by host/username.
6. Update the remote URL without secrets.
7. Run `git ls-remote origin` and `git fetch origin`.
8. Test pushing to a sandbox branch.
9. Revoke the old token.
10. Record expiry and owner in the inventory.

**Passing criteria:** No App password used, no token embedded in URL, and able to explain why read scope differs from write scope.

## 15. Lab B — Wrong Scope and Wrong Token Type

### Context

~~~text
Bitbucket Cloud:
  Repository: platform/orders-api
  Token type: Repository access token
  Token permissions: Repository Read
  Git remote: HTTPS

Result:
  git ls-remote origin -> success
  git push origin feature/test -> authentication/permission failure
~~~

### Tasks

1. Explain why the read operation succeeded.
2. Identify the missing scope for push.
3. Verify the token matches the right repository resource.
4. Add Repository Write or rotate the token with required scopes.
5. Confirm the username in the Git URL is `x-token-auth`.
6. Check repository permissions and branch policy.
7. Test push in sandbox.
8. Record scopes and consumers.

**Passing criteria:** Neither workspace-wide token nor Admin granted just to fix a single repository push failure.

## 16. Lab C — Credential Cache on Windows and Data Center

### Context

~~~text
Bitbucket Data Center:
  Host: bitbucket.example.internal
  Repository: CORE/orders-api
  User: alice
  Token: newly created personal HTTP access token

Developer machine:
  Windows
  Git Credential Manager
  Credential Manager still holds old token
  Remote uses HTTPS
~~~

### Tasks

1. Check the remote URL and confirm HTTPS.
2. Check `credential.helper`.
3. Verify the new token is unexpired and has appropriate Read/Write.
4. Run `git credential reject` with the right host and username.
5. Check Windows Credential Manager.
6. Re-run `git ls-remote origin`.
7. Enter the new token at the Password prompt.
8. If fetch succeeds but push is blocked, check repository permissions/branch restrictions.
9. If the repository uses LFS, verify the authentication scheme matches the Data Center version.
10. Record results and instruct the user not to share tokens.

**Passing criteria:** Distinguish a valid new token from a stale credential returned by the helper.

## 17. Self-Check Questions

1. What does a Git credential helper do?
2. Why is creating a new token insufficient if Git still uses an old cache?
3. How does an HTTPS remote differ from an SSH remote?
4. Can a token be used to log in to the Bitbucket web UI?
5. What username does a Cloud API token use when Git CLI authenticates?
6. Why must the Bitbucket username match exact casing?
7. Which scope does a Cloud API token need to clone?
8. Which additional scope does a Cloud API token need to push?
9. Does `read:pullrequest:bitbucket` replace the repository read scope?
10. How does a Cloud resource access token differ from a user API token?
11. Where is a repository access token bounded?
12. Which plan does a project/workspace access token require per current documentation?
13. Which username does a Cloud resource access token use in Git HTTPS?
14. How is a Data Center personal HTTP access token used with Git HTTPS?
15. Which authentication scheme does a Data Center project/repository token use per 11.0 documentation?
16. Why should Basic `username:token` not be used for Data Center project/repository tokens?
17. Can Data Center tokens be used to log in to the web UI?
18. Once an expiry date is set for a Data Center token, can the expiration date be edited?
19. What can an admin do to enforce token expiry?
20. On what date were Cloud App passwords disabled?
21. Within what range can an expiry be set for a new Atlassian API token?
22. What group of causes does 401 Unauthorized typically suggest?
23. What does 403 Forbidden typically suggest?
24. Why can 404 Not Found relate to private repository access permissions?
25. Does `pre-receive hook declined` necessarily indicate a wrong token?
26. Can an SSL certificate error be fixed by generating a new token?
27. Which command lists a repository's remotes?
28. Which command checks remote refs without modifying the repository?
29. What does `git credential reject` do?
30. What type of cache does `git credential-cache exit` clear?
31. Where does Credential Manager on Windows store entries?
32. Which hostname should be searched in macOS Keychain when removing a credential?
33. When should `credential.useHttpPath` be enabled?
34. Why shouldn't `credential.helper store` be used for sensitive tokens?
35. Why shouldn't tokens be placed in URLs?
36. After a token is exposed, is removing it from the URL enough?
37. Why should one token be used per integration?
38. Why does push failing while fetch succeeds call for checking write scope?
39. What caveat applies to Data Center Bearer tokens with Git LFS?
40. Which details may be sent on escalation, and which must never be sent?

### Key Answer Hints

- **Question 1:** The helper fetches/stores/erases credentials so Git does not prompt every time.
- **Question 2:** The helper may keep sending the old secret until the entry is cleared/rotated.
- **Question 3:** HTTPS uses HTTP authentication; SSH uses keys/agent.
- **Question 4:** No; tokens are for Git/API per token type.
- **Question 5:** Exact Bitbucket username or a supported Atlassian static username.
- **Question 7:** `read:repository:bitbucket`.
- **Question 8:** `write:repository:bitbucket`.
- **Question 9:** No.
- **Question 10:** Resource access tokens are bound to a repository/project/workspace rather than a user account.
- **Question 11:** One repository.
- **Question 12:** Project and workspace access tokens require Premium; repository tokens are scoped to one repository.
- **Question 13:** `x-token-auth`.
- **Question 14:** Data Center username as username, personal HTTP token as password.
- **Question 15:** Bearer authentication.
- **Question 16:** Because Data Center 11.0 documentation requires Bearer for project/repository tokens.
- **Question 18:** No.
- **Question 20:** 09/06/2026.
- **Question 21:** 1 to 365 days.
- **Question 22:** Invalid, expired, or revoked credential, or wrong authentication scheme.
- **Question 23:** Token/user recognized, yet missing scope/permission or blocked by policy.
- **Question 25:** No; it could be a branch restriction or server-side hook.
- **Question 26:** No.
- **Question 28:** `git ls-remote origin`.
- **Question 29:** Requests configured helpers to delete matching credentials.
- **Question 30:** In-memory cache daemon.
- **Question 33:** When multiple accounts share one host and credentials must be separated by path.
- **Question 35:** The token may be recorded in history/logs/config.
- **Question 36:** No; an exposed token must be revoked.
- **Question 38:** Read scope is insufficient for push; write scope and repository Write are required.
- **Question 39:** Data Center 11.0 docs note a known Bearer issue with Git LFS and recommend Basic for LFS.
- **Question 40:** Send only redacted host/path, error/status, version, token type, scope names, and test results; never send tokens, passwords, or Authorization headers.

## 18. HTTPS Troubleshooting Checklist

### Identify the Error

- [ ] Remote URL confirmed as HTTPS or SSH.
- [ ] Host, workspace/project/repository slug verified.
- [ ] Git version and credential helper recorded.
- [ ] No token/password inside the remote URL.
- [ ] Authentication separated from TLS, DNS, proxy, and repository URL.

### Tokens and Permissions

- [ ] Token type accurately identified.
- [ ] Token unexpired and unrevoked.
- [ ] Username/authentication scheme matches token type.
- [ ] Read/write scopes match Git operation.
- [ ] Token resource boundary matches repository/project/workspace.
- [ ] User/service account has appropriate repository permissions.
- [ ] Branch restrictions/server-side hooks checked.

### Credential Cache

- [ ] Helper identified from Git config.
- [ ] Old credential deleted by appropriate host/account/path.
- [ ] Windows Credential Manager/macOS Keychain/Linux keyring checked if needed.
- [ ] Cache daemon cleared if using `credential-cache`.
- [ ] Re-authenticated with the new token.
- [ ] Checked for multiple accounts on the same host.

### Recovery and Prevention

- [ ] New token has owner, purpose, and expiry.
- [ ] Token stored in secret manager/credential manager.
- [ ] Token not written to URLs, shell history, logs, or repositories.
- [ ] Read and write tested in sandbox.
- [ ] Old token revoked after cutover, or immediately if exposed.
- [ ] CI/CD, IDEs, and automation updated.
- [ ] Inventory and rotation reminders updated.
- [ ] Results and root cause documented in incident/runbook.

## Official Documentation

- [Using API tokens — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/): using API tokens for Git CLI, usernames, scopes, and REST API.
- [API token permissions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): repository, pull request, Pipelines, runner, and other scopes.
- [Create an API token — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token/): creating API tokens with scopes and expiry.
- [Manage API tokens for your Atlassian account](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/): 1–365 day token lifetimes and expiry policies.
- [Revoke an App password — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/): deprecation and disablement timeline for App passwords.
- [Access tokens — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/): repository/project/workspace tokens, resource boundaries, and plans.
- [Using access tokens for a repository](https://support.atlassian.com/bitbucket-cloud/docs/using-access-tokens): `x-token-auth` username, scopes, and Git CLI.
- [Using access tokens for a project](https://support.atlassian.com/bitbucket-cloud/docs/using-project-access-tokens/): project access tokens and Git CLI.
- [Using access tokens for a workspace](https://support.atlassian.com/bitbucket-cloud/docs/using-workspace-access-tokens/): workspace access tokens, Git CLI, and bot emails.
- [HTTP access tokens — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/http-access-tokens-939515499.html): personal/project/repository tokens, permissions, expiry, and Bearer authentication.
- [Managing HTTP access tokens — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/managing-personal-access-tokens-1005339986.html): editing permissions, revoking/deleting, and enforcing expiry.
- [Git credential](https://git-scm.com/docs/git-credential): fill, approve, reject, and credential input format.
- [Git credentials](https://git-scm.com/docs/gitcredentials): credential helpers, helper ordering, and credential contexts.
- [git-credential-cache](https://git-scm.com/docs/git-credential-cache): in-memory cache and `git credential-cache exit`.
- [Git Credential Manager usage](https://github.com/git-ecosystem/git-credential-manager/blob/main/docs/usage.md): GCM commands and credential storage.

> **Key takeaway:** Before generating a new token, identify the right token type, username, authentication scheme, scopes, and resource boundary. If the token is valid yet Git keeps sending an old credential, delete the exact entry in the credential helper. If fetch succeeds while push fails, check write scopes, repository permissions, and branch policies. Never put secrets in URLs/logs, and always revoke exposed tokens.
