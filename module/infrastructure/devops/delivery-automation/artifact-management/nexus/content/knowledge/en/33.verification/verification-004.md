# Verifying Proxy Behavior on Cold Cache, Warm Cache, and Upstream Outage

## Objectives

A proxy repository in Sonatype Nexus Repository receives client requests, fetches components from an upstream repository when needed, and caches downloaded content to serve subsequent requests. A proxy only works properly when it handles the initial download, repeated reads of cached data, and temporary upstream unavailability.

After this lesson, operators can:

- Design a controlled cold-cache test and confirm Nexus fetches artifacts from upstream.
- Confirm cached artifacts continue to be served when upstream loses connectivity while the data remains within its cache lifetime.
- Distinguish errors caused by cache misses, upstream outages, access permissions, metadata, and negative caching.
- Collect sufficient evidence to conclude a proxy operates properly and restore the environment after testing.

## Verification model

In normal operation, clients only access the Nexus proxy repository URL. Nexus is the component that connects to upstream. Therefore, when testing an upstream outage, block connectivity from the Nexus server to upstream; blocking connectivity from the client to Nexus measures client network failure rather than cache-serving capability.

```mermaid
flowchart LR
    C[Client / curl / Maven] -->|GET artifact| N[Nexus proxy repository]
    N -->|Cache hit| B[(Cached blobs and metadata)]
    N -->|Cache miss or refresh needed| U[Upstream repository]
    U -->|Artifact / metadata| N
    N -->|Content stored successfully| B
    N -->|Response| C
```

Three core states must be separated:

| State | Cache in Nexus | Upstream | What to confirm |
|---|---|---|---|
| Cold cache | Test artifact not yet cached | Reachable | Nexus downloads the artifact from upstream and caches it |
| Warm cache | Exact artifact already cached | Reachable or temporarily disconnected | Nexus returns cached content while valid under cache policy |
| Cache miss during upstream outage | Test artifact not yet cached | Unreachable | Nexus reports an error fetching new content; does not fabricate artifacts or return wrong data |

Proxy repository caching lives on the Nexus side. Local caches in Maven, Gradle, Docker, or browsers are a separate layer. If a client pulls an artifact from its own local cache, the request may never reach Nexus and results will not reflect proxy state. Using `curl` directly against the repository URL simplifies testing; if using Maven, use a fresh local repository for each run.

## Cache types affecting results

**Component content cache** stores component payloads downloaded from upstream, such as POM files, JARs, or checksums. This is the primary data verified in artifact tests.

**Metadata cache** stores version descriptors or version lists. For Maven, `maven-metadata.xml` may be refreshed under a separate metadata policy. Thus, having a JAR cached does not guarantee every metadata request succeeds when upstream is down. Content tests should call the direct path of a specific version; metadata tests should be recorded as separate test cases.

**Negative cache** remembers not-found results from upstream, typically 404 responses. If an artifact was recently published but Nexus still holds a prior not-found entry, requests may continue receiving 404 until the negative cache expires or is invalidated via repository administration. Never use a path that previously returned 404 to represent an upstream outage test.

Settings to record before testing:

- Remote Storage URL and access status of the proxy repository.
- Maximum Component Age: how long Nexus considers a cached component fresh before rechecking upstream.
- Metadata Max Age: the age limit applied to repository metadata.
- Negative Cache Enabled and not-found retention duration, if enabled.
- Connection options such as timeout, retry, and automatic remote blocking on upstream errors, if provided by your Nexus version.

Policies and UI labels may vary by Nexus Repository version and repository format. Record the actual values of the repository under test. Do not assume Nexus always serves stale data after cache expiration; behavior when cache expires during an upstream outage must be verified against the active configuration.

## Preparing the test environment

Run tests in a test environment or against a dedicated proxy repository. Do not wipe blob stores or clear shared production caches just to create a cold-cache state.

Prepare the following conditions:

1. A proxy repository configured with the right Remote Storage URL and upstream read access.
2. An artifact known with certainty to exist upstream, using a fixed version and direct path. Examples below use a Maven POM:

   `org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom`

3. A second artifact also known to exist upstream that has never been requested through the proxy. This second artifact is used for the cache-miss-during-upstream-outage case.
4. Visibility into Nexus logs and, if possible, upstream access logs or firewall logs to verify actual connections.
5. Control over the network path from Nexus to upstream for the duration of the test. Apply connection blocking only in authorized environments with a clear rollback procedure.

Record the URL, repository name, artifact coordinates, test timestamp, and cache policy values. Confirm the test artifact does not exist in any client tool's local cache. With `curl`, do not route through another CDN or mirror proxy URL; the URL must point directly to the proxy repository under verification.

### Sending requests directly to Nexus

Replace the hostname and repository name with your environment's values. The sample commands issue a GET and save the response to a file for checksum verification. If the repository requires authentication, supply credentials via environment variables or an appropriate secret mechanism; do not place real passwords in documentation, shared scripts, or command history.

