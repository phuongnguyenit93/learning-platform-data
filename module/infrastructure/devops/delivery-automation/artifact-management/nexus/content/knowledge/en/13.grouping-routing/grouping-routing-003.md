# Distinguishing Group Access Permissions from Direct Member Access in Nexus Repository

## 1. Context: One Artifact, Two URLs, Two Outcomes

In **Sonatype Nexus Repository**, **group repositories** often act as the single entry point for Maven, Gradle, npm, or Docker to download dependencies from multiple **hosted** and **proxy repositories**. Thanks to groups, developers do not have to configure each repository individually; administrators can update membership, lookup order, and upstreams without modifying dozens of pipelines.

However, groups also establish a **critical authorization rule**:

> **Permissions granted on a group allow access to member content through the group endpoint, including nested members; they do not automatically grant access to a member's direct endpoint.**

For example, user `dev-a` only has `read` permission on `maven-team-a`. This group contains `team-a-releases` and `maven-central`. The user can download a JAR residing in `team-a-releases` via:

```text
GET https://nexus.example.com/repository/maven-team-a/com/acme/team-a/sdk/1.2.0/sdk-1.2.0.jar
```

Yet when calling the direct URL:

```text
GET https://nexus.example.com/repository/team-a-releases/com/acme/team-a/sdk/1.2.0/sdk-1.2.0.jar
```

this user is **not automatically permitted to read**. Without another privilege granting direct access, the request is denied. Conversely, if a user has direct read permission on a member but lacks read permission on the group, you cannot infer they are allowed to use the group URL.

**Why does this matter?** Accidentally placing a confidential repository into a widely readable group can expose confidential artifacts through the group **even though users cannot download directly from that repository**. This is an intentional consequence of group permissions, not a "member permissions always override to block" mechanism as many people assume.

### Learning Objectives

After this lesson, you can:

1. Describe how a group repository locates components and how group permissions apply to **direct and transitive members**.
2. Distinguish `read`, `browse`, `add`, `edit`, `delete`, and repository admin privileges.
3. Predict outcomes when users call a **group URL** or **member URL** with different roles.
4. Design separate groups per user audience to prevent exposing internal repositories.
5. Test permissions via API/Maven, npm, and Docker clients, separating permission errors from group order, URL, or cache issues.
6. Recognize security advisories previously published by Sonatype regarding group/member permissions and apply appropriate patches.

> **Scope:** Applies to Sonatype Nexus Repository 3 in artifact/CI-CD pipelines. Repository names, URLs, and users are examples. Format-specific features, editions, or Nexus Cloud may behave differently; verify against documentation and your deployed version before changing production permissions.

## 2. How Does a Group Repository Actually Work?

A **group repository** combines repositories of **compatible formats** into a single download endpoint. Members can be hosted, proxy, or another group where format and configuration allow. Maven example:

```mermaid
flowchart TD
    C["Maven / Gradle / CI"] -->|"GET /repository/maven-team-a/..."| G["maven-team-a<br/>group"]
    G -->|"1. search first"| H["team-a-releases<br/>hosted"]
    G -->|"2. search next"| P["maven-central<br/>proxy"]
    P --> UP["Maven Central upstream"]
    CI["Publisher CI"] -->|"PUT /repository/team-a-releases/..."| H
```

**Member order** matters: when members contain the same coordinate/path, higher-priority members can determine which copy the group returns. Authorization and lookup order are **two independent dimensions**. A user may be permitted to read a group yet still receive an unexpected artifact if group member order or caching is misconfigured.

### 2.1. Three URL Layers

| Type | NXRM3 example | Purpose |
|---|---|---|
| Group endpoint | `/repository/maven-team-a/` | Download dependencies from multiple members |
| Hosted member endpoint | `/repository/team-a-releases/` | Direct download when permitted; typically also the publish target |
| Proxy member endpoint | `/repository/maven-central/` | Direct download via proxy when permitted |

The endpoint name after `/repository/` is determined by Nexus configuration. If deployments use a reverse proxy or context path, public paths must be adjusted accordingly. Docker uses its own registry routing; Maven URL patterns cannot be applied verbatim to Docker images.

### 2.2. A Group Is Not a Copy of Its Members

A group does not replicate every artifact into a separate blob store and enforce permissions on that copy. Downloads via a group actually retrieve member data according to current order/routing. Therefore:

- Editing group **membership/order** can immediately change the set of content users can read via the group URL.
- Removing a member from a group **does not delete artifacts** stored inside that hosted/proxy member.
- Granting read access on a member **does not grant read access on the group**.
- Granting read access on a group makes member content accessible **via the group**, even if users cannot call the member URL directly.

## 3. Core Rule: Group Permissions Apply Along the Request Path

According to Sonatype's **Privileges** and **Repository Types** documentation:

