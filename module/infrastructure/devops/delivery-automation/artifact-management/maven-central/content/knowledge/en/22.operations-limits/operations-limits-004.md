# Handling Rate Limits and 429 Errors with a Controlled Retry Policy

## 1. Why does Maven Central return 429?

HTTP `429 Too Many Requests` indicates that the server is rate-limiting requests. For Maven Central, a major cause is excessive artifact download volume within a period or an aggregate consumption pattern. Traffic does not necessarily originate from a single build machine: multiple developers, CI runners, scanners, container builds, repository proxies, or users sharing a NAT/VPN can all generate requests exiting from the same infrastructure.

A pipeline encountering 429 does not mean that pipeline alone is the source of load. Another job might be re-downloading the same dependencies, a security scanner might be bypassing cache, a container build might be using a clean environment on every run, or a repository manager might not be configured to serve cached artifacts. Therefore, handling 429 requires two layers:

1. **Request control:** read responses, respect `Retry-After`, cap retry attempts, and avoid sending synchronized bursts of requests.
2. **Root-cause reduction:** cache dependencies, consolidate traffic through a repository manager, locate cache-bypassing clients, and limit concurrent downloads.

Within the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson helps design controlled retry policies when downloading and distributing JVM libraries. The content distinguishes consumption 429s, Publisher API responses, and monthly publishing limits; these are separate mechanisms and should not be handled with a single generic retry loop.

After this lesson, you will be able to:

- Explain the meaning of HTTP 429 and the role of `Retry-After`.
- Distinguish transient errors from prolonged consumption limits or configuration mistakes.
- Design exponential backoff, jitter, retry budgets, and circuit breakers.
- Identify which requests can be safely retried and which require checking state first.
- Reduce Maven/Gradle traffic using repository managers, caches, and concurrency limits.
- Investigate aggregate traffic across NATs, VPNs, CI, and dependency scanning tools.
- Distinguish artifact download rate limits from publishing limits in Central Usage Center.
- Collect the required data when contacting Sonatype Support.

## 2. Distinguishing types of limits

Not every error or limit has the same cause. Before retrying, identify where the request is going and what operation it is performing.

| Scenario | Example endpoint/activity | Meaning | Handling |
| --- | --- | --- | --- |
| Maven Central consumption 429 | Downloading POM/JAR from `repo.maven.apache.org` or `repo1.maven.org` | Aggregate download traffic exceeded consumption threshold | Reduce requests, inspect egress/cache, respect block duration |
| Publisher API 429 | Upload, status, or publish via `central.sonatype.com` | API returned a rate limit or transient condition | Read response/headers; for state-changing POSTs, check deployment before resending |
| Publishing usage limit | Central Usage Center reports exceeding file count, release size, or release count | Monthly publishing quota at organization/namespace level | Monitor Usage Center, optimize file count/size/frequency, or contact Sonatype |
| HTTP 401/403 | Downloading artifacts or calling Publisher API | Authentication, authorization, policy, or access block | Check credentials/permissions and message; do not retry continuously |
| HTTP 404 | Downloading non-existent GAV/path | Incorrect coordinates or path, artifact not yet present | Check GAV, version, classifier, and release state |
| HTTP 5xx | Server/proxy error | May be a transient infrastructure failure | Bounded retry for safe requests, following `Retry-After` if present |

### 2.1. 429 when downloading artifacts from Maven Central

Sonatype currently describes Maven Central consumption limits based on aggregate traffic observed by its infrastructure from an organization, network, provider, platform, toolchain, or shared egress. A request from CI can be affected by traffic from other jobs sharing the same Internet exit path.

Initial blocks can be short, but if excessive consumption patterns persist, block durations can increase; Sonatype documentation notes up to 30 days for recurring or prolonged cases. This is not a fixed request quota that can be inferred from a single failure. Sonatype also notes that retrying more often usually makes the issue worse.

### 2.2. 429 from Publisher API

