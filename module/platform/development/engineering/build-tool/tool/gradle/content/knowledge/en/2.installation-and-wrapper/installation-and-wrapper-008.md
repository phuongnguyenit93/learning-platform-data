# Upgrading the Gradle Wrapper and Troubleshooting Execute Permissions, Paths, and Proxies

## 1. Objectives and Scope

The **Gradle Wrapper** lets a project use a project-specified Gradle version, even on machines where the global **gradle** command is not installed. In team collaboration and CI, the Wrapper is the preferred way to launch builds. This lesson focuses on three closely related task areas:

1. **Safe Wrapper upgrades:** selecting a compatible Gradle version, updating all Wrapper files completely, verifying the distribution, and re-testing the build.
2. **Resolving environment and path issues:** Unix execute permissions, Git file modes, line endings, working directory when invoking commands, Java/JDK, and cache paths.
3. **Resolving networking/proxy issues:** distinguishing Gradle distribution downloads from dependency downloads, configuring HTTP/HTTPS proxies in the right place, handling authentication, timeouts, and TLS certificates.

After this lesson, you will be able to answer: "Why does the same repo work on Windows while Linux CI reports Permission denied?", "Why did the Wrapper version change while the JAR/scripts stayed old?", and "Why can curl download files while Gradle still fails to reach the network?".

## 2. How Does the Wrapper Work?

### 2.1. Four Files to Recognize

A project with a Wrapper typically has this structure:

~~~text
gradle-project/
├── settings.gradle             # Or settings.gradle.kts
├── build.gradle                # Or build.gradle.kts
├── gradlew                     # Script for Linux/macOS
├── gradlew.bat                 # Script for Windows
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
~~~

| File | Role | Commit to Git? |
| --- | --- | --- |
| **gradlew** | Shell script that launches the Wrapper on Linux/macOS. | Yes, keep the executable bit. |
| **gradlew.bat** | Batch script that launches the Wrapper on Windows. | Yes. |
| **gradle/wrapper/gradle-wrapper.jar** | Bootstrap Java code to locate, download, and launch the Gradle distribution. | Yes, verify provenance/checksum. |
| **gradle/wrapper/gradle-wrapper.properties** | Configures distribution URL, checksum, storage paths, and download options. | Yes, do not embed secrets. |

