# Handling Changing Snapshots or Metadata at the Upstream Repository in Sonatype Nexus Repository

## 1. Objectives and Typical Scenario

Sonatype Nexus Repository manages and distributes artifacts for Maven, npm, Docker registries, and CI/CD pipelines via **hosted**, **proxy**, and **group repositories**. With a proxy repository, a frequent issue is that **the upstream repository has changed, yet clients still see the old state**. This is especially noticeable when an upstream updates Maven `-SNAPSHOT` builds, version-list metadata, or dynamic packages/tags.

Suppose a vendor runs a Maven snapshot repository and publishes a new build:

```text
com.vendor:payment-client:3.2.0-SNAPSHOT
Upstream already has a new timestamped build and updated maven-metadata.xml.
```

However, a CI job downloading through Nexus `vendor-snapshots-proxy` still gets the old build or a not-found error. An operator might assume “Nexus is out of sync,” yet the cause can reside in several places:

- The Maven client cached metadata/assets in `~/.m2/repository` and has not reached its recheck window.
- The Nexus proxy is serving cached metadata under **Maximum metadata age**.
- A prior request hit a 404 and Nexus still holds a **negative cache** entry.
- The upstream has not finished publishing both metadata and assets, or is hitting CDN/replication delays.
- URLs, version policies, permissions, group membership, proxy authentication, or network routes differ from expectations.
- The new artifact exists, yet Maven is using the wrong repository ID, mirror, or profile.

Lesson objectives:

1. Describe how Maven snapshots and metadata flow from upstream through a Nexus proxy to clients.
2. Distinguish cached content, metadata, and “not found” results.
3. Build a **layer-by-layer** diagnostic playbook comparing evidence without deleting data arbitrarily.
4. Know when to use `mvn -U`, Nexus cache refresh/invalidation, and when **not** to use them.
5. Design cache policies, CI/CD verification, and operational monitoring for frequently changing snapshots.
6. Distinguish Maven snapshot semantics from npm dist-tags and Docker/OCI tags rather than applying one rule across all formats.

> **Scope limitations:** Examples use a Maven 2 proxy in Nexus Repository 3. Menu names, cache parameters, special values, REST APIs, and available features vary by version and edition. In live operations, always consult documentation for your exact running release. URLs `nexus.example.org` and `snapshots.vendor.example` are placeholders.

## 2. Diagram: Three Storage and Update-Check Layers

Maven clients rarely access upstreams directly when an organization uses Nexus groups/proxies. A request may pass through:

```mermaid
flowchart LR
    CI["CI / Developer Maven"] --> LC[("Maven local repository\n~/.m2/repository")]
    CI --> GR["Nexus maven-public / dev-group"]
    GR --> PX["Nexus vendor-snapshots-proxy"]
    PX --> NMC[("Nexus metadata / cache state")]
    PX --> NBL[("Nexus blob store")]
    PX --> UP["Upstream Maven snapshot repository"]
    UP --> UMD["maven-metadata.xml / timestamped files"]
```

Layers to distinguish:

| Layer | Managed By | Relevant Contents | How to Inspect |
| --- | --- | --- | --- |
| **Maven local repository** | Maven on developer/CI runner | Downloaded POM/JAR/plugins, metadata, failure state | Maven commands, logs, `maven.repo.local` path, `.lastUpdated` |
| **Nexus proxy cache** | Nexus Repository | Fetched metadata and assets, negative cache, revalidation state | Repository settings, UI/API, logs, metrics, and blob store via supported UI |
| **Upstream repository** | Maven Central, vendor, or external system | Origin metadata/assets, publish state, and version policy | Upstream endpoint, vendor logs, HTTP responses, timestamps, checksums |
| **Nexus group** | Nexus Repository | Hosted/proxy member list, order, and permissions | Group membership and actual client request URL |

**A group repository is not a full mirror of the upstream.** If a group mixes proxy and hosted members, artifacts with the same coordinates may exist in multiple members; determine **which member is being selected** before concluding the proxy cache is wrong.

Also remember Nexus uses a metadata database and blob store to manage data. **Never directly edit database tables, internal metadata files, or blob files** to refresh caches.

### 2.1. Having a Cache Does Not Guarantee Complete Offline Availability

During a brief upstream outage, Nexus can serve certain already-cached assets if versions, policies, and system state allow. That **does not guarantee** every dependency or new snapshot will be available. A build that already has all files in Maven's local cache can even succeed without contacting Nexus at all.

### 2.2. What Does “New” Mean?

There are at least three concepts:

- **Logical version:** `3.2.0-SNAPSHOT`, which stays identical across multiple published builds.
- **Specific timestamped build:** e.g., `payment-client-3.2.0-20261130.081500-8.jar`, representing one specific publish.
- **Byte content and checksum:** used to prove the exact asset from the intended build was downloaded.

Merely “fetching `3.2.0-SNAPSHOT`” is insufficient to prove it is the **most recently published build**. You must verify metadata, the timestamped artifact name, or checksums/build IDs.

## 3. What Does a Maven Snapshot Update at the Upstream?

### 3.1. Releases and Snapshots Have Different Semantics

For Maven releases:

```text
com.vendor:payment-client:3.1.0
payment-client-3.1.0.jar
```

A sound release policy keeps one version permanently bound to fixed content. If an upstream overwrites the bytes of an existing release, that is an **immutability and supply-source issue**, not a normal cache update.

For Maven snapshots:

```text
com.vendor:payment-client:3.2.0-SNAPSHOT
```

Upstream typically stores timestamped builds, for example:

```text
.../com/vendor/payment-client/3.2.0-SNAPSHOT/
    payment-client-3.2.0-20261130.081500-8.pom
    payment-client-3.2.0-20261130.081500-8.jar
    payment-client-3.2.0-20261130.093500-9.pom
    payment-client-3.2.0-20261130.093500-9.jar
    maven-metadata.xml
```

Names, timestamps, and build numbers above are illustrative. Maven metadata maps the logical version to concrete snapshot filenames. Depending on format, classifiers, and extensions, metadata may contain multiple `snapshotVersion` entries.

### 3.2. Example Version-Level Metadata

Simplified illustration, **not a response captured from a live server**:

```xml
<metadata>
  <groupId>com.vendor</groupId>
  <artifactId>payment-client</artifactId>
  <version>3.2.0-SNAPSHOT</version>
  <versioning>
    <snapshot>
      <timestamp>20261130.093500</timestamp>
      <buildNumber>9</buildNumber>
    </snapshot>
    <lastUpdated>20261130093500</lastUpdated>
    <snapshotVersions>
      <snapshotVersion>
        <extension>jar</extension>
        <value>3.2.0-20261130.093500-9</value>
        <updated>20261130093500</updated>
      </snapshotVersion>
      <snapshotVersion>
        <extension>pom</extension>
        <value>3.2.0-20261130.093500-9</value>
        <updated>20261130093500</updated>
      </snapshotVersion>
    </snapshotVersions>
  </versioning>
</metadata>
```

If the Nexus proxy still holds metadata pointing to build 8, Maven through Nexus will not discover build 9 even though build 9 bytes already exist upstream. Conversely, if upstream metadata already points to build 9 before its corresponding files finish publishing/syncing, Maven may receive 404 for the new timestamped files.

In Maven repositories, metadata can exist at both the **artifact level** (list of versions, `latest`/`release` where applicable) and the **snapshot version level** (timestamp/`buildNumber` and `snapshotVersions`). Always check the **exact metadata path** requested by the client.

### 3.3. Publishing Order Is Not Always Atomic to Every Reader

A snapshot publish creates multiple assets and updates metadata. During a brief window, clients traversing caches, CDNs, proxies, or groups may observe inconsistent states. In particular, if an upstream implements custom publishing scripts instead of standard Maven deploy, publishing metadata before files exist can cause transient 404s.

Therefore, when errors happen between publishes:

1. Confirm the upstream publish job **completed successfully**, not just that “a file was uploaded.”
2. Verify metadata and all related POM/JAR/classifier assets exist.
3. Record timestamps, checksums, and request times to separate brief race conditions from persistent stale caching.

## 4. Understanding Relevant Cache Policies in a Nexus Proxy

When creating a **maven2 (proxy)**, Nexus exposes cache settings depending on version. Each parameter affects a distinct target.

| Mechanism | Question It Answers | When Misconfigured |
| --- | --- | --- |
| **Maximum metadata age** | When must cached metadata be rechecked against upstream? | New snapshots/versions appear slowly |
| **Maximum component age** | When must cached content/components be evaluated for revalidation per product rules? | Unnecessary requests or retaining stale components unintentionally |
| **Negative cache** | Should “not found” responses be remembered to avoid repeated lookups? | Package just published yet Nexus keeps returning “not found” |
| **HTTP request timeout/retry** | How long does Nexus wait on upstream, and how are failed connections handled? | Slow builds, 502/503/504 errors, or retry storms when upstream fails |
| **Cleanup policy** | When can infrequently used cached content be deleted to save storage? | Assets needed for rollback/debugging disappear from local proxy cache |