Publisher API provides dedicated operations such as bundle upload, status polling, deployment listing, and deployment publishing. Public Publisher API documentation describes endpoints and usage, but does not publish a fixed requests-per-minute quota for the entire Publisher API. Do not take a limit number from another Sonatype service and apply it to Publisher API.

If Publisher API returns 429, read the response body and headers, and record the endpoint, timestamp, and related deployment. If `Retry-After` is present, obey that value. For upload or publish operations, do not resend blindly while the previous outcome is unclear; check deployment status first.

### 2.3. Publishing limits are not consumption rate limits

Central Usage Center tracks **publishing** activity monthly at the organization level and may span multiple namespaces. Key metrics are:

- `File Count`: number of published files, including JARs, POMs, sources, Javadoc, and other artifacts.
- `Release Size`: total size of published files.
- `Release Count`: number of release publications.

Active thresholds can change and are shown in Usage Center. Exceeding a threshold can initiate a grace period before enforcement; if usage still exceeds the threshold past that period, new releases increasing that metric may be rejected. This is a monthly publishing policy, distinct from 429s caused by downloading artifacts.

## 3. HTTP 429 and the Retry-After header

RFC 6585 defines `429 Too Many Requests` as the response when a client sends too many requests within a given period. The response may include `Retry-After` to indicate how long the client should wait before trying again. This header is optional; clients must not assume it is always present.

`Retry-After` has two formats:

| Format | Example | Interpretation |
| --- | --- | --- |
| Seconds | `Retry-After: 120` | Wait at least 120 seconds |
| HTTP date | `Retry-After: Mon, 30 Nov 2026 10:15:00 GMT` | Wait until the specified UTC timestamp |

RFC 9110 defines `Retry-After` syntax as an HTTP-date or a non-negative integer number of seconds. Upon receiving the header:

1. Parse the exact value from the response; do not guess the reset time.
2. If it is seconds, convert it to a wait duration.
3. If it is an HTTP date, compute the duration from the current time; if the timestamp is already in the past, treat the remaining delay as 0.
4. Do not send a request earlier than the time requested by the server.
5. If the wait duration exceeds the job's deadline, enqueue the work or exit gracefully instead of ignoring the header.

RFC 6585 also specifies that 429 responses must not be cached. A repository manager may cache successfully downloaded artifacts; it must never turn a 429 error response into a cached success or store it as a long-lived result.

## 4. Designing a controlled retry policy

Retries are only useful when a request is likely to succeed after waiting and resending does not cause side effects. A policy should include all of the following bounds:

- **Retry-After:** prioritize the server-specified wait time.
- **Exponential backoff:** increase the wait duration across attempts.
- **Jitter:** add randomness so multiple clients do not wake up simultaneously.
- **Maximum attempts:** cap the number of attempts.
- **Maximum elapsed time:** cap total time spent retrying.
- **Concurrency limit:** cap simultaneous requests to the same host.
- **Circuit breaker:** temporarily stop sending requests when rate-limit errors occur repeatedly.
- **Retry budget:** allocate a finite fraction of requests to retries, preventing retries from consuming all traffic.

### 4.1. Exponential backoff

A basic formula:

```text
backoff(attempt) = min(maxDelay, baseDelay * 2^attempt)
```

Illustrative example with `baseDelay = 1 second`, `maxDelay = 30 seconds`:

| Retry attempt | Max backoff before jitter |
| --- | --- |
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| 5 | 16 seconds |
| 6 onward | 30 seconds |

These numbers are only examples to illustrate the algorithm for a service experiencing transient errors. They are not quotas or block durations published by Sonatype. For a Maven Central consumption block, do not run a continuous retry loop based on this table; reduce load and investigate the consumption pattern.

### 4.2. Jitter to avoid synchronized retries

If 100 CI runners all receive 429 and all wait exactly 30 seconds, they may retry almost simultaneously. This phenomenon creates a retry storm.

With full jitter, pick a random wait time between 0 and the current backoff:

```text
delay = random(0, min(maxDelay, baseDelay * 2^attempt))
```

If the response contains `Retry-After`, the server-specified duration is the minimum wait. A small amount of jitter can be added after that threshold to spread out clients, but the wait time must never be reduced below `Retry-After`.