Do not commit **.gradle/** or **build/**: those are caches and generated outputs. By contrast, **gradle/wrapper/gradle-wrapper.jar** must be stored in the repo even though it is a small binary file, because machines without Gradle need that exact JAR to bootstrap.

Startup flow:

~~~text
./gradlew or .\gradlew.bat
             |
             v
Checks Java to run gradle-wrapper.jar
             |
             v
Reads gradle/wrapper/gradle-wrapper.properties
             |
             v
Matching Gradle distribution in cache?
        /                          \
      Yes                           No
       |                            |
       |                 Downloads ZIP over network/proxy
       |                            |
       |                 Checks SHA-256 if configured
       |                            |
       |                 Extracts into Wrapper cache
        \                          /
         v                        v
                 Runs Gradle
                     |
                     v
          Configures project, runs tasks
~~~

**Distinguish two separate downloads:** (1) the Wrapper downloads the **Gradle distribution** pointed to by **distributionUrl**; (2) the launched Gradle instance then resolves **plugins and library dependencies** from repositories such as Maven Central. A network failure in step (1) occurs before project build logic runs; editing **repositories { ... }** in **build.gradle** will not fix distribution download failures.

### 2.2. Four Easily Confused Values

- **Gradle version:** the runtime version pinned in the Wrapper, visible via **./gradlew --version** or **distributionUrl**.
- **Wrapper JAR/script version:** the version of the bootstrap code that generated the Wrapper files; after the first upgrade run, it may still be the old version.
- **JDK running Gradle:** the Java runtime used to start Gradle; governed by the Java environment, the Gradle release's requirements, and daemon settings.
- **Java toolchain:** the JDK used to compile/test the program, which can differ from the JDK running Gradle.

Upgrading Gradle does not automatically change your source code's JDK or upgrade all plugins and dependencies. Conversely, an overly old JDK may let the Wrapper finish downloading yet prevent the new Gradle from starting.

## 3. Controlled Wrapper Upgrade Workflow

### 3.1. Before Upgrading

1. Check the **current Gradle version** using **./gradlew --version** (Linux/macOS) or **.\gradlew.bat --version** (Windows PowerShell).
2. Read **gradle/wrapper/gradle-wrapper.properties** to check the current target version, **-bin** vs **-all**, checksum, internal URLs, timeouts, or mirror settings.
3. Check **release notes**, Gradle runtime JDK requirements, and compatibility of critical plugins (e.g., Spring Boot, Android Gradle Plugin, Kotlin, internal plugins). Do not upgrade simply because a version is the latest.
4. Ensure the repository has important in-progress work saved in Git; perform the upgrade on a separate branch when review is needed.
5. Run a baseline check, such as **./gradlew help** and **./gradlew build**, to know what was already broken instead of blaming the upgrade.

Quick inspection at the project root:

**Linux/macOS (Bash):**

~~~bash
pwd
ls -l gradlew gradlew.bat gradle/wrapper/
cat gradle/wrapper/gradle-wrapper.properties
java -version
./gradlew --version
./gradlew help
~~~

**Windows PowerShell:**

~~~powershell
Get-Location
Get-ChildItem .\gradlew*, .\gradle\wrapper\
Get-Content .\gradle\wrapper\gradle-wrapper.properties
java -version
.\gradlew.bat --version
.\gradlew.bat help
~~~

If these commands do not yet run, fix Java, permission, path, or network issues covered in later sections before concluding the new Gradle version is incompatible.

### 3.2. Pick a Specific Version and Obtain Its Checksum

The example below uses **Gradle 9.9.0**, an officially published release. This is an **illustrative version**—only upgrade to it when your project's plugins and JDK are compatible. Store an exact version number like **9.9.0** rather than dynamically selecting **latest** so CI and workstations receive identical inputs.

Gradle provides two distribution types:

- **bin:** runtime needed for builds; smaller size, usually suitable for developers/CI.
- **all:** adds Gradle source/documentation; helpful in some IDE/debugging scenarios but heavier to download.

Check the official SHA-256 checksum at **https://gradle.org/release-checksums/**; the checksum file for the example's **bin** distribution is at:

~~~text
https://services.gradle.org/distributions/gradle-9.9.0-bin.zip.sha256
~~~

Every checksum must match the **exact version and exact distribution type**. Never use the checksum of **-all.zip** for **-bin.zip**.

**Linux/macOS (Bash; requires curl):**

~~~bash
checksum=$(curl -fsSL https://services.gradle.org/distributions/gradle-9.9.0-bin.zip.sha256)
printf '%s\n' "$checksum"
~~~

**Windows PowerShell:**

~~~powershell
$checksum = (Invoke-RestMethod -Uri 'https://services.gradle.org/distributions/gradle-9.9.0-bin.zip.sha256').Trim()
$checksum
~~~

The returned value must be a 64-character hexadecimal SHA-256 string. Cross-check against the official checksum page before using it. Trusted HTTPS access is required; if the environment cannot fetch the checksum, troubleshoot the network cause rather than guessing a string.

### 3.3. Run the `wrapper` Task Twice

From the **root project**, use the **existing** Wrapper to execute the **:wrapper** task. The colon targets the root task, which is especially helpful in multi-project builds.

**Linux/macOS (Bash, reusing the checksum variable just fetched):**

~~~bash
./gradlew :wrapper --gradle-version 9.9.0 --distribution-type bin --gradle-distribution-sha256-sum "$checksum"
./gradlew :wrapper --gradle-version 9.9.0 --distribution-type bin --gradle-distribution-sha256-sum "$checksum"
./gradlew --version
~~~

**Windows PowerShell (reusing the checksum variable just fetched):**

~~~powershell
.\gradlew.bat :wrapper --gradle-version 9.9.0 --distribution-type bin --gradle-distribution-sha256-sum $checksum
.\gradlew.bat :wrapper --gradle-version 9.9.0 --distribution-type bin --gradle-distribution-sha256-sum $checksum
.\gradlew.bat --version
~~~

**Why run it twice?**

- **Run 1:** the old Gradle version runs **:wrapper**, updating configuration to point to the new version (notably **gradle-wrapper.properties**). The Wrapper JAR/scripts may still be generated by the old Gradle.
- **Run 2:** the launcher script downloads and runs the new Gradle according to the updated config, then regenerates the Wrapper JAR and scripts using the new version's code.
- **Finally:** **--version** must show **Gradle 9.9.0** in this example, and builds/tests must pass again.

If run 1 succeeds but run 2 fails while downloading the new Gradle or hitting plugin incompatibilities, resolve that failure first. Do not mark an upgrade complete merely because **distributionUrl** changed.

On legacy projects that do not support **--gradle-distribution-sha256-sum** or have custom setups, consult the docs for the current version to pick an intermediate upgrade path. Manually editing **distributionUrl** should only be a verified recovery measure; it does not update the JAR/scripts.

### 3.4. When a Project Has No Wrapper Yet

Only to **initialize** the Wrapper, you need a Gradle CLI installed from a trusted source on one machine:

~~~bash
gradle :wrapper --gradle-version 9.9.0 --distribution-type bin
~~~

Then set **distributionSha256Sum** to the official value and re-run the **:wrapper** task using the Wrapper to synchronize the files. For projects that already have a Wrapper, you normally **do not need** to install Gradle globally or run **gradle build**.

### 3.5. Inspect Changed Files and Commit

After upgrading:

~~~bash
git status --short
git diff --check
git diff -- gradle/wrapper/gradle-wrapper.properties gradlew gradlew.bat
git ls-files -s gradlew
~~~

Review all four Wrapper files. **gradle-wrapper.jar** is binary so **git diff** usually only notes that the file changed; verify its source checksum separately. The **gradlew** script should have Git mode **100755** (executable bit set); mode **100644** means it is not recorded as executable.

When reviewing/committing, typical file scope:

~~~bash
git add gradlew gradlew.bat gradle/wrapper/gradle-wrapper.jar gradle/wrapper/gradle-wrapper.properties
git diff --cached --check
~~~

This is an example commit preparation; only commit after tests and project review policies pass. Do not accidentally commit caches or files containing passwords.

## 4. Integrity Verification and Safety During Upgrades

### 4.1. Distribution Checksum

Running the wrapper task with **--gradle-distribution-sha256-sum** writes the **distributionSha256Sum** property. The Gradle Wrapper verifies SHA-256 when downloading a distribution not yet in cache. If the checksum mismatches, the download is rejected.

Points to keep in mind:

- Checksum verification must use a value obtained from an official source independent of the downloaded ZIP.
- **distributionSha256Sum** protects the Gradle ZIP; it does **not** replace verifying the Wrapper JAR.
- For a ZIP already in cache, do not assume another Wrapper run will force re-checking all previously cached downloads. When investigating a cache-related incident, verify manually and delete only the suspected distribution after confirming the exact directory path.

### 4.2. Verifying the Wrapper JAR

The Wrapper JAR runs **before** build scripts, so treat it as executable code committed to the repository. Compare its SHA-256 against the official Wrapper JAR on **https://gradle.org/release-checksums/** or the published checksum file for that exact version.

**Linux:**

~~~bash
sha256sum gradle/wrapper/gradle-wrapper.jar
~~~

**macOS:**

~~~bash
shasum -a 256 gradle/wrapper/gradle-wrapper.jar
~~~

**Windows PowerShell:**

~~~powershell
(Get-FileHash .\gradle\wrapper\gradle-wrapper.jar -Algorithm SHA256).Hash.ToLower()
~~~

For the 9.9.0 example, the official JAR checksum is published at:

~~~text
https://services.gradle.org/distributions/gradle-9.9.0-wrapper.jar.sha256
~~~

When comparing, note that **wrapper JAR** and **distribution ZIP** are two separate artifacts with different checksums. If the JAR checksum matches an older version because **:wrapper** was only run once, run it a second time after verifying the new Gradle. If the checksum matches no trusted source, stop using that JAR and investigate where the change came from; never ignore security warnings.

## 5. Fixing Execute Permission Errors on Linux/macOS

### 5.1. Permission Denied

Example:

~~~text
$ ./gradlew --version
bash: ./gradlew: Permission denied
~~~

This error usually happens because **gradlew** lacks the execute bit, especially when a repo was created or edited via Windows, ZIP archives, or filesystems that do not preserve Unix permissions.

Check and fix inside the directory containing **gradlew**:

~~~bash
ls -l gradlew
chmod +x gradlew
./gradlew --version
~~~

Permissions should look like **-rwxr-xr-x** if project policy allows. Never use **chmod 777**: it grants unnecessary write access, creating risk for an executable script.

To make the permission persist across Git checkouts and CI, inspect the Git index:

~~~bash
git ls-files -s gradlew
git update-index --chmod=+x gradlew
git ls-files -s gradlew
~~~

The expected mode is **100755** instead of **100644**. Then commit the mode change per your repo's workflow. Running **chmod +x** on the local machine and recording the execute bit in Git are related but separate steps.

### 5.2. Avoiding Confusion with the Windows Script

- Linux/macOS: invoke **./gradlew** (in POSIX shells, **./** specifies executing a file in the current directory).
- Windows PowerShell: invoke **.\gradlew.bat**. PowerShell usually does not search the current directory if you type only the bare filename.
- Windows cmd.exe: you can invoke **gradlew.bat** directly in the project directory or via its path.

Do not run **chmod +x gradlew.bat** to troubleshoot Windows errors; **.bat** files do not rely on a Unix executable bit.

### 5.3. CRLF / `^M` Errors in Shell Scripts

Unix scripts require **LF** line endings. When **gradlew** is converted to **CRLF**, the error can appear as:

~~~text
/bin/sh^M: bad interpreter
~~~

or "No such file or directory" even though the file exists. **chmod +x** cannot fix wrong line endings.

Check with:

~~~bash
file gradlew
head -n 1 gradlew
~~~

If Git is altering line endings, **.gitattributes** conventions should keep:

~~~gitattributes
gradlew text eol=lf
gradlew.bat text eol=crlf
~~~

Once the convention is reviewed and applied, normalize **only these two scripts**:

~~~bash
git add --renormalize gradlew gradlew.bat
git diff --cached --check
~~~

Inspect the working tree contents before running; in some environments you may need to re-checkout the scripts for Git's line-ending rules to take effect. Never convert line endings across every file in the repository indiscriminately.

### 5.4. File Exists Yet Still Fails to Run

If **./gradlew** reports file not found:

1. Run **pwd** and **ls -l gradlew** to verify your current directory.
2. Check the shebang (first line) and line endings; an interpreter path containing a CR character can produce a missing-file-like error.
3. Check execute permissions on parent directories and mount policies, especially filesystems mounted **noexec**.
4. If invoking from a subproject, use the proper relative path like **../gradlew** or move to root; do not create extra Wrappers per module if the whole repo uses a single root Wrapper.

You can test **sh ./gradlew --version** to distinguish an execute-bit issue from other failures, though this invocation does **not** replace fixing permissions in Git/CI. Only run a script after verifying it comes from a trusted repo source.

## 6. Path and Java/JDK Errors

### 6.1. Which Directory Are You In?

A common mistake is running **./gradlew** in a directory that does not contain the script, or opening an IDE/terminal in the wrong working directory.

Multi-module repo example:

~~~text
repo/
├── gradlew
├── gradlew.bat
├── settings.gradle
├── gradle/wrapper/
└── service-a/
    └── build.gradle
~~~

In **repo/**:

~~~bash
./gradlew :service-a:build
~~~

Inside **repo/service-a/** you can invoke the parent script via **../gradlew**, though returning to root makes observing and handling paths clearer:

~~~bash
cd ..
./gradlew :service-a:build
~~~

Exact task/project paths depend on **settings.gradle**; **:service-a:build** works only if project **service-a** is actually included.

### 6.2. Distinguishing JAVA_HOME, PATH, GRADLE_HOME, and GRADLE_USER_HOME

| Setting | What is it for? | Signs of misconfiguration |
| --- | --- | --- |
| **JAVA_HOME** | Points to the JDK install directory used to select startup Java (unless another matching JVM selection mechanism overrides it). | "JAVA_HOME is set to an invalid directory"; Java cannot start. |
| **PATH** | Helps the shell find executables like **java** or **git**. | **java: command not found** or wrong JDK invoked. |
| **GRADLE_HOME** | Manually installed Gradle directory, if any. | Global **gradle** command runs wrong version; avoid using it instead of the Wrapper. |
| **GRADLE_USER_HOME** | Where Gradle stores user config, caches, Wrapper-downloaded distributions, and logs. | Cannot write cache, repeated downloads, or expected proxy config missing. |
| **Project root** | Directory containing **settings.gradle(.kts)**, **gradlew**, and build scripts. | Running wrong project/task or Wrapper not found. |

The default **GRADLE_USER_HOME** location is typically **~/.gradle** (Linux/macOS) or **C:\Users\<account>\.gradle** (Windows). This is not **./.gradle** inside the project; the two locations serve different purposes.

**Linux/macOS:**

~~~bash
java -version
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
printf 'GRADLE_USER_HOME=%s\n' "$GRADLE_USER_HOME"
command -v java
./gradlew --version
~~~

**Windows PowerShell:**

~~~powershell
java -version
$env:JAVA_HOME
$env:GRADLE_USER_HOME
Get-Command java
.\gradlew.bat --version
~~~

If **JAVA_HOME** is wrong, point it to the **JDK root directory**, not the **bin** folder or the **java.exe** file. Actual JDK paths differ across machines; verify the path exists before configuring the environment.

When isolating CI caches or diagnosing the current Gradle User Home, you can set a dedicated directory for the **terminal session**:

**Bash:**

~~~bash
export GRADLE_USER_HOME="$HOME/.gradle-wrapper-lab"
./gradlew --version
~~~

**PowerShell:**

~~~powershell
$env:GRADLE_USER_HOME = Join-Path $env:USERPROFILE '.gradle-wrapper-lab'
.\gradlew.bat --version
~~~

Remember that proxy settings, repositories, or credentials stored in the old **GRADLE_USER_HOME** will **not automatically carry over** to the new location. This is an environment-isolation diagnostic technique, not a reason to delete your entire existing cache.

### 6.3. Paths with Spaces or Special Characters

Windows often installs JDKs in paths containing spaces such as **Program Files**. When running a file directly by path in PowerShell, use the call operator **&** and quotes:

~~~powershell
& '.\gradlew.bat' --version
~~~

In projects whose path contains spaces, still invoke **.\gradlew.bat** after navigating to the right directory. Do not edit the Wrapper scripts manually just to "fix spaces"; Gradle-generated scripts already handle standard path cases.

### 6.4. JDK Running Gradle vs Java Toolchain

Suppose **build.gradle** contains:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

This configuration requests a **Java 17 toolchain for compilation**; it does **not downgrade** the JDK launching the new Gradle release. When seeing incompatible Java runtime or **Unsupported class file major version** errors, inspect the JDK running Gradle, the selected Gradle version, and the applied plugins. Read release notes and the compatibility matrix before making changes.

## 7. How Does the Wrapper Work Behind a Proxy?

### 7.1. Distinguishing Network Destinations

In corporate environments, destinations may include:

- **services.gradle.org**: downloads Gradle distributions per the default **distributionUrl**.
- **plugins.gradle.org** or internal plugin repositories: resolves Gradle plugins.
- **repo.maven.apache.org** or internal Maven repositories: downloads Java dependencies.
- **Corporate-managed mirrors**: serves Gradle or dependencies over the internal network.

A proxy may allow internal repositories while blocking the public Internet. Hence **./gradlew --version** can succeed because the distribution is cached while **./gradlew build** fails fetching dependencies; or conversely, the build cannot even start because the distribution is not yet downloaded.

### 7.2. Configuring HTTP/HTTPS Proxies via JVM System Properties

Gradle uses **JVM system properties** to configure proxies. For personal settings, place them in:

~~~text
Linux/macOS: ~/.gradle/gradle.properties
Windows:     %USERPROFILE%\.gradle\gradle.properties
~~~

If **GRADLE_USER_HOME** is customized, use the **gradle.properties** inside that directory.

Example configuration **without usernames or passwords**; **proxy.example.org** is an illustrative domain to replace with the proxy address provided by your network:

~~~properties
systemProp.http.proxyHost=proxy.example.org
systemProp.http.proxyPort=8080

systemProp.https.proxyHost=proxy.example.org
systemProp.https.proxyPort=8080

systemProp.http.nonProxyHosts=localhost|127.*|*.internal.example.org
~~~

Explanation:

- **http.proxyHost / http.proxyPort** apply to HTTP connections through the proxy.
- **https.proxyHost / https.proxyPort** apply to HTTPS connections through the proxy.
- **http.nonProxyHosts** lists hosts allowed to connect directly, separated by **|**; Gradle documentation uses this property for HTTPS examples as well. Adjust the list to match actual network policy.
- Port **8080** is only an example. Actual proxies may use a different port; do not guess the port from the destination URL using HTTPS.

Configuration in **user home** applies per user, keeping personal proxies and secrets out of the source repo. In multi-project Gradle builds, **systemProp.*** entries declared in the root project's **gradle.properties** are evaluated according to Gradle's rules; subproject **gradle.properties** files are not a reliable place for global proxy settings.

Shell variables **HTTP_PROXY**, **HTTPS_PROXY**, or **NO_PROXY** are not guaranteed to be read by the Wrapper/Gradle the way **curl** or browsers read them. When curl works while Gradle times out, check **JVM proxy properties** and the active Java environment rather than only shell environment variables.

### 7.3. Authenticated Proxies

If the proxy requires a username/password, the relevant JVM properties are **http.proxyUser**, **http.proxyPassword**, **https.proxyUser**, and **https.proxyPassword**; NTLM proxies may additionally require a domain per Gradle/JDK networking docs.

Never write proxy passwords directly into committed **gradle.properties**, Wrapper scripts, public URLs, or build logs. Even user-home files carry risk if readable by others; use an organization-supported credential mechanism, restrict file permissions, and avoid printing secrets to terminals/logs.

**Proxy authentication** is distinct from **distribution server authentication**:

- A proxy requires authentication to forward outbound requests.
- An internal server hosting the Gradle ZIP may require Basic/Bearer authentication **after** connecting through the proxy.

The Gradle Wrapper supports server authentication properties such as **gradle.wrapperUser**, **gradle.wrapperPassword**, or hostname-scoped tokens. When needed, configure them for the **exact trusted host**, use HTTPS, and avoid embedding usernames/passwords in **distributionUrl** committed to Git. Confusing these two authentication layers often results in a properly configured proxy still failing with HTTP 401.

### 7.4. Timeouts, Retries, and Internal Mirrors

On slow connections, the Wrapper supports configuring timeouts and retry counts. Example in **gradle/wrapper/gradle-wrapper.properties** (illustrating keys; existing URL/checksum properties must still be retained):

~~~properties
networkTimeout=30000
retries=3
retryBackOffMs=1000
~~~

**networkTimeout** is in milliseconds. **retries=3** enables retrying retryable failures when downloading the Gradle distribution; **retryBackOffMs** is the initial wait interval. These settings do **not** fix HTTP 407, wrong credentials, missing trust certificates, or HTTP 404 URLs.

If your organization operates an internal Gradle mirror, the **:wrapper** task accepts **--gradle-distribution-url** to set the internally hosted ZIP URL. Use only approved HTTPS URLs with matching checksums, and ensure the server supports required authentication/HEAD requests per policy. Never rename distributions or mix checksums from different ZIPs.

**--offline** is not a workaround to "bypass a proxy": if the Gradle distribution or required dependencies are not already cached, offline mode cannot produce those files.

### 7.5. TLS and Certificates

Errors such as:

~~~text
PKIX path building failed
unable to find valid certification path to requested target
~~~

usually involve the Java truststore or TLS certificates presented by a corporate proxy/gateway. Verify the certificate chain, the active JDK, and corporate-issued CAs; if needed, import trusted CAs via IT procedures and use the truststore for the right JVM.

Never resolve TLS errors by disabling certificate checks, switching to unencrypted HTTP, or accepting JARs/ZIPs from unknown sources. **curl** succeeding does not guarantee the JVM truststore shares the same CAs or network configuration.

## 8. Runnable Lab: Verifying the Wrapper After an Upgrade

The goal is to use a tiny Java 17 project to clearly observe the **Wrapper launching the right version**, Java tasks running, and the program executing. You need a JDK compatible with the chosen Gradle version and a Java 17 toolchain installed or available via a configured resolver.

### 8.1. Structure

~~~text
wrapper-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/gradle-wrapper.jar
├── gradle/wrapper/gradle-wrapper.properties
└── src/main/java/example/WrapperDemo.java
~~~

Wrapper files can be generated with **gradle :wrapper** on a machine with Gradle installed, then upgraded per section 3. The source files are as follows.

**settings.gradle**

~~~groovy
rootProject.name = 'wrapper-lab'
~~~

**build.gradle**

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

**src/main/java/example/WrapperDemo.java**

~~~java
package example;

public final class WrapperDemo {
    private WrapperDemo() {
    }

    public static void main(String[] args) {
        System.out.println("Gradle Wrapper OK");
    }
}
~~~

The Java class and file share the same name; package **example** matches directory **src/main/java/example/**. The program uses only the Java standard library and requires no external dependencies.

### 8.2. Running with the Wrapper

**Linux/macOS:**

~~~bash
./gradlew --version
./gradlew clean build
java -cp build/classes/java/main example.WrapperDemo
~~~

**Windows PowerShell:**

~~~powershell
.\gradlew.bat --version
.\gradlew.bat clean build
java -cp .\build\classes\java\main example.WrapperDemo
~~~

Exact stdout **of the Java program**:

~~~text
Gradle Wrapper OK
~~~

Gradle will print additional task logs, build times, and cache status that vary by environment. Expect **./gradlew --version** to display the configured version and **build** to end with **BUILD SUCCESSFUL**; do not hardcode fixed task counts or durations. The **java -cp** command runs after a successful build; with JDK 17 or higher, the example class runs as shown above.

You can compile and run directly with the JDK without Gradle to cross-check the Java portion:

~~~bash
javac -d out src/main/java/example/WrapperDemo.java
java -cp out example.WrapperDemo
~~~

Stdout remains **Gradle Wrapper OK**. Running this proves the Java code is valid; it does **not** verify Gradle distribution downloading, plugin configuration, or build tasks, so Wrapper testing must still use **./gradlew**.

### 8.3. Three Observable Scenarios

1. **First run on a clean machine:** the Wrapper needs to download the Gradle ZIP so download logs appear; Gradle then compiles the program.
2. **Second run with valid cache:** the Wrapper can reuse the cached Gradle distribution, and Java tasks may be reported as **UP-TO-DATE**; this is normal.
3. **Linux CI reports Permission denied:** inspect **gradlew** file mode **100755** and **LF** line endings in Git rather than modifying **WrapperDemo.java**.

## 9. Symptom-Based Diagnostic Table

| Symptom | Error layer to check first | How to verify/resolve |
| --- | --- | --- |
| **./gradlew: Permission denied** | Unix execute bit / filesystem | **ls -l gradlew**, **chmod +x gradlew**, **git ls-files -s gradlew**; check **noexec** mount if needed. |
| **/bin/sh^M: bad interpreter** | CRLF on shell script | Check **file gradlew**, keep **gradlew** as LF via **.gitattributes**. |
| **gradlew: command not found** | Shell / path | Run from root using **./gradlew**, not the bare name in POSIX shells. |
| **'.\gradlew.bat' is not recognized** | Wrong directory, missing file, or Windows invocation syntax | **Get-Location**, **Get-ChildItem .\gradlew***, then invoke **.\gradlew.bat**. |
| **Could not find or load main class org.gradle.wrapper.GradleWrapperMain** | Missing/corrupted **gradle-wrapper.jar** or broken bootstrap classpath | Check JAR in Git and official checksum; restore from trusted source or regenerate with a suitable Gradle CLI. |
| **JAVA_HOME is set to an invalid directory** | JDK path | Check **JAVA_HOME**, JDK root, **java -version**, and actual Java binary path. |
| **Gradle requires Java ... / Unsupported class file major version** | Gradle/JDK/plugin incompatibility | Check new Gradle's JDK requirement, plugins, and toolchain; pick compatible versions. |
| **Read timed out / Connect timed out** | Network, DNS, firewall, proxy, server | Distinguish distribution download vs dependency download; check host/port/proxy; timeout/retry only help slow networks. |
| **HTTP 407 Proxy Authentication Required** | Proxy authentication | Verify proxy host/port, access rights, and proxy credential setup; do not edit Maven repositories instead of proxy settings. |
| **HTTP 401 Unauthorized** | Server/repository authentication | Identify which URL rejected access: Gradle distribution server or Maven/plugin repo; configure credentials for the exact host. |
| **PKIX path building failed** | TLS / JVM truststore | Inspect proxy CA certificates, JDK, and truststore; never disable TLS verification. |
| **HTTP 404 downloading Gradle ZIP** | Wrong version, distribution URL, or mirror | Check exact **-bin/-all** name, HTTPS URL, and that the version exists. |
| **Checksum verification failed** | ZIP checksum mismatch, corrupt download, or altered artifact | Stop and check official checksum against URL/version; inspect cache/mirror; never disable verification to continue. |
| **Could not resolve dependencies/plugin** | Repository/plugin management, post-bootstrap network | Wrapper already started; check **repositories**, **pluginManagement**, proxy, and repository credentials. |
| **Access denied to .gradle/cache** | Write permissions, file lock, antivirus, or user profile | Inspect **GRADLE_USER_HOME**, account permissions, and locking processes; restrict fixes to the failing path. |

