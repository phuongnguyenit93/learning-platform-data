# Handling Artifacts Present Upstream but Still Blocked by Negative Cache

A common issue when operating Sonatype Nexus Repository is that an artifact has been successfully published to an upstream repository, yet builds still receive `404 Not Found` when downloading through a Nexus proxy repository. The failure can persist even after an operator opens the upstream URL and sees that the file exists. An early cause to investigate is the **negative cache**: Nexus remembered the "not found" result from an earlier request and continues returning it for the configured duration.

This situation often arises when a pipeline publishes an artifact and immediately triggers a build or deploy in another pipeline; when a new version has just been released; or when the upstream is another Nexus instance, a private registry, or a CDN-backed service that takes time to propagate. Without understanding caching mechanics, teams may retry aggressively, purge caches broadly, or change repository URLs during an incident—increasing load and making root cause analysis harder.

After this lesson, learners can:

- Explain why a proxy repository continues returning 404 after an artifact appears upstream.
- Distinguish negative cache from component cache, metadata cache, group cache, and client-side caches.
- Inspect the exact request path, upstream response, proxy configuration, and Nexus logs.
- Proactively invalidate cache on the right repository and verify results after remediation.
- Tune TTLs and pipeline ordering to reduce recurrence without creating unnecessary upstream load.

## 1. How Does Negative Cache Work?

A Nexus proxy repository caches content fetched from a remote repository. When a client requests an artifact not yet in the cache, Nexus sends the request upstream. If upstream returns `404 Not Found`, Nexus can store that not-found outcome in its negative cache. Subsequent requests for that item may receive 404 directly from Nexus without sending a new request upstream until the cache entry expires or is invalidated.

In proxy repository configuration, the **Negative Cache** section has two key fields:

| Field | Meaning |
|---|---|
| Not Found Cache Enabled | Enables or disables caching not-found results from the remote repository |
| Not Found Cache TTL | Time, in minutes, that Nexus retains a not-found result before retrying upstream |

Per Sonatype documentation, the default Not Found Cache TTL is **1440 minutes (24 hours)**. For example, at 09:00 Nexus requests `com/example/payments/2.4.0/payments-2.4.0.pom`, upstream does not yet have the file, and returns 404. With negative cache enabled at the default TTL, publishing the artifact upstream at 09:05 will still result in the proxy returning 404 until the cache expires or is cleared via invalidate cache.

```mermaid
sequenceDiagram
  participant CI as Publish pipeline
  participant U as Upstream repository
  participant N as Nexus proxy
  participant B as Build pipeline
  B->>N: GET artifact version 2.4.0
  N->>U: GET same path
  U-->>N: 404 Not Found
  N->>N: Store entry in negative cache
  N-->>B: 404 Not Found
  CI->>U: Publish artifact 2.4.0
  U-->>CI: Publish succeeded
  B->>N: GET artifact 2.4.0 again
  N-->>B: 404 from negative cache
  Note over N,U: TTL not expired and cache not invalidated
```

Negative cache protects the upstream. If a package does not exist and hundreds of builds repeatedly request the same URL, Nexus avoids sending hundreds of 404 requests to the remote. This reduces outbound traffic, lowers latency on repeated requests, and reduces the risk of upstream rate limiting or blocking Nexus. The trade-off is that newly published artifacts may not become visible immediately.

Negative cache is configured per proxy repository. Identify which proxy repository actually serves the request; if clients access a group repository, the request may traverse a proxy member, and the group also maintains its own metadata cache. Therefore, invalidating the wrong repository may fail to clear the cache layer holding the stale result.

## 2. Distinguish Cache Types Before Taking Action

Not every "new version missing" symptom is caused by negative cache. Nexus has several cache layers with different purposes and refresh mechanisms.