1. A user granted `read`/`browse` on a group can perform those actions against **member content** when requests **go through the group endpoint**.
2. This permission applies to both **direct and transitive members**, meaning members inside nested groups can also be accessed through the parent group.
3. **Group permissions do not grant direct access to a member endpoint.** Direct requests require a valid privilege for that member, or another broader privilege that permits it.
4. Permissions are evaluated per **endpoint and privilege** used in the request. You cannot look solely at the repository holding the blob to conclude whether a user can download it.

### 3.1. Three-Account Matrix

Suppose we have:

```text
maven-team-a (group)
  - team-a-releases (hosted)
  - maven-central   (proxy)

URLs to test:
  Group : /repository/maven-team-a/...
  Member: /repository/team-a-releases/...
```

And lab users:

| User / role | `read` on group | `read` on member | GET via group | Direct member GET |
|---|---:|---:|---|---|
| `group-reader` | Yes | No | **Allowed** if artifact exists | **Denied**, unless granted elsewhere |
| `member-reader` | No | Yes | **Not automatically allowed** | **Allowed** if artifact exists |
| `both-reader` | Yes | Yes | **Allowed** | **Allowed** |
| `no-reader` | No | No | **Denied** | **Denied** |

These outcomes assume **successful authentication**, valid version/URL, existing artifact, no extra privileges, no restricting content selector, no accidental anonymous role grant, and no network errors. Some endpoints return HTTP **401, 403, or 404** when denying access; do not rely solely on the HTTP code to diagnose the cause without inspecting logs and permissions.

### 3.2. Nested Groups

```mermaid
flowchart TD
    GA["team-a-public<br/>parent group"] --> GH["team-a-internal<br/>child group"]
    GA --> MC["maven-central<br/>proxy"]
    GH --> HR["team-a-releases<br/>hosted"]
    GH --> HS["team-a-snapshots<br/>hosted"]
```

If a user has read permission on `team-a-public`, under the group permission model they can read content from `team-a-releases` and `team-a-snapshots` **via the `team-a-public` URL**, even without direct permissions on those two hosted members. Never treat a child group or direct member permissions as a "final barrier" against users who already hold read access to the parent group.

### 3.3. Nexus Privileges Are Additive Grants, Not Deny Rules

Nexus uses **role-based access control (RBAC)**. Privileges attach to roles, and roles attach to users/groups. A user with multiple roles receives the **union of granted permissions**.

Example:

```text
Role A:
  nx-repository-view-maven2-maven-team-a-read

Role B:
  nx-repository-view-maven2-*-read

User with both roles:
  Role A cannot "revoke" the wildcard privilege granted by Role B.
```

Thus, if a user downloads directly from a member "even though the role I checked only granted group read," inspect **all roles, wildcard privileges, and anonymous access** for that account. A narrow privilege never restricts a broader privilege granted in another role.

