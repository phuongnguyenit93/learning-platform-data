# Troubleshooting Handshake, Trust, and Domain Name Errors

## 1. Lesson Objectives

An HTTPS request to Apache Tomcat can fail even when the WAR, Servlets, and application are completely healthy. Failures can happen before an HTTP request is ever formed: DNS points to the wrong host, TCP is blocked, the TLS handshake cannot negotiate, the client distrusts the certificate chain, the domain is missing from the SAN, or a proxy presents the wrong certificate.

This lesson presents a layered troubleshooting methodology spanning networking, TLS protocols, and X.509 certificates through Connector config, `SSLHostConfig`, SNI, and reverse proxy hops. Examples use Apache Tomcat 10.1 on Java 17/21, the illustrative domain `app.example.internal`, and diagnostic commands meant solely for authorized systems.

After this lesson, you will be able to:

- Distinguish DNS/TCP, handshake, certificate trust, hostname verification, and HTTP 4xx/5xx failures.
- Identify the parties involved in a TLS handshake and errors occurring before Servlets execute.
- Distinguish a keystore holding server identity from a verifier's truststore.
- Inspect leaf certificates, intermediates, root CAs, SAN, EKU, validity dates, and private keys.
- Understand the relationship among SNI, `SSLHostConfig`, and HTTP `Host`/virtual hosts.
- Use `curl`, OpenSSL `s_client`, OpenSSL `x509`, `keytool`, and JSSE debugging to find root causes.
- Resolve protocol/cipher, certificate alias, TLS termination, and mutual TLS failures.
- Verify certificates safely after renewal, deployment, and rollback.

## 2. Breaking Down the Path of an HTTPS Request

~~~mermaid
flowchart TD
    A[DNS resolves hostname] --> B[TCP to IP and port]
    B --> C[ClientHello: SNI, TLS versions, ciphers, ALPN]
    C --> D[ServerHello + certificate + key exchange]
    D --> E[Client verifies chain, trust, hostname, validity]
    E --> F[TLS handshake completes]
    F --> G[HTTP request with Host, path, method]
    G --> H[Tomcat Host / Context / Servlet]
    H --> I[HTTP response]
~~~

| Symptom | Layer to Inspect First | Common Causes |
|---|---|---|
| DNS lookup failed | DNS | Wrong record, internal DNS unreachable |
| Connection refused | TCP | Port not listening, wrong bind address, service stopped |
| Connection timeout | Network | Firewall, load balancer, routing |
| Wrong version number or plaintext HTTP | Protocol | Sending HTTPS to HTTP listener, wrong upstream scheme |
| TLS alert `handshake_failure` | TLS negotiation or cert | No shared algorithms, mTLS/cert issue, missing key |
| `PKIX path building failed` | Trust chain | Untrusted CA, missing intermediate, wrong truststore |
| `No subject alternative DNS name matching` | Hostname validation | Certificate lacks DNS SAN for URL |
| TLS succeeds yet HTTP 404/403 | HTTP/Servlet | Context path, routing, or authorization |
| HTTP 502 from proxy | Reverse proxy/upstream | Proxy cannot reach backend or upstream TLS failed |

An `SSLHandshakeException` in a Tomcat application log can also come from **Tomcat acting as a client** calling an external HTTPS or LDAPS API, rather than from the inbound HTTPS Connector. Identify which side threw the error before editing `server.xml`.

### 2.1. Why Might Nothing Appear in Access Logs?

For DNS, TCP, or TLS handshake failures before encryption finishes, there is no valid HTTP request for Catalina to pass to a Context. Consequently, the application's access log records nothing. Inspect Connector logs, proxy logs, and client-side errors during investigation.

### 2.2. A TLS Handshake Is Not HTTP

The handshake negotiates TLS version, cipher suite, session keys, and identity. A client can abort when a certificate is rejected. Only after a satisfactory handshake does an HTTP request reach a Servlet.

~~~mermaid
sequenceDiagram
    participant C as TLS client
    participant S as Tomcat / TLS terminator
    C->>S: ClientHello (SNI, versions, ciphers, ALPN)
    S-->>C: ServerHello + certificate/handshake messages
    C->>C: Verify CA chain, validity, SAN, and EKU
    alt Certificate valid
        C->>S: Key exchange / Finished
        S-->>C: Finished
        C->>S: HTTPS request
    else Rejected
        C-->>S: TLS alert or close connection
    end
~~~

Conceptual TLS 1.2/1.3 diagram; exact message placement and encryption state vary by protocol. Do not treat this as a packet-by-packet specification of TLS 1.3.

## 3. Keystore and Truststore: Keep the Direction Straight

A keystore normally holds **one party's identity** (certificate plus private key). A truststore holds **trusted CAs or certificates to verify the peer**. Both can use PKCS12/JKS files, yet their roles are distinct.

| Component | Typical Contents | Used By |
|---|---|---|
| Server keystore | Server private key, leaf certificate, intermediate chain | Tomcat when accepting HTTPS |
| Client truststore | Roots/trust anchors accepted by the client | Java client, browser, proxy, `curl` |
| Server truststore for mTLS | CAs Tomcat trusts to verify clients | Tomcat TLS Connector |
| Client keystore for mTLS | Client's certificate and private key | Java/`curl` client |
| JVM outbound truststore | CAs of services the Java app calls | Tomcat app when acting as TLS client |

When a Java client reports `PKIX path building failed`, check **the Java client's truststore** and the server-sent chain first. Never blindly stuff public certificates into Tomcat's server keystore hoping to fix client trust.

### 3.1. Certificate Chain

~~~text
Leaf: app.example.internal
  <- signed by Intermediate CA
       <- signed by Enterprise Root CA
            <- trusted in client truststore
~~~

The server usually must send the leaf and intermediates. The trusted root CA normally already resides on the client. When the server omits an intermediate, some browsers still work via cache or AIA fetching while Java clients fail with `unable to find valid certification path`.

### 3.2. Key X.509 Attributes

