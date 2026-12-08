# Troubleshooting Network, Proxy, or JDK Errors During Maven Wrapper Startup

Maven Wrapper (`mvnw` on Linux/macOS, `mvnw.cmd` on Windows) lets a project run with **a pinned Maven version for the project**, even when users have not installed Maven globally. On the first run, the Wrapper may need to download bootstrap tooling and the Maven distribution over the network, extract them to cache, and only then launch Maven using Java. Consequently, many "Wrapper won't run" errors happen **before Maven ever processes `pom.xml` or project dependencies**.

This article guides you through isolating the failing stage, checking network/proxy/TLS connectivity, selecting a compatible JDK, handling cache issues, and verifying results on Windows, Linux, macOS, or CI environments. The commands below run from the **project root directory**, where `mvnw` and `.mvn/wrapper/maven-wrapper.properties` live.

## 1. What Stages Does the Wrapper Go Through on Startup?

1. **Script execution:** the shell or Windows runs `./mvnw` or `.\mvnw.cmd`. The script must exist, have execute permissions, and locate required download/Java utilities.
2. **Wrapper bootstrap:** depending on the Wrapper type, scripts use `curl`, `wget`, PowerShell, or Java; some types download `maven-wrapper.jar`, while others do not use this JAR.
3. **Downloading the Maven distribution:** the Wrapper reads `distributionUrl` in `.mvn/wrapper/maven-wrapper.properties`, checks cache for the pinned Maven version, and downloads the ZIP if absent.
4. **Extracting and launching Maven:** the Maven distribution is extracted (usually into `~/.m2/wrapper/dists`) and Maven starts using the environment's Java.
5. **Maven executing goals:** only now does Maven resolve plugins/dependencies from repositories per POM, settings, mirrors, proxies, etc., and execute the build.

Key point: **the proxy used to download the Maven ZIP may differ from the proxy Maven uses to download dependencies once started**. Do not start by editing `settings.xml` if the failure happens while the script is downloading Maven itself.

| Log indicator | Stage to check first | Typical cause |
| --- | --- | --- |
| `./mvnw: Permission denied` | Script | Missing executable bit on Unix |
| `curl: (6) Could not resolve host` | File download | DNS, mistyped hostname, proxy |
| `Connection timed out` | File download | Firewall, proxy, routing, or unresponsive target |
| HTTP `407 Proxy Authentication Required` | Download via proxy | Proxy requires authentication |
| HTTP `401`, `403`, or `404` | URL/file download | Missing permissions or incorrect distribution path |
| `PKIX path building failed` / `SSLHandshakeException` | HTTPS via Java | JDK does not trust certificate or TLS negotiation error |
| `curl: (60) SSL certificate problem` | HTTPS via curl | curl/OS CA bundle does not trust certificate |
| `JAVA_HOME is not defined correctly` | Java/Maven runtime | Variable points to the wrong JDK directory |
| `UnsupportedClassVersionError` | Loading Java classes | Java runtime is too old for the executed bytecode |
| `ZipException` / extraction failure | Maven distribution/cache | Partial/corrupt ZIP download or insufficient disk space |

## 2. Identifying the Project's Maven Version and Wrapper Type

Minimal structure typically looks like:

```text
project/
├── mvnw
├── mvnw.cmd
├── .mvn/
│   └── wrapper/
│       └── maven-wrapper.properties
└── pom.xml
```

Example configuration:

```properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
```

This is an example URL to a specific Maven version, **not a requirement that every project use 3.9.9**. Keep the Maven version required by your project; if the download source is an internal repository, use the URL approved by your organization. `distributionUrl` points to a **Maven distribution ZIP**, not an individual dependency or plugin.

Inspect files and contents on Linux/macOS:

```bash
pwd
ls -la mvnw .mvn/wrapper
cat .mvn/wrapper/maven-wrapper.properties
```

In Windows PowerShell:

```powershell
Get-Location
Get-Item .\mvnw.cmd
Get-ChildItem .mvn/wrapper
Get-Content .mvn/wrapper/maven-wrapper.properties
```

Wrapper types supported by Apache Maven:

- **`only-script`:** script downloads Maven directly via `curl`/`wget` (Unix) or PowerShell (Windows), without `maven-wrapper.jar`. This is the default in modern Wrapper versions.
- **`script`:** script may download and run `maven-wrapper.jar` before fetching Maven.
- **`bin`:** bootstrap JAR is already included at `.mvn/wrapper/maven-wrapper.jar`.
- **`source`:** may compile `MavenWrapperDownloader.java` to download the JAR when needed, requiring an appropriate `javac` tool.

**Not seeing `maven-wrapper.jar` is not necessarily an error.** With `only-script`, omitting the JAR is intentional. Read the script and identify the Wrapper type/version instead of downloading a JAR from an unknown source. If a project uses `script` or `bin` and reports `Could not find or load main class org.apache.maven.wrapper.MavenWrapperMain`, then inspect the JAR and classpath.

## 3. Gathering Initial Diagnostics Without Changing Configuration

### Linux/macOS

```bash
java -version
javac -version
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
command -v java
command -v curl
command -v wget
MVNW_VERBOSE=true ./mvnw --version
```

`java -version` typically prints to stderr; by itself this does not indicate command failure. Having only one of `curl` or `wget` available can still suffice for `only-script`. `MVNW_VERBOSE=true` asks the Wrapper to print extra diagnostic details if supported by that Wrapper version.

If you encounter `Permission denied` and the file belongs to a trusted repository:

```bash
chmod +x mvnw
./mvnw --version
```

Preserve the executable bit in Git so Unix machines/CI run consistently. If you see `/bin/sh^M: bad interpreter` or `$'\r': command not found`, check whether the script was converted to CRLF line endings; Unix requires LF.

### Windows PowerShell

```powershell
java -version
javac -version
$env:JAVA_HOME
Get-Command java
$env:MVNW_VERBOSE = "true"
.\mvnw.cmd --version
```

PowerShell uses `.\mvnw.cmd` for the current script. If `java -version` looks right yet Maven Wrapper still picks a different Java, check `JAVA_HOME` because the script may prioritize the JDK from that variable. Do not rely solely on `mvn --version`: that invokes globally installed Maven, whose version and output can differ from the project's `mvnw`.

When sharing logs, redact URLs containing tokens, proxy credentials, and sensitive paths. Keep only error codes, stage names, HTTP statuses, and Java/Maven versions needed for diagnosis.

## 4. Resolving DNS, Timeout, HTTP, and Wrong Distribution URL Issues

Before editing a configuration file, verify the actual `distributionUrl`:

1. Is the domain/hostname spelled correctly and resolvable in the current network?
2. Does the URL point to an existing ZIP file matching the project's Maven version?
3. Is the machine/CI allowed outbound HTTPS connections, or must traffic go through a proxy or internal mirror?
4. Is there an HTTP redirect to another domain blocked by a firewall?
5. Are there partial downloads, disk-space limits, or cache write-permission errors?

You can test a sample public Maven URL with a tool close to the actual downloader:

```bash
# Linux/macOS: -L follows redirects; -I sends HEAD
curl -I -L --connect-timeout 10 "https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip"
```

```powershell
# PowerShell: call curl.exe to avoid PowerShell alias confusion
curl.exe -I -L --connect-timeout 10 "https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip"
```

Substitute the real `distributionUrl` when checking your project. Not every server supports HTTP `HEAD`: if you receive 405, test with a GET request or an organization-approved tool. A successful `curl` result still **does not prove the Java/PowerShell downloader shares the same proxy/truststore**.

Handling per error code:

- **DNS resolution failure:** fix the hostname/URL if mistyped; check VPN, DNS, or proxy configuration. Unrelated to dependency versions in `pom.xml`.
- **Timeout / connection refused:** check firewall, routing, proxy host/port, and CI outbound policies; if a proxy is mandatory, direct connections will fail.
- **407:** proxy requires authentication; handle via authorized credential mechanisms rather than placing plaintext passwords on the command line.
- **401/403:** target server rejects the request; verify account, access rights, token, and path; avoid tight retry loops.
- **404:** distribution missing at URL; verify version, ZIP filename, and repository.
- **Extraction failure:** check write permissions, disk space, and checksum; see the cache section below.

Do not switch HTTPS to HTTP, disable certificate verification, or download files from untrusted sites as a "quick fix" for network issues.

