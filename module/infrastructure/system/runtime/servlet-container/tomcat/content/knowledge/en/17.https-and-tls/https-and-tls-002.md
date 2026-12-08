# SSLHostConfig, Certificates, and Secure Connector Configuration

For a Java web application to serve HTTPS directly through Apache Tomcat, you need to configure a **Connector accepting TLS connections**, an **SSLHostConfig defining the TLS policy**, and a **Certificate supplying the certificate and private key**. Simply opening port 8443 or setting `scheme="https"` is not enough to turn an HTTP Connector into an HTTPS Connector.

In production, proper configuration goes beyond "the browser shows a padlock." You must verify certificate validity, domain names in the SAN, the certificate chain, TLS protocols and algorithms, secret management, private key permissions, traffic routing, and the certificate renewal schedule. This lesson explains each layer, shows how to write verifiable Tomcat configurations, and covers troubleshooting common issues.

## 1. Which Layer of Tomcat Handles TLS?

With direct HTTPS connections, the client performs the TLS handshake with the **Connector**, and only afterward does Tomcat process the HTTP request and dispatch it through Engine → Host → Context → Servlet.

~~~mermaid
sequenceDiagram
    participant B as Browser / API Client
    participant C as HTTPS Connector
    participant S as SSLHostConfig / Certificate
    participant E as Engine / Host / Context
    participant A as Servlet

    B->>C: TCP connection to HTTPS port
    B->>C: TLS ClientHello, possibly with SNI/ALPN
    C->>S: Select matching TLS config and certificate
    S-->>C: Certificate, key, TLS policy
    C-->>B: TLS handshake and proof of private key possession
    Note over B,C: TLS channel established
    B->>C: HTTP request over TLS
    C->>E: CoyoteAdapter / Mapper routing
    E->>A: Filter chain and Servlet processing
    A-->>C: HTTP response
    C-->>B: Response encrypted over TLS
~~~

Three entities that are easily confused:

| Component | Scope | Responsibility |
|---|---|---|
| `Connector` | Network endpoint of a Service | Bind IP/port, accept TCP, decrypt TLS, handle HTTP/1.1 or HTTP/2 |
| `SSLHostConfig` | A TLS configuration inside an HTTPS Connector | Hostname selection via SNI, protocol/cipher policy, client certificate verification |
| `Certificate` | Certificate/key of an SSLHostConfig | Supply certificate chain and private key, via keystore or PEM |
| Catalina `Host` | Virtual host of an Engine | Select web application by HTTP `Host` or `:authority` after handshake |

**SSLHostConfig is not a Catalina Host.** They serve two distinct stages: selecting the TLS configuration during the handshake and selecting the web application once HTTP is read.

## 2. TLS Certificates, Private Keys, and Certificate Chains

An HTTPS endpoint typically requires:

- **Server certificate:** a certificate containing the server's public key and identity, primarily checked via Subject Alternative Name (SAN).
- **Private key:** the secret key corresponding to the public key, used to prove the server owns the key pair during the TLS handshake.
- **Intermediate certificate(s):** intermediate certificates that help the client build a trust path to a trusted root CA.
- **Client-side trust anchors:** root CAs/trust stores used by the browser or HTTP client to verify the server.
- **TLS policy:** the TLS versions, cipher suites, and algorithms permitted by the JDK/TLS provider.

The server typically sends its server certificate and required intermediates, without needing to send common root CAs already present in the client's trust store. Self-signed certificates used in labs will not be trusted by clients by default unless the corresponding CA is added.

**The domain name must appear in the SAN** of the certificate and match the hostname the client accesses. Having only a Common Name (CN) is not a reliable basis for modern hostname verification.

For example, accessing `https://api.example.com` requires the certificate to contain `DNS:api.example.com` or a wildcard SAN matching hostname-checking rules. A certificate for `shop.example.com` is not valid for `api.example.com`.

### Private Keys Must Be Protected

- Never commit private keys, keystore passwords, or PEM keys to Git.
- Restrict read permissions to the Tomcat account; other accounts that do not need access must not be granted it.
- Do not reuse the same private key across all environments without a clear risk-control process and justification.
- Maintain a strategy for rotation, revocation, and response if key compromise is suspected.
- Never write key values or passwords to logs, diagnostic dumps, or shared documentation.

## 3. What Are the Minimal Components of an HTTPS Connector?

Illustrative example for an NIO Connector on Tomcat branches supporting the `SSLHostConfig` / `Certificate` structure:

