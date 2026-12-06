# Designing Roles for Dependency Consumers, Publishers, and Administrators

> **Chapter:** Authorization
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Scope:** Designing authorization in Sonatype Nexus Repository across consumer, publisher, and administrator roles; applying least privilege, separating permissions by repository/action, testing effective permissions, and auditing.

## 1. Learning Objectives

After this lesson, you will be able to:
1. Distinguish authentication, authorization, users, roles, and privileges in Nexus.
2. Translate job requirements into a permission matrix for downloading dependencies, publishing artifacts, and administering repositories.
3. Design roles by repository format, scope, and required actions.
4. Identify additive permissions across multiple roles and avoid unintended broad grants.
5. Separate human users, CI consumers, publishers, deployers, auditors, and administrators.
6. Use content selectors or content-restriction mechanisms where supported by your version.
7. Run positive/negative authorization tests, investigate 401/403 errors, and perform periodic permission reviews.
8. Establish a permission change workflow with approval, audit, and rollback.

**Core principle:** grant the right action on the right repository to the right identity for the right duration. Consumers need to read; publishers need to write to specific hosted repositories; administrators need to change configurations. Do not merge these three purposes into a single instance-wide account.

## 2. Authentication and Authorization in Nexus

Authentication verifies identity via credentials/realms. Authorization evaluates which actions that identity is allowed to perform on which resources. A successful login does not mean a user has read or publish permissions.

| Component | Role | Example |
| --- | --- | --- |
| User/service identity | Identity of a human or workload | developer, ci-reader, ci-publisher |
| Credential | Authentication secret/proof | password, token, or configured mechanism |
| Role | Collection of privileges | team-a-read, npm-publisher |
| Privilege | Permission for an action/resource | browse, read, add, edit, delete |
| Repository | Hosted/proxy/group or artifact type | maven-releases, npm-group |
| Content selector | Content filter if supported | Only artifacts matching an approved path/pattern |
| Realm/identity source | Where identity is authenticated | local, LDAP, or integrated SSO |

Nexus can combine local roles with external identity/group mappings depending on configuration. When a user has multiple roles, evaluate all effective privileges rather than checking only the most recently added role.

## 3. Start from the Job Function, Not the Permissions

Before creating a role, answer four questions:

1. **Who?** A human, service account, CI job, deployment runner, or administrator?
2. **Doing what?** Browse, download, publish, edit, delete, manage repositories, or administer security?
3. **Where?** One hosted repository, one group, one format, or the entire instance?
4. **For how long?** Permanently, per release, temporarily, or break-glass?

Do not grant permissions merely because a tool throws an error. Identify the operation genuinely required and its corresponding privilege; avoid fixing a read error with admin permissions.

### 3.1. Capability Groups

| Capability | Example | Permission Goal |
| --- | --- | --- |
| Dependency consumer | Maven/npm/Conda/Docker pull | Browse/read on required endpoints |
| Artifact publisher | Maven deploy, npm publish, Docker push | Add/write to designated hosted repositories |
| Repository operator | Configure proxy/group, remote URLs, routing | Repository administration within scope |
| Security administrator | Users, roles, realms, privileges | Access control administration |
| Auditor | View configurations, logs, and evidence | Read/audit per policy |
| Backup/restore operator | Perform backup/restore | Necessary operational permissions, separated from publishers |

These groups represent job roles, not default Nexus role names. Each organization can further split them by team, project, environment, or sensitivity level.

## 4. Distinguishing Consumer, Publisher, and Administrator

These are the three foundational personas for authorization design.

### 4.1. Consumer — Downloading Dependencies

Consumers only need to look up and download artifacts from approved repositories/groups. Typically:

- Browse/read on the required group or repository;
- No add/edit/delete;
- No configuring remote URLs, member order, routing, or cleanup;
- No administering users/roles/realms;
- No automatic access to every hosted repository just because they reside on the same Nexus instance.

For example, a CI consumer resolves Maven dependencies from the `maven-public-team-a` group. If the build does not need access to internal release hosted repositories, do not grant read across all release repositories.

### 4.2. Publisher — Publishing Artifacts

Publishers write artifacts to designated hosted repositories. Separate publishers from consumers when release workflows require strict controls:

- Add/publish to the exact hosted format and project;
- Read/browse if the publishing tool or readback check requires it;
- No delete permission unless part of an approved workflow;
- No modifying proxy remotes, group memberships, or security configurations;
- No sharing a single credential across all teams/pipelines when they can be separated by trust boundary.

