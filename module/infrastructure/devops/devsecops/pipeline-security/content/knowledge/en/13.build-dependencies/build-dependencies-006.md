# Install Scripts and Side Effects When Fetching Dependencies

Fetching dependencies in a CI/CD pipeline can execute code. A package installation command that looks like a simple file download can trigger lifecycle hooks, build backends, plugins, native extensions, or scripts supplied by the package. These components typically run with the privileges of the installing process and can inherit the environment variables, tokens, filesystem, network access, and credentials available to the job. If a job downloads unvetted dependencies while holding secrets or broad write permissions, a malicious package can abuse pipeline privileges without needing to exploit a runner vulnerability.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, dependencies must be treated as inputs that can contain executable code. You must separate downloading packages from running package scripts; identify exact sources and versions; control lifecycle hooks and build backends; restrict job permissions; isolate installation/build execution; and verify artifacts before moving to publish or deploy steps. Lockfiles and checksums identify what content was selected, but they do not prove the code inside a package is safe.

## 1. Fetching Dependencies Is Not Just Downloading Data

A package manager can perform multiple actions within a single command:

1. Read manifests and lockfiles.
2. Resolve direct and transitive versions.
3. Connect to registries or package sources to download archives.
4. Check integrity/hashes if supported by the configuration.
5. Unpack packages and build the dependency tree.
6. Run lifecycle scripts, plugins, build backends, or native extensions according to ecosystem rules.
7. Produce executables, binaries, caches, or metadata used in build/test steps.

The later steps can execute code controlled by the package publisher. Therefore, distinguish between:

- **Resolve/fetch:** identify packages and download contents from sources.
- **Install/configure:** unpack, link packages, create environments, or run installation hooks.
- **Build:** execute compilers, build backends, plugins, scripts, or native extensions to produce outputs.
- **Run/test:** execute application code, tests, and installed tools.

A package may run no scripts during fetch yet execute code during install or build. Conversely, a single install command may automatically combine multiple phases. Read the documentation and test the behavior of the exact package manager version in use rather than assuming an install command only downloads files.

## 2. Common Scripts and Side Effects

| Component | Examples | When It Can Run | Impact to Assess |
|---|---|---|---|
| Lifecycle hook | preinstall, install, postinstall, prepare | During package install or packing | Reads environment, downloads binaries, writes files, or makes network calls |
| Build backend | PEP 517 backend, build plugins | When building packages from source distributions | Executes backend code and build dependencies |
| Native extension | Scripts configuring/compiling native libraries | When installing packages requiring compilation | Runs compilers and custom commands |
| Build script | Cargo build scripts, Makefiles, Gradle tasks | During the build process | Reads files, invokes tools, generates code, or fetches other components |
| Plugin | Maven/Gradle/package manager plugins | During build or configuration resolution | Executes plugin logic inside the build process |
| Package manager script | Scripts declared by the project | During install, prepare, publish, or command execution | Can perform arbitrary tasks with job privileges |
| MSBuild target | `.props`/`.targets` files bundled with a package | When a project is evaluated or built | Modifies build tasks and behavior |

Side effects are not limited to installing extra files. Scripts can spawn processes, alter `PATH`, modify Git configuration, write to caches, download binaries, access internal services, alter artifacts, or exfiltrate data. A package with a valid name and version can still contain unsafe scripts.

### 2.1. Example Indirect Execution Path

A workflow may simply invoke the package manager, yet the actual execution chain is longer:

~~~mermaid
flowchart TD
    A["Workflow invokes package manager"] --> B["Reads manifest and lockfile"]
    B --> C["Downloads dependencies"]
    C --> D["Lifecycle hook / Build backend / Plugin"]
    D --> E["Process runs with job privileges"]
    E --> F["Environment / Filesystem / Cache"]
    E --> G["Network / API / Registry"]
    E --> H["Binary / Artifact / Build output"]
~~~

During security reviews, trace both directly invoked scripts and secondary components they invoke. A package may download another tool or spawn child scripts during installation; reviewing only the install command in the workflow misses that execution path.

## 3. Risks When Install Scripts Inherit Job Privileges

Install scripts usually run under the same user and security context as the package manager. If the job has private source read access, repository write tokens, cloud secrets, registry credentials, or OIDC permissions, the script can attempt to use those permissions.

Key risks:

- **Secret exposure:** scripts read environment variables or mounted files and transmit data via network, logs, caches, or artifacts.
- **Repository modification:** write tokens can be used to alter branches, tags, releases, or workflows.
- **Package replacement:** registry credentials can allow publishing malicious packages under valid namespaces.
- **Escalation via workload identity:** code running in a job with OIDC permissions can request tokens and attempt to exchange them for cloud credentials.
- **Cache contamination:** scripts write files or binaries that trusted jobs reuse in later runs.
- **Build output alteration:** scripts can modify binaries, manifests, checksums, or metadata before artifact upload.
- **Internal network access:** jobs with routes to registries, metadata services, or control planes can be abused as access pivots.