~~~xml
<Service name="Catalina">
    <Connector
        address="0.0.0.0"
        port="8443"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        SSLEnabled="true"
        scheme="https"
        secure="true"
        connectionTimeout="20000">

        <SSLHostConfig
            hostName="_default_"
            protocols="TLSv1.2,TLSv1.3">

            <Certificate
                certificateKeystoreFile="conf/tls/server.p12"
                certificateKeystoreType="PKCS12"
                certificateKeystorePassword="REPLACE_WITH_SECURE_VALUE"
                certificateKeyAlias="tomcat"
                type="RSA" />

        </SSLHostConfig>
    </Connector>

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
~~~

This is an **explanatory structural example**, not a `server.xml` snippet to copy verbatim into production. `REPLACE_WITH_SECURE_VALUE` is an intentional placeholder: without supplying the real password via a trusted secret-management mechanism, the Connector cannot open the keystore. The example uses an RSA certificate so `type="RSA"` is declared; if the certificate is EC/ECDSA, choose the appropriate type.

Key attributes:

| Attribute | Where Configured | Meaning |
|---|---|---|
| `port` | Connector | Listening port, e.g., 8443 or 443 |
| `address` | Connector | Interface the Connector listens on; use a specific IP if you do not want to bind all interfaces |
| `protocol` | Connector | HTTP endpoint implementation, e.g., `Http11NioProtocol` |
| `SSLEnabled` | Connector | Enables SSL/TLS on the Connector |
| `scheme` | Connector | Scheme seen by the application for requests |
| `secure` | Connector | Request security state per the Servlet API |
| `defaultSSLHostConfigName` | Connector | Default SSLHostConfig name used when no SNI config matches |
| `hostName` | SSLHostConfig | TLS config name selected via SNI |
| `protocols` | SSLHostConfig | Allowed TLS protocols per version and provider |
| `certificateKeystoreFile` | Certificate | Path to the keystore containing the private key and certificate chain |
| `certificateKeystorePassword` | Certificate | Password to open the keystore, supplied securely |
| `certificateKeyAlias` | Certificate | Alias of the private key/certificate entry to use |
| `type` | Certificate | Certificate type such as RSA or EC, tied to the key algorithm |

An actual `server.xml` already has a Service and Engine. Do not add a second Service/Engine just to paste an example. Place the Connector inside the active Service. Before deploying, check the valid attributes for your exact Tomcat version and TLS provider.

## 4. SSLHostConfig and Certificate Are Not Interchangeable

One `SSLHostConfig` can manage multiple Certificates for supported key types; the TLS stack selects a certificate matching the client's capabilities and active policy.

Conceptual example:

~~~xml
<SSLHostConfig
    hostName="_default_"
    protocols="TLSv1.2,TLSv1.3">

    <Certificate
        certificateKeystoreFile="conf/tls/server-rsa.p12"
        certificateKeystoreType="PKCS12"
        certificateKeystorePassword="RSA_KEYSTORE_SECRET"
        type="RSA" />

    <Certificate
        certificateKeystoreFile="conf/tls/server-ec.p12"
        certificateKeystoreType="PKCS12"
        certificateKeystorePassword="EC_KEYSTORE_SECRET"
        type="EC" />
</SSLHostConfig>
~~~

This example illustrates serving both RSA and EC; the keystores must hold the matching certificates/keys. Support for certificate selection and password/alias attributes must be verified against your specific Tomcat version, TLS implementation, and keystore. Do not create multiple Certificates of the same type inside one SSLHostConfig expecting Tomcat to pick arbitrarily.

Do not confuse **certificate type** with **TLS protocol**. RSA/EC describe the key/certificate algorithm, whereas TLSv1.2/TLSv1.3 describe the handshake and channel-protection protocol.

## 5. PKCS12 Keystore: Packaging Keys and Certificates

`PKCS12` (`.p12`, `.pfx`) is a common format containing the private key, certificate, and chain in a single password-protected file.

A typical workflow:

1. Generate a key pair and CSR with the appropriate SANs.
2. Submit the CSR to the CA per the certification workflow.
3. Receive the certificate and intermediate chain.
4. Combine key + certificate + chain into a PKCS12 file if needed.
5. Place the file where Tomcat has read permission.
6. Configure `Certificate` to point to the exact file and alias.
7. Run configtest, start Tomcat, and verify the handshake and certificate chain from a client.

