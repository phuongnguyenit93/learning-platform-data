# Diagnosing Dependency Installation Errors, Node.js, or Yarn Version Mismatches

## 1. Objectives and Scope

Backstage is typically organized as a monorepo consisting of frontend, backend, plugins, and shared packages. The workspaces share a single dependency graph and a single lockfile at the root directory. Therefore, a dependency installation error may appear in one package while the root cause lies in the Node.js version, Yarn version, workspace configuration, or lockfile of the entire repository.

This lesson belongs to the **DEVOPS_BACKSTAGE** module. The module guides you through building a developer portal with Backstage, combining the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience; while practicing plugin development, DevOps tool integration, identity management, and secure portal deployment.

After this lesson, you will be able to:

- Collect Node.js, Yarn, Corepack, and repository package manager configuration details.
- Identify the runtime version required by a Backstage project.
- Distinguish Yarn Classic from Yarn Berry based on actual configuration.
- Diagnose engines, peer dependency, workspace, and lockfile errors.
- Distinguish registry/proxy/TLS errors from dependency resolution errors.
- Handle native module and build script failures.
- Perform a controlled installation recovery without drifting the lockfile.
- Verify the dependency graph and re-run Backstage checks after fixing the issue.

The goal is to return the environment to a reproducible state matching the repository configuration. There is no single fixed Node.js or Yarn version suitable for every Backstage release; the right version is the one required by the project and the Backstage release in use.

## 2. Start with Evidence, Without Modifying Dependencies Yet

When `yarn install` fails, record:
- The exact command run and current working directory.
- Node.js, Yarn, and Corepack versions.
- The entire first error that appears, not just the last 10 lines.
- The package, workspace, and dependency names mentioned.
- The timestamp of the error and whether it reproduces on another machine or in CI.

Run the following commands from the Backstage repository root directory.

### 2.1. Check the Runtime

On Windows PowerShell:

~~~powershell
node --version
yarn --version
corepack --version
Get-Command node, yarn, corepack -All
where.exe node
where.exe yarn
~~~

On macOS/Linux:

~~~bash
node --version
yarn --version
corepack --version
command -v node
command -v yarn
command -v corepack
~~~

If `corepack` is not in PATH, note that down; do not install an arbitrary global Yarn before inspecting the repository configuration.

### 2.2. Check Root-Level Configuration

Identify which files exist in the repository:
- `package.json`
- `yarn.lock`
- `packageManager` in `package.json`
- `.yarnrc.yml` or `.yarnrc`
- `.yarn/releases/`
- `.nvmrc`, `.node-version`, `.tool-versions`, or Volta configuration if present.

On PowerShell:

~~~powershell
Get-Content package.json -TotalCount 100
if (Test-Path .yarnrc.yml) { Get-Content .yarnrc.yml }
if (Test-Path .nvmrc) { Get-Content .nvmrc }
if (Test-Path .node-version) { Get-Content .node-version }
~~~

On macOS/Linux:

~~~bash
sed -n '1,100p' package.json
test -f .yarnrc.yml && cat .yarnrc.yml
test -f .nvmrc && cat .nvmrc
test -f .node-version && cat .node-version
~~~

Do not inspect only `packages/app/package.json`. With Yarn workspaces, package manager configuration and the lockfile are typically managed at the root.

### 2.3. Create an Evidence Table

| Attribute | Source to Inspect | What to Verify |
|---|---|---|
| Node.js | `engines.node`, `.nvmrc`, `.node-version`, Volta | Is the active runtime within the supported range? |
| Yarn | `packageManager`, `.yarnrc.yml`, `.yarn/releases` | Does the project require Classic or Berry, and which version? |
| Lockfile | `yarn.lock` at root | Does the lockfile match the package manager? |
| Workspace | `workspaces` in root `package.json` | Is the command run from the right root? |
| Node linker | `nodeLinker` in `.yarnrc.yml` | `node_modules` or Plug'n'Play? |
| Backstage packages | `@backstage/*` in workspace manifests | Are packages on the same compatible release line? |

Capture the evidence before making edits so you can compare after remediation.

## 3. Select the Right Node.js Version

### 3.1. Read `engines.node`

Open `package.json` at the root and look for:

~~~json
{
  "engines": {
    "node": ">=20.0.0 <23"
  }
}
~~~

This is only an illustrative example. The actual version range must be taken from the repository and documentation of the Backstage release in use.

