# Distinguishing Cache Refresh from Deleting Stored Artifacts in Nexus Repository

> **Chapter:** Proxy and Cache  
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`  
> **Context:** Sonatype Nexus Repository manages artifacts across build/release pipelines using hosted, proxy, and group repositories for Maven, npm, Docker/OCI, and other formats. Refreshing a cache is fundamentally different from deleting data; distinguishing the two protects reproducible builds, releases, upstream bandwidth, storage capacity, and CI/CD pipelines.  
> **Reference date:** 2026-11-30. UI button labels, permissions, policies, tasks, and recovery capabilities may vary by Nexus Repository version/edition and Cloud/self-hosted deployment. Examples are intended for labs or approved procedures only.

## 1. Lesson Objectives

After completing this lesson, learners will be able to:

1. Explain the differences among **Invalidate Cache**, **Delete Asset**, **Delete Component**, **Cleanup Policy**, and **Compact Blob Store**.
2. Understand what a proxy cache stores, why Maven/npm might still see old versions or 404s after upstream changes, and why deleting data is not the default way to refresh metadata.
3. Choose the **least-disruptive action** for scenarios such as: a newly released version not appearing, stale metadata, a package deleted upstream, a malicious package, disk nearing capacity, or search failing to show a component.
4. Use the Nexus UI and API to inventory artifacts, perform **targeted** cache invalidations, and delete artifacts only when approved.
5. Distinguish Nexus server cache from Maven `~/.m2/repository`, npm cache, and Docker client image layers.
6. Design runbooks, record pre/post-operation evidence, and monitor impacts on CI/CD, backup/restore, and release immutability.

**Key takeaway:** **Refreshing cache does not delete binaries**, while **deleting binaries does not guarantee updated information appears immediately**. Neither action automatically means “physical disk space has been reclaimed.”

## 2. Proxy, Hosted, Group, and Artifact Location

Nexus Repository supports these repository types:

| Type | Role | Who Owns the Data? | Implications for Caching and Deletion |
|---|---|---|---|
| **Hosted** | Stores Maven releases/SNAPSHOTs, private npm packages, or Docker images published by the organization | Nexus is the authoritative storage per organizational architecture | Deleting components/assets can **lose internal releases**; there is no default upstream to re-fetch from |
| **Proxy** | Fetches dependencies from Maven Central, npmjs, Docker Hub, or private upstreams | Upstream is the origin; Nexus holds cached copies | Deleting cached artifacts may force Nexus to **re-download** when clients request them and upstream still serves them |
| **Group** | One unified read URL across multiple same-format hosted/proxy repos | Member repositories still hold the binaries | Invalidating a group can affect multiple members; “deleting in a group” is no substitute for acting on the source repository |

Maven model example:

```mermaid
flowchart LR
  M["Maven / Gradle / CI runner"] --> L["Local repo ~/.m2"]
  L -->|"cache miss or check needed"| G["maven-public · group"]
  G --> H["maven-releases · hosted"]
  G --> P["maven-central · proxy"]
  P --> N["Proxy cache:\nJAR, POM, metadata, not-found"]
  N -->|"miss / cache expired"| U["Maven Central · upstream"]