### Example: Creating a Self-Signed Keystore for a Lab

The snippet below is only suitable for learning or testing environments; **do not use this self-signed certificate as a public production certificate**:

~~~bash
keytool -genkeypair \
  -alias tomcat \
  -keyalg RSA \
  -keysize 3072 \
  -validity 30 \
  -storetype PKCS12 \
  -keystore dev-local.p12 \
  -dname "CN=dev.local" \
  -ext "SAN=dns:dev.local"
~~~

`keytool` prompts for the password interactively. Never embed passwords directly in shared scripts or command lines, as they can be captured in shell history or process monitoring tools.

Inspect the contents:

~~~bash
keytool -list -v \
  -storetype PKCS12 \
  -keystore dev-local.p12
~~~

Verify in the output: the alias, entry type as private key entry, expiration date, SAN, and certificate chain. If the configured alias does not exist in the keystore, the Connector may fail to initialize.

### Packaging a CA-Issued Certificate into PKCS12

Assuming you have `server.key`, `server.crt`, and `intermediates.pem`:

~~~bash
openssl pkcs12 -export \
  -inkey server.key \
  -in server.crt \
  -certfile intermediates.pem \
  -name tomcat \
  -out server.p12
~~~

OpenSSL prompts for the PKCS12 password and may prompt for the input private key's passphrase. Verify the number of certificates packaged and the chain after export; do not confuse the intermediate chain with a root certificate or a certificate for a different hostname.

## 6. PEM Configuration: Separate Certificate and Private Key Files

Instead of PKCS12, modern Tomcat versions can configure certificates and keys in PEM format via `Certificate` attributes.

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true">

    <SSLHostConfig
        hostName="_default_"
        protocols="TLSv1.2,TLSv1.3">

        <Certificate
            certificateFile="conf/tls/server.crt"
            certificateKeyFile="conf/tls/server.key"
            certificateChainFile="conf/tls/intermediates.pem"
            type="RSA" />

    </SSLHostConfig>
</Connector>
~~~

Here:

- `certificateFile`: server certificate.
- `certificateKeyFile`: corresponding private key.
- `certificateChainFile`: appropriate intermediate certificate chain.
- `type`: key algorithm of the certificate, e.g., RSA.

An unencrypted PEM private key must be strictly protected on the filesystem. If using an encrypted private key, configure the passphrase via supported attributes and a secret mechanism compatible with your Tomcat/TLS provider.

**Do not mix keystore and PEM attributes in the same `Certificate`** without understanding your version's support rules. Choose one primary format and verify that the server presents the proper chain.

## 7. SNI: Multiple Domains Sharing the Same IP and HTTPS Port

SNI (*Server Name Indication*) is a TLS extension that clients can send in `ClientHello` to tell the server which hostname they are connecting to **before sending an HTTP request**. Tomcat uses SNI to select the appropriate `SSLHostConfig`.

Suppose one HTTPS Connector serves both `shop.example.com` and `api.example.com`:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true"
    defaultSSLHostConfigName="shop.example.com">

    <SSLHostConfig
        hostName="shop.example.com"
        protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/tls/shop.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="SHOP_KEYSTORE_SECRET"
            type="RSA" />
    </SSLHostConfig>

    <SSLHostConfig
        hostName="api.example.com"
        protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/tls/api.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="API_KEYSTORE_SECRET"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

The passwords above are placeholders and must not be used in production. Each keystore needs a certificate with a SAN matching its corresponding hostname.

**Why must `defaultSSLHostConfigName` be configured?** If a client does not send SNI or sends a name that matches no `SSLHostConfig`, Tomcat needs a default TLS configuration to handle the handshake as designed. Never treat this fallback as a mechanism permitting unknown hostnames to access sensitive applications.

### How Do SNI and HTTP Host Differ?

| Stage | Signal | Used For |
|---|---|---|
| TLS handshake | SNI in ClientHello | Selecting `SSLHostConfig`/certificate |
| After TLS is established | HTTP/1.1 `Host` or HTTP/2 `:authority` | Selecting Catalina `Host`, `Context`, and `Servlet` |
| At a reverse proxy | Proxy-received Host/SNI and backend-forwarded Host | Determining edge certificate and Tomcat virtual host |

If SNI is `shop.example.com` while HTTP `Host` is `api.example.com`, the handshake certificate does not guarantee the HTTP request routes to the shop Host. Proxies and applications must restrict hostnames, enforce domain policies, and never trust arbitrary `Host` headers to build sensitive absolute links.