| Cache Type | Cached Content | Typical Symptoms | How to Check or Refresh |
|---|---|---|---|
| Negative cache | Upstream not-found responses, typically 404 for a specific request | Artifact was just published, yet the same path via proxy still returns 404 | Check Not Found Cache Enabled/TTL; invalidate cache on the relevant proxy repository |
| Component cache | Artifacts already downloaded and stored in the blob store | Previously downloaded files continue being served per cache age; updated upstream content is not immediately noticed | Check Maximum Component Age and run Invalidate Cache if upstream revalidation is needed |
| Metadata cache | Metadata listing versions, snapshots, package indexes, or tags | Artifact file may exist, yet the new version does not appear in listings | Check Maximum Metadata Age, format metadata, and group repository cache |
| Group repository cache | Aggregated results or metadata when clients access a group | Direct proxy access shows new data, while the group still returns stale data | Check members, member order, routing rules, and invalidate the group cache when appropriate |
| Client or intermediary cache | Metadata or responses held by Maven, npm, Docker clients, reverse proxies, or CDNs | Results differ between developer laptops, build agents, or direct Nexus access | Compare request URLs and response headers from multiple vantage points; test on a clean build agent or bypass intermediaries in a controlled manner |

**Maximum Component Age** and **Maximum Metadata Age** are not Not Found Cache TTL. Maximum Component Age controls how long Nexus may use a cached component before rechecking remote. Maximum Metadata Age controls how long cached metadata is used before fetching fresh metadata. Negative cache controls how long not-found results are kept. Adjusting one setting does not necessarily clear or refresh the others.

A helpful diagnostic distinction: if a direct request to the artifact file path through the proxy returns 404, investigate negative cache and the upstream response; if the specific file returns 200 yet the version list or metadata lacks the new version, investigate metadata age and group cache. Do not adjust all TTLs simultaneously, as that makes it difficult to determine which change resolved the issue.

## 3. Request-Exact Diagnostic Workflow

Use the exact same artifact path against both upstream and Nexus. "Artifact exists" must be verified against the exact file requested by the client, not merely by seeing a component name in the UI or finding a similarly named file.

### 3.1. Confirm Coordinates and URL Actually Requested by the Client

Record:

- Repository format: Maven, npm, Docker, or another format.
- Proxy repository name and group repository accessed by the client.
- Artifact coordinates or identifiers: groupId/artifactId/version, package name and version, or image name/tag/digest.
- Full path, HTTP method, request timestamp, response code, and request ID if available.
- Which pipeline/job published the artifact, to which repository, and when upstream confirmed success.

For Maven, distinguish POM files, JAR files, and `maven-metadata.xml`. For instance, a version might have a POM while missing its JAR, or the JAR exists in a hosted repository while the metadata version list has not updated. Maven component paths typically mirror groupId as directories, followed by artifactId, version, and versioned filenames.

For npm, use verbose logging to see whether the client is fetching packument (package metadata) or a `.tgz` tarball. Scoped packages also encode scope names in URLs; capture the exact URL npm sends rather than constructing it manually from the package name. Metadata may be cached separately while the tarball exists, or vice versa.

For Docker, distinguish manifest/tag requests from blob/layer requests. Verify full image name, registry, repository path, tag or digest, and reverse proxy path/port mapping. An existing manifest does not prove every layer is ready; a 404 on a blob path must be investigated by its specific digest.

### 3.2. Compare Upstream and Nexus Responses

From a host that can reach both endpoints, send a GET request to the exact upstream URL and the exact proxy URL. Use GET to exercise the exact download path; some remotes handle HEAD differently from GET. Example HTTP check without printing artifact contents:

```bash
# Check upstream URL with GET, outputting headers only and discarding body
curl -sS -D - -o /dev/null \
  "https://repo.example.net/path/to/component-2.4.0.pom"

# Check the same path through the Nexus proxy
curl -sS -D - -o /dev/null \
  "https://nexus.example.net/repository/maven-proxy/path/to/component-2.4.0.pom"
```

Replace the example URLs with the exact path observed from the client. If upstream requires authentication, run the check using an account or token with read access to that repository and protect credentials from shell history, CI logs, and shared output. A single test from a laptop is not enough to prove Nexus can reach upstream: Nexus may run in a different subnet, use a different outbound HTTP proxy, different DNS, or a different credential set.

Interpret the results by case:

