# Distinguishing browse, read, add, edit, and delete Privileges

> **Chapter:** Authorization  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Scope:** Designing access permissions in Sonatype Nexus Repository 3; distinguishing repository privileges, assigning roles, scoping by repository/path, testing permissions for developers/CI/admins, and troubleshooting access errors.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish authentication (verifying identity) from authorization (controlling actions).
2. Explain five common privileges: browse, read, add, edit, and delete.
3. Recognize how repository view privileges differ from repository administration privileges.
4. Design roles by responsibility rather than granting ad-hoc permissions per user.
5. Understand effective permissions when a user has multiple roles or group memberships.
6. Restrict permissions by repository, format, and path using content selectors.
7. Test permissions using the actual Maven, npm, Docker, Helm, Raw, or REST protocols.
8. Investigate 401, 403, 404, group permissions, and anonymous access.
9. Design service accounts, tokens, audits, and access reviews.

**Principle:** grant the minimum permissions a user or service account needs. An account that downloads artifacts does not automatically need upload; a publisher does not automatically need delete; a repository administrator should not be used as a daily CI credential.

## 2. Authentication and Authorization

These two steps answer different questions:

- **Authentication (AuthN):** Who is the request from? For example, username/password, LDAP/SSO, token, or anonymous identity.
- **Authorization (AuthZ):** What is that identity allowed to do on which repository/resource? For example, read a Maven package, publish an npm package, or delete a Raw file.

```mermaid
flowchart LR
  C["Client / CI job"] --> A["Authentication\nUser, group, token, realm"]
  A --> I["Identity + assigned roles"]
  I --> P["Privilege evaluation"]
  P --> R{"Action allowed?"}
  R -->|Yes| S["Nexus serves request"]
  R -->|No| D["401 / 403 response"]
```

A successful login only proves the client has authenticated; it does not prove the user has add or delete permissions. Conversely, a role with the right privileges has no effect if credentials are wrong, the token has expired, or the realm does not support the flow being used.

| Component | Role |
|---|---|
| User | Human or service account identity |
| Group | Collection of users for managing membership |
| Role | Set of privileges and may include other roles |
| Privilege | Permission to perform an action on a resource |
| Content Selector | Condition filtering content, typically by format/path |
| Realm | Authentication mechanism accepted by Nexus |
| Anonymous access | Allows requests without credentials to use the anonymous identity if enabled |

Permissions should be managed via roles/groups so they are easier to review and update across personnel, pipeline, and repository lifecycles.

## 3. Five Common Repository Privileges

Repository privileges typically follow the pattern:

```text
nx-repository-view-<format>-<repository>-<action>
```

Example for a Maven hosted repository named `maven-releases`:

```text
nx-repository-view-maven2-maven-releases-browse
nx-repository-view-maven2-maven-releases-read
nx-repository-view-maven2-maven-releases-add
nx-repository-view-maven2-maven-releases-edit
nx-repository-view-maven2-maven-releases-delete
```

The format ID depends on the recipe; Maven usually uses `maven2`, npm uses `npm`, Raw uses `raw`. Confirm the actual privilege IDs under Security → Privileges on your instance.

### 3.1. Browse — View and Navigate Content

Browse allows viewing/navigating repository content in the UI or Nexus-protected browse/search endpoints. Examples:
- Viewing components and assets in Browse.
- Searching for packages, versions, paths, or metadata.
- Looking up inventory to support operations.

Browse does not equal permission to download bytes. A user may see components in the UI while downloads are denied if read is missing, depending on the endpoint and client.

### 3.2. Read — Download and Read Artifacts

Read allows retrieving artifact content via the repository endpoint when the request is authorized. Examples:
- Maven dependency resolution.
- npm install/ci.
- Docker pull.
- Helm pull/install.
- GET Raw file.

Consumer CI typically needs read on the group/endpoint the pipeline actually uses. If consumers call a member URL directly, member access permissions must be checked separately.