### 4.3. Retry budget and deadline

A request must not retry indefinitely. An internal application API policy might specify, for example:

- Maximum 4 retries after the initial request.
- Maximum total retry time of 2 minutes.
- Only retry errors classified as transient.
- If `Retry-After` exceeds the deadline, record a deferred state and reschedule later.
- Do not let the HTTP client, build tool, wrapper script, and CI job layers each retry independently without sharing a retry budget.

This is an application policy example, not a Maven Central guarantee. If multiple layers each independently retry 4 times, one original request can multiply into dozens of requests. Designate one layer responsible for retries or configure layers to coordinate.

### 4.4. Pseudocode for a bounded client

```text
attempt = 0
deadline = now + retry_budget

while request_not_completed:
    response = send_request()

    if response.success:
        return response

    if response.status == 429:
        if response.retry_after exists:
            delay = parse_retry_after(response.retry_after)
        else:
            delay = full_jitter(exponential_backoff(attempt))

        if now + delay > deadline:
            enqueue_for_later()
            stop

        wait(delay)
        attempt += 1
        if attempt > max_attempts:
            enqueue_for_later()
            stop
        continue

    if response.status in [502, 503, 504] and request_is_retry_safe:
        wait(full_jitter(exponential_backoff(attempt)))
        attempt += 1
        continue

    fail_without_retry()
```

The pseudocode above illustrates general structure. When applied to Maven Central, an extra rule is needed: if 429 indicates an active consumption block, halt the download batch and switch to investigating traffic/caching rather than continuing short-interval retries.

## 5. Deciding which requests may be retried

The HTTP method is one signal, but operation semantics must also be considered. GET is generally safe to resend; POST must generally not be automatically retried without knowing whether the prior request was already processed.

| Request | Nature | Handling when outcome is unclear |
| --- | --- | --- |
| GET download POM/JAR | Read data, repeatable | Respect 429/Retry-After; for prolonged Maven Central blocks, stop downloads and reduce traffic |
| GET list deployments | Read data | Bounded retry after waiting |
| POST query deployment status | API uses POST, but semantics are read-only status | May resend with the same deployment ID after waiting |
| POST upload bundle | Creates a new deployment | Do not re-upload blindly; check recently created deployments first |
| POST publish deployment | Transitions deployment to publish | Query status before resending |
| DELETE drop deployment | Deletes deployment | Verify state and intent before repeating |

### 5.1. Bundle upload and unclear outcomes

Publisher API uploads bundles via `POST /api/v1/publisher/upload`. Upon a successful upload, the API returns `deploymentId`. If the client loses connectivity after sending the body but before receiving the response, the server may have received the bundle while the client lacks the ID.

Handling procedure:

1. Do not automatically resend the same bundle multiple times.
2. Record the deployment name, submission timestamp, tag/version, and workflow run.
3. Query the deployments list via the API or inspect the Deployments tab in the Portal.
4. Match the newly created deployment by name, timestamp, and PURL/component.
5. If a matching deployment is found, continue using that ID.
6. Only re-upload once you have confirmed the prior request did not create a deployment.

Publisher API documentation does not advertise an idempotency key for the upload operation. Therefore, clients should design traceable release names and have a reconciliation procedure when request outcomes are unclear.

### 5.2. Publishing a deployment

For a `USER_MANAGED` deployment, the publisher sends `POST /api/v1/publisher/deployment/{deploymentId}` after the deployment reaches `VALIDATED`. If the request times out or returns 429, call the status endpoint with the exact ID:

- `VALIDATED`: the deployment is still awaiting publish; after waiting and confirming policy, one controlled resend may be performed.
- `PUBLISHING`: the publish request has already been accepted; do not resend.
- `PUBLISHED`: the operation is already complete; do not resend.
- `FAILED`: read `errors`, investigate the root cause, and handle the deployment per workflow.

Do not infer deployment state solely from the publish request's HTTP status code. A successful response means the API accepted the request; `PUBLISHED` status confirms the artifact has been released.

