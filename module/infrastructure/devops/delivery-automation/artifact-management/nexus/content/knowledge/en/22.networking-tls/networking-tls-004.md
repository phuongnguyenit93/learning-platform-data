# Inspecting the JVM Truststore and Operating System Certificate Stores

> **Chapter:** Networking and TLS  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learning to operate Sonatype Nexus Repository to manage, distribute, and control artifacts in build/release pipelines; covering hosted/proxy/group repositories, Maven, npm, Docker registry, access control, CI/CD, backups, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:
1. Distinguish the operating system's trusted certificate store from the truststore used by JVM/JSSE.
2. Identify the actual truststore used by a Java process and its default selection order.
3. Inspect the certificate chain, SAN, expiration date, and fingerprint before adding a CA.
4. Create a dedicated truststore or update a Java truststore in a controlled, rollback-ready manner.
5. Handle TLS trust for Maven, Gradle, Java applications, CI runners, containers, and Nexus upstream connections.
6. Diagnose `PKIX path building failed`, `unable to find valid certification path`, and other hostname/proxy errors.

## 1. Why Must We Distinguish Between the Two Trust Stores?

When a client accesses Nexus over HTTPS, the client must verify the certificate presented by Nexus. The certificate is typically signed directly or indirectly by a CA. The client must possess an appropriate trust anchor and be able to build a valid chain to that trust anchor.

The operating system and the JVM may use different certificate stores:

| Trust store | Who typically uses it? | Example locations/mechanisms |
| --- | --- | --- |
| OS trust store | System tools and platform-native applications | Windows Certificate Store, macOS Keychain, CA bundle on Linux |
| JVM truststore | Java Secure Socket Extension (JSSE), TLS clients/servers running inside the JVM | `cacerts`, `jssecacerts`, or a file specified via system property |

Installing a CA into the Windows Certificate Store or a Linux CA bundle **does not guarantee every JVM will automatically use that CA**. Many Java environments use a separate truststore inside the Java runtime. Some Java/OS distributions integrate or synchronize system CAs, but behavior depends on the vendor, package, and configuration; always verify against the actual runtime.

Common example: `curl https://nexus.example.com` succeeds while `mvn dependency:resolve` reports PKIX. The two processes may be reading two different trust stores.

~~~mermaid
flowchart TD
    A["Client connects via HTTPS to Nexus"] --> B{"Which runtime does the client use?"}
    B -->|Native tool| C["OS trust store / CA bundle"]
    B -->|Java process| D["JSSE trust manager"]
    D --> E["javax.net.ssl.trustStore if set"]
    D --> F["jssecacerts if it exists"]
    D --> G["Default Java cacerts"]
    C --> H["Build and verify certificate chain"]
    E --> H
    F --> H
    G --> H
    H --> I{"Chain + hostname + validity OK?"}
    I -->|Yes| J["TLS handshake continues"]
    I -->|No| K["TLS handshake fails"]
~~~

The diagram illustrates common JSSE truststore selection; applications can install custom trust managers or use HTTP clients with independent TLS configurations.

## 2. What Is a Truststore Really?

A truststore is a store containing certificates or trust anchors that an application uses to verify peers during TLS. In Java, the trust manager reads trust material to determine whether the server's certificate chain should be accepted.

Distinguish clearly:

- **Keystore:** typically holds the private key and identity certificate of the application/server itself, such as the certificate Nexus uses to serve HTTPS.
- **Truststore:** holds CAs/certificates the application trusts when verifying peers.
- **Certificate chain:** the chain of certificates from the leaf/server certificate through intermediate CAs to the root CA (or configured trust anchor).
- **CA bundle:** a collection of multiple CA certificates, typically distributed by the OS or platform.

A JKS or PKCS12 file can act as either a keystore or a truststore depending on its contents and how it is configured. Distinguish them by purpose and internal entries, not solely by file extension.

### 2.1. Trust Anchors and Chains

In enterprise TLS setups, Nexus may present a certificate signed by an internal intermediate CA. The JVM needs to build a trust path up to a root/intermediate trust anchor present in its truststore. If the server does not send the required intermediate certificate, the chain may fail to build even when the root CA is installed.

Before importing a certificate, verify:

1. Whether the hostname accessed by the client is listed in the leaf certificate's Subject Alternative Name (SAN).
2. Whether the certificate is currently within its validity period.
3. Whether the issuer/subject and chain belong to your organization's actual CA.
4. Whether the intermediate CA is sent by the server or the trust path can be constructed.
5. Whether the certificate/CA fingerprint matches the value provided by the administrator via an independent channel.

Never bypass hostname verification to fix a SAN mismatch. Installing the right CA will not fix an expired certificate or a mismatched SAN either.

## 3. How Does the JVM Choose the Default Truststore?

In JSSE, common behavior of the default trust manager is as follows:

1. If the `javax.net.ssl.trustStore` system property is set, JSSE uses the specified file.
2. If the property is not set, the runtime checks for `jssecacerts` in Java's security directory.
3. If `jssecacerts` does not exist, the runtime typically falls back to the default `cacerts`.

Common locations:

| Java runtime | Common location |
| --- | --- |
| Linux/macOS JDK | `$JAVA_HOME/lib/security/cacerts` |
| Windows JDK | `%JAVA_HOME%\lib\security\cacerts` |
| Some packages/distributions | May use symlinks or files synchronized from the OS CA bundle |
| Custom runtime/container | Path depends on the image and how the runtime was built |

Do not hardcode a single path across all vendors/versions. First identify the exact Java executable and `java.home` of the failing process.

### 3.1. Identifying the Running Java Runtime

In a shell:

~~~bash
java -version
java -XshowSettings:properties -version 2>&1
~~~

Look for the `java.home`, `java.vendor`, and `java.version` properties. For Maven/Gradle, compare:

~~~bash
mvn -version
gradle --version
~~~

A tool may run on a different JDK than `java` on `PATH` due to `JAVA_HOME`, wrappers, daemons, IDEs, or CI agents. Inspect the exact failing process, not just an arbitrary terminal.

In Windows PowerShell:

~~~powershell
Get-Command java | Select-Object -ExpandProperty Source
$env:JAVA_HOME
java -XshowSettings:properties -version 2>&1 | Select-String 'java.home|java.vendor|java.version'
~~~

### 3.2. Checking Overriding Properties

The JVM may be launched with:

~~~text
-Djavax.net.ssl.trustStore=/opt/company/certs/nexus-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

