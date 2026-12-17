# Setting Expiration Dates, Rotating, and Revoking Credentials in Bitbucket Cloud

> **Chapter:** Authentication  
> **Module:** `COLLABORATION_BITBUCKET` — learning how to organize collaboration on Bitbucket across workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Pipelines, webhooks, runners, and security.  
> **Scope:** Credential lifecycle management for **Bitbucket Cloud**: account API tokens, repository/project/workspace access tokens, SSH keys, and secrets used in CI/CD. Menu locations and features may vary by role, plan tier, or UI updates.

A pipeline using a token to fetch source code today can break tomorrow when the token expires. Conversely, a token surviving for years without inventory tracking can keep granting access to a retired integration. Credential management therefore requires all three practices: **setting expiration lifetimes**, **rotating before expiration or upon risk**, and **revoking when access is no longer authorized**.

This lesson focuses on safe execution in environments with team repositories, pull requests, and Bitbucket Pipelines. Examples use hypothetical names and do not require creating or supplying real tokens.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **expiration**, **rotation**, and **revocation**, and recognize common credential types in Bitbucket Cloud.
2. Select appropriate lifetimes and scopes when creating API tokens, repository access tokens, or SSH keys; understand workspace-level expiry policies.
3. Rotate credentials for Git, the REST API, and CI/CD via a verified process that minimizes disruption.
4. Revoke tokens/keys when employees leave, integrations retire, or secret exposure is suspected.
5. Re-verify permissions and Git/API operations after swapping credentials without printing or inserting secrets into shell history, commits, or logs.
6. Maintain a tracking table covering owners, storage locations, permission scopes, lifetimes, dependent systems, and revocation evidence.

**Practice prerequisites:** A Bitbucket Cloud account and read access to a test repository. Creating, rotating, or revoking real credentials requires owner or matching admin privileges; exercises can use tokens/keys dedicated to a test environment.

## 2. Three Key Concepts in the Credential Lifecycle

| Concept | Meaning | When It Occurs | Desired Outcome |
| --- | --- | --- | --- |
| **Expiration** | Credential passes its allowed validity timestamp | Reaches the configured expiration date | Requires re-authenticating with a valid credential |
| **Rotation** | Replacing an old secret/key with a new secret/key | Scheduled, ahead of expiry, or after permission changes | Applications transition to the new credential while continuing their tasks |
| **Revocation** | Owner or admin actively invalidates the credential | Integration no longer needed, lost device, suspected secret leak | Old credential is no longer accepted |

**Expiration is not revocation:** a token with two months left before expiry that has leaked must be **revoked immediately**; never wait for its expiration date. **Rotation also does not automatically mean every old token copy is invalidated** if you run two credentials side by side without deleting the old one.

### 2.1. Common Operational Lifecycle

```mermaid
flowchart TD
    A[Request credential] --> B[Create with scopes and expiry]
    B --> C[Active and monitored]
    C --> D{Needs replacement or retirement?}
    D -->|Expiring soon / system change| E[Provision new credential]
    E --> F[Update consumers and verify]
    F --> G[Revoke or let old credential expire per plan]
    D -->|Decommissioned| G
    D -->|Suspected leak| H[Emergency revoke and incident response]
    G --> I[Confirm old credential no longer works]
    H --> I
```

In a secret leak incident, prioritize **blocking unauthorized access** over maintaining uninterrupted uptime. During scheduled rotation with no sign of compromise, provision the new credential, cut over dependent systems, and revoke the old credential per the approved plan.

## 3. Choosing the Right Credential Type

Bitbucket Cloud supports several authentication methods, whose expiration and revocation mechanisms **differ**.

