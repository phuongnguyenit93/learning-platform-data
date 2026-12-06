# Verifying First Artifact Upload and Download in Nexus Repository

## 1. Practice Objectives and Scope

After deploying **Sonatype Nexus Repository**, reaching the admin UI or creating a repository is not enough to prove the system is ready for build and release pipelines. You must verify the complete artifact round-trip: **created on client → uploaded to hosted repository → stored in Nexus → downloaded → content verified**.

This lesson uses a **Raw hosted repository** in Nexus Repository 3 (NXRM3) as a testbed. Raw allows sending an arbitrary file via HTTP PUT and retrieving it via HTTP GET, letting you validate infrastructure, permissions, and storage before setting up Maven, npm, or Docker registries. Package-format-specific examples appear later in this lesson.

**Definition of Done:**

1. Repository `raw-first-artifact` exists with format `raw` and type `hosted`.
2. The test account has upload/download permissions on this repository.
3. Uploading the first file returns HTTP **2xx** and the client exits cleanly.
4. Downloading the same artifact returns HTTP **200**, the downloaded file exists, and its **SHA-256 matches the source file**.
5. Evidence is visible in Nexus Browse, and you can distinguish URL, permission, write-policy, and connectivity errors.

Hostnames, users, and repositories here are illustrative; replace them with values authorized in your environment. If your instance uses a custom context path, include it in the base URL.

## 2. Data Flow to Verify

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / CI
    participant N as Nexus Repository
    participant B as Blob store
    C->>N: PUT /repository/raw-first-artifact/.../hello.txt
    N->>N: Check authentication, permissions, and policy
    N->>B: Store asset data
    N-->>C: HTTP 2xx
    C->>N: GET same asset URL
    N->>N: Check read permissions
    N->>B: Read asset data
    N-->>C: HTTP 200 + file bytes
    C->>C: Compare SHA-256 and contents
```

Uploading tests the **write path**; downloading tests the **read path**; checksum comparison tests **integrity**. Skipping any one of the three leaves "artifacts work" unproven.

| Component | Illustrative Value | Purpose |
|---|---|---|
| Nexus base URL | `https://nexus.example.com` | Nexus server reached over HTTPS |
| Target repository | `raw-first-artifact` | Raw hosted repo receiving org-published files |
| Test user | `lab-uploader` | Account with scoped permissions on the target repo |
| Source file | `hello-nexus-1.0.0.txt` | First artifact to test |
| Path inside repository | `lab/hello-nexus/1.0.0/hello-nexus-1.0.0.txt` | Logical asset path |
| Full URL | `https://nexus.example.com/repository/raw-first-artifact/lab/hello-nexus/1.0.0/hello-nexus-1.0.0.txt` | PUT target and GET source |

For Raw, each file is typically an individual component; the folder and version naming here is a lab convention, not auto-generated Maven or npm metadata.

## 3. Preparing Nexus and the Test Account

### 3.1. Prerequisites

- A running Nexus Repository 3 instance with a stable URL reachable from the client machine.
- An admin account to create the repository, role, and user; an active blob store with free capacity.
- Test host equipped with `curl` and a SHA-256 utility: `sha256sum` or `shasum -a 256` (macOS); Windows PowerShell provides `Get-FileHash`.
- HTTPS using certificates trusted by the client. Do not pass `-k` to skip TLS verification when sending real credentials.
- Separate the upload test account from the admin account to verify authorization boundaries accurately.

