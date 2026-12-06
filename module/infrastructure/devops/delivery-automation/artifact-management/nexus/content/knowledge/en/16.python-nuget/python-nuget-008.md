# Verifying Python and .NET Dependency Downloads from a Clean Environment

## 1. Objectives and Verification Standards

Sonatype Nexus Repository can serve as a centralized dependency distribution point across ecosystems. For Python, Nexus typically provides PyPI hosted/proxy/group repositories; for .NET, Nexus can provide NuGet hosted/proxy/group repositories. Developers and CI configure pip or NuGet clients to fetch packages through organization-approved endpoints.

A successful restore test on a developer's machine is not enough to prove Nexus is serving dependencies. That machine may already have packages cached, use a different registry configuration, or restore directly from public sources. To verify the actual flow, you must create a **controlled clean environment** and collect evidence of the download source.

This lesson guides you through:
1. Distinguishing a clean environment, local caches, and Nexus-side caches.
2. Preparing appropriate PyPI and NuGet repositories in Nexus.
3. Explicitly configuring pip and NuGet sources/feeds.
4. Running restores in a fresh venv/container or package cache.
5. Verifying versions, source URLs, checksums/integrity, and dependency graphs.
6. Diagnosing authentication, TLS, 404, source mapping, and cache issues.
7. Integrating verification tests into CI to detect Nexus bypass early.

**Scope:** Examples use pip/Python and NuGet/.NET SDK with Nexus Repository 3. Repository names, endpoints, tool versions, and syntax may vary by configuration/version. `nexus.example.org` URLs and sample packages are illustrative; use endpoints provided by your Nexus administrator.

## 2. What Does "Clean Environment" Mean?

A clean environment is a test environment carrying no prior dependency state that could mask results. You can use a fresh container, fresh VM, ephemeral runner, or a temporary package cache directory. A new Python venv isolates installed packages; a new NuGet global packages directory verifies .NET restores from scratch.

However, **a clean client environment does not mean the entire system has never cached anything**. The Nexus proxy may already cache packages from upstream; DNS, HTTP proxies, CDNs, and upstreams also maintain their own state.

| Goal | What to Isolate or Observe |
| --- | --- |
| Verify client installs packages from scratch | Fresh venv and separate pip cache or disable pip cache |
| Verify .NET actually downloads packages | Separate NuGet global packages directory and handled HTTP cache |
| Verify client uses Nexus | Explicit index/source URL and restore logs |
| Verify Nexus proxy reaches upstream | Nexus proxy logs/cache state and outbound request evidence |
| Verify exact bytes | Version, archive, hash/integrity, and lockfile |
| Verify CI reproducibility | Fresh runner, pinned toolchain, and dependency lock/pinning |

### 2.1. Three Cache Layers

```mermaid
flowchart TD
    C["pip / NuGet client"] --> LC["Client cache\npip cache / NuGet global packages"]
    C --> N["Nexus group endpoint"]
    N --> H["Hosted repository"]
    N --> P["Proxy repository"]
    P --> NC["Nexus metadata/content cache"]
    P --> U["Upstream registry/feed"]
    U --> UC["Upstream/CDN cache"]
```

- **Client cache:** pip cache, NuGet global packages, NuGet HTTP cache, and installed packages.
- **Nexus cache:** metadata, proxy assets already fetched from upstream, and product-specific negative cache state.
- **Upstream cache:** vendor registry/CDN/mirror.

Packages already in the Nexus proxy cache can still be served via Nexus during a clean-client test. That proves the client retrieves through the Nexus endpoint, but **does not prove the test generated a new request to upstream**.

### 2.2. Defining a Successful Result

A verification test should establish: which Python/pip or .NET SDK/NuGet version the client used; what the effective feed URL was; which packages/versions were resolved; whether logs show requests to Nexus; whether any unexpected sources appeared; whether archives/hashes match approved lockfiles or baselines; and which caches were isolated.