## 6. Reducing Maven Central traffic with a repository manager

A repository manager is the most important load-reduction measure when multiple machines download dependencies concurrently. Instead of every developer, CI runner, and scanner connecting directly to Maven Central, clients go through an internal proxy/cache.

Reference flow:

```mermaid
flowchart TD
    A["Developer machines"] --> R["Internal repository manager"]
    B["Maven CI runners"] --> R
    C["Gradle CI runners"] --> R
    D["Dependency scanners"] --> R
    E["Container builds"] --> R
    R -->|"Cache miss"| M["Maven Central"]
    M --> R
    R -->|"Cache hit"| A
    R -->|"Cache hit"| B
    R -->|"Cache hit"| C
    R -->|"Cache hit"| D
    R -->|"Cache hit"| E
```

The first time an artifact is requested, the repository manager fetches it from upstream and caches it. Subsequent requests are served internally. This reduces the request count Maven Central observes, improves consistency across environments, and reduces reliance on the public network during each build.

### 6.1. Configuring Maven mirror

A mirror can be declared in `~/.m2/settings.xml` or a CI-managed settings file:

```xml
<settings>
    <mirrors>
        <mirror>
            <id>company-maven-proxy</id>
            <name>Company Maven Repository Manager</name>
            <url>https://repo.example.org/repository/maven-public/</url>
            <mirrorOf>*</mirrorOf>
        </mirror>
    </mirrors>
</settings>
```

`mirrorOf=*` routes remote Maven repositories through the internal endpoint. If the organization only wants to replace Central, `mirrorOf=central` can be used; other repositories declared in POMs may then still connect directly. Choose a policy aligned with repository governance and security models.

Also inspect plugin repositories, profiles, parent POMs, and scanner jobs to ensure they do not bypass the mirror. If the repository manager requires authentication, store credentials in Maven `settings.xml` within the CI secret store.

### 6.2. Centralized Gradle configuration

Gradle can centralize repository declarations in `settings.gradle.kts`:

```kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven {
            name = "companyMavenProxy"
            url = uri("https://repo.example.org/repository/maven-public/")
        }
    }
}
```

`FAIL_ON_PROJECT_REPOS` helps detect projects declaring their own repositories, which could bypass the centralized proxy. Configure `pluginManagement.repositories` and buildscript/plugin repositories separately if they also need to route through the repository manager. Project dependency resolution and plugin resolution are two separate flows that must be checked individually.

### 6.3. Checking cache hits and bypasses

If you already have a repository manager but still encounter 429s, check:

- Are Maven/Gradle actually using the right proxy URL?
- Do child POMs add direct repositories?
- Do Gradle Plugin Portal, buildscripts, included builds, or init scripts bypass the proxy?
- Do scanners download dependencies directly from Maven Central instead of reading SBOMs/lockfiles or using the proxy?
- Do container builds create a fresh local cache in every layer/job?
- Is the repository manager configured with a cache TTL that is too short or failing to cache metadata/artifacts as expected?
- Are multiple repository managers concurrently downloading the same artifact from upstream?

Do not look only at a single build's log. Cache hit/miss statistics and upstream traffic must be aggregated at the organization level.

## 7. Reducing redundant requests in Maven, Gradle, and CI

### 7.1. Avoiding dependency refresh on every build

Dependency refresh options are useful when updates are needed, but enabling them on every build increases metadata requests and re-checks required components:

| Tool | Option | Operational note |
| --- | --- | --- |
| Maven | `-U` | Forces checking for updated SNAPSHOTs and metadata; use only when refresh is needed |
| Gradle | `--refresh-dependencies` | Requests rechecking dependencies; avoid enabling by default for every CI run |

For release builds, prefer fixed versions rather than SNAPSHOTs or version ranges. For development builds, set appropriate update policies instead of refreshing everything on every run.

### 7.2. Maintaining caches at the right layers

