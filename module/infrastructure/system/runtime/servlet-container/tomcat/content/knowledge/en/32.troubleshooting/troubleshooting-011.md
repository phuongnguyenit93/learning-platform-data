# Certificate Errors, TLS Handshake Failures, and Protocol Mismatches

When a Java application running on Apache Tomcat serves HTTPS, a connection can only enter the HTTP layer after both endpoints complete the TLS handshake. Consequently, a certificate error or protocol negotiation failure typically prevents browsers, API clients, or load balancers from ever sending an HTTP request to the application. Access logs may contain no record of the request; critical clues usually reside in connector logs, JVM TLS debug logs, or client-side connection inspection tools.

This lesson guides you through diagnosing errors such as expired certificates, hostname mismatches, missing certificate chains, SNI selecting the wrong certificate, no common TLS version or cipher suite, failed client certificate authentication, and misconfigured HTTPS ports. Examples use the HTTP/1.1 NIO connector and `SSLHostConfig` configurations common in modern Tomcat releases. Actual attribute names and TLS capabilities depend on the Tomcat version, JDK, JSSE provider, or OpenSSL Native library in use; always verify configuration against documentation for your exact deployed version.

## 1. Identifying the Error at the Right Layer

An HTTPS connection typically progresses through: TCP setup, sending TLS ClientHello, negotiating protocol version and cryptographic algorithms, server presenting its certificate, client verifying server identity, and both sides completing key exchange and handshake confirmation. When mutual TLS (mTLS) is enabled, the server also requests a client certificate and validates it against a configured truststore.

Only after these steps does the client send an HTTP request. Therefore, distinguish three failure categories:

- **TCP or routing errors:** timeout, connection refused, reset. Inspect DNS, firewalls, listeners, ports, and proxy paths before investigating certificates.
- **TLS errors:** certificate verify failed, hostname mismatch, `unknown_ca`, `protocol_version`, `handshake_failure`, `bad_certificate`, or `no_application_protocol`. TCP reached the TLS endpoint, but the handshake did not complete.
- **HTTP or application errors:** receiving HTTP statuses such as 400, 401, 404, or 500 after TLS succeeds. Investigate the connector, reverse proxy, or application; replacing certificates will not resolve HTTP-layer errors.

A TLS alert message does not always pinpoint a single cause. The same `handshake_failure` can occur when there is no common cipher suite, an unsuitable certificate, a rejected client certificate, or a JDK security policy disabling an algorithm. Combine messages from both sides with configuration and independent checks.

| Symptom | Common cause | First check |
|---|---|---|
| Browser reports untrusted certificate | Missing intermediate CA, untrusted CA, self-signed cert, or broken chain | Inspect the full certificate chain sent by the endpoint |
| `ERR_CERT_COMMON_NAME_INVALID` or hostname mismatch | SAN lacks the accessed hostname; SNI causes the server to return another virtual host's cert | Check SAN and retry with the exact SNI |
| `certificate has expired` or `not yet valid` | Certificate expired, not yet active, or host clock skewed | Check `notBefore`, `notAfter`, and system time |
| `protocol_version` | Client and server share no common TLS version | Test TLS 1.2 and TLS 1.3 separately; check JDK and `protocols` config |
| `handshake_failure` or `no cipher suites in common` | No compatible cipher suite, signature algorithm, or key-exchange group | Compare ciphers and algorithms supported by both sides |
| `unknown_ca`, `certificate_required`, `bad_certificate` | Client does not trust server CA, or server rejects client cert in mTLS | Identify which side sent the alert and inspect the corresponding truststore |
| `wrong version number`, TLS bytes appearing in HTTP logs | Client connects via HTTPS to an HTTP port, HTTP to an HTTPS port, or proxy uses wrong upstream protocol | Verify protocol and listening port at each hop |
| `no_application_protocol` | Both sides fail ALPN negotiation, often tied to HTTP/2 | Inspect ALPN, JDK version, connector, and proxy |

