# Limiting Dependencies on Network, Time, and Runner State

In module **DEVSECOPS_PIPELINE_SECURITY**, a build can only be reliably verified and reproduced when the inputs affecting its outcome are clearly defined. Source code is one part of the inputs; dependencies, toolchains, data downloaded over the network, system time, locale, workspace paths, caches, leftover files, and runner configuration can all alter the artifact.

If a build silently downloads a newer dependency version, reads configuration from the runner's home directory, pulls real-time data from an API, or relies on files left behind by a prior job, two runs on the same commit can still produce different results. These hidden dependencies also open attack vectors: upstreams can be compromised, caches can be poisoned, metadata services can issue credentials, or shared runners can carry malicious state from previous jobs.

The objective of this lesson is to ensure builds have declared inputs, controlled networking, normalized time, and clean execution environments. When network access is required, the pipeline must fetch data through verified sources, record digests, and turn that data into fixed inputs. Subsequent builds should then run in a restricted or network-isolated environment where tools and workflows permit.

## Learning Objectives

After this lesson, learners can:

- Identify non-deterministic dependencies from the network, system clock, and runner state.
- Distinguish a controlled dependency-acquisition step from a build step using fixed inputs.
- Normalize timestamps, timezone, locale, paths, environment variables, and metadata affecting artifacts.
- Design clean, ephemeral runners that do not inherit untrusted workspaces, processes, credentials, or caches.
- Use caches in ways with verifiable origin that do not leak state across trust tiers.
- Establish appropriate network egress controls, proxies, mirrors, and offline modes.
- Test builds in clean environments and investigate discrepancies across runs.

## 1. Three Categories of Hidden Dependencies

Factors causing build variance fall into three broad categories. Some projects are affected by all three simultaneously.

| Category | Examples | Impact on Build and Security |
|---|---|---|
| Network | Package registries, Git submodules, binary download URLs, real-time APIs, DNS, redirects, proxies, and CDNs | Content can change between runs; runner can pull unapproved code or data; external sources can suffer outages or compromise. |
| Time | System clock, timezone, file timestamps, build date, certificate validity, signing time, and API data | Archives/binaries can differ in bytes; build logic can vary by time; tests can become flaky. |
| Runner state | Workspace, home directory, cache, background processes, Docker daemon, environment variables, pre-installed toolchains, temporary files, and credentials | Builds depend on prior runs; malicious data or secrets can persist and affect subsequent jobs. |

A build may yield consistent results on the same runner yet differ on a fresh runner. That indicates the process depends on undeclared runner state. Conversely, a build on a clean runner can still be unstable if it pulls mutable dependencies or embeds the current time into the artifact.

## 2. Network as a Build Input Source

Any data fetched over the network can influence the output. Package managers are not the only source of network dependencies. Build scripts may call APIs, download compilers, query Git tags, pull schemas, download fonts, fetch geo data, call code-generation services, or load assets from CDNs.

Common sources:

- Direct and transitive dependencies from npm, PyPI, Maven, NuGet, Go modules, RubyGems, or other registries.
- Git submodules, Git LFS, source archives, and release assets.
- Base images and build tool images from container registries.
- Compilers, SDKs, plugins, actions, task runners, or binaries downloaded during the build.
- Install scripts calling external URLs or running package lifecycle hooks.
- APIs providing schemas, code-generation inputs, feature flags, or configuration data.
- Time, licensing, metadata, version-check, and update-check services.
- DNS, redirects, proxies, and CDNs determining the actual endpoint or content downloaded.

If a build downloads data without recording source and digest, provenance lacks critical materials. If the data changes between two runs, the artifact may not be reproducible even when source and workflow do not change.

### Separating Fetch and Build

A useful design splits the process into two stages:

1. **Fetch/acquire:** access approved sources, download dependencies and toolchains, verify source, version, checksum/signature, and store into a managed repository or input workspace.
2. **Build:** use only those fixed inputs; restrict or disable network access so new data cannot be introduced silently.

Not every ecosystem supports fully separating these two stages. Some tools need to download plugins or metadata at startup. In those cases, record endpoints and materials, use controlled proxies/mirrors, lock versions, and verify digests. Do not blindly turn off networking if it causes the build to skip required checks or produce incorrect outputs; clearly identify which steps require networking and why.

## 3. Controlling Sources and Recording Downloaded Data

Before allowing runners to reach upstreams, establish allowlists for registries, repositories, domains, and namespaces. Runners should go through internal proxies or mirrors when appropriate rather than freely connecting to the Internet.

