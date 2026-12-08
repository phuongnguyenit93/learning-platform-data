# Proxies, TLS Certificates, and Network Resource Access

A Java build process frequently needs network access to download Gradle or Maven, plugins, libraries, version metadata, and other resources from repositories. In enterprise networks, these connections may need to go through a proxy, use authentication credentials, or trust organization-issued certificates. If the build environment is not configured properly, a project may compile normally on one machine yet fail when downloading dependencies on another machine or in CI.

This lesson explains how to identify network connections made during a build, configure proxies, handle TLS certificates, access private repositories, and diagnose common errors. Examples focus on Java with Maven and Gradle; similar principles apply to other build tools.

## 1. When Do Build Tools Need Network Access?

A single build command can initiate multiple distinct network connections. For example:

- **Wrapper distribution:** Gradle Wrapper or Maven Wrapper may need to download the build tool distribution before running the project.
- **Plugins:** Maven and Gradle may download plugins used for compilation, quality checks, packaging, or deployment.
- **Dependencies:** the tool downloads libraries required by source code or plugins.
- **Repository metadata:** the tool reads metadata to resolve versions, variants, checksums, and artifact locations.
- **Additional resources:** build scripts, schemas, configuration files, or internal services may be accessed over HTTP or HTTPS.

Therefore, network errors do not necessarily happen during source compilation. A build can fail before project configuration completes, while downloading plugins, or when a dependency is requested only by a specific task.

You can visualize the path of a request as follows:

~~~text
Gradle / Maven / Wrapper
          |
          v
  DNS and network config
          |
          v
   Proxy (if required)
          |
          v
 Repository / HTTPS server
          |
          v
TLS and certificate validation
          |
          v
 Repository authentication
          |
          v
Download metadata, plugins, or JARs
~~~

Each layer can produce a distinct category of errors. For example, DNS errors happen before connecting to a proxy or server; 407 errors typically relate to proxy authentication; certificate errors occur during the TLS handshake; 401 or 403 errors usually relate to resource access permissions.

## 2. Identifying the Exact Java Environment Running the Build

Before modifying proxy or certificate settings, identify which Java the build process is using. A certificate trusted by one JDK is not necessarily trusted by another JDK.

Check Java in the terminal:

~~~text
java -version
javac -version
~~~

For Maven:

~~~text
mvn -version
~~~

For Gradle Wrapper:

~~~text
./gradlew --version
~~~

On Windows, use the corresponding wrapper file:

~~~powershell
.\gradlew.bat --version
~~~

The version output typically shows the JVM or Java home the tool is using. If Maven or Gradle runs on a different JDK than the one you normally invoke from the terminal, configure proxy and truststore settings for that exact JVM.

Also distinguish the **JVM running the build** from the **Java toolchain used to compile the project**. For instance, Gradle may run on JDK 21 while using a JDK 17 toolchain to compile source code. Network connections for downloading dependencies and certificate verification are normally performed by the JVM running Gradle; changing the compiler toolchain does not automatically change the truststore of the JVM running the build.

## 3. What Is a Proxy and When Is It Needed?

A proxy is an intermediary server that receives network requests from your machine and forwards them to the destination. Organizations may require all Internet connections to route through a proxy to control access, log traffic, or enforce security policies.

You may encounter several configuration styles:

- **HTTP proxy:** a proxy receiving HTTP requests and usually supporting the CONNECT tunnel to reach HTTPS servers.
- **HTTPS proxy:** the connection from the client to the proxy itself also uses TLS; this differs from accessing an HTTPS site through an HTTP proxy.
- **Authenticated proxy:** users must supply an account or credentials provided by network administrators.
- **Internal proxies and exceptions:** certain internal addresses are accessed directly, bypassing the proxy.

Do not guess proxy addresses or ports. Obtain the configuration from network administrators or development environment documentation. Values such as **proxy.example.com** and **8080** in examples are purely illustrative.

### Proxy Environment Variables

Many command-line tools and networking libraries read environment variables:

~~~text
HTTP_PROXY
HTTPS_PROXY
NO_PROXY
~~~

Some environments also use the lowercase equivalents. However, not every Java component or build tool version automatically reads these variables. Java typically uses system properties such as **http.proxyHost** and **https.proxyHost**; Maven and Gradle have their own configuration mechanisms.

Therefore, if a web browser can reach the Internet while Gradle or Maven cannot download dependencies, do not assume a proxy is configured for every application. Check the configuration used by the build process itself.