## 2. Identifying Where TLS Terminates

Before editing Tomcat, map the connection path. In a simple setup, clients connect directly to Tomcat's HTTPS connector. In production architectures, TLS often terminates at a load balancer, ingress controller, API gateway, or reverse proxy; the hop from proxy to Tomcat may use internal HTTP or a second TLS session.

For example, `Client --HTTPS--> Load Balancer --HTTP--> Tomcat` uses two different protocols across the two hops. The public certificate is presented by the load balancer; swapping Tomcat's keystore will not fix client certificate warnings. In `Client --HTTPS--> Load Balancer --HTTPS--> Tomcat`, certificates and trust policies must be checked independently on both hops. The proxy may validate the backend certificate using its own truststore and may need to send the right SNI when connecting to Tomcat.

Follow these steps:

1. Record the hostname, port, timestamp, affected clients, and verbatim error message. Never put passwords, private keys, or tokens into shared tickets or logs.
2. Identify the exact endpoint the client connects to. Verify DNS, IP address, listeners, and ports on the load balancer, proxy, or Tomcat.
3. Determine which device performs the initial TLS handshake. If multiple TLS hops exist, test each hop from its actual source network.
4. Record the Tomcat version, JDK, TLS provider, and active connector config. Do not infer TLS capabilities from the Tomcat version alone.
5. Compare a working client against a failing client. Differences in JDK, OS, truststore, proxy, TLS version, and ciphers quickly narrow the cause.

## 3. Inspecting the Server Certificate and Certificate Chain

### 3.1. Hostname, SAN, and SNI

Clients validate server hostnames against the certificate's Subject Alternative Name (SAN). For modern clients, do not rely on Common Name (CN) instead of SAN. If users access `https://api.example.com`, the certificate must include a SAN matching `api.example.com`. A wildcard certificate like `*.example.com` matches only a single subdomain label, such as `api.example.com`, and does not match `v1.api.example.com` or `example.com`.

Server Name Indication (SNI) is a ClientHello extension allowing the client to send its intended hostname before the server selects a certificate. Tomcat can configure multiple `SSLHostConfig` elements on one connector; if SNI is missing or mismatched, the server may return the default certificate. Connecting directly by IP often exposes this issue because clients may omit SNI compared to DNS access.

Inspect the certificate actually returned by the endpoint:

```bash
openssl s_client -connect api.example.com:8443 \
  -servername api.example.com -showcerts
```

The `-servername` flag is critical when testing SNI. Omitting it may return the default certificate instead of the application hostname's certificate. Compare outputs with the right SNI, a different SNI, and no SNI when verifying virtual host setups.

Save the leaf certificate to a PEM file to inspect its details:

```bash
openssl x509 -in server-leaf.pem -noout \
  -subject -issuer -dates -ext subjectAltName
```

Check SAN against the client's hostname, issuer against the expected CA, and `notBefore`/`notAfter` against current time. If the certificate appears not yet valid or expired, check both server and client system clocks; clock skew can cause a valid certificate to fail validity checks.

### 3.2. Certificate Chains and Truststores

A server certificate chain normally consists of a leaf certificate plus one or more intermediate CAs leading to a root CA. Servers typically need to send the leaf along with necessary intermediates; clients already hold trusted root CAs in their local truststore. A missing intermediate is a common reason some clients report chain errors while others connect successfully because they cached or pre-installed the intermediate.

Distinguish two types of keystores:

- **Server keystore:** holds the private key and corresponding server certificate, usually as a `PrivateKeyEntry` with its certificate chain. Tomcat uses this to prove server identity during the handshake.
- **Truststore:** holds CAs or certificates trusted by a party. On a Tomcat connector with mTLS enabled, the truststore verifies client certificates. For outbound connections, a Java app or proxy may use its own truststore to verify external servers.

