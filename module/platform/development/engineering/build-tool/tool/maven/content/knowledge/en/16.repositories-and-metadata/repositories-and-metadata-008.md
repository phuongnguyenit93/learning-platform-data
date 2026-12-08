# Repository Managers, Proxy Caches, and Mirrors in Organizations

## 1. Why does a Maven development team need a repository manager?

A Maven project does not download only the JARs declared directly in `pom.xml`. It also needs **parent POMs**, transitive dependencies, Maven plugins, plugin dependencies, and sometimes metadata to resolve versions. If every laptop, CI machine, and build environment accesses multiple Internet sources independently, the team easily faces repeated downloads, network failures, fragmented access control, reliance on external repositories, or uncertainty about which binaries entered a build.

A **repository manager** is a binary artifact repository management service capable of sitting in front of remote repositories, **proxying and caching** artifacts/metadata, storing internal artifacts, and providing a single shared endpoint. Common products include **Sonatype Nexus Repository** and **JFrog Artifactory**; specific feature names and configuration paths vary by product and version.

A widely used organizational architecture is:

~~~text
Developer laptop / CI runner
    |
    | Maven: pom.xml + effective settings
    v
Maven local repository (~/.m2/repository)
    |
    | cache miss / metadata needing update
    v
Maven mirror URL (e.g., corp-maven)
    |
    v
Repository manager (group entry point: maven-public)
    |
    +-- proxy-central ----> Maven Central over HTTPS
    |
    +-- proxy-partner ----> approved third-party repository
    |
    +-- hosted-releases -> company released artifacts
    |
    +-- hosted-snapshots -> internal SNAPSHOT builds
~~~

The diagram depicts the **download flow**. Artifacts built for internal release typically follow a **separate upload flow** to hosted releases/snapshots via `mvn deploy`, rather than uploading to a download-only mirror URL.

**Main goal:** govern binary sources at one trusted point, reduce external downloads, improve reliability, and enable access control, auditing, and artifact policies. However, a repository manager **does not automatically make artifacts safe**, does not guarantee every dependency is available, and does not work offline automatically without proper configuration and operation.

## 2. Distinguishing five frequently confused components

| Concept | Where does it live? | Role |
| --- | --- | --- |
| **Remote repository** | POM, settings profile, parent/Super POM | A source Maven knows it can use to resolve artifacts by **repository ID and URL**. |
| **Mirror** | `settings.xml` under `mirrors` | A client rule **replacing the access endpoint** of a repository ID with an alternate URL. |
| **Repository manager** | Server service (Nexus, Artifactory...) | Proxies/caches, manages hosted/group repositories, and enforces centralized policies. |
| **Local repository** | Usually `~/.m2/repository` on the build machine | Cache of artifacts/metadata for **one Maven environment**; Maven checks it before contacting remotes. |
| **HTTP proxy** | `settings.xml` under `proxies` or OS/network config | Intermediary forwarding HTTP(S) connections; not a Maven mirror and unaware of artifact/repository groups. |

**A mirror is not a repository manager.** A mirror is purely a **Maven client-side URL selection rule**. That URL can point to a repository manager, a standalone mirror server, or another repository.

**A proxy cache inside a repository manager is not the local repository.** The local cache lives on each developer/runner machine; the repository manager cache lives on the server and can be shared across many builds. An artifact already cached on the repository manager yet absent from the local repository must still be downloaded by Maven to the client machine (usually over the internal network).

**A mirror is not a load balancer/failover list.** Maven selects one matching mirror for a repository; it does not sequentially try every declared mirror if the chosen endpoint fails. For HA/failover, design at the repository manager, DNS, load balancer, or infrastructure layer.

## 3. What repository types does a repository manager usually provide?

### 3.1. Proxy repository

A **proxy** is an intermediary repository pointing to an upstream source, such as Maven Central. When a client requests an artifact:

1. The repository manager checks whether suitable cached data exists.
2. If a valid cached copy exists and policy allows, the server returns it from cache.
3. If missing or needing an update check, the repository manager contacts upstream, receives the artifact/metadata, and caches it per policy.
4. The server returns the content to the Maven client; Maven may store an additional copy in the local repository.

The benefit is fewer redundant upstream requests and continued service for already-cached artifacts if upstream experiences an outage. **Do not claim a proxy cache always works offline:** never-cached artifacts, metadata refreshes, new snapshots, expiration policies, or security checks may still require upstream.

