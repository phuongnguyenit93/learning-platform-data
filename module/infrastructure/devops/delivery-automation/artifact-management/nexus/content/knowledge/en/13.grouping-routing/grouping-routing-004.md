# Designing Shared Groups While Maintaining Internal Source Control in Sonatype Nexus Repository

## 1. The Challenge: One Convenient URL Must Not Cost You Artifact Source Control

Sonatype Nexus Repository centralizes storage, distribution, and governance of artifacts across the build/release chain. An organization typically runs **hosted repositories** for self-published packages, **proxy repositories** caching packages from Maven Central or external registries, and **group repositories** aggregating multiple repositories into a single endpoint for Maven, npm, Docker, or CI/CD pipelines.

For example, a Maven application simultaneously needs:

- Internal library: `com.acme.platform:customer-sdk:2.3.0` from `maven-releases`.
- External library: `org.apache.commons:commons-lang3:3.14.0` from Maven Central via `maven-central-proxy`.
- Occasionally an internal snapshot: `com.acme.platform:customer-sdk:2.4.0-SNAPSHOT` from `maven-snapshots`.

A `maven-public` group lets clients read via a single URL, yet also introduces risk: if an internal package is absent or the same coordinates appear in multiple members, clients may receive an **artifact from an unintended source**. If a public upstream hosts a package matching an internal namespace, this becomes a **dependency confusion** or supply-chain integrity issue.

Objectives of this lesson in the **Grouping and Routing** chapter:

1. Distinguish group aggregation, member order, and source-control mechanisms.
2. Design **shared groups** for developers/CI while separating release, snapshot, and publish flows.
3. Protect internal artifact namespaces when a proxy can reach public repositories.
4. Understand the distinct roles of **routing rules**, **content selectors**, **RBAC**, and **repository policies**.
5. Verify groups using actual content and source checks, not just HTTP 200.
6. Apply similar thinking to npm and Docker/OCI without confusing protocols.
7. Build checklists for operations, monitoring, incident response, and safe config changes.

> **Scope:** Examples illustrate Sonatype Nexus Repository 3, primarily **Maven 2**. URLs like `nexus.example.org`, `com.acme`, and repository names are hypothetical. UI field names, routing rule syntax/capabilities, content selectors, resolution behavior, and group features can vary by version, edition, or format. Verify against your live Nexus instance and test in a sandbox before applying to production.

## 2. Understanding Hosted, Proxy, Group, and Request Flow

### 2.1. Three Repository Types and Their Responsibilities

| Type | Where artifacts come from | What it is used for | Examples |
| --- | --- | --- | --- |
| **Hosted** | Pipelines or publishers with Nexus write permissions | Stores internal packages, releases, and snapshots | `maven-releases`, `maven-snapshots` |
| **Proxy** | Upstreams such as Maven Central or vendors | Fetches on demand and caches artifacts/metadata | `maven-central-proxy`, `vendor-maven-proxy` |
| **Group** | Aggregation of member hosted/proxy repositories | Single read endpoint for clients | `maven-public`, `maven-development` |

```mermaid
flowchart LR
    M["Maven / CI client"] --> G["maven-public (group)"]
    G --> H["maven-releases (hosted)"]
    G --> P["maven-central-proxy (proxy)"]
    P --> U["Maven Central"]
    H --> B[("Nexus blob store")]
    P --> B
    A["CI release publisher"] --> H
```

The diagram assumes both members share one blob store; in practice each repository can use a different blob store. **A group is not a fourth physical repository holding independent copies of every asset** and is generally not the target for Maven `deploy`. A group provides an aggregated endpoint; content is managed at the members.

### 2.2. A Group Is a Dispatch Layer, Not Proof of Origin

A request such as:

```text
GET https://nexus.example.org/repository/maven-public/com/acme/platform/customer-sdk/2.3.0/customer-sdk-2.3.0.pom
```

shows the client called the `maven-public` group, **not** that the POM came from internal hosted storage. Concluding origin requires examining group members, selection order, permissions, metadata, proxy caches, and actual server/asset evidence.

A group can return artifacts from hosted, proxy, or other members according to the resolution behavior of the **format and Nexus version**. In Maven, member order is essential to inspect when multiple sources share a path, yet you should not assume every metadata/response is picked purely by a "first member always wins" rule in every scenario.

## 3. Member Order: Necessary But Insufficient to Protect Internal Sources

### 3.1. Considered Ordering Example

A developer read group:

```text
maven-development (maven2 group)
  1. maven-releases       (internal hosted)
  2. maven-snapshots      (internal hosted)
  3. vendor-maven-proxy   (approved proxy)
  4. maven-central-proxy  (public proxy)
```

Internal hosted repos are usually placed ahead of proxies to **prioritize organization-managed sources** when paths collide. However, this configuration is **only a priority layer**—it does not stop a proxy from querying a colliding package when hosted lacks that asset.

For example:

1. An internal pipeline plans to release `com.acme.platform:billing-api:1.8.0` but has not published it yet.
2. A package with the same coordinates/path accidentally or maliciously appears on an upstream reachable by a proxy.
3. Maven requests those coordinates through the group.
4. Without namespace blocking or proper source controls, **falling back to the proxy** can return an artifact not published by your organization.

That is why you need **fail-closed behavior for internal namespaces**: if an artifact is missing in hosted, the request must fail per policy, **never automatically pull a colliding coordinate from a public source**.

### 3.2. Metadata Can Also Cause Confusion

With Maven, clients may fetch:

- Specific POM/JAR files, identified by path.
- `maven-metadata.xml` at artifact or snapshot level.
- Parent POMs, plugins, and transitive dependencies.

When multiple members hold data for the same groupId/artifactId, metadata and group resolution can affect which version Maven selects. Do not inspect only the JAR; inspect POMs, metadata, and related assets. If an organization uses **version ranges** or `LATEST/RELEASE` in legacy Maven setups, the risk of selecting an unintended version increases; prefer pinning approved versions.

### 3.3. Criteria for Selecting Member Order

| Criterion | Control question |
| --- | --- |
| Internal source | Which hosted repo is the canonical source for organization-owned groupIds? |
| Release/snapshot | Is this consumer permitted to read dynamic snapshots? |
| Vendor | Must a private vendor repository take precedence over Central? |
| Coordinate collision | If two members contain the same GAV, is there a policy to detect and handle it? |
| Proxy cache | Could cached stale content differ from upstream? |
| Read permissions | Do users/CI have permission to access the group endpoint and allowed content? |
| Availability | How might an offline member or failing upstream affect results? |

**Never use member order as your sole security control.** Combine routing rules, permissions, publishing policies, and source verification.

## 4. Designing Shared Groups by Consumer Audience

One group for everyone is easy to start with, yet struggles to enforce policies once projects have releases, snapshots, restricted vendor packages, and production environments.

### 4.1. Separate at Least Two Consumer Audiences

| User/flow | Proposed group | Illustrative members | Rules |
| --- | --- | --- | --- |
| Developers and dev CI | `maven-development` | Release hosted, snapshot hosted, vendor proxy, Central proxy | Includes snapshots when allowed; locks internal sources |
| Release/production CI | `maven-approved` | Release hosted + approved proxies/sources | No uncontrolled dynamic snapshots |
| Projects licensed for vendor SDKs | `maven-vendor-approved` | Release hosted + restricted vendor proxy + Central if needed | Restricted to teams with appropriate permissions/licenses |
| Publisher pipelines | **Never use a group as deploy target** | `maven-releases` or `maven-snapshots` hosted | Dedicated publish accounts, clear version/policy settings |

Example diagram:

```mermaid
flowchart TD
    DEV["Developer / CI build"] --> DG["maven-development"]
    PROD["Production / release consumer"] --> AG["maven-approved"]
    DG --> HR["maven-releases hosted"]
    DG --> HS["maven-snapshots hosted"]
    DG --> CP["maven-central-proxy"]
    AG --> HR
    AG --> CP
    CP --> MC["Maven Central"]
    PUBLISH["CI publish"] -->|Release| HR
    PUBLISH -->|Snapshot| HS
```

**Group names and counts are design examples.** You may have fewer or more groups depending on your organization. What matters is that each endpoint has a clear purpose, member set, permission policy, and source scope.

### 4.2. Why Should Production Groups Avoid Arbitrary Snapshots?

Maven dependency `com.acme:payment-sdk:2.4.0-SNAPSHOT` can resolve to newer timestamped builds via metadata. A deployment needing reliable rollback should reference **immutable releases** or vetted artifacts retained by policy. If production reads the latest snapshot from a shared group, identical coordinates can yield different bytes depending on build timing.

Keeping a release-only group for production paths limits accidental errors; still, continue controlling tags/versions, Maven effective settings, dependency locks/checksums, and access permissions.

### 4.3. Name Repositories to Reveal Intent

Use consistent names and descriptions such as:

```text
maven-releases          Hosted - internal releases, no redeploy
maven-snapshots         Hosted - internal snapshots
maven-central-proxy     Proxy - Maven Central, with routing rule
vendor-maven-proxy      Proxy - approved vendor upstream
maven-development       Group - dev/CI, includes snapshots
maven-approved          Group - release-only for approved paths
```

Avoid ambiguous names like `all`, `main2`, or `repo-new` without documentation. Repository URLs appear in Maven `settings.xml` and pipelines; renaming them can cause widespread 404 or 401 failures.

## 5. Protecting Internal Namespaces from Public Proxies

### 5.1. Identify Organization-Owned Namespaces

In Maven, namespaces are typically identified by `groupId`. Suppose Acme manages:

```text
com.acme
com.acme.platform
com.acme.security
```

Corresponding Maven paths:

```text
com/acme/...
com/acme/platform/...
com/acme/security/...
```

