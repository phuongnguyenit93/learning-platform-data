# Avoiding Wildcard or Administrative Permissions for CI Accounts

## 1. Why Shouldn't CI Accounts Have Administrative Permissions?

Build machines and release pipelines typically need to read dependencies, pull base images, or push packages to a hosted repository. Those operations do not require administrative privileges across all of **Sonatype Nexus Repository**. In practice, however, a pipeline returning 403 is sometimes "fixed" by assigning an administrator role or wildcard privileges to "get it working quickly."

This is a dangerous decision. If a CI token is leaked or a runner is compromised, an attacker can leverage the account's permissions to read private packages, replace artifacts, delete content, modify repositories, alter users/roles, or create additional access paths.

In Nexus, permissions are granted through privileges and roles under RBAC. Permissions are generally **additive**: a read-only role cannot negate `add`/`delete` privileges granted by another role. Wildcards can encompass more actions than expected; administrative privileges also permit modifying policies and identities in the repository manager.

This lesson belongs to the **Authorization** chapter of the Sonatype Nexus Repository operations module for managing, distributing, and controlling artifacts in build and release pipelines. It focuses on designing minimal CI roles, spotting wildcard/admin privileges, scoping by repository/namespace, testing allowed and denied permissions, and safely resolving 403 errors in pipelines.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why CI runners and release pipelines must not use `nx-admin` or global wildcards.
2. Distinguish `read`, `browse`, `add`, `edit`, `delete`, and repository-admin privileges.
3. Create dedicated roles for build readers, publishers, and metadata auditors.
4. Use repository view privileges or content selectors to restrict scope.
5. Detect dangerous privileges in inherited roles, the anonymous user, and nested roles.
6. Verify effective permissions via positive/negative tests instead of trying admin grants.

> **Scope:** Examples use Nexus Repository 3. Privilege names and features may depend on format, created repositories, and Nexus version. Cross-check Security → Privileges, Roles, and your instance's API Reference before changing permissions.

## 2. Understanding the RBAC Model and Additive Permissions

Nexus models authorization along a chain:

~~~mermaid
flowchart TD
    PRIV["Privileges"] --> ROLE["Role"]
    NESTED["Nested role"] --> ROLE
    ROLE --> USER["User / Service identity"]
    GROUP["External group / IdP group"] --> USER
    USER --> REQUEST["HTTP request to repository/API"]
    REQUEST --> CHECK["Effective permission check"]
    CHECK --> ALLOW["Allow if a matching privilege grants action"]
~~~

A privilege is a specific permission on a feature or content. A role groups privileges by purpose. A user/service identity can receive multiple roles directly or through groups/realms. When a request reaches Nexus, effective permissions are computed from granted permissions.

### 2.1. Granted Permissions Are Not Deny Rules

Sonatype clearly states: privileges grant access rather than revoking permissions granted by other privileges. Example:

~~~text
Role A:
  nx-repository-view-maven2-maven-public-read

Role B:
  nx-repository-view-maven2-maven-public-*
~~~

An identity carrying both roles holds all permissions of Role B. Role A cannot restrict Role B to read-only. An empty "CI-Restricted" role or a read-only role also cannot disable `nx-admin`/wildcard permissions assigned through another role.

**Design rule:** to narrow permissions, remove the broad privilege/role from every grant path. Never add a narrow role hoping it will override a broad role.

### 2.2. Distinguishing Privilege Groups

| Group | Purpose | Example |
|---|---|---|
| Application | Use repository manager features | Manage users, roles, tasks, settings |
| Repository view | Access content of a repository/format | Read, browse, add, edit, delete |
| Repository admin | Administer repository configuration | Create/edit/delete repositories or format configs |
| Content selector | Access filtered content within a repository | Only a selected namespace/path |
| Script | Use Groovy script-related APIs | Browse/read/edit/run scripts |
| Wildcard | Match multiple permissions via wildcard pattern | nx-all, nx-repository-view-*-* |

Do not equate `repository-view` with `repository-admin`. An account may need to publish artifacts to hosted (`repository-view` `add`) without needing permission to change URLs, blob stores, deployment policies, or repository members (`repository-admin`).

