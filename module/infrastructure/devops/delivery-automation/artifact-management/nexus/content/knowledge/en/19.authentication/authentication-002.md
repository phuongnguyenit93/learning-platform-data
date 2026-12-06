# Creating Local Accounts and Managing the User Lifecycle

> **Chapter:** Authentication
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Scope:** Local user administration in Sonatype Nexus Repository: bootstrap, account creation, roles/privileges, status changes, team transfers, offboarding, and permission auditing.

## 1. Learning Objectives

After this lesson, you will be able to:
1. Distinguish local users from LDAP/SSO or other identity provider accounts.
2. Create local accounts and grant least-privilege access.
3. Design roles/privileges for developers, CI, publishers, and administrators.
4. Manage accounts from access request through modification, suspension, revocation, and deletion.
5. Handle team transfers, compromised tokens, inactive accounts, and offboarding.
6. Verify effective permissions on repositories/groups using an actual identity.
7. Establish periodic audit procedures and preserve change evidence.

**Principle:** Every account must have an owner, purpose, permission scope, and review period. Accounts without clear owners or with broader permissions than required increase artifact supply chain risk.

## 2. What Is a Local User in Nexus?

A local user is an identity created and stored within Nexus Repository itself. Nexus verifies the user's credentials and applies roles/privileges when the user accesses the UI, repositories, or API.

| Component | Role | Example |
| --- | --- | --- |
| **User** | Login identity | dev-an, ci-publisher |
| **Credential** | Authentication secret | Password or supported credential/token |
| **Role** | Collection of privileges | role-maven-team-read |
| **Privilege** | Permission on actions/resources | Browse, read, add, edit, delete |
| **Repository** | Storage/proxy for artifacts | maven-releases, npm-internal |
| **Realm** | Identity authentication mechanism | Local, LDAP, or other realm |

Successful login does not mean the user is allowed to read or publish. **Authentication** answers "who are you"; **authorization** decides "what are you allowed to do".

### 2.1. Local Users and External Identities

| Type | Primary Management Location | When to Use |
| --- | --- | --- |
| Nexus local user | Nexus Repository | Break-glass admin, small internal service accounts, labs, or isolated environments |
| LDAP/Active Directory | Directory service | Centrally managed enterprise personnel |
| SSO/SAML/OIDC or proxy identity | Identity provider and integration configuration | Centralized login, MFA, and organizational access policies |

Do not assume every Nexus edition/version supports the same SSO protocol or realm configuration. This lesson works with the **local user** lifecycle. For users provisioned by LDAP/SSO, disabling/deleting usually must be performed at the identity provider or directory owner.

### 2.2. When Should You Create a Local User?

- Tightly controlled emergency accounts for recovery when an identity provider is disrupted, if policy permits.
- Service identities for pipelines when suitable workload identities/short-lived tokens are not yet available.
- Lab users for learning the user/role/privilege model.
- Contractors or isolated environments where directory integration is impossible, with a clear owner and expiration date.

Do not create ad-hoc local users per pipeline if your organization already has an appropriate secret manager/workload identity.

## 3. Administrative Bootstrap and Protecting the First Account

When deploying a new Nexus instance, the bootstrap process creates or requires setting up an initial administrator account depending on version and installation method. The initial credential may be generated during deployment or stored at a product-designated bootstrap location.

Secure bootstrap procedure:

1. Confirm the exact instance, hostname, version, and responsible person.
2. Retrieve the initial credential via an approved channel; never send passwords over chat/tickets.
3. Log in over HTTPS and verify the correct instance.
4. Change the bootstrap credential according to version instructions.
5. Create or confirm a backup admin identity with an owner.
6. Configure MFA/SSO if supported by features and policy.
7. Store break-glass credentials in a controlled vault.
8. Verify audit logs, configuration backups, and recovery procedures.

