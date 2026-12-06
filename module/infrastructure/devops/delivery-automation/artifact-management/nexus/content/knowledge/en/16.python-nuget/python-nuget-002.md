# Configuring pip to Download Libraries Through Nexus

> **Chapter:** Python and NuGet  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage, distribute, and control artifacts across the build/release pipeline, including hosted/proxy/group repositories, Maven, npm, Docker registry, retention policies, access control, CI/CD, backup, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:
1. Explain how Nexus provides a Python Package Index (PyPI) via hosted, proxy, and group repositories.
2. Configure `pip` to use Nexus as the package index for dependency installation.
3. Distinguish `index-url`, `extra-index-url`, `find-links`, and direct package sources; avoid inadvertently opening paths to download from public PyPI.
4. Set up authentication, CA/TLS, and secure credentials for developers, CI runners, and deployment environments.
5. Pin versions, constraints, and hashes to produce reproducible builds.
6. Test from a clean virtual environment and pip cache; troubleshoot authentication, TLS, package-not-found, wheel incompatibility, and upstream errors.

## 1. The PyPI Repository Model in Nexus

`pip` is the Python package installer. By default, pip queries a Python Package Index via the Simple Repository API to find matching distributions, read metadata, and download wheels or source distributions.

With Sonatype Nexus Repository, PyPI repositories are typically organized as follows:

| Example Repository | Format + type | Role | Client Usage |
| --- | --- | --- | --- |
| `pypi-internal` | PyPI + hosted | Stores internal packages built/published by teams | Publish; read when granted permission |
| `pypi-proxy` | PyPI + proxy | Caches packages from upstream PyPI | Read |
| `pypi-all` | PyPI + group | Combines hosted and proxy of the same format | Read dependencies |

Repository names and endpoints in this lesson are examples; replace them with your actual Nexus URLs. **Publish internal packages to hosted; pip installs dependencies via group** when teams want a unified endpoint. Do not use Maven, npm, or Docker repository URLs for pip.

~~~mermaid
flowchart LR
    PIP["pip / CI"] --> G["Nexus pypi-all (group)"]
    G --> H["pypi-internal (hosted)"]
    G --> X["pypi-proxy (proxy)"]
    X --> U["PyPI upstream"]
    PUB["Build publisher"] -->|"twine upload"| H
~~~

A group allows consumers to use a single index URL. A proxy fetches content from the configured upstream; hosted stores packages published by the organization. Read access to the group and publish permissions on hosted should be kept separate.

## 2. PyPI Simple API and Nexus Endpoints

pip locates packages through the Simple API. For the `requests` package, the index client may query a path similar to:

~~~text
https://packages.example.com/repository/pypi-all/simple/requests/
~~~

Index endpoints typically end with `/simple/`. Some Nexus versions display the repository URL in the form:

~~~text
https://nexus.example.com/repository/pypi-all/simple
~~~

These are sample endpoints. Open the repository configuration page in Nexus to obtain the exact **PyPI index URL**; do not guess the path from a Maven repository. Nexus version/edition and reverse proxies can affect the published URL.

### 2.1. Role of Each Type

- **Hosted:** destination for publishing packages such as `acme-data-tools==1.4.0` or `acme_data_tools-1.4.0-py3-none-any.whl`.
- **Proxy:** fetches packages from upstream PyPI and caches metadata/distributions via Nexus mechanisms.
- **Group:** unified read endpoint combining hosted and proxy. If an internal package shares a name with a public package, clear namespace policies and package source controls are required.

Do not assume a group automatically prioritizes internal packages safely in every scenario. Verify member order, Nexus version routing behavior, and potential **dependency confusion**. For internal packages, use organization-controlled namespaces/names and avoid common public names.

## 3. Configuring pip Using index-url

The simplest way to point pip to a Nexus group is `--index-url`:

~~~bash
python -m pip install --index-url https://nexus.example.com/repository/pypi-all/simple requests
~~~

`--index-url` overrides pip's primary index for that invocation. Specifying the Nexus group directs pip to search for packages within the configured index scope.

For repeatable project usage, you can use `pip.conf` on Linux/macOS or `pip.ini` on Windows. Example project-local configuration:

~~~ini
[global]
index-url = https://nexus.example.com/repository/pypi-all/simple
disable-pip-version-check = true
~~~

Place the file in the proper location and scope supported by pip; configuration can come from command-line flags, environment variables, global/user/site config files, or virtual environments. When debugging, inspect effective configuration using:

~~~bash
python -m pip config debug
python -m pip config list
~~~

