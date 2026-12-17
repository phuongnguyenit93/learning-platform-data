# Distinguishing Non-Existent Repositories, Wrong URLs, and Insufficient Permissions

## 1. Objectives and Context

When running Git clone, fetch, pull, or push, developers may receive messages such as **repository not found**, **repository does not exist or you do not have access**, **permission denied**, **HTTP 403**, **HTTP 404**, or **could not read from remote repository**. These messages often look identical even though their root causes differ.

A repository may genuinely not have been created yet, may have been deleted, moved to another project/workspace, or had its slug renamed. The URL may have the wrong host, context path, workspace ID, project key, or repository slug. The user may also be using the wrong account, SSH key, or token, or have login access without read permission on the repository.

Key point: **a 403/404 error or the message "repository does not exist or you do not have access" is not enough to conclude the repository was deleted**. Bitbucket Cloud may intentionally return the same message both when a repository does not exist and when the user lacks access. Proxies, reverse proxies, SSO, IP allowlists, and security controls can also alter the HTTP response seen by the client.

This lesson belongs to the **Troubleshooting** chapter of the **COLLABORATION_BITBUCKET** module. The module teaches how to organize collaborative development on Bitbucket across workspaces, Git repositories, permissions, branches, pull requests, and code reviews; learners apply merge checks, Pipelines, webhooks, runners, and security controls to manage code changes. This lesson establishes a diagnostic workflow applicable to both Bitbucket Cloud and Bitbucket Data Center.

After this lesson, you will be able to:

1. Distinguish three cause groups: non-existent repository, wrong URL, and insufficient user permissions.
2. Accurately interpret HTTPS/SSH error messages without over-inferring from HTTP statuses.
3. Verify workspace/project/repository via the UI and official Clone URL.
4. Inspect remote URLs, URL rewrite rules, and Git credential caches.
5. Diagnose SSH keys, SSH agents, hosts/ports, and HTTPS authentication.
6. Check read/write permissions at workspace, project, and repository levels.
7. Distinguish clone/fetch errors from push errors caused by branch permissions or token scopes.
8. Collect minimal evidence for administrators to verify the repository and access permissions.
9. Remediate in a safe order without inadvertently opening permissions or exposing secrets.

> **Scope:** Examples cover Bitbucket Cloud and Bitbucket Data Center. URLs, menus, and token types may differ by product/version. Always take the URL from the repository's **Clone** button and consult documentation for the exact version. Hostnames, workspaces, project keys, and repository slugs in this lesson are illustrative data.

## 2. Three Cause Groups to Separate

### 2.1. Repository Does Not Exist or Is No Longer at the Queried Location

Possibilities:

- The repository has never been created or has not finished provisioning.
- The repository was deleted or archived per organizational policy.
- The repository was moved to a different workspace/project.
- The repository was renamed or its slug changed.
- The user is checking the wrong workspace, project, or Bitbucket instance.
- A migration/restore created the target repository under a new slug.

Conclude that a repository does not exist only after the **workspace/project/repository owner or admin** verifies the exact scope and status in Bitbucket. One user not seeing the repository does not prove the repository was deleted.

### 2.2. Wrong or Outdated URL

Common mistakes:

- Wrong hostname, domain, port, or context path.
- Confusing Bitbucket Cloud workspace ID with username or workspace display name.
- Confusing project name with project key in Data Center.
- Using repository display name instead of repository slug.
- Wrong casing, hyphens, or `.git` suffix.
- Using an HTTPS URL with SSH configuration, or vice versa.
- Using an old URL from before the repository was renamed/moved.
- Missing `/scm/` in a Data Center HTTPS URL or adding `/scm/` to an SSH URL.
- Git `insteadOf` rewriting the URL to a different host/protocol.

### 2.3. User or Credential Lacks Permissions

Possibilities:

- Signed in with the wrong Atlassian account or Bitbucket account.
- SSH agent is not offering the right private key; the key has not been added to the account.
- HTTPS Credential Manager is supplying an old credential.
- Token is expired, revoked, or missing scopes.
- User has not been added to the workspace/project/repository.
- Group membership or inherited permissions have not synchronized.
- User has Read permission but is trying to push.
- Branch permissions/restrictions block pushing to the specific branch.
- Cloud workspace enforces an IP allowlist or requires two-step verification.

### 2.4. Why Error Messages Can Be Misleading

Bitbucket Cloud may return:

~~~text
The requested repository either does not exist or you do not have access.
If you believe this repository exists and you have access, make sure you're authenticated.
fatal: Could not read from remote repository.
~~~

This message intentionally combines two possibilities: a wrong repository path and missing permissions/authentication. Never use this single error line as proof that a repository was deleted. Verify the URL, account, and credentials first.

## 3. Overall Diagnostic Workflow

### 3.1. Inspection Order

Follow this order to avoid changing permissions or credentials before identifying the true cause:

