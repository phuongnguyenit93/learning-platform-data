# Transitive Dependencies and Scripts Downloaded by Components

A third-party component rarely stands alone. Packages can pull in other dependencies; actions/plugins can install tools or download binaries at runtime; images can install packages during builds; IaC modules can invoke providers or submodules. Therefore, checking only the name and version of directly declared components is insufficient to know all code brought into the pipeline and executed on runners.

Within **DEVSECOPS_PIPELINE_SECURITY**, it is critical to control **transitive dependencies and scripts additionally downloaded by components**. The goal is to identify the entire dependency tree and all dynamic download/execution steps, verify origins and contents, restrict permissions and networking, and record evidence traceable to released artifacts. A lockfile or commit SHA provides an essential foundation, yet does not guarantee that a component will not dynamically download more code or execute install scripts with job privileges.

## 1. Understanding Dependency Trees and Nested Inputs

**Direct dependencies** are components explicitly declared in manifests, workflows, or build configurations. **Transitive dependencies** are components required by another dependency. Trees can span many levels and shift when resolvers pick versions or options based on operating system, architecture, or environment.

Example:

```text
Repository
  └── application-library A (direct)
        ├── parser B (transitive)
        │     └── compression C (transitive)
        └── helper D (transitive)
              └── native-binary E (downloaded during install)
```

Component E might not appear in the initial manifest at all. It could be fetched from a URL inside an install script, extracted into a cache, and invoked as an executable. Reviewing only A and the language lockfile without inspecting the script fetching E leaves another source of executable code unchecked.

Nested inputs also occur across many layers:

- Packages depending on other packages or fetching platform-specific binaries.
- Actions invoking sub-actions, downloading CLIs, or installing plugins during job runs.
- Dockerfiles fetching OS packages, bootstrap scripts, or auxiliary images inside build instructions.
- Build plugins fetching extensions, compiler tools, or schema generators.
- IaC modules invoking submodules and downloading providers/plugins.
- Testing tools downloading browsers, drivers, fixtures, or auxiliary service images.
- Deploy scripts calling other CLIs or fetching manifests from external endpoints.

Treat every download of new content as an edge in the dependency tree, even when that content is not managed by the primary package manager.

## 2. Why Do Transitive Dependencies Increase Risk?

Every dependency expands the set of publishers, codebases, registries, build workflows, and permissions that can be compromised. Transitive dependencies are rarely reviewed directly by application teams yet can still run code during installation, import, build, or testing.

Primary risks:

- **Supply chain attacks:** maintainer accounts, registries, or release workflows of a dependency are hijacked.
- **Dependency confusion/typosquatting:** resolvers pull same-named or lookalike packages from unauthorized namespaces/registries.
- **Install-time execution:** `preinstall`, `install`, `postinstall` scripts, build hooks, or plugins execute during installation.
- **Dynamic downloads:** scripts fetch binaries, shell scripts, browsers, compilers, or tools via mutable tags/URLs.
- **Platform-specific behavior:** components download different code depending on OS, architecture, or environment variables; testing on one runner may not cover others.
- **Privilege inheritance:** install scripts inherit the package manager process's privileges, allowing reads of workspace files, tokens, or environment secrets.
- **Hidden network paths:** components open connections to unlisted hosts or exfiltrate data.
- **Incomplete inventory:** SBOMs only reflect packages recognized by tools and may miss dynamically downloaded binaries/scripts if collection processes do not cover them.

Risk level depends on whether the component executes code, process privileges, network access, readable data, and downstream artifacts produced afterward.

## 3. Inventorying the Complete Dependency Tree

Build an inventory per build target and environment. The inventory must capture both resolver-managed dependencies and inputs downloaded outside the resolver.

| Source | Items to Inventory | Suitable Evidence |
|---|---|---|
| Package manager | Direct/indirect dependencies, resolved versions, optional/platform dependencies | Lockfile, dependency tree, checksums/integrity, and registry source |
| Install scripts | Lifecycle hooks, build scripts, setup hooks, subprocesses | Script content, process logs, network logs, and list of created files |
| Actions/plugins | Sub-actions, CLIs, binaries, plugins, or runtime-downloaded scripts | Commit SHAs, action source, downloaded URLs/digests, and job permissions |
| Container builds | Base images, OS packages, bootstrap scripts, artifacts fetched in `RUN` | Dockerfiles, image digests, package manifests, checksums, and build logs |
| Toolchains/build plugins | Compiler plugins, extensions, generators, annotation processors | Versions, repositories, lockfiles, and plugin configurations |
| IaC | Providers, submodules, provisioners, external data sources | Provider lockfiles, module revisions, source registries, and plan logs |
| Test/deploy tools | Browsers, drivers, scanner rules, CLIs, schemas, and manifests | Versions/digests, download sources, configurations, and usage permissions |