**Do not equate “metadata age” with “component age.”** If the symptom is Maven still seeing an old snapshot timestamp, check metadata and Maven's local update policy first. If new metadata already lists the asset name yet downloading that file fails, check content, negative cache, or upstream.

No single TTL fits every organization. Appropriate values depend on snapshot freshness needs, CI request volume, upstream rate limits, publish cadence, group usage, and network capacity. In particular, verify the meaning of `0` and special values against your exact Nexus version; do not assume `0` always means “disable cache” or “refresh on every request.”

### 4.1. Positive Cache

Once Nexus successfully fetches a POM/JAR or metadata, it can store the content and state. Subsequent requests can be served from cache while valid. Revalidation can be influenced by Nexus policy and HTTP response/upstream behavior; do not assume every GET to Nexus produces a GET upstream.

When the upstream supports HTTP caching headers/conditional requests, revalidation may return fresh content or confirm it is unchanged. This explains why counting HTTP requests alone does not prove bytes were re-downloaded.

### 4.2. Negative Cache

Typical sequence:

1. Client requests `com.vendor:payment-client:3.2.0-SNAPSHOT` or a timestamped asset before upstream publishes it.
2. Upstream returns `404`.
3. Nexus may store the missing state in **negative cache**.
4. Upstream publish finishes.
5. Client retries before the negative entry expires and still sees not found.

Distinguish **Nexus negative cache** from **Maven client failure caches** (such as `.lastUpdated` files). Invalidating Nexus cache may not clear Maven's local failure marker; conversely, `mvn -U` cannot bypass an active server-side negative cache.

### 4.3. Cleanup Is Not Invalidation

- **Invalidate cache/refresh**: marks cache metadata/ages to recheck upstream when needed, per Nexus capabilities.
- **Cleanup/delete cached content**: deletes stored data per policy; can disrupt builds and force Nexus to re-download assets.
- **Compact blob store**: maintenance task reclaiming physical storage per backend/Nexus mechanics.

They are not interchangeable. **Never run cleanup or delete blobs to fix stale snapshot metadata** when targeted invalidation/revalidation at the right layer suffices.

## 5. Purposefully Configuring a Maven Snapshot Proxy

### 5.1. Choose the Right Repository Type and Upstream

Suppose a vendor exposes dedicated Maven snapshots:

```text
Upstream:    https://snapshots.vendor.example/repository/maven-snapshots/
Nexus name:  vendor-snapshots-proxy
Format:      maven2 (proxy)
Policy:      Snapshot (or policy supported by upstream/Nexus version)
Layout:      Strict if upstream follows standard Maven 2 layout
```

This is an illustrative example; obtain the **real Maven repository URL** from the vendor. Maven Central at `https://repo.maven.apache.org/maven2/` is for releases, not internal corporate snapshots. When an upstream mixes releases and snapshots, consider splitting repositories and configuring appropriate version policies rather than defaulting blindly to Mixed.

### 5.2. UI Configuration Steps

On Nexus versions with the standard admin interface:

1. Log in as an authorized administrator and go to **Administration → Repository → Repositories**.
2. Choose **Create repository → maven2 (proxy)**.
3. Enter name `vendor-snapshots-proxy` and the exact **Remote storage** endpoint.
4. Choose version/layout policies compatible with upstream; ensure the repository is **Online**.
5. Select a durable blob store with sufficient space and write permissions.
6. Review **Maximum metadata age**, **Maximum component age**, and negative cache according to snapshot freshness requirements.
7. If upstream requires authentication, configure **Nexus → upstream** credentials using a supported mechanism.
8. Verify DNS, outbound HTTPS, CA/truststore, and forward proxy (if any).
9. Save and test with an existing snapshot before adding to shared groups.

To shorten delay in seeing new snapshots, you can evaluate a **shorter metadata TTL** on the snapshot proxy compared to a release proxy, but measure upstream load impact and verify exact version semantics first. Do not make sweeping production adjustments when only one artifact fails.

### 5.3. Shared Groups Must Match Version Policies

A development group might look like:

```text
maven-development (group)
  - maven-releases        (hosted)
  - maven-snapshots       (hosted)
  - vendor-snapshots-proxy (proxy)
  - maven-central-proxy  (proxy)
```

Member ordering and duplicate coordinates across repos must be controlled. If the Maven client uses `maven-development` while an operator only invalidates `vendor-snapshots-proxy`, results can still mismatch expectations if the group resolves the asset from **another member**.

For production environments, organizations typically prefer **groups containing only approved release sources**, keeping dynamic snapshots out of main deployment pipelines.

## 6. Three-Question Investigation Method

An effective investigation starts with three questions before modifying cache policies.

### Question A: Has the Upstream Actually Changed?

