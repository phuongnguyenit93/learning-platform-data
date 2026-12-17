# Identifying Package Workflows for npm, NuGet, and PyPI

Development teams often share **libraries**, **SDKs**, **API contracts**, or **shared utilities** across multiple applications. Rather than forcing every project to fetch code from Git and build it manually, a team can publish a **versioned package** to a registry so other projects install it using their native package manager. JavaScript/TypeScript uses **npm**, .NET uses **NuGet**, and Python uses a **PyPI-compatible package index**. Each ecosystem has different filenames, metadata, version syntax, and publish commands, yet all require a controlled chain: **verify source → test → pack → inspect contents → publish → test install → trace**.

Since 2026, **Bitbucket Cloud Packages** provides built-in registries for **npm, NuGet, and PyPI**, in addition to container and Maven; packages are linked to repositories and can be published from **Bitbucket Pipelines**. That does not mean a `git push` automatically publishes a package: operators must create the target package, configure permissions/registries, choose release timing, and protect credentials. Nor should **Bitbucket Packages** be confused with **npmjs.com**, **nuget.org**, or **pypi.org**: they are completely separate registries.

This lesson belongs to the **Packages and Releases** chapter of the **COLLABORATION_BITBUCKET** module. Learners place packaging activities into collaborative workflows spanning workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Pipelines, webhooks, runners, and security to manage code changes, version libraries, and release as a team.

> **Core message:** **Pack once from a verified commit**, validate the exact package contents, and publish **the exact version to the exact registry**. Only an authorized person or pipeline may publish; unreviewed PRs must never access release secrets. When publishing with native `BITBUCKET_PACKAGES_USERNAME` / `BITBUCKET_PACKAGES_TOKEN` authentication, Bitbucket Packages can show a **Source Pipeline** linking a package version to the publishing pipeline. That link alone does not replace quality checks, checksums, provenance, or release approval controls.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the concepts of **source repository**, **package**, **registry**, **package name**, **package version**, **artifact**, **dependency**, **publish**, and **consume**.
2. Identify the three ecosystems by their files: `package.json`/`*.tgz`; `*.csproj`/`*.nupkg`; `pyproject.toml`/`*.whl`/`*.tar.gz`.
3. Outline the standard **test → build/pack → inspect/scan → publish → verify/install** flow for npm, NuGet, and PyPI.
4. Distinguish **Bitbucket Cloud Packages** from public registries; recognize the three endpoints `npm.apkg.io`, `nuget.apkg.io`, and `pypi.apkg.io`.
5. Create a package in Bitbucket Cloud, link the right repository, and choose **Private** or **Internal**.
6. Understand **Admin/Write/Read** roles, `read:package:bitbucket` and `write:package:bitbucket` scopes, and the limits of native Pipelines credentials.
7. Use `npm pack --dry-run`, `dotnet pack`, and `python -m build` to inspect distribution contents before publishing.
8. Choose proper versioning syntax for **SemVer/npm**, **NuGet**, and **PEP 440/PyPI**.
9. Build a release pipeline with a **manual gate** without leaking tokens or publishing duplicates/unintended builds.
10. Trace package versions to source commits, pipeline runs, checksums, PRs/Jira issues, and diagnose common publishing errors.

## 2. How Packages Differ from Source Code, Build Artifacts, and Deployments

| Object | Example | Role | Common Misconception |
| --- | --- | --- | --- |
| **Git repository** | `commerce/checkout-contracts` | Stores source, history, PRs, tests | Assuming having a repo means an installable package exists |
| **Git commit** | 40-char SHA | Pinpoints a code revision | Assuming identical SHAs always yield identical output bytes |
| **Build artifact** | `dist/index.js`, `bin/Release/...dll` | Compiler/bundler output | Pushing raw build files straight to a registry |
| **Package** | `checkout-contracts-1.4.0.tgz`, `Commerce.Contracts.1.4.0.nupkg`, `commerce_contracts-1.4.0-py3-none-any.whl` | Distributable unit containing files + metadata | Omitting license, README, dependencies, or runtime files |
| **Registry** | `npm.apkg.io/commerce/` | Stores and serves package versions | Publishing to a public registry by mistake |
| **Consumer** | `npm install`, `dotnet add package`, `pip install` | Downloads and uses the package | Installing a cached/old version while believing it is new |
| **Deployment** | Shipping an app to Test/Production | Changes running software | Mistaking package publishing for production deployment |

**Package release** means providing a package version for other projects to consume. **Application deployment** means rolling out an application version to an environment. Publishing a NuGet library does not mean .NET services using it are updated; consuming projects still have to bump the version, build/test, and deploy their own applications.

### Source-to-Consumer Flow Diagram

~~~mermaid
flowchart TD
    A["Feature branch, PR, review"] --> B["Merge into protected branch"]
    B --> C["Pipelines: tests + quality/security checks"]
    C --> D["Pack a single package version"]
    D --> E["Inspect files, metadata, SHA256"]
    E --> F{"Release approved?"}
    F -->|"No"| X["Do not publish"]
    F -->|"Yes"| G["Publish to target Bitbucket registry"]
    G --> H["Verify package/version and Source Pipeline"]
    H --> I["Consumer installs exact version"]
    I --> J["Consumer CI/PR verifies compatibility"]
    J --> K["Application may be deployed separately"]
~~~

A package may be a **source distribution**, **binary assembly**, or **JavaScript tarball**. This lesson focuses on identifying each workflow and its shared controls—not forcing learners to implement all three languages in one repository.

## 3. Quick Comparison: npm, NuGet, and PyPI

| Criterion | npm (JavaScript/TypeScript) | NuGet (.NET) | PyPI (Python) |
| --- | --- | --- | --- |
| Metadata file | `package.json` | `*.csproj` or `*.nuspec` | `pyproject.toml` |
| Example package name | `@commerce/checkout-contracts` | `Commerce.Checkout.Contracts` | `commerce-checkout-contracts` |
| Stable version | `1.4.0` | `1.4.0` | `1.4.0` |
| Prerelease version | `1.4.0-rc.1` | `1.4.0-rc.1` | `1.4.0rc1` |
| Pack command | `npm pack` (`npm publish` packs automatically) | `dotnet pack` / `nuget pack` | `python -m build` |
| Deliverable files | `*.tgz` (tarball) | `*.nupkg`, optional `*.snupkg` symbols | `*.whl` and `*.tar.gz` sdist |
| Pre-publish check | `npm pack --dry-run`, CI tests | `dotnet test`, inspect metadata/contents | `python -m twine check dist/*` |
| Upload to registry | `npm publish` | `dotnet nuget push` | `python -m twine upload` |
| Install/download | `npm install` / `npm ci` | `dotnet restore`, `dotnet add package` | `python -m pip install` |
| Public registry | `registry.npmjs.org` | `api.nuget.org/v3/index.json` | `pypi.org` |
| Bitbucket Cloud registry | `https://npm.apkg.io/<workspace>/` | `https://nuget.apkg.io/<workspace>/index.json` | `https://pypi.apkg.io/<workspace>` |
| Locking/reproducibility | `package-lock.json` / `npm ci` | `packages.lock.json` / locked restore when enabled | App/tool lockfiles; wheel/sdist under same version |
| Common mistakes | Mismatched `files`/`publishConfig` and dist-tags | Mismatched `PackageId`/TFM, symbols, feed source | Mismatched wheel/sdist, PEP 440, upload/index URL |

URLs with `<workspace>` are **templates**—substitute your actual workspace slug. **Never use real API tokens as examples** and never copy npm registry URLs for NuGet or PyPI. Exact CLI syntax depends on tool versions; check official links at the end.

## 4. Bitbucket Cloud Packages Eligibility in 2026

### 4.1. Features and Plan Eligibility

Per Atlassian, **Bitbucket Cloud Packages** is available to workspaces on **Standard or Premium** plans within plan quotas and billing terms. The Free plan does not carry the same Packages entitlement. Workspaces must be connected to an appropriate **Atlassian organization** to enable the service/billing.

As of the **December 2026** check date, Bitbucket Packages supports **container/OCI, Maven, npm, NuGet, and PyPI**. Atlassian launched npm/Maven first and added **NuGet/PyPI on 24/06/2026**. If the Packages menu is missing, check **plan, organization link, permissions, and feature availability** rather than assuming Bitbucket only supports Git.

### 4.2. Visibility Levels in the UI

- **Workspace → Packages:** browse packages across the workspace.
- **Project → Packages:** view packages associated with a project.
- **Repository → Packages:** view packages linked to the source repository.

**The registry namespace belongs to the workspace, while each individual package links to a repository**. Showing a package at the workspace level does not grant write/publish permissions to every member.

### 4.3. Private and Internal

