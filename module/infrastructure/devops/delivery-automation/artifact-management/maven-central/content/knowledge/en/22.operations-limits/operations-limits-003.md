# Avoiding Repeated Downloads and Unnecessary Broad Queries

A team publishing libraries to Maven Central can generate more requests than necessary if every build re-downloads dependencies, every CI job independently resolves the same dependency tree, or scripts repeatedly search all artifacts to check an already-known GAV. Redundant requests slow down pipelines, increase load on repositories, easily trigger throttling, and allow transient network errors to affect many jobs at once.

For example, a project has 20 Maven modules and the pipeline runs a matrix across multiple JDKs. If each job uses an empty local repository, all of them re-download the same plugins and dependencies. Another script queries the Search API with a wildcard every few minutes to see if a version has appeared, even though the release job already has the deployment ID and can query that exact deployment's status.

To operate reliably, you must distinguish **metadata lookup, artifact downloading, dependency resolution, and deployment tracking**. Each task has different data sources and request-reduction techniques. This lesson guides you through narrowing Maven Central queries, leveraging Maven/Gradle/CI caches, using a repository proxy, controlling concurrency and retries, and tracking a deployment by ID instead of broad polling.

## 1. Identifying request types

Not every request to the Maven Central ecosystem serves the same purpose.

| Activity | Common source | When needed |
|---|---|---|
| Search artifacts by name, group, or version | Central Search API | Exact GAV is unknown or versions need to be discovered |
| Download POM/JAR/sources/Javadoc | Maven Central repository | GAV is already known and dependencies need resolving or files need checking |
| Resolve dependency graph | Maven/Gradle repository resolver | Building or testing a consumer |
| Check deployment | Central Publisher Portal API | Tracking an upload that already has a deployment ID |
| Verify published files | Maven repository path by GAV | Confirming POM/JAR/checksums/signatures are accessible |

A common design mistake is using the Search API to check a known file, or repeatedly downloading POM/JARs just to see whether a release is ready. When the GAV is known, use the repository path directly. When the deployment ID is known, query that deployment's status. Only search when you genuinely need to discover coordinates.

### 1.1. Search API and repository endpoints do not replace each other

The Central Search API serves metadata index queries. It is useful when searching for artifacts by name, groupId, artifactId, or version. Repository endpoints serve actual files following the Maven layout.

Search results indicate that the index has recognized the coordinates; they do not replace downloading the POM/JAR and verifying dependencies. Conversely, when the GAV is already known, there is no need to search again to construct the file download URL.

### 1.2. Do not assume a single fixed request quota across all services

The Search API, repository downloads, and Publisher Portal API are distinct endpoints that may have separate operational policies and limits. Limits can also vary by time, request type, and service conditions.

Do not hard-code a requests-per-minute number as if it applies to every endpoint. When receiving HTTP 429 or limit information in a response, act according to the returned guidance, respect `Retry-After` if present, and reduce concurrency. If a specific quota is needed, check current documentation for that exact endpoint or contact the service provider.

## 2. Narrowing Central Search API queries

When artifact discovery is needed, add criteria that are as specific as possible. The Search API's Solr query supports fields such as group (`g`), artifact (`a`), and version (`v`).

For example, finding one exact version:

~~~bash
curl --get \
  --data-urlencode "q=g:com.example AND a:order-client AND v:2.1.0" \
  --data-urlencode "rows=5" \
  --data-urlencode "start=0" \
  --data-urlencode "wt=json" \
  "https://search.maven.org/solrsearch/select"
~~~

The query narrows results to the coordinates `com.example:order-client:2.1.0`. `rows` limits the number of results returned and `start` specifies the starting offset of the page. Choose a small row count suited to the goal; do not request thousands of results when you only need to confirm one artifact.

### 2.1. Choosing a query based on what is known

| Goal | Appropriate query filter |
|---|---|
| Find a known coordinate | `g:... AND a:... AND v:...` |
| List versions of an artifact | `g:... AND a:...` |
| Find artifacts in a namespace | `g:...` |
| Discover by name | Use the appropriate name field and add group/version if known |

Do not use global queries such as `*:*` to check a specific library. Do not call the Search API repeatedly in every module or CI step if the result can be computed once and passed between jobs as small metadata.