Properties can originate from `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, `MAVEN_OPTS`, `GRADLE_OPTS`, service configurations, IDEs, or container startup arguments. Check deployment/CI configs and the environment of that exact process.

**Warning:** if `javax.net.ssl.trustStore` points to a non-existent path or an empty/malformed file, JSSE may not fall back to `cacerts` as operators expect. Verify the path, read permissions, store type, and password.

## 4. OS Trust Stores by Platform

### 4.1. Windows

Windows maintains certificate stores such as `Current User` and `Local Computer`, including `Trusted Root Certification Authorities` and `Intermediate Certification Authorities` containers. Native applications can query these stores via Windows CryptoAPI/Schannel.

Inspect with PowerShell:

~~~powershell
Get-ChildItem Cert:\LocalMachine\Root | Select-Object Subject, Thumbprint, NotAfter
Get-ChildItem Cert:\CurrentUser\Root | Select-Object Subject, Thumbprint, NotAfter
~~~

Running a JVM on Windows does not automatically mean it uses the entire Windows Root Store. If explicit integration is needed, configure the Java truststore or a supported trust manager/provider, then test the Java client.

### 4.2. Linux

Linux distributions typically provide a CA bundle and a command to update the trust store. Common examples:

~~~bash
# Debian/Ubuntu: update CAs after placing the PEM certificate in the local CA directory
sudo update-ca-certificates

# RHEL-family: update trust anchors
sudo update-ca-trust
~~~

Exact paths and procedures vary by distribution. Native tools like `curl`/OpenSSL usually use the system CA bundle, whereas Java may use its own `cacerts`. Some Linux Java packages are packaged to link/sync their truststore with OS CAs; check the actual file and package owner.

### 4.3. macOS

macOS manages certificates in Keychain, such as the System and login keychains. Native tooling can leverage Keychain trust policies. Do not assume an arbitrary JDK's `cacerts` file automatically syncs with Keychain; check the JDK vendor and runtime.

## 5. Inspecting Nexus's Certificate

Before changing any truststore, retrieve the certificate chain from the live endpoint:

~~~bash
openssl s_client -connect nexus.example.com:443 -servername nexus.example.com -showcerts </dev/null
~~~

This shows the chain presented by the server. The `Verify return code` result depends on OpenSSL's CA store on the machine running the command, not the JVM truststore.

Inspect a certificate saved as a PEM file:

~~~bash
openssl x509 -in nexus-server.pem -noout -subject -issuer -dates -fingerprint -sha256 -ext subjectAltName
~~~

Compare the SHA-256 fingerprint against the value provided by the PKI/Nexus team via a trusted channel. Do not download a certificate and blindly trust it simply because that endpoint is failing trust checks.

### 5.1. Certificate Chains and Reverse Proxies

Clients typically connect to the public hostname of a reverse proxy/load balancer. Therefore, the certificate clients validate is the one presented by the proxy, not necessarily Nexus's internal certificate.

- Edge TLS: clients must trust the CA that signed the public endpoint certificate.
- Proxy-to-Nexus TLS: the reverse proxy must trust Nexus's upstream certificate if that hop also uses HTTPS.
- Nexus-to-upstream TLS: the Nexus/JVM process itself must trust the CA of remote storage/upstream servers.

Verify each hop. Installing a CA in a Maven client's truststore will not fix Nexus proxy errors when connecting to upstreams; that error must be addressed in the Nexus server's trust configuration.

## 6. Inspecting the JVM Truststore with keytool

`keytool` ships with the JDK/JRE and can list entries in keystores/truststores.

List the default truststore:

~~~bash
keytool -list -cacerts
~~~

Or specify the file explicitly:

~~~bash
keytool -list -keystore "$JAVA_HOME/lib/security/cacerts"
~~~

The tool may prompt for a password. Do not embed real passwords in command history or shared scripts. Some JDKs use a default password for `cacerts`, but you should not rely on that; use access methods approved by your organization.

Check a specific alias:

~~~bash
keytool -list -cacerts -alias company-root-ca
~~~

To avoid querying the wrong JDK, invoke `keytool` from the same `JAVA_HOME` as the process:

~~~bash
"$JAVA_HOME/bin/keytool" -list -cacerts
~~~

On Windows, use `$env:JAVA_HOME\bin\keytool.exe` accordingly.

## 7. Safely Updating the Truststore

There are two main approaches: updating the runtime's `cacerts` or creating a separate truststore. For workloads needing isolation, a dedicated truststore is usually easier to control and roll back.

### 7.1. Obtaining the CA via a Trusted Channel

Obtain the CA certificate from the PKI/security team or a managed distribution source. Verify the fingerprint/subject/issuer and expiration dates before importing. Prefer importing **the required CA certificate** rather than pinning a short-lived leaf certificate, unless the architecture intentionally uses certificate pinning.

Never import an unverified certificate into a shared machine's `cacerts` or a base image.

### 7.2. Creating a Dedicated Truststore

Example creating a new PKCS12 truststore:

~~~bash
keytool -importcert \
  -alias company-root-ca \
  -file company-root-ca.pem \
  -keystore nexus-truststore.p12 \
  -storetype PKCS12
~~~

Confirm the fingerprint when `keytool` prompts before accepting. Then list it again:

~~~bash
keytool -list -keystore nexus-truststore.p12 -storetype PKCS12
~~~

Place the truststore where only the application's service user has read permissions. Restrict write permissions so untrusted processes cannot add CAs. The truststore password protects store administration operations; it does not replace filesystem controls and is not a secret meant to encrypt public certificates.

### 7.3. Configuring the JVM to Use a Dedicated Truststore

Launch Java with:

~~~bash
java \
  -Djavax.net.ssl.trustStore=/opt/company/certs/nexus-truststore.p12 \
  -Djavax.net.ssl.trustStoreType=PKCS12 \
  -jar application.jar
~~~

If the truststore has a dedicated password, pass `javax.net.ssl.trustStorePassword` via a protected secret/configuration mechanism—never literal text in repositories or shell history. Some frameworks/clients instantiate their own trust manager or `SSLContext`, so system properties may not govern every connection.

### 7.4. Updating Default cacerts

If the organization decides to update the default truststore, back up the file first, verify the right Java home, and use the `keytool` bundled with that runtime:

~~~bash
cp "$JAVA_HOME/lib/security/cacerts" "$JAVA_HOME/lib/security/cacerts.backup"
"$JAVA_HOME/bin/keytool" -importcert \
  -alias company-root-ca \
  -file company-root-ca.pem \
  -cacerts
~~~

This operation may require administrator/root privileges. On package-managed JDKs, modifying the file directly may be overwritten by package updates or create drift; prefer the distribution/package CA mechanism or a dedicated truststore per platform standards.

## 8. Maven, Gradle, and Java Applications

### 8.1. Maven

Maven runs inside a JVM. When Maven calls Nexus over HTTPS using Java's default HTTP/TLS stack, Maven's JVM truststore must trust the relevant CA.

Check Maven's runtime:

~~~bash
mvn -version
~~~

Temporary configuration for a single run can use `MAVEN_OPTS` or standardized JVM options:

~~~bash
export MAVEN_OPTS="-Djavax.net.ssl.trustStore=/opt/company/certs/nexus-truststore.p12 -Djavax.net.ssl.trustStoreType=PKCS12"
mvn -U dependency:resolve
~~~

Do not confuse `settings.xml` server credentials with TLS trust. Usernames/passwords in Maven settings handle repository authentication; the truststore verifies the HTTPS certificate.

### 8.2. Gradle

The Gradle daemon runs in a JVM that can persist long after environment variables change. Configure JVM arguments via `org.gradle.jvmargs` in `gradle.properties` or a managed runner mechanism:

~~~properties
org.gradle.jvmargs=-Djavax.net.ssl.trustStore=/opt/company/certs/nexus-truststore.p12 -Djavax.net.ssl.trustStoreType=PKCS12
~~~

Never commit truststore passwords into `gradle.properties`. After changing trust settings, stop the existing daemon in a controlled environment so the next run starts a fresh JVM:

~~~bash
gradle --stop
gradle dependencies
~~~

### 8.3. Java Applications and HTTP Clients

An application may use the JSSE default trust manager or build a custom `SSLContext`/trust manager. Frameworks, SDKs, or HTTP clients may allow their own custom truststore. If system properties are set properly yet one client still fails, inspect that library's TLS config and check whether the app installs a custom trust manager.

Never use a trust-all `TrustManager`, a hostname verifier accepting every host, or disable certificate validation to bypass errors. Those workarounds remove server identity checks and expose connections to man-in-the-middle attacks.

## 9. CI Runners and Container Images

### 9.1. CI Runners

Ensure build commands run on the exact JDK where the CA was installed. In pipelines, log `java -version`, `mvn -version`, or `gradle --version`; never print secrets. A single runner may have multiple JDKs installed, each with a different truststore.

Good design practices:
- Base runner/JDK images are managed and receive CA updates via a standard pipeline.
- Custom truststores are mounted read-only or generated from verified secrets/configs.
- Build/test jobs and publisher jobs follow consistent trust policies.
- Caches do not mask TLS errors on fresh downloads; test with a clean cache during acceptance.
- CA fingerprints, aliases, and versions are recorded in change records.

### 9.2. Containers

Containers have isolated filesystems and runtimes. Installing a CA on the host does not automatically add that CA inside containers. An image may contain both an OS CA bundle and an independent JVM `cacerts`.

Illustrative Dockerfile for a Debian-based JDK image:

~~~dockerfile
FROM eclipse-temurin:21-jdk
COPY company-root-ca.crt /usr/local/share/ca-certificates/company-root-ca.crt
RUN update-ca-certificates
RUN keytool -importcert -noprompt -trustcacerts \
    -alias company-root-ca \
    -file /usr/local/share/ca-certificates/company-root-ca.crt \
    -cacerts
~~~

This example targets Debian-based images; commands and paths differ on Alpine, distroless, or other vendor images. In production, verify the base image, CA fingerprint, JDK path, and build provenance. If using a custom truststore, mount/copy the file under secret/config management policies rather than mutating `cacerts` ad hoc.

## 10. Nexus Server Connecting to HTTPS Upstreams

Besides clients connecting to Nexus, Nexus Repository also acts as a client when accessing remote storage for proxy repositories such as Maven Central, npm registry, or PyPI. In this case, TLS trust resides on the **Nexus server runtime**.

If a proxy repository reports a remote certificate error:

1. Identify the remote storage hostname and the certificate chain received by the Nexus server.
2. Check system clock, DNS, egress proxy, and TLS interception.
3. Verify the CA/fingerprint with the upstream or security team.
4. Configure trust using the Nexus Repository mechanism/version supported by your organization.
5. Restart/reload only according to Nexus operational procedures; verify proxy requests afterward.

Do not assume importing a CA into the JDK on a developer laptop will fix a Nexus proxy error. Also do not edit truststores inside the installation directory directly while ignoring backup/upgrade processes; Nexus versions/editions may manage trust configuration separately or require specific restart procedures.

## 11. Diagnosing TLS Errors

| Symptom | Possible cause | Investigation step |
| --- | --- | --- |
| `PKIX path building failed` | JVM cannot build a chain to a trust anchor | Identify active truststore, check root/intermediate chain |
| `unable to find valid certification path` | Missing CA or JVM store differs from OS store | Compare `java.home`, truststore properties, and `keytool -list` |
| `No subject alternative DNS name matching` | Hostname missing from SAN | Use the matching hostname or issue a cert with proper SAN |
| `CertificateExpiredException` | Leaf/intermediate/root expired | Inspect dates and chain; renew certificate |
| `UntrustedCertificateException` or equivalent | Trust anchor not trusted | Verify issuer/fingerprint and CA distribution |
| `handshake_failure` | Cipher/protocol/client certificate/SNI or TLS policy | Check TLS version, ciphers, mTLS, SNI, and proxy logs |
| `curl` works, Maven fails | OS CA bundle differs from JVM truststore | Compare OS tooling with actual JVM/Maven runtime |
| Host trusts it, container fails | Container lacks CA or uses a different JDK | Inspect inside the container and runtime image |
| Only one Gradle build fails after CA update | Stale Gradle daemon or custom `SSLContext` | Stop daemon, inspect JVM args and client config |
| Nexus proxy fails upstream | Nexus server-side truststore or TLS interception | Inspect remote host from Nexus and server logs |

### 11.1. Controlled JSSE Debugging

In a lab or for a brief reproduction, you can enable:

~~~bash
JAVA_TOOL_OPTIONS="-Djavax.net.debug=ssl,handshake,trustmanager" mvn -U dependency:resolve
~~~

Logs can be very verbose and contain hostnames, certificate details, or environment info. Enable temporarily only, limit scope, store in controlled locations, and disable after investigation. Never leave TLS debug enabled cluster-wide long term.

### 11.2. Investigation Sequence

1. Record hostname/port, client, Java vendor/version, timestamp, and full error.
2. Identify which JDK the process runs on; check `mvn -version`/`gradle --version`/`java.home`.
3. Inspect `javax.net.ssl.trustStore`, `trustStoreType`, and environment/JVM options.
4. List the active truststore with `keytool`; confirm aliases and present CAs.
5. Fetch the chain from the exact endpoint with SNI; check SAN, issuer, dates, and intermediates.
6. Verify fingerprints via a trusted channel; never import unverified certificates.
7. Re-test from the same runtime/container with a clean cache.
8. If Nexus is calling upstream, investigate separately on the Nexus server and remote storage.

Never fix errors using `curl -k`, `-Dcom.sun.net.ssl.checkRevocation=false`, trust-all managers, or permissive hostname verifiers. Those options bypass part or all of the required verification.

## 12. CA Rotation and Trust Lifecycle Governance

CAs, intermediates, and leaf certificates all have lifecycles. Rotation plans must account for an overlap period between the old and new chains.

1. Receive the new CA/intermediate and verify its fingerprint through the PKI team.
2. Add the new trust anchor to relevant JVM/OS trust stores before servers switch certificates.
3. Test from developer workstations, CI runners, containers, and the Nexus server if multiple sides communicate over TLS.
4. Update certificates on Nexus/reverse proxies/upstreams during a change window.
5. Monitor handshakes and PKIX/SAN errors after cutover.
6. Remove the old CA once no valid endpoints/consumers depend on the old chain.
7. Maintain an inventory of aliases, fingerprints, owners, expirations, and runtime scopes.

Do not remove the old CA too early if un-updated consumers remain. Conversely, leaving stale trust anchors unmanaged expands the trust surface. Assess impact scope and rollback steps prior to each rotation.

## 13. Lab Exercise: Fixing a CI Truststore Error

**Scenario:** A Maven pipeline downloads dependencies from HTTPS Nexus. On a laptop, `curl` succeeds; the CI runner fails with `PKIX path building failed`. Nexus uses a certificate signed by an internal CA.

### Task A — Identify the Truststore

1. Record `java -version`, `mvn -version`, and `java.home` on the runner.
2. Inspect `JAVA_HOME`, `MAVEN_OPTS`, `JAVA_TOOL_OPTIONS`, and the `javax.net.ssl.trustStore` property.
3. Run `keytool -list -cacerts` using Maven's exact JDK.
4. Use `openssl s_client` to retrieve the certificate chain from Nexus's hostname with SNI.
5. Compare with the OS trust store and note missing CAs/intermediates.

### Task B — Create a Dedicated Truststore

1. Obtain the root/intermediate CA from the PKI team.
2. Verify the SHA-256 fingerprint via an independent channel.
3. Create `nexus-truststore.p12` with `keytool`.
4. Set appropriate read-only permissions for the runner.
5. Configure Maven's JVM to use the dedicated truststore.

### Task C — Verify

1. Run a restore from the same runner and JDK.
2. Use a clean workspace/cache to prove a fresh TLS request occurred.
3. Confirm no trust-all or disabled hostname verification exists.
4. Test a mismatched hostname in the lab to confirm SAN validation still works.
5. Record alias, fingerprint, JDK version, truststore path, and result.

### Task D — Container and Server-Side Checks

1. Run the same test inside the build container.
2. Verify the host CA bundle is not confused with the JVM truststore.
3. If a Nexus proxy fails when reaching an upstream, inspect trust on the Nexus server separately.
4. Practice CA rotation in the lab with overlap and rollback.

### Acceptance Record

| Field | Data to record |
| --- | --- |
| Client | Maven/Gradle/application and version |
| Java runtime | Vendor, version, `java.home` |
| OS/container | Distribution and base image |
| Nexus endpoint | Hostname, port, reverse proxy if any |
| Certificate | Subject, SAN, issuer, validity |
| Trust anchor | Alias, SHA-256 fingerprint, owner |
| Truststore | OS/JVM, path, type, and scope |
| JVM options | Properties and configuration source |
| Test | `curl`/native, `keytool`, Java client, clean cache |
| Result | TLS pass, hostname validation pass |
| Rotation | Expiry, owner, next review, rollback |

### Self-Assessment Questions

1. Why does `curl` succeeding not prove Maven's JVM trusts the certificate?
2. How can an OS trust store and a JSSE truststore differ?
3. In what order does JSSE typically search for a truststore?
4. What does `javax.net.ssl.trustStore` do?
5. Why should you inspect `java.home` of the exact process rather than just `JAVA_HOME` in a terminal?
6. How does a keystore differ from a truststore in purpose?
7. Why must a CA fingerprint be verified via an independent channel before importing?
8. If the root CA is present in the store yet the handshake still fails, what could be the cause?
9. Why does installing a CA on the host not guarantee containers share that trust?
10. Which side holds TLS trust for Nexus-to-upstream connections?
11. How can you use JSSE debugging without creating logging risks?
12. How do CA rotations require overlap and rollback?

## 14. Key Takeaways

- **OS trust stores and JVM truststores are separate trust scopes that can differ.** Success with `curl`/native clients does not prove Java clients will succeed.
- Identify the exact Java vendor/version, `java.home`, JVM options, and active truststore of the process.
- JSSE typically uses `javax.net.ssl.trustStore` if set; otherwise it checks `jssecacerts`, then `cacerts` in the runtime.
- Distinguish keystores, truststores, CA bundles, trust anchors, and certificate chains.
- Before importing a CA, verify subject/issuer, SAN, validity, chain, and SHA-256 fingerprint through a trusted channel.
- Prefer dedicated truststores when workload-level control is needed; if modifying `cacerts`, back up the exact runtime and assess package/upgrade impact.
- Test developer machines, CI runners, containers, reverse proxies, and Nexus server-to-upstream paths separately; each hop may have a different trust configuration.
- Never disable certificate/hostname validation to bypass errors. Use controlled TLS logging, rotation plans, and rollback procedures for safe operations.

## References

- [Oracle Java Secure Socket Extension (JSSE) Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html)
- [Oracle keytool Command Reference](https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html)
- [OpenJDK — Security Developer Guide](https://docs.oracle.com/en/java/javase/21/security/)
- [Mozilla CA Certificate Program](https://www.mozilla.org/en-US/about/governance/policies/security-group/certs/)
- [Sonatype — Nexus Repository Documentation](https://help.sonatype.com/en/)