If the current Node version falls outside this range, you may encounter:
- `The engine "node" is incompatible with this module.`
- `Unsupported engine.`
- Native modules lacking corresponding binaries.
- Build or test failures due to differing runtime APIs.

Do not loosen `engines.node` just to make dependency installation succeed. The `engines` range reflects the runtime the project has chosen to support; changing it does not automatically make the code compatible.

### 3.2. Cross-Check Against the Backstage Release

Backstage updates its Node requirements over time. Check:
1. The version of `@backstage/*` packages in use.
2. `engines.node` at the root and in packages with specific constraints.
3. The Backstage upgrade guide for that release.
4. The Node version used by CI and production.

Prefer a still-supported LTS version that satisfies the release requirements. Avoid picking the latest Node Current release just because it is newer.

### 3.3. Check Multiple Node Versions in PATH

A machine may have multiple Node versions installed via nvm, fnm, Volta, asdf, or installers. The terminal, IDE, and CI may invoke different binaries.

On Windows:

~~~powershell
Get-Command node -All | Format-Table Source, Version
where.exe node
node -p "process.execPath"
~~~

On macOS/Linux:

~~~bash
type -a node
which -a node
node -p "process.execPath"
~~~

If the Node path does not match the version you just selected, fix PATH or re-select the version using your team's version manager. Open a new terminal after changing PATH to avoid using an outdated process environment.

### 3.4. Select the Version According to the Project Pin File

If the repository has `.nvmrc`, you can use:

~~~bash
nvm use
~~~

If the team uses Volta, check the `volta` section in `package.json` and run the pinned toolchain. For fnm/asdf, use the corresponding command according to the repository configuration. Do not create new pin files or alter version pins unless there is a decision to upgrade the runtime.

## 4. Select the Right Yarn and Corepack

### 4.1. `packageManager` Is an Important Signal

For example:

~~~json
{
  "packageManager": "yarn@4.5.1"
}
~~~

This line requires Yarn 4.5.1. The version is only an example; use the exact value in the repository.

If `packageManager` is absent, inspect `.yarnrc.yml`, `.yarn/releases`, and the lockfile to determine which Yarn the repository uses. Do not infer this merely from whether the machine currently has Yarn 1 or Yarn 4 installed.

### 4.2. Identify Yarn Classic vs. Berry

| Indicator | Yarn Classic (v1) | Yarn Berry (v2 and above) |
|---|---|---|
| Lockfile header | `# yarn lockfile v1` | Usually has `__metadata` |
| Configuration | Typically uses `.yarnrc` | Typically uses `.yarnrc.yml` |
| Immutable install | `--frozen-lockfile` | `--immutable` |
| Workspace list | Classic-style command and output | `yarn workspaces list` |
| Cache/linker | Typically creates `node_modules` | Can use `node_modules` or PnP |

The indicators above provide orientation; always cross-check `packageManager` and the official repository configuration.

### 4.3. Corepack

Corepack can select the right package manager based on `packageManager`. If the repository requires Corepack and the machine supports it, enable the shim:

~~~bash
corepack enable
~~~

Then open a new terminal and verify:

~~~bash
yarn --version
~~~

The output should match the Yarn version declared by the repository. If the machine lacks Corepack or the shim is not managed by the active Node distribution, follow the package manager installation guide defined by your team. Do not install another global Yarn and mix it with Corepack.

### 4.4. Do Not Change `packageManager` to Bypass Errors

Do not run Yarn upgrade commands or modify `packageManager` just to get `yarn install` to pass. Changing the package manager can alter the lockfile, linker, scripts, and dependency resolution. This is a toolchain change that must be reviewed like a source code change.

## 5. Run Install Strictly Against the Lockfile

Only run the install command after confirming the right root, Node, and Yarn.

For Yarn Classic:

~~~bash
yarn install --frozen-lockfile
~~~

For Yarn Berry:

~~~bash
yarn install --immutable
~~~

Both commands require the dependency graph to match the committed lockfile. If install wants to modify the lockfile, stop and find the root cause instead of accepting automatic changes.

### 5.1. Run from the Workspace Root

A Backstage monorepo typically has a single root lockfile. Running install from `packages/app` or `packages/backend` can lead to unexpected behavior.

Change to the directory containing the root `package.json` and `yarn.lock`, then run install. Do not create separate lockfiles inside individual packages unless the repository is designed that way.

### 5.2. Do Not Mix Package Managers

