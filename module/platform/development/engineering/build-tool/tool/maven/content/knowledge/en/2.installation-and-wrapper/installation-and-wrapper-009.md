# Maven Wrapper Types and Download Requirements During Bootstrap

## 1. What Is Maven Wrapper, and What Does "Bootstrap" Mean Here?

**Maven Wrapper** enables project contributors to run the exact Apache Maven version specified by the project via two scripts: **mvnw** (Unix/macOS/Linux) and **mvnw.cmd** (Windows). When invoked, the Wrapper can automatically download the required Maven distribution, cache it, and invoke the actual Maven binary. As a result, teammates and CI do not need **mvn** pre-installed globally.

"Bootstrap" in this article refers to **bootstrapping the build tool before Maven executes goals such as clean, test, or package**. It does not refer to starting the Java application built by Maven.

Three components should be distinguished:

1. **Wrapper scripts**: **mvnw**, **mvnw.cmd**; these are the entry points provided by the repository.
2. **Wrapper JAR**: **.mvn/wrapper/maven-wrapper.jar**; a small program used to download and launch Maven in JAR-based Wrapper types. Some types do not need this file.
3. **Maven distribution**: the actual Apache Maven package, typically **apache-maven-<version>-bin.zip**, which may need to be downloaded and extracted before execution.

Once Maven starts, Maven may also download **plugins, parent POMs, and dependencies** per project configuration. That is a separate download phase occurring *after* the Wrapper prepares the Maven distribution.

Example usage in a project that already has the Wrapper:

~~~bash
# Linux/macOS, run from the project root directory
./mvnw -v
./mvnw clean verify
~~~

~~~powershell
# PowerShell on Windows, run from the root directory
.\mvnw.cmd -v
.\mvnw.cmd clean verify
~~~

Running **-v** displays the Maven version used by the Wrapper. Even this operation can trigger a Maven download on the first run if no matching distribution is cached yet.

**The Wrapper manages the Maven version; it does not install a JDK.** Machines still need a Java/JDK compatible with the Maven version and project, plus a shell/download utility suited to the chosen Wrapper type.

## 2. Wrapper Files Commonly Found in a Repository

A project configured with the Wrapper has a basic layout like this:

~~~text
hello-project/
├── mvnw
├── mvnw.cmd
├── .mvn/
│   └── wrapper/
│       ├── maven-wrapper.properties
│       ├── maven-wrapper.jar          # when bin is chosen; absent in only-script
│       └── MavenWrapperDownloader.java  # when source is chosen
└── pom.xml
~~~

The diagram lists **files that may exist**; it does not mean a project must contain both the JAR and Java downloader simultaneously.

- **mvnw / mvnw.cmd**: platform-specific launcher scripts; usually committed to Git with the project.
- **.mvn/wrapper/maven-wrapper.properties**: declares the Maven distribution URL, Wrapper type, checksums if configured, and bootstrap parameters.
- **maven-wrapper.jar**: when stored in the repository (**bin**) or downloaded as needed (**script**, **source**), it performs the bootstrap step.
- **MavenWrapperDownloader.java**: source code of the Wrapper JAR downloader providing a fallback path for **source**.
- **pom.xml**: the project's Maven build configuration. The Wrapper brings Maven up first; Maven then reads the POM and runs the lifecycle.