| Credential Type | Bound To | Typical Purpose | Lifetime / Replacement Method |
| --- | --- | --- | --- |
| **Scoped Atlassian API token** | User account; can restrict Bitbucket workspace scope | Git over HTTPS, Bitbucket REST API, integrations authorized under a user identity | Pick expiry at creation; create new token and revoke old one in account management |
| **Repository access token** | Single repository | Automation needing clone/push/API on one repo | Has expiry; supports **Rotate** or revoke in Repository settings |
| **Project access token** | Project and its repositories | Automation serving a group of repos | Has expiry and Rotate/revoke; **Premium feature** |
| **Workspace access token** | Workspace and its in-scope resources | Integrations needing broader scope than a project | Has expiry and Rotate/revoke; **Premium feature** |
| **Personal SSH key** | User account | Git over SSH from developer workstations | Can set expiration date when adding key; generate new key pair, swap public key, delete old key |
| **Repository access key / deploy key** | Repository granted access | Systems only needing clone/pull over SSH | Check key type, permissions, and expiry support; rotate via new key pair and remove old key |
| **Pipeline SSH key / external service secret** | Repository/runner or external system | Checking out other repos, logging into cloud/registries during deploy | Governed by the secret issuer; update config value and revoke at the issuing system |

**Do not lump everything together as a "Bitbucket password."** Personal API tokens follow account permissions and scopes; repo/project/workspace access tokens have concrete resource boundaries; SSH keys authenticate via public/private key pairs.

**Timeline note:** Atlassian stopped allowing new app password creation on **2025-09-09** and disabled existing app passwords starting **2026-06-09**. For current Bitbucket Cloud, use **scoped API tokens** or supported mechanisms instead of legacy instructions asking for app passwords. This does not affect valid SSH key usage. See [Revoke an App password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/) and [API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens).

### 3.1. Choosing the Least-Privilege Scope

Suppose a team operates three systems:

- **Developer laptop:** user runs Git via SSH or an API token matching account permissions.
- **Jenkins reading `payment-api` only:** should use read permissions restricted to that exact repository rather than a workspace admin token.
- **Release automation pushing tags across a project:** needs appropriate write permissions while respecting branch/tag restrictions, and should use a project token only when multi-repo scope is truly required and the plan tier supports it.

For **scoped API tokens** used with Git, Atlassian docs specify `read:repository:bitbucket` for cloning, and both `read:repository:bitbucket` and `write:repository:bitbucket` for cloning and pushing. Scopes never override existing account permissions or branch restrictions. API tokens cannot log into the Bitbucket Cloud web UI. See [Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/).

## 4. Inventorying Credentials Before Scheduling

You cannot safely rotate a token without knowing which applications consume it. Build a **metadata** catalog without recording secrets in the table.

| Attribute | Hypothetical Example | Why Needed |
| --- | --- | --- |
| Identifier / name | `jenkins-payment-read` | Locate the exact credential and avoid deleting the wrong one |
| Type / boundary | `Repository access token` / `payment-api` | Determine blast radius |
| Owner | `platform-ci-team` | Assign accountability for rotation |
| Permitted task | `Clone repo for Jenkins` | Pick minimum scopes |
| Consumer location | Jenkins credential `bb-payment-read` | Know where to update |
| Secret management location | Vault or CI credential store | Avoid storing values in the manifest |
| Created / expires on | `2027-01-10` / `2027-04-10` | Scheduling |
| Reminder date | `2027-03-27` | Allow time for testing |
| Impact if expired | `Builds cannot check out code` | Determine priority |
| Verification evidence | CI run / repo read output | Post-change validation |
| Status | `ACTIVE`, `ROTATING`, `REVOKED` | Track lifecycle |

Dates above are examples only. Use consistent timezones and date formats across governance tools; when a UI shows only a calendar date, verify the exact expiration cutoff timestamp if workflows are time-sensitive.

**The catalog must never contain:** plaintext tokens, private SSH keys, account passwords, `.env` files with secrets, or HTTPS URLs embedding tokens in query/userinfo strings.

### 4.1. Finding Dependent Consumers

Check all of the following concurrently:

1. **Bitbucket account settings:** personal API tokens and personal SSH keys.
2. **Repository / Project / Workspace settings → Access tokens:** resource-dedicated credentials.
3. **Repository settings → Pipelines:** repository variables, deployment variables, SSH keys.
4. **Workspace settings → Pipelines:** workspace variables; shared credentials carry a large blast radius.
5. **External systems:** Git Credential Manager, Jenkins, GitOps, GitHub Actions, self-hosted runners, secret managers, webhook receivers, cron jobs.
6. **Service catalogs and runbooks:** owner names, usage status, key rotation schedules.

