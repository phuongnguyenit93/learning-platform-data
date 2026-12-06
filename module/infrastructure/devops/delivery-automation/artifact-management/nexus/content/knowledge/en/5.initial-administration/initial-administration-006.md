# Creating a Least-Privilege Trial Account in Sonatype Nexus Repository

## 1. Objective: One Test Account, One Clear Purpose

Sonatype Nexus Repository manages and distributes artifacts across CI/CD pipelines. Users may read dependencies from **proxy/group repositories**, download releases from **hosted repositories**, or push packages and images to internal registries. Those actions do not require the same permission level.

When first setting up Nexus, a common mistake is using the `admin` account for everything, or assigning a role with access across all repositories to someone who only wants to test downloading a library. That approach allows test actions to accidentally impact release versions, delete artifacts, or alter settings.

This lesson in the **Initial Administration** section walks through creating **a local trial account permitted only to read artifacts in one chosen Maven hosted repository**. It serves as a representative example of **least privilege** in Nexus; once you understand creating and verifying a role, you can apply the same pattern to npm, Docker registries, or CI/CD accounts as needed.

### Expected Outcomes

- Explain the relationship between **user → role → privilege → repository/action**.
- Specify the target repository to read, permitted actions, and actions that must be blocked.
- Create a role holding only necessary privileges and assign it to a separate user.
- Verify sign-in, artifact downloads, and out-of-scope access denial without altering real data.
- Know how to handle passwords, cumulative privileges, anonymous access, and account revocation after testing ends.

> **Assumptions:** Examples assume Nexus Repository 3 with admin UI **Administration → Security → Roles/Users**, a Maven 2 repository named `maven-releases`, and HTTPS endpoint `https://nexus.example.org`. Repository names, UI labels, APIs, and exact privilege names can vary by version and configuration. Verify against your live instance before acting; all `example.org` values are placeholders.

## 2. Nexus Authorization Model

In Nexus, permissions are normally granted through **roles** containing one or more **privileges**. Users can hold one or more roles; roles can also include other roles. Effective permissions equal the union of all assigned roles, including nested roles.

```mermaid
flowchart TD
    U["User: nexus-demo-reader"] --> R["Role: role-demo-maven-readonly"]
    R --> P1["Privilege: maven-releases / read"]
    R --> P2["Privilege: maven-releases / browse (optional)"]
    P1 --> A["Download approved artifacts"]
    P2 --> B["Browse repository contents in UI"]
    W["Do not grant add / edit / delete / admin"] -.-> R
```

Components to distinguish:

| Component | Meaning | Example in This Lesson |
| --- | --- | --- |
| **User** | Identity that signs in and performs operations | `nexus-demo-reader` |
| **Role** | Bundle of privileges or nested roles assignable to users | `role-demo-maven-readonly` |
| **Privilege** | Permission to perform one action type on a defined target/scope | `nx-repository-view-maven2-maven-releases-read` |
| **Repository** | Logical artifact store with its own format and type | `maven-releases` (Maven 2 hosted) |
| **Action** | Specific operation such as browse, read, add, edit, delete | Trial account needs only `read`; may need `browse` for UI testing |

Common actions:

| Action | Typical Effect | Needed for a Download-Only Account? |
| --- | --- | --- |
| **browse** | Browse content listings in supported tools/UI screens | Only when UI listing access is required |
| **read** | Read/download repository content | **Yes** |
| **add** | Add new content | **No** |
| **edit** | Modify existing content per format and policy | **No** |
| **delete** | Delete content | **No** |
| **admin** or other administrative privileges | Modify config, policies, users, permissions, tasks | **No** |

Repository-view privilege names in Nexus 3 typically follow the structure:

```text
nx-repository-view-<format>-<repository-name>-<action>
```

For Maven 2 and repository `maven-releases`:

```text
nx-repository-view-maven2-maven-releases-read
nx-repository-view-maven2-maven-releases-browse
```

Note: these are **sample privilege names following a common convention**, not a guarantee they appear verbatim on every version or setup. Always pick privileges actually listed in your UI and check the target repository's format and type.

**Do not grant** broad permissions such as `nx-all`, security admin privileges, repository-admin privileges, wildcards across all repositories, or built-in admin roles just for convenience. Because roles are additive, a narrow read role **cannot revoke** write privileges a user inherits from another role.

