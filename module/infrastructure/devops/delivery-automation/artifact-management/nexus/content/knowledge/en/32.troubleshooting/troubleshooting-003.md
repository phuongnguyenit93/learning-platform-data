# Diagnosing Missing Add, Edit, or Path-Based Permissions

When a user or pipeline cannot publish artifacts to Sonatype Nexus Repository, the cause often lies in repository action permissions, namespace/path permissions, roles assigned to the account, or the endpoint the client is calling. A `403 Forbidden` error can appear even when the account logs in successfully; conversely, a user may see an artifact in the UI yet still fail to download or upload it because `browse`, `read`, `add`, and `edit` are distinct permissions.

This article guides you through analyzing effective permissions along the chain **user/group → role → privilege → repository or content selector**, distinguishing repository admin permissions from artifact operation permissions, and stepping through Maven, npm, and Docker scenarios. The goal is to grant exact least-privilege permissions so build teams can publish artifacts within their own namespace without opening write access to the entire repository.

## 1. Understand the Nexus Authorization Model

Nexus Repository uses Role-Based Access Control (RBAC). A user can receive roles directly or via groups; a role bundles one or more privileges and may contain other roles. A privilege defines permitted actions along with the resource scope.

```mermaid
flowchart TD
    U[User or service account] -->|assigned directly| R[Role]
    G[Group from LDAP/IdP or local] -->|assigned| R
    R --> P1[Repository View privilege]
    R --> P2[Repository Content Selector privilege]
    R --> P3[Application / Repository Admin privilege]
    P1 --> REPO[Repository or format]
    P2 --> SEL[Content Selector + repository]
    SEL --> PATH[Selected path / namespace]
    P3 --> CFG[Configuration and admin features]
```

To accept a request, Nexus resolves the request identity, finds applicable roles/privileges, and checks the action against the requested resource. You must inspect all roles of the user, including inherited roles and default roles; looking at a single role named `developer` or `publisher` is not enough to know effective permissions.

Common identity sources:

- **Local user:** an account managed inside Nexus.
- **External realm:** LDAP, SAML, or another configured external auth mechanism. Users can be mapped from external groups to Nexus roles.
- **Anonymous user:** the identity applied to unauthenticated requests when anonymous access is enabled. Wrong or expired credentials must still be diagnosed as authentication errors.
- **Service account:** an account dedicated to pipelines or automation, which should have its own role and receive only the permissions needed for the target repository.

If browser login works yet the pipeline fails, verify that both sides use the same hostname, realm, account, and credentials. Docker clients also perform a bearer token step via the Docker Bearer Token Realm; successful UI login does not prove Docker token flows are configured properly.

## 2. Distinguish Commonly Confused Actions

| Action | Meaning in Repository Permissions | When Needed |
|---|---|---|
| `browse` | View listings/content in the UI or search results; does not grant file download permission | Users need to browse the repository without downloading artifacts |
| `read` | Read or download repository content; by itself does not grant UI browse listing | Maven/npm/Docker clients need to resolve or pull artifacts |
| `add` | Add new content to a repository | Pipelines publish new artifacts or packages |
| `edit` | Modify existing content; for `repository-view`, allows modifying content via HTTP PUT | Clients update/overwrite assets or push flows require PUT |
| `delete` | Delete repository content | Grant only to teams responsible for deleting artifacts |
| `create` / `update` | Create or update Repository Manager objects/configuration, typically application privileges | Administering users, roles, repositories, or corresponding UI features |

Two permission pairs to distinguish:

- Has `browse` but lacks `read`: the user sees the component name or tag in the UI/search, yet downloading the artifact is denied.
- Has `read` but lacks `browse`: clients that know the URL can download artifacts, while the Browse UI or search does not list contents as expected. For Search UI, `nx-search-read` is also required.

Similarly, `add` and `edit` are not synonymous. Creating a new asset may require `add`; overwriting/updating an asset may require `edit`. Some clients or formats send multiple HTTP methods within a single workflow. Record the actual method and path from logs/client debug output to identify the missing action. For example, Docker push per Sonatype guidance requires `add,edit` on the appropriate content selector; do not generalize that combination to every format without testing.