| Attribute | Question to Answer |
|---|---|
| Subject and Issuer | Who was it issued to, and which CA signed it? |
| Subject Alternative Name (SAN) | Does the URL's DNS/IP appear in the right SAN type? |
| Not Before / Not After | Is the certificate currently valid? Are clocks synced? |
| Key Usage / Extended Key Usage | Permitted for TLS `serverAuth`/`clientAuth` per role? |
| Basic Constraints | Is a CA certificate authorized to sign other certificates? |
| Signature algorithm / key strength | Disallowed by JDK, OpenSSL, or security policy? |
| SHA-256 fingerprint | Does the served cert match the intended release? |

A public certificate contains no private key. A server needs the private key paired with its certificate's public key; you cannot run a TLS server using only a `trustedCertEntry` inside a truststore.

### 3.3. A Trusted Chain Does Not Guarantee a Valid Hostname

These are two independent checks:

1. Path validation: chain leads to a valid trust anchor with acceptable signatures, dates, and policies.
2. Endpoint identity: leaf SAN matches the hostname or IP requested by the client.

A server with a public-CA-signed certificate will still be rejected if its SAN lacks the hostname. Conversely, a certificate with the right SAN still fails if its root CA is untrusted by the client.

## 4. Diagnosing Trust Errors: `PKIX path building failed`

Example from a Java client:

~~~text
javax.net.ssl.SSLHandshakeException:
  PKIX path building failed:
  sun.security.provider.certpath.SunCertPathBuilderException:
  unable to find valid certification path to requested target
~~~

Common causes:

- Certificate signed by an internal CA missing from the JVM's truststore.
- TLS endpoint omits part of the intermediate chain.
- TLS-inspecting reverse proxy swaps the certificate for one signed by a different CA.
- The JVM uses a custom truststore different from the JDK store the operator edited.
- System property `javax.net.ssl.trustStore` points to a nonexistent or unreadable file.
- Chain rejected due to expiry, weak algorithms, key usage, or PKIX policy.

### 4.1. Which Truststore Does Java Choose?

With default SunJSSE, if `javax.net.ssl.trustStore` is defined, that path is normally used for trust material. Otherwise JSSE checks `jssecacerts`, then `cacerts` in `java.home/lib/security`. Applications may also build custom `SSLContext`/`TrustManager` instances, bypassing those defaults.

Notably, pointing `javax.net.ssl.trustStore` to a missing file can yield a trust manager with an empty trust set rather than falling back to `cacerts`. Always inspect system properties on the **running JVM**, not merely an operator's interactive shell.

~~~text
-Djavax.net.ssl.trustStore=/opt/app/security/outbound-trust.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

If the truststore requires a password, inject it via a managed secret mechanism. Keep real passwords out of Git, shell history, and support tickets.

### 4.2. Resolving Without Lowering Security

1. Capture the live chain from the failing hostname/SNI.
2. Identify the root and intermediate CAs signing the leaf certificate.
3. Add missing intermediate chains on the server side.
4. For valid internal CAs, distribute verified CA certs into the right client/JVM truststore.
5. Re-test with both chain validation **and hostname verification enabled**.

Never write a `TrustManager` that always trusts, a `HostnameVerifier` accepting everything, or treat `curl --insecure` as a production fix. Those remove server authentication and invite man-in-the-middle attacks.

## 5. Diagnosing Hostname Mismatch and SNI

Suppose a user requests:

~~~text
https://portal.example.internal/
~~~

Yet the server returns a certificate listing only:

~~~text
DNS:api.example.internal
DNS:admin.example.internal
~~~

The client must reject the certificate because `portal.example.internal` is uncovered.

### 5.1. SAN, CN, Wildcards, and IPs

- Modern HTTPS requires DNS names in a SAN of type `DNSName`; never rely on Common Name to compensate for missing SANs.
- `DNS:*.example.internal` normally matches one subdomain label like `api.example.internal`, not `example.internal` or `a.b.example.internal`.
- Connecting by IP address requires an `iPAddress` SAN for that IP; do not assume a DNS SAN resembling an IP string works.
- Internationalized domain names (IDN) follow applicable IDNA rules.

Never work around mismatches by telling users to click past certificate warnings. Issue a certificate with the right SAN, use the right URL, or fix SNI certificate selection.

### 5.2. SNI Differs from HTTP Host

SNI sits inside TLS `ClientHello` and lets the TLS server pick `SSLHostConfig`/certificate **before HTTP decryption**. The `Host` header or HTTP/2 `:authority` selects the Tomcat HTTP virtual `Host`/`Context` **after the handshake**.

~~~text
ClientHello: SNI=portal.example.internal
  -> Selects certificate via SSLHostConfig

HTTP request: Host: portal.example.internal
  -> Selects Catalina Host, Context, and Servlet
~~~

Changing the HTTP `Host` header does not alter the certificate picked during the TLS handshake. If a client omits SNI, sends the wrong SNI, or `SSLHostConfig` lacks that host, the server returns a default certificate that mismatches the URL.

Tomcat 10.1 supports SNI and multiple `SSLHostConfig` blocks per Connector. `strictSni` can enforce alignment between the SNI-selected `SSLHostConfig` and the HTTP virtual host; never treat a request with matching HTTP `Host` and wrong SNI as healthy production setup.

### 5.3. Testing a Backend IP While Keeping the Hostname

Running:

~~~sh
curl -v https://10.10.20.30:8443/
~~~

will fail hostname verification against a certificate issued for `app.example.internal`, and the client may not send SNI for that name. To test a specific IP while preserving the real hostname across URL, SNI, and verification:

~~~sh
curl -v \
  --resolve app.example.internal:8443:10.10.20.30 \
  https://app.example.internal:8443/
~~~

This cleanly separates DNS/routing issues from certificate identity issues without turning off TLS verification.

## 6. Configuring an HTTPS Connector on Tomcat

