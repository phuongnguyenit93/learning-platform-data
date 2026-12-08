# Native Libraries, OpenSSL, and Version Support Matrix

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish Apache Portable Runtime (APR), Tomcat Native (tcnative), OpenSSL, and JSSE.
- Explain how Tomcat uses native libraries to provide TLS via OpenSSL.
- Distinguish legacy APR/native Connectors from NIO/NIO2 Connectors using OpenSSL via Tomcat Native 2.x.
- Cross-check Tomcat branches, Tomcat Native branches, Java versions, and connector capabilities before installation.
- Recognize key changes across Tomcat 9.0, 9.1, 10.1, and 11.0 regarding APR/native.
- Install, configure, verify, and update native libraries on Linux and Windows.
- Diagnose library loading failures, CPU architecture mismatches, missing dependencies, OpenSSL initialization errors, and incompatible TLS configs.

## 2. Four commonly confused components

When people say Tomcat uses OpenSSL or a native library, four distinct concepts must be separated:

| Component | Role |
|---|---|
| APR (Apache Portable Runtime) | C library providing a consistent interface for OS capabilities such as sockets, polling, and native operations |
| Tomcat Native (tcnative) | JNI integration layer enabling Tomcat to invoke native libraries; depending on branch, it may integrate APR and OpenSSL or provide only the OpenSSL integration needed by NIO/NIO2 |
| OpenSSL | Cryptography and TLS library handling handshakes, ciphers, certificates, and encryption operations |
| JSSE | Java's TLS API and implementation; Tomcat can use JSSE by default without installing Tomcat Native |

APR is not OpenSSL. Tomcat Native is not a Tomcat release either. OpenSSL does not replace the entire servlet container. They are separate component layers with distinct roles.

~~~mermaid
flowchart TD
    TOMCAT[Apache Tomcat]
    CONNECTOR[HTTP NIO / NIO2 Connector]
    APRCONNECTOR[APR / Native Connector legacy]
    JSSE[Java JSSE]
    NATIVE[Tomcat Native JNI]
    APR[APR library]
    OPENSSL[OpenSSL library]
    TOMCAT --> CONNECTOR
    TOMCAT --> APRCONNECTOR
    CONNECTOR --> JSSE
    CONNECTOR --> NATIVE
    NATIVE --> OPENSSL
    APRCONNECTOR --> NATIVE
    NATIVE --> APR
    NATIVE --> OPENSSL
~~~

This diagram shows the integration branches conceptually. Actual combinations depend on the Tomcat and Tomcat Native versions. Specifically, Tomcat Native 2.x retains OpenSSL integration for NIO/NIO2; it does not provide APR HTTP/AJP Connectors like the Native 1.3 branch used with Tomcat 9.0.

## 3. Why does Tomcat use native libraries?

Tomcat runs on the JVM and can handle HTTP and HTTPS entirely with Java components. NIO and NIO2 Connectors can use Java's JSSE for TLS. This is the simplest option because it requires no extra native libraries and avoids managing ABI or C/C++ dependencies outside the JVM.

Tomcat Native offers an additional path to use OpenSSL. OpenSSL may offer different cipher suites, cryptographic policies, hardware acceleration compatibility, or performance characteristics compared to the JVM's JSSE provider. Actual results depend on CPU, OS, Java version, OpenSSL version, TLS configuration, and workload pattern; never assume OpenSSL is always faster than JSSE.

In older Tomcat generations, APR also provided a dedicated Connector type using native sockets/polling and OpenSSL. The APR Connector architecture has been phased down and removed in newer Tomcat branches. Therefore, when reading older docs, distinguish guidance for the APR Connector from current guidance for NIO/NIO2 + OpenSSL.

### 3.1. Benefits and trade-offs

