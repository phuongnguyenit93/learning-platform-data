# Impact of settings.xml, Mirrors, and Proxies on the Actual Download Source

## 1. Why Might Maven Declare Maven Central Yet Download from Another Address?

A Maven project uses the library `org.apache.commons:commons-lang3:3.17.0`. A developer looks at `pom.xml` and thinks Maven will download the artifact directly from Maven Central. However, the CI log prints:

```text
Using mirror company-maven (https://packages.example.org/repository/maven-public/)
    for central (https://repo.maven.apache.org/maven2/).
Downloading from company-maven: https://packages.example.org/repository/maven-public/...
```

This is an illustrative log example. It is not necessarily an error: Maven may have replaced the `central` repository with a **mirror** configured by the enterprise in `settings.xml`. This mirror in turn fetches artifacts from Maven Central, from another repository, from its own cache, or from sources allowed by administrators. If the file is already in the **local repository**, Maven does not even need to request downloading the artifact from any server during the current build.

To analyze accurately, separate four questions:

1. **What is the requested logical repository?** Such as `central`, `company-releases`, or `plugin-repository`.
2. **Which endpoint does Maven select after applying mirrors?** This is the remote repository address Maven uses in the build session.
3. **Where does the network connection go?** It may go directly or through the organization's HTTP/HTTPS proxy.
4. **Where do the artifact's bytes actually come from?** Possibly from local cache, repository manager cache, Maven Central, or another upstream.

This lesson belongs to the **Consuming with Maven** chapter of module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**. Understanding these configuration layers helps consume JVM libraries, control dependency sources, and prepare traceable CI/CD pipelines: from GAV, POM, and namespaces to verifying artifacts distributed via Maven Central.

After this lesson, learners can explain repository processing order, read `settings.xml`, write `mirrorOf` purposefully, distinguish mirrors from network proxies, identify the actual download URL in logs, and diagnose cases where CI downloads differently from personal machines.

## 2. Overview Model: From Dependency to Repository Layers

```mermaid
flowchart TB
    A["pom.xml: dependency GAV"] --> B["Maven assembles effective configuration"]
    B --> C["Logical repository: central, company-releases..."]
    C --> D{"Valid artifact in local repository?"}
    D -->|"Yes and eligible for reuse"| L["~/.m2/repository"]
    D -->|"Needs remote access"| M["Select mirror per settings.xml"]
    M --> P{"Matching network proxy?"}
    P -->|"No"| R["Selected remote endpoint"]
    P -->|"Yes"| X["HTTP/HTTPS proxy"]
    X --> R
    R --> C1["Repository manager/cache or remote repository"]
    C1 -.-> U["Upstream: Central or configured source"]
    C1 --> L
    L --> Z["Classpath and build progress"]
```

This path describes common decisions. Maven must also account for metadata, release/SNAPSHOT policies, plugin repositories, cache status records, and dependency resolution rules. The diagram does not mean every build command executes every branch.

| Concept | Role | Impact on Download Source |
| --- | --- | --- |
| **Declared repository** | Tells Maven where artifacts can be searched by GAV | Builds the logical repository list before mirror selection |
| **Mirror** | Replaces one or more logical repositories with a specified endpoint | Changes the **remote URL** and usually changes the repository ID Maven uses when connecting |
| **Network proxy** | Relays HTTP/HTTPS traffic through a network server | Changes the **network path**, usually without changing logical repositories or mirror URLs |
| **Local repository** | Stores artifacts and metadata on the machine running Maven | Can satisfy requests from cache without re-downloading during the build |
| **Repository manager** | Proxy/cache, hosted, or group of multiple artifact repositories | Can serve cached copies or fetch from upstream itself |

**Important point:** Maven's `mirror` is a mechanism for selecting **artifact repositories**, whereas `proxy` in `settings.xml` is a mechanism for routing network connections. A repository manager can act as a **mirror URL** for Maven while simultaneously acting as a **proxy/cache** for Maven Central. The word "proxy" in these contexts does not share the exact same meaning.

## 3. Where Does Maven Get Configuration From?