Collect data per OS and architecture if resolvers or scripts can select different content. Store both resolved dependencies and actual URLs/hosts contacted during installation or build. Never record secrets or auth headers inside inventory reports.

## 4. Lockfiles Help, But Do Not Cover All Additionally Downloaded Scripts

Lockfiles typically lock dependency versions and sometimes package checksums. They help resolvers pick the same package set, but protection scope varies by tool:

- A package can contain lifecycle scripts that execute after download.
- Build backends may require extra dependencies to compile source distributions.
- Plugins can fetch separate binaries from URLs absent from the main lockfile.
- Install scripts can fetch the latest version from another endpoint.
- Image builds can run OS package managers without using application lockfiles.

Therefore, lockfile checks must accompany reviews of install scripts, build hooks, plugins, and network commands. For tools that support it, use locked/frozen modes and verify package hashes; for additionally downloaded inputs, pin versions/digests and inspect independently.

Illustrative example in `package.json`:

```json
{
  "scripts": {
    "postinstall": "node scripts/setup.js"
  }
}
```

When a package manager installs dependencies, `postinstall` can run scripts inside the install process context. Review `scripts/setup.js` and everything it invokes; determine whether it downloads binaries, writes files to shared directories, or reads environment variables. A lockfile records the package version but does not explain the script's full behavior.

## 5. Inspecting Lifecycle Hooks and Build Scripts

Ecosystems have different execution mechanisms. Know exactly which commands run automatically during installation, resolution, or build:

- **Node.js:** lifecycle scripts such as `preinstall`, `install`, `postinstall`, `prepare`, and dependency scripts can run when the package manager installs or prepares packages.
- **Python:** source distributions can use PEP 517 build backends and build dependencies; building wheels can execute backend code or scripts inside the package.
- **Rust:** `build.rs` can run during crate builds and generate configs or output files.
- **Java/Maven/Gradle:** plugins, extensions, annotation processors, and tasks can execute code during the build lifecycle.
- **Go:** generators or scripts invoked from Makefiles/build pipelines can download and run additional tools.
- **.NET:** MSBuild targets, tasks, or package build assets can execute during restore/build depending on configuration.
- **Terraform/IaC:** providers, provisioners, external data sources, or modules can run plugins and call APIs during plan/apply.

During review, document which hooks are enabled, when they run, which user executes them, which environment variables are present, what network access is permitted, and which files can be modified. Do not assume packages only contain imported libraries; many execute code during installation.

### Restricting Install Scripts Where Appropriate

If the package manager supports disabling lifecycle scripts, consider using that mode during download/resolution, then running only required build steps in an isolated environment. For example, `npm ci --ignore-scripts` can prevent lifecycle scripts from running automatically during install, though some dependencies need scripts to compile native modules or prepare binaries. Where required, use an allowlist and execute steps explicitly after review.

Do not enable or disable scripts mechanically. Test functionality, identify mandatory scripts, inspect contents, and bound runtime privileges. Skipping hooks does not replace dependency inspection; code may still run during build or runtime.

## 6. Tracking Dynamically Downloaded Binaries and Scripts

A dependency may fetch OS/architecture-specific binaries from URLs inside install code. URLs with `latest`, moving tags, or CDN endpoints can return different content across runs.

For each additional download, determine:

- URL, host, scheme, and redirect behavior.
- Publisher, repository, and release workflow of the binary.
- Version and expected digest/checksum.
- Signatures or attestations if provided by the vendor.
- Storage path, file permissions, and which process executes the binary.
- Which environment data or parameters are sent to the endpoint.
- How to update, revoke, and block versions found to be problematic.

Prefer caching verified binaries in an internal registry/artifact repository by digest. Do not execute downloaded content just because HTTPS succeeded or the filename includes a version. TLS protects transit; it does not prove the publisher or content is valid.

Example checking checksum before running:

```sh
curl --fail --location --output tool.tar.gz "$APPROVED_TOOL_URL"
printf '%s  %s\n' "$EXPECTED_SHA256" "tool.tar.gz" | sha256sum --check --status
tar -xzf tool.tar.gz -C "$TOOL_DIR"
```

This is an illustrative example only. `APPROVED_TOOL_URL` and `EXPECTED_SHA256` must come from reviewed configurations and independent trusted sources; do not fetch both the binary and checksum from the same unverified endpoint. Validate archive path safety before extracting, and execute binaries only after verifying origin, digest, and permissions.