```

**A group does not create a second binary copy** for each member. When requests arrive through a group, Nexus selects the source based on member ordering and protocol logic. If an artifact shares the same coordinates in multiple members, changing order can change which content clients receive. Therefore, before deleting or invalidating, identify **which hosted or proxy repository** actually holds the component/asset.

### 2.1. An “Artifact” in Nexus Is Not Always a Single File

Terminology:

- **Component:** a logical package unit (e.g., Maven `com.acme:billing:1.4.2` or npm `@acme/lib@1.4.2`). One component may contain multiple assets.
- **Asset:** a specific file/object such as a Maven `.jar`, `.pom`, `maven-metadata.xml`, or npm package metadata/tarball, depending on format.
- **Blob:** binary/metadata bytes stored in a **blob store**; relational metadata lives in the Nexus database.
- **Cached negative result:** a 404/not-found failure indicator remembered by Nexus briefly to avoid hammering the upstream.
- **Local client cache:** data on developer/runner machines; **not** server cache.

Deleting **one asset** has a different scope from deleting an **entire component and its related assets**. In Docker, tags, manifests, digests, and layers share references; deleting an object carelessly can break pulls by tag or digest.

## 3. The Most Important Decision Matrix

| Operation | Primary Effect | Deletes Existing Artifacts/Bytes? | When Appropriate? | Risks |
|---|---|---|---|---|
| **Invalidate Cache** (proxy/group) | Expires metadata/component cache age, clears **Not Found Cache**, so subsequent requests recheck upstream | **No**; does not re-download everything automatically | New version missing, cached 404, metadata needs recheck | Higher upstream requests/latency; on groups, affects multiple members |
| **Delete Asset** | Removes a single stored asset from a repository | **Yes** at the served-content level; physical byte reclamation may lag | Specific corrupt/wrong asset, forcing re-fetch of verified proxy data, special npm metadata cases | Missing file, broken manifest/POM/metadata, may immediately re-fetch |
| **Delete Component** | Removes logical package/version and associated assets | **Yes** at component level; may remain soft-deleted until compaction | Disallowed component, approved rollback/deletion workflow | Lost release, impacts consumers and audit trail |
| **Cleanup Policy** | Automatically selects/deletes old/unused components by age/usage/version on a schedule | **Yes**, per rule scope; may soft-delete | Managing proxy/snapshot space, approved retention | Deletes many versions; hard to catch if rule is misconfigured |
| **Compact Blob Store** | Reclaims blobs marked deleted, per backend/task | **Yes**, typically hard-deletes/reclaims storage | After cleanup/deletion when disk space must be freed | May lose soft-deleted recovery ability, adds I/O load |
| **Rebuild Search Index** | Re-syncs search index so search shows existing components/assets | **No**; does not fix stale proxy content | Search UI misses results while GET/Browse work | CPU/I/O cost; sometimes confused with Maven metadata |
| **Clear Maven/npm/Docker local cache** | Refreshes data on **a single client/runner** | Client-side only; untouched in Nexus | Only one client sees stale data or corrupt local metadata | Re-download cost, can wipe locally built packages |
| **Delete Repository** | Removes entire repo config/data depending on features and version | **Very broad** | Only during planned decommissioning | Loss of URL, members, permissions, content, and build capability |

Notably: **Invalidate Cache is not “Clear cache data.”** Sonatype's [Repository Actions](https://help.sonatype.com/en/repository-actions.html) documentation explicitly states that invalidation resets check ages and not-found cache, **without deleting components or re-downloading all binaries**. On a group, the action can affect members and metadata held by the group.

### 3.1. Distinguishing “No Longer Visible to Users” from “Bytes Reclaimed”

A component deleted via UI/API or cleanup may **disappear from Browse/GET**, yet its blob remains **soft-deleted** and still occupies space until compacted or processed by object storage. Therefore:

```text
Gone from UI             ≠  blob gone from disk
Invalidate Cache         ≠  delete asset/component
Delete Component         ≠  immediate full disk reclamation
Rebuild Index            ≠  restore deleted binaries
```

Never manipulate files inside a blob store manually for a “quick cleanup”: deleting files directly on the filesystem/S3 desynchronizes the metadata database from binaries, causing errors that cannot recover automatically.

## 4. How Nexus Proxy Decides Whether Cache Is Still Valid

A proxy operates with this logic:

1. Client requests a package or metadata through the proxy (or via a group to the proxy).
2. If the asset is **not cached**, Nexus queries remote, stores permitted results, and returns to the client.
3. If the asset **is cached**, Nexus evaluates cache age/policies and may serve immediately.
4. When cached data reaches check age, Nexus sends a conditional or refresh request upstream to confirm updates; this does not necessarily re-download binaries.
5. If upstream returns 404, Nexus may store a **negative cache** entry per TTL to reduce futile requests.

### 4.1. Maximum Component Age

Under **Settings → Repositories → proxy → Cache** (exact placement varies by UI):

- **Maximum Component Age**: minutes Nexus keeps a cached component before checking remote for changes.
- `1440` minutes = 24 hours; Sonatype documents this as a common proxy default.
- `-1`: never recheck already-cached components; reasonable when upstream enforces **immutable releases**, if approved.
- `0`: check for updates on every eligible request; increases outbound requests, does not wipe/re-download all binaries.

For Maven Central, immutable releases reduce requests; for upstreams allowing redeployments or releasing multiple times daily, set appropriate TTLs—though **fixing the release process to be immutable** is preferable to continuous revalidation.

### 4.2. Maximum Metadata Age

- Governs when Nexus re-queries **metadata**, such as Maven `maven-metadata.xml`, npm packuments/version lists, or registry-specific indexes.
- May need to be shorter for repositories with frequent new versions.
- Sonatype documents that for certain **component metadata**, the proxy evaluates the **greater** of Maximum Component Age and Maximum Metadata Age to determine the next remote check; **do not assume metadata=0 guarantees instant visibility of new versions**.
- Also consider upstream `ETag`, `Last-Modified`, CDN caches, and Nexus version/format behavior.

**Distinction:** Maximum Component/Metadata Age is **Nexus server-side caching**, whereas Maven `updatePolicy`, `-U`, or npm cache are **client-side**. The two policy sets operate independently.

### 4.3. Not Found Cache (Negative Cache)

When a package does not yet exist upstream, Nexus can record the “absent” result and avoid immediately re-querying:

```mermaid
sequenceDiagram
  participant C as CI Client
  participant P as Nexus Proxy
  participant U as Upstream Registry
  C->>P: GET package version 2.1.0
  P->>U: GET (uncached)
  U-->>P: 404 Not Found
  P-->>C: 404, store Not Found Cache
  Note over U: Upstream publishes 2.1.0
  C->>P: GET 2.1.0 again
  P-->>C: May return 404 from Negative Cache
  Note over P: TTL expires or Invalidate Cache
  C->>P: GET 2.1.0
  P->>U: Recheck
  U-->>P: 200 + artifact
  P-->>C: 200, save to proxy cache
