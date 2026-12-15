# Verifying JDBC, Network Protocols, and Algorithm Policies

A JDK upgrade is considered ready only when the application can connect to its database, negotiate the right network protocols, verify certificates, and execute the cryptographic operations required in production. A clean compilation or a working `java -version` command does not prove these dependencies are compatible.

When upgrading to JDK 26, also verify JDBC 4.5 MR5 and HTTP/3 in the HTTP Client API. JDK 26 also introduces the `jdk.crypto.disabledAlgorithms` security property, adds PBMAC1 support for PKCS12, and updates several truststore/provider components. If targeting JDK 27, additionally check post-quantum hybrid key exchange for TLS 1.3 and PKCS#8 encoding formats for ML-KEM/ML-DSA.

This lesson belongs to module **JAVA_VERSION_JAVA26**. The goal is to build an upgrade test suite that runs against the exact JDK, drivers, databases, proxies, and security policies of the target environment; catches failures before rollout; and preserves rollback capability. Use only features supported on JDK 26/27 and distinguish stable APIs from provider- or database-dependent changes.

## 1. Build a compatibility matrix before upgrading

Before running tests, record the actual components used by the application. A single environment may run different JDKs, JDBC drivers, and truststores across terminals, IDEs, services, and containers.

| Component | Information to record | Why it is needed |
|---|---|---|
| JDK | Vendor, full version, build/update, runtime path | Providers, security policies, and truststores can vary across builds |
| Compiler | JDK compiler and `--release` in use | Avoid compiling with a newer JDK and deploying onto an older runtime lacking the API |
| JDBC driver | Name, version, artifact, vendor, and JDK support matrix | The driver must be compatible with both the runtime and the database server |
| Database | Engine, version, protocol, TLS mode, schema | SQL types, transactions, and TLS support depend on the server |
| Connection pool | Name/version, validation, timeouts, wrappers/proxies | Pools may retain stale connections or mask driver errors |
| HTTP client | JDK `HttpClient` or another library, version preference | HTTP/3 works only if both client and network path support it |
| Proxy/load balancer | HTTP version, TLS termination, UDP/QUIC forwarding | Can prevent HTTP/3 negotiation or cause fallback |
| Trust material | Truststore, keystore, certificate chains, aliases | JDK updates can change CAs and algorithm constraints |
| Security policy | `java.security`, system properties, provider order | Algorithms may be blocked even if a provider still implements them |
| Artifact signing | JAR signer, digest, certificate, and timestamp | Newer JDKs may warn on or reject legacy signing algorithms |

Maintain one row per supported combination—for example, JDK 26 with production driver/database, JDK 27 with the same driver/database, and the target JDK with HSM providers if used. Do not assume a driver supports JDK 26 merely because it ran on JDK 25; verify the vendor's official compatibility matrix and confirm with integration tests.

## 2. Confirm the exact JDK and configuration of the deployed process

Record tool versions:

    java --version
    javac --version
    keytool -J-version
    jarsigner -J-version

On Windows PowerShell, inspect the executable paths selected by the shell:

    $env:JAVA_HOME
    Get-Command java, javac, keytool, jarsigner |
        Select-Object Name, Source

In services or containers, inspect the actual command line, environment, and image. Developer terminal output does not prove the service uses the same runtime. If the application launches via a script, service manager, or container entrypoint, record the Java binary path and all applied JVM arguments.

Keep the following fixed in test reports:

- JDK vendor, version, build, and update.
- OS, architecture, container image, and CPU/memory limits.
- JDBC driver and connection pool versions.
- Database server version and TLS configuration.
- HTTP client preference and proxy route.
- Truststore/keystore, security properties, and provider order.
- JVM arguments, environment variables, and module/classpath.

When comparing JDK 25, 26, and 27, run the exact same artifact if bytecode is compatible. If changing the JDK, driver, database, or security policy simultaneously, document each change so failures are not misattributed to a single change.

## 3. Test the JDBC driver and database with real connections

JDK 26 integrates **JDBC 4.5 Maintenance Release 5 (MR5)**. Standard updates include `JSON`/`DECFLOAT` type codes, `AutoCloseable` for `Array`/`Blob`/`Clob`/`NClob`/`SQLXML`, methods to quote identifiers/literals on `Connection`, and a new SQL escape region. These are stable Java SE APIs in module `java.sql`, not previews.

