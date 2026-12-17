# Building an Incident Response Process for Compromised Accounts or Tokens

> **Module:** `COLLABORATION_BITBUCKET` — organizing development collaboration on Bitbucket via workspaces, Git repositories, access permissions, branches, pull requests, and code reviews; leveraging merge checks, Bitbucket Pipelines, webhooks, runners, and security controls to manage code changes and team releases.  
> **Chapter:** Security.  
> **Scope:** **Bitbucket Cloud** and related **Atlassian** accounts; do not copy verbatim to Bitbucket Data Center. Workspace names, IPs, repos, token names, events, and drill timelines are **fictional**. Never take actions on production without authorization.  
> **Note:** This is a **training playbook**, not a substitute for your organization's official incident-response policy; during a live incident, follow approved on-call/security/incident commander procedures. Menus and administrative controls vary by Bitbucket plan, Atlassian Guard tier, managed account type, and admin rights. Atlassian documentation details were verified as of **December 2026**.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish a **compromised Atlassian account** from an **exposed API token/access token/OAuth grant/SSH key/Pipelines secret**, and evaluate abusable permissions.
2. Build a playbook following **detect → declare incident → contain → preserve evidence → revoke → investigate → reissue → verify → improve**.
3. Prioritize early-stage actions: reach out over a trusted channel, identify principals, **revoke suspected leaked credentials**, halt sensitive deployments per authority, and avoid destroying evidence.
4. Navigate to the exact places to revoke **Atlassian API tokens**, **repository/project/workspace access tokens**, **OAuth app authorizations/consumers**, **personal SSH keys**, **repository access keys**, and **webhook signing secrets**.
5. Explain why **changing a password or signing out sessions does not automatically revoke all tokens**, and why **Rotate** does not always substitute for urgent **Revoke**.
6. Locate and replace **Secured variables** in Pipelines while revoking secrets at **external issuers**; audit build logs, artifacts, and runners.
7. Gather evidence from **recent devices, Bitbucket workspace audits, Git history, PR activity, Pipelines/deployments, webhooks, cloud IAM, and vendor logs** without printing credentials.
8. Classify impact across **source code, PR/branch rules, packages, CI/CD, deployment infrastructure, and sensitive data**.
9. Construct a responsibility matrix spanning incident commander, security, identity/workspace admin, repo owner, and release owner, including independent recovery approvers.
10. Confirm access lockout **succeeded** via safe verification tests, then restore **each integration** with narrower new tokens.
11. Write an incident report containing a UTC timeline, credential list **by identifier rather than raw value**, actions, evidence, and closure criteria.
12. Practice tabletop/lab exercises using **dummy tokens**, never disrupting real pipelines or locking out teammates' accounts.

## 1. Identify the Incident Type: Account, Token, or Infrastructure?

An alert that "someone unfamiliar ran Pipelines" can stem from multiple access paths:

- An attacker **signed into an Atlassian account** via stolen password, SSO, or hijacked session.
- An **Atlassian user API token** leaked from a laptop, source code, logs, or CI system.
- A **Repository/Project/Workspace Access Token** leaked in CI variables, integrations, or error logs.
- An **OAuth consumer/client secret** or **third-party app authorization** was abused.
- A personal **SSH private key** or **read-only repository access key** was copied.
- A **Pipelines secured variable** held cloud, registry, package manager, or webhook credentials.
- A **self-hosted runner** or build host was compromised, gaining access to secrets and internal networks.
- Malicious code merged into `bitbucket-pipelines.yml` or deploy scripts executed under valid system identity.

Multiple paths can occur **simultaneously**. For example, a Read-only repo token leaks, and downloaded source reveals a config file exposing a cloud credential. Always **trace permission chains and secondary secrets** rather than stopping after revoking the first token.

```mermaid
flowchart TD
    DETECT["Anomaly detected"] --> REPORT["Report incident via trusted channel"]
    REPORT --> SCOPE["Identify identity/secret/scope"]
    SCOPE --> CONTAIN["Contain and revoke suspected exposed access"]
    CONTAIN --> EVIDENCE["Preserve logs/metadata before retention expires"]
    EVIDENCE --> INVESTIGATE["Investigate access and Git/CI/deploy changes"]
    INVESTIGATE --> REMEDIATE["Patch root cause, clean environment, reissue"]
    REMEDIATE --> VERIFY["Verify deny old / allow new / integrity"]
    VERIFY --> REOPEN{"Any remaining compromise signs?"}
    REOPEN -- "Yes" --> CONTAIN
    REOPEN -- "No" --> CLOSE["Close with approval and retrospective"]
```

**Order is not a rigid waterfall:** minimal metadata (token name, event, timestamp, actors) should be captured immediately upon identification; **never leave an attacker's access active merely to collect more logs**. Revocation and preservation run in parallel under the incident commander.

### 1.1. Distinguishing Credentials from Forensic Traces

| Item | Examples | Secret to Keep Private? | Action When Suspected Exposed |
| --- | --- | --- | --- |
| Atlassian account password/session | Password, session cookie | **Yes** | Lock/change password, manage sessions, secure IdP/email |
| User API token | REST API/Git HTTPS token | **Yes** | Revoke at Atlassian Account; locate consumers |
| Repository access token | Single-repo token | **Yes** | Repo Admin revokes; inspect disrupted jobs |
| Project/workspace access token | Multi-repo token | **Yes**, potentially wide impact | Project/Workspace Admin revokes; widen investigation |
| OAuth client secret/refresh token | Consumers and integrations | **Yes** | Revoke grants/delete consumer per source and scope |
| SSH private key | `id_ed25519` or service key | **Yes** | Remove authorized public key and replace key pair |
| SSH public key/fingerprint | `SHA256:...` | **Not a private secret**, yet an identifier | Used to locate exact keys to remove |
| Pipelines Secured variable | `PROD_DEPLOY_TOKEN` | **Value is secret** | Replace in Bitbucket **and** revoke at cloud/vendor |
| Webhook signing secret | HMAC string | **Yes** | Rotate in Bitbucket and receiver; verify signatures |
| Commit SHA/PR ID/Build number | `COM-142`, SHA, run ID | Not a credential; may be internal metadata | Use in incident timeline; restrict viewer access |
| Audit event | Who changed permissions and when | Not a token, yet sensitive data | Preserve with timestamps and access controls |

### 1.2. Common Detection Indicators

- Alert emails for **new device/login, password reset, or 2SV change** not initiated by the account owner.
- Bitbucket audit logs showing unscheduled edits to **group memberships, repository permissions, branch restrictions, webhooks, or SSH keys**.
- Sudden spike in **API 401/403**, invalidated tokens, or off-hours automation activity.
- Unexpected Git **commits, force pushes, branch deletions**, or modified release tag digests.
- PRs merged/declined outside normal process; approvals or checks altered.
- Unusual Pipelines **custom/manual runs**, `curl` calls to unapproved domains, or unfamiliar runners registered.
- Secured variables altered/removed; unusual registry or cloud activity logs.
- A secret spotted in **Git history, logs, artifacts, screenshots, or support tickets**, even if deleted from current views.
- Abuse, quota, or unauthorized-role alerts from CI vendors or cloud providers.

**Never rely on one indicator alone to be sure a breach happened.** Misconfigured permissions, laptop replacements, legitimate bots, or planned policy edits can resemble anomalies. However, **whenever a credential may have been exposed, treat it as compromised until proven safe**, especially for production or admin credentials.

## 2. Prioritization and Blast Radius Assessment

### 2.1. Rapid Triage

| Situation | Suggested Priority | Rationale |
| --- | --- | --- |
| Workspace Admin account shows unfamiliar login or 2SV change | **Critical** | Can alter entire workspace, projects, and repositories |
| Project/workspace access token with Write/Admin leaked | **Critical/High** | Affects multiple repositories |
| Repo token with Write/Admin posted publicly | **High** | Can alter code, branches, webhooks/Pipelines per scope |
| Production cloud token leaked via Pipelines | **Critical** | Can impact services/data outside Bitbucket |
| Broadly scoped user API token shared across services | **High/Critical** | Impact scales with scopes and user permissions |
| Read-only repository access key leaked | **High if source is sensitive** | Can read entire repo, IP, and historical secrets |
| Webhook HMAC secret leaked | **High** | Allows forging payloads to receiver lacking extra checks |
| Lab-repo-only token already expired before suspected leak | **Lower/Verify** | Confirm no active sessions or broader access remain |
| Strange PR/comment with unknown owner | **Investigate** | Reconcile audit logs and identity before concluding |

These are **illustrative classifications**, not mandatory Atlassian SLAs. Escalate immediately if customer data, protected records, admin access, production systems, public leaks, or active attackers are involved.

### 2.2. Five Questions to Bound Blast Radius

1. **Identity:** Which account, token, or SSH key? Human, bot, or service principal? Do we trust this identity is authentic?
2. **Scopes:** Read-only or Write/Admin? Repository, project, workspace, or organization level? PR, Pipelines, webhook, runner, or registry rights?
3. **Timeline:** When was the credential created, printed in logs, last used, discovered, and **revoked**?
4. **Access surface:** Source (including Git history), artifacts, packages, deployments, secrets, webhooks, cloud IAM, internal networks?
5. **Consequences:** Were writes, deletions, or exfiltration performed? Do repos, images/tags, or releases need restoration, or do legal/privacy teams need notice?

**Lack of code-write evidence does not prove zero exfiltration:** a Read token can read source without Bitbucket workspace audits logging every clone. Record **Confirmed / Suspected / Unknown** rather than asserting no access occurred.

