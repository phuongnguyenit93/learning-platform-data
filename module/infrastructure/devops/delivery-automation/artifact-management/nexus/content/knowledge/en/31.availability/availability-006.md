# Handling Upstream Outages Without Assuming All Artifacts Are Cached

In the build and release pipeline, Sonatype Nexus Repository typically sits between build tools and external artifact repositories. With proxy repositories, Nexus stores content that has already been requested and successfully downloaded from upstream. This mechanism reduces upstream load and keeps a subset of dependencies usable when upstream suffers an outage. However, a proxy cache only reflects what has actually been accessed and stored successfully. A never-downloaded artifact, a missing auxiliary file, or metadata requiring refresh can still cause builds to fail.

Therefore, when upstream loses connectivity, operations must pinpoint what already resides in Nexus, what only exists in build machine caches, and what still depends on upstream. The goal is to restore or sustain critical build flows using approved artifact sources while preserving artifact integrity and traceability.

## 1. Understanding Proxy Cache Boundaries

An artifact download flow typically passes through these components:

```mermaid
flowchart LR
    A[Build machine or runtime] --> B[Nexus group repository]
    B --> C[Hosted repository]
    B --> D[Proxy repository]
    D --> E[Proxy cache in Nexus]
    D -. cache miss or refresh needed .-> F[External upstream]
```

Hosted repositories store artifacts published and managed directly by the organization. Proxy repositories represent a remote source, such as Maven Central, the npm registry, or Docker registry. Group repositories provide a single shared URL for clients to access multiple member repositories according to configuration. Groups simplify client configuration, yet a group itself does not turn upstream sources into an automatic failover system. Member ordering, routing rules, and error handling must be verified on your running Nexus version.

When a client requests a path through a proxy repository, Nexus can return content already stored in its cache. If the content is absent, Nexus must reach upstream to fetch it. Thus, the fact that a package, image, or component was used previously does not prove that all data needed for another build is ready.

A real request often requires multiple independent pieces:

- Maven needs the POM, primary artifact, transitive dependencies, parent POMs, plugins, extensions, and associated metadata.
- npm needs package metadata and the tarballs matching dependencies in the lockfile. Having metadata cached does not guarantee every tarball is present.
- Docker needs the platform-specific manifest, sub-manifests if applicable, and all required layer blobs. Having a manifest does not mean all layers have been downloaded.

Caches can also be uneven across versions or data types. Certain metadata has its own refresh interval; the proxy may need to check upstream when metadata expires. Settings for maximum component age, maximum metadata age, and negative caching affect how Nexus refreshes or remembers query results. Evaluate these settings against each repository's freshness goals and fault-tolerance needs.

## 2. Distinguishing Three Cache Layers

When investigating an incident, determine which layer holds the artifact. The following three layers are independent and cannot substitute for one another.

| Layer | Content retained | When upstream disconnects | How to check |
|---|---|---|---|
| Proxy cache in Nexus | Content successfully fetched and saved by the proxy | Can serve existing content; cache-miss requests still require upstream or an alternate source | Request through the proxy/group URL and cross-check Nexus logs |
| Build tool cache | Dependencies or packages downloaded to the build host, e.g., local Maven repository or npm cache | Can support offline builds if the client-side cache contains all required dependencies and metadata | Run an offline build on that exact machine or worker |
| Runtime image store | Image manifests and layers already on the container host or node | Can start existing images; new nodes or images missing layers still require the registry | Inspect images per node and test running with a no-pull policy |

For example, a CI worker that built successfully yesterday might hold all dependencies in its local Maven directory. A new worker spun up today lacks that cache and must query Nexus. If the Nexus proxy has also never downloaded a required Maven plugin, the build on the new worker will fail when upstream goes down. A passing build on an old worker therefore does not prove the system can run a clean build during an upstream outage.

Similarly, a Docker image may be running on one node yet be absent from a newly scaled-out node. An older node's image store is not a shared cache for Nexus or the rest of the cluster.