- Did the publish succeed and complete fully?
- Are the namespace, artifactId, `-SNAPSHOT` version, and repository URL exact?
- Does upstream metadata at the **exact path** now point to the new timestamped build?
- Do the corresponding POM/JAR files exist and download successfully with an authorized account?
- Could an upstream CDN, mirror, or load balancer cause different nodes to return different states?

If the upstream **has not finished publishing**, invalidating Nexus will not create new content.

### Question B: Which Metadata Is Nexus Serving?

- Is the client hitting the direct proxy or a group?
- Which members are in the group? Are there overlapping coordinates between hosted and proxy repos?
- Is the proxy Online, able to reach/authenticate to upstream, and validating TLS?
- What are the configured metadata TTL and negative cache settings?
- Do supported logs/metrics show recent requests going upstream?
- Do metadata/asset bytes returned by Nexus match the upstream checksum under equivalent permission conditions?

### Question C: Which Cache and Settings Is the Maven Client Using?

- Which `-s`/`-gs` settings file, `mirrorOf`, and `server id` is Maven running with?
- Do `help:effective-settings` and `help:active-profiles` match expectations?
- Which snapshot build does the runner's local Maven repository currently hold?
- Is `-o` (offline), an update policy like `daily`/`interval:X`, or a cached failure active?
- Have you tested `-U` or an **isolated** local repository?

### Decision Map

```mermaid
flowchart TD
    A["Client receives stale snapshot/metadata"] --> B{"Does upstream have new metadata and assets?"}
    B -- No --> C["Check publish, path, assets, CDN/upstream"]
    B -- Yes --> D{"Does direct Nexus return new metadata?"}
    D -- Yes --> E["Check Maven local cache, -U, profiles, mirrors, group"]
    D -- No --> F{"Is request hitting the right Nexus proxy/member?"}
    F -- No --> G["Check group membership, endpoint, roles"]
    F -- Yes --> H["Check metadata age, negative cache, TLS/auth/upstream logs"]
    H --> I["Invalidate exact cache if needed, then verify"]
    E --> J["Compare timestamp/build ID and checksums"]
    I --> J
```

## 7. Non-Destructive HTTP Verification

### 7.1. Capturing a Metadata Sample from Nexus

Assume the **exact version-level metadata** URL:

```text
https://nexus.example.org/repository/vendor-snapshots-proxy/com/vendor/payment-client/3.2.0-SNAPSHOT/maven-metadata.xml
```

On an authorized diagnostic host, download a copy to a test directory:

```bash
curl --fail --show-error --location \
  --output nexus-snapshot-metadata.xml \
  --write-out 'HTTP %{http_code}\n' \
  'https://nexus.example.org/repository/vendor-snapshots-proxy/com/vendor/payment-client/3.2.0-SNAPSHOT/maven-metadata.xml'
```

Inspect `snapshotVersions`, `lastUpdated`, timestamp, and `buildNumber`. To compare checksums of the downloaded metadata file:

```bash
sha256sum nexus-snapshot-metadata.xml
```

`sha256sum` is a Linux/GNU example; use the equivalent hash tool on other platforms. Do not infer freshness solely from the proxy's `Last-Modified` header while ignoring the actual XML body.

If Nexus requires Basic Auth, you can use `curl --user USERNAME` to prompt interactively; **never embed passwords in URLs, command lines, or logs**. Never disable TLS verification just to make the command succeed.

### 7.2. Comparing Directly Against Upstream When Permitted

If the operator has permissions and network access to the upstream from the test host, fetch the **same path**:

```bash
curl --fail --show-error --location \
  --output upstream-snapshot-metadata.xml \
  --write-out 'HTTP %{http_code}\n' \
  'https://snapshots.vendor.example/repository/maven-snapshots/com/vendor/payment-client/3.2.0-SNAPSHOT/maven-metadata.xml'

sha256sum upstream-snapshot-metadata.xml
```

This endpoint is illustrative: substitute the **real** vendor repository URL. Upstream may require different credentials than Nexus; ensure access rights, VPN, CA trust, egress, and security policies are respected. Do not copy upstream secrets out of Nexus onto a laptop just to test.

If the two metadata files differ, check further: are both requests hitting the right path/host; is an intermediate cache/CDN involved; has Nexus reached revalidation age; are there upstream TLS/401/403 errors? **A hash mismatch proves different bytes, not automatically that TTL is the root cause.**

### 7.3. Verifying the Actual Artifact

Updated metadata might point to:

```text
payment-client-3.2.0-20261130.093500-9.jar
```