An internal library `com.acme.platform:customer-sdk:2.3.0` produces asset paths starting with:

```text
com/acme/platform/customer-sdk/2.3.0/
```

Do not rely on overly short prefixes like `com/ac`, which can accidentally block unrelated external packages. Manage the namespace list as an **organizational asset** with an owner and updates whenever new groupIds are added.

### 5.2. Role of Routing Rules on Proxies

In supported Nexus versions, **routing rules** allow configuring **allow/block behavior for specific paths on proxy repositories**. This is essential when preventing a public upstream from becoming a fallback source for internal namespaces.

Example rule objective:

> On `maven-central-proxy`, never fetch Maven paths under `com/acme/` from Maven Central. Dependencies under that namespace are served strictly from internal hosted repos or separately approved sources.

Conceptual **path regex** example:

```regex
^/?com/acme/.*
```

Intended meaning: match paths with an optional leading `/`, followed by `com/acme/`. **This pattern is not guaranteed to work verbatim on every Nexus version.** Verify how the UI evaluates paths, leading `/`, case sensitivity, URL encoding, regex syntax, and how the engine applies rules to your Maven format.

Typical rule modes include **BLOCK** (block matching paths) or **ALLOW** (allow only matching paths), though exact behavior and naming must be checked against your product version. For the requirement above, block internal paths on the **public proxy**, then test to verify external paths like `org/apache/commons/...` still work.

**A routing rule is not a "prioritize hosted in group" rule.** It governs how the proxy handles configured paths. Thus, even if group member order changes, the public proxy will not serve content from blocked internal namespaces.

### 5.3. Rule-Authoring Guidelines

| Situation | Approach |
| --- | --- |
| Organization-owned internal Maven namespace | Block those paths on public proxies; read from internal hosted |
| External vendor with its own approved namespace | Use a dedicated vendor proxy and corresponding permissions/group |
| Common public libraries on Maven Central | Keep paths outside internal namespaces allowed |
| One namespace shared by multiple internal teams | Standardize the authoritative hosted repo and publish process |
| Vendor SDK purchased using a groupId overlapping internal namespace | Solve with explicit source-of-truth design rather than broad vague exceptions |
| Proxying multiple formats | Evaluate paths/protocols individually; never copy Maven regex to npm/Docker |

For other group members such as `vendor-maven-proxy`, also assess whether a **second external source** could serve internal packages. Blocking only on Maven Central proxy while letting a vendor proxy substitute the same namespace can still defeat your control.

### 5.4. Avoid Overly Broad or Overly Narrow Rules

An overly broad regex can break valid dependencies; an overly narrow regex can miss:

- Group/artifact-level metadata like `com/acme/maven-metadata.xml`.
- Parent POMs and internal Maven plugins under similar namespaces.
- Snapshot paths, classifiers, or other POM/JAR extensions.
- Path variations caused by repository format or URL encoding.

Prepare **positive and negative test path sets** before promoting rules to production. If your Nexus version provides a rule/pattern test button in the UI, test the paths there. Never modify the database or blob store directly to force routing rules.

## 6. Routing Rules, Content Selectors, and RBAC Do Not Replace Each Other

Three frequently confused mechanisms:

| Mechanism | What does it control? | How is it used in this problem? |
| --- | --- | --- |
| **Routing rule** | Paths a **proxy** is permitted or forbidden to fetch/serve per supported mechanics | Stops Central proxy from supplying internal `com/acme/...` packages |
| **Content selector** | Content/path scope used to build **access privileges** per supported Nexus mechanics | Lets Team A read one area of a repo while restricting Team B from sensitive packages |
| **RBAC (role/privilege)** | Which objects/scopes a user/service account can read/browse/add/edit/delete/admin | Developers read; CI publishes to right hosted repo; admins change config under approval |

A **content selector granting read** does not necessarily stop a Nexus proxy from fetching the wrong package upstream if other roles hold broad access or rules are misapplied. Conversely, a routing rule blocking proxy paths **does not replace user authentication or publish permissions** on hosted repos.

A secure setup requires all of these together:

1. Hosted `maven-releases` allows only release CI to publish; releases disable redeploy by policy.
2. Developers/build CI have read access on necessary groups without edit/delete rights on repositories.
3. Public proxies have routing rules blocking internal namespaces.
4. Special vendor proxies have dedicated rules/scopes and are not implicitly trusted like hosted repos.
5. Changes to group membership/routing rules are admin-restricted and audited.
6. Release consumers use only organization-approved sources.

**Effective permissions accumulate across roles.** A selector-restricted role does not revoke broad permissions a user receives from another role. Inspect **effective permissions**, anonymous access, and actual group endpoints used by clients.

## 7. Practice: Creating a Source-Controlled Maven Group

### 7.1. Prerequisites

Assume you already have:

```text
Nexus base URL:          https://nexus.example.org
Maven internal hosted:   maven-releases
Maven snapshot hosted:   maven-snapshots
Maven Central proxy:     maven-central-proxy
Controlled group:        maven-development
Internal namespace:      com.acme.*
```

Configuration tasks must be performed by an authorized admin account. If repositories already exist, inspect existing membership and rules before modifying; do not create duplicate repositories under new names that fragment sources.

### 7.2. Step 1: Confirm Hosted as the Internal Source

In the Nexus UI, check **maven2 (hosted)**:

- `maven-releases` has **Version policy Release** and **Deployment policy Disable redeploy** per release process.
- `maven-snapshots` has **Version policy Snapshot** and an update policy suited for Maven timestamped snapshot/metadata deploys.
- Both use approved blob stores, are online, and have appropriate backup/retention.
- Publish permissions are granted only to required CI/service accounts—never admin accounts in Maven settings.

Internal rules must hold even when consumers bypass the group (e.g., calling the hosted URL directly).

### 7.3. Step 2: Apply a Routing Rule to External Proxies

In the **Routing Rules** administration area of Nexus (menu name varies by version):

1. Create a descriptive rule, e.g., `block-acme-namespace-from-public-upstream`.
2. Choose **block** behavior for internal paths using a pattern tested in the UI.
3. Assign the rule to **maven-central-proxy**, which accesses the public upstream.
4. Determine whether other vendor proxies need the same or specialized rules.
5. Document purpose, owner, rule version, and test-path evidence.

**Never attach the rule by mistake to internal hosted** to "protect" the namespace—that can prevent clients from reading valid internal artifacts. Routing rules generally apply to proxies; verify exact capabilities for your version first.

To avoid disruption, test rules on a **sandbox proxy/group**, then deploy to production under change control and verify client health.

### 7.4. Step 3: Create the Group and Select Members

Under **Administration → Repository → Repositories**, choose **Create repository → maven2 (group)** or edit an existing group. Example:

```text
Name: maven-development
Members (by design):
  1. maven-releases
  2. maven-snapshots
  3. maven-central-proxy
```

Before saving, verify repository format compatibility; Maven groups cannot directly include npm/Docker repositories. Check member order and sources of potentially colliding namespaces. Test after saving; **ordering is only one part of control**, not a replacement for routing rules.

A separate production group:

```text
Name: maven-approved
Members:
  1. maven-releases
  2. maven-central-proxy
```

Not every group needs vendor proxies or snapshots; include them only when consumers of that group have a valid need and permission.

### 7.5. Step 4: Configure the Maven Client via the Group

Example developer/CI build `settings.xml`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-development</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-development/</url>
    </mirror>
  </mirrors>
</settings>
```

If Nexus requires authentication, Maven `<servers>` must contain credentials matching the **mirror ID** `nexus-development` (not `central` when the mirror is active). Supply credentials via a secret manager/CI; never commit passwords.

Separate settings for release consumers can point only to `maven-approved`. With `mirrorOf=*`, all matching Maven repositories route through the group. If the group lacks a vendor/private upstream, builds needing that package will fail; the solution is to **design approved groups/sources properly**, not open a hidden direct-Internet exception bypassing controls.

**Publishing does not go through the mirror.** Maven `<distributionManagement>` must point to hosted `maven-releases`/`maven-snapshots` using a dedicated deploy account.

### 7.6. Step 5: Design Pre-Production Tests

Three core test cases:

| Test case | Sandbox setup | Expected result |
| --- | --- | --- |
| **A. Internal-present** | Hosted contains `com.acme:demo-lib:1.0.0` with canonical checksum; test upstream may contain a colliding GAV | Group returns the **internal hosted checksum** |
| **B. Internal-missing, upstream-collision** | Hosted lacks a test internal GAV; controlled sandbox upstream contains a file at the same path | Group **does not return the file from upstream**; verify routing rule blocked it |
| **C. Public-external-allowed** | Proxy can access public packages outside the internal namespace | Group still returns external artifacts properly from the allowed upstream |

**Case B matters more than simply eyeballing member order.** If internal is missing and upstream also lacks the package, HTTP 404 does not prove the anti-fallback rule works. Full verification requires a **controlled test upstream containing the exact colliding path**, or authoritative verification of rule matches + request routing/logs in an authorized environment. Never publish fake packages to Maven Central or public registries.

## 8. Verifying Artifact Origins with Checksums and Logs

### 8.1. Calling the Group Endpoint Directly

Suppose a test POM exists in sandbox hosted:

```bash
curl --fail --show-error --location \
  --output demo-lib-1.0.0.pom \
  --write-out 'HTTP %{http_code}\n' \
  'https://nexus.example.org/repository/maven-development/com/acme/demo-lib/1.0.0/demo-lib-1.0.0.pom'