Never put real tokens into committed config files. The index URL should use HTTPS with a hostname holding a valid certificate.

### 3.1. Differences Between `index-url` and `extra-index-url`

| Option | Meaning | Implications to Understand |
| --- | --- | --- |
| `--index-url` | Sets the primary index | Can use a Nexus group as the sole index source by design |
| `--extra-index-url` | Adds another index alongside the primary index | pip inspects multiple sources when selecting packages; dependency confusion risk if package names collide |
| `--find-links` | Searches for distributions at a page/path containing files | Useful for a wheelhouse or managed artifact directory |
| `--no-index` | Does not query package indexes | Combined with `--find-links` for offline installs from a prepared source |

**Recommendation for internal systems:** configure a single Nexus group as the primary `index-url`, adding other sources only after a risk assessment. Do not configure public PyPI as an `extra-index-url` merely as a "fallback" when internal packages might also exist there. pip does not treat the primary index as sufficiently higher trust to protect against all package name collisions; a package with the same name in another source can win by version.

Example that should not be used arbitrarily:

~~~bash
python -m pip install --index-url https://nexus.example.com/repository/pypi-all/simple --extra-index-url https://pypi.org/simple acme-internal-lib
~~~

If additional sources are present, namespace rules, allowlists, version/hash pinning, and verification of the selected package source are required. A safer option is to mirror/proxy public packages via Nexus and publish internal packages into a hosted repository with a dedicated namespace.

## 4. Configuring Authentication for Private Indexes

Private repositories may require authentication. Supported mechanisms depend on how Nexus is configured and the pip version; HTTP Basic credentials or an appropriate credential manager are commonly used.

Example URL syntax with environment variables for illustration only:

~~~text
https://USER:TOKEN@nexus.example.com/repository/pypi-all/simple
~~~

Do not place user/token directly into URLs in source control files, command history, or logs. Special characters in usernames/passwords also need URL-encoding if required by the authentication mechanism.

### 4.1. Prefer Secure Credentials

Options to consider:
- Use your CI's credential binding/secret manager to supply details only to jobs that need them.
- Use an organization-supported credential helper or keyring on developer workstations.
- Use a dedicated account/service account with read permission on the group; publishers use a separate credential with hosted publish permission.
- Restrict token lifetime and scope if supported by Nexus/IdP; maintain rotation and revocation processes.

Do not share a Nexus admin account for pip. Installing packages requires read permission only; publishing packages requires write permission on a specific hosted repository.

### 4.2. CI Example Generating a Temporary Configuration

Bash example on a Linux runner where secrets are injected by CI as environment variables:

~~~bash
set -eu
umask 077
: "$PIP_INDEX_USER"
: "$PIP_INDEX_TOKEN"

PIP_CONFIG_DIR="$(mktemp -d)"
trap 'rm -rf "$PIP_CONFIG_DIR"' EXIT
cat > "$PIP_CONFIG_DIR/pip.conf" <<EOF
[global]
index-url = https://${PIP_INDEX_USER}:${PIP_INDEX_TOKEN}@nexus.example.com/repository/pypi-all/simple
disable-pip-version-check = true
EOF

python -m pip install --config-file "$PIP_CONFIG_DIR/pip.conf" -r requirements.txt
~~~

This example illustrates creating a temporary file; URL-encode credentials if they contain special characters and verify pip does not expose URLs containing secrets in output/logs. A better pattern is using a keyring/credential provider or standardized CI secret injection mechanism. Restrict file permissions and delete the file after the job; do not cache or upload the config file.

For many pipelines, separate read-only configuration from publish configuration. Pull requests from untrusted sources must never receive publisher secrets.

## 5. TLS and Internal CAs

pip needs to trust the Nexus TLS certificate. If Nexus uses an internal CA, install the CA into the trust store used by Python/pip. For a custom CA bundle, pip can accept the path via `--cert` or the corresponding configuration variable:

~~~bash
python -m pip install --cert /etc/ssl/certs/company-ca-bundle.pem --index-url https://nexus.example.com/repository/pypi-all/simple requests
~~~

The path above is an example; use the CA bundle provided by your administrator and verify the chain and hostname. Do not use `--trusted-host` or disable TLS verification as a default fix. Options that weaken security verification may only be considered in tightly constrained lab environments, never in production.

Verify certificates from the actual runner or workstation. A laptop trusting a CA does not mean build containers or Kubernetes nodes have the corresponding CA installed.

## 6. Standardizing Python Environments and pip Versions