However, new JDBC APIs do not automatically add data types to the database. Both the driver and the database must support the specific feature. A driver may connect normally yet lack support for `JSON`, `DECFLOAT`, or an MR5 SQL syntax.

Retrieve metadata from a production-like connection:

    try (Connection connection = dataSource.getConnection()) {
        DatabaseMetaData metadata = connection.getMetaData();

        System.out.println("Database: "
                + metadata.getDatabaseProductName());
        System.out.println("Database version: "
                + metadata.getDatabaseProductVersion());
        System.out.println("Driver: "
                + metadata.getDriverName());
        System.out.println("Driver version: "
                + metadata.getDriverVersion());
        System.out.println("JDBC version: "
                + metadata.getJDBCMajorVersion() + "."
                + metadata.getJDBCMinorVersion());

        System.out.println("Valid: " + connection.isValid(5));
    }

Metadata values identify the actual runtime, but do not replace testing. A driver may report a JDBC compatibility level while omitting optional features or server-specific types. `Connection.isValid(timeout)` only tests connectivity according to the driver's implementation; you must still execute business SQL.

### JDBC operations to include in integration tests

| Category | Test on staging database | What to verify |
|---|---|---|
| Connection | Acquire connection via DataSource/pool and run a lightweight query | Driver, credentials, DNS, firewall, and TLS all work |
| Transaction | Commit, rollback, isolation, and auto-commit | Transaction semantics remain unchanged after upgrade |
| Prepared statement | Bind actual data types | Java/SQL type mapping and parameter binding are accurate |
| Batch | Batch insert/update at production-like sizes | Update counts, mid-batch failures, and rollbacks behave properly |
| Generated keys | Insert and fetch generated keys | Driver returns expected keys per database |
| LOB/Array | Read/write `Blob`, `Clob`, `NClob`, `SQLXML`, and `Array` if used | Resources close cleanly without retaining locators beyond transactions |
| Timeout | Query timeout, pool acquisition timeout, and network timeout | Requests do not hang indefinitely when the DB is slow or disconnected |
| Failover | Drop staging connection or switch primary per supported scenario | Pool evicts broken connections and recovers cleanly |
| TLS | Connect using production-like truststore/client certificate | Chain, hostname, and algorithms are accepted |
| Concurrency | Concurrent transactions and connections | No data loss, deadlocks, or unexpected pool exhaustion |

Do not run destructive tests on production. Use a dedicated staging schema and test data that can be rolled back or cleaned up safely.

## 4. Test JDBC 4.5 MR5 when the application uses new features

If the application uses `JSON` or `DECFLOAT`, verify database capabilities via metadata and real read/write operations. JDBC 4.5 maps `JSON` to `String` and `DECFLOAT` to `BigDecimal`.

Example writing JSON:

    String sql = """
            INSERT INTO integration_probe (probe_id, payload)
            VALUES (?, ?)
            """;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setString(1, "jdk26-probe");
        statement.setObject(
                2,
                "{\"status\":\"ok\"}",
                JDBCType.JSON
        );
        statement.executeUpdate();
    }

Example writing DECFLOAT:

    BigDecimal value = new BigDecimal("12345678901234567890.123456789");

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(
                 "INSERT INTO decimal_probe (probe_id, amount) VALUES (?, ?)")) {

        statement.setString(1, "jdk26-probe");
        statement.setObject(2, value, JDBCType.DECFLOAT);
        statement.executeUpdate();
    }

DDL syntax for creating `JSON`/`DECFLOAT` columns is database-specific. Do not copy table definitions from one vendor to another. Verify precision, scale, `NULL` handling, large values, and round-trip reading via `getString` or `getBigDecimal`.

If using `Connection.enquoteIdentifier`/`enquoteLiteral` or the JDBC 4.5 MR5 SQL escape region, run dedicated tests against the deployed driver. In particular, the `{\\ ... \\}` syntax used to suppress JDBC escape and parameter marker processing within an SQL region requires an MR5-capable driver. Do not assume an older driver understands that syntax just because code compiles.

`Array`, `Blob`, `Clob`, `NClob`, and `SQLXML` extend `AutoCloseable` in JDBC 4.5. Test closing them via try-with-resources on both success and exception paths. Check whether the driver still permits operations after transaction/connection completion; never hold locators past the lifecycle guaranteed by the driver.

## 5. Test connection pools and wrappers

