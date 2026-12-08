# Troubleshooting “Could not resolve dependencies” or Unresolved Maven Plugins

## 1. Identify the Exact Error Before Fixing

When Maven reports **`Could not resolve dependencies`**, **`Could not resolve plugin`**, **`PluginResolutionException`**, **`Plugin ... or one of its dependencies could not be resolved`**, or **`No plugin found for prefix`**, the Java application may not have compiled a single line yet. Maven needs to locate the right POM/JAR/metadata of a library or plugin, and one or more artifacts failed to resolve.

First two questions:

1. **Which artifact failed to resolve?** Record the exact `groupId:artifactId:version:type:classifier` if present, and check whether it is a project dependency, parent/BOM, Maven plugin, or plugin dependency.
2. **From which repository, and with what root error?** Distinguish `404 / artifact not found`, `401/403`, `407`, `PKIX`, DNS/proxy/timeout, offline mode, negative cache, or wrong repository URL.

What NOT to do immediately: delete all of `~/.m2/repository`, change versions randomly, add strange repositories, or disable TLS validation. Those measures destroy reproducibility, introduce new errors, or mask the root cause.

This guide belongs to Maven **Troubleshooting** and helps you:

- Understand Maven Resolver, dependency graph, plugin class realm, and parent/BOM resolution.
- Pinpoint differences between `repositories`, `pluginRepositories`, `distributionManagement`, and mirrors.
- Distinguish an unresolvable plugin from a downloaded plugin whose goal fails to execute.
- Purposefully use `-e`, `-X`, `-U`, `-o`, `-s`, `-ntp`, `dependency:tree`, `dependency:resolve`, and `dependency:resolve-plugins`.
- Handle private repositories, credentials, network proxies, DNS, TLS truststores, caching, and CI/offline runs.
- Run a complete **Java 17 + JUnit 5** project with a dependency from Maven Central, then practice clearly labeled intentional faults.
- Build a diagnostic checklist and safe remediation rules applicable across a team.

Versions in examples are **pinned for reproducibility**: Java 17, Commons Lang 3.14.0, JUnit Jupiter 5.11.4, and specific Maven plugins. This is not a claim that they are the latest versions.

## 2. What Types of Artifacts Must Maven Resolve?

Maven does not download only the JARs for code you write. In a single `mvn clean verify` command, it may require several artifact kinds:

| Category | Example | Where used |
| --- | --- | --- |
| Parent POM | `org.example:build-parent:1.0.0:pom` | Building the effective project model |
| Imported BOM | `org.example:platform-bom:1.0.0:pom` | Managing versions via dependencyManagement |
| Project dependency | `org.apache.commons:commons-lang3:3.14.0:jar` | Compile/runtime classpath |
| Test dependency | `org.junit.jupiter:junit-jupiter:5.11.4:jar` | Test compilation/execution |
| Maven plugin | `org.apache.maven.plugins:maven-compiler-plugin:3.13.0:maven-plugin` | Executing compiler goal |
| Plugin dependency | JARs required inside the plugin realm | Plugin execution classpath |
| Plugin prefix metadata | Prefix mappings `dependency`, `compiler`… | When invoking short goals like `dependency:tree` |
| Extensions/transport | Build extensions or custom providers | Initializing or handling repository transport |
| Classifier-specific artifact | `sources`, `tests`, native classifier | When explicitly requested by POM/goal |

Even a project **declaring zero external dependencies** still needs Maven plugins to copy resources, compile, test, and build a JAR per the lifecycle. Thus, failing to download the Compiler Plugin is **different** from failing to download Commons Lang.

## 3. Resolution Flow Map

~~~text
./mvnw -B -ntp clean verify
           |
           v
Wrapper locates Maven distribution (may download on first run)
           |
           v
Maven starts, reads settings.xml and POM
           |
           v
Resolve parent POM, import BOMs, active profiles
           |
           v
Build effective model and reactor
           |
           v
Locate Maven plugins + plugin dependencies
           |
           v
Resolve project dependency graph per scope/goal
           |
           v
Execute resources / compiler / surefire / jar ...
           |
           v
BUILD SUCCESS or a specific error
~~~

This diagram is a conceptual guide; Maven does not always complete every layer in strict linear sequence. Some resolutions happen early during model building, some immediately before a plugin goal, and individual plugins can request extra artifacts at runtime.

**When the error occurs** indicates which diagnostic track to prioritize. If Maven has not downloaded the parent POM yet, you cannot fix it by editing Java source; the compiler has not run yet.

## 4. Read the First Root-Cause Line, Not Just BUILD FAILURE

A condensed project dependency failure log:

~~~text
[ERROR] Failed to execute goal on project resolution-lab:
Could not resolve dependencies for project
dev.learning.resolve:resolution-lab:jar:1.0.0:
Could not find artifact ...
~~~

A condensed plugin resolution failure log:

~~~text
[ERROR] Plugin org.apache.maven.plugins:maven-compiler-plugin:...
or one of its dependencies could not be resolved
~~~

Both snippets are **illustrative log templates**, not actual run outputs. The Maven version, repository, and artifact reported in your real log are the data to capture.

When triaging an incident, record at minimum:

- Full CLI command.
- Maven and JDK versions.
- Project/module/revision.
- First meaningful error message, along with `Caused by` if present.
- Exact failed GAV/type/classifier and repository ID/URL.
- HTTP status/TLS/DNS/timeout if logged.
- Offline mode, active profile, settings file, and Maven local repository path.
- Whether it occurred on a personal workstation or a CI runner.

Never post full logs containing tokens, sensitive internal URLs, usernames, or secrets publicly.

## 5. First Diagnostic Commands

From the Maven project root:

~~~bash
mvn -version
java -version
mvn -B -ntp -e clean verify
~~~

- `mvn -version` shows which Maven/Java is running.
- `-B` is batch mode, suitable for repeatable CI logs.
- `-ntp` only hides transfer progress; it **does not disable downloads**.
- `-e` prints stack traces to locate the root exception.

If the error remains hard to classify, run **a single isolated diagnostic pass**:

~~~bash
mvn -B -ntp -X clean verify
~~~

`-X` displays debug information about repositories, resolutions, plugin execution, and model details, but **can contain internal paths, URLs, or sensitive details**. Do not use `-X` for performance benchmarking, and never paste raw logs into public venues.

If the project uses Maven Wrapper, replace `mvn` with `./mvnw` on Unix-like systems or `.\mvnw.cmd` on Windows to ensure the pinned Maven version is checked.

## 6. Structure of a Maven Repository

Artifact coordinate:

~~~text
org.apache.commons:commons-lang3:3.14.0
~~~

maps to the repository layout path:

~~~text
org/apache/commons/commons-lang3/3.14.0/
├── commons-lang3-3.14.0.pom
└── commons-lang3-3.14.0.jar
~~~

Maven reads the POM to understand metadata/transitive dependencies, then downloads artifact files as needed. Several metadata/checksum files may also appear.

The default Maven Central repository typically has root:

~~~text
https://repo.maven.apache.org/maven2/
~~~

A Maven URL in logs is typically formed by combining the repository base URL and the GAV path. Verify **the artifact exists in that exact repository** rather than guessing solely from the library name.

### Not every artifact is on Maven Central

Private artifacts, internal SNAPSHOTs, releases in separate repositories, or vendor SDKs may **never** be published to Central. If a POM requests a private artifact while the effective repository is only Central, `Could not find artifact` is the expected result of misconfiguration, not a Maven bug.

