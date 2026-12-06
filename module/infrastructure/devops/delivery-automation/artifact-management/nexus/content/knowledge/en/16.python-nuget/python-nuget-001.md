# Creating PyPI Hosted, Proxy, and Group Repositories Based on Support Capabilities in Nexus Repository

## 1. Objectives and Scope

**Sonatype Nexus Repository** manages Python packages using the **PyPI** format. DevOps teams use **Hosted** repositories to store internal packages, **Proxy** repositories to access and cache packages from PyPI or compatible indexes, and **Group** repositories to provide a unified installation endpoint for developers and CI.

This lesson belongs to the **Python and NuGet** chapter and focuses on creating PyPI Hosted, Proxy, and Group repositories based on supported capabilities, then configuring clients to publish and install packages. It covers architecture, repository setup, Simple Repository API, PEP/version compatibility, authentication, TLS, CI/CD, caching, testing, and troubleshooting. The end of the lesson distinguishes NuGet from PyPI to avoid confusing the two package formats.

After completing this lesson, you will be able to select the right repository type; create a Proxy pointing to public PyPI or a compatible index; create a Hosted repository for storing wheel/sdist artifacts; create a Group with intentional member order; verify PEP 503/658/691/700/714 support; configure pip, uv, Poetry, and Twine; and validate metadata, packages, checksums, and access permissions.

> **Documentation baseline:** November 30, 2026. The content is based on Sonatype PyPI/NuGet documentation and PyPA standards verified as of this date. Nexus One UI and Classic UI use different menu names; version, edition, deployment, and feature availability must be verified on the actual instance.

## 2. Roles of the Three PyPI Repository Types

| Type | Role | Incoming Data | Usage |
|---|---|---|---|
| **PyPI Hosted** | Stores packages built/published by the organization | Developers or CI upload wheels/sdists | Internal consumers download private packages |
| **PyPI Proxy** | Caches content from public PyPI or compatible indexes | Nexus fetches from remote on request | Consumers download public packages through Nexus |
| **PyPI Group** | Combines Hosted, Proxy, and Group members into a read endpoint | Group queries members according to configuration | pip/uv/Poetry use a single index |

~~~mermaid
flowchart LR
    CI["CI build + Twine/Poetry"] --> H["PyPI Hosted"]
    DEV["Developer / CI install"] --> G["PyPI Group"]
    G --> H
    G --> P["PyPI Proxy"]
    P --> U["PyPI.org / upstream index"]
~~~

**Publish to Hosted; install via Group.** Proxy serves external packages and caches them. Group is not a wheel upload target in standard workflows; including a Hosted repository inside a Group does not automatically grant write permissions. If a private package shares the same name as a public package, member order and policies determine the outcome; namespaces must be managed to prevent dependency confusion.

Architecture example:

| Repository | Format/type | Remote/member | Purpose |
|---|---|---|---|
| pypi-internal | PyPI / Hosted | No upstream | Internal packages |
| pypi-proxy | PyPI / Proxy | https://pypi.org/ | Cache public packages |
| pypi-all | PyPI / Group | pypi-internal, pypi-proxy | Shared endpoint for pip/uv/Poetry |

## 3. Simple Repository API and Version Compatibility

PyPI clients use the **Simple Repository API**, not the Maven GAV layout. Endpoints typically take the form:

~~~text
https://nexus.example.internal/repository/pypi-all/simple/
https://nexus.example.internal/repository/pypi-all/simple/requests/
~~~

### 3.1. PEP 503 — HTML Simple API

Nexus fully supports PEP 503: the standard HTML index for listing projects and package files. Project names are normalized: uppercase/lowercase letters and dots, underscores, and hyphens are treated equivalently. For example, My_Package can be looked up as my-package. When diagnosing 404 errors, check for the `/simple/` suffix in the URL, the normalized project name, repository members, and read permissions.

### 3.2. PEP 658 — Distribution Metadata

Starting in **Nexus 3.93**, PEP 658 allows the Simple API to serve separate core distribution metadata via the HTML **data-dist-info-metadata** attribute. Resolvers can read metadata without needing to download the entire wheel or sdist.

