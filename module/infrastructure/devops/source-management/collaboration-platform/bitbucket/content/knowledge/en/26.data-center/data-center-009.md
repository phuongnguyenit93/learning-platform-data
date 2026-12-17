# Managing HTTP Access Tokens and SSH Keys in Data Center

In an organization self-hosting Bitbucket Data Center, developers clone/push code from workstations while CI servers need to clone repositories and potentially update specific branches per release workflows. If every automation uses an employee's account password, password resets, departures, or credential leaks can break multiple workflows and complicate attribution. **HTTP access tokens** and **SSH keys** provide dedicated authentication methods for Git over HTTPS/SSH and the Bitbucket REST API, with permissions scoped by user, project, or repository.

The two credential types bind identities differently. Personal HTTP tokens and SSH user keys act with the user's permissions. Project/repository HTTP tokens and SSH system access keys represent a resource scope or integration system. Picking the wrong type can give a bot broader permissions than needed, or leave a credential tied to an individual that nobody manages after they leave the organization.

This lesson belongs to the **Data Center** chapter of the **COLLABORATION_BITBUCKET** module. The module teaches how to organize collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security controls to manage team code changes/releases. This content focuses on **self-managed Bitbucket Data Center**; do not apply Bitbucket Cloud instructions verbatim. Hostnames, project keys, repositories, and tokens in examples are synthetic data.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish personal HTTP access tokens, project tokens, repository tokens, SSH user keys, and SSH system access keys.
2. Select the right credential type for developers, CI/build servers, bots, or REST API integrations.
3. Create HTTP access tokens with least-privilege permissions, expiration dates, and dedicated purposes.
4. Understand token limitations: cannot log in to the web UI, cannot create tokens on behalf of users, and cannot merge pull requests.
5. Use personal tokens for Git over HTTPS and REST APIs; understand authentication differences for project/repository tokens.
6. Generate and manage SSH key pairs; keep private keys secure and register public keys at the proper scope.
7. Distinguish permissions and scopes across SSH user keys, repository access keys, and project access keys.
8. Configure Bitbucket Data Center for SSH: enable service, port, SSH base URL, reverse proxy, and load balancer.
9. Enforce token/key expiration policies, allowed key types, key lengths, and rotation schedules.
10. Revoke credentials without missing places where keys/tokens remain registered.
11. Recognize version differences, license requirements, and Git LFS/commit-signature limitations.
12. Test authentication in a sandbox, troubleshoot errors, and maintain a credential inventory.

## 2. Distinguishing HTTP Tokens and SSH Keys

An HTTP access token is a secret string issued by Bitbucket used in place of a password when accessing Git over HTTPS or calling the REST API. An SSH key uses an asymmetric key pair: the client holds the private key, and Bitbucket stores the public key to verify signatures during the SSH handshake. Never send a private key to Bitbucket.

| Attribute | HTTP access token | SSH key |
| --- | --- | --- |
| Authentication method | HTTPS Authorization/credential per token type. | SSH challenge-response using private key. |
| Primary resources | Git over HTTPS and Bitbucket REST API. | Git clone/fetch/push over SSH; SSH keys can sign commits/tags in supported versions. |
| Scope | Personal, project, or repository. | Personal user key, project access key, or repository access key. |
| Secret to protect | Full token value. | Private key and passphrase if set. |
| Data registered in Bitbucket | Token created and managed in UI. | Public key registered in user/project/repository. |
| Revocation | Delete/revoke token. | Delete key from user/project/repository or let expire. |
| Best suited for | REST APIs, HTTPS scripts, token-based integrations. | Developer Git, build server/automation Git. |

**Do not conflate concepts:**

- An SSH key is not an HTTP token; never paste a public key string into an HTTPS password prompt.
- An HTTP token is not a password to log in to the Bitbucket web UI.
- An SSH user key authenticates with a user's identity and rights; an SSH system access key is a system credential bound to a project/repository.
- A project/repository token is a resource-scoped token; do not treat it as a user account.

## 3. Three Tiers of HTTP Access Tokens

Bitbucket Data Center supports user tokens plus team/service tokens at the project and repository levels. Project/repository tokens require a **Data Center license** and the creator needs corresponding admin permissions.

| Token type | Created where? | Permission scope | Owner/management |
| --- | --- | --- | --- |
| **Personal HTTP access token** | Profile picture → Manage account → HTTP access tokens. | User's permissions, customizable to lower privileges than the user holds. | Created by user; system admins can manage, edit/delete. |
| **Project HTTP access token** | Project settings → HTTP access tokens. | Applies to the project and its repositories per permission combination. | Project admin creates/manages. |
| **Repository HTTP access token** | Repository settings → HTTP access tokens. | Only the attached repository; no project-level permissions. | Repository admin creates/manages, unless restricted by project admin. |

### 3.1. When to Use Each Type?

- Developer calling personal APIs or cloning repos with personal permissions: personal token.
- Build/release automation needing read or write in a single repository: repository token.
- A system working across multiple repositories in one project: project token, if license and permission model permit.
- Never use one employee's personal token as a shared team credential.
- Never create a project token for a job needing only one repository; broader scope widens blast radius if leaked.

### 3.2. Version-Dependent Governance

