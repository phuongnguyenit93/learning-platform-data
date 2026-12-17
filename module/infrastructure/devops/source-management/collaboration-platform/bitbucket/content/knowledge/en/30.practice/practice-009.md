# Token Rotation and Member Offboarding Drill

## Practice Lab Objectives

In the **COLLABORATION_BITBUCKET** module, Bitbucket workspaces, projects, and repositories are accessed by team members, reviewers, administrators, service accounts, and automated systems. These identities may hold access via group memberships, project/repository permissions, branch restrictions, SSH keys, personal API tokens, HTTP access tokens, or resource access tokens.

When a member transfers teams, leaves the company, or is suspected of leaking a credential, the team must both preserve Pipelines/CI/CD continuity and ensure that the person and old credentials no longer retain unauthorized access.

This lab simulates two related operational tasks:

1. **Token rotation:** replacing a credential used by CI/CD or automation with a new token, testing consumers, and revoking the old token at the proper time.
2. **Member offboarding:** reviewing and removing every access path of a departing member across workspaces, projects, repositories, groups, branch policies, and connected systems.

You will execute a drill for an approved scheduled departure, then compare it against the emergency response procedure for a compromised token.

Upon completion, you will be able to:

- Build an inventory of users, groups, service accounts, tokens, SSH keys, and credential consumers.
- Distinguish user API tokens from repository/project/workspace access tokens.
- Rotate resource access tokens on Bitbucket Cloud and issue replacement credentials on Data Center.
- Identify which credentials must be revoked immediately and which require controlled cutover.
- Remove members from groups and direct permissions across multiple hierarchy levels.
- Distinguish removing product access, suspending access, and deactivating a managed account.
- Revoke a member's personal HTTP access tokens, API tokens, and SSH keys.
- Verify that old tokens fail and the member can no longer access repositories.
- Validate Pipelines, runners, webhooks, and deployments after replacing tokens.
- Record evidence, approvers, and completion timestamps without exposing secrets in documentation.

> **Scope:** The primary scenario uses Bitbucket Cloud; Data Center sections cover the corresponding procedures. Execute on an authorized sandbox workspace/project/repository or lab environment. Never revoke real organization credentials during this practice drill. Account names, token IDs, workspaces, repositories, timestamps, and outcomes below are simulated data. Never place token values, passwords, private keys, cookies, or Authorization headers into Markdown, tickets, screenshots, or logs.

## 1. Drill Scenario

### 1.1. Context

The Platform team is preparing to offboard a member named **Nguyen Minh An** from the CORE project development team. This member currently has access to several repositories and previously set up credentials for automation tools.

~~~text
Workspace: learning-platform-lab
Project: CORE
Repositories:
  orders-api
  payments-api
  customer-profile

Member to offboard:
  Username: an.nguyen-lab
  Email: an.nguyen@example.test
  Workspace role: Member
  Groups:
    core-developers
    payments-reviewers

Direct permissions:
  orders-api: Write
  payments-api: Read

Related credentials:
  Atlassian API token: an-local-git
  Repository access token: orders-ci-readwrite
  Personal SSH key: an-workstation
  Data Center HTTP token: an-dc-personal (in the DC lab environment)

Automation:
  Jenkins job: orders-build
  Bitbucket Pipelines: deployment test
  Webhook consumer: internal-ci-lab
~~~

Assume the member's personal token is used on their developer workstation. A separate repository access token is used by the Jenkins job. The team must identify who owns and consumes each credential before revoking anything.

### 1.2. Participating Roles

| Role | Responsibilities |
| --- | --- |
| Line manager / project owner | Confirm offboarding date, scope of work, and handover recipient |
| Bitbucket workspace admin | Revoke workspace membership/product access and audit permissions |
| Project/repository admin | Check direct grants, group access, branch rules, and resource tokens |
| IAM/organization admin | Suspend/remove product access, manage managed accounts and group provisioning |
| CI/CD owner | Replace credentials in Jenkins/Pipelines/runners/secret manager |
| Security | Handle leaked tokens, approve emergency revocations, and review audit evidence |
| Drill operator | Record inventory, execute tests, and compile results |

One person may cover multiple roles in the lab, but approvers and operators must be clearly recorded. Never allow the departing member to self-approve their own access revocation.

### 1.3. Distinguishing Two Scenarios

| Scenario | Goal | Priority Order |
| --- | --- | --- |
| Scheduled offboarding | Hand over work and avoid disrupting CI/CD | Inventory → create replacement credential → update/test consumers → revoke old credential → remove member access → verify |
| Suspected token exposure | Block unauthorized access as fast as possible | Suspend/disable identity per incident procedure → revoke affected tokens/keys → isolate consumers → investigate logs → issue new credential → restore service |

In scheduled offboarding, a brief transition window can be maintained to update consumers if the old credential has not been compromised. In a token exposure incident, do not wait for normal handover steps: revoke or disable immediately per incident procedures, then restore automation with a new credential.

## 2. Inventory Before Making Changes

### 2.1. Listing Identities and Permissions

Do not start by deleting the user. First, record every place where the member might hold access.

| Access Layer | What to Check | Example |
| --- | --- | --- |
| Atlassian organization | Organization roles, managed account, app access | Organization user, Bitbucket product access |
| Bitbucket workspace | Workspace membership and workspace-level access | Workspace member/admin |
| Groups | Group memberships and group nesting/provisioning | `core-developers` |
| Project | Direct or group-inherited project permissions | `CORE: Write` |
| Repository | Direct or group-inherited repository permissions | `orders-api: Write` |
| Branch | Branch restrictions, exemptions, merge permissions | Release branch exemption |
| Credentials | API tokens, access tokens, HTTP tokens, SSH keys | `an-local-git` |
| Automation | Jenkins, Pipelines, runners, webhooks, deploy scripts | `orders-build` |
| External systems | Jira, artifact registry, cloud roles, secret manager | Deployment role |

