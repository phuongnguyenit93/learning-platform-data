# Ordering Group Members by Priority Source

> **Chapter:** Grouping and Routing
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`
> **Scope:** Sonatype Nexus Repository 3 operating hosted, proxy, and group repositories for Maven, npm, and Docker in CI/CD. This lesson focuses on **member order** in a group: how Nexus selects sources, conflicts when two repositories contain the same artifact, performance, security, and safe change procedures.

## 1. Learning Objectives

After this lesson, you can:

1. Explain a **group repository**, the **Members** list, and the meaning of top-to-bottom ordering in Nexus.
2. Distinguish **priority when looking up same-path assets** from **metadata merging**; avoid assuming that every response comes strictly from the first member.
3. Design hosted/proxy ordering based on trust level, request match rate, performance, and artifact immutability.
4. Apply that model to Maven, npm, and Docker, recognizing differences in metadata, dist-tags, manifests, and registry endpoints.
5. Analyze coordinate collisions between internal repositories and public sources, reducing dependency confusion risks.
6. Execute group ordering changes with a **baseline, testing, verification, and rollback plan** without disrupting other pipelines.
7. Diagnose issues when ordering changes still result in clients downloading old versions due to caches, group metadata, permissions, or routing mechanisms.

**Key takeaway:** Ordering in a group is a **lookup rule**, not a signing tool, security scanner, or publish-permission policy. Proper ordering helps return the intended content and reduces lookup overhead; protecting the software supply chain still requires permissions, namespace isolation, checksum/digest verification, and trusted-source policies.

## 2. What Is a Group Repository and Why Does It Have a Members List?

In Nexus, a **group repository** aggregates repositories of the **same format** into a single read endpoint. A group can contain hosted repositories, proxy repositories, and, where supported, other groups. Maven/Gradle, npm, or Docker clients use the group URL instead of declaring multiple separate URLs.

Maven architecture example:

```text
Nexus Repository
├── maven-releases             [Maven hosted]
├── maven-snapshots            [Maven hosted]
├── maven-thirdparty           [Maven hosted]
├── maven-central-proxy        [Maven proxy -> Maven Central]
├── maven-vendor-proxy         [Maven proxy -> partner repository]
└── maven-public               [Maven group]
      Members in priority order:
      1. maven-releases
      2. maven-snapshots
      3. maven-thirdparty
      4. maven-vendor-proxy
      5. maven-central-proxy
```

In this model, all Maven clients can read through:

```text
https://nexus.example.internal/repository/maven-public/
```

**A group does not automatically replicate all artifacts** into a new blob store. It provides a unified view across its members; each hosted/proxy repository still manages its own content and cache according to its configuration. A group can also maintain its own associated data/metadata depending on format and version, so it should not be thought of as just a naive HTTP reverse proxy.

### 2.1. Member Order Is Priority Order, Not Purely Display Order

Sonatype states that when Nexus looks up a component in a group, it evaluates member repositories down the list and **returns the first match** for request types that can select a specific asset. If an upper member does not have the corresponding content and lookup can continue, Nexus moves to the member below.

- **Higher-ranked member**: gets the first opportunity to serve the result.
- **Lower-ranked member**: is typically queried if no valid content is found above.
- **No member contains the artifact**: the client may receive `404 Not Found`, after accounting for cache, policies, and backend state.
- **Duplicate asset across two members**: the upper asset is typically prioritized for that specific path.

**Important exception:** For metadata such as Maven `maven-metadata.xml` or npm package metadata, Nexus may **aggregate/merge** data from multiple members. Therefore, you cannot assume that every published version, `latest` value, or final metadata belongs strictly to the first repository in the list. Actual rules depend on the format, cache state, and version.

### 2.2. Illustrative Lookup Diagram

```mermaid
flowchart TD
    CLIENT["Maven/npm/Docker client"] --> GROUP["Nexus repository group"]
    GROUP --> A{"Member 1: internal hosted"}
    A -->|"Matching asset found"| RESP["Return asset from priority source"]
    A -->|"Not found"| B{"Member 2: other hosted"}
    B -->|"Found"| RESP
    B -->|"Not found"| C{"Member 3: approved proxy"}
    C -->|"In cache/upstream"| RESP
    C -->|"Not found"| D{"Member 4: public proxy"}
    D -->|"Found"| RESP
    D -->|"Not found"| MISS["Not found / appropriate error"]
    GROUP -.-> META["Metadata may require separate merging"]