```

**Default TTL is commonly 1440 minutes (24 hours)** on proxies, though always verify the active setting. Disabling negative caching completely can spike requests and trigger upstream rate limits; only lower TTL when fast visibility is genuinely needed and the cost is accepted.

### 4.4. When Invalidate Cache Is Not Enough

Invalidating **cannot force an upstream to change metadata** if the upstream keeps returning HTTP `304 Not Modified` based on an unchanged ETag/Last-Modified. Sonatype documentation on **stale npm metadata after a public registry deletes a tarball** describes a rare case:

- Upstream deletes a policy-violating/malicious tarball yet **fails to update** metadata validation headers.
- Nexus cached the old npm packument; Invalidate Cache re-queries upstream and still hears **metadata unchanged**.
- With clear evidence, Sonatype advises **deleting only that specific package's metadata asset** inside the **npm proxy**—**not deleting the parent folder**—and then refreshing the client's local npm cache. If a new version exists and upstream properly updated metadata, invalidation or waiting out cache age suffices.

This is a **metadata-handling exception**, not advice to “delete metadata for every npm error.” Record repo, package, response headers, asset ID, run security checks, and assess impact before deleting. Source: [Handling Stale npm Metadata After Registry Package Deletions](https://support.sonatype.com/hc/en-us/articles/44588764417171-Handling-Stale-npm-Metadata-in-Nexus-Repository-After-Registry-Package-Deletions).

## 5. Invalidate Cache: Safer Refresh Than Deleting Data

### 5.1. When Should You Invalidate?

Appropriate indicators:

- Upstream just published a new version, yet the Nexus proxy still reports **Not Found**.
- Maven SNAPSHOT metadata did not update according to expected cache age.
- Group aggregated metadata is stale after a member/upstream update and permissions/URLs are verified.
- An administrator just tuned cache-age/negative TTLs and wants immediate effect on the next request within the chosen scope.

**Do not invalidate** solely because:

- A user has a stale Maven `~/.m2` or local npm cache.
- A hosted release has not yet been published by CI.
- A group is missing the proper hosted member.
- 401/403 errors due to credentials and roles.
- You want to reclaim disk space or purge malware from the repository.
- Search index lacks entries while downloads still work.

### 5.2. UI Procedure

1. Confirm the **correct environment**: dev/staging/prod, Nexus URL, edition/version.
2. Verify **repository name and type**. For instance, Maven Central is `maven-central` **proxy**, not `maven-public` group.
3. Under **Settings → Repositories** (Classic UI typically **Settings → Repository → Repositories**), select the exact proxy.
4. Trigger **Invalidate Cache** and confirm, if your account is authorized.
5. Do not expect JARs/POMs to disappear. The **next request** is what triggers remote revalidation.
6. Run a controlled GET on metadata/component and check HTTP status, response body, Nexus logs, and upstream.
7. Document timestamp, scope, operator, reason, and post-change request count/latency.

If **invalidating a group**, Sonatype notes it affects member caches and group metadata; list the members first and prefer targeting an individual proxy when sufficient. In environments with many CI runners, broad invalidation can cause simultaneous upstream request spikes.

### 5.3. Cache Refresh API

The Nexus REST API includes:

```http
POST /service/rest/v1/repositories/{repositoryName}/invalidate-cache
```

This API applies to a **proxy or group**. Example run in a **lab**, with an authorized admin account and secret stored in a protected `.netrc` file:

```bash
# NEXUS_URL=https://nexus.example.internal (no trailing slash)
# NEXUS_NETRC=/protected/path/.netrc
# Cache-mutating operation; run only after approval.
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  -X POST \
  "$NEXUS_URL/service/rest/v1/repositories/maven-central/invalidate-cache"