### 3.3. PEP 691 — JSON Simple API

Starting in **3.93 on self-hosted deployments**, Nexus supports the JSON representation of the Simple API via content negotiation. Clients send the Accept header **application/vnd.pypi.simple.v1+json**; the server can return JSON when supported. Legacy clients continue using HTML PEP 503.

### 3.4. PEP 700 — Additional JSON Metadata

Starting in **Nexus 3.94**, PEP 700 adds data to the JSON Simple API:

- **versions**: package versions, sorted according to PEP 440 when emitted.
- **files[].size**: distribution size in bytes.
- **files[].upload-time**: ISO 8601 UTC upload timestamp when available.
- **meta.api-version**: may be v1.1 when the response meets PEP 700 requirements.

For Proxy repositories, upload time reflects when the package was uploaded to the upstream; for Hosted repositories, it reflects the ingest time at Nexus. Do not treat the two values as the same timestamp source.

### 3.5. PEP 714 — Metadata Field Names

Nexus supports the updated field names according to PEP 714:

| API representation | Field name |
|---|---|
| HTML Simple API | data-core-metadata |
| JSON Simple API | core-metadata |

Custom tooling must understand the new field names rather than hardcoding the legacy dist-info-metadata name. Prefer modern packaging parsers and clients.

### 3.6. Repair During 3.95 Upgrade

When upgrading to **Nexus 3.95.0**, Nexus automatically repairs the Content-Type of previously cached PyPI `.whl.metadata` files. The repair applies to **Hosted and Proxy** repositories; Group repositories do not store local assets and are not affected. In HA rolling upgrades, the repair completes after all nodes are upgraded; if it times out, it is retried on the next node startup. Administrators do not need to run a manual repair for this upgrade case.

### 3.7. Client Compatibility

Sonatype documentation lists clients that support PEP 658/691:

| Client | Version |
|---|---|
| pip | 23.1 or later |
| uv | 0.1.0 or later |
| Poetry | 1.8 or later |

For PEP 700 upload-time/audit workflows, use **Poetry 2.x** to leverage this metadata. Older clients that do not support PEP 658/691 may receive legacy behavior, including a 503 response in documented incompatibility scenarios. After upgrading Nexus, test both the server and clients.

## 4. Creating a PyPI Proxy Repository

A PyPI Proxy caches packages from an external index. Before creating it, determine the upstream, remote authentication, CA/TLS, outbound firewall, consumer endpoint, and cache policy.

### 4.1. Creating via Nexus One UI

1. Open **Settings → Repositories**.
2. Select **Create Repository**.
3. Under **Select Format**, choose **PyPI**.
4. Under **Select Type**, choose **Proxy**.
5. Enter a Name, for example pypi-proxy.
6. Enter the Remote Storage URL, for example https://pypi.org/.
7. Select a Blob Store.
8. Complete the required options and select **Create repository**.

In Classic UI, go to **Settings → Repository → Repositories → Create repository**, choose the **pypi (proxy)** recipe, and enter the repository name, remote storage, and blob store.

### 4.2. Remote URL: Root or /simple?

Current Sonatype documentation states that a PyPI Proxy supports remote URLs serving packages via a **/simple endpoint or root index**. This is useful for indexes such as pypi.nvidia.com that do not necessarily follow the `/simple` convention. The UI/API provides a corresponding option when creating a Proxy to specify the upstream URL semantics.

| Upstream | Example Remote URL | Notes |
|---|---|---|
| Primary PyPI | https://pypi.org/ | Common public index |
| Vendor index | https://pypi.nvidia.com/ | Follow the vendor's root endpoint guide |
| Other indexes | Root or Simple endpoint | Configure according to provider docs |

Do not append `/pypi` to the remote URL based on outdated guides or download paths containing `/pypi`. An incorrect remote path can result in empty package lists or invalid download links. Nexus rewrites the Simple index response body when proxying PyPI content; the ETag shown in Browse/clients may differ from the ETag Nexus sends upstream in conditional GET requests. When debugging caches, compare upstream requests and Nexus responses instead of expecting identical ETags.