Applications rarely invoke drivers directly, instead going through a connection pool, proxy, or ORM framework. Testing the driver in isolation is therefore insufficient.

Verify the following scenarios:

1. Start a fresh pool on the target JDK and verify it loads the right driver.
2. Borrow a connection, execute a query, commit/rollback, and return the connection to the pool.
3. Borrow that connection again and verify session state is reset per the pool's contract.
4. Force a connection timeout or close the staging socket; verify the pool evicts the broken connection.
5. Test maximum pool size limits, acquisition timeouts, and leak detection.
6. Shut down the application; verify the pool closes connections and background threads.
7. Verify proxies/wrappers implement or forward new JDBC methods properly.

JDK 26 adds default methods to `Connection`. Drivers or wrappers with matching method signatures of incompatible visibility, or classes implementing multiple interfaces with conflicting default methods, may require upgrades. Check driver and pool release notes rather than checking compilation alone.

Do not inflate maximum pool size to mask database latency. Pool limits must match database server connection limits and application replica counts. When deploying multiple replicas, calculate total cluster-wide maximum connections, not just per instance.

## 6. Test HTTP/1.1, HTTP/2, and HTTP/3 protocols

JDK 26 adds HTTP/3 support to **java.net.http.HttpClient** via JEP 517. You can select `HttpClient.Version.HTTP_3` as the preferred version. This is a stable Java SE API requiring no `--enable-preview`.

Protocols have distinct transport characteristics:

| Protocol | Transport | Network conditions to verify |
|---|---|---|
| HTTP/1.1 | TCP, typically over TLS for HTTPS | TCP port, proxies, and certificates |
| HTTP/2 | TCP + TLS, ALPN `h2` negotiation | TCP, TLS, ALPN, and server/proxy support |
| HTTP/3 | QUIC over UDP, TLS 1.3 inside QUIC, ALPN `h3` | UDP, QUIC forwarding, TLS 1.3, server/CDN, and proxy routes |

HTTP/3 does not run over TCP. A firewall allowing TCP/443 while blocking UDP/443 prevents HTTP/3 establishment, causing the client to use a fallback protocol if the connection path permits. Proxies, VPNs, load balancers, TLS inspection appliances, and NAT can also affect outcomes.

Do not conclude HTTP/3 is active simply because a server advertises support. Inspect the actual response HTTP version or server-side logs.

### Probing HTTP/3 with JDK 26

    import java.net.URI;
    import java.net.http.HttpClient;
    import java.net.http.HttpRequest;
    import java.net.http.HttpResponse;
    import java.time.Duration;

    public class HttpProtocolProbe {
        public static void main(String[] args) throws Exception {
            URI uri = URI.create(args[0]);

            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_3)
                    .connectTimeout(Duration.ofSeconds(10))
                    .build();

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(20))
                    .GET()
                    .build();

            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString()
            );

            System.out.println("Preferred: " + client.version());
            System.out.println("Negotiated: " + response.version());
            System.out.println("Status: " + response.statusCode());
        }
    }

Compile and run:

    javac --release 26 -d out src/HttpProtocolProbe.java
    java -cp out HttpProtocolProbe https://service.example.com/health

`client.version()` shows the configured preference; `response.version()` shows the actual negotiated response version. If HTTP/3 was requested yet the response used HTTP/2 or HTTP/1.1, log the fallback and investigate the network path/server. Fallback is not necessarily an application bug if fallback is permitted; however, if SLAs require HTTP/3, identify the cause and acceptance thresholds.

Run the same probe with `HTTP_2` and `HTTP_1_1` for a baseline. Target staging endpoints configured for the versions under test rather than an internal endpoint whose proxy terminates TLS without QUIC support.

## 7. Test HTTP/3 across proxies, firewalls, and load balancers

For HTTP/3 to operate end-to-end from client to endpoint, verify each hop along the path:

- DNS returns appropriate records and the endpoint advertises HTTP/3 via a mechanism supported by the client.
- UDP/443 is permitted through firewalls and NAT.
- Load balancers/CDNs support QUIC and forward to origins according to configuration.
- Proxies/VPNs do not force traffic onto paths supporting only HTTP/1.1 or HTTP/2.
- The server supports TLS 1.3 and ALPN `h3`.
- Certificate chains, hostnames, and truststores are valid.
- HTTP/2/HTTP/1.1 fallback paths continue working if required by design.