Do not leave admin credentials in Docker images, shared pipeline variables, committed bootstrap scripts, or unencrypted configuration files. Do not delete bootstrap files by guesswork; follow the official instructions for your installation method.

### 3.1. Break-Glass Accounts

A break-glass account restores administrative access when external identity providers are unavailable. If your organization uses one:

- Limit the number of accounts and individuals permitted to retrieve the credential.
- Use a strong password, store it in a vault, and rotate it per policy.
- Alert on login or permission changes.
- Use only for incidents with a ticket/incident record.
- After use, inspect the audit trail and rotate the credential if needed.
- Periodically test recovery procedures in an appropriate environment.

Do not create multiple ownerless local admins just as backups.

## 4. Preparation Before Creating an Account

An account request needs to state who needs access, which repositories, and what actions they will perform.

| Field | Content |
| --- | --- |
| Requester/unit | Personnel or service owner |
| Username | Per naming convention |
| Account type | Human or service identity |
| Purpose | Read dependencies, publish releases, administer |
| Repository scope | Specific repository/group |
| Actions | Browse/read/add/edit/delete or approved actions |
| Role | Existing role or newly reviewed role |
| Owner | Responsible person/team |
| Expiry/review date | Expiration date or review cycle |
| Approval | Manager/repository owner/security depending on permissions |

Before creating a user, check for duplicate accounts, existing roles, and permissions already granted via groups/external mappings. Do not create a new role if an existing role meets the requirement.

### 4.1. Username Conventions

Usernames should be unique, traceable to an owner, distinguish human from service identities, contain no passwords/tokens, and never be reused from departed employees.

Examples:

```text
human: an.nguyen
service: svc-ci-maven-publisher
service: svc-release-readonly
```

These are illustrative conventions; follow your organization's naming policy.

## 5. Creating a Local User via the Nexus Interface

UI paths and labels vary between versions. In the common Classic interface, actions are typically under **Security → Users** or an equivalent administration section.

General procedure:

1. Log in using an approved admin identity.
2. Open the Security/Users management section.
3. Choose to create a new user.
4. Enter a unique username, display name, and work email if required by policy.
5. Set the appropriate account status, typically active after approval.
6. Set a password/credential according to policy; do not use sample passwords from documentation.
7. Assign reviewed roles, starting with least privilege.
8. Save the user.
9. Log out as admin and test logging in with the new account.
10. Verify allowed operations and operations that must be denied.

Field/screen names may differ by Nexus release. If the UI differs, consult documentation for the exact version; never edit the database to create users.

### 5.1. Post-Creation Verification

An account is only ready when:
- Login succeeds via the intended HTTPS endpoint.
- The user sees the exact required repositories/groups.
- The user can perform approved operations.
- The user cannot read out-of-scope repositories.
- The user cannot publish/delete if only read access is needed.
- Audit logs record the appropriate administrative action.

Test with the newly created account; do not infer effective permissions solely from the role name.

## 6. Roles and Privileges: Granting Permissions by Job Function

Nexus uses roles and privileges to control repository operations. A role usually groups multiple privileges; a user may be assigned one or more roles. Privileges apply by format, repository, content selector, or administrative action depending on feature/version.

### 6.1. Distinguishing Read and Write Permissions

| Action | General Meaning | Example Need |
| --- | --- | --- |
| Browse | List/navigate repository content | Developer searching for packages |
| Read | Download/view artifacts | CI resolving dependencies |
| Add/Create | Put new packages into repository | Publisher releasing |
| Edit | Modify components/metadata when supported | Artifact management workflows |
| Delete | Remove components/repository content | Authorized owners only |
| Admin/configure | Change repositories, roles, privileges, or instance settings | Nexus administrator |

Exact privilege names and behavior vary by format/version. Check existing privileges on your instance; do not invent names from a general table.

### 6.2. Reference Role Matrix

