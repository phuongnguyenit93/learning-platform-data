# Conditional Search and Handling continuationToken

> **Chapter:** API and Automation  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage, distribute, and govern artifacts in build/release pipelines; covering hosted/proxy/group repositories, Maven, npm, Docker registry, retention, access permissions, CI/CD, backup, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:
1. Choose the right Nexus Search API for querying components or assets.
2. Combine repository, format, and package attributes to narrow results.
3. Read JSON structures and use `continuationToken` to retrieve all pages of results.
4. Write safe pagination clients without looping pages, missing results, or leaking credentials.
5. Distinguish multi-result search from the single-asset search-and-download endpoint.
6. Handle search behavior differences across Nexus versions, especially SQL search changes since 3.88.0.
7. Integrate queries into inventory reporting, CI/CD, and controlled operational workflows.

## 1. What Problem Does the Search API Solve?

Nexus Repository provides a REST API to find components and assets across repositories. This API is useful when building inventories, finding artifacts by coordinates/version, verifying published packages, retrieving download URLs, or automating reports.

Two concepts must be distinguished:

| Object | Meaning | Maven Example |
| --- | --- | --- |
| Component | Logical package unit per format | `org.example:payment-api:2.4.1` |
| Asset | Specific file stored inside a component | JAR, POM, sources JAR, checksum |

A Maven component can contain multiple assets: binary JAR, POM, sources JAR, javadoc JAR, and checksums. Accordingly, searching components returns package structures with their assets; searching assets returns individual files matching the query criteria.

## 2. Main Search Endpoints

Nexus Repository 3 provides these common endpoints:

| Endpoint | Purpose | When to Use |
| --- | --- | --- |
| `GET /service/rest/v1/search` | Search components by common and format-specific attributes | Need packages/components, versions, and associated assets |
| `GET /service/rest/v1/search/assets` | Search assets by attributes | Need specific files, paths, checksums, or download URLs |
| `GET /service/rest/v1/search/assets/download` | Find one asset and redirect to `downloadUrl` if query resolves uniquely | Want immediate download based on narrowed criteria |
| `GET /service/rest/v1/search/versions` | Iterate distinct versions of a component | Need a list of versions for a package in a format |
| `GET /service/rest/v1/search/repositories` | Repository-related search as supported by API | Need assistance selecting repositories |

Example base URLs:

~~~text
https://nexus.example.com/service/rest/v1/search
https://nexus.example.com/service/rest/v1/search/assets
~~~

Supported endpoints and query parameters vary by Nexus version/edition. Check the Swagger/OpenAPI spec provided by the instance itself at `/service/rest/swagger.json` or the API section of the Nexus UI. Never copy a request from another instance without verifying it.

## 3. Building Conditional Queries

Good queries narrow data from broad criteria to specific criteria:

1. Select the repository, such as `maven-releases` or `npm-internal`.
2. Select the format if the endpoint/API requires or supports format filtering.
3. Add package identity: group/name, package name, component name, or equivalent attributes.
4. Add version or condition ranges supported by the endpoint.
5. Add format-specific attributes to distinguish classifiers, extensions, architectures, or package types.
6. Check the returned item count before using results in automated actions.

Example searching Maven components by repository and group:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --get "https://nexus.example.com/service/rest/v1/search" \
  --data-urlencode "repository=maven-releases" \
  --data-urlencode "group=org.example"
~~~

Example searching a specific Maven asset:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --get "https://nexus.example.com/service/rest/v1/search/assets" \
  --data-urlencode "repository=maven-releases" \
  --data-urlencode "maven.groupId=org.example" \
  --data-urlencode "maven.artifactId=payment-api" \
  --data-urlencode "version=2.4.1" \
  --data-urlencode "maven.extension=jar"
~~~

Format-specific query parameters can vary by repository type. Check the instance's OpenAPI spec to identify supported parameter names. Use `--data-urlencode` or your HTTP client's `params` so special characters are properly URL-encoded.

### 3.1. Component Search or Asset Search?

Choose component search when reports need packages/versions and their asset sets. Choose asset search when you need to find a specific file or process every file in a repository.

| Need | Appropriate API | Reason |
| --- | --- | --- |
| Check whether component/version is published | `/search` | Returns component details and related assets |
| Find all JARs for a group/artifact | `/search/assets` | Each result is an individual asset |
| Inventory per-file checksums | `/search/assets` | Returns asset/checksum metadata |
| Find one exact file and download it | `/search/assets/download` | Redirects if result is unique |