## 8. TLS Protocols, Ciphers, and Providers

TLS versions do not offer equal security. For new deployments on supported JDKs/Tomcats, prefer **TLS 1.3** and retain **TLS 1.2** when needed for legitimate client compatibility. TLS 1.0/1.1 are deprecated and generally must be disabled under current security policies.

Example `SSLHostConfig` attribute:

~~~xml
<SSLHostConfig
    hostName="_default_"
    protocols="TLSv1.2,TLSv1.3">
    <!-- Certificate declared here -->
</SSLHostConfig>
~~~

Actual enforcement also depends on:

- Tomcat version.
- JDK version and Java security policy.
- The TLS provider in use, such as JSSE or OpenSSL integration when appropriate components are present.
- Supported cipher suites and key/certificate algorithms.
- OS and native libraries if used by the runtime.

Do not just look at the XML config and conclude TLS 1.3 is active. Test an actual handshake, check the negotiated protocol, and inspect startup logs.

### Be Careful with Cipher Lists

Cipher suite attributes can use different syntax/names between JSSE and OpenSSL. A cipher list copied from an old blog post might be ignored, incompatible, or prevent many clients from connecting.

Before defining a custom cipher allowlist, check the defaults of your JDK/Tomcat and organizational policy. If restriction is needed, test with both modern and still-supported clients; confirm TLS 1.2, TLS 1.3, and matching certificate key types. Never re-enable weak algorithms just to accommodate one outdated client without assessing the risk.

## 9. TLS Provider: JSSE and OpenSSL Support

Tomcat can perform TLS via Java's **JSSE** or via an **OpenSSL**-backed implementation when library and version prerequisites are met. This affects the cryptographic backend, protocol versions, ciphers, certificates, and features such as ALPN.

Do not confuse **Tomcat Native/OpenSSL TLS support** with the **legacy APR/native Connector**. Using OpenSSL for TLS does not mean the application is running a standalone APR Connector.

Selection workflow:

1. Confirm supported Tomcat and JDK versions.
2. Start with a simple TLS configuration on the NIO Connector.
3. Verify the actual TLS implementation from startup logs and configuration.
4. Switch providers only when there is a clear feature, compatibility, or benchmark requirement.
5. Test certificate loading, ALPN, ciphers, client certs, and certificate rotation after any change.

Do not assume OpenSSL is always faster than JSSE across every workload.

## 10. HTTP/2 over HTTPS: ALPN and UpgradeProtocol

HTTP/2 is an application protocol; setting `SSLEnabled=true` **does not automatically enable HTTP/2**. With HTTPS, HTTP/2 is usually negotiated between client and server via **ALPN** during the TLS handshake.

Example:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true">

    <UpgradeProtocol
        className="org.apache.coyote.http2.Http2Protocol" />

    <SSLHostConfig
        hostName="_default_"
        protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/tls/server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="REPLACE_WITH_SECRET"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Verify that your JDK/TLS provider supports ALPN as required by your Tomcat version. If the client negotiates `h2`, HTTP/2 is used; if it only negotiates `http/1.1`, the client can still connect without HTTP/2.

If TLS terminates at a reverse proxy, the client can speak HTTP/2 to the proxy while the proxy forwards requests via HTTP/1.1 to Tomcat. That is normal and does not require the Tomcat backend to support HTTP/2.

## 11. Mutual TLS (mTLS): Requiring a Client Certificate

Standard HTTPS lets the client verify the server certificate. **mTLS** adds a step where the server requests and verifies a **client certificate**.

Illustrative mTLS configuration:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true">

    <SSLHostConfig
        hostName="_default_"
        protocols="TLSv1.2,TLSv1.3"
        certificateVerification="required"
        truststoreFile="conf/tls/client-truststore.p12"
        truststoreType="PKCS12"
        truststorePassword="CLIENT_TRUSTSTORE_SECRET">

        <Certificate
            certificateKeystoreFile="conf/tls/server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="SERVER_KEYSTORE_SECRET"
            type="RSA" />

    </SSLHostConfig>
</Connector>
~~~

This template shows how to combine a server certificate with a truststore used to verify client certificates; all secrets must be supplied securely. Across different Tomcat versions, attribute names and verification mechanisms may vary—consult the documentation for your exact version.

Distinguish between:

- **Server keystore/private key:** used by Tomcat to prove the server's identity.
- **Server truststore in mTLS:** used by Tomcat to decide which CAs are trusted when verifying client certificates.
- **Client truststore:** used by the browser/client to verify Tomcat's certificate.

mTLS is only TLS-layer authentication. The application still needs to map the certificate identity to business permissions, a tenant, or a service account; never treat "having a trusted CA certificate" as authorization to access every API.

If a Servlet needs to inspect the client certificate, Jakarta Servlet defines a standard request attribute such as `jakarta.servlet.request.X509Certificate`. Whether the attribute is populated depends on TLS termination, the Connector, and configuration; with proxy mTLS, you need a controlled mechanism to forward the verified identity and must never trust arbitrary client-supplied headers.

## 12. TLS Termination at Tomcat or the Reverse Proxy?

Not every deployment needs Tomcat to manage public certificates directly.

### Option A — TLS Termination at Tomcat

~~~text
Browser -- HTTPS --> Tomcat HTTPS Connector --> Servlet
                  SSLHostConfig / Certificate
~~~

Advantages: Tomcat directly holds TLS connection metadata and client certs if configured; fewer hops. Trade-off: every HTTPS instance must manage certificates, private keys, ciphers, and renewals appropriately.

### Option B — TLS Termination at the Reverse Proxy

~~~text
Browser -- HTTPS --> Load balancer / Nginx / Apache HTTP Server
                            |
                            | Internal HTTP or HTTPS re-encryption
                            v
                        Tomcat Connector
                            |
                            v
                          Servlet
~~~

Advantages: unified certificates, TLS policy, routing, and observability at the edge. Clients can speak HTTP/2 to the proxy while speaking HTTP/1.1 to Tomcat. Drawback: Tomcat does not automatically know the client used HTTPS unless the proxy passes trusted metadata.

When proxy and Tomcat communicate over internal HTTP:

- Bind the backend Connector to loopback/private interfaces.
- Firewall so only the reverse proxy can connect.
- The proxy must overwrite or control forwarded headers such as `X-Forwarded-For` and `X-Forwarded-Proto`.
- Configure `RemoteIpValve` with a trusted proxy list if the application needs the true client IP/scheme.
- Test `request.isSecure()`, redirect URLs, and `Secure` cookies.
- If the backend network is untrusted or compliance requires it, use HTTPS re-encryption/mTLS to Tomcat.

### Example Loopback-Only Backend Connector

~~~xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000" />
~~~

This snippet is **not** an HTTPS Connector; it should only accept HTTP from a trusted proxy on the same host. If the proxy is on another machine, use a private IP and appropriate ACLs/firewalls.

Do not mechanically set `scheme="https"` or `secure="true"` for all internal traffic if the Connector can still be reached over untrusted unencrypted paths. Maintain a clear traffic-source model.

## 13. HTTP-to-HTTPS Redirects and HSTS

A site can open HTTP port 80 or 8080 solely to redirect to HTTPS. In Tomcat, the HTTP Connector's `redirectPort` attribute helps redirect requests when a *security constraint* requires confidential transport, **not to automatically redirect every HTTP URL**.

Example:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    redirectPort="8443" />
~~~

To redirect all HTTP requests, policies are typically configured at the reverse proxy or application/security framework, testing the host, query string, status code, and HTTP methods. Avoid open redirects based on an unvalidated `Host` header.

**HSTS (HTTP Strict Transport Security)** is a header on an HTTPS response instructing the browser to prefer HTTPS for that hostname for a specified duration.

Example:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

Wait: let's check line 491-493 of VI 002: it uses `~~~http` and `~~~`, NOT ` ``` `! Let me be careful to use `~~~http` and `~~~` cleanly without mixing. Continuing translation of 002:

Only use `includeSubDomains` when all related subdomains actually support HTTPS with valid certificates. Do not enable `preload` unless long-term operational requirements are met. HSTS cannot fix a bad TLS certificate or an exposed HTTP backend.

Tomcat can add security headers via a Filter or application, though HSTS can also live at the reverse proxy. Place it at the layer generating the HTTPS response and avoid conflicting policies.

## 14. Secret Management and File Permissions

The configuration examples above use placeholders instead of real passwords. For production, choose a supported, controlled secret-provisioning mechanism:

- A secret manager or secure configuration source combined with per-instance permissions.
- Tomcat property substitution if a trusted `PropertySource` has been configured.
- A JDK/provider mechanism or platform certificate-management service when supported.
- Clear rotation and audit policies.