Example using JSSE-style config with server certificate/private key in PKCS12:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true">
    <SSLHostConfig hostName="_default_"
                   protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/tls/app-server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeyAlias="app-server"
            certificateKeystorePassword="REPLACE_WITH_DEPLOY_SECRET" />
    </SSLHostConfig>
</Connector>
~~~

This snippet cannot be used verbatim: supply a real keystore with valid cert/private key and a real password via secret management. Never commit private keys, keystore passwords, or provisioning secrets to source repositories. Supporting Tomcat 10.1 releases provide `certificateKeystorePasswordFile` to keep passwords out of XML; file read permissions must still be locked down.

| Attribute | Responsibility |
|---|---|
| `SSLEnabled=true` | Enables TLS on the Connector |
| `scheme=https` / `secure=true` | Reports HTTPS scheme and security state via Servlet API |
| `SSLHostConfig.hostName` | TLS host name matched via SNI |
| `SSLHostConfig.protocols` | Permitted server TLS versions |
| `Certificate.certificateKeystoreFile` | Server identity file holding private key/certificate |
| `Certificate.certificateKeystoreType` | Keystore type, e.g., `PKCS12` |
| `Certificate.certificateKeyAlias` | Alias of the certificate/private key entry to use |
| `Certificate.certificateKeystorePassword` | Keystore password, kept protected |

A TLS Connector needs a default `SSLHostConfig` matching `defaultSSLHostConfigName` (default `_default_`). Each `SSLHostConfig` needs a certificate or credential supported by the TLS implementation. Without a valid default config, the Connector may fail to start.

### 6.1. SNI with Multiple Hostnames

Suppose one Connector serves both `app.example.internal` and `api.example.internal`. Alongside the default `SSLHostConfig`, add an `SSLHostConfig` for the API inside the **same Connector**:

~~~xml
<SSLHostConfig hostName="api.example.internal"
               protocols="TLSv1.2,TLSv1.3">
    <Certificate
        certificateKeystoreFile="conf/tls/api-server.p12"
        certificateKeystoreType="PKCS12"
        certificateKeyAlias="api-server"
        certificateKeystorePassword="REPLACE_WITH_DEPLOY_SECRET" />
</SSLHostConfig>
~~~

This XML fragment goes inside the Connector, not as a standalone `server.xml`. Clients sending SNI `api.example.internal` hit the matching `SSLHostConfig`; clients lacking SNI or sending unconfigured hosts fall back to the default `SSLHostConfig`.

Adding a Catalina `Host` never automatically creates a matching SNI certificate. Configure `SSLHostConfig` and HTTP `Host` separately and test both with and without SNI.

### 6.2. Using PEM Instead of PKCS12

Tomcat supports OpenSSL-style PEM configuration:

~~~xml
<SSLHostConfig>
    <Certificate
        certificateFile="conf/tls/server.crt"
        certificateKeyFile="conf/tls/server.key"
        certificateChainFile="conf/tls/intermediates.pem" />
</SSLHostConfig>
~~~

Here:

- `certificateFile` holds the server leaf certificate.
- `certificateKeyFile` holds the matching private key.
- `certificateChainFile` holds the intermediate chain, without repeating the server leaf first per Tomcat convention.

Never mix JSSE keystore attributes and OpenSSL PEM attributes within the same certificate config group. With PEM files, verify the chain and confirm the Tomcat service account can read the private key.

### 6.3. JSSE vs. OpenSSL Implementation?

Tomcat's NIO/NIO2 Connectors can use the JVM's JSSE implementation or an OpenSSL implementation if native libraries are present. Configuration style and TLS implementation are related, yet not identical:

- Java JSSE: supports `javax.net.debug` and Java TrustManager/KeyManager tracing.
- OpenSSL implementation: TLS handshake logs may go to Tomcat/native/OpenSSL logs, and `javax.net.debug` may not capture inbound TLS completely.
- `OpenSSLConf` settings can override other options; inspect startup logs and version docs.

Never turn on Java TLS debug and conclude "no handshake occurred" if the Connector actually uses the OpenSSL implementation. Check `sslImplementationName` and startup logs first.

## 7. Keystore, Alias, and Certificate Errors After Renewal

Startup error messages can include:

~~~text
java.security.UnrecoverableKeyException: Cannot recover key
java.io.IOException: keystore password was incorrect
java.lang.IllegalArgumentException: Alias name ... does not identify a key entry
javax.net.ssl.SSLException: No available certificate or key
~~~

Common causes:

- Wrong keystore path or the service account lacks read permission.
- Mismatched keystore or private key password.
- Config declares wrong `certificateKeystoreType` (JKS vs. PKCS12).
- Alias does not exist, or points to a `trustedCertEntry` instead of a `PrivateKeyEntry`.
- Keystore holds multiple keys and Tomcat picks the wrong cert when alias is omitted.
- Certificate was renewed without updating the matching private key or alias.
- Certificate violates algorithm/signature policies or lacks `serverAuth` when EKU is present.

### 7.1. Inspecting PKCS12/JKS with `keytool`

~~~sh
keytool -list -v \
  -keystore /opt/tomcat/conf/tls/app-server.p12 \
  -storetype PKCS12
~~~

Prompts for password if needed; enter interactively. Inspect:

| Field | Expected Finding |
|---|---|
| `Alias name` | Matches `certificateKeyAlias` in XML |
| `Entry type` | `PrivateKeyEntry` for TLS server identity |
| `Certificate chain length` | Chain contains leaf and required intermediates |
| `Owner` / `Issuer` | Correct leaf and CA |
| `Valid from/until` | Unexpired, system clock accurate |
| `SubjectAlternativeName` | Exact domain/IPs |
| `SHA-256 fingerprint` | Matches the certificate release being deployed |

A `trustedCertEntry` contains only a trusted public certificate, no server private key. You cannot serve HTTPS with just a public certificate entry.

### 7.2. Inspecting PEM Certificates with OpenSSL

~~~sh
openssl x509 -in server.crt -noout \
  -subject -issuer -dates -fingerprint -sha256 \
  -ext subjectAltName