```

**A successful HTTP call does not mean metadata has already been re-downloaded**: you must issue an appropriate request afterward and inspect the result. If a local client still holds a 404 state, handle the client after verifying the server.

Never call `DELETE /service/rest/v1/repositories/{repositoryName}` to “clear cache”: that endpoint **deletes the entire repository**, which is far more destructive and completely different from `POST .../invalidate-cache`.

## 6. Delete Asset and Delete Component: Deleting Real Data

### 6.1. The Difference

| Object | Maven/npm Example | What Happens When Deleted |
|---|---|---|
| **Asset** | A `.jar`, `.pom`, npm metadata document, or `.tgz` tarball | That specific asset is no longer served as before; sibling assets of the component may still exist |
| **Component** | Maven GAV `com.acme:billing:1.4.2` or npm `@acme/lib@1.4.2` | The component/version and its associated assets are removed per format and operation |
| **Folder** (Browse/API) | Entire Maven group/artifact/version branch or npm package tree | Can span many components/assets; **high risk of broad deletion** |
| **Repository** | `maven-central`, `maven-releases` | Deletes the entire repository container and potentially its data/config; **not cache cleanup** |

Use **Delete Asset** only when targeting a specific file; use **Delete Component** when removing an entire package/version. However, for formats like Docker, relationships across tags, manifests, and layers are intricate; check references and downstream impact before deleting.

### 6.2. Proxy: Deleting Cache Allows Re-Fetching on Next Request

Suppose the `maven-central` proxy holds:

```text
org/example/lib/1.2.3/lib-1.2.3.jar
```

If an admin deletes the cached asset/component while the **upstream still serves** `lib:1.2.3`, the next client GET can cause Nexus to **re-download** the package from upstream. Deleting from cache is **not** a mechanism to ban a dangerous dependency while the upstream still exposes it.

If the artifact has vanished upstream, new requests may return 404 and populate negative cache. If the upstream copy at the same coordinates now has different bytes, re-fetching can break reproducibility for builds expecting immutable releases. Therefore, “deleting cache to force downloading a new binary” must be treated as an **artifact supply change**, not a routine technical tweak.

### 6.3. Hosted: Deleting Can Destroy the Source of Truth

For an internal hosted `maven-releases` repo, there is no remote upstream for Nexus to re-query. Deleting `com.acme.billing:billing-client:1.4.2` can prevent production/rollback environments from downloading that version.

Before deleting from hosted:

1. Inventory clients using the version; check builds, release notes, SBOMs, staging/prod environments, and rollback needs.
2. Check retention, backups, and restore capabilities per version/edition.
3. Obtain a change request, owner, approver, and rollback plan.
4. Record **component ID, asset IDs, checksums, and URLs** before acting.
5. After deletion, verify status on both **direct hosted** and **group** endpoints; if another group member holds the same coordinates, clients may receive **a different copy** instead of 404.
6. Monitor downstream consumers; do not automatically republish the same version just to “make it work again.”

**Important note:** on Nexus Repository **3.99.0+ with licensing and Trash support**, manual deletions in hosted repositories can move components/assets/repositories to **Trash**, permitting restoration within the configured retention period. However, **cleanup policies do not send items to Trash**, and older versions/editions lack this capability. Never assume “soft-deleted blobs exist” means a Restore button is available. See [Recover Deleted Entities From Trash](https://help.sonatype.com/en/trash.html).

### 6.4. Inspecting via API Before Deletion

Nexus REST API provides read endpoints for identification:

```http
GET /service/rest/v1/assets?repository=maven-central
GET /service/rest/v1/components?repository=maven-central
GET /service/rest/v1/assets/{id}
GET /service/rest/v1/components/{id}
```

Lists can be **paginated** via continuation tokens and return object IDs; do not confuse download URL paths with Asset/Component API IDs.

Example **read-only** asset listing:

```bash
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  "$NEXUS_URL/service/rest/v1/assets?repository=maven-central" |
jq '{items: [.items[] | {id, path, repository, downloadUrl}], continuationToken}'
```

When multiple items exist, handle pagination; never grab the “first item” as the deletion target. Cross-check `repository`, `path`, `format`, component coordinates, and business owner. Before taking action, export a record of IDs/paths/checksums to your approved change ticket.

Corresponding **deletion** endpoints:

```http
DELETE /service/rest/v1/assets/{id}
DELETE /service/rest/v1/components/{id}
```

**Never run DELETE commands in general exercises against production.** When demonstrating write APIs in a lab, use a least-privilege account, select the **exact asset ID verified via GET**, confirm environment/backups, and execute under a change ticket. A successful DELETE may be irreversible; never treat it as a “cache refresh.”

### 6.5. Never Delete a Folder to Refresh One npm Metadata Asset

In the scenario where an npm packument is stale because upstream removed a tarball without changing ETag, Sonatype advises **Delete Asset** on the **specific package metadata** and stresses **do not choose Delete Folder**. A folder can contain many versions, tarballs, and components, creating a massive unintended deletion risk.

Use this only after confirming upstream still holds valid metadata, security policies allow it, and invalidation failed. Record package name, URL, asset ID, `ETag`/`Last-Modified` headers, before/after responses, and client `npm cache` refresh actions. Never delete an entire npm proxy or reset a blob store over a single metadata document.

## 7. How Does Cleanup Policy Differ from Manual Actions?

**Cleanup Policy** automatically selects old/unused components so scheduled tasks can delete them. This is **data lifecycle management**, not a fix for a single stale 404.

Criteria vary by format/edition and can include:

| Criterion | Meaning | Risk If Misused |
|---|---|---|
| **Component Age (Days)** | Age since downloaded to proxy or uploaded/updated in hosted | Deletes infrequently published versions still needed in production |
| **Component Usage (Days)** | Time since last download; if never downloaded, counted from publish/update date | Deletes seldom-used yet critical rollback artifacts |
| **Release Type** | Targets only releases/prereleases per format | Misclassifies snapshots/prereleases relative to org versioning rules |
| **Retain Select Versions** | Keeps the N newest versions per group/coordinates (where supported) | May remove versions needed for reproducibility/rollback; check version advisories |
| **Asset Name Matcher** | Matches assets/components by pattern in supported formats | Overly broad patterns can wipe unexpected components |

Per current Sonatype documentation, **Cleanup Policies** configuration is documented for licensed editions (Pro/Pro+/Enterprise, Cloud); verify your instance's entitlements. Other cleanup tasks exist depending on version/edition. **Do not assume a feature is available simply from seeing a Pro screenshot.**

Recommended workflow:

1. Define **scope**: upstream proxy caches, hosted snapshots, hosted releases; never lump everything into one rule.
2. Establish a written retention policy approved by product/QA/security teams.
3. Build specific rules; run **Preview Cleanup Policy Results** beforehand.
4. Save the list of components slated for deletion; cross-check against deploy manifests, SBOMs, and release/rollback inventories.
5. Run cleanup on schedule and watch for missing-dependency errors.
6. Only **compact** once soft-deleted blob retention has elapsed and backup/restore readiness is confirmed.
7. Re-evaluate after major changes in Nexus version, edition, topology, or component volume.

**Preview is a point-in-time snapshot**, not an absolute guarantee of what runs later: usage/age can shift between preview and execution. On certain versions/formats, **Retain Select Versions** has documented bug advisories; review advisories and versions before enabling or compacting.

Sources: [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html) and [Tasks](https://help.sonatype.com/en/tasks.html).

## 8. Soft Delete, Hard Delete, and Compact Blob Store

Typical sequence on self-hosted Nexus:

```mermaid
flowchart LR
  A["Active component\nGET 200"] --> B["Delete / Cleanup\nno longer served"]
  B --> C["Blob marked soft-deleted\nmay still occupy disk"]
  C --> D["Compact Blob Store\nafter retention if applicable"]
  D --> E["Blob hard-deleted\nspace reclaimed"]