### 3.1. Two Levels of settings.xml

Maven supports two main settings configuration levels:

| Level | Common Path | Purpose |
| --- | --- | --- |
| **Global settings** | `<maven-installation>/conf/settings.xml` | Default configuration per Maven installation, e.g., shared mirrors or HTTP blocking policies |
| **User settings** | `~/.m2/settings.xml` on Linux/macOS; `%USERPROFILE%\\.m2\\settings.xml` on Windows | User-specific, build-machine, or CI-runner configuration |

Maven merges effective configuration from both levels; when matching entries conflict, user configuration can override global configuration under Maven's merge rules. Some Maven versions also have default entries in the global `settings.xml` file, so do not claim "I haven't created settings.xml, so there are definitely no mirrors."

You can select settings files via command-line options:

```bash
mvn -s /path/to/ci-settings.xml verify

# If needing to use global settings prepared by operators:
mvn -gs /path/to/global-settings.xml -s /path/to/user-settings.xml verify
```

`-s` is equivalent to `--settings`; `-gs` is equivalent to `--global-settings`. On Windows, use paths suitable for that shell and machine. If CI uses `-s`, editing a developer's `~/.m2/settings.xml` may not affect the pipeline.

### 3.2. POM, Super POM, and Settings Profiles

Three places commonly affect where Maven searches for dependencies:

- **Project `pom.xml` and parent POM:** declare `<repositories>` for dependencies and `<pluginRepositories>` for build plugins; can be inherited.
- **Super POM:** Maven's implicit configuration, normally containing the `central` repository pointing to Maven Central and corresponding plugin repository settings.
- **Profiles in `settings.xml`:** activated profiles can add repositories and plugin repositories alongside settings like properties. Unactivated profiles do not automatically take effect.

Example profile declaring a private repository in `settings.xml`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <profiles>
    <profile>
      <id>corp-repos</id>
      <repositories>
        <repository>
          <id>company-releases</id>
          <url>https://packages.example.org/repository/releases/</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>false</enabled></snapshots>
        </repository>
      </repositories>
    </profile>
  </profiles>
  <activeProfiles>
    <activeProfile>corp-repos</activeProfile>
  </activeProfiles>
</settings>
```

`packages.example.org` is an illustrative domain. Adding a repository like this **differs from creating a mirror**: Maven still has other logical repositories matching the effective configuration, and mirrors (if any) will be applied after they are determined. Depending on Maven version and policies, repository order also affects where Maven tries downloading artifacts. Do not look solely at XML ordering in one file to conclude the final URL with certainty.

### 3.3. Distinguishing Effective POM and Effective Settings

- **Effective POM** shows the POM after inheritance, applied profiles, and defaults; helps identify declared dependencies, repositories, and pluginRepositories.
- **Effective settings** shows the merged settings; helps inspect mirrors, proxies, servers, and settings profiles.
- **Execution logs** show which mirror Maven is using and which endpoint it is trying to download artifacts from. That is the closest evidence for a download request in **a specific build**.

Examples:

```bash
mvn help:effective-settings
mvn help:effective-pom
mvn -X dependency:resolve
```

The `help:*` and `dependency:resolve` commands themselves also use Maven plugins; on an uncached machine, Maven may need to download those plugins first before displaying output. Do not treat a plugin download failure at the diagnostic step as proof that the application's dependencies are wrong.

**Security note:** effective settings or debug logs can contain internal hostnames, private URLs, account names, or sensitive information even if some password fields are masked. Strip sensitive data before sharing externally.

## 4. What Does a Mirror in settings.xml Do?

A mirror is a rule telling Maven: **when a logical repository matches this criterion, connect to the mirror's URL**. Important elements:

| Element | Meaning |
| --- | --- |
| `<id>` | ID of the mirror; usually the key to match credentials in `<servers>` |
| `<name>` | Optional display name |
| `<url>` | Endpoint Maven uses after replacing the repository |
| `<mirrorOf>` | Selects one or more repository IDs that the mirror replaces |
| `<mirrorOfLayouts>` | Optional layout type filter, rarely needing adjustment in common scenarios |

### 4.1. Example Replacing Only Maven Central

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>company-central</id>
      <name>Company mirror of Maven Central</name>
      <url>https://packages.example.org/repository/maven-central/</url>
      <mirrorOf>central</mirrorOf>
    </mirror>
  </mirrors>
</settings>
```