## 7. Distinguish “Not Found” from “Transfer Failed”

| Symptom | Meaning to check | What not to conclude hastily |
| --- | --- | --- |
| `Could not find artifact` / HTTP 404 | Artifact/metadata missing at queried repo, or endpoint masks permissions | Not certain the artifact doesn't exist anywhere |
| HTTP 401 | Missing, wrong, or expired credentials | Not a Java compiler bug |
| HTTP 403 | Authenticated but denied, repo policy, or endpoint restrictions | Not certain the URL is wrong |
| HTTP 407 | Proxy requires authentication | Not Maven Central missing the artifact |
| HTTP 500/502/503/504 | Repository manager/proxy/upstream server unstable | Do not rush to change GAV |
| Connect timeout | DNS, route, proxy, firewall, service reachability | Not necessarily a broken dependency version |
| Read timeout | Connection established but response slow/interrupted | Do not raise timeout infinitely before measuring |
| `PKIX path building failed` | Java TLS trust chain unverified | Do not disable TLS validation |
| `Unsupported protocol / blocked HTTP` | URL or transport policy disallows HTTP | Do not enable unsafe HTTP to bypass policy |
| `cached in local repository` | Resolver cached prior failure per update policy | Does not necessarily require wiping all cache |

Repository managers can return different statuses for the same underlying reason; for example, a private artifact may be masked with 404 instead of 403. Read server/repository policies and verify actual permissions.

## 8. Project Dependency Resolution Errors

Example POM:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
~~~

If Maven fails to resolve this dependency, check:

1. Are `groupId`/`artifactId`/`version` spelled correctly?
2. Is packaging/classifier requested incorrectly? E.g., requesting a `tests` JAR when upstream does not publish one?
3. Did a `dependencyManagement`/BOM version override take effect?
4. Through which transitive path was the dependency pulled in?
5. Does the actual repository/mirror contain that artifact?
6. Does the workstation/CI have read permission on the repository?
7. Does the local cache have a corrupt artifact or negative cache entry?
8. Is `-o` enabled while the artifact is not yet cached?
9. Does the repository have matching snapshots/releases policies?
10. Does CI use different settings/active profiles than your laptop?

**Do not change dependency versions en masse** before knowing which URL Maven is querying and what the underlying error is.

## 9. Plugin Resolution Errors Are a Separate Category

POM plugin:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
</plugin>
~~~

When Maven needs to compile, it must resolve the plugin JAR and the plugin's dependencies. If the error says:

~~~text
Plugin ... maven-compiler-plugin ... or one of its dependencies
could not be resolved
~~~

do not edit Commons Lang or `App.java` first; check:

- Are the plugin coordinates/version right?
- Do plugin repos or mirrors serve it?
- Are plugin dependencies blocked by repository policy?
- Do credentials/proxy/TLS apply to plugin repositories?
- Does the Maven local repository have corrupt files/plugin metadata?
- Does the plugin require a different Maven/JDK version **after resolving successfully**?

A plugin may download fine yet **fail to execute its goal** due to compiler/source/JDK configuration. In that case, the message looks like `Failed to execute goal ...:compile` with `Compilation failure`—not “plugin could not be downloaded”.

## 10. Plugin Prefix Resolution: A Distinct Error

Short command:

~~~bash
mvn dependency:tree
~~~

uses the prefix `dependency`. Maven must map that prefix to the corresponding plugin via plugin prefix resolution (plugins declared in POM, plugin groups, and repository metadata).

When the log reports:

~~~text
No plugin found for prefix 'dependency'
~~~

the Maven Dependency Plugin artifact does not necessarily fail to exist. Prefix metadata, repository settings, `pluginGroups`, or offline cache may be at fault.

To eliminate ambiguity around prefix/version, try the **fully-qualified goal** with an approved version:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

This bypasses automatic prefix/version selection; it **does not bypass** downloading the plugin and its dependencies if the cache is empty.

If the fully-qualified command works while the short prefix fails, focus on prefix resolution/effective plugin settings. If both fail on transfer, focus on artifact repository/network/auth.

## 11. repositories, pluginRepositories, and distributionManagement

One of the most common mistakes is confusing these three POM sections:

| POM section | Meaning |
| --- | --- |
| `<repositories>` | Remote repositories for downloading/resolving **project dependencies** |
| `<pluginRepositories>` | Remote repositories for downloading/resolving **Maven plugins** and plugin dependencies |
| `<distributionManagement>` | Target for **publishing** project artifacts during Maven deploy |

Example of a private plugin repository (illustrative URL, not a runnable endpoint):

~~~xml
<pluginRepositories>
    <pluginRepository>
        <id>company-plugin-repo</id>
        <url>https://repo.example.org/repository/maven-plugins/</url>
        <releases>
            <enabled>true</enabled>
        </releases>
    </pluginRepository>
</pluginRepositories>
~~~

If you add a repository only under `<repositories>` while a custom plugin lives **only** in a private plugin repository, Maven may not find the plugin. You need `<pluginRepositories>` or a trusted mirror/repository manager proxying the right artifact source.

**Note:** parent POMs, imported BOMs, and dependency POMs can influence effective repository configuration per Maven rules; inspect the effective configuration rather than reading only the local `pom.xml`.

## 12. Settings and Mirrors Can Rewrite All Actual Repositories

A project declares only Maven Central, yet CI has:

~~~xml
<mirrors>
    <mirror>
        <id>corporate-mirror</id>
        <mirrorOf>*</mirrorOf>
        <url>https://repo.example.org/repository/maven-public/</url>
    </mirror>
</mirrors>
~~~

This is an **illustrative fragment in Maven settings**, not a real URL. With `mirrorOf=*`, Maven routes repository requests to the selected mirror per matching rules.

Consequences:

- When the mirror is healthy and proxies all required repositories, downloads can be faster and more stable.
- If the mirror lacks private artifacts or experiences downtime, both project dependencies **and plugins** are affected.
- Adding Central to the POM alone **may not help** if settings still mirror all requests to the failing repository.
- A mirror does not automatically aggregate “all matching repos”; Maven picks one matching mirror, so an organization needs a group/proxy repository manager to combine sources.
- `mirrorOf=external:*` does not redirect localhost/file repositories the way `*` does; this distinction matters for integration tests.

Do not modify global/user settings on a shared machine without confirming ownership. In a lab, inspect only permitted effective settings files and create separate settings if authorized.

## 13. Repository IDs and Authentication Binding

If a mirror is the actual repository Maven uses, credentials are typically matched by **effective repository ID**. Illustrative example in user settings:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <mirrors>
        <mirror>
            <id>corporate-mirror</id>
            <mirrorOf>*</mirrorOf>
            <url>https://repo.example.org/repository/maven-public/</url>
        </mirror>
    </mirrors>

    <servers>
        <server>
            <id>corporate-mirror</id>
            <username>ci-reader</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

**Do not copy this example as a complete production configuration.** The URL is fictitious, environment variables must be supplied by a CI secret manager, and real configuration must follow your organization's repository policy.

Checkpoints:

- `<server><id>` must match the ID of the actual repository/mirror requiring authentication.
- If the POM uses `private-repo` but it is mirrored to `corporate-mirror`, the credential mapping must be checked against the actual endpoint/ID.
- Tokens may be expired, lack read scope, or have publish-only permissions without download permissions.
- CI and personal workstations may read different settings files.
- Never store plaintext tokens in POMs, public logs, or repositories.

