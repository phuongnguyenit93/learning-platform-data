# Creating a Maven Proxy Repository to Maven Central or External Maven Repositories in Sonatype Nexus

## 1. Objectives and Real-World Scenario

Sonatype Nexus Repository helps DevOps teams manage, distribute, and control artifacts across the build and release pipeline. For Java applications, Maven must download dependencies, parent POMs, BOMs, Maven plugins, and metadata files from various repositories. If every developer workstation or CI runner reaches the Internet directly, the organization loses visibility and control over package sources, access permissions, network traffic, and upstream outages.

A **Maven 2 proxy repository** in Nexus acts as an intermediary: the Maven client sends requests to Nexus; Nexus fetches artifacts from an **upstream Maven repository** when needed and caches them for subsequent requests. Maven Central is the classic example with its official URL `https://repo.maven.apache.org/maven2/`. The same model applies to vendor or partner Maven repositories.

This lesson in the **Maven Repositories** chapter focuses on the workflow:

1. Preparing the upstream URL and distinguishing hosted, proxy, and group repositories.
2. Creating the Maven 2 proxy `maven-central-proxy` with appropriate policies.
3. Configuring the `maven-public` group and Maven `settings.xml`.
4. Testing a Maven dependency download; verifying local cache and Nexus cache.
5. Handling external Maven sources requiring authentication, HTTPS, networking, and metadata caching.
6. Enforcing access control, supply-chain security, and CI/CD operations.

Repository names, the `nexus.example.org` domain, internal packages, and vendor addresses are **examples**. Field labels, buttons, and defaults in Nexus may vary by version/edition; check the documentation and UI of your deployed version before applying changes.

## 2. How Does a Maven Proxy Work?

### 2.1. Request flow and on-demand caching

Suppose CI needs the library `org.apache.commons:commons-lang3:3.14.0`. Maven fetches the POM at path:

```text
org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom
```

If Maven points to the Nexus proxy, the request goes to:

```text
https://nexus.example.org/repository/maven-central-proxy/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom
```

```mermaid
sequenceDiagram
    participant M as Maven client / CI
    participant N as Nexus maven-central-proxy
    participant B as Proxy cache / Blob store
    participant U as Maven Central (upstream)
    M->>N: GET commons-lang3-3.14.0.pom
    N->>B: Check cache and metadata
    alt Cached content is still valid
        B-->>N: Return stored POM bytes
    else Need to fetch or revalidate upstream
        N->>U: HTTP request per cache policy
        U-->>N: Artifact, metadata, or HTTP status
        N->>B: Store cached content/metadata
    end
    N-->>M: Response to Maven
```

A proxy **does not pre-download the entirety of Maven Central**. Nexus fetches each asset on demand. A first build often downloads far more than the direct JAR: parent POMs, BOMs, transitive dependencies, plugins, and plugin POMs. Cached files can be reused per policy; anything never previously requested will not automatically be available if upstream becomes unreachable.

### 2.2. How do hosted, proxy, and group differ?

| Repository type | Content source | Purpose | Examples |
| --- | --- | --- | --- |
| **Hosted** | CI or authorized publishers | Stores internal artifacts, releases, and snapshots | `maven-releases`, `maven-snapshots` |
| **Proxy** | Upstream Maven repository | On-demand fetch, caching, serving clients through Nexus | `maven-central-proxy` |
| **Group** | Set of hosted/proxy members | Combines into a single shared Maven read endpoint | `maven-public` |

```mermaid
flowchart LR
    C["Maven / Developer / CI"] --> G["maven-public (group)"]
    G --> R["maven-releases (hosted)"]
    G --> S["maven-snapshots (hosted)"]
    G --> P["maven-central-proxy (proxy)"]
    P --> U["Maven Central"]
    R --> BS[("Blob store")]
    S --> BS
    P --> BS
```

A group **does not store its own separate physical copy** of every member asset. The diagram shows members sharing a blob store; in practice, each repository can be assigned a different blob store. Clients typically read through the group, while `mvn deploy` publishes to **hosted**.

### 2.3. Two cache layers that must not be confused

