# Uploading Components by API-Supported Format

## 1. Overview

In build and release pipelines, artifacts are produced by many tools: Maven produces JAR/POM files, npm produces package tarballs, NuGet produces NUPKGs, PyPI produces wheels or source distributions, Helm packages charts, and Raw stores arbitrary release files. Sonatype Nexus Repository provides a REST API to automate many operations, including uploading components to hosted repositories.

Before writing scripts, you must understand that **there is no single upload schema shared across all formats**. The general component upload endpoint accepts multiple formats, but multipart field names, required metadata, and allowed asset counts depend on the format. Some formats require dedicated protocols/clients and cannot be replaced by POSTing an arbitrary file.

This lesson belongs to the **API and Automation** chapter of the module on operating Sonatype Nexus Repository to manage, distribute, and govern artifacts in build/release pipelines. It focuses on looking up the upload schema from the exact instance, choosing the right upload method, sending metadata and files, verifying permissions, validating components after upload, and handling errors.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish the Components REST API, HTTP PUT by repository path, and format-specific clients.
2. Look up the upload formats and fields supported by an actual Nexus instance.
3. Send `multipart/form-data` with the correct fields for Maven, NuGet, npm, PyPI, Helm, Raw, and Composer.
4. Identify when to use the Maven deploy plugin, npm CLI, Docker CLI, Twine, or NuGet CLI.
5. Grant least-privilege upload permissions on hosted repositories.
6. Verify HTTP responses, components, assets, checksums, and re-downloadability.
7. Handle `400`/`401`/`403`/`404`/`405`/`409`/`413`/`415` errors systematically.

> **Scope:** This lesson uses Nexus Repository 3 self-hosted. Supported formats and fields may vary by version and edition. Check the Swagger/OpenAPI spec bundled with your instance before putting scripts into production. Examples use HTTPS and credentials retrieved from a secret manager; never use admin credentials.

## 2. Choosing the Right Upload Method

Nexus offers three primary ways to push artifacts into a repository:

| Method | How It Works | When to Use | Examples |
|---|---|---|---|
| Components REST API | POST `multipart/form-data` to the component upload endpoint; fields depend on format | Format supports Components API upload and requires CI orchestration | Maven, npm, NuGet, PyPI, Helm, Raw, Composer, and other published formats |
| HTTP PUT by repository path | PUT a file directly to an artifact path in a hosted repository | Format supports direct file upload by path | Maven 2, Yum, Raw |
| Format-specific client | Ecosystem-defined publish protocol | Format requires a dedicated protocol/client or metadata/signing/index updates | Maven/Gradle, npm, Docker, Twine, NuGet CLI, gem |

Do not pick an HTTP method out of habit. Maven can use the Maven Deploy Plugin or Components API; Raw can use Components API or HTTP PUT; npm/NuGet require registry protocols/clients; Docker push uses Registry HTTP API V2 with manifest and blob uploads. The Components API is not a Docker image push API.

Sonatype explicitly notes that simple HTTP PUT by repository path suits certain formats such as Maven 2, Yum, and Raw; NuGet, npm, and Docker do not support this simple PUT approach. Sonatype recommends preferring official format-specific clients when uploading.

~~~mermaid
flowchart TD
    A["Have artifact to publish"] --> B["Identify hosted repository and format"]
    B --> C["Check instance OpenAPI / upload-specs"]
    C --> D{"Does format support Components API?"}
    D -->|"Yes"| E["POST multipart/form-data"]
    D -->|"No or needs dedicated protocol"| F{"Does format support path PUT?"}
    F -->|"Yes"| G["HTTP PUT to repository path"]
    F -->|"No"| H["Use standard format client"]
    E --> I["Check response"]
    G --> I
    H --> I
    I --> J["GET component/assets and download verify"]
~~~

## 3. Preparing Before Calling the API

### 3.1. Identifying the Target Repository

Component uploads are exclusively for **hosted repositories**. Proxy repositories pull components from upstream and group repositories aggregate members for reading; they are not normal upload targets.

Examples:

~~~text
Nexus base URL:
https://nexus.example.com

Maven hosted:
https://nexus.example.com/repository/maven-releases/

Components API:
https://nexus.example.com/service/rest/v1/components?repository=maven-releases
~~~

The repository name in the query parameter is the repository ID configured in Nexus. The repository must exist, match the format, and allow uploads.

### 3.2. Using a Dedicated Publisher Identity

Create a service identity for the publish pipeline. The Components upload API or UI upload may require the `nx-component-upload` privilege; repository content permissions should be restricted to the exact format, repository, and action per your instance's documentation. For HTTP PUT or client-specific protocols, check the repository-view privileges required for `add`/`edit` operations.

