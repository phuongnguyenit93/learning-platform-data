# Configuring Package Sources, Authentication, and Publishing .NET Packages

> **Chapter:** Python and NuGet. **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — operating Sonatype Nexus Repository to manage, distribute, and control artifacts across the build/release pipeline, including hosted/proxy/group repositories, Maven, npm, Docker, access control, CI/CD, backup, and troubleshooting.

## 1. Problem Statement and Objectives

A .NET team maintains internal libraries such as `Acme.Payments.Contracts` and `Acme.Platform.Logging` while also using public packages from `nuget.org`. The platform team wants developers and CI to restore through a unified Nexus endpoint, cache public packages via a proxy, store internal packages in hosted, restrict consumers to read-only permissions, and give release pipelines dedicated push rights.

In the .NET ecosystem, `NuGet.Config` or `nuget.config` declares package sources, credentials, and resolution rules. `dotnet restore`, `dotnet build`, Visual Studio NuGet Package Manager, and `dotnet nuget push` can all consume this configuration.

After completing this lesson, learners will be able to:

1. Distinguish NuGet hosted, proxy, and group repositories; choose endpoints for restore/publish.
2. Create a `nuget.config` with `packageSources`, `clear`, and proper V3 URLs.
3. Configure credentials via environment variables/secret providers without committing secrets.
4. Use `dotnet nuget`, `dotnet restore`, `dotnet pack`, and `dotnet nuget push`.
5. Apply Package Source Mapping to constrain package IDs to trusted sources.
6. Verify packages/versions/hashes and troubleshoot 401/403/404/409/502/TLS errors.

Hostnames, repositories, and packages in this lesson are examples. Replace them with actual Nexus URLs and repository names; use HTTPS in production.

## 2. NuGet and the Three Nexus Repository Types

NuGet is the package manager for .NET. `.nupkg` files contain metadata, assemblies, dependencies, and packaged files; `.snupkg` is a complementary symbol package, typically containing portable PDBs for debugging.

| Repository Type | Function | Example |
| --- | --- | --- |
| **Hosted** | Stores packages published by the organization | nuget-hosted |
| **Proxy** | Accesses external feeds and caches on demand | nuget.org-proxy |
| **Group** | Aggregates NuGet hosted/proxy/group into one endpoint | nuget-group |

```mermaid
flowchart TD
    C["Developer / CI consumer"] --> N["NuGet client"]
    N --> G["Nexus nuget-group (restore)"]
    G --> H["nuget-hosted (private packages)"]
    G --> P["nuget.org-proxy (public cache)"]
    P --> U["api.nuget.org"]
    R["Protected release job"] --> W["Nexus nuget-hosted (push)"]
```

- **Restore:** consumers access the group to resolve both internal and public packages.
- **Proxy:** Nexus fetches packages from `nuget.org` on request and caches them according to policy.
- **Hosted:** stores published internal packages.
- **Group:** provides a shared read endpoint; does not itself contain unpublished/uncached packages.