Never conclude "Nexus was used" solely from a build/restore success message.

## 3. Preparing Repositories in Nexus

### 3.1. PyPI

| Repository | Type | Purpose |
| --- | --- | --- |
| pypi-hosted | PyPI hosted | Internal Python packages published by CI |
| pypi-proxy | PyPI proxy | Caches packages from upstream PyPI or approved indexes |
| pypi-all | PyPI group | Unified read endpoint for developers/CI |

Exact names and capabilities depend on Nexus version/edition. Check available PyPI repository formats in your deployment; do not confuse the UI URL with the Simple Index URL pip requires.

Example group URL:

```text
https://nexus.example.org/repository/pypi-all/simple/
```

pip uses the Simple Repository API. The `/simple` endpoint is typically the required index path; copy the exact URL from your instance's configuration/documentation.

### 3.2. NuGet

| Repository | Type | Purpose |
| --- | --- | --- |
| nuget-hosted | NuGet hosted | Internal .NET packages |
| nuget.org-proxy | NuGet proxy | Caches packages from nuget.org |
| nuget-all | NuGet group | Unified restore endpoint |

Example NuGet v3 service index:

```text
https://nexus.example.org/repository/nuget-all/v3/index.json
```

This is an illustrative URL; endpoints may vary by repository/connector. Clients need the appropriate service index, not the UI package browse page.

### 3.3. Separating Read and Publish Endpoints

Groups are normally read endpoints. CI publishing Python or NuGet packages must use hosted endpoints, a service account with write permissions, and dedicated policies.

- `pip install` / NuGet restore: use the group or approved read sources.
- Python package publish: use PyPI hosted and the appropriate upload mechanism.
- NuGet push: use the NuGet hosted endpoint.
- Never grant publish permissions on proxies/groups solely to fix restore errors.
- Restore accounts need read only; publish accounts hold add/push rights on the specific repository.

## 4. Recording the Toolchain and Configuration

### Python

```bash
python --version
python -m pip --version
python -m pip config debug
```

`pip config debug` shows detected configuration files and where settings originate. Output may include internal URLs or credentials; redact before storing CI artifacts or sharing.

### .NET

```bash
dotnet --info
dotnet --list-sdks
dotnet nuget list source
```

Record the .NET SDK, runtime, NuGet sources, and OS/architecture. If using `global.json`, confirm the intended SDK is selected. NuGet can inherit configuration across scopes; restores are influenced by repository, user profile, machine settings, or CLI parameters.

Sample test record:

```text
Test ID:
Runner/container image:
OS + architecture:
Python / pip version:
.NET SDK / NuGet version:
Nexus version:
PyPI group URL:
NuGet service index:
Package names and pinned versions:
Client cache paths:
NuGet.Config / pip config source:
Start/end time:
Result and log reference:
```

Never record tokens, passwords, private keys, or raw `Authorization` headers.

## 5. Verifying Python/pip from a Fresh venv

### 5.1. Creating a Virtual Environment

In a clean checkout or test directory:

```bash
python -m venv .venv-nexus-test
```

Activate on Linux/macOS:

```bash
. .venv-nexus-test/bin/activate
```

On Windows PowerShell:

```powershell
.\.venv-nexus-test\Scripts\Activate.ps1
```

Use the interpreter inside the venv:

```bash
python -m pip --version
python -m pip list
```

A fresh environment may still contain `pip`/`setuptools`/`wheel` depending on how the venv was created. `pip list` confirms the initial state.

### 5.2. Using the Nexus Index Explicitly

Inspect Simple API:

```bash
python -m pip index versions requests \
  --index-url https://nexus.example.org/repository/pypi-all/simple/
```

If your pip version does not support `pip index` or the option as shown, use install/download commands and inspect logs.

Install a package via Nexus:

```bash
python -m pip install \
  --index-url https://nexus.example.org/repository/pypi-all/simple/ \
  --no-cache-dir \
  requests==2.32.3
```

