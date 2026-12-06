# Creating NuGet Hosted, Proxy, and Group Repositories in Nexus Repository

## 1. Context and Objectives

.NET applications typically fetch libraries from the NuGet Gallery alongside internal packages. If developers and pipelines connect directly to multiple feeds, governing package sources, authentication, caching, versions, and publish permissions becomes complex.

**Sonatype Nexus Repository** can serve as a centralized NuGet feed manager:

- **Hosted repository** stores `.nupkg` packages published by development teams.
- **Proxy repository** accesses an external NuGet feed, such as `nuget.org`, and caches packages and metadata.
- **Group repository** aggregates multiple hosted/proxy/group members into a single URL for clients to restore packages.

This lesson walks through creating all three repository types, connecting via **NuGet V3**, configuring `NuGet.Config`, using the `dotnet` CLI, and testing restore/push. It is part of operating Nexus Repository to manage, distribute, and control artifacts in build/release pipelines.

### Learning Objectives

After completing this lesson, learners will be able to:

1. Select the appropriate hosted, proxy, and group repositories for NuGet needs.
2. Create repositories with the proper protocol in Nexus.
3. Configure NuGet V3 sources with URLs ending in `/index.json`.
4. Distinguish API keys, Nexus user tokens, and passwords for authentication.
5. Restore packages via a group and push packages to a hosted repository.
6. Verify results using `dotnet nuget`, `dotnet restore`, `dotnet pack`, `dotnet nuget push`, and troubleshoot 401/403/404/502 errors.

> **Example context:** Nexus Repository 3, illustrative domain `https://nexus.example.com`, repository names `nuget-hosted`, `nuget-proxy`, `nuget-group`. Replace these with your environment's actual hostname/port, TLS certificates, and repository names. Never use an admin account in pipelines; use a least-privilege service account.

## 2. Architecture and Role of Each Repository

~~~mermaid
flowchart LR
    DEV["Developer / CI<br/>dotnet restore"] --> G["nuget-group<br/>Group: V3 index.json"]
    G --> H["nuget-hosted<br/>Hosted"]
    G --> P["nuget-proxy<br/>Proxy"]
    P --> U["https://api.nuget.org/v3/index.json"]
    CI["Release pipeline<br/>dotnet nuget push"] -->|"publish .nupkg"| H
~~~

| Repository | Type | Function | Typical Client |
|---|---|---|---|
| nuget-hosted | Hosted | Stores internal packages controlled by the organization | Push/publish; direct restore when needed |
| nuget-proxy | Proxy | Fetches packages from nuget.org or another upstream feed, retaining cache | Direct restore when verifying |
| nuget-group | Group | Provides a unified read endpoint combining hosted/proxy | Daily restore for developers/CI |

**Recommended model:** clients restore via the group, and publishers push to hosted. The proxy reduces Internet access and caches external dependencies; hosted retains internal packages; the group hides the complexity of multiple feeds from clients.

A group is not an independent package store like a second hosted repository. It routes requests to members according to group mechanics, member order, and format metadata. Read access via the group does not imply push rights; standard publishing must target hosted.

### NuGet V2 and V3

Nexus Repository supports both **NuGet V2** and **NuGet V3**:

| Characteristic | V2 | V3 |
|---|---|---|
| Common endpoint | Repository root, e.g., `/repository/nuget-group/` | Service index, e.g., `/repository/nuget-group/index.json` |
| Mechanism | Legacy OData/feed API | Service index pointing to resource endpoints |
| Recommendation for new configs | Use only when clients require V2 compatibility | Preferred for modern clients |
| Common misconfiguration | Using wrong endpoint/service path | Omitting `/index.json`, causing client to auto-detect V2 and potentially hit 502 on groups |

**Rule when using V3 with Nexus:** the source URL must end with `/index.json`. Example:

~~~text
https://nexus.example.com/repository/nuget-group/index.json
~~~

If the group root URL is used instead of `index.json`, the NuGet client may auto-detect V2/OData; this causes a protocol mismatch, especially with groups, and can return HTTP 502. Do not mix V2 and V3 URLs in the same source configuration expecting the client to choose correctly automatically.

