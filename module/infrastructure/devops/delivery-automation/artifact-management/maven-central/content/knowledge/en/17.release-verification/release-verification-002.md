# Distinguishing Accessible Artifacts from Information Appearing on the Search Page

A library may already be confirmed as released by the Central Publisher Portal and directly downloadable by its Maven coordinates, while the Central Search page still does not show any results. These two phenomena do not contradict each other: **the repository distributes artifact files**, whereas **the search service indexes component information** for users to look up. They are two separate serving paths and can update at different times.

When verifying a Maven Central release, separate at least four questions: whether the Portal has reported `PUBLISHED`, whether the POM/JAR can be downloaded from the repository, whether Maven/Gradle can resolve and use the dependency, and whether Central Search displays the component/version. Do not use an empty search result to conclude an artifact has not been released; likewise, do not use the `PUBLISHED` state to skip file and consumer checks.

This lesson belongs to the **Release Verification** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module. Its content guides GAV-based verification, distinguishing lookup systems, diagnosing indexing delays, and gathering evidence when contacting Sonatype is necessary.

## 1. Four layers of verification after release

With an example GAV:

~~~text
com.acme.platform:retry-client:1.6.0
~~~

There are four independent layers of evidence:

| Layer | Question | Evidence |
| --- | --- | --- |
| Portal deployment | Has the Central Portal completed the publication? | Deployment state is `PUBLISHED`. |
| Repository file | Can the POM, JAR, and related files be downloaded directly? | HTTP response from Maven Repository Layout URL, accurate content, and checksum. |
| Dependency resolution | Can a consumer build resolve and use the artifact? | Maven/Gradle downloads the dependency, transitive dependencies, and compile/runtime tests pass. |
| Search/index | Has Central Search indexed and displayed the component/version? | Lookup result on Central Search or the Search API. |

These layers answer different questions:

- `PUBLISHED` indicates the Portal finished pushing the deployment to Central.
- A successful HTTP `GET` indicates a specific repository URL is serving the file.
- A consumer test indicates a build tool can use the dependency in the tested configuration.
- A search result indicates the component/version has appeared in the search index.

Files can be verified directly before search results appear. Conversely, a search result may still hold cached metadata while a specific file download request hits a network, CDN, proxy, or bad-URL issue.

## 2. Central Publisher Portal, Maven Central repository, and Central Search

Three components are often referred to collectively as “Maven Central”, yet each has a distinct role:

| Component | Role | How to check |
| --- | --- | --- |
| Central Publisher Portal | Receives bundles, runs validation, handles manual/automatic publishing, and manages deployments. | Open Deployments or query Publisher API status. |
| Central Repository | Serves POM, JAR, metadata, and checksums per Maven Repository Layout for build tools to download. | `GET`/`HEAD` the file's URL in the repository. |
| Central Search | Looks up indexed components, versions, and metadata. | Search for the GAV or component name on the Central Search UI. |

Central Search is currently served at **central.sonatype.com**. In browsers, **search.maven.org** redirects users to Central Search; Sonatype notes the legacy `search.maven.org` API continues to work for API clients. Therefore, when stating “not found on the search page”, specify whether you are checking the Central Search UI, the legacy API, or an IDE's local index.

Do not confuse Central Search with third-party websites such as `mvnrepository.com`. Third-party websites may have their own crawl schedules and display rules; Sonatype does not manage their indexes or update timings.

## 3. Constructing direct URLs from GAV coordinates

The Maven Repository Layout forms paths by converting dots in `groupId` to slashes, then appending `artifactId` and `version`.

Formula:

~~~text
<repository-root>/<groupId-with-slashes>/<artifactId>/<version>/<artifactId>-<version>[-<classifier>].<extension>
~~~

With:

~~~text
groupId:    com.acme.platform
artifactId: retry-client
version:    1.6.0
~~~

Version directory path:

~~~text
com/acme/platform/retry-client/1.6.0/
~~~

Some URLs that can be checked:

~~~text
https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.pom
https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar
https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0-sources.jar
https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0-javadoc.jar
https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar.asc
~~~

Classifiers only appear when those artifacts were attached and released. Do not assume every library has a sources or Javadoc JAR.

Inspect each required file individually rather than only opening the directory page or POM. A downloadable POM with a missing JAR still makes the dependency unusable. If the JAR downloads while the POM is missing or wrong, transitive dependencies may not resolve as expected.

## 4. Checking accessibility over HTTP

On Linux/macOS, you can send a `HEAD` request to check a URL:

~~~bash
curl --head --location --show-error \
  https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.pom
~~~

To test an actual `GET` and save the POM:

~~~bash
curl --fail --location --show-error \
  --output retry-client-1.6.0.pom \
  https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.pom
~~~

On Windows PowerShell:

~~~powershell
$uri = "https://repo.maven.apache.org/maven2/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.pom"
Invoke-WebRequest -Method Head -Uri $uri
~~~

Signals to interpret:

| HTTP result | Initial interpretation | Verification step |
| --- | --- | --- |
| 200 OK | The URL returned the file. | Check contents, size, and checksum. |
| 301/302 | The URL redirected. | Follow redirects; confirm destination still belongs to the intended repository. |
| 404 Not Found | File is not at this URL yet, wrong GAV/path, or not yet distributed to the accessed endpoint. | Check GAV, version, classifier, file extension, Portal state, and retry after a reasonable wait. |
| 403 Forbidden | Request was rejected. | Check network policy, proxy, egress IP, or block messages; public artifacts do not require a publishing token to download. |
| 429 Too Many Requests | Request was rate limited. | Reduce load, cache via a repository manager, and check Sonatype's 429 guidance. |
| 5xx | Server or distribution layer encountered a temporary error. | Check status page, retry with backoff, and save response headers. |

A successful `HEAD` response only tests HTTP metadata reachability of the URL. Perform a `GET` at least once for critical POMs and JARs to confirm downloaded contents are readable. If a server or proxy handles `HEAD` differently from `GET`, `GET` is more direct evidence.

Never attach a Central publishing user token to requests downloading public dependencies. Tokens authenticate publish operations on the Portal; regular Maven Central consumption does not require those tokens.

## 5. Inspecting content and integrity of downloaded files

Once `GET` succeeds, check that the POM has the right GAV and dependency metadata:

~~~bash
grep -E '<groupId>|<artifactId>|<version>' retry-client-1.6.0.pom
~~~

SHA-256 can be computed for the JAR:

~~~bash
sha256sum retry-client-1.6.0.jar
~~~

On Windows:

~~~powershell
Get-FileHash .\retry-client-1.6.0.jar -Algorithm SHA256
~~~

Compare the digest against the corresponding published checksum or the checksum recorded in the release record. A matching checksum detects if downloaded content differs from the file used to compute the digest. If both checksum and artifact are downloaded from an unverified single source, checksums alone do not authenticate publisher identity; for releases requiring provenance verification, also verify the OpenPGP signature with a public key whose fingerprint has been verified.

Detached signatures can be checked with:

~~~bash
gpg --verify retry-client-1.6.0.jar.asc retry-client-1.6.0.jar
~~~

A valid signature message must be cross-checked against a trusted fingerprint. A signature does not replace inspecting the POM, dependencies, or runtime behavior.

## 6. Testing with independent Maven and Gradle consumers

Direct URLs verify that a file can be downloaded; consumer tests verify that build tools can use the artifact through normal repository mechanisms. Create an independent project outside the library's reactor, without using JAR files in the publisher's workspace or local repository.

### Maven consumer

Declare the dependency:

~~~xml
<dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>retry-client</artifactId>
    <version>1.6.0</version>
</dependency>
~~~

Run in a fresh local repository:

~~~bash
mvn -B -ntp \
  -Dmaven.repo.local=.m2-release-verification \
  dependency:tree
mvn -B -ntp \
  -Dmaven.repo.local=.m2-release-verification \
  clean verify
~~~

A smoke test should import a public API and invoke a simple behavior. The dependency tree helps confirm transitive dependencies are pulled from the released POM.

### Gradle consumer

With Kotlin DSL:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.acme.platform:retry-client:1.6.0")
}
~~~

Run:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew clean test
~~~

If Gradle cache isolation is needed, run in a fresh CI environment or configure a dedicated Gradle user home for the verification job. The goal is to prevent stale caches from making a build pass even though the new artifact has not actually been downloaded.

If a consumer resolves successfully in a clean environment, that is stronger evidence than merely seeing a JAR at a URL. However, test with the exact JDK, OS, and dependency configurations supported by the project.

## 7. Why can an artifact be downloadable yet not appear on Central Search?

File distribution repositories and the Search index are updated by separate processes. After a deployment reaches `PUBLISHED`, files can be accessed directly while lookup results on Central Search have not yet updated.

Sonatype notes that the index behind the Central Search UI typically updates within a few minutes after a new component is published. This is a typical timeframe, not a guarantee that every query will reflect immediately.

When no results appear:

1. Confirm the deployment is truly in the `PUBLISHED` state.
2. Construct direct URLs from GAV and `GET` the POM/JAR.
3. Verify the exact `artifactId` and `version` in the search query.
4. Search by `groupId`, `artifactId`, or full coordinates; eliminate spaces and typos.
5. Retry Central Search after a reasonable wait.
6. If after **4 hours from release** results still do not appear on `central.sonatype.com` or metadata is inconsistent, collect evidence and contact Central Support.