A reproducible build requires controlling the Python version, pip version, platform, and dependencies. Start with a virtual environment to avoid mixing system packages:

~~~bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell:
# .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python --version
python -m pip --version
~~~

In CI, pin the Python version via standardized images/runners/toolchains. Update pip in a controlled manner and use a tested version; do not assume the latest pip is compatible with every Python version in operation.

## 7. Locking Dependencies and Checking Hashes

A minimal `requirements.txt` can pin versions:

~~~text
requests==2.32.3
urllib3==2.2.3
~~~

Version pinning reduces the chance of pip picking a different release, but alone it does not guarantee identical downloaded content. Generate vetted lock/requirements files including transitive dependencies, platform markers, and distribution hashes when required by your workflow.

Example hash-mode syntax:

~~~text
requests==2.32.3 --hash=sha256:<sha256-of-verified-wheel-or-sdist>
urllib3==2.2.3 --hash=sha256:<sha256-of-verified-distribution>
~~~

These are placeholders. Replace them with real hashes generated and verified from trusted distributions. When using `--require-hashes`, **every dependency to be installed** must be pinned and have matching hashes; the requirements file must include all transitive dependencies.

~~~bash
python -m pip install --require-hashes -r requirements-hashed.txt
~~~

Hashes verify that downloaded bytes match the trusted lock values; they do not prove authorship or legitimate origin on their own. Record origin, approvals, and provenance through separate supply-chain processes.

### 7.1. Differences Between Constraints and Requirements

- `requirements.txt` lists packages to install.
- `constraints.txt` sets version limits when a package is requested elsewhere; it does not force installation of all packages in the file.
- Tool lockfiles (such as pip-tools/Poetry/uv per team standards) can record concrete dependency graphs and hashes; standardize on one tool to avoid multiple sources of version truth.

Example constraint:

~~~text
urllib3<3
requests==2.32.3
~~~

Run install with both files:

~~~bash
python -m pip install -r requirements.txt -c constraints.txt
~~~

Do not use constraints as a full lockfile if the project requires reproducing the entire graph.

## 8. Building Internal Packages and Publishing to Hosted

Internal Python packages can be built into wheels and source distributions, then published to PyPI hosted in Nexus. Example using `build` and `twine`:

~~~bash
python -m pip install build twine
python -m build
~~~

Artifacts are usually placed in `dist/`. Verify name/version, metadata, wheel tags, and checksums before publishing.

Illustrative `.pypirc` configuration:

~~~ini
[distutils]
index-servers =
    nexus

[nexus]
repository = https://nexus.example.com/repository/pypi-internal/
username = __token__
password = PUBLISH_TOKEN_FROM_SECRET
~~~

Credentials are placeholders and must be supplied securely. Do not commit files containing real tokens; limit publish permissions to the `pypi-internal` hosted repository.

Publish:

~~~bash
python -m twine upload --repository nexus dist/*
~~~

The PyPI hosted upload URL may differ from the `/simple` URL used by pip to install packages. Obtain the exact **upload URL** from your actual Nexus version configuration/documentation; do not assume the Simple API endpoint works for Twine uploads.

## 9. Installing from a Wheelhouse and Offline Environments

To reduce network dependency in a job or isolated deployment environment, create a wheelhouse from locked requirements:

~~~bash
python -m pip download --index-url https://nexus.example.com/repository/pypi-all/simple -r requirements.txt -d wheelhouse/
~~~

After verifying the wheelhouse and transferring it through a trusted artifact channel, you can install offline:

~~~bash
python -m pip install --no-index --find-links=wheelhouse/ -r requirements.txt
~~~

The wheelhouse must match the Python version, OS, architecture, and ABI of the target environment. Source distributions may require a compiler/system dependencies at build time; not every package has a compatible wheel. Record checksums for wheelhouse files and control who is authorized to create/update them.

## 10. Testing from a Clean Environment

The goal is to prove a fresh runner can install dependencies via Nexus without relying on pip caches or packages already installed on a developer machine.

### 10.1. Preparing and Verifying Configuration

~~~bash
python --version
python -m pip --version
python -m pip config debug
python -m pip index versions requests --index-url https://nexus.example.com/repository/pypi-all/simple
~~~

`pip index versions` may depend on the pip version; if the command is unsupported, use `pip install --dry-run` on supported pip versions or perform an install in a temporary virtual environment.

### 10.2. Creating a Fresh venv and pip Cache

~~~bash
python -m venv .venv-clean
source .venv-clean/bin/activate
export PIP_CACHE_DIR="$(mktemp -d)"
python -m pip install --no-cache-dir --index-url https://nexus.example.com/repository/pypi-all/simple -r requirements.txt
python -m pip check
python -m pip freeze
~~~

On Windows PowerShell, activate `.venv-clean\Scripts\Activate.ps1`; create a dedicated temporary cache directory or use `--no-cache-dir`. `pip check` verifies that installed dependencies have compatible requirement metadata; `pip freeze` records actual installed state but does not replace a reviewed lockfile.

Inspect Nexus/proxy logs and request URLs to confirm traffic goes through `pypi-all`. If the runner cannot reach the Internet directly, network policies can help prove index requests transit through Nexus. Verify that credentials are not exposed.

### 10.3. Verifying Selected Packages

Cross-check:
- Versions pinned in requirements/lockfile.
- Downloaded distribution (wheel or sdist) and compatibility tags with the environment.
- Hashes/integrity against the lockfile when hash-checking is enabled.
- URL/index and logs reflecting the expected Nexus repository.
- `pip check` results and application tests.

A clean build success only proves that the dependencies of that build can be resolved under the test conditions. It does not automatically prove every package in the organization is mirrored, or that every platform/Python version has a compatible wheel.

## 11. Diagnosing Common Errors

| Symptom | Possible Cause | Investigation Steps |
| --- | --- | --- |
| `401 Unauthorized` | Missing/wrong credentials, expired token, or wrong auth URL | Check read permissions, `.netrc`/keyring/config, and endpoint |
| `403 Forbidden` | User authenticated but lacks privilege | Check read role/privilege on group or proxy |
| `404 Not Found` | Wrong `/simple/` URL, package/version absent, or group missing member | Verify endpoint, package name, hosted/proxy/group |
| `No matching distribution found` | No matching version, Python/platform marker mismatch, wrong index, or filtered package | Inspect pip `-v`, Python version, wheel tags, and index |
| `CERTIFICATE_VERIFY_FAILED` | CA not trusted or hostname/chain mismatch | Check CA bundle and certificate from the runner |
| `Read timed out` | Slow Nexus/upstream, proxy/network timeout | Check logs, latency, upstream health, and bounded retries |
| Internal package downloaded from public source | `extra-index-url`, scope/source config, or package name collision | Audit index config, namespace, and distribution source |
| Works for developer, fails in CI | Different pip/Python, config, secret, CA, or cache | Compare `pip config debug`, versions, and runners |
| Newly published package not visible | Proxy metadata/negative cache, group/member, or index not updated | Verify hosted, group, cache, and publish timestamp |
| `HashMismatch` | Content does not match locked hash, modified source, or corrupt artifact | Stop build, verify source and hash; do not bypass check |
| Incompatible wheel | Python ABI, OS, or architecture unsupported | Check wheel tags, pick another wheel, or build controlledly |
| Source distribution install fails | Missing compiler/build dependency or build backend | Inspect build logs, system packages, and pyproject metadata |

### 11.1. Investigation Order

1. Record Python/pip version, command, package/version, endpoint, and timestamp.
2. Check `pip config debug` and environment variables; confirm the effective index is Nexus.
3. Verify DNS, HTTPS/TLS, and credentials; distinguish 401 from 403.
4. Confirm the package exists in hosted or proxy; the group has the right members and is online.
5. Check package name, PyPI name normalization, version, Python markers, and wheel tags.
6. Check lockfile/hashes and download logs; do not remove hash checks just to make the build pass temporarily.
7. Test in a fresh venv and pip cache; correlate with Nexus access logs.

Do not fix TLS errors by broadly setting `trusted-host` in production, do not grant admin permissions to fix 403, and do not add public PyPI as an extra index without assessing dependency confusion.

## 12. Integrating pip with CI/CD

A standard pipeline may include:

~~~mermaid
flowchart TD
    A["Git commit"] --> B["CI runner + pinned Python"]
    B --> C["Create venv and read-only pip config"]
    C --> D["Install dependencies via Nexus group"]
    D --> E["Test, lint, build wheel"]
    E --> F["Verify version and metadata"]
    F --> G["Dedicated publisher credential"]
    G --> H["Twine upload to PyPI hosted"]
    H --> I["Verify package via group"]
    I --> J["Store hash, build ID, and provenance"]
~~~

Build jobs only need a read token; the publish stage uses a separate credential and runs only after quality gates pass. Never pass publisher tokens to jobs running code from untrusted pull requests.

### Suggested Pipeline Checks

| Step | Pass Condition | If Failed |
| --- | --- | --- |
| Python toolchain | Python/pip version meets standard | Stop before installing |
| pip config | Index URL points to Nexus group | Stop, check config source |
| Dependency install | Requirements/lockfile resolves cleanly | Record package/version and error |
| Integrity | Hashes/constraints valid when required by policy | Stop; investigate artifact |
| Tests/build | Tests and wheel build succeed | Do not publish |
| Publish | Hosted endpoint, new version, valid publisher token | Stop and check collision/permissions |
| Post-publish | Package readable via group, hash matches | Do not promote/release |

## 13. Hands-on Lab: Migrating a Python Project to Nexus

**Scenario:** The `analytics-worker` project currently downloads dependencies directly from PyPI. The organization has Nexus PyPI hosted `pypi-internal`, proxy `pypi-proxy`, and group `pypi-all`. CI needs to install dependencies via Nexus and publish an internal wheel.

### Task A — Configure Consumer

1. Obtain the Simple API URL of `pypi-all` from the Nexus UI.
2. Create a new virtual environment and configure pip to use the Nexus `index-url`.
3. Confirm there is no public `extra-index-url` outside policy.
4. Use a read-only credential from the secret manager if the group requires authentication.
5. Install requirements and record packages/versions/sources.

### Task B — Publish Lab Package

1. Build wheel and sdist from a chosen commit.
2. Verify package name/version metadata and hashes.
3. Configure Twine with the upload endpoint of `pypi-internal` (do not use the Simple API URL if Nexus provides a separate upload URL).
4. Publish a new lab version using the publisher service account.
5. Reinstall the package via `pypi-all` from a clean venv/cache and compare hashes.

### Task C — Controlled Failure Testing

- Use an invalid URL missing `/simple/` to observe endpoint errors.
- Attempt to publish to hosted using a read-only account to distinguish authentication from authorization.
- Temporarily remove the internal CA from the lab runner to observe TLS failures, then restore trust properly.
- Select a nonexistent lab package version, attempt resolution before publishing, then publish; measure cache/negative cache effects if any.
- Test a wheel incompatible with Python/architecture to inspect pip's error message.

Do not perform failure tests using production packages, real user tokens, or by disabling TLS verification.

### Acceptance Report

| Field | Data to Record |
| --- | --- |
| Nexus version/edition | Actual version |
| Repository | Hosted/proxy/group and names |
| Index URL | Simple API endpoint |
| Upload URL | Hosted Twine endpoint |
| Python/pip | Toolchain versions |
| Auth | Read/publish identities and privileges (do not record tokens) |
| TLS | Hostname, CA bundle, and verify result |
| Lock | Requirements/constraints/hashes or lock tool |
| Tests | Clean install, pip check, wheel build, publish/readback |
| Evidence | Package/version, checksum, CI run, redacted logs |

### Self-Assessment Questions

1. Why does pip require the `/simple/` URL of a PyPI repository?
2. Which steps do hosted, proxy, and group serve?
3. How does `index-url` differ from `extra-index-url`, and why does an extra index carry dependency confusion risks?
4. Why should internal packages not be published to a group?
5. How should privileges differ between a read token and a publisher token?
6. Why might the package install URL and Twine upload URL differ?
7. Why does a successful package install on a developer machine not prove clean CI will succeed?
8. What does `--require-hashes` control and what does it not prove?
9. Why should `--trusted-host` not be the default solution for CA errors?
10. If pip reports `No matching distribution found`, what factors should be checked besides the package missing?
11. How do you prove a newly published package is readable back through the group?
12. What data should be stored alongside artifacts for traceability and rollback?

## 14. Key Takeaways

- Configure `pip` to use a **Nexus PyPI group** as the primary index for consumers to download packages; publish internal packages to **PyPI hosted** via Twine using the upload URL provided by Nexus.
- `index-url` sets the primary index; `extra-index-url` adds another source and can create dependency confusion risks on name collisions; use it only with an explicit policy.
- Authentication, repository privileges, and TLS are three distinct layers. Separate read/publish credentials, store secrets safely, and keep certificate verification enabled.
- Pin versions, manage transitive dependencies, and use hashes to improve reproducibility; hashes verify content against trusted locks and do not replace provenance or source evaluation.
- Test from a fresh virtual environment, pip cache, and runner; observe the actual index URL, group members, package metadata, wheel compatibility, and Nexus logs.
- Retain lockfiles, hashes, build IDs, and publish/readback evidence so CI/CD can reproduce, audit, and roll back artifacts.