The version is an example pin; select approved packages/versions. `--no-cache-dir` bypasses pip's local cache for this run, **it does not clear or bypass the Nexus proxy cache**.

In CI, URLs requiring authentication must use an approved credential mechanism. Avoid embedding usernames/passwords in command-line URLs.

### 5.3. Verifying Internal Packages

Private packages, such as `acme-payment-sdk==1.4.2`, should be tested via the Nexus group or hosted per design. Confirm the package does not accidentally resolve from public PyPI if the internal namespace is absent.

Internal packages require organization-owned namespaces, pinned versions, controlled hosted sources, hashes in requirements/lockfiles when required by policy, clean-venv install tests, and logs showing download URLs through Nexus.

Do not use `--extra-index-url` as a shortcut to add a private index without risk analysis. pip's resolver can select candidates from multiple indexes; a public package sharing the private package's name can lead to dependency confusion. Prefer a single controlled aggregated index or explicit namespace mapping.

### 5.4. Hashes and Controlled Installation

Example requirements:

```text
requests==2.32.3 \
    --hash=sha256:REPLACE_WITH_APPROVED_HASH
```

The placeholder is not a real hash. Replace it with a SHA-256 verified from a trusted source or approved lockfile. With different wheels/sdists or multiple platforms, requirements must list hashes for each valid artifact.

```bash
python -m pip install \
  --index-url https://nexus.example.org/repository/pypi-all/simple/ \
  --no-cache-dir \
  --require-hashes \
  -r requirements.txt
```

`--require-hashes` requires relevant dependencies to be pinned/hashed per pip rules; requirements files must include transitive dependencies. Never compute a hash from an unverified file of unknown origin and treat it as a trusted baseline.

Post-install checks:

```bash
python -m pip list
python -m pip check
python -m pip freeze
```

`pip check` detects certain dependency conflicts; `pip freeze` records actual installed versions. Neither proves the download source on its own.

## 6. Observing pip's Actual Download Source

### 6.1. Verbose Logging

```bash
python -m pip install -vvv \
  --index-url https://nexus.example.org/repository/pypi-all/simple/ \
  --no-cache-dir \
  requests==2.32.3
```

Verbose logs generally display index URLs, candidates, and download operations. Verify URLs start with the expected Nexus host, no unintended indexes appear, the selected version is right, and no TLS/auth failures caused fallback.

pip may request simple pages, metadata, redirects, and wheels/sdists. If Nexus returns artifact links pointing to a different hostname, verify that hostname belongs to the approved architecture and represents expected reverse proxy/object storage behavior.

### 6.2. pip Cache and Nexus Proxy Cache

```bash
python -m pip cache dir
python -m pip cache info
```

`--no-cache-dir` skips pip's client cache. Even so, the Nexus proxy can still serve from its server-side cache. To verify Nexus fetches from upstream on first request, observe Nexus proxy logs/cache state or test an uncached package/version in a controlled manner. Never wipe a production proxy cache merely to run a cold test.

### 6.3. Verifying Index Configuration

```bash
python -m pip config list
python -m pip config debug
```

Besides config files, environment variables such as `PIP_INDEX_URL`, `PIP_EXTRA_INDEX_URL`, `PIP_CONFIG_FILE`, and CLI flags can take effect. Determine effective values and redact credentials.

## 7. Verifying .NET/NuGet from a Fresh Package Cache

### 7.1. Creating an Isolated Package Directory

NuGet stores extracted packages in a global packages folder. Use a dedicated directory:

```powershell
$env:NUGET_PACKAGES = Join-Path $PWD ".nuget-packages-nexus-test"
dotnet nuget locals all --list
```

`NUGET_PACKAGES` sets the global packages directory for the process and child processes. NuGet also maintains an HTTP cache; `locals all --list` displays cache paths. Do not clear shared global caches on a machine or other runners.