The primary commands below target **Bash** on Linux, macOS, or Git Bash/WSL. In PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`; to use `curl` flags as written here, invoke `curl.exe` and adapt variable syntax to PowerShell.

### 3.2. Create a Raw Hosted Repository

In the Nexus admin UI, open **Repositories** (menu location differs between Classic UI, Nexus One UI, and releases):

1. Click **Create repository**, then choose **raw (hosted)**.
2. Set **Name** to `raw-first-artifact`.
3. Ensure the repository is **Online**.
4. Select an appropriate blob store, such as `default` for lab environments.
5. Choose a **Deployment policy**. For a lab, disabling redeploy encourages immutable versioning habits; use a new version/path on subsequent runs.
6. Save, then reopen the repository to confirm **format = raw**, **type = hosted**, name, and blob store are right.

Never pick `raw (proxy)` or `raw (group)` as an upload target. Proxies cache upstream content and groups aggregate repositories; initial artifact write tests must target a hosted repository.

### 3.3. Grant Least-Privilege Permissions

Create user `lab-uploader` (or an equivalent service account) with a role scoped strictly to that repository:

| Operation | Reference NXRM3 Privilege | Notes |
|---|---|---|
| HTTP PUT creating a new asset | `nx-repository-view-raw-raw-first-artifact-add` | Permits adding new content |
| HTTP GET downloading an asset | `nx-repository-view-raw-raw-first-artifact-read` | Read permission |
| Browsing contents in UI | `nx-repository-view-raw-raw-first-artifact-browse` | Helps locate assets in Browse |
| Overwriting an existing file (if policy allows) | `nx-repository-view-raw-raw-first-artifact-edit` | Omit unless testing redeploy |
| Uploading through the UI | `nx-component-upload` plus `edit`/repository privileges required by UI | Distinct from direct PUT to repository |

Per Sonatype, HTTP PUT to a new path requires the `add` privilege on that repository; some ecosystems also require `edit` when updating metadata. **UI component upload** separately requires `nx-component-upload` and `edit`. To verify the read path as well in this lab, also grant `read` and `browse` if needed. Avoid assigning `nx-admin` just to bypass an upload error.

References: [Uploading Components](https://help.sonatype.com/en/uploading-components.html) and [User with Add privilege Encounters "Not authorized for requested path" when Attempting to Upload to a Repository](https://support.sonatype.com/hc/en-us/articles/360054967054-User-with-Add-privilege-Encounters-Not-authorized-for-requested-path-when-Attempting-to-Upload-to-a-Repository).

## 4. Create the Artifact and Record Its Original Checksum

Open Bash on the test machine and run:

```bash
mkdir -p nexus-first-lab/downloads

printf 'Nexus first artifact lab - version 1.0.0\n' \
  > nexus-first-lab/hello-nexus-1.0.0.txt

cat nexus-first-lab/hello-nexus-1.0.0.txt
sha256sum nexus-first-lab/hello-nexus-1.0.0.txt
```

Expected file contents:

```text
Nexus first artifact lab - version 1.0.0
```

Record the SHA-256 string output for the **actual file** on disk. Never copy an arbitrary checksum from documentation as evidence. If your system has `shasum` instead of `sha256sum`, substitute `shasum -a 256`.

Including `1.0.0` in the repository path cleanly tracks versions and prevents colliding with later lab runs.

## 5. Upload the Artifact via HTTP PUT

### 5.1. Construct the Exact URL

From the repository name and chosen path:

```text
Base URL:       https://nexus.example.com
Repository:     raw-first-artifact
Asset path:     lab/hello-nexus/1.0.0/hello-nexus-1.0.0.txt
Asset URL:      https://nexus.example.com/repository/raw-first-artifact/lab/hello-nexus/1.0.0/hello-nexus-1.0.0.txt
```

This `/repository/...` endpoint is the content URL. It differs from admin REST APIs or component upload `/service/rest/v1/...`. For Raw format, Nexus supports direct PUT to the repository path.

### 5.2. Set Lab Variables

```bash
export NEXUS_USER='lab-uploader'
export ARTIFACT_URL='https://nexus.example.com/repository/raw-first-artifact/lab/hello-nexus/1.0.0/hello-nexus-1.0.0.txt'

# Read password/token interactively without echoing characters.
read -r -s -p 'Nexus password or token: ' NEXUS_PASSWORD
printf '\n'
```

In CI pipelines, pass usernames and credentials from a **secret manager / CI credential store**. Never commit credentials to source code, embed tokens in URLs, or run `curl -v` into logs that might capture auth headers. Depending on the environment, `--user` arguments can briefly appear in process listings; on sensitive hosts use an organization-approved secret-passing mechanism.

### 5.3. Execute the Upload

```bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --upload-file nexus-first-lab/hello-nexus-1.0.0.txt \
  --output /dev/null \
  --write-out 'upload_http=%{http_code}\n' \
  "$ARTIFACT_URL"
