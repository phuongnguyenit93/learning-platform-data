# Mapping Identities, Groups, and Permissions After Migration

When migrating projects and repositories to a new Bitbucket Data Center instance, Git data and pull request metadata may import successfully, yet users still cannot sign in, group grants fail to apply, or another account receives wrong permissions. The root cause usually lies in **identity mapping**: the migration tool does not transfer the entire user directory; project/repository permissions map by username; group definitions and memberships must be supplied by the target directory; global permissions and branch permissions must be reviewed separately.

This lesson guides you through preparing the user directory at the target, mapping usernames, synchronizing groups, checking directory priority, restoring global/project/repository/branch permissions, and verifying effective permissions post-migration. The goal is to ensure the right users access the right workspaces/projects/repositories, reviewers can continue reviewing pull requests, developers can push according to branch policies, and service accounts/CI integrations operate with securely reissued credentials.

This content belongs to the **Migration** chapter of the **COLLABORATION_BITBUCKET** module. In Bitbucket collaboration workflows, identities and permissions control who can read repositories, create branches, push commits, review/approve pull requests, modify merge checks, configure Pipelines, and release software as a team.

> **Scope:** Focuses on migrations between **self-managed Bitbucket Server/Bitbucket Data Center** deployments using the Data Center Migration tool and Bitbucket Data Center directory configuration procedures. Migration documentation is cross-checked against Bitbucket Data Center 10.4. Menu names and behaviors may vary by version; check documentation matching your source/target versions. Do not place real passwords, private keys, access tokens, or secrets in mapping files, scripts, or test documentation.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the differences between authentication, authorization, user management, and group membership.
2. Understand Data Center Migration's limitations regarding users, groups, permissions, and credentials.
3. Prepare source/target to share the same user directory prior to import.
4. Build username-based identity mappings and detect username collisions.
5. Inspect group definitions, group memberships, directory priority, and membership aggregation.
6. Distinguish global permissions, project permissions, repository permissions, and branch permissions.
7. Identify which permissions are imported and which must be recreated.
8. Restore group grants and verify effective permissions at the target.
9. Handle service accounts, access keys, HTTP access tokens, and integration credentials.
10. Design positive/negative tests for login, clone, push, branch protection, and pull requests.
11. Troubleshoot unimported permissions, missing users, mismatched groups, and duplicate identities.
12. Produce an identity/permission acceptance record with clear owners, evidence, and exceptions.

## 2. Four Components of the Identity System

Bitbucket uses user directories and permission settings to determine who can sign in and act on resources. Distinguish four components:

| Component | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is making the request? | Verify username/password via LDAP, Crowd, or internal directory |
| **Authorization** | What is that person allowed to do? | Whether they hold Read/Write/Admin on a project/repository |
| **User management** | Who creates, updates, and disables accounts? | Manage user profiles in LDAP/Crowd or Bitbucket internal directory |
| **Group membership** | Which groups does the user belong to? | Member of developers, reviewers, or release-managers |

These functions are related, not identical. A user may authenticate successfully via LDAP yet still lack access to Bitbucket if global access has not been granted. A user may exist at the target yet fail to belong to the group referenced by a repository's permission grant.

### 2.1. Example

User **linh.nguyen** authenticates successfully via LDAP. However:
- The user is not in group **payments-developers** at the target.
- Repository **payments-api** grants Write only to that group.
- The user has no direct repository permission.

Result: login succeeds, yet pushing to the repository fails. This is an authorization/group synchronization error, not an authentication error.

### 2.2. Identity Sources

Bitbucket Data Center includes an internal user directory and can connect to external directories such as:
- LDAP/Active Directory.
- Atlassian Crowd.
- Jira applications in supported configurations.
- Multiple directories simultaneously.

An external directory may supply user authentication, account management, group memberships, or a subset of these functions depending on configuration. Identify precisely which directory is the source of truth for users and groups before migrating.

## 3. What Does Data Center Migration Transfer for Users and Permissions?