```

Verify the SHA-256 of the downloaded content:

```bash
sha256sum demo-lib-1.0.0.pom
```

Compare against the **recorded checksum from the approved internal hosted artifact**, never blindly against a similarly named upstream package. On environments lacking `sha256sum`, use the equivalent hash utility.

If Nexus requires Basic Auth and the tool supports it, use `curl --user USERNAME` and enter the password interactively. Never log passwords in URLs/history/logs. Use TLS with a trusted CA; do not skip certificate validation.

An HTTP 200 and matching checksum provide stronger proof than merely "it downloaded," yet proving **routing rules prevent fallback** still requires the internal-missing case with a controlled colliding upstream as shown earlier.

### 8.2. End-to-End Maven Check with an Isolated Local Cache

```bash
mvn -B -ntp -s ./settings.xml \
  -Dmaven.repo.local=./.m2-group-routing-test \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:get \
  -Dartifact=com.acme:demo-lib:1.0.0 \
  -Dtransitive=false
```

Replace coordinates with a real sandbox artifact. Maven may also download the Maven Dependency Plugin and its dependencies; pick a plugin version permitted by your organization. An isolated test local repo avoids interference from developer caches.

Cross-check:

- Maven logs show `maven-development`, not direct calls to Central.
- The Nexus group returns metadata/POM/JAR properly; the client has read permission.
- The downloaded artifact checksum matches the internal release record.
- If a direct proxy request for an internal namespace is blocked, that is expected rule behavior; never disable rules just to make an improperly designed test pass.
- If offline/local cache satisfies it, Maven may send no new requests. Test commands do not prove routing unless real requests occur.

### 8.3. Recording Evidence Across Lookup Layers

| Evidence | What does it prove? | Limitations |
| --- | --- | --- |
| Maven log showing group URL | Client called the intended endpoint | Does not confirm which member served the asset |
| Nexus group membership | Sources configured as members | Does not guarantee actual source for every request |
| Routing rule + pattern test | Internal paths intended to be blocked on proxy | Requires end-to-end testing and version verification |
| Hosted asset checksum | Canonical bytes published by organization | Must verify exact version/asset and trusted records |
| Proxy/server logs | Can show member/upstream and requests | Detail varies by config/edition; protect secrets |
| Upstream sandbox collision | Verifies fallback risk is blocked | Execute only in organization-controlled environments |
| CI provenance/SBOM | Links artifact to commit, build, and dependencies | Does not replace permission/source verification |

If member identity cannot be observed with available tools, explicitly state the **evidence limitation** and add tests capable of proving origin. Never guess solely from the group name.

## 9. Maven Metadata, Snapshots, and Coordinate Collision Incidents

### 9.1. Metadata and Versions Can Affect Resolution

Maven can request `maven-metadata.xml` to list versions or resolve timestamped snapshots. When a group holds multiple members, metadata and cache states can cause clients to see unexpected versions if sources overlap.

Example:

```text
Hosted internal:
  com/acme/demo-lib/1.0.0/demo-lib-1.0.0.jar
  com/acme/demo-lib/1.1.0/demo-lib-1.1.0.jar

External proxy:
  com/acme/demo-lib/2.0.0/demo-lib-2.0.0.jar