Since Bitbucket Data Center **8.8**, project admins can prevent repository admins from editing repository settings via **Restrict changes to repository settings**. This option can stop repository admins from managing repository-level tokens. When a project admin enables this restriction, existing tokens created by repository admins **are not automatically deleted**; they must be inventoried and revoked separately if no longer permitted.

Project/repository token support depends on a Data Center license. Before designing automation, verify license, version, and admin rights on the exact running instance.

## 4. What Can and Cannot HTTP Access Tokens Do?

Tokens can replace passwords for Git over HTTPS or authenticate Bitbucket REST API calls. Tokens **cannot**:

- Log in to the Bitbucket web interface.
- Create new tokens or edit user profile details on behalf of a user.
- Merge pull requests. Atlassian docs explain merging creates a commit, and only a user with a valid email can create commits under this mechanism.
- Exceed the project/repository permissions of the user or the token's granted scope.

For an integration needing only clone/pull, grant Read. Only consider Write if the integration must push branches. Never default to Admin just to avoid permission errors.

## 5. Creating a Personal HTTP Access Token

### 5.1. Steps in Bitbucket

1. Log in to Bitbucket Data Center as your user.
2. Click your profile picture → **Manage account**.
3. Open **HTTP access tokens**.
4. Select **Create token**.
5. Enter a descriptive name indicating app/purpose, such as `local-git-read-2026`.
6. Choose the minimum permissions required for the job.
7. Set an expiry if required or mandated by internal policy.
8. Create the token and store the secret value in an approved password/secret manager.
9. Record owner, purpose, creation date, expiry date, and revocation steps in inventory.

The token name is not secret; the token value is the secret. Never send tokens in tickets, chat, emails, or commits.

### 5.2. Permission Rules

When creating a personal token, default permissions may match the user's current level. Atlassian recommends lowering them to the exact level required. A token should never hold more permissions than its use case.

Examples:

| Need | Minimum permission to evaluate |
| --- | --- |
| Clone/fetch repository. | Repository Read. |
| Push branches to repository. | Repository Write. |
| Edit repository settings or permissions. | Repository Admin, only when truly required. |
| Read project information. | Project Read if REST operations require project rights. |
| Manage project settings. | Project Admin, only for authorized administrators. |

Specific REST endpoints may require higher permissions than a simple Git command. Consult the permission matrix and endpoint docs; never guess from API names.

## 6. Creating a Project or Repository HTTP Token

### 6.1. Repository Token

With Repository Admin permission:

1. Open the repository.
2. Open **Repository settings → HTTP access tokens**.
3. Select **Create token**.
4. Name it for the integrated system, e.g., `ci-checkout-read`.
5. Choose Repository Read if only cloning/fetching; choose Write/Admin only for approved operations.
6. Set an expiry.
7. Store the token in the consuming system's secret store and log owner/expiry.

Repository tokens cannot hold project-level permissions. This is the narrowest choice when a service only needs one repository.

### 6.2. Project Token

A project admin opens **Project settings → HTTP access tokens → Create token**. Tokens can be assigned project and repository permissions within Bitbucket-allowed combinations. Project tokens help services accessing multiple repositories in one project, though their scope exceeds a repository token.

### 6.3. Inheritance and Permission Combination Rules

Bitbucket Data Center enforces constraints:

- Repository permissions are inherited from project permissions.
- A token's repository permission must be equal to or higher than its project permission.
- If a token has Project Write, it cannot have Repository Read; repository permission must be Write or higher.
- Repository tokens cannot hold project-level permissions.

The table below summarizes core capabilities; inspect your running version's UI permission matrix before creating:

| Project permission | Repository permission | Primary capabilities |
| --- | --- | --- |
| Read | Read | Pull and clone repositories. |
| Read | Write | Perform PR actions; push/pull/clone (cannot merge PRs). |
| Read | Admin | PR actions, update repository settings/permissions, push/pull/clone (cannot merge PRs). |
| Write | Write | Project/repository actions per Write; push/pull/clone (cannot merge PRs). |
| Write | Admin | PR actions, manage repository settings/permissions, and Git operations (cannot merge PRs). |
| Admin | Admin | Manage project/repository settings and permissions, Git operations, and create repositories within allowed scope (cannot merge PRs). |

A token's effective permissions remain bounded by the creator's actual permissions and resource rights. A token cannot elevate an account lacking those underlying privileges.

### 6.4. One Token per Integration

Atlassian recommends **one token per integration**. For example, never share one token across:

- CI build for `checkout-api`.
- Release automation.
- Repository reporting script.
- Scanners or third-party apps.

If one system is compromised, its exact token can be revoked without breaking other integrations. Name tokens by system, environment, and purpose—never vague names like `automation`.

## 7. Expiration, Editing, and Revoking HTTP Tokens

### 7.1. Expiration

When creating a token, users can set an expiration date. System admins can mandate token expiry:

1. Open **Settings → Keys and tokens** under System.
2. Enable **Automatic expiry** for HTTP access tokens.
3. Enter the expiry period in days per policy.
4. Save settings.

Once a token is created with an expiry, its expiration date **cannot be edited**. To change lifetime, create a new token per procedure, update the integration, test, and revoke the old token.