Bitbucket Data Center 10.4 documentation states explicitly:
- **Users are not migrated** as a copy of the user directory.
- Project/repository permissions are exported/imported.
- Permission grants for users are matched by **username**.
- Project/repository group permissions are also listed among supported entities.
- If a user does not exist at the target, corresponding permissions may not migrate and the import job logs a warning.
- If source and target use different user directories, the same username may represent two different people; permissions may then be granted to the wrong person.

Atlassian recommends connecting source and target to the **same user directory before migration**.

### 3.1. Imported Permission Data

| Scope | Permission Types Listed in Migration |
| --- | --- |
| Project | User access |
| Project | Group access |
| Project | Public access |
| Project | Default permission |
| Repository | User access |
| Repository | Group access |
| Repository | Public access |

### 3.2. Parts Requiring Separate Handling

The migration tool does not replace directory preparation and does not transfer every permission/setting type. Items requiring separate review include:
- User accounts and user directory contents.
- Group definitions and current memberships.
- Global permissions.
- Branch permissions.
- Access keys and HTTP access tokens.
- Merge checks, merge strategies, and branching models.
- Default reviewers/default tasks.
- Webhooks and integration credentials.
- Plugin-specific roles or data.

Do not treat an imported permission grant as proof that the user/group exists, is active, and has accurate membership at the target.

### 3.3. Why Is Username a Critical Mapping Key?

For example, source has:
- Username: **alex.tran**
- Display name: Alex Tran
- Email: alex.tran@example.com

Target has another user also named **alex.tran**, belonging to a different employee or directory. Because migration matches permissions by username, permissions may bind to the wrong user.

Email and display name aid reconciliation, but do not override the migration tool's username matching rule. Verify real identities through directory owners and HR/IdP sources of truth.

## 4. Prepare the Identity Inventory

Before migration, build an inventory with one row per key username and group.

### 4.1. User Mapping

Fields to include:

| Field | Purpose |
| --- | --- |
| Source username | Username on source instance |
| Source directory | Internal, LDAP, Crowd, or directory ID |
| Target username | Resolved username at target |
| Target directory | Directory where target resolves the account |
| Immutable identity reference | Object GUID/immutable ID from IdP if available |
| Display name | Aids human reconciliation |
| Email | Aids verification, not a substitute for username key |
| Active status | Whether the user can sign in |
| License status | Whether within license limits |
| Owner | Team confirming account mapping |
| Mapping result | MATCH / MISSING / COLLISION / REVIEW |

Do not export passwords or secrets into the mapping inventory.

### 4.2. Group Mapping

For each group, record:
- Source group name.
- Source directory.
- Target group name.
- Target directory.
- Membership source.
- User count.
- Group owner.
- Group purpose.
- Permissions currently held by the group.
- Mapping status and exceptions.

Group names can collide across directories. When multiple directories exist, inspect directory priority and membership aggregation because they affect group resolution and effective membership.

### 4.3. Permission Inventory

Inventory by scope:

| Scope | What to Record |
| --- | --- |
| Global | Admin/System Admin, user access, and instance-wide rights |
| Project | Admin/Write/Read grants by user/group/public/default |
| Repository | Admin/Write/Read grants by user/group/public |
| Branch | Branch patterns and push/merge restrictions |
| Pull request | Reviewer rules, approvals, merge checks |
| Integrations | Service accounts, webhook credentials, build users |

Global permissions and branch permissions must be audited separately because they do not appear in the project/repository permissions list published for the Data Center Migration tool.

## 5. Connect User Directories at the Target

### 5.1. Prefer the Same Directory

Before importing:
1. Identify which directories the source connects to.
2. Confirm the target can connect to the same directory or a synced replica with equivalent identities.
3. Verify directory URLs, bind accounts, TLS certificates, and network access.
4. Verify user/group search filters.
5. Synchronize users/groups.
6. Compare usernames, group names, and immutable identity references.
7. Check directory order if the target has multiple directories.
8. Import only after critical identity collisions are resolved.