The 4-hour threshold is Sonatype's support guideline for reporting missing or inconsistent release results on Central Search. Do not wait until this threshold if direct repository access returns serious errors, artifact content is wrong, or there are signs of an erroneous release; those issues must be investigated immediately.

## 8. Do not confuse Central Search with an IDE's local Maven index

A common source of confusion is the Maven Central index downloaded by IDEs or tools for offline searching.

Maven Central provides a Lucene-format repository index in the directory:

~~~text
https://repo.maven.apache.org/maven2/.index/
~~~

This index serves IDEs, offline tools, and software building local artifact databases. Current Sonatype documentation describes the full index as updating roughly on a **bi-weekly** cadence; it does not reflect new components in real time.

Thus, there are three distinct search experiences:

| Mechanism | Data | Update cadence/characteristics |
| --- | --- | --- |
| Central Search web | Central Search service index. | Usually updates within minutes after publish per Sonatype docs; contact support if still missing after 4 hours. |
| Local Maven/Lucene index | Index copy downloaded and cached inside an IDE or tool. | Full Central index updates roughly every two weeks; the user's machine also depends on refresh timing. |
| Dependency resolution by GAV | Direct POM/JAR queries over repository URLs. | Does not require a full-text search index; requires accurate coordinates and accessible files. |

An IDE might not suggest a new artifact in its search dialog because its local index has not refreshed, while declaring the full GAV in the POM still resolves successfully. Do not ask the release team to re-upload just because IDE autocomplete does not yet display the new version.

Also do not repeatedly download the full Central index just to verify a single release. The full index is large and updated periodically; use Central Search or direct GAV access to verify individual releases.

## 9. Diagnostic workflow by observed results

The table below helps select the right investigation branch:

| Portal | Direct GET POM/JAR | Consumer | Central Search | Interpretation and action |
| --- | --- | --- | --- | --- |
| Not yet PUBLISHED | 404 | Fail | Missing | Release is incomplete or pending; check deployment state and approval. |
| PUBLISHED | 200 | Pass | Not yet | Artifact is distributed and usable; wait for indexing, recheck Search. |
| PUBLISHED | 404 | Fail | Missing | Check GAV/path, CDN/repository propagation, and service status; retry with backoff, then contact support if persistent. |
| PUBLISHED | 200 | Fail | Present | Files are reachable, but POM/dependencies/API may be wrong or incompatible; check dependency tree and consumer logs. |
| PUBLISHED | 200 | Pass | Missing after 4 hours | Collect GAV, URLs, deployment ID, and publish timestamp; open a Central Support ticket regarding Search results. |
| PUBLISHED | 403/429 | Fail | Present or missing | Investigate network/rate limit/egress IP; Search results do not prove every client can download. |
| PUBLISHED | 200 | Pass | Present | Core verification layers passed; save release evidence. |

No single test replaces all layers. For instance, Search showing results while the JAR returns `404` can indicate a bad URL, nonexistent version/classifier, or distribution problem; conversely, POM/JAR downloads and consumer tests succeeding while Search lacks results is usually an indexing delay.

## 10. Checking service status and network environment

If multiple artifacts fail to download, do not assume a specific release is broken. Check Central status and the network environment:

- Open [Central Repository Status](https://status.maven.org/) to view reported incidents.
- Try accessing an existing, stable artifact to distinguish a new release issue from a general connectivity issue.
- Check proxies, firewalls, DNS, TLS, and the build machine's egress IP.
- If hitting `429`, reduce repeated requests, cache dependencies with a repository manager, and review rate-limit guidance.
- If hitting `403`, save the full response, endpoint, egress IP, and traffic context for investigation.
- If only IDE search fails while Maven CLI resolves successfully, check the IDE's local index and search service settings.

Central Status documentation recommends checking the status page first, then distinguishing internal network blocking, genuine Central unavailability, or IP restrictions. Do not use a request from a laptop to conclude a CI runner shares the same network path; test from the exact environment experiencing the error.

## 11. Preparing evidence when contacting Central Support

Sonatype instructs contacting Central Support if a release has been published yet results still do not appear on `central.sonatype.com` after 4 hours or if metadata is inconsistent. When submitting a request, prepare:

| Evidence | Contents |
| --- | --- |
| GAV | Exact `groupId`, `artifactId`, `version`. |
| Deployment | Deployment ID, deployment name, and `PUBLISHED` state. |
| Timestamp | Time when Portal reported `PUBLISHED` and timezone. |
| Repository URL | Direct URLs of POM/JAR and HTTP results. |
| Search | Central Search query used, lookup timestamp, and screenshot/results. |
| Consumer | Maven/Gradle version, environment, and resolve/test logs if available. |
| Network | Egress IP, proxy, and endpoint if direct access fails. |
| Integrity | Computed checksums and discrepancy details if any. |

Never send Central user tokens, passwords, `Authorization` headers, GPG private keys, or passphrases to support. Sonatype explicitly states support does not require these secret credentials; if sent by mistake, tokens may be revoked and have to be regenerated.

## 12. Practical exercise: downloadable release not yet searchable

An Acme team releases:

~~~text
com.acme.platform:retry-client:1.6.0
~~~

The Central Publisher Portal shows the deployment `PUBLISHED` at 09:00. At 09:08:

- POM URL returns HTTP 200.
- JAR URL returns HTTP 200.
- A Maven consumer using a fresh local repository resolves the dependency and tests pass.
- Central Search does not display version 1.6.0 yet.
- A developer's IDE also does not suggest this version in its search dialog.

**Questions:**

1. Is there enough evidence to conclude the artifact has been released and is consumable in the tested scenario?
2. Why are Central Search and the IDE not displaying the new version yet?
3. Should the team re-run publish or bump the version right away?
4. If after 4 hours Central Search still does not display it, what information should be sent to Sonatype?
5. If a Maven consumer on another CI still returns 403, does that invalidate the `PUBLISHED` result?

**Solution guide:**

1. Yes. Portal is `PUBLISHED`, POM/JAR download, and a consumer test in a clean environment succeeded. This is evidence of publication and consumability in the tested environment.
2. Central Search may be waiting for index updates; the IDE may be using a stale or unrefreshed local Maven index. These are two separate search mechanisms.
3. No. Re-uploading or releasing another version does not solve indexing latency and may create duplicate releases or confusion. Continue monitoring Search and retain existing evidence.
4. Send GAV, deployment ID, `PUBLISHED` timestamp, POM/JAR URLs, Search query, HTTP results, and consumer evidence. Do not send tokens or private keys.
5. No. `PUBLISHED` is the Portal's publication state; `403` from a consumer indicates that specific request was rejected at the access/network/policy layer. Check egress IP, proxy, firewall, and the response from that exact CI runner.

## 13. Release acceptance checklist

| Item | Pass criteria |
| --- | --- |
| Portal state | Deployment reached `PUBLISHED`. |
| GAV | `groupId`, `artifactId`, `version` match the release record. |
| Direct POM | `GET` on POM URL succeeds and contents have right GAV/metadata. |
| Direct JAR | `GET` on JAR succeeds; file is readable and size is reasonable. |
| Classifier | Sources/Javadoc or supplementary artifacts checked if released. |
| Integrity | Checksums match; signatures verified with trusted fingerprint if required. |
| Consumer | Independent Maven/Gradle consumer resolves dependency and runs tests. |
| Central Search | Record lookup result separately; do not use Search as a substitute for direct `GET`. |
| Local index | Distinguish IDE cache/index from Central Search. |
| Delay/support | If Search is missing after 4 hours, sufficient evidence gathered for Central Support. |
| Network | If download fails, check status page, proxy, firewall, egress IP, and rate limit. |
| Release record | Archive deployment ID, timestamps, URLs, checksums, logs, and consumer results. |

A release is well verified when there is evidence from the Portal, repository, and consumer; Central Search results are recorded as a separate lookup layer. If the artifact downloads by GAV and consumer tests succeed yet the search page does not display it yet, treat it as an indexing issue before considering re-uploading. When exceeding Sonatype's published support threshold, attach GAV, deployment ID, timestamps, and access results so the Central team can investigate accurately.

## Official references

- [Sonatype – What Happened to search.maven.org?](https://central.sonatype.org/faq/what-happened-to-search-maven-org/) — Central Search replacing the `search.maven.org` UI and index update frequency.
- [Sonatype – Support](https://central.sonatype.org/pages/support/) — conditions for contacting support when results are missing after 4 hours and information not to send such as credentials.
- [Sonatype – Central Status](https://central.sonatype.org/central-status/) — diagnosing repository access errors, internal networks, CDN, and egress IP.
- [Sonatype – 429 Maven Central Index Download Limits](https://central.sonatype.org/faq/429-maven-index/) — role and update cadence of the local Lucene index.
- [Apache Maven – Central Index](https://maven.apache.org/repository/central-index.html) — index structure and how Maven tools consume it.
- [Sonatype – 429 Consumption Limits](https://central.sonatype.org/faq/429-error/) — diagnosing rate limits when downloading dependencies from Central.