## 4. Configuring a Proxy for Maven

Maven stores user configuration in the **settings.xml** file, usually located at:

~~~text
Windows: %USERPROFILE%\.m2\settings.xml
macOS/Linux: ~/.m2/settings.xml
~~~

Proxies can be configured in the **proxies** section:

~~~xml
<settings>
  <proxies>
    <proxy>
      <id>company-proxy</id>
      <active>true</active>
      <protocol>http</protocol>
      <host>proxy.example.com</host>
      <port>8080</port>
      <username>PROXY_USERNAME</username>
      <password>PROXY_PASSWORD</password>
      <nonProxyHosts>localhost|127.*|*.internal.example.com</nonProxyHosts>
    </proxy>
  </proxies>
</settings>
~~~

Meaning of the fields:

- **id:** identifier name for the proxy configuration.
- **active:** enables or disables the proxy configuration.
- **protocol:** protocol Maven uses to connect to the proxy. For an HTTP proxy supporting CONNECT, the value is usually **http**, even when the destination is an HTTPS URL.
- **host** and **port:** proxy host and port.
- **username** and **password:** proxy credentials if the proxy requires authentication.
- **nonProxyHosts:** hosts accessed directly. Patterns are separated by the pipe character (**|**).

Username and password are not always needed. If the proxy does not require authentication, omit those two elements. The **nonProxyHosts** list must follow organizational network policy; do not add internal domains to the exception list if administrators require routing through the proxy.

Maven can also use mirrors to redirect repository requests to an internal server. For example, an organization may provide a mirror for Maven Central to cache or govern dependencies:

~~~xml
<settings>
  <mirrors>
    <mirror>
      <id>company-mirror</id>
      <mirrorOf>central</mirrorOf>
      <url>https://repo.example.com/maven-central</url>
    </mirror>
  </mirrors>
</settings>
~~~

If the organization requires all repositories to route through a mirror, administrators may configure a broader mirror scope. Use the exact URL and **mirrorOf** value provided by the organization; misconfiguration can prevent Maven from finding artifacts even when the proxy works.

Proxies and mirrors solve two different problems: a proxy controls the network route, whereas a mirror changes which repository Maven contacts.

## 5. Configuring a Proxy for Gradle

Gradle typically receives HTTP/HTTPS proxy settings via JVM system properties. They can be declared in the user-directory **gradle.properties** file:

~~~text
Windows: %USERPROFILE%\.gradle\gradle.properties
macOS/Linux: ~/.gradle/gradle.properties
~~~

Example:

~~~properties
systemProp.http.proxyHost=proxy.example.com
systemProp.http.proxyPort=8080
systemProp.https.proxyHost=proxy.example.com
systemProp.https.proxyPort=8080
systemProp.http.nonProxyHosts=localhost|127.*|*.internal.example.com
~~~

The properties above declare proxies for HTTP and HTTPS connections. If the proxy requires authentication, Gradle/JVM also supports properties such as:

~~~properties
systemProp.http.proxyUser=PROXY_USERNAME
systemProp.http.proxyPassword=PROXY_PASSWORD
~~~

Account details must be managed as secrets. Do not commit passwords to the repository. Personal settings can go in Gradle user home, or CI pipelines can supply values from a secret store. If using a proxy with specialized authentication mechanisms, check the authentication method supported by the proxy and administrator instructions; not all enterprise authentication schemes work with basic username/password properties.

A **gradle.properties** file in the project directory can be shared with source code, while the file in Gradle user home is better suited for developer-machine-specific configuration. System properties in project configuration must also follow Gradle placement rules; in multi-module projects, prefer shared settings in the root project or user home.

### Note About Gradle Wrapper

Gradle Wrapper may download the Gradle distribution before Gradle reads and executes project configuration. Therefore, proxy settings placed only in build scripts or configuration read after Gradle starts may not be enough to download the Wrapper distribution itself.

When the Wrapper cannot download the distribution, configure proxy properties for the JVM launching the Wrapper, such as via the **JAVA_TOOL_OPTIONS** or **GRADLE_OPTS** environment variables provided by the environment. Example setting only host and port:

~~~text
-Dhttps.proxyHost=proxy.example.com -Dhttps.proxyPort=8080
~~~

Once the Wrapper downloads Gradle, settings in Gradle user home can be used for subsequent requests in the build. With Maven Wrapper, similarly check the Maven distribution download step and the JVM configuration used by the Wrapper process; `settings.xml` takes effect only after Maven starts and reads its configuration.