Sharing the same directory reduces username mis-mapping risk. If forced to switch directories, establish an owner-approved identity mapping and test beforehand.

### 5.2. Connect LDAP

Bitbucket Data Center supports LDAP/Active Directory per documented configuration. In the admin UI:
1. Sign in as System Administrator.
2. Open **Administration → User Directories**.
3. Select **Add Directory**.
4. Choose the appropriate LDAP/Active Directory type.
5. Enter host/port, bind DN, credentials, and search base.
6. Configure user schema, group schema, and membership schema.
7. Choose the appropriate directory permissions, e.g., Read Only if LDAP is authoritative.
8. Save and run synchronization per version instructions.
9. Verify users/groups resolve accurately.

Never put bind passwords in mapping files or repositories. Use a secret store and restrict read access to configurations.

### 5.3. Read Only vs. Read Only with Local Groups

When using LDAP, directory permissions determine where users/groups can be managed:
- **Read Only:** users, groups, and memberships come from LDAP; changes must occur on the directory server.
- **Read Only, with Local Groups:** LDAP data remains read-only, yet local groups can be created and LDAP users added to local groups as supported by configuration.

Choose the model based on organizational governance. Do not attempt to edit memberships in Bitbucket if LDAP is the authoritative source and the directory is configured read-only.

### 5.4. Directory Order and Duplicate Names

When connecting multiple directories:
- Directory order governs the lookup order for users/groups.
- If usernames or group names collide, Bitbucket must resolve the right identity per directory order and membership configuration.
- Some setups use aggregating membership; some use non-aggregating membership.
- Aggregating membership is enabled by default in fresh installations per external directories documentation.
- Changing membership aggregation can affect authorization and how memberships update.

Do not alter directory order or membership aggregation during cutover without testing, as a minor change can alter effective permissions across many repositories.

## 6. Synchronize Groups and Membership

### 6.1. Group Grants Do Not Auto-Create Group Memberships

Migration can bring project/repository permission grants for a group. However, the target must still resolve that group and its membership must be accurate.

Example:
- Repository **payments-api** grants Write to **payments-developers**.
- Target imports the permission grant.
- Group **payments-developers** does not exist yet or has not synced.
- Developers on the Payments team do not receive Write.

Therefore, synchronize groups before import and re-verify after import.

### 6.2. Group Synchronization Workflow

1. List groups used in the permission inventory.
2. Identify the source directory for each group.
3. Confirm the target directory contains the corresponding group.
4. Compare group names and membership counts.
5. Check nested groups if used by the organization.
6. Run a full sync or directory synchronization per supported method.
7. Spot-check sample users in each group.
8. Verify critical groups have the right owners and members.
9. Post-import, verify group permission grants on projects/repositories.

### 6.3. Membership Aggregation

With multiple directories, Bitbucket can calculate effective memberships in two modes:
- **Aggregating:** combines memberships across directories via the supported mechanism.
- **Non-aggregating:** resolves memberships by directory/user lookup and corresponding order.

Adding or removing a user in a group can impact one or multiple directories depending on mode. Therefore:
- Record the current mode at source.
- Keep target consistent if sharing the same directories.
- Do not change modes during migration without reason and testing.
- Check users belonging to multiple groups sharing identical names.
- Test effective permissions with real or test accounts.

## 7. Global, Project, Repository, and Branch Permissions

### 7.1. Global Permissions

Global access is a prerequisite for a user to access Bitbucket. Existing in LDAP/Crowd does not automatically grant login rights to Bitbucket.

Post-migration:
- Audit global permissions.
- Recreate global groups/admin roles if needed.
- Confirm system administrators and administrators.
- Check user access against licenses.
- Do not grant broad Admin permissions as a temporary workaround for login failures.

### 7.2. Project Permissions

Project permissions govern rights on a project and are typically granted by user or group:
- Read/Browse to view projects/repositories.
- Write to contribute code per policy.
- Admin to manage project settings and access.