| Aspect | Pure-Java JSSE | NIO/NIO2 + OpenSSL via Native |
|---|---|---|
| Installation | Included with the Java runtime | Requires compatible native libraries and OS dependencies |
| TLS provider | JVM's JSSE provider | OpenSSL integrated via JNI |
| Cryptographic updates | Follows Java/provider patches | Must also manage OpenSSL and Tomcat Native versions |
| Architecture dependency | Primarily depends on Java runtime | Depends on OS, CPU architecture, ABI, and native libraries |
| Certificate config | JSSE style, typically using keystores | Can use OpenSSL style with PEM files; can also use JSSE style depending on implementation |
| Performance | Depends on JVM and provider | May have advantages in some workloads; must benchmark on real systems |
| Operations | Fewer moving parts | Requires inventory, patching, verifying load paths, and version compatibility |

Native libraries are not mandatory to enable HTTPS. If JSSE meets security and load requirements, keeping a pure-Java configuration reduces operational complexity.

## 4. Three ways to deploy TLS on Tomcat

### 4.1. NIO/NIO2 using JSSE

NIO and NIO2 Connectors can use Java's JSSE. This is the common default when Tomcat has no OpenSSL implementation enabled.

Example:

~~~xml
<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8443"
    SSLEnabled="true">
    <SSLHostConfig>
        <Certificate
            certificateKeystoreFile="${catalina.base}/conf/server.p12"
            certificateKeystorePassword="replace-with-secret"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

This example uses JSSE-style configuration with a PKCS12 keystore. The password is illustrative; in real environments, obtain secrets from an appropriate secret management mechanism and restrict keystore file read permissions.

### 4.2. NIO/NIO2 using OpenSSL via Tomcat Native

With Native installed and loaded cleanly, Tomcat can use the OpenSSL implementation for NIO/NIO2. You can specify the implementation explicitly:

~~~xml
<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8443"
    SSLEnabled="true"
    sslImplementationName="org.apache.tomcat.util.net.openssl.OpenSSLImplementation">
    <SSLHostConfig>
        <Certificate
            certificateKeyFile="${catalina.base}/conf/tls/server.key"
            certificateFile="${catalina.base}/conf/tls/server.crt"
            certificateChainFile="${catalina.base}/conf/tls/chain.crt"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

This uses OpenSSL-style configuration with PEM files. Do not mix JSSE keystore attributes and OpenSSL PEM file attributes within the same `SSLHostConfig`/`Certificate`. Verify exact TLS configuration against the HTTP Connector Configuration Reference for your version.

Tomcat can also auto-select an implementation when using the generic `HTTP/1.1` protocol. If predictable behavior across environments is required, declare `protocol` and `sslImplementationName` explicitly, then verify the active implementation in logs.

### 4.3. Tomcat 11 using OpenSSL via Java FFM

Tomcat 11 adds an OpenSSL implementation using Java's Foreign Function and Memory API (FFM). This uses OpenSSL from Java without needing Tomcat Native JNI, provided the Java runtime supports FFM as required by Tomcat—currently Java 25 or later.

Example:

~~~xml
<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8443"
    SSLEnabled="true"
    sslImplementationName="org.apache.tomcat.util.net.openssl.panama.OpenSSLImplementation">
    <SSLHostConfig>
        <Certificate
            certificateKeyFile="${catalina.base}/conf/tls/server.key"
            certificateFile="${catalina.base}/conf/tls/server.crt"
            certificateChainFile="${catalina.base}/conf/tls/chain.crt"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

You can register `OpenSSLLifecycleListener` at the `Server` level to enable FFM OpenSSL across Connectors instead of specifying the implementation on every Connector:

~~~xml
<Listener className="org.apache.catalina.core.OpenSSLLifecycleListener" />
~~~

OpenSSL FFM is an option specific to Tomcat 11 and Java 25+. Do not apply this example to Tomcat 9 or 10.1. When using Tomcat Native, the corresponding implementation class and listener are `OpenSSLImplementation` and `AprLifecycleListener`.

## 5. How do Native 1.3 and Native 2.0 differ?

