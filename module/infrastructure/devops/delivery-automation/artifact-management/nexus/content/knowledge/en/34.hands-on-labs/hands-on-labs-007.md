# Adding Another Ecosystem Such as npm or PyPI to the Same System

This hands-on lab extends an existing Sonatype Nexus Repository server serving project artifacts by adding the Python Package Index (PyPI) ecosystem. After this lab, the same Nexus instance will store internal Python packages, proxy public packages from PyPI, and provide a group URL for developer workstations or pipelines to install dependencies. This setup lets teams operate multiple ecosystems on a single artifact management platform while keeping publishing and consumption endpoints separate.

The examples use Nexus Repository 3 and illustrative repository names. Menu labels, edition capabilities, and some configuration fields may vary depending on your deployed version; verify the actual options in the UI before applying changes to shared environments.

## 1. Objectives and Prerequisites

We will create three PyPI repositories:

| Repository | Type | Role |
|---|---|---|
| `pypi-hosted` | hosted | Stores the organization's private packages and accepts publish commands |
| `pypi-proxy` | proxy | Fetches packages from upstream `https://pypi.org/` and caches them in Nexus |
| `pypi-group` | group | Provides a single endpoint for pip to search both hosted and proxy |

Resulting usage flow:

- Developers and pipelines install packages from `pypi-group`.
- Internal packages are published to `pypi-hosted`.
- Public packages are fetched from `pypi-proxy` via the group.
- Nexus caches proxied packages according to the active cache policy.

Before starting, you need administrative privileges to create repositories and roles, a publishing account with upload permission to the hosted repository, Python with pip on a test machine, and network connectivity from the Nexus server to `pypi.org`. If the instance uses internal TLS certificates, the machines running pip and Twine must trust the corresponding CA. Perform this lab in a sandbox or test repository before changing shared configurations.

## 2. Create the PyPI Hosted Repository

In the Nexus UI, open repository management—typically under **Administration → Repository → Repositories**—and choose to create a **pypi (hosted)** repository.

Name the repository `pypi-hosted`. Select a blob store according to your organization's storage policy. For published Python packages, preserve version immutability: if the UI provides a deployment policy field, select the policy that prevents redeploys so a published version cannot be silently replaced. When a package needs fixes, increment the version and publish a new release.

Save the configuration and verify that the repository appears online. Record the hosted URL displayed by Nexus; with the example name in this lab, the endpoint typically looks like:

```text
https://nexus.example.com/repository/pypi-hosted/
```

Replace `nexus.example.com` with your actual hostname. Do not publish to a group or proxy endpoint: the hosted repository is the target for new packages.

## 3. Create the PyPI Proxy Repository

Create a **pypi (proxy)** repository named `pypi-proxy`. Configure remote storage to point to the official upstream:

```text
https://pypi.org/
```

Select a blob store and cache policy suited to your storage capacity, dependency update frequency, and operational needs. You may keep the default cache settings during the lab and tune them later based on real observations. Save the repository and confirm its status is online.

The proxy endpoint in Nexus typically looks like:

```text
https://nexus.example.com/repository/pypi-proxy/
```

The Nexus host must be able to reach upstream through existing DNS, network proxies, and firewalls. If the repository cannot fetch packages, verify connectivity from the Nexus server itself to `pypi.org`, check repository logs, and check remote status before altering client pip settings.

## 4. Create the PyPI Group Repository

Create a **pypi (group)** repository named `pypi-group`. Add both members in this order:

1. `pypi-hosted`
2. `pypi-proxy`

Place hosted before proxy so internal packages take precedence if a package name collides with a public package. Member order can affect resolution when multiple repositories provide the same package name, so keep the ordering consistent with organizational policy.

Save the group and confirm it is online. The group endpoint typically looks like:

```text
https://nexus.example.com/repository/pypi-group/
```

For pip, the Simple API index sits under the `simple/` path:

```text
https://nexus.example.com/repository/pypi-group/simple/
```

This is the URL for installing and looking up packages. The upload endpoint remains `pypi-hosted`.

## 5. Grant Task-Appropriate Permissions

Create or review roles for consumers and publishers. The principle is to separate read access on the group from upload access on the hosted repository:

| Account group | Required permissions | Permissions to omit unless required by role |
|---|---|---|
| Developer/consumer | Browse and read `pypi-group` | Upload, modify, or delete packages |
| Package-publishing CI | Necessary permissions to read the group and add packages to `pypi-hosted` | Repository administration, user/role management |
| Repository administrator | Administrative permissions within operational scope | Broad privileges outside assigned scope |