### 4.3. Blob Store and Cache Policy

- Choose a blob store with sufficient capacity and monitor storage growth.
- Verify that Nexus has outbound DNS/TLS/network access to the upstream.
- Configure remote authentication if the upstream is private.
- Set Maximum Component Age, Metadata Age, and Negative Cache TTL appropriately for the package update frequency.
- Monitor proxy requests, 404 caches, upstream rate limits, and cleanup policies.

Do not clean blobs directly to refresh the index; use supported repository actions.

## 5. Creating a PyPI Hosted Repository

Hosted repositories are used to publish packages owned by the organization or authorized for internal distribution.

### 5.1. Creating via Nexus One UI

1. Open **Settings → Repositories**.
2. Select **Create Repository**.
3. Select format **PyPI**.
4. Select type **Hosted**.
5. Enter a name, for example pypi-internal.
6. Select a **Blob Store**.
7. Review the deployment policy and additional settings, then create the repository.

In Classic UI, choose the **pypi (hosted)** recipe. Additional fields may vary depending on Nexus version and edition.

### 5.2. Hosted Policies

A Hosted repository stores distributions uploaded by CI. You should:

- Grant upload permissions only to the pipeline/team that owns the package.
- Separate publish accounts from read accounts.
- Choose a deployment policy that controls overwriting the same version.
- Protect published releases; use a new version when content changes.
- Retain metadata, wheels, sdists, checksums, and provenance according to policy.
- Align cleanup/retention policies with package types and usage duration.

A Python package can have wheels for multiple Python versions/ABIs/platforms alongside a source sdist. Do not equate a single version with a single file; inventory all distributions belonging to a release.

### 5.3. Package Artifacts to Upload

For example, a project builds:

~~~text
dist/
  acme_client-1.2.0-py3-none-any.whl
  acme_client-1.2.0.tar.gz
~~~

A wheel is a built distribution; an sdist is a source distribution. If the organization permits only one type, document the policy clearly. For packages with native extensions, test wheel tags, Python ABI, and consumer OS/architecture compatibility.

## 6. Creating a PyPI Group Repository

A Group provides a single endpoint combining PyPI Hosted/Proxy or other Group repositories.

### 6.1. Creating via Nexus One UI

1. Open **Settings → Repositories**.
2. Select **Create Repository**.
3. Select format **PyPI**.
4. Select type **Group**.
5. Enter a name, for example pypi-all.
6. Select a Blob Store if prompted by the UI.
7. Add member repositories in the desired order.
8. Create the repository and verify the endpoint.

In Classic UI, select the **pypi (group)** recipe; enter the repository name, blob store, and ordered member repositories.

### 6.2. Member Order and Namespaces

~~~text
pypi-all
  1. pypi-internal
  2. pypi-proxy
~~~

This ordering places internal packages before the public proxy in the illustrative design. Verify the merge/duplicate behavior of a PyPI Group on actual builds; do not rely on an assumed ordering alone to guarantee security. Avoid internal packages sharing the same name as public projects. If consumers use an unnamespaced package name and public PyPI has the same name, dependency confusion risks arise if the pipeline resolves from an unintended source.

**A Group is a read endpoint for consumers.** CI uploads using Twine/Poetry to a specific Hosted repository, not to the Group URL as an upload target.

### 6.3. Verifying the Group

1. Verify that the Group is online and uses the PyPI format.
2. Open the Group's Simple API URL.
3. Confirm that packages from the Hosted repository are present.
4. Confirm that public packages from the Proxy can be resolved.
5. Verify read roles on the Group.
6. Use pip/uv/Poetry with a clean cache to install.

## 7. Configuring pip to Install via Group

pip typically uses `pip.conf` (Unix/macOS) or `pip.ini` (Windows):

~~~ini
[global]
index-url = https://nexus.example.internal/repository/pypi-all/simple
timeout = 30
~~~

Or use an environment variable:

~~~bash
export PIP_INDEX_URL="https://nexus.example.internal/repository/pypi-all/simple"
~~~