| Role | Repository Scope | Initial Permissions | Excluded Permissions If Unneeded |
| --- | --- | --- | --- |
| Developer read | Team group/proxy | Browse + Read | Add/Edit/Delete/Admin |
| CI dependency reader | Read-only group | Browse + Read | Publish/Delete/Admin |
| CI publisher Maven | Specific Maven hosted | Add/Edit and permissions required by workflow | Delete/Admin/repository configuration |
| CI publisher npm | Specific npm hosted | Required publish privileges | Proxy/group/user administration |
| Container publisher | Specific Docker hosted | Push per policy | Delete/Admin/role management |
| Auditor | Granted metadata/audit | Read/browse/audit view if supported | Publish/Delete/Admin |
| Repository admin | Assigned repositories/roles | Scoped admin privileges | Instance-wide if unneeded |
| Instance admin | Entire instance | Admin duties | Restricted to very few people |

Sample roles must be adapted to your format and operational model. Maven deploy, npm publish, and Docker push do not necessarily use the same privileges.

### 6.3. Effective Permissions Are Cumulative

When a user has multiple roles, effective permissions can be the union of privileges granted across roles. A restrictive role does not automatically negate broader permissions granted by another role. Therefore:

1. Check all directly assigned roles and nested roles.
2. Check privileges on the specific repository/group.
3. Check content selectors or external group mappings if used.
4. Verify with actual requests from that account.

Do not look only at the most recent role and assume the user is restricted.

### 6.4. Least Privilege Examples

A developer only needs to download dependencies from a Maven group:

```text
User: dev-an
Role: role-maven-team-a-read
Scope: maven-public-team-a
Allowed: browse, read
Not granted: add, edit, delete, admin
```

A CI publisher only publishes npm packages to a hosted repository:

```text
User: svc-ci-npm-publisher
Role: role-npm-internal-publish
Scope: npm-internal
Allowed: publish privileges needed by workflow
Not granted: proxy/group configuration, user administration
```

These examples illustrate intent; exact privilege mappings depend on version/format.

## 7. Creating a Custom Role

Before creating a role, build a permission matrix by repository and action:

1. Check whether existing roles can be reused.
2. Identify repository scope and format.
3. Select the smallest privileges sufficient to perform the job.
4. Use content selectors if needed and supported by the version.
5. Name the role following conventions that include owner/scope.
6. Record purpose, approver, and review cycle.
7. Assign the role to the user/service identity.
8. Test positive and negative cases.

Do not grant delete/admin out of habit. Delete permissions can impact releases, build reproducibility, and rollbacks.

### 7.1. Permission Testing

| Test | Expected Result for Read-Only User |
| --- | --- |
| Browse granted repository | Allowed |
| Download granted artifact | Allowed |
| Download out-of-scope repository | Denied |
| Upload package | Denied |
| Delete component | Denied |
| Create user/role | Denied |
| Edit remote URL/member order | Denied |

Execute in a lab or with harmless test packages; record the request/status, user, and timestamp.

## 8. Modifying Account Information

The lifecycle does not stop at creation. When users change display names, emails, teams, or responsibilities, Nexus information must stay synchronized with the authoritative source.

### 8.1. Profile Updates

A profile may include display name, email, and attributes supported by the current Nexus version. Procedure:

1. Verify the request from the appropriate owner/HR/manager.
2. Check the username and identity source.
3. Update attributes via the official UI/API.
4. Do not change permissions if the request is only a profile update.
5. Check the audit trail if the feature is available.

Usernames are commonly referenced in audit logs and automation. Do not rename usernames or reuse accounts without assessing impacts on logs, scripts, tokens, and ownership.

### 8.2. Changing Passwords and Credentials

Users change their own passwords via configured mechanisms; admins reset credentials only per support procedures. For service accounts:

- Store secrets in a secret manager, never in source control.
- Set rotation per risk/policy and system capability.
- Update secrets in CI/CD before revoking old credentials when safe overlap is possible.
- Test pipelines with the new credential.
- Revoke the old credential and search for any remaining references.
- Never write passwords/tokens into audit notes, issues, or command output.