Avoid alternating between:
- `npm install`
- `pnpm install`
- `yarn install`

on the same workspace if the repository has chosen Yarn. Each package manager has its own dependency resolution and lockfile format. Mixing them can generate `package-lock.json`, `pnpm-lock.yaml`, alter `node_modules`, and make CI non-reproducible.

### 5.3. Do Not Delete the Lockfile as a Quick Fix

`yarn.lock` is the exact record of the dependency graph. Deleting it can pull in new transitive versions and introduce a different set of errors. Only update the lockfile when making intentional dependency changes that are reviewed and tested.

## 6. Node Engine or Runtime Mismatch Errors

### Symptoms

- `The engine "node" is incompatible.`
- `Unsupported engine.`
- A package requires a newer or older Node version.
- Build scripts fail on unsupported runtime APIs or syntax.

### Diagnosis

1. Get the actual version from `node --version`.
2. Get the actual executable path from `node -p "process.execPath"`.
3. Read `engines.node` in the root and in the failing package.
4. Cross-check version pin files and CI.
5. Determine whether the terminal/IDE is using the same Node binary.

### Resolution

- Switch to the Node version pinned by the repository or within the supported range.
- Open a new terminal and re-verify `node --version` and `process.execPath`.
- Run an immutable install with the proper Yarn version.
- Re-run build/tests for the affected workspaces.

Do not use `--ignore-engines` as a default fix. Skipping the engine check only hides the warning; native modules or code may still fail to run on that runtime.

## 7. Yarn Version or Corepack Errors

### Symptoms

- `This project is configured to use ...`
- `Required package manager ...`
- `The project requires Yarn ...`
- `yarn --version` differs from `packageManager`.
- `corepack` invokes a different Yarn than expected.

### Diagnosis

Check:

~~~bash
node --version
corepack --version
yarn --version
~~~

Next, inspect `packageManager` and `.yarnrc.yml`. If `yarnPath` is set, verify that the file under `.yarn/releases` exists and matches the repository.

### Resolution

- Use Corepack or the toolchain mechanism specified by the repository.
- Ensure `packageManager` matches the team-pinned version.
- If `yarnPath` is configured, keep the corresponding release file in the repository.
- Open a new terminal after changing shims/PATH.
- Re-run immutable install.

If an older Yarn shim still precedes Corepack in PATH, locate the binary using `where.exe yarn` or `which -a yarn` and fix PATH. Do not modify the lockfile to work around a PATH issue.

## 8. Peer Dependency and Dependency Conflict Errors

### Symptoms

- `YN0002` or messages about a missing peer dependency.
- `YN0060` or incompatible peer dependency messages.
- `ERESOLVE unable to resolve dependency tree` when npm tooling is accidentally invoked.
- Build reports two packages requiring different versions of React, TypeScript, or a shared library.

### Diagnosis

With Yarn Berry, use:

~~~bash
yarn explain peer-requirements
~~~

Find which workspace requires the package:

~~~bash
yarn why <package-name>
~~~

With Backstage, verify whether `@backstage/*` packages are following the same release line. A newer plugin may pull in peer requirements incompatible with older core packages.

### Resolution

1. Identify the package declaring the peer dependency.
2. Identify the workspace providing that package.
3. Check the package version and peer dependency range.
4. Use a version compatible with the current Backstage release.
5. Intentionally update the manifest and lockfile.
6. Re-run `yarn install` and build the relevant packages.

Do not use `--legacy-peer-deps`, `--force`, or broad `resolutions` just to make warnings disappear. Those approaches may allow installation to finish while producing an unsupported runtime graph. If `resolutions` must be used, scope them to the exact package, document the reason, and include tests proving compatibility.

## 9. Unsynchronized Backstage Package Versions

Backstage publishes many `@backstage/*` packages in coordinated release lines. Upgrading a single plugin or core package while ignoring related packages can cause type errors, peer dependency issues, or runtime API mismatches.

### Check

Run from the root:

~~~bash
yarn backstage-cli versions:check
~~~

Read the list of mismatched packages and identify which workspaces own them. Inspect `package.json` in the root, `packages/app`, `packages/backend`, and the relevant plugins.

### Remediation

- Use a package set compatible with the repository's Backstage release.
- Follow the upgrade guide when changing release lines.
- Do not manually mix and match the latest versions of individual `@backstage/*` packages.
- Review manifest and lockfile changes together.
- Build frontend/backend and run plugin tests after updating.