The two Native branches have different support scopes:

| Characteristic | Tomcat Native 1.3.x | Tomcat Native 2.0.x |
|---|---|---|
| Historical scope | APR and broader native integration | Focused on OpenSSL integration with NIO/NIO2 |
| APR HTTP/HTTPS Connector | Available in compatible Tomcats, notably Tomcat 9.0 | Not provided |
| APR AJP Connector | Available in compatible Tomcats, notably Tomcat 9.0 | Not provided |
| NIO/NIO2 + OpenSSL | Usable | Primary support goal |
| Tomcat 10.1/11 | Supports Native layer needed for OpenSSL; no APR Connector | Supports OpenSSL for NIO/NIO2 |
| Upgrade direction | 1.3.x branch has an announced end-of-support date | Current branch for long-term OpenSSL integration |

Native 2.0 is not a drop-in feature-equivalent upgrade for the APR Connector. If an application declares `Http11AprProtocol` or APR AJP, swapping only the library file to Native 2.0 will not keep the old Connector running. You must migrate to NIO/NIO2 Connectors, or NIO AJP if AJP is still genuinely needed.

### 5.1. Native 1.3.x

Native 1.3.x provides JNI bindings for APR and OpenSSL. With Tomcat 9.0, it can be used for APR HTTP/HTTPS/AJP Connectors as well as OpenSSL integration with NIO/NIO2.

Native 1.3.x still receives releases in 2026, yet Apache announced end of support for the 1.3.x branch on 2027-03-31. After that date, bugs affecting only 1.3.x are unlikely to be fixed and security reports will no longer be triaged on that branch. New systems should therefore avoid long-term dependencies on the APR Connector.

### 5.2. Native 2.0.x

Native 2.0.x retains what Tomcat needs to use OpenSSL with NIO and NIO2 Connectors. This branch does not provide APR HTTP/AJP Connectors.

Building Native 2.0 still requires the APR library, OpenSSL libraries, and JDK headers per the official build instructions. That does not mean Tomcat 10.1/11 runs an APR Connector; build dependencies of the library and the Connector types supported by Tomcat are two separate questions.

### 5.3. Do not confuse the Native version with the OpenSSL version

A log output like:

~~~text
Loaded Apache Tomcat Native library [2.0.17] using APR version [1.7.6].
OpenSSL successfully initialized [OpenSSL 3.x.y ...]
~~~

contains at least three distinct pieces of information:

- `2.0.17` is the Tomcat Native version.
- `1.7.6` is the APR version reported in the native environment.
- `3.x.y` is the OpenSSL version actually initialized.

You cannot deduce the OpenSSL version solely from Tomcat Native's version number. Nor can you assume Tomcat is running an APR Connector simply because logs state APR or Tomcat Native was loaded.

## 6. Support matrix by Tomcat branch

The milestones below reflect Apache documentation as of 2026-11-28. Re-check migration guides and changelogs for your exact patch release before deploying, as minimum Native requirements can increase in newer releases.

| Tomcat branch | Minimum Java | Native and TLS support | APR HTTP/AJP Connector |
|---|---:|---|---|
| 9.0.x | Java 8 | Native 1.3.x or 2.0.x; starting with Tomcat 9.0.114 requires minimum Native 1.3.4 or 2.0.12 | Present in 9.0 branch; in transition and requires a migration-off plan |
| 9.1.x | Per branch release requirements | Expected to continue NIO/NIO2 + OpenSSL via Native 2.0.x | Not present |
| 10.1.x | Java 11 | Native 1.3.x or 2.0.x; starting with Tomcat 10.1.51 requires minimum Native 1.3.4 or 2.0.12 | Removed |
| 11.0.x | Java 17 | Native 1.3.x or 2.0.x; starting with Tomcat 11.0.16 requires minimum Native 1.3.4 or 2.0.12. Adds OpenSSL FFM on Java 25+ | Not present |

