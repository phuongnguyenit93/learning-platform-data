# Using Cache and a Repository Manager When Download Demand Grows

As the number of developers, CI runners, container builds, and dependency scanning tools grows, many machines can repeatedly download the same set of JARs and POMs from Maven Central. This traffic aggregates through NAT gateways, VPNs, cloud egress, or shared CI infrastructure. The consequences are slow builds, wasted bandwidth, and potential `429 Too Many Requests` errors.

The sustainable approach is to use two cache layers:

- **Build tool local cache**: Maven local repository and Gradle dependency cache allow a single machine or runner to reuse already-downloaded artifacts.
- **Shared repository manager**: Nexus Repository or Artifactory proxies Maven Central, stores requested components, and serves them again to multiple developers/runners across the organization.

The two layers complement each other. The local cache reduces repeated downloads on the same machine; the repository manager reduces outbound Internet access across the entire organization. When configured properly, each public artifact usually only needs to be fetched from Central once per cache miss, after which other builds can use the stored copy.

## 1. Why does direct downloading grow rapidly with scale?

Suppose 40 CI runners build an application concurrently, with each build resolving 250 dependencies. If the runners are ephemeral machines without a reused cache, the same JAR can be downloaded many times during a single release cycle. Developer workstations, container builds, SCA scanners, IDEs, and SBOM generation jobs add even more traffic beyond the main builds.

These requests are not necessarily seen by Central as separate individual machines. Multiple sources may pass through the same egress IP or a CI/cloud provider's infrastructure. Sonatype now applies consumption limits to traffic groups with high usage; a `429` response may reflect the combined traffic of an organization, network, provider, platform, or shared egress path, rather than just the single job that failed.

Common sources of repeated downloads:

- Each ephemeral runner re-downloads all dependencies after startup.
- Developers and CI both access Central directly without a shared proxy cache.
- Dependency scanners, SBOM tools, or container builds resolve dependencies on their own and bypass the repository manager.
- Pipelines always use `--refresh-dependencies`, Maven `-U`, or overly short metadata policies unnecessarily.
- IDEs or search tools re-download the full Maven Central index on each machine.
- Deployment scripts repeatedly download large archives from Central every time a server boots.

