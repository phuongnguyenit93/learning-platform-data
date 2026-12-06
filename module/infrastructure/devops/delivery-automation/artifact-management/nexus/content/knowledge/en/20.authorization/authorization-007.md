# Checking Permission Impact Through Repository Groups in Nexus Repository

## 1. The Problem: One Group URL, Multiple Repositories, and Multiple Permissions

An organization uses **Sonatype Nexus Repository** to manage internal artifacts and proxy external sources. So developers only need to configure a single URL, the operations team creates a group named:

~~~text
maven-public
  - maven-releases (hosted)
  - maven-snapshots (hosted)
  - maven-central (proxy)
~~~

The team wants developers to read dependencies through the group, publishers to upload only to hosted releases, and operators to administer repositories. After assigning permissions, test results surprise the team:

- A user with `read` permission on the group can download artifacts from a hosted member via the group URL.
- The same user calling the hosted URL directly is denied.
- A user assigned a read-only role can still upload because another role grants a wildcard.
- A user can Browse a repository yet cannot download artifacts.
- Changing the order of group members causes requests to return different content when multiple members contain the same path.

These are critical behaviors when controlling permissions through repository groups. **A group aggregates endpoints and content; permissions on the group and direct permissions on members are two separate request scopes.** At the same time, Nexus grants permissions using a grant/additive model: adding one privilege does not automatically revoke a privilege granted by another role.

This lesson belongs to the **Authorization** chapter in the Sonatype Nexus Repository operations module for managing, distributing, and controlling artifacts across build/release pipelines. The direct topic is **checking the impact of permissions through repository groups**.

After this lesson, you will be able to:

1. Explain how requests through a group differ from direct requests to a member.
2. Predict effective permissions when a user has multiple roles and privileges.
3. Distinguish browse, read, add, edit, and delete.
4. Inspect the impact of group membership and member order.
5. Use content selectors to restrict permissions by path/namespace where supported by the format.
6. Design roles for consumers, publishers, and operators following least privilege.
7. Check anonymous access and avoid accidentally exposing hosted members.
8. Build a test matrix covering group URLs, member URLs, search, browse, download, and upload.
9. Investigate 401/403/404 errors using evidence from clients, Nexus, and RBAC configuration.

> Example repositories, usernames, roles, and endpoints in this lesson are illustrative. Exact permissions depend on Nexus version, repository format, edition, realm, and privileges created on the instance. Verify actual privileges in your environment's UI/API. This lesson focuses on repository group authorization mechanics; do not assume every format or version supports content selectors and the exact same set of actions.

## 2. Authorization Concepts to Master

### 2.1. Authentication and Authorization Are Different

**Authentication** determines who a request belongs to. **Authorization** decides what that identity is allowed to do on a repository or Nexus feature.

Examples:

- A Docker client sends credentials and Nexus authenticates the user.
- After authentication, Nexus checks whether the user has permission to pull images on the repository.
- A user can log into the UI successfully yet lack permission to download Maven artifacts.
- A user can download public artifacts under the anonymous role without logging in.

Therefore, when investigating a failed request, separate the questions:
1. Did Nexus identify the right identity?
2. Does that identity hold the privilege corresponding to the action and repository?

### 2.2. RBAC Model

Nexus uses Role-Based Access Control. Key components:

| Component | Role |
| --- | --- |
| User | Individual or system identity sending requests to Nexus |
| User group / external group | Group of identities managed internally or from an IdP |
| Privilege | A specific permission, e.g., read on a repository |
| Content Selector | Condition selecting content by path/namespace |
| Role | Group of privileges and/or other roles |
| Realm / identity provider | Source of authentication and users/groups |

Overview flow:

~~~mermaid
flowchart TD
  U["User or service account"] --> M["User / external group mapping"]
  M --> R["Role"]
  R --> P["Privileges"]
  P --> V["Repository view or content selector"]
  V --> A["Authorization decision"]
  A --> E["Allow or deny request"]
~~~

A user can have multiple roles. A role can contain multiple privileges and can include other roles. Thus, inspecting a single role in isolation is insufficient; all effective roles of the user must be evaluated.