```

The step passes when the HTTP status is **2xx** and `curl` exits with **0**. When creating an asset, servers typically return HTTP 201 or an appropriate 2xx code; do not hardcode a single upload code across all releases.

If you encounter `401`/`403`, `404`, TLS errors, timeouts, or redeploy policy rejections, **stop here to troubleshoot**. In Bash, inspect the exit code with `echo $?`; in CI, let the job fail on nonzero `curl` exits rather than masking them with `|| true`.

**Re-run note:** if an upload already succeeded once and the hosted repo disables redeploy, a second PUT to the same URL will be rejected. That does not mean the artifact is lost; test GET first or publish under a new version path.

### 5.4. Cross-Check in Nexus Browse

Open **Browse**, choose `raw-first-artifact`, and navigate to:

```text
lab/
  hello-nexus/
    1.0.0/
      hello-nexus-1.0.0.txt
```

Confirm the name/path, size, and metadata/checksum if shown by the UI. If PUT returned 2xx yet the asset is not visible, verify the right repository, `browse` privilege, and Browse index freshness; test direct GET to separate UI display issues from storage failures.

## 6. Download the Same Artifact via HTTP GET

Use the **exact same URL** used for PUT:

```bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --output nexus-first-lab/downloads/hello-nexus-1.0.0.txt \
  --write-out 'download_http=%{http_code}\n' \
  "$ARTIFACT_URL"
```

Expected output:

```text
download_http=200
```

Verify the created file and its contents:

```bash
ls -l nexus-first-lab/downloads/hello-nexus-1.0.0.txt
cat nexus-first-lab/downloads/hello-nexus-1.0.0.txt
```

If download returns `200` yet the file is empty or differs from the source, the test **has not passed**. HTTP success proves transport, not integrity. If the server returns 401/403, check `read` permissions and credentials; `add` alone does not grant read access.

## 7. Verify Checksum and Contents

### 7.1. On Bash

```bash
sha256sum \
  nexus-first-lab/hello-nexus-1.0.0.txt \
  nexus-first-lab/downloads/hello-nexus-1.0.0.txt
```

Both lines must display the identical **64-character SHA-256 hex digest**, even though their file paths differ. Verify byte-for-byte directly:

```bash
if cmp -s \
  nexus-first-lab/hello-nexus-1.0.0.txt \
  nexus-first-lab/downloads/hello-nexus-1.0.0.txt; then
  echo 'PASS: downloaded artifact matches original'
else
  echo 'FAIL: downloaded artifact differs from original'
  exit 1