| Property | Private | Internal |
| --- | --- | --- |
| Who can read/install? | Users with read access on the linked repository | **Workspace members** can read the package even without read access to the source repo |
| Who can publish? | Users with repo write permissions (and matching auth/scopes) | **Still** requires Write/Admin on the source repository |
| Exposes repo source to consumers? | Follows repo permissions | **Does not grant read access to source repo** |
| Purpose | Single-team dependencies | Workspace-wide internal shared libraries |
| Public on the Internet? | No | **No**; Internal does not mean Public |

Internal packages allow **sharing distributions without opening source code read permissions** across the workspace. Still inspect what is **inside the package**: consumers receive whatever contents are published.

### 4.4. Do Not Confuse Cloud with Data Center

The `*.apkg.io` endpoints, **Create → Package** menu, and `BITBUCKET_PACKAGES_*` variables in this lesson belong to **Bitbucket Cloud Packages**. **Bitbucket Data Center** does not automatically share the same Cloud package registry or Pipelines YAML syntax; Data Center teams typically integrate **Artifactory, Nexus, Azure Artifacts, GitLab Package Registry, or third-party registries** with Jenkins/Bamboo.

## 5. Creating the Right Package Type in Bitbucket Cloud

Creating the **package record** is a distinct prerequisite before pushing the first version to the native registry.

1. Sign in to Bitbucket Cloud and identify the **workspace** with Packages enabled.
2. In the navigation bar, select **Create → Package**.
3. Under **Package type**, pick **npm**, **NuGet**, or **PyPI** precisely.
4. Enter the **package name** matching project metadata; for npm, use a scope such as `@commerce/checkout-contracts`.
5. Choose the source repository in the **Repository** dropdown. This repo is where the package **inherits access permissions**.
6. Choose **Private** (safe default) or **Internal** when the library must be shared across the workspace.
7. Click **Create**.
8. Open **Packages** at the repository/workspace level to verify name, type, linked repository, and access mode.
9. Only then configure CLI tools for the right registry and publish a version.

**Permissions:** creating packages belongs to **Repository Admin** (and authorized workspace admins); users with only Write cannot create new packages by default, though they can publish **versions to an existing package**. Packages outside the pipeline's repository may require a separate Atlassian API token rather than relying on the default native token.

### Example Management Layout

~~~text
Workspace: commerce
  Repository: checkout-contracts
    Package type: npm
      Name: @commerce/checkout-contracts
      Access: Internal
      Versions: 1.3.0, 1.4.0

  Repository: payments-sdk-dotnet
    Package type: NuGet
      Name: Commerce.Payments.Client
      Access: Private
      Versions: 2.0.0, 2.1.0

  Repository: analytics-utils-python
    Package type: PyPI
      Name: commerce-analytics-utils
      Access: Internal
      Versions: 0.9.0, 1.0.0
~~~

Repo names, packages, versions, and workspaces are illustrative. **Never choose Internal** if binaries contain algorithms or data meant only for the owning team.

## 6. Publish Permissions and Packages Authentication

### 6.1. Permission Table

| Role on Linked Repository | Capabilities in Bitbucket Packages |
| --- | --- |
| **Admin** | Create new packages, manage/delete packages, publish per configuration |
| **Write** | Publish versions, delete package **versions** |
| **Read** | Read, install, download permitted Private packages |
| **Workspace member on Internal** | Read/install Internal packages per workspace access; **does not grant Write** |

**Deleting a version** differs from **deleting an entire package**. Each has a different blast radius for consumers and neither should be used as a "quick fix for a bad publish."

### 6.2. API Tokens When Working Locally

Atlassian instructs creating an **Atlassian API token with scopes** in account security settings:

~~~text
Read/install package:   read:package:bitbucket
Publish package:        write:package:bitbucket
                        (plus matching repository permissions)
~~~

Tokens from an Atlassian account carry user/email identity and scopes, **distinct from** Git SSH keys, webhook secrets, NuGet.org API keys, or npmjs.com access tokens. Configure credentials per **registry client** (npm, NuGet, Twine/uv/Poetry) instead of reusing tokens from unrelated providers.

### 6.3. Native Pipelines Authentication

In Bitbucket Cloud Pipelines, Atlassian provides two default environment variables:

~~~text
BITBUCKET_PACKAGES_USERNAME
BITBUCKET_PACKAGES_TOKEN
~~~

Both allow a pipeline to authenticate to **Bitbucket Packages**. Documentation specifies these credentials are **scoped to the same repository running the pipeline**; consuming or publishing packages linked to another repository requires separate authorized tokens per policy.

When a package version is published using native Pipelines authentication, Bitbucket can display a **Source Pipeline** link in the version details, showing which pipeline built/published the artifact. **Do not expect manual publishes with ordinary Atlassian API tokens to automatically gain that same provenance link.**

### 6.4. Token Protection Checklist

- Never commit tokens in `.npmrc`, `nuget.config`, `.pypirc`, `pyproject.toml`, or YAML.
- In CI, write **temporary configs outside the clone dir** when needed, set strict file permissions, and delete upon exit.
- Never use `set -x`, `echo $TOKEN`, `env` dumps, or upload entire home directories as artifacts.
- Never embed tokens into URLs pasted into tickets/logs; URLs with credentials get saved in shell history, proxies, or error messages.
- Never supply publish tokens to steps executing unreviewed PR code.
- Prefer native Pipelines credentials for **same-repo** packages, and scoped tokens for cross-repo access.
- Verify authorization at the **repository and package visibility** levels, not just token syntax.

## 7. Unified Standard Workflow Across All Three Ecosystems

### 7.1. Step-by-Step Comparison

| Step | npm | NuGet | PyPI |
| --- | --- | --- | --- |
| **1. Set version** | `package.json: version` | `Version/PackageVersion` | `pyproject.toml: version` |
| **2. Install/restore dependencies** | `npm ci` | `dotnet restore` | `python -m pip install` or equivalent tool |
| **3. Quality checks** | `npm test`, lint/typecheck | `dotnet test`, analyzers | `pytest`, lint/typecheck |
| **4. Build/pack** | `npm run build` then `npm pack` | `dotnet pack` | `python -m build` |
| **5. Inspect package** | `npm pack --dry-run`, tgz contents | Metadata/nupkg files and SHA256 | `twine check`, wheel/sdist, SHA256 |
| **6. Select target** | npm registry URL | NuGet `index.json` feed | PyPI-compatible upload endpoint |
| **7. Publish** | `npm publish` | `dotnet nuget push` | `twine upload` |
| **8. Post-verify** | `npm view`/install version | `dotnet restore` in test consumer | `pip install` in clean venv |
| **9. Trace** | Package, SHA, Source Pipeline | PackageId/Version, SHA, pipeline | Distribution/Version, SHA, pipeline |

**Never mix one language's build/pack output with another language's registry.** A `*.whl` cannot be uploaded to NuGet by renaming its extension, and a `*.nupkg` is not an npm tarball.

### 7.2. Pre-Publish Controls

1. **Trusted source:** release commit comes from a protected branch/tag; PR passed review and merge checks.
2. **Valid version:** unused for any other content; release notes and SemVer/PEP 440 align.
3. **Stable dependencies:** lockfiles/restores and build toolchains are controlled.
4. **Tests passed:** unit/integration tests, security/license scans per policy.
5. **Clean package contents:** contains runtime files, metadata, license; free of secrets, sensitive fixtures, caches, or `.env`.
6. **Right registry:** targets `*.apkg.io/<workspace>` for Bitbucket Packages, not public registries.
7. **Right permissions:** identity holds publish rights only for the intended package.
8. **Release record captured:** source SHA, pipeline run, package version, checksum/digest, and approver.

### 7.3. Fail Closed and Never "Fake Green"

If tests fail, dependencies are missing, checksums mismatch, the version already exists, or tokens are rejected, **never use `|| true` to swallow failures**. The publish step must **abort prior to writing** whenever any mandatory release condition is unmet.

## 8. npm: Identifying a Package from `package.json`

A JavaScript/TypeScript package typically has the structure:

~~~text
checkout-contracts/
  package.json
  package-lock.json
  src/
    index.ts
  dist/
    index.js
    index.d.ts
  README.md
  LICENSE
  bitbucket-pipelines.yml
~~~

### 8.1. Minimal Metadata

~~~json
{
  "name": "@commerce/checkout-contracts",
  "version": "1.4.0",
  "description": "Shared checkout API contracts",
  "main": "./dist/index.js",
  "types": "./dist/index.d.ts",
  "files": ["dist", "README.md", "LICENSE"],
  "scripts": {
    "build": "tsc -p tsconfig.build.json",
    "test": "node --test"
  },
  "publishConfig": {
    "registry": "https://npm.apkg.io/commerce/"
  }
}
~~~