### 2.3. Permissions Are Grants, Not Deny Rules

An important principle in Nexus: **privileges grant access, rather than serving as mechanisms to revoke permissions from other privileges**. If a user has:

~~~text
nexus:repository-view:maven2:maven-public:read
nexus:repository-view:maven2:maven-central:*
~~~

then the wildcard permission on `maven-central` adds all actions for that repository. Another role with only `read` on `maven-public` cannot restrict or remove the already-granted wildcard permission.

When a user has overly broad permissions:
- Check all direct roles and inherited roles.
- Check external role mappings/group mappings.
- Check default/anonymous roles.
- Check wildcard privileges.
- Remove the broad privilege at its grant source; do not try to add a narrower role expecting it to "deny."

## 3. Repository Groups and Privilege Scope

### 3.1. A Group Is an Aggregated Repository Endpoint

A group repository combines multiple repositories—including other groups if supported by the format/configuration—so consumers use a single URL. Example:

~~~text
maven-public
  ├── maven-releases
  ├── maven-snapshots
  └── maven-central
~~~

Consumers configure one URL:

~~~text
https://nexus.example.internal/repository/maven-public/
~~~

Nexus handles requests via the group and looks up content across members. Admins can add appropriate repositories to the group without consumers needing to change URLs.

### 3.2. Group Permissions Apply Only When Requests Go Through the Group

Sonatype documentation clearly states: when a user is granted a privilege on a group repository, the user receives that permission for transitive members **only when requests are sent to the group endpoint**. Direct requests to a member repository only succeed if the user holds separate privileges on that member.

Example:

| Request | User has read on maven-public | User lacks read on maven-releases |
| --- | --- | --- |
| GET artifact via maven-public | May be allowed | Group privilege applies to content via group |
| GET same artifact via maven-releases | Not granted from group | Requires direct permission on member |
| Browse member directly | Not granted from group | Requires browse privilege on member |
| Search by group | Per search/browse/read privileges and version | Does not equal direct member permission |

This must be tested against real URLs. Never conclude from a user's ability to download artifacts via a group that they can directly access every member.