Sources: [Privileges](https://help.sonatype.com/en/privileges.html), [Repository Types](https://help.sonatype.com/en/repository-types.html), [Access Control](https://help.sonatype.com/en/access-control.html).

## 4. Understanding Actions and Privilege Types

Reading artifacts, browsing directory trees, and administering repository configurations are distinct capabilities.

| Action / privilege | Typical meaning | Group considerations |
|---|---|---|
| `read` in `nx-repository-view` | Download artifact content via repository URL | Group read allows downloading member content **through the group** |
| `browse` in `nx-repository-view` | View content via Browse/tree per permissions | Does not imply ability to download JARs; Browse may require permissions on intermediate folders |
| `add` in `nx-repository-view` | Add new artifacts to a writable repository | Should be granted directly to the hosted publish target; do not assume groups accept publishes |
| `edit` in `nx-repository-view` | Modify existing content when format/policy allows | Does not bypass deployment policies or turn a group into a hosted repo |
| `delete` in `nx-repository-view` | Delete content if permitted | Restrict to operators; do not grant broadly on groups |
| `nx-repository-admin-...` | View/edit/create/delete **repository config** per action | Especially sensitive for **adding/editing group membership** |
| `nx-search-read` | Allows using Search per running version's behavior | Does not imply permission to download all artifacts |

Example privilege names (vary by repository/format):

```text
nx-repository-view-maven2-maven-team-a-read
nx-repository-view-maven2-maven-team-a-browse
nx-repository-view-maven2-team-a-releases-add
nx-repository-view-maven2-team-a-releases-read
nx-repository-admin-maven2-maven-team-a-edit
```

**Critical distinction:** `nx-repository-view-...-edit` permits editing **content** per format/policy; `nx-repository-admin-...-edit` controls editing **repository configuration**, including changing group membership. Do not accidentally grant group admin privileges to users who only need to read dependencies.

In Nexus versions where search/browse rules changed, `nx-search-read` and `browse` may be needed for UI search; verify behavior for your running release. Sonatype notes that starting in **3.76.0**, search/browse no longer requires granting `read` download as in some 3.57–3.75 versions, so avoid granting download access just so users can look up metadata.

Sources: [Privileges](https://help.sonatype.com/en/privileges.html), [Creating Repositories](https://help.sonatype.com/en/creating-repositories.html).

## 5. Dangerous Case: Private Member Inside a Public Group

Suppose the Security team has `security-private` (hosted) holding internal packages, with direct read granted only to Security. An administrator adds this repo into `maven-public`, which all developers can read.

```mermaid
flowchart LR
    ALL["All developers<br/>read maven-public"] --> PUB["maven-public<br/>group"]
    PUB --> CENTRAL["maven-central<br/>proxy"]
    PUB --> SEC["security-private<br/>hosted / restricted"]
    SOC["Security team only"] -->|"direct read"| SEC
```

**Result:** Developers without direct read on `security-private` can still download its artifacts **through the group**. A repo labeled "private" or given a restricted direct role **is no longer private** to accounts allowed to read a group containing it.

This is **by-design group authorization behavior**; do not rely on a "deny" permission on the member hoping to override group permissions. Nor does reordering members ensure security: if an artifact is absent from earlier members, the group can search subsequent members.

### 5.1. Designing Groups by Visibility Scope

A Sonatype-recommended pattern is creating **per-team groups** to bound which members each group can see:

```text
common-dependencies (group)
  ├── maven-central (proxy)
  └── approved-public-libs (hosted)

maven-team-a (group)
  ├── team-a-private (hosted)
  └── common-dependencies (group)

maven-team-b (group)
  ├── team-b-private (hosted)
  └── common-dependencies (group)
```

| Account | Group URL granted `read` | Which private member is visible via group? |
|---|---|---|
| Team A developer | `maven-team-a` | `team-a-private`; does not see `team-b-private` by default |
| Team B developer | `maven-team-b` | `team-b-private`; does not see `team-a-private` by default |
| Shared CI needing only OSS | `common-dependencies` | Only repos inside `common-dependencies` |
| Admin/operator | Per actual permissions | May hold broad rights; always test with a standard account |

**Principle:** If two groups have different confidentiality requirements, never let both read a single group containing all private repositories. A group is a **read-access boundary** along the request path; group partitioning must match data classification.

### 5.2. Balancing Group Count and Performance

Do not mechanically create thousands of groups/members. Large counts complicate administration and increase operational overhead. If fine-grained namespace/path partitioning is needed at scale, consider **content selectors**, repository partitioning architecture, or package namespace redesign after analyzing actual read permissions.

### 5.3. Content Selectors Are Not Deny Rules

Content selectors grant permissions to **a set of paths/namespaces** in a repository. The chain is:

```text
Content selector → Repository content-selector privilege → Role → User/group
```

Illustrative condition intended to scope a Maven namespace:

```text
format == "maven2" and path =^ "/com/acme/team-a/"
```

This is an **illustrative example** to explain the mechanism; it does not guarantee coverage of metadata, parent folders, filenames, and format evaluation details. Before production use:

1. Use the selector **Preview** UI against the exact repository.
2. Test `read` and `browse` with an account holding only the selector privilege, including intermediate directories.
3. Test both the group URL and member URL.
4. Remove any wildcard/unrestricted privileges that could grant broader access.

**Important:** Content selectors **do not revoke permissions** granted by another role. If a user holds full `read` on a group, a selector allowing only Team A on a member cannot restrict that group access. Sonatype recommends **separate private hosted repositories** when the goal is restricting reads of confidential data.

For Docker, selectors add complexity because CLI and REST API map paths differently, including `/v2/` requests. Never copy Maven selector expressions verbatim into a Docker registry.

Sources: [How can I create private repositories in Nexus Repository?](https://support.sonatype.com/hc/en-us/articles/221279107-How-can-I-create-private-repositories-in-Nexus-Repository), [Content Selectors](https://help.sonatype.com/en/content-selectors.html), [Content Selectors and Docker](https://help.sonatype.com/en/content-selectors-and-docker.html).

## 6. Hands-on Lab: One JAR, Two Endpoints

The lab goal is to prove **the request path determines inherited permissions**, not just "which role the user has." Test on Nexus **staging** using a **non-sensitive** artifact without altering production permissions.

### 6.1. Preparing Repositories and Artifact

Create or use three Maven2 repositories on staging:

| Name | Type | Content |
|---|---|---|
| `team-a-releases` | Hosted | Test JAR/POM `com.acme.team-a:hello-lib:1.0.0` |
| `maven-central` | Proxy | Public dependencies |
| `maven-team-a` | Group | Members in order: `team-a-releases`, `maven-central` |

Publish the test artifact using a dedicated CI account with hosted write permission. **Do not use an admin user to test read permissions.** Verify beforehand that the JAR and POM exist when accessed by a principal with valid read rights.

Maven path to the JAR:

```text
com/acme/team-a/hello-lib/1.0.0/hello-lib-1.0.0.jar
```

Two URLs to test:

```text
https://nexus.example.com/repository/maven-team-a/com/acme/team-a/hello-lib/1.0.0/hello-lib-1.0.0.jar
https://nexus.example.com/repository/team-a-releases/com/acme/team-a/hello-lib/1.0.0/hello-lib-1.0.0.jar
```

### 6.2. Creating Lab Roles and Accounts

In **Security → Privileges / Roles / Users** (or the corresponding Nexus One UI area), create:

**Role `lab-group-reader`**

```text
nx-repository-view-maven2-maven-team-a-read
nx-repository-view-maven2-maven-team-a-browse
```

**Role `lab-member-reader`**

```text
nx-repository-view-maven2-team-a-releases-read
nx-repository-view-maven2-team-a-releases-browse
```

Create users `group-only` and `member-only`, each assigned only their respective role. For HTTP GET tests, `read` is the critical privilege. Browse or Search UI may also require `browse` and `nx-search-read`.

Check **Anonymous Access** and the anonymous user's roles. If anonymous can read all repositories, the lab **cannot demonstrate** the difference between group and member access: both URLs may succeed even without direct grants. Remove unwanted wildcard privileges, admin roles, cross-group read roles, or anonymous read in the test environment.

### 6.3. Testing with HTTP GET

On a lab machine with `curl`, in a Bash session:

```bash
export NEXUS_BASE="https://nexus.example.com"
export JAR_PATH="com/acme/team-a/hello-lib/1.0.0/hello-lib-1.0.0.jar"

GROUP_URL="$NEXUS_BASE/repository/maven-team-a/$JAR_PATH"
MEMBER_URL="$NEXUS_BASE/repository/team-a-releases/$JAR_PATH"

# Log in with the lab user, never admin.
export NEXUS_USER="group-only"
read -r -s -p "Nexus password/token: " NEXUS_PASSWORD
printf '\n'

curl --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --output /tmp/group-download.bin \
  --write-out 'group_http=%{http_code}\n' \
  "$GROUP_URL"

curl --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --output /tmp/member-download.bin \
  --write-out 'member_http=%{http_code}\n' \
  "$MEMBER_URL"
```

**What to observe:**

| Principal | Group GET | Direct member GET |
|---|---|---|
| `group-only` (group read only) | Expect 200 | Expect denied; may be 401/403/404 depending on auth/gateway |
| `member-only` (member read only) | Expect denied if no other privileges exist | Expect 200 |

To test `member-only`, change `NEXUS_USER`, enter that account's secret, and rerun both commands. Do not compute checksums on error responses; they may be HTML error pages. Clean up temporary lab downloads after finishing.

The `curl` commands intentionally **omit `--fail`** so 401/403/404 status codes appear in output. In real testing, HTTP 200 must also be paired with the **correct checksum**. A 404 can mean either a missing asset or permission-hiding behavior, so cross-check with an authorized principal before concluding.

### 6.4. Verifying Checksums and Presence

With an account permitted to read via the group:

```bash
sha256sum /path/to/original/hello-lib-1.0.0.jar \
          /tmp/group-download.bin
```

Both SHA-256 values must match, assuming both come from the same build. If group GET returns 200 with a different checksum from the direct member, check for **duplicate coordinates in another member**, group order, and caching. That is not automatically a permissions bug.

### 6.5. Testing Browse and Search Separately

Log into the Nexus UI as `group-only`:

1. Browse the `maven-team-a` tree if the user has `browse` permission.
2. Try browsing `team-a-releases` directly; do not assume it appears just because group access is granted.
3. For Search, check `nx-search-read` and your running version's behavior.
4. If using content selectors, verify **parent folders** in the namespace. A selector matching only files without matching intermediate folders can make Browse appear empty even when direct-path GETs succeed.

**Do not treat "missing from Browse" as proof a file cannot be downloaded**, or "Search shows metadata" as proof it can definitely be downloaded. `read`, `browse`, and `search` are separate checks.

## 7. CI Model: Read via Group, Publish Directly to Hosted

For Team A's CI:

- **Download dependencies** via `maven-team-a` using group `read` permission.
- **Publish releases** to `team-a-releases` using hosted `add` permission plus any extra permissions required for Maven metadata, depending on deployment policy.
- **Never grant** `repository-admin-edit` to pipelines that only deploy; pipelines do not need to edit group membership.

```mermaid
flowchart LR
    CI["Team A CI"] -->|"GET dependencies / group read"| G["maven-team-a group"]
    G --> PUB["maven-central proxy"]
    G --> H["team-a-releases hosted"]
    CI -->|"mvn deploy / hosted add"| H
```

### 7.1. Maven Client Configuration

Example `settings.xml` with a mirror to read dependencies through the group. This fragment goes inside `<settings>`:

```xml
<mirrors>
  <mirror>
    <id>team-a-mirror</id>
    <mirrorOf>*</mirrorOf>
    <url>https://nexus.example.com/repository/maven-team-a/</url>
  </mirror>
</mirrors>
```

When the group requires authentication, **read** credentials live under `servers` with `server.id = team-a-mirror`. In the project/parent POM, the **publish** URL must point to hosted:

```xml
<distributionManagement>
  <repository>
    <id>team-a-publish</id>
    <url>https://nexus.example.com/repository/team-a-releases/</url>
  </repository>
</distributionManagement>
```

In `settings.xml`, add a `server` with ID `team-a-publish` and appropriate **write** credentials. Maven looks up credentials by the **ID of the endpoint** the client connects to, not by the name of the member holding blobs. If the project uses snapshots, also declare `snapshotRepository` pointing to the hosted snapshot repo with the corresponding publish role.

**Conclusion:** The exact same JAR can be **read** with credentials having only group read, yet must be **published** with credentials having hosted write permissions. This is request-path-based authorization.

### 7.2. Gradle, npm, and Docker

In Gradle, `repositories { ... }` is used to **resolve**, whereas `publishing.repositories { ... }` is used to **publish**. The group endpoint should serve reads, and the direct Maven hosted repo should be the write target with separate credentials.

With npm, clients can install packages through `npm-group` and publish directly to `npm-hosted`. Some npm group configurations offer a **Writable Repository** setting to forward writes to a hosted target, though this must be explicitly configured/tested and depends on format support. **Never assume group read permission enables publishing.** Docker also supports writable groups in supported formats; endpoints depend on registry routing rather than Maven-style URLs.

Docker also requires understanding `/v2/` paths, Docker Bearer Token Realm, and how content selectors evaluate differently between CLI and REST API. Never apply Maven selector expressions or Maven URL structures directly to Docker.

Sources: [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html), [Content Selectors and Docker](https://help.sonatype.com/en/content-selectors-and-docker.html).

## 8. Distinguishing Group Membership, Routing Rules, and Security Privileges

| Mechanism | Where it applies | Question it answers | What it does NOT do |
|---|---|---|---|
| **Group membership/order** | Group repository | "Which members are searched and in what order?" | Does not grant direct access to members |
| **Routing rule** | Shared rule attached to a **proxy repository** | "Which paths/namespaces may query upstream?" | Does not replace user privileges or roles |
| **RBAC + content selector** | Security, repositories, and namespaces | "Who can read/write content at which endpoint/path?" | Does not change group member order |

For example, a routing rule blocks `com/acme/private` from being proxied to Maven Central. This controls **upstream traffic** and reduces dependency confusion risks, yet it is **not a deny rule** on a hosted member sharing that namespace. To stop users from reading private packages, design membership and roles properly.

Similarly, if `group-only` is denied when calling a member directly, changing routing rules will not grant direct privileges.

### Same GAV in Two Members

If `com.acme:utils:1.0.0` exists in both `team-a-releases` and `maven-central`:

- The group follows **member order**, potentially returning the hosted copy first.
- Group privileges determine whether the user can download **via the group**.
- Version policies, caches, and metadata can affect what the client receives.
- Direct member URLs are checked against **separate** permissions and may return a different copy.

If the group checksum differs from the direct member checksum, investigate GAV collisions, ordering, and caching; **do not jump to assuming an authorization vulnerability**. Manage namespaces/GAVs to avoid conflicts with public sources.

Sources: [Routing Rules](https://help.sonatype.com/en/routing-rules.html), [Repository Types](https://help.sonatype.com/en/repository-types.html).

## 9. Security Notes and Patches: Group/Member Permissions in 2026

**Distinguish two categories of behavior:**

- **Intended behavior:** users with read access on a group can download member content **through the group endpoint**. Putting a private repository inside a public group is therefore a group/role design mistake, even without any software bug.
- **Authorization vulnerabilities:** in certain older releases, users could perform actions **forbidden by the permission model**, such as adding a member to a group without read/browse permissions on that member, or retrieving internal member metadata via API.

Sonatype published directly relevant advisories:

| Advisory | Disclosed affected range | Fixed in | Security issue |
|---|---|---|---|
| **CVE-2026-113368**, 2026-11-04 | Nexus Repository 3 CE/Pro **3.0.0 to before 3.98.0** | **3.98.0** | Users with **add/edit group repository** permission could add members they lacked read/browse access on, then read member content via the group |
| **CVE-2026-77122**, 2026-09-02 | Nexus Repository 3 CE/Pro **3.38.0 to before 3.96.0** | **3.96.0** | Users with group read/browse but without direct member permission could fetch **member configuration metadata** via API, including proxy remote URLs in some cases |

**CVE-2026-113368 does not mean "group read is a vulnerability."** The flaw was in **modifying membership** when a user should not have been allowed to add a sensitive member to a group. Sonatype states the 3.98.0 patch validates **newly added members**, and does not automatically clean up improperly populated groups created beforehand. Therefore:

1. **Upgrade** affected CE/Pro instances to the patched release or a newer supported version.
2. **Audit existing groups after upgrading**, especially public/team-shared groups containing private members; remove members that group users should not see.
3. Grant `nx-repository-admin-<format>-<group>-add/edit` only to trusted administrators; never grant these to anonymous or read/publish-only CI accounts.
4. Track membership changes under change control; verify users allowed to edit groups are also authorized to read any members they add.

**CVE-2026-77122 differs from artifact downloads.** It involves **metadata about member repository configurations**, not normal group read allowing clients to download blobs through a group. When investigating a user who read a proxy's remote URL via API on an older release, do not assume direct member read was permitted by design.

**Cloud version:** Nexus Repository Cloud follows a different release/patching cadence from self-hosted. Do not apply CE/Pro version numbers in the table to determine whether Cloud is patched; check the security advisories and release notes for your deployment.

Sources:

- [Sonatype Security Advisory – CVE-2026-113368](https://support.sonatype.com/hc/en-us/articles/56599581299987-CVE-2026-113368-Nexus-Repository-3-Group-Repository-Member-Authorization-Bypass-2026-11-04).
- [Sonatype Security Advisory – CVE-2026-77122](https://support.sonatype.com/hc/en-us/articles/54637328224019-CVE-2026-77122-Nexus-Repository-3-Authorization-Bypass-Exposes-Member-Repository-Metadata-2026-09-02).

## 10. Audit Workflow Before Opening a Group to a New Audience

### 10.1. Inventory Relevant Configuration

Before granting read/browse on a group, document:

| Subject | Questions to answer |
|---|---|
| Target group | Name, format, public endpoint, current members, order, any nested groups? |
| Direct/transitive members | Which are private hosted, private proxy, release hosted, snapshot, or public proxy? |
| Permission recipients | Which users/teams/CI will read the group? Is anonymous included? |
| Existing permissions | Which roles, wildcards, `read`/`browse`, and content selectors are already granted? |
| Group admin rights | Who holds `repository-admin-add/edit`? Are any CI accounts or inappropriate users included? |
| Publish flows | Who can write to hosted; are there writable npm/Docker groups or other write paths? |
| Clients | Which endpoints do Maven settings, Gradle repositories, npm registries, and Docker registries use? |
| Version/patches | Nexus CE/Pro/Cloud, installed version, and relevant advisories |

**Do not check only top-level membership:** groups can contain other groups, and group-path permissions extend to **transitive members**. Walk the entire group tree before granting group read to a new audience.

### 10.2. Read-Only Inventory via API

Nexus Repository 3 REST API lists repositories via:

```http
GET /service/rest/v1/repositories
```

Bash example using a service account **permitted to view configuration**:

```bash
NEXUS_BASE="https://nexus.example.com"

curl --fail --silent --show-error \
  --user "$NEXUS_AUDIT_USER:$NEXUS_AUDIT_TOKEN" \
  "$NEXUS_BASE/service/rest/v1/repositories"
```

The general listing may return only name/format/type/url, **not necessarily the full member list**. To inspect a specific Maven group's config, the detail API typically uses a format-specific endpoint:

```http
GET /service/rest/v1/repositories/maven/group/maven-team-a
```

Note that the **format name in the API path** may be `maven`, while privileges use `maven2`. Open OpenAPI/Swagger on your running Nexus instance to confirm exact endpoints and fields (such as `group.memberNames`). Use only an account with configuration-view permissions; never grant full admin just because a standard account got 403.

Never use an API response from a version affected by **CVE-2026-77122** as proof that direct member permissions are valid. Metadata endpoints have their own authorization checks and patch history; **artifact downloads** must be verified via content URLs.

### 10.3. Deliberate Authorization Testing

Before and after membership/role changes, run a test matrix:

| Scenario | Group A GET | Group B GET | Direct Team A member GET | What to confirm |
|---|---|---|---|---|
| Team A developer | Allow | Deny | Deny unless direct privilege granted | Team A accesses only granted namespaces/repos |
| Team B developer | Deny | Allow | Deny | No access via Group A |
| Team A publisher | Allow if resolution needed | Deny | Direct **upload** allowed to target hosted | Publish rights differ from read |
| Anonymous | Per public policy | Per public policy | Denied by default | No unintended public wildcards |
| Audit account | Strictly per assigned role | Strictly per assigned role | Strictly per assigned role | Never use admin as a test principal |

During testing, if the server returns 401/403/404, verify authentication status, content selectors, artifact existence, and logs. Do not assume every denial must return **403**, as registry clients and reverse proxies handle responses differently.

### 10.4. Change and Rollback

1. Snapshot member list/order, role privileges, and client URLs beforehand.
2. Test in staging when possible; use a least-privilege principal to test both group and direct member access.
3. Add/remove members per change ticket, then **recheck the nested group tree** after saving.
4. Test exact GET of a known artifact from each member; compare checksums/digests with the reference copy.
5. Run **negative assertions**: Team A users **cannot** read Team B private artifacts through any group they hold access to.
6. Verify Maven/Gradle/npm/Docker pipelines still resolve dependencies properly without interference from member order or caches.
7. If tests fail, revert **membership/roles** to the prior state; never delete artifacts or modify blob stores to "fix permissions."

Note: revoking permissions or removing a member from a group does not delete copies clients already downloaded. If sensitive artifacts were unintentionally accessed, treat it as a **data management and security incident**—review logs, rotate any embedded secrets (if applicable), notify stakeholders, and follow incident response procedures.

## 11. Common Troubleshooting

| Symptom | Cause to check first | Action |
|---|---|---|
| User can GET via group but gets 403 on member | Holds only group read, lacks direct read | Expected by design; grant direct read only if genuinely needed |
| User can GET member but is denied on group | Holds only member read, lacks group privilege | Grant group read if group usage is approved |
| Lacks direct read yet still sees private artifact via group | Private member sits inside a readable group | Review membership/nested groups; split groups by team |
| Denied direct member read in one role yet user still downloads | Another role or wildcard/anonymous grants read | Audit all roles; privileges are additive, no "deny" exists |
| Read succeeds but UI Browse is empty | Has `read` without `browse` or selector misses parent folders | Test exact GET, inspect Browse/selector |
| Search finds package but download fails | Search privilege differs from read; results filtered differently | Check `nx-search-read` and endpoint download privileges |
| Artifact via group differs in bytes from direct member | Colliding GAV across members, ordering, metadata/proxy cache | Check member order, GET each member, compare checksums |
| After adding member, users read unexpected packages | Group access expanded with membership | Revert member, assess data exposure scope |
| User with only group config `add/edit` added sensitive member on old release | Possibly related to CVE-2026-113368 | Check version; upgrade to patched release and audit legacy groups |
| User without direct member read retrieved member config metadata via API on old release | Possibly related to CVE-2026-77122 | Check version/advisory, apply patch, assess metadata exposure |
| npm/Docker publish via group rejected | Missing writable member or write permissions | Check feature support and write target; group read does not allow publish |
| Nexus returns 401/404 on Docker pull | Realm, token, path/port routing, and privileges | Check Docker registry endpoint/realm before changing membership |
| Proxy artifact not found via group | Group order, routing rule, cache/blocked upstream, or wrong URL | Check each member and upstream; do not assume permissions |

## 12. Three Analysis Scenarios

### 12.1. Scenario A — CI Account Resolves Dependencies But Deploy Fails

**Current state:** CI has `read` on group `maven-team-a` and downloads dependencies normally. `mvn deploy` returns 403 against `team-a-releases`.

**Analysis:** No contradiction: group read does not grant direct hosted `add`. Verify the deploy credential ID in Maven settings, appropriate `add`/`edit` roles, and hosted Version/Deployment Policy.

**Resolution:** Grant publish privileges strictly to a protected service account; never grant admin or read-all-repositories just to "fix" a 403.

### 12.2. Scenario B — Team B Sees Sensitive Artifacts via Shared Group

**Current state:** `team-a-private` grants direct read only to Team A, yet both Team A and B read group `all-dependencies`, which contains `team-a-private`.

**Analysis:** Team B can download Team A's artifacts via `all-dependencies` under the group permission model. Denying direct read on `team-a-private` **does not protect content** while the shared group grants broad access.

**Resolution:** Separate Team A and Team B groups; shared groups must contain only repositories both teams are permitted to read. Verify with a Team B principal and review access logs to assess exposure.

### 12.3. Scenario C — Unwanted Member Remains After Upgrade

**Current state:** Self-hosted Nexus was upgraded from a release affected by CVE-2026-113368 to 3.98.0+, yet a group still contains a private member added beforehand.

**Analysis:** Per Sonatype, the patch checks **newly added members**, and does not automatically remove existing ones. Upgrading alone does not ensure existing groups comply with policy.

**Resolution:** Audit all direct/transitive members, identify audiences with group read access, remove out-of-scope members, and restrict admin-edit rights. Then run negative assertions and record change evidence.

## 13. Pre-Operations Security Checklist

### Group Model

- [ ] Groups contain only hosted/proxy/group members users are authorized to view, including **nested members**.
- [ ] Member order is intentional, without colliding GAVs causing dependency confusion or unexpected versions.
- [ ] Private repositories are excluded from broadly readable groups unless explicitly approved.
- [ ] Separate groups exist per team when read policies differ; shared groups hold only internally public components.
- [ ] Routing rules restrict proxy upstreams where needed and are never used in place of RBAC.

### Permissions and Principals

- [ ] `read` on dependency groups, `add` on hosted publish targets, `admin-edit` strictly for authorized operators.
- [ ] No wildcard read/admin or anonymous roles granting unintended access.
- [ ] Content selectors verified not to be undermined by broader roles.
- [ ] Tests cover both group and direct member endpoints with independent accounts.
- [ ] Browse/Search and HTTP downloads are tested separately.

### Version and Operations

- [ ] Nexus edition, version, and current patches/security advisories verified.
- [ ] Groups existing prior to patching CVE-2026-113368 audited; didn't test only new group creation.
- [ ] Metadata APIs from versions affected by CVE-2026-77122 not used to infer direct member permissions.
- [ ] Maven/Gradle/npm/Docker CI uses endpoints/credentials matching actual read–write flows.
- [ ] Logs, timestamps, principals, repository URLs, and checksum results recorded for authorized tests.
- [ ] Rollback plan exists for group members/roles and incident handling if sensitive artifacts were exposed.

## 14. Self-Check Questions

**Question 1.** A user has only `read` on group `maven-public`, which contains `maven-releases`. Can the user download a JAR via `maven-public`? Do they have permission to download directly from `maven-releases`?

**Hint:** Yes via the group if the artifact exists and no other barriers apply; not automatically via the member's direct URL.

**Question 2.** A user has only `read` on `team-a-releases`. Can they always use `maven-team-a`, which contains that repository?

**Hint:** No. Member read permission does not automatically grant access to the group.

**Question 3.** A private hosted repository is added to a group where all developers have `read`. Is setting the hosted repo's direct role to "Security only" sufficient protection?

**Hint:** No; group read can expose private content to users via the group URL. Membership/group design must be fixed.

**Question 4.** Are `nx-repository-view-...-edit` and `nx-repository-admin-...-edit` equivalent?

**Hint:** No. One governs artifact content; the other modifies repository/group configuration and can alter membership.

**Question 5.** After upgrading to 3.98.0, can you skip auditing groups that already existed before the update?

**Hint:** No. The CVE-2026-113368 fix validates newly added members and does not automatically modify legacy groups.

**Question 6.** Why is a group GET returning a different checksum from a direct member GET insufficient proof of an authorization bug?

**Hint:** It could be caused by colliding GAVs, member order, or caching; separate **content correctness** and **permission correctness** into two distinct tests.

### Key Takeaways

**A group repository is an endpoint-based authorization boundary.** Privileges on a group grant access to member content **when accessed through the group**, including nested members, without granting direct permissions on the members. Nexus roles are additive; a narrow privilege cannot negate a wildcard privilege or another granted permission. To protect private repositories, design **audience-appropriate memberships and separate groups**, verify both read and publish paths, restrict group-editing permissions, and apply all relevant security patches.

### Sonatype References

1. [Privileges](https://help.sonatype.com/en/privileges.html) — group permissions, direct member permissions, and privilege combinations.
2. [Repository Types](https://help.sonatype.com/en/repository-types.html) — group repositories, transitive members, and member order.
3. [Access Control](https://help.sonatype.com/en/access-control.html) — RBAC model and least-privilege principles.
4. [Content Selectors](https://help.sonatype.com/en/content-selectors.html) — namespace permissions and selector limitations.
5. [How can I create private repositories in Nexus Repository?](https://support.sonatype.com/hc/en-us/articles/221279107-How-can-I-create-private-repositories-in-Nexus-Repository) — per-team group design to protect private repositories.
6. [Routing Rules](https://help.sonatype.com/en/routing-rules.html) — rules limiting requests to proxy upstreams.
7. [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — writable groups for npm/Docker vs. Maven.
8. [Content Selectors and Docker](https://help.sonatype.com/en/content-selectors-and-docker.html) — permissions on `/v2/` paths.
9. [CVE-2026-113368 – Group Repository Member Authorization Bypass](https://support.sonatype.com/hc/en-us/articles/56599581299987-CVE-2026-113368-Nexus-Repository-3-Group-Repository-Member-Authorization-Bypass-2026-11-04).
10. [CVE-2026-77122 – Authorization Bypass Exposes Member Repository Metadata](https://support.sonatype.com/hc/en-us/articles/54637328224019-CVE-2026-77122-Nexus-Repository-3-Authorization-Bypass-Exposes-Member-Repository-Metadata-2026-09-02).