This is an **illustrative configuration**, working only if the repo includes TypeScript, `tsconfig.build.json`, `src`, tests, and required dependencies. Do not copy it verbatim into uncompiled JavaScript packages without updating scripts.

**Field meanings:**

- `name` uses **@scope/package**, preventing collisions and grouping internal packages.
- `version` is the current SemVer; published name/version pairs must be treated as fixed.
- `main/types` point to runtime entry points and type declarations.
- `files` restricts tarball contents, reducing the chance of leaking `.env`/test fixtures.
- `publishConfig.registry` locks the **target registry** to avoid accidentally publishing to npmjs.com.

Never put `"private": true` in a package meant for publishing: npm uses that flag to **block publishing**. **Bitbucket Packages Private/Internal** is **registry-side access control**, unrelated to `private` inside `package.json`.

### 8.2. Inspecting and Packing Before Publishing

~~~bash
set -eu
npm ci
npm test
npm run build

# Preview files that will enter the tarball without contacting the registry.
npm pack --dry-run

# Create a local tarball to record evidence.
npm pack
sha256sum ./*.tgz
~~~

`npm pack --dry-run` catches **missing files or accidentally included secret files**. `npm pack` typically creates `<name>-<version>.tgz`, normalizing scoped names into valid filenames. **Inspect the manifest/file list rather than guessing exact tarball basenames.**

Never mistake `npm pack` for publishing: it only builds a local archive. `npm publish` is a **registry write command** requiring explicit authorization and approval.

### 8.3. Pre-Release Checks

| Situation | What to Check |
| --- | --- |
| `dist` exists in Git/build yet missing from package | `files`, `.npmignore`, lifecycle scripts, and pack file list |
| `main` points to a nonexistent file | `npm run build`, `npm pack --dry-run` |
| Package needs TypeScript types | `types` and `*.d.ts` present in tarball |
| Publishing to wrong registry | `publishConfig.registry`, `.npmrc`, and `--registry` flag |
| Version 1.4.0 already exists | Choose a new version; **never overwrite the old one** |
| Publishing a prerelease | `npm publish --tag next` or appropriate dist-tag |
| `postinstall` script present | Review impact on consumer CI; avoid arbitrary shell execution |
| Private package on npmjs.com vs. Bitbucket Private | Select registry and permission model **explicitly**; do not equate them |

## 9. npm in Bitbucket Packages: Auth and Publishing

Per Atlassian docs, the native npm endpoint has the form:

~~~text
https://npm.apkg.io/<workspace-slug>/
~~~

Locally, `.npmrc` typically maps:

~~~ini
@commerce:registry=https://npm.apkg.io/commerce/
//npm.apkg.io/commerce/:username=<atlassian-email>
//npm.apkg.io/commerce/:_password=<base64-of-Atlassian-API-token>
~~~

**This is a format template—never commit files containing the `_password` line.** Base64 **is not encryption**; anyone reading the base64 string can decode the token. In Pipelines, use the platform-provided `BITBUCKET_PACKAGES_*` variables.

### 9.1. Sample npm Pipeline Using Native Auth

This is a **manually triggered custom pipeline** in a sandbox repository; use it only to publish a package **already pre-created in Bitbucket** and linked to **the same repository** after admin release approval. It requires `npm test` and `npm run build` in `package.json`.

~~~yaml
image: node:24-bookworm

pipelines:
  custom:
    publish-npm:
      - step:
          name: Verify and publish npm
          script:
            - |
              set -eu
              test "$BITBUCKET_BRANCH" = "main"
              test -n "$BITBUCKET_PACKAGES_USERNAME"
              test -n "$BITBUCKET_PACKAGES_TOKEN"
              npm ci
              npm test
              npm run build
              npm pack --dry-run

              # Store auth outside the repo clone and delete on step exit.
              umask 077
              export NPM_CONFIG_USERCONFIG="$(mktemp)"
              trap 'rm -f "$NPM_CONFIG_USERCONFIG"' EXIT
              REGISTRY="https://npm.apkg.io/$BITBUCKET_WORKSPACE/"
              ENCODED_TOKEN="$(printf '%s' "$BITBUCKET_PACKAGES_TOKEN" | base64 | tr -d '\r\n')"
              printf '@commerce:registry=%s\n' "$REGISTRY" > "$NPM_CONFIG_USERCONFIG"
              printf '//npm.apkg.io/%s/:username=%s\n' "$BITBUCKET_WORKSPACE" "$BITBUCKET_PACKAGES_USERNAME" >> "$NPM_CONFIG_USERCONFIG"
              printf '//npm.apkg.io/%s/:_password=%s\n' "$BITBUCKET_WORKSPACE" "$ENCODED_TOKEN" >> "$NPM_CONFIG_USERCONFIG"

              # REAL WRITE ACTION: run only after sandbox approval.
              npm publish --registry "$REGISTRY"
              npm view "@commerce/checkout-contracts" version --registry "$REGISTRY"
~~~

**Important limitations:**

- Here, `@commerce` is a **hardcoded** scope that must match `name` in `package.json`. If your workspace or npm scope differs, update both the mapping and metadata consistently.
- `NPM_CONFIG_USERCONFIG` points to a temporary user config **outside the clone directory**, preventing secrets from entering Git artifacts. Never enable shell tracing while writing tokens.
- Bitbucket Packages requires the **package record to already exist** with matching name/repository/access.
- `npm view ... version` is only a post-publish smoke check; to confirm **the exact published version**, check `name@version` explicitly and install from a clean project.
- `npm publish` can trigger **npm lifecycle scripts**; review scripts, dependencies, and source branches before granting permissions.
- `test "$BITBUCKET_BRANCH" = "main"` is an extra guard, **not a substitute for branch restrictions or release approvals**; custom pipelines can be started from the UI by authorized users.

### 9.2. Distinguishing npm `dist-tag` from Package Version

~~~text
@commerce/checkout-contracts@1.4.0
  immutable version 1.4.0

latest  -> 1.4.0
next    -> 1.5.0-rc.1
~~~

Dist-tags like `latest` and `next` are **mutable labels pointing to versions**, not separate package binaries. Reassigning a dist-tag causes consumers running `npm install @commerce/checkout-contracts@latest` to download a different version even without publishing a new tarball.

For prereleases, explicitly pass `npm publish --tag next`. Never attach `--tag latest` to a test release just to "check publishing."

## 10. NuGet: Identifying a Package from `*.csproj`

NuGet serves .NET libraries/SDKs and tool packages. In SDK-style projects, metadata typically resides in `.csproj`:

~~~xml
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net8.0</TargetFramework>
    <PackageId>Commerce.Checkout.Contracts</PackageId>
    <Version>1.4.0</Version>
    <Authors>Commerce Team</Authors>
    <Description>Shared contracts for checkout services</Description>
    <PackageReadmeFile>README.md</PackageReadmeFile>
    <RepositoryType>git</RepositoryType>
    <RepositoryUrl>https://bitbucket.org/commerce/checkout-contracts-dotnet</RepositoryUrl>
  </PropertyGroup>
  <ItemGroup>
    <None Include="README.md" Pack="true" PackagePath="\" />
  </ItemGroup>
</Project>
~~~

This is a **project template**, not a pre-built solution with compilable code. Replace `net8.0` with your supported target framework; verify **TFM compatibility** with consumers, dependency metadata, license/README, and symbols.

### 10.1. Field Meanings

- `PackageId` is the name consumers add to `PackageReference`.
- `Version` or `PackageVersion` is the package version, not a Git branch name.
- `TargetFramework` specifies the .NET runtime target the assembly builds against.
- `Authors`, `Description`, and `RepositoryUrl` document package provenance for consumers.
- `PackageReadmeFile` points to a README file **included inside the package**, not merely sitting in the repository.
- `*.nupkg` holds assemblies and metadata; `*.snupkg` (if generated) holds debug symbols/source links, **not the primary library**.

### 10.2. Restore, Test, Then Pack

~~~bash
set -eu

# Replace filenames with actual project files in your repository.
dotnet restore src/Commerce.Checkout.Contracts/Commerce.Checkout.Contracts.csproj
dotnet build src/Commerce.Checkout.Contracts/Commerce.Checkout.Contracts.csproj \
  --configuration Release --no-restore

# Replace test project with your actual test suite.
dotnet test tests/Commerce.Checkout.Contracts.Tests/Commerce.Checkout.Contracts.Tests.csproj \
  --configuration Release

# Pack only the tested library, not the entire solution indiscriminately.
dotnet pack src/Commerce.Checkout.Contracts/Commerce.Checkout.Contracts.csproj \
  --configuration Release --no-build --output dist

test -f dist/Commerce.Checkout.Contracts.1.4.0.nupkg
sha256sum dist/Commerce.Checkout.Contracts.1.4.0.nupkg
~~~

**Note:** if build and test use different compiler flags, standardize Release/target/version settings across commands. Using `dotnet restore --locked-mode` requires a properly generated/maintained `packages.lock.json`; do not add that flag to projects lacking NuGet lockfiles and expect builds to pass.

### 10.3. What to Verify Inside `.nupkg`

| Check | Purpose |
| --- | --- |
| Exact `PackageId`/`Version` | Consumers do not pull the wrong product/version |
| TFM and assemblies | Package matches target .NET applications |
| Dependencies | No missing `PackageReference` or framework dependencies |
| README/license | Distributable metadata meets policy |
| Symbols/source link | Debug/traceability support when required by policy |
| SHA-256 of `.nupkg` | Ties package bytes to the release record |
| Publish only needed `.nupkg` | Avoid accidentally pushing `*.snupkg` to unsupported feeds |

**`dotnet pack` only creates local files.** `dotnet nuget push` performs the actual publish.

## 11. NuGet in Bitbucket Packages: Feeds and Publishing

Endpoint per Atlassian documentation:

~~~text
https://nuget.apkg.io/<workspace-slug>/index.json
~~~

This is a **NuGet v3 service index/feed URL**, not an npm or PyPI URL.

### 11.1. `nuget.config` to Select the Feed

Template containing **only the source URL** (no password):

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="bitbucket" value="https://nuget.apkg.io/commerce/index.json" />
  </packageSources>
</configuration>
~~~

Config files holding credentials like `ClearTextPassword` are **secrets**; never commit them. `<clear />` prevents accidentally using machine-level feeds, though it can disable public NuGet package restores. In real consumer projects, design **controlled public/private source mappings**.

### 11.2. CLI Publish After Configuring Auth

Atlassian documents:

~~~bash
# REAL WRITE ACTION. Execute only once package/version/feed are approved.
dotnet nuget push "dist/Commerce.Checkout.Contracts.1.4.0.nupkg" \
  --source "bitbucket" \
  --api-key "$BITBUCKET_PACKAGES_TOKEN"
~~~

This assumes source `bitbucket` is already configured with `nuget.apkg.io/.../index.json` and a valid identity; use the built-in token only when publishing packages owned by **the repository running Pipelines**. **Never accidentally pass API keys to nuget.org** by omitting `--source`.

**Operational warning:** `--api-key` places the secret into process arguments, potentially observable on the host/logs depending on runtime. On supported NuGet/.NET SDK versions, consider **`NUGET_API_KEY` environment variables** or organization-vetted credential providers; never echo tokens, run `set -x`, or share diagnostics containing secrets.

### 11.3. Pattern for Temporary Configs in CI

~~~bash
set -eu
test -n "$BITBUCKET_PACKAGES_USERNAME"
test -n "$BITBUCKET_PACKAGES_TOKEN"

# Temporary config stays OUTSIDE source/CI artifact directories.
umask 077
NUGET_CFG="$(mktemp)"
trap 'rm -f "$NUGET_CFG"' EXIT
printf '%s\n' '<?xml version="1.0" encoding="utf-8"?>' \
  '<configuration><packageSources /></configuration>' > "$NUGET_CFG"

# add source writes credentials into the temp file. Never log this file.
dotnet nuget add source \
  "https://nuget.apkg.io/$BITBUCKET_WORKSPACE/index.json" \
  --name bitbucket \
  --username "$BITBUCKET_PACKAGES_USERNAME" \
  --password "$BITBUCKET_PACKAGES_TOKEN" \
  --store-password-in-clear-text \
  --configfile "$NUGET_CFG"

# Uses nupkg tested and packed in prior steps.
# REAL WRITE: do not run against real repos just to test syntax.
dotnet nuget push "dist/Commerce.Checkout.Contracts.1.4.0.nupkg" \
  --source bitbucket \
  --api-key "$BITBUCKET_PACKAGES_TOKEN" \
  --configfile "$NUGET_CFG"
~~~

This is an **illustrative Linux-container pattern using the dotnet CLI**, not a universal runbook. Verify your actual CLI/.NET SDK version, repo permissions, and registry behavior; **`ClearTextPassword` is acceptable only inside a restricted temp file deleted on exit**, never committed to Git. After publishing, install the package in a **test consumer project** to verify the feed serves the right contents.

### 11.4. NuGet Versions and Symbols

NuGet differs from npm in several ways:

- Package names typically look like `Company.Product.Component`, without `@scope/name` syntax.
- Stable versions look like `1.4.0` and prereleases like `1.5.0-rc.1`, not PEP 440's `1.5.0rc1`.
- `.nupkg` is the main package; `.snupkg` serves symbols/source debugging if built and supported by the feed.
- NuGet feeds may require `nuget.config`, `packageSources`, `packageSourceCredentials`, or credential providers.
- Every new `PackageReference` must be restored/built/tested in a **consuming project**, rather than trusting file upload alone.

## 12. PyPI: Identifying Source Distributions and Wheels

In Python, a **distribution package** name differs from its import module name. For example, distribution `commerce-analytics-utils` may be imported as `commerce_analytics`. Distribution names undergo **normalization** (`-`/`_`/`.` rules), so check naming to prevent collisions or typosquatting.

### 12.1. Python Project Structure

~~~text
analytics-utils/
  pyproject.toml
  README.md
  LICENSE
  src/
    commerce_analytics/
      __init__.py
      helpers.py
  tests/
    test_helpers.py
  bitbucket-pipelines.yml
~~~

### 12.2. PEP 621 Metadata and Build Backend

~~~toml
[build-system]
requires = ["hatchling>=1,<2"]
build-backend = "hatchling.build"

[project]
name = "commerce-analytics-utils"
version = "1.4.0"
description = "Internal analytics helpers"
readme = "README.md"
requires-python = ">=3.10"
dependencies = []

[project.urls]
Repository = "https://bitbucket.org/commerce/analytics-utils"
~~~

**This is sample metadata**, not an existing project. With Hatchling, ensure **package discovery/paths** match actual directories in `src`; if distribution and module names differ, explicitly configure build targets per backend. Organizations may choose setuptools, Flit, Hatchling, Poetry, or uv.

### 12.3. Building Wheels and Sdists

~~~bash
set -eu
python -m pip install --upgrade build twine pytest
python -m pytest

# Build source distribution (.tar.gz) and wheel (.whl).
python -m build
python -m twine check dist/*
sha256sum dist/*
~~~

In production CI, **pin build/test tool versions** and control dependency resolution; `--upgrade` here helps learn syntax, not reproducible release standards. Projects with native extensions require wheels built for specific **Python ABI / OS / CPU architectures** rather than assuming universal `py3-none-any.whl` compatibility.

### 12.4. Two Distribution Files

| File | Nature | How Consumers Install It |
| --- | --- | --- |
| `commerce_analytics_utils-1.4.0.tar.gz` | **sdist**: source distribution (built on consumer machine if needed) | `pip`/build backend compiles a wheel during install |
| `commerce_analytics_utils-1.4.0-py3-none-any.whl` | **wheel**: ready-to-install pure-Python distribution | `pip` unpacks/installs the wheel directly |

**Exact filenames depend on normalization rules and build backends**; never hardcode guesses. `twine check` validates distribution metadata/README formatting; it **does not replace unit/security tests** or prove native wheel portability.

### 12.5. PyPI Versioning Under PEP 440

Example expressing "1.5 release candidate 1":

~~~text
npm/NuGet:  1.5.0-rc.1
PyPI:       1.5.0rc1
~~~

Python follows **PEP 440** for version ordering and normalization; never copy npm SemVer strings verbatim expecting PyPI to interpret all variants identically. Validate with `packaging.version` or standard tooling and keep package metadata, Git tags, and release notes consistent.

## 13. PyPI in Bitbucket Packages: Secure Uploads

Bitbucket endpoint:

~~~text
https://pypi.apkg.io/<workspace-slug>
~~~

Atlassian lists **twine**, **pip**, **uv**, and **Poetry** as supported clients for the PyPI registry. When publishing, `.pypirc` can define a Bitbucket registry section; **never store real plaintext tokens in committed files**.

### 13.1. Explanatory `.pypirc` Template

~~~ini
[distutils]
index-servers =
    bitbucket

[bitbucket]
repository = https://pypi.apkg.io/commerce
username = <atlassian-email>
password = <atlassian-api-token>
~~~

In CI, prefer **Twine environment variables** or a secure temporary file instead of writing real `<atlassian-api-token>` values in the repo. **The registry upload URL is not pypi.org**; never run bare `twine upload dist/*` when targeting Bitbucket, because the default sends packages to **public PyPI**.

### 13.2. Publishing with Twine and Native Pipelines Credentials

~~~bash
set -eu
test -n "$BITBUCKET_PACKAGES_USERNAME"
test -n "$BITBUCKET_PACKAGES_TOKEN"
test -d dist

python -m twine check dist/*
sha256sum dist/*

# Environment variables natively read by Twine, avoiding .pypirc with tokens.
export TWINE_USERNAME="$BITBUCKET_PACKAGES_USERNAME"
export TWINE_PASSWORD="$BITBUCKET_PACKAGES_TOKEN"

# REAL WRITE: publish only after approval to Bitbucket, never pypi.org.
python -m twine upload \
  --repository-url "https://pypi.apkg.io/$BITBUCKET_WORKSPACE" \
  dist/*
~~~

This assumes `dist/` holds **only the verified version**. Never pass `dist/*` if old builds remain in `dist/`; clean `dist/` before building or pass explicit filenames. `TWINE_PASSWORD` remains a runtime secret—never echo or log it.

### 13.3. Do Not Confuse Bitbucket PyPI with TestPyPI or Public PyPI

| Target | Primary URL | When to Use? |
| --- | --- | --- |
| **Bitbucket Packages PyPI** | `pypi.apkg.io/<workspace>` | Internal libraries linked to Bitbucket repositories |
| **Public PyPI** | `pypi.org` / `upload.pypi.org` | Public open-source packages |
| **TestPyPI** | `test.pypi.org` | Testing public publishing before hitting real PyPI |

**PyPI Trusted Publishing** uses OIDC with **PyPI-supported CI providers**; do not assume Bitbucket Pipelines is an accepted PyPI trusted publisher automatically. For Bitbucket's native registry, use Atlassian's documented `BITBUCKET_PACKAGES_*` mechanism; for **pypi.org**, configure tokens/Trusted Publishing per provider rules.

### 13.4. Smoke-Testing Package Installation in a Clean Environment

A Python project consuming the package:

~~~bash
python -m venv .venv
. .venv/bin/activate

# AUTH AND BITBUCKET INDEX CONFIGURED SECURELY in test environment.
python -m pip install "commerce-analytics-utils==1.4.0"
python -m pip show commerce-analytics-utils
python -c "import commerce_analytics; print('import ok')"
~~~

This `pip install` assumes index/auth are already configured to pull the Private/Internal package; otherwise `pip` may hit **public PyPI** or fail. **Never embed tokens in CLI flags or `requirements.txt`.**

## 14. Targeting the Right Registry to Avoid Leaking Packages

### 14.1. "Publish Succeeded" Does Not Prove It Landed in the Right Place

| If You Run... | Default Target That May Be Picked | Risk |
| --- | --- | --- |
| `npm publish` without config | Default npm registry, usually npmjs.com | Internal library leaked publicly |
| `dotnet nuget push` without `--source` | Default NuGet source/config | Published to wrong feed or auth error |
| `twine upload dist/*` without `--repository(-url)` | Public PyPI by Twine default | Accidentally published publicly |
| `pip install` without verifying `index-url` | Public PyPI | Dependency confusion on matching names |

**Before transmitting data**, print the **token-free registry URL** and confirm hostname, workspace slug, and package name/version. Require code review on publish configs and enforce exact hostnames in release scripts; sending valid tokens or proprietary code to the wrong server is a serious incident.

### 14.2. Dependency Confusion

A system configured with both a private registry and public fallback can install an **identically named package from the wrong registry** if resolver priority is ambiguous. This is especially dangerous for internal packages with generic names.

Countermeasures:

- Use scoped npm names with explicit registry mappings.
- Use NuGet `packageSourceMapping` or approved-source policies.
- In Python, specify explicit indexes per dependency/tool; consider `explicit` sources in uv/Poetry.
- Pin versions/hashes/lockfiles per tooling support.
- Never allow CI to silently prefer public packages over identically named internal packages.
- Verify **download URLs/sources** during initial consumer setup.

### 14.3. Private/Internal Is a Security Decision

Internal allows workspace members to install **binaries/sdists/tarballs** even without reading the Git repo. If an sdist bundles proprietary source code or an npm tarball includes source maps, Internal still exposes those contents. **Reviewing package contents means reviewing everything consumers receive**, not just repository permissions.

## 15. Versioning and Release Workflows

### 15.1. SemVer and PEP 440

Examples of changes:

| Change Type | npm/NuGet Example | PyPI Example | Interpretation |
| --- | --- | --- | --- |
| Backward-compatible bugfix | `1.4.1` | `1.4.1` | Patch |
| Backward-compatible API addition | `1.5.0` | `1.5.0` | Minor |
| Incompatible change | `2.0.0` | `2.0.0` | Major |
| Pre-release candidate | `2.0.0-rc.1` | `2.0.0rc1` | Prerelease |
| Python dev build | No single universal rule | `2.0.0.dev1` | Dev release under PEP 440 |

**SemVer is a versioning policy**; it cannot guarantee compatibility unless the team tests API contracts. Changes to JSON schemas, CLI behavior, dependencies, or supported Python versions can all be breaking changes even if the code compiles cleanly.

### 15.2. Where Does the Version Live?

~~~text
npm:
  package.json → version

NuGet:
  .csproj → Version or PackageVersion

PyPI:
  pyproject.toml → project.version
  (or backend dynamic version, per config)
~~~

If Git tag `v1.5.0` disagrees with package metadata `1.4.0`, the pipeline should **halt before publishing**. A Git tag is a source milestone; **it does not validate package metadata automatically**.

### 15.3. Release Candidates and "latest"

For npm, use `--tag next` on `1.5.0-rc.1` so default consumers do not unintentionally pull prereleases. For NuGet and PyPI, prereleases are distinguished by version ordering and consumer flags, without an exact equivalent to npm's `latest` dist-tag.

### 15.4. Versions Should Never Be Overwritten

A published package name/version should be treated as a **fixed release identity**. If something is wrong:

1. Investigate the published package and impacted consumers.
2. Fix the code and publish a **new version** with test evidence.
3. Deprecate/unlist/yank where supported by the registry and policy rather than overwriting the same version.
4. Record the incident in release notes and audit logs.

On public npm, published name/version pairs **cannot be reused even after unpublishing** per npm docs; Bitbucket Packages supports version deletion, yet **do not infer public npm reuse rules across every registry**. Safe release engineering always bumps the version whenever bytes differ.

## 16. Linking Packages to Source Commits and Pipelines

### 16.1. Recommended Release Manifest

A team-managed release evidence file might record:

~~~json
{
  "workspace": "commerce",
  "repository": "checkout-contracts",
  "source_commit": "1111111111111111111111111111111111111111",
  "pipeline_build_number": 841,
  "package_type": "npm",
  "package_name": "@commerce/checkout-contracts",
  "package_version": "1.4.0",
  "registry": "https://npm.apkg.io/commerce/",
  "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "test_result": "PASSED",
  "release_approval": "CHG-2026-041"
}
~~~

This is an **illustrative example, not a standard Bitbucket API payload**. Actual repo/commit/digest values must come from the **pipeline and built bytes**, and `test_result`/`release_approval` from trusted authoritative sources. Never let contributors edit a JSON file to `PASSED` and treat that as a security gate.

### 16.2. Available Source Variables

~~~text
BITBUCKET_WORKSPACE
BITBUCKET_REPO_SLUG
BITBUCKET_COMMIT
BITBUCKET_BUILD_NUMBER
BITBUCKET_PIPELINE_UUID   (when provided at runtime)
~~~

`BITBUCKET_COMMIT` is the revision that triggered the pipeline, and `BITBUCKET_BUILD_NUMBER` is the build count. The **Source Pipeline link** in Packages helps open CI logs, yet to prove exact bytes, always record the **checksum/digest of the published file** alongside package/version metadata.

### 16.3. Inspecting Source Pipeline in the UI

1. Open **Packages** at the workspace, project, or repository level.
2. Select the published package, then select the **version** to inspect.
3. Review package type, name, version, timestamp, and publisher identity.
4. If published via native Pipelines credentials, look for **Source Pipeline**.
5. Open that pipeline and verify **repository, branch/commit SHA, test/build steps, and release gates**.
6. Cross-check package version and checksum from the release manifest against consumer installation.

Never treat "Package has a Source Pipeline link" as certification that all vulnerability checks passed; a misconfigured pipeline can publish **even if a script skipped tests**. Testing, branch protections, and publish authorization must stand independently of the link.

## 17. Bitbucket Pipelines: Separating PR Checks from Release Publishing

### 17.1. Never Publish from Every PR

Structural example:

~~~yaml
image: node:24-bookworm

pipelines:
  pull-requests:
    '**':
      - step:
          name: Validate package content on PR
          script:
            - npm ci
            - npm test
            - npm run build
            - npm pack --dry-run

  custom:
    publish-npm:
      - step:
          name: Authorized npm release
          script:
            - echo "Use the guarded native-auth publish script from section 9"
~~~

This is a **structural skeleton**; the custom step with `echo` does not publish. PR branches **do not need publish tokens** to run pack/dry-run. Release custom pipelines must **run only from approved commits**, protected by permissions/branch restrictions, with real scripts checking every precondition.

### 17.2. Why Not Rely Solely on `tags: 'v*'`?

Tag `v1.4.0` is a convenient trigger, yet if users can create tags on unreviewed commits, an automated tag pipeline could publish unverified packages.

Stronger controls:

- Restrict who can create/modify release tags; prefer signed/protected tags where supported.
- Verify the tag points to a valid commit on a protected release branch.
- Compare tag version against `package.json`/`.csproj`/`pyproject.toml`.
- Re-run tests/pack or verify the **exact already-tested artifact**.
- Require approvals/permissions before actual publishing.
- Avoid letting release jobs push tags back to the repository unless guarded against build loops.

### 17.3. Build Once and Pass the Artifact

In multi-step pipelines, pass the **exact verified tarball/nupkg/wheel/sdist** as a shared artifact into the publish step rather than rebuilding during publish:

~~~text
Step 1: Build + Test + Pack
  → package files + checksum + metadata

Step 2: Approve / manual publish
  → verify checksum and release identity
  → upload the exact verified package file

Step 3: Consumer smoke test
  → install exact registry/version in a clean environment
~~~

Note: `npm publish` by default **repacks the directory**, so if you need the **exact same tarball bytes**, pass the **tarball created by `npm pack`** (`npm publish <tarball-file>`) where supported by npm. NuGet `dotnet nuget push` uploads the exact `.nupkg`; Twine uploads exact `dist/*.whl`/`*.tar.gz`. Recognizing this difference matters in strict release pipelines.

**Pipelines shared artifacts** are temporary step-transfer storage with an expiration window; never use them as a long-term package store instead of a registry.

## 18. Package Publishing and CI/CD Differ from Application Deployment

### 18.1. Library Flow

~~~text
Library PR → Merge → Build/test → Package v1.4.0 → Publish registry
                                      ↓
                              Consumer selects v1.4.0
                                      ↓
                         Consumer builds/tests via PR
                                      ↓
                          Separate application deployment
~~~

Publishing a **new package version** does not automatically edit `package-lock.json`, `PackageReference`, or `requirements.txt` in consuming repositories. Dependency updates/automation still require review and CI.

### 18.2. Impact on Merge Checks

- CI verifying PR package contents/tests supplies a **build status** supporting code review.
- **Merge checks** on Bitbucket Cloud evaluate approvals, tasks, build statuses, etc., depending on plan and settings.
- Free/Standard may only warn on built-in checks; Premium enforcement must be enabled to block merges when checks fail.
- A successful publish pipeline **is not** proof a PR was reviewed or that consumer apps deployed.
- Never use package publish permissions to bypass branch restrictions or force-merge PRs.

### 18.3. Runners and Third-Party Registries

Pipelines can run on Atlassian infrastructure or self-hosted runners. For runners:

- **Linux Docker** runners work well with Node/.NET/Python build images.
- **Linux Shell / Windows / macOS shell** runners require host-installed tools and careful state cleanup.
- Runners can access internal networks; never expose production registry credentials to unreviewed PRs.
- Native Packages credentials remain **repository-scoped**; labeling a runner `pool.release` **does not grant publish rights to other repositories' packages**.
- When publishing to **npmjs.com/nuget.org/pypi.org**, use provider-specific credentials and workflows rather than treating Bitbucket Packages tokens as public registry tokens.

## 19. Consuming Packages and Post-Publish Verification

A successful publish is incomplete if files are missing or consumers cannot restore. Run smoke tests in a **clean environment**:

### 19.1. npm Consumer

~~~bash
# Scoped registry + auth configured securely.
npm view "@commerce/checkout-contracts@1.4.0" version \
  --registry "https://npm.apkg.io/commerce/"

# Inside a consumer test project declaring the dependency:
npm ci
npm test
~~~

If `npm ci` resolves from an old lockfile, update the lockfile intentionally in a consumer PR—never edit cached package versions and assume `npm ci` pulled the new build.

### 19.2. NuGet Consumer

~~~bash
# Inside a sandbox project with Bitbucket source/credentials configured.
dotnet add src/ConsumerApp/ConsumerApp.csproj package \
  Commerce.Checkout.Contracts --version 1.4.0 --source bitbucket
dotnet restore src/ConsumerApp/ConsumerApp.csproj
dotnet test tests/ConsumerApp.Tests/ConsumerApp.Tests.csproj
~~~

Project names are illustrative. If using Central Package Management or locked restores, update `Directory.Packages.props`/lockfiles properly rather than creating duplicate package references.

### 19.3. PyPI Consumer

~~~bash
# Inside a test venv configured with Bitbucket PyPI index/auth.
python -m pip install "commerce-analytics-utils==1.4.0"
python -m pip show commerce-analytics-utils
python -c "import commerce_analytics; print('OK')"
~~~

**Do not automatically assume the package came from Bitbucket** merely because `pip install` succeeded. Check resolved index/download URLs and metadata to rule out dependency confusion.

### 19.4. Post-Verification Evidence

| Check | Evidence |
| --- | --- |
| Right registry | `*.apkg.io/<workspace>` URL in sanitized logs/configs |
| Right package | Name / PackageId / distribution name |
| Right version | Metadata + package listing |
| Right bytes | Hash/checksum/trusted release record |
| Right pipeline | Source Pipeline link or release audit |
| Consumer installs cleanly | `npm ci` / `dotnet restore` / `pip install` succeeds |
| API compatibility | Consumer tests/contract checks pass |

## 20. Lifecycle Management: Versioning, Deletion, Deprecation, and Costs

### 20.1. New Version Instead of Overwrite

In controlled releasing, each version must represent **traceable content**. If `1.4.0` has bad bytes, the safe path is **releasing `1.4.1`** while alerting consumers of `1.4.0`. Direct deletion can break uncached older builds or restoring environments.

### 20.2. Deletion in Bitbucket Cloud

Per Atlassian documentation:

- Users with **repository Write/Admin** can delete a **package version**.
- **Repository Admins** can delete an **entire package** and all its versions.
- Once deleted, consumers can no longer download that version; storage may be reclaimed afterward.
- For Private/Internal packages, changing visibility also requires authorized admins.

**Never automate version deletion on every HTTP 409 publish conflict.** Assess impact, usage records, replacement plans, and policy approvals first.

### 20.3. Storage and Network Billing

Atlassian meters **Packages Storage** in stored GB and **Packages Network** in outbound GB (downloads/egress). Frequent CI downloads or unbounded version proliferation can raise bills even when the Git repository itself is small.

As of **December 2026** plan/usage info, Standard/Premium include base allowances and overage pricing; exact figures can change. Inspect **Workspace settings / Organization billing → Usage/Meters** and define retention policies before auto-publishing every commit.

### 20.4. Repository and Workspace Deletion

Atlassian notes that deleting a **repository or workspace** renders linked packages **inaccessible**; data may persist in the system for up to **30 days** under deletion policies, with differing billing rules. **Never treat the package registry as a long-term store independent of its source repository/workspace** when planning business continuity.

## 21. Software Supply-Chain Security

### 21.1. Where Can Attacks Occur?

~~~mermaid
flowchart LR
    S["Source + PR"] --> C["CI runner + dependencies"]
    C --> P["Pack + signing"]
    P --> R["Package registry"]
    R --> I["Consumer installs"]
    I --> A["Application release"]
    S -. "unreviewed change" .-> C
    C -. "compromised dependency/runner" .-> P
    P -. "secret in package" .-> R
    R -. "wrong registry/version" .-> I
~~~

### 21.2. Essential Safeguards

1. **Branch/PR protection:** release sources pass review; required CI runs per plan/configuration.
2. **Dependency hygiene:** lockfiles, allowed registries, scanners, SBOMs, and license compliance.
3. **Release identity:** source commit, pipeline UUID, package version, SHA256/digest, and signing/attestation where required.
4. **Registry permissions:** Admin creates/deletes, Write publishes, Read consumes; tightly scoped tokens.
5. **No secrets in packages:** check `npm pack --dry-run`, inspect `.nupkg`/wheels/sdists, audit config files.
6. **Least-privilege runners:** never expose production credentials to untrusted PR pipelines.
7. **Package integrity:** verify consumer downloads/hashes/signatures per tools and trusted sources.
8. **Auditing:** track who published, which pipeline, which artifact, which version, which commit, and any incidents.

### 21.3. Artifact Provenance Differs from a Source Pipeline Link

A pipeline link proves **Bitbucket observed that workflow publish that version**. It does not prove the pipeline ran on a trusted host, all unit/integration tests passed, or the artifact wasn't altered before upload. For sensitive releases, add:

- SHA-256 of `.tgz/.nupkg/.whl/.tar.gz` right after packing.
- Quality/security check results bound to the **exact revision and artifact**.
- CI/release approval identities that PR authors cannot spoof.
- Immutable audit records or cryptographic signatures per policy.

## 22. Package Workflow Test Matrix

| Scenario | Expected Result |
| --- | --- |
| npm `package.json` is `1.4.0` while tag is `v1.5.0` | **BLOCK**; align version and tag |
| npm pack missing `dist/index.js` | **BLOCK** before publishing |
| NuGet `PackageId` differs from pre-created Bitbucket package | **BLOCK**; check metadata |
| NuGet builds `.snupkg` yet feed doesn't support it | Do not push symbols package inadvertently |
| Python wheel lacks importable module | **BLOCK** on smoke test |
| PyPI version `1.4.0-rc.1` violates PEP 440 policy | Normalize version and validate prior to publish |
| Registry URL points to npmjs.com instead of Bitbucket | **BLOCK**; transmit neither contents nor tokens |
| Local Atlassian API token lacks `write:package:bitbucket` | Halt; request properly scoped credentials |
| Native Pipelines token tries writing another repo's package | Halt; use separately authorized token/scopes |
| Private package accessed by consumer lacking repo read | Install denied; do not share tokens broadly |
| Internal package within same workspace | Workspace member can read; cannot auto-publish |
| Pipeline tests fail | **Do not publish** |
| Version already exists with different digest | **Do not overwrite**; investigate / bump version |
| Publish times out with unknown outcome | Query registry/name/version/checksum before retrying |
| Pipeline rerun on same commit/build | Must not publish a different binary under the same version |
| npm prerelease tagged `latest` | Fix dist-tag policy; assess consumer impact |
| Consumer installs identically named package from public index | **BLOCK dependency confusion**; fix source mapping |
| Source Pipeline link missing | Check whether native auth or external token was used; never fabricate evidence |
| Deleting a version still in active consumer use | Halt; review impact and migrate releases first |

## 23. Common Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Packages menu missing | Free workspace, unlinked org, permissions, or rollout | Check Standard/Premium plan, organization, and admin |
| Create Package rejected | Lacks Repository Admin | Ask admin to create record; never bypass |
| `npm publish` returns 401/403 | Bad `.npmrc` auth, token/scopes, or repo permissions | Check hostname/workspace/scope, native vs. API token |
| npm warns `private` | `package.json` has `"private": true` | Check intent: publishable packages need controlled removal |
| npm publishes to npmjs | Misconfigured `publishConfig`/`.npmrc`/flags | Block; verify target registry prior to write commands |
| npm tarball missing code | `files`, `.npmignore`, or build didn't run | Run `npm pack --dry-run` and check `dist` |
| npm version already used | Name/version already published | Bump to a new version; never overwrite |
| npm prerelease became `latest` | Default dist-tag or wrong flags | Use `--tag next` and enforce tag policies |
| `dotnet pack` produces no `.nupkg` | Wrong project, SDK, `IsPackable`, or build failed | Check `.csproj`, SDK, and output path |
| NuGet `PackageId`/version mismatch | Build metadata differs from release record | Align version from authoritative source |
| NuGet 401 on feed | Missing source/credentials or bad token | Check temp `nuget.config`, source URL, scopes |
| NuGet pushes to nuget.org | Default source/alias wrong | Pass `--source bitbucket` and verify URL |
| NuGet restore missing dependencies | `<clear />` removed required public feeds | Design controlled source mappings |
| Python `No module named build` | Missing build backend/tool | Pin/install `build` in CI |
| `twine check` fails | Invalid README/metadata | Fix `pyproject.toml`, rebuild unpublished version |
| Twine uploads to public PyPI | Forgot `--repository-url` | Abort immediately; run leak/exposure response if uploaded |
| Python wheel installs yet import fails | Bad package discovery, missing files | Test in clean venv and inspect wheel contents |
| Invalid PEP 440 version | Copied npm SemVer prerelease directly to Python | Use `1.5.0rc1` and PEP 440 rules |
| Consumer installs public package instead of internal | Ambiguous index config/mapping/lockfile | Enforce explicit registries and inspect download URLs |
| Consumer fails to install Internal | Non-workspace member or missing read token | Verify visibility and identity |
| Native Pipelines publish lacks Source Pipeline | Didn't use native auth or UI metadata lag | Check version details, pipeline logs, and current docs |
| Publish times out then retry returns conflict | First attempt actually succeeded | Query package/version/digest before retrying |
| CI logs leak tokens or configs | `env` echo, shell trace, uploaded config files | Revoke/rotate, redact, and audit |
| Storage/network usage spikes | Publishing on every commit or repeated uncached pulls | Tighten triggers, retention, and caching strategy |
| Repo deleted, packages unpullable | Packages are linked to repository | Plan migration; never assume registry is independent |

### Diagnostic Order

1. **Registry type:** npm, NuGet, or PyPI? Was the exact package record created?
2. **Workspace/repository:** right location, name, and Private/Internal access?
3. **Client/version:** are npm/Node, .NET SDK/NuGet, or Python/Twine compatible?
4. **Metadata:** do package name and version follow ecosystem rules?
5. **Build/pack:** are contents complete and tests/scans passing?
6. **Auth:** repo-scoped native token or scoped Atlassian API token with right permissions?
7. **Target URL:** truly `npm.apkg.io`, `nuget.apkg.io`, or `pypi.apkg.io`?
8. **Publish:** timeout/conflict/permission; query registry before retrying mutations.
9. **Consumer:** installed from the right registry in a clean environment at the exact version/digest?
10. **Audit:** Source Pipeline, commit SHA, file checksum, release approval, and secret-free logs?

## 24. Practice Scenario: Three Teams, Three Package Types

**Context:** Workspace `commerce` has three teams publishing internal libraries for other apps.

### 24.1. Frontend Team: npm

~~~text
Repo             : commerce/checkout-contracts
Package          : @commerce/checkout-contracts
Version          : 1.4.0
Registry         : https://npm.apkg.io/commerce/
Access           : Internal
Release gate     : PR reviewed, tests/typecheck pass
Pack verification: npm pack --dry-run + SHA256
Publish action   : npm publish
Consumer test    : npm install / npm ci via scoped registry
~~~

**Exercise:** Intentionally omit `dist` from `files`, run `npm pack --dry-run` to observe the missing files; fix metadata, rerun tests, and **publish only in sandbox** if authorized.

### 24.2. Backend Team: NuGet

~~~text
Repo             : commerce/payments-sdk-dotnet
PackageId        : Commerce.Payments.Client
Version          : 2.1.0
Registry         : https://nuget.apkg.io/commerce/index.json
Access           : Private
Release gate     : dotnet test + analyzers
Pack verification: dotnet pack + inspect .nupkg + SHA256
Publish action   : dotnet nuget push --source bitbucket
Consumer test    : dotnet restore/test via authorized feed
~~~

**Exercise:** Inspect the version in `.csproj`, examine the `.nupkg` file, and describe the difference between `PackageId` and a .NET namespace. If a `.snupkg` is generated, explain the purpose of symbol packages.

### 24.3. Data Team: PyPI

~~~text
Repo             : commerce/analytics-utils-python
Distribution     : commerce-analytics-utils
Import package   : commerce_analytics
Version          : 1.4.0
Registry         : https://pypi.apkg.io/commerce
Access           : Internal
Release gate     : pytest + metadata validation
Pack verification: python -m build + twine check + SHA256
Publish action   : twine upload --repository-url <Bitbucket URL>
Consumer test    : pip install in clean venv, import module
~~~

**Exercise:** Compare wheel vs. sdist files, break a config so the wheel omits the module and observe the smoke import failing; fix build config and re-verify.

### 24.4. Acceptance Evidence

| Requirement | npm | NuGet | PyPI |
| --- | --- | --- | --- |
| Identify metadata file | `package.json` | `.csproj` | `pyproject.toml` |
| Identify output | `.tgz` | `.nupkg` | `.whl` + `.tar.gz` |
| Pre-publish tests exist | Yes | Yes | Yes |
| Package inspection | `npm pack --dry-run` | Inspect nupkg | `twine check` |
| Exact registry URL | `npm.apkg.io` | `nuget.apkg.io` | `pypi.apkg.io` |
| No tokens in Git/logs | Pass | Pass | Pass |
| Name/version cross-checked | Pass | Pass | Pass |
| Consumer install test | Pass | Pass | Pass |
| Traced to commit/pipeline | Pass | Pass | Pass |

## 25. Self-Check Questions

1. **What are the three primary packaging commands?** `npm pack`, `dotnet pack`, and `python -m build`.
2. **What are the typical distribution files?** npm `.tgz`, NuGet `.nupkg`, Python `.whl`/`.tar.gz`.
3. **Which file holds npm name/version?** `package.json`.
4. **Which file holds NuGet PackageId/Version?** SDK-style `.csproj` or equivalent NuGet metadata.
5. **What is the modern standard Python metadata file?** `pyproject.toml`.
6. **Which Bitbucket Cloud plans are required for Packages?** Standard/Premium per docs.
7. **What is a package linked to?** A source repository in the workspace.
8. **How does Private differ from Internal?** Private follows repo read access; Internal lets workspace members read binaries/packages without granting source repo read access.
9. **Who creates new packages?** An authorized Repository Admin.
10. **Who publishes versions?** Repository Write/Admin with matching auth/scopes.
11. **What are the native Pipeline credential names?** `BITBUCKET_PACKAGES_USERNAME` and `BITBUCKET_PACKAGES_TOKEN`.
12. **Can native tokens freely access another repo's packages?** No; scoped by default to the same repository.
13. **What is the npm registry endpoint?** `npm.apkg.io/<workspace>/`.
14. **How does the NuGet feed end?** `nuget.apkg.io/<workspace>/index.json`.
15. **What is the PyPI endpoint?** `pypi.apkg.io/<workspace>`.
16. **Why does `npm pack --dry-run` matter?** Verifies exact files to be published, catching leaked secrets or missing `dist`.
17. **What is a NuGet `.snupkg`?** A symbols package, not the primary library.
18. **Is PyPI `1.5.0rc1` equivalent to npm `1.5.0-rc.1`?** Semantically comparable as a prerelease, though syntax and standards differ.
19. **How do `npm publish` and `npm pack` differ?** Publish uploads to a registry; pack builds a local archive only.
20. **What happens if Twine lacks a target repository?** Risk of accidentally publishing to public PyPI.
21. **If a published version has bad bytes, what should you do?** Investigate, release a new version/deprecate per policy; never blindly overwrite.
22. **Does a successful publish automatically update consuming apps?** No; consumers must bump dependencies and test/deploy separately.
23. **Is a Source Pipeline link full proof of security scanning?** No; it is only part of provenance/auditing.
24. **Why use lockfiles and explicit registry mappings?** To prevent unexpected dependency drift and dependency confusion.
25. **Should external PRs ever publish using release secrets?** No; enforce source review and trust boundaries.

## 26. Pre-Production Package Publishing Checklist

**Identity, registry, and permissions**

- [ ] Identified **npm, NuGet, or PyPI** accurately for the stack and consumer tooling.
- [ ] Bitbucket workspace has Packages enabled under Standard/Premium.
- [ ] Package record, name, repository link, and Private/Internal access created properly.
- [ ] Registry URL points to `*.apkg.io/<workspace>`, not a public registry.
- [ ] Identity holds repo Write/Admin and matching token scopes.
- [ ] Native Pipelines tokens used strictly for same-repo packages unless separate auth is arranged.

**Build and quality**

- [ ] Version is valid, matches metadata, Git tag/release record, and is unused.
- [ ] PR passed review, merge checks, and build tests per policy.
- [ ] Dependencies are locked/vetted; build runs in an approved toolchain image.
- [ ] `npm pack --dry-run` or NuGet/Python package inspection passed.
- [ ] Zero `.env`, tokens, secrets, customer files, or sensitive dumps inside the package.
- [ ] SHA256/digest and package metadata recorded in release audit.
- [ ] SBOM/security/license scans performed according to package risk level.

**Publish**

- [ ] Publish pipeline triggered only by authorized person/job.
- [ ] No secrets in repo, YAML, logs, artifacts, or command output.
- [ ] Version uniqueness checked; conflicts/timeouts handled cleanly.
- [ ] No `|| true` swallowing test/pack/upload failures.
- [ ] On npm, prereleases are not unintentionally tagged `latest`.
- [ ] On NuGet, explicit `--source` selected and package/symbols verified.
- [ ] On PyPI, explicit upload URL specified, never defaulting to public PyPI.

**Post-verification and lifecycle**

- [ ] Opened package version in Packages UI; verified **Source Pipeline** if using native auth.
- [ ] Cross-checked source commit, package version, checksum, and pipeline/test evidence.
- [ ] Smoke-installed in a clean consumer project from the target registry, not a cached feed.
- [ ] Consumer tests/contract checks passed; dependency upgrade plan established.
- [ ] Retention/version deletion policies exist; storage/network usage monitored.
- [ ] Runbook exists for token revocation, replacing bad versions, and notifying consumers.

## 27. Summary and References

**Identifying package workflows** means mapping **metadata → build/pack tool → output files → registry URL → auth/permissions → publish command → consumer verification** for each ecosystem:

- **npm:** `package.json` → `npm test/build` → `npm pack` (`.tgz`) → `npm publish` → `npm view/install`.
- **NuGet:** `.csproj` → `dotnet test` → `dotnet pack` (`.nupkg`) → `dotnet nuget push` → `dotnet restore`.
- **PyPI:** `pyproject.toml` → `pytest` → `python -m build` (`.whl`/`.tar.gz`) → `twine check/upload` → `pip install`.

On **Bitbucket Cloud Packages**, **pre-create the repo-linked package**, configure **Private/Internal**, and choose the exact registry. Use native Pipeline credentials to gain **Source Pipeline** traceability while maintaining release identity, artifact digests, scanning/approvals, least privilege, and clean consumer smoke tests. **Publishing a package never equals deploying an application.**

**Verified official sources:**

1. [Atlassian — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/) — Standard/Premium eligibility, package creation, Private/Internal, Admin/Write/Read roles, tokens, and native Pipelines credentials.
2. [Atlassian — Working with the npm registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/) — `npm.apkg.io`, scopes, `.npmrc`, publish/consume, versions, and Source Pipeline.
3. [Atlassian — Working with the NuGet registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/) — `nuget.apkg.io`, `nuget.config`, `dotnet nuget push`, versions.
4. [Atlassian — Working with the PyPI registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/) — `pypi.apkg.io`, Twine/uv/Poetry, upload/consume, and version management.
5. [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — `BITBUCKET_PACKAGES_USERNAME/TOKEN`, `BITBUCKET_COMMIT`, `BITBUCKET_BUILD_NUMBER`.
6. [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/) — shared/scoped artifacts and passing exact bytes between CI steps.
7. [Atlassian — Deploy to npm](https://support.atlassian.com/bitbucket-cloud/docs/deploy-to-npm/) — Pipelines publishing guide; older examples need image/pipe/version updates.
8. [Atlassian — Packages adds PyPI and NuGet (24/06/2026)](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-adds-pypi-and-nuget-support) — registry launch timeline.
9. [Atlassian — Trace packages back to their source pipeline (24/06/2026)](https://www.atlassian.com/blog/bitbucket/trace-packages-back-to-their-source-pipeline) — Source Pipeline link on package versions.
10. [Atlassian — Manage your plan and billing](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/) — Packages Storage/Network meters and overages.
11. [npm Docs — npm pack](https://docs.npmjs.com/cli/commands/npm-pack/) — dry-run, tarball/package files.
12. [npm Docs — npm publish](https://docs.npmjs.com/cli/commands/npm-publish/) — publish, version identity, file inclusion, and dist-tags.
13. [Microsoft Learn — Create and publish NuGet using dotnet CLI](https://learn.microsoft.com/en-us/nuget/quickstart/create-and-publish-a-package-using-the-dotnet-cli) — `dotnet pack`, `dotnet nuget push`, API key practices.
14. [Microsoft Learn — dotnet pack](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-pack) — `.nupkg` output, configs, and flags.
15. [Python Packaging User Guide — Packaging Python Projects](https://packaging.python.org/en/latest/tutorials/packaging-projects/) — `pyproject.toml`, wheel/sdist, build, upload.
16. [Python Packaging User Guide — Tool recommendations](https://packaging.python.org/en/latest/guides/tool-recommendations/) — build/upload tools and Trusted Publishing caveats.
17. [Python Packaging User Guide — Version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/) — PEP 440 version semantics.
18. [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — PR quality gates and Cloud plan enforcement.

*Version and scope note:* This guide reflects official sources verified in **December 2026**; Bitbucket Packages expanded support throughout 2026. Features, URLs/CLIs, token formats, and fee limits may change; always check your workspace and current documentation. **The commands `npm publish`, `dotnet nuget push`, and `twine upload` are real write operations**—practice only with a **sandbox package, the right registry, proper credentials, and approved publish permissions**, never pushing internal libraries to public registries.