## 3. Lock Down Access Scope Before Creating the User

Before clicking create, draft a small permission spec. The account purpose should answer: who uses it, why, reading from where, until when, and who owns revoking it.

| Attribute | Recommended Lab Configuration |
| --- | --- |
| User ID | `nexus-demo-reader` |
| Account type | Local user strictly for practice, separate from `admin` |
| Purpose | Verify downloading an existing Maven artifact |
| Repository | `maven-releases`, Maven 2 hosted |
| Required permissions | `read` on that repository |
| Optional permissions | `browse` on the same repository if UI browsing is needed |
| Excluded permissions | `add`, `edit`, `delete`, admin rights, other repository rights |
| Expiration | Duration of practice session with an accountable owner; disable/delete afterward |
| Authentication | Dedicated, securely managed password; HTTPS access only |

Identify **one existing artifact** upfront as a sample, for example (illustrative path only):

```text
https://nexus.example.org/repository/maven-releases/
  com/example/demo/1.0.0/demo-1.0.0.pom
```

When using it, put the URL on **one line** and substitute a real asset in Nexus. If the repository does not contain the artifact, an HTTP 404 does not prove the user lacks permissions; the file simply might not exist. You do not need to create a repository or upload a new artifact just to prove read access if a suitable non-sensitive asset already exists.

### 3.1. Why Choose a Hosted Repository?

Hosted is where the organization stores published artifacts. Picking a hosted repository lets you observe the direct relationship between read privileges and the target asset.

In common Maven setups, developers often read via a **group** (such as `maven-public`) aggregating hosted and proxy repos. That case requires inspecting **group endpoint** privileges and effective permission behavior for your Nexus version/configuration. Do not automatically assume a role reading `maven-releases` behaves identically against `maven-public` or vice versa; always test the exact URL clients call.

### 3.2. Prerequisites to Verify First

The administrator prepares:

1. Confirm `maven-releases` exists, is online, and has the expected format.
2. Confirm a non-sensitive test artifact exists; record its exact download path.
3. Confirm Nexus serves over HTTPS with appropriate firewall/reverse-proxy rules.
4. Check whether **anonymous access** is enabled, as unauthenticated access can skew permission tests.
5. Identify an administrator authorized to create roles and users; never hand `admin` to someone who only needs to test downloading a package.
6. If using a local user, confirm the **Nexus local** authentication realm is active under realms/authentication settings; menu names depend on Nexus version.

## 4. Step 1: Create a Minimal Read Role

Sign in with an **authorized administrative account** and open Administration (gear icon, depending on UI version).

Illustrative workflow:

1. Open **Security → Roles**.
2. Select **Create role** (or equivalent); for a local Nexus role, choose the local role type matching your system.
3. Set **Role ID** to `role-demo-maven-readonly` and a short description: "Read-only Maven releases for practice lab; revoke after session."
4. Under **Privileges**, add `nx-repository-view-maven2-maven-releases-read`.
5. If the user needs to browse repository trees in the UI, also add `nx-repository-view-maven2-maven-releases-browse`. If testing solely via direct URLs, `read` alone keeps scope narrower.
6. Check inherited **Roles**: the demo role must not inherit administrative, wildcard, or unrelated broad roles.
7. Save the role and review the assigned privilege list.

Example final mapping when **only downloading artifacts with curl** without UI browsing:

| Role | Privilege | Purpose |
| --- | --- | --- |
| `role-demo-maven-readonly` | `nx-repository-view-maven2-maven-releases-read` | Allows downloads from the selected Maven hosted repo |

If trainees need to locate files in the Nexus UI, add `...-browse` as needed. Granting `browse` does not imply `read`; the two actions serve distinct purposes.

Do not select any of these privileges for this lab: repository create/delete, blob store configuration, task creation, viewing/editing security settings, user/role creation, component editing, or asset deletion. Those belong strictly to administrative or dedicated service roles.

### 4.1. Scoping by Content with a Content Selector

Some environments need read access limited to **only one namespace** in a shared repository, such as Maven paths starting with `com/example/training/`. Where supported by your Nexus version/edition, administrators can use a **content selector** to build a content-filtered privilege.

Illustrative expression example:

```text
path =^ "/com/example/training/"
```