### 2.2. Bounded pagination

The Search API response can report the total number of results and the result list for the current page. Only paginate when the workflow genuinely needs to inspect the full list.

A reasonable approach:

1. Send a filtered query.
2. Choose `rows` just large enough for the screen or processing step.
3. Read the total result count to know whether another page is needed.
4. Stop once enough data has been collected for the decision.
5. Do not repeat the first page just to confirm the data has not changed.

If a report of all versions of an artifact is needed, store the fetched results and re-query only on an appropriate schedule or when there is a change to check. Do not turn searching into continuous polling.

### 2.3. Do not scrape the web UI instead of using the Search API

Do not download search result HTML pages and parse them with selectors or regex in CI. UI structure can change, and a page can load extra unnecessary data.

Use structured APIs when searching is needed. Use repository paths when retrieving files. Document the purpose clearly so requests are not duplicated across multiple scripts.

## 3. When GAV is known, access the Maven repository directly

Maven repositories use a deterministic layout derived from groupId, artifactId, and version. Dots in groupId are converted to slashes.

For GAV `com.example:order-client:2.1.0`, the base path is:

~~~text
https://repo.maven.apache.org/maven2/com/example/order-client/2.1.0/
~~~

Files commonly checked:

~~~text
order-client-2.1.0.pom
order-client-2.1.0.jar
order-client-2.1.0-sources.jar
order-client-2.1.0-javadoc.jar
order-client-2.1.0.jar.asc
order-client-2.1.0.pom.asc
~~~

Not every publication has the same classifiers or auxiliary files. Check the exact list of artifacts that the project created and published.

### 3.1. Only download files that are needed

If the goal is to verify consumer resolution, let Maven or Gradle resolve the dependency instead of writing a script that manually re-downloads the POM, JAR, sources, Javadoc, and signatures in every job.

If file contents must be inspected, download once into the verification workspace, compute checksums, and reuse that file for subsequent steps. Do not send a repeated sequence of HEAD/GET requests for the same URL when the previous response is still valid and there is no reason to re-verify.

Example checking the endpoint for a known POM:

~~~bash
curl -fI \
  "https://repo.maven.apache.org/maven2/com/example/order-client/2.1.0/order-client-2.1.0.pom"
~~~

This is an HTTP header check for a specific file. Do not run this command for every file on every build if Maven/Gradle already checks and caches dependencies.

### 3.2. Search index updates may differ in timing from the repository

The Search API is a metadata index, whereas files are distributed via repository/CDN. The two systems may not reflect changes at the exact same moment right after publishing.

If the Portal reports a deployment as PUBLISHED but the Search API does not yet return results, do not continuously run wildcard queries. Check the expected GAV path, POM/JAR, and deployment status directly. If the repository is not yet serving the file, wait a reasonable interval and retry a bounded number of times; if it persists, collect the deployment ID and response details to investigate.

## 4. Leveraging the Maven local repository

The Maven local repository stores downloaded artifacts and artifacts installed via `mvn install`. By default it is usually at `~/.m2/repository`, though it can be changed via Maven settings or the `maven.repo.local` property.

In pipelines with many modules or multiple runs, reusing the local repository avoids downloading the same plugins and dependencies repeatedly.

### 4.1. Avoiding forcing Maven to check remotes on every build

Commands such as:

~~~bash
mvn -U clean verify
~~~

instruct Maven to check remotes for updates in cases governed by the update policy, including snapshots and missing releases. Do not add `-U` to every build just to “be sure it is latest”. For release dependencies with fixed versions, rely on immutable coordinates and normal caching.

Maven repository policies have an `updatePolicy` attribute such as `daily`, `interval:X`, `always`, or `never`. This value controls how often repository metadata updates are checked; it is not an instruction to re-download every JAR on every build.

Example release repository configuration with a standard metadata policy:

~~~xml
<repository>
    <id>central</id>
    <url>https://repo.maven.apache.org/maven2</url>
    <releases>
        <enabled>true</enabled>
        <updatePolicy>daily</updatePolicy>
    </releases>
    <snapshots>
        <enabled>false</enabled>
    </snapshots>
</repository>
~~~