Do not blindly change `<id>` “just to make it work”: avoid sending private repo credentials to an untrusted host. Always verify the URL, certificate, and connection policy first.

## 14. Proxy Configuration in Maven Settings

In corporate environments, the network may require an HTTP/HTTPS proxy:

~~~xml
<proxies>
    <proxy>
        <id>corp-outbound</id>
        <active>true</active>
        <protocol>https</protocol>
        <host>proxy.example.org</host>
        <port>8443</port>
        <nonProxyHosts>localhost|127.0.0.1|*.example.org</nonProxyHosts>
    </proxy>
</proxies>
~~~

This is an **illustrative fragment**; host/port are non-existent. Verify which protocols the proxy supports and whether authentication is required.

If the error is:

~~~text
UnknownHostException
Connection timed out
Proxy Authentication Required (407)
~~~

check DNS, proxy, VPN, firewall, allowlists, and the specific host. If OS `curl` succeeds while Maven fails, Java/Maven may use a different proxy/truststore. `curl` **does not prove** Java's TLS/HTTP client will produce the same result.

### Do not disable proxy/TLS checks to “try your luck”

Do not use insecure SSL flags, bypass certificate validation, or add arbitrary public mirrors as a production workaround. If corporate TLS inspection is genuinely required, the Java truststore must trust the right CA per your organization's security policy.

## 15. SSL/TLS Error: PKIX Path Building Failed

Common error example:

~~~text
PKIX path building failed:
sun.security.provider.certpath.SunCertPathBuilderException:
unable to find valid certification path to requested target
~~~

This usually means the JVM cannot build a valid trust chain to the certificate presented by the server/proxy.

Workflow:

1. Identify the URL/hostname in the Maven log.
2. Check system clock, certificate expiry, and hostname.
3. Identify which JDK is running Maven via `mvn -version` and `java -version`.
4. Check whether a corporate TLS interception proxy is present.
5. Verify the certificate chain served by the endpoint with repository/network operators.
6. If policy permits, import the **verified trusted CA** into a truststore specified for the JDK/Maven process.
7. Rerun using the exact same JDK/settings.
8. Do not use `-Dmaven.wagon.http.ssl.insecure=true` or disable validation to mask the issue.

**Maven can use a different JDK than `java` in your terminal** if `JAVA_HOME`/wrapper/IDE configuration differs. Hence, `curl` or a browser reaching the repository does not prove Maven's JVM trusts that certificate.

## 16. 401, 403, and 407: Focus on Permissions

| Status | Check |
| --- | --- |
| 401 Unauthorized | Token/username/password missing, wrong, or expired; server ID mismatch |
| 403 Forbidden | Token exists but lacks read permission, repo policy/role/block; sometimes IP/network restriction |
| 407 Proxy Authentication Required | Credentials for the proxy, not the artifact repository |
| 404 Not Found | GAV/repository path does not exist; private repos may mask permissions or proxy may misroute |

**Key point:** a `401` downloading a dependency is not the same as a `401` publishing an artifact during `mvn deploy`. Downloads use `repositories/pluginRepositories`; publishing uses `distributionManagement` and separate write permissions. Always inspect the failing URL and goal.

Do not paste a full `settings.xml` containing tokens into issues or chat. When debugging, provide only authorized repository IDs/hostnames and redacted errors.

## 17. 404: Verify Exact GAV, Classifier, and Repository

Common mistake example:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang33</artifactId>
    <version>3.14.0</version>
</dependency>
~~~

This is an **intentionally wrong POM fragment**, not part of the runnable lab. The right artifact name is `commons-lang3`; Maven gets 404 because `commons-lang33` is not published coordinates on Maven Central.

Common pitfalls:

- `groupId` and `artifactId` do not always match Java package names.
- Artifacts sometimes change `groupId` across major versions.
- POM version has faulty property interpolation or is undeclared.
- Classifiers like `tests`, `sources`, or OS/architecture-specific classifiers were not published.
- Packaging/type `pom` vs. `jar` mismatch.
- SNAPSHOT resides in a snapshot repository, not a releases-only repository.
- Private artifact is not in Central.
- Parent/BOM version does not exist at the declared coordinates.

Each failure requires fixing the **exact coordinates or repository**, not wiping cache or disabling TLS at random.

## 18. Version Ranges, SNAPSHOTs, and Metadata

Maven can use an explicit version:

~~~xml
<version>3.14.0</version>
~~~

or a version range:

~~~xml
<version>[3.0,4.0)</version>
~~~

Ranges depend on version metadata in the repository. A SNAPSHOT can be published multiple times under the same logical version, using metadata to select timestamped artifacts.

When metadata is stale/missing:

- Maven may resolve a different version than expected or find no matching version.
- Repository manager may not have proxied new metadata yet.
- Local cache holds stale metadata/failed resolution records.
- SNAPSHOT policy may be disabled or update-throttled.
- Artifact was deleted/GC'd from the repository while the POM still points to it.

**Do not use ranges/SNAPSHOTs as a “version lock”** for release reproducibility. Pin release versions and enforce repository immutability; for snapshots, understand retention/update policies.

## 19. Negative Cache and the `.lastUpdated` Suffix

Maven Resolver caches artifact-not-found or transfer-failure results according to update policy. You may see:

~~~text
This failure was cached in the local repository
and resolution is not reattempted until the update interval
has elapsed or updates are forced
~~~

This is an actual Maven Resolver message pattern; exact wording varies by version and artifact.

Related files in the local repository may include:

~~~text
commons-lang3-3.14.0.jar.lastUpdated
commons-lang3-3.14.0.pom.lastUpdated
_remote.repositories
maven-metadata-<repository-id>.xml
~~~

These filenames illustrate metadata types; not every download produces the exact same set. `_remote.repositories` tracks provenance of cached artifacts; it should not be deleted casually.

**Priority:** fix the underlying cause (right GAV, repo URL, credentials, TLS, network) first. Only then consider `-U` or inspecting cache for that exact artifact. If credentials are still wrong, retrying just triggers another 401/403.

## 20. What Does `-U` Do and What Can It Not Do?

Command:

~~~bash
mvn -B -ntp -U clean verify
~~~

Per Maven CLI, `-U` forces checking missing releases and updated snapshots on remote repositories. It helps when:

- An artifact was just published after an earlier not-found.
- The repository/metadata was fixed and local negative cache is blocking a fresh attempt.
- SNAPSHOT update policy requires intentionally checking for a newer remote snapshot.

However, `-U` **does not**:

- Create an artifact missing from remote.
- Fix a wrong GAV or classifier.
- Grant missing credentials.
- Cure PKIX certificate errors.
- Fix firewalls/DNS/timeouts.
- Bypass repository manager policies.
- Guarantee the running Maven will find an artifact if mirrors are misconfigured.

Do not permanently add `-U` to every CI build just because of one download failure; it increases remote metadata checks and can introduce drift in SNAPSHOT builds.

## 21. `-o`: Maven Offline Mode Is a Different Test

Command:

~~~bash
mvn -B -ntp -o clean verify
~~~

`-o` instructs Maven not to contact remote repositories for missing artifacts.

Results aid diagnosis:

- **Offline PASS:** Maven artifacts required for that workflow are already in the local repo; plugin/test code might still make its own network calls outside Maven Resolver.
- **Offline FAIL:** a required artifact/plugin/metadata is missing from cache or repository provenance/policy mismatches.
- **Online FAIL but Offline PASS:** may indicate remote update/metadata/network issues or different profiles, though you must compare exact commands.
- **Offline FAIL at the Clean Plugin:** Maven needs a plugin not yet cached; do not conclude the application source is broken.