For each downloaded input, store at minimum:

- Component name and version.
- Upstream source and actual endpoint after redirects.
- Content digest and hash algorithm.
- Signature metadata, signer identity, and provenance if available.
- Acquisition timestamp and identity of the executing job.
- Fetch tool/package manager version.
- Inspection status and applied policy.

Do not store only URLs. URLs can return different content depending on time, geographic region, headers, or mutable tags. Digests identify specific content; signatures and provenance help evaluate who published it and how the artifact was created.

### Locking Dependencies and Toolchains

- Use lockfiles for direct and transitive dependencies.
- Require hashes/digests when supported by the ecosystem.
- Pin container base images by digest.
- Pin actions/plugins and external source scripts by commit SHA or immutable digest.
- Fix compiler, SDK, linker, package manager, and OS package versions.
- Do not use `latest`, default branches, or unlocked version ranges in release builds.
- Review all changes to lockfiles, toolchains, and registry sources.

Lockfiles and digests make inputs explicit but do not by themselves prove packages are safe. You still need to verify sources, signatures/provenance, and dependency policies.

## 4. Restricting Network During Builds

Once dependencies and toolchains are gathered, the build step should run with least network privilege. If network access is unnecessary, use a network-disabled environment. If specific services are required, allow only specific endpoints.

Measures:

- Run runners in isolated subnets or network segments.
- Use egress proxies/firewalls to allowlist required hostnames and ports.
- Block direct connections to public registries if policy mandates mirror usage.
- Prevent runners from accessing management networks, production databases, or unrelated control planes.
- Block or restrict cloud metadata service access from untrusted jobs.
- Restrict DNS and log anomalous queries per policy.
- Monitor redirects and actual destination endpoints, not just initial hostnames.
- Separate networks for PRs/forks, trusted builds, publishing, and deployment.

### Running Build Steps Without Network

With Docker BuildKit, a `RUN` instruction can be configured without networking:

```dockerfile
RUN --network=none ./scripts/compile.sh
```

This instruction is only suitable if all needed dependencies are already present in the build context, image, or verified cache. If the script needs to fetch data, this step fails; that is a signal to move that data into the managed fetch stage, not a reason to automatically open full network access.

With Maven, offline mode can be used when dependencies and plugins already reside in the local repository:

```bash
mvn --offline --batch-mode verify
```

With Gradle, you can use:

```bash
./gradlew --offline --no-daemon build
```

Offline mode depends on a fully populated local repository/cache. If an artifact is missing, the build should fail instead of silently pulling another version. Check whether plugins, init scripts, or custom tasks make separate network calls outside the dependency resolution mechanism.

### When Builds Must Access External Services

Some integration test or code-generation steps require remote services. Separate them from pure build steps when possible, using test environments, mock data, short-lived credentials, and endpoint allowlists. Explicitly record received data and bind it to the run. Do not use production APIs or real user data as build inputs without an approved requirement.

## 5. Mutable DNS, Proxies, and Endpoints

Allowlisting hostnames alone can still leave risk when DNS, redirects, or proxies change. An endpoint can resolve to different addresses over time; a CDN can serve different content; a proxy can be misconfigured or hijacked.

Controls should include:

- Verify TLS certificates and hostnames; never disable certificate validation.
- Protect proxy configurations, internal CAs, and DNS resolvers.
- Restrict redirects to domains outside the allowlist.
- Record destination endpoints and digests of downloaded content.
- Use internal proxies/mirrors to enforce centralized policy.
- Prevent build scripts from modifying proxy settings or trust stores.
- Inspect actual egress via network policies and logs, not merely package manager config.

If a proxy or mirror experiences an outage, the pipeline should not fall back to an arbitrary Internet source. Use an approved backup source or halt the build and report an error. Uncontrolled fallbacks can bypass dependency source policies.

## 6. Reducing Dependence on System Time

The system clock affects artifacts in many ways: timestamps in archives, build dates in binaries, file creation times, certificate expiration, license checks, version calculations, and API responses. Two builds running at different times can produce different outputs if current time is embedded into the artifact.

### Normalizing Timestamps

Many ecosystems support the `SOURCE_DATE_EPOCH` convention to provide a stable timestamp to build tools. This value should be chosen from a stable source tied to the revision or release metadata, not the runner's current clock.

Example:

```bash
export SOURCE_DATE_EPOCH="$APPROVED_SOURCE_EPOCH"
export TZ=UTC
export LC_ALL=C
./scripts/build-release.sh
```