Sources: [Sonatype – Access Control](https://help.sonatype.com/en/access-control.html), [Privileges](https://help.sonatype.com/en/privileges.html).

## 3. Understanding Each Action Before Granting

Common actions in repository views and content selectors:

| Action | Meaning | Build Reader | Publisher |
|---|---|---:|---:|
| read | Download content/artifacts | Yes | May be needed to verify |
| browse | View list/content in UI/search, no artifact download | When only metadata needed | Usually insufficient to publish |
| add | Add content to repository | No | Yes, on target hosted |
| edit | Modify existing content via HTTP PUT or matching operation | No | Only when genuinely needed |
| delete | Delete content or config depending on privilege type | No | Not granted by default |
| create | Create items/configs in application privileges | No | Not granted by default |
| update | Update repository manager config via UI/API | No | Not granted by default |
| * | Wildcard group of actions supported by privilege type | No | Avoid for routine CI |

Common points of confusion:

- `read` allows downloading content but does not automatically grant `browse`.
- `browse` allows displaying/navigating content but does not allow downloading artifacts.
- `add` allows uploading/adding content; it does not automatically grant `edit` or `delete`.
- `edit` in `repository-view` and `edit` in `repository-admin` have different scopes.
- `*` in a privilege type includes the actions of that privilege type; general wildcard permissions can be broad enough to administer the entire instance.

Starting in Nexus 3.76.0, Sonatype added a search/browse flow without `read` for metadata-only inspection. You can use `nx-search-read` with repository `browse` privileges to view results without granting download permissions. On older versions, search could require `read` and expose unexpected download capabilities.

Source: [Sonatype – Privileges](https://help.sonatype.com/en/privileges.html).

## 4. Broad Permissions to Identify and Avoid in CI

### 4.1. nx-admin and nx-all

The default role `nx-admin` holds broad administrative permissions on Nexus. Application privilege `nx-all` grants the wildcard permission `nexus:*`, covering repository manager functions. Do not assign these roles/privileges to routine build, test, package scan, or release jobs.

A pipeline with `nx-admin` far exceeds artifact publishing needs: it can modify users/roles, change repository configurations, alter access permissions, and perform administrative tasks. If credentials are compromised, the blast radius is the entire Nexus instance rather than a single package.

### 4.2. Wildcard Repository View

Default privileges can be generated per repository, for example:

~~~text
nx-repository-view-maven2-maven-public
nx-repository-view-maven2-*
nx-repository-view-*-*
~~~

The first privilege covers actions for a specific Maven repository. The next two are broader across a format or multiple repositories. In particular, `nx-repository-view-*-*` grants repository-view permissions across all formats/repositories for the actions included in the privilege.

Do not use wildcard repository view privileges to fix a 403 error on a single hosted repository. Create a privilege scoped to the exact format, repository, and actions.

### 4.3. Wildcard Repository Admin

Repository admin privileges control repository configuration. A wildcard `repository-admin` can permit administering many repositories/formats. CI publishing artifacts does not need to modify:

- Proxy remote URLs.
- Blob stores.
- Group routing/member order.
- Deployment policies.
- Repository formats, connectors, or security configurations.

Therefore, do not grant `repository-admin` wildcards to release pipelines.

### 4.4. User Management Permissions Can Become an Escalation Path

Sonatype warns that `nexus:users:update` can be equivalent to admin permissions: anyone holding this privilege can edit any user's roles—including their own—and grant themselves `nx-admin` via the REST API. This is a particularly sensitive permission.

Do not grant `nx-users-all`, `nx-users-update`, or equivalent privileges to build/publish pipelines. Identity management permissions belong strictly to controlled administrative workflows with owners, approvals, and auditing.

### 4.5. Other Sensitive Permissions

| Permission | Risk When Granted to CI |
|---|---|
| nx-roles-all / roles update | Can modify roles and expand another identity's permissions |
| nx-privileges-all / privilege update | Can create/edit access permissions |
| nx-users-all / users update | Can edit accounts/roles and self-escalate permissions |
| nx-repository-admin-*-* | Modify configurations of many repositories |
| nx-script-* with run | Execute administrative scripts per privilege |
| nx-tasks-all or broad task permissions | Run/edit administrative tasks |
| nx-security-* or realm/LDAP configuration | Modify authentication/authorization mechanisms |
| nx-all / nx-admin | Instance-wide administration |

Privilege names and lists vary by Nexus release; review actual permission strings in the current UI/API rather than relying solely on a hard-coded list.

Sources: [Sonatype – Privileges](https://help.sonatype.com/en/privileges.html), [Sonatype – Roles](https://help.sonatype.com/en/roles.html).

## 5. Designing Narrow Roles by Pipeline Type

Do not start with "Which role does CI need?"—list the exact requests the job actually has to send.

### 5.1. Build Reader

A CI job only restoring dependencies from a Maven group:

~~~text
Role: ci-payments-maven-read
  nx-repository-view-maven2-maven-public-read
~~~

If a job needs to display artifact lists in the UI/search without downloading files, consider:

~~~text
Role: ci-payments-metadata-browse
  nx-search-read
  nx-repository-view-maven2-maven-public-browse
~~~

These are two distinct purposes. Do not grant `read` merely because a job needs to query metadata if your Nexus version supports separated browse/search.

### 5.2. Release Publisher

A job releasing versions into a hosted repository:

~~~text
Role: ci-payments-release-publish
  nx-repository-view-maven2-payments-releases-add
  nx-repository-view-maven2-payments-releases-read
~~~

`read` is added only if the job needs to verify/re-download artifacts after publishing. Do not add `edit`/`delete` by default. Depending on format/client, real privileges may need specific actions; test publishing a test package to determine the minimum set.

### 5.3. Snapshot/Nightly Publisher

Separate snapshots from releases:

~~~text
Role: ci-payments-snapshot-publish
  nx-repository-view-maven2-payments-snapshots-add
~~~

Do not grant `add` on `payments-releases` if nightly builds only publish snapshots. Separate hosted repositories let you apply different deployment policies and cleanup rules.

### 5.4. Docker Pull-Only and Push

~~~text
Role: ci-container-pull
  nx-repository-view-docker-docker-group-read

Role: ci-container-push
  nx-repository-view-docker-docker-releases-add
  nx-repository-view-docker-docker-releases-read
~~~

Privilege suffixes and repository IDs must match the exact created repositories. Docker connectors/path routing can affect which endpoints clients call, but are not reasons to grant repository admin or wildcard view.

### 5.5. Permissions for Other Roles

| Role | Minimal Permissions to Consider | Do Not Grant by Default |
|---|---|---|
| Package scanner | Read repositories to scan | Add/edit/delete/admin |
| Inventory/reporting | Search + browse if fetching metadata only | Read/download if unneeded |
| Promotion job | Read source and add to approved target | Wildcard add or repository admin |
| Cleanup automation | Delete on scoped repository/content | Delete across all repositories, nx-admin |
| Repository configuration automation | Specific admin privileges for assigned repositories | nx-all or wildcard repository-admin |

Cleanup and promotion carry high impact. If `delete` or `edit` is strictly required, use a separate identity, run only in protected workflows, review operations, and preserve an audit trail.

## 6. Using Content Selectors to Narrow Namespaces

Repository view privileges apply to all content in a repository. If multiple teams share a hosted repository yet should only publish to their own namespaces, consider a **Content Selector**.

Configuration chain:

~~~text
Content Selector
      ↓
Repository Content Selector Privilege
      ↓
Role
      ↓
User / service identity
~~~

### 6.1. When Are Selectors Needed?

- A Maven hosted repository contains multiple `groupId`s and teams should only deploy to their own `groupId`.
- A Raw repository has artifact folders per team/project.
- A repository format supports selectors and its metadata/paths suffice to filter the right content.
- You want to restrict `browse`/`read`/`edit`/`delete`/`add` to a scope narrower than the whole repository.

Not all formats expose the same selector attributes. CSEL expressions must be tested against actual format metadata/paths; do not copy a Maven selector to Docker or NuGet without verification.

### 6.2. Maven Namespace Design Example

Suppose hosted repository `company-releases` contains:

~~~text
com/acme/payments/...
com/acme/platform/...
com/acme/identity/...
~~~

Team Payments should only add content under `com.acme.payments`. The operator creates a selector using CSEL syntax matching Maven components/paths for their Nexus version, then creates a repository content selector privilege for the required `add`/`read` actions and assigns it to the Payments service identity's role.

Do not enter untested expressions and immediately grant production permissions. Use Content Selector preview/test in the UI, check both cases that must match and cases that must not match, and check the client's actual upload URLs and metadata files required by the format.

### 6.3. Selector Limitations

- Selectors do not replace authentication; clients still need credentials.
- Selectors do not grant permissions on their own if a role does not hold the selector-based privilege.
- Selectors cannot negate a repository-wide privilege already granted by another role.
- Some metadata/format operations require additional permissions or paths beyond the expected namespace.
- If a selector matches inaccurately or too broadly, effective scope can exceed intent.

**Mandatory tests:** the identity can operate on its team's namespace; it is denied when trying another namespace; no other role grants broad permissions that skew test results.

Sources: [Sonatype – Content Selectors](https://help.sonatype.com/en/content-selectors.html), [Privileges](https://help.sonatype.com/en/privileges.html).

## 7. Repository Groups and Anonymous Access Can Expand Scope

### 7.1. Group Read Allows Reading Members via the Group Endpoint

Nexus group repositories combine hosted/proxy members under one endpoint. When an identity has `read`/`browse` on a group, it can access member content **through the group URL**, even without permission to call member URLs directly. Group permissions do not automatically grant direct permissions on members.

Example:

~~~text
Group: maven-public
  - maven-central-proxy
  - company-internal-hosted

Identity:
  nx-repository-view-maven2-maven-public-read
~~~

The identity can download content from `company-internal-hosted` through the group. If the group is granted to all CI/teams while a member holds restricted packages, the group becomes an overly broad data boundary.

Separated design:

~~~text
maven-public
  - maven-central-proxy

maven-payments
  - maven-central-proxy
  - payments-internal-hosted

maven-identity
  - maven-central-proxy
  - identity-internal-hosted
~~~

Grant `read` only to the group appropriate for each team. Check nested groups/member order and anonymous permissions.

### 7.2. Anonymous User

Some instances enable anonymous access to allow downloading public packages. If the anonymous user is assigned a default role with `browse`/`read` across all repositories, all content in that scope can be read without credentials.

When anonymous access is needed:

1. Identify exact public repositories.
2. Create a dedicated anonymous role with `read`/`browse` only on those public repositories.
3. Remove the broad default anonymous role if policy requires restriction.
4. Test anonymous access via direct and group endpoints.
5. Verify private hosted repositories cannot be read without credentials.

Do not leave private repositories unprotected just because some public packages need unauthenticated restores.

Sources: [Sonatype – Access Control](https://help.sonatype.com/en/access-control.html), [Sonatype Support – Grant anonymous access to a specific repository](https://support.sonatype.com/hc/en-us/articles/360050779593-How-to-grant-anonymous-access-to-a-specific-repository).

## 8. How to Audit Effective Roles Before Granting to CI

A role named `read-only` does not prove an account is actually read-only. Inspect nested roles, group/realm mappings, and anonymous access.

### 8.1. Auditing Privileges in Order

1. Open Settings → Security → Users and locate the account/service identity.
2. Check directly assigned roles.
3. Open each role and inspect all privileges and nested roles.
4. Look for privileges containing wildcard characters, `nx-all`, `nx-admin`, or `repository-admin`.
5. Check roles granted through LDAP/IdP groups.
6. Check whether the account holds `nx-users-update`, `nx-roles-all`, `nx-privileges-all`, `nx-script-run`, or other admin permissions.
7. Check the anonymous user and default roles/groups.
8. Record effective permissions by repository/action in a review log.

### 8.2. Spotting Wildcard Indicators

Under Settings → Security → Privileges/Roles, review permission strings:

| Pattern to Inspect | Review Priority |
|---|---|
| nexus:* / nx-all | Instance-wide administration |
| nx-admin | Default administrator role |
| nexus:repository-view:*:*:* | All repository-view actions across many formats/repositories |
| nexus:repository-admin:*:*:* | Broad repository administration |
| nexus:users:update | Potential to edit roles and self-escalate |
| nexus:roles:* / nexus:privileges:* | Managing authorization mechanisms |
| nexus:script:*:run | Executing configured scripts |
| nexus:tasks:* | Managing/running tasks per privilege scope |

Not every `*` carries the same scope; wildcards in a content selector privilege may only apply actions on the selected selector/repository. Read the full permission string and privilege type rather than judging solely by display name.

### 8.3. Building a Permission Inventory

| Identity | Roles | Repository | Read | Browse | Add | Edit | Delete | Admin |
|---|---|---|---:|---:|---:|---:|---:|---:|
| ci-payments-build | ci-payments-read | maven-public | Yes | No | No | No | No | No |
| ci-payments-release | ci-payments-publish | payments-releases | Yes | No | Yes | No | No | No |
| scan-images | container-scan-read | docker-group | Yes | No | No | No | No | No |
| nexus-audit | metadata-browse | selected repos | No | Yes | No | No | No | No |

Populate based on actual effective permissions, not just role intent. If a permission is inherited from another group, record the grant source.

## 9. Workflow for Fixing 403 Without Granting Wildcards

### 9.1. Diagnosis

When CI returns 403:

1. Extract the HTTP method, request path, and repository ID from secret-scrubbed client logs.
2. Determine whether the operation is download, search/browse, upload, PUT edit, or delete.
3. Identify the format and endpoint: hosted, proxy, or group.
4. Verify which account/token the client actually sent.
5. Check direct roles, nested roles, LDAP/IdP mappings, and effective permissions.
6. Check deployment policy, repository state, content selectors, and routing.
7. Grant only the missing privilege; rerun positive and negative tests.

403 does not always mean a simple missing permission. Deployment policy can block redeploys; a repository may not support an operation; a content selector may not match; a proxy or reverse proxy may return different responses. Identify the cause before changing roles.

### 9.2. Distinguishing 401, 403, 404, and 405

| Code | Interpretation to Check | First Step |
|---|---|---|
| 401 | Missing, wrong, or unaccepted credentials | Authentication method, token, realm, URL |
| 403 | Identity recognized, but action denied or policy blocked | Roles, privileges, selectors, deployment policy |
| 404 | Wrong endpoint or resource missing/hidden | Repository path, format, package/version, group |
| 405 | HTTP method unsupported by endpoint | Client/protocol, upload API, method |

Do not automatically turn 401/403 into admin permissions. Record the failing request and test with a minimally scoped account in staging.

### 9.3. Fixing Roles with the Smallest Diff

Before:

~~~text
ci-payments-release
  nx-admin
~~~

After:

~~~text
ci-payments-release
  nx-repository-view-maven2-payments-releases-add
  nx-repository-view-maven2-payments-releases-read
~~~

Specific roles must match real formats/endpoints. When replacing, remove the broad permission from every role/group mapping assigned to the account; adding a narrow role does not make broad permissions disappear.

## 10. Positive and Negative Permission Testing

Testing denied permissions is as valuable as testing successful operations. If you only test that publishing works, you do not know whether the token can delete other repositories or overwrite another team's packages.

### 10.1. Suggested Test Matrix

| Test | Build Reader | Release Publisher | Expected |
|---|---|---|---|
| Download dependency from granted group | Allow | Allow if role has read | 200/restore succeeds |
| Download from ungranted private group | Deny | Deny | 401/403 per config |
| Publish to assigned release hosted | Deny | Allow | 403 / publish succeeds |
| Publish to another team's hosted | Deny | Deny | 403 |
| Delete artifact | Deny | Deny | 403 |
| Modify repository configuration | Deny | Deny | 403 |
| Create user/role or edit roles | Deny | Deny | 403 |
| Invoke admin scripts | Deny | Deny | 403 |

Whether the response is 401 or 403 can vary by authentication realm, anonymous configuration, and how endpoints hide resources. What matters is that unauthorized operations genuinely fail and leave repository state unchanged.

### 10.2. Testing via API/Clients

Prefer official clients for testing:

- Maven/Gradle: resolve dependencies and deploy a test package.
- npm: `npm ci` and `npm publish` to a lab hosted repo.
- NuGet: `dotnet restore` and `dotnet nuget push`.
- Docker: pull base image and push lab image.
- Raw: GET/PUT on granted paths.

For each account, add a request targeting a different repository to prove scope boundaries. Do not use production deletes for negative testing; use staging/test repositories or non-mutating permission checks.

### 10.3. Inspecting Effective Roles via REST API

The Nexus Security Management API provides endpoints to read users, roles, privileges, and relationships. Depending on version, APIs may paginate or require security management permissions.

Example read-only endpoints to look up in your instance's API Reference:

~~~http
GET /service/rest/v1/security/users
GET /service/rest/v1/security/roles
GET /service/rest/v1/security/privileges
~~~

Do not assume returned role lists fully resolve all nested/external group permissions without checking response schemas and identity provider mappings. Combine API, UI, and test requests to verify effective permissions.

Sources: [Sonatype – Security Management API](https://help.sonatype.com/en/security-management-api.html), [API Reference](https://help.sonatype.com/en/api-reference.html).

## 11. Safe Pipeline Example

### 11.1. Separating Read and Publish Secrets

Illustrative GitHub Actions workflow:

~~~yaml
name: build-and-release

on:
  pull_request:
  push:
    tags: ["v*"]

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - name: Restore and test
        env:
          NEXUS_READ_TOKEN: ${{ secrets.NEXUS_READ_TOKEN }}
        run: |
          ./ci/configure-nexus-reader.sh
          ./mvnw -B verify

  release:
    if: startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest
    environment: production-release
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - name: Publish release
        env:
          NEXUS_RELEASE_TOKEN: ${{ secrets.NEXUS_RELEASE_TOKEN }}
        run: |
          ./ci/configure-nexus-publisher.sh
          ./mvnw -B deploy
~~~

The workflow illustrates the boundary: the `build` job receives a reader token, while the `release` job receives a publisher token and runs inside a protected environment. Configuration scripts must generate temporary `settings.xml` files from the secret store without printing credentials and clean up files afterward. Configure branch/tag protection, environment reviewers, and workflow edit controls appropriately; a tag condition alone is insufficient to protect production secrets.

### 11.2. Corresponding Nexus Permissions

| Secret | Role | Repository Scope |
|---|---|---|
| NEXUS_READ_TOKEN | ci-payments-maven-read | maven-public |
| NEXUS_RELEASE_TOKEN | ci-payments-release-publish | payments-releases |

A release job may also need `read` on a group if it must resolve dependencies. If so, add only the exact `read` privilege on the group; never grant wildcards or `nx-admin`.

### 11.3. Cleaning Up Runtime Credentials

- Use temporary files with owner-only read permissions.
- Never run `set -x` or print `settings.xml`.
- Avoid passing passwords on the command line if process lists/logs are observable.
- Clean up in `trap`/`finally` and delete credential helpers/configs after the job.
- Use ephemeral runners for jobs with publish permissions.
- Control permissions to edit CI workflows and scripts.

## 12. Reviewing and Removing Excess Permissions

### 12.1. Periodic Reviews

Periodically or after team/CI changes:

1. List service identities and owners.
2. Collect all direct and inherited roles.
3. Look for `nx-admin`, `nx-all`, wildcard repository view/admin, and user/role management privileges.
4. Cross-check against active pipelines/jobs.
5. Check Last Used/audit/request logs if available.
6. Remove unused roles/tokens after confirming with owners.
7. Rerun positive/negative tests after changes.

Do not revoke a token simply because no requests appear over a short window if the workload runs monthly/quarterly. Contact the owner or check schedulers before revoking.

### 12.2. Workflow for Removing Broad Permissions

1. Identify the grant source of broad permissions (direct role, nested role, external group, default role).
2. Create narrow roles with the required repository/action privileges.
3. Assign the narrow roles to the identity.
4. Test the workflow in staging/canary.
5. Remove wildcard/admin permissions from all inheritance paths.
6. Rerun negative tests to confirm no excess permissions remain.
7. Record the change record and approver.

This order minimizes downtime while ensuring no broad-permission state persists after cutover. Use a change window if removing permissions affects active releases.

## 13. Lab: Fixing a CI Account Currently Holding nx-admin

### Scenario

A Maven pipeline has service identity `ci-orders-release`. Currently the account is assigned `nx-admin` because it previously hit a 403 error when deploying packages. New requirement: only resolve from `maven-public` and publish artifacts to `orders-releases`.

### Step 1 — Record Current Permissions

Inspect the user, direct roles, nested roles, and external groups. Record every broad privilege, especially `nx-admin`/`nx-all` and `repository-admin` wildcards.

### Step 2 — Create Narrow Roles

~~~text
Role: ci-orders-read
  nx-repository-view-maven2-maven-public-read

Role: ci-orders-publish
  nx-repository-view-maven2-orders-releases-add
  nx-repository-view-maven2-orders-releases-read
~~~

Repository and privilege names must match the instance. If the client needs additional metadata/actions, verify each request before adding them.

### Step 3 — Assign Roles and Run Canary Tests

Temporarily assign the narrow roles and verify a canary pipeline can resolve and deploy a test package version. Check Browse/components/assets and re-download the artifact.

### Step 4 — Remove nx-admin

Remove `nx-admin` from the account and any groups/nested roles granting equivalent permissions. Check whether the user holds `nx-users-update` or `nx-roles-all` from another source.

### Step 5 — Negative Tests

Test using a lab account or staging environment:

- Publish to `other-team-releases`: must be denied.
- Delete artifact: must be denied.
- Modify repository config: must be denied.
- Edit user roles: must be denied.

### Step 6 — Record Results

| Field | Before | After |
|---|---|---|
| Role | nx-admin | ci-orders-read, ci-orders-publish |
| Read scope | Whole instance | maven-public |
| Publish scope | Whole instance | orders-releases |
| Delete/admin | Potentially yes | No |
| Owner | Team Orders | Team Orders |
| Test | Pipeline had broad permissions | Positive/negative tests pass |

Do not close the change merely because the build turns green; prove that out-of-scope permissions are denied.

## 14. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| CI 403 when downloading dependencies | Missing read on group/member, wrong role, or URL | Check endpoint, format, and read privilege |
| CI 403 when publishing | Missing add on hosted, hitting group URL by mistake, or policy forbids redeploy | Check hosted target, add privilege, version/deployment policy |
| Read-only role yet can still push | Another role/group grants add or wildcard | Audit effective roles and nested/external groups |
| Read role removed yet still downloads | Another privilege or anonymous access still grants read | Check all grant paths and anonymous role |
| Can browse yet download 403 | Has only browse, missing read | Add read only if workload genuinely needs downloads |
| Search 403 despite having browse | Missing `nx-search-read` or different version behavior | Check Nexus version and search privileges |
| User can self-escalate permissions | Holds `nx-users-update`/users admin permission | Revoke privilege, audit logs and role changes |
| CI has repository admin yet cannot publish | Still missing `repository-view` `add` or wrong endpoint/action | Distinguish `repository-admin` from `repository-view` |
| Group reads private member | Private repository placed inside a group the identity reads | Split groups or narrow members/access |
| Anonymous downloads private packages | Anonymous role has broad read or group contains private member | Restrict anonymous role and groups |
| Selector blocks upload | Expression fails to match path/metadata, privilege missing action | Preview selector and inspect client request path |
| Removing wildcard breaks pipeline | Pipeline relied on previous excess permissions | Capture request, add specific privilege, retest |

## 15. Checklist Before Approving CI Permissions

### Identity and Roles

- [ ] Account has a clear owner/team and purpose.
- [ ] Build reader and release publisher are separated where possible.
- [ ] No `nx-admin`, `nx-all`, or repository-wide wildcards assigned.
- [ ] No unnecessary `users-update`, `roles-all`, `privileges-all`, or `script-run`.
- [ ] Nested roles and external group mappings checked.

### Repository and Namespace

- [ ] Read only on required groups/repositories.
- [ ] Add only on target hosted repositories requiring publish.
- [ ] Edit/delete granted only for concrete use cases.
- [ ] Groups do not expose private members.
- [ ] Anonymous role reads only approved public repositories.
- [ ] Content selectors tested for match and non-match if used.

### Testing and Auditing

- [ ] Positive tests: restore/download/publish within granted scope succeed.
- [ ] Negative tests: out-of-scope read/publish/delete/admin are denied.
- [ ] Effective permissions are not judged by role name alone.
- [ ] Changes have owner, reviewer, and change record.
- [ ] Schedule exists to review roles/tokens and remove excess permissions.
- [ ] Pipelines do not log secrets or credential files.

## 16. Self-Check Questions

**Question 1.** A user has a read-only role and a wildcard add/delete role. Does the read-only role restrict the wildcard role?

*Hint:* No. Nexus permissions are additive; broad privileges must be removed from all assignment paths.

**Question 2.** Why does CI publishing a package not require `repository-admin` privileges?

*Hint:* Publishing adds artifacts to repository content, typically needing `repository-view` `add`. `Repository-admin` modifies repository configuration.

**Question 3.** Why is `nx-users-update` considered a sensitive permission equivalent to admin?

*Hint:* Holders of this permission can modify roles of other users, including themselves, and grant themselves `nx-admin` via the API.

**Question 4.** A build reader has `browse` without `read`. What is allowed and what is blocked?

*Hint:* Can view/browse metadata per privilege, but cannot download artifacts.

**Question 5.** A user has no direct `read` on a hosted repository, yet has `read` on a group containing that hosted repository. Can the user download hosted packages through the group?

*Hint:* Yes, because group privileges allow accessing member content through the group endpoint; direct member access remains a separate scope.

**Question 6.** When CI receives 403, why shouldn't `nx-admin` be assigned immediately?

*Hint:* 403 may stem from endpoint, method, content selector, deployment policy, or a single missing action; identify the request and grant narrow permissions.

### Final Takeaways

Avoid wildcards and administrative privileges for CI by **designing permissions from actual workloads and requests**. Use `repository-view` `read` for readers, `add` on the exact hosted repository for publishers, `browse`/`search` when only metadata is needed, and content selectors when namespaces must be restricted. Check inherited roles, groups, anonymous access, and identity management privileges. Because Nexus permissions are additive, the only way to remove broad permissions is to remove them from every grant source; then prove it with both positive and negative tests.

## 17. References

1. [Sonatype – Access Control](https://help.sonatype.com/en/access-control.html): RBAC, least privilege, access reviews, and additive permissions.
2. [Sonatype – Privileges](https://help.sonatype.com/en/privileges.html): actions, wildcards, repository view/admin, browse/read, and default privileges.
3. [Sonatype – Roles](https://help.sonatype.com/en/roles.html): creating roles, assigning privileges, and nested roles.
4. [Sonatype – Content Selectors](https://help.sonatype.com/en/content-selectors.html): scoping permissions by path/namespace.
5. [Sonatype – Repository Types](https://help.sonatype.com/en/repository-types.html): permissions through groups and repository members.
6. [Sonatype – Users](https://help.sonatype.com/en/users.html): users, security realms, and anonymous identity.
7. [Sonatype – Security Management API](https://help.sonatype.com/en/security-management-api.html): managing users, roles, privileges, and content selectors.
8. [Sonatype – API Reference](https://help.sonatype.com/en/api-reference.html): REST endpoints for security management.
9. [Sonatype Support – Grant anonymous access to a specific repository](https://support.sonatype.com/hc/en-us/articles/360050779593-How-to-grant-anonymous-access-to-a-specific-repository): narrowing anonymous read/browse per repository.
