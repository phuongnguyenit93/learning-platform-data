# Restricting Permissions by Repository and Format

> **Chapter:** Authorization  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learning to operate Sonatype Nexus Repository to manage, distribute, and control artifacts in the build/release pipeline; including hosted/proxy/group repositories, Maven, npm, Docker registry, access control, retention, CI/CD, backup, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:
1. Explain how Nexus combines identities, roles, and privileges to decide whether a request is allowed.
2. Restrict permissions by repository, format, and action instead of granting broad instance-wide permissions.
3. Design distinct permission matrices for hosted, proxy, and group repositories.
4. Distinguish dependency read permissions from publishing, editing/deleting assets, and repository administration.
5. Build roles for developers, CI consumers, CI publishers, operators, and administrators.
6. Verify effective permissions using positive/negative tests and diagnose 401/403/404 errors.

## 1. Authorization Happens After Authentication

Nexus authenticates a request to identify the user, then checks whether that user has sufficient permissions for the requested repository and action.

| Component | Role | Example |
| --- | --- | --- |
| User / identity | Identity performing the request | `developer-a`, `ci-release-bot` |
| Group | Collection of users for shared role assignment | `platform-developers` |
| Role | Collection of privileges or other roles | `repo-reader`, `npm-publisher` |
| Privilege | Specific permission on a resource/action | Read one repository, add artifact |
| Repository | Scope of accessible artifacts | `maven-releases`, `npm-group` |
| Action | What the client wants to do | Browse, read, add, edit, delete |

A valid token only proves the request passed authentication. A token does not inherently carry read or write permissions. Conversely, a role with matching privileges does nothing if the request fails to authenticate.

~~~mermaid
flowchart TD
    A["Request + credential"] --> B["Authentication"]
    B --> C{"Valid identity?"}
    C -->|No| D["401 / auth challenge"]
    C -->|Yes| E["Resolve user, group, roles"]
    E --> F["Match privilege with repository and action"]
    F --> G{"Sufficient permissions?"}
    G -->|No| H["403 / access denied"]
    G -->|Yes| I["Execute request"]
~~~

Actual status codes depend on the endpoint, anonymous access, client, reverse proxy, and server handling. When investigating, examine the identity Nexus resolved, the applied privileges, and the request path—do not rely on a single status code alone.

## 2. Principles of Permission Scoping

**Least privilege:** users only get the permissions needed for their task. Consumers installing dependencies do not need publish permissions; publishers do not need to administer blob stores or security realms.

**Repository scope:** restrict privileges to the exact repository or group of repositories needed. Avoid granting permissions across all repositories if a task only involves one hosted repository.

**Format/action scope:** a single format supports multiple operations. A user may need browse/read without add/edit/delete; Docker pull and push also have very different impacts.

**Separation of duties:** separate consumers, publishers, operators, and administrators. Do not reuse human credentials in CI.

**Effective verification:** the UI, REST API, and package clients may hit different endpoints. Test actual operations rather than looking only at role names.

## 3. Hosted, Proxy, and Group Need Different Permission Matrices

| Repository type | Role | Typical Consumer | Write Permission |
| --- | --- | --- | --- |
| Hosted | Stores organization-published artifacts | Read/browse as needed | Assigned publishers; admins per task |
| Proxy | Caches from remote upstreams | Read/browse | Cache usually managed by Nexus |
| Group | Aggregated endpoint for client reads | Read/browse | Usually not used as publish target |

Example topology:

~~~text
maven-public (group)
  ├── maven-releases (hosted)
  └── maven-central (proxy)

npm-all (group)
  ├── npm-internal (hosted)
  └── npmjs-proxy (proxy)
~~~

Developers can read through the group, while release pipelines only have publish permissions to their assigned hosted repository. Do not assume groups always inherit simple permissions across all members. Check both the group endpoint and individual hosted/proxy members if consumers have direct access.

## 4. Distinguishing browse, read, add, edit, and delete

Privilege names and action groupings depend on Nexus version, repository format, and API type.