## 3. Identifying Failure Types Before Acting

An artifact download error does not automatically mean upstream is down. Distinguish failures at Nexus, upstream connectivity failures, permission errors, and cases where the artifact genuinely does not exist.

| Symptom | Possibilities to check | Verification direction |
|---|---|---|
| Nexus URL unreachable, multiple repositories failing together | Nexus, reverse proxy, internal DNS, network, or client authentication | Check service health, access logs, and a known hosted repository |
| Cached artifacts download while others fail | Cache miss, missing metadata, or dependency never downloaded | Record exact coordinates/paths and inspect logs of the matching proxy repository |
| Timeouts, connection errors, TLS, or DNS issues when proxy contacts remote | Upstream or network path from the Nexus host to upstream | Check DNS, certificates, firewalls, network proxies, rate limits, and provider status |
| HTTP 401 or 403 | Credentials, tokens, permissions, or upstream/Nexus policy | Identify which layer emitted the response and check account config and read permissions |
| HTTP 404 | Artifact does not exist, wrong path/version, or not-found result was negatively cached | Cross-check coordinates against the authoritative source; inspect proxy negative cache |
| HTTP 5xx | Nexus, gateway, or upstream returning server error | Compare responses, timestamps, and logs at each layer |

Do not draw conclusions from client-side HTTP codes alone. A 404 response might mean a nonexistent artifact or a stale cached failure; a 5xx response can originate from Nexus, a gateway, or upstream. Nexus logs and direct upstream tests from the Nexus server's network environment pinpoint where the failure sits.

## 4. Workflow for Handling Upstream Outages

### Step 1: Confirm Incident Scope

Record the start time, affected upstream, relevant proxy repositories, artifact formats, and failing pipelines. Confirm Nexus is still serving by querying a hosted repository or an artifact known to exist in the proxy cache. If even hosted repositories are unreachable, troubleshoot the Nexus service or internal access path first.

Test from the Nexus host itself or an equivalent network environment. A DNS or HTTPS test from an admin workstation does not prove the Nexus server shares the same network path, certificates, or permissions. When probing an artifact endpoint, use a small known GET path; some upstreams do not handle HEAD identically to GET.

### Step 2: Collect the Exact Missing Artifacts

Extract details from build logs or request logs:

- Maven: groupId, artifactId, version, classifier, extension, and repository URL.
- npm: package name, version, tarball URL referenced by the lockfile, and integrity hash if present.
- Docker: registry, repository, tag or digest, node architecture/platform, and whether the error is on the manifest or a blob.

Expand the list to all dependencies required to finish the job. Do not inspect only the first artifact shown in logs. A build may fetch direct dependencies yet fail on a parent POM, plugin, transitive dependency, or image layer.

### Step 3: Check Cache via the Exact Repository URL

Attempt to access the artifact via the group URL clients use. To isolate further, test the corresponding proxy repository URL directly using authorized read credentials. Record results, response times, and request IDs or correlation info in logs if available.

Compare an artifact known to be cached against the failing artifact. If the known artifact still returns while the new request fails, it points to a cache miss or a missing auxiliary component. If both fail, re-check the Nexus service, group membership, permissions, and internal routing.

Never wipe the entire proxy cache during an investigation. Clearing the cache destroys content that is still servable and forces a wave of requests into cache misses simultaneously.

### Step 4: Choose an Approved Alternate Source

Prioritize in an order matching organizational policy:

1. Artifacts already stored in an internal hosted repository with verifiable checksums or digests.
2. An internal backup repository configured, synced, and tested prior to the incident.
3. A backup upstream source accessed via an HA endpoint or governed network redirection mechanism.
4. Delaying builds or releases if no trustworthy source exists for mandatory artifacts.