### 7.2. Admins Editing or Deleting Personal Tokens

System admins cannot create personal tokens on a user's behalf. Once a user creates one, an admin can:

1. Open **Administration → Users**.
2. Search for the user and open their profile.
3. Select the **HTTP access tokens** tab.
4. Choose **Edit** or **Delete**.

Edit allows changing the name or permissions. If the token already has an expiry, the expiry date cannot be altered.

### 7.3. Admins Editing Project/Repository Tokens

Authorized project or repository admins open:

**Project/Repository settings → HTTP access tokens → Edit/Delete**.

Edit allows renaming or changing permissions; an existing expiry cannot be edited. Deleting/revoking a token blocks new requests using that token, without erasing prior commits, PR comments, pipeline runs, or past actions.

### 7.4. Safe Rotation Procedure

1. Create a new token with least-privilege permissions and appropriate expiry.
2. Update the secret in the integration/CI vault.
3. Run a read-only or safe test confirming the new credential works.
4. Monitor auth errors and verify systems switched to the new token.
5. Delete/revoke the old token.
6. Update inventory and rotation schedules.

If the old token leaked, prioritize immediate revocation per incident procedure before restoring the integration with a new token. Never delay revocation just to avoid interrupting a non-essential task.

## 8. Using HTTP Tokens with Git over HTTPS

Bitbucket Data Center HTTPS clone URLs typically follow:

```text
https://bitbucket.example.com/scm/PROJ/repository.git
```

Substitute host, context path, project key, and repository from the instance's **Clone** button. Never guess URLs when running behind a reverse proxy or custom context path.

### 8.1. Personal Token: Used in Place of Password

Git takes the user's username and the token as password. Safer practice lets Git prompt for credentials rather than embedding tokens in commands:

```bash
git clone https://bitbucket.example.com/scm/PROJ/repository.git

# When prompted:
# Username: Bitbucket username
# Password: personal HTTP access token
```

For REST API calls, Basic authentication works with username and personal token:

```bash
curl --user "alice:PERSONAL_TOKEN" \
  "https://bitbucket.example.com/rest/api/latest/projects/PROJ/repos/repository"
```

Examples show syntax only; never leave real tokens in shell history, committed scripts, or logs. In real environments, inject credentials from secret managers/credential helpers and ensure logs redact secrets.

### 8.2. Project/Repository Token: Note Bearer Mechanism

Bitbucket Data Center 11.0 HTTP access token docs state project/repository tokens use **Bearer authentication** for Git and REST APIs, rather than passing the token with a username in Basic authentication. REST example:

```bash
curl --header "Authorization: Bearer REPOSITORY_OR_PROJECT_TOKEN" \
  "https://bitbucket.example.com/rest/api/latest/projects/PROJ/repos/repository"
```

Git HTTPS example using the Authorization header:

```bash
git -c http.extraHeader="Authorization: Bearer REPOSITORY_OR_PROJECT_TOKEN" \
  clone https://bitbucket.example.com/scm/PROJ/repository.git
```

**Documentation caveat on authentication:** the same Atlassian page currently contains a lower section mentioning `x-token-auth`/Basic Auth alongside Bearer examples, whereas the top warning states project/repository tokens use Bearer only. Because the doc contains inconsistent guidance, prioritize the explicit Bearer warning for project/repository tokens, test against your exact instance version before rollout, and re-verify against Atlassian docs for your deployed release. For Git LFS, Atlassian documents a Bearer compatibility issue (BSERV-13613) and recommends Basic authentication for Git LFS; if LFS flows are critical, test supported auth methods or consider SSH access keys.

### 8.3. Never Embed Tokens in URLs

Never use the form:

```text
https://username:TOKEN@bitbucket.example.com/scm/PROJ/repository.git
```

Credentials in URLs can leak into:

- Shell history and process argument listings.
- `.git/config` inside working copies.
- CI logs, debug output, and artifacts.
- Proxy logs or intermediary telemetry.

If a token is ever committed or logged, revoke/rotate it and remediate commit history/artifacts per secret-incident procedures. Removing a token in a new commit does not erase it from older commits.

## 9. SSH Keys: Two Purposes and Three Scopes

Bitbucket Data Center supports two groups of SSH keys:

1. **SSH user key:** bound to a user account, carrying that user's identity and rights.
2. **SSH system access key:** bound to a project or repository for systems like build/deploy servers without storing an individual user's credentials.

System access keys have two scopes:

- **Repository access key:** applies to one repository.
- **Project access key:** applies to all repositories in the project.

| Key | Identity/permission | Managed where | Use case |
| --- | --- | --- | --- |
| Personal SSH key | User account and user's rights. | Profile → Manage account → SSH keys. | Developer clone/push from workstation. |
| Repository access key | System identity, Read or Read/Write on repo. | Repository settings → Access keys. | CI reading a single repo or dedicated service. |
| Project access key | System identity, Read or Read/Write on all repos in project. | Project settings → Access keys. | Build server accessing multiple repos in one project. |

Personal keys cannot be reused as system access keys and vice versa. System access keys do not consume extra Bitbucket user licenses. One system key can be registered across multiple projects/repositories, though reuse widens blast radius if the private key leaks.

## 10. Generating SSH Key Pairs Safely