**There is no need—and it is not recommended—to mirror all of Maven Central via full synchronization.** Apache Maven documentation recommends using a repository manager as a caching proxy instead of attempting to mirror all of Central.

### 3.2. Hosted repository

A **hosted** repository is stored and managed directly by the organization itself. It typically holds artifacts produced by the organization's pipelines:

- `maven-releases`: stable versions, e.g., `1.4.2`.
- `maven-snapshots`: in-development versions, e.g., `1.5.0-SNAPSHOT`.

The server must be configured with **proper release/snapshot policies**, write permissions, and protection against arbitrarily overwriting release versions.

### 3.3. Group or virtual repository

A **group** (called a virtual repository in some products) is a single endpoint unifying **multiple repositories into one read interface**:

~~~text
maven-public (group)
    |
    +-- maven-releases (hosted)
    +-- maven-snapshots (hosted)
    +-- maven-central (proxy)
    +-- partner-libs (proxy, if approved)
~~~

Clients can use one URL while the **repository manager** decides which member is queried and in what policy/order. Do not assume every product resolves group members with the exact same algorithm; administrators must configure and test group ordering/policies.

**Group endpoints are typically read-only for downloads, not default upload targets.** `mvn deploy` requires an appropriate hosted target with write permissions and matching release/snapshot policy.

### When to choose which?

| Need | Suitable repository type |
| --- | --- |
| Cache Maven Central | Proxy to Maven Central HTTPS. |
| Store released company libraries | Hosted releases. |
| Store development builds | Hosted snapshots. |
| Single address for Maven to download public and private artifacts | Group/virtual containing approved members. |
| Upload release builds | Hosted releases, independent of download mirrors. |
| Upload `-SNAPSHOT` versions | Hosted snapshots. |

**A group does not automatically authorize or include every upstream repository.** If an upstream has not been added to the group/proxy, that artifact can still return 404 even though the client picked the right mirror.

## 4. Flow of artifacts, POMs, and metadata from client to cache

Maven artifacts have coordinates **groupId:artifactId:version**, plus `type`/`classifier` for special artifacts. Under standard Maven repository layout, coordinates:

~~~text
org.apache.commons:commons-lang3:3.14.0
~~~

correspond roughly to remote paths:

~~~text
org/apache/commons/commons-lang3/3.14.0/
    commons-lang3-3.14.0.pom
    commons-lang3-3.14.0.jar
    checksums / signatures if supplied by source
~~~

**The dependency's POM is just as important as the JAR** because Maven reads it for transitive dependencies, packaging, and metadata to construct the dependency graph.

**`maven-metadata.xml`** files serve distinct roles:

- At the **`groupId`** level: supports Maven plugin prefix mapping.
- At the **`groupId/artifactId`** level: helps discover version lists and release metadata.
- At the **`groupId/artifactId/baseVersion-SNAPSHOT`** level: helps map timestamped snapshot artifacts.

Metadata is data Maven reads and updates by policy, not a dependency users add to `pom.xml`. A proxy cache can cache both **artifacts** and **metadata**. Thus, the symptom "the JAR is already in the repository yet Maven still doesn't see the new version" can stem from metadata or cache policies rather than a missing JAR file.

**Releases and snapshots have different update behavior.** Release versions should be kept immutable in release workflows. Snapshots are designed to change contents across new deployments, usually carrying timestamp/sequence metadata; take care when caching, updating, and investigating "why CI still gets the old build".

## 5. Where does Maven get its list of remote repositories?

Maven can learn about repositories from several sources:

- `repositories` in the project or parent POM, including active profiles.
- `pluginRepositories` in POMs/profiles, for downloading Maven plugins.
- Settings profiles (`settings.xml`) when activated.
- The Super POM providing default repositories such as Maven Central.
- Repositories declared inside dependency POMs when resolution rules apply.

Maven establishes repository ordering from **effective settings**, **effective POM**, and dependency context, then **applies mirror selection before sending requests**. Repositories with different IDs sharing the same host are still evaluated under their individual IDs. Hence:

**`repositories` defines which sources Maven is allowed to search. `mirrors` defines replacement endpoints when Maven attempts to access a source. The repository manager is the server-side service performing proxying/caching/grouping.**

Illustrative POM snippet for a private source:

~~~xml
<repositories>
    <repository>
        <id>partner-releases</id>
        <url>https://packages.example.invalid/maven/releases/</url>
    </repository>
</repositories>
~~~

This is a **snippet inside `<project>`**, not a complete POM. The `.invalid` domain is an example only and cannot serve real downloads. A mirror with `mirrorOf=central` does not apply to a repository with ID `partner-releases`; a mirror with `mirrorOf=external:*` can apply if the URL counts as external per Maven rules.