Sources: [Sonatype Privileges](https://help.sonatype.com/en/privileges.html) and [Repository Types](https://help.sonatype.com/en/repository-types.html).

### 3.3. Diagram of the Two Request Paths

~~~mermaid
flowchart TD
  U["Consumer with read on maven-public"] --> G["GET /repository/maven-public/..."]
  G --> GM["Group authorization"]
  GM --> M["Member content: maven-releases"]
  U --> D["GET /repository/maven-releases/..."]
  D --> DM["Direct member authorization"]
  GM --> OK["May allow per group privilege"]
  DM --> NO["No member privilege: denied"]
~~~

A group privilege does not make members public. It allows an authorized request through the group to access the content that the group aggregates.

### 3.4. Group Permissions Are Not Group Management Permissions

Distinguish:
- **Repository content privilege:** read, browse, add/edit/delete content.
- **Repository administration privilege:** create, update, delete repository configurations.
- **System privilege:** manage users, roles, realms, tasks, or administrative features.

A user with `read` on a group is not automatically allowed to add members, change remote URLs, or delete the repository. Separate consumer roles from repository administrator roles.

## 4. Member Order and Request Results Through a Group

### 4.1. Member Order Matters

Nexus looks up content from members in the order configured in the group; earlier members are checked before proceeding to later members. This matters when multiple members contain the same path or artifact coordinates.

Example:

~~~text
maven-public
  1. maven-releases
  2. maven-central
~~~

If the same coordinates appear in multiple members, order can affect which content is returned. Do not treat a group as a conflict-free metadata merge.

### 4.2. Path Collisions and Authoritative Sources

An artifact with the same path can exist in both hosted and proxy repositories. Example:

~~~text
com/acme/payment-core/4.2.0/payment-core-4.2.0.pom
~~~

If both hosted and proxy hold these coordinates, you must know which member is the authoritative source. An internal package colliding with a public package can cause source confusion or dependency confusion.

Mitigations:
- Use managed internal namespaces.
- Do not place untrusted proxies into groups serving private packages without a source policy.
- Keep internal releases in hosted repositories with clear owners.
- Verify member order and actual content.
- Record URL/repository source during release investigations.
- If conflicts occur, address the source of truth rather than just reordering members to hide the issue.

### 4.3. Changing a Group Changes Consumer Behavior

Adding or reordering members can change:
- Which artifact is returned when paths collide.
- Whether new content can be resolved.
- Which requests go upstream.
- Latency and cache hit/miss behavior.
- Content visible to consumers without any URL change.

Manage group changes as changes with release impact. Test before/after with representative artifact coordinates, including colliding coordinates.

## 5. Understanding browse, read, add, edit, and delete Actions

### 5.1. Repository View Privileges

Repository view privileges control actions on a repository/format:

| Action | Operational Meaning |
| --- | --- |
| Browse | View/list content or metadata via browse UI/API |
| Read | Read/download artifacts |
| Add | Add content, upload artifacts |
| Edit | Edit content or metadata per format mechanics |
| Delete | Delete content |

Privilege names typically look like:

~~~text
nexus:repository-view:<format>:<repository>:<action>
~~~

Illustrative examples:

~~~text
nexus:repository-view:maven2:maven-public:read
nexus:repository-view:maven2:maven-public:browse
nexus:repository-view:maven2:maven-releases:add
~~~

Format and repository names must match objects created in Nexus. Select actual privileges from the UI/API; do not manually type wildcards without understanding their scope.

### 5.2. Browse Does Not Equal Download

Someone may need to verify that a package, version, or metadata exists without downloading the content. Nexus distinguishes `browse` from `read`.

Version history matters: Nexus 3.57.0 changed search behavior to require `read` in certain cases; starting in 3.76.0, search was restored so it no longer requires `read` in the old way. For use cases that only inspect via search/browse without downloading, Sonatype documentation instructs using `nx-search-read` and repository `browse` privileges per format/repository. Verify behavior on the exact deployed version.

Do not assume `browse` is just another name for reading files. Test:
- UI Browse.
- Search API/UI.
- Direct artifact GET.
- Group artifact GET.
- Downloads via package managers.

Source: [Sonatype Privileges](https://help.sonatype.com/en/privileges.html).

### 5.3. Add Is Not Permission Across All Repositories

A publisher granted `add` on a specific hosted repository can upload to that repository. Having `read` on a group does not automatically grant `add` on hosted members. Conversely, having `add` on a hosted repository does not automatically grant direct `read` on a group.

A common design:
- Consumer: `read` on group.
- Publisher: `add` on hosted releases or snapshots.
- Release manager: `browse`/`read` on hosted and promotion operations per workflow.
- Operator: repository administration.
- Auditor: `browse`/`search` without download if supported by policy and tested.

### 5.4. Delete Should Be Separated

Do not grant `delete` just because a publisher needs to upload. Deleting releases can break reproducible builds, rollbacks, or active deployments. Grant `delete` to cleanup/operators under separate retention and audit workflows.

### 5.5. Wildcard Privileges

Wildcard privileges can grant multiple actions across repositories/formats. For example, a permission like:

~~~text
nexus:repository-view:maven2:maven-central:*
~~~

has broader scope than `read`/`browse`. If a user can still upload/delete even though the consumer role only has `read`, search for wildcards in other roles or nested roles.

## 6. Content Selectors: Restricting by Namespace/Path

### 6.1. When to Use Them

Repository view privileges usually apply to an entire repository. If multiple teams share the same hosted repository and need upload/read restricted by namespace/path, a **Content Selector** can target specific content within the repository.

Model:

~~~text
Content Selector
      ↓
Custom Privilege
      ↓
Role
      ↓
User or Group
~~~

For example, a selector targeting Maven paths under the `com/acme/payments` namespace. CSEL syntax and fields can depend on format; always test on a test repository before applying to production.

### 6.2. Configuration Workflow

1. Create a Content Selector under Settings → Content Selectors.
2. Give it a name and CSEL search expression.
3. Verify the selector matches the intended artifacts.
4. Create a custom privilege of type Repository Content Selector.
5. Select the selector, format, repository, and required actions (`browse`/`read`/`edit`/`add`/`delete`).
6. Attach the privilege to a role.
7. Assign the role to a user or group.
8. Run positive and negative tests.
9. Review other roles to ensure no wildcards/direct privileges grant broader access.

Source: [Sonatype Content Selectors](https://help.sonatype.com/en/content-selectors.html).

### 6.3. Namespace Logic Example

Suppose the Payments team manages the Maven `groupId`:

~~~text
com.acme.payments
~~~

Goals:
- Team Payments can upload/read within this namespace per selector configuration.
- Team Analytics cannot modify the Payments namespace.
- General consumers still read the group per policy.
- Payments publishers cannot delete releases if ungranted.

Do not take example selectors from this lesson straight to production. Write CSEL matching your format's component paths and test with real coordinates. A mismatched selector can grant overly broad access or break publishing.

### 6.4. Content Selectors Do Not Create Deny Rules

A Content Selector privilege is also a mechanism for granting permissions on matching content. It does not negate repository-wide privileges a user already receives from another role. If a user holds wildcard `add`/`delete` across the entire repository, a read-only selector does not reduce those permissions.

## 7. Designing Roles for Repository Groups

### 7.1. Consumer Role

Consumers need to install dependencies through the group. Example role:

~~~text
role: artifact-consumer
privileges:
  - read on maven-public
  - browse on maven-public (if needed)
~~~

This represents role logic, not Nexus configuration YAML. Consumers do not need `add`/`edit`/`delete`, repository administration, or user management.

### 7.2. Publisher

Publishers release into specific hosted repositories:

~~~text
role: billing-release-publisher
privileges:
  - add on maven-releases (or assigned hosted)
  - read/browse if the publishing process needs to inspect artifacts
~~~

Do not grant `add` on the group just because the group is the consumer URL. Do not grant `delete` if the publisher does not perform cleanup.

If publishers must be scoped by namespace inside a shared repository, consider content selectors and custom privileges supported for the format. If safe scoping is not possible, split hosted repositories by team/product.

### 7.3. Operator

Operators need to manage repository configs, group memberships, proxy URLs, connectors, blob stores, or policies depending on their responsibilities. Those permissions sit in the repository/system administration group, not consumer content roles.

Distinguish operators from global administrators. Grant only the administrative functions needed and maintain at least one emergency admin group protected by procedure.

### 7.4. Reference Role Matrix

| Role | Group read | Group browse | Hosted add | Hosted delete | Manage repository |
| --- | --- | --- | --- | --- | --- |
| Developer consumer | Yes | As needed | No | No | No |
| CI consumer | Yes | Usually unneeded | No | No | No |
| CI publisher | As needed | As needed | Yes, right hosted | No | No |
| Release manager | Yes | Yes | Per workflow | Per approval | No or restricted |
| Repository operator | Per task | Yes | Per responsibility | Per workflow | Yes, within scope |
| Auditor | Per policy | Yes | No | No | No |

Actual permissions must be evaluated alongside the user's other roles. This table is not a deny matrix; privileges from multiple roles add together.

## 8. Anonymous Access and Default Role

### 8.1. Anonymous Is an Identity

Nexus has an anonymous user and a default role that can grant browse/read on repositories. If anonymous access is enabled and privileges are overly broad, unauthenticated users can read content via group endpoints.

Having a private hosted member in a group does not keep that member private if `anonymous` has `read` on the group. Group privileges grant access to member content when requested via the group. Thus, a public group can expose hosted artifacts placed inside that group.

### 8.2. Checking Anonymous on Both Paths

Test from a clean client with no credentials:

~~~bash
curl --silent --show-error --output /dev/null --write-out "%{http_code}\n" \
  https://nexus.example.internal/repository/maven-public/com/acme/app/1.0/app-1.0.jar

curl --silent --show-error --output /dev/null --write-out "%{http_code}\n" \
  https://nexus.example.internal/repository/maven-releases/com/acme/app/1.0/app-1.0.jar
~~~

URLs are examples. Compare:
- Group endpoint.
- Direct member endpoint.
- Browse/search endpoints if used.
- Authenticated consumer.
- Unauthenticated anonymous.

Developer machines may retain credentials in Maven settings, npm config, or Docker credential stores; use a clean profile to verify true anonymous behavior.

### 8.3. Rules for Protecting Groups

If a group contains private content:
- Do not grant anonymous read on that group.
- Create a separate public group containing only members classified as public.
- Test both direct hosted endpoints and group endpoints.
- Verify proxies/groups do not expose private upstream credentials.
- Test from outside the network trust boundary per design.

Sources: [Sonatype Access Control](https://help.sonatype.com/en/access-control.html) and [Users](https://help.sonatype.com/en/users.html).

## 9. Group Impact Across Each Access Path

### 9.1. Decision Table

Suppose:
- User U has `read`/`browse` on group G.
- G contains hosted H and proxy P.
- U has no direct privileges on H or P.

| Request | Result to Understand |
| --- | --- |
| Read artifact via G | May be allowed per G permissions |
| Browse via G | May be allowed per G browse |
| Search on G | Depends on search privilege/version |
| Read directly via H | Not inferred from G permissions |
| Browse H directly | Not inferred from G permissions |
| Read directly via P | Not inferred from G permissions |
| Upload directly to H | Requires `add` privilege on H |
| Upload via G | Not the publish design; requires suitable endpoint and format permissions |
| Change group members | Requires repository/group management permission |
| Read another group | Requires privileges on that group |

The deciding factor is the **URL/repository receiving the request**. The same file may succeed when accessed via a group yet fail when accessed directly on a member.

### 9.2. Search Is a Separate Flow That Must Be Tested

Search has its own privileges and behavior that has changed across Nexus releases. Do not assume group browse/read automatically enables every form of search or vice versa. If an audit requirement only needs viewing names/versions without downloading, test `nx-search-read` alongside browse privileges per your version's documentation.

### 9.3. Package Clients May Send Multiple Requests

Maven/npm/Docker do not send just a single request. Clients may:
- Look up metadata/indexes.
- Resolve versions/dependencies.
- Fetch manifests/descriptors.
- Download assets/layers/tarballs.
- Send checksum or supplementary validation requests.

A user may pass metadata requests yet fail when fetching assets if privileges or endpoints differ. During tests, use the native client and secret-scrubbed verbose logs to observe the full flow.

## 10. Systematically Testing Permission Impact

### 10.1. Identifying Effective Identity and Privileges

Before testing, gather:

- User or service account in use.
- Local/external realm and external group mappings.
- All direct roles and nested roles.
- Default/anonymous role if requests are unauthenticated.
- Repository view privileges.
- Content selector privileges.
- Wildcard privileges.
- Admin/system privileges.
- Group memberships, member order, and repository statuses.

Do not inspect only the one role assigned in a ticket. You need the full set of effective permissions.

### 10.2. Minimum Test Matrix

| Identity | Group read | Group browse | Direct member read | Hosted add | Hosted delete |
| --- | --- | --- | --- | --- | --- |
| Consumer | Allow | Per policy | Deny unless granted directly | Deny | Deny |
| Publisher | As needed | As needed | Per separate privilege | Allow on assigned hosted | Deny |
| Operator | Per task | Allow | Per task | Per task | Per approval |
| Anonymous | Per public policy | Per public policy | Per member policy | Deny | Deny |

These are expected outcomes for the design model, not guaranteed outcomes on every instance. Other roles, the default role, and wildcards can alter results.

### 10.3. Positive and Negative Tests

Each privilege needs at least:
- **Positive test:** allowed actions succeed.
- **Negative test:** out-of-scope actions are denied.
- **Boundary test:** same content via group vs. direct member.
- **Identity test:** requests with credentials and without credentials.
- **Inheritance test:** users with multiple roles or external groups.
- **Collision test:** two members sharing the same path/version.

Consumer example:
1. GET asset via group: succeeds.
2. GET same asset via hosted directly: denied if no direct privilege exists.
3. PUT asset to hosted: denied.
4. Browse group: per policy.
5. Anonymous request: matches default anonymous role.

## 11. Hands-On Verification via HTTP and Native Clients

### 11.1. Testing HTTP Read

Use a known artifact URL:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --output /tmp/group-artifact.jar \
  "https://nexus.example.internal/repository/maven-public/com/acme/app/1.0/app-1.0.jar"
~~~

Then test the direct member URL with the same account. Do not enable shell tracing or print credentials. Record status, endpoint, and hash to compare contents.

### 11.2. Testing Upload

Publisher uploads to the granted hosted repository:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_PUBLISHER:$NEXUS_PUBLISH_TOKEN" \
  --upload-file smoke-test.txt \
  "https://nexus.example.internal/repository/raw-staging/authz-test/smoke-test.txt"
~~~

A read-only consumer executes the same operation in a lab repository; the request must be denied. Do not use production release paths for negative upload tests.

### 11.3. Testing with Maven

Configure a Maven mirror pointing to the group and run dependency resolution using the consumer account. Then test the direct member endpoint in a test environment or via a separately configured URL to verify member permissions.

~~~bash
mvn -U dependency:get \
  -Dartifact=com.acme:payment-core:4.2.0 \
  -DremoteRepositories=nexus-group::default::https://nexus.example.internal/repository/maven-public/
~~~

Commands and options may differ from your organization's `settings.xml` configuration. Never put passwords on the command line; use Maven settings server credentials or proper secret injection. Clients may cache artifacts locally; use a dedicated local repository in the lab when you need to prove requests actually reach Nexus.

### 11.4. Testing with npm or Docker

For npm, distinguish the group URL for installing packages from the hosted URL for publishing; for Docker, distinguish the group/pull endpoint from the hosted/push endpoint. Never assume a user with group read also has permission to publish to a hosted member.

Use native client commands, a clean credential store, and uncached images/packages when testing. Combine with Nexus access logs to verify whether requests hit the group or a direct member.

## 12. Search, Browse, and Least Privilege

### 12.1. Metadata-Only Use Cases

Some audit teams need to view names, versions, or metadata for inventory reconciliation without downloading binaries. This can be designed using:
- `nx-search-read`.
- Repository `browse` privilege.
- No repository `read` if the version/use case allows separating them.

Sonatype documentation notes that search behavior has changed: Nexus 3.57.0 once required `nx-repository-view` `read` to search; starting in 3.76.0, behavior was restored so search does not require `read` that way. Therefore, test on your exact version rather than mechanically copying old roles.

### 12.2. Browse Is Not Risk-Free

Metadata can reveal private package names, internal versions, paths, and release timestamps. Even without binary downloads, browse/search can still leak architectural details. Grant `browse` as needed and assess metadata sensitivity.

### 12.3. Roles by Job Function

Role structure might include:
- `artifact-consumer`.
- `team-a-publisher`.
- `release-manager`.
- `repository-operator`.
- `artifact-auditor`.

Role names are conventions. Each role should document its owner, privileges, repositories, selectors if any, review date, and grant/revocation workflow.

## 13. Troubleshooting Group Permissions

| Symptom | Causes to Check | How to Verify |
| --- | --- | --- |
| Group URL returns 403 | User lacks privilege on group or anonymous policy | Check effective roles and group read |
| Group URL downloads, direct member returns 403 | Only has group permission | Expected behavior; verify member privileges |
| Direct member still downloads without expected role | Another role, wildcard, or anonymous | Check all roles/default role |
| Consumer can upload | `add`/wildcard granted by another role | Find repository-view add and wildcards |
| Can browse yet download denied | Has `browse` without `read` | Test GET for specific artifact |
| Search behaves unexpectedly | Search privilege and version behavior | Check `nx-search-read`, `browse`/`read`, and version |
| Group returns wrong artifact version/content | Member order or path collision | Download from each member and compare checksums |
| Hosted has artifact but group does not show it | Missing member in group, member state, or path | Check membership and request logs |
| Anonymous reads hosted via group | Anonymous has `read` on group | Test with clean client and inspect anonymous role |
| Removed a role yet user retains permission | Privilege granted by another role/group mapping | Recompute combined permissions |
| Content selector does not restrict as expected | Wrong selector expression or broader privilege | Test CSEL, custom privileges, and wildcards |
| UI Browse differs from REST/client | Different API paths and privileges | Record exact endpoint/action |
| Old behavior persists after role change | Permissions cache or client credentials/cache | Check version, role changes, retest from clean client |

### 13.1. Investigation Checklist

1. Record user/service account and realm.
2. Determine whether the request URL is a group or a direct member.
3. Determine HTTP method and action (`browse`/`read`/`add`/`edit`/`delete`).
4. List all effective roles.
5. Check wildcards and default/anonymous roles.
6. Check repository privileges for exact format/name.
7. Check selectors if used.
8. Check group members and order.
9. Test direct member with the same identity.
10. Cross-check logs and Nexus version.
11. Repeat with a clean credential profile.
12. Record root cause and run positive/negative tests after fixing.

### 13.2. Permissions Cache

Access Control documentation notes that a Permissions Cache was newly introduced in 3.89.0 and enabled by default; it caches computed permission results for reuse. Nexus automatically clears the cache on certain security changes such as updating roles or authorization settings. Before concluding old permissions persist after a change, verify the change was saved, check the version, and inspect logs. Do not modify cache settings just because a single test did not reflect a change.

If cache tuning is needed per support guidance, use the exact properties and documentation for your running version. Do not reflexively disable caching in production; isolate the issue through repeatable tests and audit evidence.

Source: [Sonatype Access Control](https://help.sonatype.com/en/access-control.html).

## 14. Permission Change Governance and Auditing

### 14.1. Every Permission Change Needs Justification

A change record should include:
- Requester and approver.
- User/group/service account.
- Roles added/removed.
- Privileges and repositories/groups.
- Content selectors if any.
- Allowed actions.
- Negative tests required to pass.
- Application timestamp and review date.

Do not simply write "grant Nexus access." Specify the endpoint, repository, and actions.

### 14.2. Periodic Audits

Periodically review:
- Users without an active owner.
- Stale service account tokens/roles.
- Users with unnecessary wildcards or admin roles.
- Anonymous role granted `read` on private groups.
- Group membership changes exposing members.
- Outdated content selectors.
- Publishers holding `delete` privileges.
- Users with direct member permissions beyond requirements.
- External group mappings out of sync with responsibilities.

Nexus does not automatically sync every user/group change from an IdP in all models; verify provisioning/deprovisioning per your configured identity mechanism. See [Authentication](https://help.sonatype.com/en/authentication.html).

### 14.3. When Permissions Are Overly Broad

1. Identify the source privilege and all affected users.
2. Remove wildcard/admin privileges from the source role.
3. Inspect inherited/nested roles and external role mappings.
4. Inspect the default anonymous role.
5. Retest group URLs and member URLs.
6. Confirm publishers/consumers can still do their jobs.
7. Record audit/change evidence.
8. Monitor denied requests after narrowing.

Do not add a hypothetical "deny" role to mask broad permissions; the model is grant-based.

## 15. Hands-On Exercise: Proving Group and Member Permissions Differ

### 15.1. Lab Context

Create three repositories in the Maven2 format:

~~~text
maven-hosted-lab (hosted)
maven-proxy-lab (proxy)
maven-group-lab (group)
  - maven-hosted-lab
  - maven-proxy-lab
~~~

Prepare a test artifact:

~~~text
com.acme.training:demo-lib:1.0.0
~~~

Create three identities:
- `consumer-lab`: reads through the group.
- `publisher-lab`: uploads to hosted.
- `operator-lab`: administers lab repositories/roles.

### 15.2. Part A — Assign Roles

Consumer:
- `read` on `maven-group-lab`.
- `browse` on the group if needed.
- No direct `read`/`add`/`delete` on members.

Publisher:
- `add` on `maven-hosted-lab`.
- `read`/`browse` if upload workflow requires.
- No `delete` or repository administration.

Operator:
- Required administrative permissions for the lab.
- Do not use this identity to run consumer tests.

Before testing, verify the consumer does not receive roles from external groups or the default role that alter results.

### 15.3. Part B — Test Group Path and Direct Member Path

With `consumer-lab`:
1. GET artifact via `maven-group-lab`.
2. GET same artifact directly via `maven-hosted-lab`.
3. Browse group.
4. Browse hosted directly.
5. Attempt upload to hosted.
6. Record statuses and response bodies.

Expected result: request via group is allowed per group `read`; direct member is not granted access by the group; upload is denied.

### 15.4. Part C — Test Additive Privileges

Create a broad lab role with a wildcard privilege on hosted. Also assign the read-only role to the same user. Test whether the user can upload/delete.

Then remove the wildcard from the source role and repeat. Observe that the read-only role cannot negate the wildcard permission; the privilege must be revoked where it was granted.

Perform this only on lab repositories/users.

### 15.5. Part D — Test Content Selectors

If supported by format/version:
1. Create a selector targeting the `com/acme/training` namespace.
2. Create a custom privilege for the selector and appropriate `add`/`read` actions.
3. Assign the role to `publisher-lab`.
4. Upload to the matching namespace.
5. Test another namespace.
6. Verify whether direct repository-wide privileges or wildcards bypass the selector.

Record the expression used and sample matching/non-matching paths; do not move selectors to production unreviewed.

### 15.6. Part E — Test Anonymous and Group Order

1. Use a clean client with no credentials to GET the group URL.
2. GET the direct hosted URL.
3. Cross-check the anonymous role.
4. Change member order in the lab if two artifacts share the same path.
5. Re-send the group request and compare checksums/versions.
6. Restore member order after the test.

Never put private artifacts into a production public group to test.

### 15.7. Evidence Form

~~~text
Nexus version/edition:
Repository format:
Group name and members/order:
User/service account:
Realm/external group:
Direct roles:
Inherited roles:
Default/anonymous role:
Group privilege:
Member privilege:
Content selector/custom privilege:
Group GET status:
Direct member GET status:
Group browse result:
Member browse result:
Search result:
Upload positive/negative:
Delete positive/negative:
Anonymous test:
Artifact path/version/hash:
Nexus log/audit reference:
Root cause:
Corrective change:
Reviewer/owner:
~~~

### 15.8. Acceptance Checklist

| Item | Passing Evidence |
| --- | --- |
| Group/member distinguished | URLs and repository names clearly recorded |
| Group read tested | Consumer reads through group |
| Direct member tested | No permission inferred from group |
| Additive roles demonstrated | Wildcard from another role not negated by narrow role |
| Browse/read separated | Metadata view and artifact download tested |
| Member order tested | Path collision and checksums verified |
| Content Selector tested | Match/non-match and real privileges |
| Anonymous tested | Clean client, group, and member |
| Publisher least privilege | Uploads to right hosted, no delete/admin |
| Audit evidence complete | Identity, request, action, status, and timestamp |
| Version behavior recorded | Search/permission cache per Nexus version |

## 16. Self-Evaluation Questions

1. How does authentication differ from authorization in Nexus?
2. Why can a `read` privilege on a group allow reading hosted member content through the group URL?
3. Why can the same request directly to the hosted URL be denied?
4. If a user has both a read-only role and a wildcard role, what are their effective permissions?
5. How do `browse` and `read` differ?
6. Why must search behavior be checked against your Nexus version?
7. How can member order affect group results when paths collide?
8. What problem do Content Selectors solve and through what chain are they attached to a role?
9. Why does a Content Selector not revoke an already-granted wildcard privilege?
10. How can anonymous `read` on a group expose a hosted member?
11. Why do publishers only need `add` on hosted and usually do not need `delete`?
12. When a role changes yet request results have not changed, which components must be checked?
13. Which requests might a package manager client send besides the final file GET?
14. How do you verify effective permissions for a user assigned via an external group?
15. What evidence should be saved to audit a permission change on a repository group?

**Completion criteria:** learners explain and verify the difference between group permissions and direct member access, understand additive permissions across multiple roles, separate browse/read/add/delete, apply content selectors when appropriate, test anonymous/member order, and demonstrate least privilege via positive/negative tests on real endpoints.