Data Center Migration supports project permission grants by user, group, public, and default permission in the 10.4 entity list. However, the target must resolve the right users/groups.

### 7.3. Repository Permissions

Repository permissions apply specifically to a repository:
- Read: clone/fetch and read source per rights.
- Write: push branches per branch policy.
- Admin: manage repository settings and permissions.

Post-import, reconcile:
- Direct user grants.
- Group grants.
- Public/default access.
- Project-level access and repository-level access.
- Service account access.

### 7.4. Branch Permissions

Branch permissions form a critical safeguard for branches like `main`/release:
- Restrict who can push.
- Restrict who can merge.
- Apply by branch pattern.
- Coordinate with pull request approvals and merge checks.

Branch permissions are not in the list of settings transferred by the Data Center Migration tool. Export/snapshot configurations via an approved administrative method and recreate them at the target.

### 7.5. Effective Access

Do not read a single permission row and conclude a user has access. Effective access depends on:
- Global access.
- Project permissions.
- Repository permissions.
- Group membership.
- Branch restrictions.
- Merge checks and PR policies.
- Public/default permissions.
- App/plugin-specific authorization.

Test real operations using representative accounts for each role.

## 8. Identity Mapping Before Import

### 8.1. Reconciliation Matrix

Fictional mapping example:

| Source Username | Target Resolved Username | Group | Expected Permission | Result |
| --- | --- | --- | --- | --- |
| **an.nguyen** | **an.nguyen** | payments-readers | Read | MATCH |
| **binh.tran** | **binh.tran** | payments-developers | Write | MATCH |
| **chi.le** | Not found | payments-admins | Admin | MISSING |
| **dev.bot** | dev.bot but different directory identity | ci-service-users | Write | COLLISION |
| **release.bot** | **release.bot** | release-managers | Write | REVIEW |

This is illustrative data. Do not use email or display name to auto-assign permissions when username/identity has not been verified.

### 8.2. Mapping Classifications

- **MATCH:** source and target resolve to the exact same identity.
- **MISSING:** user/group does not yet exist at target.
- **COLLISION:** same username/group name but different identity.
- **INACTIVE:** account disabled or no longer valid.
- **REVIEW:** requires owner/security confirmation.
- **EXCEPTION APPROVED:** approved not to transfer permissions or to transfer per new mapping.

Do not import while collisions exist that could grant permissions to the wrong person.

### 8.3. Username Changes

If the organization renames usernames during migration:
- Do not assume the migration tool will map by email.
- Establish source username → target username mapping via a supported process.
- Check impacts on PR authors/reviewers, commit attribution, and permission grants.
- Retain mapping evidence and owner approvals.
- Test in staging with a representative group of users.

If stable history and permissions are desired, prefer maintaining stable usernames across the migration.

## 9. Pre-Import Workflow

### 9.1. Prepare Source

1. Export user/group/permission inventory.
2. Record directory configuration and directory order.
3. Identify source of truth for each user/group.
4. List groups referenced in project/repository permissions.
5. Snapshot global/project/repository/branch permissions.
6. Identify service accounts, access keys, and HTTP tokens.
7. Flag inactive users and duplicate usernames.
8. Freeze identity/group membership changes during the migration window or establish a change reconciliation process.

### 9.2. Prepare Target

1. Connect the same user directory if possible.
2. If using a new directory, sync accounts/groups per approved mapping.
3. Check directory order and duplicate names.
4. Test user/group resolution.
5. Grant global access to administrators and pilot users.
6. Confirm license capacity.
7. Create required local groups if architecture uses local groups.
8. Verify the target has zero username collisions.
9. Run login and group membership tests.
10. Perform import only after identity readiness passes.

### 9.3. Change Control

During migration:
- Do not rename usernames arbitrarily.
- Do not rename/delete groups referenced by permission grants.
- Do not alter directory order.
- Do not alter membership aggregation.
- Do not modify LDAP filters or group schemas.
- If a change is mandatory, log a change ticket and run reconciliation before/after.