A person might disappear from a project permission list yet still retain repository access via a group or a direct repository grant. Every independent access path must be checked.

### 2.2. Building a Token Inventory

Each credential needs a record. Never store secret values.

| Field | Example |
| --- | --- |
| Credential ID/name | `orders-ci-readwrite` |
| Credential type | Bitbucket Cloud repository access token |
| Owner | CI Platform |
| Resource | `CORE/orders-api` |
| Purpose | Jenkins checkout and publish build metadata |
| Scopes/permissions | Repository Read + Write |
| Consumer | Jenkins job `orders-build` |
| Secret reference | `vault/bitbucket/orders-ci-readwrite` |
| Created/expiry date | Creation date and expiration date |
| Rotation owner | CI Platform on-call |
| Last verified | Most recent test date |
| Disposition | Keep / Rotate / Revoke |
| Approval/ticket | Change or incident ID |

Distinguish the owner from anyone who knows the secret. A token may have been created by one individual yet used across multiple automations. A token creator leaving the team does not mean the token was used solely on their personal laptop.

### 2.3. Inventorying SSH Keys and Deploy/Access Keys

Record:

- Key name/fingerprint.
- Whether it is a user account key or repository/project access key.
- Owner and purpose.
- Permitted repositories/projects.
- Read-only or read/write access.
- Which machine, runner, or automation uses it.
- Whether consumers must migrate to a new key or can be retired.
- Inspection date and revocation status.

Never copy private keys into the inventory. Store only fingerprints, key IDs, and secret references if managed in a secret manager.

### 2.4. Finding Consumers Using Credentials

Search across:

- Jenkins credentials and job configurations.
- Bitbucket Pipelines repository/workspace/deployment variables.
- Self-hosted runner environments and secret injection configs.
- Webhook consumers.
- Deployment scripts, release automation, and scheduled jobs.
- Git credential managers on developer workstations.
- Secret managers, vaults, and CI credential stores.
- Mirror/replication, backup, monitoring, or custom integrations.

Search using secret reference names; never locate consumers by printing tokens to logs or passing tokens on command lines.

### 2.5. Sample CSV Inventory

~~~csv
identity,resource,access_path,credential_id,consumer,owner,action,validation,status
an.nguyen,workspace-member,workspace,,interactive-user,iam-team,remove,login-denied-after-cutoff,Pending
an.nguyen,CORE,group:core-developers,,git-and-pr,core-lead,remove-membership,group-membership-check,Pending
an.nguyen,orders-api,direct-repository-write,,git-push,repo-owner,remove-direct-access,push-denied,Pending
ci-platform,CORE/orders-api,repository-token,orders-ci-readwrite,jenkins-orders-build,ci-team,rotate,build-and-checkout-pass,Pending
an.nguyen,Bitbucket Cloud,user-api-token,an-local-git,developer-workstation,iam-team,revoke,token-auth-rejected,Pending
~~~

Never put passwords, tokens, or private keys into the CSV. The `credential_id` column stores only a name or reference, never a secret value.

## 3. Distinguishing Token Types by Platform

### 3.1. Bitbucket Cloud User API Tokens

Atlassian API tokens are tied to a user's or service account's Atlassian account. A token can authenticate to product APIs within its granted scopes.

For offboarding:

- Identify which tokens belong to the departing member's managed account.
- Determine whether the token is used for Bitbucket or other Atlassian applications.
- Revoke specific tokens if only targeted credentials need removal.
- Revoke all API tokens only with approval and after assessing impact on other consumers.
- If the user is a managed account, an organization admin can manage/revoke tokens via Atlassian Administration according to organization roles and features.
- Users can also revoke their own tokens in account security settings.

A user's Atlassian API token may power multiple scripts/integrations. Before revoking, verify token name, app/scope, owner, and consumers. In a token leak incident, revoke immediately; never keep an exposed token active just to avoid disruption.

### 3.2. Bitbucket Cloud Repository/Project/Workspace Access Tokens

Resource access tokens are bound to a repository, project, or workspace—not to the creator's personal identity like user API tokens.

| Type | Scope |
| --- | --- |
| Repository access token | One repository |
| Project access token | One project and repositories inside it |
| Workspace access token | One workspace and resources within scope |

These tokens are commonly used for specific automations. A departing member may have known the secret, and removing that person from the workspace does not automatically invalidate resource tokens. Resource tokens must be rotated or revoked separately.

**Scheduled rotation:** Bitbucket Cloud allows rotating resource access tokens. The new token retains the resource scope/permissions of the rotated token with a new expiry. After rotation, the old token has a short transition grace period: if more than 30 minutes remain on its lifetime, its remaining expiry is shortened to 30 minutes; if 30 minutes or less remain, it continues working for the remaining time. Expired tokens cannot be revived. Update consumers and test immediately within this transition window.

**Emergency revocation:** If a token is leaked or an unauthorized person knows the secret, revoke the token immediately. Create a new token after confirming consumers, scope, and owner; never rely on rotation's grace period during a compromise.

### 3.3. Bitbucket Data Center Personal HTTP Access Tokens

Personal HTTP access tokens belong to a Data Center user and can be used for Git over HTTPS or REST API calls per token permissions.

During offboarding:

- Record token name, owner, and known consumers.
- Users can revoke their own tokens.
- System administrators can open **Administration → Users → select user → HTTP access tokens** to edit/delete tokens.
- Admins do not create personal tokens on behalf of users; revocation and auditing are administrative functions.
- If a token has an expiry, the configured expiration date cannot be edited.
- System administrators can enforce expiry and set maximum token lifetimes for new tokens.