Try downloading that exact timestamped asset through Nexus with a read account and compare its checksum/digest against the approved upstream copy. If metadata is updated while the asset returns 404, possible causes include incomplete upstream publish, stale negative cache, wrong path/classifier, or permission/format mismatch.

Never edit `maven-metadata.xml` by hand or copy a JAR directly into the blob store as a “fix.”

### 7.4. HTTP 200 Does Not Prove Cache Refreshed

An HTTP 200 response from Nexus can come from cache or upstream. To verify whether revalidation occurred, combine:

- Inspection timestamps and XML content versions.
- Nexus request/response logs and upstream status if supported by your edition.
- Cache metrics or policy-compliant outbound network observation.
- Helpful HTTP headers when supplied by the server, without treating any single header as absolute truth about caching.

Do not append random query strings to Maven repository URLs to “bust cache” unless you know how the server/upstream handles them and how cache keys work.

## 8. Inspecting the Maven Client Layer and Update Policy

### 8.1. Active Maven Settings and Mirrors

A sample settings file routing dependencies through a Nexus group:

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

If the group requires auth, `server id` must match the **mirror id** `nexus-development`. When Maven fails with 401, verify credentials and permissions rather than blaming stale metadata.

A project may declare another upstream in its POM while `mirrorOf=*` redirects it to the Nexus group. Inspect:

```bash
mvn -B -ntp -s settings.xml help:effective-settings
mvn -B -ntp -s settings.xml help:active-profiles
```

Help plugin goals also require Maven to resolve plugins if uncached. Effective-settings/debug output can reveal internal config or plugin-exposed secrets, so protect and redact before sharing.

### 8.2. Maven updatePolicy

A Maven repository block enabling snapshots might look like:

```xml
<repository>
  <id>vendor-snapshots</id>
  <url>https://nexus.example.org/repository/vendor-snapshots-proxy/</url>
  <releases><enabled>false</enabled></releases>
  <snapshots>
    <enabled>true</enabled>
    <updatePolicy>interval:15</updatePolicy>
  </snapshots>
</repository>
```

Here, `interval:15` instructs Maven to check updates every 15 minutes; common values include `always`, `daily`, `interval:X`, and `never`. This configuration only takes effect when the direct repository block applies. If Maven mirrors requests to a group, check **effective settings/POM and the active policy**, avoiding the mistake of assuming the POM URL is the actual request URL.

**Maven updatePolicy differs from Nexus Maximum metadata age**: one controls when the client checks the remote; the other controls proxy behavior toward upstream. Having two separate TTLs can create cumulative delays depending on request timing.

### 8.3. Testing with `-U` and an Isolated Local Repository

```bash
mvn -B -ntp -U -s settings.xml \
  -Dmaven.repo.local=./.m2-proxy-snapshot-test \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:get \
  -Dartifact=com.vendor:payment-client:3.2.0-SNAPSHOT
```

This command is illustrative: the vendor artifact must exist, the plugin version must be approved by your organization, and the Nexus group must serve transitive plugins/parents/dependencies. `-Dmaven.repo.local=...` bypasses caches on the developer machine. `-U` tells Maven to force updates under Maven's rules, yet **does not directly invalidate Nexus's cache**.

Never delete `~/.m2/repository` or shared CI runner caches as a test. Use an isolated local repository and remove the test directory once no other job uses it.

### 8.4. Local Failure Caching After a 404

Maven can record a failed download in local metadata/state, commonly seen as `.lastUpdated` marker files. Consequently, even after upstream/Nexus has the artifact, Maven may skip retrying until its update policy allows. Use `-U` or an isolated local repository to differentiate; do not manually delete `.lastUpdated` files as a standard CI workaround.

### 8.5. Offline Mode

If Maven runs with `-o`, it will not contact remote repositories. This can cause a job to use stale snapshots or report missing artifacts even when Nexus and upstream are completely healthy. Check invocation commands, `.mvn/maven.config`, and CI settings before touching Nexus caches.

## 9. When Should You Use Invalidate Cache in Nexus?

This is a **cache-state-mutating** action that requires proper scoping and authorization.

### 9.1. Criteria to Consider

Consider invalidation/refresh when:

- You have confirmed **upstream has new metadata/assets and is reachable**.
- You have confirmed client requests route through the right proxy (not a different hosted/member repo).
- Nexus is returning stale metadata or a suspected cached not-found status.
- You have inspected TTLs/negative cache and product-specific behavior.
- You hold repository administration permissions and understand the impact on shared pipelines.

Do not invalidate if upstream lacks the artifact, requests fail with 401/403 permissions, DNS/TLS is broken, or offline Maven never even queried Nexus.

### 9.2. Cautious Execution Workflow