Do not enable HTTP/3 on the client and assume all requests travel over QUIC. Check `response.version()`, server/load balancer logs, and network telemetry. If HTTP/3 is unavailable in an environment, clarify whether the application falls back, retries, or rejects the request per SLA.

If the system uses a proxy or custom `SSLContext`, test using that exact configuration. Never install a trust-all `TrustManager` or disable hostname verification to make handshakes succeed; doing so invalidates an essential part of security testing.

## 8. Verify TLS and certificates for database and HTTP endpoints

A successful TCP connection does not prove TLS handshakes and certificate validation succeed. For each endpoint, check:

1. Negotiated TLS protocol.
2. Selected cipher suite and key exchange.
3. Signature scheme matching the certificate.
4. Certificate chain reaching a trusted trust anchor.
5. SAN matching the endpoint hostname.
6. Certificate within validity period.
7. Algorithm constraints not blocking algorithms or key sizes.
8. Client certificate sent and verified properly when using mutual TLS.

For HTTP clients, use a production-like `SSLContext`/truststore. For JDBC, TLS configuration depends on the driver/database; consult vendor docs to enable certificate and hostname verification. There is no universal JDBC URL property across all databases.

Enable JSSE handshake debugging in test environments when needed:

    java -Djavax.net.debug=ssl:handshake,trustmanager -cp out TlsProbe

For HTTP/3, QUIC embeds TLS 1.3 into the QUIC transport; do not rely solely on TLS-over-TCP logs to verify HTTP/3. Combine `response.version()`, server/QUIC logs, and appropriate packet telemetry.

JDK 26 removes several decommissioned AffirmTrust root certificates from the default `cacerts`. SunJSSE also applies distrust changes for certain certificates anchored to Chunghwa root CAs according to the timelines stated in release notes. Consequently, connections that worked on older JDKs may fail after upgrading. Inspect actual chains and trust anchors; obtain updated certificates from CAs via PKI procedures instead of re-adding distrusted roots or relaxing policies to mask errors.

## 9. Check security properties and algorithm constraints

Java cryptographic policies span several distinct scopes:

| Property | Scope |
|---|---|
| `jdk.certpath.disabledAlgorithms` | Algorithms and constraints blocked during certificate path validation |
| `jdk.tls.disabledAlgorithms` | Protocols, ciphers, key exchanges, signatures, and key sizes in TLS/DTLS |
| `jdk.jar.disabledAlgorithms` | Algorithms used to verify JAR signatures |
| `jdk.crypto.disabledAlgorithms` | Supported JCA/JCE services such as `Cipher`, `KeyStore`, `MessageDigest`, and `Signature` |
| `jdk.security.legacyAlgorithms` | Flags legacy algorithms so security tools can emit warnings |
| `jdk.tls.legacyAlgorithms` | Legacy TLS algorithms SunJSSE uses only when no stronger choice exists |
| `crypto.policy` | Cryptographic strength limits under jurisdiction policy |

JDK 26 adds `jdk.crypto.disabledAlgorithms`; initially it disables no algorithms by default. Initial scope covers `Cipher`, `KeyStore`, `MessageDigest`, and `Signature`. Do not assume this property governs every service or provider.

Inspect security settings:

    java -XshowSettings:security -version

Inspect properties from within the application:

    import java.security.Security;

    String[] names = {
        "jdk.certpath.disabledAlgorithms",
        "jdk.tls.disabledAlgorithms",
        "jdk.jar.disabledAlgorithms",
        "jdk.crypto.disabledAlgorithms",
        "jdk.security.legacyAlgorithms",
        "jdk.tls.legacyAlgorithms",
        "crypto.policy"
    };

    for (String name : names) {
        System.out.println(
                name + " = " + Security.getProperty(name)
        );
    }

If the runtime applies system property overrides, record both `System.getProperty(...)` and `Security.getProperty(...)`. On JDK 27, you can inspect security properties of a running process via:

    jcmd <pid> VM.security_properties

This command is a JDK 27 utility; do not assume it exists in JDK 26. Some security properties are read and cached when security classes initialize. When testing configuration changes, launch a fresh process instead of merely calling `Security.setProperty()` inside a long-lived JVM.

## 10. Test providers and the algorithms actually used

Listing providers shows only registered services. It does not prove a specific operation succeeds with your key types, parameters, algorithm constraints, and real data.