Maven Central only distributes release artifacts under its publication workflow; do not rely on snapshots to represent an official release.

### 4.2. Preferring fixed versions

Avoid declaring dependencies using:

- `1.+`;
- `latest.release`;
- wide version ranges;
- snapshots in release builds.

Dynamic versions force builds to determine the matching version over time and can generate more frequent metadata requests. Pin specific release versions and use dependency management to keep versions consistent across modules.

### 4.3. Do not delete the local repository on a schedule unnecessarily

Deleting all of `~/.m2/repository` before every build forces Maven to re-download dependencies and plugins. This increases build duration and requests to remote repositories.

Only delete a specific coordinate when investigating a corrupted cache or verifying in a clean environment. For independent release verification, create a separate temporary local repository instead of destroying the shared cache of developers or runners.

## 5. Leveraging the Gradle dependency cache

Gradle stores resolved metadata and artifacts in Gradle User Home. For repeated builds, the cache enables reusing dependencies without re-downloading everything.

### 5.1. Avoiding refreshing dependencies on every job

`--refresh-dependencies` instructs Gradle to recheck dependency state from repositories. Gradle can still reuse files if checksums show the artifacts have not changed; this flag does not mean every JAR is guaranteed to be re-downloaded.

Do not attach `--refresh-dependencies` to every `build`, `test`, or matrix job. Only use it when there is a reason such as refreshing metadata, investigating caches, or checking a repository change.

### 5.2. Understanding caching for dynamic and changing modules

By default, Gradle caches results for dynamic versions and changing modules for a finite duration (typically 24 hours by default). Release dependencies with fixed versions can be reused longer according to Gradle's caching rules.

For example, `1.+` is a dynamic version; a dependency marked `changing = true` can change contents under the same coordinates. Both make build outputs harder to determine and can increase metadata checks.

For release builds:

- Use fixed versions.
- Avoid marking release artifacts as changing.
- Enable dependency locking when the project needs to preserve resolved versions.
- Use dependency verification to validate artifact contents.
- Only shorten cache TTL for snapshot/changing dependencies when there is a specific need.

### 5.3. Do not confuse dependency cache with build cache

Gradle dependency cache stores artifacts and metadata. Gradle build cache stores task outputs. `--no-build-cache` only disables reading/writing task outputs from the build cache; it does not clear the dependency cache and does not force re-downloading dependencies.

Similarly, `clean` deletes the project's build outputs, not Gradle User Home. Use the right tool for the right data type to avoid unnecessary repeated downloads.

## 6. Designing reusable CI caches

If every CI job uses a completely fresh workspace and does not restore a dependency cache, each job may re-download the same set of plugins and libraries.

With a multi-JDK or multi-module matrix, this cost multiplies with the number of jobs. Appropriate dependency directories can be cached, provided keys are stable and credentials are not stored.

### 6.1. Maven cache

The Maven local repository, typically `~/.m2/repository`, can be cached based on factors such as:

- operating system/runner;
- Maven Wrapper or Maven version;
- JDK;
- POMs and repository configuration;
- dependency lock/manifest if the project has one.

Do not build a cache key containing the commit SHA for every commit if that causes cache misses almost every time. You can use a primary key based on toolchain and dependency descriptors, plus appropriate fallback keys.

Do not cache `settings.xml` containing tokens or home directories containing credentials. Separate dependency caches from authentication configuration files.

### 6.2. Gradle cache

Gradle User Home contains Wrapper distributions, the dependency cache, and other Gradle components. Choose the cache scope according to CI requirements and the cache action/version in use.

You can cache the necessary directories in Gradle User Home, while excluding:

- daemon state unnecessary across runners;
- files containing credentials;
- signing keys/keyrings;
- personal init scripts containing secrets;
- build outputs not belonging to the dependency cache unless intended.

Key caches by wrapper, lockfiles, version catalogs, and toolchain so caches are reused when dependencies do not change. When lockfiles or plugin versions change, the new key helps the pipeline recognize that the cache needs updating.

### 6.3. Separating regular caches from clean consumer verification

Regular builds should leverage caches to reduce load. The final job verifying a public release needs an independent test path using a fresh Maven local repository or Gradle User Home without restoring old caches.