Explicitly specifying the Group endpoint ensures both public and private dependencies pass through the same policy. If the repository requires authentication, use a protected `.netrc` or an approved credential mechanism; avoid embedding passwords in URLs as they can leak via logs or process lists.

Verification:

~~~bash
pip config list -v
pip index versions requests
pip install requests
~~~

The version check command depends on the pip version; when needed, you can install a canary package. Use HTTPS with a valid CA. For a private CA, install the CA into the trust store or configure a certificate bundle. Do not disable TLS verification in production.

## 8. Configuring uv

uv can specify an index in `pyproject.toml`:

~~~toml
[[tool.uv.index]]
name = "nexus"
url = "https://nexus.example.internal/repository/pypi-all/simple"
default = true
~~~

Or use an environment variable:

~~~bash
export UV_INDEX_URL="https://nexus.example.internal/repository/pypi-all/simple"
uv pip install requests
~~~

When using multiple indexes, declare clear names and appropriate priority policies. Do not unintentionally configure public PyPI alongside it if the goal is to force all traffic through Nexus. For uv authentication, use a credential provider, secret manager, or client-supported mechanism; do not commit URLs containing usernames or passwords.

## 9. Configuring Poetry

Declare the source:

~~~bash
poetry source add --priority=primary nexus \
  https://nexus.example.internal/repository/pypi-all/simple
~~~

Configure credentials via Poetry config:

~~~bash
poetry config http-basic.nexus <USERNAME> <TOKEN>
~~~

In automation, provide secrets from a CI secret store and ensure commands with expanded tokens are not echoed. With Poetry 2.x, check source priority and lockfiles according to how the project manages them. Internal packages should have an explicit source policy rather than relying on arbitrary index ordering.

## 10. Publishing Packages with Twine or Poetry

**Upload only to a PyPI Hosted repository**, such as pypi-internal. Set an alias in `.pypirc`:

~~~ini
[distutils]
index-servers =
    nexus-hosted

[nexus-hosted]
repository = https://nexus.example.internal/repository/pypi-internal/
username = <NEXUS_PUBLISH_USER>
password = <NEXUS_PUBLISH_TOKEN>
~~~

Files containing credentials must be stored outside Git with restricted ACLs; in CI, they can be temporarily generated in the workspace and deleted after the job. Do not use the admin password.

Build and publish:

~~~bash
python -m build
twine check dist/*
twine upload -r nexus-hosted dist/*
~~~

With Poetry:

~~~bash
poetry build
poetry publish -r nexus-hosted
~~~

After uploading, verify the package via the Nexus UI or a read-only client from the Group. A successful Twine command alone does not prove consumers can install the package; test GET/download via the Group and confirm the metadata is accurate.

### 10.1. Twine with a Direct URL

You can pass the repository URL instead of an alias:

~~~bash
twine upload --repository-url \
  https://nexus.example.internal/repository/pypi-internal/ \
  dist/*
~~~

Credentials must still be provided securely via Twine/`.pypirc`/CI. Do not pass tokens directly on the command line. Twine uses the Hosted upload endpoint; the `/simple` suffix is for install/search, not the upload URL.

## 11. Authentication and Secret Protection

| Client | Install/read | Publish |
|---|---|---|
| pip | pip.conf/pip.ini, environment, .netrc via HTTP stack | pip is not used for uploading |
| uv | pyproject.toml, environment, and client auth providers | Can pair with Twine or corresponding publish flow |
| Poetry | Source in pyproject and Poetry config | poetry publish to Hosted |
| Twine | Not an install client | .pypirc or credential flags; does not support .netrc per Sonatype |

### 11.1. .netrc

pip reads `.netrc` via the HTTP library:

~~~text
machine nexus.example.internal
login <USERNAME>
password <TOKEN>
~~~

On Linux/macOS, lock down file permissions:

~~~bash
chmod 600 ~/.netrc
~~~

Windows uses `%HOME%\_netrc`. The host in `.netrc` must match the repository URL host exactly. Twine **does not support `.netrc`**; use `.pypirc` or another credential method supported by Twine.

### 11.2. TLS and CA

Sonatype recommends serving Nexus over HTTPS. With an internal CA, verify the certificate:

~~~bash
openssl verify nexus-ca.pem
~~~

pip can use a certificate bundle in `pip.conf`:

~~~ini
[global]
index-url = https://nexus.example.internal/repository/pypi-all/simple
cert = /etc/ssl/certs/company-ca.pem
~~~

uv supports `SSL_CERT_FILE` via the environment; Poetry has per-source certificate configuration. Do not use cleartext HTTP or `trusted-host` to bypass certificate errors when production can be configured with proper HTTPS.

### 11.3. Separating Read and Publish

- Developer/CI read: read/browse permissions on the Group.
- CI publisher: upload permissions in the team's specific Hosted repository.
- Auditor: metadata/package read permissions.
- Nexus admin: administration only, not used for routine build jobs.

Use dedicated user tokens, rotate them, and revoke them when runners or personnel no longer require access. Never place passwords in URLs, shell history, logs, build artifacts, or source control.

## 12. Verifying PEP 658/691/700 via HTTP

Test the HTML and JSON Simple API:

~~~bash
curl --fail --silent --show-error \
  https://nexus.example.internal/repository/pypi-all/simple/requests/

curl --fail --silent --show-error \
  -H "Accept: application/vnd.pypi.simple.v1+json" \
  https://nexus.example.internal/repository/pypi-all/simple/requests/
~~~

In the HTML response, starting from Nexus 3.93 you can see `data-dist-info-metadata` per PEP 658. The JSON PEP 691 response is selected via the Accept header. Starting from Nexus 3.94, PEP 700 can include API version v1.1, version list, file size, and upload-time in JSON package details.

For older Hosted packages, Sonatype documentation mentions the **Repair - Rebuild PyPI Repository Metadata** task to populate PEP 700 fields for existing packages. This is an intentional metadata repair; do not confuse it with deleting binaries or invalidating proxy caches.

## 13. How NuGet Differs from PyPI

This chapter focuses on PyPI. NuGet is a .NET ecosystem with its own repository protocol and does not use the Simple API or pip:

| Aspect | PyPI | NuGet |
|---|---|---|
| Package manager | pip, uv, Poetry, Twine | dotnet CLI, NuGet CLI, Visual Studio |
| Package file | wheel, sdist (.tar.gz/.zip) | .nupkg, symbol .snupkg |
| Index/feed API | PyPI Simple API (PEP 503/691) | NuGet v2/v3 endpoints |
| Upload | Twine/Poetry to PyPI Hosted | dotnet nuget push/NuGet API key to NuGet Hosted |
| Resolve | Simple index + package links/metadata | NuGet feed service/index/resource endpoints |
| Repository types | Hosted/Proxy/Group | Hosted/Proxy/Group |

Sonatype states that Nexus supports NuGet v2/v3, Hosted/Proxy/Group, across Community and Pro self-hosted as well as Cloud per the NuGet documentation. Starting in **3.95.0**, Nexus adds:

- **Chocolatey** registry via NuGet repositories, which can be proxied/hosted and exposed via a Group.
- **.snupkg** symbol packages and Microsoft Symbol Server Protocol (SymSrv/SSQP) for serving portable PDBs on debugger request.

These NuGet milestones are not directly related to PyPI capabilities. Do not apply NuGet v3 URLs or API key flows to pip/Twine.

## 14. Hands-on Lab: Building an Internal PyPI for a Python Team

**Scenario:** The organization has a private package acme-forecast and wants to download public packages through a single index. The Nexus instance supports the PyPI format. The DevOps team has repository administration rights; CI has a publisher account; developers have read-only access.

### Task A — Create Three Repositories

1. Create a PyPI Proxy named pypi-proxy, remote URL https://pypi.org/, with an appropriate blob store.
2. Create a PyPI Hosted named pypi-internal, setting the deployment policy per policy guidelines.
3. Create a PyPI Group named pypi-all, with member order pypi-internal before pypi-proxy by design.
4. Record the Group Simple API URL and the Hosted upload URL.
5. Verify online status and read/write permissions.

### Task B — Build and Publish

1. Create a minimal Python project with `pyproject.toml`, name/version metadata, and a module.
2. Build wheel and sdist using `python -m build`.
3. Run `twine check dist/*`.
4. Configure an alias in `.pypirc` targeting Nexus Hosted.
5. Upload using Twine; do not use the Group as the upload destination.
6. Verify the package and distribution files in Hosted.

### Task C — Install via Group

1. Configure pip `index-url` pointing to `pypi-all/simple`.
2. Install acme-forecast from the Group.
3. Install a public package such as requests through the same Group.
4. Confirm that Proxy fetches/caches public packages and Hosted serves private packages.
5. Attempt an upload with the read-only user; the operation must be rejected.
6. Use a clean cache or a canary package version so pip local cache does not mask requests to Nexus.

### Task D — Verify Standards

1. Request the HTML Simple API and check PEP 503.
2. If the server is 3.93 or newer, request PEP 658 metadata and JSON PEP 691.
3. If the server is 3.94 or newer, inspect PEP 700 fields.
4. If upgraded to 3.95, verify Content-Type repair for cached `.whl.metadata` per documentation.
5. Record pip/uv/Poetry versions and actual responses; distinguish server features from client capabilities.

| Check | Expected Result |
|---|---|
| Publish to pypi-internal | Succeeds using publisher account |
| Install from pypi-all | Succeeds using read account |
| Public package | Proxy fetches/caches |
| Private package | Hosted serves via Group |
| Read-only user upload | Rejected |
| PEP 658/691 | Confirmed only if Nexus/client versions support it |
| PEP 700 | Confirmed on Nexus 3.94+ with appropriate JSON response |

## 15. Common Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| pip reports no matching version found | URL missing `/simple`, wrong project name, wrong Group/member | `pip config list -v`; check Simple API |
| Empty project list | Incorrect Proxy remote URL or wrong upstream index path | Compare remote URL against upstream directly |
| Download links point to wrong host | Reverse proxy/public base URL or upstream rewrite | Inspect Simple HTML/JSON |
| 401 | Unauthenticated, invalid token, host mismatch in `.netrc` | Check credentials and URL host |
| 403 | Missing read/browse permissions or blocked by policy/selector | Check roles and repository |
| Twine upload fails | Used Group instead of Hosted, wrong endpoint/credentials | Check `.pypirc`, user add/edit permissions |
| Twine does not pick up `.netrc` | Twine does not support `.netrc` per Sonatype | Use `.pypirc` or a Twine credential method |
| Present in Hosted but missing in Group | Missing member, Group metadata, or permissions | Check Group member list/order and URL |
| New version not appearing | Proxy metadata/negative cache/remote index | Check upstream, TTL, invalidate the right repository |
| PEP 658/691 not visible | Nexus prior to 3.93 or unsuitable client/header | Check build, Accept header, client |
| PEP 700 fields missing | Nexus prior to 3.94 or legacy metadata not rebuilt | Check Simple API v1.1 and Repair task if applicable |
| Legacy Content-Type on cached `.whl.metadata` | Instance has not gone through 3.95 repair | Check upgrade/HA repair status |
| SSL verify failed | Client does not trust CA or hostname mismatch | Check CA bundle/SAN; do not disable TLS |
| Wrong package installed with same public/private name | Namespace collision, source priority/member order | Verify package path, version, policy, and lockfile |
| Incompatible wheel | Wheel tag/ABI/platform mismatch | Check wheel tags and build matrix |

When investigating, record the Nexus version, repository name/type, upstream URL with secrets masked, package/version, client version, HTTP status, timestamp, and request logs. Never record passwords, user tokens, `.pypirc`, `.netrc`, or Authorization headers in tickets.

## 16. CI/CD and Release Gates

~~~mermaid
flowchart TD
    A["Commit / tag"] --> B["Build wheel + sdist"]
    B --> C["Unit tests + twine check"]
    C --> D["Publish to PyPI Hosted"]
    D --> E["Verify metadata + files + checksum"]
    E --> F["Consumer install via PyPI Group"]
    F --> G{"All gates PASS?"}
    G -->|Yes| H["Approve release/promote"]
    G -->|No| I["Stop, investigate, and save evidence"]
~~~

Minimum gates:

- Package name/version matches metadata and release plan.
- Wheel/sdist types meet policy requirements.
- Twine validation succeeds.
- Uploaded to the correct Hosted repository; release versions are not overwritten.
- Group consumer downloads the package using a read-only account.
- SHA-256 and build ID are recorded in the manifest.
- Dependency resolution does not unexpectedly bypass to public PyPI.
- Secrets are scoped only to corresponding jobs; publisher tokens are not granted to untrusted pull requests.

For public packages, add reviews for licenses, metadata, provenance, and releasable content. A private Nexus Hosted repository does not automatically make a package a public PyPI release.

## 17. Production Operations Checklist

- [ ] PyPI upstream identified, along with root or `/simple` remote URL.
- [ ] PyPI Proxy online; TLS/auth/outbound networking verified.
- [ ] PyPI Hosted has an appropriate blob store and deployment policy.
- [ ] PyPI Group contains the right members in an approved order.
- [ ] Consumers pip/uv/Poetry use only intended endpoints.
- [ ] Publishers upload to Hosted, not through Group.
- [ ] Read and publish accounts are separated; secrets are not in Git/logs.
- [ ] HTTPS and CA are trusted by clients; `trusted-host` is not used to bypass TLS in production.
- [ ] PEP 503/658/691/700/714 tested according to Nexus/client versions.
- [ ] For 3.95 upgrades, automatic `.whl.metadata` repair verified.
- [ ] Wheel tags, sdist, metadata, checksums, and consumer install verified.
- [ ] Cache/negative TTL, cleanup, retention, backup, and monitoring configured.
- [ ] Regression/rollback plan and build ID/version evidence in place.

## 18. Official References

### Sonatype Nexus Repository

1. [PyPI Repositories](https://help.sonatype.com/en/pypi-repositories.html): Hosted/Proxy/Group, PEP 503/658/691/700/714, and client support.
2. [Create a PyPI Repository](https://help.sonatype.com/en/create-a-pypi-repository.html): creating Proxy, Hosted, and Group; root/Simple remote URLs and member order.
3. [Configure PyPI with Nexus](https://help.sonatype.com/en/configure-pypi-with-nexus.html): pip, uv, Poetry, Twine, `.netrc`, TLS, and PEP testing.
4. [PyPI CLI Usage](https://help.sonatype.com/en/pypi-cli-usage.html): pip install, Twine/Poetry publish, and client commands.
5. [NuGet Repositories](https://help.sonatype.com/en/nuget-repositories.html): NuGet v2/v3, Hosted/Proxy/Group, Chocolatey, and symbol server from 3.95.

### Python Packaging Authority

6. [PEP 503 — Simple Repository API](https://peps.python.org/pep-0503/): HTML index and project name normalization.
7. [PEP 658 — Core Metadata in Simple API](https://peps.python.org/pep-0658/): metadata separated from distribution files.
8. [PEP 691 — JSON-based Simple API](https://peps.python.org/pep-0691/): content negotiation and JSON representation.
9. [PEP 700 — Additional JSON Simple API Data](https://peps.python.org/pep-0700/): version, size, and upload-time.
10. [PEP 714 — Rename dist-info metadata](https://peps.python.org/pep-0714/): updated field name in Simple API.
11. [Python Packaging User Guide](https://packaging.python.org/): build, publish, wheel, and source distribution.

**Key takeaway:** PyPI **Hosted** receives internal packages; PyPI **Proxy** caches external indexes; PyPI **Group** provides a unified read endpoint. Publish to Hosted, install via Group. Identify Nexus/client versions to test PEP 658/691 from **3.93**, PEP 700 from **3.94**, and cached `.whl.metadata` repair on **3.95** upgrades. Separate read/publish credentials, use HTTPS, verify distributions and actual consumers; do not confuse the PyPI Simple API with NuGet v2/v3.