Do not count assets as components. One component can contain multiple assets, so component-level and file-level inventories yield different counts.

## 4. Understanding the Response Structure

Search API responses typically contain `items` and `continuationToken`. Component items may include ID, repository, format, group/name/version, and an `assets` list. Asset items typically contain download URL, path, ID, repository, format, and checksums when provided.

Abbreviated example response:

~~~json
{
  "items": [
    {
      "id": "<component-id>",
      "repository": "maven-releases",
      "format": "maven2",
      "group": "org.example",
      "name": "payment-api",
      "version": "2.4.1",
      "assets": [
        {
          "id": "<asset-id>",
          "path": "org/example/payment-api/2.4.1/payment-api-2.4.1.jar",
          "downloadUrl": "https://nexus.example.com/repository/maven-releases/org/example/payment-api/2.4.1/payment-api-2.4.1.jar",
          "checksum": {
            "sha1": "<sha1>",
            "md5": "<md5>"
          }
        }
      ]
    }
  ],
  "continuationToken": "<opaque-token>"
}
~~~

This is an illustrative response, not a full schema applicable to every format. Which fields appear depends on the repository format and endpoint.

### 4.1. Meaning of `continuationToken`

- Non-`null` token: more pages remain.
- `null` token: the final page has been reached.
- Missing field or malformed schema: treat as an API/schema error, do not guess that pagination has ended.
- The token is an opaque value: do not decode, fabricate, or reuse it across different queries.

The next token must be sent along with the original search criteria. For example:

~~~http
GET /service/rest/v1/search?repository=maven-releases&group=org.example&continuationToken=<token>
~~~

Keep repository, format, and all other filters unchanged between pages. Changing criteria while reusing an old token can cause missing, duplicate, or invalid results.

## 5. How Pagination Works

Suppose a query yields more results than fit in a single response:

~~~mermaid
flowchart TD
    A["Build query filters"] --> B["GET first page"]
    B --> C["Read items and continuationToken"]
    C --> D["Process or write items"]
    D --> E{"Is token non-null?"}
    E -->|Yes| F["Resend query + continuationToken"]
    F --> C
    E -->|No| G["Query complete"]
~~~

The API determines page boundaries and issues continuation tokens. Clients should not increment an `offset` or guess the next page unless a specific endpoint documents that mechanism.

### 5.1. Why Is Pagination Needed?

- Reduces response size and memory pressure.
- Prevents huge single requests from timing out or having reverse proxies close connections.
- Enables streaming result processing.
- Supports client-side retry/restart from checkpoints.
- Reduces load spikes on Nexus when inventorying large repositories.

Current Sonatype documentation describes continuation tokens for APIs returning large result sets. Default page size and behavior may depend on the API/release; do not hardcode assumptions of a single number across all endpoints.

## 6. Calling the Next Page Safely

Example using Python `requests` to iterate the Search API. The script keeps filters fixed, only appends `continuationToken`, handles HTTP errors, validates responses, and guards against infinite token loops:

~~~python
import os
import requests
from urllib.parse import urljoin

BASE_URL = "https://nexus.example.com/"
SEARCH_PATH = "service/rest/v1/search/assets"

query = {
    "repository": "maven-releases",
    "maven.groupId": "org.example",
    "maven.artifactId": "payment-api",
    "version": "2.4.1",
    "maven.extension": "jar",
}

session = requests.Session()
session.auth = (os.environ["NEXUS_USER"], os.environ["NEXUS_PASSWORD"])
session.headers.update({"Accept": "application/json"})

url = urljoin(BASE_URL, SEARCH_PATH)
token = None
seen_tokens = set()
page_number = 0
total_items = 0

while True:
    params = dict(query)
    if token is not None:
        params["continuationToken"] = token

    response = session.get(url, params=params, timeout=(5, 60))
    response.raise_for_status()
    payload = response.json()

    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        raise ValueError("Unexpected Nexus Search API response schema")
    if "continuationToken" not in payload:
        raise ValueError("Response is missing continuationToken")

    items = payload["items"]
    page_number += 1
    total_items += len(items)

    for item in items:
        print(item.get("repository"), item.get("path"), item.get("downloadUrl"))

    next_token = payload["continuationToken"]
    if next_token is None:
        break
    if not isinstance(next_token, str) or not next_token:
        raise ValueError("Invalid continuationToken")
    if next_token in seen_tokens:
        raise RuntimeError("Repeated continuationToken; stopping to avoid an infinite loop")

    seen_tokens.add(next_token)
    token = next_token