When Maven intends to access the repository with **ID** `central`, it substitutes `company-central` and connects to the new URL. However, another repository with ID `company-releases` does not match `central`; it will not be replaced by this mirror.

**`mirrorOf` matches by repository ID, not by URL string**. A custom repository with ID `backup` whose URL matches Maven Central may not match the `<mirrorOf>central</mirrorOf>` rule. Conversely, a repository with ID `central` and a custom URL is still affected by the ID-based rule. Therefore, both ID name and URL must be inspected together when analyzing configuration.

### 4.2. Common Ways to Write mirrorOf

| `mirrorOf` | Practical Meaning |
| --- | --- |
| `central` | Matches only repository ID `central` |
| `repo-a,repo-b` | Matches either ID `repo-a` or `repo-b` |
| `*` | Matches all repositories per Maven's mirror rules |
| `external:*` | Matches external repositories, excluding local repositories such as `file:` or localhost per Maven rules |
| `external:http:*` | Matches external HTTP repositories; commonly used in policies blocking insecure HTTP |
| `*,!company-releases` | Matches all repositories except repository ID `company-releases` |
| `external:*,!trusted-internal` | Matches external repositories except ID `trusted-internal` |

Example consolidating download sources through an enterprise repository manager:

```xml
<mirrors>
  <mirror>
    <id>company-maven</id>
    <name>Managed Maven endpoint</name>
    <url>https://packages.example.org/repository/maven-public/</url>
    <mirrorOf>external:*</mirrorOf>
  </mirror>
</mirrors>
```

With this configuration, external repositories can be replaced by the shared endpoint. The repository manager must be configured to **actually know where to find artifacts** and apply release, SNAPSHOT, hosted, or upstream policies; merely writing `mirrorOf` does not itself create the ability to aggregate multiple repositories.

### 4.3. Mirror Selection Order and Common Pitfalls

When multiple mirrors can match a repository, Maven prioritizes finding a mirror whose `mirrorOf` **matches the repository ID exactly**; otherwise, it uses the matching mirror rule in declaration order. Thus:

```xml
<mirrors>
  <mirror>
    <id>central-only</id>
    <url>https://packages.example.org/repository/central/</url>
    <mirrorOf>central</mirrorOf>
  </mirror>
  <mirror>
    <id>external-common</id>
    <url>https://packages.example.org/repository/public/</url>
    <mirrorOf>external:*</mirrorOf>
  </mirror>
</mirrors>
```

Repository ID `central` will be handled by the exact-match mirror `central-only`, whereas another off-machine HTTP(S) repository can match `external-common`. Overlapping rules should be verified with actual logs.

**Maven does not automatically load-balance or try every mirror matching the same repository in turn.** A logical repository is normally paired with one matching mirror; to combine multiple upstreams, use a repository manager with proper grouping/proxy settings. A broken mirror URL can cause the build to fail even when Maven Central is working normally.

### 4.4. An HTTP Blocker Is Also a Mirror

In Maven 3.8.1 and later, the default configuration typically includes a mirror blocking **external HTTP** repositories under security policy, using `mirrorOf=external:http:*` and `blocked=true`. Therefore, messages like:

```text
Blocked mirror for repositories:
  [legacy-repo (http://repo.example.org/maven2/, default, releases+snapshots)]
```

do not mean Maven Central is down. They indicate that security configuration is blocking a repository using HTTP under active rules. The proper fix is usually switching to an HTTPS endpoint supported by the publisher or organization, fixing the repository ID/URL, and reviewing dependencies; avoid disabling the security policy just to get a build running.

## 5. How Does a Network Proxy Differ from a Mirror?

