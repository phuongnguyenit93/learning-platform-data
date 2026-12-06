# Choosing NuGet v2 or v3 Endpoints Based on Tool Requirements

> **Chapter:** Python and NuGet  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage, distribute, and control artifacts across the build/release pipeline, including hosted/proxy/group repositories, Maven, npm, Docker registry, retention policies, access control, CI/CD, backup, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:
1. Distinguish the NuGet v2 and NuGet v3 protocols, including how clients discover metadata, search packages, and download content.
2. Recognize OData-style v2 endpoints and v3 endpoints starting from `index.json`/service index.
3. Choose the appropriate endpoint for `dotnet`, NuGet CLI, Visual Studio, and legacy tools based on actual client capabilities.
4. Configure `NuGet.Config` with Nexus hosted/proxy/group; separate restore sources from push targets.
5. Verify authentication, TLS, package source mapping, caching, and publish permissions.
6. Diagnose endpoint compatibility errors, package metadata issues, 401/403/404, TLS errors, and restores from a clean environment.

## 1. Why Does NuGet Have Multiple Endpoints?

NuGet is the package management ecosystem for .NET. A package is typically a `.nupkg` file containing assemblies, `.nuspec` metadata, dependency declarations, and other assets. A client does not simply download a package file; beforehand, it must discover the source, locate versions, read metadata, and choose a package compatible with the target framework/runtime.

NuGet has multiple protocol generations for accessing package sources. **NuGet v2** typically uses an OData interface; **NuGet v3** uses a JSON service index to discover resource APIs. A single repository can expose multiple compatible endpoints to serve different clients.

With Sonatype Nexus Repository, common NuGet repository types are:

| Example Repository | Format + type | Role |
| --- | --- | --- |
| `nuget-hosted` | NuGet + hosted | Stores internal packages, receives publishes |
| `nuget-proxy` | NuGet + proxy | Proxies/caches packages from an upstream such as nuget.org |
| `nuget-group` | NuGet + group | Unified read endpoint combining hosted and proxy |

Repository names are examples. Clients normally **restore from the group**, while pipelines **push to hosted**. Do not push to a group or proxy under the assumption that every read endpoint accepts uploads.

~~~mermaid
flowchart LR
    C["dotnet / NuGet CLI / Visual Studio"] --> G["Nexus NuGet group"]
    G --> H["nuget-hosted"]
    G --> P["nuget-proxy"]
    P --> U["nuget.org upstream"]
    B["CI package publisher"] -->|"push"| H
~~~

## 2. NuGet v2: OData and Legacy Endpoints

NuGet v2 is typically based on an OData feed. Clients call endpoints to search for packages/versions, read metadata, and obtain download URLs. Queries can appear in URLs as `$filter`, `$orderby`, `$top`, `FindPackagesById()`, or equivalent routes.

The v2 endpoint is usually the repository's root URL, for example:

~~~text
https://nexus.example.com/repository/nuget-group/
~~~

Clients can send OData-style requests to this feed; the example URL is not universal across every Nexus setup. Depending on the recipe/version, Nexus may display a separate v2 or legacy feed URL.

### When Is v2 Useful?

- A legacy tool only supports NuGet v2.
- An older NuGet client version or integration does not understand the v3 service index.
- The organization must maintain compatibility with restore/publish workflows already validated on v2.

### Common Limitations

- The legacy OData query model can be inefficient for certain large-scale search/metadata operations.
- Clients may need to make multiple requests to traverse packages/versions.
- Newer features of the NuGet ecosystem are designed around v3 resources.
- Do not assume v2 is always more compatible merely because the URL is shorter or familiar.

## 3. NuGet v3: Service Index and Resources

NuGet v3 begins from a JSON **service index**. The endpoint typically takes the form:

~~~text
https://nexus.example.com/repository/nuget-group/v3/index.json
~~~

Clients read the service index to discover the resources provided by the server. Common resources in the NuGet v3 ecosystem include:

| Conceptual Resource | Role |
| --- | --- |
| `PackageBaseAddress` / flat container | Downloads specific package/version artifacts and reads lightweight package metadata |
| `RegistrationsBaseUrl` | Queries metadata/registration by package and version |
| `SearchQueryService` | Searches packages by keyword |
| `PackagePublish` | Package publishing resource when supported by server/client |
| `VulnerabilityInfo` or related resource | Provides advisory/vulnerability data when supported by the source |

Not every server exposes every resource. Clients must rely on the actual endpoint's service index rather than assuming fixed resource URLs.

### 3.1. Why Does the Service Index Matter?