print(f"Completed: {page_number} pages, {total_items} assets")
~~~

This example only prints asset info; production scripts can write JSONL/CSV or process each item. Never store passwords in source code, command history, or logs. Use a secret manager/CI variables and restrict the account to read permissions on the target repositories.

### 6.1. Writing Results Page by Page

For large inventories, persist each page immediately after a successful response. A checkpoint can contain:

- Normalized query filters.
- Repository and Nexus instance.
- Next token (if resuming is needed and storage is allowed by policy).
- Page count, item count, and query timestamp.
- Client/script version and Nexus version.

A continuation token is a pagination value rather than a credential; however, treat it as transient state tied to the query and instance. Do not share tokens carelessly or treat them as long-lived checkpoints across repository/index changes. When a token becomes invalid, restart the query from the beginning and handle duplicates in a controlled manner.

## 7. Searching Components and Assets by Format

The Search API provides both common and format-specific attributes. Illustrative examples:

| Format | Common Criteria | Notes |
| --- | --- | --- |
| Maven | `group`, `name`, `version`, `maven.extension`, `maven.classifier` | Components can hold multiple assets such as main JAR and sources JAR |
| npm | Package name/version, repository | Scoped packages include `@`; requires URL encoding in queries |
| NuGet | Package ID/version | Distinguish package component from `.nupkg` asset |
| Docker | Repository/image/version or API-supported attributes | Image tags/digests have distinct semantics; do not treat tags as SemVer by default |
| PyPI | Project name/version | Wheels and sdists can be separate assets |
| Raw | Repository/path or supported search attributes | Lacks universal standard package coordinates like Maven |

Do not assume every filter in the table is supported on every endpoint or Nexus version. Open your instance's Swagger `/service/rest/swagger.json` to inspect exact query parameters and data types.

### 7.1. Filtering Maven Assets Without a Classifier

A Maven component can have both `artifact.jar` and `artifact-sources.jar`. Filtering only by extension `jar` may still return multiple assets. In the Search API, some format-specific parameters accept an empty value to indicate the attribute has no value. For example, an empty classifier selects the main JAR:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --get "https://nexus.example.com/service/rest/v1/search/assets" \
  --data-urlencode "repository=maven-releases" \
  --data-urlencode "maven.groupId=org.example" \
  --data-urlencode "maven.artifactId=payment-api" \
  --data-urlencode "version=2.4.1" \
  --data-urlencode "maven.extension=jar" \
  --data-urlencode "maven.classifier="
~~~

Verify the exact meaning of empty parameters per format/endpoint. The Search API documentation gives the empty `maven.classifier` example to select assets with no classifier; in the API, an empty value is distinct from omitting the parameter altogether.

## 8. Finding a Single Asset and Downloading Directly

`GET /service/rest/v1/search/assets/download` searches for an asset by query and redirects to its download URL if the criteria uniquely identify a single asset.

Example:

~~~bash
curl --fail --location \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --get "https://nexus.example.com/service/rest/v1/search/assets/download" \
  --data-urlencode "repository=maven-releases" \
  --data-urlencode "maven.groupId=org.example" \
  --data-urlencode "maven.artifactId=payment-api" \
  --data-urlencode "version=2.4.1" \
  --data-urlencode "maven.extension=jar" \
  --data-urlencode "maven.classifier=" \
  --output payment-api-2.4.1.jar
~~~

Important requirement: the query must be narrow enough to match exactly one asset. If multiple files match—such as main JAR and sources JAR—add the classifier or appropriate attribute. If nothing matches, check repository, version, and path; do not substitute a broader query in production pipelines without controls.

### 8.1. Finding the Highest Version

Search and Download Asset supports `sort=version` in cases supported by the endpoint. Sonatype documentation includes an example selecting the highest SemVer version for a Maven coordinate by combining repository, `groupId`, `artifactId`, and `extension`.

Illustrative example:

~~~text
/service/rest/v1/search/assets/download?sort=version&repository=maven-releases&maven.groupId=org.example&maven.artifactId=payment-api&maven.extension=jar
~~~

Do not treat `sort=version` as a universal version comparator across all formats. For Maven SNAPSHOTs, appropriate base version conditions are required; for Docker tags, Raw paths, or npm dist-tags, semantics differ. Production releases should pin approved versions/digests rather than pulling an indeterminate `latest`.

## 9. Search Behavior and Changes Since Nexus 3.88.0

Sonatype notes that Nexus Repository 3.88.0 migrated completely to SQL search and removed Elasticsearch. This change makes search more accurate, while certain wildcard patterns that previously worked may no longer work.