Sonatype recommends reducing unnecessary traffic by caching artifacts, routing requests through a repository manager, and finding tools that bypass the cache. Retrying more often increases load instead of addressing the root cause. [Sonatype — 429 Too Many Requests and Maven Central consumption limits](https://central.sonatype.org/faq/429-error/).

## 2. Distinguishing local cache and repository manager

| Component | Scope | Data retained | Main value | Limitation |
| --- | --- | --- | --- | --- |
| Maven local repository | One user/machine or runner | Resolved JARs, POMs, metadata | Avoids re-downloading on the same machine | Not automatically shared across runners |
| Gradle dependency cache | One Gradle User Home | Artifacts and dependency metadata | Reuse and checksum verification | Fresh runners typically start with an empty cache |
| CI cache | One or more jobs by cache key | Cache directory saved by the CI platform | Restores cache across runs | Subject to expiration, eviction, or cache misses |
| Repository manager proxy | Entire organization or build group | Components fetched from remote repository | Shares cache across all clients | Requires operation, storage, and monitoring |
| Hosted repository | Owned by the organization | Internal artifacts published by teams | Controlled internal distribution source | Requires upload permissions and retention policy |
| Group repository | One aggregated URL | Member hosted/proxy repositories | Clients use a single unified endpoint | Requires managing member order and duplicate GAV sources |

CI cache should not be treated as an authoritative storage source. The CI platform can purge caches or generate new cache keys; a clean runner must still resolve dependencies from a repository. A repository manager proxy is a shared and more durable cache layer for many runners, though it still needs proper backups and operations if it stores internal artifacts.

Typical architecture:

```mermaid
flowchart TD
  A["Developer workstation"] --> D["Maven / Gradle"]
  B["Ephemeral CI runners"] --> D
  C["Scanners / SBOM / container builds"] --> E["Repository manager group URL"]
  D --> E
  E --> F["Hosted: internal releases/snapshots"]
  E --> G["Proxy: Maven Central"]
  G --> H["Maven Central HTTPS"]
  G --> I["Shared proxy cache"]
  I --> E
```

Every client should use the designated internal endpoint. If only Maven/Gradle builds go through the proxy while scanners or scripts still access Central directly, total traffic may not drop as expected.

Sonatype calls traffic that bypasses a repository manager **shadow downloads**. When you already have a proxy but still encounter 429s, investigate direct requests to `repo1.maven.org` and `repo.maven.apache.org` in DNS, proxy, firewall, or egress logs. These requests may share a NAT with legitimate requests going through Nexus, thus affecting the entire organization. [Sonatype — I already have a repository manager](https://central.sonatype.org/faq/429-has-repo-manager/).

## 3. Designing Nexus Repository for Maven Central

Nexus Repository supports three repository types commonly used in this model:

- **Proxy**: caches content from a remote repository such as Maven Central. When a component is not in the cache, Nexus fetches it from upstream, stores it, and returns it to the client.
- **Hosted**: stores artifacts owned by the organization, such as internal releases and internal snapshots.
- **Group**: aggregates multiple repositories into a single endpoint so clients do not need to know individual member repositories.

Example structure:

| Repository name | Type | Source/content |
| --- | --- | --- |
| `maven-central-proxy` | Proxy | `https://repo.maven.apache.org/maven2` |
| `maven-internal-releases` | Hosted | Immutable internal releases |
| `maven-internal-snapshots` | Hosted | Mutable internal snapshots |
| `maven-public` | Group | Internal hosted + Central proxy |

In Nexus, create a proxy repository with the Remote Storage URL pointing to Maven Central, then create a group containing the internal repositories and the proxy. Member order should be consistent to handle cases where the same GAV appears in multiple sources. It is best not to publish two different contents under the same GAV in hosted and Central proxy; if overlap occurs, have a clear source rule rather than relying accidentally on order.

Nexus describes a proxy repository as a cache: the first request fetches the component from remote and stores it locally; subsequent requests can be served from the cache. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html).

### Using a single group URL for clients

Example URL used by developers and CI:

```text
https://repo.example.com/repository/maven-public/
```

Clients do not need to declare the Central proxy, hosted releases, and hosted snapshots separately if the group already aggregates the required sources properly. If private repositories require authentication, issue dedicated read credentials; do not use upload credentials for regular builds.

With Artifactory, the equivalent model consists of a remote repository proxying Central, a local repository for internal artifacts, and a virtual repository combining them. Although the products differ, the principle remains a single managed access point and a shared cache.

## 4. Configuring Maven to go through a repository manager

Maven can override repository URLs using a mirror in `settings.xml`. If the organization wants all dependency and plugin repositories to go through the Nexus group, configure `mirrorOf` appropriately:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>company-maven</id>
      <name>Company Maven group</name>
      <url>https://repo.example.com/repository/maven-public/</url>
      <mirrorOf>*</mirrorOf>
    </mirror>
  </mirrors>

  <servers>
    <server>
      <id>company-maven</id>
      <username>${env.REPO_READ_USERNAME}</username>
      <password>${env.REPO_READ_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

`mirrorOf=*` instructs Maven to use the mirror for all matching remote repositories. Therefore, the group URL must contain/proxy all repositories that the build needs, including internal repositories and required plugin repositories. If the organization has a repository not served by the group, design a more specific mirror selector rather than forcing all requests to an endpoint missing that source.

Credentials belong in Maven `settings.xml`, not in the POM. Use environment variables or a secret store to supply read credentials; do not commit tokens/passwords to source control. The server ID must match the mirror ID so Maven selects the right credentials.

You can verify that Maven used the settings configuration by running a build with appropriate logging and checking repository URLs in the output. Avoid enabling full debug logging in environments with credentials if logs could expose sensitive data.

### Separating dependency download paths from publishing paths

A repository manager group is usually a **read** endpoint. Do not deploy internal artifacts or releases to a group/Central proxy. Configure separate hosted release/snapshot repositories as publish targets for internal artifacts. Central Publishing Portal also has its own upload workflow. Separating read and write permissions ensures consumers only need read credentials, while only release jobs have publish permissions.

## 5. Configuring Gradle to use a repository manager

For a Gradle project, declare the group URL in `repositories`:

```kotlin
repositories {
    maven {
        name = "companyMaven"
        url = uri("https://repo.example.com/repository/maven-public/")
    }
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
```

If the group requires authentication, supply credentials via environment variables or Gradle properties outside source control:

```kotlin
repositories {
    maven {
        name = "companyMaven"
        url = uri("https://repo.example.com/repository/maven-public/")

        credentials {
            username = providers.environmentVariable("REPO_READ_USERNAME").orNull
            password = providers.environmentVariable("REPO_READ_PASSWORD").orNull
        }
    }
}
```

If the organization has both private and public repositories, content filters can be configured so only internal groups are queried against internal repositories. When using a group URL that already aggregates all sources, filters should match the repository manager policy and avoid accidentally excluding valid dependencies.

Plugin resolution has its own repository configuration in `pluginManagement.repositories`; buildscript dependencies may also use `buildscript.repositories`. If you only replace `repositories` in the project while overlooking plugin/buildscript/scanners, part of the traffic can still go directly out to the Internet. Check all three flows when standardizing repositories.

## 6. Optimizing repository manager caching

A proxy cache must balance two goals: reducing upstream requests and detecting new metadata when needed. With Maven Central, published release components are immutable, while metadata listing versions can change when a new version is released.

Nexus has important cache fields:

| Field | Effect | Considerations |
| --- | --- | --- |
| Maximum Component Age | Time before the proxy rechecks a cached component | For immutable release artifacts, a no-recheck value can be used; if upstream allows redeploy, revalidate per policy |
| Maximum Metadata Age | Time to use cached metadata/version lists | Set according to new-version discovery needs and acceptable upstream load |
| Negative Cache / Not Found Cache | Retains results for non-existent components | Avoids repeated 404 requests; lower TTL if new versions appear frequently upstream |
| Not Found Cache TTL | Duration to retain 404 results | Current default is typically 1440 minutes; consider carefully before lowering |

Sonatype explains that Maximum Component Age controls rechecking of cached components; for typically immutable artifacts, a value of `-1` can avoid unnecessary upstream requests. Maximum Metadata Age controls when the proxy queries the version list again. Negative cache prevents multiple clients from repeatedly querying a currently non-existent component. [Sonatype — Proxy Repository Cache Settings](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting) and [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).

Do not apply the same configuration to every remote:

- Maven Central releases: immutable components; favor long-term artifact caching and update metadata as needed.
- Internal snapshot repositories: metadata and components can change; need more frequent rechecks.
- Proxies to vendor repositories with redeploy policies: do not set infinite component age if upstream allows replacing files for the same version.
- Internal repositories publishing new versions frequently: adjust metadata age and negative cache so newly published versions are not hidden for too long.

### Negative cache can retain 404s after an artifact is newly published

If Nexus queries upstream before a new version exists, the proxy may cache a Not Found result. After the publisher uploads the version, clients may still receive 404 until the negative cache TTL expires or the cache is invalidated.

Before invalidating, confirm that the artifact actually exists upstream and that the URL/GAV is accurate. Invalidating a specific proxy's cache causes the next request to re-query remote metadata and clears the corresponding negative cache. Invalidating an entire group can affect multiple member proxies and generate extra upstream requests; keep the scope narrow. [Sonatype — Repository Actions](https://help.sonatype.com/en/repository-actions.html).

## 7. Leveraging Maven local repository and Gradle dependency cache

A repository manager does not eliminate local caching. Each developer/runner should still reuse already-downloaded dependencies in its workspace or home directory.

### Maven local repository

By default, Maven stores artifacts in `~/.m2/repository` (on Windows typically under `%USERPROFILE%\.m2\repository`). Subsequent builds can use already-resolved files without re-downloading them from the group URL.

An ephemeral runner can restore this directory from CI cache, with considerations:

- Cache keys should reflect the OS, JDK/Maven, and dependency lock/POM changes where appropriate.
- Do not treat cache as a backup; runners can experience cache misses or the platform can perform eviction.
- Do not share a writable cache between untrusted jobs and release jobs with publish permissions.
- Do not delete the entire cache upon encountering a single resolution error; identify the specific dependency/metadata first.

`mvn -U` forces checking for updated snapshots/metadata and can increase remote traffic. Only use it when you need to pick up new snapshots or investigate stale metadata cache, not enabled by default for every release build. For immutable release dependencies, normal caching is appropriate.

### Gradle dependency cache

Gradle stores artifacts and metadata under Gradle User Home, typically at `~/.gradle/caches`. You can use `--offline` to build solely from cache or `--refresh-dependencies` to request re-resolving metadata/dependencies.

- `--offline` does not create missing artifacts; the build fails if the cache lacks a required module.
- `--refresh-dependencies` does not necessarily re-download all files; Gradle can compare checksums and only download when needed.
- Changing dependencies such as SNAPSHOTs have a default TTL of 24 hours; lowering the TTL increases metadata requests.
- Gradle periodically cleans up cached artifacts unused for more than 30 days.

The Gradle cache uses file locking. Sharing the same Gradle User Home across multiple processes is only safe under conditions where processes can coordinate locks; independent container builds usually do not meet those conditions. Do not mount a concurrently writable cache directory across multiple independent containers without a supported mechanism. [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html).

## 8. CI/CD: combining runner cache and repository manager

For CI with multiple runners, use a repository manager as the shared cache; CI cache serves as an additional acceleration layer per runner. For example:

1. A runner starts and restores Maven/Gradle cache if available.
2. The build tool checks the local cache.
3. Cache misses are sent to the Nexus/Artifactory group URL.
4. The repository manager returns the cached component or fetches it from Maven Central.
5. The artifact is stored in the proxy cache and the local cache.
6. The next runner uses its local cache or receives the component from the shared proxy cache.

Diagram:

```mermaid
sequenceDiagram
  participant R1 as CI runner A
  participant RM as Repository manager
  participant MC as Maven Central
  participant R2 as CI runner B
  R1->>RM: GET library-2.0.0.jar
  RM->>MC: Cache miss, fetch artifact
  MC-->>RM: JAR + metadata
  RM-->>R1: Serve and cache
  R2->>RM: GET same GAV
  RM-->>R2: Cache hit
```

Implementation notes:

- Configure the Maven mirror or Gradle repository group URL in shared runner configuration.
- Ensure dependency scanners, SBOM generators, container builds, and plugin resolution also use the internal endpoint.
- Issue read-only credentials to build jobs; only publish jobs should have write access to hosted repositories.
- CI cache keys should not contain credentials or tokens.
- Use runner caches with clear size limits and eviction policies.
- Do not share a writable cache between code from forks/untrusted pull requests and release jobs.
- Monitor repository manager cache hit/miss metrics to verify that the proxy actually reduces upstream requests.

When runners are created via autoscaling and frequently lose local cache, a repository manager becomes even more valuable because its cache does not depend on runner lifecycle.

## 9. Avoiding repeated downloads of the Maven Central index and operational artifacts

### Maven Central Lucene index

Some IDEs and tools download the Maven Central Lucene index for offline search or autocomplete. The full index is typically very large (about 400–600 MB compressed) and is updated on roughly a biweekly cycle, not immediately when a new artifact is published.

Do not let every developer/runner download the full index independently. Use a repository manager to download the index once and distribute it internally; after the initial download, prefer incremental chunks and download only newer parts. Sonatype describes this approach in [429: Maven Central index download limits](https://central.sonatype.org/faq/429-maven-index/).

### Runtime/operational artifacts

Maven Central is designed primarily for build-time dependencies: POMs/JARs are resolved, cached in a repository manager, and reused. A large archive re-downloaded at runtime or on every multi-server deployment is an operational dependency, creating a different traffic pattern.

If you need to distribute a server tarball, runtime bundle, or large archive, download and cache it in an internal artifact store/object storage or use an appropriate distribution mechanism. Do not let hundreds of servers repeatedly download the same archive from Central on every deploy. [Sonatype — 429 Operational and Runtime Artifacts](https://central.sonatype.org/faq/429-operational-dependencies/).

## 10. Handling 429 and 403 properly

`429 Too Many Requests` and `403 Forbidden` do not mean the same thing:

| Response | Meaning | Action |
| --- | --- | --- |
| `429` | Traffic has exceeded a temporary consumption threshold | Stop aggressive retries, investigate aggregate load sources, reduce requests, and route through cache |
| `403` | May have been blocked by policy/abuse detection or unauthorized behavior | Check terms, traffic sources, and follow support guidance |
| `404` | Artifact/version/metadata is absent at URL or held in negative cache | Verify GAV, URL, publish status, and 404 cache |
| `5xx`/timeout | Temporary upstream or network error | Check service status; retry with bounded count and backoff for transient errors |

When encountering `429`:

1. Record the timestamp, endpoint, egress IP, and the job/tool experiencing the error.
2. Check runners, NAT gateways, VPNs, scanners, container builds, and automation tools sharing the egress.
3. Confirm whether Maven/Gradle and other tools are actually routing through the repository manager.
4. Inspect proxy cache hit/miss, negative cache, and jobs repeatedly downloading the same dependencies.
5. Stop unbounded retry loops; do not add more workers to try to push past the limit.
6. If blocks persist after adjustments, contact Central Support and provide the egress IP/range, affected endpoints, traffic-generating tools, repository manager details, and investigative steps taken.

Sonatype explicitly states that `429` blocks are temporary and may last longer when excessive consumption patterns continue to repeat. Durations and thresholds are adjusted gradually, so pipelines should not be built around a fixed request count. [Sonatype — Contact Support for 429](https://central.sonatype.org/faq/429-contact-support/).

Do not rotate IPs, spoof User-Agent, use open proxies, or evade rate-limit mechanisms. Sonatype distinguishes 403 from 429 and treats limit evasion, scraping, or systematic mirroring as behavior that can lead to stricter enforcement. [Sonatype — 403 Forbidden](https://central.sonatype.org/faq/403-error-central/).

## 11. Monitoring cache effectiveness and upstream load

Simply installing a repository manager does not guarantee traffic drops. Operational data must be monitored:

| Metric | Meaning | Signal to investigate |
| --- | --- | --- |
| Proxy cache hit ratio | Percentage of requests served from cache | Persistently low despite repeated dependencies |
| Upstream request count | Number of requests the proxy sends to Central | Scales with runner count rather than with new dependencies |
| Bytes downloaded from upstream | Bandwidth pulled from Central | Sudden spikes or repeated downloads of large archives |
| 429/403 count | Frequency of rate limits/blocks | Increases after adding runners/scanners |
| Resolution latency | Time to resolve dependencies | Increases due to proxy misses, upstream, or cache configuration |
| Negative cache hit | Number of requests served 404 from cache | Newly published version still fails to resolve |
| Repository storage growth | Growth rate of proxy/hosted storage | Cache grows rapidly, cleanup or sizing unsuitable |
| Direct-to-Central traffic | Traffic not going through the proxy | Scanners/jobs/runners still bypassing the group URL |

Build a time-series dashboard broken down by egress, runner pool, repository, tool, and endpoint. When `429` occurs, you can identify the originating source from egress logs and proxy access logs rather than only looking at the failed build's log.

A configuration change should be evaluated by before/after upstream request count and cache hits, resolution time, build success rate, and 429 count. If cache hits increase but new dependencies are not picked up due to stale metadata, adjust metadata age in a targeted manner instead of clearing the entire cache.

## 12. Common pitfalls

| Symptom | Cause | Remediation |
| --- | --- | --- |
| Still getting 429 despite having Nexus | Some runners/scanners/containers/scripts bypass Nexus | Find Central URLs in configs and egress logs, and switch to the group URL |
| Every CI job still downloads all dependencies | Ephemeral runners without local cache; proxy not used | Keep repository manager as shared cache, add CI cache if appropriate |
| Newly published version returns 404 from Nexus | Negative cache still holds Not Found result | Verify upstream then invalidate cache on the exact proxy |
| New versions do not appear | Maximum Metadata Age is too long | Reduce metadata age selectively or invalidate the relevant proxy |
| Release JARs are constantly revalidated | Maximum Component Age is too short | For immutable Central artifacts, consider not revalidating cached components |
| Internal snapshots do not update | Component/metadata cache too long for mutable repository | Separate snapshot proxy/hosted and use shorter TTL |
| Maven downloads from Central instead of Nexus | `settings.xml` mirror does not apply or is overridden | Check `mirrorOf`, effective `settings.xml`, and server ID |
| Gradle still calls Plugin Portal directly | Only project `repositories` configured, `pluginManagement` missed | Configure pluginManagement repositories and matching proxy |
| Gradle cache errors when multiple containers write concurrently | Sharing Gradle User Home outside supported locking conditions | Use separate cache per container or a Gradle-supported sharing mechanism |
| Invalidating group spikes upstream traffic | Caches of many member proxies expire at once | Invalidate the exact proxy; avoid unnecessary group operations |
| IDEs re-download full Central index | Each machine independently syncs the large index | Cache index centrally and distribute internally; use incremental chunks |
| Deployment repeatedly downloads runtime archive from Central | Operational dependency treated like a build dependency | Cache in an artifact store/object storage or internal runtime distribution system |

## 13. Step-by-step repository manager rollout process

1. **Measure baseline**: record request counts, bytes, resolution time, and 429/403 errors by egress, CI, scanners, and developers.
2. **Create Central proxy**: configure HTTPS remote URL to Maven Central.
3. **Create internal hosted repositories**: separate releases and snapshots; set dedicated upload permissions.
4. **Create group repository**: combine internal hosted repositories and Central proxy in an intentional order.
5. **Configure Maven**: apply the mirror in settings.xml on workstations and runners.
6. **Configure Gradle**: switch dependency, pluginManagement, and buildscript repositories to the internal endpoint.
7. **Update non-build tools**: scanners, SBOM, IDE index, container builds, and runtime scripts.
8. **Set cache policies**: component age, metadata age, negative cache, and storage capacity based on source immutability.
9. **Test cache hit**: resolve a dependency on runner A, then resolve the same GAV on runner B and inspect proxy logs.
10. **Enable monitoring/alerting**: track hit ratio, upstream bytes, request rate, 429/403, and storage growth.
11. **Tune under control**: change one policy at a time, measure impact, and document the rationale.
12. **Review periodically**: look for bypassing clients, stale caches, snapshot dependencies, and jobs downloading large archives.

Pre-production checklist:

- [ ] All developers/CI runners use a single managed group URL.
- [ ] Central proxy cache is active and accesses upstream via HTTPS.
- [ ] Hosted releases/snapshots are separated from the proxy repository.
- [ ] Maven mirror applies to the right scope; Gradle project/plugin/buildscript are all checked.
- [ ] Scanners, containers, and auxiliary scripts do not bypass the repository manager.
- [ ] Cache policies distinguish immutable releases from mutable snapshots/metadata.
- [ ] Negative cache has an appropriate TTL and a specific invalidation procedure.
- [ ] Consumers only have read access; publish permissions are restricted to release jobs.
- [ ] Cache hits, upstream requests, egress bytes, and 429/403 errors are monitored.
- [ ] A runbook for handling 429 and egress IP details for contacting support are in place.
- [ ] Maven Central index is cached centrally; large runtime artifacts have an appropriate distribution channel.

## 14. Scenario exercises with answers

**Scenario A.** An organization has 60 ephemeral runners. Each runner downloads the same dependencies from Maven Central on every build. What change should be prioritized?

**Answer:** Deploy a shared repository manager proxy for Central and route all runners through the group URL. Local CI cache can supplement it, but a shared proxy is what reduces upstream requests across runners.

**Scenario B.** A build receives `429`, so the team increases retries to 20 and adds more workers. Why can this make the situation worse?

**Answer:** 429 reflects aggregate traffic exceeding a threshold. Aggressive retries and additional workers generate even more requests, so the consumption pattern does not decrease. Egress, cache hit/miss, and bypassing tools should be investigated instead of retrying more.

**Scenario C.** Nexus proxy returns 404 for a newly published version even though the Central URL already downloads the JAR. What should be checked?

**Answer:** Check the proxy's Not Found Cache. If the 404 cache is still active, verify the URL/GAV upstream and then invalidate the cache on that exact proxy so the next request queries again.

**Scenario D.** A team sets both Maximum Component Age and Maximum Metadata Age very long. Later, new versions do not appear. What could be the cause?

**Answer:** Component age governs rechecking cached files; metadata age governs when to query the list of new versions. Overly stale metadata can prevent new versions from being discovered. Adjust metadata age to match update needs; there is no need to clear the entire component cache.

**Scenario E.** Maven builds already go through Nexus, yet the SCA scanner still downloads from repo.maven.apache.org. Why have 429s not dropped?

**Answer:** Traffic from the scanner still goes directly to Central and is added to the aggregate traffic. Configure the scanner to use the group URL or corresponding proxy mechanism, then inspect access logs/egress to confirm.

**Scenario F.** A developer proposes that every machine download the full Maven Central index nightly so autocomplete stays fresh. Should this be done?

**Answer:** No. The full index is very large and is not updated in real time. Use a repository manager to cache a single central copy, then distribute internally and apply incremental chunks.

**Scenario G.** A team needs to download a 500 MB runtime archive to 100 servers on every deploy. Is a repository manager proxying Central the only suitable distribution target?

**Answer:** No. This is an operational dependency downloaded repeatedly at runtime. It should be cached in an internal artifact store/object storage or runtime distribution system to avoid generating large Central traffic on every deployment.

## 15. Official references

- [Sonatype — 429 Too Many Requests and Maven Central consumption limits](https://central.sonatype.org/faq/429-error/): causes of aggregate traffic, handling guidance, and recommendations to reduce requests.
- [Sonatype — I do not have a repository manager](https://central.sonatype.org/faq/429-no-repo-manager/): role of a shared proxy cache across developers, CI, scanners, and containers.
- [Sonatype — I already have a repository manager](https://central.sonatype.org/faq/429-has-repo-manager/): investigating shadow downloads, bypassing traffic, and enforcing repository manager usage.
- [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): hosted, proxy, and group repositories.
- [Sonatype — Proxy Repository Cache Settings](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting): Maximum Component Age and Maximum Metadata Age.
- [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): negative cache and Not Found Cache TTL.
- [Sonatype — Repository Actions](https://help.sonatype.com/en/repository-actions.html): cache invalidation and impact on proxies/groups.
- [Sonatype — Maven Central index download limits](https://central.sonatype.org/faq/429-maven-index/): full index, incremental chunks, and centralized caching.
- [Sonatype — 429 Operational and runtime artifacts](https://central.sonatype.org/faq/429-operational-dependencies/): distinguishing build dependencies from artifacts downloaded repeatedly in operations.
- [Sonatype — 403 Forbidden error downloading from Central](https://central.sonatype.org/faq/403-error-central/): distinguishing 403 from 429 and anti-scraping/limit-evasion policies.
- [Sonatype — 429 Contact Support](https://central.sonatype.org/faq/429-contact-support/): egress IP and data to provide when contacting support.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): metadata/artifact caching, locking, cleanup, changing dependencies, and offline mode.
- [Gradle — Common Caching Problems](https://docs.gradle.org/current/userguide/common_caching_problems.html): avoiding mutable dependencies and unstable inputs.

A local cache helps a single runner reuse dependencies; a repository manager turns that cache into a shared service for the whole team. When traffic grows, measure request sources, route clients through the proxy cache, set appropriate metadata/component policies, and monitor upstream traffic. The goal is for Central to receive only truly necessary requests while developers and CI continue resolving dependencies reliably.