### 3.3. Add — Add Artifacts

Add allows adding/deploying content through supported endpoints/protocols. Examples:
- Maven deploying a new artifact.
- npm publishing a new package.
- Docker pushing an image.
- HTTP PUT of a file into Raw hosted.
- Uploading a chart/asset through a format-supported mechanism.

Assign add only to publisher accounts. Scope by repository, namespace, pipeline, and secret; avoid sharing one publisher credential across all jobs when they can be separated.

### 3.4. Edit — Update Content or Metadata

Edit allows update operations that Nexus protects with the edit privilege. Scope depends on format, endpoint, and version; it may involve editing metadata or updating artifacts. Do not assume every format/client uses edit in the same way.

When designing:
- Verify which endpoints require edit.
- Test the behavior using a dedicated account on a lab repository.
- Do not grant edit just because the first upload returns 403; first check add, content selectors, write policy, and protocol.
- For immutable releases, prefer new versions/paths and anti-redeploy policies instead of broad edit.

### 3.5. Delete — Delete Artifacts

Delete allows deleting components/assets within supported repositories and endpoints. This permission can:
- Cause new builds to fail dependency resolution.
- Prevent deployments or rollbacks from pulling images.
- Break multi-file release bundles.
- Impact audits and build reproducibility.

Grant delete only to operational/cleanup roles that genuinely require it. Do not grant delete to publishers just so a pipeline can clean up mistaken uploads.

### 3.6. Comparison

| Privilege | Primary Action | Example |
|---|---|---|
| Browse | View/navigate inventory | Look up components |
| Read | Download artifacts | Install dependencies, pull images |
| Add | Put new artifacts in | Publish/deploy/push |
| Edit | Update protected operations | Modify metadata where format supports |
| Delete | Delete components/assets | Approved cleanup |

Browse and read are not the same. An account with only browse may see packages but cannot download them; a service account with read via specific URLs might not need browse if the pipeline does not need UI search. Behavior varies by endpoint and must be tested on the running version.

## 4. Repository View vs. Administration Privileges

| Group | Pattern | Scope |
|---|---|---|
| Repository view | nx-repository-view-... | Read/write/delete repository content |
| Repository administration | nx-repository-admin-... | Create or manage repository configurations |
| System administration | Corresponding nx-admin/system permissions | Broader security/system configuration |

Examples:
- Consumers need read/browse on the `maven-public` group.
- Maven publishers need add on `maven-releases` hosted.
- Repository administrators need administrative privileges to create/edit repositories.
- Security administrators need permissions to manage users, roles, realms, and security configurations.

An admin account far exceeds artifact publishing needs. Separate security admin, repository admin, publisher, consumer, and cleanup operator.

## 5. Designing Roles by Responsibility

Name roles to reflect responsibility and scope:

| Proposed Role | Responsibility | Sample Privileges |
|---|---|---|
| ROLE_MAVEN_CONSUMER | Resolve dependencies | browse/read on maven-public |
| ROLE_MAVEN_PUBLISHER | Deploy Maven releases | add/read on maven-releases |
| ROLE_NPM_CONSUMER | Install npm packages | browse/read on npm-group |
| ROLE_NPM_PUBLISHER | Publish private packages | add/read on npm-hosted |
| ROLE_DOCKER_PULLER | Pull container images | read/browse on docker-group |
| ROLE_DOCKER_PUSHER | Push images | add/read on docker-hosted |
| ROLE_RAW_PUBLISHER | Upload Raw files | add/read on raw-releases |
| ROLE_REPOSITORY_ADMIN | Manage repositories | Required repository admin privileges |
| ROLE_SECURITY_ADMIN | Administer identities and permissions | user/role/realm/system security privileges |

These are role naming conventions; actual privilege IDs must be taken from the Nexus instance. Do not blindly copy sample lists into production.

### 5.1. Developer, CI, and Administrator

**Developer/consumer**
- Read on needed group endpoints.
- Browse if UI lookup is required.
- No add/edit/delete on release repositories.

