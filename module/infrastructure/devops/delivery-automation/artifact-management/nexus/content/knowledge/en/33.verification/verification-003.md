# Verifying Authorization with Multiple Distinct Roles

Authorization in Sonatype Nexus Repository must be verified using accounts assigned different roles. A single account can receive multiple roles; each role groups privileges and may include other roles. An account's effective permissions are the union of permissions granted across all those roles. Therefore, testing with an administrative account or merely inspecting a single role's configuration is not enough to prove real users can only perform their assigned tasks.

This lesson walks through designing a permission matrix, creating duty-based roles, assigning them to dedicated test accounts, and verifying both allowed and denied actions on Maven, npm, or Docker repositories. Repository and privilege name examples below use Nexus Repository 3; UI labels may differ slightly across versions.

## 1. Understand the three authorization layers

- **User** identifies a login identity. Every person and CI/CD service should have a separate account so test results and actions remain traceable.
- **Privilege** describes an allowed action on a specific scope, such as reading a repository's contents, uploading artifacts, or administering repository settings.
- **Role** groups one or more privileges and can include other roles. Administrators assign roles to users to grant permissions by job function.

In Nexus, repository access is commonly granted via privileges formatted as `nx-repository-view-<format>-<repository>-<action>`. For Maven, the format is typically `maven2`; for example, `nx-repository-view-maven2-maven-snapshots-read` grants read permission on a repository named `maven-snapshots`. Common actions include `browse`, `read`, `add`, `edit`, and `delete`. Repository administration permissions have a separate privilege group, typically prefixed with `nx-repository-admin-`.

`browse` and `read` serve two distinct operations: browsing or listing contents versus downloading contents. If users need to search for artifacts in the UI or API and then download them, verify both permissions against the actual behavior of your running Nexus version. `add` covers putting new content into a repository; `edit` and `delete` can alter or remove existing content and must be granted separately and tightly restricted.

Permissions accumulate across roles. If a user holds both a read-only role and a publisher role, the user still has publish permission. A less privileged role does not revoke permissions granted by another role. Accordingly, when auditing an account, always inspect all directly assigned roles, nested roles, and active anonymous permissions.

## 2. Define scope before creating roles

List the repositories each user group needs to access, the format of each repository, and the corresponding business actions. Separate read permissions from publish permissions and configuration administration permissions. Do not start with a wildcard role covering every format or every repository, as that makes permission boundaries hard to evaluate and prone to over-privileging.

With Maven, a common pattern uses a group repository such as `maven-public` for downloading dependencies, while publishing targets dedicated hosted repositories such as `maven-snapshots` or `maven-releases`. Group repositories aggregate content from member repositories; pipelines should publish directly to the designated hosted repository. Do not grant upload permissions to group repositories.

Example permission matrix for a project team:

| Permission group | `maven-public` | `maven-snapshots` | `maven-releases` | Configuration administration |
|---|---|---|---|---|
| Artifact download-only users | `browse`, `read` | Not granted directly if using group only | Not granted directly if using group only | No |
| Snapshot publishers | `browse`, `read` | `browse`, `read`, `add` | Not granted | No |
| Release publishers | `browse`, `read` | Not granted | `browse`, `read`, `add` | No |
| Repository administrators | Per operational need | Per assigned scope | Per assigned scope | Assigned repositories only |

This is a sample matrix and must be adapted to your actual repository structure. If the workflow allows replacing existing artifacts, determine explicitly whether `edit` is required. If the workflow requires deleting artifacts, create a separate delete privilege for the team responsible for cleanup. Do not add `edit` or `delete` merely to make a test upload succeed.

## 3. Create duty-based privileges and roles

Configure these in the security administration section of Nexus, typically under **Administration → Security**. Depending on the version and configuration, screens for privileges, roles, and users may appear under different submenus.

1. Verify the exact name and format of each repository in Nexus. The name in the privilege must match the target repository.
2. Create the required privileges for each action. For example, reading a Maven group may include `nx-repository-view-maven2-maven-public-browse` and `nx-repository-view-maven2-maven-public-read`.
3. Create publish privileges restricted to hosted repositories. For example, a snapshot publisher role might need `nx-repository-view-maven2-maven-snapshots-browse`, `...-read`, and `...-add`. Replace the abbreviated suffixes with full privilege names when configuring in the UI.
4. Create duty-based roles, such as `role-maven-consumer`, `role-snapshot-publisher`, `role-release-publisher`, and `role-repository-maintainer`. Attach the identified privileges to each role.
5. Keep repository administration permissions in a separate role. Users who need to upload artifacts do not inherently need permission to change repository settings, users, roles, or system settings.
6. Create dedicated test accounts and assign corresponding roles. Pipeline accounts should be dedicated service accounts per pipeline or publish scope, with least privilege.

Do not rely on a role's name to infer its permissions. Open the role and inspect the actual privilege list, including nested roles. Also check default roles and the instance's anonymous access settings; do not assume every installation shares the same default roles or anonymous state.

In Nexus editions supporting content selectors, permissions can be scoped to specific paths or artifact groups. When using this approach, test paths both inside and outside the selector scope. Content selector availability depends on edition and version, so include it in the design only if your running instance supports it.

## 4. Prepare independent test accounts

Create at least the following test identities in a test environment or against test repositories:

| Account | Assigned roles | Purpose |
|---|---|---|
| `test-consumer` | `role-maven-consumer` | Confirm browse and download only |
| `test-snapshot-publisher` | `role-maven-consumer`, `role-snapshot-publisher` | Confirm download and snapshot publishing |
| `test-release-publisher` | `role-maven-consumer`, `role-release-publisher` | Confirm download and release publishing |
| `test-repository-maintainer` | Scoped repository administration role | Confirm admin rights on assigned repositories only |