| Upstream | Nexus Proxy | Investigation Path |
|---|---|---|
| `200` | `404` | Check negative cache, request path, repository URL, routing, and group cache; confirm the right proxy member |
| `404` | `404` | Upstream may not have published the exact path yet, wrong coordinates/version, wrong repository, or replication still in progress |
| `401`/`403` | `404` or other error | Check credentials, read permissions, expired tokens, and how upstream represents unauthorized errors |
| `200` | `200` directly on proxy but `404` on group | Check group members, order, routing rules, access permissions, and group cache |
| `200` for artifact file | Version missing from metadata | Check metadata age, metadata format, group metadata, and client cache state |

If upstream just published the artifact, wait until a request to the exact path returns 200 from a network vantage point equivalent to Nexus. Many registries perform index updates, CDN propagation, or internal replication; invalidating cache before upstream truly serves the artifact will only make Nexus re-request and store another 404 entry.

### 3.3. Inspect Proxy Configuration and Nexus Logs

In Nexus Repository, open **Settings → Repositories**, select the proxy repository, and check:

1. Does Remote storage URL point to the exact upstream and base path?
2. Are repository format and version policy appropriate (e.g., Maven Release, Snapshot, or Mixed)?
3. Are HTTP authentication, credentials, preemptive authentication (if upstream requires it), and outbound HTTP proxy valid?
4. Do any routing rules or content selectors exclude that path/package?
5. Is Not Found Cache Enabled turned on, and what is Not Found Cache TTL in minutes?
6. Are Maximum Component Age and Maximum Metadata Age aligned with the publish cadence?

Compare request timestamps in Nexus logs with upstream logs. If Nexus did not send a new request to upstream while negative cache was valid, that matches negative cache behavior. If Nexus did send a request and upstream still returned 404, investigate remote path, permissions, replication lag, or upstream itself. Inspect logs without recording passwords, tokens, or URLs containing credentials.

If clients access a group repository, check that the group contains the right proxy repository, the proxy member is online, and routing rules allow the component. Perform a controlled direct request to the proxy member URL to isolate proxy issues from group aggregation issues. Direct access is strictly for diagnosis; once the cause is identified, return clients to the managed group endpoint.

## 4. Clearing a Stale 404 from Negative Cache

Only invalidate after confirming the artifact is readable from upstream at the exact path. Invalidating cache does not publish artifacts and does not fix permission errors, wrong URLs, or unpropagated upstreams.

### 4.1. Invalidate Cache in the Nexus UI

For users with repository administration privileges:

1. Open **Settings → Repositories**.
2. Select the proxy repository holding the negative cache entry.
3. Use the **Invalidate Cache** action under Repository Actions.
4. Wait for the operation to complete; then re-request the exact artifact URL through the proxy.
5. Verify response status, content, and checksum before rerunning the pipeline.

Per Sonatype documentation, Invalidate Cache clears not-found cache entries and expires cached component age/metadata age values so current metadata is re-requested from the remote on the next access. It does not delete downloaded components from the blob store and does not immediately re-download all artifacts.

If requests go through a group repository, determine which cache holds the stale data. Invalidating on a group affects group members and clears aggregated caches such as Maven metadata. That has a broader blast radius than invalidating a single proxy member. Prefer operating on the specific proxy member when only one remote path is negatively cached; invalidate the group when group cache has also been confirmed as a contributor.

### 4.2. Invalidate Cache via REST API

The Nexus Repository REST API provides an invalidate-cache endpoint for proxy or group repositories:

```http
POST /service/rest/v1/repositories/{repositoryName}/invalidate-cache
```

For example, for a proxy repository named `maven-central-proxy`, the API URL is:

```text
https://nexus.example.net/service/rest/v1/repositories/maven-central-proxy/invalidate-cache
```

Call the API with an identity holding appropriate administrative permissions. This step can be integrated into a publish pipeline if your organization permits pipelines to call admin APIs and scopes permissions under least privilege. Never embed tokens directly in config files or print auth headers in CI logs. If the API returns an error, check permissions, repository name, Nexus version, and the matching API reference before retrying.

### 4.3. Verify After Invalidation

After invalidation:

- Resend the request to the exact proxy URL and confirm Nexus queried upstream.
- Verify a 200 response and that contents match the intended artifact/version.
- For Maven, check both POM and binary; if version listings have not updated, inspect metadata separately.
- For npm, check package metadata and tarball; test installing from the group registry used by pipelines.
- For Docker, check manifest/tag and each pulled layer; do not rely solely on `docker inspect` succeeding on a machine with a cached local image.
- Rerun the exact build/deploy job and record timestamp, URL, response code, and checksum.

