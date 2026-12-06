# Listing Repositories, Components, and Assets with the Nexus Repository REST API

## 1. Problem Statement: Artifact Inventory via API

A Platform team needs to build a periodic inventory from Sonatype Nexus Repository to answer:

- Which repositories exist on the instance?
- What format and type (hosted/proxy/group) is each repository?
- Which components does a repository contain?
- Which assets belong to each component?
- What path, download URL, size, and checksum does an asset have?
- Can queries continue when results span many pages?
- Why does the API return fewer repositories than shown in the UI?
- How do we avoid confusing a component list with a file list, or vice versa?

The Nexus REST API supports querying these data layers. However, **repository**, **component**, and **asset** are three distinct objects. An accurate inventory requires choosing the right endpoint, filtering by the right repository, following pagination to completion, and recording the instance identity and version.

This lesson belongs to the **API and Automation** chapter in the module on operating Sonatype Nexus Repository to manage, distribute, and govern artifacts across build/release pipelines. The direct topic is **listing repositories, components, and assets**.

After this lesson, you will be able to:

1. Locate the REST API Reference/Swagger tied to your exact Nexus instance.
2. List repositories and explain the scope of the browse permission.
3. List components by repository using the Components API.
4. List assets by repository using the Assets API.
5. Follow pagination using `continuationToken` without skipping pages.
6. Retrieve component/asset details by ID.
7. Distinguish component metadata, asset path, download URL, and checksums.
8. Design inventory scripts with bounds, retries, logging, and error handling.
9. Verify API results against the UI, repository browser, and native clients.
10. Diagnose `401`/`403`/`404`, missing results, and invalid query strings.

> Sample endpoints and responses are based on the current Nexus Repository REST API. APIs and permissions may vary by version, edition, format, and configuration. Before automating production, use the Swagger/API Reference served by the instance itself. Repository names, coordinates, and hostnames in this lesson are examples.

## 2. Distinguishing Repositories, Components, and Assets

### 2.1. Repository

A repository is a logical area that stores or proxies artifacts for a specific format and role.

| Type | Role |
| --- | --- |
| hosted | Stores artifacts published by the organization |
| proxy | Accesses and caches artifacts from upstream |
| group | Provides a single read endpoint aggregating multiple member repositories |

A repository has operational properties such as `name`, `format`, `type`, `URL`, and `attributes`. For proxies, configuration typically includes `remoteUrl`; for groups, configuration includes a member list.

Examples:

~~~text
maven-releases      maven2 / hosted
maven-central       maven2 / proxy
maven-public        maven2 / group
npm-internal        npm / hosted
raw-downloads       raw / group
~~~

Listing repositories answers the question **which repositories on the instance the identity is allowed to browse**. It does not list packages or files inside each repository.

### 2.2. Component

A component is a format-specific package unit. It typically has its own identity and metadata:

| Format | Example Component Identity |
| --- | --- |
| Maven | `groupId`, `artifactId`, `version` |
| npm | package name, version |
| NuGet | package ID, version |
| Docker | image name/tag or manifest identity |
| PyPI | project name, version |
| Raw | May lack package-manager-style component metadata; content consists mainly of path-based assets |

A single Maven component may contain multiple assets, such as a POM, JAR, sources JAR, signatures, or checksum files.

### 2.3. Asset

An asset is an actual stored/served file with a path, ID, download URL, and checksum/size details where supported by the endpoint.

Example component:

~~~text
com.acme:payment-core:4.2.0
~~~

may contain assets:

~~~text
com/acme/payment-core/4.2.0/payment-core-4.2.0.pom
com/acme/payment-core/4.2.0/payment-core-4.2.0.jar
com/acme/payment-core/4.2.0/payment-core-4.2.0-sources.jar
~~~

A component does not necessarily have only one asset. Conversely, an asset does not always belong to a package-format component; Raw assets can be managed directly by path.

### 2.4. General Relationship

~~~mermaid
flowchart TD
  N["Nexus Repository instance"] --> R["Repository"]
  R --> C["Component (if format has a component model)"]
  C --> A1["Asset 1"]
  C --> A2["Asset 2"]
  C --> A3["Asset N"]
  R --> RAW["Raw assets by path"]
~~~