Do not use `-o` as a “download fix” when the local repository lacks required artifacts. For CI, manage trusted caches and repository proxies rather than relying on accidental laptop caches.

## 22. Safely Test Cache Using an Isolated Local Repository

To separate current cache issues from remote errors, use an isolated test repository **without deleting the user's repo**.

Linux/macOS:

~~~bash
mkdir -p /tmp/maven-resolve-lab-repo
mvn -B -ntp -Dmaven.repo.local=/tmp/maven-resolve-lab-repo clean verify
~~~

Windows PowerShell:

~~~powershell
$repo = Join-Path $env:TEMP "maven-resolve-lab-repo"
New-Item -ItemType Directory -Force -Path $repo | Out-Null
mvn -B -ntp "-Dmaven.repo.local=$repo" clean verify
~~~

If the fresh repo run succeeds while the old repo run fails, you have evidence to inspect stale/corrupt local cache or repository provenance/update policy. **However**, both runs must share the same settings/profiles/network/Maven/JDK; the isolated cache triggers fresh downloads and may be slower or fail on network issues.

If both fail with the same 403/PKIX/404, fix the remote/configuration first; stop deleting local files.

## 23. Should You Delete a Failing Artifact's Cache?

Cleaning **only the exact artifact version folder** may be warranted after confirming cache corruption, but “delete all of `~/.m2`” should not be step one.

Controlled workflow:

1. Identify the exact GAV and local Maven repository path in use.
2. Back up/record the error and relevant metadata if investigation is needed.
3. Confirm the remote artifact/repository/trust are healthy.
4. Prefer trying an isolated local repo or `-U` first.
5. Only when justified, use targeted purge or delete **only the exact artifact/version directory** inside a local repo you control.
6. Rerun once, comparing resolved artifact digests and logs.
7. Never delete caches shared with other CI workers without authorization.

Maven Dependency Plugin has the `purge-local-repository` goal, though this goal **also requires downloading the plugin** if uncached; read the docs for your version and constrain include scope before applying. This guide omits blind recursive delete commands to prevent accidental damage.

**The root cause still rules:** deleting cache cannot fix wrong artifact coordinates or a 403 repository error.

## 24. Inspect Effective Repository Config from Settings/POM

A developer says “the POM only declares Maven Central,” yet the machine may use a mirror in user/global settings or active profiles.

Inspect effective configuration using a pinned Help Plugin version:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.1:effective-settings
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.1:effective-pom
~~~

These goals can **also fail if Maven cannot download the Help Plugin or parent POM**. That is a limitation of plugin-based diagnostics when resolution itself is broken.

Check:

- `~/.m2/settings.xml` and Maven installation global settings, if accessible.
- `-s path/to/settings.xml` CLI option.
- `<mirrors>`, `<servers>`, `<proxies>`, and active settings profiles.
- `<repositories>`/`<pluginRepositories>` in effective POM.
- Inherited parent POM/repositories.
- Maven Wrapper distribution config if the failure occurs **before** Maven starts.

**Security:** Effective Settings/POM and debug logs may expose internal paths, hostnames, or metadata; never paste them verbatim into public issues.

## 25. `-s` to Use Controlled Separate Settings

You can create a test settings file **in an authorized directory**, then run:

~~~bash
mvn -B -ntp -s path/to/approved-settings.xml clean verify
~~~

This is illustrative syntax: replace `path/to/approved-settings.xml` with an actual file you manage.

This isolates whether current settings/mirrors cause the failure. However:

- New settings may make private dependencies inaccessible.
- Handle credentials carefully; never copy secrets into public repos.
- Keep Maven/JDK/POM and command identical to compare results.
- If CI mandates a corporate mirror, do not bypass it to publish/release production artifacts.

The issue must be resolved in an organization-approved configuration, not just a laptop workaround.

## 26. Parent POM Error: Not an Ordinary Dependency JAR

A log like:

~~~text
Non-resolvable parent POM for dev.example:my-app:1.0.0
~~~

means Maven has not built the complete project model yet. Check `<parent>`:

~~~xml
<parent>
    <groupId>dev.example</groupId>
    <artifactId>company-build-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
~~~

This snippet is **illustrative only**; `dev.example` is not a real repository artifact.

Key checkpoints:

- Does `relativePath` point to a parent POM matching that exact GAV/version?
- Is the parent present in the source tree/reactor?
- If the parent lives in a remote repository, do Maven settings point to the right repo?
- If using `<relativePath/>`, Maven skips the default local relative parent lookup; verify the configuration intent.
- Does the CI checkout include all parent files/modules?
- Did the parent GAV change without updating the child POM?

Do not add `-DskipTests` to treat a parent error; tests have not run yet.

## 27. Imported BOM Error: Check Scope Import POM

A project using a BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>company-bom</artifactId>
            <version>2.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

These are synthetic coordinates, **not part of the runnable lab**.

If Maven reports `Non-resolvable import POM`:

- Check BOM GAV/version.
- Confirm the repository contains `company-bom-2.0.0.pom`.
- Check whether the BOM resides in a release or snapshot repo.
- Check private repo/mirror/credentials.
- Check whether parent/dependencyManagement properties resolve properly.

**Do not use `mvn dependency:tree` as step one if Maven cannot build the effective POM yet.** Fix parent/BOM model resolution first.

## 28. Multi-module Maven and Uninstalled Dependencies

A multi-module repository:

~~~text
platform/
├── pom.xml             packaging pom
├── common/pom.xml      library module
└── service/pom.xml     application module depending on common
~~~

If run separately from the `service` directory when `common` is not yet in the local/remote Maven repository, you may hit:

~~~text
Could not find artifact dev.example:common:jar:1.0.0
~~~

Maven can build dependent modules together in the same reactor when invoked from the aggregator root:

~~~bash
mvn -B -ntp -pl :service -am clean verify
~~~

- `-pl :service` selects the service module.
- `-am` adds reactor projects that service depends on to build together, provided they are modules in the reactor.
- `clean verify` builds in proper reactor order.

If the module is outside the reactor or service's coordinates differ from common, `-am` cannot magically find a missing module. Verify exact GAV/version and aggregator modules.

**Do not run `mvn install` everywhere as a permanent workaround** when CI needs a unified reactor build: local install can cause consumers to pick up stale binaries instead of same-commit source.

## 29. Plugin Prefix Group and pluginRepositories

A custom plugin:

~~~text
dev.example.tools:quality-maven-plugin:1.0.0
~~~

invoked via:

~~~bash
mvn quality:check
~~~

may require proper plugin group/prefix metadata; `pluginGroups` in Maven settings enables prefix lookup for plugin groups outside the two default groups.

If the plugin is already declared in `build/plugins` with version/execution, Maven can identify the goal more clearly. However, invoking a short prefix with missing metadata can produce:

~~~text
No plugin found for prefix 'quality'
~~~

During diagnosis, try the **verified upstream** fully-qualified plugin goal:

~~~text
mvn dev.example.tools:quality-maven-plugin:1.0.0:check
~~~

This is an **illustrative syntax string**, not a runnable command: `dev.example.tools` and goal `check` are synthetic. It separates prefix lookup from an unresolvable plugin artifact/realm.