Note: **.mvn/wrapper/** holds configuration and components to *start Maven*; **~/.m2/wrapper/dists/** normally holds downloaded Maven distributions; **~/.m2/repository/** is Maven's artifact/dependency repository. These three locations do not serve the same role.

## 3. Four Maven Wrapper Types

According to current Apache Maven Wrapper documentation, there are **four distribution types**: **only-script**, **script**, **bin**, **source**. When installing a new Wrapper with the current plugin, **only-script** is the default; projects generated with older tools or versions may use another type.

| Type | Characteristic files in repository | How the Wrapper runtime is prepared | What must be downloaded on first run if cache is empty |
| --- | --- | --- | --- |
| **only-script** | Two scripts + **maven-wrapper.properties** | Scripts directly download/extract Maven and invoke the Maven binary in that distribution | **Maven distribution**; does not download Wrapper JAR |
| **script** | Two scripts + properties, no committed Wrapper JAR | Scripts locate or download **maven-wrapper.jar**, then the JAR prepares Maven | **Wrapper JAR** if missing, then **Maven distribution** if missing |
| **bin** | Two scripts + properties + **maven-wrapper.jar** | Uses the JAR already present in the repository to prepare Maven | **Maven distribution** if missing; normally no Wrapper JAR download needed |
| **source** | Two scripts + properties + **MavenWrapperDownloader.java** | Uses a download utility; falls back to compiling/running the Java downloader when appropriate | **Wrapper JAR** if missing, then **Maven distribution** if missing |

These types control how **Maven Wrapper bootstraps**. They do not dictate whether the POM builds a JAR/WAR or how many dependencies project plugins will download.

### 3.1. only-script: lightweight, default for new setups

**only-script** is the streamlined mode: the scripts directly download the Maven distribution using **curl** or **wget** on Unix-like systems, or **PowerShell** on Windows, and then execute **mvn/mvn.cmd** inside the prepared Maven distribution.

It **does not use maven-wrapper.jar** and does not require **MavenWrapperDownloader.java**. This is a clean choice for most new projects that have suitable script runners and network access.

Pros: fewer files, no Wrapper JAR binary committed, fewer bootstrap steps. Caveat: the first run must still reach the **Maven distribution** download URL when uncached; missing download utilities, blocked proxies, or invalid URLs can still cause bootstrap failures.

### 3.2. script: script downloads Wrapper JAR, then JAR downloads Maven

**script** differs from **only-script** in that it **uses the Maven Wrapper JAR**. If **.mvn/wrapper/maven-wrapper.jar** is absent, the script attempts to download the JAR from **wrapperUrl** (or the URL configured by that Wrapper version) first. Once the JAR is ready, it downloads or reuses the cached Maven distribution and runs Maven.

Pros: avoids putting a binary JAR into Git. The cold-start cost may involve **two separate downloads**: the Wrapper JAR and the Maven ZIP. If blocked while fetching the JAR, Maven cannot even begin.

Do not equate **script** with **only-script**: the names sound similar, yet their Wrapper JAR download behavior differs.

### 3.3. bin: commit Wrapper JAR to skip the JAR download at startup

**bin** pre-places **.mvn/wrapper/maven-wrapper.jar** in the repository. Scripts can use the JAR immediately without downloading *that JAR itself* on the first run. This type suits teams that permit committing verified binaries and want to eliminate one network dependency during bootstrap.

However, **bin does not mean offline builds**: if the required Maven distribution is not yet cached, the Wrapper JAR still must download the Maven ZIP. Afterward, Maven may still need to download plugins and dependencies.

The trade-off is that the repository carries a binary file that must be managed, updated, and provenance-checked.

### 3.4. source: keep the Java downloader instead of a binary JAR

**source** places **MavenWrapperDownloader.java** in the repository. If the Wrapper JAR must be downloaded and no suitable curl/wget download path is available, the script can compile and run the Java downloader as a fallback. Once the JAR is obtained, Maven preparation follows the JAR-based flow.

Pros: avoids committing a binary Wrapper JAR while retaining a Java-based JAR download fallback. Condition: a **JDK and Java compiler** must be available when the fallback path is needed; having only a Java runtime does not guarantee the downloader can be compiled. Proxy, certificate, authentication, and network constraints still apply.

**source does not mean Maven is compiled from source**: only the small Wrapper downloader helper may be compiled; the downloaded Maven distribution is still a pre-built Maven release package.

## 4. Generating or Switching the Wrapper Type

To **add** the Wrapper to a project that does not have one, the person setting it up needs a Maven environment to invoke the Maven Wrapper Plugin. Run from the directory containing **pom.xml**:

~~~bash
# Generate the current default type
mvn wrapper:wrapper

# Or specify one type explicitly; these are mutually exclusive choices
mvn wrapper:wrapper -Dtype=only-script
mvn wrapper:wrapper -Dtype=script
mvn wrapper:wrapper -Dtype=bin
mvn wrapper:wrapper -Dtype=source
~~~

Run **only the single command matching the type you want**; do not run all four lines sequentially on one project.

You can pin a specific Maven version immediately when creating the Wrapper, such as a specific Maven 3.x release:

~~~bash
mvn wrapper:wrapper -Dtype=only-script -Dmaven=3.9.9
~~~

After the Wrapper files are generated and committed, other team members can run **./mvnw** or **.\mvnw.cmd** without installing a global Maven CLI. Java/JDK and network/cache requirements must still be met.

If you run the goal on a project that already has a Wrapper, the current plugin may preserve the configured **distributionType**; pass **-Dtype=...** when intentionally changing types. After switching, review Git changes: switching from **bin** to **only-script** may remove the Wrapper JAR; switching from **only-script** to **source** requires keeping the corresponding downloader file. Avoid retaining leftover files or deleting files the project uses.

Commit the scripts, properties, and **components required for the chosen type** to Git; do not commit the cache directories **~/.m2/wrapper/dists/** or **~/.m2/repository/**. On Unix, the **mvnw** script needs execute permission; ensure the executable bit is recorded in Git.

## 5. What Does Maven Download on the First Wrapper Run?

A clean mental model separates downloads into layers:

~~~text
User: ./mvnw clean verify
               |
               v
[1] Run script mvnw / mvnw.cmd
               |
               v
[2] Prepare Wrapper components (by type)
    only-script: no Wrapper JAR used
    script: downloads Wrapper JAR if missing
    bin: uses committed Wrapper JAR
    source: downloads Wrapper JAR; Java downloader fallback
               |
               v
[3] Resolve Maven distribution via distributionUrl
    Valid cache? -- yes --> use downloaded Maven
        |
        no
        v
    Download Maven ZIP and extract to wrapper cache
               |
               v
[4] Launch exact Apache Maven version
               |
               v
[5] Maven executes goals/lifecycle per pom.xml
    May download Maven plugins, POMs, dependencies into local repository
~~~

### Case A: Brand-new machine with network access

With **only-script**, the first run typically downloads the Maven ZIP, extracts it, and runs Maven. With **script** or **source**, it may also download the Wrapper JAR before downloading Maven. With **bin**, the JAR is already in the repository, so typically only the Maven distribution download remains. When running **clean verify**, Maven may also download plugins, parent POMs, and dependencies needed by the project.

Downloads depend on cache state and actual configuration, so there is no fixed number of HTTP requests applicable to every project.

### Case B: Re-running on the same machine with an intact cache

When the Maven distribution for the matching URL/version is already in **wrapper/dists**, the Wrapper usually reuses it rather than downloading every time. Maven also reuses matching artifacts in **~/.m2/repository/** if they were already downloaded and remain valid under update policies.

Changing **distributionUrl** or the Maven version, clearing cache, switching OS user accounts, or moving to a new CI runner may trigger downloads again. Options forcing re-download/re-extraction can also change this behavior.

### Case C: Completely offline environment

**Do not expect the Wrapper to run offline on its first run merely because scripts are committed.** You must have the Maven distribution of the matching version/URL, required Wrapper components, and the plugins/dependencies Maven will use already available.

Depending on the Wrapper type, pre-provisioning may include: allowing access to an internal mirror, prewarming the runner cache, bundling approved artifacts in the CI image, or distributing the Maven package through internal procedures. **-o** is Maven's offline mode once Maven is running; it does not conjure up a missing Maven distribution or Wrapper JAR during bootstrap.

## 6. How maven-wrapper.properties Governs Downloads

Example **only-script** configuration using Maven 3.9.9:

~~~properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
distributionType=only-script
~~~

These two properties have different meanings:

- **distributionUrl** is the address of the **Maven distribution** (the actual Maven package). This is the key input when the Wrapper needs to download Maven.
- **distributionType** is the Wrapper type used for bootstrapping; it is also consulted by the Maven Wrapper Plugin when updating the Wrapper. Older and newer scripts may differ in supported capabilities, so inspect the actual files generated by the corresponding plugin.

Other useful properties when applicable:

| Property | Meaning | When important? |
| --- | --- | --- |
| **wrapperUrl** | URL to fetch **maven-wrapper.jar** | **script/source** when the JAR is missing; unneeded for **only-script**'s direct Maven download |
| **wrapperSha256Sum** | Expected SHA-256 of the Wrapper JAR | Verifying downloaded/used JAR when a JAR-based type supports verification |
| **distributionSha256Sum** | Expected SHA-256 of the Maven distribution | Verifying the downloaded Maven package before use |
| **distributionUrl** | Maven ZIP URL | Setting the approved version, download source, or mirror |

**Never use a made-up checksum string**: SHA-256 values must come from a trusted release source and match the exact binary/version. When changing the URL or upgrading Maven, the corresponding package checksum must also be updated accurately. Never store tokens or passwords directly inside URLs committed to the repository.

The names **wrapperUrl** and **distributionUrl** reflect *two distinct things*: one is the **Wrapper JAR** bootstrapper, and the other is the **Maven** toolkit that will build the project.

## 7. Environment Requirements per Type and Network Handling

### 7.1. Java/JDK and scripts

- **Every type** needs a compatible Java/JDK for Maven to run. If the project compiles Java 17, the runner needs a JDK capable of fulfilling the build requirement, independent of having Maven.
- **only-script** usually uses **curl/wget** on Unix-like systems or **PowerShell** on Windows to download Maven; the corresponding tool and HTTPS connectivity are required.
- **script** needs to download the Wrapper JAR first if the JAR is absent.
- **source** has a fallback using the Java downloader, making a JDK and **javac** important when that path is exercised.
- **bin** removes the Wrapper JAR download step, but does not eliminate downloading the Maven distribution when the cache is empty.

Do not infer **bin** works without network tools: the JAR still needs working HTTP/HTTPS connectivity to fetch the Maven ZIP. Unix requires a compatible shell to run scripts; Windows can use **mvnw.cmd** instead of **mvnw**.

### 7.2. Internal repositories, proxies, and certificates

Corporate networks may block Maven Central, restrict domains, or require proxies or authentication. Separate the Wrapper's Maven download path from Maven's dependency download path:

- For **bootstrap**, check the URLs in **maven-wrapper.properties** (**distributionUrl**, and **wrapperUrl** if a JAR type is used). They can point to an approved internal HTTPS repository/mirror.
- Maven Wrapper documentation also describes **MVNW_REPOURL** to support internal repository managers. Exact behavior depends on script/plugin version; configuring explicit URLs and testing in the same CI environment makes tracing easier.
- For **post-bootstrap dependency/plugin resolution**, Maven typically uses declared repositories and mirrors in **settings.xml**. A working Maven dependency mirror **does not guarantee** the Wrapper script can download the Maven ZIP before Maven starts.
- If the repository requires Basic Auth, the Wrapper supports **MVNW_USERNAME** and **MVNW_PASSWORD** for supported download paths. Supply secrets via CI secrets management; do not commit credentials to properties or logs.

A build can fail due to **inability to download the Maven distribution** even when **~/.m2/repository/** is full of dependencies; conversely, having Maven downloaded while lacking dependencies can still cause goals to fail during the Maven phase.

### 7.3. Cache location

Typically the Wrapper stores downloaded Maven distributions under **~/.m2/wrapper/dists/** (for the current user). The **MAVEN_USER_HOME** environment variable can change the base directory used by the Wrapper to store Maven distributions per Apache guidance. Actual paths may vary by OS, user account, environment variables, or script version.

The **Maven distributions** cache differs from **~/.m2/repository/**, which stores dependencies/plugins/POMs resolved by Maven. When optimizing CI, be clear which cache you are preserving; caching only the dependency repository does not necessarily eliminate downloading the Maven ZIP.

## 8. Practical Example and What to Observe

### 8.1. Preparing a project with Maven Wrapper

Suppose the setup machine already has a compatible Maven. From a project directory with **pom.xml**, generate **only-script** and pin Maven to 3.9.9:

~~~bash
mvn wrapper:wrapper -Dtype=only-script -Dmaven=3.9.9
~~~

Check the generated files: **mvnw**, **mvnw.cmd**, **.mvn/wrapper/maven-wrapper.properties**. With **only-script**, do not expect **maven-wrapper.jar** or **MavenWrapperDownloader.java** purely for bootstrapping.

Then run:

~~~bash
./mvnw -v
./mvnw test
~~~

The **Apache Maven** line in the **-v** output must reflect the configured version if the Wrapper downloaded/selected it successfully; Java runtime info is also printed according to the actual environment. There is no single invariant stdout across all OS/JDK setups because install paths, host info, and download logs vary.

In Windows PowerShell:

~~~powershell
.\mvnw.cmd -v
.\mvnw.cmd test
~~~

To switch to **bin** or **source**, re-run the Wrapper generation command with **-Dtype=bin** or **-Dtype=source**, review the repository diff, and inspect the corresponding files. Choose one type and commit a valid state before teammates use it.

### 8.2. Evaluating a "cold start" with an empty cache

On a test runner/account without cache, observe in order:

1. **Wrapper type** and actual file set: script-only or with JAR/downloader?
2. **Which URL is accessed first**: Wrapper JAR (if needed) or Maven distribution?
3. **Was the Maven package downloaded, extracted, and did it use the right version?**
4. **Did Maven start?** Only after this milestone should you evaluate **pom.xml** plugin/dependency errors.
5. **Does the second run** reuse the Maven distribution or re-download because URL/version/cache differs?

You can enable Wrapper verbose output in a test environment:

~~~bash
MVNW_VERBOSE=true ./mvnw -v
~~~

~~~powershell
$env:MVNW_VERBOSE = 'true'
.\mvnw.cmd -v
~~~

Verbose output helps identify which step is executing, though it does not replace checking HTTP status codes, CI logs, or network settings on download failures.

### 8.3. Distinguishing two failure stages

**Scenario 1: -v itself fails to run; Maven does not print a version.** Focus on scripts, Java, Wrapper JAR download, Maven distribution URL, network/proxy/certificates, and cache.

**Scenario 2: -v succeeds, yet clean verify fails with "Could not resolve...".** Maven has started; focus on repositories/plugins/dependencies, **pom.xml**, **settings.xml**, repo authentication, or Maven Resolver networking. This error belongs to a different stage.

## 9. Diagnostic Table for Common Incidents

| Symptom | Possible causes | Proper check |
| --- | --- | --- |
| **./mvnw: Permission denied** | Script is not marked executable on Unix | Check file mode; fix and save the executable bit in Git |
| **mvnw: command not found** | Wrong syntax, wrong directory, or script missing | On Unix use **./mvnw** in the script's directory; in Windows PowerShell use **.\mvnw.cmd** |
| **Cannot download maven-wrapper.jar** | **script/source** missing JAR, unreachable URL, or downloader lacks tools | Check **wrapperUrl**, scripts, network, and Java downloader prerequisites for **source** |
| **HTTP 401/403** | Repo requires permissions, wrong credentials, or policy block | Verify target URL and allowed secrets/mirrors |
| **HTTP 404** | Wrong URL or Maven/Wrapper JAR version does not exist at source | Match **distributionUrl/wrapperUrl** against actual artifacts |
| **HTTP 429** | Repository enforces rate limiting | Check quota, use internal mirror/cache and system retry policy; do not assume Maven started |
| **Timeout / TLS handshake / SSL certificate** | Network, proxy, incompatible CA/certificate | Check bootstrap's own HTTPS path, and Java/plugin paths if needed |
| **Wrapper JAR exists, yet Maven still downloads** | **bin** only carries the bootstrap JAR; Maven distribution is not cached | Check **distributionUrl** and **wrapper/dists** |
| **Works online, fails offline** | Missing cached Maven distro or dependencies/plugins | Pre-populate both Wrapper distribution cache and Maven local repository |
| **mvn gives a different result than ./mvnw** | **mvn** on PATH differs from Wrapper-pinned version | Compare **mvn -v** with **./mvnw -v** and properties |
| **Checksum error** | Downloaded file differs from approved data or configured checksum mismatches | Check download source, official SHA-256, and matching Maven/Wrapper version; do not disable checks arbitrarily |

**Do not "fix" download errors by blindly wiping caches on shared runners**. First identify which step failed, which distribution is affected, and how CI caching works. If cache cleanup is needed, test on a separate reproducible environment.

## 10. Choosing a Wrapper Type and CI Handoff Checklist

**Choose only-script** when runners have suitable HTTPS download utilities, you want a lean repository, and downloading the Maven distribution when uncached is acceptable.

**Choose script** when you want the Wrapper JAR mechanism without storing a binary JAR in Git; plan for the extra JAR download step.

**Choose bin** when your organization permits storing a verified Wrapper JAR in Git to eliminate one download step at bootstrap; network/cache is still needed for Maven and dependencies.

**Choose source** when the organization avoids committing JARs and wants to keep the Java downloader as a fallback; verify JDK/compiler availability and network requirements.

Before handing off a project or pipeline configuration:

1. **Commit completely** all scripts and **maven-wrapper.properties**; commit the JAR or downloader matching the chosen type, along with the executable bit on **mvnw**.
2. **Pin the version** via an approved **distributionUrl**; avoid accidental reliance on **mvn** installed on the runner machine.
3. **Provide a compatible JDK** for the Maven version and project compilation requirements. The Wrapper does not install the JDK.
4. **Configure download paths** for the Wrapper JAR (if needed), Maven distribution, and dependencies/plugins; identify cache locations and write permissions.
5. **Consider SHA-256 checksums** for Wrapper JAR/Maven ZIP, verify binaries from trusted sources, and keep secrets out of the repository.
6. **Test on a clean runner** to verify cold start, then run again to observe cache reuse. If offline operation is required, test further in a properly provisioned offline runner.
7. **Run -v before build goals** to separate bootstrap issues from dependency or source-code errors.
8. **Document exact commands per OS**: **./mvnw** for Unix-like, **.\mvnw.cmd** for PowerShell, or **mvnw.cmd** when running in Windows Command Prompt from the project directory.

Three self-check questions to prevent confusion:

- **Does this Wrapper type need a Wrapper JAR?** **only-script** does not; **script/source/bin** do.
- **If the Wrapper JAR is present, does Maven still need to be downloaded?** Yes, if the matching Maven distribution is not yet cached.
- **If the Maven distribution is cached, can the build run offline?** Not necessarily: Maven may still lack plugins, parent POMs, or dependencies needed for the goals.

## References

- [Apache Maven Wrapper — Overview, usage, downloading Maven, and checksums](https://maven.apache.org/tools/wrapper/)
- [Apache Maven Wrapper Plugin — Usage, four Wrapper types](https://maven.apache.org/tools/wrapper/maven-wrapper-plugin/usage.html)
- [Apache Maven Wrapper Plugin — wrapper:wrapper goal and properties](https://maven.apache.org/tools/wrapper/maven-wrapper-plugin/wrapper-mojo.html)