## 6. Distinguishing Proxies, Repositories, and Credentials

There are at least two distinct types of credentials in a build process:

1. **Proxy account:** allows your machine to pass through the intermediary server.
2. **Repository account:** allows downloading or publishing artifacts to a Maven/Gradle repository.

These two accounts can be completely different. Authenticating to a proxy successfully does not mean the repository account has permission to download private artifacts.

### Declaring Repository Credentials in Maven

Maven uses the **servers** section in `settings.xml`. The **id** value must match the id of the repository or mirror declared in Maven configuration:

~~~xml
<settings>
  <servers>
    <server>
      <id>internal-releases</id>
      <username>REPOSITORY_USERNAME</username>
      <password>REPOSITORY_PASSWORD</password>
    </server>
  </servers>
</settings>
~~~

Example repository with matching id:

~~~xml
<repositories>
  <repository>
    <id>internal-releases</id>
    <url>https://repo.example.com/releases</url>
  </repository>
</repositories>
~~~

If the ids do not match, Maven may not send credentials to the intended repository. Do not place credentials directly in `pom.xml` because that file is typically committed and shared.

Maven supports password encryption in user configuration via **settings-security.xml** and Maven's password encryption commands. This avoids storing plaintext passwords in `settings.xml`, though the master password and access permissions on the user's machine still need protection. In CI, use the platform's secret store and generate or supply `settings.xml` in the build execution environment.

### Declaring Repository Credentials in Gradle

Gradle allows declaring credentials for repositories in build scripts. Groovy DSL example:

~~~groovy
repositories {
    maven {
        url = uri("https://repo.example.com/releases")
        credentials {
            username = System.getenv("REPO_USER")
            password = System.getenv("REPO_PASSWORD")
        }
    }
}
~~~

The pipeline or development environment supplies the **REPO_USER** and **REPO_PASSWORD** variables. With Kotlin DSL, the credentials block can also read values from environment variables:

~~~kotlin
repositories {
    maven {
        url = uri("https://repo.example.com/releases")
        credentials {
            username = System.getenv("REPO_USER")
            password = System.getenv("REPO_PASSWORD")
        }
    }
}
~~~

If a repository requires authentication, check the id or URL, username, token, and access permissions. Some repositories use tokens instead of passwords; in that case, use the exact credential type specified by the server instructions.

Do not write tokens or passwords into committed `build.gradle`, `build.gradle.kts`, `gradle.properties` files, build logs, or documentation examples. If a secret was ever committed, removing it from the current file is not enough: that secret must be revoked or rotated.

## 7. TLS and Digital Certificates During Builds

TLS (Transport Layer Security) protects connections to HTTPS servers. During the TLS handshake, the server sends a certificate to prove its identity. Java checks whether the certificate chain leads to a trusted CA (Certificate Authority), whether the certificate is still valid, whether the hostname matches, and whether other security conditions are satisfied.

Key concepts:

- **Server certificate:** the certificate sent by the server to the client.
- **CA certificate:** the certificate of an authority that issues or signs other certificates.
- **Certificate chain:** the chain of certificates from the server certificate through intermediate CAs to a trusted root CA.
- **Truststore:** a store holding certificates or CAs that the Java application trusts.
- **Keystore:** a store that can contain private keys and identity certificates of the application, commonly used when a client must authenticate with a certificate.

Browsers and Java can use different trust stores. Therefore, a browser opening a repository does not guarantee the JVM running Maven or Gradle also trusts that certificate.

### Where Does Java Get Trusted Certificates?

A JDK typically includes a default truststore named **cacerts** in the Java runtime's security directory. Exact location varies by JDK version and installation method. You can list certificates in the default store with:

~~~text
keytool -list -cacerts
~~~

You can inspect a certificate file provided by an administrator:

~~~text
keytool -printcert -file corporate-root-ca.pem
~~~

Verify the certificate's fingerprint through a trusted channel with administrators or the security team. Do not import a certificate merely because it appeared in an error message or was downloaded over an unverified connection.

### Creating a Dedicated Truststore

Instead of modifying the shared default JDK truststore, you can create a dedicated truststore for the build environment:

~~~text
keytool -importcert -alias corporate-root-ca -file corporate-root-ca.pem -keystore company-truststore.p12 -storetype PKCS12
~~~