```

The diagram illustrates **how a specific asset is looked up**. Handling upstream errors, metadata, negative caching, timeouts, and Docker/npm formats can be more complex. Do not assume that any HTTP error from a member is always treated as "not found" causing Nexus to continue down the list.

## 3. Why Does Sonatype Recommend Placing Hosted Before Proxy?

Sonatype documentation recommends placing **hosted repositories above proxy repositories** in many group configurations. There are three main reasons:

1. **Matches internal-source intent:** if the company publishes `com.acme:billing-api:2.0.0` to a hosted Maven repository, the group should prioritize the company-managed artifact over a same-named version from an external source.
2. **Performance:** hosted repositories look up data locally in Nexus; proxies may need to check cache/metadata, contact upstream, or wait for timeouts. Putting high-hit-probability members first reduces lookup checks.
3. **Operations:** clear ordering helps on-call engineers explain why a dependency was downloaded from a given location and when fallback sources are permitted.

However, the "hosted before proxy" rule is **not the only ranking algorithm**. If multiple proxies of the same type exist, consider which repository holds frequently used artifacts, partner namespaces, connectivity, and reliability. Placing a rarely used and slow source at the top can generate unnecessary requests.

### Priority Order Examples

| Source group | Typical starting position | Reason | Additional checks |
| --- | --- | --- | --- |
| Internal hosted releases | High priority | Source of truth for approved internal releases | Version immutability, publish permissions |
| Internal hosted snapshots | High priority if group serves snapshots | Dev/CI builds need in-development versions | Snapshot policy, metadata freshness |
| Approved third-party hosted | Before public proxy if namespaces may overlap | Controls approved versions | Provenance/checksum of imported artifacts |
| Partner proxy with specialized content | Depends on namespace/frequency | Reduces connections to unrelated proxies | Credentials, routing rules, priority, and upstream errors |
| Maven Central/npmjs/Docker Hub proxy | Usually after internal sources | Serves most public libraries | Hit rate, cache TTL, and name collisions |
| Rarely used secondary proxy | Usually lower unless other trust rules require otherwise | Avoids extra RTT on most lookups | Remove deprecated sources from the group in a controlled manner |

If an organization requires that **all artifacts in an internal namespace must come from hosted**, relying on member order alone is insufficient. You must design namespace blocking on public proxies or separate endpoints, control membership/permissions, and verify with tests.

## 4. The Collision Problem: Same Coordinates, Different Content

Suppose Maven hosted `maven-releases` and proxy `maven-central-proxy` both contain:

```text
com/acme/billing/billing-sdk/2.0.0/billing-sdk-2.0.0.jar
```

But their checksums differ:

| Member | Asset | Illustrative SHA-256 |
| --- | --- | --- |
| `maven-releases` | SDK signed and published by the company | `<digest-A>` |
| `maven-central-proxy` | Same-named version appeared upstream | `<digest-B>` |
| `maven-public` | Group pointing to members | Expected per order and request state |

If `maven-releases` is first, a specific request to the JAR path is likely to receive **version A**. When moving the proxy to the top, the group may return **version B**, even though Maven coordinates did not change.

Consequences can be severe:

- Build pipelines share the same dependency graph but get different bytes.
- Checksums in lockfiles, dependency verification, or release records fail to match.
- API behavior may change, or malicious code may be introduced via a colliding package name.
- A production release can no longer be reproduced from the group after reordering.

**Never treat "just fix the order" as sufficient once a collision exists.** You must investigate which source is approved, lock versions/digests, verify signing/provenance, and remove or isolate the unauthorized source. If artifacts share coordinates across two members with mismatched POM and JAR files, there is an additional risk of metadata and binaries coming from different sources; inspect the full asset set, not just the JAR.

### 4.1. Distinguishing "Asset Priority" from "Version Listing"

A fixed JAR path is an **asset request**. However, `maven-metadata.xml` may describe multiple versions or snapshot timestamps across members. When Maven asks "what versions exist?", Nexus may need to merge metadata.

Example:

```text
maven-releases:
  com/acme/billing/billing-sdk/1.9.0/
  com/acme/billing/billing-sdk/2.0.0/

maven-central-proxy:
  com/acme/billing/billing-sdk/1.8.0/
  com/acme/billing/billing-sdk/2.0.0/

maven-public (group):
  metadata may represent versions from multiple members
  while the 2.0.0 asset may be served according to member priority
```

Therefore, `mvn versions:display-dependency-updates`, dependency version ranges, or snapshot resolution can be affected by **merged metadata, Nexus cache, and Maven cache**, not just JAR lookup order.

**Version note:** Sonatype documented an issue in Nexus Repository 3.90.x–3.92.x where a Maven group with a direct proxy member could retain stale merged `maven-metadata.xml` even after the proxy updated. This was resolved in the 3.93.x line. When new versions fail to appear, check the release notes for your **exact installed version** and the group cache before blaming member order.

## 5. Designing a Maven Group by Priority Source

### 5.1. Reference Architecture

```text
maven-public                  (group, read)
  1. maven-releases           (hosted, internal releases)
  2. maven-snapshots          (hosted, internal snapshots)
  3. maven-thirdparty         (hosted, vetted partner artifacts)
  4. maven-vendor-proxy       (proxy, approved partner repo)
  5. maven-central-proxy      (proxy, Maven Central)