**Do not edit every POM to hardcode the company repo manager URL.** Download routing configuration belongs in `settings.xml`/CI when the goal is centralized redirection without coupling project sources to one environment's infrastructure.

## 6. Configuring `mirrorOf` to route downloads through a repository manager

In Maven 3, user settings typically live at `~/.m2/settings.xml`, and global settings in the `conf` directory of the active Maven installation. You can specify another user settings file with `-s path/to/settings.xml`.

A settings file with a basic mirror section:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <mirrors>
        <mirror>
            <id>corp-maven</id>
            <name>Approved company Maven repository manager</name>
            <url>https://repo.example.invalid/repository/maven-public/</url>
            <mirrorOf>external:*</mirrorOf>
        </mirror>
    </mirrors>
</settings>
~~~

**This XML file is structurally valid, yet `repo.example.invalid` is an unreachable illustrative URL.** In real deployments, admins must replace it with a real HTTPS endpoint with proper permissions and complete proxy/group setup. Do not try running builds against the example address and conclude Maven or the repository manager is broken.

Explanation:

- `id=corp-maven` is the **mirror's ID**, not Maven Central's ID.
- `url` is the endpoint Maven uses for downloads when the mirror is selected.
- `mirrorOf=external:*` selects external repositories; in Maven, external excludes `localhost` or `file:` URLs.
- An internal repository at hostname `repo.company.internal` **still counts as external**: `external` in Maven syntax **does not mean outside the corporate network**.
- To preserve a specific remote repository, use an exclusion **by repository ID**.

### Common `mirrorOf` expressions

| Expression | Scope |
| --- | --- |
| `central` | Only the original repository with exact ID `central`. |
| `central,partner-releases` | Repositories with either of the listed IDs. |
| `*` | All eligible repository IDs, including `file:`/localhost sources unless excluded. |
| `external:*` | Repositories not on localhost and not using `file:`. |
| `external:http:*` | External HTTP repositories; available since Maven 3.8.0, commonly used for HTTP blocking policies. |
| `*,!corp-direct` | Everything except the repository with ID `corp-direct`. |
| `external:*,!corp-direct` | External repositories except `corp-direct`. |

**These are not regexes or dependency coordinate filters.** `mirrorOf` matches against the **original remote repository's ID**; `!` excludes by ID and commas separate tokens. Avoid extra spaces: e.g. `!repo1,*` matches the intended wildcard exclusion, whereas `!repo1, *` may not match as expected.

### What precedence is used when choosing a mirror?

Maven checks mirrors whose **`mirrorOf` exactly matches the repository ID** first, then evaluates patterns; if multiple patterns match, **mirror order in effective settings** determines the outcome: Maven picks the first match according to rules.

For example, given mirror A (`mirrorOf=external:*`) and mirror B (`mirrorOf=central`): when Maven evaluates repository ID `central`, **mirror B can be chosen even though declared later**, because of the exact ID match.

**Only one mirror is selected per repository access.** Do not create multiple mirrors with `mirrorOf=*` expecting Maven to load balance or fail over to the second when the first returns 503. To combine multiple upstreams, configure that inside the repository manager.

## 7. Organizational mirror policy: single entry point or controlled exceptions?

Two common patterns:

**Pattern A — single entry point for all remote repos**

~~~xml
<mirror>
    <id>corp-maven</id>
    <url>https://repo.example.invalid/repository/maven-public/</url>
    <mirrorOf>*</mirrorOf>
</mirror>
~~~

Pros: easy to enforce "all downloads go through an approved repository". Condition: the repository manager must provide needed artifacts or proxy approved sources. Cons: may mirror localhost/`file:` repositories used for testing; unproxied repositories cannot be reached directly. Use when the organization truly needs to block all other download sources.

**Pattern B — mirror external only, keep a dedicated source**

~~~xml
<mirror>
    <id>corp-maven</id>
    <url>https://repo.example.invalid/repository/maven-public/</url>
    <mirrorOf>external:*,!corp-direct</mirrorOf>
</mirror>
~~~

`corp-direct` is a hypothetical **repository ID** that must still be declared in a valid POM/settings if you actually want to access it; an exclusion does not create a repository. This pattern can preserve `file:`/localhost repos for integration tests plus one dedicated remote ID.

**Do not add exceptions for unvetted public sources just to make a build temporarily pass.** Exceptions can bypass organizational artifact controls. If a legitimate library is missing, add an approved proxy/upstream or artifact-ingestion process in the repository manager.