For example, an npm release job only publishes to `npm-internal`; a Docker build job only pushes to `docker-hosted-platform`.

### 4.3. Administrator — Operating Nexus

Administrators can change repository, security, and system configurations depending on the assigned role. These permissions carry a large blast radius:

- Repository administrators manage specific assigned repositories;
- Security administrators manage users/roles/privileges/realms;
- Instance administrators perform tasks across the entire instance.

Do not grant instance administrator to build pipelines or developers who only need to publish a package. Use admin accounts with owners, MFA where supported, break-glass controls, and auditing.

### 4.4. Foundational Persona Matrix

| Persona | Read/Browse | Publish/Add | Edit | Delete | Repository config | Security admin |
| --- | --- | --- | --- | --- | --- | --- |
| Consumer | Per scope | No | No | No | No | No |
| Publisher | When needed | Specific hosted | Per workflow | No by default | No | No |
| Repository operator | Per task | No by default | Assigned configs | No by default | Repository scope | No by default |
| Security admin | Per task | No by default | Role/security config | Per task | No by default | Yes |
| Instance admin | Per task | Per task | Yes | Per task | Whole instance | Yes |

This table is a policy guideline. Map it to actual privileges in your running version/format; not every operation shares the same privilege name.

## 5. Repository Model and Permission Scope

Nexus typically organizes artifacts across hosted, proxy, and group repositories:

| Repository type | Role | Consumer permissions | Publisher permissions |
| --- | --- | --- | --- |
| Hosted | Stores artifacts published by the organization | Read per scope | Add to specific hosted |
| Proxy | Caches from remote upstreams | Read via proxy/group endpoint | Do not publish packages to proxy |
| Group | Consolidates multiple members for consumer access | Read group per scope | Typically do not publish directly unless writable group is supported |

Group read can provide a path to multiple members. Therefore, review actual group memberships and repository contents; do not grant broader group read permissions than needed.

### 5.1. Separating Repositories by Trust Boundary

A separation pattern might look like:

```text
maven-public-team-a       (group, consumer read)
maven-releases-team-a     (hosted, release publisher write)
maven-snapshots-team-a    (hosted, CI snapshot publisher write)
npm-group                 (group, developer/CI read)
npm-internal              (hosted, npm release publisher write)
docker-public             (group, pull)
docker-hosted-platform    (hosted, platform image publisher write)
```

These repository names are examples, not defaults. Organizations can split further by environment or sensitivity. Avoid creating too many repositories that make policies and operations hard to manage; only split when permission boundaries, lifecycles, or retention differ.

### 5.2. Repository Scope Matters More Than Generic Roles

A `publisher` role should not mean "allowed to write to every hosted repository." Name and scope roles explicitly, for example:

- `role-maven-team-a-release-publish`;
- `role-npm-design-system-publish`;
- `role-docker-platform-push`;
- `role-maven-public-team-a-read`.

Roles like `developer`, `admin`, or `write-all` are hard to review because they obscure repository scope and allowed actions.

## 6. Designing Privileges by Format and Action

Exact privileges depend on Nexus version, repository format, and configuration. Instead of copying privilege names from an old example, pull the current list from your instance and check the corresponding documentation.

### 6.1. Reference Action Matrix

| Action | Consumer | Publisher | Repository operator |
| --- | --- | --- | --- |
| Browse/list | Yes within scope | If needed | Per task |
| Read/download | Yes within scope | If readback needed | Per task |
| Add/upload | No | Specific hosted | No by default |
| Edit component/metadata | No | Only if workflow requires | Per task |
| Delete component | No | No by default | Can be assigned separately |
| Change remote URL | No | No | Yes if managing proxy |
| Change group members | No | No | Yes if managing group |
| Change repository config | No | No | Yes per scope |
| Manage users/roles | No | No | Separate security admin |

Do not assume add/edit/delete behave identically across Maven, npm, Docker, and raw. Different formats may require different permissions for upload, component edits, or metadata operations.

### 6.2. Dependency Read Permissions

To allow CI to only download dependencies from one group:

1. Select a group containing only the needed hosted/proxy members.
2. Assign browse/read to the CI identity on that group.
3. Do not grant write on the group or members if the job does not publish.
4. Check direct access permissions on members; avoid bypasses through other endpoints.
5. Run installs from a clean cache using the CI identity itself.