1. **Identify the right product:** Cloud or Data Center; record hostname and version if Data Center.
2. **Retrieve the canonical URL:** open the repository in the Bitbucket UI, click **Clone**, and copy the URL for the right protocol.
3. **Verify location:** check workspace/project/repository in the UI using the exact account.
4. **Check local remote:** run Git remote commands and inspect URL rewrite rules.
5. **Verify identity:** check the account used for HTTPS or the SSH key being offered.
6. **Try a read-only operation:** run `git ls-remote` with the clone URL.
7. **Check Read permission:** ask the project/repository admin to verify user/group/token permissions.
8. **If clone succeeds while push fails:** check Write permission, branch restrictions, and token scope.
9. **If still unclear:** send the admin evidence with redacted secrets; never send private keys, tokens, or credentials.

### 3.2. Decision Flow Diagram

~~~mermaid
flowchart TD
    A["Git clone/fetch/push error"] --> B["Copy URL from Clone dialog"]
    B --> C{"Do URL and host/path match?"}
    C -->|No| D["Fix remote URL / check rename, move, workspace, project key"]
    D --> E["Test git ls-remote"]
    C -->|Yes| F["Open repository with right account"]
    F --> G{"Repository visible?"}
    G -->|No| H["Check account, workspace/project, owner/admin verifies existence"]
    G -->|Yes| I["Check HTTPS credential or SSH key"]
    I --> J{"git ls-remote succeeds?"}
    J -->|No| K["Check Read permission, token scope, IP/2SV, SSH key, and proxy"]
    J -->|Yes| L{"Only push failing?"}
    L -->|Yes| M["Check Write permission, branch permissions, and push token scope"]
    L -->|No| N["Check other operations / controlled logs"]
    H --> O["Admin verifies repository state and permissions"]
    K --> O
~~~

The diagram illustrates the investigation order, not a rigid rule for interpreting HTTP statuses. One step may uncover multiple causes; record findings before moving to the next step.

## 4. Verifying the Right Repository and Clone URL

### 4.1. Use the Bitbucket UI as the Canonical URL Source

1. Log in to the right Bitbucket account.
2. Open the right workspace/project.
3. Select the repository from the list.
4. Open **Clone** or **Clone this repository**.
5. Choose HTTPS or SSH.
6. Copy the exact displayed URL.
7. Compare it with the URL saved in the local repository.

Do not construct URLs manually from display names. Repository display names can differ from slugs; project names can differ from project keys; workspace display names can differ from workspace IDs.

### 4.2. Common Bitbucket Cloud URLs

Illustrative examples:

~~~text
HTTPS:
https://bitbucket.org/acme-platform/payments-api.git

SSH:
git@bitbucket.org:acme-platform/payments-api.git
~~~

Some Clone dialogs or setups may display a username inside the HTTPS URL or a dedicated SSH host such as `ssh.bitbucket.org`. Use the exact URL from the workspace UI; do not alter the hostname merely because examples in another document differ.

In Cloud:

- `acme-platform` is the workspace ID/slug.
- `payments-api` is the repository slug.
- Workspace ID is not necessarily the user's display name or email.
- If the workspace ID changes, all remotes, CI configurations, submodule URLs, and scripts using the old ID must be updated.

### 4.3. Common Bitbucket Data Center URLs

Illustrative examples with default context path:

~~~text
HTTPS:
https://bitbucket.example.com/scm/PAY/payments-api.git

SSH (default port):
ssh://git@bitbucket.example.com:7999/PAY/payments-api.git
~~~

In Data Center:

- `bitbucket.example.com` is the configured hostname/base URL.
- `/scm/` usually appears in HTTPS Git clone URLs.
- `PAY` is the **project key**, not the project display name.
- `payments-api` is the repository slug.
- SSH typically listens on port `7999`, though administrators may configure port forwarding or a different SSH base URL.
- If Data Center runs behind a reverse proxy with a context path, the clone URL must reflect that public URL configuration.

If SSH uses a non-standard port, the URL must use `ssh://` syntax so Git parses the port and path correctly. Formats like `host:port/path` may be parsed by Git as SCP syntax rather than a URL with a port.

### 4.4. Signs of a Wrong URL

| Symptom | Check |
| --- | --- |
| Browser opens login page but not the repository | Sign in with right account; verify workspace/project/repository path. |
| Cloud URL contains wrong username/workspace | Compare workspace ID from the Clone dialog. |
| Data Center HTTPS URL missing `/scm/` | Re-copy the HTTPS URL from the Clone dialog. |
| Data Center URL uses project display name | Replace with project key from the canonical URL. |
| SSH connects to port 22 while DC uses 7999 | Check port and SSH base URL. |
| Remote still points to old host after migration/rename | Update origin and submodule/CI references. |
| Repository was recently moved/renamed | Copy new URL from target repository; update all consumers. |
| URL has spaces/special characters | Do not encode or decode arbitrarily; copy official Clone URL. |