| Inventory Question | Object / API |
| --- | --- |
| Which repositories exist? | Repositories API |
| Which packages/components are in a repository? | Components API or Search API |
| Which files exist and at what paths? | Assets API or Search Assets |
| Which repository/path does this asset belong to? | Asset detail |
| Which files belong to this component? | Component detail |

Never add component counts and asset counts together. One component can have multiple assets; total assets are usually greater than total components.

## 3. Discovering the API for Your Exact Nexus Instance

### 3.1. Using Swagger/OpenAPI on the Instance

Nexus provides its REST API specification at:

~~~text
https://nexus.example.internal/service/rest/swagger.json
~~~

The URL above is an example; substitute the hostname, scheme, and base path matching your deployment. Sonatype documentation notes that Swagger UI can be viewed in Nexus One UI under the API tab or in Classic UI at Settings → System → API. The `nx-settings-read` privilege may be required to open the API UI page; the specification endpoint and individual operations have their own permissions.

Before writing a script:

1. Record the Nexus version/build and deployment type.
2. Open the API tab/Swagger on the instance itself.
3. Search for operations by path or descriptive name.
4. Read query parameters, response schemas, and security requirements.
5. Verify the endpoint exists in that version.
6. Test the request using a read-only account.
7. Archive the reference specification/version alongside your script source code.