Do not add unknown plugin groups to settings “to test”, especially if it risks downloading code/plugins from untrusted repositories.

## 30. Plugin Dependencies Can Fail Even If the Plugin JAR Is Cached

The plugin artifact itself may already be present:

~~~text
maven-compiler-plugin-3.13.0.jar
~~~

yet one of the plugin's dependency artifacts failed to download. Maven still reports:

~~~text
Plugin ... or one of its dependencies could not be resolved
~~~

The cause can lie in **a dependency of the plugin**, not the main plugin version. In debug logs, find the final artifact coordinate that failed to download and its corresponding repository.

Cases:

- Plugin POM resolved, but a transitive plugin dependency returned 404.
- Private plugin depends on an unpublished internal library.
- Plugin dependency requires a version blocked by the repository manager.
- Mirror applied incorrectly to pluginDependencies.
- Local cache holds a corrupt artifact file or inconsistent metadata.

Do not remove an unrelated project dependency just to “fix the plugin”. You may need an approved plugin version, a fixed plugin POM/repository, or the right artifact placed in a managed repository.

## 31. Dedicated Command to Resolve Project Dependencies

In a project with a valid effective POM and the Dependency Plugin available:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:resolve
~~~

This goal attempts to resolve project dependencies and prints resolved versions. If it FAILS on the exact GAV, that gives a clearer signal of dependency resolution failure.

To inspect the graph:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

**Note:** both commands must also resolve the Maven Dependency Plugin and its dependencies first. If Maven is hitting a global plugin-repository issue, they can fail **before** inspecting project dependencies. Do not interpret a failed `dependency:resolve` as conclusive proof of a wrong project GAV without reading which artifact failed.

## 32. Dedicated Command to Resolve Plugin Artifacts

Use goal:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:resolve-plugins
~~~

This goal tries to resolve project plugins/report plugins and their dependencies, exposing failures on the plugin side. A closely related goal is:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:go-offline
~~~

`go-offline` tries to resolve project dependencies, plugins, report plugins, and their dependencies to prepare for offline builds.

**Limits of both:** neither guarantees every artifact dynamically fetched by a custom goal/plugin is pre-fetched; and the Dependency Plugin itself must be downloadable. If Maven cannot build the parent/BOM, these goals will not bypass model errors either.

## 33. Verify the Exact Artifact URL When Permitted

Example public POM of Commons Lang 3.14.0:

~~~text
https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom
~~~

And public POM of Maven Compiler Plugin 3.13.0:

~~~text
https://repo.maven.apache.org/maven2/org/apache/maven/plugins/maven-compiler-plugin/3.13.0/maven-compiler-plugin-3.13.0.pom
~~~

If network policy permits, you can check reachability to the exact public endpoint:

~~~bash
curl --fail --head --location "https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom"
~~~

**Limits of HTTP HEAD:** proxies/servers may handle HEAD differently from GET. An HTTP 200 for a public URL only proves that endpoint responds; it **does not prove Maven is using that endpoint** (it may be mirrored to a private repo), nor that the JVM TLS truststore matches system `curl`.

Never send credentials from Maven settings to public endpoints. For private URLs, use network tools and policies authorized by your organization.

## 34. Windows: Check Network and Maven Without Deleting Cache

Windows PowerShell:

~~~powershell
mvn -version
java -version

Test-NetConnection repo.maven.apache.org -Port 443

mvn -B -ntp -e clean verify
~~~

- `Test-NetConnection` tests DNS/TCP to host/port; it does not verify HTTP auth or Java TLS trust.
- `-e` reveals root causes.
- If the project uses Wrapper, replace `mvn` with `.\mvnw.cmd`.

With a separate repo:

~~~powershell
$repo = Join-Path $env:TEMP "maven-resolution-check"
New-Item -ItemType Directory -Force -Path $repo | Out-Null

mvn -B -ntp "-Dmaven.repo.local=$repo" clean verify
~~~

Use a dedicated test repo solely for investigation; never delete the user's shared local repository.

## 35. Linux/macOS: Check Domain, TCP, and Maven Logs

Unix-like shell:

~~~bash
mvn -version
java -version
curl --fail --head --location "https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom"
mvn -B -ntp -e clean verify
~~~

To use an isolated repo:

~~~bash
mkdir -p /tmp/maven-resolution-check
mvn -B -ntp -Dmaven.repo.local=/tmp/maven-resolution-check clean verify
~~~

**Read terminal output accurately**: if `curl` reaches Central yet Maven still fails on `corporate-mirror`, inspect the effective mirror and credentials. Do not change JDK/Compiler Plugin when the root failure is mirror read permission.

## 36. Java 17 Lab: Runnable Project When Resolution Works

Create layout:

~~~text
resolution-lab/
├── pom.xml
└── src/
    ├── main/java/dev/learning/resolve/App.java
    └── test/java/dev/learning/resolve/AppTest.java
~~~

The lab uses dependencies that **genuinely exist** on Maven Central and pinned plugin versions. The goal is to establish a valid baseline before walking through intentional fault scenarios.

### 36.1. Complete `pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.learning.resolve</groupId>
    <artifactId>resolution-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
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
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>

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

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.8.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Explanation:**

- `<maven.compiler.release>17</maven.compiler.release>` targets Java 17 classfiles/API, requiring a supporting JDK.
- `commons-lang3` defaults to `compile`; Maven must resolve its POM/JAR and place it on compile/runtime classpaths.
- `junit-jupiter` is in `test` scope; Surefire uses it to run unit tests.
- Clean/Resources/Compiler/Surefire/JAR/Dependency Plugin versions are explicitly pinned.
- No private repository, SNAPSHOT, dynamic ranges, or credentials are in the baseline lab.
- No Maven Wrapper scripts are included by default; invoke an installed Maven or add Wrapper separately.
- No Java application server is needed; the lab focuses on dependency resolution and build.
- `outputTimestamp` keeps archive timestamps reproducible where plugins support it; it does not fix network errors.

### 36.2. `App.java`

File `src/main/java/dev/learning/resolve/App.java`:

~~~java
package dev.learning.resolve;

import org.apache.commons.lang3.StringUtils;

public final class App {

    private App() {
    }