Create a test `NuGet.Config`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="nexus" value="https://nexus.example.org/repository/nuget-all/v3/index.json" />
  </packageSources>
</configuration>
```

`<clear />` drops inherited sources within `packageSources` for the test config. `NuGet.Config` files can hold credentials; never commit secrets. In CI, generate temporary files from templates and proper secret mechanisms.

### 7.2. Restoring with the Specified Source

In a project with `PackageReference` or a solution:

```bash
dotnet restore ./MySolution.sln \
  --configfile ./NuGet.Nexus.Config \
  --no-cache \
  --verbosity normal
```

The config path must point to the test file containing the Nexus source. `--configfile` instructs restore to use the specified `NuGet.Config`; include all needed sources/settings in it. `--no-cache` directs NuGet to bypass the HTTP cache per command/client semantics, while the global packages folder must still be isolated via `NUGET_PACKAGES`.

Verify options against the active SDK. In PowerShell, keep commands on one line or use PowerShell line continuation rather than Bash line-continuation backslashes.

### 7.3. Observing Sources and Dependency Graph

```bash
dotnet nuget list source
dotnet list ./MySolution.sln package --include-transitive
```

`list package` shows direct/transitive versions where supported by the SDK; it does not prove download origin. Use restore logs to inspect which service index/resources NuGet accessed and whether the host matches Nexus.

If restore generates no requests to Nexus, check whether the project already restored from existing assets/caches, whether targets skip package restore, and whether settings ignoring source failures are active.

## 8. NuGet.Config and Package Source Mapping

### 8.1. Multi-Level Configuration

NuGet can read `NuGet.Config` from solution/project directories, user profiles, and machine-level configs. Values merge according to NuGet rules; `<clear />` in the relevant section removes inherited values for testing.

Inspect repository files, runner user-level configs, machine-level configs, `--configfile` flags, environment variables, and credential providers. CI user profiles often differ from developer machines; check restore commands and logs instead of inferring effective sources solely from a repo file.

### 8.2. Package Source Mapping

NuGet Package Source Mapping specifies which package IDs/patterns resolve from which sources on supported client versions. This is crucial when using private feeds alongside `nuget.org` to stop internal packages from being fetched from public sources.

Illustrative example:

```xml
<configuration>
  <packageSources>
    <clear />
    <add key="nexus" value="https://nexus.example.org/repository/nuget-all/v3/index.json" />
    <add key="nuget.org" value="https://api.nuget.org/v3/index.json" />
  </packageSources>
  <packageSourceMapping>
    <packageSource key="nexus">
      <package pattern="Acme.*" />
      <package pattern="Contoso.Internal.*" />
    </packageSource>
    <packageSource key="nuget.org">
      <package pattern="Microsoft.*" />
      <package pattern="Newtonsoft.Json" />
    </packageSource>
  </packageSourceMapping>
</configuration>
```

This is a discussion example, not a copy-paste template. Patterns must be designed to avoid unintended overlaps. If the Nexus group already proxies `nuget.org` and policy mandates a single source, declaring only the Nexus source can be simpler. If multiple sources are unavoidable:
- Internal package IDs resolve solely from the private Nexus source.
- Public packages map to explicit sources by pattern or via an approved proxy.
- Avoid ambiguous `*` patterns across multiple sources.
- Check similar IDs/patterns and transitive dependencies.
- Test both internal-present and internal-missing/public-collision cases in a sandbox feed.

Never add `nuget.org` directly alongside Nexus merely to work around missing packages without reviewing policy. Multiple sources can lead to wrong source selection.

## 9. Verifying Versions, Hashes, and Lock State

### 9.1. Python

Python projects can lock dependencies via pinned/hashed requirements or tool lockfiles chosen by the organization such as pip-tools, Poetry, or uv. Use the exact toolchain and lockfile from the official pipeline.

Example:

```text
urllib3==2.2.3 \
    --hash=sha256:REPLACE_WITH_APPROVED_HASH
