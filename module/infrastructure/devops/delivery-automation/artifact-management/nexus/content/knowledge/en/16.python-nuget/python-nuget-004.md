# Checking Metadata and Package Source Confusion Risks for Python in Nexus Repository

## 1. Scenario: Same Package Name, Different Sources

A Python development team maintains an internal library:

~~~text
company-auth-client==2.4.0
~~~

The team publishes wheels to Sonatype Nexus Repository. Applications install packages through Nexus to fetch internal libraries alongside public dependencies. After a pip configuration change, CI starts installing a different package from the approved one even though the name and version in requirements have not changed.

The cause may lie in package index metadata, pip source configuration, multiple indexes being queried simultaneously, or the same project name existing across multiple registries. If the internal package is not found at the expected source, another public index might serve a project with the same name. This is a form of **dependency confusion**: the build retrieves a package from an unauthoritative source for an internal namespace.

Nexus can manage Python packages using hosted, proxy, and group repositories. To operate securely, operators must understand the metadata pip reads, how Nexus proxies and caches the Simple API, and how to distinguish the **metadata source** from the **downloaded wheel/sdist source**.

This lesson belongs to the **Python and NuGet** chapter of the module on operating Sonatype Nexus Repository to manage and distribute artifacts across the build/release pipeline. The direct topic is **checking metadata and package source confusion risks for Python**. While focused on Python package indexes and pip, the principles of source of truth, hashes, permissions, and groups also apply when operating NuGet.

After completing this lesson, you will be able to:

1. Distinguish package indexes, project metadata, distribution metadata, and wheel/sdist files.
2. Explain the Python Simple Repository API and the roles of PEP 503/PEP 691.
3. Design Nexus PyPI hosted/proxy/group repositories and choose appropriate publish/resolve endpoints.
4. Inspect metadata to verify names, versions, filenames, URLs, hashes, and yanked status.
5. Identify risks when combining pip `index-url` with `extra-index-url`.
6. Use pip configuration, constraints/lockfiles, and hash verification to improve reproducibility.
7. Investigate packages pulled from unintended sources using pip verbose output, caches, Nexus logs, and checksums.
8. Propose namespace controls, access permissions, and publishing workflows to prevent dependency confusion.

> Hostnames, repository names, packages, and versions in this lesson are examples. Simple API endpoints, PyPI repository creation steps, UI fields, and supported features may vary by Nexus Repository version. Verify actual formats and endpoints before applying. pip examples assume a modern version; confirm behavior against the version pinned in your build environment.

## 2. Where Does Python Metadata Live?

### 2.1. Package Index and Project Pages

Python installers typically locate distributions via a **package index**. With the Simple Repository API, the index has a root page and an individual page for each project.

Example group endpoint:

~~~text
https://nexus.example.internal/repository/pypi-group/simple/
~~~

Project page after name normalization:

~~~text
https://nexus.example.internal/repository/pypi-group/simple/company-auth-client/
~~~

The project page returns a list of distribution links that pip can choose from. Links typically point to wheels or source distributions (sdists), accompanied by details such as filenames, hashes, or metadata attributes depending on the standard and server.

### 2.2. Four Data Layers to Separate

| Layer | Example | Purpose |
| --- | --- | --- |
| Index configuration | URL of Nexus pypi-group | Specifies where pip searches for packages |
| Project index metadata | Wheel/sdist links in Simple API | Lists available distributions for download |
| Distribution metadata | Name, version, Requires-Python, dependencies inside wheel/sdist | Describes the built package |
| File content | `.whl` or `.tar.gz` | Actual content that gets installed |

An index page may list wrong files or point to unexpected URLs; metadata inside a wheel may not match expectations; a tarball file may contain malicious code even when the name and version look valid. Inspecting metadata and inspecting artifact contents are separate steps.

### 2.3. Python Coordinates Differ from Maven

Python packages are generally identified by project name and version:

~~~text
company-auth-client==2.4.0
requests==2.32.3
~~~

There is no Maven-equivalent `groupId`/`artifactId` structure acting as a default trust namespace. PyPI project names form a flat namespace; name normalization maps several spelling variations to the same project name. Internal package names must be controlled rather than treating a name prefix as an automatic security boundary.

## 3. Python Simple Repository API and Reading Project Pages

### 3.1. PEP 503: Simple Repository API

PEP 503 defines a simple interface for package installers to locate distributions. An index serves project pages containing links to distribution files. Project names are normalized: lowercased, with runs of dots, underscores, or hyphens normalized according to the standard's rules.

Example:

~~~text
Company_Auth.Client
company-auth-client
company.auth_client
~~~

These spellings can all normalize to:

~~~text
company-auth-client
~~~