Sources: [Sonatype – NuGet Repositories](https://help.sonatype.com/en/nuget-repositories.html), [Configure NuGet with Nexus](https://help.sonatype.com/en/configure-nuget-with-nexus.html).

## 3. Preparation Before Creating Repositories

| Item | Example Value | What to Verify |
|---|---|---|
| Nexus base URL | https://nexus.example.com | DNS, HTTPS, reverse proxy, context path |
| Hosted name | nuget-hosted | Unused name, NuGet format |
| Proxy name | nuget-proxy | Remote feed reachable |
| Group name | nuget-group | Group members in proper order |
| Remote NuGet feed | https://api.nuget.org/v3/index.json | TLS/firewall/outbound connectivity |
| Blob store | default or dedicated blob store | Capacity, backup policy |
| Publisher identity | ci-nuget-publisher | Permitted to push only to required hosted |
| Consumer identity | ci-nuget-reader | Permitted only to read group |

From the Nexus server or a network zone with the same outbound policy, verify reachability to the NuGet feed:

~~~bash
curl --fail --silent --show-error \
  --output /tmp/nuget-upstream-index.json \
  --write-out 'http=%{http_code}\n' \
  https://api.nuget.org/v3/index.json
~~~

This command only checks that the upstream V3 index is reachable; it does not create or alter Nexus repositories. If DNS/TLS/firewall blocks outbound traffic, the proxy repository cannot fetch new dependencies even if UI configuration is valid.

Create dedicated users/roles: consumers hold read access on `nuget-group`; publishers hold permission to add packages to `nuget-hosted`; operators manage repositories, blob stores, and group membership. Never grant `nx-admin` to CI. Ensure anonymous access does not inadvertently grant broader read or write permissions than intended.

## 4. Creating a NuGet Hosted Repository

A **Hosted repository** is where Nexus receives and stores `.nupkg` packages published by the organization. It is the publish target for internal packages:

~~~text
https://nexus.example.com/repository/nuget-hosted/index.json
~~~

In the Nexus UI:

1. Log in with an operator account.
2. Open Administration → Repository → Repositories (menu names may vary by UI).
3. Select Create repository.
4. Choose NuGet (hosted).
5. Enter name `nuget-hosted`.
6. Select a blob store matching retention/storage policies.
7. Choose a deployment policy aligned with the package lifecycle; releases should keep versions immutable without enabling redeploy unless approved.
8. Save the configuration and confirm the repository is Online.

Specific fields may vary by Nexus release/edition. Use sensible defaults and verify against your organization's policies; do not change options solely because a guide for another version showed them.

With the hosted repository created, the V3 URL is:

~~~text
https://nexus.example.com/repository/nuget-hosted/index.json
~~~

For V2, the endpoint is the repository root:

~~~text
https://nexus.example.com/repository/nuget-hosted/
~~~

Choose one consistent protocol in your pipeline's `NuGet.Config`. The remainder of this lesson uses V3.

## 5. Creating a NuGet Proxy Repository

A **Proxy repository** represents a remote NuGet feed. Nexus handles client requests, fetches packages/metadata from the remote when needed, and caches accessed content. Example:

~~~text
Remote storage URL:
https://api.nuget.org/v3/index.json

Nexus client URL:
https://nexus.example.com/repository/nuget-proxy/index.json
~~~

Clients use the Nexus URL; Nexus contacts `nuget.org`. This lets the organization control egress, cache dependencies, and observe package sources from a single point.

Steps to create the proxy:

1. Open Repositories → Create repository.
2. Select NuGet (proxy).
3. Name it `nuget-proxy`.
4. Under Remote storage, enter `https://api.nuget.org/v3/index.json`.
5. Select a blob store.
6. Verify cache policy, negative cache, and proxy status per operational standards.
7. Save and confirm the repository is Online.

If the upstream is a private V3 feed, use the upstream's actual V3 service index URL. If it is a V2 feed, enter the appropriate V2 root endpoint. Do not guess the protocol from the hostname alone.

### Proxy Cache and Status

When diagnosing packages that fail to download, check whether the proxy is Online or Blocked/Auto-blocked; check remote URL and TLS certificates; HTTP proxy/outbound firewall; Maximum component age, Maximum metadata age, Not Found Cache; and whether the package/version actually exists upstream.

Cache age controls when Nexus revalidates data; it is not a cleanup policy that deletes packages from the blob store. If a package was newly created after a previous request returned 404, negative caching may cause clients to continue seeing Not Found until the TTL expires or the cache is invalidated.

Verify the V3 proxy:

~~~bash
curl --fail --silent --show-error \
  --output /tmp/nuget-proxy-index.json \
  --write-out 'http=%{http_code}\n' \
  https://nexus.example.com/repository/nuget-proxy/index.json
~~~

A 200 status and valid JSON prove the client can retrieve the service index. It does not prove every upstream package exists or blobs are downloadable; restore will verify that.

## 6. Creating a NuGet Group Repository

A **Group repository** provides a consolidated NuGet endpoint. Example group containing `nuget-hosted` and `nuget-proxy`:

~~~text
https://nexus.example.com/repository/nuget-group/index.json
~~~

Groups let clients configure a single package source to locate both internal and public packages.

**Member order affects results** when the same package/version exists in multiple members. If an internal package shares an ID/version with a public package, the higher-priority member can determine what the client receives. Avoid package ID collisions between internal namespaces and public feeds; manage ordering explicitly and enforce package naming conventions.

Steps to create the group:

1. Open Repositories → Create repository.
2. Select NuGet (group).
3. Name it `nuget-group`.
4. Under Group or Member repositories, add `nuget-hosted` and `nuget-proxy`.
5. Order them per policy, typically prioritizing internal hosted before public proxy.
6. Save and confirm Online.

Group members must share compatible formats. Do not add Maven or npm repositories to a NuGet group. Groups can aggregate proxy/hosted/group repositories as supported by Nexus.

~~~mermaid
flowchart TD
    APP[".NET application / CI"] --> SRC["nuget-group V3"]
    SRC --> HOST["nuget-hosted"]
    SRC --> PROXY["nuget-proxy"]
    PROXY --> ORG["nuget.org V3"]
    PUB["Release job"] -->|"Push"| HOST
~~~

### Group and Member Permissions

| Account | nuget-group | nuget-hosted | nuget-proxy |
|---|---|---|---|
| ci-nuget-reader | Read | No direct access needed if restoring only via group | No direct access needed if restoring only via group |
| ci-nuget-publisher | Read if pipeline needs restore | Add/publish; read if direct verify needed | Usually no publish needed |
| Repository operator | Administer | Administer | Administer |

Group read permission applies when requests pass through the group endpoint; it does not imply permission to call members directly. Conversely, read permission on a member does not automatically grant read access on the group. If a repository containing private packages is added to a group shared across multiple teams, users with read access on the group can view those packages through the group. Design groups around data and team boundaries.

Do not grant add permission on a group solely for restore or push if the workflow is intended to write directly to hosted. For writable groups if available, separately verify the target configuration and actual permissions.

## 7. Configuring the NuGet V3 Client with NuGet.Config

NuGet reads configuration from multiple scopes:

| Operating System | Common User Config |
|---|---|
| Windows | `%AppData%\NuGet\NuGet.Config` |
| macOS/Linux | `~/.config/NuGet/NuGet.config` |

Projects can include a `nuget.config` to declare shared package sources. The `<clear />` element removes inherited sources within that configuration scope, so use it intentionally when controlling the exact source set.

### Configuring Only the Group for Restore

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="Nexus" value="https://nexus.example.com/repository/nuget-group/index.json" />
  </packageSources>
</configuration>
~~~

`Nexus` is an arbitrary source name; the URL is the group's V3 endpoint. Configuring a single source helps control the package supply chain, provided the group contains all needed dependencies.

### Configuring Group and Hosted Separately for Restore/Push

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="NexusGroup" value="https://nexus.example.com/repository/nuget-group/index.json" />
    <add key="NexusHosted" value="https://nexus.example.com/repository/nuget-hosted/index.json" />
  </packageSources>
</configuration>
~~~

When restoring, use `NexusGroup`; when pushing, use `NexusHosted`. Source names must match exact spelling when passed to `--source` instead of a URL.

### Source Mapping for Internal Namespaces

For larger projects, consider `packageSourceMapping` to bind package ID patterns to permitted sources:

~~~xml
<configuration>
  <packageSources>
    <clear />
    <add key="Nexus" value="https://nexus.example.com/repository/nuget-group/index.json" />
  </packageSources>
  <packageSourceMapping>
    <packageSource key="Nexus">
      <package pattern="*" />
    </packageSource>
  </packageSourceMapping>
</configuration>
~~~

This snippet maps all packages to the Nexus group. When multiple sources are declared, define clear patterns for internal and public packages. Mappings must be designed so package IDs cannot resolve from unintended sources. Never treat mapping as a substitute for Nexus read permissions.

Source: [Microsoft – NuGet.Config reference](https://learn.microsoft.com/en-us/nuget/reference/nuget-config-file).

## 8. Authentication: Password, User Token, and NuGet API Key

### Distinguishing the Two Mechanisms

| Credential | Usage | Client Support |
|---|---|---|
| **User token** | Nexus user's username/token name code and password/pass code pair | `dotnet` CLI uses the NuGet source's username/password mechanism |
| **NuGet API key** | Dedicated API key issued via NuGet API-Key Realm | NuGet CLI `setapikey`; `dotnet` CLI has no equivalent `setapikey` |

**Sonatype documentation recommends using API tokens instead of Basic Auth with regular username/password.** For the `dotnet` CLI, current guidance is to use a **user token** as the username/password for the NuGet source. Do not use a `nuget.org` API key to authenticate against Nexus.

### Creating a User Token for dotnet

Log into Nexus with an authorized user:

1. Open My Account.
2. Select User Token → Access User Token.
3. Retrieve the name code and pass code pair per Nexus instructions.
4. Store this pair in a secret manager; never commit it to repositories.

Use that pair to add a V3 source in PowerShell:

~~~powershell
dotnet nuget add source "https://nexus.example.com/repository/nuget-group/index.json" --name "NexusGroup" --username "$env:NUGET_USERNAME" --password "$env:NUGET_PASSWORD" --store-password-in-clear-text --configfile ".\nuget.config"
~~~

`--store-password-in-clear-text` is required in environments without an available credential store, such as CI/Linux runners. On Windows developer workstations, an appropriate encrypted credential store may be used. If using this flag, the `NuGet.Config` containing credentials must be protected with ACLs and never committed.

### Using a NuGet API Key

To use a NuGet API key:

1. Enable **NuGet API-Key Realm** under Active Realms.
2. Grant the `nx-apikey-all` privilege to users/roles that need the feature.
3. Go to My Account → NuGet API Key → Access API Key to retrieve the key.
4. Regenerating the key invalidates the previous key.

With NuGet CLI:

~~~powershell
nuget setapikey "$env:NUGET_API_KEY" -Source "https://nexus.example.com/repository/nuget-hosted/"
~~~

With `dotnet` CLI, there is no `dotnet nuget setapikey` equivalent. Use a user token per Sonatype guidance for source authentication. When publishing, `dotnet nuget push --api-key` still expects an API key parameter per the push protocol; Nexus handles it based on configuration/realms and Sonatype's NuGet documentation for your instance. Verify the exact auth method with your Nexus version and client before standardizing CI.

### Never Store Credentials in Committed Files

Template using environment variables in `NuGet.Config`:

~~~xml
<configuration>
  <packageSourceCredentials>
    <NexusGroup>
      <add key="Username" value="%NUGET_USERNAME%" />
      <add key="ClearTextPassword" value="%NUGET_PASSWORD%" />
    </NexusGroup>
  </packageSourceCredentials>
</configuration>
~~~

`NuGet.Config` on Windows uses `%VARIABLE_NAME%` syntax to read environment variables. In Linux/macOS CI, verify client behavior/config and how the file is generated; do not assume shell `$VAR` syntax will be expanded inside XML by NuGet. A safe and verifiable approach is generating a temporary config file from secrets during the CI step and ensuring the file is never printed to logs.

## 9. Working with the dotnet CLI

### Adding a V3 Package Source

~~~bash
dotnet nuget add source \
  "https://nexus.example.com/repository/nuget-group/index.json" \
  --name NexusGroup
~~~

In authenticated environments, supply user tokens via `NuGet.Config`/secrets. A specific config file can be targeted:

~~~bash
dotnet nuget add source \
  "https://nexus.example.com/repository/nuget-group/index.json" \
  --name NexusGroup \
  --configfile ./nuget.config
~~~

Inspect sources:

~~~bash
dotnet nuget list source --configfile ./nuget.config
~~~

Do not print credentials for debugging; `list source` primarily confirms the registered source name/URL.

### Restoring Dependencies

Project with package references:

~~~xml
<ItemGroup>
  <PackageReference Include="Newtonsoft.Json" Version="13.0.3" />
  <PackageReference Include="Acme.Common" Version="2.4.0" />
</ItemGroup>
~~~

Run restore:

~~~bash
dotnet restore --configfile ./nuget.config
~~~

`Newtonsoft.Json` can be fetched via the proxy member; `Acme.Common` is fetched via the hosted member if present and included in the group. A successful restore does not automatically verify which member supplied a package if IDs collide across sources; check Nexus Browse/logs and dependency sources as needed for audits.

### Building and Packing Packages

~~~bash
dotnet build -c Release
dotnet pack -c Release -o ./artifacts
~~~

The `artifacts` folder will contain the `.nupkg` file, for example:

~~~text
artifacts/
  Acme.Common.2.4.1.nupkg
~~~

Versions must be incremented per policy. Before publishing, review package metadata (ID, version, authors, license, repository/project URL, dependency ranges) and inspect archive contents for files that should not be released.

### Pushing Packages to Hosted

~~~bash
dotnet nuget push ./artifacts/Acme.Common.2.4.1.nupkg \
  --source "https://nexus.example.com/repository/nuget-hosted/index.json" \
  --api-key "$NUGET_API_KEY"
~~~

Or use the configured source name:

~~~bash
dotnet nuget push ./artifacts/Acme.Common.2.4.1.nupkg \
  --source NexusHosted \
  --api-key "$NUGET_API_KEY"
~~~

`--api-key` does not always carry the exact same semantics between `nuget.org` and private feeds. For Nexus, align with the NuGet API-Key Realm/permissions or user-token authentication expected by the client. Do not take dummy `AZ` keys from Azure Artifacts examples for use on Nexus.

Nexus returns HTTP 400 when a package with the same ID/version already exists; the NuGet client's `dotnet nuget push --skip-duplicate` expects HTTP 409 and **is not supported by Nexus** according to Sonatype documentation. Do not rely on `--skip-duplicate` to turn duplicate-version errors into warnings; inspect hosted and bump versions per policy.

Sources: [Sonatype – NuGet CLI Usage](https://help.sonatype.com/en/nuget-cli-usage.html), [Microsoft – dotnet nuget push](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-nuget-push).

## 10. NuGet.Config Examples and Secure CI

### Consumer Source Config

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="NexusGroup" value="https://nexus.example.com/repository/nuget-group/index.json" />
    <add key="NexusHosted" value="https://nexus.example.com/repository/nuget-hosted/index.json" />
  </packageSources>
  <packageSourceCredentials>
    <NexusGroup>
      <add key="Username" value="%NUGET_USERNAME%" />
      <add key="ClearTextPassword" value="%NUGET_PASSWORD%" />
    </NexusGroup>
    <NexusHosted>
      <add key="Username" value="%NUGET_PUBLISH_USERNAME%" />
      <add key="ClearTextPassword" value="%NUGET_PUBLISH_PASSWORD%" />
    </NexusHosted>
  </packageSourceCredentials>
</configuration>
~~~

If anonymous read is enabled, omit `packageSourceCredentials`. With user tokens, `NUGET_USERNAME`/`NUGET_PASSWORD` are the Nexus-issued name code/pass code pair. Config files containing clear-text passwords in CI examples must be generated temporarily and protected.

### PowerShell Pipeline on a Windows Runner

Example CI job receiving secrets from a secret store as environment variables:

~~~powershell
$ErrorActionPreference = "Stop"
$configPath = Join-Path $env:RUNNER_TEMP "NuGet.Config"

@'
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="NexusGroup" value="https://nexus.example.com/repository/nuget-group/index.json" />
    <add key="NexusHosted" value="https://nexus.example.com/repository/nuget-hosted/index.json" />
  </packageSources>
  <packageSourceCredentials>
    <NexusGroup>
      <add key="Username" value="%NUGET_USERNAME%" />
      <add key="ClearTextPassword" value="%NUGET_PASSWORD%" />
    </NexusGroup>
    <NexusHosted>
      <add key="Username" value="%NUGET_PUBLISH_USERNAME%" />
      <add key="ClearTextPassword" value="%NUGET_PUBLISH_PASSWORD%" />
    </NexusHosted>
  </packageSourceCredentials>
</configuration>
'@ | Set-Content -LiteralPath $configPath -Encoding UTF8

try {
  dotnet restore .\src\Acme.Common\Acme.Common.csproj --configfile $configPath
  dotnet pack .\src\Acme.Common\Acme.Common.csproj -c Release -o .\artifacts
  dotnet nuget push .\artifacts\Acme.Common.2.4.1.nupkg --source NexusHosted --api-key $env:NUGET_API_KEY
}
finally {
  Remove-Item -LiteralPath $configPath -Force -ErrorAction SilentlyContinue
}
~~~

This is an illustrative skeleton; place config creation and push in appropriate jobs. `NUGET_API_KEY` must be supplied per Nexus's actual auth method; `NUGET_PUBLISH_USERNAME`/`PASSWORD` and `NUGET_API_KEY` are not arbitrarily interchangeable credential types. Ensure the runner does not retain workspaces containing credentials after the job.

### Linux Runner

On Linux, `NuGet.Config` with `ClearTextPassword` requires strict attention to file permissions. Without a secure credential provider, create a temporary file readable only by the owner:

~~~bash
umask 077
CONFIG_FILE="$(mktemp)"
trap 'rm -f "$CONFIG_FILE"' EXIT

cat > "$CONFIG_FILE" <<'EOF'
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="NexusGroup" value="https://nexus.example.com/repository/nuget-group/index.json" />
  </packageSources>
  <packageSourceCredentials>
    <NexusGroup>
      <add key="Username" value="%NUGET_USERNAME%" />
      <add key="ClearTextPassword" value="%NUGET_PASSWORD%" />
    </NexusGroup>
  </packageSourceCredentials>
</configuration>
EOF

dotnet restore --configfile "$CONFIG_FILE"
~~~

NuGet environment variable substitution uses `%NAME%`; the CI step must actually expose those environment variables to the NuGet process. If the runner or tool version does not substitute as expected, use a tested config/credential provider mechanism instead of writing literal passwords into the repository.

**Never enable shell tracing (`set -x`)**, echo secrets, or dump config to logs. After the job, confirm temporary files are removed; if the runner is non-ephemeral, also clean workspaces/caches containing package configs.

## 11. Verifying After Creation

### Checking the Repository List

In Nexus Browse, confirm:

| Repository | Expected Status | Evidence |
|---|---|---|
| nuget-hosted | Online / hosted | Can accept a test package |
| nuget-proxy | Online / proxy | V3 service index reachable, can fetch upstream |
| nuget-group | Online / group | Contains hosted and proxy members in proper order |

You can view the list via REST API:

~~~http
GET /service/rest/v1/repositories
~~~

This is a read-only API listing repositories; detailed NuGet group/hosted/proxy APIs have format-specific endpoints. Consult the OpenAPI/Swagger specification for your exact Nexus version before using GET/PUT/POST. Do not write scripts calling configuration write APIs based solely on unverified JSON examples.

### Checking the Service Index

~~~text
https://nexus.example.com/repository/nuget-hosted/index.json
https://nexus.example.com/repository/nuget-proxy/index.json
https://nexus.example.com/repository/nuget-group/index.json
~~~

Quick check:

~~~bash
for name in nuget-hosted nuget-proxy nuget-group; do
  curl --fail --silent --show-error \
    "https://nexus.example.com/repository/$name/index.json" \
    -o "/tmp/$name-index.json"
  echo "$name: OK"
done
~~~

If repositories require authentication, pass read credentials via secure environment variables and appropriate auth flags; never hardcode passwords in scripts. HTTP 200 alone is insufficient: the file must be valid V3 JSON containing the proper `resources`.

### Testing Restore from Both Sources

Select an uncached external package, such as an approved version of `Newtonsoft.Json`, and an internal package published to `nuget-hosted`, such as `Acme.Common` 2.4.1.

~~~bash
dotnet restore ./src/Acme.App/Acme.App.csproj \
  --source https://nexus.example.com/repository/nuget-group/index.json
~~~

Both the public package (from the proxy member) and the internal package (from the hosted member) are expected to resolve. If the package exists upstream but the first restore is slow, Nexus may be fetching and caching it.

### Testing Publish and Read-Back

In a test environment, create a distinct package ID/version, such as `Acme.Nexus.Lab` 0.1.0, and push it to hosted. Then restore or fetch metadata via the group:

~~~bash
dotnet nuget push ./artifacts/Acme.Nexus.Lab.0.1.0.nupkg \
  --source https://nexus.example.com/repository/nuget-hosted/index.json \
  --api-key "$NUGET_API_KEY"

dotnet add ./src/Acme.Verify/Acme.Verify.csproj package Acme.Nexus.Lab \
  --version 0.1.0 \
  --source https://nexus.example.com/repository/nuget-group/index.json
~~~

Do not reuse an existing package version if the deployment policy forbids redeployment. Inspect the component in Browse, package metadata, the `.nupkg` file, and checksums if required for auditing.

## 12. Symbol Packages and Chocolatey

### NuGet Symbol Packages

In Nexus releases supporting symbol server capabilities (Sonatype marks this feature from 3.95.0), NuGet hosted/proxy/group support `.snupkg` and the Microsoft Symbol Server Protocol. `.snupkg` symbol packages contain portable PDBs so debuggers can load symbols matching binaries.

Example project configuration:

~~~xml
<PropertyGroup>
  <IncludeSymbols>true</IncludeSymbols>
  <SymbolPackageFormat>snupkg</SymbolPackageFormat>
</PropertyGroup>
~~~

Build/pack and push:

~~~bash
dotnet pack -c Release -o ./artifacts
dotnet nuget push ./artifacts/Acme.Common.2.4.1.nupkg \
  --source https://nexus.example.com/repository/nuget-hosted/index.json \
  --api-key "$NUGET_API_KEY"
~~~

NuGet V3 hosted accepts `.snupkg` alongside `.nupkg`; `dotnet nuget push` can automatically upload a sibling `.snupkg` if present. A `.snupkg` without a corresponding `.nupkg` package can still be stored, but will not link to a parent component as expected, limiting indexing/search. Verify both package and symbol package in the same repository.

### Chocolatey

Sonatype added support for Chocolatey registries via NuGet repositories starting in Nexus 3.95.0. Chocolatey packages can be proxied/hosted and included in a group; the Chocolatey CLI can use NuGet V2/V3 depending on client/source. This is an additional capability for the NuGet group; verify client and actual repository version compatibility before deploying.

Do not confuse an ordinary NuGet feed group with a complete Chocolatey source configuration; package types, API key associations, and `choco` commands have specific details.

## 13. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| HTTP 502 from group on V3 restore | Group root URL missing `/index.json`, NuGet auto-detects V2 | Use the exact V3 service index URL |
| HTTP 404 | Wrong repository/path name, package/version absent, group missing member | Check endpoint and Browse each member |
| HTTP 401 | Wrong credentials or username/token | Verify user token/password and effective config source |
| HTTP 403 | Authenticated but missing read/add permissions | Check roles on group for restore, hosted for push |
| Push returns HTTP 400 | Package version already exists or rejected by policy | Bump version; do not rely on `--skip-duplicate` |
| Proxy does not fetch new packages | Upstream inaccessible/blocked, metadata cache, or negative cache | Check remote status, TTL, invalidate the right proxy |
| Restore succeeds via nuget.org but fails via Nexus | Group/member/proxy configuration or auth | Check service index, upstream, permissions, member order |
| Private package missing via group | Hosted member not in group, metadata out of sync, or wrong group URL | Check membership and metadata |
| `dotnet restore` works locally but fails in CI | Different `NuGet.Config` scope, credential store unavailable on runner | Use explicit `--configfile`, user token/runtime secrets |
| Credentials fail on Linux CI | Password stored encrypted via Windows store or unreadable config file | Use suitable user token, temp file ACL/`umask 077`, and clear config |
| `dotnet` does not recognize `setapikey` | .NET CLI has no NuGet CLI `setapikey` equivalent | Use user token for source auth; align push/API key flow |
| Duplicate ID/version with different content | Multiple members hold same package/version or overwritten release | Manage namespaces/order, keep versions immutable |
| NuGet audit/feed requests fail | Client calls vulnerability audit resource not proxied or network-blocked | Check NuGet client version, audit sources, and resource service index |
| Symbols/PDB fail to load | `.snupkg` missing, not in same repository, or symbol endpoint unconfigured | Check sibling `.snupkg`, SymSrv URL, and read permissions |

### Investigation Order

1. **Client and URL:** check `dotnet --info`, active `NuGet.Config`, and V2/V3 URLs.
2. **Service index:** GET the exact `.../index.json`; confirm JSON contains `resources`.
3. **Group:** verify member list, order, and format compatibility of hosted/proxy members.
4. **Hosted:** confirm package/version exists and whether deployment policy rejects duplicates.
5. **Proxy:** inspect remote URL, Online/Blocked status, outbound network, and caches.
6. **Credentials/roles:** identify account, user token/API key, and read or add privileges.
7. **Package:** inspect ID/version/metadata, signatures/symbols if applicable.

Do not conclude the server is broken from a single 401/403 error; do not delete blob data to fix URL/protocol mistakes. When encountering 502, verify V3 `/index.json` before changing permissions.

## 14. Deployment Checklist

### Repository

- [ ] `nuget-hosted` is NuGet hosted, Online, and uses an appropriate blob store.
- [ ] `nuget-proxy` points to an upstream using the proper protocol, e.g., NuGet.org V3.
- [ ] `nuget-group` contains the right hosted/proxy members in an approved order.
- [ ] V3 URLs for all three repositories end with `/index.json`.
- [ ] Version/deployment policy fits release packages and package lifecycle.
- [ ] Private packages are not exposed inside an overly broad read group.

### Client and Credentials

- [ ] `NuGet.Config` declares unique source keys, proper URLs, and clear configuration scope.
- [ ] Restore uses group; push targets hosted.
- [ ] Consumers use appropriate user tokens/credentials; publishers have add permission.
- [ ] API-Key Realm and `nx-apikey-all` are enabled/granted only when NuGet API keys are needed.
- [ ] Credentials are not committed; temporary files have restricted permissions and are cleaned after jobs.
- [ ] TLS, proxy, DNS, and outbound feed access work.

### Verification

- [ ] GET V3 service index returns valid JSON.
- [ ] Restoring packages from hosted via group succeeds.
- [ ] Restoring public packages from proxy via group succeeds.
- [ ] Pushing a test package to hosted succeeds.
- [ ] Consumer restores the newly published package via group.
- [ ] Duplicate versions are handled per policy without enabling unrestricted redeploy.
- [ ] CI logs do not leak tokens/passwords/API keys.
- [ ] `.snupkg`/symbol server tested if the project requires debug symbols.

## 15. Self-Check Questions

**Question 1.** Why does the NuGet V3 configuration for `nuget-group` require `/index.json` at the end of the URL?

*Hint:* That is the V3 service index. Omitting the suffix can cause the client to auto-detect V2/OData, leading to protocol mismatch and 502.

**Question 2.** Why do developers typically restore via the group while CI releases push to hosted?

*Hint:* The group aggregates read sources; hosted is the store receiving internal packages and enforcing dedicated publish policies.

**Question 3.** Does `dotnet` CLI have a `dotnet nuget setapikey` command equivalent to `nuget setapikey`?

*Hint:* No. According to Sonatype, `dotnet` CLI uses user tokens to authenticate NuGet sources; NuGet API-Key Realm is a separate mechanism.

**Question 4.** Why is `--skip-duplicate` not a suitable solution for pushing duplicate package versions on Nexus?

*Hint:* Nexus returns HTTP 400 when a package already exists; the NuGet client flag expects HTTP 409.

**Question 5.** Restore via the group returns 404 for an internal package, while accessing hosted directly works. What should be checked?

*Hint:* Group membership/order, group V3 URL, read permissions, and metadata/caches.

### Lesson Summary

NuGet on Nexus uses three repository types with distinct responsibilities: **hosted stores internal packages, proxy caches external feeds, and group unifies read endpoints**. Use V3 with `/index.json` URLs, restore via the group, and publish to hosted. `NuGet.Config` must separate sources and credentials, use Nexus user tokens/API keys suited to each client, and keep secrets out of Git. Validate with the service index, restore of both internal and public packages, test package push, and restore back via the group.

### References

1. [Sonatype – NuGet Repositories](https://help.sonatype.com/en/nuget-repositories.html) — overview of hosted/proxy/group, V2/V3, and NuGet features.
2. [Sonatype – Create a NuGet Repository](https://help.sonatype.com/en/create-a-nuget-repository.html) — repository creation workflow.
3. [Sonatype – Configure NuGet with Nexus](https://help.sonatype.com/en/configure-nuget-with-nexus.html) — V3 `/index.json`, `NuGet.Config`, credentials, API keys, and user tokens.
4. [Sonatype – NuGet CLI Usage](https://help.sonatype.com/en/nuget-cli-usage.html) — add source, restore, publish, symbols, and Chocolatey.
5. [Sonatype – API Reference](https://help.sonatype.com/en/api-reference.html) — REST endpoints for NuGet hosted/proxy/group.
6. [Microsoft – NuGet.Config Reference](https://learn.microsoft.com/en-us/nuget/reference/nuget-config-file) — `packageSources`, credentials, and source mapping.
7. [Microsoft – dotnet nuget add source](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-nuget-add-source) — registering feeds.
8. [Microsoft – dotnet nuget push](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-nuget-push) — publishing packages.