```

If `com/acme/...` is strictly an internal namespace, Maven must never receive version 2.0.0 from external, even when hosted sits ahead of proxy in group members. External paths must be blocked with appropriate routing rules alongside internal release governance.

### 9.2. Snapshots Require a Separate Group for Mutable Environments

`1.2.0-SNAPSHOT` can point to multiple timestamped builds via `maven-metadata.xml`. For dev CI, that can be appropriate; for production, relying on dynamic snapshot aliases undermines reproducibility.

Operational guidance:

- Hosted snapshots accept publishes only from CI with snapshot publish rights.
- Developer groups include snapshots if needed.
- Production/release groups do not use arbitrary snapshots.
- Inspect Maven effective settings/profiles and snapshot `updatePolicy`; `mvn -U` affects Maven's update behavior, not Nexus proxy negative caches.
- For upstream snapshot proxies, also govern **Maximum metadata age**, negative caches, and upstream publish status.

### 9.3. Never Use Invalidate Cache as an Anti-Dependency-Confusion Measure

Invalidating caches makes Nexus proxies re-check upstreams, yet **does not determine whether an upstream is trusted for internal namespaces**. Without routing rules and group policies, refreshing caches can surface a colliding public package even faster.

Source protection must be designed **before** optimizing freshness, not patched via TTL adjustments after an incident.

## 10. Permissions When Using Shared Groups

### 10.1. Separate Three Account Categories

| Role/actor | Endpoint | Typical permissions |
| --- | --- | --- |
| Developer/CI build | `maven-development` or `maven-approved` | Read (browse if UI needed), no add/edit/delete |
| Release publisher | `maven-releases` hosted | Required publish permissions, not admin |
| Snapshot publisher | `maven-snapshots` hosted | Required snapshot publish permissions |
| Nexus administrator | UI/config for repositories, groups, and routing rules | Admin permissions per assignment/approval |
| Production consumer | Release-only group | Read and appropriately restricted permissions |

Nexus privileges can be scoped by repository, format, and action. Never assign `nx-all` or `admin` to every CI runner. With content selectors, verify exact path/format matching and **effective roles**; selectors do not revoke permissions granted by broader roles.

### 10.2. Anonymous Access and Group Permissions

If a group allows anonymous read, unauthenticated users may also download packages via anonymous permissions, per policy. When testing user demo permissions, compare authenticated vs. unauthenticated requests. HTTP 200 does not prove an assigned role granted access if anonymous is also permitted.

Especially for licensed vendor packages, do not add vendor proxies to broad anonymous groups if license terms forbid it. Create dedicated authenticated groups and content selectors as supported by your Nexus version.

### 10.3. Permissions Alone Do Not Solve Source Conflicts

Granting a user read access on a group does not ensure artifacts come from hosted. Once a group allows searching an unintended upstream, users can download that package under their granted read access. Therefore, combine **RBAC + routing rules + group design + checksum/source verification**.

## 11. Applying Considerations to npm Groups

npm also supports **hosted, proxy, and group** models in supported Nexus versions. Consumers configure the npm registry via:

```bash
npm config set registry https://nexus.example.org/repository/npm-public/
```

If the registry requires auth, use npm's token/credential mechanisms appropriately; never embed passwords in URLs or commit `.npmrc` files containing secrets.

### 11.1. Internal Sources and npm Namespaces

Internal packages can use an npm scope:

```text
@acme/design-system
@acme/platform-cli
```

Scopes identify managed namespaces, yet you must still inspect upstream repositories and organizational policies. If an npm group aggregates `npm-hosted` and `npmjs-proxy`, name collisions in both can obscure origins when hosted lacks a version or metadata changes.

Measures:

- Use organization-managed internal scopes.
- Ensure CI publishes to **npm hosted**, not into a group.
- Evaluate **routing rules or npm-compatible namespace controls** to stop public upstreams from serving internal packages when hosted lacks them.
- Verify npm registry URL, auth, caches, `package-lock.json`, and scope mappings in `.npmrc`.
- Compare package versions, integrity/hashes, and approved sources.

**Never copy Maven regex `com/acme/.*` verbatim to npm**: the npm protocol uses scoped paths, URL encoding, and distinct metadata. Observe actual requests and test format-specific patterns on your running Nexus version.

### 11.2. npm Dist-Tags Are Dynamic Labels

Package version `@acme/design-system@2.1.0` differs from labels like `latest` or `next`. Dist-tags can shift targets over time. A shared group does not turn a dynamic tag into an immutable release. When CI/production requires reproducibility, pin exact versions and integrity/lockfiles per policy.

## 12. Applying Considerations to Docker/OCI Groups

Docker registries also support hosted, proxy, and group repositories depending on Nexus version capabilities. Clients typically connect to a **registry endpoint** with an appropriate hostname/port or reverse proxy rather than Maven-style URLs.

Illustrative example (valid only once DNS, TLS, connector, and registry paths are configured):

```bash
docker login registry.example.org
docker pull registry.example.org/acme/base-runtime:1.4.0
```

If a Nexus Docker group combines internal hosted and external proxies, govern namespaces/repository names to avoid pulling unintended images, and configure Docker Bearer Token Realm/registry auth and reverse proxies for your live Nexus version.

### 12.1. Tags and Digests Are Not Like Maven GAVs

- Maven releases are typically identified by `groupId:artifactId:version` alongside POM/JAR files.
- Docker tag `base-runtime:stable` can change which manifest it points to.
- A Docker image manifest digest such as `sha256:...` identifies specific manifest content.

A group with multiple sources sharing a namespace/image name can return unexpected results without clear source policies. For reproducible production, prefer pinning approved digests and verifying provenance; **group member order is not a signature or digest verification mechanism**.

### 12.2. Routing Rules Must Follow Docker Paths and Semantics

Docker registry requests involve endpoints such as `/v2/.../manifests/...`, `/v2/.../blobs/...`, and token/auth flows. Never use Maven regex like `^/?com/acme/.*` assuming it protects Docker namespaces. Confirm product support for Docker proxy routing rules in your version, check exact request paths, and evaluate impacts on manifests/layers. Docker blobs can be shared by digest across images; policies must reflect protocol semantics rather than assumed directory names.

## 13. Runbook When a Group Serves the Wrong Package or Source

| Symptom | Initial hypothesis | Checks to run |
| --- | --- | --- |
| Maven gets wrong JAR checksum despite right GAV | Coordinate collision or altered source | Group members, direct hosted/proxy URLs, checksums, logs, provenance |
| Internal missing in hosted yet group still returns artifact | Proxy fell back to colliding upstream | Routing rules on **all external proxies**, namespaces, request logs |
| Dev group works but production fails | Production group intentionally excludes snapshots/vendors | Compare configurations and requirements; do not blindly expand production groups |
| Adding a proxy to group altered version resolution | Metadata/path collision, member order, or cache | Inspect member list, version pinning, cache/metadata |
| Maven gets 404 for valid external package | Overly broad routing rule, offline proxy, or missing group member | Pattern matches, direct proxy, policies, upstream |
| Maven gets 401/403 | Wrong credentials or RBAC/group permissions | Mirror/server IDs, anonymous, roles, content selectors |
| Maven plugin resolution fails while dependencies succeed | Misconfigured `pluginRepositories` or mirror | Effective POM/settings, group plugin sources |
| npm returns different package when internal scope missing | npm group/registry scope mapping, proxy fallback | npm registry URL, group members, format-appropriate path rules |
| Docker pulls unintended image/tag | Uncontrolled registry endpoint/group/namespace | Hostname/connector, tag/digest, auth, image provenance |
| Proxy cache refreshed yet group serves old content | Another member or client local cache | Check direct group/members, Maven/npm/Docker caches |
| Upstream outage fails many builds concurrently | Uncached dependencies or proxy timeout | Nexus logs, upstream health, retry/timeout, cache policy |
| Cleanup ran yet disk usage unchanged | Blob store maintenance/compaction | Check task status and backend; never delete blobs directly |

### 13.1. Layered Investigation Workflow

```mermaid
flowchart TD
    A["Client receives unintended artifact"] --> B["Record URL, GAV/package/image, checksum/digest"]
    B --> C{"Right group/registry endpoint?"}
    C -- No --> D["Fix settings/registry/CI config"]
    C -- Yes --> E["Inspect group members and order"]
    E --> F{"Does internal hosted hold the right artifact?"}
    F -- Yes --> G["Compare direct hosted vs. group content and logs"]
    F -- No --> H{"Could an external proxy serve the internal path?"}
    H -- Yes --> I["Check routing rules, namespaces, and policies"]
    H -- No --> J["Check local/metadata caches, permissions, and 404s"]
    G --> K["Retest in sandbox; verify checksum/provenance"]
    I --> K
    J --> K