The command prompts for confirmation and a truststore password. Import only verified root or intermediate CAs following organizational guidance. Normally, do not import short-lived server certificates directly as trusted CAs, because server certificates may be renewed or replaced.

Inspect truststore contents:

~~~text
keytool -list -keystore company-truststore.p12 -storetype PKCS12
~~~

For the JVM to use a custom truststore, supply the corresponding system properties:

~~~text
-Djavax.net.ssl.trustStore=/path/to/company-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
-Djavax.net.ssl.trustStorePassword=TRUSTSTORE_PASSWORD
~~~

Replace the path and password with your environment's values. If the truststore has a password, pass it through the developer machine's or CI's secret mechanism; do not commit the password to the repository or write it to logs. When configuring Maven, JVM options can be passed via **MAVEN_OPTS**. For the Gradle daemon, JVM options can be configured via **org.gradle.jvmargs** or an appropriate JVM launch mechanism for the environment.

A custom truststore can replace the default set of CAs used by the JVM. If the application needs both public CAs and internal CAs, build a truststore containing all required CAs or use an organization-approved configuration approach. Do not assume that adding a single internal CA to a custom truststore automatically keeps all CAs from the default `cacerts`.

### Corporate Proxy TLS Inspection

Some enterprise proxies decrypt and inspect HTTPS traffic by generating substitute certificates for each target server, signed by the organization's internal CA. In that case, the JVM must trust the internal CA used to sign those substitute certificates.

If this CA is missing, browsers may still work because they are managed and have the internal CA installed, while Java throws certificate errors. Ask IT for the official CA and fingerprint, then configure the truststore for the exact JVM running the build.

Do not work around errors by disabling certificate validation, bypassing hostname verification, or installing a trust-all trust manager. Those approaches disable server verification and leave credentials or dependencies exposed to interception or substitution.

## 8. Mutual TLS: When Repositories Require Client Certificates

Some internal services require two-way authentication, known as mutual TLS (mTLS). In this case:

- The client verifies the server's certificate using the **truststore**.
- The server verifies the client's identity using a certificate and private key provided by the client, usually stored in a **keystore**.

These are two separate purposes. If the repository requires a client certificate, adding only the server's CA to the truststore will not suffice. You need to be issued a client certificate, private key, and corresponding setup instructions.

Common JVM properties for a client keystore:

~~~text
-Djavax.net.ssl.keyStore=/path/to/client-keystore.p12
-Djavax.net.ssl.keyStoreType=PKCS12
-Djavax.net.ssl.keyStorePassword=KEYSTORE_PASSWORD
~~~

Do not share files containing private keys or keystore passwords in source repositories, public chats, or CI logs. Store them in a secret vault or organization-managed certificate mechanism, and follow certificate issuance and revocation policies.

## 9. Network Resource Access and Internal Repositories

Even when proxies and TLS work, a build can still fail to download artifacts because the repository requires specific permissions or has network restrictions.

Check the following factors:

- **Repository URL:** correct host, port, path, and HTTPS scheme.
- **Repository ID:** matches Maven credentials config or Gradle repository config.
- **Read/write permissions:** whether the account has permission to download dependencies or can only see certain repositories.
- **Mirrors and repository policies:** whether the build is routed to an internal mirror and whether that mirror has synced the needed artifact.
- **DNS and firewalls:** whether the machine resolves the domain name and is allowed to connect to the server or proxy.
- **Rate limits:** whether the repository enforces request limits or temporarily rejects downloads.
- **Artifact coordinates:** whether group, artifact, version, and classifier are accurate and the artifact actually exists in that repository.

For Maven, check both dependency repositories and plugin repositories. A mirror configuration can change where dependencies are fetched from; plugin repositories must also be reachable during plugin configuration or execution.

For Gradle, check **repositories**, **pluginManagement.repositories**, and **buildscript.repositories** blocks if the project uses plugins or buildscript dependencies. Repository configuration for application dependencies does not necessarily apply automatically to plugins resolved during build initialization.

Do not add arbitrary repositories just to make a build pass. Additional repositories can alter artifact sources, resolution order, or introduce supply-chain risks. Prefer official repositories or organization-managed mirrors.

## 10. Network Configuration in CI

A build may pass on a personal machine yet fail on CI because the runner uses a different network, JDK, user home, or truststore.

A pipeline needs to specify clearly:

1. Can the runner reach the proxy or repository?
2. How are proxy host, port, and credentials supplied?
3. Which JVM runs the Maven/Gradle Wrapper?
4. Is the internal CA installed in that JVM's truststore?
5. Which secret store provides repository credentials?
6. Is the dependency cache shared properly and compliant with security policies?

Do not place secrets inside committed pipeline YAML files. Declare them in CI secret variables or secret stores. When build logs are public or shared, avoid printing all environment variables, `settings.xml` contents, `gradle.properties`, or JVM arguments containing passwords.

If CI uses containers, configure certificates and proxies inside the container or build image. Installing a CA on the host machine does not ensure the container automatically receives that certificate. Similarly, proxy configuration in a user's terminal is not necessarily present inside a runner.

For repeatable builds, align JDK versions, Wrapper, repositories, and truststore provisioning between developer machines and CI. If using a dependency cache or offline mode, ensure the cache contains all artifacts and plugins needed for the tasks being run.

## 11. Diagnosing Errors by Message

Network errors can often be classified by error message and the stage where they occur.

| Error or Message | Possible Causes | Where to Check |
|---|---|---|
| **UnknownHostException** | DNS cannot resolve proxy or repository hostname | Check hostname, DNS, VPN, and network configuration |
| **Connection timed out** | Firewall blocking, unresponsive proxy, wrong port, or unreachable network | Verify host/port, VPN, firewall, and proxy reachability |
| **Connection refused** | Target server is not listening on that port or connection was rejected | Check URL, port, and service status |
| **407 Proxy Authentication Required** | Proxy requires authentication or invalid credentials | Check proxy config, username/password, or auth scheme |
| **PKIX path building failed** | JVM cannot build certificate chain to a trusted CA | Check internal CA, truststore, intermediate chain, and exact JDK running the build |
| **SSLHandshakeException** | TLS handshake failed due to cert, protocol, cipher, or mTLS requirement | Read nested cause; check truststore, cert expiration, and client certificate |
| **No subject alternative names matching** | Hostname in URL does not match names in certificate | Use exact hostname issued in cert; do not disable hostname verification |
| **CertificateExpiredException** | Server or CA certificate has expired | Check validity dates and ask admins to renew/update the certificate chain |
| **401 Unauthorized** | Missing or wrong repository credentials | Check credentials and repository ID |
| **403 Forbidden** | Account authenticated but lacks permission for the operation | Check read/write permissions, token scopes, and repository policies |
| **404 Not Found** | Artifact, version, or repository path does not exist; mirror out of sync | Check dependency coordinates, URL, and mirror sync status |
| **Could not resolve dependency** | Repository unreachable, artifact missing, or a transitive dependency missing | Check queried repositories, root error message, and specific dependency |

### Useful Inspection Commands

Check Maven's Java configuration:

~~~text
mvn -version
~~~

Check Gradle Wrapper version and JVM:

~~~text
./gradlew --version
~~~

Inspect a server's certificate chain using OpenSSL if available:

~~~text
openssl s_client -connect repo.example.com:443 -servername repo.example.com -showcerts
~~~

This command shows the certificate chain sent by the server on a direct TLS connection. If the environment uses a proxy, test the proxied path according to the organization's configuration; a direct connection test does not represent the path the build tool actually takes.

Inspect a certificate supplied as a file:

~~~text
keytool -printcert -file corporate-root-ca.pem
~~~

Run Maven with more verbose logging when determining which repository or plugin is being accessed:

~~~text
mvn -X verify
~~~

For Gradle:

~~~text
./gradlew --info build
~~~

Only use debug logging in controlled environments. Verbose logs may contain internal URLs, configuration details, or sensitive data. Review and redact information before sharing logs with others.

When deeper TLS analysis is required, Java supports debug flags such as **javax.net.debug=ssl,handshake**. This produces very long logs, so enable it only temporarily for diagnosis and never leave it enabled by default in pipelines.

## 12. Ordered Troubleshooting Process

When a build cannot access network resources, troubleshoot from lower layers to higher layers to isolate the cause:

1. **Identify the failing stage:** did the error happen while downloading the Wrapper, downloading plugins, resolving dependencies, or running a task?
2. **Confirm the JVM:** use Maven or Gradle to see the exact Java home and version running.
3. **Check DNS and network path:** verify hostname, VPN, firewall, and port connectivity.
4. **Check proxy:** are host, port, protocol, non-proxy exceptions, and credentials correct?
5. **Check TLS:** hostname, certificate expiration, CA chain, and truststore of the exact JVM.
6. **Check repository authentication:** credentials, repository ID, token scope, and artifact read permissions.
7. **Check repository and dependency:** URL, mirror, artifact coordinates, version, and transitive dependencies.
8. **Compare with CI or another machine:** do JDK, proxy, truststore, user home, and environment variables differ?