Example:

```text
Identity: svc-ci-team-a-deps
Endpoint: maven-public-team-a
Allowed: browse + read
Not granted: add, edit, delete, repository admin
```

### 6.3. Publish Permissions

Publishers typically need upload/add permissions on a specific hosted repository and may need read/browse so clients can verify results. Determine requirements from the client workflow:

- Maven deploy may need deploy permissions to separate release/snapshot repositories;
- npm publish needs publish to npm hosted and metadata read depending on the workflow;
- Docker push needs write operations on the Docker hosted connector;
- Generic uploads need permissions matching the actual endpoint/API.

Test publishing with a lab package/version, then test readback. Do not test uploads into proxy or production repositories just to discover permissions.

### 6.4. Delete and Edit Permissions

Delete can affect active dependencies, rollbacks, and build reproducibility. Separate delete permissions from regular publishers; require approval/incident records or cleanup automation with explicit policies.

Edit also requires scrutiny because modifying metadata/components can alter what consumers resolve. If a repository enforces immutable releases, configure permissions and release policies consistently so publishers cannot silently alter already-released artifacts.

## 7. Role Composition and Additive Permissions

Roles are collections of privileges; users can receive multiple roles directly or via group/role mappings depending on configuration. Evaluate effective permissions across all permission sources.

Example:

```text
User: dev-lan
Role A: maven-team-a-read   -> read maven-public-team-a
Role B: legacy-developer    -> browse + read + add on all maven hosted
Expected policy: read-only
Actual risk: Role B still allows publishing
```

A read-only role does not cancel write privileges from another role. During reviews:

1. List directly assigned roles.
2. List nested roles or roles from external group mappings.
3. Inspect privileges by repository/content selector.
4. Compute total effective permissions.
5. Run deny tests to verify.

### 7.1. Avoiding Role Explosion

Do not create a dedicated role per user if multiple users share the same job and scope. Create roles by persona, team, repository, and lifecycle; define an owner, purpose, and naming convention. When policies change, update the shared role and test representative accounts.

Conversely, do not bundle all permissions into one giant role. Separate consumer, publisher, and admin so they are easy to review, revoke, and investigate.

### 7.2. Naming Convention

Pattern:

```text
role-<format>-<team>-<repository-scope>-<action>
role-maven-team-a-public-read
role-maven-team-a-release-publish
role-npm-design-system-publish
role-docker-platform-hosted-push
```

Do not put usernames or secrets in role names. Role descriptions should document purpose, owner, approval, privileges, and review date.

## 8. Content Selectors and Content Restrictions

In versions/editions that support Content Selectors, permissions can be restricted by content or path inside a repository. This provides an additional layer to separate artifacts when shared repository scope is insufficient.

Conceptual examples:

- Team A consumers only read groups or paths belonging to Team A's namespace;
- Publishers only write content matching allowed component paths if supported by the format and privilege;
- Auditors read metadata belonging to audited projects.

Content selectors do not replace repository-level privilege checks. Verify:

1. Whether the feature is supported by your edition.
2. Which format metadata/paths the selector matches.
3. Which privileges can attach a selector.
4. Whether the selector applies to browse/read or also write/delete.
5. Whether the API and UI share the same semantics.
6. That matching and non-matching test cases pass on lab artifacts.

Do not copy a selector regex from a Maven repository to npm/Docker without checking their differing path/metadata structures.

### 8.1. When to Separate Repositories Instead of Using Selectors

Separate repositories when teams require different lifecycles, retention, remotes, group memberships, or trust boundaries. Selectors are useful when multiple groups share a repository yet require content restrictions and the feature is supported. Do not turn complex selectors into your sole policy without owners and tests.

## 9. Designing Roles by Workload

### 9.1. Developer Workstation

Developers typically need to read dependencies via a group and may publish snapshots to a dedicated repository per workflow. Do not grant release publish or admin on personal laptops by default.

### 9.2. CI Dependency Reader

Build/test jobs only resolve packages. Use a read-only service identity; point to an approved group endpoint; grant no write permissions. If one job both builds and publishes, split the jobs/tokens where possible to reduce blast radius.

### 9.3. CI Publisher

Publishers use dedicated identities per workload/team. Tokens have write access only on necessary hosted repositories, with an owning team and rotation/revocation processes. Jobs must not modify repository configurations or security.

