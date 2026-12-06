# Publishing Python Packages with Twine and Proper Authentication

## Lesson Objectives

In the build and release pipeline, a Python package must move from source code into an installable distribution, be verified, uploaded to a controlled store, and verified again using an independent consumer account. **Twine** is the standard tool in the Python Packaging ecosystem for uploading source distributions and wheels to a package index. With Sonatype Nexus Repository, the upload target is a **PyPI hosted repository**.

This lesson belongs to the **Python and NuGet** chapter of the Nexus Repository operations module. It focuses on publishing Python packages with Twine, secure authentication, and post-upload verification.

After completing this lesson, you will be able to:

- Distinguish a source distribution (sdist) from a wheel (`.whl`) and understand why both are typically released.
- Create a package using `pyproject.toml`, build into `dist/`, and inspect metadata/contents before uploading.
- Distinguish the **Twine upload** URL on PyPI hosted from the **pip Simple API** URL used to install from Nexus.
- Configure `.pypirc`, `TWINE_*` environment variables, Nexus user tokens, and appropriate CA/TLS.
- Upload intentionally to a hosted repository using scoped publish permissions.
- Verify that the artifact exists, is downloadable via the read endpoint, has valid metadata/filename/version, and installs cleanly.
- Troubleshoot 401/403/404/409, duplicate versions, metadata errors, TLS issues, and wrong endpoints.
- Integrate build, verification, publish, and read-back into a CI/CD pipeline with retained evidence.

> **Scope:** Modern Python Packaging, `build`, Twine 7.x, and Nexus Repository 3.x. URLs, repository names, packages, and versions in this lesson are illustrative examples. UI, user token capabilities, and PEP support depend on the Nexus version/edition; verify the actual instance and version-specific documentation before production use. SPECIAL_NOTE is passed empty.

## 1. Roles of the Build Frontend, Distribution, and Twine

A Python project typically has source code and build metadata in `pyproject.toml`. The build frontend produces one or more **distribution artifacts**:

- **Source distribution (sdist)**: typically a `.tar.gz` file containing source code and data needed to build the package.
- **Wheel**: a `.whl` file, an installable format for pip to install directly; wheels may depend on Python version, ABI, and platform if they contain binary extensions.

Twine takes built artifacts and uploads them to a package index. Twine does not replace the build backend, does not decide versions automatically, does not test application logic, and does not guarantee package security. The workflow should be separated:

1. **Build**: generate sdist/wheel from a pinned source commit.
2. **Inspect**: verify files, metadata, version, dependencies, and packaged contents.
3. **Upload**: use Twine to send distributions to PyPI hosted.
4. **Read-back**: read metadata/files back from Nexus via the appropriate endpoint.
5. **Consume**: install with pip from the Nexus group using a read-only identity.
6. **Record**: store version, commit, SHA-256, build ID, publishing role, and results.

~~~mermaid
flowchart LR
    Source["Git source + pyproject.toml"] --> Build["python -m build"]
    Build --> Dist["dist/*.whl + *.tar.gz"]
    Dist --> Check["twine check + review"]
    Check --> Upload["twine upload"]
    Upload --> Hosted["Nexus PyPI hosted"]
    Hosted --> Read["Nexus PyPI group / Simple API"]
    Read --> Consumer["pip install with read-only identity"]
    Consumer --> Verify["Import, test, hash, record"]
~~~

**Separating responsibilities:** the build backend creates the package; Twine uploads distributions; Nexus authenticates, stores, and serves them; pip consumes the package. Mixing responsibilities makes it harder for pipelines to pinpoint whether failures occurred in the build, publication, or repository.

## 2. PyPI Repositories in Nexus: Hosted, Proxy, and Group