Key points to remember:

- Empty query values are treated as **no value**, not wildcards.
- `repository` and `format` are required context in component searches because every component belongs to a repository and format.
- Wildcard behavior follows Nexus UI SQL search rules.
- Positional wildcard support for certain fields like `group`/`name`/`version` depends on the `nexus.search.multi.wildcard.regex.enabled` setting and documented limits.
- Never assume `*` or an empty string returns all results.

When upgrading from older versions to 3.88.0 or later, run regression tests against your actual automation queries. Replace legacy wildcard queries with explicit conditions or search mechanisms supported by the current version.

## 10. Error Handling and Client Resilience

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `400 Bad Request` | Invalid query parameter, invalid format-specific filter, bad URL encoding | Cross-check Swagger and encode queries properly |
| `401 Unauthorized` | Missing/invalid credentials or expired token | Check auth realm, credentials, and secret injection |
| `403 Forbidden` | Account lacks browse/read privilege | Grant minimum read permission for target repositories |
| `404 Not Found` | Wrong base path, endpoint missing in current version, or nonexistent repository/path | Check instance API reference and repository name |
| `5xx`/timeout | Nexus overloaded, slow DB/search, or network/proxy issue | Retry with backoff, reduce concurrency, and inspect server logs |
| Items exist, but expected asset missing | Component has multiple files or overly narrow filter | Use asset search and verify classifier/extension |
| Only first page received | Client does not send `continuationToken` | Pass token and loop until `null` |
| Missing/duplicate items across pages | Changing filters/tokens, client bug, or repository modified mid-scan | Keep query constant, record ID/digest, and deduplicate |
| Infinite token loop | Client bug or anomalous response | Track seen tokens, stop, and save response to investigate |
| Wildcard query returns fewer/no results after upgrade | Different SQL search behavior | Review queries per Nexus 3.88.0+ rules |
| Download endpoint matches multiple results | Criteria do not uniquely identify one asset | Add classifier/extension/path filters |

### 10.1. Retry and Resume

- Retry network/`429`/`5xx` errors with backoff and a retry cap; never retry indefinitely.
- Do not retry `401`/`403` as transient errors before fixing credentials/privileges.
- If a response is not JSON or lacks `items`/`continuationToken`, log a schema error and stop.
- Commit checkpoints only after the page is durably written.
- When resuming, reuse the exact base URL and query; if the token is no longer valid, restart from the beginning and deduplicate by asset ID/digest.
- Cap concurrency to avoid heavy load on the Nexus database/search subsystem.

### 10.2. Keeping Results Consistent

Pagination is not necessarily an immutable snapshot of the repository. If artifacts are added/deleted while a client scans multiple pages, the result set can change over time. For audit reports, record start/end timestamps, query, and Nexus version; consider running inventories during quiet windows or reconciling via asset ID/digest.

Never treat a single paginated scan as an absolute transactional snapshot unless the API guarantees snapshot semantics.

## 11. Security and Performance in Automation

1. Use a read-only service account for search/inventory; never use admin.
2. Grant browse/read only on the repositories being queried.
3. Enforce HTTPS and certificate verification; never use `curl -k` to bypass TLS.
4. Retrieve credentials from a secret manager or CI secret variables; never hardcode them into scripts/repositories.
5. Never log `Authorization` headers, passwords, bearer tokens, or full URLs containing secrets.
6. Query only the necessary repositories and filters; limit concurrency.
7. Process results page by page instead of holding the entire inventory in RAM for large datasets.
8. Save audit metadata: query, timestamp, instance, page count, item count, and script version.
9. Avoid automatically deleting or modifying artifacts based on search results without a separate review/approval step.

The Search API is primarily a discovery/read operation; required permissions must be confirmed per endpoint and Nexus version. Never grant delete privileges just to run inventories.

## 12. Applications in CI/CD and Operations

The Search API supports tasks such as:

- Verifying that a component/version appeared in hosted after publishing.
- Checking assets/checksums prior to promotion.
- Generating per-repository/per-format inventories for release reports.
- Identifying stale packages for cleanup planning (deletion decisions must follow a separate policy).
- Verifying required artifacts are available before deployment.
- Producing release reports containing URLs, asset IDs, versions, and digests.

Example publish verification flow:

~~~mermaid
flowchart TD
    A["CI publishes component to hosted"] --> B["Search API by repository + coordinates + version"]
    B --> C{"Component found?"}
    C -->|No| D["Bounded retry / fail pipeline"]
    C -->|Yes| E["Search assets or read asset list"]
    E --> F["Check path, checksum, and asset count"]
    F --> G{"Results match policy?"}
    G -->|No| H["Fail and retain evidence"]
    G -->|Yes| I["Allow next promote step"]