Not every Nexus version/edition has the same API token/PAT features. Do not infer token mechanisms from another version's UI.

### 8.3. Suspected Credential Compromise

Treat it as an incident:

1. Identify the account, credential type, repository scope, and time of suspected exposure.
2. Suspend the account or revoke credentials per version capabilities.
3. Search logs for logins, uploads, downloads, deletions, and permission changes.
4. Identify artifacts/tags/versions that could have been accessed or modified.
5. Rotate secrets and update legitimate consumers.
6. Use digests/release records to verify published artifacts.
7. Document the timeline, decisions, and remediation actions.

Do not just change the password and close the incident without investigating whether artifacts were tampered with.

## 9. User Lifecycle: From Provisioning to Revocation

| Stage | Event | Action | Evidence |
| --- | --- | --- | --- |
| Requested | Request submitted | Do not grant access prior to approval | Ticket/purpose |
| Provisioned | Create local account | Create user, minimal role, secure credential | User, role, approver |
| Active | Usage begins | Monitor activity and review permissions | Audit/last-use if available |
| Changed | Team/role transfer | Revoke old role, add newly approved role | Before/after role diff |
| Suspended | Temporary access halt | Disable or revoke credentials | Incident/HR ticket |
| Offboarded | Departure/contract end | Disable, revoke secrets, check tokens/sessions | Completion record |
| Deleted | Retention period ends | Delete when permitted, keep required evidence | Approval/retention record |

Disabling is usually safer than immediate deletion because it preserves audit references and enables investigation. Verify retention/audit behavior on your installation before deleting.

### 9.1. New Provisioning

Requests require owner, account type, repository scope, actions, role, expiry/review date, and approver. Provisioning is only complete after testing login and positive/negative authorization.

### 9.2. Team Transfer or Role Change

When an employee moves from team A to team B:

1. List direct roles and inherited permissions.
2. Confirm old repositories are no longer needed.
3. Revoke old roles before or simultaneously with granting new roles per continuity plan.
4. Check pipeline/service identities that have separate ownership.
5. Test new permissions using that account.
6. Record the before/after role diff and approver.

Do not just add the new role while leaving the old team's permissions intact.

### 9.3. Account Suspension

Suspend when personnel take extended leave, an account shows signs of compromise, a contract pauses, or an investigation is requested. Verify:

- Whether the account is local or an external identity.
- Whether disabling blocks new logins.
- Whether active sessions are invalidated.
- Whether tokens/API credentials must be revoked separately.
- Which CI/CD jobs depend on the service account.
- Whether the account must be kept to preserve the audit trail.

Disabling login does not necessarily revoke all tokens/sessions automatically in every configuration. Check each credential type.

### 9.4. Offboarding

1. Receive the event from an authoritative source and confirm the effective timestamp.
2. Disable the local user or request the directory owner to revoke the external identity.
3. Revoke/rotate individually issued tokens and credentials.
4. Remove active role/group mappings and privileges.
5. Identify owners of related repositories, blobs, pipelines, and service secrets.
6. Transfer ownership to an appropriate team/service identity.
7. Check session/credential caches per version-supported mechanisms.
8. Audit recent activity if warranted or required by policy.
9. Record completion and retain evidence per retention policy.

Do not hand over a departing person's account password to their replacement. Create a new account/service identity with its own owner.

## 10. Human Accounts and Service Accounts

Service identities need a team owner, workload description, scope, expiry/review, and rotation process; they should not be operated like employee accounts.