### 10.1. Selecting an Algorithm

Bitbucket Data Center supports key types including ED25519, RSA2, ECDSA, DSA, and in current versions ED25519-SK/ECDSA-SK. DSA is not recommended. System admins can restrict allowed key types and enforce minimum key lengths.

Operational recommendations:

- Use ED25519 if clients and instance policy allow it.
- Use RSA2 with sufficient bit length (Atlassian advises at least 2048 bits when using RSA) if compatibility requires it.
- Never generate weak key types just to bypass policy; ask admins to review policy via security channels if a valid need exists.
- Use separate keys for critical roles; avoid sharing one private key between developers and CI.

### 10.2. Generating Keys on macOS/Linux

```bash
ssh-keygen -t ed25519 \
  -C "checkout-ci-read" \
  -f ~/.ssh/id_ed25519_bitbucket_dc_checkout
```

If using RSA per policy:

```bash
ssh-keygen -t rsa -b 3072 \
  -C "checkout-ci-read" \
  -f ~/.ssh/id_rsa_bitbucket_dc_checkout
```

This creates two files: the private key (no `.pub` extension) and the public key (`.pub` extension). Set a passphrase on the private key where agent/CI management supports it. Never send private keys to admins; share only the public key.

### 10.3. Generating Keys on Windows

Windows OpenSSH supports the same `ssh-keygen` command in PowerShell:

```powershell
ssh-keygen -t ed25519 -C "developer-workstation" -f "$env:USERPROFILE\.ssh\id_ed25519_bitbucket_dc"
```

Verify both files in `.ssh`. Keep the private key solely on authorized machines/agents; the public key can be registered in Bitbucket.

### 10.4. Checking Fingerprints

Bitbucket assigns a SHA-256 fingerprint to SSH keys for admin identification. Compare fingerprints between registered keys and inventory/owners. Never verify identity by label alone, since labels can collide or be edited.

## 11. Registering an SSH User Key

First, a system admin must enable SSH access on the instance. Then the user:

1. Opens profile picture → **Manage account**.
2. Selects **SSH keys → Add key**.
3. Pastes the public key contents (e.g., from the `.pub` file).
4. Sets a label identifying the machine/device, e.g., `workstation-win11`.
5. Sets an expiry if required by policy.
6. Saves the key and verifies the fingerprint.
7. Opens a repository, selects **Clone → SSH**, and uses the exact SSH URL.

An SSH user key operates with the user's rights. If the user holds Write on multiple repositories, their personal key can perform Git writes there too. When a user leaves a group or loses repo access, key-based access updates accordingly.

### 11.1. One User Can Have Multiple Keys

Register separate personal keys for different workstations/devices. Label them by device and owner, e.g.:

- `laptop-dev-2026`
- `desktop-build-lab`
- `workstation-vdi`

If a device is lost, delete only that device's key rather than deleting every key the user owns. Never share one private key across a personal laptop, CI box, and coworker's workstation.

## 12. Registering an SSH System Access Key

### 12.1. Prerequisites

System admins must:

- Enable SSH access for Git on Bitbucket Data Center.
- Enable **SSH access keys enabled**.
- Permit the key type and minimum length per policy.
- Ensure the consuming system holds the matching private key.

System access keys are designed for build/deploy systems, enabling clones/pulls or pushes without storing an employee's username/password.

### 12.2. Adding a Repository Access Key

1. Generate a dedicated key pair for the build/deploy service.
2. Store the private key in the system's secret store/credential manager.
3. Copy the public key.
4. Open **Repository settings → Access keys → Add key**.
5. Set a label identifying the service and owner.
6. Choose **Read** if only cloning/pulling; choose **Read/Write** only if the pipeline is authorized to push.
7. Set an appropriate expiry.
8. Save and verify fingerprint.

### 12.3. Adding a Project Access Key

A project admin opens **Project settings → Access keys → Add key**, pastes the public key, and selects permissions. A project access key applies to **every repository in the project**; inspect existing repositories and consider future ones before using.

If only one repository is needed, use a repository access key. If a project holds many repos yet a service only needs two, a project key is overly broad; use two separate repository keys to limit blast radius.

### 12.4. Read vs. Read/Write Permissions

| Permission | Git operations | When to use |
| --- | --- | --- |
| **Read** | Clone, fetch, pull. | CI test/build, code scanners, deploy systems fetching source only. |
| **Read/Write** | Read plus supported Git push/merge operations. | Automation authorized to write branches/tags per approved workflow. |

Never grant Read/Write merely so a system can build artifacts or read source. Pull request merging, branch restrictions, and hooks remain subject to separate controls; access keys should not bypass review/merge gates.

### 12.5. Important Caveat on GPG Commit Signatures

Atlassian notes that **SSH system access keys can push GPG-unsigned commits even when the Verify Commit Signature hook is enabled**. This is a notable exception:

- Avoid granting Read/Write to build servers unless strictly necessary.
- When a Write key is unavoidable, restrict repositories/branches and system privileges.
- Monitor automation commits and record actor/owner metadata in pipeline runs.
- Never treat the Verify Commit Signature hook as complete enforcement over system access keys.
- If workflow mandates every commit be signed, engineer dedicated signing/automation controls and test with exact key types/versions rather than assuming the hook blocks all system keys.