## 5. Checking Remote URLs and Git URL Rewriting

### 5.1. Inspect Current Remotes

Inside the repository directory:

~~~bash
git remote -v
git remote get-url origin
git remote get-url --push origin
~~~

The output shows URLs used for fetch and push. These two URLs can differ due to `pushurl` settings; never assume push uses the same endpoint as fetch.

If the repository has no `origin` remote, run `git remote` to see if the actual remote has a different name.

### 5.2. Check `insteadOf` URL Rewrites

Git supports rewriting URLs via `url.*.insteadOf`. A misconfigured rule can turn an SSH URL into an HTTPS URL or unintentionally change the hostname/workspace.

~~~bash
git config --show-origin --get-regexp '^url\..*\.insteadof$'
~~~

If the command returns nothing, no `insteadOf` rule is configured. If rules appear, check the source file (system, global, local) and verify whether the rule is appropriate. Fix only the incorrect rule; do not delete the entire Git config.

Atlassian documents cases where developers run an SSH clone yet Git rewrites the SSH URL into an invalid HTTPS URL, causing "repository not found or no access" even though actual permissions have no issues.

### 5.3. Check Across Config Files

~~~bash
git config --list --show-origin
~~~

Focus on:

- `remote.origin.url`
- `remote.origin.pushurl`
- `url.*.insteadOf`
- `core.sshCommand`
- `credential.helper`
- `http.*.extraheader` if the organization uses centralized auth config

When sharing output, redact sensitive usernames, embedded credentials, tokens, Authorization headers, and internal URLs. Never paste raw credential configurations into public tickets.

### 5.4. Update the Remote After Verifying the URL

~~~bash
# Update fetch/pull URL
git remote set-url origin <correct-clone-url>

# If push must use a different URL, configure separately once confirmed
git remote set-url --push origin <correct-push-url>

# Re-verify
git remote -v
~~~

These commands modify only the local repository's remote configuration; they do not change the repository in Bitbucket. Use the URL provided by the Clone dialog and confirm permissions before pushing.

## 6. Verifying User and Authentication

### 6.1. HTTPS: Right Account and Credential

If using HTTPS:

1. Open Bitbucket in a browser and confirm the signed-in account/email.
2. Check that Git Credential Manager or the credential helper selects the right account.
3. If passwords/tokens changed recently, a stale credential cache may still be active.
4. Update the credential for the right host in Credential Manager/Keychain per organizational procedure.
5. Use a currently supported token with minimum required scopes.

**Do not use web login passwords as Git passwords if Bitbucket requires a token or Git Credential Manager.** Bitbucket Cloud has retired App passwords; do not create new configurations based on App passwords. Use API/access tokens or SSH keys per current Cloud documentation. For Data Center, use personal/repository/project HTTP access tokens where supported by the instance version and policy.

Never put tokens in URLs, shell history, source code, or logs. Never share tokens with an admin to test on your behalf; admins can verify permissions with their own accounts.

### 6.2. SSH: Verify Which Key Is Used

Check keys loaded in the SSH agent:

~~~bash
ssh-add -l
~~~

If the list is empty, the key may not be loaded into the agent. On Windows, macOS, and Linux, enabling the SSH agent depends on the OS; follow the appropriate instructions and load only private keys owned by the user.

Bitbucket Cloud:

~~~bash
ssh -T -vvv git@ssh.bitbucket.org
~~~

Bitbucket Data Center, if using the default SSH port:

~~~bash
ssh -T -vvv -p 7999 git@bitbucket.example.com
~~~

The SSH test result verifies only connectivity/authentication to the SSH endpoint. Bitbucket Cloud does not offer an interactive shell; messages stating shell access is disabled can still appear even when SSH authentication succeeds.

### 6.3. Reading SSH Errors

| Message | Meaning to check |
| --- | --- |
| `Permission denied (publickey)` | Server rejected the offered key; check keys in agent, public key on account, key expiry, and SSH config. Cannot yet conclude repository does not exist. |
| `Could not resolve hostname` | DNS/hostname is wrong or unresolvable. |
| `Connection timed out` | Firewall, route, VPN, proxy, or unresponsive host. |
| `Connection refused` | Host is reachable, but no service listens on the port or firewall rejects it. |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | Host key changed; verify with admin before updating `known_hosts`. Never delete warnings blindly. |
| `The requested repository either does not exist or you do not have access` | SSH may have reached Bitbucket, yet repo path or permissions are wrong; verify both. |
| `Could not read from remote repository` | Generic message; check earlier lines for actual SSH/auth/path error. |

### 6.4. Checking SSH Config and Multiple Keys

When one machine has multiple SSH keys:

- The SSH agent may offer a key belonging to another account.
- `~/.ssh/config` may map an alias/host to the wrong key.
- `IdentitiesOnly` or `IdentityFile` may limit which keys are offered.
- The key may have been deleted, expired, or detached from the account.

Inspect:

~~~bash
ssh -G git@ssh.bitbucket.org
ssh -G -p 7999 git@bitbucket.example.com
~~~

`ssh -G` commands display the effective configuration, including identity files/host/port. Do not share full output if it includes internal hostnames or sensitive info. Use `ssh -vvv` to identify the offered key fingerprint; send admins only redacted log excerpts.

## 7. Testing with a Read-Only Operation First

### 7.1. Using `git ls-remote`

`git ls-remote` tests access to Git refs without cloning the full repository or writing changes:

~~~bash
git ls-remote <clone-url>
~~~

Or list only branch refs:

~~~bash
git ls-remote --heads <clone-url>
~~~

Interpretation:

- **Refs returned:** URL, authentication, and Git read permission are sufficient for this operation.
- **No refs returned with exit code 0:** repository may be empty or have no refs yet; do not conclude the repo was deleted.
- **Authentication error:** check HTTPS credentials/SSH keys.
- **Repository not found/no access:** keep checking URL and Read permission; the message may still conflate both causes.
- **Timeout/DNS/TLS:** fix networking first; not yet evidence regarding the repository or permissions.

### 7.2. Comparing Browser and Git

| Observation | Priority investigation path |
| --- | --- |
| Browser cannot see repo, Git also fails | Right account/workspace/project? Admin verifies repo existence and status. |
| Browser sees repo, Git HTTPS fails | Credential helper, token, URL, proxy, or credential cache. |
| Browser sees repo, Git SSH fails | SSH key/agent/config/host/port. |
| `git ls-remote` succeeds, `git push` fails | Write permission, branch restrictions, token write scope, or pre-receive hook. |
| User A clones, User B cannot | B's account/key/token, membership/group/permission, or IP/2SV policy. |
| Every user fails, admin also cannot see it | Wrong URL, repository moved/deleted, host/proxy/service issue; admin checks audit/state. |

### 7.3. Never Use Push to Test Read Access

Do not run `git push`, `git push --force`, delete branches, or create tags merely to check clone access. Pushing can modify real data. If Write permission must be verified, create a test branch per procedures approved by the repository owner and push a harmless commit; clean up the branch afterward per policy.

## 8. Distinguishing HTTP 401, 403, and 404

HTTP status codes are diagnostic signals, not final verdicts. Statuses can originate from Bitbucket, a reverse proxy, WAF, SSO gateway, or IP allowlist.

| Status | Common meaning | What to check |
| --- | --- | --- |
| **401 Unauthorized** | Request lacks or carries invalid credentials. | Token/credential, account, token expiry, auth scheme, SSO/proxy. |
| **403 Forbidden** | Server understood the request, yet policy rejects it. | Permissions, token scope, IP allowlist, two-step verification, workspace policy, branch restriction on push. |
| **404 Not Found** | Resource does not exist or server hides resource from current user. | URL, workspace/project/repo slug, visibility, account, and Read permission. |
| **301/302 Redirect** | URL redirects to another host/path. | Base URL, HTTP→HTTPS, context path, login/SSO redirect, and Git client handling. |
| **5xx** | Server, proxy, or dependency encountered an error. | Service health, reverse proxy, logs, database/storage, and incident status. |

### 8.1. Bitbucket Cloud: 403 Cases

Atlassian documents cases where Git operations return 403 because:

- The IP address has not been allowlisted by an admin.
- The workspace requires two-step verification.
- The user lacks permissions or uses the wrong account/credential.
- The token lacks required permissions.

If the same URL works for user A yet returns 403 for user B, compare accounts, tokens, egress IPs, and policies applied to each user. Do not ask admins to disable allowlists or two-step verification just to test; verify policies first.

### 8.2. Bitbucket Data Center: Checking Proxy and Base URL

In Data Center, responses may traverse a reverse proxy/load balancer. A URL missing the context path can return 404 from the proxy before reaching Bitbucket. An unauthenticated request may redirect to SSO or return 401/403 depending on configuration.

Admins should compare:

- Public base URL and context path.
- Reverse proxy rewrite rules.
- HTTPS/SSH clone URLs generated by Bitbucket.
- Authentication provider/SSO.
- Application logs and proxy access logs at matching timestamps.

Do not look solely at the Git client status to conclude the repository is absent from the database.

## 9. Checking Permissions in Bitbucket Cloud

### 9.1. Read, Write, and Admin Permissions

For private Cloud repositories, users or groups must be granted access:

| Permission | Main capabilities |
| --- | --- |
| **Read** | View, clone, and fork the repository; cannot push. |
| **Write** | Read and contribute by pushing changes per policy. |
| **Admin** | Administer the repository, settings, and access permissions. |

Public repositories may allow reading without explicit membership, yet write operations still require appropriate permissions.

### 9.2. Project Permissions

Cloud project permissions include Admin, Create, Write, and Read levels. Project permissions apply to repositories inside the project:

- **Read** allows viewing the project and reading repositories belonging to the project.
- **Write** allows accessing/modifying repository contents.
- **Create** includes Write permissions and creating repositories.
- **Admin** manages the project and repositories within project scope.

Repository-level permissions may also be granted individually. When investigating, check both project permissions and repository permissions; do not inspect only the repository's explicit access list.

### 9.3. Verifying the Right User/Group

Repository/project admins should verify:

1. Which email/Atlassian account the developer is using.
2. Whether the user belongs to the workspace.
3. Whether the user is in a group granted access.
4. Whether group membership is accurate.
5. Whether the group is disabled or mis-provisioned via SCIM/IdP.
6. Whether the repository is private or public.
7. Whether project permissions grant inherited Read.
8. Whether repository permissions were modified or restricted.

Do not grant Admin just to "test quickly." If only clone/fetch is needed, grant minimum Read.

### 9.4. Token Scopes Differ from User Permissions

Tokens can carry dedicated scopes. A token might authenticate successfully yet still not be permitted to read a repository or call the Pull Request API.

Examples:

- An API token/repository access token needs repository Read scope for source code.
- Pull request APIs require corresponding Pull requests scopes; repository Read does not automatically grant PR API read access.
- Pushing requires repository Write scope alongside user/token permissions on the repository.
- Project/workspace/repository access tokens have different scopes and features; check token type and plan.

If the browser and Git clone via user account succeed while REST API calls with a token return 403, investigate token scopes before altering repository permissions.

## 10. Checking Permissions in Bitbucket Data Center

### 10.1. Project Permissions and Repository Permissions

Data Center enforces layered permissions:

- **Project permissions** apply to repositories in the project and are typically inherited down to repositories.
- **Repository permissions** add or adjust permissions on a specific repository.
- Project admin configurations may restrict repository admins from modifying repository settings/permissions.

For Git clone/fetch, the user needs **Read** on the repository, either directly or via project/group permissions.

### 10.2. Repository Permission Levels

| Permission | Meaning for Git |
| --- | --- |
| **Read** | Browse, clone, and pull the repository. |
| **Write** | Commit/push access, subject to branch permissions and server-side hooks. |
| **Admin** | Manage repository settings and permissions; includes higher permissions. |

Project permissions can grant read/write access across all repositories in a project. Therefore, inspect both Project settings → Permissions and Repository settings → Permissions.

### 10.3. Personal SSH Keys and Access Keys

- **Personal SSH keys** attach to a Bitbucket user; operations use that user's identity and permissions.
- **Repository/project access keys** are typically used for automated access within configured scope; they are distinct from personal user keys.
- SSH access must be enabled on the instance by an admin.
- SSH keys may have an expiry policy; confirm the key remains valid.

If SSH auth succeeds yet the user lacks Read permission, Git operations can still be rejected.

### 10.4. HTTP Access Tokens

Data Center may support personal, project, or repository HTTP access tokens depending on version. Check:

- The token is still valid and unrevoked.
- The token belongs to the right user/project/repository.
- The token has Read scope for clone/fetch.
- The token has Write scope if pushing.
- The token has Pull request scope if calling PR APIs.
- The user/token owner still holds permissions on the project/repository.

Token scopes should not be broader than required. Do not share tokens in tickets or chat; if exposure is suspected, revoke/rotate per procedure.

## 11. Clone Succeeds but Push Fails

This is usually a case of **missing Write permission** or branch policy, not a non-existent repository.

### 11.1. Distinguishing Read from Write

- Clone/fetch requires read access.
- Push requires write access.
- Pushing to protected branches is also governed by branch permissions, merge policies, and server-side hooks.
- Pushing with a token requires both token Write scope and permissions for the token owner.

If `git ls-remote` and `git fetch` succeed while `git push` is rejected, do not immediately change the URL. Check write permissions and branch restrictions first.

### 11.2. Branch Permission Errors

Symptoms:

- Pushing to a feature branch succeeds, yet pushing to `main` is rejected.
- User can create branches but cannot update a release branch.
- Push is rejected by a pre-receive hook/branch restriction.
- User has repository Write, yet branch policy permits merging only via PR.

Remediate per policy:

1. Verify the target branch.
2. Inspect branch permissions/branch restrictions.
3. Create a separate working branch if required by policy.
4. Open a Pull Request to merge.
5. Alter branch rules only with owner/admin approval.

### 11.3. Do Not Confuse API Scopes with Git Permissions

A token may be able to clone yet fail to create/approve/merge PRs over REST API if it lacks Pull Request scope. Conversely, a token with PR scope does not automatically have permission to read source code. Grant separate scopes for each required capability.

## 12. Common Errors and Resolutions