In Nexus, selector syntax and semantics must be verified against documentation and the selector preview/test tool in your running version; actual paths, formats, repository types, and APIs can affect behavior. Do not assume adding a selector restricts a user if that user still holds another role granting read access to the **entire repository**. Cumulative permissions from other roles still broaden access. For a first exercise, a dedicated repository is clearer and easier to verify.

## 5. Step 2: Create a Dedicated Local User for the Lab

In the admin UI, navigate to **Security → Users** and create a **local user** if permitted by system policy.

Common fields:

| Field | Example | Notes |
| --- | --- | --- |
| User ID | `nexus-demo-reader` | Clear identifier; avoid colliding with real users |
| First/Last name | Demo / Reader | Helps identify the trial account |
| E-mail | Valid test address managed by the organization | Do not use a random external person's address |
| Password | Strong value unique to this account | Enter via secured UI; store in secret manager if needed |
| Status | Active during the practice session | Disable immediately once no longer needed |
| Roles | `role-demo-maven-readonly` | Do not attach admin or broad roles |

After creation, review the user's details and directly assigned roles. If the system auto-assigns default roles or maps roles from an identity source, inspect **effective permissions after inheritance** rather than reading only one line in the Roles field.

Credential hygiene principles:

- The trial account must have its own password; never reuse the admin password.
- Never place passwords in shell command arguments, committed `pom.xml` or `settings.xml` files, tickets, or CI logs.
- Never share raw credentials in screenshots or lab handouts.
- If graduating to machine-to-machine integration, use Nexus-supported tokens and a secret manager with appropriate scope and lifecycle; never promote a trainee account's credentials into production.
- Disable the user immediately if credentials leak or permissions are found to be too broad.

**Identity provider note:** if your organization uses LDAP, SAML, OIDC, or another external identity mechanism supported by your edition/config, role mapping for external users differs from local users. This lesson intentionally uses a local user to make the user–role–privilege relationship transparent.

## 6. Step 3: Verify Read Permissions Safely

Verification should include a **positive case** (reading the permitted artifact), a **negative case** (blocked from reading an out-of-scope artifact), and a **configuration check** (no write or admin rights). Seeing the role in the UI alone is insufficient proof of effective permissions.

### 6.1. Test Downloading an Existing Asset

On a test machine with `curl` and HTTPS connectivity to Nexus, use the **exact URL of a real artifact**:

```bash
curl --user nexus-demo-reader \
  --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  'https://nexus.example.org/repository/maven-releases/com/example/demo/1.0.0/demo-1.0.0.pom'
```

`curl --user nexus-demo-reader` normally prompts interactively for the password when only the username is supplied, keeping the password out of the command line and shell history. On Windows PowerShell, call `curl.exe` instead of the `curl` alias if parameters conflict. Replace the illustrative URL with a real path.

If HTTP **200** is returned and the artifact downloads cleanly, the read test passes. In the example, `--output /dev/null` discards content. For deeper byte-level verification in advanced testing, save to a temporary file in an isolated workspace, verify its checksum against trusted metadata, and delete the temp file cleanly.

If Nexus uses an authentication mechanism other than Basic Auth, use a supported client method. Never pass `curl -k` to bypass TLS certificate validation in standard exercises.

### 6.2. Test Against an Out-of-Scope Repository

Pick an **existing asset URL** in a repository the demo user **does not have access to**, such as `maven-snapshots`. Substitute an actual asset from your environment:

```bash
curl --user nexus-demo-reader \
  --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  'https://nexus.example.org/repository/maven-snapshots/com/example/demo/1.1.0-SNAPSHOT/demo-1.1.0-SNAPSHOT.pom'
```

The snapshot path above is illustrative; real snapshot URLs may carry timestamped filenames. If the tested endpoint is public or the asset does not exist, the test does not prove authorization boundaries. Combine HTTP tests with **role inspection** and anonymous policy checks.

The expected outcome is that the user cannot access out-of-scope content. Depending on Nexus and reverse-proxy configuration, the response may be **403**, **401**, or a masked **404**. Never deduce exact root cause from a single HTTP status code alone.

### 6.3. Compare Against Unauthenticated Access