**CI publisher**
- Add to designated hosted repositories.
- Read if the pipeline needs readback checks.
- No delete/admin.
- Separate credentials per pipeline or trust boundary.

**CI consumer**
- Read on groups/repositories used to resolve artifacts.
- Use a separate reader token if responsibilities can be separated.

**Repository administrator**
- Manage repository configurations, blob store mappings, proxy URLs, and group members.
- Do not use this account in routine build jobs.

**Security administrator**
- Manage users/groups/roles/realms and policies.
- Privileged accounts must be protected and audited.

## 6. Assigning Privileges to Roles and Users/Groups

Menu names may vary by Nexus One UI/Classic UI and version:

1. Open **Security → Roles**.
2. Create a new role by responsibility.
3. Select the required privileges.
4. Save the role and reopen it to verify.
5. Open **Security → Users** or **Groups**.
6. Assign the role to a user/service account or group.
7. Verify group mapping after syncing with the identity provider.
8. Log in with a test identity and try the exact operation.

```mermaid
flowchart TD
  U["User / service account"] --> G["Group (optional)"]
  G --> R["Role by job"]
  U --> R
  R --> P1["browse/read"]
  R --> P2["add/edit/delete if needed"]
  P1 --> REPO["Repository scope"]
  P2 --> REPO
```

With LDAP/SSO, Nexus may receive memberships from the identity provider. Do not assume groups are synced/mapped properly just because a user can log in. Check group/role mappings and sessions after membership changes.

### 6.1. Effective Permissions

A user can have multiple roles directly and through groups. Effective permissions are the combined set of privileges provided by the user's roles:
- Adding a role can expand permissions even though older roles did not change.
- Removing one role does not remove a privilege if another role still grants it.
- Nested roles require reviewing the entire chain.
- Multiple LDAP groups can produce broader combined permissions than expected.

Inspect all role assignments, not just the newly created role.

## 7. Scoping by Repository and Content Selector

### 7.1. Repository-Scoped Privileges

Repository-specific privileges have a clearer scope than format-wide/all-repository privileges. Examples:

```text
nx-repository-view-maven2-maven-public-read
nx-repository-view-npm-npm-group-read
nx-repository-view-docker-docker-group-read
nx-repository-view-raw-raw-releases-add
```

Repository/format names must match the instance. Avoid wildcards or all-repository privileges for CI if the pipeline only needs a single endpoint.

### 7.2. Content Selectors

Content Selectors restrict content using conditions based on format/path and metadata supported by the format. Example for the Raw `engineering` namespace:

```text
format == "raw" and path =^ "/engineering/"
```

You can attach a selector to a custom repository view privilege, then assign that privilege to a role. Selector syntax and supported fields depend on Nexus version/format. Raw selectors rely primarily on path; Maven can filter metadata such as `groupId` in appropriate selectors.

Selectors do not replace authentication or repository privileges; they cannot filter fields a format does not expose; and browse/read/write must be tested. Do not use an unverified selector as the sole boundary for sensitive data.

### 7.3. Groups and Direct Members

Consumers using a group URL can be authorized through group privileges and Nexus's transitive member mechanism. Calling hosted/proxy members directly may require separate member privileges. Behavior depends on format type, endpoint, and version.

Examples:
- `https://nexus.example/repository/maven-public/` — consumer endpoint.
- `https://nexus.example/repository/maven-releases/` — hosted endpoint for publishers/admins.

Do not grant read on every member just because consumers need to install through the group. Test group read and direct member access separately to avoid exposing internal hosted repositories.

## 8. Permissions by Format Workflow

| Format/workflow | Consumer typically needs | Publisher typically needs |
|---|---|---|
| Maven | Browse/read on group | Add/read on hosted |
| npm | Browse/read on npm group | Add/read on npm hosted |
| Docker | Read on Docker group | Add/read on Docker hosted |
| Traditional Helm | Read/browse on Helm group | Add/read/upload per Helm hosted |
| Helm OCI | Registry pull/read | Registry push/add per OCI hosted |
| Raw | GET/read; browse if using UI | PUT/add and required UI/API privileges |