`create` is also not an upload permission. It typically creates an object in Nexus configuration and does not automatically grant visibility or write access to the newly created repository's contents.

## 3. Choose the Right Privilege Type

### Repository View: Permissions on Repository Content

Repository View privileges grant broad permissions over the content of a repository or format. The permission string looks like:

```text
nexus:repository-view:{format}:{repository}:{actions}
```

For example, a build team's role might be granted `add` and `edit` on the Maven hosted repository `maven-releases`:

```text
nexus:repository-view:maven2:maven-releases:add,edit
```

Built-in privileges typically have IDs like `nx-repository-view-<format>-<repository>-<action>`, such as `nx-repository-view-maven2-maven-releases-add`. Choose the privilege matching the exact format and existing repository name.

### Repository Admin: Permissions to Administer Repository Configuration

Repository Admin privileges control repository configuration management, such as viewing, editing, or deleting repository settings. Permission format:

```text
nexus:repository-admin:{format}:{repository}:{actions}
```

For example, `nx-repository-admin-maven2-maven-releases-edit` allows editing that repository's configuration within that privilege's scope. It does not substitute for `repository-view` permissions to upload artifacts. If a user can open the repository settings page yet `mvn deploy` is still rejected, check content permissions instead of adding more admin privileges.

### Repository Content Selector: Permissions by Path or Namespace

When multiple teams share a single hosted repository, granting repository-wide `add/edit` would let one team write into another team's namespace. Content Selectors define a subset of content by path/namespace, which you attach to a privilege and assign to a role.

Permission format:

```text
nexus:repository-content-selector:{selector}:{format}:{repository}:{actions}
```

Example: the Payments team is allowed to write to the Maven namespace `/com/acme/payments/` in `maven-releases`. Create a selector with the expression:

```text
format == "maven2" and path =^ "/com/acme/payments/"
```

Then create a Repository Content Selector privilege binding this selector with format `maven2`, repository `maven-releases`, and actions `add,edit`. Attach the privilege to the `payments-publisher` role, and assign that role to the Payments user or group.

The path in a selector is the repository content path and must start with `/`. For Maven, the groupId maps to directories in the path; for example, `com.acme.payments` corresponds to the prefix `/com/acme/payments/`. Do not guess paths from project names: open Browse or use the selector Preview to compare against actual assets.

## 4. Key Principles When Using Content Selectors

1. **Create the selector before the privilege.** Go to Settings → Content Selectors, create a selector with a name and CSEL expression. Select a repository to Preview, inspect matched results, then Save.
2. **Create the right privilege type.** Go to Settings → Security → Privileges, choose Create Privilege → Repository Content Selector. Pick the selector, repository/format, and required actions.
3. **Attach the privilege to a role.** Open Settings → Roles, add the privilege to the appropriate role, and Save. Then verify the role is assigned to the right user/group.
4. **Check existing permissions too.** Content Selectors only add permissions for the matched path; they never revoke permissions already granted by another privilege or selector.
5. **Keep expressions simple.** For HA/PostgreSQL deployments, prefer `==`, `=^`, `and`, `or`, and parentheses. Avoid regex `=~` whenever possible because query cost can be high; if unavoidable, benchmark against real data.

Example selector for another Maven team:

```text
format == "maven2" and path =^ "/com/acme/platform/"
```

The selector above only describes matching content; final access also depends on the repository and actions selected in the privilege. If the privilege targets the wrong repository, or the actual path differs in casing, slashes, or namespace, the request will still be denied.

Sonatype recommends using Content Selectors primarily to grant write permissions by namespace. If you need to restrict read access to private data, the preferred approach is usually placing that data in a dedicated hosted repository and restricting permissions on that repository. Content Selectors are not a deny mechanism: a broad privilege in another role can still grant read/write access outside the intended path.

### Note on Group Repositories

A group repository exposes a unified endpoint across its members. Permissions on a group can allow users to access member content through the group endpoint even if they do not have permission to call a member's direct endpoint. Conversely, permissions on a group do not automatically grant direct access to individual member repositories. When checking permissions, explicitly note whether the client is calling the group URL or a hosted/proxy member URL.