~~~

For asynchronous publishing or delayed search/index updates, retry with bounded wait intervals. Never poll indefinitely; distinguish index/search delays from upload failures and permission errors.

## 13. Lab: Full Asset Inventory Using `continuationToken`

**Scenario:** The Platform team needs to build an asset inventory of `maven-releases` to reconcile against a release manifest. The repository contains thousands of files, and each response only returns part of the results.

### Task A — Build the Query

1. Select the `/service/rest/v1/search/assets` endpoint.
2. Restrict the repository strictly to `maven-releases`.
3. Add group or artifact filters if the task targets a single product.
4. Verify parameters against the exact Nexus instance's Swagger spec.
5. Use a read-only service account.

### Task B — Retrieve All Pages

1. Call the first page and read `items` and `continuationToken`.
2. Record asset ID, path, format, repository, download URL, and available checksums.
3. If the token is non-null, resend the exact same query with that token.
4. Loop until the token equals `null`.
5. Check for repeated tokens, missing fields, HTTP errors, and malformed JSON.
6. Record item count/page count and scan duration.

### Task C — Verify Results

1. Deduplicate by asset ID; flag any anomalous duplicate IDs or checksums.
2. Cross-check sample assets against the UI or `/assets/{id}`.
3. Run both component and asset queries to demonstrate the difference in counts.
4. Test changing query filters mid-pagination in lab and explain why this must not be done.
5. Simulate `401`/`403`, timeouts, repeated tokens, and invalid queries.

### Task D — Verify a Single Unique Asset

1. Pick a Maven component that has both a main JAR and a sources JAR.
2. Search with `/search/assets` using group/name/version/extension.
3. Add an empty classifier to select only the main JAR.
4. Call `/search/assets/download` with the same criteria.
5. Follow the redirect, inspect the downloaded file, and verify its checksum matches the response.

### Acceptance Record

| Field | Data to Record |
| --- | --- |
| Nexus version/edition | Actual version |
| Instance/API base | Hostname and `/service/rest/v1` |
| Endpoint | Component search or asset search |
| Query | Repository, format, and filters |
| Identity | Read-only service account |
| Pagination | Page count, final `null` token, token loop check |
| Inventory | Item count, unique asset IDs, checksums |
| Download | Asset ID, download URL, and hash result |
| Performance | Duration, retries, concurrency |
| Evidence | Redacted query/config/logs |

### Self-Assessment Questions

1. How do a component and an asset differ?
2. When should you use `/search` versus `/search/assets`?
3. How does `continuationToken` differ from page number/offset?
4. Why must filters stay unchanged when requesting the next page?
5. When does a pagination loop terminate?
6. Why must tokens never be decoded or fabricated?
7. Why can filtering only by extension `jar` return both main JAR and sources JAR?
8. What does an empty classifier parameter indicate in the Maven example?
9. What condition does `/search/assets/download` require to download safely?
10. How did the SQL search change in Nexus 3.88.0 affect wildcards?
11. Why is a paginated scan not inherently an immutable snapshot?
12. How can you prove an inventory did not stop after the first page?

## 14. Key Takeaways

- The Search API provides separate endpoints for **components** (`/search`) and **assets** (`/search/assets`); choose based on the unit of data you need to process.
- Queries should scope to a repository and add format-specific filters; verify exact parameters against the instance's OpenAPI spec.
- Responses typically contain `items` and `continuationToken`. A non-null token means more pages remain; `null` means done.
- Send the next token with the original query; never alter filters, fabricate tokens, or assume offsets.
- Use asset search when you need per-file paths, download URLs, and checksums. A component can contain multiple assets.
- Use search-and-download only when the query uniquely identifies one asset; add classifier/extension filters as needed.
- Nexus 3.88.0 switched to SQL search; wildcard and empty-value behaviors changed, so run regression tests after upgrading.
- Use read-only identities, HTTPS, bounded retries, loop detection on tokens, and per-page persistence for reliable automation.

## References

- [Sonatype — Search API](https://help.sonatype.com/en/search-api.html)
- [Sonatype — Pagination](https://help.sonatype.com/en/pagination.html)
- [Sonatype — Assets API](https://help.sonatype.com/en/assets-api.html)
- [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html)
- [Sonatype — Automation](https://help.sonatype.com/en/automation.html)