## 5. Configuring Proxy to Match the Download Tool

### 5.1. Script-based Wrapper using curl/wget

In many environments, `curl` or `wget` reads proxy settings from environment variables. Example using an **illustrative** proxy address:

```bash
# Linux/macOS, in the current shell
export HTTPS_PROXY=http://proxy.example.org:8080
export HTTP_PROXY=http://proxy.example.org:8080
MVNW_VERBOSE=true ./mvnw --version
```

Windows PowerShell:

```powershell
$env:HTTPS_PROXY = "http://proxy.example.org:8080"
$env:HTTP_PROXY = "http://proxy.example.org:8080"
$env:MVNW_VERBOSE = "true"
.\mvnw.cmd --version
```

This example applies once the proxy has been confirmed by administrators. **Proxy variables are not honored identically by every downloader:** `curl`, `wget`, PowerShell, and Java have separate configuration mechanisms; on Windows, PowerShell scripts may be governed by system proxy settings. Confirm which tool actually performs the download and re-test directly with that tool.

On enterprise networks, you can use an internal **Maven repository manager** and point `distributionUrl` to the corresponding Maven ZIP file. Some Maven Wrapper versions also support `MVNW_REPOURL` to redirect requests to a repository manager; verify the guide and behavior for your exact Wrapper version. Do not assume mirrors declared in Maven's `settings.xml` are automatically used by the `curl`/PowerShell downloader during bootstrap.

### 5.2. Java-based downloader

If the download error stack trace mentions `java.net` or `javax.net.ssl`, Java supports these system properties:

- `https.proxyHost`, `https.proxyPort` for HTTPS;
- `http.proxyHost`, `http.proxyPort` for HTTP;
- `http.nonProxyHosts` for hosts bypassing the proxy, also respected by Java HTTPS.

Example configuring **JVM processes** in the current shell:

```bash
export JAVA_TOOL_OPTIONS="-Dhttps.proxyHost=proxy.example.org -Dhttps.proxyPort=8080"
./mvnw --version
```

```powershell
$env:JAVA_TOOL_OPTIONS = "-Dhttps.proxyHost=proxy.example.org -Dhttps.proxyPort=8080"
.\mvnw.cmd --version
```

`JAVA_TOOL_OPTIONS` affects every JVM launched in the session; verify and unset it once diagnosis is complete. These properties **do not make curl/wget/PowerShell route through the Java proxy**. If the proxy requires NTLM, Kerberos, PAC, or specialized authentication, consult network administrators; setting host/port alone may not be enough.

### 5.3. Once Maven has started: proxy in settings.xml

If `./mvnw --version` succeeds yet builds fail when downloading dependencies/plugins, Maven typically uses configuration in the user's `~/.m2/settings.xml` (Windows: in the user's `.m2` directory). Example XML proxy configuration:

```xml
<settings>
  <proxies>
    <proxy>
      <id>corp-proxy</id>
      <active>true</active>
      <protocol>http</protocol>
      <host>proxy.example.org</host>
      <port>8080</port>
      <nonProxyHosts>localhost|*.example.org</nonProxyHosts>
    </proxy>
  </proxies>
</settings>
```

`nonProxyHosts` uses `|` as separator and supports wildcards. Proxy usernames/passwords, if required, must be stored via organization-approved mechanisms with proper file permissions—**never commit secrets** to Git.

**Distinction:** `settings.xml` serves Maven Resolver, plugins, and dependencies after bootstrap. It does not automatically make the Maven distribution download script's proxy work, especially for `only-script` Wrappers. When failures happen before Maven prints version output, return to Sections 5.1/5.2.

## 6. TLS, SSLHandshakeException, and Enterprise Certificates

Corporate environments may use TLS-inspecting proxies that re-sign certificates with an **internal CA**. A browser may trust this CA while the Java JDK or `curl` on the same machine does not. Thus, "the browser opens the URL" is not enough to assume the Wrapper's Maven download will succeed.

### 6.1. Java reports PKIX or SSLHandshakeException

When encountering `PKIX path building failed`, `SSLHandshakeException`, or `unable to find valid certification path`:

1. Identify whether the failing downloader is the Java Wrapper or the already-started Maven runtime.
2. Check `JAVA_HOME` and `java -version` to see **which JDK** supplies the truststore; machines with multiple JDKs can have different CA stores.
3. Inspect the server certificate, hostname, system clock, and whether a proxy performs TLS inspection.
4. Obtain the **administrator-verified** root/intermediate CA and configure the OS/JDK truststore or a custom truststore per organizational policy.
5. Re-run `mvnw --version`; if this succeeds yet builds still fail TLS, diagnose the other repository at the Maven stage.

Java supports `javax.net.ssl.trustStore` and `javax.net.ssl.trustStoreType`. Syntax example with a **valid, pre-provided truststore**:

```bash
export JAVA_TOOL_OPTIONS="-Djavax.net.ssl.trustStore=/opt/corp/certs/truststore.p12 -Djavax.net.ssl.trustStoreType=PKCS12"
./mvnw --version
```

The path is illustrative only: the file must exist, contain the trusted CA chain, and be unlocked properly if password-protected. When using a custom truststore, avoid inadvertently dropping needed public CAs. Never import certificates from unverified sources.

### 6.2. Curl/PowerShell reports certificate verify failed

`curl: (60) SSL certificate problem` or OS certificate verification errors usually must be addressed in **that downloader's trust store**. Modifying the Java truststore does not fix `curl` by default. Follow your organization's CA administration instructions, avoiding:

- `curl -k` / `--insecure`;
- disabling SSL validation or skipping checksum verification;
- changing distribution URLs to `http://` to bypass TLS.

## 7. Java and JDK: Choosing the Right Runtime for Maven

Maven Wrapper downloads the **Maven distribution**, yet does not automatically install the right JDK for the environment. Distinguish:

- **Java to run Maven Core**: the JDK executing the Maven command; Maven versions have minimum Java requirements.
- **Java to bootstrap the Wrapper**: `source` may need `javac`, and JAR-based types need a runtime compatible with the JAR's bytecode.
- **Java to compile the application**: depends on `maven.compiler.release` or Maven Toolchains; does not necessarily match Maven's runtime Java.

Compatibility reference points:

| Maven / Wrapper | Requirement to know |
| --- | --- |
| Maven 3.9.x | Runs with JDK 8 or higher |
| Maven 4.x | Runs with JDK 17 or higher |
| Wrapper `source` | Requires `javac` to compile the helper when needed |
| Project sets `maven.compiler.release=17` | Needs a JDK/toolchain with a Java 17 compiler; this is not a Maven version |

If you hit `JAVA_HOME is not defined correctly`, `java: command not found`, or `UnsupportedClassVersionError`, verify **the Java actually used by the script**. Temporary setup example on Linux/macOS:

```bash
export JAVA_HOME=/opt/jdk-17
export PATH="$JAVA_HOME/bin:$PATH"
"$JAVA_HOME/bin/java" -version
"$JAVA_HOME/bin/javac" -version
./mvnw --version
```

Windows PowerShell example:

```powershell
$env:JAVA_HOME = "C:\Program Files\Java\jdk-17"
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
& "$env:JAVA_HOME\bin\java.exe" -version
& "$env:JAVA_HOME\bin\javac.exe" -version
.\mvnw.cmd --version
```

Both JDK paths in the examples are **hypothetical** and must be replaced with where your JDK is actually installed. `JAVA_HOME` points to the **JDK root directory**, not `bin` or the `java` binary. On Windows, do not include quotation marks as part of the variable's stored value.

`UnsupportedClassVersionError` means the Java runtime cannot read classes compiled for a newer release. For example, **major version 61 = Java 17**; **major version 52 = Java 8**. Check which class was rejected: it could belong to the Wrapper bootstrap, Maven Core, a plugin, or the application itself. Do not blindly change `maven.compiler.release` simply because you see this error before Maven starts.

In CI, run `java -version` **before** `./mvnw --version` to spot runners using a different JDK than developer machines. When running Maven 4, the runner must provide at least JDK 17; upgrading the Maven distribution without upgrading the Java image causes startup failures.

## 8. Cache, Corrupted ZIP Files, and Checksums

Maven Wrapper usually stores distributions under `~/.m2/wrapper/dists`, or a path governed by `MAVEN_USER_HOME`. This directory is **separate** from the dependency cache `~/.m2/repository`.