- Preserve Maven local repository or Gradle dependency cache between jobs when appropriate.
- Use a repository manager as a shared cache between developers and CI.
- Separate build caches from dependency repository caches: build caches store task outputs, while repository managers store dependency artifacts.
- Use container layers or volume caches to avoid re-downloading the same dependencies in every container build.
- Pre-warm frequently used dependencies before scaling up new runners.
- When ephemeral runners are needed, have them use the shared proxy cache instead of each runner downloading directly from the Internet.

Do not delete local dependency caches routinely just for a “clean build”. When clean resolution testing is needed, run it in a controlled manner and through the repository manager.

### 7.3. Limiting concurrency and preventing duplicate requests

When multiple jobs simultaneously request a GAV not yet in cache, the repository manager can receive multiple concurrent cache misses. This can be reduced by:

- Limiting concurrent builds/downloads in CI.
- Batching similar jobs or queueing them when necessary.
- Using single-flight/deduplication mechanisms in clients/proxies if supported.
- Pre-fetching dependencies for release trains or large build matrices.
- Avoiding running multiple independent scanners that each re-download the entire graph for the same commit.

Do not spin up more runners to bypass a block. Switching NATs, VPNs, or egress IPs to evade limits can be treated as enforcement evasion and lead to stricter blocking measures.

### 7.4. Do not use Maven Central as a CDN for runtime binaries

Maven Central is designed primarily for build-time dependencies: downloading, caching, and reusing artifacts. If deployment pipelines download a server distribution or large archive on every deploy/startup, use official distribution channels, a CDN, an artifact store, or suitable object storage. If downloading from Central is unavoidable, fetch it once, cache it internally, and distribute from there.

### 7.5. Limiting Maven Central index downloads

If tools require the Maven Central Lucene index, avoid re-downloading the full index on every developer machine or CI runner. Use a repository manager to download it once and serve it internally; if the tool supports incremental updates, download only new chunks since the previous sync.

## 8. Diagnosing 429 in order

When a job reports 429, follow this sequence:

1. **Identify host and endpoint:** did the error come from the Maven Central repository, Search API, Publisher API, or an internal proxy?
2. **Record timestamp:** UTC timestamp, URL/path, HTTP status, response body, and `Retry-After` if present.
3. **Identify request type:** downloading POM/JAR, downloading metadata/index, uploading bundle, querying status, or publishing a deployment.
4. **Check active retries:** are Maven/Gradle, wrapper scripts, HTTP clients, and CI layering retries on top of each other?
5. **Find shared egress:** NAT gateway, corporate proxy, VPN, hosted CI, shared runners, and repository manager.
6. **Inspect caching:** cache hit/miss, cache bypasses, ephemeral runners, clean builds, and scanners.
7. **Reduce concurrency:** pause redundant download jobs, limit concurrent requests, and prioritize critical work.
8. **Monitor under control:** only resume after an appropriate wait; if the block persists, do not send repeated requests continuously.
9. **Contact support when needed:** prepare egress IP/IP range and investigative evidence.

### 8.1. Distinguishing errors to avoid wrong retries

| HTTP status | Common interpretation | Action |
| --- | --- | --- |
| 400 | Malformed request structure/parameters | Fix request; do not retry as-is |
| 401 | Invalid token/credentials | Check token and permissions |
| 403 | Denied by policy, permissions, or enforcement | Read body, investigate, and contact support if needed; do not change IP to evade |
| 404 | Artifact/path/deployment does not exist | Check coordinates, version, ID, and status |
| 408 | Request timeout | Retry only if the operation is safe or status has been reconciled |
| 429 | Rate limit/consumption threshold | Respect `Retry-After`, reduce load, and check traffic sources |
| 500/502/503/504 | Server/gateway/temporarily unavailable error | Bounded retry for safe operations |

Some systems use 403 for blocks or policy violations after excessive behavior continues. Do not treat 403 as a retryable 429; review the response and corresponding support documentation.

## 9. Publisher API: safe retry handling

Publisher API uses a User Token to call upload, status, list, drop, and publish endpoints. Endpoints have different semantics:

| Endpoint | Method | Purpose | Retry rule |
| --- | --- | --- | --- |
| `/api/v1/publisher/upload` | POST | Create deployment from bundle | Do not repeat upload when prior outcome is unclear |
| `/api/v1/publisher/status?id=...` | POST | Read deployment status | May re-query with the same ID after waiting |
| `/api/v1/publisher/deployments` | GET | List deployments | Bounded retry allowed |
| `/api/v1/publisher/deployment/{id}` | POST | Request publishing deployment | Read status before resending |
| `/api/v1/publisher/deployment/{id}` | DELETE | Drop deployment | Verify state/intent before repeating |

### 9.1. Upload

Upon receiving HTTP 201 and the deployment ID, save the ID immediately in the release record. If the request times out after sending the bundle without receiving a response, query the deployment list or Portal UI to locate the matching deployment before re-uploading.

Use traceable deployment names, for example:

```text
com.example.platform:report-core:1.4.0
release-tag=v1.4.0
workflow-run=release-1842
```

The actual display name in the API can be a short string; additional metadata can be recorded in internal release records. Do not put tokens or sensitive data in the deployment name.

### 9.2. Status polling

The status endpoint uses POST but only reads deployment state. It can be called again with the same deployment ID after waiting:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

Record `deploymentState` and `errors` if present. Do not poll too aggressively; use increasing intervals or a bounded polling mechanism.

### 9.3. Publish