```

**Distinguish three states:**

- **Active:** database and blob allow GET; Browse/REST display the component.
- **Deleted/soft-deleted:** component disappears from normal active queries; bytes may remain in the blob store, with recovery depending on features/version/backups.
- **Compacted/hard-deleted:** blob is physically removed per storage backend; recovery typically relies solely on backups or object-storage versioning (if enabled).

On self-hosted deployments, the **Admin – Compact blob store** task reclaims space after cleanup; starting in Nexus **3.80.0**, the **Blobs Older Than** option preserves deleted blobs for an extra number of days before compaction. On **Cloud**, Sonatype manages compaction schedules, actual deletion delays, and object-storage policies. On **S3/Azure**, lifecycle/garbage-collection mechanics differ from local filesystems; never assume storage/object counts drop immediately upon task completion.

### 8.1. Why Disk Usage Might Not Drop Even After Massive Deletions

Suppose a proxy cache holds 250 GiB and cleanup deletes 100 GiB of old components. Afterward:

- Component counts and item lists drop.
- The blob store still holds many soft-deleted files.
- Physical disk usage has not shrunk proportionally until compaction/lifecycle finishes.
- Some space belongs to indexes, metadata, temporary uploads, or blobs outside the rule.
- Shared/referenced data (especially Docker layers) is retained as long as anything still references it.

Do not conclude “cleanup failed to run” just because filesystem usage did not drop right away; inspect task status, logs, blob store metrics, and compaction schedules.

### 8.2. Avoid Compacting Before Conditions Are Met

Never run compaction recklessly on a blob store with recovery issues, unverified backups, or a newly discovered accidental cleanup deletion. On some object stores, hard deletion is irreversible from Nexus's perspective. Pause risky tasks, preserve evidence, and verify restore capability for your version/edition before proceeding.

## 9. Nexus Cache Is Not Maven, npm, or Docker Client Cache

**Server invalidation completing while one machine still downloads an old version** does not prove the operation failed; the client may be using its own cache.

| Client | Local Cache | Safe Diagnostics |
|---|---|---|
| **Maven/Gradle** | `~/.m2/repository` or Gradle caches; metadata, `.lastUpdated` files | Try `mvn -U` for versions/SNAPSHOTs, fresh local test repo; inspect settings mirrors |
| **npm** | `~/.npm` cache, lockfile with resolved tarball URLs | Check `npm config get registry`, `package-lock.json`; if genuinely stale, run `npm cache verify` or guided cleanup |
| **Docker** | Pulled images/layers on the daemon/build node | Distinguish image tag vs. digest; test from a clean/different client, pull exact ref, do not wipe all images blindly |
| **CI runner cache** | Platform tarball/volume caches potentially holding Maven/npm/.docker data | Try a clean/isolated runner; inspect cache keys, never cache secrets |

Maven example:

```bash
# Refreshes client update policy only; DOES NOT delete Nexus data.
mvn -B -ntp -s ci-settings.xml -U dependency:tree

# Test with a fresh/isolated local repo; run in dev/lab environment.
LAB_M2="$(mktemp -d)"
mvn -B -ntp -s ci-settings.xml \
  -Dmaven.repo.local="$LAB_M2" \
  dependency:tree