1. **Capture pre-change evidence:** repository URL, artifact path, publish timestamp, metadata content/hash, HTTP status, Maven/Nexus errors.
2. **Assess blast radius:** how many clients/CI jobs use this proxy, and will invalidation trigger an upstream traffic spike?
3. **Check the UI action** in your Nexus version: select the **exact proxy repository** and the supported **Invalidate cache** or refresh action; exact labels and scope vary by version.
4. **Do not select cleanup or delete all cached content** if the goal is merely refreshing metadata.
5. **Retest in a controlled way:** inspect XML via the Nexus direct proxy first; then test through the group and an isolated local Maven repository.
6. **Verify timestamp/checksum:** confirm the target timestamped build was reached and POM/JAR downloads succeed.
7. **Monitor impact:** upstream requests, error rates, latency, and affected pipelines.
8. **Record root cause:** if recurring, tune metadata TTL/negative cache policies based on telemetry and rules instead of invalidating manually after every publish.

**Invalidate cache does not delete artifact bytes from the blob store**, nor does it purge local Maven caches. Do not treat it as a button to “sync all of Maven Central or a vendor repository.”

### 9.3. What If It Is Still Stale After Invalidation?

Re-verify the **right group/member**, negative cache, upstream URL, auth/TLS, vendor CDNs, and Maven settings. Nexus might keep returning old metadata because its own upstream is returning stale responses, or the client is still resolving from another hosted/member repo. When needed, collect logs and escalate through vendor/Sonatype support channels without touching the database or blobs directly.

## 10. Common Failure Scenarios

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Maven still uses snapshot build 8 despite upstream having build 9 | Maven local cache or Nexus metadata cache | Compare version-level metadata, test isolated local repo and `-U`, check proxy TTL |
| Nexus returns 404 right after upstream publish | Negative cache or incomplete upstream publish | Verify origin files/metadata; check negative TTL and refresh appropriately |
| Nexus metadata points to build 9, JAR returns 404 | Asset not yet ready upstream, asset negative cache, wrong path/classifier | Check timestamped URL upstream, HTTP errors, and policies |
| Group stays stale while direct proxy is updated | Group selecting a different member, duplicate ID/path, or client cache | Check group membership, order, and URLs in Maven logs |
| Developer gets new build, CI runner stays old | Different CI settings/profiles, offline/updatePolicy, or runner cache | Compare Maven versions/commands, effective settings, local repo |
| `-U` has no effect | Nexus proxy cache still stale or client offline/wrong URL | Inspect Nexus cache and request flow; do not assume `-U` clears server cache |
| 401/403 from Nexus | Invalid credentials or read privileges | Server ID/mirror ID, Nexus roles, auth realms |
| Nexus receives 401/403 from vendor upstream | Expired or under-privileged Nexus → upstream credentials | Check proxy HTTP auth, rotate secret per procedure |
| TLS/PKIX error | Wrong CA/truststore on client or Nexus → upstream | Identify fault direction, fix certificate chain; never skip TLS |
| 502/503/504 and timeouts | Upstream/network/forward proxy/Nexus resource issue | Check DNS, routing, logs, timeouts, health, disk |
| Cached metadata visible yet checksum differs | Wrong build, overwritten asset, upstream swapped bytes at same name | Halt promotion; check provenance, checksums, and immutability policy |
| Old snapshot vanishes after cleanup | Retention/cleanup policy removed content | Check task/logs, backups, tune retention to needs |
| Repeated invalidation still fails | Wrong repo/group, missing upstream package, or non-cache error | Walk through the 3-layer playbook; stop invalidating blindly |

### 10.1. Watch Out for Releases Swapping Bytes at the Same URL

Maven releases should ideally be **immutable**. If an upstream replaces a `1.0.0` JAR with different bytes at the same path, invalidating the proxy to pull the new bytes can leave different clients/caches holding different artifacts under identical coordinates.

This is an **artifact source integrity** incident. Never treat it as a “normal snapshot update”; record checksums, freeze promotion if needed, contact the upstream, and select an approved **new release version**. Immutability policies on internal hosted repos and provenance checks are key safeguards.

## 11. Extending the Mindset to npm and Docker/OCI

This lesson focuses on Maven snapshots, yet **changing upstream metadata** occurs in other formats too—though semantics differ.

### npm: Package Versions and Dist-Tags

An npm package can have fixed versions like `@example/client@2.4.0` and dist-tags such as `latest` or `next`. A dist-tag is a **mutable pointer** that can move to a different version. An npm proxy can be affected by Nexus package metadata caching and upstream publishing, while the npm client also caches locally.