For a `USER_MANAGED` deployment, only publish after the state is `VALIDATED` and the release has been approved:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
```

If the response is unclear or the client times out, call the status endpoint first. If the state is `PUBLISHING` or `PUBLISHED`, do not send another publish request. If it is still `VALIDATED`, wait for the rate-limit period to pass and execute again within the defined retry budget.

## 10. Monitoring and observing traffic

An operational dashboard should record metrics:

| Metric | Meaning |
| --- | --- |
| Request count by host/path/status | Identify which endpoint generates high request volume and errors |
| 429 rate and Retry-After | Track rate-limit frequency and server-requested wait durations |
| Bytes downloaded/uploaded | Distinguish request count from actual data volume |
| Cache hit/miss ratio | Evaluate repository manager effectiveness |
| Concurrent downloads | Detect concurrent download bursts |
| Build/scanner count | Correlate traffic with workload |
| Egress IP/NAT/proxy | Identify aggregate traffic through exit paths |
| Retry attempts and retry budget exhausted | Detect retry storms or misconfigured clients |
| Deployment state transitions | Track upload, validation, and publish |

In logs, record UTC timestamp, hostname, path, status, user agent/tool version, request duration, and retry attempt. Do not log Authorization headers, User Tokens, or secrets. When logs must be sent to support, strip credentials and sensitive data before sharing.

### 10.1. Gathering information to contact Sonatype

If 429s persist after checking caches, repository managers, shared egress, and traffic patterns, prepare:

- Egress IP or IP range observed by Maven Central; if multiple regions/CI providers exist, list each range.
- Affected host/endpoint: repository download, Search API, Publisher API, or index.
- Start time, duration, frequency, and response headers/body.
- Tools generating traffic: Maven, Gradle, scanners, container builds, CI jobs, or automation.
- Cloud provider, CI platform, NAT/proxy/VPN, and repository manager in use.
- Cache hit/miss, request volume, concurrency, and changes already made.
- Examples of affected builds/jobs and steps already tried.

Sonatype identifies the egress IP/IP range as the first piece of information needed to look up rate-limit activity at the network edge. Contact Central Support per current guidance when further investigation is required.

## 11. Common scenarios

| Scenario | Possible cause | Handling |
| --- | --- | --- |
| One CI runner gets 429 while other builds still pass | Aggregate traffic via shared egress | Check NAT/proxy and workloads sharing the exit path |
| 429 appears after adding runners | Many clean/ephemeral runners download the same dependencies | Use repository manager, pre-warm caches, reduce concurrency |
| Maven uses mirror yet scanner still gets 429 | Scanner bypasses Maven settings | Configure scanner to use proxy or read SBOM/lockfile |
| Gradle still downloads directly | Repositories in project/pluginManagement/init scripts bypass proxy | Centralize repository declarations and check plugin resolution |
| 429 increases when `-U`/`--refresh-dependencies` is enabled | Builds force frequent metadata refreshes | Refresh only when needed, use appropriate policies and caches |
| 429 appears when downloading runtime archives | Maven Central used as CDN/runtime distribution | Use official distribution/CDN or internal cache |
| Upload API times out without deployment ID | Server may have received bundle while response was lost | List deployments and reconcile before re-uploading |
| Publish API times out | Request may already have transitioned state | Query deployment status before resending |
| 403 appears after many retries | May have escalated to enforcement/blocking policy | Stop retrying, investigate traffic, and contact support |
| Usage Center warns of exceeding publish limit | File count, release size, or release count grew | Optimize files/releases, check namespace/organization and release plan |

## 12. Self-check exercises

1. Why can a Maven Central 429 be caused by multiple CI jobs or scanners sharing egress?
2. What value formats can `Retry-After` contain?
3. Why should retries not be unbounded or executed independently across multiple client layers?
4. What phenomenon does full jitter help mitigate?
5. Why does Sonatype recommend reducing requests and using a repository manager instead of retrying more during a consumption block?
6. Why must 429 responses not be cached?
7. In what situations can Maven `-U` and Gradle `--refresh-dependencies` increase traffic?
8. When a Publisher API upload times out without returning a deployment ID, what must be done before resending?
9. Why must deployment status be checked before repeating a publish request?
10. How do publishing limits in Usage Center differ from consumption 429s?
11. When contacting Sonatype about 429s, what network information should be prepared first?
12. Why is switching egress IPs or using another proxy to evade rate limits not an appropriate operational solution?

**Answer hints:** (1) Maven Central observes aggregate traffic from an organization/network/provider/shared egress. (2) Seconds or an HTTP date. (3) It can create retry storms and amplify request counts. (4) Multiple clients retrying simultaneously after the same wait duration. (5) Consumption blocks reflect excessive download patterns; adding retries increases traffic. (6) RFC 6585 specifies that 429 must not be cached. (7) When every build forces rechecking metadata or re-downloading dependencies unnecessarily. (8) List deployments/check Portal and reconcile by name, timestamp, and PURL before re-uploading. (9) Publish may already have been accepted with state `PUBLISHING` or `PUBLISHED`. (10) Usage Center measures monthly published file count, size, and release count; consumption 429 limits artifact downloads. (11) Egress IP/IP range. (12) It can be viewed as enforcement evasion and lead to stricter blocks.

## 13. Official references

- [Sonatype Central — 429 Too Many Requests and Maven Central Consumption Limits](https://central.sonatype.org/faq/429-error/): causes of 429, aggregate traffic, block durations, and reducing requests.
- [Sonatype Central — 429 Contact Support](https://central.sonatype.org/faq/429-contact-support/): egress IP and information to collect when contacting support.
- [Sonatype Central — Publisher API](https://central.sonatype.org/publish/publish-portal-api/): upload, status, deployments, publish/drop, and manual testing.
- [Sonatype Central — Usage Center](https://central.sonatype.org/publish/publish-portal-usage-center/): publishing metrics by organization and namespace.
- [Sonatype Central — Maven Central Publishing Limits](https://central.sonatype.org/publish/maven-central-publishing-limits/): file count, release size, release count limits, and grace period.
- [Sonatype Central — Operational and Runtime Artifacts](https://central.sonatype.org/faq/429-operational-dependencies/): handling large artifacts downloaded repeatedly at runtime.
- [RFC 6585, Section 4 — 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html): definition of 429, Retry-After, and caching rules.
- [RFC 9110, Section 10.2.3 — Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP-date or delay-seconds syntax.
- [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): centralizing repositories and using mirrors.

A good retry policy does not try to keep sending requests until they succeed. It waits according to server directives, retries only safe operations, caps total attempts, and stops when investigation is needed. With Maven Central, reducing traffic via shared caches, repository managers, and egress/concurrency controls is the sustainable way to handle 429s reflecting aggregate consumption.