If the CLI cannot run because installation is incomplete, resolve Node/Yarn/lockfile issues first, then run the versions check.

## 10. Workspace Errors or Running in the Wrong Directory

### Symptoms

- `Workspace not found.`
- A package is not resolved despite being declared as a dependency.
- `install` creates a lockfile or `node_modules` in a subdirectory.
- Scripts cannot find a package or the Backstage CLI.

### Diagnosis

Inspect `workspaces` in the root `package.json`. Confirm that the failing package has a valid `name` and is covered by a workspace pattern. With Yarn Berry, list workspaces:

~~~bash
yarn workspaces list
~~~

Verify that the terminal is at the root:

~~~bash
node -p "require('./package.json').name"
~~~

### Resolution

- Run install from the workspace root.
- Fix the workspace glob if a newly added package is not yet included.
- Declare dependencies in the exact workspace that uses them.
- Reference workspace packages by package name rather than local paths or unverified local versions.
- Re-run immutable install after editing manifests.

Do not add a dependency to the root just because a child package reports it missing. Place the dependency in the workspace that actually imports it, unless the repository follows a different convention.

## 11. Out-of-Sync Lockfile Errors

### Symptoms

- `The lockfile would have been modified by this install.`
- `YN0028: The lockfile would have been modified.`
- Install succeeds locally on a developer's machine but fails in CI.
- `yarn.lock` changes even though nobody intended to upgrade dependencies.

### Common Causes

- Using the wrong Yarn version.
- Running install with npm or a different Yarn version.
- `package.json` changed without updating the lockfile.
- Merge conflicts resolved incorrectly in `yarn.lock`.
- Differences in registry configuration or platform-specific optional dependencies.
- Wrong workspace root.

### Resolution

1. Verify Node and Yarn match CI.
2. Verify the same root directory and same registry configuration.
3. Inspect the diff of `package.json`, workspace manifests, and `yarn.lock`.
4. Verify the lockfile after a merge is structurally valid and has no remaining conflict markers.
5. Only run a non-immutable install on a branch making intentional dependency changes.
6. Review the lockfile diff and commit it together with the manifest.

When you only want to verify state, use `--immutable` or `--frozen-lockfile`; do not run a regular install that silently mutates the lockfile.

## 12. Registry, Proxy, DNS, or TLS Errors

### Symptoms

- `ECONNRESET`, `ETIMEDOUT`, `ENOTFOUND`.
- `CERT_HAS_EXPIRED`, `SELF_SIGNED_CERT_IN_CHAIN`.
- `401 Unauthorized`, `403 Forbidden`, `404 Not Found`.
- Unable to download packages from the npm registry or a private registry.

### Diagnosis

Check the configured registry:

~~~bash
yarn config get registry
npm config get registry
~~~

Verify proxy and certificate configuration according to your organization's guidelines. Ensure the terminal can resolve DNS and reach the registry from the current network.

Distinguish:
- `ENOTFOUND`: DNS or hostname issue.
- `ETIMEDOUT`/`ECONNRESET`: unstable network, proxy, or registry.
- `401`/`403`: token or access permission issue.
- `404`: package/version missing from the queried registry, or proxy registry not yet synced.
- Certificate errors: trust chain or TLS-inspecting proxy.

### Resolution

- Use the registry URL and token provided by your organization.
- Check `.npmrc`, `.yarnrc.yml`, and proxy environment variables without printing tokens to logs.
- Update CA certificates via IT procedures if TLS inspection is in place.
- Retry when the registry recovers; use bounded retries.
- For private packages, verify registry scope and token permissions.

Do not disable TLS verification with `strict-ssl=false` or `NODE_TLS_REJECT_UNAUTHORIZED=0` to make install succeed. Doing so weakens connection protection and can allow package substitution.

## 13. Native Module and Build Script Errors

Some dependencies include native extensions or require running install/build scripts. Errors may appear after the package has been downloaded successfully.

### Symptoms

- `node-gyp` fails.
- Python, compiler, or linker not found.
- No prebuilt binary for the current Node ABI/OS/CPU.
- `postinstall` script fails.
- Errors occur only on Windows, macOS ARM, or minimal Linux images.

### Diagnosis

Record:
- Native package name and version.
- Node version and architecture (`process.arch`).
- OS/version.
- Full log of `node-gyp` or the build script.
- Whether compiler toolchain and Python are available.