Tomcat 10.1 removed the APR Connector starting around 10.1.0-M5. Tomcat 11 inherits this state. Tomcat 9.1 was announced by Apache as the successor branch after 9.0 reaches end of support; APR/native HTTP, HTTPS, and AJP Connectors will not be present in 9.1. NIO/NIO2 + OpenSSL via Native 2.0 remains supported.

### 6.1. Minimum Native support milestones

Published migration guide milestones:

| Tomcat branch | Version enforcing minimum | Minimum Native 1.3.x | Minimum Native 2.0.x |
|---|---|---:|---:|
| 9.0.x | 9.0.114 | 1.3.4 | 2.0.12 |
| 10.1.x | 10.1.51 | 1.3.4 | 2.0.12 |
| 11.0.x | 11.0.16 | 1.3.4 | 2.0.12 |

These are published minimums starting from those versions. For older versions, consult the migration guide for that exact version. A minimum version does not necessarily equal the current recommended release; use a stable, supported Native release compatible with your deployed Tomcat version.

### 6.2. Native 1.3.x support status

Apache announced end of support for Native 1.3.x on 2027-03-31. Tomcat 9.0.x shares the same end-of-support date. These are two separate lifecycle milestones that overlap when operating the APR Connector.

Tomcat 9.1 is expected to continue supporting Native 2.0.x for NIO/NIO2 + OpenSSL, while dropping Native 1.3.x and having no APR Connector. If you currently run APR Connectors on Tomcat 9.0, plan migration before upgrading branches.

## 7. Selection matrix by need

| Need | Option to evaluate |
|---|---|
| Just need HTTPS, no special OpenSSL requirement | NIO/NIO2 + JSSE |
| Need OpenSSL while keeping NIO/NIO2 | Tomcat Native 2.0.x + OpenSSL |
| Running Tomcat 11 on Java 25+ and want to avoid JNI | Tomcat 11 OpenSSL FFM |
| Legacy Tomcat 9.0 using APR Connector | Plan migration to NIO/NIO2; choose JSSE or Native 2.0 for OpenSSL |
| Planning upgrade from Tomcat 9.0 to 10.1/11 | Remove APR Connector config, move to NIO/NIO2, and review TLS attributes |
| Want to use AJP | Prefer NIO AJP if genuinely needed; do not depend on APR AJP Connector |

If TLS terminates at a reverse proxy or load balancer, Tomcat behind it may only need internal HTTP. In that case, you do not need to install OpenSSL or Tomcat Native on Tomcat; configure forwarded headers accurately and secure the proxy-to-Tomcat path per your security architecture.

## 8. Installing Tomcat Native on Linux

### 8.1. Checking dependencies

To build Native 2.0, Apache docs require the APR library, OpenSSL libraries, and a JDK. On Debian/Ubuntu, package names typically look like:

~~~sh
sudo apt-get update
sudo apt-get install build-essential libapr1-dev libssl-dev openjdk-17-jdk
~~~

On RPM-based systems, equivalent packages typically look like:

~~~sh
sudo dnf install gcc make apr-devel openssl-devel java-17-openjdk-devel
~~~

Choose a JDK matching your build environment and Tomcat. Package names vary across distributions and repositories. Before building, check the installed APR/OpenSSL versions and matching development headers.

### 8.2. Building the library

Tomcat binary distributions may include the source archive `tomcat-native.tar.gz` in the `bin` directory. After extracting, run `configure` with the appropriate JDK, APR, and OpenSSL paths:

~~~sh
./configure \
  --with-apr=/usr/bin/apr-1-config \
  --with-java-home=/usr/lib/jvm/java-17-openjdk \
  --with-ssl=yes \
  --prefix=/opt/apache-tomcat

make
sudo make install
~~~

This is an example for Native 2.0 on Linux. Adjust `JAVA_HOME`, `apr-1-config`, and `CATALINA_HOME` paths for your host. `configure` can auto-detect several standard install paths; run `./configure --help` to review options for your source archive.