Inspect providers:

    for (Provider provider : Security.getProviders()) {
        System.out.println(
                provider.getName() + " " + provider.getVersionStr()
        );
    }

Then run tests matching application usage:

- `MessageDigest`: compute digests and compare against expected outputs.
- `Cipher`: generate keys, encrypt/decrypt round-trip, and verify AEAD tags.
- `Signature`: sign and verify using keys of the exact type.
- `KeyStore`: load, read aliases, retrieve certificates/private keys, and perform signing.
- `CertPath`: validate certificate chains against actual trust anchors.
- TLS: complete handshakes with real endpoints using a production-like trust manager.

Example checking a JCA/JCE algorithm:

    Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
    System.out.println("Provider: " + cipher.getProvider().getName());

    int maxAesKeyBits = Cipher.getMaxAllowedKeyLength("AES");
    System.out.println("Max AES key length: " + maxAesKeyBits);

If using an HSM or third-party provider, test through that exact provider. Do not rely on a `SunJCE` smoke test to claim production HSMs support the same algorithm. Check provider order, provider loading mechanisms, and provider JAR signature verification as well.

## 11. Check PKCS12, PBMAC1, and legacy keystores

PKCS12 is the recommended keystore format for new deployments. JDK 26 adds PBMAC1 support for PKCS12 integrity protection. However, existing keystore files continue using the algorithms they were created with; upgrading the runtime does not automatically reformat files.

List a keystore with the target JDK:

    keytool -list -v -keystore service.p12 -storetype PKCS12

In integration tests, verify:

- The file loads on the exact target JDK/vendor.
- Aliases and entry types match expectations.
- Certificate chains and validity dates are intact.
- Private keys are retrievable with the proper credentials.
- Keys can perform required signing/verification or handshakes.
- Files created on the newer JDK are readable by every downstream runtime/tool requiring support.

If enabling PBMAC1 on new PKCS12 files, check the `keystore.pkcs12.macAlgorithm` property and test reading the file across all target runtimes. Do not assume external tools like OpenSSL or older JDKs share the same PBMAC1 support.

JDK 26 warns on JKS/JCEKS usage and steers users toward PKCS12. For legacy keystores, migrate a copy:

    keytool -importkeystore -srckeystore legacy.jks -srcstoretype JKS -destkeystore migrated.p12 -deststoretype PKCS12

Then verify aliases, entries, certificate chains, and cryptographic operations using the new file before updating production config. Do not delete the original until restoration and rollback procedures are verified.

## 12. Verify JAR signatures and custom providers

Use `jarsigner` from the target JDK to verify artifacts:

    jarsigner -verify -strict -verbose -certs application.jar

Read all warnings regarding digests, signature algorithms, certificate chains, timestamps, and disabled algorithms. A JAR may carry a signature yet still fail current policy requirements. If your process requires certificate revocation checking, evaluate `-revCheck` in an environment with OCSP/CRL access.

If using a custom JCE provider, verify the provider JAR and test loading it in the exact distribution. Oracle JDK enforces provider signature verification; a provider JAR signed with a legacy/expired JCE certificate may be rejected even if the same provider runs on another OpenJDK build. Work with the vendor to obtain a validly signed build; never disable provider signature checks to force loading untrusted JARs.

If your JAR signing pipeline uses ML-DSA, verify both signing and verification across all target JDKs/toolchains rather than checking only on the build machine.

## 13. Check post-quantum changes when targeting JDK 27

JDK 27 introduces hybrid key exchange for TLS 1.3, including named groups such as:

- `X25519MLKEM768`
- `SecP256r1MLKEM768`
- `SecP384r1MLKEM1024`

`X25519MLKEM768` is enabled by default with high priority. However, client support for a group does not guarantee the handshake uses it; servers, proxies, and intermediaries must also support it. Inspect the actual group in TLS 1.3 `ServerHello`/handshake telemetry and server logs. If a hybrid group is not negotiated, record which fallback group is used.

JDK 27 also changes the default PKCS#8 encoding of ML-KEM/ML-DSA private keys to `seed`. Systems still running JDK 26 or older tools must verify they can read this format. When generating keys on JDK 27 for exchange with older runtimes, JDK 27 provides properties to select the compatible `expandedKey` encoding:

    -Djdk.mlkem.pkcs8.encoding=expandedKey
    -Djdk.mldsa.pkcs8.encoding=expandedKey