- **Maven local repository** normally lives at `~/.m2/repository` on developer machines or CI runners. Maven can reuse dependencies without sending new requests to Nexus.
- **Nexus proxy cache** resides on the Nexus server and is shared across clients reading through that proxy/group. Nexus stores downloaded metadata and payloads according to its repository/blob store management.

Clearing the Maven local cache on one runner does not clear Nexus's cache. Invalidating cache in Nexus does not delete files already sitting on every developer workstation. When checking cache hits/misses, identify the exact layer involved.

## 3. Preparation Before Creating a Proxy

### 3.1. Choosing upstream and policies

| Property | Example choice | Reason |
| --- | --- | --- |
| Format/type | **maven2 (proxy)** | Accesses an external Maven repository |
| Name | `maven-central-proxy` | Clear name, does not collide with other repos |
| Remote storage URL | `https://repo.maven.apache.org/maven2/` | Maven Central repository endpoint |
| Version policy | **Release** | Matches Maven Central containing releases |
| Layout policy | **Strict** | Standard Maven repository layout |
| Blob store | Org-approved store | Manages artifact bytes and proxy cache capacity |
| Online | Enabled | Allows Nexus to serve through the proxy |
| HTTP/TLS | Certificate-verified HTTPS upstream | Protects content and transport |
| Consuming group | `maven-public` | Maven clients read from one managed URL |

**Do not use** the search website `https://search.maven.org/` as the **Remote storage URL**; that is not the Maven repository base URL described here. The URL must point to an endpoint serving the Maven 2 layout.

For a vendor repository, use their **actual Maven repository URL**. Know whether the vendor serves releases, snapshots, or both; authentication requirements; TLS CA; caching policies; and licensing terms. If the repository does not follow standard layout, evaluate the layout policy against Nexus/upstream documentation.

### 3.2. Infrastructure checks

Before saving configuration:

1. Nexus can reach upstream DNS, TCP/443, and TLS from the **Nexus host/container**, not just from a developer laptop.
2. If your company uses an outbound HTTP proxy, configure Nexus's outbound proxy settings and non-proxy host exclusions properly.
3. The blob store has enough space, write permissions, backups, and an appropriate cleanup policy.
4. The operator has repository create/configure privileges; Maven/CI afterward only need read permissions within approved scope.
5. Check existing repositories/groups to avoid duplicate names and dependency coordinate collisions.
6. Document the Nexus version and integration path to evaluate upgrade impacts later.

## 4. Creating a Maven Central Proxy in the Nexus UI

Sign in with an authorized admin account, open **Administration → Repository → Repositories** (UI labels may vary), click **Create repository**, and select **maven2 (proxy)**.

### Step 1. Set name and Remote storage

Enter:

```text
Name:           maven-central-proxy
Remote storage: https://repo.maven.apache.org/maven2/
```

After saving, the URL called by **Maven clients** typically looks like:

```text
https://nexus.example.org/repository/maven-central-proxy/
```

Do not confuse the two URLs: **Remote storage** is Nexus → upstream; **Nexus repository URL** is Maven/CI → Nexus. If developers have Internet access yet the Nexus server is blocked by a firewall, Maven routed through Nexus will still fail to download uncached packages.

### Step 2. Choose policies

- **Version policy: Release.** Maven Central is for releases. For specialized snapshot sources, create a separate proxy if supported and configure the matching policy; do not expect Maven Central to host internal snapshots.
- **Layout policy: Strict.** Prefer enforcing Maven 2 repository layout compliance. Only use permissive mode if the real upstream is non-standard and the organization has assessed the risk.
- **Content disposition** and other specialized fields: keep supported defaults unless there is a verifiable requirement.

There is no reason to set every repository to `Mixed`. Releases and snapshots have different update semantics; separating repositories clarifies policy, caching, and permissions.

### Step 3. Choose blob store, Online status, and caching

Select the organization's blob store and verify the repository is **Online**. Proxy content pulled from Central can consume significant storage; set an appropriate cache cleanup policy, distinct from internal hosted releases that must be retained for rollbacks.

In Nexus Repository 3 versions, the UI may expose these fields:

| Setting | Effect |
| --- | --- |
| Maximum component age | When components/contents must be revalidated against upstream per proxy cache mechanism |
| Maximum metadata age | How often/under what conditions package metadata is refreshed |
| Negative cache | Temporarily caches "not found" responses to reduce repeated upstream requests |
| HTTP request / connection timeout | Wait limits or behavior when upstream is slow |
| Cleanup policy | Criteria for purging cached content no longer needed |

Defaults and the meaning of `0` can vary by version and field. Avoid copying arbitrary TTL values. Start from sensible defaults, measure real behavior, and tune only with a clear goal.

### Step 4. Save and verify

Before clicking **Create repository/Save**, confirm the format is `maven2 proxy`, upstream URL is correct, version/layout policies match, blob store is writable, and HTTPS networking is ready. Public Maven Central normally requires no upstream username/password.

Once created, Nexus exposes an endpoint under the repository name. Proxy repositories serve read requests; **they are not targets for `mvn deploy` of internal artifacts**.

## 5. Testing the Proxy with a Real Artifact

Use a known public Maven package, for example:

```text
groupId:    org.apache.commons
artifactId: commons-lang3
version:    3.14.0
```

Its corresponding POM path is:

```text
org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom
```

### 5.1. Testing directly via curl

```bash
curl --fail --location --show-error \
  --output commons-lang3-3.14.0.pom \
  --write-out 'HTTP %{http_code}\n' \
  'https://nexus.example.org/repository/maven-central-proxy/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom'
```

If the URL is protected, use `curl --user USERNAME` to enter the password interactively (if Basic Auth is supported), avoiding passwords in URLs or shell history. On Windows PowerShell, call `curl.exe` to avoid the built-in alias.

HTTP 200 and a valid POM confirm Nexus can serve the asset. However, a single successful request **does not prove it was freshly fetched from Central**; the package may already be cached. Verify checksums/signatures according to package criticality and trust requirements.

On failure, distinguish status codes: 401/403 indicates authentication and permissions, 404 points to path/version/policy/negative cache, and 5xx may be a proxy or upstream error. Avoid jumping to conclusions from a single HTTP code without checking logs and the actual URL.

### 5.2. Inspecting cache in Nexus

Open the assets/components browser for `maven-central-proxy` and search for the downloaded package. Proxies cache **on demand**, so they do not hold a complete catalog of every upstream version. Maven's local cache can hide requests when testing from a dev machine; the Maven test later in this lesson uses an isolated local repo to prevent this.

## 6. Creating a Maven Group to Combine Hosted and Proxy

When an organization has both internal and external repositories, clients usually read through a single group:

```text
maven-public (maven2 group)
  - maven-releases       (hosted)
  - maven-snapshots      (hosted, if users are permitted to read snapshots)
  - maven-central-proxy  (proxy)
```

In Nexus, select **Create repository → maven2 (group)**, name it `maven-public`, and add the required members. Carefully review **member order and resolution behavior** for your version: if the same Maven coordinates exist in multiple members, returned content can depend on order and cache state.

Do not add snapshots to a public group just because it is available. Some organizations maintain separate groups for developers, CI builds, or production releases. For internal packages, use a `groupId` owned by the organization and avoid coordinate overlaps with public upstreams to reduce dependency confusion risks.

After saving, the client endpoint is:

```text
https://nexus.example.org/repository/maven-public/
```

**Groups are for resolution**, whereas release publishing must target `maven-releases` (hosted) and snapshot publishing must target `maven-snapshots` (hosted). Read permissions on groups/members depend on Nexus configuration and policies, so verify with real client service accounts.

## 7. Configuring Maven settings.xml and Running a Test Build

### 7.1. Mirroring applicable Maven repositories

Example `settings.xml`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

`mirrorOf="*"` redirects applicable Maven repositories—including plugin downloads per Maven's resolution rules—to the group endpoint. If your organization uses file repositories, localhost, or specific exclusions, adjust the `mirrorOf` rule by design instead of mirroring indiscriminately.

Maven clients must be configured to point to **Nexus**. Creating a proxy in Nexus does not automatically reconfigure Maven on developer laptops and CI runners.

### 7.2. Authenticating to Nexus

If the group requires login, Maven `settings.xml` needs a `servers` section whose `id` matches the **mirror ID**:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-maven-public</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