## 7. Pinning Every Dependency Layer and Download Source

Apply pinning appropriate to each component type:

- Packages: exact versions, lockfiles, and integrity hashes.
- Git dependencies/actions: exact repository and full commit SHA.
- Container images: OCI digests, including per-platform child images as needed.
- Binaries: version, checksum/signature, and controlled storage source.
- IaC providers/modules: exact versions, lockfiles/hashes, or commit SHAs.
- Build plugins/generators: version, origin, and the plugin's own dependencies.
- Browsers/drivers/scanner rules: versions or digests and controlled update sources.

Also inspect references embedded inside scripts. A commit-pinned action can still download a CLI via a moving tag; a digest-pinned image can still install unlocked packages in `RUN`; a package with a lockfile can still fetch a binary in `postinstall`. Pinning must span the entire chain from root component to final executed content.

## 8. Restricting Network Access During Install and Build

Network egress is a critical control for detecting and limiting scripts that download arbitrary code. Dependency-install runners should not have access to every Internet host or internal network merely because package managers need to fetch packages.

- Use internal registries/proxies as permitted package sources.
- Allowlist domains/endpoints required for approved packages, images, and binaries.
- Block access to metadata endpoints, control planes, and production services from regular dependency-install jobs.
- Log DNS queries, hosts, ports, and timestamps in sensitive environments.
- Separate input fetching from building; verify and store inputs before running offline builds where feasible.
- Investigate every unlisted connection, especially connections to new hosts or unusual outbound volumes.
- Do not use proxies holding broad credentials in jobs running untrusted code.

If a dependency genuinely requires external service access during install, document the purpose and restrict to exact endpoints. Never open unrestricted outbound access simply to clear an uninvestigated build failure.

## 9. Running Third-Party Scripts in Isolated Environments

Install scripts and build hooks must be treated as executable code. They can run under the same user and permissions as the package manager, allowing them to read workspace files, environment variables, and job credentials.

Designing a safe installation environment:

- Use ephemeral runners/containers, non-root users, and dedicated workspaces.
- Do not grant production secrets, repository write tokens, signing permissions, or deploy permissions to dependency-install steps.
- Provide only narrow-scoped, short-lived private registry read credentials if private packages must be fetched.
- Constrain filesystems, volume mounts, processes, CPU, memory, and network.
- Do not mount the Docker socket, host root, or home directories containing credentials into installation containers.
- Separate jobs handling pull requests/forks from trusted build/release jobs.
- Revoke credentials, wipe workspaces, and destroy runners upon completion.

Running inside a container does not guarantee isolation if the container uses privileged mode, host mounts, administrative sockets, or broad network access. Audit actual runtime and runner configurations.

## 10. Separating Fetch, Verify, and Execute Steps

A sound design separates operations to reduce the chance of unverified content executing immediately:

1. **Resolve:** obtain the dependency tree from manifests/lockfiles and identify all external sources.
2. **Fetch:** download packages, images, plugins, and binaries from permitted registries/endpoints.
3. **Verify:** check versions, digests, checksums, signatures, publishers, and policies.
4. **Store:** store verified inputs in an immutable internal repository or controlled cache.
5. **Execute:** run install/build hooks in an isolated runner without unrelated secrets.
6. **Record:** log resolved dependencies, permitted scripts, download sources, builder identity, and scan results.
7. **Publish:** release artifacts only after security gates and provenance checks pass.

Step separation does not mean every package can be fully verified before running. Some packages must execute build backends to produce artifacts. In such cases, specify which code must run, inspect source beforehand, limit privileges, and keep the execution environment free of unrelated credentials.

## 11. SBOMs and Limitations of Inventory Tools

SBOMs provide a list of components in a product or artifact at a point in time. They are useful for querying affected packages and versions when advisories arise. However, SBOMs may fail to reflect:

- Binaries downloaded by scripts after the package manager finishes.
- Tools or plugins downloaded only in rarely executed workflow branches.
- Temporary scripts executed and deleted from the workspace.
- Dependencies appearing only on one OS/architecture.
- Content downloaded at runtime after an artifact has shipped.

Combine SBOMs with lockfiles, action/plugin lists, image digests, network logs, process inventories, and build provenance. Document scan scope, tools, versions, timestamps, and detection gaps. Do not claim an SBOM is complete if dynamic download paths have not been examined.

## 12. Detecting Anomalous Changes in Dependencies

Track dependency tree changes across pull requests and builds:

- New packages or new publishers/namespaces.
- Unexplained indirect version shifts.
- Added lifecycle hooks, build scripts, plugins, or binary downloads.
- Added hosts/URLs, redirects, or endpoints during installation.
- Changes to requested permissions, environment variables, filesystems, or networks.
- Binary or image digests differing from approved digests.
- Changes in SBOMs, provenance, or signatures.