## 3. Early Playbook: Detect, Alert, and Contain

> Any "0–15 minute" benchmark is strictly an **illustrative tabletop goal**, not a product SLA or substitute for formal incident plans.

### 3.1. Minute One: Declare via Trusted Channels

- Notify **Security / Incident Commander / on-call** via official emergency channels.
- Use channels **independent of the suspected compromised account**. If email/SSO is affected, use phone or pre-defined out-of-band channels.
- Record **detection time (UTC + timezone)**, asset/identity name, minimal evidence summary, reporter, and provisional severity.
- Share only **token name/ID/fingerprint/redacted prefix**—**never share the token value**, private key, cookie, recovery codes, or raw `Authorization` header.
- Assign an incident owner to prioritize revocations, a scribe for the timeline, and specialized admins to execute actions.
- If web session hijacking is suspected, operate from a **known-clean device**; never re-enter passwords/tokens on a suspected malware-infected laptop.

### 3.2. Containment Priorities

1. **Identify suspected exposed credentials** along with issuers and scopes (API tokens, access tokens, sessions, keys, runners, cloud secrets).
2. **Capture minimal metadata** such as name, owner, created/last-used dates, repo, and timestamps where visible—never export secrets.
3. **Directly revoke** exposed credentials and disable compromised integrations/actors within proper authority.
4. For unauthorized account sign-ins, **lock/change the password or IdP account** and **log out recent devices/sessions**.
5. If production impact is possible, **pause deployments/releases** or stop affected jobs per procedure without blindly deleting whole pipelines.
6. Verify the old token no longer works **against an authorized lab resource**, and verify whether valid traffic remains intact or disrupted.
7. **Preserve logs, commit SHAs, PR IDs, build IDs, and audit events**, paying attention to short log-retention windows.
8. Launch forensic triage to audit secondary permissions and credentials that token may have read or minted.
9. Communicate internally to authorized groups; escalate data breaches to legal/privacy per policy.

### 3.3. What Not to Rush Into

- **Do not** share the token openly "so everyone can check."
- **Do not** wipe Git history, Pipelines logs, or runner disks before preserving evidence.
- **Do not** run `git push --force` on production commits before establishing root cause and recovery plans.
- **Do not** rotate every credential simultaneously without tracking mappings, causing untraceable outages.
- **Do not** merely change a user's password and assume API/OAuth/access tokens are revoked.
- **Do not** rely on **Rotate** with a grace period as instant containment when a secret is **already exposed**.
- **Do not** turn off 2SV, branch restrictions, or merge checks to speed up recovery.
- **Do not** solve issues by handing Workspace Admin to bots or uninvolved users.
- **Do not** leak incident details into public tickets or channels accessible to unauthorized audiences.

### 3.4. Compact RACI Matrix

| Action | Incident Commander | Security/IR | Identity/Org Admin | Workspace/Repo Admin | DevOps/Cloud | Legal/Privacy |
| --- | --- | --- | --- | --- | --- | --- |
| Confirm priority and scope | **A** | R | C | C | C | I |
| Revoke managed-account sessions/API tokens | A | C | **R** | I | I | I |
| Revoke repository/project/workspace tokens | A | C | I | **R** | C | I |
| Isolate CI/runners/secrets | A | C | I | C | **R** | I |
| Collect logs and timeline | A | **R** | C | C | C | I |
| Analyze potentially exposed data | A | **R** | C | C | C | C |
| Approve production recovery | **A** | C | I | C | **R** | C |
| Decide legal/regulatory notifications | A | C | I | I | I | **R** |
| Write report and lessons learned | **A** | **R** | C | C | C | C |

**R** = Responsible, **A** = Accountable, **C** = Consulted, **I** = Informed. This is a **process design**, not built-in Bitbucket roles; adapt to your organization.

## 4. Response 1: Unauthorized Atlassian Account Sign-In

Distinguish personal unmanaged Atlassian accounts from **managed accounts** tied to an organization's IdP/SSO. If login email or the user's laptop is also compromised, changing the Atlassian password from a **clean device** isn't enough—recover email/IdP and endpoint first.

### 4.1. When the Account Owner Can Still Sign In

1. Open **`https://id.atlassian.com/manage-profile/security`** from a trusted machine.
2. Select **View and manage recent devices**.
3. Inspect devices, OS/browsers, last login/activity, and IPs (where shown).
4. Record **redacted metadata** as evidence, then click **Log out** on suspicious devices.
5. If multiple sessions are suspect, click **Log out of all devices**; Atlassian notes this **keeps your current session active**. Afterward, **log out of your current session** too if full sign-out is needed.
6. Set a strong, unique password if password-based; if SSO, coordinate with org/IdP admins per procedure.
7. Enable or restore **2SV/MFA**, checking security keys and recovery methods for unfamiliar entries.
8. Open **API tokens** and revoke suspected or unrecognized tokens; then inspect Bitbucket app authorizations, SSH keys, and authorized apps.
9. Check email forwarding rules, devices, and password managers; do not sign back in on uncleaned hosts.
10. Audit repo permissions, PRs, audit logs, and Pipelines activity during the suspected compromise window.

**Critical limitation:** **Recent devices** tracks **interactive login sessions only** and **does not display API calls made using API tokens**. Seeing no strange devices **does not prove** API tokens weren't abused. (Atlassian: [Manage recently used devices](https://support.atlassian.com/atlassian-account/docs/manage-recently-used-devices-for-your-atlassian-account/).)

### 4.2. For Managed Accounts (Organization Admin)