This example uses Maven settings' environment variable interpolation; variables must be injected securely via a secret manager/CI config. Never commit real credentials, never print interpolated files to logs, and never use the `admin` account to resolve dependencies. **Maven → Nexus** is one credential pair, while **Nexus → upstream vendor** (if needed) is a separate pair.

### 7.3. Testing download with an isolated local Maven repository

In a lab/CI environment with Maven and the configured `settings.xml`:

```bash
mvn -B -ntp -s settings.xml \
  -Dmaven.repo.local=./.m2-nexus-proxy-test \
  org.apache.maven.plugins:maven-dependency-plugin:3.6.1:get \
  -Dartifact=org.apache.commons:commons-lang3:3.14.0
```

The parameter `-Dmaven.repo.local=./.m2-nexus-proxy-test` isolates the local cache for this test, avoiding interference from an existing developer cache. The command downloads both the Maven Dependency Plugin and transitive dependencies through Nexus. Use `-ntp` to reduce transfer progress noise and `-B` for non-interactive batch mode.

Inspect Maven logs to verify requests hit `https://nexus.example.org/repository/maven-public/`, then inspect the proxy cache in Nexus. Re-running the same command may be faster due to both **Maven local cache** and **Nexus proxy cache**. To verify Nexus cache hits/misses, examine server logs/metrics rather than relying solely on Maven elapsed time.

Do not delete a user's real `~/.m2/repository` or clear the production Nexus cache. The local folder in this example is isolated and can be cleaned up once no other process uses it.

## 8. Proxying a Vendor or Partner Maven Repository

Not every dependency lives in Maven Central. Projects may rely on commercial SDKs, partner libraries, internal mirrors, or vendor Maven repositories. In such cases, create another Maven 2 proxy instead of letting individual CI runners connect directly to the vendor.

Hypothetical configuration example:

```text
Proxy name:    vendor-maven-proxy
Remote URL:    https://packages.vendor.example/maven/releases/
Format/type:   maven2 (proxy)
Version:       Release
Layout:        Strict (if the vendor follows Maven 2 layout)
Group:         maven-public (only if approved by the organization)
```

The example URL `packages.vendor.example` is a placeholder and must be replaced with the **repository endpoint published by the vendor**. Some repositories require specific versions, paths, or policies; do not blindly apply Maven Central defaults if upstream is incompatible.

### 8.1. Two distinct authentication layers

| Connection flow | Where credentials live | Who should have access |
| --- | --- | --- |
| Maven/CI → Nexus | Maven `settings.xml` or client secrets per policy | Users/service accounts granted Nexus read access |
| Nexus proxy → Vendor upstream | Proxy repository's HTTP Authentication config in Nexus | Upstream vendor account/token |
| CI publish → Nexus hosted | Deploy credentials, separate from read accounts if needed | CI accounts authorized to publish to the hosted repo |

When a vendor requires Basic Authentication or another mechanism supported by Nexus, configure it under the proxy's **HTTP Authentication** per your Nexus version's UI and documentation. Store upstream credentials in Nexus/infrastructure secure storage, restrict who can view/edit them, and plan credential rotation. Do not distribute vendor usernames/passwords to every developer when the goal is centralizing access through Nexus.

If the upstream requires client certificates, custom token headers, or an auth scheme not directly supported by Nexus, verify product capabilities and access agreements. Never embed sensitive credentials in URLs like `https://user:password@...`.

### 8.2. Corporate outbound proxy, TLS, and redirects

The Nexus host (or Nexus container/pod) needs connectivity to upstream. If egress traverses an outbound HTTP/HTTPS proxy, configure **Nexus HTTP proxy** settings per product capabilities, remembering exclude/non-proxy hosts. If a vendor uses a private CA, configure the trust store/certificate trust properly. **Never disable TLS verification** to bypass certificate errors.

Upstreams may issue redirects to another domain; target domains must also be permitted by networking, TLS, and security policies. Monitor DNS, routing, timeouts, 401/403, 404, and 5xx errors in Nexus to separate vendor failures from Maven client errors.

### 8.3. Should a vendor proxy be added to a shared group?