If the user resides in LDAP/AD/IdP, disable the identity at the identity source per IAM procedures and verify Bitbucket syncs the status. Still revoke personal tokens in Bitbucket rather than relying solely on group removal.

### 3.4. Bitbucket Data Center Project/Repository HTTP Access Tokens

Project/repository tokens are shared credentials scoped to a resource. Project Admins or Repository Admins can manage tokens in Project settings or Repository settings.

When a member knows the secret:

- Identify all consumers using the token.
- If the token is still needed, create a replacement token with least-privilege permissions and update consumers.
- Test Git/API operations in a sandbox.
- Revoke the old token in settings once migration finishes.
- If the token is compromised, revoke immediately and then issue a new token per incident procedures.

On Data Center 11.0, project/repository HTTP access tokens use Bearer authentication for Git/API. Check documentation for your exact running version before updating clients or runners.

## 4. Rotating Resource Tokens on Bitbucket Cloud

### 4.1. Preparing for Rotation

Suppose Jenkins job `orders-build` uses repository access token `orders-ci-readwrite`.

Before rotating:

1. Confirm the repository owner and CI owner.
2. Locate every job/pipeline/runner referencing the secret.
3. Verify the repository, scope, and current expiry.
4. Check whether Jenkins has a managed backup/fallback credential.
5. Schedule a test window and identify on-call support if builds fail.
6. Create a change record with owner, approver, and rollback plan.
7. Never copy the old secret out of the secret manager "to compare."

### 4.2. Rotating a Repository Access Token

In Bitbucket Cloud:

1. Open the repository holding the access token.
2. Select **More actions (…) → Settings**.
3. Under **Security**, open **Access tokens**.
4. Locate the token to rotate.
5. Open the token's Actions menu and select **Rotate**.
6. Choose an expiry date matching policy.
7. Confirm **Rotate**.
8. Copy the new secret immediately when displayed by the UI.
9. Store the new secret in the secret manager under the agreed reference.
10. Record rotation timestamp, token ID/name, and owner in the change record.

Menu names may vary across UI updates. Use the Access tokens page of the exact repository/project/workspace to verify the resource.

### 4.3. Updating Consumers

Jenkins example:

1. Open Jenkins Credentials in the appropriate folder/job scope.
2. Update the secret value for the existing credential reference.
3. Do not create a credential with broader scope just to make builds pass.
4. Verify pipelines/jobs reference the exact credential ID.
5. Run a test build against the lab repository.
6. Check checkout, fetch, build status publishing, and required steps.
7. Verify logs do not print the secret.

Bitbucket Pipelines example:

- Update the corresponding repository/workspace/deployment variable.
- Ensure variables holding secrets are marked secured.
- Verify variable scope matches the pipeline step and environment.
- Never echo variable values in YAML.
- Run the pipeline on a test branch.

### 4.4. Verifying the Old Token's Transition Window

After rotation:

- The new token must access the right resource and permitted actions.
- The primary consumer must succeed.
- Secondary consumers must be updated within the transition window.
- The old token may remain active for up to roughly 30 minutes depending on its remaining lifetime at rotation time.
- Once the transition window expires, requests using the old token must be rejected.

Do not use the old token to run write tests. Verify status using an approved sandbox consumer or via revocation/expiry records in the management UI.

### 4.5. Revoking a Compromised Token

If a token is found in logs, source code, terminal history, or sent to an unauthorized recipient:

1. Notify Security/on-call and open an incident.
2. Revoke the exposed token immediately on the resource.
3. Pause consumers if they continue attempting to use the compromised credential.
4. Inspect audit/activity logs across the suspected exposure window.
5. Create a new token with least-privilege scopes and an explicit owner.
6. Update the secret manager/consumers.
7. Re-test and document the incident.
8. Remediate exposed secret copies in repository history, CI logs, and artifacts per incident procedures.

Never wait out a 30-minute window when a token is compromised.

## 5. Rotating Tokens on Bitbucket Data Center

### 5.1. Personal HTTP Access Tokens

Lab workflow:

1. Identify the user owning the token.
2. Determine which Git HTTPS, REST API, or automation workflows use it.
3. Have the owner create a new personal HTTP access token if the account remains active.
4. Select least-privilege permissions and expiry per policy.
5. Store the new secret in the secret manager/credential manager.
6. Update consumers.
7. Test Git/API access.
8. Administrator opens **Administration → Users → user → HTTP access tokens**.
9. Revoke the old token after verifying consumers have migrated.
10. If offboarding the user, continue removing global/project/repository access and disabling identity in IAM.

Admins can edit or delete personal tokens, but cannot generate personal tokens on behalf of users. If a user has already departed or cannot assist, issue a replacement credential under an approved service account or resource token; never log in by impersonating the user.

### 5.2. Project/Repository HTTP Access Tokens

1. Open Project settings or Repository settings.
2. Select **HTTP access tokens**.
3. Identify the token by name, scope, expiry, and owner.
4. Identify active consumers.
5. If automation must continue, create a new token scoped to the project/repository with least privilege.
6. Update CI/runners/secret stores.
7. Verify Git/API calls using the authentication scheme matching your Data Center version.
8. Revoke the old token.
9. Record the new token, owner, and rotation date.

Never delete a shared project/repository token used by multiple systems without an inventory first. Removing a single token can break multiple pipelines or integrations simultaneously.

### 5.3. Post-Rotation Verification

| Check | Expected Result |
| --- | --- |
| Git clone/fetch with new credential | Succeeds within permitted scope |
| Git push if token has Write | Succeeds only on permitted branches |
| REST API read/write | Matches scope and resource |
| Jenkins checkout | Build completes without authentication errors |
| Pipelines | Job passes and no secret appears in logs |
| Runner | Online, picks up right credential reference |
| Old token | Revoked or expired per policy |
| Audit/change record | Lists operator, timestamp, and outcome |