To rule out the possibility that read access actually came from anonymous access:

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  'https://nexus.example.org/repository/maven-releases/com/example/demo/1.0.0/demo-1.0.0.pom'
```

If **both authenticated and unauthenticated requests succeed**, the repository may be exposed via anonymous access or an intermediary layer. That **does not prove the newly granted role took effect**. Inspect anonymous access settings, proxies, caches, and policy, and retest against a properly protected repository/asset.

### 6.4. Confirm Absence of Write, Delete, and Admin Rights

For a read-only account, inspect **Security → Roles/Users** as an admin and ensure the user has no `add`, `edit`, `delete`, admin privileges, or inherited broad roles. You may also sign in as the test user to verify admin features are unavailable.

**Do not try deleting real artifacts or uploading a package to a release repo just to test rejection.** If you need to test write denial for acceptance criteria, use a dedicated sandbox repository with approved dummy data and reversible operations, checking logs, outcomes, and effective permissions. The read checks above do not alter repository state.

### 6.5. Interpreting HTTP Status Codes

| Symptom | Possibilities to Check | Next Step |
| --- | --- | --- |
| 200 on an asset in a permitted repo | Read permission works, or content is open publicly | Test unauthenticated to distinguish; verify checksum if needed |
| 401 | Wrong/missing credentials, realm, or auth mechanism | Check user active status, password/token, auth config, logs |
| 403 | Authenticated but unauthorized, or blocked by policy | Check privileges, inherited roles, group/hosted endpoint |
| 404 | Wrong path or version; occasionally hidden resource | Verify asset exists using an authorized account; check download URL |
| 30x | Reverse-proxy redirect or endpoint rewrite | Check `Location` and HTTPS; never auto-forward secrets to unexpected hosts |
| 5xx | Nexus, storage, proxy, or upstream error | Check logs, repository status, backend, and network connectivity |

## 7. Distinguishing Read Trial Rights from CI/CD Publish Rights

When rolling out Nexus for Maven, npm, and Docker, each client type has distinct needs. Never expand a demo account into a shared pipeline service account.

| User / Application | Need | Appropriate Permission Scope |
| --- | --- | --- |
| Maven download tester | Download a JAR/POM | `read` on a specific hosted or group endpoint; `browse` if UI needed |
| Maven/npm developer | Resolve dependencies from hosted + proxy | `read` on approved repositories/groups; no publish rights by default |
| CI Maven release publisher | Deploy tested release versions | Required write privileges on `maven-releases` hosted, scoped by format/repo and redeploy policy |
| CI npm publisher | `npm publish` internal packages | Publish rights on `npm-hosted` per actual protocol actions |
| CI Docker pusher | Push images to Docker hosted | Appropriate write rights on Docker hosted, proper connector endpoint and TLS; may need combined read/add/edit |
| Runtime / production | Pull approved packages/images | `read` on target registry/repository; no delete or config rights |

For publishing operations, required privileges can vary by **format**, Nexus version, and client behavior (for example, some push workflows require `add`, `edit`, and/or `read`). Always measure requirements against real CI workflows in a test environment rather than cloning a Maven read-only role and enabling all actions across all repositories.

If your organization uses **content selectors** to restrict namespaces, group/proxy resolution and overlapping privileges can affect effective access. Least privilege is always determined from the **exact endpoints and actions** a client requires, then verified by testing.

## 8. Common Issues When Creating Trial Accounts

### 8.1. User Can Still Download Every Package Despite a Single-Repo Read Role

**Possible causes:** user holds another broad role, nested roles, wildcard privileges, anonymous access is enabled, or the client is hitting an unintended endpoint/registry.

**Resolution:** audit all effective roles and test against an actually protected resource. Compare authenticated vs. anonymous requests and check URLs and reverse proxies.

### 8.2. Has `browse` Yet File Download Is Denied

**Cause:** `browse` does not equal `read`. In many configurations, users can view listings without permission to read bytes.

**Resolution:** add `read` strictly for the required repository or path and retest the artifact URL.

### 8.3. Has `read` Yet UI Does Not Show Content Tree

**Cause:** UI browsing can require the `browse` privilege or corresponding UI view permissions.

**Resolution:** test direct URL download first, then add `browse` if the lab actually requires UI navigation.

### 8.4. User Cannot Sign In Despite Existing

**Possible causes:** account disabled, wrong password, authentication realm disabled/misconfigured, duplicate User ID across realms, or external policy block.

**Resolution:** verify Active status, realms, auth logs, and supported password reset flows; avoid repeatedly guessing passwords on real accounts.

### 8.5. Account Reads Hosted Directly, Yet Maven via Group Fails

**Cause:** client targets `maven-public` while permissions were granted only on `maven-releases`, or group members do not match expectations.

**Resolution:** check URLs in `settings.xml`/CI, verify group/members, grant least-privilege access on the **endpoint the client actually calls**, and test with an existing asset.

### 8.6. Permissions Updated, Yet CLI Still Gets 401/403

**Possible causes:** client uses stale credentials in Maven `settings.xml`, npm `.npmrc`, Docker credential store, reverse-proxy cache, or authenticates as a different user than updated.

**Resolution:** inspect credential sources safely without printing secrets in logs; confirm the exact user and endpoint. For Docker, also check repository connectors, hostnames, and TLS.

## 9. Lifecycle of a Practice Account

Even a low-privilege account needs an accountable owner and an expiration date. Simple lifecycle:

1. **Log the request:** who uses it, purpose, repository, actions, expiration.
2. **Create a narrow role:** only required privileges, inheriting no broad roles.
3. **Create the user:** dedicated credentials, never reusing admin credentials.
4. **Verify:** permitted asset reads succeed; blocked resources fail; check anonymous and other roles.
5. **Monitor during use:** watch auth logs, authorization errors, and role changes per policy.
6. **Retire:** disable the user as soon as it expires, revoke related tokens/secrets if any, and delete the demo user/role once no dependencies remain and retention policy permits.

Never delete repositories or artifacts just because a demo account ended: **access permissions** and **artifact lifecycle** are separate concerns. If a role is shared with other principals, verify dependent users before deleting the role.

For long-lived CI/CD integration accounts, replace ad-hoc lab steps with formal service-account provisioning, secret management, rotation, and monitoring policies. Avoid sharing one service account across all pipelines, as it obscures accountability and widens incident blast radius.

## 10. Self-Check Exercises

**Scenario A.** You create `role-demo-maven-readonly` with `nx-repository-view-maven2-maven-releases-read`, yet the user also receives `nx-all` from another role. Is the user restricted to read-only?

**Answer:** No. Effective permissions are cumulative across roles. Remove the broad role and check inheritance before treating the user as read-only.

**Scenario B.** A user can download artifacts by URL yet cannot see the file tree in the UI. Should you grant repository admin permissions?

**Answer:** No. First check if the user actually needs UI browsing. If so, grant `browse` scoped to that repository; never grant admin permissions.

**Scenario C.** An unauthenticated request also downloads the artifact the demo user just downloaded. Can you conclude the read role works properly?

**Answer:** Not yet. The repository may allow anonymous reads. Compare policies and roles and test against a protected resource to verify role enforcement.

**Scenario D.** CI wants to reuse the demo account for `npm publish` or `docker push` to reduce account count. What should change?

**Answer:** Create dedicated service accounts and roles tailored to the exact format, hosted repository, and publish actions, with secrets managed per CI standards. Keep the demo account read-only for read testing.

**Scenario E.** Requesting a URL in an out-of-scope repository returns HTTP 404. Does this guarantee the system denied access due to missing permissions?

**Answer:** No. It could be a wrong path, missing file, different repository, or intentional resource hiding. Confirm the asset exists using an authorized account and correlate logs/permissions.

## 11. Completion Checklist

- [ ] Selected one existing repository and non-sensitive existing asset.
- [ ] Demo role includes minimal `read` privilege, and `browse` only if needed.
- [ ] Demo user assigned only the intended role, receiving no admin/wildcard rights via other roles.
- [ ] Passwords or tokens do not appear in Git, logs, or shared examples.
- [ ] Tested reading the permitted asset via real URL and compared against anonymous access.
- [ ] Confirmed absence of write, delete, admin rights, and out-of-scope access.
- [ ] Recorded accountable owner and deadline to disable/revoke the trial user.

**Conclusion:** In Sonatype Nexus Repository, grant permissions tailored to each user's or pipeline's purpose. For an initial lab, one local user needs only a single repository-scoped read role. Creating the account is step one; **verifying effective permissions and retiring it afterward** is what puts least privilege into practice.