A **network proxy** in `settings.xml` is a connection setting used when the machine running Maven must pass through an HTTP proxy server to reach the internet. For example, a CI runner permitted outbound access only through `proxy.corp.example`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <proxies>
    <proxy>
      <id>corp-http-proxy</id>
      <active>true</active>
      <protocol>http</protocol>
      <host>proxy.corp.example</host>
      <port>8080</port>
      <nonProxyHosts>localhost|127.0.0.1|*.corp.example</nonProxyHosts>
    </proxy>
  </proxies>
</settings>
```

Field explanations:

- `<active>` indicates whether this proxy is enabled.
- `<protocol>` describes the proxy type. An HTTP proxy can usually carry HTTPS traffic via tunneling, depending on server and client capabilities.
- `<host>` and `<port>` are **the proxy's** address and port, not a Maven repository.
- `<nonProxyHosts>` lists hostnames bypassing the proxy per Maven/Java matching rules; `|` separates patterns and `*` can be used for host groups.
- If the proxy requires authentication, `<username>` and `<password>` may also be present; they must be supplied through the organization's secret management mechanism.

If no mirror is configured, Maven may still request `https://repo.maven.apache.org/maven2/` while **the network connection** traverses the company proxy. If there is a mirror `https://packages.example.org/repository/maven-public/`, Maven chooses the mirror first; an eligible proxy is then used to connect to the mirror URL. If the mirror hostname matches `nonProxyHosts`, the connection to the mirror can go directly.

| Scenario | URL Maven Attempts to Access | Machine May Traverse |
| --- | --- | --- |
| No mirror, no proxy | Maven Central (or declared repository) | Direct connection |
| Mirror for `central`, no proxy | Mirror URL | Direct connection to mirror |
| No mirror, with proxy | Maven Central URL | Network proxy |
| Mirror and proxy | Mirror URL | Network proxy unless mirror hostname is excluded |
| Valid artifact already in local cache | May not access remote during that run | Not necessarily any network connection |

**A proxy does not rewrite `groupId`, `artifactId`, or `version`**, and going through a proxy does not tell you whether the final artifact was served from Central or an internal cache. To know a repository manager's upstream, inspect the configuration/logs or operational documentation provided by the repository manager itself.

## 6. Credentials: Configuring the Exact ID Maven Actually Connects To

A repository manager may require a dedicated account. In Maven, the `<servers>` section of `settings.xml` stores credentials by **server ID**.

Suppose the mirror has:

```xml
<mirror>
  <id>corp-public</id>
  <url>https://packages.example.org/repository/maven-public/</url>
  <mirrorOf>central</mirrorOf>
</mirror>
```

Then the corresponding credentials entry normally must use `<id>corp-public</id>`, because that mirror is what Maven actually connects to:

```xml
<servers>
  <server>
    <id>corp-public</id>
    <username>USER_FROM_SECRET_STORE</username>
    <password>PASSWORD_FROM_SECRET_STORE</password>
  </server>
</servers>
```

**These are instructional placeholders**, not usable passwords. In CI, generate a temporary `settings.xml` using the pipeline's secret mechanism or an appropriate secure configuration mechanism; do not commit real passwords/tokens to repositories, and avoid printing settings containing credentials into logs. If using Maven's password encryption feature, understand the Maven version and how the decryption key is protected; do not treat settings encryption as a substitute for a secret manager.

A common mistake is declaring credentials under ID `central` while the actual mirror has ID `corp-public`. Then the build can hit `401 Unauthorized` because Maven does not select the right server credentials for the connected endpoint. Similarly, a `407 Proxy Authentication Required` typically involves **the network proxy's account**, distinct from a `401` returned by an artifact repository.

### Differences Between settings and POM

| Information Type | Appropriate Place | Why |
| --- | --- | --- |
| GAV, dependencies, plugin versions | Project's `pom.xml` | Describes the build and can be stored with source |
| Mirrors, network proxies, internal tokens | User or runner `settings.xml` | Environment-dependent and contains operational/credential info |
| Valid published repository URLs | POM, settings profile, or appropriate governance config | Determines allowed lookup sources per policy |
| Rules for where CI is allowed to download from | CI config files and organization's repository manager | Enforces shared policy across build machines |