This is a baseline, not a complete exportable role. Some workflows require additions:
- Upload Components UI may need `nx-component-upload` along with the required repository privileges.
- npm/Docker realms and token flows affect authentication.
- Creating repositories via REST API requires repository administration privileges, not just repository view add.
- Cleanup tasks have separate task/admin permissions.
- Writable groups or staging may depend on edition, entitlement, and endpoint.

Do not grant extra privileges based solely on status codes. Inspect the response, endpoint, and logs to see which action was denied.

## 9. Realms, Anonymous Access, and Service Accounts

### 9.1. Realms

Realms define the authentication mechanisms Nexus accepts. Depending on integrations, there may be the Nexus realm, LDAP realm, Docker Bearer Token Realm, npm Bearer Token Realm, or other realms supported by the version/edition.

- Docker clients use a Bearer challenge/token flow; self-hosted Nexus usually requires the Docker Bearer Token Realm per documentation.
- npm clients may require the npm Bearer Token Realm depending on version/client/auth.
- The LDAP realm authenticates users against a directory; role mappings and group memberships still must be checked.

Realms solve AuthN; roles/privileges solve AuthZ. Enabling a realm does not automatically grant download/publish permissions.

### 9.2. Anonymous Access

If anonymous access is enabled, requests without credentials may map to the `anonymous` user. If `anonymous` has browse/read, repositories can be downloaded publicly within that scope.

1. Identify repositories that are genuinely public.
2. Grant anonymous permissions only on public endpoints.
3. Never grant add/edit/delete to anonymous.
4. Check direct member and group URLs.
5. Test using requests without an `Authorization` header.
6. Verify groups do not expose internal hosted repositories.

Disable anonymous access if there is no clear public need; before changing, check whether pipelines currently rely on anonymous pulls.

### 9.3. Service Accounts and Tokens

Each CI job should have an identity matching its task:
- Reader tokens only read.
- Publisher tokens add to specific hosted repositories.
- Admin tokens are never placed into build pipelines.

Store tokens in a CI secret manager; restrict scope/audience/expiration if the token type supports it; rotate and revoke when accounts/pipelines are retired. Never place tokens in source code, Dockerfiles, chart values, artifacts, or logs.

Do not assume every Nexus edition/version has the same Service Account Token features. Verify token types, realms, endpoints, and client configurations.

## 10. Systematic Permission Testing

Create a test matrix by principal, repository, and action:

| Principal | Browse group | Read group | Add hosted | Edit/delete hosted | Admin repo |
|---|---:|---:|---:|---:|---:|
| Developer reader | Yes if UI needed | Yes | No | No | No |
| CI consumer | Optional | Yes | No | No | No |
| CI publisher | May be needed | May need readback | Yes | Not by default | No |
| Repo admin | Yes | Yes | Per task | Per task | Yes |
| Anonymous | Only if public | Public only | No | No | No |

This table is a sample policy; actual results must be tested on the Nexus instance.

### Consumer Test

1. Use the reader account to GET/download artifacts via the group.
2. Test Browse UI if the role requires browse.
3. Try direct hosted URLs per policy.
4. Try uploading and confirm it is denied.
5. Try edit/delete in the lab and confirm they are denied.

### Publisher Test

1. Publish a test package/file into the right hosted repository.
2. Read it back to verify.
3. Try publishing to a different hosted repository and confirm it is denied.
4. Try deleting if the role lacks delete.
5. Try repository administration APIs and confirm lack of permission.

### Admin Test

1. View repository settings to be managed.
2. Try creating/editing a repository in the lab or during a change window.
3. Confirm the account is not used as a CI credential.
4. Review audit logs for role/privilege/repository changes.

### HTTP Status Codes in Context