If the first request after invalidation still returns 404, do not repeatedly spam invalidation. Check whether a new request reached upstream. If it did, inspect the upstream response and path; if it did not, verify you invalidated the right repository and group members. Invalidation may simply expire cached entries; the next request is what triggers the actual fetch from upstream.

## 5. Tuning TTLs to Reduce Recurrence

TTLs should reflect upstream publishing cadence and stability. The default 1440 minutes suits proxies of public repositories where a previously 404 artifact rarely appears shortly afterward. For internal upstreams where pipelines frequently publish new versions, 24 hours can be far too long.

| Upstream Characteristics | Configuration Considerations |
|---|---|
| Public registry, dependencies rarely change, frequent lookups for non-existent packages | Keep negative cache to limit repeated requests; monitor 404 rates and rate limits |
| Internal Nexus, new versions published frequently | Lower Not Found Cache TTL on the proxy serving internal repos; pair with post-publish invalidation when immediate availability is needed |
| Test repository with continuous publish/delete churn | Shorter TTLs help surface changes faster; monitor outbound traffic and latency |
| Slow upstream or strict rate limits | Avoid disabling negative cache entirely; fix pipeline ordering and apply targeted invalidation |

Disabling Not Found Cache Enabled forces Nexus to check upstream on every cache-miss request. This can fit certain high-publish internal repositories whose upstream handles the load, but it increases outbound traffic, latency, and rate-limit exposure. Never disable negative cache wholesale across all proxies just to solve one artifact issue.

Lowering Not Found Cache TTL only shortens how long not-found outcomes are kept. It does not guarantee instant visibility if upstream has not propagated, metadata has not updated, or a group repository holds stale metadata. Adjust one proxy at a time with clear justification, log before/after values, and monitor upstream request counts afterward.

## 6. Format-Specific Scenarios

### 6.1. Maven

For Maven, separate requests to a specific POM/JAR from requests to `maven-metadata.xml`. A component may be published while the metadata version list does not yet reflect the new version. For SNAPSHOTs, metadata also maps logical SNAPSHOT versions to timestamp/build-number filenames. If the direct artifact file downloads via proxy yet Maven still does not pick up the new version, inspect metadata age and group repository cache.

Checkpoints:

- Verify exact groupId, artifactId, version, packaging/classifier, and release/snapshot repository.
- Check POM and JAR separately; do not assume a component is complete just because one returns 200.
- Check `maven-metadata.xml` on both the proxy member and group URL.
- Use Maven's `-U` flag in appropriate verification runs to instruct Maven to recheck metadata/dependencies per Maven behavior; this flag does not clear Nexus-side negative cache.
- If the direct proxy sees fresh metadata while the group does not, invalidate the group cache after assessing impact.

For Nexus Repository 3.90.x–3.92.x, Sonatype published a bug affecting certain Maven group repositories with proxy repositories as direct members: the group could serve cached merged `maven-metadata.xml` without rechecking proxy members as expected. The issue is documented as fixed in 3.93.0. When encountering these symptoms on an affected version, review release notes and upgrade plans; setting proxy metadata age to 0 does not necessarily fix group metadata caching.

### 6.2. npm

For npm, determine whether the failure occurs when fetching package metadata (packument) or the tarball. Use `npm --loglevel verbose` to see the exact URLs npm calls and response codes. Check package scope, registry URL in `.npmrc`, proxy repository, and group repository. You can probe metadata/tarball URLs directly through Nexus to separate client issues from repository issues.

If upstream is an internal registry where a package was just published, verify both metadata and tarball are available before invalidating cache. Sonatype notes not to change the Remote Storage URL of an npm proxy repository after creation; changing the remote URL can cause 404s when Nexus tries to retrieve previously cached data. If you need to change the upstream URL, create a new proxy repository, test on the new endpoint, and migrate groups/clients through a controlled change process.