Only add it if users of that group are actually permitted to download vendor packages and licensing/caching terms allow it. A shared group can introduce risks of **Maven coordinate collisions** or inadvertently exposing license-restricted packages to too many users.

An alternative is a dedicated group for the team using the vendor, paired with scoped read permissions. Base the decision on dependency inventories, access rights, approved package sources, and organizational policy.

## 9. Understanding Metadata Cache, Negative Cache, and Refreshing

### 9.1. Positive cache and metadata cache

A Nexus proxy caches POMs, JARs, and metadata to cut down repeated requests. However, **cache age is not a guarantee that every request calls upstream after exactly N minutes**: actual behavior also depends on resource type, Nexus version policies, upstream state, and client requests.

Factors to evaluate:

- **Component age:** duration/conditions before cached content must be revalidated per proxy cache rules.
- **Metadata age:** when Nexus rechecks version, snapshot, and Maven metadata information.
- **Cleanup policy:** caps proxy cache storage growth, though it may cause Nexus to re-fetch content when clients later request it.
- **Timeouts/retries:** govern how Nexus waits on and handles slow upstreams, without guaranteeing zero disruption.

Releases and snapshots have different update behaviors. For a Maven Central proxy focused on releases, control metadata refresh rates and cache retention as needed. For snapshot upstreams, metadata can change frequently and needs a dedicated policy.

### 9.2. Negative cache: 404 right after upstream publishes

Suppose:

1. Maven requests `com.vendor:client:1.2.3`, which upstream does not have yet.
2. The Nexus proxy caches the **not found** response (negative cache).
3. The vendor publishes version `1.2.3`.
4. Maven retries too soon, and Nexus still returns the cached error or stale metadata.

Proper diagnostic workflow:

1. Verify Maven coordinates/version/path and confirm the asset genuinely exists upstream via a trusted check.
2. Check the proxy's version/layout policies, Online state, and auth rules.
3. Inspect negative cache configuration, metadata age, logs, and expiration timers.
4. Check Maven's local cache and failed-download marker files like `.lastUpdated`.
5. When justified and authorized, run **Invalidate cache**/refresh using supported Nexus operations, then retry in a controlled manner.

Maven `-U` instructs Maven to check for updates per Maven rules (especially snapshots/metadata), yet **does not automatically clear Nexus's negative cache**. Conversely, invalidating cache on Nexus does not clear local Maven caches across runners.

### 9.3. Do not wipe caches broadly without cause

If many pipelines share a proxy, broadly invalidating/clearing its cache can trigger a wave of re-downloads, slowing CI, spiking bandwidth, and stressing the vendor or Maven Central. Logical deletion also may not free disk immediately, as blob stores rely on maintenance/compaction tasks depending on the version.

Target specific repositories/paths and inspect metrics first. Hosted releases typically have stricter retention requirements for rollbacks than proxy caches; never apply the same cleanup policy blindly to both repository types.

## 10. Access Control and Supply-Chain Safety

### 10.1. Least privilege for Maven and CI

| Actor | Preferred permissions |
| --- | --- |
| Developer using Maven | Read on `maven-public` or approved endpoints; browse only if UI access is actually used |
| Build/test-only CI | Read dependencies and Maven plugins from Nexus |
| Release-publishing CI | Publish on the hosted repo matching the format and release workflow |
| Proxy administrator | Admin privileges required to manage repositories/caches/upstream credentials |
| Production pulling approved artifacts | Read target artifacts; no delete or repository edit privileges |

**Never grant** admin accounts or `add/edit/delete` to users who only run `mvn verify`. Group and member repository permissions should be verified against your actual Nexus configuration. CI running in isolated environments must use scoped read credentials injected from a secret manager.

### 10.2. Preventing coordinate collisions and dependency confusion

A group combining internal hosted repositories and a public proxy can encounter artifacts sharing the **same `groupId:artifactId:version`** across members. If bytes differ, Maven may pull an unintended source depending on resolution order and metadata/cache state.

Governance controls:

1. Choose an internal `groupId` namespace rooted in a domain owned/managed by the organization.
2. Protect releases against unauthorized redeploy/overwrite; record versions and checksums/digests of published artifacts.
3. Review group member ordering and handle duplicate coordinates per policy.
4. Pin dependency and plugin versions; avoid dynamic version ranges when reproducible builds are required.
5. Supplement with checksum/signature verification, package provenance, license, CVE, SBOM, or other security controls as needed.

A Nexus proxy centralizes access, yet **does not automatically guarantee every upstream package is safe or legitimate**.

### 10.3. Observable operations

Monitor blob store/cache capacity, 4xx/5xx error rates, request latency, upstream timeouts, DNS/TLS errors, and Nexus logs. Cache hit/miss metrics may depend on edition, plugins, or observability tooling. When upstream outages occur, evaluate which packages are already cached and which pipelines still need uncached dependencies.

## 11. Integrating a Maven Proxy into CI/CD Pipelines

A typical flow:

```mermaid
flowchart TD
    G["Git commit + pom.xml"] --> CI["CI checks out exact commit"]
    CI --> M["mvn verify with Nexus settings.xml"]
    M --> L["Runner's Maven local repository"]
    M --> GR["Nexus maven-public group"]
    GR --> H["Internal hosted"]
    GR --> P["Maven Central proxy"]
    P --> U["Maven Central"]
    M --> T{"Build/tests pass?"}
    T -- No --> F["Log failure and stop"]
    T -- Yes --> D["mvn deploy to hosted"]
    D --> A["Artifact version + build metadata"]
```

When standardizing pipelines:

- Use the same Nexus mirror URL across developers and CI where appropriate to control download sources.
- Store `settings.xml` and credentials in configuration/secret management, keeping passwords out of logs.
- Point `<distributionManagement>` in Maven POMs to **hosted release/snapshot**, never to a group or proxy.
- You may persist Maven local caches across jobs for speed, provided cache keys are managed and local caches are never treated as published artifact storage.
- Run builds against an empty runner cache when testing retrieval from Nexus; never treat a fully cached local build as proof that upstream is healthy.
- Link commit SHA, build run, artifact version, and checksum/digest for release traceability and rollbacks.

Example build command:

```bash
mvn -B -ntp -s settings.xml clean verify
```

This builds and tests through the `verify` lifecycle phase; **it does not publish artifacts**. `mvn deploy` must be separately gated with dedicated credentials and target repositories.

## 12. Troubleshooting Maven Proxies

| Symptom | Possible cause | Priority checks |
| --- | --- | --- |
| Maven gets `401/403` from Nexus | Wrong user/token, insufficient read permission, `mirror` and `server id` mismatch | URL Maven calls, credential source, roles, and logs (without printing secrets) |
| Nexus gets `401/403` from vendor | Missing/wrong upstream auth or expired token | Proxy HTTP Authentication config in Nexus, vendor account status |
| Maven gets 404 on a newly published package | Wrong coordinates/path, version policy, negative cache, stale metadata/local cache | Confirm package exists upstream, check TTL, logs, and invalidate if needed |
| Dev laptop reaches Central, Nexus cannot | Nexus server firewall, outbound proxy, DNS, or TLS issue | Test from Nexus network, inspect forward proxy and trust store |
| `PKIX path building failed` error | Untrusted CA or TLS certificate, or broken chain | Verify cert chain and trust configuration per docs; never disable TLS validation |
| `502/503/504`, timeouts, or very slow downloads | Upstream unreachable/overloaded or slow storage/Nexus | Logs on both sides, network status, health, timeouts, and cache |
| Maven build is fast, yet proxy shows no new requests | Dependency served from Maven local cache | Check `~/.m2/repository` or test with an isolated local repo |
| Group fails to return internal package | Hosted not a member, version missing, ordering/permission conflict | Membership, exact group endpoint, auth, and asset path |
| CI `mvn deploy` to `maven-public` fails | Group is not a hosted publish target | Verify `distributionManagement` points to hosted and write privileges |
| Snapshot not found in Central proxy | Release-only Maven Central proxy does not hold expected snapshot | Use hosted snapshot or an approved snapshot upstream |
| Proxy UI does not list all Central packages | Proxy only caches packages someone requested | Test fetching a real artifact; do not treat proxy as a full upstream mirror index |
| Cleaned up cache, yet disk usage stays high | Blob store deletion/compaction or retention pending | Check maintenance tasks and backend; never delete blobs manually |