    public static String message() {
        return "Resolved: " + StringUtils.capitalize("maven") + " + Java 17";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

`StringUtils.capitalize("maven")` returns `Maven`. Hence **the exact line printed by the program is**:

~~~text
Resolved: Maven + Java 17
~~~

### 36.3. `AppTest.java`

File `src/test/java/dev/learning/resolve/AppTest.java`:

~~~java
package dev.learning.resolve;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class AppTest {

    @Test
    void returnsExpectedMessage() {
        assertEquals("Resolved: Maven + Java 17", App.message());
    }
}
~~~

The test verifies the project's code and classpath. It **does not prove the remote repository will always remain available** in the future; it only shows the current run had the required artifacts.

## 37. Build Baseline and Run Application

From the `resolution-lab` directory:

~~~bash
mvn -version
java -version
mvn -B -ntp clean verify
~~~

When Maven/JDK 17+, repository, and source code work:

- Maven resolves plugins and project dependencies as needed.
- Compiler Plugin compiles `App.java`.
- Surefire runs the JUnit test.
- JAR Plugin creates `target/resolution-lab-1.0.0.jar`.
- The log shows `BUILD SUCCESS`.

To run main via the Java launcher with the dependency JAR in the default local Maven repo:

Linux/macOS:

~~~bash
java -cp "target/classes:$HOME/.m2/repository/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar" dev.learning.resolve.App
~~~

Windows PowerShell:

~~~powershell
java -cp "target\classes;$HOME\.m2\repository\org\apache\commons\commons-lang3\3.14.0\commons-lang3-3.14.0.jar" dev.learning.resolve.App
~~~

Stdout:

~~~text
Resolved: Maven + Java 17
~~~

These commands **assume the default Maven local repository** and that the Commons Lang JAR has already been downloaded there. If using `-Dmaven.repo.local` or Maven settings overrides, adjust the JAR path accordingly. `target/classes` holds application classes but does not bundle Commons Lang.

Do not run:

~~~bash
java -jar target/resolution-lab-1.0.0.jar
~~~

as the baseline invocation, because the POM **does not set Main-Class in the manifest** and does not package Commons Lang into a fat JAR.

## 38. Experiment 1: Intentional Wrong Dependency GAV

Only in a **lab copy** or an authorized experimental branch, edit artifactId in the Commons Lang dependency:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang33</artifactId>
    <version>3.14.0</version>
</dependency>
~~~

This is an **intentionally wrong snippet**: changing `commons-lang3` to `commons-lang33`.

Then run:

~~~bash
mvn -B -ntp clean verify
~~~

Expected result: Maven cannot resolve an artifact that does not exist on Maven Central; the log cites GAV `org.apache.commons:commons-lang33:3.14.0`, likely with `Could not find artifact`/not found and `BUILD FAILURE`.

**Fix:** restore the exact artifactId, without wiping the repository cache or disabling SSL. If not-found was cached earlier, you can try `-U` **after** fixing the GAV/repository, though the corrected GAV usually takes a different lookup path anyway.

Never commit intentionally broken POM snippets into real projects.

## 39. Experiment 2: Empty Cache and Offline Mode

Create an isolated local repository **without any Maven artifacts**.

Linux/macOS:

~~~bash
mkdir -p /tmp/resolution-empty-repo
mvn -B -ntp -o -Dmaven.repo.local=/tmp/resolution-empty-repo clean verify
~~~

Windows PowerShell:

~~~powershell
$repo = Join-Path $env:TEMP "resolution-empty-repo"
New-Item -ItemType Directory -Force -Path $repo | Out-Null
mvn -B -ntp -o "-Dmaven.repo.local=$repo" clean verify
~~~

If the directory is genuinely empty with no cached artifacts/plugins per resolver configuration, Maven will FAIL because required plugins/dependencies cannot be fetched in offline mode. It may fail **right at Maven Clean Plugin** before even reaching Commons Lang.

Afterward, you can run the same repository **online**:

~~~bash
mvn -B -ntp -Dmaven.repo.local=/tmp/resolution-empty-repo clean verify
~~~

Then retry `-o` once the cache is populated.

**This experiment is only safe if the path is in a directory you manage.** Never run commands deleting the shared Maven cache to create an “empty repo”. If the environment has a broken mirror, the online run may also FAIL; that is diagnostic data.

## 40. Experiment 3: Non-Existent Plugin Version

Use only in a **lab copy**; if you invoke an unpublished plugin version:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-compiler-plugin:0.0.0:compile
~~~

The goal is to see a plugin resolution failure rather than a project dependency resolution failure. `0.0.0` is an intentionally invalid version for the release used in the lab.

The expected error line mentions Maven Compiler Plugin version `0.0.0` or plugin artifact not found; you **must not** blame Java source code.

After the experiment, return to the standard command:

~~~bash
mvn -B -ntp clean verify
~~~

Because the baseline POM pins Maven Compiler Plugin `3.13.0`, it will not use `0.0.0` during the standard lifecycle.

## 41. Experiment 4: Short Prefix vs. Fully-Qualified Goal

To compare:

~~~bash
mvn -B -ntp dependency:tree
~~~

and:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

Under normal plugin/repository conditions, both produce the corresponding tree. If only the short prefix fails, investigate plugin prefix/metadata/group matching.

If both fail with `PluginResolutionException`, Maven lacks the plugin/dependencies or cannot reach the repository; check mirror/credentials/cache.

Do not force a conclusion before reading the actual GAV and repository of the run.

## 42. When Errors Only Occur on CI

| CI vs. laptop difference | Symptom | Investigation track |
| --- | --- | --- |
| Different CI settings | Repo/mirror URL in logs differs | Compare effective settings, secret binding |
| CI token missing/expired | 401/403 | CI secret store and permission scope |
| CI behind corporate proxy | DNS/timeout/407 | Proxy settings, noProxyHosts, firewall |
| Different CI JDK truststore | PKIX | JDK vendor/patch, enterprise CA |
| Empty CI local repo | Heavy downloads, offline fails | Trusted repository proxy/cache |
| CI runs different Maven version | Different plugin behavior/version resolution | Maven Wrapper, Enforcer |
| Different CI active profiles | Dependency/private repo only active in profile | Compare `-P`, active profiles, settings profiles |
| CI checkout missing parent | Non-resolvable parent POM | Proper checkout/reactor |
| CI missing internal module | Failed project dependency resolution | Build proper reactor `-pl/-am` |
| Restricted CI network | HTTPS endpoint unreachable | Allowlist/proxy/policy |
| CI local repo shared improperly | Corrupt/stale artifact metadata | Isolated repos/locking/caches |

CI troubleshooting requires knowing the **runner image**, Java version, Maven settings, local cache path, and job permissions. A POM passing on a laptop does not prove CI has permission to read every private repository.

## 43. Maven Wrapper Distribution Download Failure Is Not Plugin Resolution

If a log appears **before Maven Core starts**, such as Wrapper failing to download the Maven distribution from `distributionUrl`, that is a **Wrapper bootstrap** error. Check:

- `.mvn/wrapper/maven-wrapper.properties`, distribution URL, and checksum if configured.
- Network/proxy/TLS for the Wrapper implementation.
- Whether wrapper scripts have the right platform/permissions.
- Whether the distribution file is blocked by a mirror/proxy.
- Whether CI caches the approved Maven Wrapper distribution.

When Wrapper fails to start Maven, editing `<repositories>` in the POM **may have no effect**. Separate this stage from Maven plugin artifact resolution.

## 44. Plugin Downloaded Yet Incompatible with JDK/Maven

Another case:

~~~text
The plugin ... requires Maven version ...
UnsupportedClassVersionError
NoSuchMethodError
ClassNotFoundException
~~~

Errors like these can happen after a plugin has downloaded and Maven begins loading/executing it, when bytecode/API/Maven Core or a transitive plugin dependency is incompatible.

**This is not a “plugin failed to download” error**, even though the final line may still say `Failed to execute goal`.

Check:

- Plugin minimum Maven version per docs.
- JDK runtime of Maven, not just compiler release target.
- Whether plugin version matches Maven core.
- Plugin/extension dependencies and library classloader conflicts.
- Plugin bytecode version vs. JVM.
- Pin plugin version and upgrade according to compatibility matrices rather than guessing.

Do not try to fix `UnsupportedClassVersionError` with `-U`: Maven already has the artifact; the problem is runtime compatibility.

## 45. Check Update Policy and Snapshots

A project POM may contain a repository policy:

~~~xml
<repositories>
    <repository>
        <id>company-snapshots</id>
        <url>https://repo.example.org/repository/maven-snapshots/</url>
        <releases>
            <enabled>false</enabled>
        </releases>
        <snapshots>
            <enabled>true</enabled>
            <updatePolicy>daily</updatePolicy>
        </snapshots>
    </repository>
</repositories>
~~~

This is an **illustrative fragment**; the URL is non-existent.

Maven uses release/snapshot policies and update intervals to decide when to check remote. If a new SNAPSHOT artifact was just published yet local metadata remains cached, you may need to wait for policy or intentionally run `-U`.

If a remote SNAPSHOT was cleaned up by retention, old metadata/POMs may point to a timestamped artifact that no longer exists. This is not fixed by wiping cache hoping the artifact reappears; the repository manager must restore/re-publish per release policy or you must pin an existing artifact.

## 46. Beware of HTTP Repositories and Insecure Protocols

In modern Maven, external HTTP repository access is subject to default blocking policies (especially since Maven 3.8.x). If a POM/private settings still uses:

~~~xml
<url>http://repo.example.org/repository/maven-public/</url>
~~~

this is an **illustrative insecure configuration URL**, and should not be copied to production. The right fix is usually migrating the repository manager to **valid HTTPS/TLS** or using an organization-approved endpoint.

Do not override the HTTP blocker just to “get a green build” without a security review. Downloading dependencies/plugins means executing/using third-party code; transport integrity matters.

## 47. When the Repository Returns 500/502/503

Errors originating from the repository manager/proxy/remote infrastructure can be caused by:

- Upstream registry outage.
- Corrupt proxy cache or active reindexing.
- Full backend storage/quota exhaustion.
- Rate limits/connection pool saturation.
- TLS gateway/load balancer incidents.
- Changed CI egress.

How to handle:

1. Record the URL/repository ID and HTTP status.
2. Check repository service status with the operations team.
3. Probe a known-good artifact POM on the same endpoint if permitted.
4. Check whether the error affects one artifact or all artifacts.
5. Record timestamps, scope of affected users/jobs, and correlation ID (if available).
6. Escalate to the repository admin; never embed tokens in URLs.
7. Once the service recovers, retry in a controlled manner per update policy.

**Do not** treat a 503 by changing all dependency versions or disabling security checks.

## 48. Quick Decision Table by Error Message

| Main message | Check first | Do not prioritize |
| --- | --- | --- |
| `Could not resolve dependencies for project` | Failed project artifact GAV, repo, auth | Editing Java methods |
| `PluginResolutionException` | Plugin GAV, pluginRepositories/mirror | Arbitrarily changing `junit-jupiter` |
| `No plugin found for prefix` | Prefix mapping, pluginGroups, plugin metadata | Deleting source code |
| `Non-resolvable parent POM` | Parent coords, relativePath, repo | Running `-DskipTests` |
| `Non-resolvable import POM` | BOM GAV, repo/policy | Tweaking Compiler flags |
| `401/403` | Settings server ID/token/read permission | Wiping entire repo cache |
| `407` | Maven proxy credentials/settings | Changing artifact version |
| `PKIX path building failed` | Java truststore/server cert/proxy | Enabling SSL insecure |
| `UnknownHostException` | DNS/proxy/VPN/hostname | Upgrading Surefire |
| `Read timed out` | Remote latency/proxy/backend | Disabling tests |
| `This failure was cached` | Fix root cause then `-U` or targeted test | Wiping `~/.m2` unconditionally |
| `Offline mode and ... not been downloaded` | Artifact uncached | Editing `App.java` |
| `UnsupportedClassVersionError` | JDK/Maven/plugin bytecode compatibility | Retrying downloads endlessly |
| `Compilation failure` | Source/compiler/JDK/Classpath | Mirrors if no transfer error |
| `There are test failures` | Test reports/fixtures | Changing repositories once resolved |

## 49. Standard Diagnostic Workflow for a Real Incident

1. **Stop assuming** every Maven failure is caused by Java code.
2. Save the full command, POM revision, Maven/JDK versions, and machine/CI context.
3. Locate the **first root-cause message**, not just the final BUILD FAILURE summary.
4. Classify: Wrapper, parent/BOM, project dependency, Maven plugin, plugin prefix, plugin execution, or test.
5. Record the failed GAV/version/type/classifier and repository ID/URL.
6. Verify exact artifact coordinates from a trusted source.
7. Check whether that repository serves the artifact with the right version/packaging.
8. Check effective repositories, mirrors, pluginRepositories, settings, and active profiles.
9. If private repository, verify read access/token and server ID match the endpoint.
10. If network, check DNS/proxy/TLS/HTTP status with operators.
11. If cached error, **after fixing the root cause**, use `-U` or test an isolated repo to confirm.
12. If multi-module, check reactor selection and `-am`.
13. If only short goal prefix fails, try the versioned fully-qualified goal.
14. If the plugin resolved but execution failed, pivot to compatibility/config/code checks.
15. Rerun **the exact original command**, not a command skipping tests or switching profiles.
16. Save before/after evidence, explaining root cause and durable remediation.
17. Never edit configs/code outside your authority or leak credentials into logs.
18. For CI, verify on a fresh clean environment; laptop cache is insufficient proof.

A good RCA states “private BOM was absent from corporate mirror because the proxy group lacked the upstream repository; after fixing the group, `mvn clean verify` PASSED” rather than just “Maven network error, deleted cache”.

## 50. Checklist Before Concluding the Fix Is Complete

- [ ] Correctly identified the error type: wrapper, dependency, parent/BOM, plugin, prefix, or execution.
- [ ] Recorded Maven/JDK versions and full CLI command.
- [ ] Recorded exact failed GAV/version/type/classifier.
- [ ] Verified actual repository URL/ID chosen by Maven.
- [ ] Checked `mirrorOf` in settings, not just reading the POM alone.
- [ ] Distinguished `repositories` vs. `pluginRepositories` by artifact type.
- [ ] Did not confuse `distributionManagement` with dependency download location.
- [ ] For private repos, checked server ID/credentials/read role against the right host.
- [ ] No tokens/passwords left in POM or logs.
- [ ] Handled HTTP 401/403/407 at their real causes.
- [ ] Verified valid DNS/proxy/VPN/firewall connectivity path.
- [ ] Java truststore trusts the valid certificate chain; no TLS bypass.
- [ ] No arbitrary insecure HTTP endpoints used.
- [ ] Parent/BOM coordinates and relativePath are correct.
- [ ] GAV/casing/classifier/package type are accurate.
- [ ] Snapshot/release policies and repository retention are appropriate.
- [ ] Understood cached errors before using `-U`.
- [ ] Did not wipe the entire shared local Maven repository.
- [ ] When needed, tested an isolated local repo with matching settings/profiles.
- [ ] If plugin prefix failed, tried a versioned fully-qualified goal.
- [ ] If plugin realm failed, checked plugin transitive dependencies.
- [ ] If source compilation failed, did not blame repositories when artifacts were present.
- [ ] If multi-module, built the right reactor modules.
- [ ] If offline mode failed, verified the cache has all required artifacts.
- [ ] If CI-only, compared JDK/Wrapper/settings/secrets/runner/repository cache.
- [ ] Reran the exact original command; did not “solve” by skipping tests.
- [ ] Saved source revision and redacted logs.
- [ ] Documented RCA and prevention (pin versions, mirror health, CI secrets).
- [ ] Respected access controls and artifact provenance policies.

## 51. Self-Check Questions with Answers

1. **Does `Could not resolve dependencies` definitely mean a Compiler Plugin bug?**  
   No. It is usually project dependency artifact resolution; inspect the specific GAV.

2. **Can `PluginResolutionException` occur when a project has zero external dependencies?**  
   Yes, because the Maven lifecycle still requires plugin artifacts.

3. **When is the parent POM resolved?**  
   When Maven builds the project model, potentially before any compiler goal runs.

4. **What is a BOM used for?**  
   Version management, typically via `dependencyManagement` with type `pom`/scope `import`.

5. **Do private libraries definitely exist on Maven Central?**  
   No, an appropriate internal repository is needed.

6. **What group does `<repositories>` primarily serve?**  
   Project dependencies.

7. **What group does `<pluginRepositories>` serve?**  
   Maven plugins and plugin dependencies.

8. **Is `<distributionManagement>` where Maven downloads dependencies?**  
   No; it is primarily the destination for publishing project artifacts.

9. **Can a mirror `mirrorOf=*` affect plugin downloads?**  
   Yes, according to repository mirroring rules.

10. **Does Maven automatically merge all matching mirrors?**  
    No; it picks a mirror per matching rules; a repository manager aggregates/proxies sources.

11. **What is Server ID in settings used for?**  
    Matching credentials to an effective repository/mirror ID.

12. **What does 401 usually indicate?**  
    Missing/wrong/expired credentials.

13. **Does 403 guarantee the artifact does not exist?**  
    No; it may indicate missing permissions/policy.

14. **Who does 407 refer to?**  
    Proxy authentication.

15. **What errors can cause 404?**  
    Wrong GAV/version/classifier or the repository lacks the artifact.

16. **What is `PKIX path building failed` usually related to?**  
    JVM TLS trust chain/certificate.

17. **Should you disable SSL validation so Maven can download?**  
    No.

18. **Should you delete `~/.m2/repository` immediately?**  
    No; prioritize identifying the error and using an isolated repo.

19. **Does `-U` create a non-existent artifact?**  
    No.

20. **When can `-U` be helpful?**  
    After a remote artifact/metadata issue is fixed or cached failures need rechecking.

21. **What does `-o` mean?**  
    Maven offline resolution; required artifacts must already be in cache.

22. **Does an Offline FAIL with an empty cache prove Java code is wrong?**  
    No; plugins/dependencies are simply uncached.

23. **Does `-ntp` block network transfers?**  
    No; it only hides transfer progress.

24. **Should `-X` be used on every routine build?**  
    No; debug when needed, and logs must be redacted.

25. **How is `-e` helpful?**  
    Displays stack traces to find the root cause.

26. **Full-coordinate command for Maven Dependency Plugin tree?**  
    `mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree`.

27. **Why can a short prefix fail even if the plugin artifact exists?**  
    Prefix mapping/plugin metadata or `pluginGroups` did not resolve properly.

28. **Can a plugin download its main JAR yet still fail to resolve?**  
    Yes; a transitive plugin dependency may be missing.

29. **Which goal checks plugin artifacts?**  
    `dependency:resolve-plugins`, though the Dependency Plugin itself must resolve first.

30. **Which goal prefetches project/plugin dependencies?**  
    `dependency:go-offline`; does not guarantee every custom external download.

31. **Is a non-resolvable parent POM handled before or after Java source compilation?**  
    Before; Maven cannot build the model yet.

32. **How do you build `service` together with its reactor dependency `common`?**  
    From root: `mvn -pl :service -am clean verify` when modules share the reactor.

33. **Can `-am` find a module outside the reactor?**  
    No.

34. **What is version `0.0.0` in the plugin negative test used for?**  
    Intentionally requesting a non-existent plugin to observe a plugin resolution failure.

35. **Exact stdout of the Java 17 lab?**  
    `Resolved: Maven + Java 17`.

36. **Main compile dependency of the lab?**  
    `org.apache.commons:commons-lang3:3.14.0`.

37. **Main test dependency of the lab?**  
    `org.junit.jupiter:junit-jupiter:5.11.4`.

38. **Does the lab's plain JAR bundle Commons Lang?**  
    No, a runtime classpath is required.

39. **Does `curl` returning 200 guarantee Maven uses the same URL and truststore?**  
    No; mirrors/proxies/JVM differences may exist.

40. **Should you edit production settings just to run a demo?**  
    No; use an authorized test environment.

41. **If Maven reports `UnsupportedClassVersionError` after downloading a plugin, what is it?**  
    A compatibility/runtime/plugin loading error, not a missing download artifact.

42. **When a repo returns 503, what is the first step?**  
    Verify repository service/gateway/upstream health, recording URL/status.

43. **How do you confirm a fix works?**  
    Rerun the original command/profiles/CI workflow and save evidence.

44. **Most important takeaway?**  
    Classify the exact artifact/error/target repository before editing configs or caches; fix the **root cause** rather than deleting the entire Maven repository.

## 52. Official Documentation

- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): local/remote repository, resolving dependencies.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): transitive dependency rules, scopes, mediation.
- [Apache Maven — Guide to Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html): repository precedence and mirror application.
- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html): `mirrorOf`, external matching, and mirror selection.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): servers, mirrors, proxies, profiles, localRepository.
- [Apache Maven — Maven POM Reference](https://maven.apache.org/pom.html): repositories, pluginRepositories, distributionManagement.
- [Apache Maven — Maven CLI Options 3.9.9](https://maven.apache.org/ref/3.9.9/maven-embedder/cli.html): `-U`, `-o`, `-X`, `-e`, `-s`, `-ntp`.
- [Apache Maven — Guide to Configuring Maven](https://maven.apache.org/guides/mini/guide-configuring-maven.html): settings, proxy, authentication.
- [Apache Maven Dependency Plugin — dependency:resolve](https://maven.apache.org/plugins/maven-dependency-plugin/resolve-mojo.html): resolve project dependencies.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): inspect dependency paths.
- [Apache Maven Dependency Plugin — dependency:resolve-plugins](https://maven.apache.org/plugins/maven-dependency-plugin/resolve-plugins-mojo.html): resolve project plugins and their dependencies.
- [Apache Maven Dependency Plugin — dependency:go-offline](https://maven.apache.org/plugins/maven-dependency-plugin/go-offline-mojo.html): prefetch dependencies/plugins.
- [Apache Maven Dependency Plugin — dependency:purge-local-repository](https://maven.apache.org/plugins/maven-dependency-plugin/purge-local-repository-mojo.html): targeted cache purge semantics.
- [Apache Maven — Guide to Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): Maven reactor and module selection.
- [Apache Maven Wrapper](https://maven.apache.org/tools/wrapper/): wrapper distribution bootstrap.
- [Maven Resolver — DefaultUpdateCheckManager](https://maven.apache.org/resolver/xref/org/eclipse/aether/internal/impl/DefaultUpdateCheckManager.html): failed resolution cache/update policy.
- [Oracle Java 17 — java launcher](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): JVM classpath and running Java classes.

**Conclusion:** `Could not resolve dependencies`, unresolvable plugin artifacts, unresolvable parent/BOM, and missing plugin prefixes all look like “Maven won't build,” yet **do not share the same cause**. Locate the exact GAV, repository URL/ID, and root error; verify effective settings/mirrors, credentials, network, TLS, and update/cache policies before making edits. `-U`, `-o`, `-X`, and an isolated local repository are **diagnostic tools**, not cure-alls. Always verify with the original build command after fixing, without wiping system-wide caches or bypassing security checks just to achieve `BUILD SUCCESS`.