```

`-U` does not force a Nexus proxy to ignore Maximum Metadata/Component Age or Negative Cache; it only governs Maven client behavior. `mvn -o` never contacts Nexus even when the server cache is hot. `mvn clean` only deletes project build outputs, not `.m2`.

npm example:

```bash
npm config get registry
npm cache verify
# Only with evidence of corrupt local npm cache and per runbook:
# npm cache clean --force
```

**Do not make `npm cache clean --force` a default step**, as it wipes local caches and increases network load. If a lockfile's `resolved` URL points straight to npmjs.org, changing Nexus server cache cannot fix the client-side URL.

With Docker, mutable tags can move across digests; to guarantee CD runs the approved image, use **digests** in deployment manifests rather than relying solely on registry proxy invalidation.

## 10. Real-World Scenarios and the Right Choice

### Scenario A — Upstream Just Published a New Version, Nexus Still Returns 404

**Context:** Maven Central or an upstream Nexus just published `com.vendor:lib:2.4.0`, yet `maven-public` returns 404.

1. Verify GAV/path and confirm the version truly exists upstream.
2. Verify the group includes the right proxy and the read account has sufficient permissions.
3. Try GET directly against the proxy with a valid account.
4. Inspect **Not Found Cache TTL**, proxy/upstream status, proxy remote URL, and metadata cache.
5. If evidence points to negative caching: **Invalidate Cache on that exact proxy**, or wait out TTL if non-urgent.
6. Re-request and verify the POM/JAR files and checksums.

**No asset deletion is needed** because the root cause was caching a “missing” response, not a bad binary.

### Scenario B — New Maven SNAPSHOT Exists, Build Pulls Older Copy

1. Confirm CI published the new SNAPSHOT to the right hosted or upstream repo.
2. On the Maven client, check `updatePolicy`, `.lastUpdated`, and test `-U` / fresh local repo.
3. On the Nexus group, inspect member order and metadata returned by the group.
4. If via proxy, check Maximum Metadata Age and upstream health.
5. Only invalidate proxy/group if server metadata is proven stale; never delete release JARs.
6. Log the exact resolved timestamped SNAPSHOT in build logs.

**Do not use deletion** to “fix” a stale local `.m2` cache on a client.

### Scenario C — npm Registry Removed Malicious Package, Packument Still Lists Version

1. Confirm upstream security advisory and dangerous package/version/digest.
2. **Block consumers from continuing to use it** via policies/quarantine/firewall/ACLs/denylists; deleting locally or from proxy alone fails if upstream still serves it.
3. Check whether upstream actually removed the tarball; distinguish stale metadata from binary bytes.
4. Invalidate that exact npm proxy and observe ETag/Last-Modified and response; if still stale per Sonatype's documented edge case, delete the **specific metadata asset** per guidance and approval.
5. **Do not Delete Folder.** Then perform controlled npm client cache refresh and test `npm view`/`npm install` on a test runner.
6. Audit SBOMs, lockfiles, and containers/images built from the compromised package; fixing server cache alone does not make production binaries safe.

**Never assume metadata listing a version means the tarball is downloadable.** Metadata and binaries live in different states; reading package metadata is no substitute for testing byte downloads.

### Scenario D — Need to Reclaim 200 GiB on Proxy Cache

- Do not use Invalidate Cache: it **does not free disk space** and can increase download traffic.
- Inventory proxy caches, blob stores, reuse rates, and how long dependencies must survive upstream outages.
- Build a **Cleanup Policy** matching your entitlement/version, preview it, and record candidate components.
- Run scheduled cleanup; wait for or schedule **Compact Blob Store** per backend/retention.
- Monitor reclaimed disk, cache hit/miss impact, outbound traffic, and upstream costs.
- Never apply proxy cache cleanup rules to **hosted releases** needed for production/rollback.

### Scenario E — Search UI Misses Component, Yet GET URL Returns 200

Not necessarily stale cache. If the component appears in **Browse/GET**, the problem may be the **search index**. Run **Rebuild Index** or the **Repair – Rebuild repository search** task per documentation rather than deleting and re-fetching the artifact.

For Maven, rebuilding the search index is completely distinct from fixing `maven-metadata.xml`; do not mix the two concepts. On large instances, index rebuilds consume significant CPU and I/O.

### Scenario F — Hosted Release Accidentally Deleted

1. **Halt any cleanup/compaction** that could destroy recovery options and assess blast radius.
2. Check whether your Nexus version/edition has **Trash** with active retention; if so, follow Sonatype's restore procedure.
3. If Trash is unavailable or expired, restore from a consistent database/blob store backup—never copy individual files into the blob store manually.
4. Verify POM/JAR/npm tarball/OCI digests, group membership, and ACLs after restoration.
5. Write an incident report, tighten roles, restrict delete permissions, and review retention policies.

**Do not assume a file can be restored merely because its soft-deleted blob remains on disk.** Recovery mechanics and metadata depend on version.

## 11. Triage Flow: Choose Invalidate or Delete?

```mermaid
flowchart TD
  A["Package missing / stale / wrong content"] --> B{"Artifact exists on upstream/hosted?"}
  B -->|No| C["Check publish, GAV, namespace,\nremote status, and permissions"]
  B -->|Yes| D{"Issue isolated to one client?"}
  D -->|Yes| E["Check local Maven/npm/Docker cache,\nsettings, lockfile, updatePolicy"]
  D -->|No| F{"Nexus returning 404 or stale metadata?"}
  F -->|Yes| G["Check proxy/group, TTL,\nNegative Cache, remote headers"]
  G --> H{"TTL/negative staleness matches?"}
  H -->|Yes| I["Invalidate specific proxy\nthen re-GET"]
  H -->|No| J["Check metadata edge case,\nNexus version, and logs"]
  F -->|No| K{"Bad/corrupt binary must be removed?"}
  K -->|Yes| L["Approval, backup, identify asset/component\nthen selective Delete"]
  K -->|No| M["Check search index,\nroles, group members, checksums"]
  I --> N["Verify outcome,\nclient readback & audit"]
  J --> N
  L --> N
  E --> N