Clients only need to know the service index; from the JSON document, they locate the needed resources. This allows the server to change internal resource paths without forcing clients to hard-code every endpoint.

Verify the service index with a browser or curl:

~~~bash
curl -fsS https://nexus.example.com/repository/nuget-group/v3/index.json
~~~

The response must be valid JSON listing resources and endpoints. If it returns an HTML login page, 404, a redirect to the wrong base path, or a TLS error, clients will fail to discover the service.

### 3.2. V3 Does Not Mean Every Operation Uses the Same URL

Restore/search/download are usually guided via resources inside the service index. Push may require a dedicated publish endpoint, and behavior depends on the server, NuGet client, and repository recipe. Therefore, distinguish:

- **Source URL:** the package source declared for restore/search.
- **Service index URL:** the v3 URL used to discover resources.
- **Push endpoint:** the hosted endpoint that receives package uploads.

Do not take `/v3/index.json` and treat it as the upload endpoint unless the Nexus UI/documentation explicitly specifies it.

## 4. Comparing v2 and v3

| Criterion | NuGet v2 | NuGet v3 |
| --- | --- | --- |
| API style | OData feed | JSON service index and resources |
| Typical endpoint | Root repository/feed URL | URL ending in `v3/index.json` |
| Capability discovery | Client understands OData routes/queries | Client reads service index |
| Package search | OData queries | Search resource if exposed |
| Package download | Feed provides package URL | Usually via flat-container/package resource |
| Compatibility | Useful for legacy clients/tools | Suited for modern NuGet clients |
| Performance/scalability | Can involve many OData queries | Separated resources, better optimized for concurrent client flows |
| Nexus configuration | v2 URL per repository recipe | v3 service index per repository recipe |

**V3 is generally the preferred choice for modern clients if both Nexus and tools support it.** V2 remains necessary when a legacy tool is incompatible with v3 or a specific workflow requires a v2 feed. Do not choose based solely on product name; check actual client versions and test restore/push.

## 5. Choosing an Endpoint by Tool

| Tool | Guidance | Practical Check |
| --- | --- | --- |
| `dotnet restore` / modern SDK | Prefer v3 when Nexus exposes it and SDK supports it | Add v3 source, clean restore, inspect diagnostic log |
| Modern `nuget.exe` | Use v3 if CLI version supports it; v2 when compatibility required | Check CLI version and `sources` command |
| Visual Studio/NuGet Package Manager | Choose endpoint matching the Visual Studio/NuGet client version in your environment | Browse, install, and restore from a clean solution |
| Legacy build agent | May require v2 if NuGet client lacks v3 service index support | Test on the actual agent/image |
| Third-party tools | Follow the protocol the tool officially supports | Verify endpoint, auth flow, and TLS with a small test |

You cannot assert that every `dotnet`, `nuget.exe`, or Visual Studio installation shares identical capabilities based on tool name alone. Record the **SDK, NuGet client, Visual Studio, and OS versions** in the compatibility matrix.

### 5.1. Decision Matrix

| Scenario | Recommended Decision | Rationale |
| --- | --- | --- |
| All modern clients tested successfully with v3 | Standardize on v3 as the primary source | Fewer endpoints, leverages modern API |
| One legacy build agent can only restore via v2 | Keep v2 during migration period | Avoid breaking un-upgraded pipelines |
| Developers use Visual Studio, CI uses dotnet SDK | Test both clients against the same group | Ensure consistent local and CI experience |
| Push and restore require different URLs | Declare read source and hosted push separately | Separate protocols/endpoints by operation |
| Unsure what Nexus exposes | Grab the URL from the repository's UI/Help | Avoid guessing paths |

## 6. Configuring NuGet.Config for Restore

NuGet reads configuration at multiple levels: machine-wide, user-level, and repository/solution-level. `NuGet.Config` can declare package sources, credentials, source mapping, and related policies. Solution-level configuration ensures developers and CI use the same sources; credentials should be injected outside version-controlled files.

Example using only Nexus group v3:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="nexus-v3" value="https://nexus.example.com/repository/nuget-group/v3/index.json" protocolVersion="3" />
  </packageSources>
</configuration>
~~~

`<clear />` removes previously inherited sources at the current configuration scope. This helps ensure builds do not silently download directly from `nuget.org`. Verify effective configuration because machine/user-level files may still apply depending on scope and merge order.

Example v2 source:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="nexus-v2" value="https://nexus.example.com/repository/nuget-group/" />
  </packageSources>
</configuration>
~~~

Keep the v2 source only if that endpoint is exposed by Nexus and tested successfully. Do not declare both URLs simultaneously just to improve restore chances without understanding how NuGet merges package sources.