## 6. Revoking Member Access on Bitbucket Cloud

### 6.1. Distinguishing Three Actions in Atlassian Cloud

| Action | Effect | When Appropriate |
| --- | --- | --- |
| Remove product access | Removes access to the corresponding Bitbucket workspace/app | Member only leaves Bitbucket while keeping access to other Atlassian apps |
| Suspend access | Temporarily locks organization/site access per selected scope; restorable | Temporary suspension or incident containment during investigation |
| Deactivate managed account | Deactivates the managed Atlassian account; user cannot access apps across linked organizations | Employee leaves the organization and IAM approves deactivation |

Removing product access, suspending access, and deactivating an account are not the same operation. Choose the right scope to revoke. Do not delete personal or managed Atlassian accounts if organization retention/legal policies prohibit deletion.

### 6.2. Workspaces Using Unified User Management

For workspaces administered through Atlassian Administration:

1. Open the Bitbucket workspace.
2. Select **User management** to open Atlassian Administration.
3. Confirm you hold the **User access admin** role or appropriate Organization admin privileges.
4. Search for the member in Directory → Users.
5. Open the user's profile.
6. Under Product access/Apps, locate the relevant Bitbucket workspace.
7. Select **Remove product access** or the corresponding Remove access action.
8. Confirm the workspace/app to revoke.
9. Verify the user no longer holds Bitbucket product access for that workspace.

If User management or Remove access is unavailable, you may lack the User access admin role. Escalate the request to an authorized organization/workspace admin.

### 6.3. Workspaces Using Legacy Bitbucket.org User Management

Some older workspaces have User groups/User directory inside Workspace settings:

1. Open Workspace settings.
2. Go to **User directory** under Access Management.
3. Locate the exact member.
4. Open the user's Actions menu.
5. Select **Remove** and confirm.
6. Verify the user no longer appears in the workspace directory and loses access to workspace repositories.

Atlassian documentation distinguishes legacy user management on bitbucket.org from newer workspaces managed via Atlassian Admin. Never apply menu paths from one model to a workspace using unified user management.

### 6.4. Checking Direct Permissions and Group Permissions

Even after removing product access or workspace membership, verify specific permissions:

- Workspace membership.
- Group memberships.
- Project permissions.
- Repository permissions.
- Direct user grants.
- Branch restrictions and exemptions.
- SSH keys, repository access keys, and deployment keys.
- Personal API tokens and resource access tokens known to the member.

**Note:** Removing a project permission does not automatically remove workspace membership, nor does it remove permissions granted directly on a repository. View access displays group memberships and direct repository access; inspect group permissions separately because group-inherited access may not appear in direct access lists.

### 6.5. Revoking Group Access

1. Open Workspace settings → User groups.
2. Locate every group the member belongs to.
3. Open each group and inspect members.
4. Remove the member from the group.
5. Confirm the group no longer lists the user.
6. Verify the group is not synced back from an IdP/SCIM provider.
7. If the group is IdP-managed, make the change at the identity source and verify sync.

Do not delete an entire group when only one member is leaving. Deleting a group impacts all members and every repository granting access to that group.

### 6.6. Revoking Direct Project/Repository Permissions

**Project permissions:**

1. Open each project.
2. Select **More actions (…) → Settings**.
3. Open **Project permissions**.
4. Locate the user and select **Remove**.
5. Confirm the action.

**Repository permissions:**

1. Open each repository where the user holds direct access.
2. Select **More actions (…) → Settings**.
3. Open **Repository permissions**.
4. Locate the user and remove direct access.
5. Confirm access is no longer granted via groups or workspace roles.

Compile a list of every repository with direct grants. Do not inspect only the repositories the user touched most often.

### 6.7. Revoking API Tokens of Managed Accounts

For Atlassian managed accounts, organization admins can inspect the Security tab of a user's profile in Atlassian Administration and revoke associated API tokens if supported by features and admin roles.

Some organizations with Atlassian Guard Standard can use **Insights → API token activity** to find and revoke one or more tokens of managed accounts. Token revocation is irreversible; revoked tokens must be recreated if still needed.

If lacking token admin privileges, require the user to revoke tokens before offboarding or route the request to an organization admin with proper permissions. For incidents, use Security procedures to revoke tokens immediately.

### 6.8. Removing Product Access Does Not Replace Account Checks

If the member is leaving the entire organization, IAM must also decide on:

- Temporarily suspending access during investigations.
- Removing the user from the organization.
- Deactivating the managed account.
- Disabling the identity in the IdP/SSO.
- Revoking sessions and credentials for other applications per organization policy.

Never assume removing someone from one Bitbucket project locks their Atlassian account across other apps.

## 7. Revoking Member Access on Bitbucket Data Center

### 7.1. Identifying User Directories

Data Center can use an internal directory or external directories such as LDAP/Active Directory. Before revoking:

1. Identify which directory holds the user.
2. Determine whether group memberships are managed in Bitbucket or synced from an IdP.
3. Check whether the user holds global permissions.
4. Check project/repository permissions.
5. Check branch restriction exemptions.
6. Identify who has permission to disable the user in the identity source.

When using an external directory, disable or remove the user in the source directory per IAM workflows. Simply removing a user from a group inside Bitbucket may not persist if directory sync restores the membership.

### 7.2. Revoking Global Permissions

In the Administration area:

1. Open **Global permissions**.
2. Locate the user or groups containing the user.
3. Remove unneeded global permissions.
4. Check administrative roles such as Bitbucket System Administrator, Bitbucket Administrator, and project/repository creation rights.
5. Retain break-glass/admin accounts per organization policy.