| Attribute | Human User | Service Identity |
| --- | --- | --- |
| Owner | Individual and manager | Team/service owner |
| Purpose | Interactive UI/CLI | Pipelines/automation/integration |
| Credential | Per identity policy | Secret manager/supported token/workload auth |
| Permissions | Based on individual job | Only workload's repositories/actions |
| Rotation | Per identity policy | Per workload/secret lifecycle |
| Offboarding | Upon role change/departure | When service/job is replaced or retired |
| Review | Manager/resource owner | Service owner + repository owner |

### 10.1. One Identity per Workload

Avoid using one publisher account for all pipelines. If that account is compromised, the blast radius includes every repository that credential can access. Separate by workload/trust boundary, e.g., payments team Maven release publisher, design system npm publisher, platform Docker publisher, and read-only dependency resolver.

Separate accounts increase the number of identities to manage; reduce overhead through automated provisioning, naming conventions, owner metadata, and periodic reviews.

### 10.2. Do Not Use Personal Accounts in CI

Personal passwords create dependencies on HR history, leave schedules, and rotation. When a user offboards, pipelines may break or credentials may remain lingering. Use a service identity with a team owner and recovery documentation.

## 11. Periodic Reviews and Account Sprawl Control

Review the following cases:

- Active users without an owner/purpose.
- Accounts with no legitimate activity or no longer in use.
- Users with multiple overlapping roles.
- Service identities granted admin permissions.
- Publishers with unnecessary delete or repository configuration permissions.
- Users who changed teams but still hold old roles.
- Expired/rotated credentials where the old secret is still accepted.
- Admin accounts not meeting MFA/break-glass policies where supported.

### 11.1. Reference Review Cadence

| Account Type | Reference Cadence | Reviewer |
| --- | --- | --- |
| Instance admin | Quarterly and after key personnel changes | Platform/security owner |
| Repository admin | Quarterly | Repository owner |
| Human developer | Every 6 months or upon team transfer | Manager/team owner |
| CI publisher | Quarterly and after pipeline changes | Service owner + repository owner |
| Temporary/contractor | Per expiry, shorter review | Sponsor/manager |

These are governance suggestions, not Nexus defaults. Adjust according to risk/compliance.

### 11.2. Review Evidence

Record the review date/reviewer, list of usernames/service identities and owners, current roles/privileges, repository scope/purpose, decision to keep/reduce/disable/delete, approver/change record, and post-change test results. Never attach plaintext passwords/tokens.

## 12. Automating User Management via API

Nexus has a REST API, though paths, schemas, and permissions vary by version. Use the API once you have verified the exact REST documentation for your installation.

Principles:
- Read the REST API docs served by your exact instance/version.
- Use a dedicated service identity with limited permissions.
- Never hard-code admin passwords in scripts/source code.
- Never assume an API endpoint from one version works across all versions.
- Idempotency: check users/roles before creating/modifying.
- Log username, role diff, actor, timestamp, and outcome; never log credentials.
- Perform a dry-run/report before bulk changes.

The request below only illustrates HTTP structure, not an API contract for every version:

```http
GET /service/rest/v1/security/users
Authorization: <credential retrieved from secret manager>
```

Before using, verify the authentication scheme and endpoints in your instance's REST docs. Do not use bearer syntax if your instance does not provide that mechanism.

### 12.1. Provisioning Workflow

```text
Input: username, account type, owner, roles, expiry
1. Validate requester approval
2. Check whether user already exists
3. Validate role names and repository scope
4. Create/update user via supported API
5. Assign approved roles
6. Read user/role back
7. Run authorization smoke tests
8. Write audit record without secrets
```

### 12.2. Offboarding Workflow

1. Receive verified event/ticket.
2. Resolve the exact local user or external identity owner.
3. Disable the user or request identity provider revocation.
4. Revoke/rotate tokens per credential type.
5. Remove role assignments per policy.
6. Check affected service/pipeline ownership.
7. Read back status and test login appropriately.
8. Save a secret-free report.

Bulk operations should have allowlists, approvals, and logging. Avoid broad user deletion commands without a dry-run.

## 13. Auditing and Detecting Anomalous Changes

