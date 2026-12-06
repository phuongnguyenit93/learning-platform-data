# Distinguishing Local .m2 Cache from Nexus Cache

> **Chapter:** Maven client  
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`  
> **Context:** Sonatype Nexus Repository helps CI/CD pipelines manage, distribute, and govern artifacts across Maven hosted/proxy/group repositories. When Maven downloads the wrong dependency version, misses a new release, or pulls a stale SNAPSHOT, you must distinguish the two cache layers before intervening.  
> **Scope:** Maven 3.x/Resolver and Nexus Repository 3, with notes for Maven/Gradle on developer workstations, CI runners, and containers. Paths and hostnames in examples are illustrative.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why Maven's `~/.m2/repository` is **completely different** from Nexus Repository's blob store/cache.
2. Trace a dependency's path from the Maven local repository, through Nexus group/proxy, to an upstream such as Maven Central.
3. Understand the roles of **releases, SNAPSHOTs, Maven metadata, `updatePolicy`, local failure markers**, **Maximum Component Age**, **Maximum Metadata Age**, and **Negative Cache**.
4. Isolate cache issues accurately using client tests, HTTP GET checks, and the Nexus admin UI.
5. Use `-U`, `-o`, temporary local repos, `dependency:purge-local-repository`, and `Invalidate Cache` for their intended purposes.
6. Organize CI/CD caching safely to optimize bandwidth while preserving reproducibility, versioning, access control, and recoverability.

**Operational principle:** There are **at least two places that can store data or a "found / not found" state**. Clearing cache at one layer does not automatically clear or refresh the other layer.

## 2. Where Do the Two Cache Layers Live?

```mermaid
flowchart LR
  M["Maven/Gradle client\nDeveloper or CI runner"] --> L["Local repository\n~/.m2/repository\nJAR · POM · metadata"]
  L -->|"Missing or update check required"| G["Nexus Maven group\nmaven-public"]
  G --> H["Hosted\nmaven-releases / snapshots"]
  G --> P["Proxy cache\nmaven-central"]
  P -->|"Cache miss / stale per policy"| U["Upstream\nMaven Central"]
```

The diagram above illustrates the **logical lookup order**; not every dependency triggers requests through every node. When a valid artifact already resides in the local repository, Maven can reuse it immediately. If the local repository needs to fetch from remote, Maven calls the group URL; Nexus selects a hosted or proxy member per configuration. If the artifact belongs to a proxy, Nexus checks its server cache before deciding whether to contact upstream.

| Question | Maven Local Repository | Nexus Proxy Cache |
|---|---|---|
| **Where is it stored?** | A directory on the machine running Maven, usually `~/.m2/repository` | Blob store and metadata database on the **Nexus server** |
| **Who does it serve?** | Maven processes using that local repository path, typically one user/runner | Many developers/CI runners granted access to the same Nexus |
| **Who controls it?** | Maven Resolver, Maven CLI, `settings.xml`, Maven dependency plugin | Nexus proxy settings, tasks, groups, blob stores, administrator |
| **What does it store?** | Downloaded artifacts, plugins, metadata, origin/failure tracking files, artifacts built by `mvn install` | Cached components/assets from upstream, metadata, negative cache state |
| **When data is missing?** | Maven checks remote per local/update policy | Nexus proxy checks its cache; if missing or stale, may query upstream |
| **Refresh mechanism?** | `-U`, update policy, selective deletion, using a new local repo | Cache ages, Not Found Cache TTL, `Invalidate Cache` |
| **Is it the source of truth for internal releases?** | No: developer machines can be wiped or modified per user | **Proxy is not**; a **hosted repository** on Nexus is where the org publishes |
| **Shared across CI runners?** | Only if explicitly persisted/shared as CI cache | Yes, via a shared Nexus URL with appropriate permissions |
| **Usable for offline builds?** | `mvn -o` uses only what the client has and Resolver accepts | A warm Nexus cache cannot help a client **running offline** |

**Distinguishing a third layer:** a CI platform can archive and restore `~/.m2/repository` as a **cross-job cache**, or attach a persistent volume to a runner. That remains a **local Maven copy**, not a Nexus server cache. Conversely, when a build job starts on a brand-new machine, the local repo is empty while the Nexus proxy may already be warm from other users.

## 3. Structure of the .m2 Directory and Its Contents

On Linux/macOS, the default path is:

```text
/home/<user>/.m2/
├── settings.xml                 # CONFIGURATION: mirrors, servers, credentials
├── repository/                  # LOCAL REPOSITORY (cache + installed artifacts)
│   └── org/example/demo/1.2.3/
│       ├── demo-1.2.3.jar
│       ├── demo-1.2.3.pom
│       ├── _remote.repositories
│       └── ... .lastUpdated if download errors occurred
└── ...                          # Other files depending on Maven/plugins
```

On Windows, the default corresponds to `C:\Users\<user>\.m2\repository`. On container runners, `user.home` may be `/root`, `/home/jenkins`, or another service account directory. Never guess the path from the host OS: verify which account the Maven process actually runs as and whether `localRepository` was overridden.

### 3.1. .m2 Is Not Synonymous with Repository

- `~/.m2/settings.xml` stores mirror, proxy, server settings, and potentially credentials. It is **not cache data**; deleting all of `~/.m2` can destroy credentials and alter Maven routing.
- `~/.m2/repository` is the local repository; it both caches artifacts fetched from remote and holds artifacts built via `mvn install`. Distinguish those two sources.
- `target/` inside a project is **build output**. `mvn clean` normally cleans `target/`, and **does not delete** `~/.m2/repository`.
- `.mvn/` inside a project holds the Maven Wrapper, `maven.config`, or project-level settings depending on version. It is not `.m2/repository`.

### 3.2. Non-JAR State-Tracking Files

Modern Maven Resolver uses an *Enhanced Local Repository Manager* to track the origin and context of downloaded artifacts. Alongside `.jar`/`.pom` files, you may see:

| File / Format | Common Meaning | Notes |
|---|---|---|
| `_remote.repositories` | Tracks which remote repository an artifact came from | Files exist on disk, yet Maven may re-download if the remote context differs |
| `*.lastUpdated` | Tracks download/metadata attempts and certain errors | Maven can block retries until the update interval elapses |
| `maven-metadata-<repoId>.xml` | Metadata tied to a specific remote repository | Distinct from `maven-metadata-local.xml` or upstream `maven-metadata.xml` |
| `resolver-status.properties` | Metadata check status in some Maven/Resolver versions | Not a stable public API format |
| `*.sha1`, `*.md5`, or other checksums | Integrity verification per artifact/repository support | Presence of a checksum file is not proof of a trusted signature |
| `*.jar` / `*.pom` | Resolved binaries and dependency descriptors | For SNAPSHOTs, metadata may point to timestamped builds |

Do not write scripts tightly coupled to internal file layouts, as they change across Maven/Resolver versions and local repository modes. Resolver also supports split-cache options by origin; split settings are not necessarily enabled by default.

### 3.3. Local Repositories Can Differ Across Builds

Maven lets you change the local repository via `<localRepository>` in `settings.xml` or `-Dmaven.repo.local=...` at runtime. Example:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <localRepository>/opt/build-cache/maven-repo</localRepository>
</settings>
```