Investigate in the order **Maven client → Nexus repository/group & permissions → caches → network/upstream → blob store/storage → CI runtime**. Avoid deleting or invalidating caches before pinpointing the failing layer and assessing impact on active builds.

## 13. Practical Scenarios

**Scenario A.** An admin creates a proxy with Remote storage `https://search.maven.org/`. Maven fails to fetch POMs under the Maven 2 layout.

**Answer:** Change Remote storage to the proper Maven repository endpoint, such as `https://repo.maven.apache.org/maven2/`. The search web UI does not replace the repository URL; also check outbound networking/TLS on Nexus.

**Scenario B.** Developers still download directly from Central even after Nexus proxy creation.

**Answer:** Configure Maven `settings.xml`, mirrors, or project/CI repository URLs to point to Nexus. Creating a proxy on the server does not automatically alter client behavior.

**Scenario C.** A vendor publishes a new version right after Nexus recorded a 404. CI runners still fail.

**Answer:** Check version/path/upstream, Nexus negative cache and metadata age, and Maven local cache on the runner; perform controlled cache invalidation/refresh if necessary. `mvn -U` does not clear Nexus's negative cache on its own.

**Scenario D.** CI tries to publish `com.company:payment:2.0.0` to `maven-public`.

**Answer:** A group is a read endpoint; publishing must target the appropriate hosted release repository with a scoped service account. Do not grant broad write permissions to read-only dependency consumers.

**Scenario E.** Maven Central and internal hosted both contain `com.company:shared:1.0.0`, yet their SHA-256 hashes differ.

**Answer:** This is a source collision posing a dependency confusion risk. Investigate group member order, coordinates, checksums, and release policies. Standardize namespaces and eliminate ambiguity.

**Scenario F.** A vendor requires a username/password for their repository, and Maven clients also must authenticate to Nexus.

**Answer:** There are two independent credential pairs: Nexus → vendor upstream and Maven → Nexus. Scope permissions and protect secrets separately in each place; do not share vendor credentials across all clients.

**Scenario G.** A Maven build succeeds on a machine with a warm local cache while Nexus has no Internet connectivity.

**Answer:** This does not prove the proxy can serve all dependencies offline. Maven may not have sent any requests; Nexus also only caches previously fetched artifacts that remain valid under policy.

## 14. Completion Checklist

- [ ] Repository `maven-central-proxy` created with the **maven2 (proxy)** format.
- [ ] Remote storage is `https://repo.maven.apache.org/maven2/` or an approved upstream Maven URL.
- [ ] Version/layout policies fit the source, proxy is online, and the blob store has capacity and write permissions.
- [ ] Nexus server reaches upstream over DNS/HTTPS with proper TLS trust and forward proxy if required.
- [ ] Evaluated component age, metadata age, negative cache, timeouts, and cleanup policy.
- [ ] Group `maven-public` includes the right members in a deliberate order with no uncontrolled coordinate overlaps.
- [ ] Maven `settings.xml` mirrors to Nexus; any required credentials are securely managed.
- [ ] Tested downloading a real POM/JAR through the proxy or group using an isolated Maven local repo.
- [ ] Distinguished Maven local cache from Nexus proxy cache when reading logs/metrics.
- [ ] Read service accounts are separate from hosted deploy and administrative privileges.
- [ ] Procedures exist for handling 401/403, cached 404s, DNS/TLS issues, timeouts, and upstream outages.

## 15. Summary

A **Maven proxy repository** in Nexus enables developers and CI/CD pipelines to access Maven Central or external Maven repositories through centrally controlled infrastructure. **Hosted** stores internal packages, **proxy** caches upstream content on demand, and **group** provides a unified read endpoint. A successful setup depends on the right Remote storage URL, Maven policies, blob store, cache settings, permissions, and Maven client configuration.

During operations, keep clear boundaries between client caches and server caches; authentication errors to Nexus versus Nexus-to-vendor credentials; and the ability to serve cached artifacts versus upstream availability. These distinctions keep build and release pipelines reliable, auditable, recoverable, and protected from dependency source risks.