```

This is a **design starting point**, not a rigid mandate for every organization. For production-release-only systems, creating a dedicated release-only group can be simpler and safer than a mixed snapshot group. Maven snapshots and releases follow different policies; a group containing snapshots does not automatically enable snapshots in the Maven client.

### 5.2. How to Change Order via the UI

Depending on the Nexus Repository 3 version/UI, the path is typically:

1. Go to **Settings → Repositories** (Classic UI may show **Repository → Repositories**).
2. Select the group to edit, e.g., `maven-public`; verify **Format = maven2, Type = group**.
3. Record the **current Members in exact order**, back up the configuration, or take a screenshot before changing.
4. In the **Members** list, drag and drop members or use the respective controls to reorder them.
5. Arrange from highest-priority source at the **top** to lowest at the bottom.
6. Click **Save**; reopen the group to confirm the order was persisted.
7. Run verification requests using an isolated client/cache, inspect logs, and compare returned content.

This action only changes **lookup order**; do not assume cached blobs were deleted or all metadata was automatically invalidated. When using IaC/API, consult the group repository schema for your Nexus version and preserve the order in the `memberNames` list rather than sorting alphabetically.

### 5.3. Avoid Unverified Ordering Changes

An approved change procedure should include:

- **Purpose:** prioritize hosted, reduce latency, or mitigate a known collision.
- **Current state:** group name, format, URL, old member list, and number of active clients/pipelines.
- **Impact assessment:** colliding coordinates, metadata, caches, permissions, upstream status, snapshots, and downstream consumers.
- **Test plan:** test artifacts known to exist only in hosted, only in proxy, and in **both** with distinguishable content.
- **Stop condition:** roll back if checksums/digests do not match expectations or unexpected 401/403/404 responses occur.
- **Communication:** notify owners of pipelines sharing the group and announce the change window.

## 6. Maven Client: Verifying the Group Serves the Expected Source

### 6.1. Maven Mirror Pointing to a Nexus Group

Minimal `settings.xml` example:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

When the group requires authentication, add a `<servers><server>` entry with an `id` matching `nexus-maven` and credentials read from a secret manager. Only use this example when the group actually contains all sources required for dependencies and Maven plugins; `mirrorOf=*` routes many remote requests to Nexus rather than a single repository.

### 6.2. Testing Without Maven Local Cache Masking Results

```bash
# In a lab project, use a fresh local repo so requests actually hit Nexus.
mvn -B -s settings-nexus.xml \
  -Dmaven.repo.local=/tmp/maven-order-test \
  dependency:resolve
```

- Use an artifact with known name/version; record the group URL used by Maven.
- To test collisions, check the JAR, POM, and required metadata separately.
- If the dependency plugin is not already in the local repo, Maven must also resolve `maven-dependency-plugin`. The group must include Maven Central or an equivalent hosted repo for plugins.
- `-U` does not guarantee Nexus cleared negative/metadata caches; do not treat `-U` as a full reset.
- Run on a **dedicated runner/test project**; do not delete another team's `~/.m2/repository`.

### 6.3. Comparing Bytes Between Members and the Group

Example using a **lab** repository with anonymous read access, where two hosted members intentionally contain the same path with different test content:

```bash
BASE="https://nexus.example.internal/repository"
PATH_IN_REPO="com/acme/lab/order-demo/1.0.0/order-demo-1.0.0.jar"

curl -fsSL "$BASE/maven-hosted-a/$PATH_IN_REPO" -o from-a.jar
curl -fsSL "$BASE/maven-hosted-b/$PATH_IN_REPO" -o from-b.jar
curl -fsSL "$BASE/maven-order-lab/$PATH_IN_REPO" -o from-group.jar

sha256sum from-a.jar from-b.jar from-group.jar
```

**Goal:** compare the digest of `from-group.jar` against `from-a.jar` and `from-b.jar` before and after reordering. Names `maven-hosted-a`, `maven-hosted-b`, and `maven-order-lab` must be created in the lab; never use real released artifacts. For private repos, use secure tool auth configuration; **do not embed passwords in URLs** or print tokens to logs.

**Condition:** if the two hosted repos hold **different POMs at the same coordinates**, Maven clients may exhibit extra caching and validation behavior; testing at the HTTP asset level helps observe Nexus priority directly before running full Maven build tests.

## 7. npm Group: Prioritize Hosted, Understand Metadata and Dist-Tags

A typical npm architecture is:

```text
npm-group                    (npm group)
  1. npm-internal             (hosted, company packages)
  2. npm-thirdparty-approved  (hosted, reviewed third-party packages)
  3. npmjs-proxy              (proxy -> registry.npmjs.org)
```

Clients can use:

```ini
# .npmrc to download dependencies via the group
registry=https://nexus.example.internal/repository/npm-group/
```

For scoped internal packages, an explicit read source can also be configured:

```ini
@acme:registry=https://nexus.example.internal/repository/npm-group/
```

### 7.1. Why Put npm Hosted First?

If the company has `@acme/build-utils@1.4.0` and a package with the same name/version appears elsewhere, the company-controlled source must take priority. However:

- npm clients usually fetch **package metadata** first, then the tarball from the URL/metadata.
- `dist-tags` like `latest` are **version pointers**, not immutable artifacts.
- Group metadata can combine data from multiple members, so placing hosted first does not guarantee hosted `latest` always wins.
- `package-lock.json` records `resolved` and `integrity`; client-side npm caches can also mask group changes.
- If an internal package collides with a public package name, dependency confusion remains possible when a developer requests another version or metadata merging introduces differences.

**Recommendation:** use a company-managed npm scope, restrict public namespaces, lock versions via lockfiles, verify integrity, and configure scoped registries where appropriate. Member order is a supporting control, not a replacement for these measures.

### 7.2. Verifying from the npm Client

```bash
# Use the actual group URL and a lab package.
npm view @acme/build-utils versions --json \
  --registry=https://nexus.example.internal/repository/npm-group/

