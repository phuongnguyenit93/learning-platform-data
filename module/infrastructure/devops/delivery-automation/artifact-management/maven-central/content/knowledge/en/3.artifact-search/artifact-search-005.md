# Distinguishing the Search Page, Artifact Download Endpoint, and Publishing API

A JVM library can appear in the Maven Central web interface, be downloaded by Maven or Gradle using a URL pointing to a JAR/POM file, and be uploaded to Central by developers via a publishing API. These three operations relate to the same artifact yet serve three distinct needs: **looking up information**, **consuming published files**, and **submitting a new release**.

This distinction is especially critical when building CI/CD: a search result is not a JAR download path; a file download URL is not an API that accepts releases; and successfully uploading a bundle to the API does not mean the artifact is already public.

## 1. Quick Identification by Purpose

| Component | Illustrative address | Primary users | Operation | Outcome |
| --- | --- | --- | --- | --- |
| **Search UI** | [https://central.sonatype.com/](https://central.sonatype.com/) | Developers reading in a browser | Enter name, GAV, or keywords | Artifact list, versions, metadata |
| **Search REST API** | `https://search.maven.org/solrsearch/select` | Scripts, automated lookup tools | `GET` with `q`, `rows`, `wt` parameters | Search results in JSON/XML |
| **Download repository** | `https://repo.maven.apache.org/maven2/` or `https://repo1.maven.org/maven2/` | Maven, Gradle, CI, repository proxies | `GET`/`HEAD` to file paths | Bytes of `.pom`, `.jar`, checksums, metadata... |
| **Portal Publisher API** | `https://central.sonatype.com/api/v1/publisher/...` | Publishing plugins, publishers, release CI | Authenticated API; `POST` operations, sometimes `DELETE` | Deployment uploaded, validated, published, or dropped |

**Note on domain names:** `central.sonatype.com` hosts both the human search interface and publishing API paths. You cannot determine functionality from hostname alone; check **path, HTTP method, payload type, and access permissions**.

Maven Central has multiple supporting systems, and they do not share a single endpoint. For example, the search service returns JSON about artifacts, whereas Central's CDN serves binary files and metadata according to the Maven directory layout.

## 2. GAV Bridges Lookup and Download

A Maven artifact is typically identified by **GAV**:

- **`groupId`**: group or namespace, e.g., `org.apache.commons`.
- **`artifactId`**: module name, e.g., `commons-lang3`.
- **`version`**: version, e.g., `3.14.0`.

The full coordinate is written:

```text
org.apache.commons:commons-lang3:3.14.0
```

This example illustrates the addressing rule. To construct a Maven repository file path, replace dots in `groupId` with slashes, then append `artifactId/version/filename`:

```text
GAV:
  org.apache.commons : commons-lang3 : 3.14.0

Relative path:
  org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar

Download address:
  https://repo.maven.apache.org/maven2/
  org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar
```

The last two lines must be **joined continuously** into a single URL when used. The corresponding POM is named `commons-lang3-3.14.0.pom` in the same directory.

This path only describes the expected location of a file in the repository. For artifacts with other packaging, classifiers such as `sources`/`javadoc`, or different file types, the filename changes. GAV coordinates do not guarantee that a version has been published or is already available on the CDN.

## 3. Search Page: Where to Discover and Inspect Information

At [Central Search](https://central.sonatype.com/), readers can search by keyword, group, artifact name, or browse versions. The interface is suited to:

1. Find the **exact GAV** before adding a dependency to a project.
2. View **versions** and metadata displayed by Central.
3. Check whether an intended release library has appeared in the **search index**.
4. Grab Maven/Gradle configuration snippets for `pom.xml` or `build.gradle.kts`.

A result page is not a JAR file source to declare verbatim inside `repositories`. For example, `https://central.sonatype.com/artifact/...` is an informational page for humans, not the root URL of a Maven repository.

`search.maven.org` is the address tied to the legacy search UI; Sonatype redirects browser visits to `central.sonatype.com`. The lookup API `search.maven.org/solrsearch/select` is a separate service for tools using that protocol. When writing documentation or browser lookup guides, prefer the current Central Search URL.

**Limitation of search:** Results depend on the search index. An artifact can be published and accessible via the download repository before it appears in search results. Therefore, never conclude “unpublished” solely from one search miss.

## 4. Search REST API: Querying Information via Scripts

The Search API does not require constructing a file path from GAV coordinates. Instead, the client sends a **query**, and the service returns matching results.

Example with `curl`, encoding the query via parameters:

```bash
curl --fail --silent --show-error --get \
  'https://search.maven.org/solrsearch/select' \
  --data-urlencode 'q=g:"org.apache.commons" AND a:"commons-lang3"' \
  --data-urlencode 'rows=10' \
  --data-urlencode 'wt=json'
```

Meaning:

| Parameter | Example | Effect |
| --- | --- | --- |
| `q` | `g:"org.apache.commons" AND a:"commons-lang3"` | Matches exact group and artifact |
| `rows` | `10` | Limits number of results |
| `wt` | `json` | Returns JSON for script processing |

The JSON response contains search metadata and result items, typically under `response.docs`. This is **lookup metadata**, not the contents of `commons-lang3-3.14.0.jar`. This API is used to select or verify coordinates; to fetch artifacts, build tools must still access the download repository.

Do not include publishing tokens in public search requests. The Search REST API and Portal Publisher API serve different duties and use different authentication mechanisms.

## 5. Artifact Download Endpoints: The Source Consumed by Maven and Gradle

Maven Central serves repository contents via HTTPS endpoints:

```text
https://repo.maven.apache.org/maven2/
https://repo1.maven.org/maven2/
```

Example fetching a POM and checking HTTP responses for a version:

```bash
# Fetch headers only to check whether the file is accessible
curl --head --fail --location \
  'https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom'

# Fetch the actual POM
curl --fail --location --output commons-lang3-3.14.0.pom \
  'https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom'
```

`GET` returns file contents, while `HEAD` returns only headers (if supported by the endpoint). With a wrong URL or missing file, you may receive `404`; network errors, mirrors/proxies, or access controls must also be checked before concluding the artifact does not exist.

Normally you do not download JARs manually: build tools pick files, read POMs, resolve transitive dependencies, and cache results.

**Maven**, declare the artifact in `pom.xml`:

```xml
<dependencies>
  <dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
  </dependency>
</dependencies>
```

With standard Maven configuration, the Central repository is already known via the Super POM and may be overridden by mirrors in `settings.xml`.

**Gradle**, declare in `build.gradle.kts`:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

`mavenCentral()` points to Maven Central's artifact-serving source; it does not query HTML pages to scrape links and does not upload release bundles to the Portal API.

Within an organization, Maven or Gradle may download indirectly through a Nexus/Artifactory proxy. In that case, the configured repository URL is an internal endpoint, while upstream data may still originate from Central.

## 6. Publishing API: Submitting a New Version into the Release Workflow

A publisher wishing to publish a JVM library with a valid namespace, POM, and prepared artifacts must use Maven Central's publishing workflow. The API for custom integrations and certain CI tools is the **Central Portal Publisher API**:

```text
https://central.sonatype.com/api/v1/publisher/
```

Unlike the download repository, this API **requires authentication and namespace publishing permissions**. The publisher account generates a user token; per the API documentation, the `Authorization: Bearer ...` header carries the **Base64-encoded user-token `username:password` pair**. Base64 is only encoding, not secret encryption: store tokens and Bearer values in a CI secret manager, never in repositories or logs.

A deployment begins with a **bundle** packaged in Maven repository layout containing the POM, artifacts, and required files/signatures. Building the bundle is a separate step; uploading an arbitrary ZIP does not guarantee passing Central checks.

### Step 1: Upload the Deployment Bundle

Suppose CI created a valid `central-bundle.zip` and the `CENTRAL_BEARER` environment variable holds the Base64 token value:

```bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer ${CENTRAL_BEARER}" \
  --form 'bundle=@central-bundle.zip;type=application/octet-stream' \
  'https://central.sonatype.com/api/v1/publisher/upload?publishingType=USER_MANAGED'
```

The endpoint accepts `multipart/form-data` with a part named `bundle`. Upon successful upload, the response returns a **deployment ID** (typically a UUID string)—not JAR contents and not yet proof that the artifact has appeared on Central.

The `publishingType` parameter:

- `USER_MANAGED`: after validation passes, the publisher explicitly triggers publishing; this is the default value.
- `AUTOMATIC`: after validation passes, the system automatically proceeds to publishing.

### Step 2: Query Deployment Status

Use the deployment ID returned from the upload step (suppose stored in `DEPLOYMENT_ID`):

```bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer ${CENTRAL_BEARER}" \
  "https://central.sonatype.com/api/v1/publisher/status?id=${DEPLOYMENT_ID}"
```

**Watch the HTTP method:** the status endpoint in the Portal Publisher API docs uses `POST` even though the operation is a lookup. Do not assume from the name `status` that `GET` should be used.

A response may contain `deploymentId`, `deploymentState`, `deploymentName`, and package URLs (`purls`) where applicable. Meaningful states:

| `deploymentState` | Meaning | Next action |
| --- | --- | --- |
| `PENDING` | Deployment received, queued for processing | Continue monitoring |
| `VALIDATING` | System is validating bundle contents | Continue monitoring |
| `VALIDATED` | Bundle is valid, waiting on publisher if using `USER_MANAGED` | Decide to publish or drop |
| `PUBLISHING` | System is transferring artifacts into Maven Central | Monitor until final outcome |
| `PUBLISHED` | Successfully published per Portal status | Proceed to verifying downloadability |
| `FAILED` | Validation or processing failed | Inspect error details and fix bundle/workflow |

### Step 3: Publish a Validated Deployment

With `publishingType=USER_MANAGED` and state `VALIDATED`, the publisher can click **Publish** in the Portal or call:

```bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer ${CENTRAL_BEARER}" \
  "https://central.sonatype.com/api/v1/publisher/deployment/${DEPLOYMENT_ID}"
```

This call requests transitioning to publishing; continue polling `status` until `PUBLISHED`. Do not treat an HTTP success status on the publish command as proof the artifact is already reachable from all CDN regions.

**In real CI/CD**, prefer tools/plugins supporting Maven Central that manage secrets, artifact signing, bundling, and the release lifecycle. The `curl` examples here illustrate the HTTP contract; preparing the POM, verifying the namespace, and signing artifacts still must be performed separately.

## 7. Complete Data Flow

```mermaid
flowchart TD
    D["User looks up GAV"] --> S["Central Search UI / Search REST API"]
    S --> G["Select groupId:artifactId:version"]
    G --> M["Maven / Gradle resolves dependency"]
    M --> R["Central download repository / proxy"]
    R --> F["POM, JAR, metadata, signatures"]

    B["Publisher creates artifact + POM + signatures"] --> Z["Package deployment bundle"]
    Z --> U["POST Portal Publisher API: upload"]
    U --> V["Validation"]
    V -->|"valid"| P["Publish (automatic or manual)"]
    V -->|"invalid"| E["FAILED: view errors, fix, re-upload"]
    P --> C["PUBLISHED on Maven Central"]
    C --> R
```

The arrow from `PUBLISHED` to the download repository represents the ultimate goal of publishing: consumers must be able to download the artifact. Search UI may update its index on a schedule different from when files become available in the repository.

Functions must be verified using **different observations**:

| Question | Where to check | Expected signal |
| --- | --- | --- |
| “Which library can I find, and which versions exist?” | Central Search UI or Search REST API | Results and metadata matching GAV |
| “Can consumers download version 1.2.3?” | Download repository or clean Maven/Gradle | Exact POM/JAR files downloaded successfully |
| “Did Central receive and validate the release package?” | Portal Publisher API: `upload` and `status` | Deployment ID returned, `VALIDATED` or corresponding state |
| “Has the release finished?” | Portal Publisher API: `status` | `PUBLISHED` |
| “Can others actually use the new version?” | Download repository and fresh Maven/Gradle project | Resolves exact GAV, downloads cleanly, valid metadata |

## 8. CI/CD Example: Post-Publish Verification

Suppose a development team publishes:

```text
groupId:    io.example.libs
artifactId: sample-client
version:    1.2.3
```

*These are fictional coordinates only and do not assert that the artifact exists.* After the bundle is uploaded and Portal reports `PUBLISHED`, check the expected URLs:

```text
https://repo.maven.apache.org/maven2/io/example/libs/sample-client/1.2.3/sample-client-1.2.3.pom
https://repo.maven.apache.org/maven2/io/example/libs/sample-client/1.2.3/sample-client-1.2.3.jar
```

A release does not necessarily use `.jar` as its main artifact (e.g., `pom` packaging or classified artifacts); verification must match the exact published content.

The pipeline should verify in order:

1. **Before publishing:** confirm namespace, GAV, POM, license, source/documentation jars, and signatures per Central requirements; release from a specific commit/tag.
2. **Upload:** submit the bundle via a Portal-integrated tool, recording the deployment ID in orchestration logs/artifacts (never log tokens).
3. **Validation and publish:** handle errors if `FAILED`; with `USER_MANAGED`, publish only when state is `VALIDATED` and release approval is granted.
4. **After publish:** wait for `PUBLISHED`, verify files on the download repository, and test a consumer project in a clean environment.
5. **Lookup:** search for the GAV on Central Search for user discoverability. Delayed appearance in the UI may be due to index update lag.

Example checking a POM on an HTTPS repository, with coordinates replaced by an actual release:

```bash
curl --head --fail --location \
  'https://repo.maven.apache.org/maven2/io/example/libs/sample-client/1.2.3/sample-client-1.2.3.pom'
```

To verify dependency resolution, use a minimal consumer project in a CI environment without pre-installed artifacts in Maven local; this catches builds that only succeed on the publisher's machine.

## 9. Common Misconceptions

| Symptom | Misconception | Correct approach |
| --- | --- | --- |
| Pasting `central.sonatype.com/artifact/...` page URL into `<repository><url>` | Assuming the HTML page is a Maven repository root | Use `mavenCentral()`, default Central, or a valid Maven repository URL |
| Opening a `/maven2/...jar` path in a browser and thinking it is the upload API | Confusing download endpoint with publishing endpoint | `/maven2/` serves files; upload via the authenticated Portal Publisher API |
| Calling `GET` on `/api/v1/publisher/status` and failing | Guessing the HTTP method from the endpoint name | Use `POST` per the API contract |
| Bundle upload returns a deployment ID yet Central search finds nothing | Equating “upload received” with “already published” | Poll `deploymentState`; handle `VALIDATED`, `FAILED`, or wait for `PUBLISHED` |
| Portal reports `PUBLISHED`, Search API has no results yet | Treating search results as the primary CDN status | Check GAV on the download repository; wait for search index updates |
| Dependency resolves on laptop yet is missing from Central | JAR may live only in `~/.m2/repository` or an internal repo | Check which repository actually serves the file; test on a clean runner |
| Download from Central returns 404 | Wrong GAV, missing file, wrong classifier/packaging, or not yet available | Check path, POM/packaging, and deployment status |
| Publisher API returns 401/403 | Invalid token or account lacks namespace permission | Check secret, user token, verified namespace, and permissions |
| Script decodes Base64 token and commits it to Git | Misunderstanding Base64 as secure encryption | Keep tokens in a CI secret store, restrict permissions, avoid printing headers in logs |

Never use an artifact download URL to `PUT` or `POST` a JAR onto Central. Likewise, never use the Search API as a bundle receiver: each service has its own HTTP contract and workflow.

## 10. Hands-On Scenarios with Answers

**Scenario A.** You want to add `org.apache.commons:commons-lang3:3.14.0` to a Gradle application. A colleague sends a link to Central Search. How will you configure the dependency?

**Answer:** Use the search link to confirm the GAV, configure `repositories { mavenCentral() }` and `implementation("org.apache.commons:commons-lang3:3.14.0")`. Gradle will resolve the POM/JAR from the Maven repository and cache it per its own rules, without calling the HTML page as a dependency endpoint.

**Scenario B.** CI submits a release and the upload API returns HTTP success along with a deployment ID. Can you immediately announce to users that this version is released?

**Answer:** Not yet. Check `deploymentState`. With `USER_MANAGED`, after `VALIDATED` you must also trigger publish; only when Portal reports `PUBLISHED` and download/resolution checks pass do you have sufficient basis to confirm the release is ready for consumers.

**Scenario C.** Portal already reports `PUBLISHED`, yet the search UI does not list the new version. Between `central.sonatype.com` and `repo.maven.apache.org/maven2`, where should you check to see if the dependency is downloadable?

**Answer:** Check the POM/JAR paths at the download repository and run resolution from a clean Maven/Gradle project. Search UI tests discoverability, yet the index can update with a delay.

**Scenario D.** An internal tool uses `GET https://search.maven.org/solrsearch/select?...` to look up GAVs. The author wants to add a bearer token and change the URL to `/api/v1/publisher/upload` for more accurate search results. Is that proposal right?

**Answer:** No. The Search REST API serves lookup queries; the Publisher API submits release bundles, requires publishing rights, and returns a deployment ID. Switching endpoints will not make search results more accurate—it breaks functionality and unnecessarily exposes secrets.

## 11. Official Reference Sources

- [Central Search](https://central.sonatype.org/search/) — official search interface.
- [REST API for Central Search](https://central.sonatype.org/search/rest-api-guide/) — querying from clients/scripts.
- [How to Consume Central](https://central.sonatype.org/consume/) — artifact consumption repositories and build tool configuration.
- [Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — upload, status, publish endpoints, and authentication model.
- [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/) — publishing steps and deployment management.
- [What Happened to search.maven.org?](https://central.sonatype.org/faq/what-happened-to-search-maven-org/) — differences between the legacy and current search experience.

When working with Maven Central, choose the endpoint by **actual action**: use **Search UI/API** to find GAVs, use the **Maven download repository** to consume published versions, and use the **Portal Publisher API** to move a release through validation and publication. Separating these three flows keeps builds reproducible, avoids sending sensitive info to the wrong place, and verifies releases with proper evidence.