Audit trails help identify who created users, changed roles, modified status, or used an account to access repositories. Detail levels depend on version/logging configuration and integrated systems.

| Event | Why Monitor |
| --- | --- |
| User/admin creation | Detect unapproved identities |
| Role/privilege change | Potential expansion of read/write/delete |
| Disable/enable user | Detect out-of-process locks/unlocks |
| Unusual failed logins | Credential stuffing or misconfiguration |
| Unusual admin logins | Alert on administrative access |
| Artifact publish/delete | Correlate actor with repository changes |
| LDAP/realm config change | Potential modification of authentication source |
| Token create/rotate/revoke | Track credential lifecycle |

### 13.1. Correlating Accounts with Artifacts

During investigation, link username/service identity, request timestamp, source IP if available, repository/package/image/version, before/after digests/checksums, CI run/commit/release approval, and role changes near the incident time.

Login logs alone do not prove an account published an artifact; repository request/audit evidence is required. Unknown artifacts must be traced via upload events and digests.

### 13.2. Retaining Audit Logs

Forward logs to a centralized system/SIEM if supported. Synchronize clocks, restrict log read access, and retain logs long enough for incident response. Do not allow users who can modify repositories to delete corresponding audit trails.

## 14. Common Errors

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Newly created user fails to log in | Wrong password, inactive, wrong instance/realm | Verify URL, status, realm |
| Can log in but cannot see repositories | Missing browse/read or group/member privilege | Check effective roles and scope |
| Read user can upload artifacts | Another role grants write or overly broad privilege | List all roles and re-test |
| Disabled user's old requests still run | Session/token/cache not yet revoked | Check each credential/session |
| Deleting user breaks traceability | Deleted before saving audit/ownership | Disable first, follow retention |
| CI breaks after rotation | New secret not updated or old credential revoked early | Update secret, test pipeline |
| Service account lacks owner | Provisioning missing metadata | Attach team owner, expiry/review |
| Team transfer still reads old repo | Old role not revoked | Review role diff and scope |
| Too many admin accounts | Broad permissions granted by habit | Review break-glass/repository/instance admins |
| REST API returns 401/403 | Wrong auth scheme or identity lacks permission | Check version docs and privileges |
| API returns 404/405 | Endpoint/method differs by version | Use REST API docs on exact instance |
| Password written in logs | Debug/script failed to mask secret | Rotate credential and handle incident |

### 14.1. Checklist for Investigating User Access Failures

1. Correct Nexus instance and URL?
2. Is the user local or external?
3. Is the account active?
4. Correct realm/login method?
5. Is the credential still valid?
6. Direct and indirect role assignments?
7. Do privileges apply to the right repository/format/group?
8. Do content selectors or proxy/group policies interfere?
9. Does testing with that account reproduce the issue?
10. Do logs show rejection at authentication or authorization?

Distinguish HTTP 401 and 403 based on actual responses, but do not rely solely on status codes if a reverse proxy/SSO sits in front of Nexus.

## 15. Practice Lab: Creating a Read-Only User and Revoking Access

### Lab Prerequisites

- Lab Nexus Repository with admin rights to manage users/roles.
- A dedicated Maven or npm repository/group for the exercise.
- Instructor-provided admin account; do not use production admin.
- Test artifacts containing no real data.

### Step A — Design the User

```text
Username: lab-developer-01
Type: Human (lab)
Purpose: Read dependencies from lab repository group
Role: lab-repository-read
Scope: maven-public-lab
```

### Step B — Create the Read Role

1. Check existing privileges for the lab format/repository.
2. Select browse/read on the repository group.
3. Do not assign add/edit/delete or user/repository administration.
4. Save the role and document its purpose.

### Step C — Create the User and Assign the Role

1. Create the local user in Security/Users UI per your version.
2. Set the credential securely.
3. Assign the read role.
4. Log out as admin.
5. Log in as lab-developer-01.