Do not inspect only `bitbucket-pipelines.yml`: YAML files may **reference variable names** while the actual secrets reside in the Bitbucket UI or a secret manager. Conversely, a key removed from Bitbucket may still linger in CI, laptops, or backups; revoking at the issuing side is mandatory.

## 5. Setting Expiration Dates: Principles and Timing

Choose expiry based on actual usage duration, exposure impact, and automation maturity for credential replacement.

### 5.1. Decision Rules

- Choose the **shortest operationally viable lifetime** for high-privilege or short-term tokens.
- Always bind a credential to **one clear task/application**, avoiding a single token shared across systems that cannot be updated together.
- Set up **pre-expiry reminders** and a backup owner when the primary owner is away.
- Define a **recovery plan** before setting overly aggressive lifetimes that might halt production.
- Even when the platform permits **No expiry**, consider setting an expiry or running periodic reviews. Having no expiration date does not mean a credential stays safe forever.
- Review permissions and scopes **whenever roles, owners, or integrations change**, even if the token has not expired.

### 5.2. Sample Internal Policy (Not Mandatory Bitbucket Defaults)

| Type / Scenario | Example Lifetime | Reminder | Action at Expiry |
| --- | --- | --- | --- |
| Short-term test API token | 7–30 days | 3–7 days prior | Revoke once testing concludes |
| Read-only CI token | 90 days | 14 and 7 days prior | Reissue/rotate and test checkout |
| Write-enabled deploy token | 30–90 days | 14 days prior, test early | Swap during release window |
| Developer machine SSH key | 180–365 days | 30 days prior | Generate new key pair, swap public key |
| Temporary incident credential | Hours/days | Per on-call shift | Revoke immediately upon completion |

This table is a **process suggestion**. Teams must tailor it to security requirements, automation readiness, and corporate policy.

### 5.3. Enforcing Access Token Expiry Requirements at the Workspace Level

Bitbucket Cloud lets **workspace admins** set the maximum number of days that **access tokens** in the workspace and its projects/repositories may remain valid:

1. Open the target **Workspace**.
2. Go to **Settings → Workspace settings**.
3. Under **Security**, open **Access tokens**.
4. Locate **Access token expiry date range**.
5. Pick an appropriate day range; current documentation notes a **365-day** default and may include a **No expiry** option.
6. Click **Save**, then test creating a token in a test repository to confirm the policy takes effect.