## 10. Post-Import Workflow

### 10.1. Inspect Import Messages

Read import job messages to find:
- Users missing at target.
- Permissions that failed to map.
- Unresolved groups.
- Project/repository permission warnings.
- Name collisions.
- Skipped entities.

Do not ignore warnings merely because the job state is `completed`.

### 10.2. Reconcile Permission Grants

For every critical project/repository:
1. Compare source permission inventory against target.
2. Check user grants.
3. Check group grants.
4. Check public/default permissions.
5. Check user/group resolution.
6. Check recreated branch permissions.
7. Check merge checks and default reviewers.
8. Record every exception and owner approval.

### 10.3. Recreate Global Permissions

Since global access is outside project/repository permission migration, you must:
- Grant login access to approved users/groups.
- Grant System Admin to the minimum number of people required.
- Grant Admin by operational role.
- Verify user access and licenses.
- Confirm service accounts hold proper rights.

### 10.4. Recreate Branch Permissions and Merge Policies

- Restore branch patterns such as `main`, `release/*`, and `hotfix/*`.
- Restore push/merge restrictions.
- Restore merge checks per policy.
- Restore default reviewers/default tasks.
- Test PRs missing approvals or build statuses.
- Test that direct pushes to protected branches are blocked.
- Save config diffs as evidence.

## 11. Service Accounts, Access Keys, and Tokens

The migration tool does not transfer access keys and HTTP access tokens per the non-migrated settings list. Handle credentials separately.

### 11.1. Service Accounts

Inventory:
- Username/service identity.
- Owner team.
- Purpose.
- Repository/project scope.
- Permission level.
- Authentication method.
- Credential expiry/rotation date.
- CI/webhook/integration dependencies.

Do not create shared service accounts across multiple systems without clear owners and scopes.

### 11.2. Access Keys and HTTP Access Tokens

Post-migration:
- Recreate or reissue access keys per policy.
- Create new HTTP access tokens with minimal scope.
- Update CI secrets/credential stores.
- Update webhook consumers and automation.
- Revoke old credentials once cutover is confirmed.
- Never copy secret values from source into docs or Git.

### 11.3. SSH Keys and Automation

Inspect user SSH keys, repository/project access keys, and automation credentials per current mechanisms. If credentials are not supported by migration, reissue and test clone/push from runners or test hosts. Verify fingerprints and owners before revoking old keys.

## 12. Common Scenarios

### 12.1. User Can Log In but Sees No Repositories

Possible causes:
- User not in target group.
- Group missing or not synced.
- Permission grant not imported.
- Project/repository visibility or public/default permissions differ.
- User resolved from a different priority directory.

Resolution:
1. Verify user identity and directory.
2. Check actual group membership.
3. Check project/repository permission grants.
4. Inspect import warnings.
5. Test with another user in the same group to isolate the issue.

### 12.2. Permissions Granted to Wrong Person

Causes:
- Identical username in two directories.
- Target username already belonged to another account.
- Directory order differs from source.
- Mapping relied on display name/email instead of identity reference.

Resolution:
- Halt further permission grants.
- Confirm accurate identity from directory owner.
- Audit all potentially impacted permissions.
- Fix mapping per change procedure.
- Rerun negative/positive tests.
- Log incident and evidence.

### 12.3. Group Grant Exists but Nobody Gets Access

Causes:
- Group not yet synced.
- Group name differs from source.
- Memberships not yet synchronized.
- User resides in a different directory than the group.
- Aggregation mode or directory priority differs.

Resolution:
- Check group inventory.
- Run synchronization per directory guide.
- Check membership resolution.
- Confirm user has global access.
- Test effective permissions using a test account.

### 12.4. User Exists but Cannot Sign In

Causes:
- External directory authentication not yet functional.
- User inactive.
- User lacks global access.
- Wrong LDAP bind/search/filter/schema.
- User blocked by license limit or bad account mapping.