These two goals are distinct:

- Regular caches make daily builds faster.
- Clean consumer verification proves the GAV can be resolved from public repositories.

Do not disable caching across all jobs just to serve a single final verification check.

## 7. Using a repository manager as a proxy cache

For organizations with many developers and CI runners, a repository manager such as Nexus Repository or Artifactory can act as a proxy/cache for Maven Central.

Request flow:

~~~mermaid
flowchart TD
    A["Developers and CI jobs"] --> B["Internal repository manager"]
    B --> C{"Artifact cached?"}
    C -->|"Yes"| D["Serve file from cache"]
    C -->|"No"| E["Fetch from Maven Central"]
    E --> F["Store in cache"]
    F --> D
~~~

Benefits:

- Multiple jobs share a single cached copy of a dependency.
- Reduces repeated requests from individual runners to Central.
- Provides a central point for proxy management, auditing, and repository policies.
- Enables controlling CI network egress.
- Makes cache hits/misses and upstream errors easy to observe.

A repository manager does not replace verifying checksums, signatures, or dependency provenance. Appropriate caching and synchronization policies must be configured; do not let a proxy serve a private artifact or wrong-source artifact under public coordinates.

### 7.1. Configuring Maven mirror

Example mirroring Central through an internal repository manager:

~~~xml
<settings>
    <mirrors>
        <mirror>
            <id>central-cache</id>
            <mirrorOf>central</mirrorOf>
            <url>https://repo.example.org/repository/maven-central/</url>
        </mirror>
    </mirrors>
</settings>
~~~

`mirrorOf` is `central`, so this configuration replaces the Central endpoint with the matching ID. If `mirrorOf=*` is used, the mirror applies more broadly to multiple repositories; only use it when the repository manager actually proxies or manages all required plugin/dependency sources.

### 7.2. Configuring Gradle repository proxy

Example in `settings.gradle.kts` or an appropriate build script:

~~~kotlin
repositories {
    maven {
        name = "centralCache"
        url = uri("https://repo.example.org/repository/maven-central/")
    }
}
~~~

If the organization manages repositories centrally via `dependencyResolutionManagement`, place the proxy there so modules share it. Avoid letting some modules go through the proxy while other modules access Central directly outside organizational network policy.

### 7.3. Do not turn the proxy cache into a bottleneck

Monitor storage capacity, upstream throughput, concurrent requests, and cache hit ratio. Set timeouts and concurrency limits appropriate to the proxy's capacity. If the proxy experiences an outage, do not let hundreds of jobs simultaneously fall back to downloading directly from Central without control.

## 8. Limiting concurrency and controlled retries

Concurrent downloading speeds up builds, but too many simultaneous requests can increase repository load and trigger throttling.

Common sources of concurrency:

- CI matrices running multiple JDKs;
- each module launching a separate Maven/Gradle process;
- multiple pipelines releasing concurrently;
- scripts downloading individual artifact files in a parallel loop;
- multiple jobs retrying simultaneously many times.

### 8.1. Reduce duplicate requests before increasing retries

Before configuring retries, check whether jobs are downloading the same dependencies. Sharing caches or using a repository proxy typically reduces requests better than allowing every job to retry many times.

Do not launch a separate Maven process per module if a reactor build can process the modules in a single invocation. Do not call the Search API in every step just to look up a GAV already present in the release manifest.

### 8.2. Handling errors by response type

| Error | Handling |
|---|---|
| HTTP 429 | Reduce rate/concurrency, respect `Retry-After` if present, retry with backoff |
| HTTP 5xx | May be a transient upstream error; bounded retries with backoff and jitter |
| Timeout/network reset | Check connectivity; bounded retries, avoid many jobs retrying simultaneously |
| HTTP 401/403 | Check credentials/permissions; do not retry repeatedly as a network error |
| HTTP 404 | Check GAV, publish state, and path; do not poll aggressively |
| Checksum/signature mismatch | Stop processing and investigate source/file; do not retry downloads to bypass verification errors |

Do not retry every response with the same policy. In particular, authentication errors or non-existent coordinates usually require fixing configuration or data, not sending more requests.

### 8.3. Exponential backoff with jitter