It is not that repositories in a POM are always wrong. The key distinction is that **a POM can be public**, whereas `settings.xml` configures the specific machine and organization running Maven.

## 7. Local Repository Can Mask Mirror Differences

Maven typically stores artifacts in `~/.m2/repository`. Once a library has been downloaded, subsequent builds can pull data from cache. Depending on metadata, update policies, and how Maven tracks provenance, Maven may still need to query remote for missing versions or artifacts.

For example:

- A developer's machine previously downloaded `commons-lang3:3.17.0` while connected directly to Central.
- Today the enterprise adds mirror `company-maven`.
- The build command may succeed without showing a fresh JAR download in logs; this result **does not yet prove** the mirror works or that the repository manager contains the artifact.
- An empty-cache CI runner then fails with `404` or `401` from the mirror. Both behaviors can stem from cache differences.

A diagnostic command can use an isolated local repository to observe a fresh download:

```bash
mvn -s /path/to/ci-settings.xml \
    -Dmaven.repo.local=/path/to/isolated-m2 \
    -X dependency:resolve
```

**The paths are examples only.** Use a dedicated writable test directory with sufficient permissions; this command must be run inside a valid Maven project. Maven may still need to download the `dependency` plugin and transitive dependencies before completing. Once the issue is identified, remove diagnostic settings if not needed long-term.

Maven also has offline mode:

```bash
mvn -o verify
```

`-o` mode uses only components already present locally; if a needed dependency, plugin, or metadata is missing, the build can fail. A successful offline command **does not prove** connectivity to Central, mirrors, or proxies is working.

For SNAPSHOTs, metadata update policies and repository settings affect how often remote is queried. Depending on the situation, `-U` can be used to request appropriate update checks, yet do not treat `-U` as a way to bypass mirrors, fix credentials, or verify artifact provenance.

### Some Cache Files to Know

| File Pattern | Common Purpose |
| --- | --- |
| `group/path/artifact/version/*.jar` | Downloaded artifact file |
| `*.pom` | POMs of artifacts and dependencies |
| `_remote.repositories` | Information Maven uses to record repository sources associated with artifacts in the local cache |
| `*.lastUpdated` | Metadata related to status and timestamps of remote access attempts |
| `maven-metadata-*.xml` | Per-repository version and snapshot metadata |

These files are helpful when investigating cache yet **do not replace build logs** or independent evidence of where an artifact was published. Avoid deleting a user's entire `~/.m2/repository` as a default diagnostic step, as it can affect other projects.

## 8. Investigating the Actual Download Source Step by Step

When noticing a personal machine and CI download dependencies differently, an evidence-based workflow helps avoid guesswork.

### Step 1. Record Exact GAV and Environment

Example dependency under investigation:

```xml
<dependencies>
  <dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.17.0</version>
  </dependency>
</dependencies>
```

Record Maven/JDK versions, OS, running command, enabled profiles, active settings file, and local cache state. There is no need to change dependency versions "to try your luck" if symptoms point to networking and repository configuration.

### Step 2. Inspect Effective Settings and Effective POM

```bash
mvn -version
mvn -s /path/to/ci-settings.xml help:effective-settings
mvn -s /path/to/ci-settings.xml help:effective-pom
```

Check `mirrors`, `proxies`, `servers`, `profiles`, `activeProfiles`, `repositories`, and `pluginRepositories`. Specifically distinguish settings in `settings.xml` from repositories declared in POM/parent POM. If CI config is dynamically generated by a secret manager, use a redacted copy with sensitive data masked for inspection.

### Step 3. Enable Logging and Find Clues of the Selected Mirror

```bash
mvn -s /path/to/ci-settings.xml \
    -X dependency:resolve
```

In the log, look for meaningful lines like:

```text
[DEBUG] Using mirror company-maven (...) for central (...).
Downloading from company-maven: https://packages.example.org/repository/maven-public/...
Downloaded from company-maven: https://packages.example.org/repository/maven-public/...
```