## 8. Authentication: server ID must match mirror ID

If the mirror endpoint requires login, Maven reads credentials from `servers` in settings. Example complete settings file with both mirror and server:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <mirrors>
        <mirror>
            <id>corp-maven</id>
            <url>https://repo.example.invalid/repository/maven-public/</url>
            <mirrorOf>external:*</mirrorOf>
        </mirror>
    </mirrors>
    <servers>
        <server>
            <id>corp-maven</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

This is an **illustrative configuration**; replace the URL and supply environment variables via trusted secret management. For repository managers allowing anonymous reads, `<servers>` can be omitted for downloads. Never commit settings containing tokens to Git or place tokens in POMs.

**The authentication key here is `corp-maven` — the ID of the active mirror**, not the original `central` repository. If mirror ID and server ID differ, a request may receive 401/403 even with the right URL.

Newer Maven versions may also restrict credentials by **origin (scheme/host/port)** in addition to ID; consult documentation for your organization's Maven version. The core safety rule remains preventing untrusted repositories from receiving credentials via colliding IDs.

### Network proxies differ from mirrors

If machines reach the Internet only via an HTTP(S) proxy, settings also has a `<proxies>` section. That manages **network transport**, unlike mirrors selecting Maven repositories. In corporate networks, Maven can use **both a network proxy and a repository manager mirror URL**; configure both layers according to network architecture. Never copy proxy credentials into `<servers>` expecting the HTTP network proxy to pick them up.

### Secrets principles for CI

- Use **read**-only accounts/tokens for jobs that only download dependencies.
- Deploy jobs may need separate **write** accounts/tokens; scope permissions by release/snapshot repo.
- Never print all environment variables or `settings.xml` contents containing secrets.
- Supply settings/credentials via CI's secret store to the appropriate execution runner/container.
- Prefer HTTPS endpoints and verify certificate chains; never disable TLS verification to bypass transient errors.

## 9. Deploy flow differs from download flow

**`mirrors` redirects Maven dependency/plugin resolution**, and does not automatically alter URLs configured for `mvn deploy`.

When publishing a project's artifacts, Deploy Plugin normally reads `distributionManagement` from the POM:

~~~xml
<distributionManagement>
    <repository>
        <id>corp-releases</id>
        <url>https://repo.example.invalid/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
        <id>corp-snapshots</id>
        <url>https://repo.example.invalid/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

This is an **XML snippet placed in the POM**, not a standalone file; both URLs are examples with no real server. Releases use `<repository>`, while versions ending in `-SNAPSHOT` typically use `<snapshotRepository>` when declared.

Deploy credentials in settings have IDs matching those targets:

~~~xml
<servers>
    <server>
        <id>corp-releases</id>
        <username>${env.MAVEN_DEPLOY_USER}</username>
        <password>${env.MAVEN_DEPLOY_TOKEN}</password>
    </server>
    <server>
        <id>corp-snapshots</id>
        <username>${env.MAVEN_DEPLOY_USER}</username>
        <password>${env.MAVEN_DEPLOY_TOKEN}</password>
    </server>
</servers>
~~~

This `<servers>` block is **placed inside the same settings file** as the download mirror if applicable; do not create two separate `<servers>` elements in the same file. Write permissions and release immutability policies must be enforced by the repository manager. Separate tokens/roles can also be used for releases and snapshots if policy requires.

| Operation | Typical target | ID for credentials |
| --- | --- | --- |
| `mvn dependency:resolve`, compile/test | Mirror pointing to download group/proxy | **Mirror ID**, e.g. `corp-maven`. |
| Maven downloading plugins | Mirror of plugin repository with matching ID | Selected mirror ID. |
| `mvn deploy` release | Hosted releases per `distributionManagement` | **Deployment repository ID**, e.g. `corp-releases`. |
| `mvn deploy` snapshot | Hosted snapshots per `distributionManagement` | **Snapshot repository ID**, e.g. `corp-snapshots`. |

**Deploy 401/403 errors should not first be "fixed" with `mirrorOf`.** Check the deployment URL, permissions, matching server ID, release/snapshot policy, and whether the artifact already exists.

## 10. Releases, snapshots, and metadata need different policies

A repository manager serving both released binaries and development builds needs clear policies:

- **Releases:** stable versions, should be immutable; published once with controlled write/overwrite permissions. Enforce promotion, approval, and scanning workflows per organizational requirements.
- **Snapshots:** can be deployed repeatedly with `-SNAPSHOT` versions; timestamped resolution metadata can change. Avoid uncontrolled snapshots in production releases.
- **Artifact metadata:** `maven-metadata.xml` and checksums/signatures help Maven resolve versions/snapshots and verify consistency. Metadata is also cached and has its own update policies.
- **Proxy negative cache:** some repository managers cache artifact/metadata not-found results for a period; an artifact just published upstream does not mean every client download immediately sees it.
- **Retention:** old snapshots should have cleanup policies balanced against reproducibility/audit needs; never arbitrarily delete important releases.
- **Source security:** proxy only approved upstreams, and enforce checksum, vulnerability, and license policies where organizational tooling supports them. A fast cache is not proof an artifact is safe.

### Maven `updatePolicy` is not the repository manager's TTL

In POM/settings repository policies, Maven supports `updatePolicy` values such as **`always`**, **`daily`**, **`interval:N`** (minutes), and **`never`**. They affect the **Maven client's update check decisions** for repositories/metadata in context.

The repository manager has its own **cache/metadata/negative-cache TTLs**. These two layers are functionally independent: changing a client-side policy **does not purge the server cache**, and purging the server cache **does not make local Maven immediately re-download every JAR**.

**`mvn -U`** asks Maven to check for applicable updates, especially for snapshots and missing releases per Maven's rules. It **is not a command to "wipe both cache layers and re-download everything"**. When debugging, separate local cache, remote manager cache, and upstream.

## 11. Plugin repositories must also route through the right source

A project can download dependencies successfully yet fail when resolving a Maven plugin. Common causes:

- Maven has **`repositories`** for dependencies, while **`pluginRepositories`** has a different ID/URL.
- The repository manager group contains dependencies yet lacks plugins or needed plugin dependencies.
- Mirror selection covers only one repository ID, e.g., `mirrorOf=central`, while the project's plugin repository has another ID.
- Plugin prefix resolution needs metadata about plugin groups and artifacts that the manager is not serving properly.

Example POM snippet with two repository IDs:

~~~xml
<repositories>
    <repository>
        <id>partner-deps</id>
        <url>https://packages.example.invalid/maven/dependencies/</url>
    </repository>
</repositories>
<pluginRepositories>
    <pluginRepository>
        <id>partner-plugins</id>
        <url>https://packages.example.invalid/maven/plugins/</url>
    </pluginRepository>
</pluginRepositories>
~~~

This is only an **illustrative POM fragment**. A mirror with `mirrorOf=partner-deps` **does not** match `partner-plugins`; redirecting both requires a list of IDs or an appropriate pattern.

**The repository manager must serve Maven plugin POMs/JARs and plugin dependencies**, not only application libraries. When a plugin fails to resolve, first inspect **which artifact** and **which repository ID/URL** Maven is trying.

## 12. Java 17 example: verifying dependency downloads through a repository

This example uses a dependency on Maven Central to trigger real download requests. It runs **when no broken mirror is configured** and Maven can reach the artifact source; afterward, use settings with a mirror **using real URLs** to verify the organization's repository manager.

Structure:

~~~text
repo-manager-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/repository/App.java
    └── test/java/vn/example/repository/AppTest.java
~~~

### 12.1. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>repo-manager-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This POM **declares no internal infrastructure**. It describes the dependencies and plugins the build needs; whether Maven downloads directly or through a manager is determined by the environment's Maven settings.

### 12.2. `src/main/java/vn/example/repository/App.java`

~~~java
package vn.example.repository;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static String title(String raw) {
        return StringUtils.capitalize(raw.trim());
    }

    public static void main(String[] args) {
        System.out.println("Repository OK: " + title("  maven"));
    }
}
~~~

### 12.3. `src/test/java/vn/example/repository/AppTest.java`

~~~java
package vn.example.repository;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void formatsTextUsingDependency() {
        assertEquals("Maven", App.title("  maven"));
    }
}
~~~

### 12.4. Baseline build without illustrative URLs

From `repo-manager-demo/`, on a Maven/JDK machine able to download dependencies:

~~~bash
mvn --version
mvn -B -ntp clean verify
~~~

The build uses whichever repositories are effective in that environment; by default Maven can reach Maven Central, yet if user/global settings already define another mirror, Maven uses that mirror. To know the real source, inspect settings and logs rather than inferring from the POM alone.

Copy runtime dependencies and run on Linux/macOS:

~~~bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.6.1:copy-dependencies -DincludeScope=runtime -DoutputDirectory=target/runtime-libs
java -cp "target/classes:target/runtime-libs/*" vn.example.repository.App
~~~

Windows PowerShell/cmd.exe:

~~~powershell
java -cp "target\classes;target\runtime-libs\*" vn.example.repository.App
~~~

**Exact stdout of the Java command launching App**, when the console renders Unicode properly:

~~~text
Repository OK: Maven
~~~

`mvn verify` only builds/tests; it does not automatically print `App.main` stdout. Commons Lang is copied into `runtime-libs` because Dependency Plugin's `includeScope=runtime` includes compile dependencies as well. Do not use `java -jar` because the POM has no `Main-Class` in the manifest and the JAR does not normally bundle Commons Lang.

### 12.5. Building through the organization's repository manager

Once you have **`corp-settings.xml` with real URLs**, try:

~~~bash
mvn -s corp-settings.xml -B -ntp clean verify
~~~

If the repository manager is configured properly, it serves the required dependencies, plugins, and metadata; Maven reports build success. **Do not use the `.invalid` URLs from this lesson verbatim**: they are intentionally nonexistent and the build will fail if Maven needs to connect.

To observe **mirror selection** in logs, you can run:

~~~bash
mvn -s corp-settings.xml -B -ntp -X org.apache.maven.plugins:maven-dependency-plugin:3.6.1:resolve
~~~

In some Maven versions, debug logs contain a line similar to:

~~~text
Using mirror corp-maven (https://repo.example.invalid/repository/maven-public/) for central (https://repo.maven.apache.org/maven2/).
~~~

This line is **only an illustrative sample**, not a log guaranteed to appear verbatim. With real URLs, the address will differ. If all artifacts are already in the local repository, Maven may issue few requests; mirror selection and actual downloading are two distinct steps to read carefully.

## 13. Checking settings, repository order, and network flow

### Step 1 — identify Maven/JDK

~~~bash
mvn --version
~~~

If the project uses Maven Wrapper, check the same Maven version as CI via `./mvnw --version` or `.\mvnw.cmd --version` on Windows. Certain mirror/HTTP blocker features and settings handling can differ between Maven 3 and Maven 4.

### Step 2 — view effective settings

~~~bash
mvn help:effective-settings
mvn -s corp-settings.xml help:effective-settings
~~~

If a misconfigured mirror stops Maven from downloading Help Plugin, those commands can fail; in that case read settings in a secure editor and check the first error line. When sharing `effective-settings` output, strip infrastructure details, sensitive IDs, and credentials.

### Step 3 — check effective POM and profiles

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
mvn help:active-profiles
~~~

These commands show which POM/parent/profile contributed each repository ID/URL. The first repository Maven tries **can differ** from the first repository you see in a single POM file; Maven considers effective settings, POMs, and context per repository ordering rules.

### Step 4 — inspect mirror and artifact logs

~~~bash
mvn -B -ntp -X dependency:resolve
~~~

Read lines with `Using mirror ... for ...`, original repository ID, mirror ID, endpoint URL, artifact coordinates, and actual HTTP status. **Never post raw debug logs** to public channels when they contain internal addresses or secrets.

### Step 5 — compare two cache tiers

- **Client local repository:** are artifact/POM/metadata already on the runner?
- **Repository manager:** is the artifact cached in which proxy/hosted/group? Is there a negative cache or stale metadata?
- **Upstream:** does the manager have access to the right HTTPS endpoint and policy?
- **Repository/Release policy:** is the artifact a release or snapshot, and does the group endpoint serve that kind?

Do not delete all of `~/.m2/repository` on a real machine before understanding the error. To test from a clean local repository, create a new directory and run:

~~~bash
mvn -Dmaven.repo.local=target/fresh-m2 -B -ntp clean verify
~~~

This tests downloading needed artifacts/plugins into an isolated project-local cache, yet **does not turn the repository manager into a clean cache**. You can use a separate path in CI/terminal to avoid touching the main Maven repo; note that `target/` will be wiped by `clean`, and Maven can still reuse other configuration from user settings.

## 14. Read errors at the right layer instead of guessing fixes

| Symptom | Layer likely at fault | First check |
| --- | --- | --- |
| Maven keeps accessing Central directly | Mirror selection/settings | Check `mirrorOf`, original repository ID, settings file, and debug logs. |
| `401 Unauthorized` | Authentication | Does `servers/server/id` match mirror/deploy ID? Is the token supplied on the runner? |
| `403 Forbidden` | Permissions/policy | Does account have read/write access to the right repo? Is the artifact blocked or quarantined? |
| `404 Not Found` | Content/group/upstream | Does the group include the needed hosted/proxy, right release/snapshot type, or active negative cache? |
| `429 Too Many Requests` | Rate limiting/quota | Limit blind parallelism/retries; locate whether 429 comes from manager or upstream and check quotas. |
| `502/503/504` | Manager/upstream/network | Check health, timeouts, DNS, gateway, upstream status, server resources. |
| `PKIX path building failed` | TLS/certificate | Check chain and JDK truststore, hostname, and TLS proxy; never disable certificate verification. |
| `Blocked mirror for repositories` | Insecure HTTP policy | Switch to HTTPS or approved HTTPS repo manager; check `external:http:*`. |
| Dependencies download yet plugins fail | Plugin repositories/plugin graph | Check `pluginRepositories`, mirror ID, and plugin artifacts in the group. |
| `-SNAPSHOT` still gets old build | Metadata/update policy/cache | Check timestamped metadata, local update checks, proxy cache TTL, and deployed builds. |
| Release appears to change content | Release workflow | Check immutability/checksums; never overwrite releases as a quick fix. |
| CI differs from personal machine | Settings/runner/cache | Compare Maven/JDK, settings, profiles, tokens, cache, and actual accessed sources. |

**401 differs from 403; 404 differs from DNS failure.** Many Maven problems are wrapped in `Could not resolve dependencies`, so read the **root cause** (artifact, repo ID, URL, HTTP status, certificate) before changing the POM.

### HTTP blocker

Starting with Maven 3.8.1, Maven distributions apply a default policy blocking external insecure HTTP repositories (using mirror selector `external:http:*` and `blocked` attribute). The goal is to reduce the risk of downloading artifacts over unencrypted channels.

Do not disable the blocker or add arbitrary HTTP mirrors just to pass a build. Switch sources to HTTPS, update dependencies/POMs holding legacy URLs, or ingest artifacts into a controlled HTTPS repository manager.

## 15. Designing infrastructure for CI and multiple teams

### Permission separation

- Developers and CI build jobs: **read** via download group.
- Release pipelines: **write** to approved hosted release targets.
- Snapshot CI jobs: deploy permissions to hosted snapshots per workflow.
- Administrators: configure groups/proxies/retention and allowlists; never share admin credentials with runners.

### Availability and performance

The repository manager can become a **shared dependency**. Consider backups, storage monitoring, HA/load balancing as supported by the product, health checks, cache hit/miss metrics, upstream latency, and recovery procedures. **A mirror in settings** does not automatically give server high availability.

### Source policies and supply chain security

Use upstream allowlists, HTTPS, checksums/signatures where available, vulnerability and license evaluation, and quarantine non-compliant artifacts. Capabilities such as scanning or admission policies **are not enabled by default in every repository manager**; they must be deployed and monitored.

Record **artifact coordinates, checksums, source repositories, download timestamps, and build provenance** where supported. That enables tracing when an internal library changes or a security advisory drops.

### Cost management

Monitor blob store capacity, metadata, unused artifacts, and snapshot retention. Caching speeds up repeated downloads, yet keeping every snapshot forever is not free.

### Caching in CI

Ephemeral runners may lose the local Maven repository after each job; a repository manager still cuts upstream load via its shared cache. If runners cache local Maven artifacts, pay attention to TTL, permissions, multiple Maven versions, and risks of stale artifacts. Never share a concurrently writable local repository across runners in a way unsupported by Maven or the build system.

## 16. Common organizational mistakes

**"Adding a mirror makes Maven automatically proxy every repository."** False. A mirror only redirects endpoints; the repository manager must be configured to proxy/group actually approved sources.

**"Multiple mirrors with the same pattern fail over automatically."** False. Maven picks one matching mirror; it does not combine or fail over between mirrors.

**"`external:*` means only repositories on the public Internet."** False. An internal hostname other than localhost can also match.

**"Changing `mirrorOf` redirects the `mvn deploy` target too."** False. Deploy uses `distributionManagement`/Deploy Plugin or corresponding deploy configuration.

**"Server ID must equal `central`."** False if Maven uses mirror ID `corp-maven`; download credentials follow the selected endpoint ID.

**"Maven only resolves dependencies; plugin mirrors are unnecessary."** False. Plugins, plugin dependencies, and metadata also need suitable repositories.

**"If one build passes, the cache is guaranteed sufficient for all future builds."** False. New artifacts/plugins, new snapshots, different profiles, or expired metadata can change needs.

**"Using `-U` wipes the entire cache."** False. Understand client update checks vs. server cache policies.

**"A cached artifact is automatically safe and scanned."** False. Implement source control policies, checksum/provenance checks, and appropriate security steps.

**"Disabling TLS/HTTP blockers is a fine fix."** False. That removes a protective layer; prefer HTTPS and proper trust chains.

**"A group contains hosted releases and snapshots, so uploading to the group works too."** Do not assume that. Deployments usually require a hosted endpoint with explicit write permissions.

## 17. Checklist for deploying a repository manager for a team

1. **List sources** projects truly need: Maven Central, partners, private libraries, plugins, snapshots, and deploy targets.
2. **Choose a repository manager** fitting operational needs, access control, backups, HA, and policies; never assume any product is secure unconfigured.
3. **Create proxies** to approved HTTPS upstreams with appropriate caching, metadata, SSL, and policies.
4. **Create hosted releases/snapshots** with separate versioning rules, write permissions, and retention.
5. **Create a read group** containing required members; verify ordering and release/snapshot support.
6. **Configure mirror ID/URL** in machine/CI settings; pick `central`, `external:*`, or `*` per policy, adding exclusions only with justification.
7. **Issue credentials for the actual IDs** and separate read/write permissions; use secret stores instead of committing passwords.
8. **Design deployments** with `distributionManagement` pointing directly to the appropriate hosted repo.
9. **Test both dependencies and plugins** from an isolated test local cache; inspect source repos, artifacts, POMs, metadata, and checksums.
10. **Test releases and snapshots** in a controlled way; verify timestamped metadata and `updatePolicy` do not leave CI on stale artifacts.
11. **Run a real Java/Maven test**: compile, test, package, and run the app with the proper runtime classpath.
12. **Test failure modes**: wrong token, 404 repo, upstream proxy down, HTTP blocked, expired certificate; assign team ownership.
13. **Monitor operations**: cache hit rate, error rate, disk usage, latency, cert validity, availability, and retention.
14. **Document for developers**: supplied settings file, mirror ID, target URL (no secrets), debugging steps, and upstream request process.
15. **Audit periodically** proxies/hosted/groups and permissions; prevent stale repos, HTTP endpoints, or overly broad tokens from lingering indefinitely.

### Verification exercises

**Exercise 1 — three cache layers.** Draw the local Maven repository, the manager's proxy cache, and Maven Central; show how, when machine A has downloaded an artifact yet machine B has not, the server cache helps.

**Exercise 2 — `mirrorOf`.** Given repo IDs `central`, `partner`, `corp-direct` with external URLs, predict the behavior of `mirrorOf=central`, `external:*`, and `external:*,!corp-direct`. Explain why `corp-direct` must be an ID, not a hostname.

**Exercise 3 — credentials.** Mirror has ID `corp-maven` and original repo ID `central`. Choose the right `servers/server/id` for downloads, then choose the separate ID for release deploys `corp-releases`.

**Exercise 4 — diagnostics.** In an authorized test environment, configure a group missing a needed proxy. Observe the 404 and explain why changing `mirrorOf=*` cannot conjure the artifact into the group.

**Exercise 5 — CI.** On a runner with an empty local repo, run the Java 17 project in section 12 with real settings and inspect mirror logs; then re-run to compare caching behavior without assuming every subsequent download is guaranteed to be a cache hit.

### Summary

**Maven mirrors decide "which URL to send the request to", the repository manager decides "which repositories/sources serve the artifact", and the local repository decides "which data the build machine already has".** Proxy caches share downloaded artifacts across developers and CI; hosted repositories store organizational binaries; group repositories combine sources behind one entry point. A solid setup also requires HTTPS, credentials/permissions, release/snapshot policies, metadata governance, monitoring, and layered debugging.

### Official documentation

- [Apache Maven — Best Practice: Using a Repository Manager](https://maven.apache.org/repository-management.html)
- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Setting up Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html)
- [Apache Maven — Maven Metadata](https://maven.apache.org/repositories/metadata.html)
- [Apache Maven — Security and Deployment Settings](https://maven.apache.org/guides/mini/guide-deployment-security-settings.html)
- [Apache Maven — Maven 3.8.1 Release Notes: HTTP Blocker](https://maven.apache.org/docs/3.8.1/release-notes.html)
- [Maven Dependency Plugin — dependency:resolve](https://maven.apache.org/plugins/maven-dependency-plugin/resolve-mojo.html)