**Do not assume Tomcat resolves environment variables directly just because XML contains a placeholder.** Property substitution must be configured and verified; transit paths, config files, and process arguments can also leak secrets if deployed carelessly.

Reference file permissions:

| Resource | Who Should Read? | Who Should Write? |
|---|---|---|
| Private key / PKCS12 | Tomcat service account and required admin group | Only authorized certificate issuance/rotation processes |
| Public certificate/chain | Publicly readable per certificate nature | Only issuance process |
| `server.xml` and secret source | Admin account, Tomcat if needed | Authorized operations team |
| mTLS truststore | Tomcat account and authorized CA administrators | Truststore update process |
| TLS/startup logs | Authorized observability systems | Tomcat and relevant agents |

Never use `777` permissions or allow all users on the server to read private keys. Protect backups of keys/keystores with the same security as the originals. If private key compromise is suspected, changing the file password is not enough; rotate the key pair and its certificate.

## 15. Inspecting Certificates and Expiry Before Deployment

For a PEM certificate:

~~~bash
openssl x509 \
  -in server.crt \
  -noout \
  -subject \
  -issuer \
  -dates \
  -ext subjectAltName
~~~

Verify:

- Whether the SAN contains the real hostname clients access.
- Whether `notBefore` and `notAfter` are valid for server/client clocks.
- Whether the issuer and intermediate chain are correct.
- Key type and signature algorithm comply with policy.
- The new certificate matches the installed private key.

For PKCS12:

~~~bash
keytool -list -v \
  -storetype PKCS12 \
  -keystore server.p12
~~~

If the file holds multiple aliases, verify the alias selected by `certificateKeyAlias` and the chain for that specific alias. Do not inspect a different alias and assume the TLS configuration is valid.

A certificate may be unexpired yet still rejected by clients due to wrong SAN, missing intermediate, untrusted CA, revocation, or client policy. Never check only `notAfter`.

## 16. Testing the Connector with configtest, OpenSSL, and curl

### Step 1 — Check Tomcat Configuration

Linux:

~~~bash
$CATALINA_HOME/bin/catalina.sh configtest
~~~

Windows:

~~~powershell
& "$env:CATALINA_HOME\bin\catalina.bat" configtest
~~~

`configtest` catches some parse/configuration errors, but does not replace starting the Connector and testing an actual handshake. For example, keystore file permissions, a mismatched private key, or an occupied port may only surface when the Connector initializes.

### Step 2 — Check Listening Ports

Linux:

~~~bash
ss -ltnp
~~~

Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Verify the right Tomcat instance process is bound to the expected IP and port. If port 8443 is not open, read startup logs before troubleshooting clients.

### Step 3 — Test TLS Handshake and SNI

~~~bash
openssl s_client \
  -connect shop.example.com:8443 \
  -servername shop.example.com \
  -showcerts \
  -alpn h2,http/1.1
~~~

Observe the chain sent by the server, certificate verification result, negotiated TLS protocol, cipher, and ALPN. If the client does not trust an internal CA, provide the correct CA chain via a proper trust mechanism; never disable certificate checking by default.

Test TLS 1.2 or 1.3 individually if supported by the client/OpenSSL:

~~~bash
openssl s_client \
  -connect shop.example.com:8443 \
  -servername shop.example.com \
  -tls1_2
~~~

~~~bash
openssl s_client \
  -connect shop.example.com:8443 \
  -servername shop.example.com \
  -tls1_3
~~~

If TLS 1.3 fails, check the JDK/TLS provider, protocol policy, ciphers, and client capabilities rather than assuming the certificate is bad.

### Step 4 — Check HTTP and Hostname

~~~bash
curl -v https://shop.example.com:8443/health
~~~

Test before DNS cutover or test a staging endpoint via a specific IP while keeping SNI and HTTP Host intact:

~~~bash
curl -v \
  --resolve shop.example.com:8443:192.0.2.10 \
  https://shop.example.com:8443/health
~~~

`192.0.2.10` is a documentation example address; replace it with your real lab IP. `--resolve` is useful for testing a new node before updating DNS while still validating the certificate against the real hostname.

If using an internal CA, supply the verifying CA with `--cacert`. **Do not use `-k`/`--insecure` as evidence that production HTTPS is configured properly**, because that option skips critical certificate checks.