When `npm install @example/client@latest` keeps picking an old build:

- Verify the dist-tag on the real upstream.
- Check npm proxy metadata and cache policies supported by your Nexus version.
- Inspect npm client cache, `package-lock.json`, and registry URL.
- Never delete all npm proxy blobs just to update a dist-tag.

**An npm dist-tag is not equivalent to a Maven `-SNAPSHOT`**: versioning and metadata mechanisms differ; never apply Maven TTL numbers or `mvn -U` logic to npm.

### Docker/OCI: Tags and Manifest Digests

A Docker tag such as `service:stable` can be updated to point to a new manifest digest through registry workflows; a digest `sha256:...` uniquely identifies specific manifest content. When `docker pull nexus.example.org/service:stable` keeps returning old content, check:

- Does the upstream tag actually point to the new digest yet?
- How does your Nexus version's Docker proxy cache tag/manifest metadata?
- Is the Docker client using the right registry/host, namespace, and credentials?
- Is the client/deployment actually pulling anew or reusing a local image per pull policy?
- Do digests match for the exact registry and CPU architecture?

Do not apply `maven-metadata.xml` or Maven cache rules directly to Docker. For reproducible deployments, prefer pinning digests or immutable version tags by policy; mutable tags indicate release channels, not proof of immutable bytes.

## 12. Designing Cache and Publishing Rules to Reduce Failures

### 12.1. Separate Release and Snapshot Repositories

For Maven, consider:

- Hosted releases with **Version policy Release** and **Disable redeploy** to keep approved artifacts immutable.
- Hosted snapshots with **Version policy Snapshot** and a deployment policy supporting metadata/timestamped updates, with restricted publishers.
- Proxies to snapshot upstreams with metadata/negative cache policies matched to publish frequency.
- Release proxies with distinct cache TTLs since releases are expected to stay stable.
- Groups containing snapshots only when consumers **are genuinely permitted** to consume mutable artifacts.

Never let production accidentally resolve a floating latest snapshot when it requires a tested, approved release.

### 12.2. Coordinating with CI/CD

A sound CI flow can:

1. Publish the snapshot to the proper hosted/upstream repo.
2. Wait for the publish job to finish and verify XML/assets at the **origin repository**.
3. Record build ID, commit SHA, timestamped version, and checksum.
4. Have consumer builds via Nexus verify they received the approved build; use isolated local Maven caches or fitting update strategies.
5. Promote releases only after passing checks, creating a new release version with immutable identifiers.

Never design pipelines assuming “the instant publish finishes, every runner sees the new snapshot.” Establish explicit agreements on acceptable propagation delay, cache TTLs, and verification of the exact resolved artifact.

### 12.3. When Should You Lower TTLs?

If teams regularly need new snapshots within minutes, a long metadata TTL may not meet needs. Yet shortening TTLs increases upstream requests, bandwidth usage, and server load. To decide:

- Measure snapshot publish frequency, client count, metadata request rates, and p95/p99 visibility delay for new builds.
- Agree on a **freshness target** (freshness SLO) and upstream rate limits.
- Test cache policies on the target proxy and measure error rates, cache hit rates, and latency.
- Apply production changes only through change management with a rollback plan for parameters.
- Watch negative caching: if packages are often requested prior to publishing, negative TTL may act as a separate bottleneck from metadata TTL.

Never use the same TTL blindly across Maven releases, Maven snapshots, npm dist-tags, and Docker tags, because their semantics differ.

## 13. Metrics, Auditing, and Operational Incident Handling

A helpful set of metrics and logs:

| Observation Group | Examples |
| --- | --- |
| Freshness | Elapsed time from upstream metadata publish to Nexus/client seeing the new build |
| Retrieval quality | HTTP 2xx/4xx/5xx at Nexus and, where visible, upstream |
| Caching | Metadata age, negative cache hits, or cache metrics where supported by version |
| Performance | Request latency, timeouts, retries, outbound network egress to upstream |
| Capacity | Cache size, blob store utilization, write errors, cleanup tasks |
| Security | Permission changes, proxy remote URLs, upstream credentials, and audit actions |
| CI quality | Builds using exact timestamped artifacts, checksums, package resolution time |

You can standardize an **incident record template**:

```text
Incident: SNAPSHOT-METADATA-STALE
Client Maven version / command:
Nexus version / repository / group:
Upstream URL and publish timestamp:
Artifact coordinates:
Upstream metadata timestamp/build ID/hash:
Nexus metadata timestamp/build ID/hash:
Client resolved version/checksum:
HTTP status/credential scope (do not store secrets):
Cache policy, negative TTL, check timestamps:
Actions taken and impact:
Final outcome, recovery time, preventive steps:
```

