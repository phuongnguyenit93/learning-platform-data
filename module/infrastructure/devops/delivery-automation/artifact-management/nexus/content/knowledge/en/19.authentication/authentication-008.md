# Defining the Scope and Risks of Anonymous Access

> **Chapter:** Authentication. **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage, distribute, and control artifacts across build/release pipelines, including hosted/proxy/group repositories, Maven, npm, Docker registry, retention policies, access control, CI/CD, backups, and troubleshooting.

## 1. Problem Statement: Opening Public Downloads Without Exposing the Entire Registry

An organization uses Nexus Repository to distribute certain packages and binaries to partners, external build machines, and users without accounts. The operations team enables **Allow anonymous access** so users can download a file. Later, they discover that the anonymous principal can browse and download content from many other repositories, including internal artifacts.

Anonymous access is useful when public distribution is required, but enabling a server-wide setting can create a broader access surface than expected. The anonymous user is not an individual account per visitor: every unauthenticated request is processed under the same anonymous identity. That affects both authorization and accountability.

After this lesson, learners will be able to:

1. Explain anonymous access and distinguish it from logged-in users.
2. Distinguish global anonymous access from anonymous role privileges and repository-specific settings.
3. Design anonymous permissions that read only a single repository or intended public content scope.
4. Identify risks of metadata exposure, bulk downloads, proxy abuse, accidental writes/deletes, and lack of traceability.
5. Verify behavior using unauthenticated requests, checking UI, API, and format-specific clients.
6. Choose how to disable, restrict, or publish repositories appropriately for distribution requirements.

Repository/user/URL names in this lesson are examples. Menu labels may vary between Nexus One UI and Classic UI; cross-check against your running self-hosted version.

## 2. What Is Anonymous Access Really?

When a request accesses the Nexus UI or downloads a component without sending valid credentials, Nexus can process the request under the anonymous user if global anonymous access is enabled. The anonymous user is a system principal used to apply roles/privileges; it is not a personal identity with a password for humans to log in.

```mermaid
flowchart TD
    R["HTTP request"] --> A{"Valid credentials?"}
    A -- "Yes" --> U["Authenticated user / identity"]
    A -- "No" --> G{"Global anonymous access enabled?"}
    G -- "No" --> D["Reject request requiring authentication"]
    G -- "Yes" --> N["Anonymous principal"]
    U --> RBAC["Roles → privileges"]
    N --> RBAC
    RBAC --> C{"Privilege permits operation/path?"}
    C -- "Yes" --> ALLOW["Allow operation"]
    C -- "No" --> DENY["403 / access denied"]
```

**Enabling anonymous access does not automatically grant write permissions if the role only has read/browse.** Final permissions are enforced by RBAC, privileges, and content selectors. However, if the anonymous role holds broad privileges, unauthenticated requests can read multiple repositories or perform unintended operations.