~~~

To view Key Usage, Extended Key Usage, Basic Constraints, and signature algorithm:

~~~sh
openssl x509 -in server.crt -noout -text
~~~

Never paste private key material into tickets, chats, or support logs. To check keypair matching, compare extracted public keys on an authorized admin workstation; never transmit private keys over uncontrolled channels.

### 7.3. After Renewal: Old Certificate Still Served

New certificate files copied to the server while clients still see the old certificate can stem from:

1. Tomcat has not reloaded/restarted its TLS configuration and still holds the old cert in memory.
2. Keystore file was updated yet `certificateKeyAlias` still points to an older entry.
3. A reverse proxy/CDN terminates TLS and serves its own certificate.
4. Traffic hits another node in a multi-node cluster.
5. Tested SNI host did not match, falling back to the default certificate.
6. The backend still reads from a different keystore path.

Always fetch the fingerprint from the live endpoint, compare against the candidate file's fingerprint, and check every hop. Never assume renewal succeeded just from file modification timestamps on disk.

## 8. Protocol Versions, Cipher Suites, and Algorithm Constraints

Client and server must overlap on TLS version and cipher suite. Typical alerts:

~~~text
javax.net.ssl.SSLHandshakeException: Received fatal alert: protocol_version
javax.net.ssl.SSLHandshakeException: Received fatal alert: handshake_failure
javax.net.ssl.SSLHandshakeException: No appropriate protocol
javax.net.ssl.SSLHandshakeException: No appropriate cipher suite
~~~

`handshake_failure` is generic: never assume it is always a cipher mismatch. Also check certificate algorithms, signatures, client authentication, and handshake extensions.

### 8.1. Checking with OpenSSL

~~~sh
openssl s_client \
  -connect app.example.internal:8443 \
  -servername app.example.internal \
  -tls1_2
~~~

For TLS 1.3:

~~~sh
openssl s_client \
  -connect app.example.internal:8443 \
  -servername app.example.internal \
  -tls1_3
~~~

This tests handshake negotiation; it does not automatically perform full certificate/hostname verification on every OpenSSL version. To evaluate trust, provide the CA file (if internal), enable hostname verification, and read the verification status.

If only TLS 1.3 fails, inspect the OpenSSL client version, JDK, TLS implementation, and cipher/signature constraints. If both TLS 1.2 and TLS 1.3 fail, first verify you are hitting the right endpoint/port and `SSLHostConfig`.

### 8.2. Never Enable Weak Protocols Just to Clear Errors

TLS 1.0/1.1 and weak ciphers are disabled or restricted across modern platforms. When a legacy client fails to connect:

1. Check which TLS versions the client actually supports.
2. Review organizational security policy.
3. Prefer upgrading the JDK, client, or proxy.
4. If temporary compatibility is unavoidable, isolate it on a controlled endpoint with a firm retirement date.

Never strip `jdk.tls.disabledAlgorithms` or relax certificate validation in production just to keep an old app running.

### 8.3. ALPN and HTTP/2 Are Not the Same TLS Failure

ALPN negotiates the application protocol inside TLS (e.g., `h2` vs. `http/1.1`). A TLS handshake can succeed while both sides pick `http/1.1` instead of `h2` because they lack a common protocol or Tomcat lacks `UpgradeProtocol`.

Do not blame certificate chains for every HTTP/2 failure. Verify TLS first, then selected ALPN, `UpgradeProtocol`, and reverse proxy HTTP/2 compatibility.

## 9. Client Certificate Errors Under Mutual TLS

In standard HTTPS, the client checks the server certificate. With mutual TLS (mTLS), **the server also checks the client certificate**.

~~~mermaid
sequenceDiagram
    participant C as Client with certificate
    participant T as Tomcat mTLS Connector
    C->>T: ClientHello
    T-->>C: Server certificate + client cert request
    C->>C: Verify server chain and SAN
    C->>T: Client certificate + proof of private key possession
    T->>T: Verify client chain against server truststore
    alt Both sides valid
        T-->>C: TLS handshake completes
    else Client cert missing or untrusted
        T-->>C: TLS alert / handshake aborted
    end
~~~

Example in Tomcat:

~~~xml
<SSLHostConfig certificateVerification="required"
               truststoreFile="conf/tls/trusted-clients.p12"
               truststoreType="PKCS12">
    <Certificate
        certificateKeystoreFile="conf/tls/server.p12"
        certificateKeystoreType="PKCS12"
        certificateKeystorePassword="REPLACE_WITH_DEPLOY_SECRET" />
</SSLHostConfig>
~~~

This illustrates an `SSLHostConfig` inside an HTTPS Connector. The server keystore holds Tomcat's identity; `truststoreFile` verifies certificates presented by clients. This is distinct from Java's outbound truststore when Tomcat/apps initiate connections to other HTTPS servers.

Common `certificateVerification` values:

| Value | Behavior |
|---|---|
| `none` | Client certificates not required under default TLS config |
| `optional` | Requests cert, yet allows clients that omit one |
| `required` | Client must present a valid certificate chain |

Extended options like `optionalNoCA` depend on the SSL implementation and must never bypass verification in sensitive identity systems. With `required`, clients omitting certificates fail before reaching any Servlet.

### 9.1. Testing mTLS with `curl`

When a client has an authorized PEM certificate and key:

~~~sh
curl -v \
  --cert client.crt \
  --key client.key \
  --cacert trusted-server-ca.pem \
  https://mtls.example.internal/
~~~

Each file plays a distinct role:

- `client.crt` and `client.key` prove client identity.
- `trusted-server-ca.pem` verifies the server's certificate.
- The server truststore determines whether the presented client certificate is trusted.

Testing without `client.crt`/`client.key` produces different errors than an untrusted server chain. Inspect messages and TLS alerts on **both sides**.

### 9.2. Distinguishing mTLS from Servlet `CLIENT-CERT` Auth

