# Getting Familiar with Browse, Search, and Administration in Nexus Repository

## 1. Why Distinguish These Three Areas?

When working with **Sonatype Nexus Repository 3**, newcomers often start from the web UI to look for a JAR file, an npm package, or a Docker image. When they cannot find it, they may assume the artifact was never published, whereas the real cause is checking the wrong repository, using the wrong filter, lacking read permissions on the account, or the proxy not having cached the content from upstream yet.

The Nexus UI supports three distinct jobs:

- **Browse**: navigate repository structure to inspect components, assets, and artifact details.
- **Search**: look up components by name, format, version, repository, or other attributes supported by the search index.
- **Administration**: inspect and manage repositories, blob stores, users, roles, scheduled tasks, cleanup, and system settings as authorized.

These three areas serve different needs across the **build → publish → store → verify → consume → release** lifecycle. Browse and Search typically support investigation or lookup. Administration is where you change how the service behaves, so it requires understanding scope and permissions before making changes.

This lesson belongs to the **Initial Administration** chapter of the Nexus curriculum: moving from UI familiarity and identifying hosted/proxy/group repositories to early operations for Maven, npm, Docker registries, authorization, and CI/CD support.

### Learning Objectives

After this lesson, you will be able to:

1. Recognize the roles of Browse, Search, and Administration without confusing them with client repository endpoints.
2. Use Browse to locate a component, inspect its associated assets, and verify which repository holds the artifact.
3. Use Search and appropriate filters to find an artifact when its exact path is unknown.
4. Locate where repository configuration, permissions, blob stores, tasks, and cleanup policies appear in Administration.
5. Analyze a "published but artifact not visible" situation using evidence from the UI and clients.
6. Perform a safe initial inspection pass before opening Nexus to shared teams.

> **UI Scope:** Menu names, button locations, filters, and features can differ across Nexus Repository 3 versions, editions, or account permissions. Cross-check against the live UI; if a menu is missing, check permissions before assuming a feature does not exist.

## 2. Overall UI Map

A deployed Nexus Repository typically has a UI URL such as:

~~~text
https://nexus.example.internal/
~~~

This is an **illustrative URL**; administrators should publish the real HTTPS hostname. In a direct-install lab environment, the UI may run on application port 8081, whereas behind a reverse proxy users usually connect over HTTPS 443.

When opening the web page, key areas typically include the navigation bar, search section, repository browsing area, administration menu, and currently signed-in account info. In some versions, Browse and Search sit under the user navigation area, while Administration sits under an administration icon or dedicated section. Exact labels should be checked on the running version.

| Area | Question to Answer | Data You Usually See | Typical Actions |
| --- | --- | --- | --- |
| **Browse** | "What artifacts does this repository currently contain?" | Repository list, folder tree, or component/asset list | Select repo, navigate to artifact, inspect details, download if permitted |
| **Search** | "Where is an artifact with this name/version located?" | Results matching filters, repository, format, and metadata | Filter, find component, open details, compare versions |
| **Administration** | "How is this repository configured and protected?" | Repository format/type, blob store, users, roles, tasks, policies | Inspect config; modify if authorized |
| **Account / Sign in** | "Which identity am I using?" | Username, login session, account options | Identify permissions and switch accounts when needed |

Never treat an empty screen as proof that Nexus has no data. An account with read permission on only one repository will see less content than an administrator account.

### 2.1. Data Flow and UI Overview

~~~mermaid
flowchart LR
    CI["CI/CD producer"] -->|"Publish Maven/npm or push Docker"| H["Hosted repository"]
    Client["Developer / build / deployment"] -->|"Resolve / pull"| G["Group repository"]
    G --> H
    G --> P["Proxy repository"]
    P --> U["Upstream registry"]
    H --> B["Blob store"]
    P --> B
    H --> M["Metadata / index"]
    P --> M
    UI1["Browse"] -->|"Browse repository contents"| M
    UI2["Search"] -->|"Filter / search"| M
    UI3["Administration"] -->|"View and manage settings"| A["Repository / security / tasks"]