```

Replace the placeholder hash with a verified value. Across multiple wheels/sdists/platforms, locks must contain hashes for all matching valid artifacts. Pinning versions without hashes locks the version without proving bytes.

After installing, inspect versions with `pip freeze`/`pip show`, wheel/sdist hashes when needed, URLs in verbose logs, dependency graph, and `pip check`.

### 9.2. .NET

`PackageReference` and `packages.lock.json` can pin the dependency graph. When a lock file is committed, locked-mode restore detects graph drift:

```bash
dotnet restore ./MySolution.sln --locked-mode \
  --configfile ./NuGet.Nexus.Config \
  --no-cache
```

Use `--locked-mode` only when the repository contains a proper lock file. It does not replace source verification. Record package versions, source feeds, and package content hashes from metadata/lockfiles where available.

NuGet global packages can contain `.nupkg`, `.nupkg.sha512`, `.nuspec`, and extracted contents. Never modify the cache manually to force a version; run a clean restore and compare hashes against a trusted baseline.

## 10. Authentication and TLS from a Clean Environment

Fresh runners generally lack the internal credentials and certificates present on developer laptops. This surfaces hidden dependencies on user profiles.

### 10.1. pip Credentials

If Nexus PyPI requires authentication, use a secret manager, masked CI variables, runtime pip config, or an approved credential helper. Never put usernames/passwords in requirements, commit URLs containing tokens, log unredacted configs, or bake credentials into image layers.

Verify the account has read access on the needed group/proxy. Read credentials must not carry publish/delete privileges.

### 10.2. NuGet Credentials

`NuGet.Config` can store credentials; encryption/credential provider support varies by OS and client. In CI, prefer feed-supported credential providers or runtime secret injection. Never commit plaintext passwords/tokens.

Source mapping controls package-to-source routing; authentication controls user access to feeds. The two mechanisms do not replace each other.

### 10.3. TLS Trust

If pip/NuGet reports a certificate verification or SSL error:
1. Verify the endpoint hostname matches the certificate SAN.
2. Check the CA chain in the runner/container trust store.
3. Check TLS inspection and internal proxy CAs.
4. Identify which trust store the runtime uses.
5. Distinguish client-to-Nexus TLS from Nexus-proxy-to-upstream TLS.

Never use `--trusted-host`, `curl -k`, or disable SSL verification as a permanent fix. Never downgrade TLS in production CI.

## 11. Running Tests in Ephemeral Containers/Runners

Fresh containers standardize OS and toolchains, yet base images and cached layers can still introduce artifacts. Pin base images by approved version/digest.

Example Python test Dockerfile:

```docker
FROM python:3.12-slim
WORKDIR /work
COPY requirements.txt .
RUN python -m venv /venv
ENV PATH="/venv/bin:$PATH"
RUN python -m pip install --no-cache-dir \
    --index-url https://nexus.example.org/repository/pypi-all/simple/ \
    -r requirements.txt