## 13. Enabling SSH Access on Bitbucket Data Center

Registered SSH keys still fail if the instance's SSH service is disabled or URL/ports are wrong.

### 13.1. System-Wide Configuration

System admin:

1. Open **Administration → Server settings**.
2. Enable **SSH enabled**.
3. Configure **SSH port**.
4. Configure **SSH base URL** to the hostname/port users and build agents actually reach.
5. Save settings.

These settings require the **Bitbucket Server - SSH** app to be enabled. In Data Center installations, configure a load balancer for SSH per deployment architecture.

### 13.2. Default SSH Port and Clone URLs

Bitbucket Data Center typically listens for SSH on default port **7999**. Without port forwarding to port 22, clone URLs take the form:

```bash
git clone ssh://git@bitbucket.example.com:7999/PROJ/repository.git
```

If a load balancer/proxy forwards port 22 to 7999, SSH base URL must reflect the host/port clients connect to; clone URLs may omit `:7999`.

Never copy literal example hosts/ports from docs into live systems. Use the URL shown under the repository's **Clone → SSH** menu and verify against Server settings.

### 13.3. Bitbucket SSH Is Not a Host OS Shell

Bitbucket Data Center runs an embedded SSH server built on Apache Mina SSHD. It does not integrate with the host OS SSH daemon and never grants arbitrary OS shell access. The server accepts only specific Git hosting commands such as `git upload-pack`, `git receive-pack`, `git archive-pack`, and Bitbucket's `whoami` command.

Thus, Bitbucket SSH keys authenticate Git operations, not Linux/Windows shell logins on the Bitbucket host.

## 14. Instance-Level Expiry and Key Type Policies

### 14.1. HTTP Token Expiry

Under System **Settings → Keys and tokens**, admins can enable **Automatic expiry** for HTTP access tokens and define expiry days per policy. When enabled, personal tokens require an expiry. Set lifetimes aligned with risk and automation rotation cadences.

Once created with an expiry, a token's expiration date cannot be changed. To alter lifetime, create a new token and cut over integrations via rotation.

### 14.2. SSH Key Expiry

System admins can enable **Automatic expiry** for SSH keys and specify expiry days. Global expiry applies to existing SSH keys in Bitbucket as well as newly created keys. Afterward, users/systems creating keys can choose only a shorter lifetime than the global limit; otherwise, the configured default applies.

Before enabling global expiry:

1. Inventory personal keys, project access keys, and repository access keys.
2. Check Created dates, owners, usage locations, and CI/Bamboo/deploy dependencies.
3. Notify developers, project admins, and repository admins ahead of time.
4. Plan rotation, testing new keys, and cutover windows.
5. Enable expiry inside a monitored maintenance window.

**Version note:** Atlassian notes SSH keys created prior to Bitbucket 8.7 lack a Created date. When global expiry is enabled for the first time, Bitbucket assigns those keys a creation date equal to the day the policy is enabled. Therefore, do not turn on bulk expiry before assessing impact and notifying integration owners.

### 14.3. Restricting Key Types and Lengths

Under **Settings → Keys and tokens**, admins can:

- Disallow unacceptable SSH key types.
- Set minimum key lengths per algorithm.
- Enforce rules across both personal keys and system access keys.

Changes to allowed key types/minimum lengths affect existing keys too. Non-compliant keys can become unusable and users cannot add weak new keys. Verify client/agent compatibility before tightening policies in production.

## 15. Managing Keys, Changing Permissions, and Revocation

### 15.1. Editing or Deleting Personal SSH Keys

System admins can:

1. Open **Administration → Users**.
2. Locate the user.
3. Open the **SSH keys** tab.
4. Choose Edit or Delete.

Users can also manage their own keys under **Manage account → SSH keys**. Deleting a lost/unused key immediately stops it from authenticating new Git operations.

### 15.2. Editing System Access Keys

Project/repository admins open **Project/Repository settings → Access keys**. They can edit labels or permissions where keys are registered. Key material and expiration dates cannot be edited after creation; to rotate keys or change expiry, generate a new key pair, register it, and migrate systems before deleting the old key.

### 15.3. Deleting Keys Used in Multiple Places

A single system SSH key may be reused across multiple projects/repositories. When deleting, the UI displays only locations the operator has permission to view. Other registrations may remain hidden. To ensure a key is removed from **every** location, Atlassian requires a global administrator or sysadmin to perform the cleanup.

Therefore:

- Never delete a key from just the first repository and assume the credential is revoked globally.
- Maintain an inventory tracking every project/repository holding each public key.
- Have a global admin audit all usages when revoking a compromised key or retiring a service.
- After deleting the key in Bitbucket, remove the private key from secret managers/runners and rotate elsewhere if shared outside Bitbucket.

### 15.4. SSH Key Rotation Procedure

1. Generate a new key pair for the same service, labeled with version/date.
2. Register the new public key on the proper repository/project.
3. Store the new private key in the secret manager and update agents/CI.
4. Test clone/fetch, then test write operations in a sandbox if Read/Write is granted.
5. Switch all integrations to the new key.
6. Remove the old key from all registered locations.
7. Purge the old private key from runners/vaults and update inventory.