`APPROVED_SOURCE_EPOCH` is a numeric value determined from an approved source. Verify the variable is present, valid, and supported by the relevant tools. `SOURCE_DATE_EPOCH` does not automatically make all tools deterministic; some archive tools, compilers, or plugins may ignore it or still record their own timestamps.

### Avoid Using Current Time as Version or Artifact Content

Avoid embedding `date`, `NOW()`, API call times, or random timestamps into build files when unnecessary. If build metadata is needed, use a predetermined value and record it in provenance. If timestamps are only for auditing, record them in external attestations rather than embedding them inside binaries/packages.

Do not fake the runner's system clock by altering OS time to achieve reproducibility. Doing so can break TLS, certificate validation, log ordering, token expiration, and other tasks. Normalizing timestamps in build tools or packaging metadata is safer than altering machine-wide clocks.

### Time Synchronization for Security Verification

Runners still need accurate system clocks to verify certificates, tokens, logs, and audits. Use NTP or organization-managed time synchronization; monitor clock drift and record timestamps in UTC. Do not sacrifice authentication system accuracy just to make artifacts identical.

## 7. Standardizing Timezone, Locale, and Formatting

Locale and timezone can change sorting order, date formatting, decimal numbers, encoding, and string processing. A build running on two runners with different locales can create different files or yield different test outcomes.

Standardization steps:

- Select a fixed timezone, typically UTC for build automation.
- Select a locale available in the build image and declare it explicitly.
- Fix encoding for sources, generated files, and tool outputs.
- Normalize line endings if governed by repository conventions.
- Sort file lists or metadata deterministically before packaging.
- Do not rely on user-configured date/number formats on the runner.
- Set umask, file modes, and ownership per policy.

For example, `LC_ALL=C` provides stable locale behavior for many Unix tools, but does not replace encoding checks and does not guarantee identical behavior across all programs. Some projects need a specific UTF-8 locale; install that locale in the image and verify its version. Do not assume all operating systems share identical locale names.

## 8. Eliminating Dependence on Runner State

Long-lived shared runners can retain state beyond what the pipeline declares. A build might succeed thanks to pre-installed packages, config files in the home directory, or background processes from prior jobs. When moved to a fresh runner, the build fails; when a malicious job runs beforehand, leftover state can affect subsequent jobs.

States to control:

| Component | Hidden Dependency / Risk | Remedy |
|---|---|---|
| Workspace | Files generated by prior runs, unclean source, or modified files | Check out exact revision into a fresh workspace; verify clean status. |
| Home directory | `.npmrc`, `.pypirc`, `.netrc`, SSH config, Git config, and credentials | Use a job-isolated home; inject only needed config and clean after the job. |
| Pre-installed toolchains | Compiler or package manager differs from expected version | Use versioned images; check versions/digests before building. |
| Cache | Stale dependencies, poisoned cache, or cache written by PRs | Key caches by lockfile/digest and trust tier; verify content; avoid untrusted caches. |
| Background processes | Servers, agents, or scripts still running from prior jobs | Use ephemeral runners; inspect and terminate processes per lifecycle. |
| Docker/container runtime | Shared images/layers/volumes/sockets with uncontrolled state | Isolate daemons/namespaces or use fresh runners; do not mount sockets in untrusted jobs. |
| Environment variables | Variables from host or prior jobs altering configuration | Allowlist variables; construct minimal explicit environments. |
| Credentials | Tokens/keys remaining in files, agents, or processes | Short-lived, narrowly scoped credentials; clean after job and revoke on suspected leak. |
| Filesystem metadata | Differing owners, permissions, symlinks, timestamps, and mounts | Normalize file metadata; use clean filesystems/workspaces. |

### Prefer Ephemeral Runners

Ephemeral runners are provisioned for a single job or run and destroyed afterward. This reduces the likelihood of state from earlier jobs affecting later ones. However, ephemeral runners do not automatically ensure uniform environments: images, toolchains, network inputs, and time still require management.

If using long-lived runners, establish verifiable reset procedures, partition by trust tier, isolate workspaces, clean processes and credentials, and verify state before accepting jobs. For jobs processing untrusted forks or pull requests, use single-use runners and do not share hosts with release jobs.

## 9. Configuring Reproducible Build Environments

Build environments should be described via managed images or configurations rather than relying on manual machine state.

A build image should define:

- Operating system and base image version.
- Compilers, linkers, SDKs, runtimes, and package managers.
- Inspection and packaging tools.
- Required CA certificates and proxy settings.
- Locale, timezone, and encoding.
- Job execution user, umask, and filesystem permissions.
- Allowed environment variables.
- Image digest and update/patching process.

Pin images by digest to guarantee identical image content is used. Image updates must go through review, testing, and release processes; do not let runners automatically pull mutable tags on every run without recording changes.

### Do Not Rely on Packages Pre-Installed Outside the Image

If a job runs `npm`, `python`, `java`, or `go`, you must know exactly which binary is invoked and which version is running. Do not rely on host `PATH` or shell profile aliases. Record toolchain versions in provenance and fail if they do not match the baseline.

Tool verification example:

```bash
set -eu
command -v java
java -version
command -v node
node --version
command -v python
python --version
```

This is an illustrative check. In actual pipelines, verify versions against policy-defined ranges or digests; do not merely print versions to logs and ignore the result. If a tool version is wrong, halt the build.

## 10. Caching: Speeding Up Without Becoming an Implicit Trust Source

Caching speeds up builds, but a cache is also an input source. Without identifying who created the cache, from which inputs, and which trust tiers may read it, caching can inject stale or malicious data into builds.

Usage principles:

- Cache reproducible dependencies; do not cache secrets, tokens, or home directories containing credentials.
- Bind cache keys to lockfile digest, toolchain image, and target platform.
- Separate PR/fork caches from release/deploy caches.
- Never allow untrusted jobs to write caches consumed by privileged jobs.
- Verify package digests after retrieving from cache when supported by the ecosystem.
- Configure retention and purge procedures when packages are revoked.
- Record cache hit/miss, creation source, and update timestamp.
- Do not use caches as substitutes for registries or artifact stores with metadata and policies.

### Cache Misses Must Not Open Arbitrary Fallback Paths

On a cache miss, the pipeline must fetch from approved proxies/mirrors and verify dependencies as usual. Do not fall back to other public registries or script-supplied URLs. If internal sources are unavailable, use verified backup mirrors or fail the build.

### Testing Builds Without Cache

Periodically run a clean build with caching disabled to test whether caches are masking missing dependencies or undeclared machine state. Compare results against regular cached builds. If the clean build fails, investigate the missing input source and add it to the manifest instead of relying indefinitely on implicit caches.

## 11. Separating Secrets from Build Data

Credentials are often injected into runners to fetch private dependencies or call services. If build scripts and dependencies can read secrets, a compromised component can steal credentials and exfiltrate them over the network.

Apply these principles:

- Prefer OIDC/workload identity and short-lived tokens.
- Grant dependency-read credentials only in the fetch step; no need to retain secrets in the compile step if building offline.
- Do not provide production secrets to build runners.
- Never place secrets in Docker `ARG`, `ENV`, build logs, artifacts, caches, or image layers.
- Separate dependency-fetching jobs from jobs processing untrusted source when possible.
- Restrict egress so processes cannot send secrets to arbitrary endpoints.
- Clean up temporary files and revoke credentials when jobs finish.

A strong pattern is having the fetch step use a registry read-only identity, verify, and store dependencies by digest; the subsequent build step only reads the prepared dependencies and holds no registry credentials. This reduces the chance of build code accessing secrets.

## 12. Build Manifests and Recording All Inputs

A build manifest helps identify what actually participated in creating an artifact. Manifests should be generated from actual runner/build-system observations, not solely manual declarations.

Fields may include:

- Source repository, commit SHA, submodules, and generated inputs.
- Direct/transitive dependencies, versions, registries, and digests.
- Toolchain image digest, OS, compiler, linker, SDK, and package manager versions.
- Build definition, workflow commit, script versions, and parameters.
- Output-affecting environment variables, excluding secret values.
- Normalized timestamps, timezone, locale, architecture, and build path.
- Caches used, cache keys, and creation sources if applicable.
- Downloaded network materials and endpoints/upstreams.
- Output artifact digest and provenance reference.

The manifest must link to the artifact by digest and be stored in a controlled repository. Do not record secrets, raw tokens, or sensitive content. If an input cannot be determined, mark it as unknown rather than assuming it has no effect on the build.

### Distinguishing Declared and Observed Inputs

A build definition might declare one compiler version, while the runner actually invokes another binary due to `PATH` or image drift. Therefore, combine:

- **Declared inputs:** what workflows/lockfiles request.
- **Observed inputs:** what the runner actually uses or downloads.
- **Verified inputs:** inputs matched against digests, signatures, or policies.