| Conceptual Action/Privilege | Capability | Impact Level |
| --- | --- | --- |
| Browse | View/search assets or components via supported UI/API | Can expose artifact names and structure |
| Read | Download metadata or content | Allows retrieving artifacts |
| Add / upload | Add components/assets or publish packages | Modifies repository content |
| Edit | Modify metadata or supported content | Can affect existing artifacts |
| Delete | Delete components/assets | Can break builds/rollbacks |
| Repository administration | Create/modify repositories, connectors, members | Impacts many consumers |
| Security administration | Manage users, roles, realms, privileges | Impacts entire access control |

Not every format maps 1-to-1 to the actions above. Docker push may send multiple requests for upload sessions, blobs, and manifests; Maven/NuGet/npm publishing also have their own protocols. Do not assume a single privilege named `add` suffices for every client without testing.

### 4.1. Browse and Read Are Not Always Equivalent

A user may need to download packages without needing permission to browse the entire repository in the UI/API; browse can expose package names, versions, or path structures. Grant only the privileges the client needs and verify both search and download.

## 5. Designing Roles by Job Function

Avoid creating a large shared role for all developers and pipelines.

| Example Role | Purpose | Typical Permissions | Should Not Have |
| --- | --- | --- | --- |
| `repo-consumer` | Install dependencies | Browse/read required groups | Add/edit/delete |
| `team-release-reader` | Read team releases | Browse/read hosted releases | Publish/admin |
| `maven-publisher` | Publish Maven packages | Add/publish assigned Maven hosted | Delete, repository admin |
| `npm-publisher` | Publish npm packages | Add/publish assigned npm hosted | Security admin |
| `docker-publisher` | Push container images | Docker push permissions on assigned hosted | Delete whole repository |
| `raw-uploader` | Upload bundles to Raw hosted | Add/upload assigned repository/path | Repo-wide browse/read if unneeded |
| `repository-operator` | Operate repositories | Repository configuration per task | User/security administration if unneeded |
| `nexus-security-admin` | Administer security | User, role, realm, privilege administration | Routine CI usage |

Role names are chosen by the organization, not default built-in roles. When creating roles, pick actual privileges from the instance. Split roles by team/product when ownership differs.

### 5.1. User Groups and Service Accounts

Assigning roles via groups makes managing multiple users easier. Service accounts need an owner, purpose, review deadline, and credential lifecycle.

- Human users use personal identities for auditing.
- CI consumers and CI publishers are separate service identities.
- Each pipeline/release scope gets appropriate credentials; avoid one token publishing across every format.
- Revoke service accounts when pipelines are retired.
- Periodically review users/groups that no longer belong to a team or project.

## 6. Permission Matrix by Repository Format

While read/publish share the same concepts, concrete requests differ by format. The table below is a design model; exact privileges must be verified against the UI/documentation of your running Nexus version.

| Format | Consumer Typically Needs | Publisher Typically Needs | What to Protect |
| --- | --- | --- | --- |
| Maven | Read group/proxy/releases per policy | Publish to assigned hosted releases/snapshots | Prevent release pipelines from deleting released artifacts |
| npm | Read group and required private packages | Publish to npm hosted | Separate read tokens; avoid confusing group endpoints |
| Docker | Pull via group/proxy or hosted | Push to Docker hosted | Restrict repository/image namespace |
| NuGet | Restore from group | Push to NuGet hosted | Separate read source from upload endpoint |
| PyPI | Install from group/proxy | Upload to PyPI hosted | Read/write by responsibility |
| Go | Download via Go group | Upload module ZIP to Go hosted if supported | Module paths, checksums, and read/publish |
| Raw | Download granted paths | Upload to assigned Raw hosted/path | Prevent overwriting releases, manifests, and signatures |

### 6.1. Maven

Developers/CI consumers read from the `maven-public` group. Snapshot publishers add to `maven-snapshots` hosted. Release publishers add to `maven-releases` hosted after quality gates. Auditors read/browse releases requiring audit. Repository operators manage configurations per assignment.

Do not grant release delete permissions to routine publish pipelines. Immutable release policies should be backed by repository policies and release workflows.

### 6.2. npm