Do not arbitrarily switch builds to pull straight from another public registry or bypass Nexus. Doing so can bypass access controls, security scanning, audit trails, and artifact sourcing policies. If you must change a remote URL or group configuration, document the change, blast radius, and rollback steps.

### Step 5: Limit Pipeline Impact

Classify pipelines by criticality and dependency footprint. Allow pipelines requiring only already-available artifacts to proceed once verified; pause pipelines dependent on artifacts lacking an alternate source. For new CI workers, never assume local caches are shared with older workers.

If using build tool offline mode, run it only on workers with complete caches and record the outcome. Client offline mode merely prevents the client from touching the network; it neither instructs Nexus to serve from cache nor populates the Nexus cache. Those are two separate operations.

### Step 6: Recover and Verify Post-Incident

Once upstream returns, verify DNS, TLS, authentication, and download a known artifact through the proxy. If 404 responses were previously negatively cached, consider targeted invalidation of the negative cache per your Nexus version's instructions. Only do this after confirming the artifact exists upstream.

Re-run failing pipelines on a clean worker or test environment with an empty client cache while still pointing to Nexus. This verifies whether the proxy cache holds complete data for the build flow. Compare checksums or digests against lockfiles, release metadata, or approved artifact sources. Finally, document missing artifacts, root cause, and preventive actions.

## 5. Format-Specific Verification Points

### Maven

Maven often requires more than the primary JAR file. Parent POMs, transitive dependencies, BOMs, Maven plugins, build extensions, and metadata can all generate separate requests. A cached POM paired with an uncached dependency or plugin still breaks the build.

For releases, prefer immutable versions and explicit coordinates. For snapshots, metadata can change over time and require refreshing; snapshots are therefore less predictable during upstream outages. When designing critical release flows, minimize reliance on external snapshots.

The following command only tells Maven to use the local repository on the current host:

```bash
mvn -o -f pom.xml verify
```

This command does not test Nexus's proxy cache. If the local repository lacks a plugin, POM, or dependency, the build still fails. Conversely, to validate Nexus, use a fresh local Maven repository in a test environment configured to point at the internal group URL. When upstream is isolated in a controlled manner, a passing build proves the build's requirements were satisfied by Nexus or hosted repositories.

### npm

Lockfiles pin versions and typically record what is needed to fetch packages, yet do not bundle tarball contents onto build machines. Package metadata and tarballs are separate payloads; cached metadata does not prove tarballs exist in Nexus.

Running `npm ci --offline` uses the npm cache on the machine executing the command. It does not ask the Nexus proxy to serve artifacts from cache. A new CI worker with an empty npm cache can fail even when an earlier worker installed packages successfully.

To verify Nexus availability, run `npm ci` on a clean worker with its registry pointed to the Nexus group. Check request logs to confirm tarballs came from Nexus. Use source-controlled lockfiles and verify integrity; never swap packages or versions mid-incident without an approval process.

### Docker Registry

A Docker pull can require manifests, architecture-specific manifests, and multiple layer blobs. An image tag accessed previously may not contain all data needed for another architecture or digest. One node holding a local image does not prove other nodes have it.

Pin release images by digest when reproducibility is required. Before scaling out nodes or deploying critical workloads, check image presence on each node or verify pull capability through Nexus's Docker proxy. When temporarily running with an existing image, confirm the exact repository and digest on that node; never rely on a mutable tag that might point to different content later.

## 6. Designing for Cache-Miss Resilience

### Maintain an Inventory of Essential Dependencies

Identify critical build, release, and runtime flows, then compile a complete list of their dependencies. Include build plugins and tools, transitive packages, base images, architecture-specific images, metadata files, and internally published artifacts. Store lockfiles, coordinates, versions, and digests under version control.

This inventory tells operations what must be prepared ahead of upstream maintenance or a wide-scale outage. Listing only direct dependencies misses components fetched indirectly during builds.

### Warm Caches Using Representative Build Flows