This is an **illustrative example**, not output guaranteed to appear verbatim in every Maven version. If there is no `Downloading` line for the target artifact, check the possibility it came from the local repository. Logs can contain plugin or metadata downloads for other artifacts; cross-check the **exact GAV path** before drawing conclusions.

### Step 4. If the URL Is a Repository Manager, Check Upstream

A mirror URL like `/repository/maven-public/` may point to the organization's repository manager. From Maven logs you only know Maven connected to this manager. To know whether the manager served a cached copy or fetched it from Maven Central or another upstream, inspect grouping/proxy settings, access logs, cache state, or operational documentation provided by repository administrators.

An example path might be:

```mermaid
flowchart LR
    CI["CI runner"] -->|"mirrorOf=external:*"| RM["Repository manager: maven-public"]
    RM -->|"cache hit"| CACHE["Internal cache"]
    RM -->|"cache miss if policy allows"| CENTRAL["Maven Central upstream"]
    RM -->|"if configured"| HOSTED["Hosted repository"]
```

Do not infer Maven Central is the sole upstream merely from the name `maven-public`: an organization may allow or block multiple sources, or host internally uploaded artifacts.

### Step 5. Distinguish Which Layer's Error Is Occurring

| Symptom | Primary Hypothesis | How to Check |
| --- | --- | --- |
| `401 Unauthorized` from mirror | Missing/wrong repository credentials, wrong server ID | Compare `mirror.id` with `servers.server.id` and account permissions |
| `407 Proxy Authentication Required` | Network proxy requires authentication | Check `proxies`, secrets, and proxy policy |
| `404 Not Found` at mirror | Mirror or upstream lacks artifact, wrong URL/GAV, disallowed by policy | Check endpoint, repository manager config, GAV, and server-side logs |
| `Connection timed out` | DNS, firewall, proxy, route, or remote unresponsive | Check host/port, `nonProxyHosts`, network policy, and connection logs |
| `PKIX path building failed` | Cannot validate TLS certificate chain | Check truststore, proxy/repository CA, and server certificates |
| `Blocked mirror for repositories` | A mirror rule with `blocked=true` blocks the source, usually external HTTP | Check `mirrorOf`, HTTP/HTTPS URLs, and global settings |
| `Plugin ... could not be resolved` | Plugin repository or matching mirror unreachable | Check `pluginRepositories`, plugin download logs, and mirror config |
| Machine A build passes, CI fails | Different settings, mirrors, credentials, proxies, or cache | Compare effective configs, test with isolated local repository |

Error messages often contain multiple potential clues. Read **repository ID, URL, HTTP code, and artifact name** in the error to pick the closest hypothesis; do not treat a single error code as sole proof.

## 9. Three Common Configuration Scenarios

### Scenario A: Personal Machine Uses Maven Central Directly

Conditions: project uses the default Super POM, no active mirror for `central`, no network proxy required, and artifact absent from local cache.

```text
Maven (central) -> https://repo.maven.apache.org/maven2/
                   -> download POM/JAR -> local repository
```

Once the artifact is cached, subsequent builds do not necessarily connect externally. Even if `pom.xml` lists no `<repositories>`, Maven's default configuration can still place Central in the repository list.

### Scenario B: Enterprise Allows Only One Repository Manager

A user settings configuration might look like:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>corp-repository</id>
      <url>https://packages.example.org/repository/maven-public/</url>
      <mirrorOf>external:*</mirrorOf>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>corp-repository</id>
      <username>USER_FROM_SECRET_STORE</username>
      <password>PASSWORD_FROM_SECRET_STORE</password>
    </server>
  </servers>
</settings>
```

Typical flow:

```text
Maven central or other remote -> mirror corp-repository
                                  -> internal repository manager
                                  -> cache/hosted/upstream permitted by the company