## 17. How to Verify Multi-Domain SNI

With a Connector having two `SSLHostConfig` entries `shop.example.com` and `api.example.com`, make **two** connections with different SNIs:

~~~bash
openssl s_client \
  -connect 192.0.2.10:8443 \
  -servername shop.example.com \
  -showcerts
~~~

~~~bash
openssl s_client \
  -connect 192.0.2.10:8443 \
  -servername api.example.com \
  -showcerts
~~~

Compare the returned certificate SANs and issuers. The expected result is that each hostname receives its configured certificate. Then also test HTTP Host/virtual host mapping using `curl --resolve` for each domain.

If both connections return the same certificate, check:

1. Is the client actually sending SNI?
2. Is `hostName` on each `SSLHostConfig` correct?
3. Does `defaultSSLHostConfigName` point to an existing configuration?
4. Do the keystores for the two hosts accidentally contain the same certificate?
5. Is a reverse proxy in front terminating TLS instead of Tomcat?

Do not test SNI using raw IP requests alone, as IP requests may not select the hostname's `SSLHostConfig`.

## 18. Renewing and Rotating Certificates in Production

Certificates expire and must be replaced before expiration. Rotation should be a repeatable process:

1. Monitor `notAfter` of the certificate actually seen by clients; alert ahead of expiry per organizational policy.
2. Issue/renew a certificate with the right SAN; consider generating a new private key per security policy.
3. Verify the certificate, intermediate chain, keystore alias, and file permissions.
4. Stage new files in staging or a secret store; never overwrite an active key mid-copy.
5. Update configurations/keystores via a mechanism supported by your Tomcat version.
6. Apply changes via TLS config reload/restart **only if** that method is confirmed supported and tested; otherwise, perform a rolling restart with draining.
7. Test handshake/SNI/ALPN on the updated node and verify the new certificate fingerprint/expiry.
8. Shift traffic gradually, monitor TLS/HTTP errors, and update remaining nodes.
9. Revoke/delete old keys per policy once rollback is no longer needed and handoff is safely verified.

Some Tomcat versions support reloading certificates/TLS configs via tooling/JMX to a certain extent. **Do not assume replacing a `.p12` file on disk is picked up immediately by the JVM**; verify actual reload capabilities for your exact Tomcat version and operational setup. Rolling restarts remain the most predictable choice when reload behavior is unclear.

## 19. TLS Performance and Connector Load

TLS consumes CPU for handshakes and encryption/decryption. However, request latency also depends on application code, thread pools, databases, and the network.

Metrics to measure:

- New TLS handshakes per second and connection reuse rate.
- TLS 1.2/1.3 ratio, negotiated ciphers, and ALPN.
- CPU, memory, GC, busy threads, and socket count.
- Connection timeouts, keep-alive, and p95/p99 request latency.
- Handshake errors, client aborts, and upstream proxy resets.
- Certificate verification load if mTLS is enabled.
- Reconnection spikes when many clients reconnect after restarts or load balancer events.

Changing `maxThreads`, `maxConnections`, or `acceptCount` does not directly fix bad certificates or incompatible TLS handshakes. Before tuning Connector settings, separate handshake overhead from Servlet execution time and database wait time.

With HTTP/2, concurrent streams do not equal TCP socket count; looking only at socket counts can misrepresent application load.

## 20. Common Errors and Isolation

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| Tomcat fails to open HTTPS port | XML error, port in use, permissions, or Connector failed to init | Startup logs, `configtest`, listening ports |
| `Keystore was tampered with` / wrong password | Wrong password, keystore type, or file | PKCS12 type, alias, secret source, file permissions |
| `Cannot recover key` | Mismatched private key password/alias | Key entry, alias, and passphrase supply mechanism |
| TLS handshake fails | No common protocol/cipher, invalid cert/key | Client/server protocols and ciphers, TLS provider |
| Browser reports domain mismatch | SAN missing hostname or SNI picks wrong cert | SAN, `SSLHostConfig hostName`, client SNI |
| Browser reports missing chain | Intermediate certificate not properly configured | Server chain `openssl s_client -showcerts`, CA chain |
| Browser reports certificate expired | Certificate expired or system clock wrong | `notAfter`, cert on live node, system clock |
| Client cannot use TLS 1.3 | JDK, TLS provider, client, or policy lacks support | Handshake with `-tls1_3`, runtime versions |
| HTTP/2 is not negotiated | Missing `UpgradeProtocol`, ALPN, or proxy speaks HTTP/1.1 | `curl --http2`, `openssl -alpn`, proxy config |
| mTLS rejects valid client | Truststore lacks required CA or client omits chain | Truststore, client cert, issuer, TLS logs |
| `isSecure()` false behind proxy | Tomcat does not receive scheme from trusted proxy | `RemoteIpValve`, `X-Forwarded-Proto`, proxy trust |
| HTTPS redirect loop | Proxy/backend disagree on scheme, Host, or redirects | Forwarded headers, redirect policy, cookie flags |
| Only some nodes have new cert | Unsynchronized rotation or traffic hitting old node | `--resolve` per node, serial/fingerprint, rollout |
| TLS works but Servlet returns 404 | SNI/cert is right but Catalina Host/Context mapping is wrong | HTTP Host, Engine/Host/Alias, app context path |

