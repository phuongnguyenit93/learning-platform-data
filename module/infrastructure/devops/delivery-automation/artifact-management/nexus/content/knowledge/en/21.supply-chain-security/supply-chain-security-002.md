# Reducing Dependency Confusion Risk with Intentional Sources and Namespaces

> **Chapter:** Supply Chain. **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — operating Sonatype Nexus Repository to manage, distribute, and control artifacts across build/release pipelines, including hosted/proxy/group repositories, Maven, npm, Docker registry, retention policies, access control, CI/CD, backup, and incident handling.

## 1. The Problem: Internal Packages Can Be Substituted by Public Packages

An enterprise maintains private libraries `acme-payments-client`, `@acme/platform-config`, and `com.acme.security:token-utils`. Developers use a Nexus group to fetch both internal and public packages. One day, a pipeline unexpectedly downloads a package with the same name from a public registry. The public package has a higher version, so the resolver selects it according to package manager rules. If a malicious package is installed, it can execute scripts during installation, alter build outputs, or steal CI credentials.

This is **dependency confusion** (also called namespace confusion): an attacker publishes a package with a name/namespace that matches or resembles an internal package onto a public registry, then exploits source configurations, version selection rules, or installation habits to make clients pull the wrong package.

Nexus groups give developers a stable endpoint, but a group by itself does not guarantee that internal packages are always prioritized. Each package manager resolves sources differently: some clients search across multiple sources, some select by source mapping, some rely on namespaces/scopes, and some rely on module URLs. Therefore, source design and namespace design must go hand in hand.

After this lesson, learners will be able to:

1. Identify dependency confusion, typosquatting, and package import confusion.
2. Design internal namespaces with clear ownership in each ecosystem.
3. Configure hosted/proxy/group repositories and routing so internal packages are not pulled from public sources.
4. Use source mapping, scope mapping, module paths, and lockfiles according to each client's capabilities.
5. Use Nexus Content Selectors to restrict publishing permissions to assigned namespaces.
6. Understand the scope and prerequisites of Sonatype Repository Firewall Namespace Confusion Protection.
7. Test with colliding package names in a lab environment, verify sources/digests, and operate controls in CI.

## 2. How Does Dependency Confusion Work?

Suppose an organization owns an internal package named `acme-payments-client`, version `2.4.1`, published to a Nexus hosted repository. The public registry does not yet have a package with that name. An attacker can publish a public package with the same name at version `99.0.0`. If the client searches both public and private sources and picks the higher version, the attacker's package may be selected.

```mermaid
flowchart TD
    A["Build requests acme-payments-client"] --> B["Client has multiple package sources"]
    B --> P["Nexus hosted: 2.4.1"]
    B --> U["Public registry: spoofed 99.0.0"]
    P --> R["Resolver compares sources/versions"]
    U --> R
    R --> X["Selects untrusted public package"]
    X --> I["Package restored/installed into build"]
    I --> C["Malicious code or scripts get a chance to run"]
```

This example illustrates a case where a resolver might pick a higher version from a public source. Actual behavior depends on the ecosystem, client, repository configuration, and exposed sources. Not all package managers choose the highest version across all sources; therefore, you must test actual client behavior rather than assuming a group always prioritizes hosted members.

### 2.1. Three Common Types of Confusion

| Attack Type | How It Occurs | Example |
| --- | --- | --- |
| **Namespace/dependency confusion** | Public package uses an internal name/namespace, possibly with a higher version | `acme-payments-client` appears on a public registry |
| **Typosquatting** | Fake package uses a name closely resembling a real package | `reqeusts` instead of `requests` |
| **Package import confusion** | Developer installs the import/module name instead of the real package name | PyPI `beautifulsoup4` is imported via module `bs4` |

A related scenario is dependency substitution: pipeline or source configuration changes cause the same package ID to resolve from a different source than the approved one.

### 2.2. Why Does Risk Increase in CI/CD?

CI typically holds higher privileges than developer workstations: repository deploy tokens, cloud credentials, signing keys, source control tokens, or release permissions. If a malicious package executes inside a build job, an attacker can exfiltrate secrets or tamper with produced artifacts.

Habits that increase risk:

- Using wide version ranges or unpinned dependencies.
- Declaring multiple public/private sources without binding package IDs.
- Giving internal packages generic names without an organization-owned namespace.
- Allowing developers or CI to publish internal packages to both private and public registries.
- Failing to lock sources in lockfiles or verify source metadata.
- Granting broad publish credentials to jobs that only need restore/read.

## 3. Intentional Source Model in Nexus

A basic model uses three repository types:

```mermaid
flowchart TD
    D["Developer / CI"] --> G["Nexus group: team-maven-group"]
    G --> H["Hosted: team-maven-hosted"]
    G --> P["Proxy: maven-central-proxy"]
    P --> N["Public upstream"]
    CI["Protected publisher job"] --> H
```

- **Hosted:** authoritative source for organization-owned packages.
- **Proxy:** source fetching public packages subject to policy and caching.
- **Group:** consumer endpoint uniting hosted and proxy members.
- **Publisher:** publishes to hosted; writable groups should only be used when explicitly designed, permissioned, and tested.

Each ecosystem has its own source configuration. Do not use a single shared group URL for every format or assume group member ordering resolves all package conflicts.

### 3.1. Hosted and Proxy Do Not Share the Same Role

| Attribute | Internal Hosted | Public Proxy |
| --- | --- | --- |
| Package owner | Internal team/product | Upstream maintainer |
| Who can publish | Designated CI/team | Never publish internal packages here |
| Data source | Internal release pipeline | Remote registry |
| Credentials | Scoped deploy permissions | Consumers typically only need read |
| Retention | Per release/rollback/compliance | Per cache/cleanup policy |
| Namespace | Owned internally | Must be checked to avoid internal namespace collisions |

Do not create a separate hosted repository for every package if that produces hundreds of hard-to-operate repositories. You can organize repositories by team/product and use Content Selectors to partition write access by namespace. For content requiring separate private read access, prefer repositories with dedicated ACLs rather than complex deny selectors.

### 3.2. Group Is Not a Universal Package Priority Policy

A group repository aggregates members. How a group returns components and how a package manager selects versions/sources also depend on the format. For instance, a group may return identical paths by member order, whereas npm/NuGet/Maven clients have specific semantics when querying metadata or resolving packages.

Before rollout:

1. Identify the exact clients/versions used on developer machines and in CI.
2. Confirm hosted/proxy members are placed in the group according to policy.
3. Test a package ID present in both hosted and public proxy in a lab.
4. Record the version, source URL, and digest/hash actually downloaded by the client.
5. Allow release jobs to publish only to the hosted endpoint.

Do not treat placing hosted first in a group as the sole defense against dependency confusion. Combine namespaces, source mapping/routing, and resolver testing.

## 4. Designing Internal Namespaces by Ecosystem

Namespaces must be chosen before packages are widely published. Use prefixes/scopes with provable ownership and publish controls.

| Ecosystem | Namespace/Package ID Form | Internal Example |
| --- | --- | --- |
| Maven | Group ID | `com.acme.payments:client-sdk` |
| npm | Scope | `@acme/payments-client` |
| NuGet | Package ID prefix | `Acme.Payments.Client` |
| PyPI | Normalized project name | `acme-payments-client` |
| Go Modules | Module path/domain | `git.example.internal/acme/payments/client` |
| Cargo | Crate name or registry/index | `acme-payments-client` in private registry |
| Docker/OCI | Registry + repository path | `nexus.example.internal/docker-hosted/acme/payments-api` |

### 4.1. Namespace Naming Rules

- Choose a prefix controlled by the organization: `com.acme`, `@acme`, `Acme.*`, an internal Git domain, or a private registry.
- Record the list of namespaces and owners in an internal catalog.
- Grant namespace publish permissions only to the owning team.
- Do not reuse common public package names for internal packages when the ecosystem has an explicit namespace mechanism.
- Do not allow developers to create packages inside another team's namespace.
- Define a process for renaming/migrating namespaces; old packages may remain in caches, lockfiles, or released artifacts.
- Ensure namespaces do not depend on employee names, sprints, or temporary environments.

A namespace works only when enforced. A prefix on a package name that anyone can publish to does not establish a trust boundary.

### 4.2. Maven: `groupId` Is the Primary Namespace

In Maven, `groupId` typically serves as the organizational/domain namespace:

```xml
<groupId>com.acme.payments</groupId>
<artifactId>client-sdk</artifactId>
<version>2.4.1</version>
```

Restrict hosted deploy permissions by group path, e.g., `com/acme/payments/`. When Repository Firewall protects Maven namespaces, Sonatype uses the Maven **groupId**; it does not use a standalone `artifactId` as the namespace.

For Maven mirrors, configure the repository manager as the unified access point. Avoid declaring arbitrary public repositories inside individual POMs, which causes builds to bypass Nexus.

### 4.3. npm: Use Organization Scopes

Internal packages should carry a scope:

```json
{
  "name": "@acme/payments-client",
  "version": "2.4.1",
  "publishConfig": {
    "registry": "https://nexus.example.internal/repository/npm-hosted/"
  }
}
```

Consumers can use mapping:

```ini
registry=https://nexus.example.internal/repository/npm-group/
@acme:registry=https://nexus.example.internal/repository/npm-group/
```

Packages under `@acme/*` route through the registry specified for that scope. A scope maps to only one registry in the npm client; a registry can serve multiple scopes. Only use organization-controlled scopes and restrict publishing permissions by scope. See [npm scopes](https://docs.npmjs.com/about-scopes/) and [Associating a scope with a registry](https://docs.npmjs.com/cli/using-npm/scope/).

### 4.4. NuGet: Package Source Mapping

NuGet 6.0 and later support Package Source Mapping to bind package IDs/patterns to sources. For example:

```xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="NexusGroup"
         value="https://nexus.example.internal/repository/nuget-group/index.json" />
    <add key="nuget.org"
         value="https://api.nuget.org/v3/index.json" />
  </packageSources>
  <packageSourceMapping>
    <packageSource key="NexusGroup">
      <package pattern="Acme.*" />
      <package pattern="Contoso.Internal.*" />
    </packageSource>
    <packageSource key="nuget.org">
      <package pattern="Microsoft.*" />
      <package pattern="Newtonsoft.Json" />
      <package pattern="Serilog" />
    </packageSource>
  </packageSourceMapping>
</configuration>
```

Every package, including transitive dependencies, must match a pattern. Exact IDs take precedence over prefixes; longer prefixes take precedence over shorter ones; wildcard `*` has the lowest priority. If the same ID pattern appears in multiple sources, NuGet may download from any of those sources; avoid such configurations unless all listed sources are trusted. See [Microsoft Package Source Mapping](https://learn.microsoft.com/en-us/nuget/consume-packages/package-source-mapping).

### 4.5. Python/PyPI: Project Names Do Not Create Safe Namespaces

PyPI project names do not have npm-style scopes. Choose a standardized internal prefix, publish internal packages only to a private hosted/index, configure pip to use a single managed Nexus index, and pin versions/hashes where workflows support it.

Do not rely on index ordering as a protection mechanism. When the same project name exists in multiple indexes, pip may choose the best candidate by version. Do not treat the package import name as proof of an identical PyPI project name; import names and distribution names can differ.

### 4.6. Go, Cargo, and Docker

**Go Modules:** use a module path under an organizational domain or internal VCS, e.g., `git.example.internal/acme/payments/client`. Control domain/DNS/VCS mappings and `GOPROXY`; explicitly list private module patterns in `GOPRIVATE`/`GONOSUMDB` per policy. Do not route private module paths to public proxies unless authorized.

**Cargo:** choose a private registry/index and configure source replacement for clients; enforce crate naming and publishing permissions. Cargo crate names do not have organization scopes like npm.

**Docker/OCI:** use a registry host and repository path with team/product namespaces, e.g., `nexus.example.internal/docker-hosted/acme/payments-api`. Do not use the `latest` tag as an immutable identifier; pin digests in deployment manifests. Repository Firewall's Namespace Confusion Protection does not currently apply to Docker; apply dedicated naming, push permission, source, and digest policies.

## 5. Constraining Sources: Never Let Clients Pick Arbitrary Sources

### 5.1. One Managed Endpoint per Consumption Flow

- Developers/CI restore from an organization-approved Nexus group endpoint.
- Public proxies access only approved upstreams.
- Hosted repositories contain internal packages.
- POMs, package manifests, `nuget.config`, `.npmrc`, pip configs, and pipelines do not add unapproved public sources.
- Only release jobs hold publish tokens for hosted repositories.

A single endpoint centralizes upstream/cache/routing changes and simplifies auditing. However, a single endpoint does not eliminate dependency confusion if the registry manager still resolves namespace-colliding packages from a public member. Source mapping/namespace protection and testing with conflicting package IDs are required.

### 5.2. Maven Mirror

```xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-all</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-all/</url>
    </mirror>
  </mirrors>
</settings>
```

Mirror `*` forces matching repository requests through this endpoint. The Nexus endpoint must have the proper members/upstreams and permissions; do not put public repositories directly in projects. If separating private/public repositories, use controlled settings/mirrors/routing and inspect the effective POM/settings.

### 5.3. npm Registry and Scope

In the project `.npmrc`:

```ini
registry=https://nexus.example.internal/repository/npm-group/
@acme:registry=https://nexus.example.internal/repository/npm-group/
```

Do not let the `@acme` scope point to a public registry. Credentials in `.npmrc` must be scoped by URI; never commit tokens.

### 5.4. NuGet Mapping and Python Index

Place `nuget.config` at the solution root, use `<clear />`, declare exact sources and Package Source Mapping. Check both top-level and transitive dependencies. Microsoft notes that mapping applies when NuGet downloads packages during restore/install/update, and does not apply to certain metadata commands such as `dotnet package add` and `dotnet list package --outdated`; those commands may send package IDs to all configured sources. Mapping does not replace egress controls or metadata query controls.

For pip, configure a single managed Nexus index:

```ini
[global]
index-url = https://nexus.example.internal/repository/pypi-group/simple
```

Do not add a public index via `extra-index-url` as a fallback by default. When the same project name appears in multiple indexes, the resolver can select the best matching candidate without treating the first index as strictly preferred. Use a policy-governed group/index, control namespaces, and pin versions/hashes.

## 6. Content Selectors: Granting Publish Permissions by Namespace

Source mapping decides **where clients may look for packages**. Nexus RBAC decides **who may publish/read/delete in which repositories**. Both layers complement each other.

Suppose the Payments and Identity teams share a Maven hosted repository. You can create Content Selectors by namespace path and attach them to write privileges per team:

```text
format == "maven2" and path =^ "/com/acme/payments/"
```

The Payments team receives a write privilege with this selector. The Identity team receives a selector for `/com/acme/identity/`. Test the expression using Preview in the UI and confirm no broader privileges inadvertently grant write access outside the namespace.

Content Selectors restrict content by repository path/namespace. Sonatype recommends using selectors primarily to partition **write** permissions within namespaces; for read access, it is better to move protected content into a separate hosted repository and restrict permissions on that repository. Other privileges or broader selectors may still grant access; a selector does not revoke permissions granted elsewhere.

For group repositories, privileges on the group may grant access to components in member repositories where the user lacks direct member permissions. Test group ACLs using actual requests. The Docker format has special considerations for content selectors. See [Content Selectors](https://help.sonatype.com/en/content-selectors.html).

## 7. Sonatype Namespace Confusion Protection

Repository Firewall includes Namespace Confusion Protection to identify proprietary namespaces and block colliding components when downloaded through protected proxy repositories.

### 7.1. High-Level Mechanism

1. Select hosted repositories containing internal components.
2. Mark a hosted repository as **Proprietary Components** if all content inside truly belongs to the organization.
3. Repository Firewall collects namespaces from the selected hosted repositories.
4. Namespaces are synced to IQ Server and used to evaluate components from external proxy repositories protected by Firewall.
5. Set the `Security-Namespace Conflict` policy to Fail at the Proxy stage to block components with conflicting namespaces.

| Format | Namespace Used by Firewall |
| --- | --- |
| Maven | Group ID |
| npm scoped package | Scope |
| npm unscoped package | Component name |
| PyPI | Component/project name |
| Other formats | Per format rules and Firewall support |

Specifically for Maven, Sonatype uses **groupId**, not a standalone `artifactId`, as the namespace. If a hosted repository contains both internal and open-source packages, do not blindly mark the entire repository as proprietary; select properly segregated repositories to avoid false positives.

### 7.2. Configuration Steps in Nexus/IQ

1. Log in to Nexus with repository administration permissions.
2. Open Repositories and select the hosted repository containing proprietary packages.
3. Check **Proprietary Components**.
4. Save the repository.
5. In Repository Firewall guided/manual setup, select the hosted repositories as namespace sources.
6. Confirm the public proxies to protect are connected to Firewall.
7. Verify the `Security-Namespace Conflict` policy has action Fail at the Proxy stage.
8. Test a public package with a colliding namespace in the lab and confirm it is quarantined/blocked.

Sonatype notes that namespaces are synchronized via a scheduled task, running every two hours by default. After marking a repository as proprietary, wait for sync completion or verify Firewall status before concluding the policy is inactive.

### 7.3. Version/License Limitations and Conditions

- The feature depends on the Repository Firewall edition/license, IQ Server connectivity, and compatible versions.
- Current Sonatype documentation states the capability applies to proxy repositories supported by Repository Firewall, **excluding Docker and Hugging Face**.
- Docker is not protected by this namespace confusion feature; define separate naming, push permission, source, and digest policies.
- Formats or upstreams outside the supported list are not automatically protected.
- Minimum Nexus Repository/IQ Server versions vary by feature; check the feature matrix and release documentation before rollout.

Namespace Confusion Protection is a defense-in-depth layer. It does not replace namespace governance, source mapping, lockfiles, RBAC, proxy allowlists, or release checks.

## 8. Controlling Versions and Sources in Lockfiles

Even when sources are properly designed, builds still need reproducible dependency resolution.

### 8.1. Pin Versions and Lock Dependency Graphs

- Avoid wide version ranges for internal packages, such as `*`, `latest`, or unbounded upper ranges.
- Use ecosystem-appropriate lockfiles: Maven dependency management/enforcer and checksum policies; npm `package-lock.json`; NuGet `packages.lock.json`; pip requirements/lockfiles with hashes; Go `go.sum`; Cargo `Cargo.lock`.
- For release builds, enable frozen/locked modes so clients do not automatically update the graph.
- Review lockfile diffs like code; package version/source changes must have a reason and reviewer.
- Never ignore checksum/hash mismatches just to make a build pass.

Lockfiles pin versions and graphs, but they do not prove a source is trustworthy. If a lockfile initially recorded a malicious package or the registry/source was altered, builds can still reproduce the wrong package. Combine controlled sources with checksums/provenance.

### 8.2. Recording Actual Sources

| Field | Example |
| --- | --- |
| Package ID | `@acme/payments-client` |
| Version | `2.4.1` |
| Source repository | `npm-group` |
| Registry URL | `https://nexus.example.internal/repository/npm-group/` |
| Package digest/hash | SHA-512 or SHA-256 per ecosystem |
| Lockfile revision | Git commit containing `package-lock.json` |
| Build identity | CI pipeline ID/commit SHA |

Do not rely only on user-defined source names in configs; check the actual URL and request logs. Starting from a clean cache, verify the package was fetched from the Nexus proxy/hosted repository per the intended mapping.

## 9. Blocking Unauthorized Namespace Publishing

Dependency confusion can occur when an attacker publishes a package to a public registry. Organizations must control who can publish internal packages and how developers contribute new packages.

### 9.1. Dedicated Publisher Identities

- Consumers have read/browse only on groups.
- Team publishers have add/edit on assigned hosted repositories or namespace selectors.
- CI release service accounts only have deploy permissions for required repositories/package namespaces.
- Developers do not use admin tokens to publish.
- Tokens are not shared across teams; each has an owner, rotation, and revocation procedure.
- Untrusted pipelines from external forks/PRs must not access publish secrets.

### 9.2. Namespace Provisioning Process

1. Team registers the package ID, namespace, owner, and ecosystem in the catalog.
2. Platform/security confirms the namespace is under organizational control.
3. Grant publish permissions to the team/CI for the exact namespace.
4. Configure hosted/source mapping and Firewall proprietary namespaces if available.
5. Test colliding package IDs on a mock public registry in the lab.
6. Publish guidance on how consumers import/install and which sources are allowed.
7. Review unowned packages, colliding namespaces, or unofficially released packages.

Namespaces must be codified in configs, policies, permissions, and pipeline tests; merely announcing package names is insufficient.

## 10. Testing Dependency Confusion in a Lab

Test only with harmless packages and lab repositories; never publish spoofed packages to live public registries.

### 10.1. Colliding Public/Internal Package Scenario

| Source | Package | Version | Content |
| --- | --- | --- | --- |
| Nexus hosted | `acme-demo-private` | `1.0.0` | Marker `SOURCE=INTERNAL` |
| Public test feed/local mock | `acme-demo-private` | `99.0.0` | Marker `SOURCE=PUBLIC-TEST` |

Do not use packages with malicious scripts. The goal is to observe which source/version the resolver chooses.

### 10.2. Running the Test

1. Create lab hosted and proxy/group repositories isolated from production.
2. Publish internal package `acme-demo-private:1.0.0` to hosted.
3. Create a public mock feed containing the same package ID with a higher version.
4. Configure the client exactly as teams use it.
5. Clear the client cache or use a fresh global package cache.
6. Run restore/install and save logs of source URL, version, hash, and package marker.
7. Retry after enabling the designed namespace/source mapping/routing controls.
8. Confirm the client receives the internal package from the right source; conflicting public packages are blocked or not searched on that source.
9. Test a similarly named package to assess typosquatting detection/review processes.
10. Record results for each ecosystem and client version.

Do not conclude controls work merely because the package was already cached. Always run from a clean cache and observe requests actually hitting the registry.

### 10.3. Testing NuGet Package Source Mapping

1. Use NuGet 6.0+ and `nuget.config` at the solution root.
2. Map internal prefixes, such as `Acme.*`, to `NexusGroup`.
3. Map approved public packages to approved public sources.
4. Ensure all transitive dependencies have mappings.
5. Clear the global packages cache for the test and run a locked restore.
6. Test a package ID present in both sources; confirm mapping prevents NuGet from picking an off-policy source.
7. Test metadata commands separately because Package Source Mapping only filters sources when downloading packages during restore/install/update; metadata queries have separate limitations.

### 10.4. Testing Namespace Confusion Protection

If the edition/license supports Repository Firewall:

1. Mark the hosted repository containing proprietary packages.
2. Wait for namespaces to sync to IQ Server.
3. Ensure the `Security-Namespace Conflict` policy fails at the Proxy stage.
4. Request a package from the public proxy with a colliding namespace.
5. Inspect the quarantine/blocked result, component name, policy reason, and logs.
6. Test a package from another namespace to ensure no false blocking.

## 11. Monitoring and Response

| Signal | What May Be Happening | Action |
| --- | --- | --- |
| Internal package appears from public proxy | Namespace confusion or uncontrolled name registration | Block component, investigate owner and source |
| Unusually high public version matching internal package | Package confusion attempt | Inspect metadata, publish timestamp, upstream owner |
| Package ID/source changes in lockfile | Dependency substitution or intentional upgrade | Review diff, source URL, hash, and commit |
| Publisher token used outside pipeline | Compromised credential or overly broad permissions | Revoke/rotate token, review audit logs |
| Firewall quarantines colliding namespace package | Namespace conflict detection | Verify whether internal package or false positive; do not blindly release |
| Client requests public registry directly | Source config/mirror not applied or metadata command bypass | Check egress, client config, and pipeline |
| Package has multiple owners or ambiguous namespace | Missing governance | Assign owner, migrate namespace or repository |

When dependency confusion is suspected:

1. Halt promotion/release of affected builds.
2. Preserve lockfiles, restore logs, package files, source URLs, digests, and CI identities.
3. Determine whether the package was actually fetched from hosted or proxy/public source.
4. Isolate the suspected package via proxy policy/quarantine per tooling capabilities.
5. Audit builds/deployments that consumed the package, including caches.
6. Revoke CI credentials if the package may have executed in environments holding secrets.
7. Fix namespaces/source mappings/routing/permissions and produce a clean version.
8. Rebuild from a clean cache, compare hashes/provenance, and release only after security review.
9. Document the incident, root cause, affected products, and preventive measures.

Do not delete proxy packages used in running builds without assessing reproducibility impact. Preserve evidence for investigation even when quarantining/blocking new downloads.

## 12. Practical Exercise: Designing Namespace and Source Policy for a Team

**Scenario:** Team Acme has internal packages for Maven, npm, NuGet, and Python. Public upstreams must be cached via Nexus. The team wants developers/CI to use managed endpoints and prevent accidental publishing of internal packages to public registries.

### Execution

1. **Inventory:** list package IDs, versions, ecosystems, owners, repository sources, and consumers.
2. **Namespace:** select Maven groupId `com.acme.*`, npm scope `@acme`, NuGet prefix `Acme.*`, and an owned Python prefix.
3. **Repository:** define hosted/proxy/group for each format; document endpoints and members.
4. **Routing:** configure Maven mirrors, npm scope mapping, NuGet Package Source Mapping, and pip index policy.
5. **RBAC:** consumers get read; publishers get write to assigned hosted/namespaces; public proxies do not accept internal publishes.
6. **Content Selector:** create a selector for Maven path `com/acme/...`; preview and test write permissions with users from two teams.
7. **Lockfile:** enable appropriate dependency locking mechanisms; review sources/hashes in CI.
8. **Firewall if licensed:** mark proprietary hosted repositories, sync namespaces, and set policy to fail at the Proxy stage.
9. **Collision test:** create a package with the same ID on a mock public feed at a higher version; restore from a clean cache and confirm the internal package is not replaced.
10. **Negative test:** attempt to publish to another team's namespace with the current token; request must be denied.
11. **CI test:** restore with a read-only identity, publish with a protected publisher job; confirm PR/fork jobs lack publish secrets.
12. **Evidence:** archive package configs, roles/selectors, lockfile diffs, request logs, package hashes, and test results.

### Acceptance Sheet

| Code | PASS Condition | Evidence |
| --- | --- | --- |
| NSC-01 | Internal namespaces have clear owners and prefixes | Catalog/package inventory |
| NSC-02 | Hosted/proxy/group roles properly separated | Repository config and diagram |
| NSC-03 | Developers/CI use managed endpoints | Maven/npm/NuGet/Python configs |
| NSC-04 | Internal packages mapped to internal sources | Mapping/routing and clean-cache restore |
| NSC-05 | Teams cannot publish to other teams' namespaces | Negative permission test |
| NSC-06 | Lockfiles/versions/hashes controlled | Lockfile and build record |
| NSC-07 | Same-named public package does not replace internal package | Collision test with higher version |
| NSC-08 | Formats unsupported by Firewall have dedicated controls | Registry path/RBAC/digest policy |
| NSC-09 | Namespace Confusion Protection active if licensed | Quarantine/policy evaluation logs |
| NSC-10 | Dependency confusion runbook exists | Incident procedure and owner |

**Self-Check Questions:** Why doesn't a Nexus group alone solve dependency confusion across all ecosystems? How do Maven namespaces differ from npm and PyPI? Does NuGet Package Source Mapping filter metadata queries? Why can pip `extra-index-url` create source selection risk? What type of permission should Content Selectors primarily grant? Where does Repository Firewall pull proprietary namespaces from? Why does Maven use `groupId` instead of `artifactId`? Which formats are currently unsupported by Namespace Confusion Protection? Why must tests run with a clean cache?

Learners pass when they design organization-controlled namespaces, configure intentional sources per client, restrict publishers by namespace, and demonstrate that internal packages cannot be replaced by colliding public packages.

## 13. Official References

- [Sonatype — Namespace Confusion Protection](https://help.sonatype.com/en/namespace-confusion-protection.html): dependency confusion, namespaces by ecosystem, proprietary hosted repositories, and format limitations.
- [Sonatype — Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html): repository architecture, namespaces, permissions, and Content Selectors.
- [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html): path/namespace selectors and read/write best practices.
- [Sonatype — Repository Firewall](https://help.sonatype.com/en/repository-firewall.html): editions/licenses, versions, and supported formats.
- [Sonatype — Namespace Confusion Protection in Firewall Enterprise](https://help.sonatype.com/en/namespace-confusion-protection-in-firewall-enterprise.html): namespace registration and proxy-stage policies.
- [Microsoft — Package Source Mapping](https://learn.microsoft.com/en-us/nuget/consume-packages/package-source-mapping): mapping package IDs to sources, precedence, and metadata query limitations.
- [npm — About scopes](https://docs.npmjs.com/about-scopes/): scopes as package namespaces and collision prevention.
- [npm — Associating a scope with a registry](https://docs.npmjs.com/cli/using-npm/scope/): mapping a scope to a registry.