```

Conditions for this scenario to work: the mirror URL is a valid Maven repository endpoint; the user/CI has permissions; the repository manager is allowed to fetch needed artifacts; configuration preserves release/SNAPSHOT and metadata handling. Do not add external repositories to the POM to "bypass" an enterprise mirror because wildcard mirrors can still redirect all Maven access, and doing so may violate dependency source policy.

### Scenario C: CI Runner on Corporate Network Uses Both Mirror and Proxy

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>corp-repository</id>
      <url>https://packages.example.org/repository/maven-public/</url>
      <mirrorOf>external:*</mirrorOf>
    </mirror>
  </mirrors>
  <proxies>
    <proxy>
      <id>corp-proxy</id>
      <active>true</active>
      <protocol>http</protocol>
      <host>proxy.corp.example</host>
      <port>8080</port>
      <nonProxyHosts>localhost|*.example.org</nonProxyHosts>
    </proxy>
  </proxies>
</settings>
```

Because `packages.example.org` matches `*.example.org` in `nonProxyHosts`, Maven can connect **directly to the internal repository manager** without going through the network proxy. If the mirror changes to a hostname not matching `nonProxyHosts`, Maven may try going through `proxy.corp.example`. Do not claim network flow from URLs and config alone: DNS, firewalls, JVM config, and proxy policies outside Maven also apply.

At the repository manager layer, there may be another outbound proxy from the manager out to Maven Central. The network proxy on the runner and the outbound proxy of the repository manager are two distinct operational components.

## 10. Impact on Supply Chain and Build Reproducibility

Using mirrors/proxies does not change the GAV coordinates of declared libraries, yet it can change the **actual distribution source**, visible metadata, resolved versions, and traceability in each build. To build a workflow for consuming and publishing JVM artifacts with clear provenance:

1. **Pin versions whenever possible.** Avoid relying on ranges, dynamic tags, or SNAPSHOTs for builds needing reproducibility. Lock plugin versions and configure parents/BOMs properly.
2. **Manage approved sources.** Use repository managers or intentional Maven policies; audit `mirrorOf` and exceptions, avoiding implicit access to unapproved repositories.
3. **Protect connections.** Prefer HTTPS and managed truststores; do not disable TLS verification or the HTTP blocker as a default workaround.
4. **Verify artifacts.** When high assurance is required, verify strong checksums, key-verified signatures, SBOMs, provenance, or appropriate dependency verification metadata. HTTPS to a mirror does not itself prove who authored the code.
5. **Record the build environment.** Save Maven/JDK versions, secret-free settings, repository/mirror IDs, download URLs, dependency tree results, and plugin versions. If using a repository manager, upstream logs from the manager may also be needed.
6. **Separate read and publish permissions.** Dependency download credentials should not hold publish rights; tokens used to publish to Central Portal need a separate permission scope and management via CI secrets.

### Why Must Remote URLs Be Distinguished from Artifact Provenance?

Suppose CI logs:

```text
Downloaded from corp-repository:
https://packages.example.org/repository/maven-public/org/example/core/1.0.0/core-1.0.0.jar
```

What this directly proves: **Maven received data from the `corp-repository` endpoint during that download**. What is not proven from this line alone: that the artifact came from Maven Central, was published by the intended entity, has a hash/signature matching a trusted source, or was built from the declared commit. Answering those provenance questions requires additional evidence from the repository manager, publisher, signatures, and build process.

Maven Central is an **artifact distribution system**, not an automatic guarantee that every dependency is safe. Mirrors and proxies assist distribution operations/governance, yet supply-chain control responsibility belongs to publishers, repository administrators, and consuming teams alike.

## 11. Practice Exercises with Suggested Answers

### Exercise 1. Predicting the Endpoint Maven Will Use

Given the configuration:

```xml
<mirrors>
  <mirror>
    <id>company-all</id>
    <url>https://packages.example.org/repository/public/</url>
    <mirrorOf>external:*</mirrorOf>
  </mirror>
  <mirror>
    <id>central-dedicated</id>
    <url>https://packages.example.org/repository/central/</url>
    <mirrorOf>central</mirrorOf>
  </mirror>
</mirrors>
```

Question: when Maven processes the `central` repository, which endpoint is chosen? When processing an external HTTPS repository with ID `vendor-releases`, which endpoint is chosen?