On Linux, test using an isolated local repo (without wiping the default cache):

```bash
mvn -B -ntp -Dmaven.repo.local=/tmp/nexus-cache-lab-m2 \
  -s ci-settings.xml dependency:tree
```

On shared machines, give each test run a unique directory name to avoid leftover data. If the target directory already exists, the test can still reuse artifacts inside it; **do not treat it as a cold cache**. `-Dmaven.repo.local` must point to a valid writable location. Maven Wrapper or other tools may execute under a different JVM/user; inspect effective settings and actual outputs.

Sources: [Maven Settings Reference](https://maven.apache.org/settings.html), [Maven Resolver — Local Repository](https://maven.apache.org/resolver/local-repository.html).

## 4. What Types of Caching Exist in Nexus?

Nexus distinguishes three repository types:

| Nexus Type | Role | What Does "Cache" Mean? |
|---|---|---|
| **Hosted** | Source of truth for organization-published releases/SNAPSHOTs | Not an upstream cache; Nexus stores uploaded artifacts |
| **Proxy** | Intermediary to Maven Central or another upstream Nexus | **Caches** components, metadata, and negative results |
| **Group** | Single URL aggregating hosted/proxy members | May maintain group metadata and route results, without creating a full binary copy of every member |

Example:

```text
maven-public (group)
    ├── maven-releases  (hosted, internal releases)
    ├── maven-snapshots (hosted, development builds)
    └── maven-central   (proxy Maven Central)
```

A developer configures a Maven mirror to `https://nexus.example.internal/repository/maven-public/`. If JUnit is missing from local `.m2` and from the Nexus proxy cache, the request goes to Maven Central, and Nexus stores the downloaded component for subsequent clients. If an internal release was published to `maven-releases`, the Nexus group serves it directly from the hosted member, **not via a proxy cache**.

### 4.1. Maximum Component Age

On a **proxy repository**, `Maximum Component Age` (in minutes) governs how long Nexus waits before checking remote to see if a cached component was redeployed or changed.

- `-1`: never re-check cached components for changes. Typically suitable for immutable remote Maven **releases**, avoiding redundant requests.
- `0`: always eligible to check upstream on request; maximizes freshness at the cost of network/upstream traffic.
- Positive number, e.g., `1440`: approximately 24 hours.

**Do not set age=0 on all proxies just to "see new artifacts faster"**: excessive outbound requests slow down builds and overload upstreams. Distinguish checking **an existing file** from checking metadata announcing **a new version**.

### 4.2. Maximum Metadata Age

`Maximum Metadata Age` controls how often the proxy checks upstream for fresh metadata; Maven metadata lists release versions and SNAPSHOT timestamps. Smaller values let the proxy discover new versions sooner, at higher request cost. `-1` stops automatic checks for new metadata, unsuitable for proxies tracking continuous releases/SNAPSHOTs. `0` checks more frequently.

In [Repository Types](https://help.sonatype.com/en/repository-types.html), Sonatype notes that re-checking component metadata can follow the **greater value** between Maximum Component Age and Maximum Metadata Age, depending on metadata type and cached state. Thus setting only one field to 0 does not always refresh every response immediately. Check your exact version, settings, and logs when needed.

### 4.3. Negative Cache / Not Found Cache

When a client requests an artifact **not yet in the proxy**, Nexus queries upstream. If upstream responds "not found," the proxy can store that **not-found result** in its **Negative Cache (Not Found Cache)** with a TTL, often defaulting to `1440` minutes (24 hours).

Example:

1. 09:00: Maven requests `com.vendor:lib:2.1.0`; upstream has not published it yet → proxy records 404.
2. 09:05: upstream publishes that version.
3. 09:10: another client requests it via Nexus → **may still receive 404** because the negative cache has not expired.
4. Once TTL expires or an admin invalidates cache on that proxy → Nexus can query upstream again.

Negative caching cuts futile requests and shields Nexus and upstream from repeated lookups. Do not disable it globally just because one package arrived late; weigh upstream update frequency against request cost.

### 4.4. What Does Invalidate Cache in Nexus Do?

Under **Settings → Repositories → select proxy → Invalidate Cache**, this action:

- **Expires** metadata/component cache timers so the next request can check upstream.
- Clears the proxy's **Not Found Cache**.
- **Does not delete** cached binaries/JARs/POMs and **does not** pre-fetch all components.
- If run on a **group**, can affect member caches and merged metadata. Its blast radius is wider than a single proxy.

This is a **Nexus server** administrative action; it does not touch `~/.m2/repository` on developers' machines or runners. Do not confuse it with **Delete Component**, **Cleanup Policy**, **Compact Blob Store**, or **Rebuild Search Index**. Those actions do different things and can modify stored data or resources.

Per Sonatype, invalidation can increase outbound requests, so **target the specific proxy involved** rather than the entire group once you know where the issue resides.

Sources: [Repository Actions](https://help.sonatype.com/en/repository-actions.html), [Proxy Cache Settings — Sonatype Support](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting), [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).

## 5. How Releases and SNAPSHOTs Are Cached Differently

### 5.1. Releases: Versions Should Be Immutable

Maven releases carry fixed versions like `1.5.0`; Nexus **hosted release** repositories should enforce **Disable redeploy** so bytes for the same GAV never change after publishing. On a Maven Central proxy, most releases are likewise treated as immutable.

**Consequence:** if someone "fixes" a release by overwriting the same version on an upstream server, Maven local or Nexus proxy caches may keep serving the old copy. Lowering TTL to force updates for a mutated release undermines build reproducibility without fixing the root issue. The proper fix is to **publish a new version**, pin versions in POMs, and verify provenance/checksums.

### 5.2. SNAPSHOTs: Logical Coordinates and Timestamped Builds

An artifact at version `2.0.0-SNAPSHOT` can have many timestamped builds; Maven reads `maven-metadata.xml` to determine the latest SNAPSHOT:

```text
com/acme/billing/billing-client/2.0.0-SNAPSHOT/
    maven-metadata.xml
    billing-client-2.0.0-20261130.023000-2.jar
    billing-client-2.0.0-20261130.023000-2.pom
    ...
```

The timestamps and build numbers above are illustrative only, not real artifacts.

When a developer reports "a new SNAPSHOT was deployed yet Maven still pulls the old one," inspect **all** of these:

1. Which metadata is Maven local `.m2` using? Does `updatePolicy` or the CLI command allow querying remote?
2. Does the Nexus group include the right hosted snapshot or proxy snapshot member?
3. If the SNAPSHOT passes through a **proxy** (another remote Nexus), are `Maximum Metadata Age` and Negative Cache still active?
4. Does that Nexus version have a group merged metadata bug?
5. Was the version actually published with proper permissions upstream?

**Do not label everything a "Nexus cache bug"** when the new build may never have been deployed to the right hosted repo, or the group lacks the repository.

### 5.3. Maven updatePolicy and CLI Switches

In a Maven POM or settings profile, repository `<releases>`/`<snapshots>` can declare `updatePolicy`:

| updatePolicy Value | Meaning |
|---|---|
| `always` | Query remote whenever Maven evaluates the artifact instead of waiting |
| `daily` | Check once per day (typically the default) |
| `interval:15` | Check after a 15-minute interval |
| `never` | Never check for updates automatically under this policy |

This `updatePolicy` is a **Maven client decision**, distinct from **Nexus proxy's** `Maximum Metadata Age`. Other conditions like local repository presence, origin tracking, offline mode, and group caching also influence the outcome.

| Maven Command | Actual Effect |
|---|---|
| `mvn -U verify` | Forces remote checks for **missing releases** and **updated SNAPSHOTs** per Maven 3.9.x CLI |
| `mvn -o verify` | Runs **offline**; uses only valid local artifacts, never contacts Nexus |
| `mvn -nsu verify` | Suppresses SNAPSHOT updates during the run |
| `mvn clean` | Cleans build output (usually `target/`); **does not delete** local `.m2/repository` |
| `mvn dependency:purge-local-repository` | Selectively removes project dependencies locally and by default re-resolves them |
| `mvn -Dmaven.repo.local=/path/new-repo verify` | Uses an isolated local repo for the build; useful for diagnosing cold clients |

**`-U` is not "clear cache."** It does not delete existing release JARs or invalidate Nexus negative caches. If Nexus returns 404 from its Not Found Cache, forcing Maven to retry will still receive that same 404.

**`-o` does not mean "use Nexus cache while skipping Maven Central."** When offline, Maven does not contact Nexus at all. A runner with an empty local repo will fail even if the Nexus proxy already caches the dependency.

Sources: [Maven CLI Options](https://maven.apache.org/ref/3.9.8/maven-embedder/cli.html), [Maven Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html).

## 6. Standardizing the Nexus Maven Group in settings.xml

Assume:

- Nexus base URL: `https://nexus.example.internal`.
- `maven-public`: group containing hosted releases, snapshots, and Maven Central proxy as needed.
- Read account has only `browse/read` on the group; a separate publish account has `add` on hosted repos.

Sample `settings.xml` for developers or CI:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-read</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-read</id>
      <username>${env.NEXUS_READ_USER}</username>
      <password>${env.NEXUS_READ_TOKEN}</password>
    </server>
  </servers>
</settings>
```

**Explanation:**

- `mirrorOf=*` routes Maven remote repository requests through the group; use only when the group covers all needed sources, avoiding breaking special-purpose repositories.
- `server.id` must match `mirror.id` (`nexus-read`) so Maven locates the right credentials.
- Tokens/secrets must be securely injected by CI, never committed to Git or printed to console.
- Configuring a mirror does not empty `.m2`: artifacts cached before switching to Nexus may still be reused by Maven according to Resolver/origin rules.
- With Maven 4 and project-level `.mvn/settings.xml`, distinguish which settings are allowed at project scope; secrets and user settings should stay separate on the runner.

### 6.1. Checking Which Remote Path Maven Actually Uses

In a test project, run:

```bash
# Inspect effective settings to verify mirrors and localRepository.
mvn -B -ntp -s ci-settings.xml help:effective-settings

# Observe dependency resolution; enable debug in lab if needed.
mvn -B -ntp -s ci-settings.xml -X dependency:tree
```

**Operational warning:** `help:effective-settings` and `-X` can print environment/configuration details and very large logs. Run only with test settings, review for sensitive data before sharing output, and never paste unfiltered logs into public tickets.

What to look for in logs:

- Is Maven using the **intended settings file** and local repository?
- Are download/plugin URLs mirrored to `maven-public`?
- Do you see `Downloading from nexus-read`, `Downloaded from ...`, or messages about a prior failed attempt cached in the local repository?
- If Maven makes no HTTP calls, it either used a local artifact or is running offline.
- If Maven calls Nexus yet Nexus does not call upstream, the proxy cache may still be valid or negative cache is active.

## 7. Timeline Model: Why Do Two Clients See Different Results?

Suppose an organization builds `com.acme:billing-api:3.0.0-SNAPSHOT`. There are two machines:

- Developer A downloaded the SNAPSHOT yesterday; `~/.m2/repository` holds older POM/JAR/metadata.
- Runner B is ephemeral; each job starts with an empty local repository.
- Nexus `maven-public` includes the newly published hosted snapshot, or proxies another upstream Nexus.

| Time | Event | Developer A | Runner B |
|---|---|---|---|
| 08:00 | SNAPSHOT #10 available | `.m2` stores #10 | Not running yet |
| 09:00 | CI publishes SNAPSHOT #11 | Client A has not re-queried yet | No local cache |
| 09:05 | Same build starts | May use #10 depending on `updatePolicy`/metadata | Queries Nexus since local is empty |
| 09:06 | Nexus group returns metadata | If client queries, depends on group/hosted/proxy cache | May receive #11 if Nexus sees the new build |
| 09:10 | Developer A runs `-U` | Forces client to check remote | Irrelevant if job finished |

One client can appear "fresher" because of a cold cache, not because Nexus serves arbitrary versions. If the Nexus proxy is stale, **both A and B** can receive the older build even after `-U` or wiping local repos. This demonstrates why each layer must be tested independently.

### 7.1. Local Negative Cache Scenario

1. Maven local previously tried fetching an unpublished GAV, got an error, and wrote a `*.lastUpdated` tracking file.
2. Upstream or hosted later published this GAV.
3. Maven keeps reporting the old error stating roughly "resolution will not be reattempted until update interval has elapsed."
4. `-U` can make Maven retry, yet if the Nexus proxy's negative cache TTL has not expired, the response remains 404.
5. The right fix is distinguishing whether the **client is blocking retries** or **Nexus/server is returning 404**, before acting.

### 7.2. Local Artifact Created by `mvn install` Scenario

A developer runs `mvn install` for `com.acme:billing-api:3.0.0` before the hosted server receives the official release. The local repo contains the developer's locally built artifact. Builds on that machine can pick up that local build instead of the CI-published binary.

This is a critical distinction: the local repository is **not merely a cache from Nexus**. To verify a published binary, use a **fresh/isolated local repo** or compare checksums from a trusted source instead of assuming "Nexus served the right build" just because one machine built cleanly.

## 8. Diagnosing Layer by Layer Without Broad Deletion

Follow a safe order from lowest impact to highest impact.

```mermaid
flowchart TD
  A["Build downloads missing/stale Maven GAV"] --> B["Confirm GAV, version, Maven settings/mirror"]
  B --> C["Check local .m2, Maven offline/updatePolicy"]
  C --> D["Test with fresh local repository on test machine only"]
  D --> E{"Does fresh local get right artifact?"}
  E -->|Yes| F["Isolate cache/origin/failure state in old .m2"]
  E -->|No| G["Direct GET against Nexus group with proper account"]
  G --> H{"Does group GET return right artifact?"}
  H -->|Yes| I["Check Maven settings, permissions, URL, metadata"]
  H -->|No| J["Check group members / hosted or proxy"]
  J --> K["Check Nexus proxy TTL, negative cache, upstream"]
  K --> L["If justified: invalidate right proxy, retry"]
```

### Step 1 — Verify Coordinates and Intended Source

Write down **`groupId:artifactId:version:packaging[:classifier]`**, e.g.:

```text
com.acme:billing-api:2.5.1:jar
```

Check:

- Do POM `dependencyManagement`, BOMs, parent POMs, transitive dependencies, or plugin dependencies alter the effective version?
- Is it a **`-SNAPSHOT`** or an immutable release?
- Is the endpoint `maven-public` group, `maven-releases` hosted, `maven-snapshots` hosted, or `maven-central` proxy?
- Could content selectors, roles, or group member ordering hide the component?
- Is the client offline or overridden by another mirror?

### Step 2 — Inspect Local State Before Deleting Anything

Unix/Linux example:

```bash
# Inspect only files related to the GAV under investigation.
ls -la "$HOME/.m2/repository/com/acme/billing/billing-api/2.5.1/"
# If needed, inspect marker files and metadata. Contents may vary by Maven version.
```

Never run `rm -rf ~/.m2` as a first step. Deleting all of `.m2` can wipe `settings.xml`, certificates/tooling configs, credentials, and unpublished `mvn install` artifacts.

**Windows PowerShell** equivalent:

```powershell
Get-ChildItem "$env:USERPROFILE\.m2\repository\com\acme\billing\billing-api\2.5.1" -Force
```

### Step 3 — Test with a Fresh, Independent Local Repository

In a test project with valid POM/settings and read permissions:

```bash
# Linux: create an isolated local repository path for the test.
TEST_REPO="$(mktemp -d)"
mvn -B -ntp -s ci-settings.xml \
  -Dmaven.repo.local="$TEST_REPO" \
  dependency:tree
```

**Interpreting results:**

- Fresh local repo builds **correctly** while old local builds **wrongly**: likely stale artifact/metadata/origin/failure state on the client.
- Both **fail**: inspect Maven settings/URL, Nexus group, proxy/hosted, or upstream.
- Fresh local fails due to missing plugin or network policy block: cannot conclude server cache fault yet; read exact logs.

A cold-client test can download many dependencies/plugins, consuming bandwidth and I/O. Run in a test environment or approved window; never use this command as a way to wipe old data.

### Step 4 — Use Maven -U Purposefully

```bash
# Recommended for fresh SNAPSHOTs or releases previously marked missing.
mvn -B -ntp -s ci-settings.xml -U dependency:tree
```

Per Maven 3.9 CLI, `-U` forces remote checks for **missing releases** and **updated snapshots**. It does **not** delete already-downloaded artifacts and does not bypass Nexus TTLs. If using a Nexus proxy and upstream just published a new build, check Nexus cache when `-U` is not enough.

### Step 5 — Selectively Purge the Local Repository

Maven Dependency Plugin offers a supported goal:

```bash
# Lab example: refresh direct dependencies matching the specified coordinates.
mvn -B -ntp -s ci-settings.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.11.0:purge-local-repository \
  -Dinclude=com.acme:billing-api \
  -DresolutionFuzziness=version \
  -DreResolve=true
```

This deletes artifacts inside **the current job's local repository**, then re-resolves by default. `include` scopes by `groupId:artifactId`; `resolutionFuzziness=version` controls deletion granularity. **Always review the actual dependency tree**: the plugin cannot tell whether an arbitrary manual file in `.m2` is data you wanted to keep.

For parent POMs/plugins outside the current dependency graph, Maven docs provide `-DmanualInclude=...` and `-DreResolve=false`. Do not combine `manualInclude` with `include/exclude`, as they serve different purposes.

Plugin version `3.11.0` in the example matches current Apache Maven documentation; in enterprise environments, pin the version tested with your team's Maven/JDK.

**Preference:** test with a fresh local repo before purging or altering a developer machine's state. Purging local cache cannot fix missing or wrong data in hosted repos, Nexus groups, or upstreams.

### Step 6 — Use HTTP GET to Separate the Maven Client from Nexus

Example fetching the POM of a release **confirmed to exist**:

```bash
# NEXUS_URL and NEXUS_NETRC are securely provisioned.
curl --fail --silent --show-error \
  --netrc-file "$NEXUS_NETRC" \
  -o /dev/null \
  -w 'HTTP=%{http_code} bytes=%{size_download} time=%{time_total}s\n' \
  "$NEXUS_URL/repository/maven-public/com/acme/billing/billing-api/2.5.1/billing-api-2.5.1.pom"
```

Notes:

- `curl` **bypasses the Maven local repository**; it tests the Nexus URL directly.
- If the group returns 200 with the right POM yet Maven fails, check mirrors, credentials, local failure state, update policy, and transitive dependencies.
- If the group returns 404, test the **direct hosted or proxy member** using an authorized identity; if direct hosted returns 200 while group returns 404, check group membership, permissions, or metadata.
- If the proxy member returns 404 while upstream has it, check cache ages, Negative Cache, and remote proxy status.
- HTTP 200 from an endpoint does not guarantee the JAR matches checksum/version; when investigating wrong content, verify checksums and metadata, not status alone.

**Important:** a GET against a proxy can trigger a **cache-miss fetch** and store the artifact in Nexus if uncached. That is normal cache mutation; do not claim it was a purely read-only server measurement.

### Step 7 — Invalidate Only the Relevant Proxy When Evidence Supports It

A Nexus administrator opens **Settings → Repositories → relevant proxy → Invalidate Cache** when evidence confirms stale metadata or negative cache, then retries with a fresh Maven client or `-U` as needed.

Before invalidating a group, assess upstream load and impact across all members. This is **not** the first step when one developer has a stale `.m2`. Never blindly delete cache blobs, components, or run cleanup tasks to fix metadata issues.

## 9. Decision Table: Which Cache Needs Attention?

| Symptom | Diagnostic Check | Appropriate Action |
|---|---|---|
| Developer A fails, fresh CI runner builds cleanly | Compare local repos, `*.lastUpdated`, `settings.xml`, and Maven versions | Try `-U`, temporary local repo, or selective purge |
| Maven says previous failure was cached | `*.lastUpdated` exists; log says retry waits until interval elapses | `-U` or wait out update policy; check Nexus if still 404 |
| Both old and fresh local repos get 404 from Nexus proxy | GET group/proxy and check remote | Verify upstream; inspect Negative Cache/TTL, invalidate proxy if justified |
| Upstream just published version, Nexus does not see it | Proxy metadata age, Not Found Cache; group metadata | Wait for TTL or selectively invalidate; check Nexus version |
| New SNAPSHOT deployed to hosted, consumer still gets old one | Local Maven SNAPSHOT update + group member + metadata | Run `-U` on client; verify group/hosted before touching server |
| Direct hosted readable yet group returns 404 | Group membership, order, and permissions | Fix group config via change workflow; do not bulk-wipe `.m2` |
| Developer machine builds, runner fails with missing artifact | Developer ran `mvn install` without publishing | Publish official artifact to hosted and consume via group |
| `mvn -o` fails despite warm Nexus cache | Client local repo missing plugin/dependency | Preload local or allow online build first; `-o` never calls Nexus |
| `mvn clean` does not re-download dependencies | `clean` only clears `target/` | Use a fresh local repo or purge if genuinely needed |
| Invalidate Cache in Nexus does not change old local JAR | `.m2` still holds previously used JAR | Refresh client side per policy; do not assume Nexus is broken |
| Invalidate Nexus yet server cached JAR remains | Invalidate only expires freshness, does not delete binaries | Expected by design; if an overwritten release must be fixed, release a new version and enforce artifact integrity |
| Same GAV returns different bytes in two environments | Origin tracking, group order, namespace collision, repository mirror | Compare GAV + SHA-256, effective settings, and group membership |
| CI cache grows unbounded | Runner cache accumulates local versions, plugins, snapshots | Configure TTL/quota/keys for CI cache; leave server blobs alone |
| Proxy blob store full | Nexus cache, retention, and server disk capacity | Tune proxy cleanup policies and storage capacity; wiping `.m2` does not free Nexus disk |

## 10. Caching in CI/CD: Speeding Up Builds While Preserving Reproducibility

### 10.1. Ephemeral Runners vs. Shared Runners

| Runner Type | Maven Local Repo | Consequence |
|---|---|---|
| **Ephemeral** (fresh container/pod per job) | Empty unless cache is restored | Must download dependencies from Nexus; Nexus proxy reduces upstream load |
| **Ephemeral + CI cache** | Restored from CI artifact/cache store | Faster, yet can carry over stale metadata, locks, and failed markers |
| **Persistent self-hosted runner** | `.m2` persists across jobs | Saves bandwidth, yet requires disk management, file permissions, and concurrency care |
| **Runner shared across repos/teams** | May share local repo or volume | Risks namespace mixing, file permission errors, race conditions, or cache poisoning; consider isolation |

**Never share a writable `.m2` across concurrent processes/containers** without locking and supported Maven/Resolver strategies. Downloading or purging the same artifact simultaneously across jobs causes intermittent failures. On multi-tenant runners, prefer **per-job or trust-scoped local repos** and managed CI caches; Nexus still serves as the shared cache over HTTP.

### 10.2. Strategy to Balance Speed and Stability

1. **Nexus group** is the unified remote URL for Maven/Gradle; govern public/private sources via proxies/hosted repos, permissions, and members.
2. **Maven CI cache** optimizes local speed; key caches by OS/JDK/Maven version and dependency manifests as needed. Never include secret `settings.xml` files inside cached archives.
3. **Immutable releases** and fixed versions; artifact changes require publishing a new GAV. Avoid arbitrary dynamic versions / `LATEST` / `RELEASE`.
4. **SNAPSHOTs** belong on development/test branches only; verify refresh policies and lower metadata cache ages if faster feedback is needed, while watching proxy request load.
5. **Periodic cold-client tests** (fresh Maven local repo) ensure builds do not pass solely because of `mvn install` leftovers on a runner.
6. **Monitor both layers**: CI cache size, Nexus download counts, proxy hit/miss rates, 404 rates, upstream latency, blob store usage, and build durations.
7. **Never cache credentials**; supply them via the CI secret manager, rotate/revoke regularly, and scrub logs/debug output before archiving artifacts.
8. **Separate read/write permissions**: Maven builds read via groups, publishers deploy to specific hosted repositories. Never use admin accounts in pipelines.

### 10.3. Cache Inspection Worksheet for Production Incidents

When a release pipeline reports "dependency not found," record:

```text
Date, time, timezone: ______________________________________
CI job/run, Maven/Java version: ____________________________
Failing GAV/type/classifier: _______________________________
Actual local repository used: ______________________________
Persistent local repo or restored from CI cache: ___________
Maven settings.xml path, mirror URL, and server ID: ________
Maven updatePolicy / offline / -U flags: ___________________
Result on fresh local repo: ________________________________
HTTP GET against Nexus group: ______________________________
Direct hosted/proxy GET (if permitted): ____________________
Proxy remote URL and connection status: ____________________
Metadata Max Age / Component Max Age: ______________________
Negative Cache TTL / prior 404 hits: _______________________
Group members and order: ___________________________________
Expected/actual artifact checksum (if available): __________
Action taken on client or Nexus / owner: ___________________
Re-read result and timestamp: ______________________________
```

This worksheet avoids "fixing all of Nexus" when only one personal `.m2` is stale, and avoids wiping caches on hundreds of runners when the fault lies in a single proxy/gateway.

## 11. Four Hands-On Labs to Verify Behavior

### Lab A — Cold Maven, Warm Nexus

**Premise:** Nexus `maven-central` proxy has already cached a valid GAV such as `junit:junit:4.13.2` from a prior download. The test CI runner can reach Nexus and has group read permission.

1. Create a fresh test local repo and run Maven resolve via `maven-public`.
2. Observe Maven downloading the JAR/POM into the local repo.
3. Re-run with the same local repo: Maven reuses local files with fewer requests.
4. Use a second fresh test local repo: Maven calls Nexus again; since the proxy is warm, Nexus usually avoids contacting upstream.
5. Compare timings, HTTP logs, and transferred bytes instead of looking only at `BUILD SUCCESS`.

**Takeaway to prove:** two independent local repos share the **server-side Nexus proxy cache**.

### Lab B — Stale Local Negative Result

1. In a lab repository, attempt to resolve an unpublished GAV and record the response/`*.lastUpdated`.
2. Publish that GAV to an **authorized** Maven release hosted repo and confirm the group includes the hosted member.
3. On the old client, re-run to observe whether Maven retains the failure state.
4. Test `-U` and a fresh local repo; compare with a direct HTTP GET against the Nexus group.
5. Do not invalidate Nexus if the group GET already returns the new component.

**Conclusion:** Maven local caches **failed resolution history**, not just JAR/POM files.

### Lab C — Not Found Cache on Nexus Proxy

1. Using an **upstream lab Nexus** and a proxy lab Nexus, pick an artifact that does not yet exist.
2. Issue a GET through the proxy to populate the negative cache.
3. Publish that GAV to the **upstream lab**, keeping the GAV unchanged.
4. Call the proxy again before TTL expires; inspect logs/responses.
5. Invalidate **only that proxy**, then re-run GET; confirm whether the artifact downloads.
6. Compare with a fresh local Maven repo to rule out client failure state.

**Conclusion:** clearing local Maven cache does not clear **negative cache on Nexus**.

### Lab D — SNAPSHOTs and Metadata

1. Publish `1.0.0-SNAPSHOT` #1 to a lab upstream/hosted repo.
2. Have Maven client A download the SNAPSHOT and record the timestamped build.
3. Publish SNAPSHOT #2; run client A with/without `-U`, and client B with an empty local repo.
4. If a proxy sits between client and upstream, measure metadata cache age; if via a group, inspect merged metadata/group members.
5. Record which build resolved and why at each layer.

**Conclusion:** SNAPSHOTs require managing both **Maven `updatePolicy`** and **Nexus metadata freshness**. Never deliberately redeploy the same release to simulate SNAPSHOT behavior.

## 12. Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| "Nexus cache lives inside the developer's `.m2` folder." | `.m2` is the **client-side** local repository; Nexus proxy cache lives **on the server**. |
| "Deleting `.m2` removes artifacts from Nexus." | Clearing local only forces Maven to re-download when needed; server blobs/caches are untouched. |
| "Invalidate Cache in Nexus deletes all cached JARs." | Invalidate expires metadata/component ages and negative caches; it **does not delete binaries**. |
| "`mvn clean` refreshes dependencies." | `clean` clears project build outputs, not the Maven local repository. |
| "`mvn -U` forces Nexus to query Maven Central regardless of settings." | `-U` controls Maven's client decision; Nexus still enforces its cache ages and negative cache. |
| "`mvn -o` fetches dependencies from a LAN Nexus server." | Offline mode blocks all remote requests, including internal Nexus. |
| "Everything in the local repo came from Nexus." | `mvn install` also writes locally built artifacts into the local repository. |
| "If `curl` to Nexus returns 200, Maven will definitely resolve it." | Maven also depends on settings, mirrors, coordinates, metadata, auth, and local state. |
| "If the group returns 404, the proxy is always broken." | The group may lack a member, lack permissions, have the wrong GAV, or upstream may lack the artifact. |
| "Metadata Max Age=0 cures every stale package." | Maven local policy, negative cache, group metadata, remote behavior, and Nexus version still matter. |

### 12.1. Special Case: Stale Merged Maven Metadata in Certain Nexus Versions

Sonatype noted in its release notes that certain **Nexus Repository 3.90.x–3.92.x** releases had a bug causing **Maven groups with direct proxies** to continue returning stale merged `maven-metadata.xml` even when proxy metadata age was 0. The fix is to **upgrade to 3.93.0 or newer**; prior to upgrading, admins can invalidate the group cache after upstream deployments.

This illustrates why checking the **Nexus version** is essential when both Maven local cache and TTL settings look right yet SNAPSHOTs stay stale. Never apply this workaround to every version without verifying symptoms and release notes.

Source: [Nexus Repository 3.90.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-90-0-release-notes.html).

## 13. Self-Check Questions

1. What does the Maven client use `~/.m2/repository` for? Is `~/.m2/settings.xml` a cache?
2. Why can a CI runner with an empty local repo still download dependencies quickly when many developers have already built through Nexus?
3. Distinguish `mvn install` and `mvn deploy` in terms of where artifacts are written.
4. A developer builds successfully with a GAV never published to Nexus. What in `.m2` could explain this?
5. Which layer do `-U` and `Invalidate Cache` affect respectively?
6. If Nexus cached a 404 for an unpublished package, will deleting `.m2` immediately retrieve a newly published version?
7. Why can `-o` fail even when the Nexus proxy holds all required artifacts?
8. When should `Maximum Component Age=-1` be used? When does a low metadata age make more sense?
9. Why can the same SNAPSHOT coordinates resolve to different binaries at two times without editing the POM?
10. Does `dependency:purge-local-repository` modify Nexus hosted/proxy data?
11. Direct hosted GET returns 200 yet group GET returns 404; what factors do you check first?
12. What are the benefits and risks of sharing a CI cache across multiple jobs?
13. Which independent tests prove an issue resides in the Maven local repository?
14. How does redeploying a release under the same version affect build reproducibility and two-tier caching?
15. When encountering stale `maven-metadata.xml`, why verify the Nexus version before tuning cache TTLs?

## 14. Official Reference Documentation

The resources below document behavior across **two distinct systems**. Whenever Maven or Nexus is upgraded, re-check docs for your exact version and active schema.

1. [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html) — local/remote repositories, caching mechanics, and offline mode.
2. [Apache Maven — Settings Reference](https://maven.apache.org/settings.html) — `localRepository`, `settings.xml`, mirrors, servers, and credentials.
3. [Apache Maven — Configuring Maven](https://maven.apache.org/guides/mini/guide-configuring-maven.html) — local repository location and client-side configuration.
4. [Apache Maven Resolver — Local Repository](https://maven.apache.org/resolver/local-repository.html) — Enhanced Local Repository Manager, origin tracking, and locally installed data.
5. [Apache Maven — CLI Options](https://maven.apache.org/ref/3.9.8/maven-embedder/cli.html) — `-U`, `-o`, `-nsu`, and debugging flags.
6. [Apache Maven Dependency Plugin — purge-local-repository](https://maven.apache.org/plugins/maven-dependency-plugin/purge-local-repository-mojo.html) — selectively purging and re-resolving dependencies.
7. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html) — hosted/proxy/group repositories and server-side caching.
8. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — Component/Metadata Age and Negative Cache.
9. [Sonatype — Repository Actions](https://help.sonatype.com/en/repository-actions.html) — Invalidate Cache and its impact on groups/proxies.
10. [Sonatype Support — Proxy Repository Cache Settings](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting) — choosing ages/TTLs by workload.
11. [Sonatype Support — Troubleshooting Artifact Download Failures](https://support.sonatype.com/hc/en-us/articles/23865666617747-Repository-Troubleshooting-Artifact-Download-Failures) — NFC, groups, 404s, and root causes.
12. [Sonatype Nexus Repository 3.90.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-90-0-release-notes.html) — stale merged Maven metadata bug fixed in 3.93.0.

> **Passing criteria:** when a dependency is missing or stale, pinpoint whether **Maven local cache**, **Nexus proxy/group**, **hosted**, or **upstream** is the layer to inspect; choose the minimal intervention and prove the outcome using GAV, metadata, HTTP responses, and checksums rather than wiping caches wholesale.