Content Selectors attached to a group also require careful inspection: permissions on a group can expose content from members differently than permissions attached directly to each member. Do not treat a selector on a group as the sole security boundary for a private repository.

## 5. Step-by-Step Diagnostic Workflow

### Step 1: Capture the Failing Request

Collect the following from the client or pipeline:

- Error timestamp and Nexus hostname/port.
- Username or service account (do not put passwords/tokens in tickets).
- HTTP method, full URL, target repository, and artifact path.
- HTTP status, sanitized response body, and request/correlation ID if available.
- Client type and version: Maven, npm, Docker/Podman, curl, or REST API.

Do not start by adding `nx-all`. You need to know which exact request failed before changing roles.

### Step 2: Separate Authentication from Authorization

- `401 Unauthorized` typically means the request was not validly authenticated or credentials were not sent/accepted.
- `403 Forbidden` typically means the user was recognized but lacks a privilege for that action/resource.
- `404 Not Found` may indicate a non-existent URL, repository, context path, or asset; some clients/proxies may also mask error details. Do not assume it is definitely a permission error.

Specific HTTP codes can vary by version, endpoint, reverse proxy, and client. For REST APIs in recent Nexus versions, Sonatype documents distinguishing 401 for unauthenticated requests and 403 for authenticated users lacking permission. Correlate both the response body and server logs.

If you suspect wrong credentials, try logging in with the same account through an authorized flow, check token expiration, username, realm, and CI secret configuration. Never use an admin password for a "quick test" in a pipeline.

### Step 3: Verify the Right Repository and Operation

Inspect the URL used by the client:

- Dependency downloads typically point to a group or proxy repository.
- Maven/npm/Docker publishes must point to a hosted repository configured to allow writes.
- Group repositories are not universal publish endpoints across all formats. If a pipeline publishes to a group/proxy, check endpoint configuration before changing permissions.
- Confirm the repository is Online, has the right format, name, and port/context path.

Then match the method to the action: downloads need `read`; listing needs `browse`; uploading new content needs `add`; updating existing content may need `edit`. For Docker push, check both `add` and `edit` per format guidance.

### Step 4: Compute Effective User Permissions

In the Security UI:

1. Open Users and confirm the exact account used in the request. If using LDAP/SSO, check realm and group mapping.
2. Open Roles and review directly assigned roles, group-mapped roles, nested roles, and Default Role.
3. Open each role to inspect its privileges; look for repository view, content selector, and application/admin privileges.
4. Check Anonymous Access in case the request sends no credentials or the client accidentally uses anonymous access.
5. Look for broad privileges such as `nx-all`, wildcard repository view, or admin roles. Role permissions are additive; a narrow role cannot override a broad permission from another role.

Default Role applies to authenticated users; Anonymous Role applies to unauthenticated requests when anonymous access is enabled. Thus, a privilege accidentally placed in Default Role can affect every logged-in user, while permissions in Anonymous Role can expose content to unauthenticated callers.

### Step 5: Check Content Selectors and Paths

If permissions are path-scoped, verify sequentially:

1. Does the selector exist with the exact expected name?
2. Are the CSEL syntax, format, and leading `/` on the path correct?
3. Does selector Preview on the exact repository show the failing asset? Preview limits result count to reduce load, so filter by specific name/path when needed.
4. Does the privilege reference the right selector, format, repository, and actions?
5. Is the privilege attached to an active role held by the user?
6. Are any broad privileges in other roles widening access, or are other selectors being added?

If Preview does not return the asset to be written, fix the expression based on the actual path. If Preview shows the asset yet upload is still rejected, focus on `add`/`edit` actions, target repository, and role assignment.

### Step 6: Retest with the Real Account and Endpoint

After updating roles, privileges, or selectors:

- Log out/back into the UI or refresh client credentials/tokens to rule out stale sessions.
- Rerun the exact failing command or pipeline against the same endpoint and path.
- Test a fresh upload into the permitted namespace.
- Test updating a test asset if `edit` is required.
- Test uploading into an out-of-scope namespace with a test account; this must be rejected.
- Verify download/browse per team requirements, ensuring `read` or `browse` was not inadvertently widened.