```

Align the action to the exact goal before proceeding:

- **Make a new version appear:** check upstream, client, metadata/negative cache, **invalidate**.
- **Remove a banned package:** apply security policies/quarantine/ACLs plus **approved deletion**; check local caches and CI/CD images too.
- **Reclaim disk space:** **cleanup + compact** per retention and backend.
- **Fix Search UI:** **rebuild index**, do not delete binaries.
- **Undo accidental deletion:** check **Trash (if available)** or backup/restore, do not invalidate.

## 12. Controlled Execution Runbook

### 12.1. Pre-Operation Checklist

Record:

```text
Nexus base URL / environment: ________________________________
Nexus version / edition / Cloud-self-hosted: ___________________
Repository name / format / type: _______________________________
Proxy remote URL / group member order: _________________________
Package GAV / npm name+version / OCI ref+digest: _______________
Asset path / component ID / asset ID (if delete needed): _______
Observed symptom + prior HTTP response: ________________________
Client tool/version, lockfile, local cache: ____________________
Cache Component Age / Metadata Age / Negative Cache TTL: _______
Upstream response + ETag/Last-Modified: ________________________
Direct proxy/hosted + group read paths: ________________________
Checksum/source/digest evidence: _______________________________
Goal: refresh / ban / free disk / repair index: ________________
Authorization and approver: ____________________________________
Backup/rollback/retention for delete: __________________________
Change window, request impact, monitoring plan: ________________
```

### 12.2. Read-Only Checks Before Intervening

Example using a Maven POM known to exist upstream:

```bash
# Run GET with a read-only account in the lab.
# NEXUS_URL and NEXUS_READ_NETRC are securely provisioned.
POM_PATH='org/example/lib/1.2.3/lib-1.2.3.pom'

for repo in maven-public maven-central; do
  curl --silent --show-error \
    --netrc-file "$NEXUS_READ_NETRC" \
    -o /dev/null \
    -w "$repo HTTP=%{http_code} bytes=%{size_download} time=%{time_total}s\n" \
    "$NEXUS_URL/repository/$repo/$POM_PATH"
done
```

When comparing actual payloads, download into a **test directory** and compute SHA-256 rather than relying solely on HTTP status codes:

```bash
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_READ_NETRC" \
  -o /tmp/nexus-lab-lib.pom \
  "$NEXUS_URL/repository/maven-public/$POM_PATH"