Create scheduled jobs that exercise essential dependencies via Nexus group URLs. Jobs should run representative build flows and the actual Docker platforms in use. A script pulling a handful of popular artifacts is insufficient to prove a cache is complete.

Periodically verify on clean workers with empty client caches. In a test environment, block traffic from Nexus to upstream in a controlled manner while keeping client access to Nexus open. If builds fail, add the missing dependencies and rerun the verification. Never perform this network-blocking test in a live production environment serving users.

### Store Critical Internal Artifacts

For organization-created artifacts or items required for emergency releases, store approved versions in hosted repositories. Verify checksums or digests and maintain backups per policy. Proxy caches improve availability for accessed external content; they do not replace intentional storage for critical artifacts.

For external dependencies that cannot be reproduced or carry special legal, security, or operational mandates, consider importing an approved copy into an internal repository. Ingestion procedures must preserve provenance, version, checksum/digest, and security scan results.

### Prepare Controlled Upstream Fallbacks

If an upstream represents a single point of failure, evaluate standby endpoints, official mirrors, or a health-checked load-balancer layer. Verify that the alternate endpoint delivers identical content, metadata, access controls, and TLS policies. Check how Nexus handles timeouts, connection errors, and endpoint switching on your exact version.

Never assume adding two proxy repositories into one group constitutes verified failover. Groups handle repository aggregation; behavior when one member fails depends on configuration and how Nexus processes requests. Test real failure cases in staging before relying on that configuration in production.

### Monitor Caches and Upstreams

Track request success/failure rates, latency, timeouts, authentication failures, TLS errors, and upstream access errors. Correlate Nexus logs with CI logs to spot artifacts frequently triggering cache misses. Alert on critical upstreams and monitor storage capacity, cleanup tasks, and repository configuration changes.

Settings for maximum component age and metadata age govern when remote content is rechecked; they are not guarantees that every artifact stays in cache forever. Review cleanup policies, retention, and disk capacity separately. Never arbitrarily inflate cache lifetimes to mask update issues, as stale metadata can produce unintended build outcomes.

## 7. Actions That Often Worsen Outages

- Clearing or purging the entire proxy cache while upstream is down, turning subsequent requests into cache misses.
- Assuming a passing build on an older worker proves new workers can build too.
- Checking only the primary artifact while ignoring parent POMs, plugins, tarballs, metadata, or Docker layers.
- Running `--offline` or Maven/npm offline mode and concluding Nexus holds a sufficient cache.
- Switching to unapproved public registries or changing repository URLs without an audit trail.
- Relying on mutable Docker tags when workflows require immutable content; overlooking digests and image architectures.
- Treating adding proxy members to a group as a verified failover mechanism.
- Disabling TLS verification, skipping checksums, or accepting unverified artifacts just to make a build pass again.

## 8. Drills and Readiness Criteria

A proper drill simulates an unreachable upstream in staging using a known dependency set covering both cached and uncached artifacts. Test on both a locally cached worker and a clean worker to observe the difference. Record which artifacts remain downloadable, which fail, Nexus responses, relevant logs, and the time needed to switch to an alternate source.

A system should only be deemed ready for an upstream outage scenario when operations can clearly answer:

- Which pipelines and workloads must stay operational during an upstream outage?
- Have their complete dependencies been inventoried and verified on a clean worker?
- Which critical artifacts are stored in hosted repositories or standby repositories?
- Can logs distinguish cache hits, cache misses, permission errors, and connection errors?
- Do alternate sources hold identical content verified by checksum or digest?
- Who holds authority to switch endpoints, modify groups, or invalidate negative caches, and what is the rollback path?
- Once upstream recovers, how are verification and pipeline reruns executed?

Regular drills expose gaps before real outages occur. After each drill or actual incident, update the dependency inventory, cache-warming jobs, repository configs, and runbooks with observed lessons. Nexus resilience depends on knowing precisely which artifacts are already available, which still depend on upstream, and how to provide verifiable alternate sources.