See [Sonatype Automation](https://help.sonatype.com/en/automation.html) and [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html).

### 3.2. Online API Reference vs. Instance Swagger

The online Sonatype API Reference is convenient for general lookup. Swagger on the instance is the authoritative source to confirm which APIs are actually exposed on your running build and their exact schemas.

Do not copy a request from an old blog post and assume the endpoint remains unchanged. Nexus Repository 3.81.0 migrated to Jetty 12, enforcing stricter URL parsing; requests with malformed query encoding may return `404` even if they worked in older versions. For example, double quotes in queries must be percent-encoded per RFC 3986 if truly needed, or better yet, omit unnecessary quotes.

### 3.3. Base URL and Paths

Example base URL:

~~~text
https://nexus.example.internal
~~~

API paths typically carry the prefix:

~~~text
/service/rest/v1/
~~~

Primary inventory endpoints:

| Goal | Method and Path |
| --- | --- |
| List repositories | `GET /service/rest/v1/repositories` |
| List full repository settings | `GET /service/rest/v1/repositorySettings` |
| Get repository by name | `GET /service/rest/v1/repositories/{repositoryName}` |
| List components | `GET /service/rest/v1/components` |
| Get component by ID | `GET /service/rest/v1/components/{id}` |
| List assets | `GET /service/rest/v1/assets` |
| Get asset by ID | `GET /service/rest/v1/assets/{id}` |
| Search repositories | `GET /service/rest/v1/search/repositories` |
| Search assets | `GET /service/rest/v1/search/assets` |
| Search asset and download | `GET /service/rest/v1/search/assets/download` |
| Search components/assets | `GET /service/rest/v1/search` |

Official endpoints and schemas: [API Reference](https://help.sonatype.com/en/api-reference.html), [Repositories API](https://help.sonatype.com/en/repositories-api.html), [Components API](https://help.sonatype.com/en/components-api.html), [Assets API](https://help.sonatype.com/en/assets-api.html).

## 4. Listing Repositories

### 4.1. Basic Endpoint

Request:

~~~http
GET /service/rest/v1/repositories
~~~

`curl` example:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --header "Accept: application/json" \
  "https://nexus.example.internal/service/rest/v1/repositories"
~~~

This uses HTTP Basic authentication. Actual authentication depends on the Nexus realm and permitted mechanisms. Never hardcode tokens/passwords in scripts or shell history; retrieve them from a secret store and avoid enabling shell tracing.

The generic endpoint returns the list of repositories that the authenticated user has **browse** permission for. Results typically include `name`, `format`, `type`, `URL`, `size`, and `attributes`. According to documentation, the list maintains stable ordering across queries, though it is not guaranteed alphabetical and this endpoint has no pagination.

### 4.2. Sample Response

~~~json
[
  {
    "name": "maven-central",
    "format": "maven2",
    "type": "proxy",
    "url": "https://nexus.example.internal/repository/maven-central",
    "attributes": {
      "proxy": {
        "remoteUrl": "https://repo1.maven.org/maven2/"
      }
    }
  },
  {
    "name": "maven-releases",
    "format": "maven2",
    "type": "hosted",
    "url": "https://nexus.example.internal/repository/maven-releases",
    "attributes": {}
  },
  {
    "name": "maven-public",
    "format": "maven2",
    "type": "group",
    "url": "https://nexus.example.internal/repository/maven-public",
    "attributes": {}
  }
]
~~~

Actual responses may vary by format/version. Do not assume every repository shares the same `size`/`attributes` fields or that the public URL is reachable from every network segment.

### 4.3. Why Does the API Return Fewer Repositories Than the UI?

The generic list endpoint filters results by the calling identity's browse permissions. If a role can browse only certain repositories, the API will omit the others.

When running an inventory for auditing:
- Use a read-only identity with browse permissions matching the audit scope.
- Do not use an admin account merely to make the list look complete.
- Record the principal and query timestamp in the inventory.
- Clearly document the permission scope if the list might be interpreted as instance-wide.
- Compare against an operator-maintained repository catalog/expected list.

The API list does not prove an instance lacks other repositories if the account cannot browse them.

### 4.4. Retrieving Detailed Repository Configuration

Endpoint:

~~~http
GET /service/rest/v1/repositorySettings
~~~

This endpoint lists repositories with fuller settings than the generic endpoint. However, verify permissions and returned schemas against your instance's Swagger. Use it when configuration inventory is needed, not as a default replacement for all client consumers.

To get details for a single repository by name:

~~~http
GET /service/rest/v1/repositories/{repositoryName}
~~~

To fetch full format/type-specific parameters, the structure is typically:

~~~text
GET /service/rest/v1/repositories/{format}/{type}/{repositoryName}
~~~

Maven group example:

~~~http
GET /service/rest/v1/repositories/maven/group/maven-public
~~~

Format/type-specific responses can include a member list for groups or `remoteUrl` for proxies. Never hardcode a single schema across all formats.

### 4.5. Filtering the Inventory

Once listed, repositories can be grouped by format/type:

| Format | Type | Governance Question |
| --- | --- | --- |
| maven2 | hosted | How many release/snapshot publish targets exist? |
| maven2 | proxy | Which Maven upstreams are configured? |
| maven2 | group | Which groups are consumers using? |
| npm | hosted | Where are internal packages published? |
| docker | proxy | Which upstream image registries are cached? |
| raw | group | Which aggregated read endpoints are exposed? |

If a script only needs name, format, type, and URL, store the minimum required. If remote URLs or member lists are needed, fetch format/type-specific details instead of relying on empty `attributes` fields from the generic endpoint.

## 5. Listing Components in a Repository

### 5.1. Endpoint and Repository Parameter

Request:

~~~http
GET /service/rest/v1/components?repository=maven-central
~~~

Example:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --header "Accept: application/json" \
  "https://nexus.example.internal/service/rest/v1/components?repository=maven-central"
~~~

The `repository` parameter is critical. This endpoint iterates components within a single repository. Specify the exact repository name; do not pass a consumer/group URL if your audit targets individual members.

### 5.2. Component Response

Responses are paginated:

~~~json
{
  "items": [
    {
      "id": "bWF2ZW4tY2VudHJhbDo4ODQ5MWNk",
      "repository": "maven-central",
      "format": "maven2",
      "group": "org.apache.httpcomponents",
      "name": "httpcomponents-client",
      "version": "4.3.5",
      "assets": [
        {
          "downloadUrl": "https://nexus.example.internal/repository/maven-central/org/apache/httpcomponents/httpcomponents-client/4.3.5/httpcomponents-client-4.3.5.jar",
          "path": "org/apache/httpcomponents/httpcomponents-client/4.3.5/httpcomponents-client-4.3.5.jar",
          "id": "asset-id-example",
          "repository": "maven-central",
          "format": "maven2",
          "checksum": {
            "sha1": "example-sha1",
            "md5": "example-md5"
          }
        }
      ]
    }
  ],
  "continuationToken": "opaque-next-page-token"
}
~~~

IDs and checksums are illustrative examples, not usable query values. Fields vary by format. Maven components may contain `group`/`name`/`version`; other formats have their own schemas.

### 5.3. Paginated Component Listing

Responses typically contain:
- `items`: components on the current page.
- `continuationToken`: opaque token to fetch the next page.
- When no more pages remain, `continuationToken` may be absent or empty depending on the response/version.

Never fabricate tokens or assume tokens are page numbers. Pass the exact server-returned token into the next request via the `continuationToken` parameter.

Example:

~~~text
GET /service/rest/v1/components?repository=maven-central
GET /service/rest/v1/components?repository=maven-central&continuationToken=<token>
~~~

Process each page before requesting the next. Scripts should cap maximum pages and items to prevent infinite loops if responses fail or tokens behave anomalously.

### 5.4. Component ID

Component ID is an opaque ID returned by Nexus. Preserve the exact string and apply URL encoding when passing it in a path/query if needed. Never decode, construct, or treat an ID as a computable component coordinate.

Fetch component details:

~~~http
GET /service/rest/v1/components/{id}
~~~

Detail calls return component information and associated assets. Use this to inspect a known component; to inventory an entire repository, use the list endpoint with pagination.

## 6. Listing Assets in a Repository

### 6.1. Basic Endpoint

~~~http
GET /service/rest/v1/assets?repository=maven-central
~~~

Example:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --header "Accept: application/json" \
  "https://nexus.example.internal/service/rest/v1/assets?repository=maven-central"
~~~

The Assets API iterates assets inside a repository. It fits cases needing a per-file inventory rather than just package/component identities.

### 6.2. Sample Asset Response

~~~json
{
  "items": [
    {
      "downloadUrl": "https://nexus.example.internal/repository/maven-central/asm/asm/3.1/asm-3.1.jar",
      "path": "asm/asm/3.1/asm-3.1.jar",
      "id": "asset-id-example",
      "repository": "maven-central",
      "format": "maven2",
      "checksum": {
        "sha1": "example-sha1",
        "md5": "example-md5"
      },
      "contentType": "application/java-archive",
      "fileSize": 43012
    }
  ],
  "continuationToken": "opaque-next-page-token"
}
~~~

Exact fields depend on the asset/format/version. Use only fields published in your running instance's Swagger; do not assume SHA-256 is always present in the response. If SHA-256 is required and absent, download the file or use an appropriate API/metadata source and compute it independently per policy.

### 6.3. How Component Listing and Asset Listing Differ

| Need | Components API | Assets API |
| --- | --- | --- |
| Count packages/versions | Better | Must infer from assets/paths |
| Get Maven group/name/version | Has component metadata | Not the primary focus |
| List individual files | Component with assets, or asset list | Primary purpose |
| Raw repository | Format may lack a Maven-like component model | Suitable for listing assets/paths |
| Checksums/file sizes | Via asset info | Directly in asset schema |
| Standalone files | May not form a component | Yes |

If the goal is a software inventory by package/version, use the Components API. If the goal is reconciling files, paths, checksums, and sizes, use the Assets API. For some formats, both endpoints are useful.

### 6.4. Getting Asset Details

~~~http
GET /service/rest/v1/assets/{id}
~~~

Use the ID returned in the asset list. Detail calls help inspect a known asset. Avoid calling detail for every asset if the list response already supplies the required fields; doing so generates unnecessary request volume.

## 7. Pagination with `continuationToken`

### 7.1. Why Is Pagination Mandatory?

Large repositories can contain tens of thousands or millions of assets. A single response does not represent the entire repository whenever `continuationToken` is present. If a script reads only the first page's `items`, the inventory will silently be incomplete while appearing valid.

Rules:
1. Send the initial request without `continuationToken`.
2. Process all `items`.
3. Read `continuationToken`.
4. If a token exists, send the next request with that token.
5. Repeat until no token remains.
6. Record total item/page counts and completion status.

### 7.2. `curl` Example for Fetching the Next Page

First page:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "https://nexus.example.internal/service/rest/v1/assets?repository=raw-downloads"
~~~

Next page:

~~~bash
curl --fail --silent --show-error --get \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --data-urlencode "repository=raw-downloads" \
  --data-urlencode "continuationToken=$NEXT_TOKEN" \
  "https://nexus.example.internal/service/rest/v1/assets"
~~~

`--data-urlencode` ensures the token is properly query-encoded. Never truncate, edit, or manually URL-decode and re-concatenate tokens.

### 7.3. Python `requests` Pagination Example

~~~python
import os
import time
from typing import Any
import requests

BASE_URL = os.environ["NEXUS_URL"].rstrip("/")
USERNAME = os.environ["NEXUS_USER"]
PASSWORD = os.environ["NEXUS_PASSWORD"]
REPOSITORY = "maven-central"

session = requests.Session()
session.auth = (USERNAME, PASSWORD)
session.headers.update({"Accept": "application/json"})
session.verify = True

def iterate_items(endpoint: str, repository: str, max_pages: int = 10000):
    continuation_token = None
    seen_tokens = set()
    page_count = 0
    item_count = 0

    while True:
        params: dict[str, str] = {"repository": repository}
        if continuation_token:
            if continuation_token in seen_tokens:
                raise RuntimeError("Nexus returned a repeated continuation token")
            seen_tokens.add(continuation_token)
            params["continuationToken"] = continuation_token

        response = session.get(
            f"{BASE_URL}/service/rest/v1/{endpoint}",
            params=params,
            timeout=(10, 60),
        )
        response.raise_for_status()
        payload: dict[str, Any] = response.json()

        items = payload.get("items")
        if not isinstance(items, list):
            raise ValueError("Unexpected Nexus response: items is not a list")

        page_count += 1
        item_count += len(items)

        for item in items:
            yield item

        next_token = payload.get("continuationToken")
        if not next_token:
            break

        if page_count >= max_pages:
            raise RuntimeError("Maximum page limit reached; inventory is incomplete")

        continuation_token = str(next_token)
        time.sleep(0.05)

    print(f"Completed {endpoint}: pages={page_count}, items={item_count}")

if __name__ == "__main__":
    for component in iterate_items("components", REPOSITORY):
        print(component.get("id"), component.get("name"), component.get("version"))

    for asset in iterate_items("assets", REPOSITORY):
        print(asset.get("id"), asset.get("path"), asset.get("downloadUrl"))
~~~

This is a reference skeleton; add an output writer/CSV/JSON, structured logging, and secret manager integration matching your environment. Never print passwords. For large repositories, stream each page to a file or database rather than holding all results in RAM.

### 7.4. Common Pagination Mistakes

- Forgetting to pass `repository` on subsequent page requests.
- Using the wrong parameter name or casing.
- Incrementing a page number instead of using `continuationToken`.
- Failing to encode tokens containing special characters.
- Stopping after the first page.
- Not detecting repeated tokens.
- Reporting `inventory completed` when an intermediate page fails.
- Treating output files as complete when the process aborted mid-run.

Mark an inventory complete only after receiving the final page and recording a successful status. If a middle page fails, securely save a checkpoint/token or re-run the full job per plan; never silently skip pages.

## 8. Search API or List API?

### 8.1. When to Use List

Use the Components API and Assets API when your goal is iterating all components/assets in a specific repository. This suits periodic inventories, count reconciliations, and path audits.

### 8.2. When to Use Search

The Search API suits conditional queries such as finding components by repository/format/group/name/version, assets by repository/path/name, distinct versions of a component, autocomplete suggestions, or finding downloadable assets via the search/download endpoint.

Common endpoints:

~~~text
GET /service/rest/v1/search
GET /service/rest/v1/search/assets
GET /service/rest/v1/search/assets/download
GET /service/rest/v1/search/repositories
GET /service/rest/v1/search/versions
GET /service/rest/v1/search/suggest
~~~

Search responses may paginate with continuation tokens. Check each endpoint's schema in Swagger. Do not treat Search as a full drop-in replacement for list endpoints: criteria and result limits differ.

### 8.3. Search Does Not Equal Download Permission

A user may have permission to search/browse metadata without permission to read artifacts; exact behavior depends on version and privileges. A search hit does not guarantee a client can download the file. If automation only needs metadata, use an identity with appropriate permissions and avoid granting broad read access unnecessarily.

### 8.4. Search Index and Repository Data

Search relies on metadata/indexes and repository format capabilities. If a newly published artifact does not appear in search yet, check upload status, repository browse, metadata/index tasks, and the direct endpoint. Avoid running `rebuild-index` continuously as a default fix; it is an impactful administrative operation and must follow operational guidelines.

## 9. Combining APIs for a Complete Inventory

### 9.1. Repository-Level Inventory

For each repository, record `name`, `format`, `type`, `URL`, `remoteUrl` if proxy, member list if group, querying identity and timestamp, and Nexus version/instance ID if available.

### 9.2. Component-Level Inventory

For each component, record `repository`, `format`, component ID, `group`/`name`/`version` or format-specific identity, list of asset IDs, asset count, and collection timestamp.

Do not assume every format has Maven-style `group`/`name`/`version`. Use format-specific schemas.

### 9.3. Asset-Level Inventory

For each asset, record asset ID, `repository`, `format`, `path`, `downloadUrl`, `contentType` if present, `fileSize` if present, checksum algorithm/value if present, component ID if linked in the response, and `queriedAt`/query identity.

### 9.4. Example Aggregated Output Structure

~~~json
{
  "instance": "nexus-prod-a",
  "nexusVersion": "3.x",
  "queriedAt": "2026-11-30T10:00:00Z",
  "principal": "inventory-readonly",
  "repositories": [
    {
      "name": "maven-releases",
      "format": "maven2",
      "type": "hosted",
      "componentsCount": 120,
      "assetsCount": 310
    }
  ],
  "complete": true
}
~~~

Counts and versions are illustrative only. Set `complete` to `true` only when every repository in scope finished full pagination with zero errors. If the principal can browse only a subset of repositories, document the scope/coverage so it is not mistaken for the entire instance.

## 10. Access Permissions and Protecting the Inventory

### 10.1. Inventory APIs Require Appropriate Privileges

Common requirements:
- Repository list: browse privilege on repositories.
- Component/asset list: metadata/repository read permissions per API and version.
- Detail/download: read or corresponding permissions.
- Repository settings: appropriate management/configuration privileges.
- Search: search privileges may differ from browse/read depending on version.

Never guess permissions from endpoint names. Check security requirements in Swagger and test with a minimally scoped account.

### 10.2. Using a Read-Only Service Identity

Create a dedicated identity for inventory:
- Never use default admin.
- Grant only the browse/read permissions needed for audited repositories.
- Never grant add/edit/delete.
- Never grant repository administration.
- Store credentials in a secret manager.
- Regularly rotate credentials and audit Last Used timestamps.
- Assign a clear owner and schedule.

If a task requires instance-wide coverage, browse permissions must cover every repository in scope. Document that this permission may reveal metadata hidden from ordinary consumers.

### 10.3. Protecting Inventory Output

Inventories can expose internal packages, versions, paths, hostnames, download URLs, and upstreams. Therefore:
- Classify output as internal data.
- Never publish CSV/JSON inventory files to public websites.
- Never include credentials or `Authorization` headers in outputs.
- Restrict retention periods and viewer access.
- Strip query parameters containing secrets if upstream URLs include tokens.
- Exercise caution when sending logs or reports externally.

### 10.4. TLS and Authentication

Use HTTPS and verify certificates against a trust store. Never enable `verify=False`, `curl -k`, or `--insecure` in production to bypass certificate errors. Fix the CA chain, hostname, or reverse proxy certificate instead.

HTTP Basic over TLS still requires secret protection; Bearer tokens are also bearer credentials and must remain secret. The API may return `401` for missing credentials and `403` for insufficient privileges, though reverse proxies/security policies can alter responses. Check logs before concluding.

## 11. Performance and Operating Large Inventories

### 11.1. Reducing Request Volume

- Use list responses whenever they already include the needed fields.
- Avoid calling detail endpoints for every item unnecessarily.
- Query per repository and retain only needed fields.
- Avoid downloading asset binaries solely to build a metadata inventory.
- Schedule runs outside peak build hours for very large repositories.
- Cap concurrency and add delays/backoff based on instance load.

### 11.2. Safe Retries

Retry transient network errors, timeouts, `429`, or `5xx` using exponential backoff and retry limits. Do not endlessly retry `401`/`403`/`404`, as those usually require fixing credentials, permissions, or requests.

When retrying during pagination, avoid duplicate writes or losing continuation state. Deduplicate by `repository + item ID`. Log internal page numbers, token fingerprints (not raw tokens), and retry status; never log continuation tokens if treated as sensitive in your environment.

### 11.3. An Inventory Is a Snapshot, Not a Transaction

Repositories can change while a script paginates: new components are uploaded, assets are deleted, or proxy caches pull new content. API pagination does not inherently provide a transactionally consistent snapshot across an entire repository.

Therefore:
- Record start and end timestamps.
- Do not interpret an inventory as an exact point-in-time state without snapshot guarantees.
- For critical audits, run during quiet windows or repeat/reconcile.
- Store page counts and `complete` status.
- Handle duplicates/missing entries caused by concurrent mutations.

### 11.4. Scheduling and Checkpointing

An operational job can query repositories, fetch components/assets per repository, write to a staging dataset, verify pagination completed, check for anomalous counts, promote staging data to the inventory snapshot, and log job status/timestamps.

If any repository fails, keep the previous good snapshot and mark the new run `incomplete`; never overwrite a valid inventory with a partial list.

## 12. Troubleshooting and Verifying Results

| Symptom | Possible Cause | Verification Method |
| --- | --- | --- |
| `401 Unauthorized` | Missing/wrong credentials, wrong realm or auth scheme | Test auth, inspect identity and realm |
| `403 Forbidden` | Missing browse/read/search privilege | Check effective roles and repositories |
| Repository list omits repos | Identity lacks browse on some repositories | Compare role against expected scope |
| Components returns empty `items` | Empty repo, wrong repository name or format | Check Browse/UI and repository status |
| Assets returns empty `items`, but components exist | Different format/index/permission or API scope | Check component detail and Assets API |
| Only one page returned | Script ignores `continuationToken` | Inspect response token and page count |
| Second page returns `404` | Bad query encoding or mangled token/path | Use params encoder and Swagger |
| `404` after Nexus 3.81 upgrade | Stricter Jetty 12 URL parsing, malformed query | Check RFC 3986/percent-encoding |
| Search misses newly published artifact | Index/metadata not yet updated or wrong search criteria | Direct path, Browse, search params |
| Component count differs from asset count | Multi-asset components or Raw lacks Maven-style component model | Check schema and counting target |
| Checksum field missing | Format/API response omits that field | Check schema; download/compute independently if needed |
| Download URL unreachable from runner | Different hostname/network/reverse proxy | Test route, DNS, and TLS |
| API runs slowly | Large repository, N+1 detail calls, high concurrency | Measure page size, latency, eliminate N+1 calls |
| Inventory shifts mid-pagination | Concurrent writes/deletes during scan | Record timestamps, re-run and reconcile |
| JSON parse error | Proxy returned HTML login/error or non-JSON response | Log status/content-type without secrets |

### 12.1. Isolation Procedure

1. Confirm base URL, Nexus version, and endpoint presence in Swagger.
2. Send a small request with the read-only identity.
3. Inspect HTTP status and `Content-Type`.
4. Verify repository name and browse/read permissions.
5. Process one page and inspect `continuationToken`.
6. Compare results against Browse/API UI or a known asset URL.
7. If Search differs from List, inspect indexes and criteria.
8. If errors occur only on page 2+, inspect URL encoding/token handling.
9. Record final status, page/item counts, and repository scope.
10. Mark inventory `complete` only when all repositories in scope succeed.

### 12.2. Never Mask Errors in Scripts

Never write scripts that merely log a warning and exit `0` when a repository query fails. Inventory jobs should report explicit statuses:
- `complete`: every repository in scope finished through the final page.
- `partial`: one or more repositories errored or were skipped.
- `failed`: no reliable inventory could be determined.
- `empty`: valid repository verified to contain zero items.

Distinguish an empty repository from a failed request.

## 13. Lab: Building a Repository/Component/Asset Inventory

### 13.1. Lab Scenario

The Nexus lab contains:

~~~text
maven-releases (hosted)
maven-central (proxy)
maven-public (group)
npm-internal (hosted)
raw-downloads (group)
~~~

Create an `inventory-readonly` identity with only browse/read permissions matching the lab scope. Never use an administrator account for the lab.

### 13.2. Part A — Repository List

1. Send `GET /service/rest/v1/repositories`.
2. Record `name`, `format`, `type`, `URL`.
3. Fetch detailed settings for proxies and groups.
4. Record `remoteUrl`/member list if returned by the API.
5. Test with an identity lacking browse on one repository to observe how result scope changes.
6. Explicitly document which repositories the inventory covers.

### 13.3. Part B — Components

1. Choose `maven-central`.
2. Call the Components API with the `repository` parameter.
3. Save the first page's `items`.
4. Pass `continuationToken` and iterate until the final page.
5. Save component ID, group/name/version, and asset summary.
6. Call component detail for one representative ID.
7. Verify component counts are not confused with asset counts.

### 13.4. Part C — Assets

1. Call the Assets API for `maven-central`.
2. Loop through all `continuationToken` pages.
3. Record asset ID, repository, path, `downloadUrl`, checksums, and size if present in the response.
4. Call asset detail for one representative asset.
5. Repeat for `raw-downloads`.
6. Compare asset counts against component counts and explain the difference.

### 13.5. Part D — Search and Reconciliation

1. Search for a component by known Maven coordinates using the Search API.
2. Search for assets by repository/path.
3. Compare search results against Components/Assets lists.
4. Pick a `downloadUrl`, check HTTP status and access permissions.
5. Note when search and list differ due to scope, indexing, or update timing.

### 13.6. Part E — Error Testing

In the lab:
- Use wrong credentials to observe `401`.
- Use an identity lacking privileges to verify `403`.
- Pass an invalid repository name.
- Omit `continuationToken` on page two and observe missing/duplicate data in the script.
- Simulate a timeout or disconnect after one page.
- Ensure the job does not report `complete` before reaching the final page.
- Check query encoding behavior on your Nexus version.

Never alter production permissions or delete production repositories to induce errors.

### 13.7. Evidence Sheet

~~~text
Nexus URL / version:
Principal / role:
Inventory scope:
Repository endpoint:
Repository count:
Repository names and formats:
Component endpoint:
Component repository:
Component pages:
Component item count:
Asset endpoint:
Asset repository:
Asset pages:
Asset item count:
Continuation completed:
Representative component ID:
Representative asset ID:
Asset path/download URL:
Checksum/size fields:
Search cross-check:
HTTP status:
Permission negative test:
Partial/failed repository:
Snapshot start/end time:
Complete flag:
Reviewer/owner:
~~~

### 13.8. Acceptance Checklist

| Item | Passing Evidence |
| --- | --- |
| Exact instance API | Swagger/version verified |
| Repository inventory | Includes name/format/type/URL and identity scope |
| Browse scope | Understands repository list is filtered by permissions |
| Component inventory | Queried by repository with component identities |
| Asset inventory | Includes path/downloadUrl/ID and supported fields |
| Pagination | Iterated to final page via `continuationToken` |
| ID usage | Detail calls use IDs from responses |
| Component/asset distinction | Able to explain one-to-many relationship |
| Search cross-check | Search and list results compared |
| Least privilege | Inventory identity has no write/delete rights |
| Error handling | `401`/`403`/`404`, timeouts, and partial states logged |
| Output integrity | No tokens/passwords; incomplete runs not marked complete |
| Repeatability | Includes Nexus version, timestamp, and script revision |

## 14. Self-Check Questions

1. How do repositories, components, and assets differ?
2. Why might the repository list endpoint return only repositories the identity can browse?
3. Which endpoint lists components and which query parameter is required?
4. Which endpoint lists assets?
5. What assets can a single Maven component contain?
6. How does a Raw repository differ from a Maven repository in its component model?
7. What does `continuationToken` mean and why must you never fabricate tokens?
8. Why can a script that reads only the first page produce a wrong inventory without throwing an error?
9. When should you use the Components API versus the Assets API?
10. Where do detail endpoints obtain component IDs or asset IDs?
11. How does the Search API differ in purpose from list endpoints?
12. Why does HTTP `200` from search not prove a consumer can download the artifact?
13. What did Nexus 3.81 change regarding URL parsing?
14. How do you document an inventory run under limited permissions without claiming instance-wide completeness?
15. Why does an inventory need `complete`/`partial`/`failed` states instead of merely saving an output file?

**Completion criteria:** The learner can use the Nexus REST API to list repositories, components, and assets; understands repository scope and browse permissions; iterates full pagination via `continuationToken`; captures IDs/paths/download URLs/checksums matching the real schema; and produces inventories with error handling, credential protection, documented scope, and verifiable completion states.