TLS client authentication at the Connector is one layer. Servlet `login-config` with `auth-method` `CLIENT-CERT` is how the application consumes that identity under container rules. Turning on mTLS does not automatically grant every certificate an `APP_ADMIN` role.

When apps authorize by certificate Subject/SAN, configure `Realm`, Principal mapping, and security constraints. Never grant broad permissions to every client cert simply because its issuing CA is trusted.

## 10. Reverse Proxies and Separate Connection Segments

In production, browsers rarely speak TLS directly to Tomcat:

~~~mermaid
flowchart LR
    C[Browser] -->|A: public HTTPS| P[Ingress / Nginx / LB]
    P -->|B: private HTTP or HTTPS| T[Tomcat]
    T -->|C: outbound HTTPS| D[External API]
~~~

In this diagram:

- Segment A uses the certificate presented by the proxy/CDN to browsers.
- Segment B can be internal HTTP or dedicated TLS between proxy and Tomcat.
- Segment C uses the application's Java truststore/`SSLContext` when calling downstream services.

All three segments can use different certificates, CAs, and hostnames. Never swap certificates on Tomcat when browsers see the ingress cert and ingress terminates client TLS.

### 10.1. Tracing Along the Path

Suppose a browser throws `ERR_CERT_AUTHORITY_INVALID` on `https://shop.example.com`:

1. Inspect the external certificate via `shop.example.com:443` for hostname/SAN/issuer.
2. Check which proxy/CDN DNS resolves to and which cert it serves.
3. If the proxy terminates TLS, fix the proxy's certificate first.
4. Inspect Tomcat's certificate only if the proxy uses HTTPS upstream and hits a proxy–Tomcat error.

If the browser loads fine yet the proxy returns 502:

1. Browser-to-proxy TLS likely succeeded.
2. Check the proxy's upstream host, port, and scheme (HTTP vs. HTTPS).
3. For HTTPS upstream, inspect proxy CA trust and the SNI the proxy sends to Tomcat.
4. Check Connector logs to see whether Tomcat received and rejected a TLS handshake.

### 10.2. Scheme Mismatch Between Proxy and Tomcat

A classic error:

~~~text
Proxy upstream: https://127.0.0.1:8080
Tomcat port 8080: plaintext HTTP
~~~

Sending a TLS `ClientHello` into an HTTP listener triggers `wrong version number` or handshake errors on the proxy/client. Conversely, sending plaintext HTTP to Tomcat HTTPS port 8443 also fails.

Verify the listener's actual protocol; ports 8080 and 8443 are conventions, not guarantees of HTTP vs. HTTPS.

### 10.3. SNI When Proxies Call Upstream

When a proxy connects to Tomcat by IP yet must verify an internal hostname certificate, configure the proxy to send matching SNI and verify that name.

Directional Nginx example:

~~~nginx
location / {
    proxy_pass https://tomcat-upstream.example.internal:8443;
    proxy_ssl_server_name on;
    proxy_ssl_name tomcat-upstream.example.internal;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/trusted-tomcat-ca.pem;
}
~~~

This uses a verified CA file and is not a full Nginx config. If the upstream cert has the wrong name, fix the cert or upstream naming rather than disabling `proxy_ssl_verify`.

### 10.4. Forwarded Headers Do Not Fix TLS Handshakes

`X-Forwarded-Proto` and `Forwarded` operate at the HTTP layer after that segment's TLS completes. They tell apps the original scheme for redirects/cookies/URLs; they cannot repair broken chains, SNI, or failed handshakes.

When using `RemoteIpValve`, trust only trusted proxies; proxies must strip/overwrite client-sent forwarded headers. Never let a public Connector blindly trust any `X-Forwarded-Proto`.

## 11. TLS Diagnostic Toolkit

Commands below are for endpoints you operate or authorized test environments. Never leak private keys, keystore passwords, or session IDs into public tools or unprotected logs.

### 11.1. Observing an HTTPS Request with `curl`

~~~sh
curl --verbose --head https://app.example.internal/
~~~

Inspect the connected IP, TLS version, cipher, certificate verification status, response status, and headers. `curl` builds can use OpenSSL, Schannel, or other TLS backends with differing CA stores and error formatting.

With an internal CA trusted via organizational process:

~~~sh
curl -v \
  --cacert trusted-internal-ca.pem \
  https://app.example.internal/
~~~

Never treat `--insecure` as a production fix: it disables chain/hostname checks and masks man-in-the-middle risks.

### 11.2. Inspecting Handshakes and Chains with OpenSSL

~~~sh
openssl s_client \
  -connect app.example.internal:443 \
  -servername app.example.internal \
  -showcerts
~~~

Check the leaf subject/issuer, server-sent certificates, TLS version/cipher, and `Verify return code`. `-showcerts` prints the transmitted chain; it does not automatically confirm universal trust across OpenSSL setups.

To enforce hostname matching and fail on verification errors:

~~~sh
openssl s_client \
  -connect app.example.internal:443 \
  -servername app.example.internal \
  -verify_hostname app.example.internal \
  -verify_return_error \
  -CAfile trusted-internal-ca.pem
~~~

The CA file must hold verified CAs. For public CAs, OpenSSL builds use a default CA store; know which store your tool uses.

Note: `-servername` sends SNI; `-verify_hostname` checks names inside the certificate. Never confuse the two: one helps the server pick a cert, the other lets the client verify endpoint identity.

### 11.3. Inspecting PEM Certificates

~~~sh
openssl x509 -in leaf.crt -noout \
  -subject -issuer -dates -fingerprint -sha256 \
  -ext subjectAltName
~~~

For detailed EKU, Key Usage, and certificate policies:

~~~sh
openssl x509 -in leaf.crt -noout -text
~~~

### 11.4. Inspecting Keystores or Endpoint Certificates from Java

~~~sh
keytool -list -v \
  -keystore /opt/app/security/outbound-trust.p12 \
  -storetype PKCS12
~~~

Fetch a certificate from an endpoint:

~~~sh
keytool -printcert -sslserver app.example.internal:443
~~~

`printcert` is useful for viewing certificates, yet printing it does not guarantee Java HTTPS clients will pass chain and hostname verification. Still test using the application's actual runtime and `SSLContext`.

### 11.5. Comparing Backends Against the Public Endpoint

~~~sh
curl -v \
  --resolve app.example.internal:8443:10.10.20.30 \
  --cacert trusted-internal-ca.pem \
  https://app.example.internal:8443/
~~~

This keeps the URL hostname and TLS verification intact while targeting a specific IP—ideal for checking nodes individually after renewal. Compare fingerprints and expiry dates across all nodes.

### 11.6. Minimizing Impact

- Prefer brief handshake checks with timeouts; avoid spawning thousands of concurrent connections.
- Omit HTTP credentials/cookies when checking certificate details alone.
- Protect `.p12`, `.key`, and debug output files.
- Use test accounts and avoid leaving passwords in shell history.
- Never treat connecting with verification disabled as a passing security check.

## 12. Enabling JSSE Debugging When Standard Logs Aren't Enough

For Java TLS implementations, pass the system property:

~~~text
-Djavax.net.debug=ssl,handshake,trustmanager,keymanager
~~~

| Option | Diagnostic Detail |
|---|---|
| `ssl` | General TLS events |
| `handshake` | TLS negotiation messages |
| `trustmanager` | CA/trust material and peer verification decisions |
| `keymanager` | Selected certificate/private key entry |
| `record` | TLS records, usually verbose |
| `all` | Massive output; avoid leaving on long-term |

When running Tomcat via scripts, add JVM flags to `CATALINA_OPTS` or your JVM options config. For Windows services, systemd, or containers, place them where the service manager reads them; not every Tomcat launch uses the same script.

### 12.1. Reading Logs from Start to First Failure

1. Locate the timestamp/thread for the failing TLS connection.
2. Confirm whether it is an inbound Tomcat Connector or an outbound app connection.
3. Read `ClientHello`, TLS versions/ciphers, and peer selections.
4. Check the certificate chain and `KeyManager`/`TrustManager` output.
5. Find the clearest root exception prior to `Received fatal alert`.
6. Correlate logs on both ends; the side receiving an alert may only know the peer rejected it.

If the Connector runs the OpenSSL implementation, `javax.net.debug` will not capture complete inbound TLS details. Inspect Tomcat/native/OpenSSL logs and your active SSL implementation.

### 12.2. Securing Debug Logs

Never leave `javax.net.debug=all` enabled long-term in production. Logs grow enormous, expose topology/certificates, and add overhead. Options like `packet`, `plaintext`, and `data` capture even richer payloads and require explicit approval. Lock down log permissions, scrub sensitive data, and disable debugging right after investigation.

## 13. Handshake, Trust, and Domain Error Matrix

A TLS alert may be emitted by the remote peer, so `Received` merely means the logging side received the alert. Check logs on the rejecting side rather than blaming only the machine logging the message.

| Symptom / Message | Possible Cause | Evidence to Collect |
|---|---|---|
| `PKIX path building failed` | Java cannot build chain to trusted CA | Peer chain and exact JVM truststore |
| `unable to get local issuer certificate` | Missing intermediate or client missing CA | OpenSSL `showcerts` and issuer check |
| `certificate has expired` | Expired leaf/intermediate or clock skew | `Not After` across full chain, system clocks |
| `certificate not yet valid` | `Not Before` in the future or clock skew | `Not Before` and NTP status |
| `No subject alternative DNS name matching` | SAN lacks hostname | SAN vs. real URL hostname |
| `No subject alternative names matching IP address` | Connected by IP without IP SAN | URL, IP SAN, and SNI |
| `Received fatal alert: handshake_failure` | Generic failure: protocol/cipher/cert/mTLS | Handshake logs on both sides |
| `Received fatal alert: protocol_version` | No overlapping TLS version | Test TLS 1.2/1.3, compare policies |
| `no cipher suites in common` | No matching cipher/key algorithm | Client/server ciphers, protocols, JDK |
| `certificate_required` or `bad_certificate` | Server demands client cert or rejects it | mTLS policy, client keystore, and CA |
| `unknown_ca` | Peer distrusts CA of received certificate | Truststore of the alert-sending side |
| `UnrecoverableKeyException` | Unreadable key/password/keystore | `keytool -list`, alias, store/key passwords |
| `No available certificate or key` | No key entry matches algorithm | `PrivateKeyEntry`, EKU, alias, and logs |
| `wrong version number` | HTTPS sent to HTTP port or vice versa | Proxy scheme/port, listener config |
| IP fails HTTPS while domain URL succeeds | IP SAN/SNI differs from hostname | `curl --resolve` with hostname |
| Browser works, Java client gets PKIX | Browser/JVM use different CA stores or chain handling | JVM truststore and endpoint chain |
| One node fails after renewal | Keystore/alias not updated across all nodes | Fingerprint per backend node |
| TLS succeeds, proxy returns 502 | Proxy upstream down or wrong TLS policy | Proxy logs, upstream TLS test |
| TLS succeeds, HTTP 404 | Missing Context/route | HTTP `Host`, Context path, access logs |

Never assume an alert named `handshake_failure` is always cryptographic. It also happens with mismatched cert/key pairs, incomplete mTLS, or unsupported peer policies. Locate the root error in handshake traces and `SSLHostConfig`.

## 14. Step-by-Step Diagnostic Scenarios

### 14.1. Scenario A: Java Client Fails While Browsers Work

Symptom:

~~~text
Browser: https://api.example.internal -> loads fine
Java service: SSLHandshakeException: PKIX path building failed
~~~

Procedure:

1. Identify which JDK and `javax.net.ssl.trustStore` the Java service uses.
2. Fetch the chain from `api.example.internal` via OpenSSL with the exact SNI.
3. Compare Root/Intermediate CAs in the chain against the Java service's truststore.
4. Check whether the Java service goes through a TLS-inspecting proxy that browsers bypass.
5. If an intermediate is missing, fix the server config to serve the complete chain.
6. For valid internal CAs, distribute the CA to the right truststore and restart/reload the client cleanly.
7. Re-test the Java HTTPS request with hostname verification enabled.

Never import an arbitrary leaf certificate into a truststore merely because a browser accepted it. Verify identity/CA and fix the trust path properly.

### 14.2. Scenario B: Hostname Error After DNS Change

Symptom:

~~~text
New URL: https://portal.example.internal
Certificate SAN: DNS:old.example.internal
~~~

Procedure:

1. Confirm actual DNS resolution and target IP for `portal.example.internal`.
2. Fetch the live certificate served with SNI `portal.example.internal`.
3. Inspect SAN, fingerprint, and expiry.
4. Confirm whether a proxy/CDN or Tomcat itself is the public TLS endpoint.
5. Issue/deploy a certificate covering `portal.example.internal` and update SNI mappings.
6. Test with `curl --resolve` against every node to ensure no mismatches remain.

Do not force clients onto an old hostname if the official API must use the new name—unless as a planned transition where the certificate covers both hostnames.

### 14.3. Scenario C: Tomcat Fails to Start After PKCS12 Renewal

Symptom: Connector logs password/alias/private key errors and port 8443 does not listen.

Procedure:

1. Read the first error in Catalina startup logs.
2. Check the exact `certificateKeystoreFile` path, file existence, and service-account readability.
3. Run `keytool -list -v` on the keystore with the declared `storetype`.
4. Confirm the alias holds a `PrivateKeyEntry` with the new leaf/chain.
5. Verify keystore and key passwords and check `certificateKeyAlias`.
6. Confirm key/cert match and `serverAuth` EKU.
7. Test in staging or roll back to the verified prior keystore/version.
8. After fixing, verify the fingerprint via the live endpoint, not just files on disk.

If a new private key was generated on another system and omitted from the new PKCS12, copying only the new public certificate will not make the keystore ready for a TLS server.

### 14.4. Scenario D: Public HTTPS Works Yet Proxy Returns 502 on Upstream TLS

Example:

~~~text
Browser ---HTTPS---> Nginx
Nginx   ---HTTPS---> Tomcat :8443
~~~

Procedure:

1. Verify browser-to-Nginx TLS and proxy HTTP responses.
2. From the proxy host itself, test Tomcat's HTTPS port with the right SNI and CA.
3. Confirm the upstream scheme `https` matches Tomcat's listener.
4. Confirm the hostname the proxy verifies appears in Tomcat's certificate SAN.
5. Check `proxy_ssl_server_name`, `proxy_ssl_name`, and CA trust settings.
6. Only afterward inspect HTTP `Host`, `Context`, and app responses.

Never treat a browser validating Nginx as proof Nginx validated Tomcat. They are two separate TLS sessions.

### 14.5. Scenario E: mTLS Fails for Only One Group of Clients

Symptom: some clients succeed on the same URL while others receive `certificate_required` or `bad_certificate`.

Procedure:

1. Check the server's `CertificateRequest` and active `certificateVerification`.
2. Confirm failing clients actually send a certificate and matching private key.
3. Inspect `clientAuth` EKU and validity dates on those client certificates.
4. Check whether their issuer sits in Tomcat's client-verifying truststore.
5. Inspect CRL/OCSP revocation policy if enabled.
6. Verify `CLIENT-CERT` role/Principal mapping separately from the handshake.

If the handshake succeeds yet returns HTTP 403, the fault lies in role/authorization, not TLS client certificate trust.

### 14.6. Scenario F: Valid SNI Yet Wrong HTTP Virtual Host

Symptom: certificate is right and `curl` passes TLS verification, yet the site serves another virtual host's content or rejects due to SNI/Host mismatch.

Check:

- `ClientHello` SNI (from URL or proxy config).
- HTTP `Host` or `:authority` in the request.
- `SSLHostConfig.hostName` and `defaultSSLHostConfigName`.
- Catalina `Host` name/aliases and deployed `Context` apps.
- `strictSni` if enabled, and related logs.

Do not touch certificates when TLS verification passes while pages hit the wrong app. After the handshake, fix HTTP routing.

## 15. Fast Production Troubleshooting Runbook

**Step 1 – Identify who reported the error.** Browser, Java app acting as HTTPS client, ingress proxy, Tomcat Connector, or outbound HTTP client inside a Servlet?

**Step 2 – Record exact endpoint details.** URL, hostname, port, scheme, SNI, real IP, proxy, and target node. Keep session IDs and credentials out of logs.

**Step 3 – Check DNS/TCP.** Confirm hostname resolution, listener state, firewall, and protocol on that port.

**Step 4 – Separate TLS from HTTP.** Did the client receive the certificate and finish the handshake? If not, skip Servlet mappings for now.

**Step 5 – Capture chain and SAN.** Run OpenSSL `s_client` with `-servername` and `-verify_hostname`; check `Not Before`/`After`, issuer, SAN, and verification outcome.

**Step 6 – Pinpoint the verifier's truststore.** Browsers, JVMs, reverse proxies, and Tomcat mTLS can use four separate trust stores.

**Step 7 – Check keystore/private key.** Only on the party acting as TLS server or key-holding mTLS client; check alias, chain, passwords, EKU, and read permissions.

**Step 8 – Check protocols/ciphers.** Verify TLS 1.2/TLS 1.3 compatibility under security policy; never open weak protocols.

**Step 9 – Check SNI and HTTP `Host`.** Never assume proxies keep them aligned automatically.

**Step 10 – Check implementation-specific logs.** JSSE uses `javax.net.debug`; OpenSSL uses native/Tomcat/proxy logs.

**Step 11 – Change one variable at a time.** For example, fix the intermediate chain and test; avoid editing TLS versions, aliases, truststores, and proxies simultaneously.