### 6.1. Source Mapping and Dependency Confusion

NuGet supports package source mapping in compatible clients/configurations. It can restrict which package patterns are allowed from which sources. This is a valuable control when both internal and public packages exist.

Illustrative example:

~~~xml
<configuration>
  <packageSources>
    <clear />
    <add key="nexus" value="https://nexus.example.com/repository/nuget-group/v3/index.json" />
  </packageSources>
  <packageSourceMapping>
    <packageSource key="nexus">
      <package pattern="*" />
    </packageSource>
  </packageSourceMapping>
</configuration>
~~~

This example routes every package through a Nexus group. With multiple sources, map internal namespaces explicitly and route public packages through managed sources. Confirm that the NuGet client version supports source mapping; never copy a multi-source template without testing.

## 7. Configuring Credentials and Authentication

Group repositories may allow anonymous reads or require authentication; hosted publishing should require an identity with write permissions. Separate at minimum:

- **Restore identity:** permission to read metadata and packages via the group.
- **Publisher identity:** permission to push to the designated hosted repository.
- **Administrator identity:** Nexus administration, never used in build jobs.

`NuGet.Config` supports a `packageSourceCredentials` section in certain setups. Illustrative structure example:

~~~xml
<configuration>
  <packageSources>
    <add key="nexus-v3" value="https://nexus.example.com/repository/nuget-group/v3/index.json" />
  </packageSources>
  <packageSourceCredentials>
    <nexus-v3>
      <add key="Username" value="NUGET_READ_USER" />
      <add key="ClearTextPassword" value="READ_TOKEN_FROM_SECRET" />
    </nexus-v3>
  </packageSourceCredentials>
</configuration>
~~~

Values in the example are placeholders, not real credentials. Never commit real tokens to Git. NuGet passwords encrypted in some Windows environments can be tied to a specific user/machine and cannot be reused as shared credentials for Linux runners; avoid copying encrypted values across machines.

In CI, use secret stores and platform-supported authentication mechanisms. `dotnet nuget add source` can register sources and credentials; exact syntax depends on SDK/CLI. Example configuring a source without secrets:

~~~bash
dotnet nuget add source "https://nexus.example.com/repository/nuget-group/v3/index.json" --name nexus-v3
~~~

For credentials, supply them via secret/credential providers or tested environment variable mechanisms; avoid passing passwords directly on the command line where they can appear in process lists, shell history, or logs.

## 8. Restore and Push Are Two Separate Flows

Restore fetches packages from declared sources. Push sends a `.nupkg` to a NuGet hosted repository. The read source endpoint can be a v3 group, while the push endpoint is the hosted URL published by Nexus.

Example restore:

~~~bash
dotnet restore MySolution.sln --configfile NuGet.Config
~~~

Example listing sources:

~~~bash
dotnet nuget list source
~~~

Example pushing a packed package to hosted (illustrative endpoint; verify your Nexus upload endpoint before running):

~~~bash
dotnet nuget push ./artifacts/Acme.Data.1.4.0.nupkg --source https://nexus.example.com/repository/nuget-hosted/ --api-key NUGET_PUBLISH_KEY
~~~

`--api-key` in NuGet CLI is the client mechanism for sending a value to the server; how Nexus receives credentials/publish authorization depends on configuration. Do not treat an arbitrary API key string as self-generated permission; provision users/tokens and privileges per Nexus guidance. Never push to a group or proxy.

With `nuget.exe`, the syntax is typically `nuget push package.nupkg -Source <source> -ApiKey <value>`; with `dotnet nuget push`, use `--source`/`--api-key`. Verify the exact client version and upload endpoint before standardizing pipelines.

## 9. Verifying the v3 Service Index

The service index must return JSON, not an HTML login page. Example:

~~~bash
curl -i https://nexus.example.com/repository/nuget-group/v3/index.json
~~~

If the index is private, use an authentication method supported by Nexus. Never attach passwords to command URLs or logs. A 401 response when unauthenticated can be normal protective behavior; once credentials are sent, the client must be able to read JSON.

Inspect the service index contents by reviewing `resources` and identifying endpoints for search, registrations, package base address, or publish if provided by the server. Do not hard-code resource URLs into clients instead of using the service index.

For v2, test the feed URL using actual tools: clients may query metadata/OData or `$metadata`. Use an actual NuGet CLI/Visual Studio client to verify the feed is valid rather than relying solely on curl returning 200.

## 10. Testing from a Clean Machine

The objective is to verify that a fresh runner can restore dependencies from Nexus without relying on global package caches or sources configured on a developer laptop.