Do not confuse the JVM truststore with the connector keystore. Adding a CA to a truststore does not give Tomcat a private key; conversely, installing a server certificate into a keystore does not make clients trust the issuing CA automatically.

Inspect a PKCS12 keystore's contents:

```bash
keytool -list -v -keystore conf/app-server.p12 -storetype PKCS12
```

Enter the password when prompted. The entry used for HTTPS must be a `PrivateKeyEntry` containing the private key and proper chain; a standalone `trustedCertEntry` cannot serve as a server key pair. Verify the selected alias, number of certificates in the chain, subject, issuer, and expiration dates. Never record keystore passwords in shell history or share output containing secret data.

To verify the chain from the client side against an approved CA bundle:

```bash
openssl s_client -connect api.example.com:8443 \
  -servername api.example.com -showcerts \
  -verify 5 -verify_return_error -CAfile ca-bundle.pem
```

Inspect `Verify return code` and certificate details. `ca-bundle.pem` must be the test environment's trusted CA set. Never add an arbitrary root CA to the bundle just to make the check pass; verify its fingerprint and issuer first.

### 3.3. Certificate and Private Key Must Form a Pair

Tomcat must hold the private key matching the public key in the leaf certificate. Replacing the certificate file while keeping an old private key can prevent the SSL host from starting or cause handshakes to fail. For PEM files, compare the SHA-256 fingerprint of the public key extracted from both certificate and private key:

```bash
openssl x509 -in server-cert.pem -pubkey -noout \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

openssl pkey -in server-key.pem -pubout \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256
```

Both fingerprints must match. Protect the private key file throughout testing; never send it via chat, tickets, or logs. Beyond key-pair matching, verify that the algorithm, key length, Key Usage, and Extended Key Usage satisfy client TLS policies.

## 4. Checking TLS Versions, Cipher Suites, and Algorithms

During the handshake, client and server must agree on compatible security parameters, including TLS version, cipher suite, signature algorithm, key exchange group, and JDK/provider cryptographic policies. If a client only supports algorithms disabled on the server, the handshake can fail with `protocol_version` or `handshake_failure`.

Test each TLS version independently:

```bash
openssl s_client -connect api.example.com:8443 \
  -servername api.example.com -tls1_2 -brief

openssl s_client -connect api.example.com:8443 \
  -servername api.example.com -tls1_3 -brief
```

If TLS 1.2 succeeds while TLS 1.3 fails, inspect TLS 1.3 support in the JDK/provider, connector settings, and TLS 1.3 cipher policies. If both fail, re-check the endpoint, SNI, certificate, and logs on both sides. Results from OpenSSL on an admin machine do not prove that every Java client or production device shares the same algorithm set.

Common causes include:

- An outdated JDK or provider lacking the TLS version requested by clients.
- `protocols` configuration restricting the server to versions unsupported by clients.
- `jdk.tls.disabledAlgorithms` or provider security policy disabling the certificate's algorithm, key size, or signature.
- Server configured only with an RSA certificate while client or config requires an incompatible authentication type, or vice versa for ECDSA.
- Overly restrictive cipher suite list, or cipher names incompatible with the active TLS provider.
- Legacy clients supporting only TLS 1.0/1.1 or weak algorithms disabled by modern security baselines.

Prefer TLS 1.2 and TLS 1.3 wherever clients, JDK, and infrastructure support them. Never re-enable SSLv3, TLS 1.0, TLS 1.1, weak ciphers, or obsolete algorithms just to let an old client connect. If legacy client support is temporarily unavoidable, scope it tightly, assess the risk, and plan either a client upgrade or an isolated compatibility endpoint during migration.

TLS 1.3 cipher suites follow different naming and negotiation rules than TLS 1.2. Do not copy a TLS 1.2 cipher list mechanically into a TLS 1.3 configuration. Use cipher lists supported by your current JDK/provider and validate with live connections.

## 5. Checking Tomcat HTTPS Connector Configuration