Never leave an offboarded user with global admin privileges merely because they were removed from a project.

### 7.3. Removing Group Memberships

1. Open Administration → Groups.
2. Locate every group containing the user.
3. Remove the user from the group.
4. If the group syncs from LDAP/AD, update membership in the source directory.
5. Re-check group membership after the next sync cycle.
6. Verify the group no longer grants project/repository permissions to the user.

### 7.4. Removing Project/Repository Permissions

Inspect every project and repository:

- Project permissions: Admin, Write, Read.
- Repository permissions: Admin, Write, Read.
- Branch permissions/restrictions.
- User/group exemptions.
- Access keys and SSH keys.
- Project/repository HTTP access tokens.

Remove direct user permissions and group memberships. A user might lose project Write access yet still keep direct Admin access on a specific repository.

### 7.5. Revoking Personal HTTP Access Tokens

Bitbucket administrators can:

1. Open Administration → Users.
2. Search for the user.
3. Open the **HTTP access tokens** tab.
4. Inspect token names, expiries, and metadata.
5. Select Delete/Revoke for any token no longer permitted.
6. Record revoked tokens and timestamps.

Even if an external directory user is disabled, verify personal token status in Bitbucket per the administrative capabilities of your running version.

### 7.6. Revoking Project/Repository HTTP Access Tokens

1. Open Project settings or Repository settings.
2. Select HTTP access tokens.
3. Identify tokens created by the user or whose secrets the user knows.
4. Identify consumers.
5. Issue replacement tokens under an approved owner/service identity if needed.
6. Update consumers.
7. Revoke old tokens.
8. Test Git/API calls.

Project/repository tokens are not personal user tokens. Removing a user from a group does not automatically invalidate resource tokens.

### 7.7. SSH Keys and Access Keys

- Remove personal SSH public keys from the member's account.
- Identify deploy/access keys attached at the repository or project level.
- If a key is shared for CI, generate a new key under an owner/service account and update consumers.
- Confirm runners/automation no longer rely on the old key.
- Verify `known_hosts`/fingerprints if endpoints or host keys changed.

Do not delete shared SSH keys before identifying consumers. If a private key was exposed, revoke it immediately and investigate where it was stored.

## 8. Scheduled Offboarding Workflow

### 8.1. Before the Access Cutoff Date

- [ ] Manager-approved offboarding request/ticket exists.
- [ ] Cutoff date, time, and timezone are set.
- [ ] Associated workspaces, projects, repositories, and groups are identified.
- [ ] Users, groups, direct grants, and branch exemptions are inventoried.
- [ ] API tokens, HTTP tokens, resource tokens, and SSH keys are inventoried.
- [ ] All CI/CD consumers of credentials are mapped.
- [ ] New owners are assigned for repositories, pipelines, webhooks, and release processes.
- [ ] Replacement credentials are prepared if automation still needs them.
- [ ] A test plan and rollback/service recovery plan are ready.

### 8.2. Handing Over Automation

If Jenkins/Pipelines use the departing member's personal credential:

1. Determine the exact permissions required by the job.
2. Select an appropriate service account or resource access token.
3. Issue a new least-privilege credential.
4. Store it in the secret manager.
5. Update Jenkins/Pipelines/runner/webhook consumers.
6. Run a test build/deploy in the sandbox.
7. Confirm the handover recipient owns the job and secret reference.
8. Once consumers operate using the new credential, revoke the personal credential.

Never transfer personal ownership by sharing the departing person's passwords or tokens. Create a dedicated automation identity with a team owner.

### 8.3. At Cutoff Time

Within the approved change window:

1. Confirm all owners are ready.
2. Disable/suspend identity or remove Bitbucket product access per IAM decision.
3. Remove the user from workspace membership or the corresponding user directory.
4. Remove the user from all groups.
5. Remove direct project/repository permissions.
6. Remove branch exemptions and administrative roles.
7. Revoke personal API tokens/HTTP access tokens.
8. Remove personal SSH keys.
9. Rotate/revoke resource tokens the member knew or could have accessed.
10. Verify the user has no remaining valid access paths.
11. Log timestamp and operator for every action.

### 8.4. After Cutoff

- Confirm the user cannot open private repositories.
- Confirm Git HTTPS/SSH with the old identity is rejected.
- Confirm the new service credential continues working.
- Confirm old tokens/keys no longer function.
- Confirm group sync does not re-add the member.
- Verify pipelines, webhooks, runners, and deployments.
- Verify the new owner holds required permissions.
- Save audit/change evidence and close the ticket once all checks pass.

## 9. Emergency Response Workflow for Compromised Tokens

### 9.1. Scenario

A developer accidentally commits a token to a public repository or prints a token into pipeline logs. It is unknown who may have read the secret.

In this case:

1. Notify Security/on-call and open an incident.
2. Identify token type, owner, resource scope, and consumers.
3. Revoke the exposed token immediately.
4. If needed, suspend/disable the user identity per the incident commander.
5. Remove or rotate related SSH keys if a private key was exposed.
6. Identify projects/repositories/branches that may have been accessed.
7. Inspect audit/access logs, Git activity, pipeline logs, and deployment events.
8. Issue a new credential after containing scope and confirming ownership.
9. Update consumers and test.
10. Remediate the secret in Git history/logs/artifacts per incident procedures.
11. Assess actions that occurred during the exposure window.
12. Document root cause, blast radius, and preventive measures.

### 9.2. What Not to Do

- Do not wait for expiry if a token is exposed.
- Do not merely remove the token from a commit while leaving the old token active.
- Do not create a new token with Admin scope just to fix a pipeline quickly.
- Do not delete user accounts or repositories before preserving evidence.
- Do not paste the new token into chat/tickets for teammates to update.
- Do not assume removing a user from a group revokes resource tokens.
- Do not treat clearing local Git credentials on a laptop as revoking a token on the server.