~~~

The diagram shows the logical flow: package contents are stored in blob stores and paired with metadata for display and lookup. Actual storage engines, databases, and search indexes depend on version/architecture. **The Search screen is not the blob store**, and changing settings in Administration can affect every consumer.

## 3. Preparing a Safe Walkthrough

To practice these steps, assume the test environment has the following illustrative repositories:

| Repository Name | Format | Type | Purpose |
| --- | --- | --- | --- |
| maven-releases | maven2 | hosted | Stores stable Maven releases |
| maven-snapshots | maven2 | hosted | Stores Maven SNAPSHOT versions |
| maven-central | maven2 | proxy | Caches packages from Maven Central |
| maven-public | maven2 | group | Unified dependency resolution endpoint |
| npm-hosted | npm | hosted | Internal npm packages |
| npm-proxy | npm | proxy | Caches from upstream npm |
| npm-group | npm | group | Unified npm download endpoint |
| docker-hosted | docker | hosted | Internally pushed Docker images |
| docker-group | docker | group | Image pull endpoint across members |

Not every system has all of these repositories. If you are practicing on a newly installed Nexus, use the repositories that actually exist and note which ones have not been created yet.

**Account to use:** prefer a repository read-only account for the Browse/Search sections. For Administration, observe only with an account granted appropriate view permissions; create/delete/edit examples are explained to illustrate impact and are not meant to be executed on a live production system.

**Notes to gather before starting:**

- Nexus UI URL and the running version, if identifiable.
- Signed-in account name and visible repositories.
- A known artifact with exact coordinates or name, e.g., Maven **com.example.platform:billing-client:1.4.0**.
- Pipeline name or publish timestamp if investigating.
- Actual endpoints used by Maven/npm/Docker clients; do not infer them from UI menu names.

## 4. Browse: Navigating from Repository to Component and Asset

### 4.1. What Problem Does Browse Solve?

**Browse** is suited when you know the repository name or want to inspect what currently lives in a specific repository—for instance, proving a pipeline uploaded a Java library into **maven-releases**.

Typical workflow:

1. Sign in to the Nexus UI.
2. Open the **Browse** area or repository list with browse capability.
3. Select the target repository, e.g., **maven-releases**.
4. Follow the package structure or open the corresponding component.
5. View associated assets and metadata; download if authorized.
6. Cross-check version, path, size, and format against CI logs.

In Maven, path names generally reflect package coordinates:

~~~text
com.example.platform:billing-client:1.4.0

com/example/platform/
  billing-client/
    1.4.0/
      billing-client-1.4.0.pom
      billing-client-1.4.0.jar
~~~

A Maven repository may also contain checksums, metadata, sources, and Javadoc depending on how the producer published. Depending on version, the UI may display a tree, asset list, or detail panel.

### 4.2. How Does a Component Differ from an Asset?

This is an important distinction when reading the Browse screen:

| Concept | Meaning | Maven Example |
| --- | --- | --- |
| **Component** | A package/version unit managed by Nexus in its format | `billing-client` version `1.4.0` |
| **Asset** | A specific content object attached to a component or path in a repository | `billing-client-1.4.0.jar` or POM |
| **Repository** | Logical space storing and serving components/assets under a format policy | `maven-releases` |
| **Blob store** | Physical/object location storing byte payloads referenced by repositories | File or object storage holding JAR/POM bytes |

One component can have multiple assets. With Maven, seeing only a JAR without its POM or required metadata can prevent consumers from resolving it as expected. With Docker, images, manifests, tags, and layers are organized differently from Maven; do not apply JAR folder assumptions to Docker.

Because Nexus uses metadata to describe packages, the tree shown in the UI does not always match a physical directory hierarchy on the blob store. **Never modify blob store files directly** to create, rename, or delete artifacts.

### 4.3. Browsing Hosted, Proxy, and Group Repositories

The same Browse feature means different things depending on repository type:

- **Hosted:** shows artifacts published or uploaded into the organization's repository.
- **Proxy:** shows components that Nexus has already fetched/cached from upstream, depending on display mode and permissions. A package existing on Maven Central or the npm registry is not necessarily in the proxy cache yet.
- **Group:** a combined view over member repositories, convenient for client reads. What appears via a group and how Browse behaves depend on version/features; do not assume a group holds an independent physical copy of every asset.

Example: Maven Central hosts **org.apache.commons:commons-lang3:3.14.0**, yet a brand-new Nexus proxy that has never been queried will not yet have that asset in cache. When a Maven client resolves through **maven-public** for the first time, the Nexus proxy forwards upstream and caches per policy. Afterward, browsing the proxy shows the cached content.

### 4.4. Details to Record When Inspecting an Artifact

For a release under verification, collect the available fields:

| Attribute | Operational Question |
| --- | --- |
| Repository and format | Is it in the expected Maven/npm/Docker repo? |
| Component name/group/version | Does it match the exact coordinates declared by the client? |
| Assets | Are the required POM/JAR, tarball, or manifest/layers present? |
| Asset path | What exact path will the client download? |
| Size / timestamps | Do size and timestamp match the publish run? |
| Checksum / digest | Can integrity be verified per format mechanism? |
| Download link | Is the endpoint under the right hostname, scheme, and repository? |

Not every field appears in the UI for every format or version. When definitive verification is needed, test directly with Maven/npm/Docker clients and pipeline logs.

## 5. Search: Looking Up Artifacts When Location Is Unknown

### 5.1. When to Use Search?

**Search** helps when you know a name, version, or piece of metadata but do not know which repository holds the package. For example, an application team reports:

~~~text
Cannot resolve:
com.example.platform:billing-client:1.4.0
~~~

You can search by **name = billing-client**, **group = com.example.platform**, **version = 1.4.0**, and narrow by format or repository if the UI provides those filters.

General workflow:

1. Open **Search** from the navigation area.
2. Select the format or search mode if required by your UI version.
3. Enter the package name or known attributes.
4. Add **repository**, **group**, **version**, or **format** filters if available.
5. Open the matching result to inspect the component and assets.
6. Compare against the endpoint and coordinates the client actually uses.

Filters are format-specific: **groupId/artifactId** are Maven concepts; **scope/name** are npm concepts; **repository/image/tag** identify Docker images. Field names on the Search screen vary. If a specific filter is unavailable, run a simple search by name and open the result details.

### 5.2. Browse vs. Search: Choosing the Right Tool

| Situation | Preferred Area | Why? |
| --- | --- | --- |
| Definitely know the artifact is in `maven-releases` | Browse | Goes straight to the right repository and asset |
| Only know the name `billing-client` | Search | Searches across accessible repositories/indexes |
| Want to compare versions of one package | Search, then Browse details | Filter by name first, compare each version |
| Check if a proxy has cached a specific version | Browse proxy and test with client | Search may not immediately reflect upstream/cache state |
| Need to know why a repo is hosted or group | Administration | Configuration property, not a pure search attribute |
| Want to change a cleanup policy | Administration | Admin configuration change, not done through Search |

**Cross-check example:** Search shows **billing-client:1.4.0** in **maven-releases**, yet a Maven consumer gets 404. Here Search confirmed the package is indexed; you still need to check which **maven-public** URL the consumer uses, whether the group includes **maven-releases**, read permissions, coordinate typos, or local Maven cache.

### 5.3. Search Is Not the Final Proof

Keep four caveats in mind:

1. **Permissions:** users only see content their roles permit; the same query can return different results for two accounts.
2. **Index state:** newly published data, index updates, or maintenance tasks can delay Search visibility relative to what clients can download.
3. **Repository scope:** overly narrow filters or selecting the wrong hosted/proxy/group repo can hide matches.
4. **Coordinates and format:** similar names do not guarantee the desired version, classifier, scope, or image digest.

When Search does not find a package, do not delete or republish right away. Check CI status, publish URL, target repository, Browse, permissions, and an explicit download test before concluding the artifact is missing.

### 5.4. Example Lookup via REST API