# Test installation from a project with an approved lockfile.
npm ci --registry=https://nexus.example.internal/repository/npm-group/
```

If a newly published package still returns `404` or an old tag, investigate **group npm metadata, proxy TTL, negative cache, and local npm cache**. Sonatype has changed npm group metadata caching across versions; do not assume reordering members automatically refreshes all results.

### 7.3. Specific Note on npm Group Publishing

The primary purpose of a group is **read**. For npm, certain **licensed editions** support selecting a **Writable Repository** to accept `npm publish` via the group and write to a hosted member. If your organization has not configured this feature, CI should publish **directly to the npm hosted repository**. In all cases, member position **never implicitly determines** the publish target; you must configure a writable target or dedicated publish registry accordingly.

## 8. Docker Group: Member Order and Registry Endpoints

A Docker group provides a unified endpoint to pull from Docker hosted/proxy repositories:

```text
docker-public                (Docker group)
  1. docker-internal          (hosted, internal images)
  2. docker-approved          (hosted, vetted images)
  3. dockerhub-proxy          (proxy -> Docker Hub)
```

Sonatype documentation supports creating `docker (group)` and ordering members as desired. Docker clients typically connect via a **registry connector port, hostname, or version-supported path-based routing**, and cannot arbitrarily use Maven's `/repository/maven-group/...` syntax for `docker pull`.

Example only when an admin has configured `registry.example.internal:5001` as the group endpoint:

```bash
docker login registry.example.internal:5001
docker pull registry.example.internal:5001/library/alpine:3.20
```

### 8.1. Same Image Name:Tag Across Two Members

If both `docker-internal` and `dockerhub-proxy` contain `team/api:1.0` with different manifests, member priority can affect the client's Docker pull result. Verify the **actual** digest and understand multi-arch indexes/manifests:

```bash
docker buildx imagetools inspect registry.example.internal:5001/team/api:1.0
```

The result also depends on auth, Docker manifest negotiation, platform, cache state, and Nexus version. **Tags are mutable**; production CI/CD should record and deploy by approved digest and verify signatures/provenance if required by policy.

### 8.2. Docker-Specific Checks

- Anonymous/authentication permissions on the group endpoint and each member, Docker Bearer Token Realm, and proxy/nginx routing.
- Repository name/namespace mapping: `library/alpine` or `team/api` may require appropriate path/connector configuration.
- Docker Hub authentication and rate limits: placing a proxy higher does not eliminate rate limits.
- When returning a malformed manifest or encountering an upstream timeout, Nexus may return 5xx; do not assume it is treated as "not found" to try the next member.
- If the group supports writes in your edition, define the writable target explicitly; never treat group order as a push policy.
- Check image references in Kubernetes manifests/Helm charts after reordering, especially unpinned tags without digests.

## 9. Nested Groups: Managing Priority Chain Complexity

Nexus supports **groups containing other groups** in appropriate formats/configurations. Example:

```text
maven-apps                   (group)
  1. maven-releases          (hosted)
  2. maven-shared            (group)
       1. maven-thirdparty   (hosted)
       2. maven-central      (proxy)
  3. maven-vendor            (proxy)