Never use `nx-admin` to test uploads. For a pipeline publishing only to `maven-releases`, the role should not have write access to all repositories or permission to edit repository configuration.

Example permission scope:

~~~text
Identity: ci-payments-publisher
Purpose: Publish Payments release
Target: maven-releases (hosted)
Required: component upload/add privilege in this repository
Not required: nx-admin, repository-admin wildcard, delete
~~~

Exact privilege names depend on the operation type and version. Read Sonatype's upload requirements and test actual API authorization. If UI uploads require additional privileges compared to the API endpoint, do not assume both paths share the exact same permission set.

### 3.3. Storing Credentials

Use HTTPS and retrieve username/token/password from the CI secret store:

~~~bash
export NEXUS_URL="https://nexus.example.com"
export NEXUS_USER="$CI_NEXUS_USER"
export NEXUS_TOKEN="$CI_NEXUS_TOKEN"
~~~

These variables are illustrative names only. Never commit tokens to scripts, print environment variables, enable shell tracing around credential commands, or save rendered config files as build artifacts. If using Nexus service account tokens, check whether the format/client supports Basic or Bearer.

## 4. Looking Up Upload Schemas from the Exact Nexus Instance

Web documentation and OpenAPI schemas can differ across releases. Nexus serves its OpenAPI JSON from the instance itself:

~~~text
https://nexus.example.com/service/rest/swagger.json
~~~

Swagger UI is typically located in the API section of Settings/System or the API tab in the newer UI. Viewing the API UI may require `nx-settings-read`; the published OpenAPI JSON endpoint does not require that privilege per the Automation docs.

### 4.1. Looking Up Upload Specs

The Nexus REST API currently provides endpoints to read upload field specifications:

~~~http
GET /service/rest/v1/formats/upload-specs
GET /service/rest/v1/formats/{format}/upload-specs
~~~

Example reading specs for Maven:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_URL/service/rest/v1/formats/maven2/upload-specs"
~~~

If endpoints or responses differ in your release, inspect `swagger.json` and use the routes exposed by the instance. Never guess format keys from UI labels; the API format key might be `maven2`, `npm`, `nuget`, `pypi`, `raw`, or another name defined in OpenAPI.

### 4.2. Reading the Upload Form Schema

Each schema specifies multipart field names, data types (string/boolean/file), required vs. optional fields, component metadata, the number of assets per component, and per-asset field naming rules.

Never rename fields arbitrarily. For example, `nuget.asset` is not interchangeable with `asset`, `npm.asset`, or `raw.asset1`; `maven2.asset1.extension` must match its corresponding file.

### 4.3. Limitations of the Components API

The Components API handles only the formats supported by the endpoint. Field lists in the Components API documentation may cover Maven, APT, Composer, Helm, npm, NuGet, PyPI, R, Raw, RubyGems, and other formats depending on the release. Formats such as Docker images generally require dedicated protocols/clients.

Never equate "repository format exists in Nexus" with "format has an upload spec in the Components API." Always verify `upload-specs` and the specific endpoint operation.

## 5. Structure of the Components API

Current component upload endpoint:

~~~http
POST /service/rest/v1/components?repository={repository-name}
Content-Type: multipart/form-data
~~~

A component may hold one or more assets depending on the format. The multipart upload can contain component-describing fields and asset files.

Maven example:

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --request POST \
  "$NEXUS_URL/service/rest/v1/components?repository=maven-releases" \
  --form "maven2.groupId=com.acme.payments" \
  --form "maven2.artifactId=payments-client" \
  --form "maven2.version=2.4.1" \
  --form "maven2.generate-pom=true" \
  --form "maven2.packaging=jar" \
  --form "maven2.asset1=@./target/payments-client-2.4.1.jar" \
  --form "maven2.asset1.extension=jar"
~~~

On a successful upload, the Components API typically returns `204 No Content`; an empty response body is the documented success behavior. Do not demand a JSON response body and assume failure when none arrives. After `204`, search for the component and inspect assets to verify.

`--fail-with-body` requires a curl version supporting this flag. On older curl versions, use `--fail` and check HTTP status via `--write-out`.

## 6. Uploading Maven Components

### 6.1. Maven Coordinates and Assets

A Maven component is identified by `groupId`, `artifactId`, and `version`. A component may contain multiple assets, such as JAR, POM, and sources JAR. In the Components API, fields use the `maven2.` prefix:

| Field | Required? | Meaning |
|---|---|---|
| `maven2.groupId` | Yes, if no POM is sent | Group ID |
| `maven2.artifactId` | Yes, if no POM is sent | Artifact ID |
| `maven2.version` | Yes, if no POM is sent | Version |
| `maven2.generate-pom` | No | Ask Nexus to generate a minimal POM |
| `maven2.packaging` | No | Packaging type |
| `maven2.assetN` | At least one | Binary file or POM |
| `maven2.assetN.extension` | Yes | Extension of the corresponding asset |
| `maven2.assetN.classifier` | No | Classifier such as `sources`/`javadoc` |

If a POM is uploaded, Nexus can parse `groupId`, `artifactId`, and `version` from the POM. Never send coordinates conflicting with the POM. A single call can upload multiple assets using `asset1`, `asset2`, etc., per schema.

### 6.2. Uploading a JAR and Letting Nexus Generate the POM

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --request POST \
  "$NEXUS_URL/service/rest/v1/components?repository=maven-third-party" \
  --form "maven2.generate-pom=true" \
  --form "maven2.groupId=com.acme.vendor" \
  --form "maven2.artifactId=legacy-client" \
  --form "maven2.version=1.8.0" \
  --form "maven2.packaging=jar" \
  --form "maven2.asset1=@./dist/legacy-client-1.8.0.jar" \
  --form "maven2.asset1.extension=jar"
~~~

Use this approach when you only have a binary file and your organization assigns its own coordinates. The Nexus-generated POM is minimal based on submitted data; it cannot replace a full POM if packages need dependency metadata, licenses, SCM, or build details.

### 6.3. Uploading POM and JAR Together

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_URL/service/rest/v1/components?repository=maven-releases" \
  --form "maven2.generate-pom=false" \
  --form "maven2.asset1=@./pom.xml" \
  --form "maven2.asset1.extension=pom" \
  --form "maven2.asset2=@./target/payments-client-2.4.1.jar" \
  --form "maven2.asset2.extension=jar"
~~~

Nexus reads coordinates from the POM and stores assets following Maven layout. For standard release pipelines, the Maven Deploy Plugin or Gradle publish is usually more suitable than building multipart requests manually because the client manages metadata, snapshots, and deployment semantics.

### 6.4. Using Maven Deploy Plugin

~~~bash
mvn deploy:deploy-file \
  -DgroupId=com.acme.payments \
  -DartifactId=payments-client \
  -Dversion=2.4.1 \
  -Dpackaging=jar \
  -DgeneratePom=true \
  -DrepositoryId=nexus-releases \
  -Durl="$NEXUS_URL/repository/maven-releases/" \
  -Dfile=./target/payments-client-2.4.1.jar
~~~

`repositoryId` must match the `id` in the `<server>` section of Maven's `settings.xml`; it is not the Nexus repository ID. `url` is the hosted repository URL. Credentials should reside in a temporary `settings.xml` injected by the CI secret store.

For SNAPSHOTs, use Maven's deploy mechanism so timestamp/build-number metadata is generated properly per format. Never replace snapshots by manually PUTting timestamped files without updating the corresponding metadata.

## 7. Uploading npm, NuGet, PyPI, Helm, and Composer

### 7.1. npm

The Components API accepts a package file via the `npm.asset` field:

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_URL/service/rest/v1/components?repository=npm-hosted" \
  --form "npm.asset=@./dist/acme-payments-2.4.1.tgz"
~~~

The package tarball must contain valid package metadata such as `package.json`. For standard development workflows, `npm publish` is a more natural client because it understands the npm registry protocol, metadata, and tags:

~~~bash
npm publish ./ \
  --registry="$NEXUS_URL/repository/npm-hosted/"
~~~

The client must configure authentication according to the npm version and Nexus policy. Never commit `.npmrc` containing tokens. Before using the Components API, verify Nexus version/format support and required metadata fields.

### 7.2. NuGet

The Components API accepts a NUPKG via the `nuget.asset` field:

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_URL/service/rest/v1/components?repository=nuget-hosted" \
  --form "nuget.asset=@./artifacts/Acme.Payments.2.4.1.nupkg"
~~~

NuGet packages are self-contained with `.nuspec` metadata, Package ID, and Version. Use `dotnet nuget push` or NuGet CLI for standard publishing flows:

~~~bash
dotnet nuget push ./artifacts/Acme.Payments.2.4.1.nupkg \
  --source "https://nexus.example.com/repository/nuget-hosted/index.json" \
  --api-key "$NUGET_API_KEY"
~~~