Beyond the UI, Nexus Repository 3 usually exposes a REST API to search components and assets. Illustrative query example:

~~~http
GET /service/rest/v1/search?repository=maven-releases&group=com.example.platform&name=billing-client&version=1.4.0
Host: nexus.example.internal
Accept: application/json
~~~

Actual API paths, format parameters, and authentication requirements must be checked against the **API documentation** of your running Nexus version. Do not assume the Search UI and REST API share identical filters or index update behavior.

Search responses may return item/asset arrays and a continuation token for pagination. When automating, handle pagination if present, restrict service account permissions, and never log authentication tokens. To download artifacts, use the Maven/npm/Docker repository endpoints rather than ad-hoc downloads through management APIs.

## 6. Administration: Service Configuration Console

### 6.1. Purpose and Boundaries

**Administration** is where authorized administrators view and modify Nexus configuration—such as creating repositories, editing policies, granting permissions, scheduling tasks, or inspecting blob stores. Changes here can affect every pipeline and deployment environment.

During an initial walkthrough, prioritize **read-only inspection and note-taking**:

- Review the repository list, types/formats, and endpoints.
- Check which repository points to which blob store.
- Observe user groups and roles without opening secrets.
- Check scheduled tasks and their latest run times.
- Check which cleanup policies apply to which repositories.
- Locate network settings, logging, and system information when authorized.

Feature groups may appear differently by version and license; users lacking privileges may not see everything.

### 6.2. Repository Configuration

A typical navigation path is Administration, selecting the **Repository** section, and opening **Repositories**. Each repository usually lists:

| Field | Operational Meaning |
| --- | --- |
| Name | Repository identifier appearing in URLs |
| Format | maven2, npm, docker, etc. |
| Type | hosted, proxy, or group |
| Blob store | Logical location storing content |
| Online | Whether the repository is active per configuration |
| Version/deployment policy | E.g., whether Maven hosted accepts Release or Snapshot and allows redeploy |
| Remote storage URL | For proxy: upstream source Nexus fetches from |
| Members / order | For group: list and lookup order of member repositories |
| Cleanup policy | Content retention/cleanup rules if assigned |
| Docker connector | For Docker: dedicated HTTP/HTTPS listener if configured |

Depending on format/type, some fields do not apply. For instance, **remote storage URL** does not apply to hosted repos the way it does to proxies; groups focus on member lists, while Maven hosted focuses on version/deployment policies.

**Common scenario:** a team configures a Maven mirror to **maven-public** but cannot download an internal library even though it exists in **maven-releases**. Check whether **maven-public** includes **maven-releases** and whether the read account has required permissions. The fix depends on what you find; never copy JARs directly into a blob store.

### 6.3. Blob Stores: Where Artifact Content Lives

In Administration, **Blob Stores** (usually under Repository) displays configured blob stores and the metrics/usage reported by the UI. For a hosted repository, actual payloads like JARs, tarballs, or Docker layers are persisted according to the blob store mechanism.

Key principles:

- Repository is the **logical and protocol** layer; blob store is the **content storage** layer.
- Two repositories can share one blob store if the design allows, so never assume each repository maps to an isolated physical folder.
- Deleting a component from a repository and reclaiming storage space may occur in separate steps/tasks.
- Backing up and restoring Nexus must preserve consistency between blob stores and metadata/database per your version's documentation.

During the initial UI walkthrough, simply note which repository uses which blob store and monitor capacity trends. Never delete blob files or relocate storage manually for a "quick cleanup" without a supported procedure.

### 6.4. Security: Users, Roles, Privileges

The **Security** area in Administration helps operators understand who can do what. Nexus typically organizes permissions as **privileges** grouped into **roles**, which are then assigned to **users** or supported external identities.

| Illustrative Role | Required Permissions | Actions It Should Not Have |
| --- | --- | --- |
| Maven consumer | Read/browse approved Maven repos | Create/delete artifacts |
| CI publisher | Read dependencies; publish to assigned hosted repo | Write to other teams' hosted repos, change global settings |
| Release maintainer | Authorized release operations | Unnecessary system admin privileges |
| Nexus administrator | Repository config, security, maintenance, backups | Using `admin` as a routine build credential |