Libraries are typically installed under `CATALINA_HOME/lib`. Do not copy a binary built on another host without verifying compatible ABI, libc, OpenSSL, APR, JDK headers, and CPU architecture.

### 8.3. Loader path

If the dynamic loader cannot locate the shared library, add the directory containing Native to `LD_LIBRARY_PATH` in the service environment:

~~~sh
export LD_LIBRARY_PATH="$LD_LIBRARY_PATH:$CATALINA_HOME/lib"
~~~

In production, prefer explicit linker cache configuration or service environment settings rather than exporting globals for every process. On Linux systems using `ldconfig`, declare the library path in a linker config file and run `ldconfig` per OS policy.

Verify dependencies:

~~~sh
ldd "$CATALINA_HOME/lib/libtcnative-2.so"
file "$CATALINA_HOME/lib/libtcnative-2.so"
~~~

If `ldd` reports `not found`, install or point to the missing runtime library. Never create fake symlinks from one OpenSSL version to another library name just to bypass loader errors; ABIs may be incompatible.

## 9. Installing on Windows

Tomcat Native provides Windows binaries for `tcnative-2`. The DLL must match the architecture of the JVM running Tomcat:

- 64-bit JVM requires 64-bit DLL.
- 32-bit JVM requires 32-bit DLL.
- Dependent DLLs such as OpenSSL and APR must be present and compatible if the distribution uses shared libraries.

Native 2.0 documentation instructs placing `tcnative-2.dll` in `CATALINA_HOME/bin` or adding the library directory to `PATH`. Some Windows packages are statically linked and bundle APR/OpenSSL inside the DLL; production environments with independent library patching requirements should consider shared-DLL packages so native components can be updated per security bulletins.

Check JVM architecture:

~~~powershell
java -XshowSettings:properties -version 2>&1 |
    Select-String 'os.arch|java.home'
~~~

Check DLL location:

~~~powershell
Get-ChildItem -Path $env:CATALINA_HOME -Filter 'tcnative-2.dll' -Recurse
where.exe tcnative-2.dll
~~~

If Visual Studio Build Tools are installed, `dumpbin /DEPENDENTS` can inspect dependent DLLs. When errors appear only under a Windows service, inspect the service process's `PATH`; the administrator's interactive terminal `PATH` does not necessarily match the service's `PATH`.

## 10. Configuring the listener and Connector

### 10.1. AprLifecycleListener for Tomcat Native

Tomcat uses `AprLifecycleListener` to initialize and manage Native integration. Configuration in `server.xml` can look like:

~~~xml
<Listener className="org.apache.catalina.core.AprLifecycleListener" />
~~~

This listener allows Tomcat to load the Native library if found and compatible. However, the presence of this listener does not mean Tomcat is using an APR Connector. On Tomcat 10.1 and 11, Native is used for OpenSSL with NIO/NIO2.

### 10.2. Selecting the OpenSSL implementation for NIO

Example NIO HTTPS Connector using OpenSSL:

~~~xml
<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8443"
    SSLEnabled="true"
    sslImplementationName="org.apache.tomcat.util.net.openssl.OpenSSLImplementation">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeyFile="${catalina.base}/conf/tls/server.key"
            certificateFile="${catalina.base}/conf/tls/server.crt"
            certificateChainFile="${catalina.base}/conf/tls/chain.crt"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

The NIO2 Connector can use the same OpenSSL implementation if supported by your Tomcat version and configured with the corresponding protocol. Consult the SSL/TLS and HTTP Connector documentation for your active branch.

### 10.3. Legacy APR Connector on Tomcat 9.0

On older Tomcat 9.0 systems using the APR Connector, configs may contain:

~~~xml
<Connector
    protocol="org.apache.coyote.http11.Http11AprProtocol"
    port="8443"
    SSLEnabled="true"
    scheme="https"
    secure="true"
    SSLCertificateFile="${catalina.base}/conf/tls/server.crt"
    SSLCertificateKeyFile="${catalina.base}/conf/tls/server.key" />