### 10.1. Recording the Toolchain

~~~bash
dotnet --info
dotnet --list-sdks
dotnet nuget list source
~~~

For `nuget.exe`, record `nuget help` or version via supported commands. For Visual Studio, record IDE and NuGet Package Manager versions. Test v2/v3 separately on the same toolchain.

### 10.2. Restoring with a Fresh Package Cache

The NuGet global packages folder can be redirected via the `NUGET_PACKAGES` variable or equivalent setting. PowerShell example:

~~~powershell
$env:NUGET_PACKAGES = Join-Path $env:TEMP ("nuget-clean-" + [guid]::NewGuid().ToString("N"))
dotnet restore .\MySolution.sln --configfile .\NuGet.Config --force
dotnet build .\MySolution.sln --no-restore
~~~

On Linux/macOS, create a new directory and export `NUGET_PACKAGES` before restoring. Use a fresh working directory/agent to avoid stale `obj/project.assets.json`; `--force` re-evaluates dependencies but does not clear Nexus-side caches.

Inspect diagnostic output/logs to confirm the source URL is the Nexus group. You can run `dotnet restore -v diag` in the lab; review logs before sharing since they may contain paths, private URLs, or sensitive data.

### 10.3. Comparative v2 and v3 Testing

1. Create two separate `NuGet.Config` files: one declaring v2, one declaring v3.
2. Use the same project, SDK, package references, and a fresh global packages folder for each run.
3. Run `dotnet restore` (or the actual target client) with each config.
4. Record success/failure, restore duration, request URLs, and client versions.
5. If a client does not support v3, retain the v2 endpoint as a time-bounded compatibility measure and schedule an upgrade.
6. Push a lab package to hosted, then restore it back via the group to prove the publish/consume path works.

Do not conclude v3 is better based only on a single successful index request; verify dependency restoration, package versions, authentication, and actual client behaviors.

## 11. Troubleshooting

| Symptom | Possible Cause | Investigation Steps |
| --- | --- | --- |
| `NU1301` or unable to load service index | Wrong URL, TLS, DNS, auth, or Nexus unresponsive | Open service index from the exact runner, check HTTP/TLS and logs |
| `401 Unauthorized` | Missing/wrong credentials, source name mismatch with credential mapping | Check source URL, auth config, and user identity |
| `403 Forbidden` | User authenticated but lacks read/push privilege | Check roles on group or hosted |
| `404 Not Found` | Wrong v2/v3 path, wrong repository name, or group missing member | Copy endpoint from Nexus UI, inspect hosted/proxy/group |
| Legacy client fails v3 restore | NuGet client does not support v3 service index/resources | Check version; try the v2 feed exposed by Nexus |
| Restore works but push fails | Using group URL, wrong push endpoint, or missing permissions | Use hosted upload endpoint and publisher identity |
| Package missing from group | Hosted not in group or cache/metadata not updated | Check hosted, group members, package ID/version |
| `NU1101` / package not found | Wrong package ID/version, source lacks package, or blocked by source mapping | Inspect package reference, source mapping, and endpoint |
| TLS/certificate error | Untrusted CA or hostname mismatch | Check chain/SAN/trust store from the runner |
| Difference between developer machine and CI | Config merge, SDK, cache, credentials, or different sources | Compare `dotnet --info`, source list, and effective `NuGet.Config` |
| Timeout/5xx | Nexus, reverse proxy, upstream, or network issue | Correlate timestamps, Nexus/upstream logs, and health |

### 11.1. Investigation Order

1. Record exact tool/client version, source name, endpoint, and restore/push command.
2. Determine whether the client is calling v2 or v3; inspect request URLs in diagnostic logs.
3. Check DNS, HTTPS certificate, and service index/feed from the failing runner itself.
4. Verify identity authentication before checking privileges; distinguish 401 from 403.
5. Confirm package ID/version exists on hosted/proxy and the group has the right members.
6. Audit package source mapping, source precedence, and global/Nexus caches.
7. Retry with a fresh config and package cache; save redacted logs.

Never resolve errors by adding `nuget.org` directly to sources if the goal is routing all packages through Nexus. Doing so can bypass proxies, audit policies, and internal package controls.

## 12. Migrating from v2 to v3

When upgrading clients, migrate endpoints in waves:

1. Inventory clients/agents: Visual Studio, .NET SDK, `nuget.exe`, build plugins, and third-party tools.
2. Confirm Nexus version/edition exposes the v3 service index for the target repositories.
3. Create a pilot v3 `NuGet.Config`; keep existing v2 sources for rollback during transition.
4. Run clean restores on representative solutions, covering private packages, transitive dependencies, and proxied packages.
5. Verify push against hosted separately; do not replace publish URLs with group URLs.
6. Migrate CI and developers in cohorts while monitoring `NU1301`, 401/403/404, latency, and missing packages.
7. Remove v2 from clients once no consumers depend on it and the rollback window expires.

Do not delete v2 repositories or swap endpoints across the board prior to inventory. Source URLs may live in multiple `NuGet.Config` files, pipeline templates, agent images, or IDE profiles.

## 13. Hands-on Lab: Selecting Endpoints by Toolchain

**Scenario:** The company has NuGet hosted `nuget-hosted`, proxy `nuget-proxy`, and group `nuget-group`. Developers use modern Visual Studio; one legacy build agent uses `nuget.exe`; modern CI uses the .NET SDK.

### Task A — Build a Compatibility Matrix

| Client | Exact Version | Tested Endpoint | Restore Result | Decision |
| --- | --- | --- | --- | --- |
| Visual Studio/NuGet | ? | v2 or v3 | ? | ? |
| `nuget.exe` | ? | v2 or v3 | ? | ? |
| `dotnet restore` | ? | v2 or v3 | ? | ? |
| Third-party tool | ? | Per documentation | ? | ? |

### Task B — Configure Sources

1. Obtain v2 and v3 endpoints from the Nexus NuGet repository UI/settings.
2. Create `NuGet.Config` using `<clear />` and only one group endpoint per test pass.
3. Create read-only credentials for restore; do not use administrator.
4. Test restoring a project containing both internal packages from hosted and public packages from proxy.
5. Use a new global packages folder to eliminate client cache interference.

### Task C — Publish and Verify

1. Build a lab `.nupkg` package with a new ID/version.
2. Push to `nuget-hosted` using the publisher identity.
3. Restore from `nuget-group` using the read identity.
4. Confirm package metadata, dependencies, and version are accurate.
5. Try targeting group as push destination or using read-only credentials in the lab to observe permission/endpoint errors.

### Acceptance Report

| Field | Data to Record |
| --- | --- |
| Nexus version/edition | Actual version |
| Repository | Hosted/proxy/group and format |
| V2 endpoint | URL published by Nexus |
| V3 endpoint | Service index URL |
| Client/toolchain | Visual Studio, SDK, `nuget.exe`, and versions |
| Config | Effective `NuGet.Config`, source name/mapping |
| Authentication | Read/publisher identities; do not record secrets |
| TLS | Hostname, CA, and verification result |
| Restore | Fresh cache, project, package ID/version, result |
| Push | Hosted endpoint and lab package |
| Evidence | Sanitized diagnostic log, request URLs, timestamps |

### Self-Assessment Questions

1. How does NuGet v2's OData feed differ from NuGet v3's service index?
2. Why do v3 endpoints commonly end with `v3/index.json`?
3. Which resources does the service index help clients discover?
4. Why cannot the group restore URL be used as a default push endpoint?
5. When a legacy client does not understand v3, what must be checked before falling back to v2?
6. Why must you test all of Visual Studio, `nuget.exe`, and `dotnet` SDK actually in use?
7. How do authentication and repository privileges differ?
8. Why is `packageSources/clear` needed in a pipeline required to route solely through Nexus?
9. What risks can package source mapping help mitigate?
10. Why does a successful restore on a laptop not guarantee a clean build agent will succeed?
11. When restore succeeds but push fails, which URLs and identities should be inspected?
12. What evidence should be retained when migrating NuGet sources from v2 to v3?

## 14. Key Takeaways

- **NuGet v2** uses an OData feed; **NuGet v3** uses a JSON service index to discover resources such as search, registration, and package content.
- V3 usually fits modern clients; v2 may be required for legacy build agents/tools. Decide based on tested client versions, not tool names alone.
- Obtain exact v2/v3 endpoints from the actual Nexus UI/version documentation. V3 service index URLs commonly use `/v3/index.json`; v2 URLs are typically the root feed.
- **Restore from group**, **push to hosted** using a publisher identity. Source URLs and upload endpoints serve separate roles.
- Use explicit `NuGet.Config`, source mapping where appropriate, valid TLS, and separate read/publish credentials; keep secrets out of Git and logs.
- Test on a fresh package cache with the actual Visual Studio, `nuget.exe`, and .NET SDK versions; record sources, requests, packages/versions, and results.
- Migrate v2 to v3 in waves, keep rollback available during migration, and retire legacy endpoints only after confirming no consumers remain.