Per [Make changes to a managed account](https://support.atlassian.com/user-management/docs/make-changes-to-a-managed-user-account/):

1. Organization admin opens **`admin.atlassian.com`** and selects the right organization.
2. Navigates to **Directory → Users**, filtering **Managed accounts**.
3. Opens the target user → **Security**.
4. Under **Recent devices**, clicks **Log out** on suspicious devices.
5. Under **API tokens**, clicks **Revoke** on targeted tokens.
6. If password is managed by Atlassian, admin can select **Reset password** from the user menu; per docs, related sessions sign out **within roughly 10 minutes**—do not assume instant termination.
7. If using IdP/SSO, coordinate disabling/resetting access at the IdP and check tokens/sessions across both systems.
8. Check 2SV, methods, and grants; when necessary, temporarily **deactivate/suspend the account** via appropriate HR/security process.
9. Revoke repository/project/workspace grants and app authorizations as needed; **disabling a user may not replace revoking all external tokens**.
10. Log action evidence, timestamp, and executor.

**Never use Reset 2SV** in a way that lowers protection for an attacker; follow identity-verified recovery procedures strictly. If email/SSO itself is compromised, remediate the **recovery mailbox and IdP policy** first.

### 4.3. Broad Session Reset

Atlassian Admin provides **Reset sessions** inside **Authentication policies**, signing out policy members **within roughly 10 minutes**. This affects many users; execute only with incident commander approval, user notice, and support readiness. Never reset an entire organization merely for one leaked repo token.

### 4.4. Is Changing the Password Enough?

**No.** Independently inspect:

- Are API tokens still active?
- Are OAuth apps/refresh tokens still authorized?
- Are personal SSH keys or repository access keys still accepted?
- Were device sessions logged out?
- Were project/workspace/repo tokens created via the compromised identity/admin?
- Were cloud credentials, Pipelines secrets, or webhook tokens read?
- Are SSO, email, and 2SV recovery methods still trustworthy?

Keep incident status **in progress** until all related access paths have been audited and verified.

## 5. Response 2: Exposed User Atlassian API Token

An **Atlassian API token** binds to a user account and can serve REST APIs, Git HTTPS, and scoped integrations. It is **not** a resource-scoped Repository/Project/Workspace **Access Token** managed in Bitbucket resource settings.

### 5.1. Revoke the User API Token Immediately at the Source

By the token owner (or org admin for a managed account):

1. Open **`https://id.atlassian.com/manage-profile/security/api-tokens`**.
2. Inspect **token names**, creation/expiration dates, and consuming apps (if known).
3. Identify the suspected leaked token by **name/ID**—never copy its raw value into docs.
4. Click **Revoke** beside the leaked token and confirm.
5. If you cannot distinguish which token leaked during a broader account compromise, consider **Revoke all API tokens** with authorization and a recovery plan.
6. Record revocation time and potentially impacted CI/bot systems.
7. Issue a **new token** with minimal scopes and tight expiration, store it in a secret manager, and update integrations after verifying clean hosts.
8. Confirm the old token fails and the new token performs only authorized operations.

Atlassian confirms revoked API tokens **stop working immediately and are removed from the account**. Created API tokens cannot be viewed in plaintext again after initial generation. [Source: Manage API tokens](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/).

### 5.2. When Can an Organization Admin Revoke a User's Token?

For **managed accounts** in an organization, admins can go to **Directory → Users → Managed accounts → user → Security → API tokens** and revoke per admin docs. For **unmanaged** accounts, never assume a workspace admin can delete every personal API token; the account owner and Atlassian Support/identity teams must coordinate within authority.

### 5.3. Why Password Resets Do Not Replace API Token Revocation

**Web sessions, Atlassian passwords, personal SSH keys, and API tokens** are independent authentication mechanisms. An attacker holding an API token needs no browser session, and **API token calls do not appear in Recent devices**. Handling passwords without **auditing API token inventories** leaves doors open.

### 5.4. June 9, 2026 and Legacy App Passwords

Atlassian announced:

- Starting **September 9, 2025**, new **app passwords** could no longer be created.
- On **June 9, 2026**, remaining app passwords **were disabled**.
- As of **12/2026**, never build recovery/runbooks around creating replacement app passwords; use **scoped API tokens**, resource access tokens, or OAuth as appropriate.

If a legacy integration still holds an app password, treat it as **technical debt**, remove the old secret, and provision a least-privilege modern identity. Never interpret a 401 on a legacy app password as proof of attacker password tampering—it may simply reflect the mandatory retirement. [Source: Revoke an app password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/).

## 6. Response 3: Repository, Project, and Workspace Access Tokens

These three **resource access tokens** carry permissions scoped to resources rather than acting as global user tokens.

| Token Type | Scope | Who Revokes | Management Location |
| --- | --- | --- | --- |
| **Repository Access Token** | Single repository | Repository Admin | Repository settings → **Security → Access tokens** |
| **Project Access Token** | Project and its repositories | Project Admin | Project settings → **Security → Access tokens** |
| **Workspace Access Token** | Workspace and granted resources within it | Workspace Admin | Workspace settings → **Security → Access tokens** |

**Project and Workspace Access Tokens** are **Premium** features. Tokens carry specific scopes and privileges; when a token leaks, identify its exact **scopes, owner, and consumers** rather than guessing from similar prefixes.

### 6.1. Revoking a Repository Access Token

Per [Revoke a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-repository-access-token/):

1. A Repository Admin opens the **exact repository**.
2. Goes to **Repository settings → Security → Access tokens**.
3. Locates the token by **label/name**, verifying repo, expiry, and consumers.
4. Preserves metadata/timestamps needed for investigation.
5. Clicks **Revoke** and confirms.
6. Logs the event, checks current access, and notifies the owner of any disrupted integration.
7. Issues a new minimal-scope token **only after** fixing the leak path and confirming restoration is needed.

Atlassian states revoking **strips all permissions** from the token; consuming apps immediately lose repo access under the old credential.

### 6.2. Revoking Project/Workspace Access Tokens

- Project Admin: **Project settings → Security → Access tokens → Revoke**. Impacts potentially **multiple repositories** inside the project.
- Workspace Admin: **Workspace settings → Security → Access tokens → Revoke**. Impacts potentially the **workspace, projects, and repositories**.
- Map all consumers, deployment/CI integrations, and blast radius before restoring access.
- Never attempt to "narrow scopes" on a compromised token while keeping the same secret; **revoke the compromised secret and issue a new one**.
- Never treat disabling one repo as proof a workspace token lost access to other repos.

Sources: [Revoke a project access token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-project-access-token/), [Revoke a workspace access token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-workspace-access-token/).

### 6.3. Critical Pitfall: Rotate Can Leave the Old Token Active

Atlassian supports **Rotate an access token** to issue a new secret/expiry without reconfiguring scopes. However, current docs specify a **transition grace period**:

| Old Token Status at Rotation | Documented Atlassian Behavior |
| --- | --- |
| Already expired | Old token already invalid; rotation creates new secret |
| **30 minutes or less** remaining until expiry | Old token **can remain usable** until original expiration |
| **More than 30 minutes** remaining | After rotation, old token's remaining lifetime shrinks to **30 minutes** |

**In confirmed or suspected leak incidents: choose `Revoke` immediately**, not merely `Rotate`, whenever **instant termination** is required. After revoking, create a fresh credential and update consumers from a trusted store.

Deliberate rotation with a grace period suits **scheduled maintenance when the old secret is uncompromised** to prevent downtime. It **fails** immediate containment when an attacker already holds the old token.

Sources: [Rotate a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/), and corresponding project/workspace rotation docs.

### 6.4. Inventorying Consuming Systems

A token may sit inside:

```text
Jenkins / Bamboo / GitOps agent
Bitbucket Pipelines secured variable
Local credential manager on laptops
Deployment tool / infra scripts
Package registry client
Webhook receiver service
External security scanner / code quality tool
CI bot credential store
```

Tracking table **without secret values**:

| Token Name / Scope | Consumer | Owner | Revoke Time UTC | New Secret Deployed? | Check |
| --- | --- | --- | --- | --- | --- |
| `checkout-read-ci` / repo Read | Jenkins checkout | CI owner | [UTC] | YES/NO | Old denied; new clone succeeds |
| `workspace-automation` / workspace Write | Legacy bot | Platform owner | [UTC] | NO, disabled | All dependent repositories reviewed |
| `deploy-release` / resource scope | Release tool | Release owner | [UTC] | YES/NO | Deploy only in authorized environment |

**Never log raw access tokens into this table**, even if marked "revoked." Track name, resource, scopes, creation/expiry, owner, last-usage metadata, and storage location—never raw values or token-bearing URLs.

## 7. Response 4: OAuth Consumers and App Authorizations

Bitbucket Cloud supports **OAuth 2.0 consumers** and **app authorizations** for external tools. These are not repository access tokens, and **changing a user's password should not be treated as sufficient to revoke all OAuth grants**.

### 7.1. Revoking User-Granted App Authorizations

Per [Revoke App Authorization from a Bitbucket Account](https://support.atlassian.com/bitbucket-cloud/kb/revoke-app-authorization-from-a-bitbucket-account/):

1. Open `https://bitbucket.org/account/settings/app-authorizations/` with an authorized account.
2. Review the list of authorized apps.
3. Identify unfamiliar, unapproved, or suspected compromised grants.
4. Click **Revoke** for the target app authorization.
5. Record app name, scopes/reach, revocation date, and notify the integration owner if needed.
6. Check other apps across the workspace/Atlassian organization if affected.

Avoid blindly revoking critical integrations indiscriminately, yet **never delay revoking an actively abused grant** merely to avoid integration downtime.

### 7.2. Exposed OAuth Consumer Secret

Under **Workspace settings → Apps and features → OAuth consumers**, admins inspect workspace consumers. Per [Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud/), **deleting a consumer** causes Atlassian to **invalidate all tokens linked to that consumer**.

Procedure:

1. Preserve ID/name, owner, callback URL, scopes, timestamp, and integration list.
2. Assess compromise of client secret and refresh tokens.
3. **Delete consumer** when all grants and tokens under that consumer must be terminated, noting all users of that app may be disrupted.
4. Recreate the consumer with exact callback URLs, minimal scopes, and the new secret in a secret manager.
5. Re-authorize integrations via supported flows.
6. Confirm zero ongoing requests from the old consumer and audit changes.

**Never** share OAuth client secrets or refresh tokens via chat or tickets. When a vendor Marketplace/Connect app is compromised, coordinate **vendor security response** alongside Atlassian Support; deleting one local grant **does not fix** a breach at the vendor's backend.

### 7.3. Expired OAuth Access Tokens May Not End Exposure

An **access token** may be short-lived while a **refresh token, client secret**, or app authorization lets the client mint new access tokens unless revoked at the right layer. When investigating, never stop at "has this access token expired?"—inspect **issuer, refresh flow, app grant, and ongoing minting rights**.

## 8. Response 5: SSH Private Keys and Repository Access Keys

### 8.1. Compromised Personal SSH Key

If an attacker copied a private key from a laptop or CI:

1. Identify the key by **public-key fingerprint/label** from a trusted device—never copy the private key.
2. Under **Personal Bitbucket settings → Security → SSH keys**, remove the corresponding public key.
3. Check **all other repositories/hosts** trusting that same public key, since removing it from Bitbucket **does not remove it from other Git servers or cloud VMs**.
4. Generate a **new key pair** on a verified clean machine using a passphrase/`ssh-agent` per policy.
5. Register the new public key with an appropriate review/expiry schedule and verify Git permissions.
6. Delete the old private key from known stores and search copies/caches; **never assume deleting a local file erased every copy**.
7. If a laptop was stolen or compromised, work with endpoint security to isolate and rebuild it.

A personal SSH key grants Git access **matching the user's account**. Audit every repository where that user holds Write/Admin, not solely the first repo noticed.

### 8.2. Compromised Repository Access Key

Per Atlassian, a Repository Access Key typically provides **read-only SSH clone/pull** on a repository, and **the same public key can be added to multiple repos**.

- Repo Admin: **Repository settings → Security → Access keys**.
- Remove the suspected leaked public key from **every repository/project** where it was registered.
- Match exact fingerprints; never delete unrelated keys just because labels look similar.
- Generate a **dedicated new CI key**, registering it with tight scope/expiry.
- Assess what source code could have been read/exfiltrated; read-only **never means zero impact**.
- Never reuse personal SSH keys inside Pipelines variables.

Sources: [Set up personal SSH keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-linux/), [Set up Repository Access keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-linux/).

### 8.3. Verifying SSH Identity Without Printing Secrets

Verify a new SSH identity on an **authorized lab machine**:

```bash
# Run on a lab machine/CI where the new key is registered; never print private keys.
ssh -T git@bitbucket.org
```

Bitbucket typically reports successful **authentication via SSH key** with shell access disabled—normal behavior. **Never post `ssh -v` logs or `ssh-add -L` output publicly** when it leaks unnecessary SSH metadata. Passing authentication **does not prove** repo permissions are scoped properly.

## 9. Response 6: Pipelines, Deployment Secrets, and Self-Hosted Runners

A secret inside Pipelines may sit in:

- **Repository variables**: accessible to matching builds in the repo.
- **Workspace variables**: potentially spanning many repos.
- **Deployment variables**: available strictly in steps/stages matching an environment like `deployment: production`.
- **Default tokens/credentials** injected by Bitbucket for internal integrations.
- **Cloud provider/registry** tokens stored in a `Secured variable`.
- **SSH private keys** or runner-registration OAuth credentials used by CI.

### 9.1. Secured Variables Mask Logs Without Invalidating External Secrets

[Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) states Secured variables are encrypted and masked in build logs, yet **authorized scripts in the step still receive the raw value**. Attackers controlling code/scripts can transform or exfiltrate the secret.

**When `AWS_PROD_ACCESS_KEY` is suspected exposed:**

1. Coordinate with cloud security to **disable/revoke the IAM key directly in AWS** (or the relevant issuer) immediately per authority.
2. Halt deployments/jobs still using the old key; record build IDs and expected impact.
3. Locate where the secret lived: **Repository settings → Pipelines → Repository variables** or **Deployments → production → variables**.
4. **Replace or delete the Secured variable**: Bitbucket never displays old Secured values for editing; replace once the issuer provides a new secret.
5. Issue a new **least-privilege** cloud identity, preferring OIDC/workload federation where supported.
6. Inspect past steps, artifacts/caches, external logs, and source code to see if the token was written anywhere else.
7. Run an **approved canary deployment/health check** using the new credential without logging its value.
8. Reconcile cloud IAM activity across the exposure window, then narrow which CI paths can invoke production roles.

**Merely updating a Secured variable in Bitbucket does not revoke the old token at the cloud provider.** An attacker who copied it can keep calling the cloud API directly.

### 9.2. Suspected Compromised Runner

A runner can hold:

- Machine network access to corporate LAN/VPN.
- Filesystem/workspaces/caches, Docker sockets, and agent processes.
- Runner registration credentials.
- In-flight builds holding secrets or temporary cloud credentials.

Owner runbook:

1. Record runner UUID, name, type, labels, host ID, recent jobs/steps, and network scope (never record OAuth secrets).
2. **Isolate the host temporarily** per endpoint/cloud incident policy if ongoing exfiltration is possible; note impact on running jobs.
3. **Disable/delete the runner in Bitbucket** per UI/permissions, provisioning a fresh runner with new registration credentials on recovery rather than reusing old secrets.
4. Capture forensic logs/disk images/snapshots before rebuilding, restricted strictly to authorized IR personnel.
5. Revoke any tokens the runner could have read from Pipelines, secret managers, registries, or cloud IAM.
6. Inspect Docker images/containers, startup scripts, hooks, runner configs, network egress, and unreviewed jobs.
7. **Rebuild the runner from a trusted image/host**, patched and network-ACLed; never simply reboot an unverified host.
8. Reintroduce workloads gradually, testing labels, permissions, and monitoring before production.

**Never** treat runner status `Offline` as proof tokens were revoked, nor host rebuilds as invalidating leaked external secrets. **Host integrity** and **credential revocation** are two independent tasks.

### 9.3. Pipeline Code May Have Been Tampered With

Inspect changes to:

- `bitbucket-pipelines.yml`, deploy scripts, and image/pipe versions.
- `runs-on` redirecting jobs to sensitive internal runners.
- `deployment: production` or `trigger: manual` removed or altered.
- `output-variables` or new artifact paths potentially capturing secrets.
- Unusual outbound network calls in build scripts.
- CI jobs triggered from unreviewed commits/branches.
- Merge checks or branch restrictions loosened during the incident window.

**Never re-run a suspected malicious pipeline with fresh secrets** before reviewing code, images, and runners. Replaying the same commit can immediately leak the new secrets too.

### 9.4. Revoke External Production Privileges Before Restoring CI

For external credentials:

| Secret Source | Exact Place to Revoke |
| --- | --- |
| AWS IAM static access key | AWS IAM for the target account/role |
| Azure service principal secret | Microsoft Entra / app registration credentials |
| GCP service account key | Google Cloud IAM service account keys |
| Kubernetes service account token | Cluster/identity issuer per token type |
| Npm/PyPI/NuGet registry token | Issuing registry account/provider |
| Docker registry credential | Registry identity/config issuer |
| Atlassian API token | Atlassian account Security API tokens |
| Bitbucket resource access token | Repository/Project/Workspace settings |
| Webhook HMAC secret | Bitbucket webhook + receiver shared secret |
| OAuth client secret | OAuth consumer/vendor identity provider |

Menus and mechanisms vary by vendor; follow **official provider runbooks**. Bitbucket **only stores/consumes** external secrets—it is not their issuer.

## 10. Response 7: Webhook Secrets and Event Receivers

Bitbucket Cloud supports a **webhook secret** using HMAC so receivers can authenticate payloads. Per [Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/), Bitbucket sends the signature in `X-Hub-Signature`, currently formatted as `sha256=...`.

### 10.1. When a Webhook HMAC Secret Leaks

1. Identify the repo owning the webhook, receiver URL, event types, and business owner.
2. Record timestamps/IDs—**never copy the secret**.
3. Coordinate with the receiver owner to **prepare a new secret** and cutover plan; attackers can forge requests as long as the receiver accepts the old secret.
4. In Bitbucket **Repository settings → Webhooks**, edit the webhook and **update the secret token** per UI.
5. On the receiver, install the new secret and verify **HMAC over the raw request body** using constant-time comparison.
6. During cutover, keep any dual-secret transition tightly time-boxed rather than honoring the old secret indefinitely.
7. Audit unauthorized triggered jobs/deployments and anomalous logs on the receiver.
8. If a webhook URL itself was altered to ship data to an attacker endpoint, restore the URL and assess what data was sent there.

**Never assume** a webhook is authentic solely because of a source IP or the mere presence of an `X-Hub-Signature` header. The receiver must **compute and match the HMAC** using its stored secret.

### 10.2. If the Endpoint/Receiver Was Compromised

Rotating the webhook secret **alone** is insufficient: a compromised receiver can steal the new secret or trigger unauthorized deployments. Isolate/rebuild the receiver, rotate downstream credentials, and constrain webhook-triggered actions.

### 10.3. Verifying Valid Messages

- Confirm test events with a **valid** signature are accepted.
- Confirm events with an **invalid** signature are rejected with zero side effects.
- Log HTTP status, webhook event ID, and timestamp—**never log the secret**.
- Enforce idempotency/replay defenses per use case; HMAC proves possession of the secret, **without preventing replay** of a captured signed payload.

## 11. Preserving Evidence and Building an Investigation Timeline

### 11.1. Why Preserve Before Cleaning Up?

Deleting tokens, logs, runners, and force-pushing Git history impulsively can destroy evidence showing:

- When the token leaked, and when/where the attacker used it.
- Who modified groups, branch restrictions, merge checks, or webhooks.
- Which commits/tags were rewritten or which pipelines ran malicious code.
- Which artifacts, packages, or cloud resources were accessed.
- Which copies of source/secrets left the system.

**Balance:** capture **minimal metadata immediately upon identification**, without **delaying revocation of an actively abused credential**. Containment and preservation run together.

### 11.2. Evidence Sources

| Source | What It Can Show | Limitations |
| --- | --- | --- |
| Atlassian Recent devices | Interactive browser/OS/IP/last login | **Does not show API-token calls** |
| Managed account Security | Sessions, user API tokens, 2SV | Requires organization admin rights |
| Bitbucket Workspace Audit Log | Groups, repo access, branch settings, keys, webhooks per rollout | **Not a full log of every clone/commit** |
| Atlassian Guard Audit | Organization-level events | Plan, linked org, and coverage vary |
| Git commits/refs | SHAs, file diffs, tags, branch history | Author/committer text does not prove identity absolutely |
| Pull request activity | Authors, approvals, merges, comments | Misses Git activity outside PRs |
| Pipelines/deployments | Triggers, commits, jobs, runners, logs, deploys | Logs/artifacts expire and may contain secrets |
| Runner/host EDR | Network, filesystem, processes, containers | Restricted strictly to IR/Forensics |
| Cloud IAM/registry | Auth usage, artifact push/pull, deployed resources | Managed by cloud/vendor |
| Webhook/CI vendors | Deliveries, API calls, permissions | Retention varies across vendors |
| SIEM/secret manager | Alerts, token issuance, revocation, access | Depends on integration |

### 11.3. Bitbucket Workspace Audit Log Limitations

Per [Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/):

- Workspace admins can open **Workspace settings → Security → Audit Log**.
- General workspace audit logs are documented as **not requiring Guard** for general events.
- Default retention covers the **most recent 30 days**.
- Atlassian Guard provides **enterprise audit** when workspace/organization linkage and subscription qualify.
- Certain events **roll out progressively**; tenants may differ in coverage.
- Logs do **not** capture every source read/clone or full Git history.

**Act early:** have admins export relevant audit records to an approved evidence store before retention expires. **Absence of an audit event** does not prove an attacker never read source code.

### 11.4. Sample UTC Timeline (Fictional)

```text
INC-LAB-2026-0142 — TRAINING DATA ONLY
2026-12-11T08:13:00Z  CI owner discovers token in unintended build log
2026-12-11T08:15:00Z  Incident commander and security notified
2026-12-11T08:17:00Z  Token resource/scope and exposure timestamp recorded
2026-12-11T08:20:00Z  Repo admin revokes compromised access token
2026-12-11T08:24:00Z  Sensitive deployments paused by approved owner
2026-12-11T08:35:00Z  Audit, PR, Git, CI and runner review begins
2026-12-11T09:10:00Z  Scope investigation continues; impact still UNKNOWN
2026-12-11T10:00:00Z  New read-only scoped identity created in clean store
2026-12-11T10:25:00Z  Legitimate CI restored after negative/positive checks

For each entry: timestamp, actor, action, evidence reference, confidence.
NO REAL TOKEN, KEY, PASSWORD OR AUTHORIZATION HEADER IN RECORDS.
```

### 11.5. Chain of Custody and Sharing Restrictions

1. Record who collected it, source, UTC time, collection method, and storage location.
2. Keep an **unmodified original** plus a **redacted working copy** for collaboration where needed.
3. Hash artifacts/log files per IR procedure to prove integrity.
4. Restrict viewers for evidence containing source, customer data, or credentials.
5. Log all accesses and handoffs; never paste originals into public PRs or wikis.
6. If raw secrets exist in evidence, **revoke them at the issuer** and guard the evidence as sensitive data.
7. Separate **verified facts**, **hypotheses**, and **unknowns**.

A manually copied file does not automatically constitute a full forensic image with chain of custody; follow specialist IR procedures.

## 12. Investigating Impact on Repos, PRs, Pipelines, and Releases

### 12.1. Scoping Questions

1. At which repos/projects/workspaces did the identity hold **Read, Write, or Admin**?
2. Were new groups/direct grants, bot tokens, SSH keys, or OAuth grants added?
3. Were branch restrictions, default reviewers, merge checks, or repo privacy altered?
4. Were unfamiliar commits, merges, force pushes, branch deletions, or moved tags introduced?
5. Were `bitbucket-pipelines.yml`, CI scripts, Dockerfiles, IaC, or runner labels modified?
6. Were new webhook URLs added to send payloads out, or were webhook secrets altered?
7. Did Pipelines custom/manual runs execute with production secrets, or unscheduled deployments occur?
8. Did packages/images/versions/digests deviate from reviewed/scanned builds?
9. Did cloud IAM actions, registry pushes/pulls, or target data accesses happen?
10. Without clone/download logs, **classify source read exposure as unknown/unlogged**, never claiming zero leakage.
11. Were **secondary credentials** read or created to maintain persistence after the first token was revoked?
12. When did the exposure window actually begin—must investigation extend before the alert?

### 12.2. Anomaly Checklist

| Surface | Indicator | Action |
| --- | --- | --- |
| Workspace/groups | Unknown Admin, new memberships | Log audit, revoke unauthorized grants |
| Repo permissions | Unexpected Read→Write/Admin elevation | Check tickets, revoke |
| Branch policies | Protected `main` loosened or force-push enabled | Restore approved baseline |
| PR workflow | Checks disabled, unfamiliar approvals | Re-evaluate merges/PRs from that period |
| Repository privacy | Private→Public | Restore privacy; assess public data exposure |
| SSH keys/tokens | Unfamiliar key/token lacking clear owner | Revoke and determine scope |
| OAuth/apps/webhooks | Unfamiliar grant/URL | Disable, assess sent payloads |
| Pipelines/runners | Unusual network egress, secret vars, or images | Isolate, inspect code and host |
| Packages/releases | New version, overwritten tag/digest | Pause deploys, verify provenance |
| Cloud IAM | Unusual roles, keys, deployments | Activate cloud-IR runbook |

### 12.3. Read-Only Inspection of Git History

Use a **trusted** clone/worktree with authorized rights; never execute scripts from suspect commits before reviewing:

```bash
# Inspect metadata of last 30 commits.
git log --all --date=iso-strict \
  --pretty=format:'%H | %ad | %an | %s' -n 30

# List refs/tags and branch tips without altering the repository.
git show-ref --heads --tags

# Compare changed filenames between two verified SHAs.
git diff --name-status GOOD_SHA SUSPECT_SHA

# Inspect pipeline file diff—NEVER execute untrusted contents.
git diff GOOD_SHA SUSPECT_SHA -- bitbucket-pipelines.yml
```

`GOOD_SHA` and `SUSPECT_SHA` are placeholders to replace with verified SHAs. Never run `git reset --hard`, `git push --force`, or `git clean -fdx` against forensic sources.

Git author/committer fields **can be forged** and do not prove who authenticated to Bitbucket; reconcile PR activity, signed commits, and platform logs where supported. If Git history was rewritten, admins/Atlassian Support may be needed to recover refs.

### 12.4. When a Secret Was Committed to Git

1. **Revoke immediately at the issuer**; do not wait to clean Git.
2. Locate every place it appears: branches, history, PR diffs, forks, builds, artifacts, caches, tickets.
3. Curb ongoing exposure per procedure and store restricted evidence.
4. Remove the secret from **current source** via reviewed PR.
5. If Git history rewrite is needed, execute a **coordinated plan** given impacts on clones, forks, signed tags, PR links, and releases.
6. Check copies in caches/CI and vendor logs; there is no guarantee an attacker deletes downloaded copies.
7. Audit cloud/registry systems for secret misuse.
8. Add appropriate secret scanning and CI/pre-commit controls.

**Deleting a line from Git does not make an exposed secret safe again.** Never print the secret in an issue just to prove the finding.

### 12.5. Verifying Release Integrity

```text
Reviewed source SHA
  -> Trusted Pipelines run ID and build image
  -> Artifact/package digest and scan report
  -> Approved release request
  -> Deployment environment and run ID
  -> Actual running image + cloud audit
```

If container tag `v1.2.3` was overwritten, deploying by tag can pull a **different digest** than what was scanned/signed. Reconcile immutable digests, provenance, and release approvals. Never redeploy a suspected compromised package just "to see if it works."

### 12.6. A Read-Only Token Does Not Mean Low Risk

A Read token can read Git history holding IPs, configs, internal hostnames, or previously miscommitted secrets. When the platform does not log every clone, exfiltration status is **Unknown**. Consult Security/Privacy on source impact, downstream secrets, and reporting duties. Never equate repository Read with cloud permissions or with "zero impact."

## 13. Recovery After Containment: Never Inject New Secrets into a Dirty Environment

### 13.1. Preconditions Before Re-Issuing Access

- Secret revoked at the issuer, not merely removed from Bitbucket UI.
- Email/IdP/2SV/sessions reviewed if account compromise occurred.
- OAuth, SSH keys, webhooks, resource tokens, bots, and IAM audited.
- Potentially compromised runners, laptops, CI logs/code, and secret stores **verified clean or rebuilt** per IR policy.
- Branch rules, merge checks, and deployment permissions reconciled against baseline.
- Incident commander authorizes phased risk-ordered recovery.
- Designated owner responsible for testing, auditing, and rollback.

### 13.2. Re-Issuing New Credentials with Least Privilege

| Attribute | Recovery Design |
| --- | --- |
| Scope | Specific repo rather than project/workspace when sufficient |
| Permission | Read instead of Write/Admin when writing is unneeded |
| Identity | Dedicated service identity; avoid human Admin accounts |
| Expiry | Bounded lifetime with periodic reviews |
| Storage | Secret manager or environment-scoped Secured variable |
| Network | Appropriate ACLs/egress and runner isolation |
| Execution | Protected branch, reviewed pipeline, deployment approval |
| Traceability | Token label, owner, issuer, expiry, consumer, ticket |
| Emergency | Clear revocation owner and failover plan |
| Cloud | OIDC/workload federation where narrow policies are supported |

Minting a new secret **before fixing the leak source** risks leaking the new secret immediately. Remediate root cause first.

### 13.3. Recommended Restoration Order

1. In a lab repo, restore **read-only** API/Git integrations.
2. Re-enable unit tests and builds without production secrets.
3. Restore scanners/Code Insights status reporting with tight permissions.
4. Verify artifact provenance and separate package read/write identities.
5. Restore staging, smoke tests, and monitoring.
6. Production deploys resume only after **independent approval**, verified source SHA/digest, and narrow cloud roles.
7. Restore alerts/audits and continue monitoring.
8. Never close the incident solely because one CI build turned green.

### 13.4. Deny-Old / Allow-New Verification

| Check | Expected Result |
| --- | --- |
| Old revoked token | Authorized probe rejected 401/403 or issuer confirms revoked |
| New Read token | GET/clone of **lab repo** succeeds |
| New Read token | Push/Admin API **rejected** |
| Repo token | Out-of-scope repos unreachable |
| Revoked OAuth grant | App loses access under old grant |
| Removed personal/Repo SSH key | Old key fails authentication on target resource |
| New staging variable | Legitimate staging job succeeds |
| Production secret | Absent from PR builds/regular steps |
| Production allowlist | Authorized user runs; unauthorized test user blocked (Premium) |
| Webhook | New signature accepted; forged signature rejected |

**Test only against authorized resources/identities.** Never save raw revoked tokens in shell scripts/test logs or send old tokens from untrusted hosts. Prefer `Revoked` issuer status/logs; if live negative checks are required, IR handles credentials securely.

### 13.5. When Must a Runner Be Rebuilt?

- API token leaked in a ticket while endpoint is clean: normally **revoke + audit + fix leak path**.
- Malware, root access, or Docker socket abuse on a runner: **rebuild from trusted image/host** after forensic preservation.
- Attacker added new OAuth apps/tokens: strip grants and roles, not just passwords.
- Branch rewritten: restore from known-good source per release process; never execute suspect code.

A runner showing `Offline` **does not prove credentials were revoked**. Host integrity and issuer revocation are separate checks.

## 14. Communication, Escalation, and Legal Obligations

### 14.1. Who Needs to Know What?

| Audience | When | Permitted Information to Share |
| --- | --- | --- |
| Incident Commander/On-call | Immediately on credible suspicion | Asset, indicators, provisional severity, actions needing approval |
| Atlassian Org/Identity Admin | User/SSO/session/API token compromise | Account identifier, device/token metadata |
| Workspace/Repo Admin | Resource tokens, branches, SSH, webhooks, permissions | Resource IDs, scopes, edits to reconcile |
| CI/Platform/Cloud Owner | Pipelines, runners, external secrets, deployments | Affected runners/jobs/roles and release hold status |
| Security/Forensics | Every significant incident | Evidence refs/timeline inside access-restricted channels |
| Privacy/Legal/Compliance | Potential impact on protected/regulated data | Evidence, scope, notification obligations |
| Release/Product Owner | Impact on releases or downtime | Held steps vs. cleared activities |
| Atlassian/Vendor Support | Lockouts, account recovery, provider breaches | Redacted ticket—never raw secrets |
| Customers/Partners | Per authorized executive/legal decision | Accurate, approved communications |

Never publicly claim "data was stolen" while it remains a hypothesis—yet never write "no breach occurred" solely because logs are missing.

### 14.2. Initial Notification Template

```text
Subject: [SECURITY INCIDENT] Suspected Bitbucket account/token compromise
Incident ID:
Detected at UTC:
Reported by:
Provisional severity:
Affected workspace/project/repo/environment:
Credential type:
Credential label / fingerprint (redacted, NEVER value):
Evidence refs (restricted access):
Containment status:
Known / suspected / unknown impact:
Production deployment status:
Incident commander:
Approver and owner for next action:
Next internal update:
```

Use communication channels **independent of the suspected compromised account**. Link only to access-restricted evidence stores—never attach tokens, recovery codes, raw CI environments, or private keys.

### 14.3. Engaging Atlassian Support / Vendors

- Locked/unrecoverable accounts: use official **Atlassian Account recovery** and org admins.
- Compromised vendor OAuth/Marketplace app: contact vendor security and Atlassian while revoking grants/consumers as needed.
- External cloud secrets: follow **AWS/Azure/GCP/registry incident runbooks**—never expect Bitbucket to revoke external keys for you.
- When sharing audit exports, use approved channels and redact per policy. Never upload private source to unapproved public scanners or support forums.
- If suspecting an Atlassian platform vulnerability, use official security/vulnerability reporting channels rather than public community forums.

## 15. Closure Criteria, Monitoring, and Recurrence Prevention

### 15.1. What Proves Recovery?

| Criterion | Required Evidence |
| --- | --- |
| Account identity contained | Password/SSO/sessions/2SV remediated if impacted |
| All secrets revoked | Revoked at true issuers; not just deleted in Bitbucket |
| Secondary paths audited | OAuth, SSH, bots, webhooks, resource tokens, IAM checked |
| Git integrity | Protected branches, code, tags, default reviewers/merge checks verified |
| CI/runner integrity | Scripts, runner hosts, images, build logs/artifacts reviewed |
| Release integrity | Commit SHAs, digests, pipeline runs, deployment records match |
| Data impact assessed | Read/exfiltration/PII marked Confirmed/Suspected/Unknown with rationale |
| Evidence preserved | Audit/Git/CI/cloud/vendor logs archived per policy |
| Negative access tests | Old credentials and out-of-scope paths denied |
| Positive access tests | Legitimate new identity executes exact intended tasks |
| Monitoring restored | Alerts/audit forwarding, owners, and retention active |
| Communications approved | Security/Legal/Privacy sign-off where required |
| Root cause fixed | Leak path, endpoint, or CI permission flaw actually resolved |
| Independent closure | Approved by incident commander and security owner |

**Never close an incident simply because one old request returned 401 or one CI build turned green.** Each test verifies only one specific path.

### 15.2. Signals to Keep Monitoring

- New tokens, SSH keys, OAuth apps, and workspace group changes.
- Permission escalations, repo privacy switches, branch restrictions, default reviewers.
- Force pushes, branch deletions, suspicious PR merges/declines.
- Unusual Pipelines custom/manual runs and runner registrations.
- Webhook URL changes, signature failures, and odd delivery spikes.
- Cloud IAM calls, deployments, registry pushes/tag overwrites, and data reads.
- Reappearance of secrets in Git, logs, artifacts, or tickets.
- Disabled reports, merge checks, or security scans.
- Attempts using old credentials **where the issuer provides logs**; never assume per-token failure feeds exist everywhere.

### 15.3. Preventive Measures

1. **Token inventory** with owner, issuer, scopes, expiry, consumers, and revocation steps.
2. **Least privilege:** prefer single-repo tokens over broad workspace tokens.
3. **MFA/SSO/managed account policies** with tested recovery flows.
4. **OIDC or short-lived credentials** to eliminate static cloud keys.
5. **Branch restrictions + PR reviews + merge checks** enforced per plan capabilities.
6. **Pipelines secured variables** properly scoped; never log secrets to logs/artifacts.
7. **Secret scanning**, artifact hygiene, and triage of new/existing findings.
8. **Self-hosted runner isolation** with network ACLs, endpoint protection, and trusted images.
9. **Webhook HMAC** plus replay/duplicate handling.
10. **Audit retention** matching policy, forwarding critical events to SIEM where allowed.
11. **Tabletop exercises** practicing revocation across every credential class.
12. Periodic **positive/negative authorization checks** after personnel, scope, or repo changes.

### 15.4. Blameless Retrospective

Postmortems should examine:

- Why did the token carry broader scope than needed?
- Why did the token sit on a machine or in logs readable by unintended parties?
- How long did detection take? Which alerts were missing?
- Why was identifying token issuer/owner/consumers slow?
- Did revocation at the right system happen smoothly?
- Did rotation semantics accidentally leave the old token active?
- Did reliance on a single admin delay off-hours response?
- Was evidence lost due to short retention or missing permissions?
- Which CI jobs or runners received unneeded secrets?
- What playbooks, training, tooling, and permissions must change to cut recovery time?

Attach action items to **owner, priority, due date, and verification method**. Never conclude a retrospective with vague advice like "be more careful."

## 16. Three Account and Token Compromise Case Studies

### 16.1. Case A — Repo Read API Token Printed in CI Log

**Hypothetical context:** token `checkout-read-ci` for `acme-lab/checkout-api-training` was printed in last week's build log.

Response:

1. CI owner notifies Security and opens an **access-restricted** ticket linking the log without quoting the secret.
2. Repo admin confirms it is a **Repository Access Token** with Read scope and lists consumers.
3. Records created/expiry metadata and leaking job details; **revokes immediately**.
4. Restricts log viewing and audits related logs/artifacts without destroying unpreserved evidence.
5. Evaluates Git source/history read exposure; **zero Git mutations is insufficient** to rule out exfiltration.
6. Reviews why the script printed `Authorization`/credentials, disables verbose logging, and fixes the code.
7. From a clean environment, issues a new Read token scoped strictly to the needed repo with expiry; updates CI secret store.
8. Verifies old token denied, new token clones the lab repo, and pushing is rejected.
9. Audits source repo for embedded secrets and assesses impact.
10. Security confirms monitoring and safe operation of dependent jobs.

**Common mistake:** clicking **Rotate** and thinking the old token died immediately. Resource access tokens carry a grace window; when **exposed**, choose **Revoke**.

### 16.2. Case B — Workspace Admin Sees Unfamiliar Login Device

**Hypothetical context:** a Workspace Admin receives a login alert from an unrecognized device, while Bitbucket Audit Log shows a branch restriction edit.

1. Contacts org security via an independent channel without clicking suspicious email links.
2. Identity admin checks Recent devices, logs redacted metadata, **logs out the strange session**, and secures password/IdP/2SV.
3. If managed account, admin revokes suspect API tokens in **Directory → Users → Security**; reviews OAuth authorizations and personal SSH keys.
4. Another workspace admin inspects groups, direct grants, branch policies, repo visibility, webhooks, token inventory, and project permissions.
5. Protects `main` and pauses sensitive releases; reviews commits/PR merges during the restriction-loosening window.
6. Checks for newly added tokens, SSH keys, or admin persistence grants.
7. Restores settings to baseline with **peer review**—never letting the compromised account self-approve restoration.
8. Verifies old sessions/tokens are blocked; restores in risk order.
9. Evaluates source read/data exposure and downstream cloud credentials, not just Git writes.
10. Publishes verified report with timeline, logs, and decisions.

**Common mistake:** changing only the password while overlooking OAuth, SSH, user API tokens, and persistence grants added after sign-in.

### 16.3. Case C — Production Token Exposed via Pipeline/Runner

**Hypothetical context:** a build on a self-hosted runner accidentally writes a deployment-environment secret into logs/artifacts; the cloud provider alerts on anomalous IAM activity.

1. Incident commander assigns high priority and directs the cloud owner to **revoke the production IAM credential directly at the issuer**.
2. Stops/isolates suspect jobs or runners per policy; captures host/build/deploy IDs.
3. **Never re-runs the pipeline** containing suspect scripts with new tokens.
4. Collects logs, CI artifacts, cloud audits, runner EDR, and pipeline diffs within permissions.
5. Checks `deployment: production`, branch restrictions, variable scopes, and script changes.
6. On any sign of host compromise, rebuilds the runner from a trusted source after forensic preservation.
7. Migrates to narrow OIDC/cloud roles where possible, removing static tokens from repo-level variables.
8. Verifies artifact digests and production deployment integrity; executes rollback if approved by incident commander.
9. Tests CI/unit checks without prod secrets, then staging, then production under independent release approval.
10. Audits new access paths and closes once all closure criteria pass.

**Common mistake:** deleting `PROD_TOKEN` inside Bitbucket and assuming the attacker cannot keep using the copied key directly at the cloud provider.

## 17. Practical Response Checklists

This checklist frames actions for authorized personnel alongside organizational incident processes—**not permission to revoke others' credentials unilaterally**.

### 17.1. Immediately Upon Detection

- [ ] Incident ID, incident commander, on-call security, and trusted comms channel established.
- [ ] Identified credential class: account/session, user API token, resource token, OAuth, SSH, webhook, cloud IAM, or runner.
- [ ] Identified **issuer**, resource, owner, scopes, expiry, and exposure window.
- [ ] Recorded **redacted token label/fingerprint**, keeping raw value out of tickets.
- [ ] Assessed production/admin/data impact and provisional severity.
- [ ] Revoked at the **true issuer** when exposed, logging timestamp and approver/executor.
- [ ] For accounts: addressed IdP/password, devices/sessions, API tokens, and 2SV.
- [ ] For CI/runners: isolated jobs/hosts per policy; avoided running suspect code with new secrets.
- [ ] Determined whether production deployments must pause.
- [ ] Preserved required logs/PR/Git/CI/cloud evidence before retention expiration.
- [ ] Notified integration owners of revocation impact without exposing secrets.

### 17.2. During Investigation

- [ ] Audited workspace/project/repository memberships, direct grants, and group Admins.
- [ ] Audited user/resource tokens, OAuth grants/consumers, SSH/access keys, webhook URLs/secrets.
- [ ] Audited branch restrictions, merge checks, default reviewers, and repository visibility.
- [ ] Audited commits, tags, force pushes, and PR merges across the suspected window.
- [ ] Audited Pipelines YAML, runner registrations, scripts, secrets, logs, and artifacts.
- [ ] Audited cloud IAM, registries/packages, deployments, vendor CI, and secret manager access.
- [ ] Assessed **read-only source exfiltration**, even with zero Git write events.
- [ ] Recorded Confirmed/Suspected/Unknown for data and actions lacking log coverage.
- [ ] Checked for persistence backdoors / secondary access paths post-revocation.
- [ ] Escalated to Privacy/Legal where regulated or contractual data may be impacted.

### 17.3. Before Re-Opening Production

- [ ] Hosts, runners, pipelines, scripts, and images verified trusted.
- [ ] New credentials issued with minimal scopes, tight expiry, and clear owner.
- [ ] Old credentials revoked; unauthorized OAuth/SSH/grants removed.
- [ ] Protected branches, merge checks, and deployment permissions verified.
- [ ] Artifact digest, source SHA, scan/test runs, and approvals reconciled.
- [ ] **Old denied**, **new allowed**, and **out-of-scope denied** safely verified.
- [ ] Staging smoke tests passed; production approved by independent authority.
- [ ] Monitoring, auditing, alerts, and rollback readiness restored.
- [ ] Incident commander cleared release resumption.

### 17.4. Action Routing Table

| Issue | Where to Contain | Where to Recover |
| --- | --- | --- |
| Atlassian login/session | Recent devices, account/IdP admin | Clean account and 2SV |
| User API token | Atlassian Account Security → API tokens | New token with minimal scopes/expiry |
| Repo token | Repository settings → Security → Access tokens | Task-scoped Read/Write repo token |
| Project token | Project settings → Security → Access tokens | Project token only when truly needed |
| Workspace token | Workspace settings → Security → Access tokens | Split into narrower scopes if possible |
| OAuth app grant | Personal Bitbucket settings → App authorizations | Re-authorize vetted app with tight rights |
| OAuth consumer | Workspace settings → OAuth consumers | New consumer/client secret |
| Personal SSH key | Personal Bitbucket settings → SSH keys | New key pair; scrub old key from other hosts |
| Repository Access Key | Repository settings → Security → Access keys | New read-only service SSH key |
| Production cloud key | Revoke at AWS/Azure/GCP/vendor issuer | Trusted IAM role/OIDC and CI |
| Runner credential | Disable/delete runner, isolate host if needed | Runner rebuilt from clean host/image |
| Webhook HMAC secret | Bitbucket Webhook settings and receiver | New HMAC secret, reject invalid signatures |

## 18. Common Troubleshooting Table

| Symptom | Common Mistake | Correct Action |
| --- | --- | --- |
| Recent devices shows no odd logins | Concluding API tokens weren't used | API token calls don't appear there; inspect token/audit/provider logs |
| Changed password yet bot still accesses repo | Thinking password reset revokes tokens | Revoke API/resource/OAuth tokens separately |
| Clicked Log out all devices yet still signed in | Unaware UI keeps current session | Log out current session explicitly if desired |
| Managed-account password reset didn't sign out instantly | Thinking action failed | Allow documented propagation window; use other controls during active attack |
| Looked for user API token inside repo settings | Wrong issuer | Manage in Atlassian Account API tokens |
| Revoked repo token yet bot still runs | Bot holds another credential | Inventory issuers/consumers and locate secret source |
| Old token still works after clicking Rotate | Unaware of 30-minute grace window | Use Revoke for immediate cutoff |
| Revoking workspace token broke many CIs | Broad scope and consumers | Contain first; reissue per repo/project with staged restore |
| Workspace admin cannot revoke user's token | Account unmanaged / lacks org rights | Coordinate with user/identity admin/Support per scope |
| OAuth access token expired yet app keeps access | Refresh token/authorization active | Revoke grants/consumer at right issuer |
| Removed SSH key from Bitbucket yet other servers accept it | Key reused across hosts | Scrub public key everywhere it was trusted |
| Read-only repo access key leak dismissed as minor | Overlooking source/IP exfiltration | Audit Git history/secrets and assess read impact |
| Deleted Secured variable yet IAM key remains active | Not revoked at cloud provider | Disable/revoke directly at issuer |
| Runner Offline yet attacker keeps using cloud key | Runner status isn't issuer revocation | Revoke cloud secret separately |
| Rotated webhook secret yet receiver honors old signatures | Receiver hasn't swapped/cut off secret | Sync both sides and test rejection |
| Valid HMAC yet forged events replayed | Missing replay protection | Enforce idempotency/event IDs and TTL policy |
| Bitbucket audit shows zero commits | Expecting audit log to be full Git history | Combine Git, PR activity, Pipelines, and cloud logs |
| Expected audit event missing | Rollout/plan/retention differences | Mark Unknown and gather alternate evidence |
| Git author looks like teammate | Author metadata is forgeable | Cross-check signed commits, PRs, and identity logs |
| PR merged despite failing checks | Direct push or misconfigured permissions | Enforce branch restrictions and review controls |
| Scrubbed secret from log UI | Thinking all copies vanished | Revoke and audit exports/artifacts/caches |
| Rewrote Git history yet token keeps working | Git rewrite is not revocation | Revoke at issuer first |
| Rebuilt runner wiping evidence | Wiping host before triage | Capture IR logs/snapshots per policy |
| New token leaks immediately | Root leak path/CI flaw still open | Isolate and remediate before re-issuing |
| Legacy app password returns 401 | Assuming attacker changed password | Check 09/06/2026 app password retirement |
| No data exfil log seen | Claiming zero impact | Record Confirmed/Suspected/Unknown |
| Builds/deploys fail after revocation | Integrations need fresh tokens | Staged least-privilege recovery |
| No backup Admin available | Single point of failure | Escalate via break-glass/Support per policy |
| Green CI used to close incident | Secondary access paths unverified | Enforce closure checklist and approvals |

## 19. Tabletop/Lab Exercise: Token Exposed in a CI Log

### 19.1. Environment and Safety Boundaries

**Practice exclusively in a dedicated lab repository or as a paper tabletop.** Never revoke colleagues' real credentials, test unfamiliar tokens, or alter production settings.

```text
Lab workspace: acme-security-lab
Lab repository: checkout-api-training
Incident: INC-LAB-2026-0142
Credential label: checkout-read-ci-training
Credential type: Repository Access Token
Scopes: Repository Read
Suspected leak: FAKE value displayed in a simulated CI log
Communication channel: security-incident-lab
Incident commander: tabletop facilitator

ALL NAMES, EVENTS AND TIMES ARE FICTIONAL.
```

If testing a **real revocation inside the lab**, create a **fresh test-only token** with Read-only access on a non-sensitive repo with admin approval, noting revocation disrupts jobs using it. Never paste token values into submissions or shared screens.

### 19.2. Exercise A — Identify and Triage

1. Contrast a **user API token** and a **repository access token** across issuer, scope, and revocation location.
2. Distinguish personal SSH keys, read-only repository access keys, OAuth app grants, and webhook secrets.
3. Build a blast-radius table comparing a Repo Read token vs. Workspace Write token.
4. Explain how source code could have been read even if audit logs show zero Git mutations.
5. List five secondary credentials a compromised admin user could create or read.
6. Assign **Confirmed, Suspected, or Unknown** status to each potentially exposed data category.
7. Identify who in the RACI holds authority to revoke without self-granting Admin.

### 19.3. Exercise B — Simulate the First 15 Minutes

1. Receive simulated alert: "token value printed in build log."
2. Assign an incident ID and pick a communication channel independent of the suspect account.
3. Record metadata: token label, repo, scope, timestamp, redacted log ref.
4. Pick **Revoke** in Repository settings; explain why Rotate might leave the old token valid briefly.
5. List legitimate consumers that will break.
6. Decide whether to pause production deployments based on scopes and evidence.
7. Preserve audit/build records per retention and access controls.
8. Draft a two-line incident update: what is confirmed vs. what remains unknown.

### 19.4. Exercise C — Locate Management Screens

No need to actually click revoke without permissions:

- Locate **Atlassian Recent devices** and Log out all behavior regarding the current session.
- Locate **Atlassian API tokens** for both personal and managed accounts.
- Locate **Repo/Project/Workspace Access tokens** under each resource's Settings.
- Locate **Personal Bitbucket app authorizations** and OAuth consumers.
- Locate **Personal SSH keys** and **Repository Access keys**.
- Locate **Pipelines variables/Deployments**, Runner settings, and Webhooks.
- Locate Workspace Audit Log and note its **30-day default** retention.
- Identify which Git/PR/Pipelines/Cloud sources must be combined during investigation.

### 19.5. Exercise D — Recovery Plan

1. Simulate issuer confirmation that the old token is `Revoked`.
2. Design a new **Read** token for one repo with expiry and owner.
3. Describe how to verify **GET allowed** and **Write/Admin denied** on the lab repo.
4. Explain why CI scripts and runners must be reviewed **before** injecting the new secret.
5. Suppose the secret was committed to Git: explain why revocation precedes history rewriting.
6. Suppose a webhook secret leaked: specify actions at **both Bitbucket and the receiver**.
7. Design staged restoration **test → staging → production** with an independent release approver.
8. Propose three alerts detecting unscheduled token/SSH/grant creation.
9. Fill the closure checklist with one unmet criterion and explain why the incident cannot close yet.

### 19.6. Lab Report Template

```text
Incident ID:
Detected UTC:
Participants/RACI:
Credential type and issuer:
Token label/fingerprint (NO VALUE):
Affected resource/scope:
Potential blast radius:
Evidence references with restricted access:
Containment action and time:
Business interruption:
Additional access paths investigated:
Git/PR/CI/cloud checks:
Data impact (Confirmed/Suspected/Unknown):
New credential design and owner:
Negative access tests:
Positive access tests:
Restore approval:
Monitoring:
Closure status:
Three action items with owner and due date:
```

### 19.7. Grading Rubric

| Criterion | Required Evidence |
| --- | --- |
| Accurate classification | Account/session vs. user/resource token vs. OAuth/SSH/cloud |
| Accurate triage | Scopes, blast radius, business impact, and severity |
| First response | Trusted channel, incident owner, revocation at true issuer |
| Rotate vs. Revoke | Understands grace period and picks proper containment |
| Evidence | UTC timestamps, log sources, chain of custody, no leaked tokens |
| Account handling | Sessions/IdP/2SV separated from API-token revocation |
| CI/runners | Revokes external secrets and verifies host trust |
| Git/integrity | Reviews SHA/branches/CI/deployments without destroying evidence |
| Privacy | Uses Confirmed/Suspected/Unknown instead of guessing |
| Recovery | Least privilege and verified clean environment before re-issuance |
| Negative tests | Old credentials and out-of-scope paths denied |
| Positive tests | New identity executes intended tasks |
| Closure | Audits, monitoring, approvals, and retrospective complete |

## 20. Self-Assessment Questions

1. How does investigation scope differ between a "compromised account" and an "exposed token"?
2. Why must raw tokens never be pasted into tickets or chats?
3. When a production cloud token is suspected exposed, where must it be revoked?
4. Should you keep a leaked token active just to gather more logs?
5. Does Recent devices show API token calls?
6. Does "Log out of all devices" automatically sign out the current session?
7. Where does a managed-account admin revoke a user's API token?
8. Roughly how long can a managed-account password reset take to sign out sessions?
9. Why isn't changing a password enough when API/OAuth tokens may also be exposed?
10. Where are user API tokens vs. repository access tokens revoked?
11. Which plan generally gates Project/Workspace Access Tokens?
12. Up to roughly how long can rotation keep an old access token alive per docs?
13. During a confirmed token leak, should you Rotate or Revoke?
14. Does an expired OAuth access token prove the consumer/refresh grant is gone?
15. What happens to linked tokens when you delete an OAuth consumer?
16. Beyond Bitbucket, where else must a leaked personal SSH private key be checked?
17. What information exposure risk does a Read-only Repository Access Key carry?
18. Does deleting a Pipelines Secured variable revoke the underlying AWS IAM key?
19. Does a runner showing Offline prove external credentials were revoked?
20. When should a runner be rebuilt rather than merely restarted?
21. On which endpoints must a leaked webhook secret be updated?
22. Does a valid HMAC signature prevent replay attacks by itself?
23. How many days of Workspace Audit Log are retained by default per Atlassian docs?
24. Do workspace audit logs record every Git commit and clone?
25. Why isn't the absence of an audit event enough to conclude "zero exfiltration"?
26. Does the Git author field prove which authenticated user pushed?
27. Why inspect branch restrictions and merge checks after an admin compromise?
28. Why can even a Read-only repo token cause a serious incident?
29. When a secret is committed to Git, what critical step precedes history rewriting?
30. How does overwriting a container tag alter integrity evidence?
31. What does "deny old / allow new / deny out-of-scope" verify?
32. Why can a newly issued token leak immediately if the leak path isn't fixed?
33. Who must approve reopening production deployments?
34. Is one green CI build sufficient to close an incident? Why?
35. When customer data may have been read yet logs are missing, how should it be reported?
36. How do token scopes and repository roles combine to define blast radius?
37. Which evidence sources reside outside Bitbucket Cloud?
38. Why isolate emergency communication channels from the suspected compromised account?
39. What counts as evidence regarding **secondary access paths**?
40. Which fields should every retrospective action item carry?

## 21. Official References

### Atlassian Account, Sessions, and User API Tokens

- [Manage recently used devices for your Atlassian account](https://support.atlassian.com/atlassian-account/docs/manage-recently-used-devices-for-your-atlassian-account/): inspect IPs/devices, sign out single/all sessions; API-token calls excluded.
- [Protect your Atlassian account](https://support.atlassian.com/atlassian-account/docs/protect-your-atlassian-account/): passwords, 2SV, and account protection.
- [Make changes to a managed account](https://support.atlassian.com/user-management/docs/make-changes-to-a-managed-user-account/): managed users, force device logout, password reset, revoke user API tokens.
- [Authentication policy settings for organizations](https://support.atlassian.com/security-and-access-policies/docs/authentication-policy-settings-for-your-organizations/): API tokens/session reset/expiration and policy settings.
- [Manage API tokens for your Atlassian account](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/): revoke individual/all tokens and expirations.
- [Revoke an API token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-api-token/): reaching user API tokens from Bitbucket Cloud.
- [Revoke an app password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/): 2025–2026 transition timeline to API tokens.

### Bitbucket Resource Access Tokens, OAuth, and SSH

- [Revoke a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-repository-access-token/): Repo Admin, Security → Access tokens.
- [Revoke a project access token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-project-access-token/): Project Admin, Premium.
- [Revoke a workspace access token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-workspace-access-token/): Workspace Admin, Premium.
- [Rotate a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/): grace period behavior for old tokens.
- [Rotate a project access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-project/): project-level rotation.
- [Rotate a workspace access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-workspace/): workspace-level rotation.
- [Revoke App Authorization from a Bitbucket Account](https://support.atlassian.com/bitbucket-cloud/kb/revoke-app-authorization-from-a-bitbucket-account/): app authorizations.
- [Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud/): OAuth consumers, deletion, and linked tokens.
- [Personal SSH keys on Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-linux/): account keys.
- [Repository Access keys](https://support.atlassian.com/bitbucket-cloud/docs/set-up-repository-access-keys-on-linux/): read-only SSH keys.

### Audit, Pipelines, Webhooks, and Release Governance

- [Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/): default 30-day logs, event coverage, Guard.
- [Audit log activities database](https://support.atlassian.com/security-and-access-policies/docs/audit-log-activities-database/): organization event taxonomy.
- [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): secured variables, scopes, and masking.
- [Recommended practices for managing secret data in Pipelines](https://support.atlassian.com/bitbucket-cloud/kb/recommended-practices-for-managing-secret-data-in-bitbucket-pipelines/): keys, artifacts, external secret providers.
- [Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/): webhook secrets, HMAC `X-Hub-Signature`.
- [Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/): self-hosted runner management.
- [Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): branch restrictions.
- [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): approvals/build checks and enforcement.
- [Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/): short-lived cloud identity.

### Incident Management Frameworks

- [NIST SP 800-61 Revision 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final): Computer Security Incident Handling Guide — incident response within risk management.
- [NIST SP 800-61 Revision 2 (historical)](https://csrc.nist.gov/pubs/sp/800/61/r2/final): historical lifecycle reference; should not be treated as current edition.

> **Remember:** When a Bitbucket Cloud account or token is compromised, **report via a trusted channel → identify credential/issuer/scopes → revoke suspected exposed access → preserve evidence → investigate secondary paths and Git/CI/cloud impacts → fix the leak source → reissue least-privilege credentials in a clean environment → verify old denied/new allowed/out-of-scope denied → close with approval**. **Changing passwords, deleting Secured variables, stopping runners, or merely rotating tokens with a grace period** never replace revoking privileges directly at the issuer.