If declared and observed inputs mismatch, the build must fail or raise a finding per policy. Do not generate provenance from declarations while ignoring actual state.

## 13. Example Pre-Fetch, Post-Build Pipeline

The example below illustrates separating dependency fetching from compilation in GitHub Actions. The dependency artifact contains only verified packages; the build job receives no registry read token.

```yaml
permissions: {}

jobs:
  fetch_dependencies:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout locked inputs
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Fetch from approved proxy
        env:
          REGISTRY_READ_TOKEN: ${{ secrets.REGISTRY_READ_TOKEN }}
        run: |
          set +x
          ./trusted-tools/fetch-locked-dependencies \
            --manifest dependency-lock.json \
            --output vendor-inputs
          ./trusted-tools/verify-input-digests vendor-inputs dependency-lock.json
      - name: Upload verified inputs
        uses: actions/upload-artifact@<FULL_COMMIT_SHA>
        with:
          name: verified-build-inputs
          path: vendor-inputs/

  build:
    needs: [fetch_dependencies]
    runs-on: ubuntu-latest
    permissions: {}
    steps:
      - name: Download verified inputs
        uses: actions/download-artifact@<FULL_COMMIT_SHA>
        with:
          name: verified-build-inputs
          path: vendor-inputs
      - name: Build without network
        run: ./trusted-tools/build-offline --inputs vendor-inputs
```

This is an illustrative structure requiring additional artifact permission checks, input artifact digests, and source verification before building. `REGISTRY_READ_TOKEN` must be consumed by managed fetch tools; for instance, never pass tokens in command arguments or logs. Dependency artifacts must link to manifests/digests and only jobs in the same trust tier should be allowed to download them. The build job should run on a clean runner with networking blocked per platform capabilities, and build tools must fail if inputs are missing.

Do not download artifacts from an unidentified workflow/run based solely on artifact name. Bind run ID, repository, commit, and digest. If the artifact service lacks sufficient guarantees, use an internal registry or controlled input store.

## 14. Example Controlling Network and Time in Shell

A build script can set stable environment values and validate inputs before running:

```bash
#!/usr/bin/env bash
set -euo pipefail
set +x

: "${APPROVED_SOURCE_EPOCH:?missing approved source epoch}"
case "$APPROVED_SOURCE_EPOCH" in
  *[!0-9]*|'') echo "Invalid source epoch" >&2; exit 1 ;;
esac

export SOURCE_DATE_EPOCH="$APPROVED_SOURCE_EPOCH"
export TZ=UTC
export LC_ALL=C

test -f dependency-lock.json
./trusted-tools/verify-lockfile dependency-lock.json
./trusted-tools/build-offline
```

This script normalizes several variables and checks the lockfile prior to building. It does not block networking by itself; networking must be controlled via sandboxes/containers/network policies or tool offline modes. `LC_ALL=C` must fit the project and image; if UTF-8 is needed, install and select an available locale. Verify/build tools must be pinned and fetched from trusted sources.

## 15. Testing Independence from Network, Time, and Runner State

To confirm builds have no hidden dependencies, test runs under controlled conditions and compare results.

| Test | How to Perform | Expected Result |
|---|---|---|
| No network | Block egress during build step after fetching dependencies | Build completes from prepared inputs; does not attempt to download more data. |
| Upstream changes | Change test tags or metadata upstream after locking inputs | Build still uses locked digests or fails on input mismatch. |
| DNS/endpoint changes | Test alternate sandbox endpoints or block non-allowlisted domains | Build rejects unauthorized connections; no arbitrary fallback. |
| Different timestamps | Run same build at two different times with normalized timestamps | Deterministic artifact does not change due to current clock. |
| Different timezone/locale | Run in image with differing settings to test dependencies | Build normalizes environment or clearly surfaces differences. |
| Fresh runner | Run on a new ephemeral runner with identical image digest | Needs no files or pre-installed tools from prior runs. |
| Dirty workspace | Create dummy files or alter workspace files before building | Build uses clean workspace or detects invalid state. |
| Empty cache | Clear cache and run build from prepared inputs | Build still succeeds or fails clearly for undeclared dependencies. |
| Cache from another trust tier | Intentionally place PR cache into release area in sandbox | Policy rejects or cache is not read. |
| Leftover processes | Leave background processes/files in long-lived test runner | Runner reset/ephemeral setup prevents leftover state from affecting later jobs. |

### Comparing Artifacts