Apply only the property relevant to the algorithm actually in use, and set it before key generation/translation. Verify keys via actual encapsulate/decapsulate or sign/verify operations on both runtimes; do not merely compare Base64 strings or PKCS#8 file sizes.

These JDK 27 changes are not prerequisites for a JDK 26 application to operate. They are dedicated checks whenever JDK 27 is a deployment target or when key material is exchanged across versions.

## 14. Run tests in a production-like staging environment

An effective test suite must exercise the same components and network paths as production:

1. Use the exact JDK vendor/build, container image, and JVM arguments.
2. Use the exact JDBC driver, pool, database version, and comparable schema.
3. Use the exact truststore, certificate chains, client certificates, and providers.
4. Route through the same proxies, firewall rules, DNS, load balancers, and CDNs.
5. Test HTTP/1.1, HTTP/2, and HTTP/3 per actual requirements.
6. Test TLS handshakes, certificate validation, and algorithm constraints.
7. Execute transactions, batches, timeouts, rollbacks, failovers, and pool exhaustion tests.
8. Verify keystores, JAR signatures, and custom providers.
9. Run load tests long enough to observe connection churn, timeouts, memory, and retries.
10. Repeat on JDK 27 if it is a target runtime, including hybrid TLS and key encoding if used.

Do not use an arbitrary public internet endpoint to conclude your production route supports HTTP/3. Test against an endpoint you control or a staging environment mirroring your CDN/proxy/load balancer setup.

## 15. Monitor during rollout and prepare rollback

Roll out incrementally to contain blast radius:

| Phase | Action | Advancement criteria |
|---|---|---|
| Lab | Test APIs, drivers, protocols, and policies on the target JDK | Technical test suite passes |
| Staging | Run integration, load, failover, and security tests across production-like infrastructure | No unexplained compatibility errors |
| Canary | Route a slice of traffic or one instance to the new JDK | Error rates, latency, DB pool, and TLS remain stable |
| Expansion | Gradually increase instance share | KPIs hold steady over representative load cycles |
| Completion | Standardize runtime and update operational docs | Evidence and tested rollback procedure in place |

Monitor at minimum:

- JDBC connection failures, acquisition timeouts, validation failures, and pool exhaustion.
- `SQLState`, vendor error codes, transaction rollbacks, and query latency.
- HTTP response versions, status codes, retries, connect/request timeouts, and TLS failures.
- TLS protocols, ciphers/groups, certificate validation, and handshake failures.
- Provider load failures, disabled algorithm exceptions, and JAR signature warnings.
- CPU, memory, GC, thread counts, and file descriptors.
- Ratios of actual HTTP/3 usage versus HTTP/2/HTTP/1.1 fallbacks.

Rollback must retain the old JDK, compatible drivers/keystores/configs, and verified artifacts. If the new JDK creates keystores or private keys in a format unreadable by the older runtime, verify backward readability before releasing. Avoid changing key/keystore formats in the same release as a JDK upgrade unless compatibility and recovery are planned.

## 16. Failure triage table during testing

| Symptom | Potential causes | Next evidence to gather |
|---|---|---|
| JDBC driver fails to load or throws linkage error | Outdated driver, module/classpath issue, dependency conflict, or default method clash | Driver version, class loading logs, vendor compatibility matrix |
| Connection timeout | DNS, firewall, overloaded DB, exhausted pool, or slow TLS handshake | Pool metrics, network trace, DB logs, TLS debug |
| `JSON`/`DECFLOAT` fails to bind | Driver/server lacks type support or differs in mapping | `DatabaseMetaData`, driver docs, and round-trip test |
| HTTP response uses HTTP/2 despite requesting HTTP/3 | UDP/QUIC blocked, peer lacks support, proxy/CDN does not forward, or fallback | `response.version()`, server/QUIC logs, firewall telemetry |
| `SSLHandshakeException` | Trust chain, hostname, TLS version, signature/group, or disabled policy | JSSE debug, certificate chain, security properties |
| `CertPathValidatorException` | Untrusted CA, expired certificate, or algorithm constraints | CertPath debug, truststore, and issuer chain |
| `NoSuchAlgorithmException` | Provider lacks service or algorithm is blocked by policy | Provider list, exact service name, and disabled property |
| `KeyStore` load fails | Password, MAC, format, PBMAC1, or provider compatibility | `keytool` output and load test on downstream runtimes |
| JAR signature warning/error | Weak digest/signature algorithm, certificate, or timestamp | `jarsigner -strict` output and policy |
| Provider fails with `SecurityException` | JCE provider JAR not authenticated by JDK distribution | `jarsigner -verify` and code-signing certificate |