Resolution:
- Test authentication separately from authorization.
- Check global permissions.
- Check directory logs and sync status.
- Check license usage.
- Do not grant Admin to bypass login failures.

### 12.5. Developer Can Clone but Cannot Push

Causes:
- User has Read only.
- Group Write fails to resolve.
- Branch permission blocks push.
- SSH/HTTP credential belongs to a different account.
- Repository access token expired or not recreated.

Resolution:
- Check the actual authenticated account.
- Check repository/project Write grants.
- Check branch restrictions.
- Check credential scope/expiry.
- Test push on a test branch.

### 12.6. PR Merge Blocked Post-Migration

Causes:
- Merge checks or branch permissions not migrated.
- Default reviewers not migrated.
- Build status integration not yet active.
- Reviewer user lacks access.
- Reviewer group not yet synced.

Resolution:
- Recreate merge policies.
- Check reviewer defaults.
- Check CI build statuses/webhooks.
- Test PRs with sufficient and insufficient approvals.
- Do not relax production branch protections just to finish cutover.

## 13. Identity and Permission Test Matrix

Run recorded tests on an approved test repository/project.

| ID | Actor | Test | Expected Outcome |
| --- | --- | --- | --- |
| **T01** | Valid LDAP user | Log in to target | Succeeds |
| **T02** | User without global access | Log in/read Bitbucket | Access denied |
| **T03** | User from priority directory | Resolve username | Correct identity |
| **T04** | Duplicate username test | Verify mapping | Collision detected and handled |
| **T05** | Group member | Resolve memberships | Membership matches directory |
| **T06** | Non-existent group | Inspect permission grant | Warning/exception surfaced |
| **T07** | Inactive user | Log in | Denied per policy |
| **T08** | Read user | Clone repository | Succeeds |
| **T09** | Read user | Push branch | Denied |
| **T10** | Write user | Push feature branch | Succeeds if branch policy permits |
| **T11** | User without repo access | Clone private repo | Denied |
| **T12** | Project Admin | Modify test project setting | Succeeds |
| **T13** | Repository Admin | Modify test repository setting | Succeeds |
| **T14** | Regular user | Modify permissions | Denied |
| **T15** | Developer | Push to protected `main` | Blocked |
| **T16** | Developer | Merge PR missing approval | Blocked per merge policy |
| **T17** | Developer | Merge PR with failed build | Blocked if required build check configured |
| **T18** | Reviewer | Open PR and approve | Functions per rights |
| **T19** | CI service account | Clone test repo | Succeeds with minimal scope |
| **T20** | CI service account | Push to out-of-scope repo | Denied |
| **T21** | Webhook service | Send test event | Receiver authenticates and processes |
| **T22** | User from synced group | Access repository | Accurate effective permission |
| **T23** | User removed from group | Access repository | Access revoked per policy |
| **T24** | System Admin | View global settings | Only approved accounts have access |
| **T25** | Target administrator | Check license usage | Within limits |
| **T26** | Migration owner | Review import messages | Zero unresolved permission warnings |

## 14. Hands-On Exercise: Moving the Payments Team to Target

### 14.1. Context

Acme Corp is moving project `PAY` from Bitbucket Server to Bitbucket Data Center:
- Source uses LDAP directory `corp-directory`.
- Target must also connect to this directory.
- Project `PAY` has repositories `payments-api` and `payments-web`.
- Groups include `payments-readers`, `payments-developers`, `payments-admins`, `release-managers`.
- `payments-api/main` is protected; developers cannot push directly.
- CI uses service account `payments-ci`.
- PRs require reviewer approvals and passing builds.

### 14.2. Tasks

1. Inventory users/groups and directory order at source.
2. Connect target to the same LDAP directory.
3. Sync groups and verify memberships.
4. Build username mapping and detect duplicate identities.
5. Verify global access for pilot users.
6. Preview/import project `PAY`.
7. Read import messages and verify group permission grants.
8. Recreate global permissions and branch permissions.
9. Recreate merge checks/default reviewers.
10. Reissue credentials for `payments-ci`.
11. Update webhook/CI secrets.
12. Test Read/Write/Admin and protected branch behavior.
13. Test PR approval/build checks.
14. Create an exception list and sign-off.