If vendor support is needed, preserve logs with secrets redacted and relevant environment details; never share access tokens, upstream credentials, or proprietary artifacts publicly.

## 14. Case-Based Exercises

**Case A.** Upstream already has Maven snapshot timestamped build 12. Direct Nexus proxy still returns `maven-metadata.xml` listing only build 11. Local Maven cache is already isolated.

**Answer:** The issue likely lies in the Nexus proxy cache or upstream connection path. Check metadata age, permissions, upstream URL, logs, and negative cache. Once the origin is confirmed updated, invalidate that exact proxy per procedure and verify the XML.

**Case B.** Direct proxy already returns metadata for build 12, yet Maven via the group still downloads build 11.

**Answer:** Check group membership, member order, overlapping artifact coordinates in other hosted/proxy repos, plus Maven mirrors/settings and local update policies. Stop invalidating the proxy if it already serves the updated metadata.

**Case C.** Maven client used `-U` yet still receives 404 for a newly published snapshot asset.

**Answer:** `-U` governs Maven's client-side updates and does not directly clear Nexus negative cache. Check the actual asset on upstream, proxy negative cache, path/timestamp, permissions, and publish status.

**Case D.** Vendor published metadata for build 13, yet the build 13 JAR file still returns 404 upstream.

**Answer:** Upstream publishing is incomplete or publish/CDN replication is inconsistent. Do not try to hand-edit Nexus metadata; contact the vendor, wait for the actual asset, and apply appropriate retries.

**Case E.** For a “quick fix,” an admin proposes deleting the entire Maven proxy blob store.

**Answer:** Inappropriate. Manually deleting blobs risks metadata/data corruption, wipes caches for all pipelines, and fails to address root causes. Investigate the right layer and use supported cache invalidation when needed.

**Case F.** CI reports a Maven `1.0.0` release having different checksums before and after invalidation.

**Answer:** This is a release integrity incident or multi-source resolution mismatch, not a routine snapshot update. Check repositories/members, publishing origin, and immutability policies; halt promotion, preserve evidence, and cut a new version if a fix is needed.

**Case G.** Upstream npm `latest` dist-tag changed, yet the app keeps installing the old version per `package-lock.json`.

**Answer:** The lockfile may be pinning the version rather than Nexus being at fault. Check registry URL, npm cache, dist-tag metadata, and lockfile; do not apply Maven snapshot solutions to npm.

**Case H.** Upstream Docker updated tag `stable`, yet a Kubernetes deployment keeps running the old image.

**Answer:** Check upstream/proxy manifest digests, `imagePullPolicy`, rollout behavior, and node caches; pin digests for reproducibility. Do not try to apply `mvn -U` or `maven-metadata.xml` concepts to Docker.

## 15. Acceptance Checklist

- [ ] Exact artifact coordinates/version/classifier, upstream URL, and publish timestamp identified.
- [ ] Upstream `maven-metadata.xml` and timestamped assets confirmed updated and downloadable.
- [ ] Verified whether clients read via direct proxy or group; members and permissions checked.
- [ ] Maven local repository, settings, mirrors, active profiles, update policies, and offline flag inspected.
- [ ] Understood differences among **Maximum metadata age**, **Maximum component age**, **negative cache**, and cleanup.
- [ ] HTTP/log/checksum evidence collected from upstream, Nexus, and client before modifying config.
- [ ] Used only supported invalidate/refresh actions on the exact repository when genuinely needed.
- [ ] Retested with an isolated local Maven repository and verified timestamps/checksums.
- [ ] No manual blob/database deletion, no disabled TLS, no leaked credentials in logs.
- [ ] Cache policies selected based on freshness SLOs, publish frequency, and upstream capacity.
- [ ] CI records build provenance; releases stay immutable and snapshots follow clear update rules.
- [ ] Clear distinction maintained among Maven snapshots, npm dist-tags, and Docker tags/digests.

## 16. Conclusion

When an **upstream snapshot or metadata changes**, a Nexus proxy might not reflect it immediately due to metadata TTLs, negative caching, revalidation policies, or connectivity failures. At the same time, Maven clients maintain **separate** caches and update policies, so fixing only the server or only running `mvn -U` may fall short.

The safe workflow is **verify upstream finished publishing → check what Nexus direct proxy/group serves → rule out Maven local cache/profiles/endpoints → invalidate the specific cache only when truly needed → verify metadata, timestamped artifacts, and checksums**. This discipline protects proxy performance, CI/CD reliability, and artifact integrity, while extending conceptually to dynamic npm and Docker metadata without conflating format semantics.