### 9.3. Decision Flowchart

~~~mermaid
flowchart TD
    A["Receive offboarding request or token leak alert"] --> B{"Signs of compromise?"}
    B -->|Yes| C["Open incident and suspend/disable identity per authority"]
    C --> D["Revoke affected tokens/keys immediately"]
    D --> E["Preserve logs and investigate scope"]
    E --> F["Create replacement credential with owner and least privilege"]
    B -->|No, scheduled offboarding| G["Inventory permissions, tokens, and consumers"]
    G --> H["Create replacement credential for automation"]
    H --> I["Update and test consumers"]
    I --> J["Remove memberships and direct access"]
    J --> K["Revoke personal tokens/keys and rotate resource tokens"]
    F --> L["Verify old access is denied"]
    K --> L
    L --> M["Verify CI/CD, runners, webhooks, and audit evidence"]
    M --> N["Owner and Security sign-off"]
~~~

## 10. Verifying Access Revocation

### 10.1. Positive/Negative Test Matrix

Both the offboarded user and replacement identities must be tested.

| Test | Identity | Action | Expected Result |
| --- | --- | --- | --- |
| OFF-01 | Offboarded member | Open workspace user directory | No membership/product access per revoked scope |
| OFF-02 | Offboarded member | Open private repository | Denied |
| OFF-03 | Offboarded member | Git clone/fetch with old credential | Denied |
| OFF-04 | Offboarded member | Git push with old credential | Denied |
| OFF-05 | Offboarded member | Access via old SSH key | Denied |
| OFF-06 | Offboarded member | Check group membership | Absent from revoked groups |
| OFF-07 | Offboarded member | Check direct permissions | No project/repository grants remain |
| OFF-08 | Offboarded member | Check branch exemptions | No unauthorized exemptions remain |
| TOK-01 | New credential | Clone/fetch granted resource | Succeeds |
| TOK-02 | New credential | Push if granted Write | Succeeds within allowed branch/test scope |
| TOK-03 | New credential | Access out-of-scope resource | Denied |
| CI-01 | Jenkins/Pipelines | Run checkout/build | Succeeds |
| CI-02 | Runner/webhook | Execute test trigger | Succeeds |
| AUD-01 | Admin/Security | Review change/incident evidence | Includes timestamp, actor, and disposition |

A denied operation may return 401, 403, or 404 depending on the endpoint, permissions, and how Bitbucket hides private repositories. Evaluate results alongside user directory, group membership, and permission reports; never rely solely on a single HTTP status code.

### 10.2. Testing Git with Old and New Credentials

In the sandbox, after the old credential is revoked:

~~~bash
git remote -v
git ls-remote origin
~~~

If a credential helper still caches the old token, delete the matching entry before testing the new credential. Verify the old token is rejected by the server; removing a credential from a machine only clears the local cache and never replaces server-side revocation.

With the new credential, verify:

~~~bash
git ls-remote origin
git fetch origin
~~~

If push testing is required, use only an approved sandbox repository/branch. Never test pushes against a production default branch to prove access.

### 10.3. Checking Effective Access

Use a comparison table:

| Identity | Access Source Before Offboarding | Status After Offboarding | Evidence |
| --- | --- | --- | --- |
| `an.nguyen-lab` | Workspace member | Removed | User directory/User management |
| `an.nguyen-lab` | `core-developers` | Removed | Group membership |
| `an.nguyen-lab` | `CORE` project Write | Removed | Project permissions |
| `an.nguyen-lab` | `orders-api` direct Write | Removed | Repository permissions |
| `an.nguyen-lab` | Branch exemption | Removed | Branch restrictions |
| `an.nguyen-lab` | Personal API/HTTP token | Revoked | Token management |
| `an.nguyen-lab` | Personal SSH key | Removed | SSH key list |
| `orders-ci-readwrite` | Jenkins checkout | Rotated | Secret reference + build result |

If the user still retains access, hunt for lingering paths: other groups, direct repository permissions, workspace membership, project access, service accounts, SSH keys, or shared resource tokens.

## 11. Lab Exercise A — Rotating a Repository Token Used by Jenkins

**Use only a lab repository and a test Jenkins job.**

### Context

~~~text
Platform: Bitbucket Cloud
Workspace: learning-platform-lab
Project: CORE
Repository: orders-api

Token:
  Name: orders-ci-readwrite
  Type: Repository access token
  Permission: Repository Read + Write
  Consumer: Jenkins job orders-build
  Secret reference: vault/bitbucket/orders-ci-readwrite

Requirement:
  Token is nearing expiration
  Jenkins must continue checking out and publishing build status
~~~

### Tasks

1. Inventory all consumers of the token.
2. Verify owner, scope, resource, and expiry.
3. Create a change record and designate an on-call contact.
4. Rotate the token in repository settings.
5. Store the new token in the secret manager.
6. Update the Jenkins credential reference.
7. Run a test checkout/build.
8. Verify build status and logs.
9. Update secondary consumers within the transition window.
10. Verify the old token expires/fails.
11. Update inventory and close the change record.

### Passing Criteria

- New token holds only necessary scopes.
- Jenkins executes using the new secret.
- No token appears in logs.
- Old token is no longer usable after the transition window.
- New owner and expiry are documented.

## 12. Lab Exercise B — Offboarding a Member on Bitbucket Cloud

### Context

~~~text
Workspace: learning-platform-lab
Member: an.nguyen-lab

Groups:
  core-developers
  payments-reviewers

Permissions:
  CORE project: Write
  orders-api: direct Write
  payments-api: direct Read