### 14.3. Passing Criteria

| Criterion | Outcome |
| --- | --- |
| User mapping | All key users resolve to the right identity |
| Group mapping | Groups exist with accurate memberships |
| Global access | Pilot users sign in per policy |
| Project/repo grants | User/group/public grants match baseline |
| Branch permissions | `main`/release branches protected |
| Merge checks | Approval/build policies work |
| CI identity | Service account has minimal scope and runs |
| Credentials | No unsupported secret reuse |
| Negative tests | Out-of-scope users denied |
| Evidence | Mapping report, permission diff, and owner sign-off present |

## 15. Pre-Sign-Off Checklist

**Directory and Identity**
- [ ] Identified source of truth for users/groups.
- [ ] Source and target connect to the same directory if possible.
- [ ] Directory order recorded and compared.
- [ ] Duplicate usernames/group names detected.
- [ ] User mapping based on username and identity reference.
- [ ] Target users active and within licenses.
- [ ] Groups/memberships synced prior to import.
- [ ] Membership aggregation unchanged unexpectedly.

**Permissions**
- [ ] Global permissions verified/recreated.
- [ ] Project user/group permissions reconciled.
- [ ] Repository user/group permissions reconciled.
- [ ] Public/default permissions accurate.
- [ ] Branch permissions recreated.
- [ ] Merge checks/default reviewers recreated.
- [ ] Service accounts hold least-privilege access.

**Credentials and Integrations**
- [ ] Access keys and HTTP access tokens reissued as needed.
- [ ] CI secrets and webhook credentials updated.
- [ ] SSH/automation access tested.
- [ ] Jira/Application Links and integrations checked.
- [ ] Zero secrets in mapping reports or logs.

**Testing and Sign-Off**
- [ ] Positive/negative login tests passed.
- [ ] Clone/fetch/push tests passed.
- [ ] Protected branches and merge checks work.
- [ ] Import warnings resolved.
- [ ] Group/project owners confirmed.
- [ ] Security/Platform signed off acceptance.
- [ ] Source and rollback window maintained per change plan.

## 16. Official Atlassian References

1. [Export and import projects and repositories — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/export-and-import-projects-and-repositories-1822591900.html) — username-based user mapping, imported permissions, warnings for missing users, and non-migrated data/settings.
2. [External user directories — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/external-user-directories-1822591459.html) — authentication, authorization, user management, group membership, multiple directories, and membership aggregation.
3. [Connect to an LDAP directory — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/connect-to-an-ldap-directory-1822591464.html) — LDAP connection, user/group schemas, synchronization, and directory configuration.
4. [Users and groups — Bitbucket Data Center 10.2](https://confluence.atlassian.com/bitbucketserver102/users-and-groups-1791787891.html) — internal directory, user/group administration, and global access requirements.
5. [Importing — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/importing-1822591902.html) — import job statuses and warnings/errors.
6. [Troubleshooting, canceling and cleanup — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/troubleshooting-canceling-and-cleanup-1822591904.html) — import warnings, errors, and partial imports.

## 17. Key Takeaways

**Migration preserves accurate permissions only when the target resolves exact identities and group memberships before permission grants are applied.** The Data Center Migration tool does not transfer the user directory as a replica; project/repository permissions match by username. Connect source and target to the same directory if possible, synchronize users/groups, resolve duplicate identities, verify directory order and membership aggregation, and only then import. Post-import, reconcile global/project/repository permissions; recreate branch permissions, merge checks, access keys, tokens, and non-migrated integrations. Test login, clone, push, protected branches, PR approvals, and CI service accounts. **Sign off acceptance only when the right people hold the right permissions, out-of-scope users are denied, and all mapping exceptions carry owner approval.**