Automation can generate diff reports between before/after lockfiles and SBOMs, but maintainers must review changes affecting executable code or permissions. If a package update adds a new install script, evaluate that script as a security-impacting source change.

## 13. Handling Suspected Transitive Dependencies or Downloaded Scripts

When alerted or when anomalous behavior appears:

1. Identify the package/action/image/plugin, version, digest, URL, and detection source.
2. Locate repositories, lockfiles, workflows, runners, caches, and artifacts containing the component.
3. Pause installation or execution of the suspected version; block download sources in proxies/policies if needed.
4. Preserve lockfiles, scripts, binaries, download logs, network events, process logs, SBOMs, and provenance.
5. Determine process privileges when the script ran; assess secrets, tokens, workspaces, and cloud resources exposed.
6. Revoke/rotate potentially exposed credentials and isolate affected runners/caches.
7. Verify a replacement from a trusted source, pin content, and review any new hooks/scripts.
8. Rebuild on clean runners, scan artifacts, generate new SBOMs/provenance, and deploy upon approval.

If a script ran in a job containing secrets, assess that secrets may have been read even if they do not appear in logs. Malicious code can exfiltrate data without leaving obvious log messages. Investigation scope must reflect the permissions and reachability of the process.

## 14. Example Transitive Dependency Control Flow

```mermaid
flowchart TD
    A[Manifest and lockfile] --> B[Resolve full dependency tree]
    B --> C[Inventory hooks and nested downloads]
    C --> D[Fetch from approved registries]
    D --> E[Verify version, digest, signature and source]
    E --> F[Store verified inputs]
    F --> G[Isolated install/build runner]
    H[No unrelated secrets + restricted egress] --> G
    G --> I[Run reviewed hooks and build scripts]
    I --> J[Scan output and generate SBOM]
    J --> K[Provenance and security gates]
    K --> L[Publish immutable artifact]
```

This flow must be adapted to the package manager and CI platform. If tools do not support separate fetching and verification, constrain permissions and network access directly inside the execution environment while logging downloaded content and executed scripts.

## 15. Transitive Dependency and Additional Script Control Checklist

- [ ] Complete dependency tree generated, covering direct, indirect, and platform-specific dependencies.
- [ ] Sub-actions/plugins, providers/modules, toolchains, images, and dynamically downloaded binaries listed.
- [ ] Lifecycle hooks, build scripts, plugins, generators, and install commands reviewed.
- [ ] Lockfiles committed and pipelines use appropriate locked/frozen modes.
- [ ] Packages, images, Git sources, and binaries pinned by version/digest/commit with content verified.
- [ ] Download sources allowlisted; registry namespaces and publishers verified.
- [ ] Network egress during install/build restricted and auditable.
- [ ] Third-party scripts run in isolated runners free of production secrets or unnecessary release permissions.
- [ ] Credentials for reading private packages have narrow scope and short lifetime.
- [ ] Caches accept content only from trusted writers; untrusted caches are barred from release jobs.
- [ ] SBOMs reconciled against lockfiles, images, and downloaded binaries; inventory limitations documented.
- [ ] Dependency/script/network diffs generated between updates and anomalous changes reviewed.
- [ ] Procedures exist to block, investigate, revoke credentials, and rebuild upon dependency compromise.
- [ ] Released artifacts carry digests, provenance, and security gate results linked to inputs.

## 16. Records to Retain for Auditing

For each pipeline or artifact, retain the following information:

1. **Dependency tree:** direct/indirect packages, versions, sources, platforms, and lockfiles.
2. **Script inventory:** lifecycle hooks, build backends, actions/plugins, generators, additional scripts, and execution processes.
3. **Dynamic download inventory:** URLs/hosts, binaries/images, versions/digests, checksums/signatures, and publishers.
4. **Execution privileges:** user, runner, supplied environment variables, secret references, filesystem/network scope, and runtime duration.
5. **Verification evidence:** registry audits, digests, signatures, SBOMs, network logs, scan results, and reviews.
6. **Build output:** artifact digest, provenance, workflow run ID, builder identity, and security gates.
7. **Exceptions/incidents:** rationale, scope, compensating controls, revoked credentials, replacement artifacts, and approvers.

Re-evaluate when adding dependencies, upgrading package managers, changing actions/plugins, swapping base images, or updating install scripts. Effective control of transitive dependencies requires visibility into both declared code and additionally downloaded code, verifying every source, bounding execution privileges, and linking those inputs to released artifacts.