Developers and build jobs use read tokens for `npm-all`. Release jobs use publisher tokens for `npm-internal`. Do not use publisher credentials in untrusted pull requests. Internal scopes/package names should be governed to reduce package confusion risks.

### 6.3. Docker

Pull users need to read manifests/layers from allowed endpoints. CI publishers need to upload blobs/manifests to Docker hosted. Do not grant push on groups/proxies or delete image tags/repositories to every build job. The Bearer realm authenticates tokens; privileges determine allowed push/pull operations.

### 6.4. NuGet, PyPI, Go, and Raw

Restore/install typically goes through groups or proxies. Publish uses hosted repositories and dedicated credentials. A user succeeding at restore while failing push may be working as intended when the role only contains read. For Go hosted, only grant upload if your Nexus version/deployment supports it. For Raw, restrict uploads to assigned repositories/paths and restrict release overwrite/deletion.

## 7. Anonymous Access and Default Permissions

Anonymous access is an identity requiring no user credentials. If enabled, the anonymous user's permissions still need to be controlled like a separate account.

Before enabling anonymous read, determine which repositories are public, whether metadata exposes internal package names, whether groups contain private hosted members, and whether proxies/groups return content restricted by license/policy.

Do not enable anonymous write/publish on release repositories. If public downloads are needed, grant browse/read only on evaluated repositories or groups containing no private content. Test anonymous behavior via search/API, not just direct downloads.

## 8. Privilege Inheritance and Excess Permissions

Roles can group privileges or other roles. When a user belongs to multiple groups and roles, effective permissions are the combined result of matching grants; never expect a read-only role to override write permissions from another role.

~~~text
User: developer-a
  Group: developers
    Role: repo-consumer
      Privileges: read maven-public

  Group: release-engineers
    Role: maven-publisher
      Privileges: add maven-releases
~~~

The user above has both read and publish by belonging to two groups. If they leave the release team without having the old membership removed, publish permissions remain. Check group memberships, role mappings, direct user roles, nested roles if any, and the anonymous identity.

### 8.1. Avoiding Wildcards and Global Permissions

Broad privileges spanning multiple repositories/formats increase blast radius. Use them only when the task genuinely requires instance-wide scope, with an owner, approval, and audit. Restrict repository creation/deletion, security management, and blob store administration to appropriate operators.

## 9. Configuring Roles: Implementation Workflow

Menu names may vary by version/edition. General workflow:

1. Log in as an approved administrator.
2. Open Security → Roles or the corresponding role section.
3. Create a role with a name and description reflecting the responsibility.
4. Select privileges by repository, format, and action.
5. Do not add delete/admin if the task does not require them.
6. Assign the role to the appropriate group/service account.
7. Test with a test user—never use admin to prove consumer permissions.
8. Record the change record and review deadline.
9. Retest after repository/group membership changes.

When selecting privileges, read the descriptions and repository selectors in the UI. Do not guess privilege names from another version; some formats have format-specific permissions.

### 9.1. Role Design Examples

| Role | Privilege Logic |
| --- | --- |
| `java-build-reader` | Browse/read `maven-public` |
| `java-snapshot-publisher` | Add/publish `maven-snapshots` |
| `java-release-publisher` | Add/publish `maven-releases` |
| `frontend-build-reader` | Browse/read `npm-all` |
| `frontend-release-publisher` | Add/publish `npm-internal` |

If release CI also needs to read dependencies, the publisher role can be combined with the reader role. Do not grant admin just because a pipeline performs both restore and publish.

## 10. Testing Effective Permissions

Every role needs positive and negative tests. Positive tests prove required operations succeed; negative tests prove ungranted operations are denied.

| Persona | Allowed Test | Must-Be-Denied Test |
| --- | --- | --- |
| Consumer | Browse/read group and download artifacts | Publish, edit, delete |
| Publisher | Read needed dependencies; publish assigned hosted | Publish to other hosted; ungranted delete |
| Operator | Perform repository operations within admin scope | Manage security if ungranted |
| Anonymous | Read approved public repositories | Read private hosted, publish |
| Disabled/revoked user | No authenticated operations | Authenticated read/write |