Credentials:
  Atlassian API token: an-local-git
  SSH key: an-workstation

Requirement:
  Member transfers off the project at end of day
  Jenkins has already been moved to the CI team's repository access token
~~~

### Tasks

1. List workspace membership, groups, and direct permissions.
2. Identify whether the workspace uses unified user management or legacy user directory.
3. Identify who holds permission to remove product access.
4. Inspect personal API tokens and SSH keys.
5. Confirm Jenkins no longer depends on the personal token.
6. Remove product access or remove the user from the workspace per the management model.
7. Remove the user from all groups.
8. Remove direct project/repository permissions.
9. Revoke the API token and remove the SSH key per authority.
10. Run negative access tests and positive CI tests.
11. Record evidence, timestamps, and sign-off.

### Passing Criteria

- No group memberships or direct grants remain.
- No Bitbucket product/workspace access remains within the offboard scope.
- Personal tokens and SSH keys have been handled.
- CI continues operating using a team-owned token.
- Atlassian accounts or workspaces are not deleted without an IAM/retention decision.

## 13. Lab Exercise C — Revoking Tokens and Access on Bitbucket Data Center

### Context

~~~text
Instance: bitbucket.example.internal
Project: CORE
Repositories:
  orders-api
  payments-api

User:
  alice
  Directory: LDAP-LAB

Credentials:
  Personal HTTP token: alice-personal
  Project HTTP token: core-release-token
  SSH key: alice-workstation

Groups:
  core-developers
  release-managers
~~~

### Tasks

1. Inspect the source directory and group sync behavior.
2. Inventory global/project/repository permissions.
3. Inventory branch restrictions and exemptions.
4. Inspect `alice`'s personal HTTP access token.
5. Inspect the project token and consumers of `core-release-token`.
6. Create a replacement token under an approved service owner if automation needs it.
7. Update CI/runners and test Git/API access.
8. Disable the user in `LDAP-LAB` per the lab IAM workflow.
9. Remove group memberships and global/project/repository access according to directory design.
10. Revoke the personal HTTP token and SSH key.
11. Revoke the old token or shared tokens no longer needed.
12. Test that the old user is denied and new automation continues working.

### Passing Criteria

- Personal tokens are distinguished from project/repository tokens.
- Team does not assume disabling a user in LDAP automatically invalidates every shared token.
- No branch exemptions or global admin grants remain.
- Replacement tokens have clear owners and scopes.

## 14. Lab Exercise D — Responding to a Compromised Token

### Context

A developer committed a token into a lab repository. A pipeline ran with that token and logs may have been shared across the team.

### Tasks

1. Identify token type and resource scope.
2. Record detection timestamp and open an incident.
3. Revoke the token immediately.
4. Check whether CI/webhooks/runners continue attempting to use the old token.
5. Inspect access logs and Git activity.
6. Identify repositories, projects, and deployments potentially impacted.
7. Issue a new token under an approved service owner.
8. Update consumers and run tests.
9. Remediate the secret in Git history/logs/artifacts.
10. Document timeline, impact, root cause, and preventive actions.

### Passing Criteria

- Compromised token revoked immediately, without waiting for a rotation window.
- Evidence preserved.
- New credential has least-privilege scope.
- Incident-related history or data is not wiped without authorization.
- CI/CD restored and old token rejected.

## 15. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| User still sees repository after project permission removal | Remaining workspace membership, group, or direct repo grant | Check every access path |
| User reappears in group | Group synced by IdP/SCIM | Remove membership at the identity source and check sync |
| User remains in Users on plan | Still a workspace member or in another group | Remove workspace membership/product access per management model |
| Remove product access denied | Missing User access admin/Organization admin role or remaining admin role | Ask an authorized admin to execute |
| New token does not work | Consumer uses stale secret reference or wrong scope | Check secret store, resource, permissions, and auth scheme |
| Old token still works right after rotation | Cloud rotation has a grace period up to ~30 minutes depending on remaining expiry | Complete consumer updates and re-test after the buffer |
| Old token still works past expected cutoff | Wrong token rotated or consumer using a different token | Verify token ID/resource/consumer and revoke the right token |
| Jenkins build fails after rotation | Wrong credential ID, secret not updated, or missing token scope | Check job binding and test checkout |
| Pipeline does not receive new secret | Wrong variable scope or secured variable not injected | Check workspace/repo/deployment variables |
| Data Center personal token still exists | Not revoked under HTTP access tokens | Admin inspects the user's token tab |
| Data Center project token keeps running after removing user | Token is an independent resource credential | Rotate/revoke the project/repository token |
| Old user can still push via SSH | Personal SSH key or deploy key still active | Remove key and audit access keys |
| Build fails after disabling account | Automation still relied on the user's personal credential | Create a new service/resource credential and update consumers |
| Cannot revoke managed user's API token | Missing role/Guard feature or account is not managed | Identify proper Atlassian Admin permissions and request user/org admin help |
| Incomplete audit evidence | Missing timestamp, actor, resource, or approval | Supplement change/incident record per workflow |

## 16. Submission and Evaluation Criteria

### 16.1. Required Evidence

| Evidence | Content |
| --- | --- |
| E1 — Identity inventory | Users, groups, workspace/project/repository access |
| E2 — Token inventory | Token type, owner, resource, scope, consumer, and expiry; no secrets |
| E3 — Consumer map | Jenkins, Pipelines, runners, webhooks, and secret references |
| E4 — Rotation record | New token, expiry, owner, timestamp, and approver |
| E5 — CI test | Build/checkout after updating credentials |
| E6 — Membership removal | Evidence user no longer has workspace/product access |
| E7 — Permission diff | Group, project, repository, and branch access before/after |
| E8 — Credential revocation | Revoked or removed tokens/keys |
| E9 — Negative access test | Old identity rejected on access attempts |
| E10 — Sign-off | Manager, IAM, Bitbucket admin, CI owner, and Security as applicable |