fi
```

If GET accidentally received a reverse-proxy HTML error page or an unintended version with a 200 status, checksum and byte comparison catch the mismatch immediately.

### 7.2. On Windows PowerShell

Once both files are in place, verify with:

```powershell
Get-FileHash -Algorithm SHA256 .\nexus-first-lab\hello-nexus-1.0.0.txt
Get-FileHash -Algorithm SHA256 .\nexus-first-lab\downloads\hello-nexus-1.0.0.txt
```

Compare the `Hash` values from both outputs. In PowerShell, invoke `curl.exe` to pass standard `curl` HTTP flags; Bash variable assignments and `read` do not run directly in PowerShell.

### 7.3. Record Acceptance Evidence

| Item | Evidence to Record |
|---|---|
| Instance | Base URL and running Nexus version |
| Repository | `raw-first-artifact`, `raw` / `hosted` |
| Path | Full asset URL without credentials |
| Upload | HTTP 2xx, exit code = 0 |
| Download | HTTP 200, exit code = 0 |
| Integrity | Local SHA-256 equals downloaded SHA-256, `cmp` succeeds |
| Admin UI | Asset visible via Browse or appropriate API |
| Security | Test account and role, never passwords/tokens |
| Timestamp | Execution time and lab/staging environment |

A run passes only when every mandatory check succeeds. Keeping these records makes regressions easy to isolate later when modifying repository settings, reverse proxies, blob stores, or permissions.

## 8. Alternative: Upload via the Nexus UI

Some formats support **Upload / Upload Component** from the Browse UI. For Raw hosted:

1. Sign in with an account holding `nx-component-upload` and the repository permissions required by the UI.
2. Open **Browse**, select `raw-first-artifact`, and click **Upload Component** (or open **Upload** and choose the repository).
3. Select `hello-nexus-1.0.0.txt` and enter relative directory `lab/hello-nexus/1.0.0/` per your version's Raw upload form.
4. Click **Upload**, check the result, and find the new asset in Browse.
5. Run HTTP GET and SHA-256 verification against that asset URL as in Sections 6–7.

**Do not upload via both UI and curl to the exact same path** if deployment policy forbids redeploy. If already uploaded via PUT, simply view the result in Browse. UI Upload fields vary by format—for example, Maven requires GAV coordinates or a valid POM, whereas Raw accepts arbitrary files. **Docker images cannot be uploaded through this UI feature**; use a Docker client to push.

If the UI returns `403` even though PUT works, check `nx-component-upload`, `edit`, and UI-specific permissions before concluding Nexus cannot store files.

Source: [Sonatype – Uploading Components](https://help.sonatype.com/en/uploading-components.html).

## 9. What Do Hosted, Proxy, and Group Verify?

| Repository Type | Reasonable Verification | Limitations to Understand |
|---|---|---|
| **Hosted** | Publish artifact directly, then download and match checksum | Publish method depends on format; Raw supports direct PUT |
| **Proxy** | Download upstream artifact through Nexus; check cache, connectivity, and read rights | Not an upload destination for internal packages |
| **Group** | Resolve/download dependencies through combined member endpoint | Not a standalone binary store; writability depends on format/features |

```mermaid
flowchart LR
    B["Build / CI"] -->|"publish"| H["Hosted"]
    B -->|"resolve"| G["Group"]
    G --> H
    G --> P["Proxy"]
    P --> U["Upstream"]
```

The Raw hosted test proves **internal artifact** storage and retrieval. To validate the full build chain, also test groups/proxies and clients for every format used in CI/CD. For instance, a Maven group might resolve a public library fine while Maven hosted publish rights are broken; conversely, Raw upload success does not prove the Docker registry works.

## 10. Applying the Same Principles to Maven, npm, and Docker

The shared principle remains **publish → retrieve → verify exact artifact/version**. However, each format uses its own protocol and metadata. **Never use Raw HTTP PUT to replace `npm publish` or `docker push`.** Sonatype documents direct PUT to repository paths for formats like Raw and Maven 2, whereas npm and Docker do not support this simplified upload pattern.

### 10.1. Maven: Publish Exact GAV Coordinates

Assuming `maven-releases` (Maven hosted) and a built JAR at `target/demo-1.0.0.jar`:

```bash
mvn deploy:deploy-file \
  -Dfile=target/demo-1.0.0.jar \
  -DgroupId=com.example.lab \
  -DartifactId=demo \
  -Dversion=1.0.0 \
  -Dpackaging=jar \
  -DrepositoryId=lab-releases \
  -Durl=https://nexus.example.com/repository/maven-releases/
```

Maven requires credentials in `settings.xml` with a server ID `lab-releases` matching `-DrepositoryId`. Real projects usually publish via `mvn deploy` and `distributionManagement`; `deploy:deploy-file` fits a prebuilt test JAR. If the local file is missing, the command fails immediately on the client.

After deploying, verify `com.example.lab:demo:1.0.0` and the JAR URL:

```text
https://nexus.example.com/repository/maven-releases/com/example/lab/demo/1.0.0/demo-1.0.0.jar
```

Download the JAR via HTTP or Maven client and compare checksums with the built JAR. Besides the JAR, inspect the POM and metadata because Maven resolvers depend on more than a single binary file. Placing a JAR inside a Raw repository does not make it a valid Maven artifact.

### 10.2. npm: Publish and Reinstall a Package

With a test npm project containing a valid `package.json` named `@my-team/nexus-lab` at an unpublished version, after configuring npm authentication for hosted:

```bash
npm publish --registry=https://nexus.example.com/repository/npm-hosted/

npm view @my-team/nexus-lab version \
  --registry=https://nexus.example.com/repository/npm-hosted/