- **401 Unauthorized:** usually related to missing/wrong credentials, expired tokens, or unsuitable auth challenges/realms.
- **403 Forbidden:** identity is recognized but the action is not allowed, or a selector/policy/endpoint blocked it.
- **404 Not Found:** resource/path does not exist; may also be wrong endpoint/format/path or the system restricting resource disclosure.
- **409 Conflict:** may be a state/content conflict, e.g., version already exists or policy forbids redeployment; read the response body and logs.

Do not fix 403 by granting admin. Inspect method, path, realm, principal, role, privilege, and selector.

## 11. Scenario Examples

### A. Developer Only Installing Maven Dependencies

Repositories:
- `maven-public` (group).
- `maven-releases` (hosted).
- `maven-snapshots` (hosted).

The consumer role has browse/read on `maven-public` and no add/edit/delete on hosted repositories. Test that Maven dependency resolution succeeds and deploying to releases is denied.

### B. CI Releasing npm Packages

The publisher has add on `npm-hosted`, read if readback is required, and no delete/admin. Consumers have browse/read on `npm-group` and no add on `npm-hosted`. Publish pipelines use the publisher token; routine build/test jobs use a separate reader token. If using writable groups, verify entitlements/configuration before assigning roles.

### C. CI Pushing Docker Images

Pullers have read on `docker-group`. Pushers have add on `docker-hosted` and read if inspect/readback is needed; they cannot delete images or modify proxy/group routing. Test Docker login/Bearer realm and push in the lab before production.

### D. Contractor Reading Only Raw Documentation

Use a selector for the `/engineering/public/` prefix if appropriate; assign restricted read/browse to the contractor role; do not grant `raw-releases` or other internal hosted repositories. Test direct URLs, group URLs, and encoded paths.

## 12. Auditing, Reviewing, and Revoking Permissions

Review permissions across the lifecycle:
- Onboarding: grant roles by team/job and project scope.
- Team transfer: remove old permissions, grant new ones.
- Pipeline retirement: revoke tokens/service accounts.
- Repository owner change: review publisher/consumer roles.
- Periodic: check inactive accounts, broad roles, delete/admin, and anonymous exposure.
- Incident: inspect audit/request logs, token rotations, and role/realm changes.

Store evidence:
- Approver of the role/privilege.
- Assigned user/group/service account.
- Repository/path/format in scope.
- Grant date, expiration, or review date.
- Test matrix and negative tests.
- Changes to roles/selectors/realms and rationale.

Audit logging, SSO, and token features may differ by edition/version. Ensure logging is enabled and shipped to a centralized system per operational requirements.

## 13. Common Error Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Login works but download 403 | Missing read or selector does not match | Check repository view read, role/group/path |
| Component visible but cannot download | Has browse but missing read | Add read if aligned with responsibility |
| Maven resolve 401 | settings.xml/server ID or realm | Credentials, token, auth challenge |
| Maven deploy 403 | Missing add or wrong endpoint | Hosted privileges and repository URL |
| npm install works, publish 403 | Consumer is read-only; missing add | Publisher role for right hosted repository |
| Docker pull 401 | Wrong Bearer realm/token/login host | Docker Bearer Token Realm, cert, host:port |
| Docker push 403 | Missing add or wrong hosted | Role, routing, target |
| Raw PUT 403 | Missing write permission or selector | Needed add/edit and path |
| UI upload denied | Missing nx-component-upload/edit privilege | UI privileges and repository privileges |
| Group readable, direct member 403 | No direct member permission granted | Verify policy; do not broaden unnecessarily |
| User retains permissions after role removal | Another role/group still grants the privilege | Recompute all memberships and sessions |
| Anonymous downloads internal files | Anonymous read or group exposes member | Review anonymous and group membership |
| Uploading same version denied | Write/deployment policy | Release a new version |
| REST create repository 403 | Missing repository-admin privilege | Use properly scoped admin workflow |

## 14. Lab: Building a Role Matrix and Testing Least Privilege