With `SSLHostConfig`, the connector must enable SSL and define at least one valid certificate configuration. The following example illustrates a PKCS12 keystore on an HTTPS connector:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="${catalina.base}/conf/app-server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="${keystore.password}"
            certificateKeyAlias="tomcat" />
    </SSLHostConfig>
</Connector>
```

This is a structural example, not a complete configuration for every environment. `${keystore.password}` works only when Tomcat is configured with an appropriate property source; do not assume arbitrary environment variables expand automatically inside `server.xml`. Supply secrets through your platform's supported secret/property mechanism, restrict file permissions, and never commit real passwords to a repository. If using relative paths, verify they resolve against `catalina.base` as intended.

When auditing the connector, check each item in turn:

1. `port` matches the port clients or proxies actually connect to.
2. `SSLEnabled="true"` is set on the HTTPS connector.
3. `protocol` is a valid connector implementation for your Tomcat version.
4. The keystore file exists, is readable by the Tomcat user, and uses the right store type and password.
5. The alias points to a `PrivateKeyEntry` with the right private key and chain.
6. `SSLHostConfig` matches the SNI sent by clients. If multiple TLS virtual hosts exist, check both the default host and each `hostName`.
7. `protocols` does not exclude all versions needed by legitimate clients.
8. Startup logs show no keystore loading, config parsing, or SSL host initialization errors.

When using PEM files instead of a keystore, Tomcat supports configuring the certificate file, private key file, and chain file on the `Certificate` element in supported versions. Ensure the chain file contains the required intermediates and the private key matches the certificate. Consult the documentation for your Tomcat version before switching between PEM, JSSE, and OpenSSL syntax.

Do not mix legacy connector SSL attributes with `SSLHostConfig` elements in ways unsupported by your Tomcat version. When upgrading Tomcat, review deprecation warnings and adopt the SSL configuration recommended by the target version's docs.

## 6. Diagnosing Client Certificate Authentication (mTLS)

With mTLS, the server requires clients to prove their identity using a certificate. The server must trust the CA that issued the client certificate; the client must also trust the server certificate as in regular TLS. The two directions use distinct truststores and must be investigated separately.

Example required-mTLS configuration on Tomcat:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">
    <SSLHostConfig
        protocols="TLSv1.2,TLSv1.3"
        certificateVerification="required"
        truststoreFile="${catalina.base}/conf/client-ca.p12"
        truststoreType="PKCS12"
        truststorePassword="${client.truststore.password}">
        <Certificate
            certificateKeystoreFile="${catalina.base}/conf/app-server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="${keystore.password}" />
    </SSLHostConfig>
</Connector>
```

Enable `certificateVerification="required"` only when all required clients actually possess valid certificates. If a client sends no certificate, an expired certificate, lacks an intermediate, is signed by an untrusted CA, or fails algorithm constraints, the handshake fails. `optional` may suit transitional designs, provided the application explicitly defines how unauthenticated clients are handled. Never relax verification modes to hide trust-chain bugs.

When mTLS fails, check:

- Whether the client actually sends a certificate when requested by the server.
- Whether the client selects the right certificate and private key, especially when multiple certificates exist in its store.
- Whether the client certificate is valid, includes a complete chain, and is issued by a CA Tomcat trusts.
- Whether the truststore is configured on the right `SSLHostConfig` with the right path, format, and password.
- Whether `certificateVerification`, chain depth, and algorithms align with the CA and client.
- If a proxy sits in front, whether the proxy terminates mTLS or passes TLS through untouched. Many TLS-terminating proxies start a fresh handshake to the backend; the original client certificate is not automatically presented in the backend handshake.

Do not confuse TLS client-certificate authentication with application-level user authentication. HTTP Basic, sessions, JWTs, or role authorization are processed only after the TLS handshake succeeds.

## 7. Distinguishing Protocol, Port, and ALPN Errors

Some errors look like certificate issues when client and server are actually speaking different protocols.