Starting with Nexus Repository 3.89.0, the permissions cache is enabled by default and clears automatically when security-related changes such as roles or authorization occur. If behavior has not updated, check your version and confirm changes were saved/synced from the IdP before considering other operational measures; do not tweak cache settings as a first reflex.

## 6. Examples by Artifact Format

### Maven: Upload Denied for One groupId

Suppose a pipeline publishes `com.acme.payments:ledger-service:1.4.0` to the hosted repository `maven-releases`.

1. Verify `distributionManagement` or Maven deploy config points to the hosted `maven-releases` URL, not the `maven-public` group.
2. Confirm the user/service account holds the `payments-publisher` role.
3. Confirm the role has a Repository Content Selector privilege binding the `/com/acme/payments/` selector with `add,edit` on `maven2` and `maven-releases`.
4. Use Browse or selector Preview to verify the actual asset path lies under `/com/acme/payments/`.
5. Test deploying a new test version. If only overwriting an existing version is denied, check `edit` and the hosted repository's redeploy policy; valid permissions do not override a repository policy that disables redeploy.

### npm: Scoped Package Does Not Match Path

For packages like `@acme/ui-kit`, URLs/paths can be represented differently across client, registry, and stored Nexus assets. Do not take the package name string and guess a CSEL expression. Enable client logging at an appropriate level, inspect the actual HTTP request, and use selector Preview to compare against assets. Confirm `.npmrc` publishes to the intended hosted registry; package downloads may traverse a group registry and require `read` on that endpoint.

### Docker: Push Denied Despite Successful `docker login`

Docker Registry uses specialized API paths. For team-based content selectors, Sonatype documentation illustrates prefixes like `/v2/team/`, for example:

```text
path =^ "/v2/team/"
```

To push under this path, the privilege may require `add,edit` actions; pull requires `read`, and UI Browse/Search may also require `browse` along with `nx-search-read`. Confirm the Docker Bearer Token Realm is in Active Realms. `docker login` must use the registry hostname and port (or subdomain connector); do not include a `/repository-name` context path in the registry URL. Docker clients also cache credentials in `~/.docker/config.json`, so verify it is using the right registry/account.

Note that Docker selectors have specific path rules; a selector that works for `docker pull` does not necessarily work for `docker push`. Consult Sonatype's Docker selector documentation and test in a staging repository.

## 7. Symptom and Check Matrix

| Symptom | Common Causes | First Check |
|---|---|---|
| UI shows component but file download is denied | Has `browse`, lacks `read` | Does the Repository View or Content Selector privilege include `read` on the right repository? |
| Client can download URL but Browse UI is empty | Has `read`, lacks `browse`; lacks `nx-search-read` for Search UI | Add appropriate browse/search permissions if users need listing access |
| Uploading a new artifact returns 403 | Missing `add`, role unassigned, or wrong target repository | Verify method/path, hosted repository, and `add` action |
| Only overwriting an existing artifact is rejected | Missing `edit` or hosted repository disables redeploy | Check `edit` and repository Deployment Policy |
| Can write namespace A but cannot write namespace B | Selector only permits A or path B does not match | Use Preview and compare against actual paths |
| Selector Preview returns results yet user is still denied | Privilege not attached to role/user; wrong repo/action; request hits another endpoint | Check the chain selector → privilege → role → user and client URL |
| Narrowly scoped user can still write everywhere | Another role grants broad `add/edit` or wildcard | Audit all roles, nested roles, Default Role, and group mappings |
| Has `repository-admin-edit` yet artifact publish fails | Confused repository config edit permission with content write permission | Grant appropriate Repository View or Content Selector privilege |
| Docker login succeeds yet push returns 403 | Missing `add/edit`, selector does not match `/v2/...`, wrong repo, or bearer realm | Check realm, registry endpoint, and path selector |
| Maven/npm resolves fine yet deploy fails | Read endpoint and deploy endpoint differ; deploy points to group/proxy | Verify hosted URL and write role on the hosted repository |

## 8. Minimal Role Template for Release Teams