Command to inspect the runtime:

~~~bash
node -p "JSON.stringify({version: process.version, platform: process.platform, arch: process.arch})"
~~~

### Resolution

- Choose a Node version with prebuilt binaries supported by the package.
- Install compiler/build tools and Python as required by the package and OS.
- Verify whether the package supports the host architecture in use.
- Use a CI/development image with a standardized toolchain.
- Re-run install once the toolchain is correct.

On Windows, some packages require Visual Studio C++ Build Tools. On macOS, Xcode Command Line Tools may be needed. On Linux, a compiler, `make`, and relevant system libraries are required. Do not install every toolchain indiscriminately; read the error from the specific package.

## 14. Cache, `node_modules`, and Plug'n'Play Errors

### 14.1. Distinguish Corrupted Cache from Dependency Graph Errors

A corrupted cache can cause checksum or extraction errors, whereas peer conflicts or engine mismatches will not be fixed by clearing the cache. Read the first error to identify the right category.

### 14.2. Identify the Linker

In `.yarnrc.yml`, check:

~~~yaml
nodeLinker: node-modules
~~~

If using `node-modules`, Yarn creates `node_modules`. If using `pnp`, Yarn creates `.pnp.cjs` and does not necessarily create `node_modules`. Do not delete or create these files by following instructions meant for the other linker.

### 14.3. Controlled Recovery

If you determine `node_modules` is corrupted and the repository uses the `node-modules` linker, you can remove the generated directory and reinstall strictly against the lockfile.

PowerShell:

~~~powershell
Remove-Item -Recurse -Force node_modules
yarn install --immutable
~~~

For Yarn Classic, use:

~~~powershell
yarn install --frozen-lockfile
~~~

On macOS/Linux, only delete `node_modules` at the root or affected workspace after confirming the path and linker; then run the corresponding install command. Do not delete `yarn.lock`, `.yarn/releases`, `.yarnrc.yml`, or `.pnp.cjs` as a default cleanup step.

With Yarn Berry, `yarn install --check-cache` can help verify the cache and checksums. Use it only when appropriate for the Yarn version and repository policy. Do not delete a shared cache without determining the scope of impact.

## 15. Reading Logs to Find the Root Error

When logs are long, locate the **first error that caused the process to fail**, not just the final line such as `Command failed with exit code 1`.

Read in order:

1. Command and working directory.
2. Node/Yarn version.
3. Package/workspace being processed.
4. First HTTP status or error code.
5. Dependency chain or peer requirement.
6. Native build script and compiler output.
7. Script stack trace.

Some warning lines are not necessarily the cause. If install finishes with only non-blocking warnings, do not bulk-upgrade dependencies just to eliminate warnings. Record the warnings and evaluate them separately.

### 15.1. Quick Classification

| Log or Error Code | Primary Cause Category to Check First |
|---|---|
| `YN0002`, `YN0060` | Peer dependency |
| `YN0028` | Lockfile mismatch during immutable install |
| `YN0001` with HTTP error | Registry, network, or auth |
| `Unsupported engine` | Node/Yarn engine mismatch |
| `Workspace not found` | Root or workspace manifest |
| `node-gyp`, compiler error | Native build toolchain |
| `Cannot find module` after install | Linker, workspace dependency, or build output |
| `CERT_*` | Certificate trust/TLS |

Error codes may vary between Yarn releases; read the error message and offending package alongside the code.

## 16. Ordered Recovery Procedure

Follow this workflow to avoid changing multiple variables at once:

1. **Stop mutating:** do not delete the lockfile or add `resolutions` immediately upon seeing install fail.
2. **Capture evidence:** save the command, working directory, and full log.
3. **Verify root:** locate the correct workspace root and lockfile.
4. **Verify Node:** cross-check `engines.node`, version pins, and CI.
5. **Verify Yarn:** cross-check `packageManager`, Corepack, and Yarn config.
6. **Check network:** verify registry, proxy, token, and CA when logs show package download failures.
7. **Check graph:** examine peer dependencies, package versions, and workspace ownership.
8. **Check native build:** verify Node ABI, OS/CPU, and compiler if a package contains native code.
9. **Fix one cause:** adjust runtime, toolchain, registry, or manifest based on evidence.
10. **Run immutable install:** use the command matching the Yarn version to ensure the lockfile does not mutate unexpectedly.
11. **Verify Backstage:** run versions check, build, and relevant tests.
12. **Record outcome:** document changes, logs, and rationale so CI and teammates can reproduce it.