~~~

This is a legacy configuration to recognize when reading older systems, not a template for Tomcat 10.1/11. When migrating to NIO/NIO2 + OpenSSL, use proper `SSLHostConfig` attributes and the OpenSSL configuration style supported by the target version's docs.

## 11. Verifying Native and OpenSSL loaded

Do not conclude success merely because `.so` or `.dll` files exist on disk. Verify from startup logs and the live Connector.

### 11.1. Startup logs

When Native loads and OpenSSL initializes successfully, logs typically contain lines like:

~~~text
Loaded Apache Tomcat Native library [2.0.x] using APR version [1.7.x].
OpenSSL successfully initialized [OpenSSL 3.x.y ...]
~~~

Exact versions will differ. If logs show only a warning that Native was not found while Tomcat continues starting, the Connector may have fallen back to default JSSE. That may be completely valid if intended; if OpenSSL is mandatory, treat it as a deployment failure.

### 11.2. Version scripts

Modern Tomcat releases include `version.sh` on Linux and `version.bat` on Windows to display runtime version details, including Tomcat, APR, Native, and OpenSSL if detected. Examples:

~~~sh
"$CATALINA_HOME/bin/version.sh"
~~~

~~~bat
"%CATALINA_HOME%\bin\version.bat"
~~~

Exact output varies by version. Some versions warn if the Native version is incompatible or below minimum requirements.

### 11.3. Testing TLS from a client

Test handshake and SNI:

~~~sh
openssl s_client -connect example.com:8443 -servername example.com -tls1_2
openssl s_client -connect example.com:8443 -servername example.com -tls1_3
~~~

Test HTTP response:

~~~sh
curl -vk https://example.com:8443/
~~~

Do not use `-k` in final production certificate verification checks because it skips trust chain and hostname verification. After initial checks, re-run without `-k` using proper CA trust.

## 12. Comparing TLS providers and certificate configs

JSSE and OpenSSL can use different certificate configuration styles:

| Implementation | Example key/certificate source | Notes |
|---|---|---|
| JSSE | JKS, PKCS12, or PKCS11 keystore | `certificateKeystoreFile` and `certificateKeystorePassword` attributes |
| OpenSSL | PEM private key, certificate, and chain | `certificateKeyFile`, `certificateFile`, and `certificateChainFile` attributes |
| OpenSSL FFM on Tomcat 11 | PEM following OpenSSL configuration style | Requires Java 25+ and the OpenSSL FFM implementation |

Do not mix attributes from both styles inside the same `Certificate`/`SSLHostConfig`. Decide on the implementation first, then use its matching configuration.

OpenSSL and JSSE can also differ in cipher lists, protocols, providers, and cryptographic policies. Do not copy cipher configurations from another host without verifying OpenSSL version, Java security properties, FIPS policy, and client compatibility.

## 13. Upgrading and migrating away from the APR Connector

If currently running Tomcat 9.0 with APR HTTP/HTTPS/AJP Connectors, plan a migration:

1. Inventory declared Connectors and active protocol classes.
2. Document APR-specific attributes such as certificate files, SSL protocols, client authentication, socket options, and AJP settings.
3. Choose NIO/NIO2 + JSSE or NIO/NIO2 + OpenSSL via Native 2.0.
4. Migrate TLS config to the `SSLHostConfig`/`Certificate` structure using the matching JSSE or OpenSSL style.
5. If using AJP, evaluate whether AJP is still needed; if so, use the NIO AJP Connector on a supported branch.
6. Install the Native version and dependencies matching the target Tomcat branch's minimum version.
7. Test TLS handshakes, SNI, certificate chains, client certificates, ciphers, HTTP/2 if enabled, and AJP if retained.
8. Run benchmarks and load tests before deploying to production.
9. Roll out node by node, monitor logs and metrics, and keep a rollback plan.