### Step D — Positive/Negative Testing

| Action | Expected Result | Evidence |
| --- | --- | --- |
| Browse maven-public-lab | Allowed | Fill in result |
| Download test artifact | Allowed | Fill in result |
| Browse out-of-scope repository | Denied | Fill in result |
| Upload artifact to hosted | Denied | Fill in result |
| Delete artifact | Denied | Fill in result |
| Create user/role | Denied | Fill in result |

Do not use production artifacts or attempt to delete real content.

### Step E — Role Transfer

1. Create a read-only role for another repository group in the lab.
2. Revoke the old role and assign the new role per change record.
3. Verify the account can no longer read the old group.
4. Verify the account can read the new group.
5. Save the before/after role diff.

### Step F — Disable/Offboard

1. Record current status and roles.
2. Disable the lab user via supported UI/API.
3. Attempt a new login and verify it is denied.
4. If the account uses tokens/sessions, check separate revocation per version features.
5. Save audit/evidence and decide whether to keep disabled or delete per lab policy.

**Pass criteria:** user has owner/purpose; role only permits browse/read within scope; upload/delete/admin are denied; role transfer revokes old permissions; disabling blocks new logins per confirmed behavior; evidence contains no secrets.

## 16. User Lifecycle Management Checklist

- [ ] Each account has an owner and purpose.
- [ ] Distinguish human, service identity, and external directory users.
- [ ] Local accounts created only when needed and properly approved.
- [ ] Bootstrap/admin credentials protected, with break-glass procedures.
- [ ] Reuse appropriate roles; avoid arbitrary duplicate permissions.
- [ ] Grant browse/read/add/edit/delete/admin per minimal job requirements.
- [ ] Check cumulative permissions across all roles and mappings.
- [ ] Human and service identities have separate credential processes.
- [ ] Passwords/tokens stored in a secret manager, never in source/logs.
- [ ] Rotation includes consumer testing and revoking old credentials.
- [ ] Team transfers revoke old roles.
- [ ] Offboarding disables/revokes identities and handles ownership.
- [ ] Sessions/tokens are reviewed separately.
- [ ] Temporary accounts have expiry/review dates.
- [ ] Audit logs record user/role/repository changes.
- [ ] Review ownerless, over-privileged, or unused accounts.
- [ ] REST API automation follows exact version docs with dry-run/readback.
- [ ] Backup/restore and incident processes do not depend on a single admin.

## 17. References

Cross-check against your running Nexus Repository version/edition:

1. [Sonatype — User Management](https://help.sonatype.com/en/user-management.html): users and identity management configuration.
2. [Sonatype — Roles and Privileges](https://help.sonatype.com/en/roles-and-privileges.html): role/privilege model and repository permissions.
3. [Sonatype — Realms](https://help.sonatype.com/en/realms.html): local and external authentication realms.
4. [Sonatype — REST API](https://help.sonatype.com/en/rest-apis.html): Nexus Repository APIs.
5. [Sonatype — Security](https://help.sonatype.com/en/security.html): security concepts and configuration.
6. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and permission checks.
7. [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): storage, rotation, and secrets management.

Sonatype links may change by documentation/UI version. Use the official Help pages matching your deployed release to confirm specific fields, API endpoints, and privileges.

## 18. Summary

Local user management is part of Nexus operations, yet accounts are only secure when their lifecycle is controlled from bootstrap, provisioning, permission assignment, role changes, and suspension through offboarding. Roles and privileges must reflect actions and repository scope; successful authentication does not equate to permission to access or publish.

Distinguish local users from LDAP/SSO, human users from service identities, and read from publish/admin. Every account requires an owner, purpose, protected credential, review date, and audit evidence. During revocation, address tokens/sessions, pipeline ownership, and artifact traceability. Testing with real accounts on both allowed and denied actions is the strongest proof that your permission policy is effective.