Nexus can integrate external identity providers depending on supported mechanisms, versions, and organizational configuration. Do not assume all SSO/LDAP features exist in every environment.

A meaningful permission test is signing in with both **consumer** and **publisher** accounts in a test environment: the consumer sees/downloads allowed packages but cannot publish or alter repository policies. Do not draw conclusions solely from whether an "Upload" button appears; verify with real client tests and relevant logs.

### 6.5. System, Tasks, Cleanup, and Operational Health

Administration also typically provides **System**, **Tasks**, and maintenance settings. Depending on version, cleanup policies may sit under the repository group or related configuration areas.

Items worth checking during service handover:

- Which scheduled tasks exist, what each task does, when it last ran, and its outcome?
- Which repositories have **cleanup policies**, especially snapshots, caches, or old images?
- Is there a retention policy protecting releases needed for rollback?
- Where are version details, logs, capacity alerts, or external monitoring dashboards?
- Who owns maintenance windows, backups, and restore test procedures?

**Practical warning:** deleting/removing a package can break builds or rollbacks for other teams. Never run cleanup manually just because Browse shows many versions; evaluate consumers, retention policies, and recovery plans first.

## 7. Guided Walkthrough: Tracing a Maven Release

**Context:** a pipeline published a package with coordinates:

~~~text
groupId    = com.example.platform
artifactId = billing-client
version    = 1.4.0
target     = maven-releases
~~~

Another team needs to know whether the package exists and can be downloaded via **maven-public**.

### Step A — Use Browse

1. Open Browse and select **maven-releases**.
2. Locate **com/example/platform/billing-client/1.4.0** or the matching component.
3. Record the version, asset paths, and presence of POM/JAR.
4. If the UI displays checksums, compare them against the publish output recorded by CI.
5. Note the repository actually holding the artifact—do not confuse it with the group read endpoint.

### Step B — Use Search

1. Search for **billing-client**, then narrow by **version = 1.4.0**.
2. If supported, filter **repository = maven-releases** and **group = com.example.platform**.
3. Open the matching result and match the component and assets recorded in Browse.
4. If Search shows nothing while Browse shows it, log the discrepancy to investigate index/filter/permissions instead of republishing immediately.

### Step C — Verify Configuration in Administration

Using an account authorized to **view** configuration:

1. Check that **maven-releases** is hosted, format **maven2**, with a release-appropriate version policy.
2. Check that **maven-public** is a `maven2` group and contains **maven-releases**.
3. Confirm the consumer account has permission to download via the group according to the deployment's security model.
4. Record the group's published repository URL, avoiding UI or REST API URLs.

### Step D — Test with a Maven Client

Configure a Maven mirror pointing to the group:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

In a consumer project, declare the dependency:

~~~xml
<dependency>
  <groupId>com.example.platform</groupId>
  <artifactId>billing-client</artifactId>
  <version>1.4.0</version>
</dependency>
~~~

Run Maven from an environment with appropriate network access and permissions to build or resolve the dependency. If the repository disables anonymous read, add a `<server>` entry matching the mirror ID in settings using your environment's secret mechanism; never commit real passwords to Git or print them in logs.

**Completion Outcome:** Browse and Search locate the right artifact, Administration confirms the read group includes the target hosted repo, and the Maven consumer downloads successfully using the published coordinates. If any step fails, capture the HTTP status, endpoint, test account, and relevant logs for investigation.

## 8. Finding npm Packages and Docker Images from the UI

Do not apply Maven directory layouts verbatim to other formats.

### 8.1. npm: Name, Scope, Version, and Registry

Suppose the organization publishes:

~~~text
@company/ui-kit@2.3.1
~~~

Try searching by package name or scope if filters support it, then open the component in **npm-hosted**. Browse displays the assets and metadata Nexus stores for that package. Verify version **2.3.1** and repository **npm-hosted**.

npm consumers typically configure the group registry:

~~~ini
registry=https://nexus.example.internal/repository/npm-group/
~~~

Producers publish to hosted:

~~~bash
npm publish --registry=https://nexus.example.internal/repository/npm-hosted/
~~~

Publishing requires an appropriate identity and permissions; this is an endpoint illustration, not a directive to publish in a live environment. If the UI shows the package yet `npm install` fails, compare the registry URL, scope mapping, token, group members, and exact package version.

### 8.2. Docker: Repository, Image, Tag, and Digest

Suppose a pipeline pushed the image:

~~~text
registry-push.example.internal/team/billing-api:1.2.3
~~~

In Nexus, Docker **hosted** stores pushed images; Docker **group** typically serves pulls. Browse or Search can show Docker-format components/assets and relevant metadata; manifests, layers, and tags are represented differently from Maven JARs.

To verify with a Docker client, use the configured registry endpoint:

~~~bash
docker login registry-read.example.internal
docker pull registry-read.example.internal/team/billing-api:1.2.3
~~~

The Docker Registry API uses **/v2/** paths via a dedicated connector or compatible reverse proxy. Do not use a **/repository/docker-hosted/** URL as the registry name in Docker commands the way Maven does. Docker HTTP/HTTPS connector ports, domains, and TLS certificates must be configured per the actual architecture.

Tags can be overwritten depending on policy; **digests** uniquely identify exact image content. If troubleshooting a suspected wrong version, compare the deployed digest against CI and registry records rather than looking only at tag names in the UI.

## 9. Layer-by-Layer Triage for "Artifact Not Found"

A common mistake is lumping every failure into "Nexus is missing the package." Classify it instead:

| Symptom | Where to Start Checking | Next Question |
| --- | --- | --- |
| Cannot open the UI | Network, DNS, TLS, reverse proxy | Are the public hostname/port right? |
| UI loads, but Browse/Search missing | Account, permissions, UI version | Does the user hold the required privileges? |
| Browse does not show the repository | Permissions or repo list | Does the repo exist, is it online, and does the user have access? |
| Search is empty, but Browse shows artifact | Filters, index, permissions, format | Wrong group/version filter, or Search index lagging? |
| Search finds it, but Maven resolve returns 404 | Group endpoint, members, coordinates | Is the consumer using the right URL and version? |
| Proxy misses a new upstream package | Cache, upstream, network, or proxy policy | Did the client request the exact package? Can proxy reach upstream? |
| `npm install` works, `publish` returns 403 | Hosted endpoint, token, permissions | Is it trying to publish to the group instead of hosted? |
| Docker UI shows image, but pull returns 404 | Registry hostname, group member, tag/digest | Is the client hitting the right Docker `/v2/` endpoint? |
| CI reports 401 | Credentials or token | Is the secret expired, wrong ID, or mis-mapped? |
| CI reports 403 | Repository privileges | Does the publisher account have write access on target hosted? |
| Release upload returns 400/409 | Version/deployment policy or conflict | Is it trying to overwrite an immutable release? |

**Key verification rule:** seeing a package **in the UI** does not guarantee every client can download it, because clients also depend on URLs, permissions, metadata, groups, networking, and protocols. Conversely, an empty Search result does not prove the artifact is gone.

When correlating logs, capture timestamp, repository, group/name/version or image:tag, request type, HTTP status, and pipeline run. Never share **Authorization** headers, tokens, or passwords alongside logs.

## 10. Admin Actions Requiring Caution During Orientation

During an orientation tour, read-only observation builds understanding without risking data. Some controls in Administration directly impact the system:

| Action | Potential Impact | Learning Approach |
| --- | --- | --- |
| Create/edit repository | Alters URLs, group members, upstream, or publish policy | Document proposed config; test in a lab |
| Change role/privilege | Grants or revokes user/CI access | Evaluate under least-privilege principles |
| Delete component/asset | Consumers or deployments lose old versions | Verify retention and ownership |
| Enable cleanup policy / run task | Deletes many artifacts or increases load | Review criteria and schedule, test carefully |
| Change blob store | Affects storage paths and backup/restore | Follow proper infrastructure change control |
| Change proxy upstream | Alters resolution results and caching | Check upstream, certificates, and CI impact |
| Change Docker connector | Push/pull clients can lose connectivity | Document port, hostname, TLS, proxy, and firewall |
| Change anonymous access | Changes access for all unauthenticated clients | Identify consumers, secrets, and test permissions |

In particular, **deleting components** and **deleting/compacting blobs** are not default fixes for Search glitches or 404 errors; deletion requires evidence of where the package is used.

## 11. Initial Handover Checklist for Nexus

Here is a compact checklist for a new administrator. Use the fields to record current status and evidence from the live UI:

| Item | Verification Target |
| --- | --- |
| UI access | Public URL, HTTPS/TLS, login identity |
| Existing repositories | Name, format, type, and role |
| Hosted/proxy/group | Group members, upstream, deployment policy |
| Browse a Maven release | Component and required assets present |
| Search a known package | Filter accurately by name/version and open details |
| Maven consumer | Resolves successfully through group endpoint |
| npm consumer/publisher (if applicable) | Read/write registries point to group/hosted properly |
| Docker consumer/publisher (if applicable) | Registry endpoint, connector/hostname, pull/push rights |
| Permission management | Consumer reads, publisher writes target repo, admin separated |
| Blob store | Which repo uses which blob store, capacity trend |
| Cleanup and scheduled tasks | Applied policies, schedule, and execution results |
| Backup/restore | Documented procedure and restore test evidence |
| Monitoring and support | Logs/metrics/alerts, owning team, and SLA |

A checklist guides service onboarding; it does not replace real configuration documentation. When finished, record unverified items as action items with owners and concrete evidence targets.

## 12. Comprehensive Practice Scenario

**Context:** The Checkout team reports they cannot consume **com.example.platform:billing-client:1.4.0**. On Nexus, the Billing team says their pipeline published successfully to **maven-releases**. One user account sees the artifact in Browse, while Checkout's account finds nothing in Search. Checkout has configured a Maven mirror pointing to **maven-public**.

Investigate in order:

1. **Compare identities:** do both users hold the same read permissions on the relevant repositories? Can Checkout see other repositories with that same account?
2. **Check Browse:** is release **1.4.0** really in **maven-releases**, including POM/JAR or required assets, with exact coordinates?
3. **Check Search:** did the user filter by the wrong repository, format, name, or version? Are there signs Search has not updated yet?
4. **Check Administration:** does **maven-public** contain **maven-releases**? Is the repository online with suitable policies and privileges?
5. **Check consumer:** do Maven settings use the right group URL, server ID, and credentials? Are there HTTP 401, 403, or 404 logs?
6. **Verify:** run dependency resolution from a CI runner or representative clean environment, recording results and effective permissions.

**Expected outcome:** separate at least three hypotheses—artifact genuinely missing, UI results constrained by permissions/filters/index, or client targeting the wrong group/endpoint. Propose configuration changes only after gathering evidence.

### Self-Assessment Questions

1. When you already know the repository name and want to inspect a specific JAR, do you prefer Browse or Search? Why?
2. What assets can a Maven component contain? Why can a missing POM cause issues for consumers?
3. Search returns version **1.4.0**, yet Maven still reports 404: what additional details should you check?
4. Which settings in Administration verify that **maven-public** operates as a group?
5. Why should a CI publisher account not hold admin privileges when it only needs to upload artifacts?
6. Why might a package on an upstream registry not appear when browsing a proxy repository?
7. How do you distinguish a Docker registry endpoint from Maven/npm repository URLs when Nexus shares a single primary hostname?
8. Why should you never run cleanup or delete assets to fix an empty Search result?

### Completion Criteria

You have completed this lesson when you can **open Browse to verify an artifact**, **use Search with appropriate filters**, **locate the right Administration sections to check configuration and permissions**, and then verify via Maven/npm/Docker clients in a realistic context. Connecting UI screens to the artifact path from CI to consumer is the foundation for running Nexus Repository as a controlled shared service.