```

If build layers are cached, apply appropriate CI cache policies or build with `--no-cache` when verifying from scratch; note that this does not clear Nexus-side caches.

For .NET, use a pinned SDK container and set `NUGET_PACKAGES` to a fresh directory before restoring. Do not mount host global NuGet packages if the goal is a clean-client test.

### 11.1. Two Distinct Tests

- **Client-cold, Nexus-warm:** client cache is empty while Nexus proxy may already cache items. This is the standard test to verify runners pull through the internal endpoint.
- **Client-cold, Nexus-cold:** both client and proxy caches lack the test package/version. Run only in a sandbox; observe outbound requests. Selecting an uncached test package is far less disruptive than wiping production caches.

## 12. Logging and Proving Download Sources

| Evidence | Meaning | Limitations |
| --- | --- | --- |
| `pip -vvv` / NuGet diagnostic log | Which URL/source the client requested | Must be redacted; redirects can change hosts |
| `pip index` / NuGet service index config | Configured endpoints | Does not prove every package used that endpoint |
| Nexus request/access log | Nexus received client requests | Granularity depends on configuration |
| Nexus proxy log/metrics | May indicate outbound/upstream/cache hits | Not every edition exposes identical telemetry |
| Version/dependency graph | Which packages resolved | Does not prove source on its own |
| Hash/integrity/lock file | Bytes/graph match baseline | Baseline itself must be trustworthy |
| CI runner/image record | Test environment | Does not automatically prove clean cache |

Before archiving logs, redact tokens, Basic Auth, credential URLs, and private feed keys; keep timestamps/request IDs/hostnames; never dump the entire environment.

Example evidence-backed conclusion: "Fresh runner, isolated pip cache, config points solely to Nexus group; verbose log shows archives downloaded from Nexus host; versions and SHA-256 match the approved lock file." This is far clearer than "pip install succeeded."

## 13. Diagnosing Common Errors

| Symptom | Possible Cause | Inspection Steps |
| --- | --- | --- |
| pip works on laptop, 404 in CI | Laptop has cache or different index | Fresh venv/cache, `pip config debug`, `-vvv`, Nexus URL |
| pip calls public PyPI | `PIP_INDEX_URL`, config, or extra index override | Effective values, environment, config |
| pip 401/403 | Wrong credentials or read privilege | Secret injection, URL, Nexus roles |
| pip TLS error | CA chain/hostname/proxy TLS | Runner trust store, Nexus certificate |
| pip picks public package with same name | Multi-index/dependency confusion | Single controlled group index, hashes/pins, namespace |
| NuGet uses source outside Nexus | Multi-level `NuGet.Config` or CLI/project sources | `list source`, explicit config, restore logs |
| NuGet restore succeeds with no network requests | Global packages/HTTP cache or stale assets | Fresh `NUGET_PACKAGES`, `--no-cache`, clean checkout |
| NuGet source mapping failure | Unmatched pattern or overlap | Package ID, source key, and mapping |
| NuGet 401/403 | Feed credentials or URL | Credential provider, token, and read role |
| `NU1301`/service index error | Wrong v3 URL, DNS/TLS/auth/upstream | Service index, HTTP status, proxy logs |
| Internal package missing in group | Group missing hosted member or permissions | Membership, hosted path, read privileges |
| Version mismatch between dev/CI | Different SDK/config/lockfile | Pin SDK, commit lock, source config |
| Hash/integrity mismatch | Artifact differs from baseline or altered source | Halt build/promote, verify source and provenance |
| Slow restore / timeout | Proxy/upstream/network/large package | Nexus health, upstream timeouts, caches, runner |
| Accidentally published to group/proxy | Wrong write endpoint | Separate read URL and hosted publish URL |

Runbook:
1. Record toolchain, runner image, working directory, and restore command.
2. Verify effective pip index / NuGet sources; remove unintended external sources.
3. Create a fresh venv/package cache and restore with logging.
4. Identify resolved packages/versions and actual archive URLs.
5. Inspect Nexus group membership, hosted/proxy roles, auth, and TLS.
6. Compare versions/hashes against lockfiles or approved baselines.
7. If proxy caching is suspect, inspect logs/policies before refreshing.
8. Refresh/invalidate the specific repository with proper evidence and authorization.
9. Re-run from a clean client cache and confirm.
10. Save a redacted incident record.

## 14. Practice Scenarios

**Scenario A.** A developer installs `requests` successfully while offline, but a fresh container fails to install.

**Answer:** The developer likely had the package in a venv/cache or wheelhouse. Create a fresh venv, pass `--no-cache-dir`, and inspect the index and logs. If the Nexus group returns 404, inspect the proxy/upstream and permissions.

**Scenario B.** `pip` verbose logs show the index page came from Nexus, but the tarball downloaded from a different object storage hostname.

**Answer:** Inspect URL redirects/artifact links returned by Nexus. Confirm the hostname belongs to an approved architecture, TLS is valid, and logs corroborate the flow. Do not conclude a bypass solely from a different hostname.

**Scenario C.** NuGet restore succeeds on a laptop, while CI reports `NU1301`.

**Answer:** Compare SDKs, `NuGet.Config` hierarchy, service index, credential providers, CA trust, and runner DNS. Use a config with `clear`, a fresh `NUGET_PACKAGES`, and `--no-cache` to isolate the cause.

**Scenario D.** CI restores from Nexus, yet an internal package shares its name with a public package.

**Answer:** Check namespaces and multi-source settings. For pip, avoid multiple indexes without a clear source policy; for NuGet, use Package Source Mapping and a controlled group source. Verify the internal package and its hash.

**Scenario E.** NuGet diagnostic logs show zero package download requests, yet restore succeeds.

**Answer:** Packages may sit in global packages or HTTP caches, or stale assets may be reused. Use a clean checkout, dedicated `NUGET_PACKAGES`, and `--no-cache`.

**Scenario F.** Verbose logs contain sensitive information.

**Answer:** Never save raw output publicly. Redact tokens, credential URLs, `Authorization` headers, and private feed details; retain URLs/hosts/request IDs needed for diagnostics.

**Scenario G.** The team wants to clear the entire Nexus cache so all clients re-download.

**Answer:** Do not start with a broad wipe. Inspect upstream, clients, and Nexus caches; pick an uncached test package or invalidate only the specific repository/scope per procedure. Avoid disrupting active pipelines relying on the proxy.

## 15. Integrating Checks into CI and Acceptance

A periodic job running on an ephemeral runner can:
- Check out source at a specific commit.
- Initialize a fresh venv and NuGet global packages directory.
- Load pip/NuGet configs containing only approved Nexus endpoints.
- Run `pip install` and `dotnet restore` with appropriate logging.
- Record versions, dependency graphs, package hashes/integrity, and toolchain details.
- Verify no sources outside Nexus are contacted when required by policy.
- Emit a redacted report; never emit tokens/credentials.

Checklist:
- [ ] Runner/container and checkout identified; client caches isolated.
- [ ] Python/pip and .NET SDK/NuGet versions recorded.
- [ ] PyPI group URL uses the right Simple API endpoint.
- [ ] NuGet source uses the right service index.
- [ ] pip/NuGet configs have no unintended external sources.
- [ ] Credentials are injected securely with read-only access during tests.
- [ ] pip uses a fresh venv; NuGet restore uses a fresh package directory.
- [ ] Logs prove requests reach the expected Nexus host/endpoint.
- [ ] Client-cold is distinguished from Nexus-cold.
- [ ] Versions, dependency graphs, and hashes/integrity match approved baselines.
- [ ] Internal packages do not fall back to public sources outside policy.
- [ ] TLS is verified from the actual runner without bypassing certificates.
- [ ] Logs are redacted before saving or sharing.
- [ ] Process is repeatable on ephemeral runners with saved test records.

## 16. Conclusion

Verifying dependency downloads from a clean environment requires more than a single successful restore command. You must isolate **client caches**, explicitly specify **PyPI indexes or NuGet feeds**, observe request URLs, verify versions/hashes, and distinguish Nexus proxy caches from upstreams.

For Python, use a fresh venv, explicit pip index, `--no-cache-dir`, verbose logging, and hashed requirements/lockfiles where appropriate. For .NET, use controlled `NuGet.Config` sources, a fresh `NUGET_PACKAGES` directory, `dotnet restore --no-cache`, lock files, and Package Source Mapping when multiple feeds exist. Nexus hosted/proxy/group repositories require accurate roles, credentials, and least privilege. Ephemeral runners prove dependencies resolve through approved Nexus sources and remain reproducible in CI/CD.