**Hint:** the mirror with `mirrorOf=central` is an exact ID match rule for `central`, so `central-dedicated` is used. `vendor-releases` does not exactly match `central` yet matches `external:*`, so `company-all` is typically used.

### Exercise 2. Diagnosing a 401 Error After Adding a Mirror

`settings.xml` has `<mirror><id>corp-maven</id>...<mirrorOf>central</mirrorOf></mirror>` and `<servers><server><id>central</id>...`. Maven reports `401` from the mirror endpoint.

**Hint:** check account permissions and set `server.id` to match `corp-maven`, because that mirror is the endpoint Maven accesses. Do not put real passwords in the POM or send unfiltered logs.

### Exercise 3. Difference Between Proxy and Mirror

Machine A runs Maven through a corporate HTTP proxy without a mirror. Machine B has mirror `corp-maven` yet its network allows direct access. Compare where Maven **sends HTTP requests in terms of URL** and **network path**.

**Hint:** machine A still targets the original repository URL, with connections possibly traversing the proxy; machine B targets the mirror URL, with connections possibly direct. Both cases still require checking local cache and upstream if wanting to know where bytes were actually distributed from.

### Exercise 4. Dev Machine Succeeds, CI Cannot Download

A dev machine has built the project for months, while a new CI runner reports `404` at the mirror. Propose three checks before editing dependencies.

**Hint:** (1) Compare effective settings and mirror IDs on both machines, (2) cross-check exact URL/GAV and repository manager policies, (3) use an isolated local repository or inspect debug logs to check whether the dev machine is using cache. If it is a plugin failing to download, check `pluginRepositories` as well.

### Exercise 5. Impact of a Wildcard Mirror

A project adds repository `https://vendor.example.com/maven` with ID `vendor`, yet CI configured `<mirrorOf>*</mirrorOf>` pointing to the repository manager. The POM author expects Maven to download directly from the vendor. Is that expectation guaranteed to hold?

**Hint:** no. The wildcard mirror matches the `vendor` repository, so Maven may access only the repository manager. You must check whether the manager proxies/hosts the vendor source, or adjust the repository policy intentionally.

### Quick Investigation Checklist

```text
[ ] GAV and artifact type (dependency or plugin) have been identified.
[ ] Checked Maven version, -s/-gs flags, and settings.xml location.
[ ] Read effective settings and effective POM.
[ ] Checked mirrorOf, mirror.id, and selected mirror URL.
[ ] Checked active proxy, host/port, and nonProxyHosts.
[ ] If authenticated, server.id matches the ID of the endpoint requiring auth.
[ ] Inspected logs for the exact artifact; distinguished local cache from remote download.
[ ] If endpoint is a repository manager, cross-checked cache and upstream.
[ ] Recorded source/evidence for review and CI/CD.
```

## 12. Official References

- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): structure of `settings.xml` and `mirrors`, `proxies`, `servers`, `profiles` elements.
- [Apache Maven — Guide to Mirror Settings](https://maven.apache.org/guides/mini/guide-mirror-settings.html): `mirrorOf` rules, mirror selection, and `external:*` patterns.
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): remote/local repositories, repository policies, and artifact resolution mechanism.
- [Apache Maven — Guide to Configuring Maven](https://maven.apache.org/guides/mini/guide-configuring-maven.html): Maven configuration files and user/global settings locations.
- [Apache Maven — Maven 3.8.1 Release Notes](https://maven.apache.org/docs/3.8.1/release-notes.html): external HTTP repository blocking policy in corresponding Maven versions.
- [Sonatype Central](https://central.sonatype.org/): workflows and requirements for consuming and publishing JVM libraries via Maven Central.

When analyzing a Maven dependency, separately trace **logical repository → selected mirror → network proxy → cache or upstream**. `settings.xml` governs much of this path out of view of someone reading `pom.xml`. Only conclude the actual download source after cross-checking effective configuration, the exact download request in logs, and evidence from the repository manager if it sits between Maven and Maven Central.