If a step has not identified the cause, preserve the failing state and gather more evidence. Do not apply multiple fixes simultaneously, as that destroys the ability to pinpoint the root cause.

## 17. Example: Backstage Install Works Locally but Fails in CI

A developer installs dependencies successfully on their personal machine. However, CI reports `Unsupported engine` and wants to modify the lockfile.

Initial evidence:

| Attribute | Local | CI |
|---|---|---|
| Node | Version within project range | Version newer than project range |
| Yarn | Matches `packageManager` | Global Yarn of a different version |
| Install | Non-immutable | CI uses immutable |
| Lockfile | Unchanged | Install requires lockfile update |

Resolution:

1. Read `engines.node` and `packageManager` at the root.
2. Configure CI to use the exact pinned Node version.
3. Use Corepack or the official toolchain to run the exact Yarn version.
4. Verify CI runs from the repository root.
5. Re-run immutable install.
6. If the lockfile still wants to change, inspect manifests and registry configuration differences between local and CI.
7. After install succeeds, run `yarn backstage-cli versions:check` and build the relevant workspaces.

Do not edit `engines` or regenerate the lockfile just to turn CI green without understanding why local and CI differ.

## 18. Example: Peer Dependency Error After Adding a Plugin

A team adds a new Backstage plugin. `yarn install` reports incompatible peer dependencies against the current core packages.

Procedure:

1. Use `yarn why` to identify the plugin and dependency chain.
2. Use `yarn explain peer-requirements` if using Yarn Berry.
3. Read the peer range in the plugin package.
4. Run `yarn backstage-cli versions:check` once the dependency graph is installable.
5. Select a plugin release compatible with the current Backstage release, or plan a coordinated upgrade.
6. Intentionally update manifests and the lockfile.
7. Build frontend/backend and run the plugin's tests.

If the plugin does not support the current Backstage release, defer the plugin or upgrade in a controlled change. Do not force-install with `--force` and treat it as compatible.

## 19. Post-Fix Verification

A single successful `yarn install` does not prove the environment is right. Verify:

- `node --version` matches the project.
- `yarn --version` matches `packageManager` or the toolchain pin.
- Immutable install completes without modifying the lockfile.
- No other package manager has created unexpected lockfiles.
- `yarn backstage-cli versions:check` no longer reports unexplained version skew.
- Frontend and backend build cleanly.
- Relevant plugin/workspace tests pass.
- CI uses the same Node/Yarn and install strategy.
- Config or lockfile changes are clearly reviewed and committed.

If the project uses Plug'n'Play, verify that the IDE, test runner, and scripts are configured for PnP. If using the `node-modules` linker, verify that packages are not resolving from a stale `node_modules` outside the repository.

## 20. Recurrence Prevention Checklist

### Standardize the Toolchain

- [ ] Pin the Node version using the mechanism chosen by the team.
- [ ] Declare the Yarn version in `packageManager` when the repository uses Corepack.
- [ ] Commit Yarn config files and required release binaries per project policy.
- [ ] Use the same Node/Yarn across local, CI, and container builds.
- [ ] Document the exact install command for Yarn Classic or Berry.

### Dependency Management

- [ ] Use one package manager and one authoritative lockfile.
- [ ] Run immutable installs in CI.
- [ ] Keep Backstage packages aligned on a compatible release line.
- [ ] Review peer dependencies before adding plugins.
- [ ] Only add `resolutions` with a narrow scope and documented rationale.

### Operations and Security

- [ ] Use organization-managed registries, proxies, and CA certificates.
- [ ] Do not disable TLS verification to work around network errors.
- [ ] Do not expose tokens or secrets in logs.
- [ ] Standardize the native toolchain in CI images when needed.
- [ ] Preserve logs and evidence for dependency changes.

### Diagnostic Principle

Always start by confirming the **right repository root, right Node, right Yarn, and right lockfile**. Then classify the error by engine, peer dependency, workspace, registry, native build, or cache. Fix the evidence-backed cause, reinstall in immutable mode, and verify Backstage CLI/build/tests before concluding the environment is recovered.

Do not use lockfile deletion, engine bypassing, forced peer dependencies, or TLS disabling as default fixes. Those workarounds mask symptoms while making the dependency graph non-reproducible and creating new failures in CI or production.