Do not share a single account across multiple testers, as it makes it difficult to determine which role produced the effective permissions. Do not use the `admin` account to represent normal users: broad administrative rights will make every positive test pass and hide role misconfigurations.

Before running tests, log in with each account and record its assigned roles. Check both nested roles and previously granted broad roles. If an account already belongs to a general permission group, include those permissions in the test evaluation; you cannot evaluate a newly added role in isolation while ignoring existing permissions.

## 5. Test allowed and denied permissions

Run both types of tests. Positive tests prove the account can perform its required actions; negative tests prove the account cannot exceed its assigned scope. Use clearly identifiable test artifacts and repositories containing no real release data.

| Account | Action | Expected result |
|---|---|---|
| `test-consumer` | Browse and download artifacts from `maven-public` | Allowed |
| `test-consumer` | Upload to `maven-snapshots` | Denied |
| `test-consumer` | Upload to `maven-releases` | Denied |
| `test-snapshot-publisher` | Download from `maven-public` and upload to `maven-snapshots` | Allowed |
| `test-snapshot-publisher` | Upload to `maven-releases` | Denied |
| `test-release-publisher` | Download from `maven-public` and upload to `maven-releases` | Allowed |
| `test-release-publisher` | Upload to `maven-snapshots` if not granted that right | Denied |
| Publisher | Edit or delete released artifacts | Denied unless the role includes `edit` or `delete` |
| Consumer or publisher | Create users, edit roles, or modify repository configuration | Denied |

Execute in the following sequence:

1. Log in using the account under test in an isolated browser session. Do not reuse an active admin session.
2. Open the repository browse view and locate a known artifact. Record whether listing and direct file download succeed.
3. Use a Maven, npm, or Docker client to test operations matching the repository format. For example, consumer attempts install or pull; publisher attempts publish or push to the appropriate hosted repository.
4. Attempt the same write operation against a repository outside the role's scope. For example, snapshot publisher attempts upload to the release repository.
5. Test sensitive operations such as edit, delete, and configuration changes using a test artifact. Do not delete or overwrite artifacts needed for ongoing permission checks.
6. Log out completely and test anonymous access in a private window. Verify which endpoints allow public reads and which require authentication.
7. Repeat the tests after modifying any role or privilege to confirm effective permissions changed as intended.

For Maven, test downloading an existing file through the group repository URL and uploading a test file to the hosted repository. For npm, test `install` with the read account and `publish` with the publish account. For Docker, test `pull` and `push` with the respective accounts. Client commands must target the exact endpoint and repository; a single successful login to Nexus does not prove permissions across all repositories.

HTTP responses such as `401` or `403` help distinguish authentication errors from authorization errors, though conclusions should not rest solely on status codes. Responses also depend on the endpoint, repository, client, and configuration. Cross-check client messages, Nexus logs, the active account, and assigned privileges to determine the cause.

## 6. Test anonymous access and cumulative permissions

If anonymous access is enabled, unauthenticated requests may inherit permissions from the anonymous role. Test access from an unauthenticated session or a client omitting credentials. If repositories are internal-only, confirm anonymous users cannot read or browse contents outside policy. If public repositories exist, confirm anonymous access reaches only the intended scope.

When a user holds multiple roles, verify both allowed actions and out-of-scope actions. For example, `test-snapshot-publisher` might receive read permissions from `role-maven-consumer` and snapshot upload permissions from `role-snapshot-publisher`. If this user is also assigned a broad role granting release upload permissions, the release upload test will succeed even though the snapshot publisher role lacks that privilege. When this happens, trace all direct roles, nested roles, and anonymous permissions before changing configuration.

To test a single role accurately, use a test account holding only that role and no additional roles. Then also test the real role combination used by people or pipelines. These two tests answer different questions: what the individual role grants, and what effective permissions the real identity holds.

## 7. Troubleshoot deviations from the matrix

- **User can read but cannot browse:** check `browse` and `read` privileges, the repository URL, and how the client accesses content.
- **User can browse but cannot download:** check `read` on the exact repository and effective permissions across roles.
- **Upload is denied:** verify the endpoint is a hosted repository, format and repository name match, the role includes `add`, and the client authenticates as the intended user.
- **User can upload to an out-of-scope repository:** search for broad roles, wildcard privileges, nested roles, or directly assigned privileges expanding scope.
- **User can delete or edit content unexpectedly:** review `delete`, `edit`, and repository admin roles; remove unnecessary privileges and re-run both positive and negative tests.
- **Unauthenticated access still succeeds:** check the anonymous access setting and privileges in the anonymous role.
- **UI results differ from client results:** verify the user, login session, endpoint, and repository used by each test; inspect Nexus logs to trace actual requests.

After applying fixes, log out and log back in to avoid confusion from stale authentication sessions. Re-run all relevant test cases, especially negative tests. Mark verification complete only when allowed actions still succeed and out-of-scope actions are blocked.

## 8. Store verification evidence

Record the test timestamp, Nexus version, repository and format, test account names, effective roles, actions executed, expected results, actual results, and relevant log traces or status codes. Do not store passwords, tokens, or credentials in reports.

Keep the test matrix alongside operational runbooks so it can be re-run after changing users, roles, privileges, repositories, or anonymous settings. For CI/CD accounts, run read and publish checks using the pipeline's actual service account in a test environment before rolling permission changes into release workflows.

Authorization verification is complete only when each user group can perform its assigned duties, out-of-scope actions are denied, and results are recorded. Whenever repositories, roles, or pipelines change, re-run affected test cases to preserve the intended access boundaries.