### 9.4. Deployment Runner

CD runners only pull approved artifacts/images. For Docker, deploy by digest; for package managers, use lockfiles/pinned versions. Do not grant publish permissions to production runners just because they need to pull.

### 9.5. Auditors and Scanners

Auditors/scanners typically need to read assigned metadata/artifacts or logs. Scanners do not need permission to alter repository content to analyze it; store scan results in the scanning/reporting system. If a scan integration uses callbacks, separate evidence-writing permissions from artifact-writing permissions.

### 9.6. Backup Operator

Backup/restore identities may require system or dedicated storage permissions. Do not use publisher credentials for backups. Design according to Nexus and storage platform backup guidance; separately verify filesystem/database/object store permissions.

## 10. Lifecycle Permission Changes

Authorization is state that must be maintained as teams, pipelines, and repositories change.

| Event | Permission Action | Verification |
| --- | --- | --- |
| New hire | Grant team read role | No out-of-scope publish permissions |
| Team transfer | Revoke old roles, grant new roles | Old repos denied if no longer needed |
| New release job | Create dedicated service identity/publisher role | Only designated hosted repo allowed |
| Deprecated repo | Revoke permissions/close endpoint per migration | Consumers no longer call old repo |
| Suspected token leak | Revoke/rotate and review activity | Old credentials no longer work |
| Offboarding | Disable identity, revoke roles and tokens | Sessions/credentials handled per version |
| Policy change | Update roles and test | Positive/negative tests pass |

Do not just add new roles while leaving old permissions behind. Accumulated leftover permissions are a common source of over-permissioning.

## 11. Access Control Change Workflow

A change process may include:

1. Open a ticket stating identity, purpose, repository, and actions.
2. Repository owner confirms scope and need.
3. Security/platform review for publish/delete/admin or cross-team permissions.
4. Reuse an approved role or create a small new role.
5. Apply changes via supported UI/API.
6. Read back the role/user configuration to verify.
7. Run positive and negative authorization tests.
8. Record audit evidence and review date.
9. Prepare a rollback plan in case legitimate consumers/publishers are disrupted.

Changes to admin privileges, realms, broad repository access, or production publishers should have approvals and change windows commensurate with risk.

### 11.1. Minimum Change Record

| Field | Value |
| --- | --- |
| Request ID | Ticket/change number |
| Identity | Username/service account/group |
| Repository scope | Hosted/proxy/group |
| Requested actions | Browse/read/add/edit/delete/admin |
| Existing roles | Current roles and effective permissions |
| Proposed roles | Roles to add/remove |
| Approver | Repository/security owner |
| Test evidence | Allow/deny results |
| Rollback | How to restore previous config |
| Review date | Next permission review date |

## 12. Testing Authorization

Never conclude a policy is correct just because a user logs in successfully. Test both allowed actions and actions that must be denied.

### 12.1. Test Matrix

| Identity | Browse/read | Publish/add | Delete | Manage users/repository |
| --- | --- | --- | --- | --- |
| Consumer | Allow within scope | Deny | Deny | Deny |
| Publisher | Allow if workflow needs | Allow specific hosted | Deny by default | Deny |
| Repository operator | Per task | No by default | Per approval | Allow repo scope |
| Security admin | Per task | No by default | Per task | Allow security scope |
| Instance admin | Per task | Per task | Per task | Allow whole instance |

### 12.2. Positive Tests

- Consumer browses and downloads granted packages;
- Publisher uploads a test package to the granted hosted repository;
- Operator performs configuration changes within repository scope;
- Auditor reads evidence required for their task.

### 12.3. Negative Tests

- Consumer cannot upload or delete;
- Publisher cannot write to other hosted repositories;
- Publisher cannot change remote URLs/member order;
- Repository operator cannot create an instance admin;
- Users without roles cannot access protected resources;
- Revoked credentials can no longer authenticate.

Test in a lab or with harmless artifacts. Do not test delete/overwrite on production artifacts to prove denial.

### 12.4. Testing with the Exact Client

UI permissions and package client permissions can traverse different endpoints/auth flows. Use Maven, npm, Docker, or the corresponding client with the exact workload credentials and endpoints. A single successful UI login does not prove deploy/pull APIs work.

Read test examples:

```bash
# Maven consumer: run in a project with a test dependency
mvn -U -s settings.xml dependency:resolve

# npm consumer
npm view @acme/example version --registry=https://nexus.example.internal/repository/npm-group/
npm ci

# Docker consumer
docker login nexus.example.internal:18445
docker pull nexus.example.internal:18445/platform/example:1.0.0
```

Addresses are placeholders; use endpoints/tokens from your lab environment. Never print credentials while debugging.

## 13. Investigating 401, 403, and Unintended Access

| Symptom | Commonly Related Layer | Investigation Direction |
| --- | --- | --- |
| HTTP 401/Unauthorized | Authentication | Credentials, realm, token expiry, endpoint, reverse proxy auth |
| HTTP 403/Forbidden | Authorization | Roles, privileges, repository scope, content selectors |
| Login works but browse 404/no content visible | Authorization or resource lookup | Read/browse, group membership, repository path, and resource-hiding behavior |
| Consumer can publish | Over-permission | Additive roles, nested roles, external group mapping |
| Publisher cannot upload | Missing write privilege or wrong endpoint | Target hosted repo, format privilege, token identity |
| User reads repos outside team | Overly broad scope/role | Group membership, role inheritance, selectors |
| User disabled but token still works | Credential/session lifecycle | Revoke tokens/sessions separately and check client |
| Only CI fails, UI works | Different client auth/config | CI secrets, endpoints, credential helpers, effective identity |

### 13.1. Troubleshooting Workflow

1. Record request time, identity, endpoint, repository, and operation.
2. Determine whether the error originates at Nexus or a reverse proxy/identity provider.
3. Check credentials/realms before modifying privileges.
4. List effective roles and privileges.
5. Check repositories/groups/members/content selectors.
6. Reproduce with the exact client and identity in the lab.
7. Apply the minimal permission fix, then rerun positive/negative tests.
8. Record audit/change evidence.

Do not grant temporary admin in production "to see if the error goes away." If diagnostics are needed, use a lab or a bounded, approved test.

## 14. Periodic Permission Audits and Reviews

### 14.1. What to Review

- User/service identities without an owner or purpose;
- Roles with broad privileges or unnecessary wildcards;
- Publishers with delete/admin permissions;
- Consumers with write privileges;
- External group mappings granting permissions beyond team scope;
- Old roles remaining after employees switch teams;
- Expired temporary accounts;
- Tokens/sessions persisting after rotation/offboarding;
- Repositories/groups whose members changed, rendering old roles inappropriate.

### 14.2. Events to Audit

| Event | Investigative Value |
| --- | --- |
| User/role created/deleted | Who granted identity/permissions |
| Privilege/role assignment changed | Before/after permissions and blast radius |
| Repository/group config changed | Accessible endpoints and content |
| Login success/failure | Signs of anomalous access |
| Artifact uploaded/deleted | Actor and artifact/version/digest |
| Token created/revoked | Credential lifecycle |

Forward logs to a centralized system if supported; synchronize time and protect logs from unauthorized modification/deletion. Do not record passwords/tokens in audit notes.

### 14.3. Reference Review Cadence

| Role/account | Suggested Cadence | Reviewer |
| --- | --- | --- |
| Instance admin | Quarterly and after personnel changes | Platform/security owner |
| Repository operator | Quarterly | Repository owner |
| CI publisher | Quarterly or after pipeline changes | Service owner + repository owner |
| Consumer | Every 6 months or upon team change | Team owner |
| Temporary access | On expiration date | Sponsor/manager |

Cadences are governance suggestions, not Nexus defaults. Adjust according to risk/compliance.

## 15. Hands-On Exercise: Designing Consumer, Publisher, and Admin Roles

### Lab Prerequisites

- A Nexus Repository lab with Maven hosted and Maven group repositories;
- One consumer user, one publisher user, and one admin provided by the instructor;
- Test artifacts containing no real data;
- Security/repository administration permissions in the lab;
- HTTPS endpoints and credentials provided securely.

### Step A — Document Requirements

The consumer needs to download dependencies from `maven-public-lab`. The publisher needs to deploy releases to `maven-releases-lab`. The repository operator needs to update members/configs of the lab group. The instance admin manages the entire instance.

### Step B — Create Roles

| Role | Scope | Desired Privileges |
| --- | --- | --- |
| lab-consumer-read | maven-public-lab | Browse + Read |
| lab-publisher-release | maven-releases-lab | Add/Publish and Read if workflow needs |
| lab-group-operator | Lab group | Repository config/group membership per installation |
| lab-instance-admin | Lab instance | Admin per lab exercise |