In Security, create privileges bound to the PyPI format and corresponding repositories, then add them to roles. Pick privileges from your own instance's list to avoid mistyping format or repository names. Assign roles to dedicated users or service accounts. Never use a shared administrator account for pipelines.

Verify each user's effective permissions, including contained roles and anonymous access. Because permissions are additive, a consumer role cannot revoke upload permissions a user receives from another role. If the group is publicly readable, verify anonymous access only reads within the intended scope. If the group requires authentication, prepare a credential helper or secure secret storage mechanism for pip.

## 6. Test Group Access with pip

On a developer or lab workstation, run:

```bash
python -m pip --version
python -m pip install --index-url https://nexus.example.com/repository/pypi-group/simple/ packaging
```

This command installs the `packaging` package via the group. Replace the hostname with your actual Nexus address. If the environment requires authentication, configure credentials using a credential helper or your OS/pipeline secret management mechanism. Do not embed passwords or tokens directly in URLs, committed config files, or command history.

To isolate and test the proxy path, download a public package into a test directory:

```bash
python -m pip download --no-deps \
  --index-url https://nexus.example.com/repository/pypi-group/simple/ \
  packaging --dest ./proxy-check
```

After the first download, open the component list or cache status of `pypi-proxy` in Nexus to confirm the request traversed the group and upstream content was proxied. If the package already existed in hosted, choose another public package that has not yet been cached to observe proxy behavior clearly.

Use a single `--index-url` pointing to the group as the unified package source. Avoid configuring public PyPI via `--extra-index-url` in the same environment as internal packages, as pip may select an identically named package from the external source and introduce a dependency confusion risk.

## 7. Create an Internal Package and Publish to Hosted

Create a test project directory with the structure:

```text
nexus-pypi-lab/
├── pyproject.toml
└── src/
    └── nexus_lab_demo/
        └── __init__.py
```

Contents of `pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=61"]
build-backend = "setuptools.build_meta"

[project]
name = "nexus-lab-demo-internal"
version = "0.1.0"
description = "Internal Python package used in the Nexus lab"
requires-python = ">=3.9"

[tool.setuptools.packages.find]
where = ["src"]
```

Contents of `src/nexus_lab_demo/__init__.py`:

```python
def hello():
    return "Hello from Nexus PyPI"
```

In a lab environment, choose a package name with a distinct organizational or project prefix to reduce the risk of colliding with public packages. For example, `nexus-lab-demo-internal` is illustrative only; replace it with your team's internal naming convention.

Install build and upload tools, then build the distributions:

```bash
python -m pip install --upgrade build twine
python -m build
python -m twine check dist/*
```

The build command creates wheel and source distribution files in `dist/`. `twine check` validates basic metadata before uploading.

Configure `TWINE_USERNAME` and `TWINE_PASSWORD` from a secret store or protected environment variables in your lab environment. Use a publishing account with only the required permissions on `pypi-hosted`, then run:

```bash
python -m twine upload \
  --repository-url https://nexus.example.com/repository/pypi-hosted/ \
  dist/*
```

Twine reads credentials from the `TWINE_USERNAME` and `TWINE_PASSWORD` environment variables when set. Never put secret values in `pyproject.toml`, source code repositories, or pipeline logs. If the upload is rejected, verify the active user and package-add permissions on the hosted repository; do not grant system-wide administrative rights to work around upload errors.

## 8. Reinstall the Internal Package via the Group

After publishing succeeds, install the package from the group endpoint:

```bash
python -m pip install \
  --index-url https://nexus.example.com/repository/pypi-group/simple/ \
  nexus-lab-demo-internal==0.1.0
```

Verify the installed package:

```bash
python -c "from nexus_lab_demo import hello; print(hello())"
```

Expected output:

```text
Hello from Nexus PyPI
```

This test confirms the package was published to hosted and can be distributed via the group. It also confirms clients use a single group URL to access both internal and public packages.

## 9. Integrate into a CI/CD Pipeline

In a pipeline, use build, validation, and publish steps similar to the development environment:

```bash
python -m pip install --upgrade build twine
python -m build
python -m twine check dist/*
python -m twine upload --non-interactive \
  --repository-url "$NEXUS_PYPI_HOSTED_URL" \
  dist/*
```