### 9.1. Investigation Order to Avoid Fixing the Wrong Layer

~~~text
1. Found the right gradlew / gradlew.bat script?
      |
      +-- No: fix working directory / path / missing files.
      |
      v
2. Script launches the JVM?
      |
      +-- No: execute permission, CRLF, JAVA_HOME/JDK.
      |
      v
3. Wrapper downloads/launches the right Gradle distribution?
      |
      +-- No: distributionUrl, checksum, DNS/proxy/TLS/cache.
      |
      v
4. Gradle configures the project?
      |
      +-- No: plugin compatibility, settings/build script,
      |       plugin repository, runtime JDK.
      |
      v
5. Gradle runs compile/test/build?
      |
      +-- No: toolchain, dependency repository, tests/source.
      |
      v
6. Runs exact Gradle version and all quality gates pass.
~~~

Layering is especially helpful with long logs. Look at the **first root-cause error line** and the URL being fetched: a Wrapper launcher failure differs from a failure after Gradle has started and begun configuring the project.

## 10. Recovering from a Failed Upgrade Without Breaking Cache

If an upgrade fails, identify the **last successful milestone**: (1) before editing properties, (2) after the first `:wrapper` run, (3) after the Wrapper downloaded the new Gradle, or (4) after plugins/build executed.