Test APIs/clients as well, not just the UI. For example, Maven can run `dependency:get`; npm can test `npm view` and publishing a lab package; Docker can test pull/push of a lab image. Endpoints and credentials must match specific repositories.

### 10.1. Maven and npm Test Examples

~~~bash
mvn dependency:get \
  -Dartifact=org.example:sample-lib:1.2.0 \
  -DremoteRepositories=nexus::default::https://nexus.example.com/repository/maven-public/

npm view @example/ui-kit version \
  --registry=https://nexus.example.com/repository/npm-all/
~~~

These examples require credentials configured separately in Maven settings or `.npmrc`. Never place passwords directly in commands or commit credential files.

### 10.2. Negative Tests

Test in a lab repository:
- Consumer attempts to publish to hosted.
- Publisher attempts to publish to another team's repository.
- Publisher attempts to delete a published release.
- Anonymous attempts to read private hosted.
- A user removed from a group keeps trying their credentials.
- A CI read token is used to push a Docker image or npm package.

Record identity, request, endpoint, status, and log reference. If a negative test succeeds, fix role/group mappings before production.

## 11. Diagnosing Authorization Errors

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| `401 Unauthorized` | Unauthenticated, wrong/expired credentials, unsuitable realm/client flow | Check realm, token, username, and challenge |
| `403 Forbidden` | Authentication succeeded but missing privilege or unsupported action | Verify identity, roles, and repository/action |
| `404 Not Found` | Wrong endpoint/path, package missing, or server hiding resource | Check URL, format, and logs |
| Browse works but download fails | Has browse without read or different download endpoint | Check content privileges and request path |
| Install works but publish fails | Read-only or publishing to group/proxy | Check target hosted repo and add/publish privileges |
| Publish works but delete fails | Release policy or ungranted privilege | Check immutable/version policy |
| User has unexpected permissions | Multiple groups/roles or direct grants | Inspect all memberships and role inheritance |
| CI behaves differently from developer | Different credentials/config/source | Verify actual resolved identity per request |
| Anonymous reads private content | Overly broad anonymous privileges or group | Inspect anonymous user, groups, and browse/read |
| Only one format fails | Format-specific privilege or different auth realm | Inspect repository recipe and action |

### 11.1. Investigation Order

1. Record timestamp, user/service account, client version, repository URL, and action.
2. Verify which user the request authenticated as; do not share raw tokens.
3. Inspect all group memberships and direct/indirect roles.
4. Find privileges matching the repository, format, and action.
5. Check group members, repository type, and the actual endpoint called by the client.
6. Compare successful and failing requests across Nexus and reverse proxy logs.
7. Create a lab user with minimal roles to reproduce.
8. After fixing, rerun positive/negative tests.

Do not handle every 403 by adding `nx-admin` or wildcard permissions. Broad permissions obscure the root cause and introduce unintended delete/edit/publish risks.

## 12. CI/CD and Permission Lifecycle

~~~mermaid
flowchart TD
    A["Pull request job"] --> R["Read-only token"]
    R --> G["Read dependencies via group"]
    G --> T["Test / build / scan"]
    T --> Q{"Approved for release?"}
    Q -->|No| X["No publisher secret"]
    Q -->|Yes| P["Release job + publisher token"]
    P --> H["Publish to assigned hosted"]
    H --> V["Readback and verify"]
~~~

Separate secrets between untrusted jobs and protected release jobs. Routine build pipelines do not need tokens with repository delete or Nexus administrative permissions.

Role/credential lifecycle:
- **Provision:** owner, purpose, repository, and expiry/review date.
- **Use:** inject token into the right job/runtime, mask secrets in logs.
- **Review:** inspect roles, memberships, and activity periodically.
- **Rotate:** replace tokens per policy, verify new consumers work.
- **Revoke:** remove users/service accounts when permissions are no longer needed.
- **Audit:** record who granted/modified permissions and which pipelines use the identity.

When rotating tokens, test new credentials before revoking old ones during an approved transition window. When compromise is suspected, revoke per incident procedures and investigate anomalous requests.