Mask personal emails and sensitive metadata when sharing evidence broadly. Strictly never submit token values, passwords, private keys, or Authorization headers.

### 16.2. Rubric

| Criterion | Points |
| --- | ---: |
| Complete inventory of users, groups, direct access, and branch exemptions | 15 |
| Accurate classification of personal tokens vs. resource tokens | 10 |
| Accurate identification of automation consumers/owners | 10 |
| Proper token rotation and secret store updates | 15 |
| Testing CI/Pipelines/runners with new tokens | 10 |
| Revoking workspace/product access and group memberships | 10 |
| Revoking direct project/repository permissions | 10 |
| Revoking personal tokens/SSH keys and handling resource tokens | 10 |
| Negative access tests and audit evidence | 5 |
| Secret-handling compliance and sign-off | 5 |
| **Total** | **100** |

Suggested passing score: **80/100**, with zero critical errors such as leaving a user with Admin access, keeping an exposed token active, or recording secrets in evidence.

### 16.3. Reflection Questions

1. Why must consumers be inventoried before rotating a token?
2. How does a user API token differ from a repository access token?
3. Why doesn't removing a user from a workspace automatically revoke all resource tokens?
4. Which permissions can be missed when removing only a project permission?
5. When should you rotate versus revoke immediately?
6. What is the purpose of the transition grace period after Cloud resource token rotation?
7. Why are service accounts/resource tokens better suited than personal credentials for CI/CD?
8. How does removing product access differ from suspending access and deactivating an account?
9. Why must group sync from an IdP be verified?
10. Why must Data Center personal tokens and project/repository tokens be handled separately?
11. Why are negative access tests necessary?
12. How do you prove CI still runs without exposing secrets?

## 17. Offboarding and Token Rotation Completion Checklist

### Before changes

- [ ] Approved ticket and cutoff time exist.
- [ ] Workspace/project/repositories identified.
- [ ] Users, groups, direct permissions, and branch exemptions inventoried.
- [ ] Tokens, SSH keys, and access keys inventoried.
- [ ] All credential consumers identified.
- [ ] New owner assigned for automation.
- [ ] Replacement secrets and test plan prepared.

### Token rotation

- [ ] Token type and resource scope confirmed.
- [ ] New token has least-privilege permissions.
- [ ] New secret stored in secret manager.
- [ ] Jenkins/Pipelines/runners/webhooks updated.
- [ ] Build/checkout/deployment tests pass.
- [ ] Logs contain no secrets.
- [ ] Old token revoked or expired per policy.
- [ ] Token owner/expiry updated in inventory.

### Member offboarding

- [ ] Exact Cloud user management model or DC directory identified.
- [ ] Product access/workspace membership removed per authority.
- [ ] Group memberships removed.
- [ ] Direct project/repository permissions removed.
- [ ] Global admin/branch exemptions removed.
- [ ] Personal API/HTTP tokens revoked per permissions.
- [ ] Personal SSH keys removed.
- [ ] Resource tokens known or usable by the member rotated/revoked.
- [ ] Verified IdP/SCIM sync does not re-grant access.

### After changes

- [ ] Former user denied access to private repositories.
- [ ] Old Git HTTPS/SSH credentials rejected.
- [ ] New token works on intended resource and scope.
- [ ] CI/Pipelines/runners/webhooks operate normally.
- [ ] New owner confirms handover.
- [ ] Audit/change evidence includes timestamps and actors.
- [ ] Manager/IAM/Bitbucket/CI/Security sign-off completed.

## Official Atlassian Documentation

- [Rotate an access token for a repository](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/): rotation steps and when old tokens stop working.
- [Rotate an access token for a project](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-project/): rotating project-level tokens and updating consumers.
- [Rotate an access token for a workspace](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-workspace/): rotating workspace tokens.
- [Revoke an access token for a repository](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-repository-access-token/): revoking tokens and impact on connected apps.
- [Revoke an access token for a project](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-project-access-token/): revoking project tokens.
- [Revoke an access token for a workspace](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-workspace-access-token/): revoking workspace tokens.
- [Access tokens — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/): resource scopes and limits of access tokens.
- [How to remove users from a Bitbucket Cloud workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-remove-bitbucket-cloud-users-from-the-plan/): distinguishing legacy user management from unified user management via Atlassian Admin.
- [Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/): workspace user directory, View access, and direct repository access.
- [Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/): removing project permissions while independent grants may still persist.
- [Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/): managing group membership and repository access.
- [Remove or suspend a user](https://support.atlassian.com/user-management/docs/remove-or-suspend-a-user/): removing/suspending/restoring user access in Atlassian Administration.
- [Remove app access for users](https://support.atlassian.com/user-management/docs/remove-product-access-for-users/): removing product access and related group access.
- [Manage API tokens for your Atlassian account](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/): revoking account API tokens.
- [Revoke user API tokens](https://support.atlassian.com/organization-administration/docs/revoke-user-api-tokens/): admins revoking managed account tokens with appropriate features.
- [Managing HTTP access tokens — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/managing-personal-access-tokens-1005339986.html): managing personal, project, and repository HTTP access tokens.
- [Users and groups — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/users-and-groups-1822591309.html): user directories, groups, global/project/repository permissions, and user administration.

> **Expected outcome:** Automation has migrated to credentials with proper owners and scopes; old tokens/keys have been rotated or revoked; the member has lost all designated Bitbucket access paths; and both negative access tests and positive CI tests have recorded evidence. Offboarding a member is complete only when user, group, resource, and credential access paths have all been cross-checked.