**Step 12 – Verify end-to-end.** Test from external/internal paths against the target endpoint, every node, and real browser/Java clients, recording before/after fingerprints.

Never treat a lone HTTP 200 as proof: a proxy might serve 200 from cache or another backend. Verify exact hostname, certificate, backend, and application.

## 16. Certificate Replacement and Renewal Process

1. Inventory where TLS terminates: CDN, load balancer, reverse proxy, Tomcat, or outbound targets.
2. Prepare the new certificate with complete SANs, matching EKU, and full chain.
3. Verify cert/private key match, keystore type, alias, file permissions, and secret policies.
4. Confirm leaf and chain satisfy active clients and JDK/TLS algorithms.
5. Test on staging with production-like hostname/SNI, chain validation, and CA stores.
6. Back up old artifacts/configs safely and establish a rollback plan.
7. Roll out node by node using draining/health checks behind load balancers.
8. Reload/restart Connectors/Tomcat via your deployment's supported method; never assume file copies suffice.
9. Grab live fingerprints from every endpoint/node and check `Not After` and SAN.
10. Test a representative browser and Java client, plus mTLS clients if applicable.
11. Monitor handshake failure rates, 4xx/5xx, backend errors, and certificate expiry.
12. Revoke and delete old files/secrets cleanly once rollout is verified.

Set certificate expiry alerts with ample buffer to reissue, test, and roll back. Monitor intermediate chains and proxy certificates too, not just the leaf on Tomcat.

## 17. Safety Rules When Resolving TLS Errors

- **Never disable certificate verification** using trust-all managers, `curl --insecure`, or `proxy_ssl_verify off` in production.
- **Never skip hostname verification** because a cert lacks a SAN; issue a cert for the right hostname.
- **Never import unknown CAs into truststores** just to silence PKIX errors; verify issuer and fingerprint through trusted channels.
- **Never leak private keys** into tickets, logs, or docs; restrict filesystem permissions.
- **Never re-enable TLS 1.0/1.1 or weak ciphers** just for legacy clients without formal security approval and a retirement plan.
- **Never print secrets** in stack traces, TLS debug output, or password-bearing command lines.
- **Never guess server certificates from filenames.** Check the live cert served via SNI on every node.
- **Never trust forwarded headers** bypassing trusted proxies, as they can spoof HTTPS awareness.
- **Never mix multiple simultaneous edits** during handshake troubleshooting, obscuring root cause.
- **Never treat a truststore as an identity private-key store**; keep each side's role distinct.

## 18. Self-Check Exercises

### 18.1. Separating Chain Trust and SAN

Scenario: an internal CA is already trusted by the JVM; the leaf has SAN `api.example.internal`; a user visits `https://shop.example.internal`.

Expected conclusion: the chain may be valid, yet hostname verification still fails. The fix is using the right URL or issuing a certificate covering `shop.example.internal`, without downgrading TLS.

### 18.2. Separating SNI and Host

Scenario: a client connects to the IP of a Connector holding two `SSLHostConfig` blocks without sending SNI; the HTTP `Host` header after the handshake is `app.example.internal`.

Conclusion: the certificate is chosen from the default `SSLHostConfig` before HTTP `Host` arrives. To test the backend properly, use the hostname in the URL with `curl --resolve` or pass `-servername` in OpenSSL `s_client`.

### 18.3. Separating Proxy and Tomcat

Scenario: the browser sees a valid Nginx certificate and receives HTTP 502; Tomcat uses HTTPS upstream with an internal-CA certificate.

Conclusion: check TLS between Nginx and Tomcat, proxy CA trust, and upstream SNI. You cannot conclude Tomcat's certificate is valid merely because browsers trust Nginx's certificate.

### 18.4. Separating mTLS Trust from Server Trust

Scenario: the client trusts the server, yet Tomcat sets `certificateVerification=required` and distrusts the CA signing the client certificate.

Conclusion: the client authenticates the server fine while the server rejects the client certificate. Fix Tomcat's mTLS truststore or reissue the client certificate per policy, without disabling server hostname verification.

## 19. Conclusion

Effective TLS troubleshooting starts by pinpointing **who is verifying whom, on which connection hop, and whether failure occurs before or after HTTP**. TCP timeouts, TLS alerts, PKIX path building failures, hostname mismatches, and HTTP 502 errors stem from distinct root causes, even though all can look like "the website is unreachable" to users.

On Tomcat, inspect `SSLHostConfig`, certificate/keystore aliases, and the TLS implementation alongside SNI. On Java clients, inspect the exact truststore and `SSLContext` used by the running process. With proxies, separate public TLS from upstream TLS. With mTLS, both directions have independent identities, keystores, and trust policies.

Above all, **keep TLS validation intact**: gather evidence with OpenSSL/`curl`/`keytool`/JSSE debugging, fix the actual broken component, and re-verify using real hostnames, CAs, and clients.

## 20. References

- Apache Tomcat 10.1 - SSL/TLS Configuration How-To: https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html
- Apache Tomcat 10.1 - HTTP Connector Configuration, SSL Support: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 - The Host Container: https://tomcat.apache.org/tomcat-10.1-doc/config/host.html
- Apache Tomcat 10.1 - Remote IP Valve: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Oracle Java 21 - Java Secure Socket Extension (JSSE) Reference Guide: https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html
- Oracle Java 21 - keytool command: https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html
- OpenSSL - s_client manual: https://docs.openssl.org/master/man1/openssl-s_client/
- OpenSSL - x509 manual: https://docs.openssl.org/master/man1/openssl-x509/
- curl manual: https://curl.se/docs/manpage.html
- RFC 8446 - The Transport Layer Security (TLS) Protocol Version 1.3: https://www.rfc-editor.org/rfc/rfc8446
- RFC 6066 - TLS Extensions, Server Name Indication: https://www.rfc-editor.org/rfc/rfc6066
- RFC 9525 - Service Identity in TLS: https://www.rfc-editor.org/rfc/rfc9525