Appropriate recovery steps:

1. Keep sufficient error logs to distinguish permission, Java, network, and plugin compatibility errors.
2. If compatibility is not yet met, revert to the **reviewed and version-controlled** Wrapper files per your repo's Git workflow. If unrelated personal edits exist in the same files, preserve/separate them before reverting; avoid blanket reset commands that discard work.
3. Re-run **Wrapper --version** and **help/build** on the last known-working version to confirm the baseline is truly restored.
4. If a multi-step upgrade is needed because Gradle/plugins are very old, pick verified intermediate supported versions and test each step.
5. If a cached ZIP is suspected to be corrupt, locate the exact distribution directory under **GRADLE_USER_HOME/wrapper/dists/** and remove only the broken entry after verifying the actual path. Do not delete the entire **~/.gradle** or **build/** directory arbitrarily to mask root causes.

**Useful Git signal:** an upgrade commit that modifies only **gradle-wrapper.properties** without updating **gradle-wrapper.jar** likely ran **:wrapper** only once. Do not immediately conclude the build is broken; synchronize properly with the second run and verify checksums before merging.

## 11. Completion Checklist for Developers and CI

| Check gate | Passing condition |
| --- | --- |
| **Version** | Wrapper reports target version; **distributionUrl** is an approved URL with the right **-bin/-all** type. |
| **Integrity** | **distributionSha256Sum** matches ZIP; **gradle-wrapper.jar** verified against official checksum/source. |
| **Files in Git** | **gradlew**, **gradlew.bat**, Wrapper JAR, and properties all present; **gradlew** mode **100755**, LF line endings. |
| **Cross-platform execution** | Linux/macOS invokes **./gradlew**, Windows invokes **.\gradlew.bat**; paths and permissions are valid. |
| **Java** | JDK running Gradle meets new version requirements; compilation toolchains suit modules. |
| **Networking** | Distribution, plugins, and dependencies are reachable via proxy/mirror with properly scoped TLS and credentials. |
| **Quality** | Baseline and build/tests passed after upgrade; plugin compatibility issues resolved. |
| **Review** | Diff of all four files checked, no leaked secrets, no committed caches; CI uses the same Wrapper. |

In CI, use the Wrapper checked out from the exact commit being built, verify the Wrapper JAR checksum via a supported mechanism, install a suitable JDK, and run quality gates. A pipeline **must not** rely on whatever global Gradle happens to be preinstalled on the runner.

## 12. Review Questions and Practice Exercise

**Q1.** Is changing **distributionUrl** from an old version to a new one enough to consider the entire Wrapper upgraded?

**Q2.** **gradlew.bat** works on Windows, while Linux hits **Permission denied**. Should you edit Java source code, upgrade Gradle, or check something else first?

**Q3.** The proxy is already exported in **HTTPS_PROXY**, yet the Wrapper still times out. Why should you check **systemProp.https.proxyHost**?

**Q4.** **./gradlew --version** succeeds, while **./gradlew build** fails on dependency resolution. Which layer is failing?

**Q5.** When encountering a ZIP checksum error, why shouldn't you disable SHA-256 verification just to let the build pass?

**Suggested answers:**

1. **No.** Run **:wrapper** a second time with the new Gradle, verify all JAR/script/properties files, and run the build.
2. Check the **gradlew** executable bit on the filesystem and in Git (**100755**), along with **LF** line endings.
3. Gradle/Wrapper uses JVM proxy settings; shell variables understood by curl/browsers are not guaranteed to be used by Java.
4. Distribution/bootstrap succeeded; inspect networking, proxy, repositories, or credentials during dependency/plugin resolution.
5. Checksums detect wrong, corrupted, or untrusted ZIPs; verify the version, source, and cache before executing the artifact.

**Practice exercise:** create the **wrapper-lab** project, set up the Wrapper, upgrade one version compatible with your JDK and plugins, verify **./gradlew --version**, run **build**, check the Git execute bit, then describe what changes between the two **:wrapper** runs and where user-level proxy settings belong. Try diagnosing per section 9 in an environment without Internet access: distinguish "Gradle ZIP not yet downloaded" from "Gradle launched but dependencies are missing".

## 13. Official Documentation

- [Gradle Wrapper — adding, using, and upgrading](https://docs.gradle.org/current/userguide/gradle_wrapper.html)
- [Wrapper Basics — Wrapper files](https://docs.gradle.org/current/userguide/gradle_wrapper_basics.html)
- [Networking with Gradle — configuring HTTP/HTTPS proxies](https://docs.gradle.org/current/userguide/networking.html)
- [Build Environment Configuration — properties, JAVA_HOME, and GRADLE_USER_HOME](https://docs.gradle.org/current/userguide/build_environment.html)
- [Gradle-managed Directories and Caches](https://docs.gradle.org/current/userguide/directory_layout.html)
- [Gradle Best Practices for Security](https://docs.gradle.org/current/userguide/best_practices_security.html)
- [Gradle Release Checksums](https://gradle.org/release-checksums/)

A high-quality Wrapper upgrade is **deliberate, verifiable, cross-platform, and reversible**. Understanding the boundaries among scripts, JDK, Gradle distribution, repositories, and proxies helps you fix the exact root cause and keep builds stable from laptops to CI.