If an old private key is compromised, revoke immediately without waiting for staged cutover. Generate a replacement key and restore service per incident runbooks.

## 16. Using Tokens/Keys in CI and Automation

### 16.1. Choosing Credentials by Need

| CI task | Preferred choice to evaluate | Permission |
| --- | --- | --- |
| Clone one repository over SSH. | Repository SSH access key. | Read. |
| Clone multiple repos in one project over SSH. | Project SSH access key. | Read. |
| Clone over HTTPS or call REST API. | Repository/project HTTP token. | Read or required endpoint permission. |
| Call REST API as a user identity. | Personal HTTP token. | Minimum for user use case. |
| Push branches/tags automatically. | Approved system SSH access key or project/repo token. | Write, narrowest scope. |
| Merge PR. | Appropriate user/service identity merge flow; do not assume HTTP tokens merge. | Per merge checks and product rights. |

### 16.2. Credential Storage

- Use a secret manager or CI credential vault.
- Restrict who can read/write secret variables.
- Separate credentials across development, staging, and production.
- Never print environment variables or enable shell tracing in commands handling secrets.
- Never bake private keys/tokens into repositories, Docker images, caches, or artifacts.
- Separate source-read rights from branch/deploy write rights.
- Assign an owner, review date, and expiry to every integration.

### 16.3. Build Server SSH Clone Example

```bash
# Private key loaded by CI secret manager/SSH agent.
# Matching public key registered as repository/project access key.
git clone ssh://git@bitbucket.example.com:7999/PROJ/repository.git
```

Ensure Bitbucket's host key is verified and recorded in the agent's `known_hosts`. Never disable host key checking to bypass verification errors; doing so exposes clients to connecting to spoofed SSH servers.

### 16.4. Project/Repository Token REST API Example

```bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer REPOSITORY_TOKEN" \
  "https://bitbucket.example.com/rest/api/latest/projects/PROJ/repos/repository"
```

Never use `curl -v` or HTTP debug logging with real tokens if logs can be collected. Target the actual endpoint URL for your instance version; API paths and response fields may change across versions.

## 17. Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| HTTPS returns 401. | Wrong/expired/revoked token, username mismatches token type, wrong URL/context path. | Verify token status, auth method per token type, and Clone URL. |
| HTTPS returns 403. | Valid token lacking permission or user lacks project/repo access. | Check user rights, project permissions, repo permissions, and token permissions. |
| Personal token fails web UI login. | Tokens cannot log in to the UI. | Use the organization's configured user login method. |
| Token cannot merge PR. | HTTP access tokens cannot merge PRs per docs. | Use an appropriate user workflow/identity to merge after review. |
| Project/repository token Basic Auth fails. | Auth difference/config; 11.0 docs contain inconsistent Bearer warning vs. Basic example. | Test Bearer per official warning, check version/KB, avoid rollout before verifying. |
| Git LFS fails with Bearer. | Atlassian documents Bearer Auth issues with Git LFS. | Check BSERV-13613 and version-supported methods; consider SSH or Basic with personal token. |
| SSH reports `Permission denied (publickey)`. | Unregistered public key, wrong private key, SSH disabled, or wrong URL/port. | Check fingerprint, SSH enabled, access key scope, and Clone URL. |
| SSH times out/refused. | Firewall/load balancer not forwarding SSH port or SSH service stopped. | Check SSH port/base URL, LB, DNS, and network path. |
| SSH URL points to wrong host behind proxy. | SSH base URL does not reflect forwarded public host. | Update Server settings to the host/port clients actually reach. |
| SSH key rejected after policy change. | Key type or length no longer allowed. | Generate compliant key, test, and replace old key. |
| Key expires unexpectedly. | Admin enabled global expiry or creation expiry hit. | Check expiry policy, create new key, and update runners. |
| System access key pushes unsigned commits. | System access keys bypass Verify Commit Signature hook. | Restrict Read/Write, monitor automation commits and signing controls. |
| Deleted access key yet another integration still runs. | Key registered on other repos/projects hidden from current admin. | Have global admin inventory all usages and revoke completely. |
| Shared token breaks multiple jobs when revoked. | Multiple integrations shared one token. | Issue separate tokens per integration, migrate jobs, update inventory. |
| Token expired, cannot edit expiry. | Expiry is immutable once created. | Create new token, switch integration, revoke old token. |
| Admin cannot create personal token for user. | System admins cannot create tokens on behalf of users. | User creates their own; admin can edit/delete afterward. |
| Repo admin cannot find HTTP access tokens settings. | Project admin restricted repo settings since Bitbucket 8.8. | Coordinate with project admin; audit existing tokens since policy leaves them intact. |

### 17.1. Authentication Investigation Order

1. **Credential type:** personal token, project/repository token, SSH user key, or system access key?
2. **Endpoint/protocol:** HTTPS Git, REST API, or SSH Git? Are base URL/context path/port right?
3. **Credential state:** is token/key active, un-expired, un-revoked, and loaded with the right secret?
4. **Identity/scope:** does the principal/token hold needed project/repository permissions?
5. **Instance policy:** did SSH enabled, key type/min length, expiry, or repo settings restrictions change?
6. **Client/runtime:** are credential helpers, SSH agents, `known_hosts`, proxy/LB, Git LFS, or CI logs involved?