sha256sum /tmp/nexus-lab-lib.pom
```

A `curl GET` through a proxy **can trigger a cache miss** and download the artifact from upstream into the blob store. This is a read-path test with cache side effects; if you need a “before-request” snapshot, capture logs/metadata prior to running it.

### 12.3. Goal-Driven Actions

| Goal | Priority Action | Verification Step |
|---|---|---|
| Stale 404, upstream published | Invalidate specific proxy when needed | Re-GET and compare artifact/metadata |
| Stale Maven client, Nexus GET valid | `-U`, fresh/isolated local repo | Maven resolves correct version/checksum |
| Stale npm packument with unchanged ETag | Diagnose per support guidance, possibly Delete specific **metadata asset** | Headers/metadata after re-fetch, npm test |
| Malware in proxy | Block/quarantine/ACL + delete per security runbook | Confirm hazardous artifact cannot be pulled, audit CI caches |
| Proxy storage over threshold | Preview Cleanup Policy, cleanup, compact on schedule | Disk shrinks and proxy can re-fetch if needed |
| Hosted release accidentally deleted | Restore via Trash/backup and incident response | Consumers pull exact checksum, namespaces/roles intact |
| Missing in Search, GET returns 200 | Rebuild search index | Search UI finds component, bytes unchanged |

### 12.4. Post-Operation Verification

- Compare before/after HTTP status, body/metadata, checksums, and timestamps.
- Test at least **one real client** (Maven/npm/Docker) via the **official group URL** with a read-only account.
- Watch Nexus outbound requests, proxy remote auto-blocking, latency, 5xx errors, rate limits, and blob usage.
- Confirm no unintended impact to **hosted releases**, group member order, or shared permissions.
- Update ticket/runbook: operator, scope, approval, commands/tasks, results, and monitoring plan.
- If resolved via deletion, review policies preventing recurrence; deleting while upstream still serves the package does not block re-downloading.

## 13. Self-Verification Labs

### Lab A — Invalidate Does Not Delete JARs

**Setup:** a Nexus lab with a Maven proxy to a lab upstream, with `com.acme.demo:cache-test:1.0.0` already cached in the proxy.

1. Run GET for the POM/JAR and record size and SHA-256.
2. Confirm the proxy cache shows the artifact in Browse.
3. Execute **Invalidate Cache** on the lab proxy.
4. Verify the artifact **does not disappear from Browse**.
5. Run GET again, compare SHA-256, and inspect upstream request / HTTP conditional request logs.
6. Count outbound requests; explain why data remained even though TTLs were reset.

**Expected conclusion:** invalidation affects **freshness**, not content deletion.

### Lab B — Negative Cache and Newly Published Version

1. Pick a test version not yet on the lab upstream.
2. GET through the proxy to trigger 404 and negative cache.
3. Publish the version to the lab upstream using the exact GAV coordinates.
4. Re-GET through the proxy within the TTL window; record response and status.
5. Invalidate the proxy (or wait out TTL) and GET again.
6. Compare against a fresh local Maven repo to avoid client-cache confusion.

**Conclusion:** refreshing proxy metadata/not-found cache may be needed, without deleting components.

### Lab C — Delete Asset Differs from Invalidate

**Run only on a simulated repository with no production artifacts:**

1. Upload a small package to the **lab upstream**, then pull it into the Nexus **lab proxy**.
2. Record component ID, asset ID, checksum, URL, and group membership.
3. Invalidate cache and verify the asset remains in Browse.
4. With lab approval, use UI **Delete Asset** on the chosen file; note the difference from step 3.
5. Re-GET through the proxy: if upstream still has the artifact, Nexus can re-fetch it.
6. Test the case where upstream removed the package (dummy data) and observe the response/negative cache. Never test deleting real groups/repositories.

**Conclusion:** deletion mutates stored content/availability; re-fetching may repopulate the cache, but is not guaranteed.

### Lab D — Cleanup/Compaction Is Not Cache Refresh

1. Create a lab proxy/hosted repo with multiple test versions having ages eligible for a rule.
2. Create a tightly scoped Cleanup Policy and run Preview.
3. Record which versions will be deleted; confirm no production/rollback dependencies.
4. Run the authorized task and observe components logically hidden/deleted.
5. Check blob store usage before/after and after compaction (per version, backend, retention).
6. Record duration, I/O load, and actual reclaimed space. Never manually delete files in the blob store.

**Conclusion:** cleanup/compaction serve retention and capacity, not fixing stale metadata directly.

## 14. Review Questions

1. Which cache ages and “not found” entries does Invalidate Cache affect? Does it delete JARs in the blob store?
2. Why can invalidating a **group** have a wider impact than invalidating **one proxy**?
3. How do Maximum Component Age and Maximum Metadata Age differ? What do `0` and `-1` mean?
4. How does Negative Cache help, and why can 404s persist after an upstream publishes a package?
5. When a single developer sees an old Maven SNAPSHOT while GET on the Nexus group returns the new one, should you fix the client or Nexus?
6. How does deleting one Maven POM asset differ from deleting the whole Maven GAV component?
7. If you delete a cached artifact from a proxy while upstream still holds it, what happens on the next client GET?
8. Why is deleting a hosted release far riskier than deleting a proxy-cached copy at the same coordinates?
9. When an npm upstream deletes a tarball without changing metadata ETag, why might Invalidate Cache be insufficient?
10. Why does Sonatype recommend **Delete Asset**, not **Delete Folder**, in that specific stale npm packument case?
11. How do Cleanup Policy and Compact Blob Store differ in timing and storage impact?
12. A component is gone from the UI yet disk usage has not shrunk: did deletion fail?
13. When should you run Rebuild Search Index instead of invalidating or deleting?
14. Why does deleting a malware asset from a proxy **not** guarantee users stop downloading it?
15. Compare `-U`, `npm cache verify`, and `Invalidate Cache` by the layer each affects.
16. For Docker, why must deleting a tag or manifest account for layers and digests possibly shared by other consumers?
17. Under what conditions can the newer Trash feature support restoration? Why shouldn't every soft-deleted blob be assumed recoverable?
18. Draft a before/after evidence checklist for an operator preparing to delete a production release component.

## 15. Official References

The Sonatype sources below clearly describe operation scopes; always review version/edition specifics and recent advisories before modifying production:

1. [Repository Actions](https://help.sonatype.com/en/repository-actions.html) — **Invalidate Cache** expires metadata/component ages, clears negative cache, and does not delete binaries; group invalidation affects members.
2. [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — Maximum Component Age, Maximum Metadata Age, Negative Cache TTL, and member order.
3. [Repository Types](https://help.sonatype.com/en/repository-types.html) — hosted, proxy, group; artifact paths and upstream caching.
4. [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html) — `POST /v1/repositories/{repositoryName}/invalidate-cache`, asset/component GET/DELETE, and repository DELETE risks.
5. [Viewing Component Information](https://help.sonatype.com/en/viewing-component-information.html) — identifying components/assets and metadata before acting.
6. [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html) — retention criteria, preview, cleanup/compaction, and Docker caveats.
7. [Tasks](https://help.sonatype.com/en/tasks.html) — cleanup, compaction, search index repair, and non-routine maintenance tasks.
8. [Storage Guide](https://help.sonatype.com/en/storage-guide.html) — blob stores, soft delete, hard delete, and disk usage.
9. [Recover Deleted Entities From Trash](https://help.sonatype.com/en/trash.html) — version/edition requirements for restoring manually deleted hosted entities.
10. [Sonatype Support — Handling Stale npm Metadata After Registry Package Deletions](https://support.sonatype.com/hc/en-us/articles/44588764417171-Handling-Stale-npm-Metadata-in-Nexus-Repository-After-Registry-Package-Deletions) — when invalidation is insufficient and how to delete a metadata asset selectively.
11. [Sonatype Support — How Should I Configure Proxy Repository Cache Setting?](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting) — choosing cache ages by workload.
12. [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html) and [Maven Settings Reference](https://maven.apache.org/settings.html) — separate Maven local and remote repositories.

> **Completion criteria:** given a missing/stale/wrong package, identify whether the fault lies in the client, hosted repo, group, proxy metadata/negative cache, upstream, or storage; select the proper **refresh**, **scoped deletion**, **cleanup/compaction**, **index rebuild**, or **restore** action; record complete evidence; and avoid losing releases or exposing dangerous dependencies.