Sonatype also documented an npm metadata caching bug in some 3.90.x releases, with stale package metadata fixed in 3.92.0. If the proxy returns different data than upstream after invalidation, check release notes for your exact version instead of continually lowering TTLs.

### 6.3. Docker Registry

For Docker, check request URLs per the Registry HTTP API: image/tag or digest manifests, and blobs by layer digest. Verify hostname/port mapping, image path, tag, and the Docker index configured on the proxy. If the manifest exists upstream yet Nexus returns 404, check proxy path, negative cache, and registry read permissions. If the manifest returns 200 while a layer returns 404, investigate that specific blob digest and upstream sync state.

The Docker daemon may already have the image cached locally, so `docker images` does not prove Nexus can serve the artifact. Perform a pull on a clean agent or test actual requests against the Nexus endpoint. Avoid wiping all Docker cache on shared runners without assessing the impact on other workloads.

## 7. Other Causes That Mimic Negative Cache

An HTTP 404 from a proxy is not enough to conclude negative cache. Check these causes before altering configuration:

1. **Wrong coordinates or path:** casing differences, version, classifier, tag, digest, scope, or base path.
2. **Published to a different repository:** pipeline published to hosted repository A, while the proxy points to repository/group B that does not contain A.
3. **Upstream not yet synced:** CDN, mirror, registry index, or internal replication has not updated on the endpoint Nexus queries.
4. **Credentials or access permissions:** expired token, missing read permission, or remote hides unauthorized resources with a 404 response.
5. **Routing rule or content selector:** path is blocked or not permitted to be served through that repository.
6. **Wrong remote URL configuration:** base URL, context path, or repository format does not match upstream.
7. **Group repository:** missing proxy member, member order, metadata merge, or group cache produces different results than direct proxy access.
8. **Intermediary caches:** reverse proxies, CDNs, or clients may retain stale responses/metadata outside Nexus.
9. **Version-specific bugs:** certain releases have format-specific metadata cache or invalidation bugs; check release notes for the running version.

Identify the first layer producing 404. If Nexus does not send a request upstream and has a not-found cache entry, negative cache is a strong hypothesis. If Nexus sends the request and upstream returns 404, the cause lies in remote path, permissions, or upstream state. If the proxy member returns 200 while the group returns 404 or stale metadata, investigate the group and permissions. This layered isolation helps pick the right remediation.

## 8. Preventing Errors in Publish and Build Pipelines

Failures often stem from race conditions: pipeline A publishes an artifact, and pipeline B immediately requests it through the proxy before upstream finishes updating. If the first request arrives too early and gets 404, negative cache can retain the error longer than upstream propagation takes.

A reliable release flow should include these steps:

1. Publish the artifact to the authoritative hosted or upstream repository.
2. Confirm publish succeeded and check the exact artifact URL directly upstream.
3. If downstream builds need it immediately via proxy, call a scoped cache invalidation on the relevant proxy repository (and group if group cache also needs refreshing).
4. Send a verification request through the Nexus endpoint clients will use; confirm 200 and expected checksum.
5. Only after verification passes, trigger downstream build or deploy pipelines.

Do not rely on tight retry loops as a primary solution. While negative cache remains valid, dozens of retries receive the same 404 without generating a new upstream request. Use backoff retries for transient errors, paired with upstream verification and controlled invalidation when stale negative cache is confirmed.

For pipelines calling the invalidate-cache REST API automatically, scope token permissions to the required repositories, store secrets in a secret manager/CI credential store, never log auth headers, and record audit events for traceability. Include guard conditions to avoid repeatedly invalidating when upstream is genuinely failing or publishing has not finished.

## 9. Quick-Response Runbook

When receiving a report that "the artifact is upstream but Nexus still returns 404," the on-call operator can follow this sequence:

| Step | Action | Exit Criteria |
|---|---|---|
| 1 | Gather format, repository/group, coordinates, URL, method, timestamp, and publish job | Have a specific request path to reproduce |
| 2 | GET the exact upstream URL from a network path equivalent to Nexus | Upstream returns 200 with expected content; if not, fix upstream publish/replication/permissions |
| 3 | GET the same artifact via proxy member and group URL | Identify which layer returns 404 or stale metadata |
| 4 | Inspect Not Found Cache, TTL, remote URL, credentials, routing, and logs | Confirm the exact proxy repository holding the cache |
| 5 | Invalidate cache on the proxy member; only invalidate group if group cache is involved | Operation completes and the next request is sent upstream |
| 6 | Verify 200 response, checksum, metadata, and download via the client endpoint | Artifact is readable via Nexus and sample pipeline passes |
| 7 | Document root cause, impact duration, and adjust TTL/pipeline if needed | Preventive actions and monitoring metrics in place |