Tomcat 10.1 removed the APR Connector; Tomcat 11 has no APR Connector. Tomcat 9.1 has also been announced without APR/native HTTP, HTTPS, and AJP Connectors. Migrating off the APR Connector should therefore be treated as architectural work during branch upgrades, not merely updating a DLL/SO.

## 14. Maintaining and securing native libraries

Native libraries run in the same process as the JVM. Memory corruption, ABI bugs, or vulnerabilities in OpenSSL can affect the entire Tomcat process. Maintenance must manage Tomcat, Tomcat Native, APR, and OpenSSL together.

- Track security advisories for Apache Tomcat Native, Apache Tomcat, and OpenSSL.
- Keep Native and OpenSSL updated per the minimum/compatibility requirements of your Tomcat branch.
- For statically linked Windows DLLs, deploy updated DLL packages whenever the bundled OpenSSL requires patching.
- For shared libraries, identify the exact runtime libraries loaded by the service process; update packages and restart per procedure.
- Never replace native libraries while Tomcat is running expecting the JVM to reload the new version.
- Record checksums, binary provenance, compiler versions, CPU architecture, and dependencies.
- Keep reproducible builds or use official OS/Apache packages.
- Test on staging before updating production.
- Do not enable FIPS mode or specialized OpenSSL providers without verifying certification requirements and matching configuration.

## 15. Troubleshooting

| Symptom | Possible cause | What to check |
|---|---|---|
| Tomcat reports Native not found | Wrong directory, wrong filename, library missing from loader path | Check `CATALINA_HOME/lib`, `bin`, `LD_LIBRARY_PATH`, or `PATH` |
| `UnsatisfiedLinkError` | Architecture mismatch, missing native dependency, or incompatible ABI | Check x86/x64, `ldd`, `dumpbin /DEPENDENTS`, and library versions |
| Native loads but OpenSSL fails to initialize | Incompatible OpenSSL runtime, missing symbols, or provider error | Read `AprLifecycleListener` logs, verify OpenSSL runtime and build options |
| HTTPS Connector runs without using OpenSSL | Auto-selection picked JSSE or `sslImplementationName` misconfigured | Check logs and declare implementation explicitly |
| `SSLHostConfig` reports invalid attribute | Mixed JSSE and OpenSSL styles or attributes from another version | Cross-check HTTP Connector Reference for the exact branch |
| APR Connector fails to start on Tomcat 10.1/11 | Connector has been removed | Switch to NIO/NIO2; choose JSSE or OpenSSL |
| Native 2.0 does not work with `Http11AprProtocol` | Native 2.0 does not provide the APR Connector | Use NIO/NIO2 Connector with OpenSSL or JSSE |
| Newer Tomcat patch warns Native is too old | Native version is below the branch minimum | Read migration guide and upgrade Native to a compatible version |
| TLS handshake fails | Incompatible certificate chain, hostname/SNI, protocol, or cipher | Use `openssl s_client`, check chain, SNI, TLS version, and server logs |
| Works on Linux/terminal but fails as Windows service | Service `PATH` differs from terminal, wrong DLL architecture, or missing dependent DLL | Check service environment, executable path, and dependencies |
| Errors appear only after upgrading OpenSSL | Changed default ciphers/providers or API changes | Read release notes, test ciphers, certificates, and client compatibility |

When investigating, record exact versions of Tomcat, Java, Native, APR, OpenSSL, OS, and CPU architecture. A single error message is often insufficient to pinpoint the incompatible component.

## 16. Examples of choosing configs by version

### Scenario A: Existing Tomcat 9.0 using APR HTTPS

The system declares `Http11AprProtocol` and Native 1.3.x. It can continue operating while the branch remains supported, yet needs a migration plan to NIO/NIO2. To keep OpenSSL, choose Native 2.0.x and test the new TLS config. Without an OpenSSL-specific requirement, NIO + JSSE has fewer dependencies.