Nexus authentication/API keys depend on the NuGet API-Key Realm and client; never use a `nuget.org` API key against Nexus. NuGet CLI and `dotnet` CLI differ slightly in how API keys are configured. Check your Nexus instance's NuGet documentation.

### 7.3. PyPI

The Components API accepts a wheel or source archive via the `pypi.asset` field:

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_URL/service/rest/v1/components?repository=pypi-hosted" \
  --form "pypi.asset=@./dist/acme_payments-2.4.1-py3-none-any.whl"
~~~

For standard publishing, use Twine:

~~~bash
python -m build
python -m twine check dist/*
python -m twine upload \
  --repository-url "$NEXUS_URL/repository/pypi-hosted/" \
  dist/*
~~~

Verify project name/version against metadata inside the wheel/sdist. Never construct PyPI file URL paths manually like Raw; clients and the Simple API require standard metadata.

### 7.4. Helm

The Components API accepts a chart archive via the `helm.asset` field:

~~~bash
helm package ./charts/payments

curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_URL/service/rest/v1/components?repository=helm-hosted" \
  --form "helm.asset=@./payments-2.4.1.tgz"
~~~

Chart metadata in `Chart.yaml` must have valid `name`/`version`. If using provenance, check `.prov` files and companion upload support in your release's schema. For OCI Helm, use `helm registry login` and `helm push oci://...`; OCI charts and traditional Helm chart repositories are two different workflows.

### 7.5. Composer

According to Sonatype documentation, the Components API supports Composer uploads starting in Nexus 3.95.0. Each request accepts one `.zip` or `.tar.gz` package archive, using fields named `asset` and `version` (if `composer.json` lacks a version). Do not add a `composer.` prefix to these two fields.

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_URL/service/rest/v1/components?repository=composer-hosted" \
  --form "asset=@./dist/acme-payments-2.4.1.zip"
~~~

If `composer.json` does not contain a version, add the multipart field `version=2.4.1`. If the request provides `version` and `composer.json` also defines `version`, both values must match exactly.

## 8. Uploading Multiple Raw Assets in One Request

Raw supports multiple files in a single component upload request. Fields:

| Field | Required | Meaning |
|---|---|---|
| `raw.directory` | Yes | Target directory in the repository |
| `raw.assetN` | At least one | File to upload |
| `raw.assetN.filename` | Yes | Destination filename for the corresponding asset |

Example:

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_URL/service/rest/v1/components?repository=raw-releases" \
  --form "raw.directory=payments/2.4.1" \
  --form "raw.asset1=@./dist/payments-api-linux-amd64.tar.gz" \
  --form "raw.asset1.filename=payments-api-linux-amd64.tar.gz" \
  --form "raw.asset2=@./dist/payments-api.sha256" \
  --form "raw.asset2.filename=payments-api.sha256"
~~~

Raw lacks standardized package metadata. Paths and filenames are pipeline conventions; store a manifest/checksum alongside files if downloaders need to verify version, platform, and integrity.

HTTP PUT is another option for Raw when the path is known upfront:

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --upload-file ./dist/payments-api-linux-amd64.tar.gz \
  "$NEXUS_URL/repository/raw-releases/payments/2.4.1/payments-api-linux-amd64.tar.gz"
~~~

Do not upload to the same path repeatedly if the repository's versioning/deployment policy forbids overwrites; use a new version or immutable path.

## 9. Formats Requiring Dedicated Clients or Protocols

The Components API and HTTP PUT do not cover every format. Examples:

| Format | Appropriate Client/Protocol | Why |
|---|---|---|
| Docker | Docker/Podman CLI, Registry HTTP API V2 | Push consists of blob uploads, manifests, tags/digests; not a single file |
| Standard Maven builds | Maven Deploy Plugin or Gradle | Manages coordinates, metadata, and snapshot semantics automatically |
| Standard npm publish | npm CLI | Registry protocol updates package metadata/tags |
| Standard NuGet publish | NuGet CLI/`dotnet` CLI | NuGet client handles push protocol and authentication |
| Standard PyPI publish | Twine | Uploads via the PyPI upload protocol |
| RubyGems | `gem push` or Components API if supported by schema | Client understands gem metadata and credentials |
| Cargo/Conan/OCI/Git LFS | Format-specific client/protocol | Uses indexes, registry APIs, or specialized content transfers |

Never manually upload Docker manifests/layers via the Components API. With Docker, the client calls the registry endpoint by host/port/path and sends multiple requests in the push flow; use credentials and connectors matching your Nexus Docker configuration.

Sonatype Support also notes that lists of format clients are not exhaustive. Check official client guides and corresponding CLI Usage pages before writing custom HTTP uploads.

## 10. HTTP PUT by Repository Path

Some formats allow direct asset uploads using HTTP PUT to:

~~~text
PUT /repository/{repository-id}/{path-of-file}
~~~

Maven example:

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --upload-file ./target/payments-client-2.4.1.jar \
  "$NEXUS_URL/repository/maven-releases/com/acme/payments/payments-client/2.4.1/payments-client-2.4.1.jar"
~~~

The path must conform to Maven repository layout. Uploading a lone JAR does not guarantee complete POM/dependency metadata; if a full component is needed, upload the POM and related artifacts, or use the Maven deploy plugin.

Raw PUT:

~~~bash
curl --fail-with-body --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --upload-file ./release-notes.pdf \
  "$NEXUS_URL/repository/raw-releases/docs/2.4.1/release-notes.pdf"
~~~

PUT for Yum/RPM must follow repository layout and metadata rules. After uploading an RPM, `repodata` metadata may need to be generated/updated via the appropriate workflow/rebuild task; do not assume uploading one RPM file makes all repository metadata ready.

**Do not use simple PUT for NuGet/npm/Docker.** When a format's client/API requires a different protocol, a successful file PUT to an arbitrary path will not generate the index/package metadata ecosystem clients need to find the artifact.

## 11. Verifying Upload Results

### 11.1. Checking HTTP Status

A successful Components API call typically returns `204 No Content`. The response file may be empty; do not rely solely on curl's output body:

~~~bash
curl --silent --show-error \
  --output ./upload-response.txt \
  --write-out "HTTP %{http_code}\n" \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --request POST \
  "$NEXUS_URL/service/rest/v1/components?repository=raw-releases" \
  --form "raw.directory=healthcheck" \
  --form "raw.asset1=@./healthcheck.txt" \
  --form "raw.asset1.filename=healthcheck.txt"
~~~

In CI, fail the job if the status is outside the expected success set. Response files and logs must never contain authorization headers.

### 11.2. Looking Up the Component via REST API

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  "$NEXUS_URL/service/rest/v1/components?repository=maven-releases"
~~~

The list components API paginates using a continuation token. Sonatype documentation notes a default of 100 items per page as of Nexus 3.74.0; responses include a `continuationToken` field when more pages remain. Inventory scripts must loop until no token remains rather than assuming a single `GET` returns everything.

Get component by ID:

~~~http
GET /service/rest/v1/components/{id}
~~~

The response can show `repository`, `format`, `group`/`name`/`version`, and the asset list. Each asset includes path, download URL, checksum, content type, file size, and other format-specific metadata.

### 11.3. Verifying Integrity

After uploading:

1. Find the component by repository and coordinates/package ID/version.
2. Verify all expected assets appeared.
3. Verify path, extension/classifier, file size, and checksum.
4. Download the asset using its download URL or repository URL.
5. Compare its SHA-256 against the pre-upload artifact.
6. If the package has a signature/provenance, verify the signature per trust policy.

SHA-256 example:

~~~bash
sha256sum ./dist/payments-api-linux-amd64.tar.gz
sha256sum ./downloaded/payments-api-linux-amd64.tar.gz
~~~

Checksums are only meaningful when the reference value comes from an independent trusted source or verified build artifact. Fetching a checksum from a potentially spoofed response alone does not prove publisher integrity.

### 11.4. Verifying via the Ecosystem Client

After the API reports success, use Maven to resolve coordinates, `npm view`/`install`, `dotnet restore`, `pip install`, `helm search`/`pull`, or download the Raw file and compare checksums. This validates both the data plane and the metadata/indexes real clients consume.

## 12. Common Errors and Troubleshooting

| HTTP / Symptom | Common Cause | Resolution |
|---|---|---|
| `400 Bad Request` | Missing required field, wrong field name, coordinates mismatch POM, invalid file metadata | Check `upload-specs` for format and verify multipart fields |
| `401 Unauthorized` | Missing/invalid credentials, wrong Basic/Bearer token usage | Check auth scheme, realm, and secret |
| `403 Forbidden` | Missing component upload/add privilege or denied repository access | Check effective role and target hosted repository |
| `404 Not Found` | Wrong repository ID, API path, context path, or query parameter | Check URL and instance OpenAPI |
| `405 Method Not Allowed` | PUT/POST unsupported by endpoint/format | Use Components API or appropriate format-specific client |
| `409 Conflict` | Component/version already exists or format forbids duplicates | Bump version or follow immutable release policy |
| `413 Payload Too Large` | Reverse proxy/load balancer upload body size limit | Adjust limits at the right layer and ensure streaming/timeouts |
| `415 Unsupported Media Type` | Request is not `multipart/form-data` or client sent wrong content type | Let curl/client generate multipart boundary; never set multipart header without boundary |
| `422` or validation error | Invalid metadata/extension/version for format | Check archive file and schema |
| `204` but component not visible | Checking wrong repository/filter, multi-asset component, or index delay | `GET` component/list, Browse, and asset path |
| JAR downloads, but Maven cannot resolve | Missing POM/metadata or wrong layout | Upload POM/correct coordinates or use Maven client |
| Single-file curl upload of Docker image fails | Docker push is a multi-step Registry API, not component upload | Use `docker`/Podman client |
| Upload blocked at reverse proxy | Body size, timeout, or request buffering | Check proxy limits and upload route |
| HTTP 400 after Nexus upgrade | URL query violates RFC 3986 or malformed request | Use unquoted queries or proper percent-encoding |

### 12.1. URL Parsing Note on Nexus 3.81+

Nexus Repository 3.81 uses Jetty 12 and enforces stricter URL parsing than earlier versions. Quoted query parameters must be percent-encoded per RFC 3986; for example, pass repository names as `repository=maven-releases` without wrapping query values in quotes. Non-compliant requests may receive `404` even if accepted previously.

### 12.2. Do Not Handle Version Conflicts via Arbitrary Overwrites

Release artifacts should be immutable. If a component/version already exists, verify whether the package has identical bytes/metadata, check deployment policy, bump the version for new builds, and only redeploy if explicitly approved by policy. Never delete an old component to bypass a conflict without knowing which consumers depend on it.

## 13. Integrating the Upload API into CI/CD

### 13.1. Sample Pipeline

~~~mermaid
flowchart TD
    BUILD["Build artifact"] --> VALIDATE["Validate name/version/file"]
    VALIDATE --> CHECKSUM["Compute checksum"]
    CHECKSUM --> AUTH["Load publisher secret"]
    AUTH --> UPLOAD["POST Components API or format client"]
    UPLOAD --> STATUS["Check HTTP status"]
    STATUS --> QUERY["GET component/assets"]
    QUERY --> DOWNLOAD["Download verification"]
    DOWNLOAD --> COMPARE["Compare SHA-256"]
    COMPARE --> SUCCESS["Publish job success"]
    STATUS -->|"Error"| FAIL["Fail job and retain redacted diagnostics"]
    COMPARE -->|"Mismatch"| FAIL
~~~

### 13.2. PowerShell 7 Sample for Raw Components API

PowerShell 7 supports multipart uploads via the `-Form` parameter:

~~~powershell
$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($env:NEXUS_URL) -or
    [string]::IsNullOrWhiteSpace($env:NEXUS_USER) -or
    [string]::IsNullOrWhiteSpace($env:NEXUS_TOKEN)) {
    throw "Nexus URL or publisher credentials are missing."
}

$filePath = (Resolve-Path ".\dist\release-notes.pdf").Path
$uri = "$($env:NEXUS_URL.TrimEnd('/'))/service/rest/v1/components?repository=raw-releases"
$pair = "{0}:{1}" -f $env:NEXUS_USER, $env:NEXUS_TOKEN
$bytes = [Text.Encoding]::ASCII.GetBytes($pair)
$basic = [Convert]::ToBase64String($bytes)
$headers = @{ Authorization = "Basic $basic" }
$form = @{
    "raw.directory" = "payments/2.4.1"
    "raw.asset1" = Get-Item $filePath
    "raw.asset1.filename" = "release-notes.pdf"
}

try {
    $response = Invoke-WebRequest -Uri $uri -Method Post -Headers $headers -Form $form
    if ([int]$response.StatusCode -ne 204) {
        throw "Unexpected upload status: $($response.StatusCode)"
    }
}
finally {
    $headers = $null
    $basic = $null
    $pair = $null
    $bytes = $null
}
~~~

This snippet targets PowerShell 7; Windows PowerShell 5.1 lacks the same `-Form` parameter. Use `curl.exe` or `.NET HttpClient` multipart content if runners are still on 5.1. Ensure debug logging does not record request headers.

### 13.3. Bash/curl Sample

~~~bash
#!/usr/bin/env bash
set -euo pipefail
set +x

: "${NEXUS_URL:?NEXUS_URL is required}"
: "${NEXUS_USER:?NEXUS_USER is required}"
: "${NEXUS_TOKEN:?NEXUS_TOKEN is required}"

artifact="./dist/release-notes.pdf"
test -f "$artifact"

status="$(
  curl --silent --show-error \
    --output /tmp/nexus-upload-response.txt \
    --write-out '%{http_code}' \
    --user "$NEXUS_USER:$NEXUS_TOKEN" \
    "$NEXUS_URL/service/rest/v1/components?repository=raw-releases" \
    --form "raw.directory=payments/2.4.1" \
    --form "raw.asset1=@$artifact" \
    --form "raw.asset1.filename=release-notes.pdf"
)"

case "$status" in
  204) printf '%s\n' "Component upload accepted" ;;
  *)   printf 'Nexus upload failed: HTTP %s\n' "$status" >&2; exit 1 ;;
esac
~~~

In real systems, create a temporary directory readable only by the owner, clean up response files after processing, and retain credential-redacted logs. Never log full curl verbose output when it may include authorization headers.

### 13.4. Separating Build and Publish

The build job only produces and validates artifacts. The publish job receives the publisher token through a protected environment and runs only after version checks, approvals, signatures, and tests pass. Never expose publisher tokens to pull requests from forks or workflows executing untrusted code.

## 14. Managing Versions, Checksums, and Metadata

Before uploading, verify that the target repository is hosted and matches the format; package ID/name/group/version follow conventions; extension/classifier match the content; the archive is readable; the version does not exist yet or deployment policy allows it; and checksums/signatures/provenance exist if required by release policy.

After uploading, record component ID, asset ID, path, download URL, checksum, uploader, timestamp, file size, and repository. Exact fields vary by format; never assume every component has GAV coordinates or a single file.

With Maven, a component can have POM, JAR, sources/Javadoc, and classifiers. With npm/NuGet/PyPI, package metadata resides inside the archive. With Raw, paths are the primary structure. With Docker, use manifest digests and layer blobs; the Components API does not replace the Registry API.

### 14.1. Idempotency

`POST` upload is not automatically idempotent across all formats. Resending the same request may be rejected because the component/version already exists or interact with redeploy policies.

1. Identify the artifact by package coordinates/version or release ID.
2. Search/`GET` to check existence prior to uploading if required by workflow.
3. Compare checksums if the version already exists.
4. If bytes are identical, handle per policy (skip/verify).
5. If bytes differ, fail the release and investigate; never overwrite silently.

Never treat HTTP retries as safe when an upload may have finished on the server while the response was lost. Query the component/version and checksum before retrying.

## 15. Lab: Upload, Verify, and Troubleshoot

### Prerequisites

- Approved Nexus staging or lab instance.
- Hosted repository created in the matching format.
- Publisher identity restricted to that repository.
- A test package/new version.
- `curl` and the corresponding standard client.

### Step 1 — Inspect the Schema

Read `swagger.json` from Nexus. Look up the Components API and `upload-specs` for the format. Record required fields, file fields, metadata fields, and endpoint.

### Step 2 — Check Permissions

Use the publisher credentials to run an appropriate read-only operation first. Confirm the upload endpoint targets only a hosted repository. Use a reader identity to attempt an upload in staging and verify denial.

### Step 3 — Upload a Component

Choose one of the lab exercises:
- Maven: upload POM/JAR via Components API or `deploy-file`.
- NuGet: upload NUPKG via Components API or `dotnet nuget push`.
- PyPI: upload wheel via Components API or Twine.
- Raw: upload two files (release bundle/checksum) in one request.

Do not run two upload methods simultaneously for the same package/version.

### Step 4 — Verify the Component

`GET` component list by repository; locate the exact group/name/version. Inspect the asset list, path, size, checksum, and uploader. If a continuation token is present, paginate to the end or use an appropriate search query.

### Step 5 — Download Verification

Download the asset to a clean directory. Compute SHA-256 and compare against the uploaded local file. Use the package manager client to resolve/install if the format maintains metadata/indexes.

### Step 6 — Negative Testing

- Reader cannot upload.
- Publisher cannot upload to a different hosted repository.
- Duplicate version publish is handled per policy.
- Request with wrong fields/schema fails with an investigable message.
- No tokens appear in logs.

### Results Recording Template

| Field | Value |
|---|---|
| Nexus version/edition | |
| Repository ID/type/format | |
| API method/path | |
| Upload method | Components API / PUT / client |
| Format schema source | swagger.json / upload-specs |
| Component coordinates | |
| Asset names/count | |
| HTTP status | |
| Component ID | |
| Local SHA-256 | |
| Downloaded SHA-256 | |
| Positive test | |
| Negative permission test | |
| CI secret source | Do not record value |

## 16. Implementation Checklist

### Design
- [ ] Selected the right hosted repository and format.
- [ ] Checked whether Components API supports the format/fields.
- [ ] If unsupported, selected HTTP PUT or a format-specific client.
- [ ] Did not use Components API to push Docker images.
- [ ] Read OpenAPI/`upload-specs` for the exact Nexus instance/version.

### Permissions and Security
- [ ] Dedicated publisher identity, not admin.
- [ ] Permissions scoped to the exact repository/action.
- [ ] Credentials retrieved from secret manager and injected only in publish job.
- [ ] HTTPS certificate verified.
- [ ] Logs contain no tokens/`Authorization` headers.
- [ ] Release versions immutable per policy.

### Acceptance
- [ ] Multipart field names and metadata match the format.
- [ ] HTTP status checked; `204` recognized as success when specified by endpoint.
- [ ] Component and all assets located.
- [ ] Re-download succeeded.
- [ ] SHA-256/digests match.
- [ ] Package manager client resolves the artifact.
- [ ] Negative permission tests passed.
- [ ] Retries handled safely when responses are lost or versions already exist.

## 17. Self-Check Questions

**Question 1.** Why do Maven, npm, and NuGet fields differ on the same `POST /service/rest/v1/components` endpoint?

*Hint:* The API uses format-specific multipart schemas; Maven requires coordinates and supports multiple assets, whereas npm/NuGet accept package archives through format-specific fields.

**Question 2.** What does a `204 No Content` success mean?

*Hint:* The upload request was accepted successfully; an empty response body is normal. You still need to verify component/assets and re-download.

**Question 3.** Can you use HTTP PUT on a `.tgz` file to a hosted npm path instead of `npm publish`?

*Hint:* No. npm requires its registry protocol and package metadata; simple path-based HTTP PUT cannot replace `npm publish`.

**Question 4.** Why should Docker images not be uploaded using the Components API?

*Hint:* The Docker Registry API splits uploads into blobs/layers and manifests; use standard Docker/Podman clients.

**Question 5.** A pipeline receives `403` during upload. What should you check before assigning `nx-admin`?

*Hint:* Hosted target, format/schema, upload/add privileges, identity, and actual endpoint.

**Question 6.** A Maven JAR upload succeeds, but dependency consumers fail to resolve it. What should you inspect?

*Hint:* POM, coordinates, Maven layout, metadata, and whether clients resolve via the hosted/group URL.

**Question 7.** Why must you check component existence before retrying after a timeout?

*Hint:* The server may have already written the artifact while the response was lost. Blind retries can cause conflicts or violate immutable version policies.

### Final Takeaway

Uploading components via the Nexus API requires **the right hosted repository, the right method, the right multipart schema, and the right format metadata**. Check your instance's OpenAPI/`upload-specs` before writing scripts. Use the Components API for supported formats, PUT only for formats permitting path uploads, and standard clients for specialized protocols like Docker, Maven, npm, NuGet, or PyPI. Success does not end at HTTP `204`: search for the component, verify assets/checksums, re-download, and test with a consuming client. CI should receive only narrow publish privileges and credentials from a secret store.

## 18. References

1. [Sonatype – Components API](https://help.sonatype.com/en/components-api.html): Components REST API, format-specific upload fields, and HTTP responses.
2. [Sonatype – Automation](https://help.sonatype.com/en/automation.html): OpenAPI, `swagger.json`, API UI, and URL parsing notes.
3. [Sonatype – API Reference](https://help.sonatype.com/en/api-reference.html): API specification for Nexus Repository.
4. [Sonatype Support – How can I programmatically upload files into Nexus 3?](https://support.sonatype.com/hc/en-us/articles/115006744008-Repository-How-can-I-programmatically-upload-files-into-Nexus-3): Components API, PUT, and client-specific uploads.
5. [Sonatype – Uploading Components](https://help.sonatype.com/en/uploading-components.html): hosted repository requirements, privileges, and file types by format.
6. [Sonatype – Component Definitions](https://help.sonatype.com/en/nexus-repository-component-definitions.html): component identity, assets, and metadata.
7. [Sonatype – Maven CLI Usage](https://help.sonatype.com/en/maven-cli-usage.html): publishing with Maven.
8. [Sonatype – npm CLI Usage](https://help.sonatype.com/en/npm-cli-usage.html): publishing with the npm client.
9. [Sonatype – NuGet CLI Usage](https://help.sonatype.com/en/nuget-cli-usage.html): publishing with the NuGet client.
10. [Sonatype – PyPI CLI Usage](https://help.sonatype.com/en/pypi-cli-usage.html): publishing with Twine/PyPI client.