| Symptom | Possible cause | Next verification step |
| --- | --- | --- |
| `repository not found` over HTTPS | Wrong URL, missing repo, or user lacks Read | Copy Clone URL, open with right account, check Read permission. |
| `repository does not exist or you do not have access` | Cloud intentionally combines missing and access denied | Check workspace/repo slug, HTTPS credential/SSH key, and permissions. |
| `Permission denied (publickey)` | SSH key rejected | `ssh-add -l`, `ssh -vvvT`, verify public key on the right account. |
| `Could not read from remote repository` | SSH/auth/path/network; generic message | Read preceding error lines, test SSH endpoint, and run `git ls-remote`. |
| `HTTP 401` | Missing/invalid/expired credential | Update credential/token for the right host and account. |
| `HTTP 403` | Permission, token scope, IP allowlist, 2SV, or branch policy | Read response body, check policy and attempted operation. |
| `HTTP 404` | Wrong URL, missing resource, or hidden due to missing permission | Verify from Clone dialog and ask admin to check status. |
| Browser sees repo, Git fails to clone | Credential cache, SSH key, protocol, URL rewrite | Check `git remote -v`, credential helper, and SSH config. |
| User A clones, User B cannot | User B has wrong account/key or missing membership | Compare identity, group, Read permission, and IP policy. |
| Clone works, push fails | Read-only, missing Write, or branch restriction | Check Write permission, token scope, and branch rules. |
| Cloud Clone URL points to old workspace | Workspace ID changed or repo moved | Copy new Clone URL, update remote and CI configs. |
| DC HTTPS returns 404 while UI works | Missing `/scm/`, wrong context path, or proxy rewrite | Copy HTTPS Clone URL, inspect base URL/proxy. |
| DC SSH times out | Wrong host/port or firewall/VPN | Check SSH base URL, port 7999/port forwarding, and routing. |
| SSH to DC returns `Connection refused` | SSH access disabled or port not listening | Admin inspects SSH service/listener and firewall. |
| Cloud 403 says IP must be whitelisted | Egress IP not in allowlist | Verify public egress IP and policy with workspace admin. |
| Cloud 403 requires two-step verification | Workspace/org policy enforces 2SV | Complete 2SV on the right account per policy. |
| SSH clone calls HTTPS instead | Git `insteadOf` rewrites URL | Inspect `url.*.insteadOf` and source config file. |
| Repo API call succeeds, PR API returns 403 | Token has repo Read but lacks PR scope | Grant required Pull Request scope if workflow needs it. |

## 13. Remediation Workflows by Scenario

### 13.1. Admin Verifies Repository Existence

Admins/repository owners should:

1. Open the right Bitbucket instance or Cloud workspace.
2. Search for the project by project key/name.
3. Search for the repository by slug/name.
4. Check whether the repository was moved, renamed, archived, or deleted.
5. Check which URL the Clone dialog generates.
6. Check audit/event logs if the repository was deleted/moved.
7. Confirm status using an admin account with administrative privileges.

Do not post private repo URLs on public forums. If sharing with support, use a private ticket and include only minimal details.

### 13.2. User Verifies URL

1. Open the repository in a browser.
2. Copy the URL from the Clone dialog.
3. Compare host, workspace/project, repo slug, protocol, port, and context path.
4. Check `git remote -v`.
5. Check URL rewrites.
6. Update the remote once the exact destination is confirmed.
7. Run `git ls-remote` before re-cloning/re-fetching.

### 13.3. Admin Verifies Permissions

1. Confirm which account/email the user is using.
2. Confirm the user is active and in the right workspace/instance.
3. Check group membership.
4. Check project-level Read.
5. Check repository-level Read.
6. Check token scope or SSH key identity.
7. Grant only the minimum required permission.
8. Ask the user to retry `git ls-remote`.

### 13.4. Clearing Credential Cache

If the user is sending the wrong HTTPS credential:

- Identify the exact host (`bitbucket.org` or Data Center hostname).
- Open Git Credential Manager/Windows Credential Manager/Keychain accordingly.
- Update or delete only the entry for the affected host/account per policy.
- Re-run the Git command to authenticate with the current credential.
- Verify `git remote -v` contains no token.

Do not wipe the entire credential store if the machine connects to multiple Git hosts.

## 14. Collecting Evidence to Escalate to Admins

When URL, account, and credentials have been checked yet the error persists, send a concise report containing:

| Field | Example content |
| --- | --- |
| Product | Bitbucket Cloud or Data Center |
| Source host | `bitbucket.org` or `bitbucket.example.com` |
| Project/workspace | Project key or workspace ID |
| Repository | Repository slug |
| Protocol | HTTPS or SSH |
| Operation | Clone, fetch, pull, push, or REST API |
| Timestamp | Error timestamp with timezone |
| User identity | Redacted username/email per policy |
| Exact command | Executed command with credentials/tokens stripped |
| Exact error | Full redacted error message |
| Browser check | Whether the user can open the repository with this account |
| Read test | `git ls-remote` PASS/FAIL |
| SSH test | Key fingerprint/SSH auth result if using SSH |
| Network | VPN/egress IP, proxy, DNS/port result |
| Other users | Whether other users hit the same error |

Never send:

- Private SSH keys.
- Access tokens/API tokens/HTTP access tokens.
- Passwords, cookies, or session tokens.
- Authorization headers.
- URLs with embedded secrets.
- Repository source code or sensitive files without approval.

### 14.1. Report Template

~~~text
Product: Bitbucket Cloud / Data Center
Host: ...
Workspace / Project key: ...
Repository slug: ...
Clone URL protocol: HTTPS / SSH
Operation: clone / fetch / push / API
Timestamp + timezone: ...
Account identity (redacted): ...
Browser access with same account: PASS / FAIL
Clone URL copied from Bitbucket UI: YES / NO
git remote -v checked: YES / NO
URL rewrite checked: YES / NO
git ls-remote: PASS / FAIL
HTTPS credential / SSH key test: ...
Read permission verified by admin: PASS / FAIL / PENDING
Write permission/branch rule (if push): ...
HTTP status / SSH error: ...
Network/VPN/IP allowlist: ...
Other users affected: ...
Evidence/logs (redacted): ...
Requested admin action: verify repository / verify URL / verify permissions / inspect proxy
~~~

## 15. Case Study: Repository Reported Non-Existent Yet Still Present

### 15.1. Scenario

Developer A and Developer B work together on project PAY. Repository `payments-api` opens in A's browser. B runs:

~~~bash
git clone git@bitbucket.org:acme-platform/payments-api.git
~~~

Git returns:

~~~text
The requested repository either does not exist or you do not have access.
fatal: Could not read from remote repository.
~~~

### 15.2. Investigation

1. The admin confirms the repository still exists and the Clone dialog URL is correct.
2. A clones successfully from the same workspace.
3. B opens the browser with a different Atlassian account from the one granted permissions.
4. `ssh-add -l` shows multiple keys loaded in the SSH agent.
5. `ssh -vvvT git@ssh.bitbucket.org` reveals the offered key does not match the key attached to the authorized account.
6. After configuring the right SSH identity and re-verifying the fingerprint, `git ls-remote` succeeds.

### 15.3. Conclusion

The repository was not deleted and the URL was not wrong. The root cause was the SSH client using the wrong key/account. There is no need to grant additional repository permissions or change workspace policy.

## 16. Hands-On Lab: Classifying Git Errors

### 16.1. Lab Objective

Use a simulated repository to classify the three error groups. Do not modify permissions on production and never use real tokens in examples.

~~~text
Bitbucket product: Cloud or Data Center lab
Workspace / Project: DEVTOOLS
Repository: sample-api
User A: read + write
User B: no repository access
User C: read only
Protocols: HTTPS and SSH
~~~

### 16.2. Part A — URL Validation

1. Copy the HTTPS and SSH Clone URLs from the UI.
2. Record host, workspace/project key, repo slug, port, and context path.
3. Create a dummy URL with a wrong workspace/repo slug.
4. Run `git ls-remote` with the right URL and wrong URL.
5. Record the errors and confirm the admin can see the real repository.

### 16.3. Part B — Authentication

1. Load User A's correct SSH key.
2. Run the SSH test to Bitbucket.
3. Use a different key not attached to User A in the lab.
4. Compare the offered key fingerprint and auth result.
5. Test HTTPS with a valid credential and a dummy credential.
6. Record which errors occur at the authentication layer.

### 16.4. Part C — Permissions

1. User A runs `git ls-remote`: expect PASS.
2. User B runs `git ls-remote`: expect rejection.
3. User C runs `git ls-remote`: expect PASS because of Read.
4. User C attempts pushing to a lab branch: expect rejection if Read-only.
5. Grant Write to User C in the lab per policy.
6. Test pushing to the lab branch and check separate branch restrictions.

### 16.5. Part D — Git URL Rewrite

1. Record `git remote -v`.
2. Add an `insteadOf` rule in the lab's local Git config to rewrite the host.
3. Observe the effective URL and error.
4. Locate the config file containing the rule.
5. Remove only the lab rule.
6. Re-run `git ls-remote` and confirm the canonical URL.

### 16.6. Result Template

~~~text
Test case: ...
Product: Cloud / Data Center
User: A / B / C
Clone URL source: Clone dialog / manually typed
URL host/path verified: PASS / FAIL
Authentication: PASS / FAIL
Read permission: PASS / FAIL
Write permission: PASS / FAIL / NOT TESTED
Branch policy: PASS / FAIL / NOT TESTED
git ls-remote: PASS / FAIL
Observed status/error: ...
Root cause category: MISSING_REPO / WRONG_URL / AUTH / READ_PERMISSION / WRITE_PERMISSION / BRANCH_POLICY / NETWORK
Evidence: ...
Remediation: ...
~~~

### 16.7. Completion Criteria