This policy governs **access tokens created inside the workspace**; do not assume it controls expiry for every **personal API token** or SSH key. When policy mandates expiration, the repository/project/workspace access token creation UI disables `No expiry`. See [Require access token expiry](https://support.atlassian.com/bitbucket-cloud/docs/require-access-token-expiry/).

## 6. Creating a Personal API Token with Expiry and Scopes

Scenario: a developer needs Git HTTPS or an API tool under their personal identity.

### 6.1. Steps on Atlassian Account

1. Click your account avatar in Bitbucket Cloud → **Account settings**.
2. On the Atlassian Account page, select **Security**.
3. Open **Create and manage API tokens**.
4. Click **Create API token with scopes**.
5. Enter a task-oriented name such as `git-cli-work-laptop` and an **expiry date**.
6. Select the **Bitbucket** application.
7. Pick the exact **scopes**. Git cloning needs only matching read scope; pushing needs read + write scopes and matching repository permissions.
8. Review details and click **Create token**.
9. Copy the secret **once** into an approved credential manager or secret store; the UI will not show it again afterward.
10. Record metadata (owner, scope, expiry, consumer) in the credential catalog **without saving the token value**.

If an option to restrict to a workspace is available, prefer scoping to the necessary workspace. API tokens used for Git HTTPS must follow Atlassian's Git workflow guide; **never embed the token in a Clone URL and commit that URL to a README**.

### 6.2. Testing Authentication Without Exposing the Token

Example checking repository read access over HTTPS:

```bash
# URL contains no token; Git/credential manager will prompt when needed.
git ls-remote https://bitbucket.org/commerce-team/payment-api.git HEAD
```

When using an API token, configure an organization-supported Git credential manager or enter credentials at interactive prompts. Atlassian docs require your **exact case-sensitive Bitbucket username** when using an API token for Git commands; for the REST API, follow the username rules of that specific auth method. Never assume Git and REST always use the same username.

**Never use commands like:**

```text
https://USERNAME:REAL_TOKEN@bitbucket.org/workspace/repo.git
```

This string is an **insecure pattern**, shown only to recognize and avoid; it can be recorded in shell history, logs, or remote config. If ever used, replace the token and clean up storage locations.

### 6.3. Forgotten or Lost API Token Value

You cannot ask Bitbucket to redisplay an old token's secret. The proper fix is to **create a new token**, update consumers, verify operation, and **revoke the old token** at:

**Account settings → Security → Create and manage API tokens → select token → Revoke → Confirm**.

Ensure you select the right token: one account may hold several API tokens for different applications. See [Create an API token](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token) and [Revoke an API token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-api-token/).

## 7. Repository, Project, and Workspace Access Tokens

These tokens belong to Bitbucket Cloud resource boundaries and suit many machine-to-machine integrations better than personal account tokens.

### 7.1. Where to Create and Revoke

| Token | Management Page | Scope and Conditions |
| --- | --- | --- |
| **Repository access token** | Open repo → **… → Settings → Security → Access tokens** | That repository only |
| **Project access token** | Open project → **… → Settings → Security → Access tokens** | Project and its repos; **Premium** |
| **Workspace access token** | Open workspace → **Settings → Workspace settings → Security → Access tokens** | Workspace scope; **Premium** |

Only users with corresponding administrative rights can create/rotate/revoke them. Menu labels may vary, so verify **the scope displayed on the token creation page** before picking scopes and expiry.

### 7.2. Creating a Repository Access Token with an Expiration Date

Example: Jenkins only clones `payment-api`:

1. Open repository `payment-api` in the right workspace.
2. Go to **… → Settings → Security → Access tokens**.
3. Click **Create access token**.
4. Name it clearly, e.g., `jenkins-payment-read`.
5. Under **Expiry**, choose **Expires on** and pick a date within the workspace admin's maximum limit.
6. Grant only required **repository read permissions**; never add write or admin just because you are setting up CI.
7. Click **Create** and copy the secret once into Jenkins's credential store.
8. Run a test repository-read job and record evidence without recording the secret.

Tokens cannot be retrieved from the UI after creation. When scopes must change, create a brand-new token with the right permissions rather than expecting Rotate to edit scopes.

### 7.3. The Rotate Access Token Feature and Transition Window

Bitbucket Cloud offers a **Rotate** action for repository, project, and workspace access tokens on their respective management pages. Rotating lets you pick a **new expiry** and receive a **new secret**, while **preserving the scopes** of the rotated token.

Under current documentation, usability of the old token after rotation is capped:

| Old Token Status at Rotation | Old Token After Rotation |
| --- | --- |
| Already expired | Remains invalid |
| 30 minutes or less remaining | Usable only until its original expiration time |
| More than 30 minutes remaining | Remaining validity is shortened to roughly **30 minutes** |

**Practical consequence:** Never click Rotate expecting to update Jenkins, runners, and external apps the next day. Plan credential replacement **within this brief transition window**. If you need a longer transition window and plan/quota permits, consider **creating a second token** with the right scope, migrating systems, verifying, and then **revoking the old token**. Those are two distinct approaches.

See [Rotate a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/), [Rotate a project access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-project/), and [Rotate a workspace access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-workspace/).

## 8. Rotating SSH Keys and How They Differ from Tokens

SSH uses a **key pair**:

- **Private key:** stays solely on the authorized device, runner, or secret vault; never sent to Bitbucket.
- **Public key:** added to the matching account/repository so Bitbucket accepts authentication.

There is no operation that transforms an old public key into a new one while keeping the same private key. Rotating an SSH key means **generating a new key pair**, adding the new public key, testing on the target device/system, then removing the old public key and disposing of the old private key per policy.

### 8.1. Setting Expiry on Personal SSH Keys

Atlassian supports an **Expiry** field when adding a personal SSH key:

1. Open **Personal Bitbucket settings → Security → SSH keys**.
2. Click **Add key** and enter a device-identifying label.
3. Paste the **public key** (`.pub` file content), never the private key.
4. Under **Expiry**, select **Expires on** and pick an expiration date; the UI may also allow **No expiry**.
5. Click **Add key** and test SSH authentication from the device.

Per personal SSH key documentation, the default displayed expiry range is **365 days**. Users should select lifetimes per organizational policy rather than defaulting to `No expiry`. See [Set up personal SSH keys on Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-windows/).

### 8.2. Example Key Rotation on a Developer Workstation

On **the owner's own machine**, generate a new key under a separate filename so the old key remains intact during testing:

```bash
# Generate a new key pair; do not overwrite the active personal key.
ssh-keygen -t ed25519 -C "work-laptop-rotation" -f "$HOME/.ssh/id_ed25519_bitbucket_new"

# Display the public key for registration on Bitbucket; this is not the private key.
cat "$HOME/.ssh/id_ed25519_bitbucket_new.pub"

# Test login using the exact new private key.
ssh -i "$HOME/.ssh/id_ed25519_bitbucket_new" -o IdentitiesOnly=yes -T git@ssh.bitbucket.org
```

Before running the SSH test, add the **new public key** to Bitbucket and verify the host key per standard organizational SSH procedures. Once testing succeeds, update `~/.ssh/config` or your app's SSH config to point to the new key.

Only delete the **old public key** from Bitbucket and retire the old private key per policy after confirming all needed Git clones/pushes work with the new key. Never accidentally delete a key shared across other machines. For repository access keys and Pipeline SSH keys, workflows and expiry options may differ from personal SSH keys; inspect the specific settings page and secret issuer.

### 8.3. Keys on CI/CD Execution Machines

Never use a **developer's personal private SSH key** as a shared key for a runner. Generate a dedicated key per automation task with minimum privileges, documenting its owner and rotation schedule. When a runner is replaced or decommissioned, remove its public key wherever access was granted and purge the secret from the runner environment.

## 9. Zero-Downtime Rotation Workflow for CI/CD

Scenario: Jenkins `payment-build` uses a repository access token to clone `commerce-team/payment-api`. The token expires in 10 days, while branch protections and PRs depend on uninterrupted CI.

### 9.1. Overlap Method: Create New Credential, Then Revoke Old

Prefer this method when multiple systems need testing and **two tokens may coexist briefly**.

1. **Inventory:** identify `payment-build`, secret location, Read permissions, and expiry date. Confirm no other service shares the token.
2. **Create new token:** same repository, sufficient scopes, appropriate expiry; record secret-free metadata.
3. **Update secret store:** add the new value to Jenkins credentials or the secret manager. Never send tokens via chat/email.
4. **Test the new path:** run a test job with the new credential; verify Git checkout and any required API calls.
5. **Cut over production:** switch the main job reference to the new token and verify at least one critical run succeeds.
6. **Revoke old token:** go to Bitbucket **Repository settings → Security → Access tokens** and revoke the old token.
7. **Post-check verification:** confirm the new credential keeps working, the old credential is rejected in an isolated auth check, and no job references the old secret.
8. **Update manifest:** record rotation date, new expiry, owner, test evidence, and `REVOKED` status for the old credential.

**Note:** Creating a new token **does not automatically invalidate the old token**. Explicit revocation is required.

### 9.2. Using the Rotate Button

If the team chooses the access token **Rotate** button:

1. List all consumers beforehand; prepare permissions to update secrets and run test jobs.
2. Click **Rotate** under Access tokens and select a new expiry.
3. Write the new secret immediately into the secret manager/Jenkins.
4. Switch consumers and run verification within the **transition window of roughly 30 minutes max**.
5. Confirm all consumers use the new token; if issues occur after the old token expires, resolve via the new secret or issue a replacement token rather than attempting to roll back to the old token.
6. Record completion and evidence; if compromise is suspected, follow the emergency revocation playbook instead of waiting on a schedule.

### 9.3. Bitbucket Pipelines Example Using a Secured Variable

Within a repository, Pipelines can reference tokens via **Repository variables**, **Deployment variables**, or **Workspace variables**. Example:

```yaml
# bitbucket-pipelines.yml illustrating variable reference.
# BB_REPO_TOKEN must be created in Settings and marked Secured.
image: alpine:3.20

pipelines:
  custom:
    credential-check:
      - step:
          name: Check configured credential
          script:
            - test -n "${BB_REPO_TOKEN:-}"
            - echo "Credential variable is configured"
```

**Limitation of this example:** This step only checks that **the variable is non-empty**; it does not verify that Bitbucket accepts the token or that it has required scopes. To truly verify, the job must run an approved Git/API call against a test resource while preventing secret output to logs; never embed the token in URLs or `echo` it.

When rotating, update the exact variable supplied to the job. Same-named variables can exist at multiple levels; Pipelines precedence order is **Pipeline > Deployment > Repository > Workspace**. If you update a `Workspace variable` while the step reads a same-named `Deployment variable`, the job will keep picking up the old value.

**Secured variables** mask values in the UI/logs, yet do not prevent every leak vector. Scripts or users able to run/edit pipelines could intentionally exfiltrate data; never print tokens, save them into artifacts, or enable shell tracing while handling secrets. See [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/).

## 10. Revoking Credentials: Planned and Emergency Workflows

### 10.1. Planned Revocation

Examples: an integration app is retired, a developer replaces a laptop, a Jenkins job is decommissioned.

1. Confirm the exact credential, owner, and dependent consumers.
2. If any consumer still needs functionality, migrate it to a new credential and test first.
3. On the right management page, select **Revoke** for tokens or **Remove/Delete** for public SSH keys.
4. Test authenticating with the old credential in a fresh session; confirm access is denied.
5. Purge remaining secret copies from Jenkins, runners, vault paths, Git Credential Manager, or retired machines.
6. Update manifests and operational tickets; avoid leaving stale access behind.

| Type | Typical Revocation Location | Effect After Revocation |
| --- | --- | --- |
| Personal API token | Atlassian Account → Security → Create and manage API tokens → Revoke | Apps using that token lose API/Git HTTPS access |
| Repository access token | Repository settings → Security → Access tokens → Revoke | Apps using that token lose repository access |
| Project access token | Project settings → Security → Access tokens → Revoke | Apps using that token lose project access |
| Workspace access token | Workspace settings → Security → Access tokens → Revoke | Apps using that token lose workspace access |
| Personal SSH key | Personal Bitbucket settings → Security → SSH keys → Remove/Delete | Devices using that key can no longer authenticate via the removed public key |
| Pipeline key / external secret | Credential issuer + Pipelines/runner settings | Loses access on target systems once revoked at the issuer |

Never treat **deleting a variable in Pipelines** as proof that a token has been revoked in Bitbucket or a cloud provider. Deleting the variable only removes that local reference; the token itself may remain valid at the issuing service.

### 10.2. When a Token or Private Key Is Suspected of Exposure

During an incident, the order differs from scheduled rotation:

1. **Assess blast radius:** which token/key, scopes, repos/projects/workspaces, and systems could be accessed.
2. **Immediately revoke or disable** the suspected credential at its issuer; do not wait for consumers to cut over if exploitation risk exists.
3. **Issue replacement credentials** from a trusted environment with minimal permissions and suitable expiry.
4. **Audit trails:** inspect Git/PR actions, repo setting changes, webhooks, variables, Pipeline runs, and access logs across relevant systems where audit logs exist.
5. **Remediate downstream impact:** if a secret was ever committed, assess Git history and exposure severity; revocation is only the first step—deleting the line alone is insufficient.
6. **Restore operations:** update authorized consumers; confirm the new credential works and the old one is invalid.
7. **Document the incident:** timestamps, responders, affected resources, evidence, and preventive measures per organizational process.

**Distinction:** Revoking a token blocks **future authentication/operations using that credential**; it does not undo commits already pushed, artifacts already published, or data already read prior to revocation.

### 10.3. When a Team Member Leaves

Offboarding requires layered actions:

- Revoke **personal API tokens and personal SSH keys** per account permissions/workflows.
- Remove the user's access from workspaces/projects/repositories per policy.
- Rotate **shared tokens**, deploy keys, or shared credentials if the departing member had access to view or export them.
- Review bot/service account permissions to avoid breaking legitimate integrations while closing gaps.
- Audit active access tokens lacking an owner; assign a new owner or revoke them.

Never assume "removing a member from the workspace is enough" to neutralize secrets they may have copied earlier.

## 11. Post-Rotation/Revocation Verification and Scheduled Governance

A credential change is complete only with **clear verification evidence**.

| Check | Expected Status | Evidence to Record |
| --- | --- | --- |
| Git clone/`ls-remote` with new credential | Succeeds | Exit code/commit SHA, no token included |
| Git or API with old credential in fresh session | Rejected after revoke/expiry | HTTP 401/403 or expected auth failure |
| Pipeline using new token | Check job succeeds | Build/run link, test outcome |
| Related webhooks/deployments | No unplanned disruption | Health check or deploy run |
| New credential scopes | Sufficient, not excessive | Approved scope list |
| Secret store/runners | No remaining references to old credential | Ticket and config check |
| Credential catalog | Owner, expiry, status, action date updated | Governance record |

**Avoid false positives:** `git ls-remote` succeeding after revoking an old token might happen because Git falls back to **an SSH key or another cached credential**. To verify the old token is truly rejected, test in an **isolated, controlled authentication session** without disrupting active workstations/CI. Never print credentials into logs just to "see which token is being used."

### 11.1. Reminder Schedules and Periodic Reviews

Weekly/monthly, or based on team risk level, audit:

- Credentials expiring within 30/14/7 days (example internal thresholds).
- Tokens/keys without an owner or with unknown consumers.
- High-privilege credentials, overly long expiry, or `No expiry`.
- Credentials belonging to staff who changed teams or departed.
- Prior rotations lacking evidence that the old token was revoked.
- CI/Pipelines and runners referencing retired variable names or credentials.

Reminders **do not replace** revocation. An alert merely says "expiring soon"—an owner must still issue the replacement, test it, and end the old credential's lifecycle.

### 11.2. Sample Secret-Free Manifest

```yaml
credential_id: jenkins-payment-read
type: repository_access_token
scope_resource: commerce-team/payment-api
permissions:
  - repository_read
owner: platform-ci-team
consumer:
  - jenkins-payment-build
secret_location: managed-ci-credential-store
created_on: 2027-01-10
expires_on: 2027-04-10
rotation_due_on: 2027-03-27
status: ACTIVE
last_verified: 2027-02-05
```

This is an **illustrative learning template**, not a chapter metadata YAML file. Values in the manifest grant no access; `secret_location` describes only **where the secret is managed** and never contains the secret itself or credential-embedded URLs.

## 12. Common Errors and Root-Cause Identification

| Symptom | Possible Cause | Appropriate Check |
| --- | --- | --- |
| API token over Git HTTPS returns 401 | Expired/revoked token, wrong username, or insufficient scopes | Check expiry, Bitbucket username, and scopes |
| API token clones but cannot push | Missing write scope, Write permission, or branch restriction | Check scopes, repo permissions, and target branch |
| After Rotate, Jenkins fails within 30 minutes | New secret not updated before old token invalidated | Update new secret and re-test; do not rely on old token |
| Updated Workspace variable, yet job uses old value | Same-named Deployment/Repository variable overrides it | Check override precedence and actual job step |
| New SSH login fails | Public key not registered, wrong private key active, or host key mismatch | Check key pair, `ssh -i ... -T`, agent/config |
| Repo access token revoked, yet build still passes | Build uses a different credential or cached auth | Verify actual credential and test old token in isolation |
| Project/Workspace access token option missing | Insufficient permissions or plan tier unsupported | Check admin rights and Premium requirement |
| `No expiry` option missing when creating token | Workspace admin mandated expiration limits | Check Access token expiry date range |
| Cannot view secret of an already-created token | Tokens display only once by design | Create/rotate a new token and update consumers |
| Token appears in logs/artifacts | Script prints variables or writes data to files | Emergency revoke, inspect logs/artifacts, and fix script |
| After offboarding, a bot can still clone the repo | Bot uses its own token/SSH key or different permissions | Audit bots, service accounts, and shared secrets |

Never resolve issues by granting workspace-wide Admin or disabling branch restrictions. Pinpoint the exact authentication/permission cause before changing scopes or policies.

## 13. Real-World Scenario: Rotating a Jenkins Token Before Release

The Payment team is preparing to release `payment-api` at month-end. Jenkins uses repository access token `jenkins-payment-read`; the token expires in 10 days, and builds need repository clone access.

**Initial inventory assumptions:**

```text
Repository: commerce-team/payment-api
Token: jenkins-payment-read (secret value not recorded)
Type: Repository access token
Permission: Read repository
Owner: Platform CI
Consumer: Jenkins payment-build
Expiry: 10 days remaining
Risk: unable to check out code, PRs missing build status
```

### Transition-Window Plan

1. The owner picks a quiet window with no active release in progress.
2. Create a **second Read-only token** with compliant expiry; leave the old token running temporarily.
3. Update the Jenkins credential and run a build on a test branch.
4. Confirm Jenkins posts build status on the test PR without leaking credentials in logs.
5. Switch the main job to the new token and run verification on the release branch.
6. Revoke **the old token** and confirm it is rejected in an isolated session.
7. Update the manifest, change log, and new expiry schedule.

If the team instead uses **Rotate** directly on the old token, schedule the Jenkins update within the **~30-minute max window** with on-call monitoring ready. Never plan "Rotate today, fix CI tomorrow."

### Outcome from the Scenario

Success means **CI continues passing with the new token**, **the old token no longer has access**, and the new expiry date and owner are recorded. Merely having "created a new token" does not finish rotation.

## 14. Practice and Self-Assessment

### Practice A — Identifying Expiration Policies

On a practice workspace/repository you are allowed to read:

1. Identify which credential types are in use by **name and scope**, without viewing or copying secrets.
2. If you have workspace admin access, locate **Access token expiry date range** and record the policy. If unauthorized, record `UNKNOWN`.
3. Pick a hypothetical automation job and propose its scope, expiry, owner, storage location, and reminder date.
4. Explain why a broad personal token should not be used for a job that only clones one repository.

### Practice B — Rotating a Test Credential

In a **test** environment:

1. Create a read-only repository access token with a short compliant expiry; copy the secret once into a credential manager.
2. Verify repo read access using a client with appropriate access.
3. Create a second token or use Rotate per the test plan; switch the client to the new token.
4. Run a test with the new token and confirm success.
5. Revoke the old token and attempt old authentication in an isolated session; confirm rejection.
6. Record evidence containing only timestamp, credential ID, outcome, and operator.

Never put real tokens into submitted work, READMEs, screenshots, or logs. Never practice revoking production credentials.

### Self-Check Questions

1. What is the difference between expiration, rotation, and revocation?
2. Why should you not wait until expiration to revoke a token suspected of compromise?
3. Roughly how long does a repository access token's **Rotate** feature let the old token remain usable?
4. How do a **personal API token** and a **repository access token** differ in ownership/scope?
5. Which policy can hide the `No expiry` option when creating an access token?
6. Why does changing a Workspace variable not always change the token a job uses?
7. What should you verify before deleting an old public SSH key?
8. Why does a passing job alone not prove the old credential was revoked?
9. Which fields belong in a manifest, and which data must never be stored there?
10. If a Read-only token cannot push, should you grant Workspace Admin to fix it?

**Pass criteria:** The learner chooses appropriate credential types and expiries, describes a verified replacement workflow, confirms revocation in a separate authentication session, and knows how to handle suspected secret leaks.

## 15. Official References

Official **Bitbucket Cloud** documentation, verified against UI/features published as of **December 2026**:

- [API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens)
- [Create an API token](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token)
- [Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/)
- [Revoke an API token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-api-token/)
- [Revoke an App password — app password retirement timeline](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/)
- [Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/)
- [Create a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-access-token/)
- [Rotate a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/)
- [Revoke a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-repository-access-token/)
- [Rotate a project access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-project/)
- [Rotate a workspace access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-workspace/)
- [Require access token expiry](https://support.atlassian.com/bitbucket-cloud/docs/require-access-token-expiry/)
- [Set up personal SSH keys on Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-windows/)
- [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Recommended practices for secrets in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/kb/recommended-practices-for-managing-secret-data-in-bitbucket-pipelines/)

Features, plan scopes, and UIs may change. When configuring authentication policies for production repositories, consult current Atlassian documentation and your organization's security requirements.