A package does not need to escape a container or sandbox to perform these actions. If the process is permitted to read secrets or use tokens, package code can exercise legitimate permissions inside the isolated environment.

## 4. What Lockfiles and Checksums Do—and Do Not—Solve

Lockfiles record resolved dependency versions, typically including transitive dependencies and download source information. Integrity hashes verify that downloaded archives match recorded values. These mechanisms reduce version drift, dependency substitution, and unintended changes across builds.

However:

- A lockfile does not prove the selected package is safe.
- A hash only proves content matches a reference value; if a malicious package was locked into the lockfile, the hash still passes.
- A lockfile does not by itself guarantee the registry, publishing account, or package update process is trustworthy.
- A lockfile does not prevent a package's legitimate scripts from executing in the job.
- A package can pull in plugins, build backends, or other binaries not noticed by the team if they inspect only direct dependencies.

Therefore, lockfiles must be combined with reviewing dependency changes, approved registry sources, hash/signature verification where available, vulnerability scanning, script evaluation, and package provenance. Every lockfile change should be reviewed like a code change capable of altering pipeline behavior.

## 5. Package Ecosystems Have Different Execution Behaviors

There is no single universal switch that applies to all package managers. Teams must understand exactly how their ecosystem handles scripts.

| Ecosystem | Mechanisms That Can Execute Code | Controls to Consider |
|---|---|---|
| npm | Lifecycle scripts such as preinstall, install, postinstall, prepare | Lockfile, scripts policy, packages allowed to run hooks, job permissions |
| pnpm/Yarn | Dependency lifecycle scripts and build scripts | Per-package script allow configuration, pinned package manager version |
| Python/pip | PEP 517 build backends when building from source distributions; native builds | Prefer vetted wheels where appropriate, hashes/locks, build isolation, and secretless runners |
| Cargo/Rust | `build.rs` and crate build script execution | `Cargo.lock`, appropriate `--locked`/`--frozen` modes, crate controls, and build sandboxing |
| Maven/Gradle | Plugins and tasks invoked during builds; wrappers can download distributions | Pin plugins/wrappers, verify checksums, review build logic, and restrict permissions |
| Ruby/Bundler | Native extensions and gem hooks/plugins | `Gemfile.lock`, approved gem sources, evaluate native extensions |
| Composer/PHP | Composer scripts and plugins | Lockfile, restrict plugins/scripts, never run composer with release secrets |
| NuGet/.NET | MSBuild props/targets and tasks shipped by packages during project evaluation/build | Lock mode, package sources, review build targets, and build job permissions |

Exact behavior varies by tool version and project configuration. Before enabling a script-blocking policy, test on the exact toolchain and determine which packages genuinely require hooks to build properly. Avoid disabling all scripts mechanically and accidentally creating an irreproducible workflow or causing teams to re-enable broad permissions without review.

### 5.1. Example with npm

npm supports the **--ignore-scripts** option to skip scripts declared in package metadata during installation. Explicitly invoked commands such as **npm test** or **npm run build** still run the scripts requested by the user; understand the exact semantics of the npm version in use.

~~~bash
# Install dependencies from the lockfile while skipping lifecycle scripts during installation.
npm ci --ignore-scripts

# Run only reviewed project scripts in a separate build job.
npm run build
~~~

This is an illustrative control, not a configuration suitable for every project. Some dependencies need install scripts to download binaries or compile native modules; skipping hooks can break the package. If scripts must be allowed, maintain a specific package allowlist, review the scripts, and run them in an isolated job without secrets or publish privileges. Do not enable scripts globally just to fix installation errors.

### 5.2. Example with Python

When pip installs a package from a source distribution, a PEP 517 build backend can execute to build a wheel. Build isolation creates a separate Python environment for build dependencies, but it is not a security sandbox: the backend can still run arbitrary code and use OS, filesystem, or network privileges available to the runner.

Where supported by the ecosystem and dependencies, prefer vetted wheels, pin versions and hashes, or use an internal wheelhouse built by a separate builder. Binary-only flags such as **--only-binary=:all:** can help avoid building from source for compatible packages, though they will fail if no compatible wheel exists. Do not ignore failures and automatically fall back to source installs in high-privilege jobs.

### 5.3. Example with Cargo

Cargo can run a crate's **build.rs** build script during builds. **Cargo.lock** and **--locked**/**--frozen** modes keep the dependency graph stable, but they do not stop build scripts from executing. Review new crates, control build networking, use clearly sourced caches/vendoring, and run the compiler on runners without release credentials.