```

Nested groups help reuse source policies across teams, but complicate troubleshooting:

- There are **at least two levels of ordering**: the child group's position in the parent group and the members' positions inside the child group.
- From the client's perspective, an artifact may reside in a child member or another member in the parent group.
- Metadata merging, caching, and privileges can behave differently depending on format/version.
- If a proxy points to another group that references back, it can easily create a **proxy loop** or misconfiguration; avoid uncontrolled cross-proxy architectures.

**Recommendation:** only use nested groups when reuse is clearly justified, map out the tree, and test colliding coordinates across the entire access path. Do not assume dragging and dropping in the parent group alters member ordering inside child groups.

## 10. Security: Member Order Does Not Replace Trust Boundaries

### 10.1. Dependency Confusion

Suppose `com.acme` is an internal namespace and a client requests `com.acme:auth-sdk:3.1.0`. If hosted does not yet have that version while a public proxy is in the group, the request can reach upstream. A third party could exploit a colliding package name or version; **having hosted first still does not stop missed requests from falling through to the public proxy**.

Controls to combine:

1. **Clear namespaces:** use organization-owned groupIds/scopes/repository names; consider registering/protecting public names.
2. **Source control:** block public proxies from serving internal namespaces where source-only rules apply.
3. **Purpose-built groups:** separate endpoints for production releases, dev snapshots, plugins, or partner repositories.
4. **Pin versions/integrity:** Maven checksums/dependency verification, npm integrity/lockfiles, Docker digests and signatures.
5. **Least privilege:** separate read, publish, and group/proxy configuration permissions.
6. **Artifact inspection:** SBOM, SCA, policy checks, and provenance as required.

### 10.2. Routing Rules in Nexus 3 Differ from Member Order

Nexus Repository 3 provides **Routing Rules** applied to **proxy repositories** to `ALLOW` or `BLOCK` request paths matching regular expressions. Unlike some legacy Nexus Repository 2 routing models, Nexus 3 routing rules are **not a routing table directing a request to the Nth group member**.

Design example:

- On the Maven Central proxy, block internal namespace paths `/com/acme/.*` if policy requires those artifacts to come strictly from hosted.
- Keep `maven-releases` at the top of the group so internal releases are checked first.
- Verify the actual path of Maven assets and metadata, e.g., `/com/acme/auth/auth-sdk/...`.
- Use **Preview/Test** or a lab environment per your UI/version before applying expressions to production.
- Test the case where the artifact **does not yet exist in hosted**: the request must not accidentally pull from the public proxy.

A poorly written regex can break resolution of valid dependencies. `ALLOW/BLOCK` rules apply to the target proxy **whether requests arrive via a group or directly to the proxy**; group ordering does not bypass them.

### 10.3. Content Selectors and Group Permissions

**Content selectors** express access control rules for matching content in supported Nexus configurations. They are **different from routing rules** and are **not a way to order members**.

Sonatype documents that permissions on a group apply transitively to members **when requests go through the group endpoint**; however, direct requests to a member URL still require corresponding permissions on that member. Therefore:

- Test client permissions separately against both the **group URL** and **member URLs**.
- Do not use an admin account when proving a read-only CI account works.
- Do not assume read access on a group grants upload access to all hosted members inside.
- Check content selector policies, realms, and edition/version behavior if a group returns 403 even though a member has the content.

## 11. Performance: Which Order Makes a Group Faster?

Sonatype recommends placing **high-match-probability** sources near the top of the list. However, optimization should be based on **real traffic paths** rather than guesswork.

Example of 10,000 Maven resolutions per day:

| Request type | Illustrative share | Typical matching member |
| --- | ---: | --- |
| Internal SDKs | 25% | `maven-releases` |
| Dev snapshots | 10% | `maven-snapshots` |
| Public libraries | 60% | `maven-central-proxy` |
| Partner packages | 5% | `maven-vendor-proxy` |

These are **hypothetical numbers**, not measurements from a live Nexus instance. If a rarely matched partner repository is placed right before Maven Central, Nexus may check the partner proxy on most public requests, adding unnecessary latency and upstream load. Still, if a partner namespace must take precedence over Central for source protection, **correctness and trust policy outweigh a few milliseconds**.

### 11.1. Factors Affecting Performance Beyond Order

- Proxy cache hit/miss ratios and upstream connectivity.
- Maximum Component Age, Maximum Metadata Age, and Negative Cache TTL.
- Client-side Maven local cache, Gradle dependency cache, npm cache, or Docker layer cache.
- Group metadata merging and snapshot/npm dist-tag update frequency.
- TLS/auth, DNS, network RTT, request rates, and upstream rate limits.
- Storage I/O, blob stores, database, Nexus JVM/CPU, and cleanup tasks.
- Member count in the group: more rarely used proxies can increase miss-lookup overhead.

**Do not add unused proxies to every group** "just in case a package is missing." Create groups per team/use case and review members periodically.

### 11.2. Measuring Before/After Impact

Record:

- P50/P95 download/resolve times over a **fixed** artifact set.
- HTTP 200/401/403/404/5xx counts and client-to-Nexus latency.
- Cache/upstream request ratios if reliable metrics exist.
- Which members receive requests and upstream attempt counts for nonexistent internal packages.
- Checksum/digest differences for artifacts present in multiple members.

**Comparison condition:** use the same workload, same credentials, control local caches, and record old/new member orders. Faster results on an immediate rerun do not prove member order was the cause if caches were just warmed.

## 12. Caching: Why Clients Still See Old Versions After Reordering

When changing member order, results may still be affected by:

| Layer | Data that may persist | How to investigate |
| --- | --- | --- |
| **Maven local** | `~/.m2/repository`, metadata, and `.lastUpdated` files | Use `-Dmaven.repo.local` on a lab client, test `-U` where appropriate |
| **Gradle local** | Dependency/metadata cache keyed by repository identity | Test `--refresh-dependencies` or a separate Gradle user home |
| **npm client** | Tarball/metadata, lockfile `resolved` and `integrity` | Inspect `npm ci`, lockfile URLs, caches, and actual registry |
| **Docker client** | Images/layers/manifests by tag/digest | Inspect pulled image digest and registry endpoint |
| **Nexus proxy** | Component cache, metadata age, negative cache | Inspect proxy status, TTL, and upstream |
| **Nexus group** | Certain format-specific metadata/merged results | Check version release notes, group cache, and invalidate action |
| **Reverse proxy/CDN** | HTTP caching or alternate routing | Inspect cache headers, upstreams, and request logs |

**Invalidate Cache** can be used selectively when refreshing metadata or negative caches. Per Sonatype documentation, invalidating a **group** cache can affect members and clear certain cached data such as merged Maven metadata. It is not a command to "delete all artifacts" or "override permissions"; nor does it clear caches on individual Maven/npm/Docker machines.

**Do not run invalidate on a shared production group just for a quick check.** It can spike upstream traffic and impact other teams. Prefer testing on a lab group, collecting logs, identifying the root cause, and then choosing the least disruptive action.

## 13. Procedure for Changing Member Order in Production

### Step 1 — Inventory and Baseline

Record:

- Group name, format, URL, full member order, and nested groups.
- Mapping of each member: hosted/proxy/group, remote URL, cache TTL, online status, auth, blob store.
- List of Maven/Gradle/npm/Docker pipelines reading via the group.
- Namespaces/versions prone to collision or security sensitivity.
- Two or three sample artifacts: **hosted-only**, **proxy-only**, and **same-path across two members**.

### Step 2 — Design the New Order with Rationale

Example:

```text
BEFORE:
1. maven-vendor-proxy
2. maven-central-proxy
3. maven-releases
4. maven-snapshots