- Client sends plain HTTP to an HTTPS port: Tomcat receives plaintext HTTP bytes while expecting a TLS ClientHello and may log parsing or invalid-data errors.
- Client sends HTTPS to an HTTP port: the HTTP connector performs no TLS handshake; logs may show binary bytes starting with `0x16` or invalid characters in the HTTP method.
- Load balancer uses HTTPS to a plain-HTTP backend, or plain HTTP to an HTTPS-only backend: errors occur between proxy and Tomcat even while client-to-proxy connections work.
- Health checks using the wrong scheme/port mark instances unhealthy, causing intermittent errors as the load balancer routes traffic.

Test each protocol separately using explicit commands:

```bash
# Test HTTPS/TLS
curl -v https://api.example.com:8443/health

# Test plain HTTP when the backend is designed for HTTP
curl -v http://127.0.0.1:8080/health
```

Use HTTP URLs only against HTTP connectors and HTTPS URLs only against TLS connectors. `curl -k` or `--insecure` can temporarily isolate certificate verification issues during a single diagnostic check, as it skips server identity validation. Never use this flag as a production fix or in security test scripts.

Application-Layer Protocol Negotiation (ALPN) lets both sides negotiate an application protocol such as `h2` or `http/1.1` during the TLS handshake. If `no_application_protocol` appears, inspect ALPN support in the JDK/provider, HTTP/2 connector config, client, and proxy. Check which ALPN protocols an endpoint advertises using:

```bash
openssl s_client -connect api.example.com:8443 \
  -servername api.example.com -alpn h2,http/1.1
```

An ALPN failure does not mean the certificate is wrong. Confirm basic TLS works first; then verify supported application protocols and configuration across each proxy hop.

## 8. Reading Tomcat Logs and Enabling Controlled Diagnostics

Because no HTTP request is created when a handshake fails, access logs typically have no corresponding entry. Inspect startup logs and Catalina logs around the time clients attempt to connect. Messages about failing to load a keystore, wrong password, missing alias, no suitable certificate, no common protocol/cipher, or certificate chain verification failures are vital clues.

For JSSE-based connectors, you can raise logging for `org.apache.tomcat.util.net` in Tomcat's JULI configuration to capture more detail. For a short diagnostic window, the JVM can enable:

```text
-Djavax.net.debug=ssl,handshake
```

This option generates high log volume and may expose connection metadata; enable it only when needed, restrict its duration and log access, and disable it once evidence is gathered. JSSE debug flags only apply to TLS paths actually using JSSE; if Tomcat uses OpenSSL Native, rely on the connector and corresponding TLS implementation logs. Never leave `TRACE` or TLS debugging enabled long-term in production without assessing performance and disk impact.

When reading logs, align three timestamps: client logs, proxy/load balancer logs, and Tomcat logs. Keep system clocks synchronized so connections are not mismatched. If Tomcat records no connection attempt at all, check whether traffic reached the right host and port or was blocked/terminated upstream.

## 9. Ordered Troubleshooting Workflow

Follow this workflow to narrow down the cause without changing multiple variables at once:

1. **Reproduce and document:** capture hostname, port, timestamp, client, full error message, and failing action. Identify a working client for comparison.
2. **Locate TLS termination:** check whether clients connect directly to Tomcat or to a proxy/load balancer. If multiple TLS hops exist, list every endpoint.
3. **Verify TCP and protocol:** confirm DNS, listeners, ports, firewalls, and HTTP/HTTPS schemes. Rule out network connectivity errors before changing certificates.
4. **Inspect SNI and actual certificate:** run `openssl s_client` with the right `-servername`; check SAN, validity dates, issuer, chain, and certificates returned by the endpoint.
5. **Verify trust:** check the client's CA bundle; for mTLS, also check the client certificate and Tomcat's truststore. Keep the two truststores distinct.
6. **Check TLS negotiation:** test TLS 1.2 and TLS 1.3 individually; verify ciphers, signatures, key algorithms, JDK/provider, and `disabledAlgorithms` policies.
7. **Compare Tomcat configuration:** inspect the connector, `SSLHostConfig`, alias, file paths, read permissions, property sources, and startup logs. Confirm the edited file is the one actively running.
8. **Apply one targeted change:** e.g., add a missing intermediate, fix SAN/SNI, update the keystore, or adjust protocols within security policy. Avoid changing multiple parameters simultaneously, which obscures root cause.
9. **Retest from the right network and client:** verify handshake, hostname, chain, TLS version, ALPN if using HTTP/2, mTLS if enabled, and post-handshake HTTP requests.
10. **Monitor post-fix:** watch logs, error rates, health checks, connections across client groups, and certificate expiration dates. Document the root cause, changes, and reproduction steps.

After updating a keystore or connector configuration, follow the reload/restart procedure supported by your Tomcat version and deployment model. For `server.xml` or SSL host changes, restarting Tomcat via standard operational procedures is usually the clearest confirmation that the new config loaded. Inspect startup logs to ensure the server did not keep serving an old certificate or silently skip config due to syntax errors.

## 10. Quick Verification Commands

| Goal | Command or action | Expected result |
|---|---|---|
| View server cert and SNI | `openssl s_client -connect host:8443 -servername host -showcerts` | Expected leaf certificate and chain returned by endpoint |
| Inspect SAN and validity | `openssl x509 -in server-leaf.pem -noout -subject -issuer -dates -ext subjectAltName` | SAN matches hostname; certificate within validity dates |
| Verify chain against approved CA | `openssl s_client -connect host:8443 -servername host -verify 5 -verify_return_error -CAfile ca-bundle.pem` | Verification succeeds with the right trust anchor |
| Test TLS 1.2 | `openssl s_client -connect host:8443 -servername host -tls1_2 -brief` | Protocol version and cipher negotiated |
| Test TLS 1.3 | `openssl s_client -connect host:8443 -servername host -tls1_3 -brief` | JDK/provider and endpoint support TLS 1.3 |
| Inspect keystore | `keytool -list -v -keystore app-server.p12 -storetype PKCS12` | `PrivateKeyEntry`, expected alias, and chain present |
| Test HTTPS with default verification | `curl -v https://host:8443/health` | Certificate verification succeeds and HTTP response received |

OpenSSL and keytool flags can vary slightly by version. Run them from a machine sharing the failing client's network path when checking proxies, firewalls, or DNS. Whenever using `curl -k`, explicitly record that it only isolates certificate verification; succeeding with `-k` does not prove TLS security.

## 11. Preventing Recurrence

- Monitor expiration dates for both leaf and intermediate certificates; alert early enough to renew, deploy, and verify without rush.
- Manage private keys and keystore passwords through a secrets manager or secure vault. Restrict read permissions, control backups, and never commit secrets to Git.
- Standardize TLS policies across Tomcat, JDK, proxies, and clients. Maintain TLS 1.2/1.3 per a tested compatibility matrix and retire obsolete protocols and ciphers.
- Validate certificate chains, hostname/SAN, SNI, ALPN, and mTLS in deployment pipelines or pre-production checks.
- During certificate rotation, verify private key pairing, alias, chain, file permissions, and config paths before restarting or reloading. Watch endpoints post-rollout to catch instances still serving an old certificate.
- Document clearly where TLS terminates, who owns each hop's certificate, which truststore is used, and which team owns renewal.
- Never disable hostname verification, install trust-all managers, skip chain validation, or downgrade TLS to mask failures. Those shortcuts convert visible errors into server-authentication vulnerabilities.

A TLS incident is properly resolved when you identify which hop failed the handshake, which side rejected it, and the exact condition causing rejection. With that evidence in hand, configuration or certificate changes remain minimal, verifiable, and safe for active clients.