When investigating TLS issues, proceed in order: **TCP → TLS handshake → certificate trust → HTTP routing → Servlet**. A failure occurring before the handshake completes cannot be fixed with a servlet mapping or Filter.

## 21. Practice Scenario for Verifying Security Configuration

Assume application `/shop` runs on Tomcat 10.1 with Java 17, testing direct HTTPS on port 8443. Steps:

1. Create a lab certificate with SAN `shop.local.test`, a private key, and a PKCS12 keystore, ensuring the right alias.
2. Configure an NIO Connector with `SSLEnabled=true` and an `SSLHostConfig` pointing to the keystore.
3. Restrict to TLS 1.2/1.3 as supported by the JDK/provider and lab policy.
4. Run `catalina.sh configtest`, then start Tomcat and check startup logs.
5. Verify socket 8443 is listening on the intended interface.
6. Use `openssl s_client -servername shop.local.test` to inspect the certificate, protocol, and chain.
7. Configure the client to trust the lab CA in a controlled manner, then access `/shop/health` using `curl --resolve`.
8. Test with a mismatched SNI and observe the default certificate; do not treat this as a reason to grant access to the app.
9. Test TLS 1.2 and 1.3 with capable clients; record the actual negotiated protocol.
10. Replace the certificate with one having a new SAN in staging, apply restart/reload via the verified mechanism, and re-test.
11. If using a proxy, move TLS termination to the proxy and verify scheme, client IP, redirects, and `Secure` cookies.
12. Practice rolling back to the tested previous certificate/config if production handshakes fail.

Never use production IPs/hostnames or keys in labs; never push private key files or keystore passwords to source control.

## 22. Production HTTPS Connector Checklist

- [ ] Confirmed Tomcat/JDK/TLS provider compatibility with required TLS versions.
- [ ] Connector enables `SSLEnabled` and binds the right IP/port; firewall permits only necessary sources.
- [ ] Every `SSLHostConfig` has an appropriate `hostName`; `defaultSSLHostConfigName` is intentional.
- [ ] Certificate and private key match; SAN covers all real hostnames.
- [ ] Certificate chain includes required intermediates; clients can verify the trust chain.
- [ ] Keystore/PEM files and passwords are managed securely; no committed secrets.
- [ ] Private key/keystore file permissions adhere to least privilege.
- [ ] TLS protocols/ciphers are verified with live handshakes, not just by reading XML.
- [ ] If HTTP/2 is needed, `UpgradeProtocol` is configured and ALPN is verified.
- [ ] If mTLS is needed, CA truststore and client-identity-to-permission mapping are tested.
- [ ] If behind a reverse proxy, scheme/client IP/Host headers come only from trusted proxies.
- [ ] HTTP redirects and HSTS follow domain policy.
- [ ] Alerts exist for certificate expiry ahead of deadline; rotation and rollback runbooks exist.
- [ ] SNI verified for all domains and per node using `curl --resolve`.
- [ ] Startup logs, TLS errors, CPU, and HTTP latency are monitored.
- [ ] Ran `configtest`, staging handshake tests, and smoke tests before serving live traffic.

**Conclusion:** The `Connector` creates the HTTPS endpoint, `SSLHostConfig` defines TLS policy and handshake domains, and `Certificate` provides the certificate/key for the endpoint. SNI selects the certificate, while HTTP `Host` routes requests to the Catalina application. Secure HTTPS configuration simultaneously requires managing keys, SAN/chains, protocols, reverse proxies, testing, and renewals under production procedures; seeing an `https://` URL alone is never proof of a proper setup.