### Scenario B: New Tomcat 10.1 or 11 deployment

Do not declare `Http11AprProtocol`. Choose NIO or NIO2. Use JSSE if it satisfies security policy; if OpenSSL is required, use Native 2.0.x. On Tomcat 11 running Java 25+, evaluate OpenSSL FFM to avoid JNI after verifying OS and OpenSSL library compatibility.

### Scenario C: TLS terminates at a reverse proxy

If a reverse proxy already handles certificates, TLS handshakes, and cipher policies, Tomcat behind it may only need an HTTP Connector on a protected internal network. Do not install Native just to "have OpenSSL" if Tomcat does not perform TLS. Configure proxy metadata accurately and secure the proxy-to-Tomcat link.

## 17. Production deployment checklist

- Identify the active Tomcat branch and Java runtime.
- Identify whether Connectors are NIO, NIO2, or legacy APR.
- Decide whether TLS terminates at Tomcat or a reverse proxy.
- Select JSSE, Native/OpenSSL, or OpenSSL FFM per version.
- Verify the minimum Native version for the Tomcat patch release.
- Verify Native 1.3.x remains within support if still in use.
- Check APR, OpenSSL, JDK headers, and CPU architecture before building/installing.
- Verify library paths and SO/DLL dependencies.
- Use the right listener and `sslImplementationName`.
- Never mix JSSE attributes with OpenSSL attributes.
- Test certificate chain, SNI, TLS 1.2/1.3, ciphers, and client certificates if applicable.
- Confirm logs verify the intended TLS implementation loaded.
- Update Native/OpenSSL per security advisories.
- Plan migration off APR Connectors to NIO/NIO2 when upgrading branches.
- Benchmark realistic loads and prepare a rollback plan.

## 18. Conclusion

Tomcat can handle TLS using pure-Java JSSE or OpenSSL. Tomcat Native acts as the JNI bridge to native libraries; APR is a runtime portability library, while OpenSSL is the cryptography/TLS library. Distinguish Native 1.3 from Native 2.0 because their Connector scopes differ: Native 1.3 still supports APR Connectors on compatible Tomcat versions, whereas Native 2.0 focuses on OpenSSL for NIO/NIO2.

Tomcat 10.1 and 11 removed the APR Connector; Tomcat 9.1 will also omit APR/native HTTP, HTTPS, and AJP Connectors. Tomcat 11 further adds the OpenSSL FFM option on Java 25+. Library choices must align with Tomcat branch, Java version, Native minimum, OpenSSL runtime, OS, and active Connectors. After installation, verify from startup logs and TLS handshakes rather than relying on library files merely existing on disk.

## 19. Official references

- Apache Tomcat - Which Version Do I Want?: https://tomcat.apache.org/whichversion.html
- Apache Tomcat Native 2.0 documentation: https://tomcat.apache.org/native-doc/
- Apache Tomcat Native 1.3 documentation: https://tomcat.apache.org/native-1.3-doc/
- End of support for Tomcat Native 1.3.x: https://tomcat.apache.org/tomcat-native-1.3.x-eos.html
- End of support for Tomcat 9.0.x: https://tomcat.apache.org/tomcat-9.0.x-eos.html
- Tomcat 9.0 migration guide: https://tomcat.apache.org/migration-9.html
- Tomcat 10.1 migration guide: https://tomcat.apache.org/migration-10.1.html
- Tomcat 11.0 migration guide: https://tomcat.apache.org/migration-11.0.html
- Tomcat 11.0 SSL/TLS Configuration How-To: https://tomcat.apache.org/tomcat-11.0-doc/ssl-howto.html
- Tomcat 11.0 APR/Native guide: https://tomcat.apache.org/tomcat-11.0-doc/apr.html
- Tomcat 10.1 APR/Native guide: https://tomcat.apache.org/tomcat-10.1-doc/apr.html