Per current Sonatype documentation, when anonymous access is enabled, unauthenticated requests receive the permissions of the anonymous user. By default, the anonymous user is assigned the nx-anonymous role, which grants health check read, search read, and repository read/browse across all formats. The default role is read-only, yet it can still expose all artifacts across repositories. See [Anonymous Access](https://help.sonatype.com/en/anonymous-access.html) and [Users](https://help.sonatype.com/en/users.html).

## 3. Three Layers to Check Before Opening Access

Do not look at a single checkbox. Check three independent layers:

| Layer | Question | Example |
| --- | --- | --- |
| **Global anonymous access** | Are unauthenticated requests processed under the anonymous principal? | Settings → Security → Anonymous Access |
| **Anonymous role/privileges** | What is the anonymous principal allowed to do? | Read/browse for a specific repository |
| **Repository/format-specific setting** | Does that format impose additional conditions? | Docker anonymous pull requires a repository setting |

### 3.1. Global Switch

In Nexus One UI, this is typically under **Settings → Security → Anonymous Access**. In Classic UI, the menu may be **Settings → Security → Anonymous Access** or **Settings → Anonymous Access**, depending on version. Appropriate configuration privileges are needed to view/modify the setting.

Here, administrators can:

- Toggle **Allow anonymous users to access the server**.
- Set the username profile for the anonymous user if needed.
- Select the security realm used to identify/authorize the anonymous user.

The realm determines where the user is defined. Do not pick a repository-format-specific realm as the realm for the anonymous user. Enabling realms and granting repository privileges serve different roles.

When the global switch is off, unauthenticated requests receive no anonymous permissions. Authenticated users are still processed according to their own roles/privileges. Disabling anonymous access is appropriate when all content must be protected or when the organization requires identifying downloaders.

### 3.2. Roles and Privileges

Nexus uses RBAC: privileges are assigned to roles; roles are assigned to users or groups. For anonymous access, the role assigned to the anonymous user determines what every unauthenticated request is allowed to do.

Repository privileges typically follow the form:

```text
nx-repository-view-<format>-<repository>-<action>
```

Example for a Maven2 repository named public-maven:

```text
nx-repository-view-maven2-public-maven-read
nx-repository-view-maven2-public-maven-browse
```

For a Raw repository named public-downloads:

```text
nx-repository-view-raw-public-downloads-read
nx-repository-view-raw-public-downloads-browse
```

Key meanings:

- **read:** allows reading/downloading components or assets in the corresponding repository.
- **browse:** allows browsing content in the UI/paths covered by the privilege.
- **search-read:** allows using search functionality; add only if actually needed.
- **add/edit/delete:** write/modify/delete permissions. Never grant to anonymous just because users need to download files.

Privilege names must match the real format and repository ID. Check the privilege list in UI/API; the examples above do not create repositories or grant permissions on their own.

### 3.3. Repository-Specific Setting

Some formats have additional mechanisms. Docker is a classic case: anonymous pull also requires the Docker Bearer Token Realm and the **Allow anonymous Docker pulls for this repository** option. Format-specific conditions do not replace the global anonymous setting or RBAC.

Therefore, verify all three layers when checking Docker or formats with dedicated connectors. Clients may handle anonymous access differently; do not conclude from a single Docker CLI test that all clients are blocked. See [Docker Authentication](https://help.sonatype.com/en/docker-authentication.html).

## 4. Why Can the Default Role Be Too Broad?

The default nx-anonymous role is described by Sonatype as having read/browse permissions for repositories of all formats plus search-read. This is convenient for a Nexus instance designed to be public, but dangerous when the same instance hosts both internal and public artifacts.

Example instance with:

| Repository | Content | Expected Publicity |
| --- | --- | --- |
| public-maven | OSS libraries released by the company | Public read |
| public-downloads | Installers and release documentation | Public read |
| internal-maven | Packages used in internal systems | Authenticated only |
| private-npm | Proprietary packages | Authenticated only |
| docker-release | Internal deployment images | Authenticated only |
| raw-staging | Unapproved artifacts | CI/release team only |

If the anonymous role has read/browse on every repository, outsiders can download internal packages or enumerate employee-only content. Read-only permissions can still expose source packages, proprietary libraries, project names, unreleased versions, build metadata, internal structure, or accidentally uploaded configuration files.

**Design rule:** start from the list of content that must be public, then grant permissions strictly to those repositories/paths. Do not use read-all just because one repository needs to be public.

Sonatype recommends avoiding the default anonymous role in production; if anonymous access is required, create a custom role restricting accessible repositories. See [Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html) and [Access Control](https://help.sonatype.com/en/access-control.html).

## 5. Granting Anonymous Access to Exactly One Repository

Suppose only public-maven should allow public package downloads. All remaining repositories must require authentication.

### 5.1. Create a Custom Role

An administrator creates a role, e.g., anonymous-public-maven-reader, containing minimally:

```text
nx-repository-view-maven2-public-maven-read
nx-repository-view-maven2-public-maven-browse
```

Add nx-search-read only if downloaders need to search using the Nexus UI/API. If consumers know exact package URLs/versions and do not need Search UI, do not grant search out of habit.

For Raw, use privileges matching the raw format and repository ID. Do not copy Maven2 privileges verbatim to Raw/NuGet/npm/Docker because format and repository name are parts of the privilege.

### 5.2. Assign the Role to the Anonymous User

General procedure per Sonatype guidance:

1. Create a custom role with read/browse on the public repository.
2. Open **Settings → Security → Users**.
3. Select the anonymous user in the local realm.
4. Replace the broad default role with the custom role per current UI version/config.
5. Confirm anonymous access is enabled and the anonymous user's realm matches the local authorizing realm/instance configuration.
6. Save changes and re-verify the effective roles on the anonymous user.

Do not try to edit the default system role if the UI forbids it; create a separate role and assign it to the anonymous principal. Sonatype Support documentation describes restricting anonymous access to a single repository using a custom role containing that repository's read/browse privileges and replacing the role on the anonymous user. See [How to grant anonymous access to a specific repository](https://support.sonatype.com/hc/en-us/articles/360050779593-How-to-grant-anonymous-access-to-a-specific-repository).

### 5.3. Never Grant Write Permissions to Anonymous

The anonymous role should never have:

- add, edit, delete on repositories.
- Permissions to manage repositories, security realms, roles/users, or tasks.
- Permissions to upload/publish packages.
- Script/admin permissions or administrative API access.

If a partner needs to upload, create a dedicated identity, dedicated role, revocable credentials, and namespace restrictions. Never use anonymous write to simplify onboarding.

## 6. Operational and Supply Chain Risks

### 6.1. Artifact and Metadata Leakage

Read/browse can expose proprietary packages, unreleased binaries, customer documents, module/team/product names, versions, build metadata, dependencies, source revisions, or accidentally uploaded configuration files containing sensitive endpoints/certificates/data.

Separating public and private repositories by purpose reduces misconfiguration. If a single repository holds public/private paths, use clearly scoped content selectors/privileges and test thoroughly; ensure no other wildcard privilege accidentally widens access.

### 6.2. Bulk Downloads and Resource Consumption

External actors can automatically download packages, large files, or scan numerous paths. Consequences include increased bandwidth, disk/network I/O, long request queues, Search/metadata load, and egress costs.

If anonymous users can use proxy repositories, public requests can trigger Nexus to fetch content from upstream and cache it per proxy behavior. This consumes upstream bandwidth/storage and increases Nexus load.

Mitigations:

- Expose only necessary endpoints; place reverse proxy/WAF/CDN/rate limiting in front of Nexus where architecture supports.
- Restrict sizes/types of publicly published artifacts and enforce reasonable retention.
- Monitor request rates, response bytes, status codes, repositories, remote IPs, and principals.
- Alert on download spikes, path enumeration, repeated requests, or abnormal traffic.
- Do not enable instance-wide anonymous Search if downloads only use fixed URLs.

### 6.3. Difficult Attribution

Different individuals are recorded under the same anonymous principal. Server logs can record the anonymous user and request/network details, but there is no authenticated personal identity to attribute actions to specific individuals.

If you need to know who downloaded what, revoke a specific person, apply per-partner quotas/roles, or prove per-user history, require personal logins/tokens or identity federation. Anonymous access cannot satisfy per-person auditing.

### 6.4. Anonymous Write Is an Especially High Risk

If add/edit/delete is granted to anonymous, any client reaching the endpoint can alter content within the granted scope. Consequences include replacing binaries/packages, injecting forged artifacts into distribution sources, deleting releases, overwriting versions, or exhausting repository storage to cause denial of service.

No legitimate public distribution use case requires anonymous write to a hosted repository. Uploads must use auditable, revocable publisher identities.

## 7. Docker Has Two Separate Anonymous Layers

To allow anonymous pulls via Docker:

1. Enable **Docker Bearer Token Realm** under Settings → Realms.
2. Enable global **Allow anonymous users to access the server**.
3. Open the Docker repository to make public.
4. Enable **Allow anonymous Docker pulls for this repository** under Repository Connectors.
5. Ensure the anonymous principal has appropriate read privileges, such as nx-view/repository view per config.
6. Check group and member connectors if users pull via a group.

For group repositories, the group connector's anonymous pull setting governs pulls through the group connector; if accessing a member repository connector directly, the member's own setting applies.

**Warning:** Sonatype notes that unchecking anonymous Docker pulls on a repository affects the specific Docker CLI; other Docker-compatible clients such as Podman may still follow global anonymous access. To block all unauthenticated clients, disable global anonymous access. See [Docker Authentication](https://help.sonatype.com/en/docker-authentication.html).

Do not open a Docker repository anonymously just because a job needs to pull. CI can use a read-only service account/token to create an audit trail, limit permissions, and allow credential revocation.

## 8. Testing Anonymous Access

Do not test using an already logged-in browser or a terminal with cached credentials. Use a clean session without cookies/tokens.

### 8.1. Unauthenticated HTTP Tests

Example testing a public Raw file:

```bash
curl --include --fail \
  "https://nexus.example.internal/repository/public-downloads/acme/agent/2.4.1/agent.tar.gz"
```

Test a file in a private repository:

```bash
curl --include \
  "https://nexus.example.internal/repository/internal-downloads/acme/agent/2.4.1/agent.tar.gz"
```

Expected results when only one repository is public:

| Unauthenticated Request | Expected Result |
| --- | --- |
| Existing file in public-downloads | 200 and accurate content |
| Existing file in internal-downloads | 401/403 or response disclosing no content |
| Search/browse private repository | Denied if not granted |
| PUT to public hosted | 401/403 |
| DELETE artifact | 401/403 |

Do not check status codes alone. For 401/403, ensure responses contain no artifact content or unintended sensitive metadata.

### 8.2. Package Client Tests

For Maven/NuGet/npm, run a consumer without credentials pointing only to the public endpoint. Verify public packages download while private packages fail. Use a clean cache to avoid false positives from already cached packages.

For Docker:

```bash
docker logout nexus.example.internal
docker pull nexus.example.internal/docker-public/team/app:2.4.1
```

Run commands in a clean Docker config/user or credential store containing no Nexus entries. Do not assume docker logout clears every credential if Docker CLI uses a helper with unchecked behavior.

### 8.3. Permission Matrix

| Principal | Public Repo | Private Repo | Publish Hosted | Search |
| --- | --- | --- | --- | --- |
| Anonymous | Scoped read | Deny | Deny | Only if granted |
| Authenticated developer | Per role | Per role | Usually deny | Per role |
| CI reader | Read endpoints needed for build | Per role | Deny | Unneeded if unused |
| CI publisher | Read/publish per assigned repo | Per role | Add/edit on target hosted | Only when needed |
| Administrator | Per admin duties | Per admin duties | Per admin policy | Yes |

Every cell must be tested with live requests; do not infer solely from role names.

## 9. Monitoring and Responding to Abuse

Monitor access/request logs and metrics by principal, repository/format, path, HTTP method, status, duration, bytes returned, remote IP/proxy identity, request rate, and proxy cache hit/miss.

| Signal | Possible Meaning | Action |
| --- | --- | --- |
| Sudden spike in download bytes | Scraping, new mirror, or widely used release | Verify traffic source and apply appropriate limits |
| Many 404s on private paths | Path enumeration or misconfigured client | Check IP/user-agent/request pattern |
| Anonymous accessing internal repo | Overly broad role/privilege | Disable or narrow role; inspect logs |
| PUT/DELETE from anonymous | Misgranted privilege or auth bypass | Block operation, check RBAC and incident |
| Surge in search requests | Public search being scraped | Remove search-read if unneeded; consider rate limiting |
| Surge in proxy cache/upstream | Anonymous requests triggering upstream fetches | Restrict endpoint, check cache and request sources |

When an accidental repository exposure is discovered:

1. Disable global anonymous access if public distribution is non-essential or scope is out of control.
2. If public access is still required, replace the anonymous role with a restricted custom role.
3. Audit the anonymous principal and wildcard/content selector privileges.
4. Confirm anonymous has no add/edit/delete permissions.
5. Inspect access logs to identify accessed repositories/paths and timestamps.
6. Assess downloaded sensitive artifacts; rotate credentials/secrets if config files or tokens were exposed.
7. Verify public consumers still download from the right endpoint after restoring policy.
8. Document the incident, owner, root cause, and test evidence.

## 10. When Should You Enable, Restrict, or Disable?

| Need | Appropriate Direction |
| --- | --- |
| All repositories are private | Disable global anonymous access |
| Only certain binaries/packages are public | Enable global, but assign custom anonymous role with read/browse only on required repos |
| Public UI/search unneeded, URL downloads only | Do not grant search-read; grant only needed read/browse |
| Partners need downloads with per-partner audit | Create dedicated identities/tokens instead of anonymous |
| CI needs to download packages | Use read-only CI reader/service account |
| CI needs to publish | Use publisher identity with add/edit on specific hosted repo |
| Docker public pull | Evaluate global, Bearer Token Realm, and repository-level anonymous pull |
| Large-scale public static downloads | Consider CDN/reverse proxy in front of Nexus, keeping publish rights in Nexus |

If content needs broad distribution without Search/UI, designing a dedicated public download endpoint reduces metadata exposure. Reverse proxies/CDNs do not fix broken RBAC in Nexus; the backend still needs proper policy.

Nexus Repository Cloud enforces an authenticated-access model and does not provide anonymous access like self-hosted. Do not apply self-hosted global anonymous enablement guides to Cloud tenants. See [Nexus Repository Cloud](https://help.sonatype.com/en/nexus-repository-cloud.html).

## 11. Practice Lab: Making Only One Repository Public

**Lab context:** Self-hosted Nexus has Raw hosted public-downloads, Maven hosted internal-maven, Raw hosted private-downloads, and a private Docker repository. Anonymous access is currently enabled with default settings. A harmless test file exists in each repository.

### Execution

1. Record the baseline: global anonymous setting, anonymous user's roles, privileges, and Docker repository-level setting.
2. Use an unauthenticated HTTP session to GET files in both public and private repositories; record statuses and bytes received.
3. Create role anonymous-public-downloads-reader with only Raw read/browse on public-downloads; add search-read only if the lab requires Search.
4. Replace the broad role on the anonymous user with the custom role; keep authenticated users' roles untouched.
5. Re-test Raw: public file downloads; private Raw and private Maven are denied.
6. Attempt unauthenticated PUT/DELETE to public hosted and confirm denial.
7. Attempt private Browse/Search; ensure no out-of-scope artifact names/versions leak.
8. Test Docker: check Bearer Token Realm, global setting, and repository-level setting; use a clean Docker client.
9. If the organization uses Podman/other OCI clients, test separately because behavior may differ from Docker CLI.
10. Inspect request logs, identify the anonymous principal, repository/path/status/bytes, and save evidence.
11. Perform rollback in the lab: disable global anonymous or restore the custom role; verify authenticated consumers still work.
12. Write a runbook: public repository owner, anonymous permissions, reason for public access, emergency disable steps, and review schedule.

### Acceptance Sheet

| Code | PASS Condition | Evidence |
| --- | --- | --- |
| AUTH-ANON-01 | Identified global anonymous setting | Screenshot/config export |
| AUTH-ANON-02 | Inventoried anonymous principal privileges | Role/privilege list |
| AUTH-ANON-03 | Custom role reads only public repository | Role definition and privilege IDs |
| AUTH-ANON-04 | Public artifact downloads without credentials | HTTP 200 and matching hash |
| AUTH-ANON-05 | Private repositories inaccessible | HTTP 401/403, no sensitive bytes |
| AUTH-ANON-06 | Anonymous cannot PUT/DELETE | Request denied |
| AUTH-ANON-07 | Search/browse limited to granted scope | UI/API test |
| AUTH-ANON-08 | Docker anonymous verified across three layers | Realm/global/repository-level test |
| AUTH-ANON-09 | Access logs sufficient to investigate abuse | Principal, path, method, status, bytes/time |
| AUTH-ANON-10 | Emergency disable method and owner review exist | Approved runbook |

**Self-check questions:** Is the anonymous user an individual account per visitor? Why can the default role expose multiple repositories despite being read-only? How do the global anonymous switch and repository privileges differ? How do you make only one Raw/Maven repository public? Why is search-read not always needed? What extra conditions does Docker anonymous pull require? Why might disabling repository-level Docker pull not block Podman? When should you use a CI reader instead of anonymous?

Learners pass when they restrict anonymous access strictly to the public repository, prove private repositories and write operations are denied, and provide log evidence alongside an emergency disable procedure.

## 12. Official References

- [Sonatype — Anonymous Access](https://help.sonatype.com/en/anonymous-access.html): global switch, anonymous user profile/realm, and default privileges.
- [Sonatype — Users](https://help.sonatype.com/en/users.html): anonymous user and role-restriction recommendations.
- [Sonatype — Access Control](https://help.sonatype.com/en/access-control.html): RBAC, roles, privileges, and anonymous role.
- [Sonatype — Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html): avoid default anonymous role in production; create per-repository custom roles.
- [Sonatype Support — Grant anonymous access to a specific repository](https://support.sonatype.com/hc/en-us/articles/360050779593-How-to-grant-anonymous-access-to-a-specific-repository): custom role and per-repository read/browse privileges.
- [Sonatype — Docker Authentication](https://help.sonatype.com/en/docker-authentication.html): Docker Bearer Token Realm and global/repository-level anonymous pull conditions.
- [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html): restricting permissions by path/namespace.
- [Sonatype — Nexus Repository Cloud](https://help.sonatype.com/en/nexus-repository-cloud.html): mandatory authenticated access on Cloud.