Therefore, do not rely on differences in dots, underscores, or hyphens to create a pseudo-trusted namespace. Permission and ownership governance must evaluate project names after normalization.

### 3.2. PEP 691: JSON Simple API

In addition to HTML, the Simple API can be served as JSON per PEP 691 when supported by client and server via content negotiation. JSON represents the file list and details such as filename, URL, hashes, `Requires-Python`, and `yanked`.

pip may use HTML or JSON depending on server/client capabilities and content negotiation. When inspecting manually, check the `Content-Type` response header; do not assume an HTML page viewed in a browser represents all metadata pip receives.

### 3.3. Illustrative Project Page Example

An HTML Simple API page may look like:

~~~html
<!DOCTYPE html>
<html>
  <body>
    <a href="../../files/company_auth_client-2.4.0-py3-none-any.whl#sha256=abc...">
      company_auth_client-2.4.0-py3-none-any.whl
    </a>
    <a href="../../files/company_auth_client-2.4.0.tar.gz#sha256=def...">
      company_auth_client-2.4.0.tar.gz
    </a>
  </body>
</html>
~~~

The hashes above are placeholders, not valid checksums. Key things to note:

- The filename typically encodes name, version, and compatibility tags.
- The URL may point to another path on the same server or a different host.
- Hash fragments can provide checksums per the Simple API.
- The server may include `Requires-Python` or `yanked` attributes.
- pip selects candidates matching the interpreter, platform, version specifier, and resolver policy.

Do not read only the anchor text; inspect the actual URL, host, filename, and hash.

## 4. Project Names, Filenames, and Metadata Inside Distributions

### 4.1. Wheel Filenames

Wheel filenames follow the general structure:

~~~text
{distribution}-{version}(-{build tag})?-{python tag}-{abi tag}-{platform tag}.whl
~~~

Example:

~~~text
company_auth_client-2.4.0-py3-none-any.whl
cryptography-44.0.0-cp39-abi3-manylinux_2_28_x86_64.whl
~~~

The filename helps pip select distributions compatible with the Python version, ABI, and platform. A filename is not cryptographic proof of publisher identity. Another party can craft a validly named file with different contents.

### 4.2. Metadata Inside a Wheel

A wheel is a ZIP archive. The `.dist-info` directory holds metadata, typically including:

~~~text
company_auth_client-2.4.0.dist-info/
  METADATA
  WHEEL
  RECORD
  entry_points.txt
  licenses/
~~~

Important fields in `METADATA`:

~~~text
Metadata-Version: 2.3
Name: company-auth-client
Version: 2.4.0
Requires-Python: >=3.9
Requires-Dist: requests>=2.31
Requires-Dist: cryptography>=42
~~~

This is an illustrative example. Metadata version and fields depend on the build tool. Verify:

- Do `Name` and `Version` match the approved package?
- Does `Requires-Python` fit the runtime?
- Does `Requires-Dist` pull unexpected dependencies?
- Are license, author, and project URLs reasonable?
- Do entry points create commands or plugins?
- How does `RECORD` list files and internal hashes per the wheel format?

pip uses `Requires-Dist` to construct the dependency graph. A package with the same version but different `METADATA` can install extra dependencies or alter build behavior even before inspecting source code.

### 4.3. Source Distribution (sdist)

An sdist is typically a `.tar.gz` file. Metadata may appear in `PKG-INFO`, and the build system can fetch build requirements from `pyproject.toml`. When pip installs an sdist, it may build a wheel in a build environment according to the declared backend.

Differences between prebuilt wheels and sdists can yield different installation results if the build backend, build dependencies, or environment are uncontrolled. For reproducibility, record the selected distribution type, file hash, Python version, pip version, build backend, and build requirements.

### 4.4. Comparing Index Metadata with Distribution Metadata

| Field to Verify | Simple API | Wheel/sdist |
| --- | --- | --- |
| Project name | Project page name / filename | `Name` in `METADATA` or `PKG-INFO` |
| Version | Filename and related attributes | `Version` in internal metadata |
| Python compatibility | `Requires-Python` if published by index | `Requires-Python` in metadata |
| Dependencies | Not an authoritative full dependency list | `Requires-Dist` or equivalent metadata |
| File hash | Hash in link/API if provided | Hash computed directly on the file |
| File identity | URL/filename | File contents, `RECORD`, and checksum |
| Publisher/provenance | Does not prove publisher by itself | Also does not prove publisher; requires external provenance/signature |

Index metadata helps locate and select files. Internal metadata describes the distribution. Hashes confirm bytes; provenance/signatures and publishing workflows establish artifact origin.

## 5. Designing PyPI Repositories in Nexus

### 5.1. Hosted, Proxy, and Group

An example configuration:

| Nexus repository | Type | Purpose |
| --- | --- | --- |
| pypi-hosted | PyPI / hosted | Internal packages published by CI |
| pypi-proxy | PyPI / proxy | Caches packages from approved upstream PyPI |
| pypi-group | PyPI / group | Consolidated read endpoint combining hosted and proxy |

~~~mermaid
flowchart LR
  CI["CI publisher"] -->|"twine upload"| H["pypi-hosted"]
  Dev["pip install / CI consumer"] -->|"Simple API"| G["pypi-group"]
  G --> H
  G --> P["pypi-proxy"]
  P --> U["PyPI upstream"]
~~~

Hosted is the upload target; proxy fetches/caches from remote; group is the read point. Repository names and PyPI format settings must be verified in your specific Nexus version.

### 5.2. Typical Endpoints

~~~text
Publish:
https://nexus.example.internal/repository/pypi-hosted/

Resolve (Simple API):
https://nexus.example.internal/repository/pypi-group/simple/
~~~

The `/simple/` path is critical for the Python Simple API in client configuration. Some versions or configurations may expose different endpoints or paths; check the repository URL and current Nexus documentation rather than copying blindly.

Do not use the group endpoint to upload packages. Publishing tools such as Twine require the hosted upload URL; pip requires the index URL serving the Simple API.

### 5.3. Group Members Define Source Scope

If a group contains `pypi-hosted` and `pypi-proxy`, consumers can fetch both internal and public packages through one endpoint. However, if the upstream proxy contains a project with the same name as an internal package, the group risks mixing the two sources.

Risk mitigation measures:

- Use an internal group containing only approved hosted repositories for internal namespaces.
- Use a separate external group for upstream proxies.
- Restrict internal package names via conventions and ownership.
- Do not include untrusted upstreams in a group holding private packages without a source policy.
- Use a single pip index URL per trust domain whenever possible.
- Monitor membership changes and inspect for name collisions.

Do not assume group member ordering always resolves metadata conflicts for every request or Nexus version. Compare project pages, distribution URLs, hashes, and pip results against the actual endpoint.

## 6. Inspecting Metadata Served by a Nexus Proxy

### 6.1. Identifying the Project Page URL

Suppose the project is `company-auth-client`. The Simple API URL via the group is:

~~~text
https://nexus.example.internal/repository/pypi-group/simple/company-auth-client/
~~~

Issue a GET request in an authorized environment:

~~~bash
curl --fail --location --silent --show-error \
  --dump-header project.headers \
  --output project.html \
  "https://nexus.example.internal/repository/pypi-group/simple/company-auth-client/"
~~~

If the repository is private, provide credentials securely; never put tokens directly in URLs or command history. Save response headers to inspect `Content-Type`, status, and caching headers.

Read `project.html` to check distribution links. For the JSON API, the client must send an appropriate `Accept` header and the server must support it; the response `Content-Type` identifies the format.

### 6.2. Fields to Inspect

| Check | Question |
| --- | --- |
| Status and Content-Type | Is this a valid Simple API response? |
| Project URL | Is it the properly normalized project name? |
| Filename | Are the version and platform tags correct? |
| Href host/path | Is the file downloaded from Nexus or pointing to an external host? |
| Hash | Does the link include a trustworthy hash to check? |
| Requires-Python | Does the candidate match the Python runtime? |
| Yanked | Is the version marked as yanked / should not be used? |
| Internal metadata | Do name/version/dependencies match policy? |
| Cache headers | What caching policy applies to this response? |

If the index returns tarball links pointing to a hostname outside Nexus, investigate why and review organizational policy. The server might be exposing upstream URLs or redirects; do not assume every tarball download traverses the proxy cache simply because the metadata page was read from Nexus.

### 6.3. Inspecting a Specific Distribution URL

After retrieving links from the project page, download the exact wheel/sdist into a test directory:

~~~bash
python -m pip download --no-deps --dest ./downloads \
  --index-url https://nexus.example.internal/repository/pypi-group/simple/ \
  company-auth-client==2.4.0
~~~

This example specifies a single index and skips dependency resolution. If the package is private, supply credentials via the corresponding pip configuration/secret store rather than writing secrets on the command line.

After downloading, inspect filename, size, and checksum; do not execute or install unverified files.

## 7. Reading Wheel Metadata and Verifying Hashes

### 7.1. Computing SHA-256

On Linux:

~~~bash
sha256sum downloads/company_auth_client-2.4.0-py3-none-any.whl
~~~

On PowerShell:

~~~powershell
Get-FileHash .\downloads\company_auth_client-2.4.0-py3-none-any.whl -Algorithm SHA256
~~~

Compare the result against the hash from the index, lockfile, or signed/recorded build artifact. Index hashes detect mismatches between the downloaded file and metadata, but if both metadata and file were altered by an untrusted source, a standalone hash does not prove publisher identity.