Nexus supports proxying public packages from PyPI, storing internal packages in PyPI hosted, and combining them via a PyPI group. A group provides a single read URL for pip or compatible tools. (Sonatype: https://help.sonatype.com/en/pypi-repositories.html)

| Repository Type | Purpose | Behavior |
|---|---|---|
| **PyPI hosted** | Stores packages published by the organization | Receives uploads from Twine; serves as release target |
| **PyPI proxy** | Caches packages from upstream PyPI | Serves cached public packages or fetches from upstream |
| **PyPI group** | Aggregates hosted/proxy/group of the same format | Provides a unified read endpoint for consumers |

~~~mermaid
flowchart TD
    Publisher["Protected CI: Twine"] -->|"Upload URL"| Hosted["pypi-internal (hosted)"]
    Hosted --> Group["pypi-all (group)"]
    Proxy["pypi-org-proxy (proxy)"] -->|"Cache from"| PyPI["pypi.org"]
    Proxy --> Group
    Pip["Developer / CI consumer"] -->|"Simple API /simple/"| Group
~~~

### 2.1. Creating a PyPI Hosted Repository

In the Nexus One UI, the typical path is:

1. Open **Settings → Repositories**.
2. Select **Create Repository**.
3. Select format **PyPI**, type **Hosted**.
4. Enter a name, such as `pypi-internal`.
5. Choose an administrator-approved Blob Store.
6. Configure fields according to policy/version and create the repository.

In the Classic UI, the recipe typically appears as `pypi (hosted)`. Fields may vary across Nexus versions. The account performing this step requires repository administration rights; developer publishers should not hold `nx-all` merely to upload. (Sonatype: https://help.sonatype.com/en/create-a-pypi-repository.html)

### 2.2. Creating Proxy and Group Repositories

The PyPI proxy points to upstream PyPI per official Nexus configuration. The group can contain `pypi-internal` and `pypi-org-proxy`, ordered as chosen by administrators.

- Use the **hosted URL** for Twine upload.
- Use the **group URL + /simple** for pip install/search.
- Do not upload packages to the group read endpoint.
- Do not place a private hosted repository into a public group readable by everyone.
- Verify member order, namespace ownership, and actual read permissions to mitigate package confusion.

### 2.3. Two Different URLs, Two Different Responsibilities

Assume Nexus has hostname `nexus.example.org`:

| Task | Example Endpoint | Tool |
|---|---|---|
| Upload package to hosted | https://nexus.example.org/repository/pypi-internal/ | Twine |
| Install package from group | https://nexus.example.org/repository/pypi-all/simple | pip |
| View package via Simple API | https://nexus.example.org/repository/pypi-all/simple/acme-billing/ | Browser/curl/pip |

Do not append `/simple` to the Twine upload URL just because pip uses that suffix. Likewise, do not use the hosted upload URL as the pip index if users need to resolve public packages via proxy. Cross-check endpoints against the Nexus repository type and instance documentation.

## 3. Structure of a Publishable Python Package

A project following modern standards may have:

~~~text
acme-billing/
├── pyproject.toml
├── README.md
├── LICENSE
├── src/
│   └── acme_billing/
│       ├── __init__.py
│       └── invoice.py
└── tests/
    └── test_invoice.py
~~~

Using a `src` layout helps prevent accidentally importing the package directly from the project folder before installing the distribution. `README` and `LICENSE` must have content compliant with metadata and policy.

### 3.1. Example pyproject.toml

Example using `setuptools` as the build backend:

~~~toml
[build-system]
requires = ["setuptools>=69", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "acme-billing"
version = "1.2.0"
description = "Shared billing helpers for Acme services"
readme = "README.md"
requires-python = ">=3.10"
license = { file = "LICENSE" }
authors = [
  { name = "Acme Platform Team" }
]
dependencies = [
  "requests>=2.31,<3"
]

[project.optional-dependencies]
test = [
  "pytest>=8"
]

[tool.setuptools.packages.find]
where = ["src"]
~~~

Points to review:

- `name` is the distribution name displayed on the package index; the Python import name may differ (`acme_billing`).
- `version` must be valid according to PEP 440.
- `requires-python` describes minimum/compatible Python versions.
- `dependencies` are runtime dependencies resolved when consumers install.
- `optional-dependencies` define extras; do not put test tools into default runtime dependencies if users do not need them.
- `build-system` declares the backend and build requirements; backend versions should be managed for reproducible builds.
- License/classifier and metadata fields must match PyPI/Nexus and company policies.

Distribution names on package indexes are normalized per PEP 503 rules: case and sequences of `.`, `_`, `-` can normalize to the same comparison form. Thus two names differing only by separators can collide. Choose an organization-owned namespace and verify the name before release.

### 3.2. Package Code and Tests

`src/acme_billing/invoice.py`:

~~~python
def format_invoice(invoice_id: str, amount: int) -> str:
    if amount < 0:
        raise ValueError("amount must be non-negative")
    return f"{invoice_id}:{amount}"
~~~

`src/acme_billing/__init__.py`:

~~~python
from .invoice import format_invoice

__all__ = ["format_invoice"]
~~~

`tests/test_invoice.py`:

~~~python
from acme_billing import format_invoice


def test_format_invoice():
    assert format_invoice("INV-1042", 2500) == "INV-1042:2500"
~~~

Tests must run in the project environment per the CI workflow before creating artifacts. Do not treat `twine check` as a unit test: that command focuses on distribution metadata/README rendering and does not run package logic.

## 4. Building Source Distributions and Wheels

### 4.1. Preparing the Build Environment

Use the Python version pinned by the project. Create a virtual environment:

~~~bash
python -m venv .venv
# Linux/macOS
. .venv/bin/activate

python -m pip install --upgrade pip build twine
~~~

Windows PowerShell:

~~~powershell
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip build twine
~~~

In strict CI, do not run unbounded `--upgrade` on every run. Pin `build`, Twine, and backend versions in constraints or a verified build image. The example above shows initial setup, not a complete pinning policy.

### 4.2. Running Tests and Building Distributions

~~~bash
python -m pytest
python -m build
~~~

By default, `python -m build` typically creates both a source distribution and a wheel under `dist/`:

~~~text
dist/
├── acme_billing-1.2.0.tar.gz
└── acme_billing-1.2.0-py3-none-any.whl
~~~

Filenames are illustrative. The `py3-none-any` wheel tag suits pure Python wheels matching that tag; packages with native extensions can produce wheels for specific Python ABIs/OSes/architectures. Do not rename files manually to fake compatibility.

### 4.3. Inspecting Built Files

~~~bash
python -m twine check dist/*
python -m zipfile -l dist/acme_billing-1.2.0-py3-none-any.whl
tar -tzf dist/acme_billing-1.2.0.tar.gz
~~~

`twine check` checks metadata and long description/rendering within Twine's capabilities. Inspect file listings to detect:

- Missing required packages or modules.
- Leaked `.env`, private keys, files containing secrets, or test data.
- Unnecessary build/cache files inside the distribution.
- Missing README or license files.
- Wheel/sdist not matching the expected version or name.

Do not extract untrusted artifacts into a working directory containing important files.

### 4.4. Inspecting Actual Metadata

You can extract and read metadata from a wheel:

~~~bash
python -m zipfile -e dist/acme_billing-1.2.0-py3-none-any.whl ./wheel-inspect
~~~

Then inspect `*.dist-info/METADATA` inside the inspect directory. Verify `Name`, `Version`, `Requires-Python`, `Requires-Dist`, extras, and license. For an sdist, inspect the file list before extracting.

**Do not manually edit METADATA inside a wheel after building.** If metadata is wrong, fix `pyproject.toml`/backend config, rebuild from source, and rerun tests and checks.

## 5. Configuring Twine to Upload to Nexus Hosted

### 5.1. Creating a .pypirc Configuration

Twine reads repository settings from `.pypirc` in the home directory or the file specified by `--config-file`. The file should use UTF-8. Standard `.pypirc` declares aliases under `[distutils]` `index-servers`, then defines the URL and authentication in each corresponding section. (PyPA: https://packaging.python.org/en/latest/specifications/pypirc/)

Example configuration:

~~~ini
[distutils]
index-servers =
    nexus-hosted

[nexus-hosted]
repository = https://nexus.example.org/repository/pypi-internal/
username = <NEXUS_UPLOAD_USERNAME>
password = <NEXUS_UPLOAD_TOKEN_OR_PASSWORD>
~~~

These are **placeholders**, not real credentials. Nexus user token mechanisms may use a token name code and token passcode; configure according to the authentication method of your Nexus instance. Do not blindly apply PyPI.org API token conventions to Nexus if the instance does not support them.

`.pypirc` files containing credentials must be protected with filesystem permissions and never committed to Git. On Unix/macOS:

~~~bash
chmod 600 ~/.pypirc
~~~

Twine supports `.pypirc`; Sonatype describes how to configure Twine for PyPI hosted in its official documentation. (https://help.sonatype.com/en/configure-pypi-with-nexus.html)

### 5.2. Do Not Use .netrc for Twine

Some HTTP clients such as pip can read credentials from `.netrc`; **Twine does not support `.netrc`** according to Sonatype documentation. For Twine, use `.pypirc`, command options, or `TWINE_*` environment variables. Do not assume that because pip can install private packages using `.netrc`, Twine can upload using the same `.netrc`.

### 5.3. Using Environment Variables in CI

Twine supports:

- `TWINE_REPOSITORY` or `TWINE_REPOSITORY_URL`
- `TWINE_USERNAME`
- `TWINE_PASSWORD`
- `TWINE_CERT` when a custom CA certificate is needed

Shell example:

~~~bash
export TWINE_REPOSITORY_URL="https://nexus.example.org/repository/pypi-internal/"
export TWINE_USERNAME="$NEXUS_TWINE_USERNAME"
export TWINE_PASSWORD="$NEXUS_TWINE_PASSWORD"

python -m twine upload --non-interactive dist/*
~~~

In CI, `NEXUS_TWINE_USERNAME` and `NEXUS_TWINE_PASSWORD` must come from a secret store; do not echo them, write them to artifacts, or pass them on the command line where platform/logs could capture arguments. Only publish jobs should receive `TWINE_*` variables.

If using `--repository nexus-hosted`, the alias must exist in `.pypirc`. If using `TWINE_REPOSITORY_URL`, the alias can be omitted, but the URL must be the **hosted upload endpoint**. Command-line options may take precedence over env/config; confirm the target before release. (Twine docs: https://twine.readthedocs.io/en/stable/)

### 5.4. Separating Read and Publish Permissions

| Identity | Required Permissions | Should Not Have |
|---|---|---|
| Developer/PR test | Read packages needed for testing | Publish releases, repository administration |
| Protected release CI | Upload to the designated PyPI hosted repository | `nx-all`, deleting packages outside scope |
| Consumer CI | Read from approved PyPI group/hosted | Upload or delete |
| Nexus administrator | Administer repositories/roles/blob stores | Using admin tokens for routine builds |

Publishers should only write to the required hosted repository. If there are multiple teams, separate accounts by team/repository.

## 6. Uploading Packages with Twine

### 6.1. Verifying the Target Before Sending

Before running, confirm:

- `TWINE_REPOSITORY_URL` points to the `pypi-internal` hosted repository, not a group or proxy.
- Artifacts in `dist/` belong to the expected project and version.
- Built from an approved source commit/tag.
- `twine check dist/*` passed.
- Credentials belong to a publisher identity with upload permission to that hosted repository.
- The TLS endpoint is HTTPS and the certificate is trusted.

A dangerous mistake is accidentally uploading to public PyPI or another hosted repository. Record the target URL with secrets masked in the release log.

### 6.2. Uploading via Alias in .pypirc

~~~bash
python -m twine upload --repository nexus-hosted dist/*
~~~

Twine reads the endpoint and credentials from the `nexus-hosted` section of `.pypirc`.

### 6.3. Uploading via Direct URL

~~~bash
python -m twine upload \
  --repository-url https://nexus.example.org/repository/pypi-internal/ \
  dist/*
~~~

The command specifies the upload endpoint explicitly. Authentication must still come from protected config/secrets or Twine options per policy. Do not append `/simple` to the Twine URL.

### 6.4. Avoiding Duplicate Version Uploads

Python package indexes typically treat distribution name/version/filename as the release identifier. Nexus overwrite/redeployment behavior depends on repository settings and format. Even if an instance permits re-uploading, do not treat overwriting an already consumed release as the default bugfix workflow.

If version `1.2.0` was published with buggy wheel code:

1. Block promotion/release announcements if not yet widely released.
2. Inspect Nexus contents and publish logs.
3. Fix the source, bump the version per policy (e.g., `1.2.1`), and rebuild/retest.
4. Publish the new version.
5. Update consumer locks/constraints.
6. Retain provenance showing which build produced the faulty version.

Do not manually delete blobs or alter archives in the storage directory. Use supported Nexus UI/API actions if an approved quarantine/delete process exists; normally, releasing a new version is safer and offers better traceability.

## 7. Verifying the Package Was Received by Nexus

### 7.1. Checking in Hosted

After uploading, use Nexus Browse/Search or the appropriate API to verify:

- PyPI package name and version.
- Distribution filenames `.whl` and `.tar.gz`.
- Size, ingest status, and timestamp if displayed by UI/API.
- Correct repository (`pypi-internal`).

Browse confirms the asset exists, but does not prove consumers have read permissions. Continue testing through the read endpoint using a separate identity.

### 7.2. Understanding Simple API Endpoints

pip uses the Python Simple Repository API per PEP 503. With Nexus:

~~~text
Upload endpoint:
https://nexus.example.org/repository/pypi-internal/

Install index:
https://nexus.example.org/repository/pypi-all/simple

Project page:
https://nexus.example.org/repository/pypi-all/simple/acme-billing/
~~~

Project names in Simple API URLs are normalized: lowercased, with runs of `.`, `_`, and `-` replaced by `-` per canonicalization rules. Thus `Acme_Billing`, `acme.billing`, and `acme-billing` all map to `acme-billing`. Cross-check PEP 503 and Nexus responses; do not guess the path from the Python import name.

Test the project endpoint:

~~~bash
curl -fsS \
  https://nexus.example.org/repository/pypi-all/simple/acme-billing/
~~~

If the repository is private, supply read-only credentials via an approved HTTP client method; do not embed passwords in URLs or shell history.

### 7.3. Verifying Metadata via Simple API

Nexus supports the HTML Simple API per PEP 503. Depending on version, Nexus additionally supports:

- **PEP 658**: separate distribution metadata described in the Simple API.
- **PEP 691**: JSON representation of the Simple API via content negotiation.
- **PEP 700**: additional version, file size, and upload time in the JSON Simple API on supported Nexus versions.
- **PEP 714**: updated core metadata field names in the Simple API.

According to current Sonatype documentation, PEP 658/691 arrived in Nexus Repository 3.93, PEP 700 arrived in 3.94, and PEP 714 is documented in recent PyPI docs. Verify your version/edition before relying on the newer fields. (https://help.sonatype.com/en/pypi-repositories.html)

You can test JSON content negotiation on a supported instance:

~~~bash
curl -fsS \
  -H "Accept: application/vnd.pypi.simple.v1+json" \
  https://nexus.example.org/repository/pypi-all/simple/acme-billing/
~~~

If an older server does not support the JSON Simple API, the response may be HTML or an unsupported status; that does not automatically mean the artifact is missing. Use HTML PEP 503 and an appropriate pip client for baseline verification.

### 7.4. Verifying Checksums

After building, record the SHA-256 of each distribution:

~~~bash
python -c "import hashlib,pathlib; [print(hashlib.sha256(p.read_bytes()).hexdigest(), p.name) for p in pathlib.Path('dist').glob('*')]"
~~~

After downloading artifacts from Nexus into a verification directory:

~~~bash
sha256sum dist/*.whl dist/*.tar.gz
sha256sum downloaded/*
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash .\dist\*.whl -Algorithm SHA256
Get-FileHash .\downloaded\* -Algorithm SHA256
~~~

Hashes are meaningful when comparing against the right source. Store pre-upload checksums along with commit/build ID, then recompute from the file downloaded using a read-only identity. If they differ, halt promotion and investigate the endpoint, artifact, proxy, storage, or rebuild.

## 8. Test Installing from Nexus with pip and an Independent Consumer Environment

### 8.1. Separating Upload Credentials from Read Credentials

The publisher uses credentials that write to hosted. The consumer uses a different account that only reads the group endpoint. This verifies actual permissions.

Create a new consumer environment:

~~~bash
python -m venv .venv-consumer
# Linux/macOS
. .venv-consumer/bin/activate
python -m pip install --upgrade pip
~~~

Windows PowerShell:

~~~powershell
.\.venv-consumer\Scripts\Activate.ps1
python -m pip install --upgrade pip
~~~

### 8.2. Configuring pip to Use the Nexus Group

~~~bash
python -m pip install \
  --index-url https://nexus.example.org/repository/pypi-all/simple \
  acme-billing==1.2.0
~~~

If Nexus requires authentication, use pip configuration/secret store or a policy-protected `.netrc`. Do not embed username/password in URLs as they can leak via process lists, command history, and logs.

Do not arbitrarily configure `--extra-index-url https://pypi.org/simple` as a fallback. When pip searches for packages across multiple indexes, package names can exist in multiple sources, creating dependency confusion risk. Prefer a Nexus group as the single managed source and let Nexus proxy handle public packages.

### 8.3. Verifying Import and Functionality

~~~bash
python -c "from acme_billing import format_invoice; print(format_invoice('INV-1042', 2500))"
~~~

Expected output:

~~~text
INV-1042:2500
~~~

Then run consumer or application tests. If `pip install` succeeds but import fails, the distribution may omit the proper module, the package name may differ from the import name, the wheel/sdist build may be broken, or the Python version may be incompatible.

### 8.4. Distinguishing Hosted Read from Group Read

Check the same project path through:

- `pypi-internal` hosted: verifies the package published by the organization.
- `pypi-all` group: verifies consumers can read it.
- `pypi-org-proxy` proxy: verifies public packages via upstream.

If hosted returns 200 while group returns 404/403, inspect group membership, read permissions, selectors, and endpoints; do not conclude Twine upload failed.

## 9. CI/CD: Build, Verify, Publish, Read-Back

### 9.1. Recommended Release Pipeline

~~~mermaid
flowchart TD
    Commit["Protected tag / approved commit"] --> Env["Pin Python + build tools"]
    Env --> Test["Unit tests + static checks"]
    Test --> Build["python -m build"]
    Build --> Check["twine check + inspect files"]
    Check --> Hash["SHA-256 + record metadata"]
    Hash --> Gate{"Release gate approved?"}
    Gate -->|No| Stop["Stop; do not publish"]
    Gate -->|Yes| Upload["Twine upload to hosted"]
    Upload --> Browse["Verify hosted metadata/files"]
    Browse --> ReadBack["Consumer read via group"]
    ReadBack --> Install["pip install exact version"]
    Install --> Smoke["Import / smoke test"]
    Smoke --> Report["Store release evidence"]
~~~

### 9.2. Job Permissions Separation

- PR job: build/test; may read dependencies but has no upload secret.
- Main branch job: test and artifact checks; does not auto-publish without passing gates.
- Protected tag/release job: receives Twine upload credentials and uploads to the proper hosted repository.
- Consumer smoke job: uses read-only credentials, installs the exact version via group, and runs import/tests.
- Admin job: manages repositories/roles under change management, separate from package pipelines.

Never grant publish credentials to fork PRs or untrusted code; build backends can execute arbitrary code during builds. CI must isolate runners and supply secrets only at the upload stage after build/tests pass.

### 9.3. Controlled Shell Script Example

~~~bash
set -euo pipefail

python --version
python -m pip --version

python -m pytest
rm -rf dist
python -m build
python -m twine check dist/*

# Record checksums before publishing
python -c "import hashlib,pathlib; [print(hashlib.sha256(p.read_bytes()).hexdigest(), p.name) for p in pathlib.Path('dist').glob('*')]"

# TWINE_* variables are supplied by the secret store to the protected release job.
test -n "$TWINE_REPOSITORY_URL"
test -n "$TWINE_USERNAME"
test -n "$TWINE_PASSWORD"

python -m twine upload --non-interactive dist/*
~~~

This script illustrates Bash. Windows runners need equivalent PowerShell syntax. `rm -rf dist` is used only in a temporary build workspace created for the release; never run it in shared/unverified directories.

Separate the read-back step into an independent job/identity after upload. Do not use publisher credentials to simulate a consumer.

### 9.4. Retaining Release Evidence

Each publication should record:

- PEP 440 package name/version and distribution filenames.
- Source Git commit/tag and build ID.
- Python version, build backend, and `build`/Twine versions.
- Unit test, `twine check`, and security/license scan results if applicable.
- Pre-upload SHA-256 of sdist/wheel.
- Target Nexus hosted repository, upload timestamp, and identity/role ID (do not store tokens).
- Read-back URL, downloaded checksums, and `pip install`/import smoke test results.
- Approver, change/release ticket, and link to redacted logs.

## 10. Common Errors and Troubleshooting

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| Twine 401 | Wrong/expired username/password/token or unsuitable auth realm | Check secret scope, user token, and Nexus account |
| Twine 403 | Principal lacks permission to upload to hosted | Check target repository and write privilege |
| Twine 404 | Wrong URL, wrong repository name, accidentally added `/simple` to upload URL | Verify PyPI hosted endpoint |
| Twine 409/400 | Distribution/version/file already exists or server rejected metadata | Check version, duplicate artifact, and response |
| Repository not found | `.pypirc` alias does not exist or wrong `index-servers` | Check alias and `--repository` |
| Upload succeeds but pip cannot find package | Group missing hosted, pip using wrong `/simple`, insufficient read permissions | Test hosted/group project page and pip config |
| Metadata 200 but tarball fails | Wrong distribution link, missing asset, or different permissions | Test specific file URL with read-only identity |
| Invalid distribution | Invalid metadata/filename/RECORD or build error | Rebuild, run `twine check`, inspect wheel/sdist |
| Unknown distribution format | File passed to Twine is not a valid distribution | Upload only artifacts built in `dist/` |
| Unsupported Python version | `Requires-Python` or wheel tag mismatch | Inspect `METADATA` and wheel tags |
| TLS verify failed | Runner does not trust Nexus CA | Install proper CA and configure Twine/pip trust |
| Read-back checksum differs | Uploaded wrong file, proxy served different copy, overwrite, or corruption | Halt release, compare SHA-256 and logs |
| Package name collision | Normalized name collides with existing package | Check canonical name and namespace |
| Timeout after upload | Server may have received the file before client got the response | Check Browse/API before retrying |

### 10.1. 401 and 403 Are Not the Same

- **401 Unauthorized** generally indicates missing, wrong, or invalid authentication.
- **403 Forbidden** generally indicates the identity was authenticated but lacks upload authorization.

Verify identity, target repository, publish privileges, and auth method. Do not switch to an admin account merely to make the error disappear.

### 10.2. Duplicate Versions

If Twine reports the server rejected uploading an existing distribution version:

1. Determine whether the previous upload actually succeeded.
2. Inspect Nexus Browse and Simple API.
3. Compare filename/version/hash against release evidence.
4. If the previous copy is valid, do not overwrite it.
5. If the previous copy is faulty, follow incident/quarantine procedures and release a new version.

Do not retry blindly after a timeout because the server may have received the artifact while the client missed the response.

### 10.3. TLS and Internal CAs

Use HTTPS and a valid certificate chain. If Nexus uses an internal CA, install the CA into the trust store or configure the client's supported CA file in a managed way. Twine supports `TWINE_CERT` to specify a custom certificate bundle; pip supports `cert`/`--cert`. Never disable TLS verification in production.

### 10.4. Sdist and Wheel Content Mismatch

If the sdist installs cleanly while the wheel fails to import, or vice versa:

- Compare file lists and metadata between the two distributions.
- Inspect package discovery/build backend configuration.
- Check native extensions, build isolation, and wheel platform tags.
- Create a fresh consumer venv and install each format separately if needed.
- Rebuild from the same commit with a pinned backend and compare checksums.

Do not edit archives inside Nexus; fix source/build config and release a new version.

## 11. Versioning, Package Names, and Release Policies

### 11.1. Python Versioning Rules

Python packages generally follow PEP 440:

| Release Type | Example | Meaning |
|---|---|---|
| Stable release | 1.2.0 | Stable release |
| Patch release | 1.2.1 | Bug fix |
| Pre-release | 1.3.0rc1 | Release candidate |
| Alpha/beta | 1.3.0a1, 1.3.0b2 | Pre-release testing |
| Development release | 1.3.0.dev4 | Development build |

Do not infer version comparison rules using string comparisons. Use a PEP 440 parser such as `packaging.version.Version` in automation.

A Nexus/PyPI index may expose multiple releases; pip selects candidates by specifier, `Requires-Python`, pre-release policy, and constraints. Production consumers should pin versions or use managed constraints/lockfiles.

### 11.2. Never Change Contents While Keeping the Same Version

Consumed releases must remain immutable per policy. Same package/version with different binaries breaks reproducibility, caching, and audits. When a fix is needed:

- Bump the version according to release policy.
- Rebuild from a reviewed commit.
- Generate new checksums and perform read-back.
- Update consumer constraints/locks.
- Retain a link between the defective version and the replacement version.

### 11.3. Namespaces and Ownership

Public package names can be squatted; internal packages should use owned namespaces/distinct names. When names collide across multiple indexes, multi-index/fallback configurations can introduce dependency confusion. Use a Nexus group with approved members, isolate private hosted repositories, and manage read permissions.

## 12. Hands-on Exercises

### Exercise 1 — Build and Inspect a Package

From the `acme-billing` project:

1. Complete `pyproject.toml` with version `1.2.0`, `requires-python`, and runtime dependency.
2. Run unit tests.
3. Build both sdist and wheel.
4. Run `twine check dist/*`.
5. List files inside the wheel and sdist.
6. Compute SHA-256 and store alongside commit/build ID.

**Expected result:** Two appropriate distributions exist, metadata is valid, no secrets or junk files are present, and hashes are recorded prior to upload.

### Exercise 2 — Configure .pypirc Securely

Create an alias `nexus-hosted` pointing to `https://nexus.example.org/repository/pypi-internal/`. Write a placeholder `.pypirc`, explain file permissions, how `--repository` works, how credentials belong in a secret store, and why `.netrc` does not configure Twine.

### Exercise 3 — Distinguish Upload URL from Install URL

Given:

~~~text
Hosted upload: https://nexus.example.org/repository/pypi-internal/
Group read:    https://nexus.example.org/repository/pypi-all/
~~~

Write the Twine upload and pip install commands; explain why `/simple` is used on the pip side and not added to the Twine URL. Then check the canonical project page path for `acme_billing`.

### Exercise 4 — Handle 403 and Duplicate Versions

Twine returns 403 when uploading `acme-billing==1.2.0`. After granting the right permissions, the pipeline retries, but the server reports the file/version already exists. Describe how to check whether the first attempt succeeded, how to compare checksums, and why releases should not be overwritten.

### Exercise 5 — CI Consumer Read-Back

Design a post-publish job: create a new virtual environment; use a read-only identity; configure pip via `pypi-all/simple`; install the exact version; import and call `format_invoice`; compute the downloaded distribution hash; and save redacted logs.

## 13. Acceptance Checklist

- [ ] Package name/version valid; owner/namespace confirmed.
- [ ] `pyproject.toml` declares build backend, `requires-python`, dependencies, and metadata.
- [ ] Unit tests run before build.
- [ ] `python -m build` produces expected sdist and wheel.
- [ ] `twine check dist/*` passes; file list and metadata inspected.
- [ ] No credentials, private keys, or unintended data in distributions.
- [ ] Nexus has the proper PyPI hosted repository; publisher is scoped to that repository.
- [ ] `.pypirc`/`TWINE_*` use a secret store; no passwords/tokens committed or logged.
- [ ] Twine upload URL is the hosted root, not group `/simple`.
- [ ] Upload runs from a protected release job with source commit/tag recorded.
- [ ] Nexus Browse/Simple API confirms the right package/version/files.
- [ ] Downloaded SHA-256 matches pre-upload artifacts.
- [ ] Consumers use a read-only identity and group `/simple`.
- [ ] Clean virtual environment install and import/tests succeed.
- [ ] Versions immutable per policy; package fixes use a new version.
- [ ] CI records build ID, commit, tool versions, checksums, and read-back.
- [ ] TLS/CA valid; SSL verification is not disabled to bypass errors.
- [ ] Runbook exists for 401/403/404/409, timeouts, and unknown upload states.

## Official References

- [Sonatype — PyPI Repositories](https://help.sonatype.com/en/pypi-repositories.html): PyPI hosted/proxy/group and Simple Repository API.
- [Sonatype — Create a PyPI Repository](https://help.sonatype.com/en/create-a-pypi-repository.html): creating PyPI hosted and group repositories.
- [Sonatype — Configure PyPI with Nexus](https://help.sonatype.com/en/configure-pypi-with-nexus.html): pip, Poetry, uv, Twine, `.pypirc`, auth, and TLS.
- [Sonatype — PyPI CLI Usage](https://help.sonatype.com/en/pypi-cli-usage.html): uploading with Twine/Poetry/uv.
- [Python Packaging User Guide — Packaging Python Projects](https://packaging.python.org/en/latest/tutorials/packaging-projects/): project structure, building sdist/wheel, and uploading.
- [Python Packaging User Guide — .pypirc specification](https://packaging.python.org/en/latest/specifications/pypirc/): package index config file format.
- [Twine documentation](https://twine.readthedocs.io/en/stable/): repository options, authentication, environment variables, and upload.
- [PyPA — Python Simple Repository API (PEP 503)](https://peps.python.org/pep-0503/): project names and Simple API.
- [PyPA — PEP 440 Version Identification](https://peps.python.org/pep-0440/): version scheme and ordering.
- [PyPA — Binary Distribution Format (Wheel, PEP 427)](https://peps.python.org/pep-0427/): wheel format.
- [PyPA — Source Distribution Format (PEP 625)](https://peps.python.org/pep-0625/): sdist filename format.