**Context:** Nexus has Maven, npm, Docker, and Raw. The team needs readers, publishers, and administrators.

### Part A — Test Identities

Create three lab accounts: `lab-reader`, `lab-publisher`, `lab-repo-admin`. Do not use production users or real tokens.

### Part B — Roles

1. Create `ROLE_LAB_READER`.
2. Assign browse/read on Maven/npm/Docker groups and public Raw as needed.
3. Create `ROLE_LAB_PUBLISHER`.
4. Assign add on the exact test hosted repositories; add read if readback is needed.
5. Do not assign delete/edit/admin unless the endpoint is proven to require them.
6. Create a separate repository admin role, not assigned to pipelines.

### Part C — Test Matrix

- Reader: can read; upload/delete denied.
- Publisher: publishes to right hosted repository; cannot publish to other hosted repositories.
- Repo admin: manages repositories within scope.
- Anonymous: reads only public parts if policy allows.

Record HTTP status, client command, request URL, principal, and log reference.

### Part D — Groups and Selectors

1. Test reading via group URL.
2. Test direct member URL.
3. Test paths within selector.
4. Test paths outside selector.
5. Test paths with encoded characters.
6. Confirm no alternate endpoint bypasses scope.

Results sheet:

```text
Nexus version / edition: _________________________________
Identity provider / realm: _______________________________
Repository under test: ___________________________________
Principal / group: _______________________________________
Assigned roles: __________________________________________
Expected browse/read/add/edit/delete: ____________________
Observed browse/read/add/edit/delete: ____________________
Group URL test: __________________________________________
Direct member test: ______________________________________
Content selector / path test: _____________________________
HTTP status + client log: _________________________________
Unauthorized actions rejected? ___________________________
Approver / date / next review: ____________________________
```

## 15. Self-Check Questions

1. How does authentication differ from authorization?
2. How do browse and read differ?
3. What actions does add typically serve in Maven/npm/Docker/Raw?
4. Why should edit not be granted alongside add by default?
5. How does delete affect rollbacks and build reproducibility?
6. Where do repository view privileges differ from repository admin privileges?
7. Why are task-based roles easier to administer than assigning individual privileges to users?
8. How are a user's effective permissions calculated when they belong to multiple roles/groups?
9. How do Content Selectors restrict permissions by path?
10. When do group URLs and direct member URLs need to be tested separately?
11. Why do npm/Docker require checking auth realms?
12. How can anonymous access expose a hosted repository?
13. How can CI readers and CI publishers have separated tokens?
14. Which additional privilege might the Upload Components UI require?
15. How do 401, 403, 404, and 409 differ?
16. Why should every 403 error not be fixed with admin privileges?
17. When is a repository-admin privilege needed instead of repository-view add?
18. What evidence must be stored for access reviews?

## 16. Official References

1. [Sonatype — Privileges](https://help.sonatype.com/en/privileges.html) — built-in privileges and action restrictions.
2. [Sonatype — Roles](https://help.sonatype.com/en/roles.html) — creating roles and attaching privileges.
3. [Sonatype — Users](https://help.sonatype.com/en/users.html) — managing users and role assignments.
4. [Sonatype — LDAP Authentication](https://help.sonatype.com/en/ldap.html) — identity provider and LDAP realm.
5. [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html) — restricting content by format/path.
6. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html) — hosted/proxy/group, member order, and group permissions.
7. [Sonatype — Uploading Components](https://help.sonatype.com/en/uploading-components.html) — Upload Components UI permissions.
8. [Sonatype — Docker Authentication](https://help.sonatype.com/en/docker-authentication.html) — Docker Bearer Token Realm and login.
9. [Sonatype — Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html) — automation tokens by version/edition.

> **Completion criteria:** learners distinguish browse/read/add/edit/delete; create roles by responsibility; restrict repository/path permissions; test positive and negative actions using reader/publisher/admin/anonymous; and store evidence to audit, rotate tokens, and revoke permissions.