### 7.2. Inspecting Wheel Metadata Without Installing

Python can read wheel metadata using the standard library:

~~~python
from email.parser import BytesParser
from email.policy import default
from zipfile import ZipFile
from pathlib import Path

wheel_path = Path("downloads/company_auth_client-2.4.0-py3-none-any.whl")

with ZipFile(wheel_path) as archive:
    metadata_paths = [
        name for name in archive.namelist()
        if name.endswith(".dist-info/METADATA")
    ]
    if len(metadata_paths) != 1:
        raise ValueError(f"Expected one METADATA file, found {metadata_paths}")

    metadata_bytes = archive.read(metadata_paths[0])
    metadata = BytesParser(policy=default).parsebytes(metadata_bytes)

print("Name:", metadata.get("Name"))
print("Version:", metadata.get("Version"))
print("Requires-Python:", metadata.get("Requires-Python"))
print("Requires-Dist:")
for requirement in metadata.get_all("Requires-Dist", []):
    print(" -", requirement)
~~~

This snippet only reads `METADATA`; it does not import or install the package. For untrusted packages, continue inspection in an isolated environment and do not execute setup/build backends prior to review. Wheel ZIPs should also have file paths/`RECORD` verified per standards and with appropriate tools during deep audits.

### 7.3. Comparing Metadata Against CI-Built Artifacts

A secure publishing pipeline should retain reference data:

~~~text
Project: company-auth-client
Version: 2.4.0
Commit: <commit-id>
Pipeline: <pipeline-run-id>
Distribution: company_auth_client-2.4.0-py3-none-any.whl
SHA-256: <sha256>
Python build version: <version>
Build backend: <backend-and-version>
Requires-Python: >=3.9
~~~

Strings in angle brackets are placeholders. After publishing, re-download the artifact through the Nexus endpoint and compare its hash with the pre-upload build file. If there is a byte mismatch, halt release/deployment and investigate.

## 8. How pip Selects Indexes and Why extra-index-url Is Dangerous

### 8.1. index-url Specifies the Primary Index

A straightforward configuration:

~~~bash
python -m pip install \
  --index-url https://nexus.example.internal/repository/pypi-group/simple/ \
  company-auth-client==2.4.0
~~~

This is easy to control when the Nexus group is designed to include all approved sources for the workload. The client queries one primary index; Nexus handles proxying and grouping server-side.

### 8.2. extra-index-url Is Not an Ordered Trusted Fallback

A misleading configuration:

~~~bash
python -m pip install \
  --index-url https://nexus.example.internal/repository/pypi-internal/simple/ \
  --extra-index-url https://pypi.org/simple/ \
  company-auth-client
~~~

Many assume pip prioritizes the internal index and uses PyPI only when the internal source lacks the package. That assumption is unsafe. pip considers candidates across all configured indexes and can pick candidates based on version without treating the primary index as absolutely authoritative. A project with the same name and a higher version on a public index may be chosen.

This is a dependency confusion scenario. pip documentation warns that using `extra-index-url` for private packages can create vulnerabilities when public packages share the same name. Do not rely on listing the internal index first as a namespace guarantee.

### 8.3. Safer Designs

Prefer:

1. Use a single Nexus group with approved membership and upstreams for the workload.
2. If trust domains must be separated, use distinct index URLs with explicit workload/scope configuration; do not add a public index as an extra index merely as a fallback.
3. Publish internal package names only under registered, owned namespaces.
4. Pin versions and verify hashes/lockfiles.
5. Inspect logs to confirm which source was actually queried and which file was downloaded.

With pip, there is no built-in name-based scoping like npm scopes applied by default across all project names. Thus, separating endpoints by environment/project trust domain and using a single index is usually easier to govern.

### 8.4. Do Not Confuse index-url with find-links

pip also supports `find-links` to read wheels/sdists from a directory or an HTML page listing files. This is another candidate source, not a Nexus package index in the same sense. If configured simultaneously, it can also influence candidate selection. Audit pip config, environment variables, requirements files, and command-line flags—not just `pip.conf`.

## 9. Configuring pip: Preferring One Approved Nexus Endpoint

### 9.1. Project/CI Configuration

A requirements file should not contain secrets. Read URLs can be configured in the CI environment or appropriate pip config files.

Example command:

~~~bash
python -m pip install \
  --index-url https://nexus.example.internal/repository/pypi-group/simple/ \
  -r requirements.txt
~~~

In the requirements file, pin dependencies:

~~~text
company-auth-client==2.4.0
requests==2.32.3
~~~

These are illustrative versions. Selected versions must be verified in the repository, runtime-compatible, and reviewed per update policies.

### 9.2. pip config

Inspect effective configuration:

~~~bash
python -m pip config debug
python -m pip config list
~~~

pip configuration sources can include global, user, site/virtual environment, environment variables, and command-line options; check the precedence rules in the pip documentation for your version. Consequently, a URL in a config file is not necessarily the final active value.

When auditing, record after redacting secrets:

- `PIP_INDEX_URL`
- `PIP_EXTRA_INDEX_URL`
- `PIP_FIND_LINKS`
- `pip.conf` or `pip.ini` files
- Index directives inside requirements files
- Wrapper scripts, actions, or Dockerfiles adding pip options

If a URL contains credentials, never print the raw value into logs or reports. Strip userinfo/tokens before sharing.

### 9.3. Configuring Authentication for Private Nexus

Nexus may require authentication to read a PyPI group. pip's authentication mechanisms depend on Nexus setup, reverse proxies, and how pip handles credentials. Some deployments use HTTP Basic credentials in URLs, keyrings, or supported token mechanisms.

Never hardcode passwords in `requirements.txt`, Dockerfiles, or Git. Prefer credential stores/keyrings or CI secret injection. If a URL with userinfo must be used via a supported mechanism, construct it at runtime from a secret store, limit log/process visibility, and keep it out of build artifacts.

Separate identities:

| Identity | Permissions |
| --- | --- |
| pip consumer | Read approved group |
| Twine publisher | Upload to specific PyPI hosted |
| Nexus operator | Administer repositories, connectors, and permissions |
| Nexus proxy upstream | Read remote package index when upstream requires auth |

## 10. Publishing Packages to Hosted with Twine

### 10.1. Building Distributions

Python projects can use a build frontend:

~~~bash
python -m build
~~~

Artifacts are usually placed in the `dist` directory:

~~~text
dist/
  company_auth_client-2.4.0-py3-none-any.whl
  company_auth_client-2.4.0.tar.gz
~~~

Check before uploading:

~~~bash
python -m twine check dist/*
~~~

This checks basic distribution metadata/rendering; it does not audit code or verify publisher identity. Verify metadata, file lists, hashes, and tests before publishing.

### 10.2. Configuring Twine Repository

You can configure repositories in a securely managed `.pypirc` file or use appropriate CLI arguments/secret injection:

~~~ini
[distutils]
index-servers =
    nexus

[nexus]
repository = https://nexus.example.internal/repository/pypi-hosted/
username = __token__
password = <secret-injected-at-runtime>
~~~

This is an illustrative configuration skeleton. Username/token format and token support depend on Nexus authentication setup. Never commit real passwords into `.pypirc`; files with secrets must be protected and kept outside source control.

Publish:

~~~bash
python -m twine upload --repository nexus dist/*
~~~

Twine upload requires the PyPI hosted upload endpoint, not the `/simple/` read endpoint and not the group. The exact upload URL must be obtained from the PyPI repository configuration of your Nexus version.

### 10.3. Verifying After Publishing

After uploading:

1. Open the hosted repository in Nexus and confirm project/version/assets.
2. GET the project page via hosted Simple API if supported.
3. GET the project page via the consumer group.
4. Re-download the wheel/sdist through the group.
5. Compute SHA-256 and compare against the pre-publish file in `dist`.
6. Read `METADATA` inside the wheel to confirm `Name`, `Version`, `Requires-Python`, and `Requires-Dist`.
7. Run an install inside a virtual environment using the Nexus index URL.
8. Record commit, pipeline ID, checksum, and repository owner.

A sample read test command:

~~~bash
python -m pip index versions company-auth-client \
  --index-url https://nexus.example.internal/repository/pypi-group/simple/
~~~

`pip index` is an index inspection command available in corresponding pip versions; if your organization's pip version lacks this subcommand/option, use a Simple API GET or controlled download/install. Do not treat version list output alone as proof that tarball files have been verified.

## 11. Locking, Hashes, and Reproducible Installation

### 11.1. Version Pinning Alone Does Not Guarantee Bytes

Requirements:

~~~text
company-auth-client==2.4.0
~~~

pins the version but does not prove identical bytes will be installed from all sources. If the same project/version has its contents altered or is served from a different index, version pinning alone will not catch the wrong source.

### 11.2. pip Hash-Checking Mode

Requirements with hashes:

~~~text
company-auth-client==2.4.0 \
    --hash=sha256:<approved-wheel-sha256>
~~~

Run:

~~~bash
python -m pip install --require-hashes \
  --index-url https://nexus.example.internal/repository/pypi-group/simple/ \
  -r requirements.txt
~~~

The hash value above is a placeholder and must be replaced with the actual approved SHA-256. With hash-checking mode, all relevant requirements must be pinned and have hashes per pip rules. If multiple valid files exist across platforms/Python versions, list all corresponding approved hashes.

Hashes confirm downloaded bytes match the committed list. They do not verify who created the file; hashes must come from trusted artifacts/provenance and independent review, not by pulling from a suspect index and treating it as the root of trust.

### 11.3. Lockfiles and Environment Management Tools

Tools such as pip-tools, Poetry, uv, or PDM have their own lockfile and index configuration models. Choose one consistent mechanism and review:

- Declared source/index URLs.
- Package names and versions.
- Artifact hashes.
- Markers, platform, and Python constraints.
- Transitive dependencies.
- Impact when changing registry URLs or mirrors.

Do not assume every Python lockfile can have its URL changed by a simple search/replace. Some lockfiles embed source/index identities or file URLs; update them via the corresponding tool's workflow and verify in a clean environment.

## 12. Dependency Confusion: Attack Mechanics and Conditions

### 12.1. Illustrative Scenario

A company uses an internal package:

~~~text
acme-identity-sdk==3.2.0
~~~

Previously, CI fetched the package from Nexus internal. Later, the build was changed to use:

~~~bash
python -m pip install \
  --index-url https://nexus.example.internal/repository/pypi-internal/simple/ \
  --extra-index-url https://pypi.org/simple/ \
  acme-identity-sdk
~~~

An external party can register a project name matching or normalizing to the internal name on the public index and publish a higher version. pip evaluates candidates across multiple sources and may choose the version not owned by the organization.

Conditions that heighten risk:

- Internal package names are not registered/reserved on public indexes.
- pip searches internal and public indexes concurrently.
- Versions are unpinned or hashes are not locked.
- Consumers run with elevated privileges or builds contain secrets.
- Public package metadata pulls unwanted dependencies or executes code during build.
- Source policies, provenance, and reviews are absent.

### 12.2. Warning Signs

- Unexpectedly high candidate versions appear.
- Simple API links point to non-Nexus hosts.
- `pip -vv` shows queries to multiple indexes or downloads from external hosts.
- `METADATA` Name/version/dependencies differ from the approved package.
- Hashes do not match internally built artifacts.
- CI installs a newer package after adding `extra-index-url`.
- A project name is spelled differently yet normalizes to an internal name.

### 12.3. Mitigation Strategies

1. Never use a public `extra-index-url` as a fallback for private packages.
2. Use a Nexus group or index URL designed to contain only approved sources.
3. Govern namespace/project ownership and package name normalization.
4. Pin dependency versions and use hash-checking mode/lockfiles.
5. Verify Simple API links, tarball hosts, and metadata in CI.
6. Restrict runner privileges and do not inject production secrets into untrusted dependency install steps.
7. Retain download source logs, artifact hashes, and build provenance.
8. Monitor additions or changes to `PIP_EXTRA_INDEX_URL`, `--extra-index-url`, and `--find-links`.

An internal proxy can still serve a malicious package if the upstream was misconfigured or compromised. Nexus is a distribution control layer, not a replacement for source approval and artifact verification.

## 13. Troubleshooting Metadata and Package Sources

| Symptom | Causes to Check | Evidence |
| --- | --- | --- |
| pip reports No matching distribution found | Project page lacks compatible files, wrong index URL, or `Requires-Python` | Simple API response, pip version, interpreter tags |
| Project page exists but wheel returns 404 | Wrong link URL, missing cache/asset, broken redirect | `href`, file GET, and Nexus logs |
| pip chooses unexpected version | Multiple indexes, higher version, `extra-index-url` | `pip -vv`, `config debug`, and project pages |
| Same version but different hash | Collision, redeploy, different source, or stale cache | SHA-256 across hosted/proxy/group/client |
| Wheel Name/Version mismatches filename | Wrong distribution metadata or broken package build | `METADATA` and filename |
| `Requires-Python` mismatch | Index has candidate but runtime rejects it | `Requires-Python` and Python version |
| Dependency graph changed | Different `Requires-Dist` or candidate metadata | `METADATA`, pip dependency tree, and lockfile |
| Nexus proxy misses new package | Remote cache/negative cache or stale metadata | Proxy status/cache policy and upstream response |
| Simple API works but install fails | Tarball URL, TLS, auth, platform wheel, or build backend | Tarball GET, logs, tags, and build dependencies |
| 401 | Nexus read credentials or upstream credentials | Distinguish client→Nexus vs. Nexus→upstream |
| 403 | Denied by RBAC/ACL or policy | Account, privilege, repository |
| 404 for internal package | Group missing hosted member, wrong normalized name, or nonexistent version | Browse hosted/group project page |
| Download goes out to public host | Metadata link/extra index/config or redirect | `pip -vv` and file URL |
| Cache hit installs, cache miss fails | Proxy upstream, auth, DNS/TLS/rate limit | Test uncached file and outbound logs |
| `--require-hashes` reports mismatch | File differs from approved hash or wrong candidate | Hash, URL, lockfile/requirements |

### 13.1. Collecting pip Resolver Logs

In a test environment:

~~~bash
python -m pip install -vvv \
  --index-url https://nexus.example.internal/repository/pypi-group/simple/ \
  company-auth-client==2.4.0
~~~

Verbose output reveals candidates, URLs, and resolver decisions. It may contain hostnames, usernames, or sensitive details depending on configuration. Before sharing logs, strip tokens, passwords, URL userinfo, and protected internal data.

Correlate with Nexus request/access logs at the same timestamp to determine:

- Did the client query the group or hosted/proxy directly?
- Which member did the group call?
- Was there a proxy cache miss and upstream request?
- Was the tarball downloaded from Nexus or another host?
- Were responses 200, 401, 403, 404, 429, or 5xx?
- Was there a redirect from the metadata URL to another domain?

### 13.2. Do Not Rely on pip Cache to Conclude Source

pip maintains an HTTP cache and wheel cache. A fast install or absence of new Nexus requests may result from client caching. To verify routing, use a dedicated virtual environment and cache directory in a lab or clean runner; document the cache state.

~~~bash
python -m pip install \
  --cache-dir ./.pip-cache-lab \
  --index-url https://nexus.example.internal/repository/pypi-group/simple/ \
  company-auth-client==2.4.0
~~~

Do not wipe shared runner caches or developer machine caches with active work just for testing. A fresh cache lets you observe requests, though you must still distinguish Nexus proxy caching.

## 14. CI/CD: Verifying Sources Before Executing Package Code

Installing a package can execute a build backend or create entry points. Never install dependencies from unapproved sources in high-privilege jobs.

~~~mermaid
flowchart TD
  A["Checkout reviewed code"] --> B["Load pip/Nexus config and read-only secret"]
  B --> C["Verify index URL and pip configuration"]
  C --> D["Resolve from approved Nexus group"]
  D --> E["Verify lockfile and hashes"]
  E --> F["Download/build/install in isolated environment"]
  F --> G["Test, scan, and inspect metadata"]
  G --> H{"Quality gate passed?"}
  H -->|"No"| X["Stop; save redacted logs"]
  H -->|"Yes"| I["Build distribution"]
  I --> J["Twine upload to PyPI hosted"]
  J --> K["Re-download via Nexus and compare SHA-256"]
  K --> L["Record provenance, version, and pipeline ID"]
~~~

### 14.1. Pre-Install Checks

- `index-url` points to the approved Nexus endpoint.
- `extra-index-url` and `find-links` do not add unapproved sources.
- Private packages have no public fallback.
- Lockfile/requirements pin versions and appropriate hashes.
- pip version and Python version are controlled.
- CI tokens only read the group during the install step.
- Build/test runs in an isolated environment and does not load production secrets for untrusted sources.

### 14.2. Publishers and Consumers Use Different Credentials

| Pipeline | Endpoint | Credential |
| --- | --- | --- |
| Consumer install | pypi-group Simple API | Read-only |
| Publisher upload | pypi-hosted upload endpoint | Publish-only |
| Nexus proxy | PyPI upstream | Remote read credential if upstream requires auth |

Never pass publish tokens to jobs running pull requests from forks or unreviewed code. Never let `.pypirc`, pip config, or environment dumps expose secrets.

### 14.3. Post-Publish Checks

After Twine upload:

1. Check the project page on both hosted and group.
2. Download the distribution via the group in a test environment.
3. Compare SHA-256 with the pre-upload file.
4. Read wheel metadata and confirm `Name`/`Version`/`Requires-Python`/`Requires-Dist`.
5. Run a hash-checked install.
6. Record repository, URL, version, hash, commit, and pipeline run.

If the hash differs, stop the rollout. Do not proceed simply because pip still manages to install it.

## 15. Hands-on Lab: Detecting Python Package Source Confusion

### 15.1. Lab Scenario

The lab Nexus has:

~~~text
pypi-hosted  : PyPI / hosted
pypi-proxy   : PyPI / proxy
pypi-group   : PyPI / group combining hosted and proxy
~~~

An internal package is already published:

~~~text
company-auth-client==2.4.0
~~~

The instructor prepares a test artifact with different content sharing the same project name in a separate lab registry or simulated test index project. Do not create fake packages on public PyPI and do not use production credentials.

### 15.2. Part A — Check Index Configuration

1. Run `python -m pip config debug` and record all read config files.
2. Check environment variables `PIP_INDEX_URL`, `PIP_EXTRA_INDEX_URL`, `PIP_FIND_LINKS`.
3. Record the exact Simple API URL the project uses.
4. Search for `--index-url` and `--extra-index-url` in requirements, Dockerfiles, CI scripts, and command wrappers.
5. Confirm the runner's pip version and Python interpreter.

### 15.3. Part B — Read Metadata Directly

1. GET the `company-auth-client` project page via `pypi-hosted`.
2. GET the same project page via `pypi-proxy` if permitted and the package exists upstream.
3. GET via `pypi-group`.
4. Record `Content-Type`, filename, URL, hash, `Requires-Python`, and `yanked` attribute if present.
5. Download a representative wheel/sdist from each source.
6. Compute SHA-256 and read `METADATA` inside the wheel.
7. Compare index metadata against distribution metadata.

### 15.4. Part C — Simulating Extra Index Risk

In a separate lab registry, create a scenario where two indexes serve a project with the same normalized name and different versions/candidates. Run:

~~~bash
python -m pip install -vvv \
  --index-url https://nexus.example.internal/repository/pypi-internal/simple/ \
  --extra-index-url https://packages.lab.example/simple/ \
  company-auth-client
~~~

Observe all candidates and file URLs. Do not infer that pip prioritizes the first index. Then test using only an approved Nexus index:

~~~bash
python -m pip install -vvv \
  --index-url https://nexus.example.internal/repository/pypi-internal/simple/ \
  company-auth-client==2.4.0
~~~

Record differences in selected versions/files and explain why using an extra index is not a trust boundary.

### 15.5. Part D — Hash-Checking

1. Obtain an approved wheel from a build artifact of known origin.
2. Compute SHA-256 independently.
3. Create requirements specifying the exact version and hash.
4. Run `pip install --require-hashes` through the Nexus endpoint.
5. Test with a lab file whose bytes differ to prove mismatch detection triggers.
6. Save redacted logs and checksums.

### 15.6. Evidence Sheet

| Field | Value to Record |
| --- | --- |
| Python/pip version | Versions from runner |
| Nexus repository | Hosted/proxy/group |
| Simple index URL | Actual URL used |
| Project normalized name | Name after normalization |
| Project/version | Package coordinates |
| Distribution filename | Wheel/sdist |
| Metadata URL host | Nexus or external upstream |
| Requires-Python | Values from index and distribution |
| Requires-Dist | Dependencies in METADATA |
| Index hash | Hash published by Simple API |
| Download SHA-256 | Independently computed hash |
| Lock/requirements hash | Approved hash |
| pip resolver log | Candidates and sources (secrets redacted) |
| Nexus log | Member/cache/upstream evidence |
| Result | Right source or collision detected |
| Remediation | Separate index/group, pin version/hash, fix config |

### 15.7. Acceptance Checklist

| Item | Passing Evidence |
| --- | --- |
| Distinguish hosted/proxy/group | Publish and Simple API endpoints clearly recorded |
| Read Simple API | Matching HTML/JSON project page inspected |
| Name normalization | Equivalent spellings of the same project name identified |
| Verify file metadata | Filename, URL, hash, `Requires-Python`/yanked |
| Verify wheel metadata | `Name`, `Version`, `Requires-Dist` |
| Verify bytes | SHA-256 of artifact and downloaded file match |
| Avoid extra-index confusion | Only approved endpoints/indexes used for private packages |
| Audit pip config | Files, env, command line, and `find-links` |
| Proper credential permissions | Read-only consumer, upload-only publisher |
| Secure CI | Production secrets never exposed to untrusted code |
| Post-publish verification | Re-downloaded via Nexus and checksums compared |
| Collision handling procedure | Owner, source of truth, new version, and rollout |

## 16. Self-Assessment Questions

1. What information does the Simple Repository API provide for pip to locate distributions?
2. For what purpose does PEP 503 normalize project names, and why does this affect package ownership?
3. How does PEP 691 differ from the HTML Simple API?
4. Does a wheel filename prove a trustworthy publisher or content?
5. Why is it necessary to inspect both Simple API metadata and `METADATA` inside the wheel?
6. How does `Requires-Python` affect candidate selection?
7. Why can `extra-index-url` cause dependency confusion when a private package shares a name with a public package?
8. Does putting Nexus first in `index-url` guarantee pip will always pick candidates from Nexus?
9. What does hash-checking mode prove, and what does it not prove?
10. Why must `pip config debug` audit environment variables, requirements, and `find-links` as well?
11. If a project page is served from Nexus yet the tarball `href` points to an external host, what should be inspected?
12. After publishing a wheel to hosted, what must be verified via the group before releasing an application?

**Completion criteria:** learners can read and explain Simple API metadata, inspect filenames and wheel/sdist metadata, verify distribution sources and checksums, configure pip to use only approved indexes, identify `extra-index-url`/dependency confusion risks, and prove via logs and hashes that CI installed the intended package from Nexus.