```bash
NEXUS_REPO_URL="https://nexus.example.com/repository/maven-central"
ARTIFACT_PATH="org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom"
ARTIFACT_URL="${NEXUS_REPO_URL}/${ARTIFACT_PATH}"

curl -sS -D response-headers.txt \
  -o artifact.pom \
  -w 'HTTP %{http_code}\n' \
  "$ARTIFACT_URL"

sha256sum artifact.pom
```

Check the HTTP status code before computing checksums on the downloaded file. If the response is an error page or error payload, the file is not a valid artifact. On Windows PowerShell, you can use `Get-FileHash artifact.pom -Algorithm SHA256` to compute SHA-256.

## Case 1: Cold cache, upstream available

This case proves Nexus can fetch an uncached artifact from upstream and store it for subsequent requests.

**Setting up cold-cache state:**

- Choose an artifact that exists upstream but has never been downloaded through the proxy under test.
- If request history cannot be confirmed, create a new test proxy repository or pick a fixed version never previously accessed through that proxy.
- Do not delete files in Maven's local repository and conclude the Nexus cache is empty. Those two caches are independent.
- Confirm Nexus can reach upstream from the Nexus host itself. Check DNS, TLS certificates, firewalls, and remote credentials if required.

**Execution:**

1. Send a GET request to the exact artifact path via the proxy repository URL.
2. Record the HTTP status code, response time, response headers, and SHA-256 of the downloaded file.
3. Confirm the component appears in repository contents via Browse or the appropriate API for your Nexus version.
4. If upstream logs are accessible, verify the artifact request reached upstream.
5. Send another GET to the same URL and recompute SHA-256.

**Expected result:** The first request succeeds, typically returning HTTP 200; the downloaded content is a valid artifact and gets cached. The repeated request also returns valid content with the same SHA-256 as the first run. Upstream logs confirm the initial download traversed the remote. Do not rely solely on response time to conclude a cache hit, as network latency and upstream state can vary.

If the first attempt returns 404, verify coordinates and path directly upstream, then check negative cache. If it returns 401 or 403, check client read permissions and credentials Nexus uses to access the remote. On TLS, DNS, or timeout errors, inspect connectivity from the Nexus server; the client being able to reach Nexus does not prove Nexus can reach upstream.

## Case 2: Warm cache, upstream still available

This case establishes a baseline for a cached artifact and rules out cases where the initial artifact failed to persist.

**Execution:**

1. Use the same artifact successfully downloaded in Case 1.
2. Send another GET through the same proxy repository URL.
3. Save response headers, HTTP status code, response time, and SHA-256.
4. Compare the checksum with Case 1; inspect Nexus logs and upstream logs if available.

**Expected result:** Nexus returns valid content with an unchanged checksum. While the component remains within its cache lifetime, requests can be served from stored data without re-downloading content from upstream. If logs show Nexus still contacting upstream, check Maximum Component Age, accompanying metadata requests, and the exact request type before concluding caching is broken.

Do not treat a faster response as sole evidence of a cache hit. Stronger evidence is the artifact appearing in the repository, matching checksums, and upstream logs showing no new content download during the test window.

## Case 3: Warm cache, upstream disconnected

This is the critical test confirming the proxy can continue serving cached artifacts when the remote is temporarily unavailable.

**Setup:**

- Select the artifact downloaded in Case 1 and confirm it is present in the Nexus cache.
- Ensure the artifact's cache lifetime has not expired. Record Maximum Component Age and the time of the successful download.
- Temporarily block connectivity from the Nexus server to upstream using a firewall or approved isolation mechanism in the test environment. Keep the path from client to Nexus intact.
- If the proxy has automatic remote blocking after connection errors, record that status and configured recovery behavior.

**Execution:**

1. Confirm the client can still reach the Nexus proxy repository URL.
2. Confirm Nexus cannot reach upstream via an independent connectivity check or connection error logs. Do not infer upstream disconnection solely from a client response.
3. Send a GET for the exact cached artifact.
4. Record the HTTP status code, response headers, and SHA-256.
5. Compare the checksum with the result obtained before blocking upstream.

**Expected result:** If the artifact was fully cached and remains valid under cache policy, Nexus returns the content successfully with an unchanged checksum despite upstream being unreachable. This proves the proxy is serving stored content. Results may differ if the cache expired, the request triggers metadata requiring refresh, the artifact was partially cached, or repository policy requires remote validation. Do not conclude Nexus supports stale-if-error in all scenarios from a single test.

If the request fails, check in order:

1. Whether the path matches the exact artifact downloaded in Case 1.
2. Whether the artifact and required accompanying files were actually cached.
3. Whether Maximum Component Age and Metadata Max Age have expired.
4. Whether the client is requesting metadata, checksums, or a different version from the cached artifact.
5. Whether the proxy is in a blocked state or hitting persistent connection errors under automatic remote blocking.
6. Whether Nexus logs indicate the failure came from upstream, permissions, or repository policy.

Once this case finishes, restore connectivity from Nexus to upstream immediately and confirm remote status returns to normal.

## Case 4: Cache miss, upstream disconnected

This case confirms Nexus cannot supply a new artifact when neither the cache nor upstream has the data available.

**Setup:**