Map these to the actual privileges of the Nexus lab; do not assume privilege names in the table are literal API names.

### Step C — Assign Roles and Verify

1. Assign the consumer role to the consumer identity.
2. Assign the publisher role to the publisher identity.
3. Assign operator/admin separately to responsible lab personnel.
4. Read back role assignments.
5. Do not share one user across all three personas.

### Step D — Execute the Test Matrix

| Test | Consumer | Publisher | Operator |
| --- | --- | --- | --- |
| Browse group | Allow | Allow if needed | Allow per task |
| Download test dependency | Allow | Allow if workflow needs | Per task |
| Upload to release hosted | Deny | Allow | No by default |
| Delete artifact | Deny | Deny by default | Only if assigned |
| Change group member | Deny | Deny | Allow within scope |
| Create instance user/role | Deny | Deny | Deny unless security admin |

Record actual status, HTTP response, identity, and timestamp. If results differ from expectations, check additive permissions before changing roles.

### Step E — Simulate Over-Permission

In the lab, add a broad role to the consumer. Rerun the upload test and observe that the consumer may gain write permissions from the new role even though the read role still exists. Remove the broad role and retest to verify denial. This demonstrates additive permissions; do not perform this on production users.

### Step F — Review and Rollback

1. Save a snapshot of role assignments before changes.
2. Identify excess roles/privileges.
3. Revoke permissions no longer needed.
4. Rerun positive/negative tests.
5. If a legitimate consumer/publisher is disrupted, roll back the role assignment per the change record.
6. Save evidence and the next review date.

**Pass criteria:** consumer only reads the group; publisher only publishes to the assigned hosted repository; operator only modifies repository scope; instance-wide admin is separated; negative tests confirm denial.

## 16. Production Authorization Design Checklist

- [ ] Every identity has a clear owner, purpose, and account type.
- [ ] Authentication source/realm is defined.
- [ ] Consumer, publisher, operator, and admin are separated.
- [ ] Roles are named by format/team/repository/action.
- [ ] Browse/read applies only to necessary repositories/groups.
- [ ] Add/publish is restricted to specific hosted repositories.
- [ ] Delete/edit/admin are not granted to publishers by default.
- [ ] Additive permissions from roles/nested roles/external mappings are checked.
- [ ] Content selectors are used only when supported by edition/version and tested.
- [ ] Group members do not open access paths outside policy.
- [ ] CI/CD uses dedicated service identities and a secret manager.
- [ ] Positive/negative tests run using the actual clients.
- [ ] 401 is investigated at authentication and 403 at authorization before altering permissions.
- [ ] Change records include approver, role diff, test evidence, and rollback.
- [ ] Audit logs are centralized with retention.
- [ ] Periodic reviews of accounts/roles/privileges are scheduled.
- [ ] Processes exist to revoke tokens/sessions during incidents/offboarding.
- [ ] Admin/break-glass accounts are restricted and monitored.

## 17. References

Cross-check against your running Nexus Repository version/edition:

1. [Sonatype — Roles and Privileges](https://help.sonatype.com/en/roles-and-privileges.html): role/privilege model and repository permissions.
2. [Sonatype — User Management](https://help.sonatype.com/en/user-management.html): users and role assignments.
3. [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html): restricting content via selectors if supported.
4. [Sonatype — Realms](https://help.sonatype.com/en/realms.html): authentication sources and realms.
5. [Sonatype — REST APIs](https://help.sonatype.com/en/rest-apis.html): management APIs by version.
6. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and permission checks.
7. [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): managing workload credentials.

Sonatype page/feature names may change. Confirm privileges, selectors, APIs, and editions in official documentation for your installation before applying to production.

## 18. Summary

Designing authorization in Nexus starts from personas and actions: consumers download dependencies, publishers release artifacts into specific hosted repositories, operators manage assigned repository scopes, and administrators administer the system. Roles must be tied to repository scopes and real privileges rather than using one broad developer/admin role to solve every request.

Effective permissions can accumulate across multiple roles, nested roles, or external mappings. Consequently, reviewing configurations alone is insufficient: test both allow and deny with the exact identities and clients. Combining least privilege, dedicated service identities, content selectors where appropriate, change approvals, audit trails, and periodic reviews reduces blast radius if credentials leak or a pipeline is compromised.