Example where an organization shares one hosted Maven repository across multiple teams, each restricted to writing only its own namespace:

| Component | Payments | Platform |
|---|---|---|
| User/group | `grp-payments-build` | `grp-platform-build` |
| Role | `payments-publisher` | `platform-publisher` |
| Content Selector | `/com/acme/payments/` | `/com/acme/platform/` |
| Repository | `maven-releases` | `maven-releases` |
| Actions | `add,edit` | `add,edit` |
| Read access | Granted separately per artifact resolution needs | Granted separately per artifact resolution needs |
| Delete/admin access | Not granted unless the team owns those duties | Not granted unless the team owns those duties |

This model lets teams publish within their assigned namespaces. Before applying it, audit default and broad roles to ensure they do not accidentally grant repository-wide write access. If your organization also needs read isolation, consider separate hosted repositories per security tier.

## 9. Workarounds That Introduce New Risks

- **Assigning `nx-all` or an admin role to test:** may make the error disappear while masking the root cause and granting excessive permissions. Use a scoped test role in staging to identify the missing action.
- **Treating `edit` as a substitute for `add`:** creating new content and updating existing content are separate actions; check both HTTP method and action.
- **Using a Content Selector to deny a broadly granted permission:** selectors never revoke other privileges. You must remove broad permissions from the relevant roles.
- **Granting write permissions on a group endpoint:** can open unintended access across member contents. Publish to a dedicated hosted repository and grant permissions on that endpoint only.
- **Using complex regex for every namespace:** can incur high evaluation cost, especially on PostgreSQL/HA. Prefer prefix selectors `=^` when appropriate.
- **Sharing admin accounts in CI/CD:** hinders auditing and increases blast radius if credentials leak. Create dedicated service accounts, manage secrets centrally, and rotate tokens per policy.
- **Exposing tokens or passwords in logs:** redact credentials before attaching logs to tickets or sharing with other teams.

## 10. Post-Fix Verification Checklist

- [ ] Identified the exact user/service account and authentication source.
- [ ] Identified the exact repository, format, URL, HTTP method, and asset path.
- [ ] Distinguished browse/read/add/edit/delete permissions from config create/update permissions.
- [ ] Checked all direct roles, nested roles, groups, and Default/Anonymous Roles.
- [ ] Confirmed whether the privilege is Repository View, Repository Admin, or Repository Content Selector as needed.
- [ ] Previewed the selector on the live repository and confirmed it matches only the permitted namespace.
- [ ] Verified the privilege is attached to the role and the role is assigned to the user/group.
- [ ] Tested new upload, test asset update, download, and an out-of-scope path operation.
- [ ] Confirmed no unnecessary `delete`, wildcard, or admin permissions were granted.
- [ ] Recorded approver, role/privilege changes, test results, and verification timestamp.

## References

- [Sonatype: Access Control](https://help.sonatype.com/en/access-control.html) — RBAC model, default roles, anonymous role, and least privilege principles.
- [Sonatype: Privileges](https://help.sonatype.com/en/privileges.html) — `browse/read/add/edit` actions, Repository View, Repository Admin, and Repository Content Selector.
- [Sonatype: Content Selectors](https://help.sonatype.com/en/content-selectors.html) — CSEL, preview, path selectors, limitations, and best practices.
- [Sonatype: Roles](https://help.sonatype.com/en/roles.html) — creating roles, attaching privileges, and nested roles.
- [Sonatype: Repository Management](https://help.sonatype.com/en/repository-management.html) — distinguishing repository-admin and repository configuration.
- [Sonatype: Content Selectors and Docker](https://help.sonatype.com/en/content-selectors-and-docker.html) — path selectors for Docker pull/push and corresponding actions.
- [Sonatype: Docker Authentication](https://help.sonatype.com/en/docker-authentication.html) — Docker Bearer Token Realm and Docker client login.
- [Sonatype: Realms](https://help.sonatype.com/en/realms.html) — authentication sources and realm ordering.
- [Sonatype: Nexus Repository 3.91.0 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-91-0-release-notes.html) — 401/403 response changes for REST API endpoints.