During handling, preserve minimal evidence including sanitized URL, status code, timestamp, repository name, before/after TTL configuration, relevant logs, and checksums. Never store tokens, passwords, or Authorization headers in tickets or build logs.

## 10. Post-Fix Testing and Monitoring

Run tests in staging before modifying TTLs or publish workflows in production:

1. Create a proxy repository pointing to a controllable test upstream.
2. Request a non-existent path so upstream returns 404; confirm Nexus returns 404.
3. Publish an artifact to that exact upstream path and verify upstream directly returns 200.
4. Re-request via proxy before TTL expires; observe whether Nexus continues returning negative cache.
5. Invalidate cache on the proxy, re-request, and confirm the artifact downloads.
6. Repeat with a group repository to observe group cache behavior.
7. Test a shorter TTL and monitor outbound requests to evaluate the trade-off between freshness and upstream load.

Metrics to monitor:

- 404 counts and rates from proxy repositories by format and repository name.
- Outbound request counts to upstream, 2xx/4xx/5xx rates, and latency.
- Time from successful publish to artifact availability via Nexus group.
- Cache invalidation counts, invoking user/pipeline, and post-invalidation outcomes.
- Pipeline failure rates caused by artifact/version not found.
- Alerts for upstream rate limits, authentication failures, and replication delays.

A valuable operational signal is "upstream returned 200 while proxy continued returning 404." Record the first timestamp upstream returned 200 and the timestamp the proxy returned 200 after invalidation or TTL expiry; that delta reflects the actual impact on build and release pipelines.

## 11. Principles to Remember

- Negative cache stores not-found responses to reduce repeated upstream requests; it can cause newly published artifacts to continue returning 404 within the TTL.
- Not Found Cache TTL is measured in minutes; current Sonatype docs specify a default of 1440 minutes (24 hours).
- Verify the exact artifact path and confirm upstream returns 200 before invalidating cache.
- Invalidate Cache clears not-found cache and expires cache age/metadata age; the subsequent request fetches data from remote.
- Invalidating a proxy member versus invalidating a group has different blast radii.
- Metadata age, component age, group cache, and client cache are separate mechanisms; target the right layer.
- Lowering TTLs or disabling negative cache increases upstream requests; adjust selectively and measure load.
- Align pipeline sequence: publish → verify upstream → invalidate when needed → verify via Nexus → downstream build.
- If the error persists after handling cache, check permissions, routing, remote URL, CDN, group repositories, and release notes for your Nexus version.

## References

- [Sonatype - Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Not Found Cache Enabled, Not Found Cache TTL, Maximum Component Age, and Maximum Metadata Age.
- [Sonatype - Repository Actions](https://help.sonatype.com/en/repository-actions.html): Invalidate Cache action, effects on not-found cache and group members.
- [Sonatype - Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): REST API `POST /service/rest/v1/repositories/{repositoryName}/invalidate-cache`.
- [Sonatype - Repository Types](https://help.sonatype.com/en/repository-types.html): how proxy repositories cache content from remote repositories.
- [Sonatype - Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): Maven proxy configuration and version policy.
- [Sonatype - Configuring npm](https://help.sonatype.com/en/configuring-npm.html): registry endpoints, package metadata, and warnings on changing npm proxy remote URLs.
- [Sonatype - Proxy Repository for Docker](https://help.sonatype.com/en/proxy-repository-for-docker.html): Docker proxy configuration, registry path, and index.
- [Sonatype - Nexus Repository 3.90.0–3.90.7 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-90-0-release-notes.html): stale npm metadata issue in certain versions and upgrade guidance.
- [Sonatype - Nexus Repository 3.91.0–3.91.3 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-91-0-release-notes.html): version-specific compatibility and metadata cache issues.