Nexus supports NuGet V2/V3, NuGet CLI, Visual Studio, and .NET CLI. Starting in Nexus Repository 3.95.0, Sonatype documentation notes support for `.snupkg` and symbol server via Microsoft SymSrv/SSQP; check your instance version/edition before using this feature. See [NuGet Repositories](https://help.sonatype.com/en/nuget-repositories.html).

## 3. Choosing the Correct NuGet V3 URL

For NuGet V3, the source URL must end with `/index.json`:

| Repository | Example V3 URL | Purpose |
| --- | --- | --- |
| Group | https://nexus.example.internal/repository/nuget-group/index.json | Restore internal and public packages |
| Hosted | https://nexus.example.internal/repository/nuget-hosted/index.json | Push internal packages |
| Proxy | https://nexus.example.internal/repository/nuget.org-proxy/index.json | Cache nuget.org |

**Do not omit `/index.json` when configuring V3.** Pointing only to the group root may cause the NuGet client to misidentify V2 (OData); on a group repository, protocol mismatch can cause 502 errors. Use the V3 URL ending in `/index.json` per Sonatype guidance. See [Configure NuGet With Nexus](https://help.sonatype.com/en/configure-nuget-with-nexus.html).

| Protocol | Typical URL | Notes |
| --- | --- | --- |
| V3 | https://host/repository/nuget-group/index.json | JSON service index, suitable for modern clients |
| V2 | https://host/repository/nuget-group | OData endpoint when client/feed requires V2 |

Do not append `/api/v2/package` to a V3 URL or use the group root URL in place of `/index.json`. The NuGet client discovers the push resource from the service index according to the chosen protocol.

## 4. nuget.config Locations and Scopes

NuGet reads multiple configuration files across machine-wide, user-level, and directory/project-level scopes. Files are merged; configuration closer to the project can override earlier values. A package source can appear even if not declared by the project if a user config added it.

| Scope | Common Location |
| --- | --- |
| User Windows | `%AppData%\NuGet\NuGet.Config` |
| User Linux/macOS | `~/.nuget/NuGet/NuGet.Config` |
| Project/solution | `nuget.config` at repository/solution root |
| Explicit configuration | `--configfile <path>` |

Microsoft recommends placing `nuget.config` at the repository root so everyone restores from the same sources. Use `<clear />` inside `<packageSources>` to strip inherited sources and use only declared ones. See [nuget.config reference](https://learn.microsoft.com/en-us/nuget/reference/nuget-config-file).

### 4.1. Project File for Restoring via Nexus Group

Example `nuget.config` safe to commit because it contains only non-secret URLs:

```xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="NexusGroup"
         value="https://nexus.example.internal/repository/nuget-group/index.json" />
  </packageSources>
</configuration>
```

`NexusGroup` is the **package source identifier key**; this key is referenced when declaring credentials. It does not have to match the `nuget-group` repository name in the URL.

### 4.2. When Keeping Direct nuget.org Is Needed

```xml
<configuration>
  <packageSources>
    <clear />
    <add key="NexusGroup"
         value="https://nexus.example.internal/repository/nuget-group/index.json" />
    <add key="nuget.org"
         value="https://api.nuget.org/v3/index.json" />
  </packageSources>
</configuration>
```

This model gives the client multiple sources; it does not guarantee all packages go through Nexus. If policy requires centralizing download sources, declare only the group or use Package Source Mapping. When the group already proxies `nuget.org`, adding `nuget.org` directly is usually unnecessary.

## 5. User Tokens and NuGet API Keys

Nexus supports NuGet authentication via username/password, user tokens, and NuGet API keys. Sonatype recommends using API tokens rather than ordinary account passwords.

| Mechanism | When to Use | Notes |
| --- | --- | --- |
| **Nexus user token** | .NET CLI (`dotnet`) connecting to authenticated sources | Token name as username, pass code as password |
| **NuGet API key** | NuGet API-key feature / `nuget.exe setapikey` | Requires NuGet API-Key Realm enabled and `nx-apikey-all` privilege |
| **Credential provider** | Feeds with a compatible provider | Avoids storing secrets in config |

**Important distinction:** Sonatype explicitly notes that the .NET CLI does not directly support `setapikey` like `nuget.exe`; `dotnet` CLI uses **Nexus user tokens** to authenticate against NuGet sources. With the classic NuGet CLI, an API key can be configured via `nuget setapikey` when the corresponding realm/privilege is enabled. See [Configure NuGet With Nexus](https://help.sonatype.com/en/configure-nuget-with-nexus.html).

### 5.1. Issuing a User Token

A Nexus user with an account and appropriate role:

1. Log into My Account.
2. Open User Token / Access User Token per the Nexus UI.
3. Obtain the token name (username code) and token pass code.
4. Store them in the developer/CI secret manager.
5. Issue a read token to consumers; publishers use a token with deploy rights on hosted.

User tokens are secrets. Never put tokens into project configs, source control, shell history, or build logs. If a token is exposed, revoke/regenerate it via Nexus administration and update secrets on affected runners.

### 5.2. NuGet API Keys and Realms

To use Nexus API keys, an administrator enables NuGet API-Key Realm; users need the `nx-apikey-all` privilege; users retrieve keys under My Account → NuGet API Key → Access API Key. Regenerating a key invalidates the old key.

With NuGet CLI:

```powershell
nuget setapikey <NUGET_API_KEY> -Source https://nexus.example.internal/repository/nuget-hosted/
```

Do not put real API keys into command history. With `dotnet` CLI, use Nexus user tokens in source configuration; do not rely on `nuget setapikey` to configure credentials for `dotnet`. Managing API keys is a different permission from deploying packages to hosted.

## 6. Passing Credentials to Config Without Committing Secrets

### 6.1. Environment Variable Macros in nuget.config

NuGet supports `%VARIABLE_NAME%` macros in configuration values across Windows, Linux, and macOS. Do not use `$VARIABLE_NAME` in XML expecting NuGet to expand it.

Example CI/user config file:

```xml
<configuration>
  <packageSources>
    <clear />
    <add key="NexusGroup"
         value="https://nexus.example.internal/repository/nuget-group/index.json" />
    <add key="NexusHosted"
         value="https://nexus.example.internal/repository/nuget-hosted/index.json" />
  </packageSources>
  <packageSourceCredentials>
    <NexusGroup>
      <add key="Username" value="%NEXUS_READ_USERNAME%" />
      <add key="ClearTextPassword" value="%NEXUS_READ_PASSWORD%" />
    </NexusGroup>
    <NexusHosted>
      <add key="Username" value="%NEXUS_PUBLISH_USERNAME%" />
      <add key="ClearTextPassword" value="%NEXUS_PUBLISH_PASSWORD%" />
    </NexusHosted>
  </packageSourceCredentials>
</configuration>
```

CI must inject the variables from a secret store at runtime. Even though the file only contains macros, protect the file and inspect logs. `ClearTextPassword` is the field name NuGet reads after interpolation; never put real secret values into source control.

### 6.2. Environment Variables by Source Name

NuGet also recognizes variables following the convention:

`NuGetPackageSourceCredentials_{name}`

Where `{name}` matches the source key, such as `NexusGroup`. The value takes the form:

`Username=<user-token-name>;Password=<user-token-pass-code>`

For example, `NuGetPackageSourceCredentials_NexusGroup` is set by the secret manager for the process running `dotnet restore`.

NuGet searches for credentials in an order including source-named environment variables, config credentials, and applicable credential providers. If the variable name or format is wrong, NuGet may silently ignore it; a 401 error can look like an expired token. Verify exact keys and formats without printing secrets. See [Consuming packages from authenticated feeds](https://learn.microsoft.com/en-us/nuget/consume-packages/consuming-packages-authenticated-feeds).

### 6.3. Adding a Source via .NET CLI

```powershell
dotnet nuget add source "https://nexus.example.internal/repository/nuget-group/index.json" --name "NexusGroup"
dotnet nuget list source
```

Then configure authentication using a secure user config or environment variables. Avoid passing passwords directly in commands where shell history/process inspection/CI logs might record them. NuGet encrypted passwords can only be decrypted on the same Windows machine and user; they are not portable to Linux CI.

## 7. Package Source Mapping

When configuring multiple package sources, the same Package ID can appear in multiple places. **Package Source Mapping** specifies which package IDs/patterns are permitted from each source, reducing dependency confusion risk.

Example consumer using only Nexus group:

```xml
<configuration>
  <packageSources>
    <clear />
    <add key="NexusGroup"
         value="https://nexus.example.internal/repository/nuget-group/index.json" />
  </packageSources>
  <packageSourceMapping>
    <clear />
    <packageSource key="NexusGroup">
      <package pattern="*" />
    </packageSource>
  </packageSourceMapping>
</configuration>
```

If the company has multiple approved sources:

```xml
<packageSources>
  <clear />
  <add key="NexusInternal"
       value="https://nexus.example.internal/repository/nuget-hosted/index.json" />
  <add key="NexusPublicGroup"
       value="https://nexus.example.internal/repository/nuget-group/index.json" />
</packageSources>
<packageSourceMapping>
  <clear />
  <packageSource key="NexusInternal">
    <package pattern="Acme.*" />
  </packageSource>
  <packageSource key="NexusPublicGroup">
    <package pattern="*" />
  </packageSource>
</packageSourceMapping>
```

The more specific pattern `Acme.*` takes precedence over the wildcard `*`. However, internal packages in this example restore directly from hosted. If the goal is routing all restores through the group, map `Acme.*` to the group or design appropriate groups/policies instead of giving consumers direct hosted access.

When mapping is enabled, **every package including transitive dependencies must match a source**. Missing mappings can cause restore failures. Inventory the entire dependency graph, not just top-level packages.

Source mapping applies during restore/install/update when NuGet fetches packages. It does not apply to every metadata query such as `dotnet package add` or certain list/update metadata commands; do not treat it as a network firewall for all requests. See [Package Source Mapping](https://learn.microsoft.com/en-us/nuget/consume-packages/package-source-mapping).

## 8. Restoring and Building via Nexus

Example project using `PackageReference` in `.csproj`:

```xml
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net8.0</TargetFramework>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="Acme.Payments.Contracts" Version="2.4.1" />
    <PackageReference Include="Serilog" Version="4.0.0" />
  </ItemGroup>
</Project>
```

The versions above are examples. Sources in `nuget.config` are used during restore:

```powershell
dotnet nuget list source
dotnet restore .\Acme.Payments.sln --configfile .\nuget.config
dotnet build .\Acme.Payments.sln --no-restore
```

`--configfile` specifies the desired config file. For solutions using `packages.lock.json`, run restore per CI locking policy and review lock files; never delete lock files or integrity checks to work around source errors.

### 8.1. Verifying Requests Actually Reach Nexus

Run on a runner with a clean global packages cache or point `NUGET_PACKAGES` to a new lab directory:

```powershell
$env:NUGET_PACKAGES = "$PWD\.nuget-packages-verify"
dotnet restore .\Acme.Payments.sln --configfile .\nuget.config --verbosity normal
```

Compare source names/URLs in `dotnet nuget list source`, restore logs, Nexus request logs/proxy metrics, package ID/version, and hashes. A restore succeeding with an old global cache does not prove Nexus was contacted; a fresh cache helps distinguish client cache from proxy cache.

## 9. Packing and Publishing .NET Packages to Hosted

### 9.1. Generating Packages

In the library project, configure metadata:

```xml
<PropertyGroup>
  <TargetFramework>net8.0</TargetFramework>
  <PackageId>Acme.Payments.Contracts</PackageId>
  <Version>2.4.1</Version>
  <Authors>Acme Platform Team</Authors>
  <Description>Shared contracts for payment services.</Description>
  <PackageLicenseExpression>MIT</PackageLicenseExpression>
  <RepositoryUrl>https://git.example.internal/platform/payments-contracts</RepositoryUrl>
</PropertyGroup>
```

Declare the MIT license only if that is actually the applicable license; for proprietary code, use appropriate license metadata and never attach an incorrect public license.

Run:

```powershell
dotnet test .\Acme.Payments.sln --configuration Release
dotnet pack .\src\Acme.Payments.Contracts\Acme.Payments.Contracts.csproj --configuration Release --output .\artifacts
```

Inspect `.nupkg`, Package ID, version, target framework, dependencies, and file list. If symbols are needed:

```powershell
dotnet pack .\src\Acme.Payments.Contracts\Acme.Payments.Contracts.csproj --configuration Release --include-symbols --output .\artifacts
```

Depending on configuration/SDK, `.snupkg` may be produced alongside the main package. Verify outputs before pushing; Nexus symbol server requires a supported version and matching repository/format.

### 9.2. Pushing to Hosted

```powershell
dotnet nuget push .\artifacts\Acme.Payments.Contracts.2.4.1.nupkg --source "NexusHosted" --skip-duplicate
```

`NexusHosted` is the source key declared in the config used by the command. The user token credential must have deploy permission to `nuget-hosted`. `--skip-duplicate` fits only CI policies that allow treating existing packages as no-ops; **it does not verify that bytes on the server match the current build**. If immutable release verification is needed, re-download the package and compare hashes with the input artifact.

You can pass a direct source URL to `--source`, provided credentials are mapped to that matching URL in config. Using a source name keeps URLs and credentials clearer.

### 9.3. Do Not Push to a Group Meant for Restore

| Operation | Endpoint | Permission |
| --- | --- | --- |
| `dotnet restore` | `nuget-group/index.json` | Read/browse |
| `dotnet pack` | Creates local package | No Nexus permission needed |
| `dotnet nuget push` | `nuget-hosted` | Deploy/add/edit |
| Consumer downloads published package | `nuget-group/index.json` | Read/browse |

Nexus may support writable groups in certain configurations/editions, yet publishers must know where the group routes data. Using hosted as the publish target keeps permissions, auditing, and redeploy policies clear.

## 10. CI/CD: Restore, Test, Pack, Push

```mermaid
flowchart TD
    A["Checkout pinned commit"] --> B["Restore via Nexus group"]
    B --> C["Build + test + scan"]
    C --> D["Pack .nupkg / .snupkg"]
    D --> E["Record artifact hash + build metadata"]
    E --> F{"Protected release approval"}
    F -- "No" --> H["Retain artifact / do not publish"]
    F -- "Yes" --> G["Push to Nexus hosted"]
    G --> I["Re-download / compare SHA-256"]
    I --> J["Release record VERIFIED"]
```

PowerShell example:

```powershell
# Read/publish secrets supplied by CI secret manager in environment.
dotnet restore .\Acme.Payments.sln --configfile .\nuget.config
dotnet test .\Acme.Payments.sln --configuration Release --no-restore
dotnet pack .\src\Acme.Payments.Contracts\Acme.Payments.Contracts.csproj --configuration Release --no-restore --output .\artifacts

# Run only in a protected release job after approval.
dotnet nuget push .\artifacts\Acme.Payments.Contracts.2.4.1.nupkg --source NexusHosted
```

Do not echo secrets, enable transcripts/shell tracing during credential steps, or upload configs containing secrets as build artifacts. Use separate read and publish tokens, and restrict publishing to the required repository/package namespace.

### 10.1. Package Identity and Immutable Versions

NuGet packages are identified by Package ID and version. Once `Acme.Payments.Contracts` 2.4.1 is published, do not rebuild different code and overwrite the same version. Enable an appropriate hosted policy to block redeployments if your workflow requires immutable releases; bump the version when contents change.

CI should store commit SHA, build ID, Package ID/version/target framework, SHA-256 of `.nupkg`/`.snupkg`, target repository, publish timestamp, and test/scan/approval results.

## 11. Verifying Packages After Publishing

Do not rely solely on the exit code of `dotnet nuget push`. Confirm the package appears in hosted and consumers can pull it via the group.

1. Open Search → NuGet or Browse repository `nuget-hosted`.
2. Search for Package ID `Acme.Payments.Contracts`.
3. Verify version `2.4.1` and the `.nupkg` asset.
4. If publishing symbols, check `.snupkg`/symbol assets per Nexus capabilities.
5. Compare file size and checksum against build output.

### 11.1. Restoring from a Clean Consumer

```powershell
$env:NUGET_PACKAGES = "$PWD\.nuget-packages-consumer"
dotnet add .\Consumer\Consumer.csproj package Acme.Payments.Contracts --version 2.4.1 --source "https://nexus.example.internal/repository/nuget-group/index.json"
dotnet restore .\Consumer\Consumer.csproj --configfile .\nuget.config
dotnet build .\Consumer\Consumer.csproj --no-restore
```

`dotnet add package` modifies the project file; run it in a sample project/test branch and review the diff. With source mapping enabled, ensure the Package ID maps to the right source.

### 11.2. Comparing Checksums

```powershell
Get-FileHash .\artifacts\Acme.Payments.Contracts.2.4.1.nupkg -Algorithm SHA256
```

```bash
sha256sum artifacts/Acme.Payments.Contracts.2.4.1.nupkg
```

To prove bytes were stored accurately, download the package back from Nexus hosted/group into a clean directory and recompute SHA-256. The hash must match the build record. Metadata queries alone may return a version without proving package bytes download intact.

## 12. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| 502 Bad Gateway with V3 group | Source URL missing `/index.json`, client misidentifies V2/OData | Add suffix and verify source URL |
| `NU1301` or service index failed to load | Wrong DNS/TLS/proxy/URL or Nexus unavailable | Open exact `index.json`, check certificate chain and Nexus logs |
| 401 Unauthorized | Wrong/expired user token, source key mismatch with credential key, config not loaded | Check token, `packageSourceCredentials`, and environment key |
| 403 Forbidden | Authenticated but missing read/deploy permission | Check roles on group/hosted |
| 404 Not Found when restoring private package | Not published, group missing hosted, wrong ID/version, or wrong endpoint | Search hosted directly, check group members and Package ID |
| Push rejected because version exists | Redeploy policy blocks overwrites or duplicate package version | Compare old package/hash, bump version if content changed |
| `dotnet nuget push` auth fails while `nuget.exe` works | Confusing API key with user token or `dotnet` missing source credentials | Use user token for `dotnet` source, verify auth |
| Source mapping blocks transitive package | Package ID does not match pattern | Inventory dependency graph and add reviewed mapping |
| Restore goes through `nuget.org` outside policy | `nuget.org` inherited from another config | Check `dotnet nuget list source` and `clear` |
| CI restore passes on old runner but fails on clean runner | Global packages cache hides missing source/credentials | Use fresh `NUGET_PACKAGES`, verify source and Nexus logs |
| Credentials in file yet still 401 | Wrong environment macro name or variable unset | Verify exact env key/source key; do not print values |
| TLS certificate error | Internal CA not trusted by client or wrong hostname | Fix chain/trust store and hostname; do not disable TLS |
| Package published but consumer cannot see it | Group membership, restore cache, or metadata/cache delay | Check hosted, group members, and request logs |

### Quick Investigation Process

1. Verify SDK/NuGet versions with `dotnet --info`.
2. Confirm V2/V3 URLs and the `/index.json` suffix.
3. Confirm which config file is loaded, source keys, and `clear`.
4. Confirm user token/API-key realm matches the client.
5. Check group read or hosted deploy permissions.
6. Inspect Nexus logs, request statuses, group membership, and proxy/upstream.
7. Restore with a clean package cache, then push/consume in the lab.

Never remediate issues by storing admin passwords in Git, switching endpoints to non-TLS HTTP, granting deploy rights to consumers, or assigning `nx-apikey-all` to every runner.

## 13. Hands-on Lab and Acceptance Criteria

**Lab scenario:** Nexus has `nuget-hosted` (internal packages), `nuget.org-proxy` (proxies nuget.org), and `nuget-group` containing both repositories. Users `ci-reader` (read-only) and `ci-publisher` (permitted to deploy to hosted) exist.

### Steps

1. Inspect V3 URLs for group/hosted and permissions of both users; confirm URLs end with `/index.json`.
2. Create `nuget.config` at the sample solution root, use `clear`, and declare only `NexusGroup`.
3. Run `dotnet nuget list source` and confirm no out-of-policy sources remain.
4. Provide the user token via secret/environment; run `dotnet restore` with a fresh package cache.
5. If mapping is enabled, map all top-level/transitive packages to the right sources; test an unmapped package in the lab.
6. Create class library `Acme.Payments.Contracts`, declare appropriate `PackageId`/version/authors/license, then test/pack.
7. Inspect `.nupkg`/`.snupkg`, metadata, dependencies, target framework, and SHA-256.
8. Supply publisher credentials and run `dotnet nuget push` to `NexusHosted`.
9. Use the read account to restore the package via group and build the sample consumer.
10. Attempt a push with `ci-reader` and confirm Nexus rejects it; do not use an admin token.
11. Try republishing the same version in the lab to observe redeploy policy; change the version for new content.
12. Write the release record: Package ID/version, commit, build ID, hash, repository, publisher, and consumer restore result.

| ID | PASS Condition | Evidence |
| --- | --- | --- |
| NUGET-01 | Group and hosted V3 URLs accurate | URLs end in `/index.json`; source listing |
| NUGET-02 | `nuget.config` has required sources, proper scope cleared | Reviewed project config file |
| NUGET-03 | Credentials injected securely | User token/secret manager; no literal secrets in Git/logs |
| NUGET-04 | Restore public/private packages via Nexus group | Clean-cache restore, Nexus request logs |
| NUGET-05 | Source mapping prevents dependencies drifting to external sources | Mapping covers full dependency graph |
| NUGET-06 | `.nupkg` has accurate metadata | Package ID/version/framework/dependencies |
| NUGET-07 | Publisher pushes to hosted | Nexus Browse and publish log |
| NUGET-08 | Read-only consumer cannot deploy | Expected permission-denied |
| NUGET-09 | Package re-downloaded from group has matching hash | Downloaded SHA-256 and build artifact |
| NUGET-10 | Release record/runbook maintained | Build metadata, ticket, troubleshooting guide |

**Self-check questions:** Why does a Nexus NuGet V3 URL require `/index.json`? Why do consumers restore via the group while publishers push to hosted? What role does `NexusGroup` inside `packageSources` play when declaring credentials? What is the difference between a Nexus user token and a NuGet API key? Why does `dotnet` CLI not use `nuget setapikey` per Sonatype guidance? What does Package Source Mapping control and what are its limitations? Why is a clean-cache restore stronger evidence than a runner that has restored previously?

Learners meet requirements when they configure **restore via a Nexus group, authenticate appropriately for the NuGet client, publish `.nupkg` to hosted, and verify consumer re-downloaded packages share the identical hash**.

## 14. Official References

- [Sonatype — NuGet Repositories](https://help.sonatype.com/en/nuget-repositories.html): hosted/proxy/group, NuGet V2/V3, and `.snupkg`/symbol server.
- [Sonatype — Configure NuGet With Nexus](https://help.sonatype.com/en/configure-nuget-with-nexus.html): V3 `/index.json`, `NuGet.Config`, user tokens, API keys, .NET CLI, and push.
- [Microsoft — nuget.config reference](https://learn.microsoft.com/en-us/nuget/reference/nuget-config-file): configuration hierarchy, package sources, credentials, source mapping, and environment macros.
- [Microsoft — Consuming packages from authenticated feeds](https://learn.microsoft.com/en-us/nuget/consume-packages/consuming-packages-authenticated-feeds): credential providers, environment credentials, and secret protection.
- [Microsoft — Package Source Mapping](https://learn.microsoft.com/en-us/nuget/consume-packages/package-source-mapping): package ID patterns, precedence, and dependency graph mapping.
- [Microsoft — dotnet nuget push](https://learn.microsoft.com/en-us/dotnet/articles/core/preview3/tools/dotnet-nuget-push): push options, source, API key, and skip duplicate.