AFTER:
1. maven-releases
2. maven-snapshots
3. maven-vendor-proxy
4. maven-central-proxy
```

**Explanation:** internal hosted repositories are prioritized; vendor sits ahead of Central if partner namespaces must be preserved. If the two external sources have non-overlapping namespaces and Maven Central serves most requests, Central can be placed before vendor to reduce latency—only after verifying correctness and testing.

### Step 3 — Test in Staging or a Dedicated Group

Create a lab group with production-like members/format and restricted user scope; if reusing real members in the lab, **do not make uncontrolled changes to metadata, caches, or permissions on production members**. Use dedicated hosted test artifacts whenever possible.

Test at least:

1. GAV/npm name/Docker image present only in hosted.
2. Coordinates present only in the public proxy.
3. Colliding coordinates with different checksums/digests between two **lab** hosted repos.
4. Maven/npm metadata with multiple versions/snapshots/dist-tags.
5. 401/403 permission errors and 5xx upstream errors.
6. Warm/cold caches on both client and Nexus; document conditions.

### Step 4 — Save Old Order, Review, and Apply Change

Review with Nexus/security/CI owners if source risk changes. Snapshot the configuration / record it in IaC and change documentation. Reorder **Members** via drag-and-drop and click Save in the UI, or update via a supported API. If automating, verify the `memberNames` payload preserves **exact order** without alphabetical sorting.

### Step 5 — Immediate Verification and Monitoring

- Send direct requests to the group from a clean client.
- Compare SHA-256 or registry digests against the approved source.
- Check Maven POM/JAR/metadata, npm metadata/tarball, Docker manifest, and the exact endpoint.
- Verify CI/CD resolves required dependencies, plugins, packages, and images.
- Monitor 401/403/404/5xx rates, latency, upstream traffic, and security alerts.
- If issues occur with newly published versions, check group metadata/negative caches and release notes before invalidating.

### Step 6 — Conditional Rollback

If the new member order causes wrong bytes/namespaces or elevated errors, restore the **exact previous Members list**. Then re-verify test cases and relevant caches/metadata. Rolling back **ordering** does not delete artifacts already downloaded by clients or restore package versions overwritten/deleted on backends; caches and release records may require separate handling.

Never run cleanup/compact blob store, delete the database, or wipe all proxy caches as a "quick rollback" for a member order change.

## 14. Common Issues and Isolation Steps

| Symptom | Likely cause | Checks and remediation |
| --- | --- | --- |
| JAR from group differs from hosted JAR | Higher-ranked proxy/hosted or collision | Compare member order, URLs, and per-member SHA-256; restore priority source |
| Maven release is correct but version list/snapshot is wrong | Merged `maven-metadata.xml`, stale cache, or version-specific bug | Inspect direct proxy/hosted metadata, group metadata, and release notes |
| New dependency exists upstream but group returns 404 | Negative cache, remote blocked/offline, routing rule, auth | Check upstream, proxy state, TTL, and selective cache actions |
| npm `latest` is unexpected | Multi-member dist-tag/metadata, npm/group cache | Compare `npm view` across hosted/proxy/group and lockfile; don't just drag members |
| Docker pull by tag returns wrong image | Tag collision across members, platform/manifest, or registry mapping | Check group endpoint, tag→digest, and manifest/index |
| Build fails on only one machine | Local Maven/npm/Gradle/Docker cache or different settings | Test with clean client cache and verify actual group URL |
| Internal group downloaded from public source when hosted lacks version | Fallback to proxy, unblocked namespace | Apply routing rules/namespace isolation and pin dependencies |
| Admin can download but CI account gets 403 | Group/member privileges, content selector, realm | Test group URL permissions with the CI identity |
| Performance worsens after reordering group | Slow/low-hit proxy placed too high, misses traversing many members | Measure requests/latency, reorder based on data and trust rules |
| 502/503/504 errors instead of 404 | Remote proxy, firewall/timeout, or Nexus backend | Check logs, health, and upstream status; do not treat errors as misses |
| `npm publish` via group rejected | Writable repository not enabled/supported in edition | Publish directly to npm hosted or configure a supported writable target |
| Docker CLI fails to pull from `/repository/docker-group/` | Missing registry connector or path routing | Use proper Docker endpoint format with TLS/auth |
| Order changed but UI Search still shows old artifact | Search index scope differs from group resolution | Test direct URL GET and actual bytes; do not use UI search as sole proof |
| Group metadata retains old version after proxy updated | Group cache or known bug in specific versions | Compare direct proxy vs. group, check installed version, selectively invalidate if needed |

### Diagnostic Order of Operations

1. **What format is the request?** Maven artifact, Maven metadata, npm package metadata/tarball, or Docker manifest?
2. **Which endpoint is the client using?** Group, direct member, or another mirror/CDN?
3. **Which members contain the asset?** Check coordinates/path/version, not just package name.
4. **What priority is active?** Inspect the actual Members list and nested groups.
5. **Are any path policies filtering it?** Routing Rules, permissions, content selectors, version policies.
6. **What metadata/caches could skew observations?** Client cache, proxy cache, group merged metadata.
7. **What is the byte-level evidence?** Download from each valid member and the group; compare digests before/after.
8. **What happens on rollback?** Conclude only after the same test case returns to expected values.

## 15. Hands-on Lab: Hosted Priority and Collision Verification

### 15.1. Prerequisites

Prepare in a **Nexus lab**:

- Two Maven hosted repositories: `maven-hosted-a` and `maven-hosted-b`.
- One group `maven-order-lab` containing both members.
- A test artifact using coordinates `com.acme.lab:order-demo:1.0.0` with **two byte-different versions** on A and B (practice in lab only, respecting version/redeploy policies).
- A group-read account and an admin account for editing Members, with separated permissions.
- A machine with `curl` and `sha256sum`; Maven may also be used to test dependency resolution.
- `nexus.example.internal` is a placeholder URL; replace it with your real address.

Do not create experimental collisions in production `maven-releases` and do not reuse coordinates of deployed artifacts.

### 15.2. Step A — Observe Order A Before B

1. Set group `maven-order-lab`: **A before B**.
2. Download `order-demo-1.0.0.jar` directly from A, B, and the group.
3. Compute SHA-256 for all three.
4. Record which member's digest matches the group.
5. Check the POM of both versions; avoid demos that swap only the JAR without a POM.

Results table:

| Resource | Test coordinates | Actual SHA-256 | Result |
| --- | --- | --- | --- |
| Hosted A | `order-demo:1.0.0` | Fill in during lab | Version A |
| Hosted B | `order-demo:1.0.0` | Fill in during lab | Version B |
| Group (A → B) | `order-demo:1.0.0` | Fill in during lab | Expect A |
| Group (B → A) | `order-demo:1.0.0` | Fill in during lab | Expect B |

### 15.3. Step B — Reverse Order and Verify

1. In the group, move B to the top and A below it.
2. Save, then reopen the group to confirm.
3. Re-download the same asset via the group and compare SHA-256.
4. Check whether HTTP/intermediate caches or group metadata interfere; use direct URL requests rather than relying on Maven local cache.
5. Restore A before B and verify the digest returns to A.

**Key observation:** for a specific asset path and two valid hosted repositories, changing order should change the prioritized source. If results differ from expectations, do not label the lesson "ordering doesn't work" before checking auth, caches, and whether paths/versions truly match.

### 15.4. Step C — Test Hosted and Proxy

Create another lab group containing a Maven hosted repo and a Maven Central proxy. Pick one dependency **only in the proxy** and one artifact **only in hosted**. Verify:

- Hosted artifacts are served from the internal member whether or not the proxy is available.
- Public artifacts still resolve through the proxy when the group has no matching content in hosted.
- An artifact absent from both returns an appropriate error and may be subject to negative caching.
- `maven-metadata.xml` behaves differently from JAR requests; observe and explain.

### 15.5. Step D — Write a Production Implementation Plan

Answer these questions:

1. If the company owns namespace `com.acme`, in what order would you place hosted, vendor proxy, and Central proxy? Why?
2. If you want to **forbid** pulling `com.acme` from the public proxy when hosted lacks a version, what else must you configure besides ordering?
3. If two members have the same GAV with different bytes, how do you prove the right priority source is served?
4. If only an npm `latest` dist-tag looks wrong, is that enough evidence to conclude group ordering is wrong?
5. If CI breaks after reordering, which caches should be checked before rolling back or invalidating?
6. Why should you not publish release artifacts to a Maven group even though the group is the shared read endpoint?

**Pass criteria:** accurately describes ordered lookup, identifies metadata exceptions, distinguishes source priority from security policy, proves outcomes using checksums/digests, and includes a member-order rollback plan.

## 16. Enterprise Scenarios

### Scenario 1 — Maven Central Proxy Placed Before Hosted

A team releases `com.acme:auth-sdk:3.0.0` to hosted. The Central proxy in the same group cached an artifact with colliding coordinates. Hosted is third, proxy is first; some builds download bytes not matching the release manifest.

**Guidance:** capture digests from hosted, proxy, and group; inspect ordering, collision, metadata/POM. Moving hosted to the top fixes lookup priority, but you also need namespace policies/routing rules on the proxy to prevent fallback to public sources if an internal version is missing. Tie release verification to trusted checksums and test with a clean client cache.

### Scenario 2 — npm Hosted Placed First, Yet `latest` Is Wrong

A group contains `npm-internal` before `npmjs-proxy`. Developers install `@acme/ui-kit@latest` and receive a version unexpected by the UI team.

**Guidance:** inspect npm metadata and dist-tags across hosted, proxy, and group; check caches/TTL, `package-lock.json`, registry source, and scope configuration. Do not assume placing hosted first is enough to fix merged metadata or caches.

### Scenario 3 — Java Team Sees New SNAPSHOT Versions Very Slowly

`maven-public` has hosted snapshots and an upstream proxy. A newly published SNAPSHOT is invisible to Maven clients even though group ordering is correct.

**Guidance:** inspect snapshot metadata on hosted/proxy, group merged metadata, and Maven cache/update policy. Check whether your Nexus version is affected by the group metadata issue, then selectively invalidate or apply the official fix; do not randomly reorder members.

### Scenario 4 — Docker Group Has Two Images with the Same Tag

Docker hosted stores signed `team/api:1.0`, while Docker proxy has `team/api:1.0` from another remote. After reordering, production containers run a different digest.

**Guidance:** immediately check actual tag→manifest digests, versions/platforms, endpoints, auth, and groups. CD should pin approved digests and verify signatures/provenance. Restore source priority while isolating internal Docker namespaces and restricting publish permissions.

### Scenario 5 — Speed Optimization Accidentally Exposes Internal Requests

Infrastructure moves Maven Central proxy to the top because it serves 80% of dependency requests. When builds request an unpublished internal SDK version, Nexus probes the public upstream.

**Guidance:** performance must never override trust boundaries. Isolate internal namespaces, apply proxy routing rules, ensure groups contain appropriate members, and organize mirrors/endpoints per team. Optimize public proxies **only after** ensuring internal artifacts cannot leak outward.

### Scenario 6 — Group Order Changed, Downloads Unchanged

An admin moves `maven-releases` to the top. A developer reruns builds multiple times and still receives the old JAR.

**Guidance:** check Maven local cache, repository IDs, actual group URL, and HTTP digest. If an asset is cached locally, Maven does not call Nexus. Test with a fresh local repo and compare digests via the group; do not immediately delete blobs or the database.

## 17. Group Ordering Checklist

- [ ] Verify the group's **format and type**; add only format-compatible members.
- [ ] Document the Members list **in exact order**, including nested groups and owners.
- [ ] Identify the source of truth for internal artifacts and prioritize the corresponding hosted repositories.
- [ ] Assess coordinate collisions across hosted, vendor proxies, and public proxies; verify with digests/lockfiles.
- [ ] Distinguish **first-match asset lookup** from **metadata merging**, especially Maven snapshots and npm dist-tags.
- [ ] Consider proxy latency, match rates, and member count before tuning performance.
- [ ] Put namespace controls/routing rules and permissions in place; never treat ordering as complete dependency confusion protection.
- [ ] Remember Nexus 3 routing rules apply to proxies, not to selecting the Nth group member.
- [ ] Provide clear read groups for Maven/Gradle/npm/Docker and separate hosted publish endpoints or supported writable targets.
- [ ] Verify Docker registry connector/path routing and actual image digests.
- [ ] Inspect npm scopes/metadata/lockfiles instead of only reordering when `latest` looks wrong.
- [ ] Prepare lab artifacts to test **hosted-only, proxy-only, and collision** cases.
- [ ] Test with a clean client cache and inspect actual logs/requests.
- [ ] Invalidate caches only with evidence that refresh is needed; understand impact on group/members and upstream.
- [ ] Establish baseline latency/error rates, change notifications, and member-order rollback plans.
- [ ] Verify checksums/digests, read permissions, snapshots, and affected pipelines after saving.
- [ ] Maintain an audit trail and never edit the database or blobs directly to fix lookup issues.

## 18. References

The following official resources and technical discussions provide details for your **exact running Nexus version/edition**:

1. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): adding/removing/reordering Members; first-match, recommending hosted before proxy, and optimizing by match probability.
2. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): group repositories, transitive member privileges, and the role of member order.
3. [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): Maven `maven-public` group and member ordering.
4. [Sonatype — npm Registry](https://help.sonatype.com/en/npm-registry.html): creating npm groups and selecting members.
5. [Sonatype — Grouping Docker Repositories](https://help.sonatype.com/en/grouping-docker-repositories.html): Docker groups and registry connectors.
6. [Sonatype — Routing Rules](https://help.sonatype.com/en/routing-rules.html): regex block/allow for proxies, differing from Nexus Repository 2 routing.
7. [Sonatype — Repository Actions](https://help.sonatype.com/en/repository-actions.html): Invalidate Cache, group metadata, and negative caching.
8. [Sonatype — Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html): proxy counts in groups, performance, and proxy/group loops.
9. [Sonatype — Publishing npm Packages](https://help.sonatype.com/en/publishing-npm-packages.html): writable group targets in supported editions.
10. [Sonatype — 3.93.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-93-0-release-notes.html): fix for Maven group metadata updates affecting certain prior versions.
11. [Sonatype Community — Same-path asset in multiple group members](https://community.sonatype.com/t/if-a-group-repository-contains-two-repos-and-each-one-has-a-package-with-the-same-path-and-same-name-which-one-will-the-group-repo-take-precedence-what-are-the-rules-in-this-situation/10637): example when members share the same path with different content.

## 19. Summary

In Nexus Repository, **group Members order is an operational decision that directly affects the content clients receive**. For a specific asset, Nexus generally searches from top to bottom and returns the first valid match; placing **internal hosted repositories before proxies** helps prioritize organization-controlled releases and reduces overhead. Remaining proxies should be ranked by trust level, namespace scope, and match probability.

However, **merged metadata, caches, and format-specific behavior in Maven/npm/Docker** mean the answer is not always "the first member wins." To resolve collisions properly, verify bytes with checksums/digests, inspect actual metadata, check caches, and trace the client's exact path. To maintain a secure software supply chain, combine member ordering with namespace isolation, proxy routing rules, least-privilege access, and pre-release/pre-deployment artifact verification.