- Select the second artifact verified to exist upstream.
- Confirm the artifact has never been downloaded through the proxy under test. Avoid paths that previously returned 404 since negative caching can skew results.
- Keep client-to-Nexus connectivity intact, then block Nexus-to-upstream connectivity as in Case 3.

**Execution:**

1. Send a GET to the second artifact's path through the proxy.
2. Record the HTTP status code, response payload, and wait duration.
3. Check Nexus logs for DNS, timeout, TLS, connection refused, or remote-blocked errors.
4. Check upstream or firewall logs to verify the request could not complete.

**Expected result:** The request does not return a valid artifact because Nexus lacks the content in cache and cannot fetch it from upstream. The exact error code depends on version, protocol, error type, and originating layer; it may be a 5xx response or a client connection/timeout error. Do not treat a single HTTP code as a mandatory criterion across all environments.

If 404 is returned, first verify the artifact truly exists upstream and the path is exact. A 404 may indicate the artifact does not exist or negative cache holds an old entry; it does not by itself prove an upstream outage. If 401 or 403 is returned, check permissions and credentials. If 5xx is returned, use logs to verify whether the error came from an unreachable remote or another component.

## Case 5: Upstream recovery and re-verification

After completing the failure cases, restore firewall rules or network routes to their original configuration. Confirm Nexus can reach upstream, the proxy repository is no longer unexpectedly blocked, and credentials/TLS settings remain valid.

Re-request the artifact used in Case 4. The expected result is that Nexus fetches the artifact from upstream, returns valid content, and caches it. Send one more GET to confirm content continues to be served. Compare SHA-256 across downloads and record the recovery timestamp.

If the remote remains blocked after network recovery, perform an unblock operation or inspect remote status according to the administration guide for your Nexus version. Only unblock after confirming the underlying connectivity issue is resolved; avoid repeatedly unblocking while upstream is still failing.

## Result matrix and error interpretation

| Test case | Cache state | Upstream state | Expected result | Primary evidence |
|---|---|---|---|---|
| 1. Initial download | Empty | Available | Download succeeds, content cached | HTTP success, checksum, component in repo, upstream log |
| 2. Repeat read | Warm | Available | Download succeeds, checksum unchanged | Checksum and request/remote logs |
| 3. Cache read during remote outage | Warm and valid | Disconnected | Download succeeds from cache | Checksum unchanged, logs confirming remote failure |
| 4. New download during remote outage | Empty | Disconnected | Artifact cannot be retrieved | Error response and remote connection logs |
| 5. Post-recovery | Initially empty for test artifact | Available again | Download succeeds and caches content | HTTP success, checksum, upstream log |

Common symptoms:

| Symptom | Causes to check |
|---|---|
| 404 | Wrong coordinates/path, nonexistent artifact, or negative cache holding an old entry |
| 401 / 403 | Client read permissions, upstream access rights, or remote credentials |
| 5xx / timeout | Upstream unavailable, DNS, TLS, firewall, timeout, or auto-blocked remote; check logs to pinpoint the failing layer |
| Stale artifact or checksum mismatch | Content changed at the same coordinates, unrefreshed metadata, or client reading from another source; check checksums and repo policy |
| Cached artifact still fails when remote disconnects | Expired cache, incomplete cache, metadata requiring refresh, or request path differs from cached path |
| New artifact keeps returning 404 after upstream recovers | Check negative cache and not-found retention duration |

## Acceptance criteria

Mark verification as passed when sufficient evidence supports all of the following:

- Cold-cache case: an artifact existing upstream downloads successfully through Nexus and can be read back.
- Warm-cache case: repeated reads match the initial download's checksum.
- Upstream-outage case: valid cached artifacts continue to be served with unchanged checksums.
- Cache-miss-during-outage case: Nexus does not return uncached artifact content; logs show why the remote was unreachable.
- Recovery case: Nexus successfully downloads a new artifact once upstream is back online.
- Results clearly distinguish 404/negative cache, authentication errors, TLS/DNS failures, and timeouts.
- Network routes, remote status, and all temporary settings have been restored.

Store minimal evidence including proxy repository name, Remote Storage URL (with sensitive info redacted), cache policy, artifact path, per-case timestamps, HTTP status codes, SHA-256 hashes, relevant logs, and pass/fail conclusion. Never store tokens, passwords, or credentials in screenshots, attached logs, or reports.

## Example result log

| Field | Illustrative value |
|---|---|
| Proxy repository | `maven-central-proxy-test` |
| Artifact | `org.apache.commons:commons-lang3:3.14.0` |
| Remote | `https://repo1.maven.org/maven2/` |
| Cache policy | Record actual Maximum Component Age and Metadata Max Age values |
| Case 1 | HTTP 200; SHA-256 = `A`; component appears in repository |
| Case 3 | Upstream blocked; HTTP 200; SHA-256 remains `A` |
| Case 4 | Different uncached artifact; request failed; logs recorded remote timeout |
| Case 5 | Upstream restored; request succeeded and artifact cached |
| Conclusion | Pass when actual results satisfy all acceptance criteria above |

The `A` placeholder and HTTP results in the table only illustrate how to record findings, not actual run output. Operational reports must substitute data captured from the tested environment.