Set `NEXUS_PYPI_HOSTED_URL` to the hosted repository URL and provide `TWINE_USERNAME` and `TWINE_PASSWORD` via protected/masked CI secret variables. Only release jobs running from authorized branches or tags should receive upload secrets. Test and dependency-installation jobs should use the group URL with a read-only account.

You can set the pip index in a job-scoped configuration or pass `--index-url` directly on the command line. Avoid modifying global configuration on shared runners if other projects could be affected. Pipelines should record the package version, verification results, and target repository to preserve release traceability.

## 10. Permission Testing and Acceptance

Run tests using separate accounts:

| Account | Operation | Expected result |
|---|---|---|
| Consumer | Install a public package via `pypi-group` | Succeeds |
| Consumer | Install the published internal package via `pypi-group` | Succeeds |
| Consumer | Upload a package to `pypi-hosted` | Denied |
| Publisher | Upload a new version to `pypi-hosted` | Succeeds |
| Publisher | Modify repository settings or manage users/roles | Denied |
| Anonymous | Access group when policy requires authentication | Denied |
| Anonymous | Access public group under permitted policy | Reads only intended content |

When testing uploads, use a new version for each run if the hosted repository enforces a no-redeploy policy. Do not enable redeploy just to make a repeated upload succeed. If testing the duplicate-version case, record the rejection as the expected outcome of the immutability policy.

The lab meets requirements when:

- All three repositories (`pypi-hosted`, `pypi-proxy`, and `pypi-group`) are online.
- The group contains both hosted and proxy, ordered according to policy.
- pip downloads public packages through the group.
- Twine uploads the internal package to hosted using the publisher account.
- pip installs the internal package through the group.
- Consumers cannot upload; publishers cannot alter administrative configurations unless explicitly authorized.
- Publishing secrets do not appear in source code, committed config files, or pipeline logs.

## 11. Common Troubleshooting

| Symptom | Causes to check | Resolution |
|---|---|---|
| pip returns 404 or package not found | Wrong hostname, repository name, or missing `/simple/` suffix | Check group URL and Simple API endpoint |
| pip cannot fetch public packages | Proxy offline, Nexus cannot reach PyPI, or cache/upstream error | Check remote storage, DNS, network proxy, firewall, and Nexus logs |
| pip installs public packages but misses internal package | Hosted not in group, wrong member order, or upload failed | Check group member list and components in hosted |
| Twine returns 401/403 | Wrong credentials, user lacks upload rights, or wrong endpoint | Verify user, roles, and hosted URL |
| Upload reports version already exists | Hosted blocks redeploy | Increment package version and re-upload |
| Client reports TLS error | Nexus CA not trusted or certificate hostname mismatch | Install CA into trust store and use a hostname covered by the certificate |
| Upload succeeds but pip fails to install | Installing from wrong group, invalid metadata, or invalid distribution structure | Check `twine check`, files in hosted, and Simple API URL |

When modifying roles or repositories, re-authenticate with the test accounts and rerun both positive and negative test cases. Correlate Nexus logs with timestamps and requesting users to pinpoint the exact permission or endpoint causing the error.

## 12. Extending the Same Model to npm

If your team wants to add npm instead of PyPI—or after completing this lab—keep the exact three-repository model and swap the format and endpoints:

| Component | PyPI in this lab | npm |
|---|---|---|
| Hosted | `pypi-hosted` | `npm-hosted` |
| Proxy | `pypi-proxy`, upstream `https://pypi.org/` | `npm-proxy`, upstream `https://registry.npmjs.org` |
| Group | `pypi-group` | `npm-group` |
| Install dependencies | pip using `/repository/pypi-group/simple/` | npm using `/repository/npm-group/` |
| Publish | Twine to `/repository/pypi-hosted/` | npm publish to `/repository/npm-hosted/` |

For npm, configure the client registry to point to the group for installing dependencies and use hosted as the publish destination. Configure authentication according to the npm mechanism enabled on your instance, such as the npm Bearer Token Realm if using tokens. Verify group read access and hosted publish access separately with independent accounts, just like the PyPI test cases above.

As you add more ecosystems, continue maintaining one clear group endpoint for consumption, one or more hosted repositories for publishing, and distinct roles per responsibility. This lets Nexus serve Maven, PyPI, npm, and Docker within a single system while preserving control over dependency sources, publishing rights, and artifact traceability.