```

Never clear caches or reorder groups immediately upon seeing wrong bytes. First **preserve evidence**; changing caches or groups can make symptoms vanish while hiding the root cause.

### 13.2. Incident Information Template

```text
Incident ID / timestamp:
Client + Maven/npm/Docker version:
Group/registry endpoint called:
Coordinates, namespace, path, version/tag/digest:
Expected hosted source and checksum:
Actual bytes/checksum received:
Group members and order:
Routing rules attached to each proxy:
Proxy upstream URL:
Client auth and permissions (do not store secrets):
Log/request IDs, cache state, metadata timestamp:
Pipeline impact assessment:
Actions, verification, and rollback decision:
```

For suspected dependency confusion incidents, store checksums, metadata, logs, Git commits, and CI runs in appropriate systems; never post tokens or internal artifacts to public channels.

## 14. Change Management, Backups, and Auditing

### 14.1. Group Membership Is Supply-Chain-Critical Configuration

Adding a new proxy to a group can open a **new download source** to many projects in a single change. Therefore, group changes need:

1. Statement of purpose and list of affected consumers.
2. Old/new repository member lists and ordering.
3. Analysis of colliding-namespace risks and accompanying routing rules.
4. Review of permissions, anonymous access, licensing, and upstream TLS/credentials.
5. Positive/negative test suite as described in Section 7.
6. Deployment plan, config rollback plan, and metric monitoring.
7. Approver/owner and change record.

Avoid changing production groups simultaneously with routing rules, proxy secrets, and retention without reason; smaller changes simplify isolating causes on failure.

### 14.2. Release Immutability and Retention Also Protect Sources

- Hosted release repos should use **Disable redeploy** and restricted publish rights to protect version identity.
- Hosted snapshot repos may allow updates, yet only for authorized dev teams and with clear retention.
- Proxy caches can be cleaned per policy; cleaning caches is no substitute for namespace protection.
- Backups must capture metadata/database, blob stores, and relevant configurations **in a consistent state**; test restores periodically.
- Never edit blob files or the Nexus database to "fix routing" or "fill in missing packages."

When rolling back after a group change, revert previous member/routing rule configs per procedure, then inspect artifacts/caches fetched during the misconfigured window. **Config rollback does not remove packages already stored in client local caches or dependency lockfiles.**

### 14.3. Tracking Metrics

| Category | Metric or evidence |
| --- | --- |
| Source integrity | Rate of valid checksums/provenance on checked internal artifacts |
| Namespace violations | Internal requests to public proxies blocked by rules |
| Group resolution | 404/401/403 errors, affected repo groups, Maven/npm/Docker latency |
| Cache | Metadata age, negative cache, cache hit/miss where metrics are available |
| Upstream | Timeouts, TLS errors, 5xx, rate-limiting, bandwidth usage |
| Security | Changes to routing rules, membership, roles, credentials, and audit events |
| CI/CD | Reproducibility, version pinning, checksums/digests, dependency confusion incidents |

Do not assume Nexus exposes every one of these metrics out of the box across all editions. Where direct metrics are unavailable, set up **safe periodic checks** or inspect supported product logs to monitor these risks.

## 15. Scenario Exercises with Answers

**Scenario A.** `maven-public` has members ordered `maven-releases` then `maven-central-proxy`. Hosted has not yet published `com.acme:auth-client:1.3.0`. Central proxy can serve a package with those coordinates. Is putting hosted first sufficient?

**Answer:** No. When hosted lacks the version, the group can fall back to the proxy. You must block internal namespaces at public proxies using supported routing rules/source controls, and verify with an upstream-collision sandbox test.

**Scenario B.** A rule blocking Maven path `com/acme/.*` is attached to `maven-central-proxy`. The group also includes an unrestricted `vendor-maven-proxy`, which can serve `com.acme:auth-client`.

**Answer:** The policy is still not closed. You must evaluate **all external sources capable of returning internal namespaces**, including vendor proxies and other groups. Inspect rules and actual members used by clients.

**Scenario C.** A company wants production to download Maven releases and npm packages from a single Maven group.

**Answer:** Not possible. Group repositories aggregate **compatible formats/protocols**; a Maven group cannot directly bundle npm repositories for the npm protocol. Design separate Maven and npm endpoints, each with its own source policies.

**Scenario D.** A developer has a read role on a restricted group, plus another role granting broad read across all repositories. Does a content selector on the restricted role block the broad permission?

**Answer:** No. Effective permissions are additive. You must inspect and remove unnecessary broad grants; content selectors do not negate privileges granted by other roles.

**Scenario E.** A Maven build succeeds via the group, yet the JAR checksum differs from the internal release record.

**Answer:** This signals a source or integrity issue to investigate. Pause promotion/deployment as appropriate, compare direct hosted vs. group, logs, group members/proxies, Maven caches, and checksums; do not merely invalidate caches to hide the symptom.

**Scenario F.** A new proxy rule accidentally blocks `org/apache/commons/...`, causing widespread Maven 404 errors.

**Answer:** The pattern is too broad or mis-scoped. Roll back the rule per procedure, review path matchers, and test the `public-external-allowed` case; never rewrite every POM or delete blobs to resolve 404s.

**Scenario G.** CI `mvn deploy` to `maven-public` fails with a permissions error.

**Answer:** Groups are read endpoints; CI must deploy to the appropriate hosted repository via `distributionManagement` with a least-privilege publish account. Never grant write access to groups/proxies as a "quick fix."

**Scenario H.** Docker `base-runtime:stable` via the group points to a newer manifest, yet deployment requires reproducing the earlier release.

**Answer:** Tags are mutable references per registry policy. Record/pin an approved manifest digest or immutable version, verify image provenance and deployment config; do not expect member order to substitute for digest pinning.

## 16. Group Design Acceptance Checklist

- [ ] Owner, purpose, and audience defined for every group; do not dump all sources into one unbounded endpoint.
- [ ] Member list and order documented; internal hosted is the canonical source for organization namespaces.
- [ ] Colliding GAV/package/image name risks analyzed, including when hosted **does not yet have** an artifact.
- [ ] External proxies enforce rules/policies preventing fallback into internal namespaces per supported format and version.
- [ ] **Internal-present**, **internal-missing/upstream-collision**, and **external-allowed** tests verified in sandbox or equivalent evidence.
- [ ] Maven groups used for reads; CI publishes to separate release/snapshot hosted repos with least privilege.
- [ ] Production groups exclude snapshots and unapproved vendor packages.
- [ ] Maven clients use mirrors/settings with accurate URLs and credentials keyed by mirror ID; tested with isolated local caches.
- [ ] Content selectors, RBAC, and anonymous access reviewed separately from routing rules.
- [ ] Caches/metadata never used to mask source incidents; checksums/provenance preserved.
- [ ] npm scopes and Docker tags/digests handled according to protocol without blindly copying Maven regex/policies.
- [ ] Membership/routing rule changes have approval, testing, auditing, and rollback plans.
- [ ] Runbooks exist for source collisions, 401/403, 404, upstream outages, and config rollbacks.

## 17. Summary

A **group repository** provides developers and CI/CD with a stable read URL, yet **a group alone does not guarantee artifacts come from the intended internal source**. Member order establishes priority; preventing fallback to colliding external packages requires protecting namespaces with proxy routing rules/policies, paired with RBAC, purpose-built groups, and immutable publishing workflows.

A design passes acceptance when it proves all three conditions: **existing internal artifacts come from the canonical source; missing internal artifacts are never substituted from public upstreams; and approved external artifacts resolve normally**. Verifying with checksums, origins, and live requests keeps shared groups both convenient and trustworthy for Maven, npm, Docker, and your organization's release pipeline.