Preserve original exceptions, `SQLState`, vendor codes, and relevant security debug logs. Do not collapse all failures into a generic "new JDK incompatible" message; classify by JDBC, network, TLS, provider, keystore, or artifact signing layer.

## 17. Pre-release checklist

- [ ] Verified exact JDK vendor/build/runtime of the service.
- [ ] Checked JDBC driver and connection pool against support matrices.
- [ ] Executed transactions, prepared statements, batches, timeouts, and rollbacks.
- [ ] Tested `JSON`/`DECFLOAT`, LOB/Array, and JDBC 4.5 APIs if used by the application.
- [ ] Tested database TLS with real truststores and hostname verification.
- [ ] Tested HTTP/1.1, HTTP/2, and HTTP/3 across production-like network paths.
- [ ] Verified `response.version()` instead of looking only at client settings.
- [ ] Checked UDP/QUIC, proxies, firewalls, load balancers, and fallback behavior.
- [ ] Inspected active security properties and distinguished disabled from legacy algorithms.
- [ ] Executed real cryptographic operations through the deployed providers.
- [ ] Tested PKCS12/PBMAC1 and readability across all downstream runtimes.
- [ ] Verified JAR signatures and custom providers.
- [ ] If targeting JDK 27, verified hybrid TLS groups and ML-KEM/ML-DSA key encodings where used.
- [ ] Completed staging, load, failover, and canary testing.
- [ ] Prepared and tested rollback, including keystore/key formats and the prior runtime.

## Official documentation

- [JEP 517 — HTTP/3 for the HTTP Client API](https://openjdk.org/jeps/517): HTTP/3 support in JDK 26's Java HTTP Client API.
- [Java SE 26 API — HttpClient](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html): selecting HTTP version, connect timeout, and actual response version.
- [Java SE 26 API — HttpClient.Version](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Version.html): HTTP/1.1, HTTP/2, and HTTP/3.
- [Java SE 26 API — java.sql package](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/package-summary.html): JDBC 4.5 MR5 and API updates.
- [Java SE 26 API — DatabaseMetaData](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/DatabaseMetaData.html): metadata on database, driver, and SQL types.
- [Oracle — JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): JDBC 4.5, HTTP/3, PBMAC1, security properties, and truststore/provider changes.
- [Oracle — Security Properties File, Java SE 26](https://docs.oracle.com/en/java/javase/26/security/security-properties-file.html): security properties, includes, overrides, and viewing config.
- [Oracle — Java Cryptography Architecture Reference Guide, Java SE 26](https://docs.oracle.com/en/java/javase/26/security/java-cryptography-architecture-jca-reference-guide.html): providers, `KeyStore`, and cryptographic services.
- [Java Security Standard Algorithm Names, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/security/standard-names.html): standard names for `Cipher`, `Signature`, `MessageDigest`, and algorithms.
- [Oracle — keytool Command, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/keytool.html): inspecting, creating, and converting keystores.
- [Oracle — jarsigner Command, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jarsigner.html): verifying JAR signatures, strict mode, and revocation checks.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): hybrid TLS key exchange, ML-KEM/ML-DSA PKCS#8 encoding, and `jcmd VM.security_properties`.
- [Java SE 27 API — HttpClient](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html): confirms HTTP Client API continues in JDK 27.
- [Java SE 27 API — java.sql package](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/package-summary.html): confirms JDBC 4.5 continues in JDK 27.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP/3 protocol over QUIC.
- [RFC 9001 — Using TLS to Secure QUIC](https://www.rfc-editor.org/rfc/rfc9001.html): TLS 1.3 and securing the QUIC handshake.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS 1.3 protocol.

A safe JDK upgrade must prove three layers: JDBC drivers and databases execute transactions properly; HTTP/TLS negotiate expected protocols across real network paths; and providers/security policies accept active keys, certificates, and signatures. JDK 26 adds HTTP/3 and JDBC 4.5 alongside security updates; JDK 27 brings hybrid TLS and key encoding changes. Roll out only after verifying with the exact runtime, exact dependencies, and production-like configurations.