Compute output digests across runs and compare. If they differ, use format-appropriate diff tools to pinpoint differing files, sections, or metadata. Do not ignore differences merely because the application still runs. Document permitted differences, such as post-build signing metadata, and specify which payload layer must be deterministic.

## 16. Handling Builds with Unavoidable Network or State Dependencies

Some tasks must access external services or use time-varying data. For instance, integration tests may need a test service; code generation may need schemas from another system; license checks may need a licensing server.

Do not assume every dependency can be removed immediately. Classify them:

- **Required and fixable:** pre-fetch data, store snapshots/versions and digests.
- **Required but time-varying:** isolate into a separate step, record response/version/time, use test environments, and evaluate artifact impact.
- **Verification-only:** run post-build as a security gate/test without letting responses alter binaries unnecessarily.
- **Unclear purpose:** investigate which script/tool initiates the connection; if necessity cannot be proven, block and fix the process.

If a build must ingest dynamic data, clearly record that data as an input and link it to the artifact in provenance. If the data cannot be recreated later, state the limitation and consider controlled snapshots or copies. Do not claim a build is hermetic or reproducible within the scope of unfixed dynamic inputs.

## 17. Responding to Incidents Caused by Network or Runner State

When a build is found using out-of-policy sources, downloading unidentified dependencies, or affected by runner state, address both generated artifacts and the execution environment.

1. Halt promotion/deployment of artifacts with unidentified inputs.
2. Preserve run ID, commit SHA, runner identity, network logs, dependency manifests, and artifact digest.
3. Identify the endpoint, package, cache, file, or process that affected the build.
4. Isolate the runner if signs of compromise exist; revoke credentials the job could have read.
5. Verify dependencies and toolchains from approved sources; check checksums/signatures/provenance.
6. Provision a clean runner from a verified image and re-run with fixed inputs.
7. Compare the new artifact against the old one; if they differ, investigate before releasing.
8. Inspect other builds sharing the same runner, cache, proxy, or credentials.
9. Fix network policies, cache scopes, runner lifecycles, and manifests to prevent recurrence.

If the artifact was already deployed, identify affected digests and environments, then execute incident/release response procedures. Do not delete logs or caches before preserving evidence required for investigation.

## 18. Checklist for Limiting Hidden Dependencies

- [ ] All network sources that could affect artifacts are inventoried and have owners.
- [ ] Upstreams, registries, domains, redirects, and namespaces are allowlisted.
- [ ] Dependencies, toolchains, actions, plugins, and base images are pinned by appropriate versions/digests.
- [ ] Checksums, signatures, and provenance are verified before using critical inputs.
- [ ] Dependencies are fetched via managed proxies/mirrors or sources; build stage does not fetch undeclared data.
- [ ] Runner network egress is restricted; metadata services and production networks are protected.
- [ ] Time, timezone, locale, encoding, file ordering, and artifact timestamps are normalized.
- [ ] `SOURCE_DATE_EPOCH` is used only when determined from a stable source and supported by toolchains.
- [ ] System clocks remain accurately synchronized for TLS, tokens, and audits; OS clock is not altered to force determinism.
- [ ] Runner images, toolchains, environment variables, and filesystems are declared and verified.
- [ ] Workspaces, home directories, processes, credentials, and temporary files are not unintentionally inherited.
- [ ] Untrusted runners are separated from release/deploy runners; ephemeral runners are preferred for untrusted code.
- [ ] Caches are partitioned by trust tier, keyed on digests, and free of secrets.
- [ ] Clean cache-free builds and network-isolated tests run periodically.
- [ ] Build manifests record declared/observed/verified inputs and link to artifact digests.
- [ ] Dynamic or unfixable inputs are clearly documented in provenance and not labeled hermetic/reproducible.
- [ ] Procedures exist to halt promotion, investigate, and rebuild when inputs or runner state are indeterminate.

If an item fails, record the dependency source, job/runner, affected input or state, owner, and remediation. Prioritize dependencies capable of modifying artifacts, loading executable code, or granting out-of-scope access.

## Conclusion

Network, time, and runner state can all become hidden build inputs. To limit these dependencies, separate fetching from building, pin and verify dependencies, restrict network egress, normalize timestamps/locale/timezone, manage runner images, and use clean workspaces. Caches must have clear provenance and be partitioned by trust level; runners must not inherit credentials or state from prior jobs. When builds require dynamic data, record it as an input and state limitations clearly. These controls make builds easier to reproduce, make provenance more complete, and reduce the risk of dependencies or runners being abused to alter artifacts in CI/CD pipelines.