Never resolve 401/403 errors by blindly granting Project Admin or global Read/Write before identifying root cause.

## 18. Comprehensive Lab Exercise

### 18.1. Context

A hypothetical organization runs Bitbucket Data Center at `https://bitbucket.example.com`, project `PAY`, and repository `checkout-api`. The team needs:

- Developer Alice to clone/push with personal SSH.
- A CI job cloning the repository read-only to run tests.
- Another job calling the REST API to read repository metadata.
- System admin enforcing credential expiry and SSH key type restrictions.

Practice only on an authorized sandbox instance or test repository. Never store real tokens in exercise files.

### 18.2. Creating a Personal SSH Key

1. Alice generates a dedicated ED25519 key pair for her workstation.
2. Alice adds the public key in Manage account → SSH keys.
3. Verify fingerprint and expiry.
4. Copy the repository's SSH clone URL and clone.
5. Test branch/commit/push within Alice's permissions.

Outcome: actions run under Alice's identity; if Alice loses repo access, her personal key cannot bypass it.

### 18.3. Creating a Read-Only Repository System Access Key

1. CI owner generates a dedicated key pair for the build job.
2. Repository admin opens `checkout-api` → Settings → Access keys.
3. Adds the public key with Read.
4. CI loads the private key via SSH agent/secret manager.
5. CI clones the repository and runs tests.
6. Confirm the pipeline cannot push branches.

Outcome: CI can clone/fetch without write rights.

### 18.4. Creating a Repository HTTP Token for a REST Job

1. Repository admin creates an HTTP access token named `ci-repository-metadata-read`.
2. Selects least-privilege permissions and expiry.
3. Stores the token in the secret manager.
4. Uses the Bearer header to call the REST endpoint per Data Center docs.
5. Attempts a request against an out-of-scope sandbox repo; expect denial.
6. Revokes the token and confirms new requests are rejected.

### 18.5. Testing Rotation

1. Create a new token with appropriate expiry.
2. Point the REST job to the new token.
3. Verify the job succeeds.
4. Delete the old token.
5. Log owner, token name, scope, expiry, and revocation date in inventory.

### 18.6. Test Matrix

| ID | Test | Expected result |
| --- | --- | --- |
| T01 | Alice uses SSH user key to clone authorized repo. | Clone succeeds. |
| T02 | Alice uses key on unauthorized repo. | Denied. |
| T03 | CI uses Read repository access key to clone source. | Clone succeeds. |
| T04 | CI uses same Read key to push. | Denied. |
| T05 | REST job uses repository token via Bearer. | Permitted endpoint returns data. |
| T06 | Token expired or revoked. | New requests denied. |
| T07 | Attempt web UI login with HTTP token. | Rejected as user login. |
| T08 | Attempt PR merge with HTTP token. | Merge disallowed. |
| T09 | SSH key uses banned algorithm/length. | Bitbucket rejects registration/use per policy. |
| T10 | Delete system key from one repo while still used elsewhere. | Global admin can inventory and revoke all usages. |

## 19. Operational Checklist

**HTTP access tokens**

- [ ] Distinguished personal, project, and repository tokens.
- [ ] Each token has one integration owner and one specific purpose.
- [ ] Lowest needed permissions selected.
- [ ] Expiry set per policy and inventoried.
- [ ] Tokens never used for web UI login or PR merges.
- [ ] Project/repository tokens verified with version-appropriate auth; Bearer tested.
- [ ] Zero tokens in Git URLs, source code, logs, artifacts, or tickets.
- [ ] Rotation and revocation tested in sandbox.
- [ ] Repository/project tokens created only when license and admin rights permit.
- [ ] Project-level restrictions do not leave legacy unpermitted tokens intact.

**SSH keys**

- [ ] SSH access enabled by admin and SSH base URL/port accurate.
- [ ] Private keys stay on host/secret manager; only public keys registered.
- [ ] User keys and system access keys kept strictly separate.
- [ ] CI uses repository/project access keys with smallest scope.
- [ ] Key types and minimum lengths meet policy.
- [ ] Expiry and rotation schedule have an owner.
- [ ] Host keys/`known_hosts` verified.
- [ ] Read vs. Read/Write chosen per actual task.
- [ ] System access key GPG signing exception evaluated.
- [ ] Global admin maintains full inventory of all system key usages.

**Governance and incidents**

- [ ] System admin planned policy rollout dates and impact on existing keys/tokens.
- [ ] Pre-8.7 legacy keys reviewed prior to enabling global SSH expiry.
- [ ] Offboarding reviews user's personal tokens/SSH keys and owned integrations.
- [ ] Compromised credentials revoked immediately and past Git/REST actions audited.
- [ ] Shared multi-integration tokens/keys split apart.
- [ ] Post-revocation, verify new requests fail and update inventory.

## 20. Self-Check Questions

**Q1.** Which protocols use Bitbucket Data Center HTTP access tokens?  
**Answer:** Git over HTTPS and the Bitbucket REST API.

**Q2.** Can an HTTP access token log in to the web UI?  
**Answer:** No. Tokens are not web UI login credentials.