If extraction fails, the ZIP file is empty/corrupted, or a download is interrupted:

1. Confirm the exact Maven distribution version and URL required by the project.
2. Check disk space, cache directory write permissions, and whether the file downloaded completely.
3. Verify the SHA-256 checksum from a trusted source if declared by the project.
4. Once you have proven the cached copy of **one specific version** is corrupted, clear only that specific version's cache entry per system rules and re-download from a trusted URL; do not wipe all of `~/.m2`.
5. For internet-restricted CI, pre-populate the verified distribution in cache or serve the Maven ZIP from an internal repository.

Maven Wrapper supports `distributionSha256Sum` for the Maven distribution; types with a Wrapper JAR can use `wrapperSha256Sum`. These must be real SHA-256 values, never fabricated or disabled to bypass errors.

Note on offline mode: `mvn -o`/`--offline` only affects Maven when resolving artifacts **after Maven starts**; it cannot create a missing Maven distribution for the Wrapper. CI caching of `wrapper/dists` reduces repeated downloads, though cache integrity must be safeguarded.

## 9. Two Stage-by-Stage Diagnostic Examples

### Example A — browser opens URL, Wrapper still reports PKIX

- **Symptom:** `.\mvnw.cmd --version` fails with `SSLHandshakeException`; the browser opens the URL normally.
- **Deduction:** the downloader uses a different certificate store than the browser, or Java has incorrect proxy/truststore settings.
- **Action:** inspect Wrapper type, logs, `JAVA_HOME`/`java -version`, and the certificate chain through the proxy.
- **Resolution:** add the **verified** enterprise CA to the appropriate truststore or switch to a managed internal URL; re-run `.\mvnw.cmd --version`.
- **Do not apply:** disabling SSL, lowering security, or editing POM dependencies.

### Example B — local machine succeeds, CI uses too old a Java version

- **Symptom:** `./mvnw --version` works locally, while the CI runner reports `UnsupportedClassVersionError` after the project pins Maven 4.
- **Deduction:** the runner may be on JDK 8/11, whereas Maven 4 requires JDK 17 or higher.
- **Action:** print `java -version` and `JAVA_HOME` before running the Wrapper, and inspect `distributionUrl`.
- **Resolution:** select a compatible JDK/runtime on the runner; re-verify `./mvnw --version` before running `./mvnw verify`.
- **Do not apply:** changing only `maven.compiler.release` (that is the compilation Java target).

## 10. Checklist to Confirm the Issue Is Resolved

Proceed in order so stages are not confused:

1. **Scripts:** `mvnw`/`mvnw.cmd` and `.mvn/wrapper/maven-wrapper.properties` exist; shell and execute permissions are right.
2. **Java:** `java -version`, `javac -version` when needed, `JAVA_HOME`, and `PATH` meet Maven runtime requirements.
3. **Download:** `distributionUrl` is valid; the download tool has working DNS, network, proxy, and trusted CAs; no insecure SSL flags used.
4. **Cache:** distribution is complete, extractable with proper permissions, and matches pinned checksums if configured.
5. **Wrapper:** `./mvnw --version` on Unix or `.\mvnw.cmd --version` on Windows prints the actual Maven and Java versions running.
6. **Build:** only then run `./mvnw -B verify` (Windows: `.\mvnw.cmd -B verify`) to check plugins, dependencies, and repositories.

If step 5 succeeds while step 6 reports `Could not resolve dependencies` or `PluginResolutionException`, examine `settings.xml`, mirrors, credentials, Maven cache, and repositories. That error is **post-bootstrap** and must be handled separately from Wrapper Maven download failures.

## Official Documentation

- [Apache Maven Wrapper — Wrapper types, downloading distribution, environment variables, checksums](https://maven.apache.org/tools/wrapper/)
- [Apache Maven — proxy in settings.xml](https://maven.apache.org/guides/mini/guide-proxies.html)
- [Apache Maven — installation guide and JDK requirements](https://maven.apache.org/install.html)
- [Apache Maven — migrating to Maven 4](https://maven.apache.org/guides/mini/guide-migration-to-mvn4.html)
- [Oracle Java — Networking Properties](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/doc-files/net-properties.html)
- [Oracle Java — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html)