For transient errors that can be retried, use increasing wait intervals with added jitter so multiple jobs do not resend requests simultaneously:

~~~text
delay = min(baseDelay * 2^attempt + randomJitter, maxDelay)
~~~

Cap the number of attempts and total wait time. If the response includes `Retry-After`, prioritize following that directive. Once retries are exhausted, log the endpoint, status code, and request ID if present, and fail the job with a clear error.

Do not use infinite loops or immediate retries. That can amplify the incident and make service recovery harder.

## 9. Tracking deployments by ID, not broad queries

After uploading a bundle to Central Publisher Portal, the publisher receives a deployment ID. Use this ID to query the status of that exact deployment instead of listing or searching all deployments on every check.

Example endpoint for checking status by deployment ID:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

Monitor status until the deployment reaches a terminal outcome such as `PUBLISHED` or `FAILED`. Do not send status requests continuously at very short intervals just to refresh a UI.

### 9.1. Polling with increasing intervals

A simple strategy:

1. Check status after the upload succeeds.
2. If the deployment is still queued/processing, wait an interval before the next check.
3. Gradually increase the wait interval if the state has not changed.
4. Respect rate-limit responses and `Retry-After` if present.
5. Stop when a terminal state is reached or the pipeline's tracking timeout is exceeded.

Specific wait durations should be based on observed processing times and service guidance, rather than hard-coding an aggressive polling cadence for every release.

### 9.2. Do not re-upload solely because of a client timeout

If an upload command times out, you cannot conclude the server did not receive the bundle. Before re-uploading:

- inspect the logs of the submission attempt;
- check for a deployment ID if a response was already returned;
- check the status of existing deployments;
- match deployment name and GAV;
- only create a new upload once you have confirmed the previous attempt did not create a matching deployment.

Repeated uploads can create duplicate deployments, making it harder for reviewers to tell which one to publish and generating unnecessary requests.

### 9.3. Search API is not a Portal state polling tool

The search index is meant for artifact discovery and may update on a different schedule from the Portal. Do not call the Search API continuously to guess what state a deployment is in. Use Publisher API for the deployment lifecycle; use repository paths to verify files after publishing; use Search API when metadata lookup is needed.

## 10. Observing requests and identifying load sources

Requests cannot be sustainably reduced without knowing where they come from.

Track the appropriate metrics:

| Metric | What to identify |
|---|---|
| Request count by host/path/status | Identify which endpoint generates high request volume and errors |
| HTTP 429 and 5xx | Whether throttling or upstream errors are occurring |
| Cache hit/miss | Whether CI is re-downloading dependencies already cached |
| Total bytes downloaded | Which dependencies or artifacts consume the most bandwidth |
| Concurrent job count | Whether matrices/pipelines create request bursts |
| Retry count | Whether retry storms or prolonged timeouts are occurring |
| Dependency resolution time | Whether cache/proxy helps reduce duration |
| Deployment duration | Whether Portal processing is normal or unusually slow |

Do not log tokens, passwords, URLs with credentials, or private contents. Use request ID/correlation ID if returned by the service when contacting support without sending secrets.

### 10.1. Finding repeatedly downloaded dependencies

If CI experiences frequent cache misses:

1. Compare cache keys across runs.
2. Check whether lockfiles/version catalogs/POMs are changing.
3. Identify which jobs delete or fail to restore caches.
4. Check whether runners share caches appropriately.
5. Check whether multiple processes resolve the same dependency in parallel.
6. Check repository proxies and cache TTLs.

Do not fix this by caching the entire home directory containing credentials. Cache only the necessary dependency area and keep secret configurations separate.

## 11. Common operational mistakes