## 13. Hands-On Exercise: Scoping Permissions by Repository and Format

**Context:** Nexus has Maven hosted/proxy/group, npm hosted/proxy/group, Docker hosted/group, and Raw hosted. Three groups need access: developers, CI builds, and release publishers.

### Task A — Build Roles
1. `dev-read`: read approved groups.
2. `ci-build-read`: read only Maven/npm/Docker dependencies needed for builds.
3. `java-release-publish`: publish Maven releases to assigned hosted.
4. `frontend-release-publish`: publish npm packages to assigned hosted.
5. `container-release-publish`: push Docker images to assigned hosted.
6. `raw-release-upload`: upload bundles to assigned Raw hosted/path.

Do not add delete or security administration unless required by the exercise.

### Task B — Assign Identities
- Assign developer users to a group with `dev-read`.
- Assign the CI consumer service account to group `ci-build-read`.
- Assign each release pipeline to its corresponding publisher role.
- Record owner, purpose, and review deadline for each service account.
- Verify publishers do not inherit permissions from broader unexpected groups.

### Task C — Test

| Test | Persona | Expected Result |
| --- | --- | --- |
| A | Developer | Reads assigned groups |
| B | Developer | Publish to hosted denied |
| C | CI consumer | Restores dependencies successfully |
| D | CI consumer | Push/publish denied |
| E | Maven publisher | Publishes release to assigned Maven hosted |
| F | Maven publisher | Out-of-scope npm/Docker publish denied |
| G | Docker publisher | Pushes image to assigned Docker hosted |
| H | Raw uploader | Uploads bundle to assigned path |
| I | Anonymous | Reads only approved public repos |
| J | Revoked user | New requests can no longer use old permissions |

### Acceptance Record

| Field | Value to Record |
| --- | --- |
| Nexus version/edition | Actual version |
| Repository topology | Format, hosted/proxy/group |
| Role | Name, description, owner |
| Privileges | Specific repositories/actions |
| Identities | Users/groups/service accounts |
| Positive tests | Required operations succeed |
| Negative tests | Out-of-scope operations denied |
| Anonymous | Public repositories and permissions |
| CI secrets | Scope, owner, expiry/rotation |
| Audit | Change timestamp, approver |
| Review | Next review date |

### Self-Evaluation Questions
1. How does authentication differ from authorization?
2. Why do hosted, proxy, and group repositories need separate permission matrices?
3. Are browse and read necessarily identical?
4. Why should consumers not have add/edit/delete permissions?
5. Do publishers need repository administration permissions?
6. Why can a valid token still receive 403?
7. When a user belongs to multiple groups, how are effective permissions determined?
8. What metadata can anonymous access expose besides file downloads?
9. Why must every format be tested for publishing with a real client?
10. How can you prove a read-only token cannot publish?
11. Why should wildcards or `nx-admin` not be used to quickly fix 403 errors?
12. At which stage should CI publishers receive credentials and how should they be revoked?

## 14. Key Takeaways

- **Authentication determines who is calling; authorization decides what they can do on which repository.**
- Design privileges by repository, format, and action. Hosted typically receives publishes; proxies/groups typically serve reads.
- Create roles by job function, separating developers, CI consumers, publishers, operators, and administrators.
- Browse/read/add/edit/delete have distinct impacts; real permissions must match the repository recipe and Nexus version.
- A user receives combined permissions from groups/roles/direct grants; a read-only role does not erase write permissions from another membership.
- Use positive and negative tests for each client/format. 401 typically points to authentication; 403 typically points to authorization, though specific identities and requests must always be verified.
- Enable anonymous read only on approved repositories; never open anonymous publish.
- Separate CI read tokens from publisher tokens, review/rotate/revoke credentials, and keep audit change records.

## References

- [Sonatype — Security in Nexus Repository](https://help.sonatype.com/en/security.html)
- [Sonatype — Privileges](https://help.sonatype.com/en/privileges.html)
- [Sonatype — Roles](https://help.sonatype.com/en/roles.html)
- [Sonatype — Repository Management](https://help.sonatype.com/en/repository-management.html)