Change only one group of settings at a time and re-run the exact failing command. This helps pinpoint which factor actually resolves the error.

## 13. Security Principles to Maintain

Network configuration is part of the build environment and directly impacts dependency safety. Maintain these principles:

- Obtain proxy settings, CA certificates, and repository URLs from official organizational sources.
- Verify CA fingerprints before adding them to a truststore.
- Do not disable TLS validation or hostname verification to bypass errors.
- Do not store proxy passwords, repository tokens, private keys, or truststore passwords in source code.
- Use the developer machine's or CI's secret store to supply credentials.
- Grant least-privilege permissions needed to repository accounts.
- Prefer HTTPS and organization-approved repositories/mirrors.
- Rotate tokens or passwords if exposed in logs, commits, or artifacts.
- Enable debug logs and TLS traces only as long as necessary; review before sharing.

A build configuration that succeeds is not automatically a secure configuration. For example, disabling certificate verification may let a build download dependencies, yet also opens the door for spoofed servers or malicious proxies to supply tampered artifacts.

## 14. Comprehensive Example: Maven Through a Proxy and Internal Repository

Suppose a developer machine sits inside an enterprise network, must route through a proxy to reach the Internet, and needs to download dependencies from an internal repository.

Configuration in **~/.m2/settings.xml** may include proxy and repository credentials:

~~~xml
<settings>
  <proxies>
    <proxy>
      <id>company-proxy</id>
      <active>true</active>
      <protocol>http</protocol>
      <host>proxy.example.com</host>
      <port>8080</port>
      <nonProxyHosts>localhost|127.*|*.internal.example.com</nonProxyHosts>
    </proxy>
  </proxies>

  <servers>
    <server>
      <id>internal-releases</id>
      <username>REPOSITORY_USERNAME</username>
      <password>REPOSITORY_PASSWORD</password>
    </server>
  </servers>
</settings>
~~~

In project configuration, the repository uses the matching id:

~~~xml
<repositories>
  <repository>
    <id>internal-releases</id>
    <url>https://repo.example.com/releases</url>
  </repository>
</repositories>
~~~

If the repository uses an internal CA, obtain the verified CA and create a dedicated truststore. Then provide that truststore to the JVM running Maven via securely managed JVM options. Do not place real passwords in project files.

Run checks:

~~~text
mvn -version
mvn verify
~~~

If the command reports 407, check the proxy. If it reports PKIX or SSLHandshakeException, check TLS and the truststore. If it reports 401 or 403, check repository credentials and permissions. If the artifact does not exist, check dependency coordinates and repository URLs.

## 15. Comprehensive Example: Gradle Through a Proxy

With Gradle, configure the proxy in Gradle user home, e.g., **~/.gradle/gradle.properties**:

~~~properties
systemProp.http.proxyHost=proxy.example.com
systemProp.http.proxyPort=8080
systemProp.https.proxyHost=proxy.example.com
systemProp.https.proxyPort=8080
systemProp.http.nonProxyHosts=localhost|127.*|*.internal.example.com
~~~

If the internal repository requires an account, provide environment variables in the build execution environment:

~~~text
REPO_USER
REPO_PASSWORD
~~~

Then declare the repository in build scripts reading these variables, as shown in the credentials example. If an internal CA is needed, configure the truststore for the JVM running the Gradle daemon. If the error occurs before Gradle itself is downloaded, configure the proxy for the JVM running the Gradle Wrapper.

Run checks:

~~~text
./gradlew --version
./gradlew build --info
~~~

On Windows:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat build --info
~~~

Once the build succeeds, ensure necessary configurations are provisioned consistently across developer machines and CI while keeping secrets outside the source repository.

## 16. Conclusion

Proxies, TLS, and network resource access permissions are three distinct yet closely connected parts of the build environment. The proxy governs how requests travel across the network; TLS authenticates and protects HTTPS connections; repository credentials and permissions determine whether a user can access artifacts.

When troubleshooting, identify the right JVM and connection stage, then inspect DNS, proxy, TLS, authentication, and repositories in order. Clear configuration, verified truststores, and proper secret management keep the build process stable, repeatable, and secure on both personal machines and CI.