| Criterion | Passing condition |
| --- | --- |
| **URL** | Accurately identifies workspace/project/repository slug and protocol. |
| **Identity** | Verifies right HTTPS account or SSH key. |
| **Read** | Distinguishes repository Read from authentication. |
| **Write** | Distinguishes Write permission from branch restrictions. |
| **HTTP** | Does not conclude repo is missing solely from 403/404. |
| **Evidence** | Provides `git ls-remote` output, timestamp, and redacted errors. |
| **Remediation** | Chooses the right owner to fix URL, credentials, or permissions. |

## 17. Troubleshooting Checklist

- [ ] Identified whether using Bitbucket Cloud or Data Center.
- [ ] Opened the right workspace/project/repository using the account being diagnosed.
- [ ] Copied URL from the Clone dialog rather than assembling it from display names.
- [ ] Checked workspace ID, project key, repository slug, hostname, port, and context path.
- [ ] Checked whether repository was renamed/moved/deleted or sits in another workspace.
- [ ] Ran `git remote -v` and verified fetch URL/push URL.
- [ ] Checked Git `url.*.insteadOf` and source config file.
- [ ] Verified HTTPS credential helper uses the right account/token.
- [ ] Verified SSH agent offers the right key and the key belongs to the right Bitbucket account.
- [ ] Distinguished `Permission denied (publickey)` from repository-not-found.
- [ ] Ran `git ls-remote` before re-cloning or attempting push.
- [ ] Evaluated HTTP 401/403/404 in the context of proxy, SSO, IP allowlist, and policy.
- [ ] Checked project-level and repository-level Read permissions.
- [ ] Verified token scopes match the Git/API operation.
- [ ] If clone succeeds while push fails, checked Write permission and branch restrictions.
- [ ] Did not grant Admin just to test.
- [ ] Did not push/force-push or delete branches to test Read access.
- [ ] Redacted secrets before sending logs/tickets.
- [ ] Sent admin timestamp, exact command, exact error, and browser/`ls-remote` results.

## 18. Key Takeaways

- The three primary cause groups are **non-existent repository**, **wrong URL**, and **user/credential lacking permissions**.
- Bitbucket Cloud may share the message "repository does not exist or you do not have access"; 403/404 alone is insufficient to prove the repository was deleted.
- Always copy the Clone URL from the UI; Cloud uses workspace ID/repository slug, while Data Center uses project key/repository slug and typically includes `/scm/` in HTTPS URLs.
- `git remote -v` reveals fetch/push URLs; also check `url.*.insteadOf` because Git can rewrite URLs.
- `Permission denied (publickey)` is an SSH key/authentication error; it is not evidence that the repository does not exist.
- `git ls-remote` is a useful read-only test to verify Git access.
- Cloud 403 may stem from permissions, token scopes, IP allowlists, or two-step verification requirements.
- Data Center project permissions can inherit down to repositories; check both project and repository permissions.
- Read enables clone/fetch; Write enables push per policy. Branch permissions can block pushes even when clone succeeds.
- API token scopes for repositories and pull requests are separate; successful cloning does not prove a token has permission to read the PR API.
- Never grant broad permissions, disable policies, or share tokens/private keys as temporary workarounds.

## Official References

- [Atlassian — Clone a Git repository (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/)
- [Atlassian — Change the remote URL to your repository (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/change-the-remote-url-to-your-repository/)
- [Atlassian — Troubleshooting Bitbucket Git issues (Cloud)](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-bitbucket-git-issues/)
- [Atlassian — The requested repository either does not exist or you do not have access error in SSH Git operations](https://support.atlassian.com/bitbucket-cloud/kb/the-requested-repository-either-does-not-exist-or-you-do-not-have-access-error-in-ssh-git-operations/)
- [Atlassian — Error 403 when performing Git operations (Cloud)](https://support.atlassian.com/bitbucket-cloud/kb/error-403-when-performing-git-operations/)
- [Atlassian — Configure SSH and two-step verification (Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/)
- [Atlassian — Grant repository access to users and groups (Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/)
- [Atlassian — Configure project permissions for users and groups (Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/)
- [Atlassian — API token permissions (Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/)
- [Atlassian — Repository-level access token permissions (Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions/)
- [Atlassian — Using repository permissions (Bitbucket Data Center 11.0)](https://confluence.atlassian.com/bitbucketserver/using-repository-permissions-776639771.html)
- [Atlassian — Using project permissions (Bitbucket Data Center 11.0)](https://confluence.atlassian.com/bitbucketserver/using-project-permissions-776639801.html)
- [Atlassian — SSH user keys for personal use (Bitbucket Data Center 11.0)](https://confluence.atlassian.com/bitbucketserver/ssh-user-keys-for-personal-use-776639793.html)
- [Atlassian — Setting up SSH port forwarding (Bitbucket Data Center 10.2)](https://confluence.atlassian.com/bitbucketserver102/setting-up-ssh-port-forwarding-1791788502.html)
- [Atlassian — Troubleshooting Git (Bitbucket Data Center)](https://confluence.atlassian.com/bitbucketserverkb/troubleshooting-git-779171737.html)