## 6. Separating Fetch, Install, and Build Across Privilege Boundaries

Separating stages reduces the number of components exposed to credentials:

1. **Resolve and fetch:** use lockfiles, registry allowlists, and least-privilege read access; no production secrets or write tokens.
2. **Install/build that may execute scripts:** run on ephemeral runners without release credentials, with restricted filesystem and network access.
3. **Inspect outputs:** scan dependencies, binaries, and artifacts; verify digests and provenance.
4. **Publish/sign/deploy:** separate job retrieves short-lived credentials after policy gates pass; do not re-run unvetted hooks in high-privilege jobs.

In some projects, fetch and install cannot be completely separated because the package manager automatically executes hooks. In that case, treat the entire install command as executing untrusted code and assign permissions accordingly. Archives can be downloaded into an internal repository first, then built in a sandbox with no network or restricted egress.

Do not pass secrets via outputs, caches, or artifacts between stages. If a later job needs credentials, retrieve them independently from a secret manager or workload identity under its own identity and conditions.

## 7. Designing Runners for Dependencies with Scripts

Because hooks and build backends can execute arbitrary code, dependency-install jobs must be configured like jobs running unvetted code:

- Ephemeral runner or clean VM for every job.
- Unprivileged user; do not run the package manager as host administrator unless required.
- No release secrets, signing keys, cloud keys, or write tokens passed in.
- No OIDC permissions granted if dependency installation does not require federation.
- Do not mount host home directories, Docker sockets, SSH agents, or host credential stores.
- Network egress restricted to permitted registries, mirrors, and build services.
- Limits on CPU, memory, processes, runtime, and file storage.
- Isolate workspaces, caches, and artifacts by repository, branch, and trust level.
- Log package sources, versions, hashes, script policies, and build outcomes.

Containers reduce host access but still share a kernel; if external code carries high risk, consider single-use VMs or microVMs. Regardless of the technology, never supply secrets that the process needs to be protected from accessing.

## 8. Governing Registries, Mirrors, and Package Sources

Download sources are part of the trust boundary. A package manager can look up packages from multiple registries, URLs, Git repositories, or sources declared in manifests. Ambiguous configuration can lead to dependency confusion, typosquatting, or pulling packages from external sources by mistake.

Controls:

- Declare permitted registries/mirrors per namespace or scope.
- Prevent internal packages from being substituted by identically named packages from public registries.
- Inspect package names, namespaces, maintainers, and version histories when adding new dependencies.
- Pin versions and commit SHAs for dependencies fetched directly from Git.
- Use lockfiles and integrity hashes; verify signatures/provenance when supported by the ecosystem.
- Internal proxies or mirrors should record upstream sources, digests, and cache timestamps.
- Block arbitrary URLs or unapproved repositories in build configurations unless an exception exists.

An internal mirror helps control sources and reproducibility, but it does not automatically make packages safe. If a mirror has stored a malicious package, it will continue distributing that exact content. Review, quarantine, and removal procedures for flagged packages are required.

## 9. Controlling Scripts via Allowlists and Exceptions

Some packages require scripts to download platform-compatible binaries, compile native extensions, or generate required files. Rather than permitting all scripts, govern exceptions per package and version.

An allowlist record should include:

- Full package name and namespace.
- Permitted version or version range.
- Registry/source and integrity hash.
- Name of the hook or build step permitted to run.
- Technical purpose and expected side effects.
- Accountable owner and approver.
- Required permissions, network endpoints, and filesystem paths.
- Runners/jobs permitted to execute the hook.
- Review date, exception expiration, and revocation conditions.

When upgrading a package version, re-review the script because hook contents may have changed. Never treat a package's presence on an allowlist as approval for all future versions. If a script genuinely requires network access, allow only necessary endpoints and withhold secrets it could read.

## 10. Dependency Caches and Cross-Run Side Effects

Caches speed up builds, but they can become persistence or cross-trust data channels. A pull request job could write a file to cache; a subsequent release job could restore that cache and execute the file in a high-privilege context.

Secure cache design:

- Partition caches by repository, branch, OS, toolchain, and trust level.
- Never let untrusted jobs write caches read by publish/deploy jobs.
- Use keys containing the lockfile hash and toolchain version; do not use a single static key across all branches.
- Never cache directories holding secrets, credentials, or sensitive config files.
- Check cache source and digests if caches can contain executable binaries/scripts.
- Enforce expirations, purge procedures, and audits for sensitive caches.
- If cache provenance cannot be proven, rebuild from verified dependencies.