| Symptom | Possible cause | Remediation |
|---|---|---|
| Search API returns many unrelated results | Query lacks group/artifact/version | Narrow filters and reduce `rows` |
| Search API called repeatedly in CI | Each module/job looks up the same GAV again | Fetch metadata once and share a release manifest |
| Central returns HTTP 429 | Request bursts, high concurrency, or aggressive polling | Reduce concurrency, cache, and use backoff |
| Every job re-downloads the same dependencies | Caching unused or cache key always changes | Choose stable keys, use a repository proxy |
| Maven fetches metadata frequently | `-U` or overly frequent update policy | Remove default `-U`, review `updatePolicy` |
| Gradle continuously rechecks versions | Dynamic/changing dependencies or refresh on every build | Pin versions, use locking, and refresh purposefully |
| Clean builds are slower than regular builds | Cache was deleted or not restored | Use caches for regular jobs; only consumer verification uses a fresh cache |
| Publisher polling is too frequent | No backoff or deployment ID not saved | Poll by ID and increase wait intervals |
| Duplicate uploads after timeout | Existing deployment from previous attempt not checked | Check status before retrying upload |
| Artifact not yet visible on Search | Index not yet updated or release not yet synced | Check Portal and repository path directly |

## 12. Recommended operational workflow

A request-efficient workflow can follow this order:

~~~mermaid
flowchart TD
    A["Have GAV or release manifest"] --> B{"Coordinates known?"}
    B -->|"No"| C["Search API with narrow query"]
    B -->|"Yes"| D["Use GAV directly"]
    C --> D
    D --> E["Resolve via Maven/Gradle cache or proxy"]
    E --> F["Build and verify"]
    F --> G["Upload one deployment"]
    G --> H["Save deployment ID"]
    H --> I["Poll status with backoff"]
    I --> J{"PUBLISHED?"}
    J -->|"No, still processing"| I
    J -->|"Yes"| K["Verify files by GAV"]
    K --> L["Consumer verification"]
~~~

Implementation principles:

1. Store GAVs in a release manifest; do not re-search known coordinates.
2. Use the Search API with filtered queries and minimal pagination.
3. Reuse Maven/Gradle dependency caches in regular builds.
4. Use a repository manager proxy when multiple runners download the same dependencies.
5. Do not use dynamic versions or unnecessary dependency refreshes in releases.
6. Bound concurrency and retries by error type.
7. Track deployments using deployment ID and polling with backoff.
8. After `PUBLISHED`, verify POM/JAR/checksum/signature at the GAV path.
9. Use clean consumer verification to confirm usability of public artifacts.

## 13. Practice exercise

A team has a pipeline with the following behaviors:

- 12 CI jobs run `mvn -U clean verify` simultaneously.
- Each module calls the Search API with query `*:*` and filters results in a script.
- A Gradle consumer uses `1.+` for an internal plugin and runs `--refresh-dependencies` on every build.
- After uploading a bundle, a script calls Publisher API continuously to see if the deployment has published.
- If the upload command times out, the script immediately re-uploads the same bundle.
- Each job uses a fresh local repository and Gradle User Home.

Identify:

1. Which requests can be removed or narrowed?
2. How should the Search API be queried if the GAV is already known?
3. When should a repository proxy be used?
4. Why should `-U` and `--refresh-dependencies` not be present by default on every build?
5. Which areas should be cached in Maven and Gradle?
6. How should retries be bounded when receiving 429 or 5xx?
7. After an upload timeout, what must be checked before resubmitting?
8. Which API should be used to track a deployment, and when should the repository path be used?

**Hints:** Use a narrow GAV query or skip Search if GAV is already known; share caches and use a proxy; pin plugin versions; refresh only when needed; limit concurrency; use backoff with jitter; save deployment ID; check status before re-uploading; after PUBLISHED, check POM/JAR URLs directly.

A well-run release system does not need to re-query everything at every step. **Search with narrow scope when GAV is unknown, fetch artifacts by coordinates when known, reuse caches/proxies for stable dependencies, and track deployments by ID with bounded retries.** This reduces redundant requests, keeps CI stable, and makes the Maven Central release process easier to observe.

## Official documentation

- [Maven Central Search API](https://central.sonatype.org/search/rest-api-guide/) — search syntax and using the Search REST API.
- [Central Publisher Portal API](https://central.sonatype.org/publish/publish-portal-api/) — uploading, checking status, and managing deployments.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html) — repository policies and updatePolicy.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html) — local repository and mirror configuration.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html) — dependency cache, dynamic/changing versions, and refresh.
- [Gradle — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories.html) — configuring repositories for dependency resolution.
- [Sonatype Nexus Repository — Proxy Repositories](https://help.sonatype.com/en/proxy-repositories.html) — proxy repositories and caching remote artifacts.