```

Then test further with `npm pack` or `npm install` from hosted or a group containing hosted. Confirm package name, version, publish permissions, token, and registry URL. `npm view` only confirms metadata exists in the registry; to verify real content, fetch the package and inspect the tarball/files as appropriate.

In production setups, CI usually installs via `npm-group` (hosted + proxy) while publishing directly to `npm-hosted` or another supported writable target. Ensure both endpoints match your intended workflow.

### 10.3. Docker: Push and Pull the Exact Image

Assuming Nexus Docker hosted is exposed on `registry.example.com` with HTTPS, authentication realm, and proper routing:

```bash
docker login registry.example.com
docker tag demo:1.0.0 registry.example.com/team/demo:1.0.0
docker push registry.example.com/team/demo:1.0.0
docker pull registry.example.com/team/demo:1.0.0
```

Docker relies on the **registry hostname/port and Registry API**, routed through a port connector or path-based routing depending on version/configuration. Do not prepend `/repository/docker-hosted/` to the image name as you would for Raw/Maven URLs unless your deployment specifically uses that routing model.

Beyond confirming `docker pull` succeeds, verify the **digest** to ensure the exact manifest/content matches. Tags can be reassigned if policy allows, whereas digests uniquely identify content.

### Verification Comparison Across Formats

| Format | Publish | Retrieve / Verify |
|---|---|---|
| **Raw** | HTTP PUT or UI/API Upload | HTTP GET + SHA-256 or `cmp` |
| **Maven** | Maven deploy/deploy-file to hosted | Maven resolve or GET JAR/POM + checksum |
| **npm** | `npm publish` to npm hosted | `npm view` + `npm pack/install`, verify version/tarball |
| **Docker** | `docker push` to registry | `docker pull` + digest |

Sources: [Programmatic Upload in Nexus 3](https://support.sonatype.com/hc/en-us/articles/115006744008-Repository-How-can-I-programmatically-upload-files-into-Nexus-3), [Components API](https://help.sonatype.com/en/components-api.html), [Docker Registry](https://help.sonatype.com/en/docker-registry.html).

## 11. Step-by-Step and HTTP-Code Troubleshooting

When an error occurs, collect **timestamp, upload/download operation, redacted URL without credentials, HTTP status, repository/path, and corresponding logs**. Do not mass-edit permissions or network settings before pinpointing where the failure occurred.

| Symptom | Possible Causes | How to Investigate |
|---|---|---|
| `curl: (6) Could not resolve host` | Wrong hostname/DNS | Verify DNS, hostname, and internal networking |
| `curl: (7) Failed to connect` | Wrong port, firewall, reverse proxy, or service not listening | Check endpoint and connectivity to Nexus |
| `curl: (60) SSL certificate problem` | Client does not trust certificate | Install proper CA/cert chain; do not disable TLS checks |
| HTTP `401 Unauthorized` | Missing, wrong, or expired credentials | Check user/token, authentication realm |
| HTTP `403 Forbidden` | Missing `add/read/edit/browse` privilege; selector restricting path | Check repo-scoped role and HTTP method |
| HTTP `404` on PUT | Wrong base URL, repo name, context path, asset path, or missing repo | Reopen repo config and match endpoint exactly |
| HTTP `404` on GET | Upload failed, wrong path, or permissions hide resource | Verify PUT and GET URLs match identically; inspect Browse |
| HTTP `400` or `409` on re-upload | File already exists, policy blocks redeploy, or invalid request | Choose a new version/path; check deployment policy and logs |
| HTTP `5xx` / timeout | Service, database, blob store, or reverse-proxy failure | Inspect app logs, disk space, backend health, and network |
| UI Upload fails while PUT works | Missing UI privilege or invalid form fields | Check `nx-component-upload` and `edit` |
| Download 200 yet checksum differs | Wrong version fetched, file altered, or intermediary returned different body | Compare URL, byte count, cache, logs, and metadata |

**Upload timeouts are a special case:** the server may have finished writing the asset even though the response never reached the client. Before retrying PUT, run **GET on the same URL** and compare checksums. If the contents match, the write succeeded; if not, investigate further. This is especially valuable when redeploy is disabled on hosted repos.

Avoid sharing logs containing `Authorization`, user tokens, or session cookies. Use `curl --fail --silent --show-error --write-out` to observe HTTP status codes without printing sensitive bodies or headers.

## 12. Bringing Smoke Tests into CI/CD and Operations

A **smoke test** run after deployment, upgrades, reverse-proxy changes, or permission edits should include:

1. **Prepare:** create a test artifact with fixed content or a pre-recorded checksum; use a fresh version/path on every run.
2. **Publish:** upload the artifact to a format-appropriate hosted repo and verify HTTP 2xx or equivalent client success.
3. **Retrieve:** download it back from the same version/address and verify HTTP 200 or client success.
4. **Integrity:** compare checksum or digest against the original artifact, failing the job on mismatch.
5. **Access:** validate read/write with designated service accounts; never use `admin` in routine smoke tests.
6. **Evidence:** archive status, checksum, repo, version, and timestamp in job reports without storing secrets.

You can dedicate a test namespace keyed by build ID:

```text
lab/smoke/<pipeline-id>/<build-id>/hello-nexus.txt
```

Because each run creates a new artifact, apply an appropriate **cleanup policy** and schedule on the test repository. Cleanup and blob store compaction are separate steps; physical disk usage may not drop immediately after content is marked deleted. Never delete files directly inside a blob store to reclaim space.

### Confidence Level of Each Check

| Check | What It Proves | What It Does Not Yet Prove |
|---|---|---|
| Nexus UI opens | Instance/UI responds | Repository can store and serve artifacts |
| Hosted repository created | Repository config saved | Blob store/read/write paths actually work |
| PUT returns 2xx | Server accepted the write request | Client can download identical bytes back |
| GET returns 200 | Server serves content on read path | Content matches source without checksum verification |
| PUT + GET + matching checksum | First artifact traverses write/store/read intact | Proxies/groups, Maven/npm/Docker, backup/restore, and load all work |

## 13. Advanced Practice Exercises

**Scenario A — New version:** rename the file to `hello-nexus-1.0.1.txt`, update its contents accordingly, PUT into `1.0.1/`, GET it back, and compare SHA-256. Explain why releasing a new version is safer than overwriting an existing release.

**Scenario B — Authorization:** create an account with only `read` and `browse` on `raw-first-artifact`; test downloading the right URL and uploading to a **new path**. Expected outcome: download succeeds, PUT is blocked due to missing write permissions. Record HTTP status codes without recording credentials.

**Scenario C — Wrong URL:** request a non-existent path and observe HTTP 404, then fix the URL. Distinguish artifact-not-found errors from credential or network errors.

**Scenario D — Automation:** parameterize URL, user, and token via pipeline variables/secrets, add checksum comparison, and fail the job whenever GET/PUT errors occur. Use build-ID versioning and plan a cleanup policy for smoke-test artifacts.

### Key Takeaways

- **Hosted** is where internal artifacts are published; Raw is the simplest format for initial PUT/GET checks.
- **Upload 2xx + download 200 + matching checksum** form three complementary core proofs.
- **Read, browse, add, edit, and component upload** are distinct privileges; use accounts with least privilege.
- **Maven, npm, and Docker** must be verified with format-native clients and metadata checks.
- **Explicit versioning, secure secret management, and controlled cleanup** turn initial verification into sustainable CI/CD smoke testing.

### Sonatype References

1. [Raw Repositories](https://help.sonatype.com/en/raw-repositories.html).
2. [Uploading Components](https://help.sonatype.com/en/uploading-components.html).
3. [How to Programmatically Upload Files into Nexus 3](https://support.sonatype.com/hc/en-us/articles/115006744008-Repository-How-can-I-programmatically-upload-files-into-Nexus-3).
4. [Not Authorized for Requested Path](https://support.sonatype.com/hc/en-us/articles/360054967054-User-with-Add-privilege-Encounters-Not-authorized-for-requested-path-when-Attempting-to-Upload-to-a-Repository).
5. [Components API](https://help.sonatype.com/en/components-api.html).
6. [Repository Management](https://help.sonatype.com/en/repository-management.html).
7. [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html).