Dependency caches should favor immutable archives and source metadata over caching entire workspaces. Never use cache presence as provenance proof; it is strictly a performance optimization.

## 11. Verifying and Proving Outputs After the Build

After install scripts and builds finish, do not blindly trust the artifact. Verification jobs must check:

1. The actual dependency graph matches the reviewed lockfile.
2. Package sources, versions, and hashes match permitted registries/policies.
3. Executed scripts or build backends comply with policy.
4. Scan results and security gates bind to the exact artifact digest.
5. Provenance identifies the source commit, builder identity, and build inputs.
6. The artifact contains no secrets, credentials, temporary files, or unexpected data.
7. Publish jobs accept only verified artifacts and use separate write privileges.

An SBOM can describe components included in an artifact; provenance describes how the artifact was created. Both pieces of evidence complement one another, though neither proves a package is free of malicious code. Combine dependency checks, source review, scanning, sandboxing, and privilege controls.

## 12. Detecting Anomalous Install Script Behavior

Signals to monitor:

- A newly added dependency introduces a lifecycle hook, build backend, or plugin without clear justification.
- An install script downloads binaries from a domain outside approved registries or mirrors.
- A dependency-install job accesses a secret manager, cloud metadata, or unrelated APIs.
- The install process reads unexpected environment variables, credential files, or host directories.
- Sudden spikes in network egress or connections to new endpoints.
- Scripts modify files outside the workspace, Git config, `PATH`, or shared caches.
- Downloaded package hashes fail to match the lockfile or registry metadata.
- Output artifacts contain executables, scripts, or dependencies absent from the SBOM.
- Dependency jobs run with write tokens, production secrets, or unnecessary OIDC permissions.

Logs should correlate repository, commit, lockfile hash, package/version, registry, integrity hash, script policy, run ID, job ID, runner identity, and artifact digest. Never log raw secrets or tokens. If a package manager runs hooks in the background or hides output, enable appropriate runner/process/network telemetry so activity remains traceable.

## 13. Responding When a Malicious Dependency Script Is Detected

When a package or hook is suspected of unauthorized behavior:

1. Stop the job and prevent the runner from accepting new work; preserve logs and metadata.
2. Revoke or rotate credentials that the job could have read.
3. Isolate the runner and preserve process, network, workspace, cache, and artifact information for investigation.
4. Identify the package, version, registry, digest, hook, build backend, and related transitive dependencies.
5. Find all workflows/repositories that downloaded or executed the same package/version.
6. Quarantine the package in internal mirrors/registries and prevent pipelines from continuing to resolve that version.
7. Check repositories, registries, cloud resources, and deployment environments for unauthorized changes.
8. Purge at-risk caches/artifacts; rebuild from verified dependencies on a clean runner.
9. Update lockfiles, allowlists, registry policies, and security gates; document lessons learned and owners.

If a script could have read secrets, assume credentials were copied even if logs show no exfiltration. Deleting a package from cache does not revoke stolen tokens; remediate at the credential issuer and investigate subsequent actions.

## 14. Checklist for Protecting Dependency Fetching and Installation

- [ ] Lockfiles are committed, reviewed, and used in non-mutating mode in CI.
- [ ] Registries, mirrors, Git sources, and package namespaces are restricted by policy.
- [ ] New packages and lockfile changes are reviewed, including transitive dependencies.
- [ ] Lifecycle hooks, build backends, plugins, and native extensions that can run are identified.
- [ ] Unnecessary scripts are disabled; exceptions are allowlisted per package/version with an owner.
- [ ] Dependency-install jobs hold no release secrets, write tokens, or production privileges.
- [ ] OIDC permissions are granted only to trusted jobs requiring federation.
- [ ] Ephemeral runners, unprivileged users, and restricted network egress are enforced.
- [ ] Host credentials, Docker sockets, or broad shared workspaces are not mounted.
- [ ] Caches are separated by trust level and cannot be written by untrusted jobs for release jobs.
- [ ] Dependency hashes/signatures/provenance are verified as supported by the ecosystem.
- [ ] Artifacts are scanned and verified for digest and provenance before publish/deploy.
- [ ] Logs link package/version, script, runner, run ID, and artifact digest.
- [ ] Runbooks exist for package quarantine, credential revocation, and rebuilding from clean sources.

## Conclusion

Install scripts and build backends turn dependency fetching into code execution. Lockfiles, checksums, and internal registries help govern selected content, yet they do not stop an integrity-valid package from performing dangerous side effects. Pipelines must identify hooks and plugins per ecosystem, review dependency changes, restrict permitted scripts, withhold secrets and broad write permissions from install jobs, isolate runners, and control caches and networks. After building, artifacts must be verified with digests, scans, and provenance before moving to publishing, signing, or deployment.