**Q3.** How do personal tokens differ from project/repository tokens?  
**Answer:** Personal tokens bind to a user and inherit user rights; project/repository tokens bind to their respective resource scopes.

**Q4.** Who can create personal HTTP tokens?  
**Answer:** Users create their own under Manage account; system admins cannot create tokens on a user's behalf.

**Q5.** What license condition applies to project/repository HTTP tokens?  
**Answer:** Requires a Bitbucket Data Center license plus matching project/repository admin rights.

**Q6.** Can a token's expiry be edited after creation?  
**Answer:** No. Create a new token if a different lifetime is needed, migrate integrations, then revoke the old token.

**Q7.** Can a token merge a pull request?  
**Answer:** No per Atlassian's documented HTTP access token limits; merging creates a commit requiring a user with a valid email.

**Q8.** Can a repository token have project-level permissions?  
**Answer:** No. Repository tokens cannot hold project-level permissions.

**Q9.** Why avoid sharing one token across multiple integrations?  
**Answer:** If one system is compromised, you can revoke its exact token without breaking other integrations.

**Q10.** Who does an SSH user key represent?  
**Answer:** The user owning the key; all actions are bounded by that account's permissions.

**Q11.** Who are SSH system access keys meant for?  
**Answer:** Build/deploy servers or automation that should not store an individual user's credentials.

**Q12.** What scope does a project access key cover?  
**Answer:** All repositories inside that project.

**Q13.** What can a Read repository access key do?  
**Answer:** Clone, fetch, and pull; cannot push.

**Q14.** Can the same personal SSH key be reused as a system access key?  
**Answer:** No. Personal user keys and project/repository access keys cannot be reused across types.

**Q15.** Can an SSH system access key bypass the Verify Commit Signature hook?  
**Answer:** It can push GPG-unsigned commits even when that hook is enabled; evaluate the exception and restrict privileges.

**Q16.** Can an admin enforce SSH key expiration across the whole instance?  
**Answer:** Yes. Admins configure Automatic expiry under Settings → Keys and tokens; the policy applies to existing keys too.

**Q17.** Why check keys created before Bitbucket 8.7 prior to enabling global expiry?  
**Answer:** They lack a Created date; upon first enabling expiry, Bitbucket assigns them the policy-activation date as their creation date, potentially expiring many keys together.

**Q18.** Does Bitbucket's embedded SSH server allow opening a host OS shell?  
**Answer:** No. It allows only specific Git hosting commands and is not an OS SSH shell.

**Q19.** Should project/repository tokens use Basic or Bearer?  
**Answer:** Data Center 11.0 docs contain conflicting guidance; the explicit warning requires Bearer. Test on your exact version and account for Git LFS limitations.

**Q20.** Does deleting an SSH access key from one repository guarantee it is revoked across all of Bitbucket?  
**Answer:** No if the key is registered elsewhere. A global admin/sysadmin must audit all usages and revoke comprehensively.

## 21. Key Takeaways

Credential governance in Bitbucket Data Center requires clearly separating **user/project/repository tokens** and **personal/system SSH keys**. Personal tokens and SSH user keys act under user privileges; project/repository tokens and system access keys serve automation within resource boundaries. Every integration deserves its own credential, least privilege, owner, expiry, and revocation process. System admins can mandate token/key expiration and restrict SSH key types and lengths; enabling global SSH expiry requires reviewing existing keys, especially pre-8.7 keys. For system access keys, watch for the exception allowing GPG-unsigned commits even when Verify Commit Signature is enabled. Data Center SSH must be enabled instance-wide with matching SSH base URL/port/load balancer settings. Tokens and keys solve authentication only; project/repository permissions, branch restrictions, merge checks, and review workflows still decide what operations are permitted.

### Official References

- [Atlassian — HTTP access tokens, Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/http-access-tokens-939515499.html): personal/project/repository tokens, permissions, expiry, and Git/REST authentication.
- [Atlassian — Managing HTTP access tokens, Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/managing-personal-access-tokens-1005339986.html): admin edit/delete tokens and mandatory expiry.
- [Atlassian — Managing keys, Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/managing-keys-1822592086.html): admin expiry, allowed key types, minimum key lengths, and managing personal/system keys.
- [Atlassian — SSH user keys for personal use, Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/ssh-user-keys-for-personal-use-776639793.html): user keys, identity, key types, expiry, and registering SSH keys.
- [Atlassian — SSH access keys for system use, Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver/ssh-access-keys-for-system-use-776639781.html): project/repository system access keys, Read/Read-Write, expiry, GPG exception, and key deletion.
- [Atlassian — Enable SSH access to Git repositories, Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/ssh-access-776640358.html): enabling SSH, SSH base URL, port, load balancer, and embedded SSH server.
- [Atlassian — SSH key types and creation](https://confluence.atlassian.com/bitbucketserver085/creating-ssh-keys-1185452165.html): SSH key types and key pair generation.
- [Atlassian — SSH port forwarding, Bitbucket Data Center 10.2](https://confluence.atlassian.com/bitbucketserver102/setting-up-ssh-port-forwarding-1791788502.html): port forwarding and SSH URLs behind proxies/load balancers.
- [Atlassian — Using GPG keys, Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver/using-gpg-keys-913477014.html): signing and verifying commits/tags, Verify Commit Signature hook.