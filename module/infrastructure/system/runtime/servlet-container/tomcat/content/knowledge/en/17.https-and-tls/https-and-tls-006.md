# SNI and Multiple Certificates on One Listening Endpoint

An Apache Tomcat server can serve multiple domains over **the same IP address and a single HTTPS port**—for example, `www.example.test`, `api.example.test`, and `admin.example.test` all connecting to `203.0.113.10:443`. Each domain may require its own TLS certificate, protocol/cipher policy, or web application. **Server Name Indication (SNI)** lets the client send the target server name during the TLS handshake so the server can choose the right TLS configuration and certificate **before receiving an HTTP request**.

In Tomcat, one HTTPS Connector can hold **multiple `SSLHostConfig` elements**, each representing a TLS virtual host. Each `SSLHostConfig` contains one or more `Certificate` elements providing certificates and private keys for supported algorithm types. This mechanism is essential when running multiple websites or APIs behind a single listener.

However, SNI is **not** a web application routing mechanism and **not** a user authentication mechanism. SNI operates during the TLS handshake to select a certificate; once TLS is established, Tomcat separately selects the `Host` and `Context` from the host in the HTTP request. Both steps must be configured consistently, though they remain fundamentally **independent**.

This lesson belongs to the **HTTPS and TLS** chapter of module `RUNTIME_SERVLET_CONTAINER_TOMCAT`. Within the broader study of Tomcat architecture and operations as a Java servlet container—from Connectors, Servlet lifecycle, classloaders, WAR deployment, sessions, and JNDI to logging, monitoring, performance, and production troubleshooting—we focus here on how SNI works, configuring multiple certificates, verifying behavior, and managing them safely in production.

## 1. Why Does One Connector Need Multiple Certificates?

Suppose an organization runs three services:

| Domain | Application | Certificate Requirement |
|---|---|---|
| `www.example.test` | Customer website | Certificate with SAN for `www.example.test` |
| `api.example.test` | REST API | Certificate with SAN for `api.example.test` |
| `admin.example.test` | Admin portal | Dedicated certificate for `admin.example.test` |

DNS for these domains can point to the same reverse proxy or directly to one Tomcat instance. When Tomcat terminates HTTPS directly, it must know which certificate to send for each connection. Before SNI, a single IP:port had to use one shared certificate, a multi-SAN/wildcard certificate, or dedicate a separate IP/port to each certificate.

SNI enables Tomcat to select the TLS configuration by domain right inside `ClientHello`. Consequently, you can:

- Use a single HTTPS Connector to serve multiple hostnames.
- Manage certificates and private keys per domain.
- Isolate certain TLS policies per hostname where required.
- Renew or rotate certificates for individual hostnames with clear blast radius.
- Avoid opening a separate HTTPS port for each application.

SNI **does not replace DNS**. The client still needs the target IP/port to open a TCP connection. DNS determines where the client connects; SNI tells the server on that connection which TLS domain the client wants.

## 2. TLS Handshake: Where Does SNI Appear?

A simplified HTTPS flow:

~~~mermaid
sequenceDiagram
    participant C as Browser / HTTP client
    participant T as Tomcat TLS Connector
    participant A as Tomcat Host / Context
    C->>C: Resolve DNS for api.example.test
    C->>T: TCP connect to IP:443
    C->>T: TLS ClientHello (SNI=api.example.test)
    T->>T: Look up SSLHostConfig by SNI
    T-->>C: TLS handshake, matching certificate chain
    C->>C: Verify CA, SAN, validity, and trust policy
    C-->>T: Complete TLS handshake
    C->>T: HTTPS GET /orders; Host=api.example.test
    T->>A: Select HTTP virtual Host, Context, and Servlet
    A-->>C: HTTP response inside TLS
~~~

SNI is sent as an extension in TLS `ClientHello` (RFC 6066). In TLS 1.3, most subsequent handshake messages are encrypted, though the SNI name itself normally remains visible in `ClientHello`. Newer mechanisms like Encrypted ClientHello (ECH) are a separate topic; do not assume a Tomcat Connector supports ECH merely because it supports SNI.

### 2.1. What Is Known Before vs. After the Handshake?

| Stage | Relevant Data | Consuming Component |
|---|---|---|
| After DNS lookup | Target IP and port | Client/network |
| TLS `ClientHello` | SNI, TLS versions, cipher/signature capabilities, ALPN | Tomcat TLS implementation |
| During TLS handshake | Certificate and proof of private key possession | TLS server and client |
| After TLS is established | HTTP `Host` or HTTP/2 `:authority`, URL path, headers, cookies | `Engine`, `Host`, `Context`, `Servlet` |

Tomcat cannot wait to read the HTTP `Host` header before picking a certificate in a standard TLS handshake: the client must validate the certificate **before** trusting the connection and sending HTTP requests. That is precisely what SNI solves.

### 2.2. SNI, HTTP Host, and SAN Are Distinct Concepts

- **SNI** is the hostname the client sends in TLS `ClientHello` to choose the TLS virtual host.
- **HTTP Host** (or HTTP/2 `:authority`) is the authority of the HTTP request after TLS setup, used for HTTP routing.
- **SAN** (Subject Alternative Name) is the list of identities the certificate was issued for, checked by the client against the target domain.

These three values usually match in normal requests, though the protocol does not enforce equality. Never treat client-declared SNI or `Host` headers as proof that a user is authorized to access an application.

## 3. How Tomcat Splits Responsibilities: Connector, SSLHostConfig, Host

In `server.xml`, the relevant elements are:

~~~text
Server
└── Service
    ├── Connector HTTPS :8443
    │   ├── SSLHostConfig hostName="www.example.test"
    │   │   └── Certificate (www)
    │   ├── SSLHostConfig hostName="api.example.test"
    │   │   └── Certificate (api)
    │   └── SSLHostConfig hostName="admin.example.test"
    │       └── Certificate (admin)
    └── Engine
        ├── Host name="www.example.test"
        │   └── Context /
        ├── Host name="api.example.test"
        │   └── Context /api
        └── Host name="admin.example.test"
            └── Context /
~~~

This is a **responsibility diagram**, not a complete XML configuration. The `Connector` belongs to the `Service` alongside `Engine`; each `Host`/`Context` has its own deployment config.

### 3.1. Connector: One TCP/TLS Listening Endpoint

An HTTPS Connector typically looks like:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true"
    defaultSSLHostConfigName="www.example.test">
    <!-- SSLHostConfig goes here -->
</Connector>
~~~

`port` sets the listening port; `SSLEnabled` activates TLS. `scheme="https"` and `secure="true"` supply proper scheme/secure metadata to Servlets when this Connector actually terminates HTTPS.

`defaultSSLHostConfigName` specifies the TLS config used **when `ClientHello` lacks SNI or the SNI name matches no configured host**. If omitted, it defaults to `_default_`. Tomcat requires every TLS Connector to have an `SSLHostConfig` matching this default name.

### 3.2. SSLHostConfig: TLS Virtual Host

An `SSLHostConfig` element defines TLS settings per hostname. Example:

~~~xml
<SSLHostConfig
    hostName="api.example.test"
    protocols="TLSv1.2,TLSv1.3">
    <!-- Certificate goes here -->
</SSLHostConfig>
~~~

`hostName` can be an FQDN or a wildcard domain such as `*.example.test` per Tomcat's supported syntax. Values are normalized to lowercase. `SSLHostConfig` names within the same Connector must be unique.

If `hostName` is omitted, the config takes the name `_default_`. That is merely Tomcat's internal default configuration name, **not** a public DNS name to put inside a TLS certificate.

### 3.3. Certificate: Certificate and Private Key

Each `SSLHostConfig` must contain at least one appropriate TLS credential—normally a `Certificate` element supplying:

- The server certificate.
- The matching private key.
- Any required intermediate certificate chain.
- The certificate algorithm type (e.g., `RSA` or `EC`), especially when multiple `Certificate` elements share one hostname.

Common sources are PEM files (`certificateFile`, `certificateKeyFile`, `certificateChainFile`) or keystores (`certificateKeystoreFile`, `certificateKeystoreType`, etc.). Attributes must remain consistent with the data format and TLS implementation.

### 3.4. Engine/Host: HTTP Routing After TLS

The `Host` element inside `Engine` provides **HTTP virtual hosting**. Adding `<Host name="api.example.test">` does not issue a TLS certificate for that domain. Conversely, adding `<SSLHostConfig hostName="api.example.test">` does not deploy an application into a matching HTTP Host.

| Mapping | Input | Output |
|---|---|---|
| TLS SNI routing | `ClientHello` SNI | `SSLHostConfig` and certificate |
| HTTP Host routing | HTTP `Host` / `:authority` | Tomcat `Host`, `Context`, and `Servlet` |

In production, keep the hostnames across both tables aligned by design, and explicitly handle unrecognized hostnames.

## 4. Configuring Multiple Domains and Certificates in One Connector

Suppose CA-issued certificate files have been placed on the Tomcat host with appropriate permissions:

~~~text
$CATALINA_BASE/
└── conf/
    └── tls/
        ├── www.crt
        ├── www.key
        ├── www-chain.pem
        ├── api.crt
        ├── api.key
        ├── api-chain.pem
        ├── admin.crt
        ├── admin.key
        └── admin-chain.pem
~~~

`.crt` files contain PEM certificates; `.key` files hold matching private keys; `*-chain.pem` files hold required intermediate certificates, **without repeating the leaf certificate** at the start of the chain. Filenames are illustrative only. Never generate or store real private keys in lesson repositories.

### 4.1. `server.xml` Example Using PEM

~~~xml
<Service name="Catalina">
    <Connector
        port="8443"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        SSLEnabled="true"
        scheme="https"
        secure="true"
        defaultSSLHostConfigName="www.example.test">

        <SSLHostConfig
            hostName="www.example.test"
            protocols="TLSv1.2,TLSv1.3">
            <Certificate
                certificateFile="conf/tls/www.crt"
                certificateKeyFile="conf/tls/www.key"
                certificateChainFile="conf/tls/www-chain.pem"
                type="RSA" />
        </SSLHostConfig>

        <SSLHostConfig
            hostName="api.example.test"
            protocols="TLSv1.2,TLSv1.3">
            <Certificate
                certificateFile="conf/tls/api.crt"
                certificateKeyFile="conf/tls/api.key"
                certificateChainFile="conf/tls/api-chain.pem"
                type="RSA" />
        </SSLHostConfig>

        <SSLHostConfig
            hostName="admin.example.test"
            protocols="TLSv1.2,TLSv1.3">
            <Certificate
                certificateFile="conf/tls/admin.crt"
                certificateKeyFile="conf/tls/admin.key"
                certificateChainFile="conf/tls/admin-chain.pem"
                type="RSA" />
        </SSLHostConfig>
    </Connector>

    <Engine name="Catalina" defaultHost="www.example.test">
        <Host name="www.example.test" appBase="webapps/www" />
        <Host name="api.example.test" appBase="webapps/api" />
        <Host name="admin.example.test" appBase="webapps/admin" />
    </Engine>
</Service>
~~~

This example focuses on TLS/SNI and Host mapping and omits other `server.xml` elements such as `Server`, `Listener`, or `GlobalNamingResources`. Do not overwrite an active `server.xml` verbatim with this excerpt.

Requirements:

1. Three `SSLHostConfig` elements with distinct `hostName` values inside **one** Connector.
2. `defaultSSLHostConfigName` matches one `SSLHostConfig` exactly—here `www.example.test`.
3. Each `SSLHostConfig` has a certificate and key matching its hostname.
4. Relative PEM paths resolve from `CATALINA_BASE`.
5. HTTP `Host` entries deploy the corresponding apps independently; they are not inferred from `SSLHostConfig`.
6. In production, DNS, live listeners, proxies, firewalls, roles/authorization, and certificate chains must be configured properly.

With this config, connections to `api.example.test:8443` sending the right SNI receive the API certificate; connections to `admin.example.test:8443` receive the Admin certificate. **No need to open three HTTPS ports.**

### 4.2. Verify Certs and Keys Before Starting

Each certificate needs a matching SAN, must be unexpired, trusted by clients, and match its private key. Inspect non-secret metadata:

~~~bash
openssl x509 -in conf/tls/api.crt -noout \
  -subject -issuer -dates -ext subjectAltName
~~~

Never rely solely on Subject CN for domain checks. Modern clients verify service identity primarily via SAN (`dNSName`); CN fallback may be rejected.

Verify that key and certificate form a matching pair by comparing public key fingerprints in a secure environment without exposing the private key. Ensure only the account running Tomcat can read the key; other users must not have read access.

## 5. Missing SNI or Unmatched Hostname: How Does Default Work?

Older clients or test tools may omit SNI. Some clients send an SNI matching no configured `SSLHostConfig`. In those cases, Tomcat uses the `SSLHostConfig` identified by `defaultSSLHostConfigName`.

~~~text
Connector :8443
  defaultSSLHostConfigName="www.example.test"

SNI="api.example.test"       -> api.example.test certificate
SNI="admin.example.test"     -> admin.example.test certificate
SNI="www.example.test"       -> www.example.test certificate
No SNI                       -> www.example.test certificate
SNI="unknown.example.test"   -> www.example.test certificate
~~~

**Fallback does not make the default certificate valid for arbitrary domains.** A client visiting `unknown.example.test` performs hostname verification and will normally reject the TLS connection because the certificate SAN lacks that name.

### 5.1. The `_default_` Default

If the Connector omits `defaultSSLHostConfigName`, Tomcat uses `_default_`. A corresponding config must exist:

~~~xml
<SSLHostConfig hostName="_default_">
    <Certificate
        certificateFile="conf/tls/default.crt"
        certificateKeyFile="conf/tls/default.key"
        type="RSA" />
</SSLHostConfig>
~~~

This is a fallback config; `_default_` is **not** a public hostname and not an intended SAN. Any certificate placed there still needs real domain SANs so clients visiting a covered name can verify it.

### 5.2. Default TLS Host vs. HTTP defaultHost

A common pitfall is confusing these two attributes:

~~~xml
<Connector defaultSSLHostConfigName="www.example.test" ... />
<Engine defaultHost="www.example.test" ... />
~~~

They operate at two different layers. `defaultSSLHostConfigName` chooses the TLS config when SNI does not match; `defaultHost` on `Engine` chooses the HTTP `Host` when HTTP hostname routing does not match. They can share the same name for operational clarity, yet they are **not mechanically linked**.

Never treat the server selecting a default certificate as proof that the request routed to the same-named application. Verify both TLS outcomes and HTTP responses.

### 5.3. Legacy Clients Without SNI Support

A client omitting SNI can still complete TLS if the fallback certificate is valid for the domain the client accessed. If the certificate does not cover that name, compliant clients will reject the connection.

When legacy non-SNI clients must be supported, design options include:

- Using one multi-SAN certificate covering all supported hostnames.
- Using a wildcard certificate if domain scope and PKI policy allow.
- Dedicating a separate IP/port for the hostname needing non-SNI compatibility.
- Offloading TLS termination to a load balancer configured for that compatibility requirement.

Never disable certificate verification on clients to "support" missing SNI. That strips away a core protection of TLS.

## 6. Wildcard Hostnames in SNI and Wildcard Certificates

Tomcat allows configuring `SSLHostConfig` with a wildcard name:

~~~xml
<SSLHostConfig hostName="*.example.test">
    <Certificate
        certificateFile="conf/tls/wildcard.crt"
        certificateKeyFile="conf/tls/wildcard.key"
        type="RSA" />
</SSLHostConfig>
~~~

A wildcard `SSLHostConfig` is a **TLS configuration selection rule**. A wildcard in a certificate SAN is a **client domain verification rule**. Both must align, though neither replaces the other.

Normally, a certificate with `dNSName` `*.example.test` covers single-label subdomains like `api.example.test` or `www.example.test`, without covering `example.test` or two-level names like `v2.api.example.test`. Exact validation rules follow the client, PKI profile, and service-identity standards.

### 6.1. Combining Exact Hostnames and Wildcards

Suppose a Connector has:

~~~text
SSLHostConfig hostName="api.example.test"
SSLHostConfig hostName="*.example.test"
SSLHostConfig hostName="_default_"
~~~

The intent is for exact hostname `api.example.test` to use its dedicated certificate, matching subdomains to use the wildcard configuration, and unmatched names to fall back to default. Verify actual selection behavior on your exact Tomcat version when overlapping wildcards or multi-level names exist; never assume a wildcard matches arbitrary depths.

A wildcard TLS config does not make Tomcat `Engine` auto-create matching HTTP `Host` entries. Without a matching `Host`/`Context`, HTTP requests still go to `Engine` `defaultHost` or follow HTTP config.

### 6.2. Wildcards and Private Key Security

Wildcard certificates are convenient across many subdomains, but one leaked private key compromises every hostname covered. Balance convenience against blast radius, issuance workflows, and revocation impact. For sensitive admin portals or APIs, dedicated per-hostname certificates isolate key access better.

## 7. One Hostname with Both RSA and EC Certificates

Two distinct setups are commonly conflated as "multiple certificates":

1. **Multiple hostnames, one certificate each:** multiple `SSLHostConfig` elements inside one Connector.
2. **One hostname, multiple key algorithms:** multiple `Certificate` elements inside **one** `SSLHostConfig`.

In the second setup, the server can offer either RSA or EC depending on TLS/client capabilities and the TLS implementation. Tomcat requires an explicit `type` attribute whenever an `SSLHostConfig` holds multiple `Certificate` elements; **each type must be unique**.

Example:

~~~xml
<SSLHostConfig hostName="api.example.test">
    <Certificate
        certificateFile="conf/tls/api-rsa.crt"
        certificateKeyFile="conf/tls/api-rsa.key"
        type="RSA" />
    <Certificate
        certificateFile="conf/tls/api-ec.crt"
        certificateKeyFile="conf/tls/api-ec.key"
        type="EC" />
</SSLHostConfig>
~~~

This applies when both certificate/key pairs are genuinely issued and configured. Client and server must share compatible TLS versions, signature algorithms, and ciphers to connect.

Operational notes:

- Do not place two `Certificate` elements with `type="RSA"` inside one `SSLHostConfig` to represent two domains: **split into two `SSLHostConfig` elements by hostname**.
- A single `Certificate` can omit `type`; multiple `Certificate` elements must each specify a distinct `type`.
- When using `certificateChainFile` in an `SSLHostConfig` with multiple certificate types, Tomcat docs require those certificates to share the same certificate chain; verify CA/chain compatibility.
- RSA and EC here specify the certificate key/signature type, **not** whether the client negotiated a specific cipher suite or ALPN.
- Test certificate selection from real clients; do not assume the server always picks EC.

To serve two certificates for two different hostnames, never put both inside one `SSLHostConfig` with different `type` values expecting SNI selection. SNI selection happens at the `SSLHostConfig` level; algorithm selection happens at the `Certificate` level inside an `SSLHostConfig`.

## 8. Configuring Multiple SSLHostConfig Elements with PKCS12 Keystores

Not every system stores certificates and keys as PEM files. With JSSE-style configuration, Tomcat supports JKS or PKCS12 keystores along with certificate aliases to pick specific key entries.

Example Connector with two `SSLHostConfig` elements, each using a PKCS12 file:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true"
    defaultSSLHostConfigName="www.example.test">

    <SSLHostConfig hostName="www.example.test">
        <Certificate
            certificateKeystoreFile="conf/tls/www.p12"
            certificateKeystoreType="PKCS12"
            certificateKeyAlias="www-server"
            certificateKeystorePasswordFile="conf/secrets/www.p12.pass"
            type="RSA" />
    </SSLHostConfig>

    <SSLHostConfig hostName="api.example.test">
        <Certificate
            certificateKeystoreFile="conf/tls/api.p12"
            certificateKeystoreType="PKCS12"
            certificateKeyAlias="api-server"
            certificateKeystorePasswordFile="conf/secrets/api.p12.pass"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Paths, aliases, and keystore files here are illustrative. Both password files must exist, be properly formatted, and be readable only by the intended account. Never place real secrets in `server.xml`, console output, or version control.

### 8.1. Why Is `certificateKeyAlias` Important?

A keystore can contain multiple private key entries. Without an explicit alias, entry selection can depend on order or provider behavior and pick the wrong certificate. Use `certificateKeyAlias` to pin the desired key/certificate, then verify from a client.

Inspect keystore metadata without printing private keys:

~~~bash
keytool -list -v \
  -keystore conf/tls/api.p12 \
  -storetype PKCS12
~~~

When prompted for the password, enter it using secure secret management; avoid passing passwords in shell history or command arguments. Certificate details, subject/SAN, and alias must match the deployed configuration.

### 8.2. Do Not Arbitrarily Mix TLS Styles

Tomcat NIO/NIO2 can use JSSE or OpenSSL implementations depending on configuration and runtime. Both implementations support their documented attribute groups, yet within one Connector you must keep attribute usage consistent within each TLS configuration group; never combine a JSSE keystore with an OpenSSL PEM private key for the same certificate.

Attribute support varies by Tomcat/JDK/OpenSSL version. Before going to production, check startup logs for the selected TLS implementation and verify the certificate/chain via handshake.

## 9. SNI, ALPN, HTTP/1.1, and HTTP/2: Three Independent Layers

SNI and ALPN can both appear in TLS `ClientHello`, yet serve different purposes:

| Mechanism | Question Resolved |
|---|---|
| SNI | Which server hostname does the client want so the server can select the TLS virtual host and certificate? |
| ALPN | Which application protocol do client and server agree to speak over the TLS connection (e.g., `h2` or `http/1.1`)? |
| HTTP `Host` / `:authority` | Which `Host`/`Context` should handle the received HTTP request? |

A Connector can pick the `api.example.test` certificate via SNI, negotiate `h2` via ALPN, and then serve an HTTP/2 request with `:authority=api.example.test`. That same certificate can equally serve HTTP/1.1.

### 9.1. Enabling HTTP/2 on an HTTPS Connector

On compatible Tomcat versions, add `UpgradeProtocol` inside the TLS Connector:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true"
    scheme="https"
    secure="true"
    defaultSSLHostConfigName="api.example.test">

    <SSLHostConfig hostName="api.example.test">
        <Certificate
            certificateFile="conf/tls/api.crt"
            certificateKeyFile="conf/tls/api.key"
            type="RSA" />
    </SSLHostConfig>

    <UpgradeProtocol
        className="org.apache.coyote.http2.Http2Protocol" />
</Connector>
~~~

This does not select certificates based on HTTP version. Certificates are still selected by TLS/SNI and signature/cipher capabilities. ALPN negotiates `h2` vs. HTTP/1.1 on that connection.

### 9.2. Testing SNI Independently of ALPN

~~~bash
openssl s_client \
  -connect api.example.test:8443 \
  -servername api.example.test \
  -alpn h2,http/1.1
~~~

The output indicates the chosen ALPN protocol (e.g., `h2`) along with the certificate chain. If the server lacks HTTP/2 support or TLS settings disallow it, the connection can still pick `http/1.1`. Never infer from ALPN output that SNI picked the right certificate: check the certificate and hostname separately.

### 9.3. HTTP/2 Connection Reuse and Multiple Authorities

HTTP/2 clients may coalesce/reuse one TLS connection across requests that satisfy protocol, certificate, DNS, and client-policy criteria. Therefore, never base authorization on the assumption that "one connection serves only one hostname." Routing and authorization must run per HTTP request.

For requests whose `:authority` does not match the connection, an implementation may reject with HTTP `421 Misdirected Request` in applicable situations. Do not assume every Tomcat or reverse proxy version automatically enforces your desired anti-domain-fronting policy: verify actual behavior on your exact topology.

## 10. Verifying the Actual Certificate Sent with OpenSSL

Run the following checks in staging before promoting configurations to production. Substitute your test hostname, IP, and port.

### 10.1. SNI for Each Domain

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername www.example.test \
  -showcerts

openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.example.test \
  -showcerts

openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername admin.example.test \
  -showcerts
~~~

`-connect` targets the backend address directly while `-servername` sets SNI. This lets you verify certificate selection before switching public DNS to a new host.

Observe:

- Leaf certificate subject/SAN matches the tested hostname.
- Chain includes valid intermediates with nothing missing.
- Certificate is unexpired and trusted by clients.
- TLS handshake succeeds with expected version/cipher.
- Requests actually reach the configured Connector.

To inspect just the leaf certificate briefly:

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.example.test </dev/null 2>/dev/null \
  | openssl x509 -noout \
      -subject -issuer -dates -ext subjectAltName
~~~

This pipeline suits Unix shells and does not perform full trust/hostname verification on its own. For thorough verification, supply verification flags along with a known trust store/CA.

### 10.2. Testing Domain and CA Verification

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error
~~~

If using an internal CA not trusted by OpenSSL by default, pass the CA file:

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error \
  -CAfile /secure/trust/inventory-root-ca.pem
~~~

Avoid merely reading `Verify return code: 0` from a command with altered verification flags without understanding the chain and store used. For public certs, OpenSSL uses the OS/configured CA store, which can differ from browsers or Java trust stores.

### 10.3. Testing Without SNI

On OpenSSL builds supporting `-noservername`:

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -noservername \
  -showcerts
~~~

Compare this certificate against the `SSLHostConfig` named by `defaultSSLHostConfigName`. In our example, the default must be the `www.example.test` certificate.

### 10.4. Testing a Nonexistent SNI Hostname

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername unexpected.example.test \
  -showcerts
~~~

Expect the fallback configuration to be selected when no `SSLHostConfig` matches. If you also verify hostname `unexpected.example.test`, verification should fail whenever the default certificate lacks that name. That is expected secure behavior, not a reason to disable hostname verification.

### 10.5. Testing RSA and EC Certificates for the Same Hostname

When both RSA and EC are configured, clients advertise signature algorithms and TLS capabilities. You can test across environment-permitted TLS versions:

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.example.test \
  -tls1_2

openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.example.test \
  -tls1_3
~~~

After each run, check the leaf certificate and public key algorithm (e.g., via `openssl x509 -text`). Do not assume `-tls1_3` forces EC or `-tls1_2` forces RSA; selection depends on client capabilities, certificates, and TLS implementation.

## 11. Verifying HTTPS Requests with curl

SNI lives at the TLS layer. Consequently, overriding only the HTTP `Host` header on an HTTPS request to an IP does not verify that the server picked the right certificate by SNI.

An **insufficient** example for verifying SNI:

~~~bash
curl -H "Host: api.example.test" \
  https://127.0.0.1:8443/
~~~

Because the URL uses an IP, the client may not send `api.example.test` as SNI; setting `Host` only affects the HTTP layer after TLS. Certificate verification against `api.example.test` may also be skipped or mismatched.

### 11.1. Using `--resolve` to Preserve the URL Hostname

A proper approach:

~~~bash
curl --resolve api.example.test:8443:127.0.0.1 \
  -i https://api.example.test:8443/health
~~~

`--resolve` maps the domain to the test IP while keeping `api.example.test` in the URL, so the client uses that hostname consistently for SNI, certificate verification, and HTTP `Host`.

If the certificate is signed by an internal CA, use:

~~~bash
curl --resolve api.example.test:8443:127.0.0.1 \
  --cacert /secure/trust/inventory-root-ca.pem \
  -i https://api.example.test:8443/health
~~~

In production, never use `-k`/`--insecure` to "fix" certificate mismatches. It disables TLS safety checks and hides SNI, chain, or SAN faults.

### 11.2. Verifying the Right Web Application

A successful TLS handshake proves both sides established a TLS channel; it **does not** prove the Context deployed cleanly. After verifying certificates, call health or business endpoints per `Host`:

~~~text
https://www.example.test:8443/
https://api.example.test:8443/api/health
https://admin.example.test:8443/
~~~

If HTTP `Host` differs from SNI or the application is absent at that path, you may get 404/403/421 or a response from `defaultHost` depending on config. Separate TLS errors from HTTP mapping errors to diagnose accurately.

### 11.3. Connecting Through a Proxy

With a load balancer, test:

- Direct connection to Tomcat backend over the management network.
- Connection to the frontend proxy/LB using public domains.
- Proxy-to-backend connection when upstream uses HTTPS.

If Tomcat directly serves the right cert while going through the proxy returns the wrong cert, inspect SNI/certs on the proxy or its upstream settings before touching Tomcat `server.xml`.

## 12. Reverse Proxies: SNI May Be Handled at Another Layer

There are at least three common topologies:

### 12.1. TLS Termination at Tomcat

~~~text
Client -- HTTPS/TLS (SNI) --> Tomcat :8443 --> Servlet
~~~

Tomcat is the TLS endpoint clients authenticate. Tomcat's `SSLHostConfig` determines which certificate goes to clients. This is the primary focus of this lesson.

### 12.2. TLS Termination at Proxy, HTTP to Tomcat

~~~text
Client -- HTTPS/TLS (SNI) --> Proxy -- HTTP --> Tomcat :8080
~~~

Here, the **proxy** selects the certificate from client SNI. Tomcat never sees the frontend `ClientHello`, so Tomcat's `SSLHostConfig` elements **do not govern public certificates**. If the backend runs plain HTTP, Tomcat needs no HTTPS Connector for that hop.

Do not infer public SNI behavior just by reading Tomcat's `server.xml` when TLS terminates upstream. Check configs and certificates on the proxy/LB.

### 12.3. TLS Termination at Proxy, Re-encrypted TLS to Tomcat

~~~text
Client -- HTTPS/TLS A --> Proxy -- HTTPS/TLS B --> Tomcat :8443
~~~

There are **two separate TLS handshakes**. Client-to-proxy SNI is one value; proxy-to-Tomcat SNI may be another value or omitted depending on upstream config. Tomcat can select `SSLHostConfig` only from handshake TLS B.

To operate properly:

- The proxy must send the expected upstream hostname as SNI when distinct backend certificates are needed.
- The proxy must verify the backend certificate against the right service name rather than blindly trusting any cert.
- Forwarded HTTP `Host` must match the target `Host`/`Context`.
- Backend Connectors must be restricted to trusted networks; add TLS/mTLS if required by the threat model.

### 12.4. TCP/TLS Passthrough

~~~text
Client -- HTTPS/TLS --> TCP load balancer (passthrough) --> Tomcat
~~~

If the load balancer only forwards raw TCP bytes, Tomcat receives the original `ClientHello` and handles client SNI. Some load balancers inspect SNI to pick backends without terminating TLS; distinguish this from true termination.

### 12.5. Table Identifying Where Certificates Are Selected

| Model | Who Picks the Public Certificate? | Does Tomcat Process Public SNI? |
|---|---|---|
| Client TLS directly to Tomcat | Tomcat | Yes |
| TLS termination at proxy, HTTP backend | Proxy | No |
| Proxy terminates and re-encrypts | Proxy for frontend; Tomcat for backend | Tomcat processes SNI on backend only |
| TCP passthrough | Tomcat | Yes |

Identifying the right topology prevents a very common incident: updating a certificate in Tomcat while browsers still see the old certificate because another proxy serves the public cert.

## 13. Security Limits and Risks to Manage

### 13.1. SNI Is Not an Authorization Mechanism

SNI is a domain hint sent by the client when initiating a TLS connection. It does not authenticate users, grant access to a `Host`, or serve as trusted data for deciding what a user can read.

Security controls require separate policies:

- URL/method-level authorization via Servlet security constraints, framework filters, or middleware.
- Object/tenant-level authorization in the business layer.
- User authentication via sessions, client certificates, identity providers, or API tokens.
- Restricting served `Host`/authority values and handling mismatches at the reverse proxy/container per threat model.

If `SNI=www.example.test` while HTTP `Host=admin.example.test`, **never** assume the request is authorized for admin pages simply because the TLS handshake succeeded. Anti-domain-fronting, Host-mismatch checks, and hostname isolation must be explicitly designed and tested on your real Tomcat/proxy versions.

### 13.2. Certificate Chain, SAN, and Extended Key Usage

Certificates need multi-attribute validation beyond just `Subject`:

- SAN includes the client-requested DNS name or a matching wildcard.
- Certificate is within its validity window.
- Chain traces to a CA trusted by the client.
- Signature algorithm, key length, and Extended Key Usage fit TLS server authentication.
- Intermediates are supplied as required by the PKI.
- Private key matches the public key in the certificate.

Missing intermediates may let one browser work while a Java client fails due to differing trust stores or chain building. Never treat a single browser succeeding as sufficient. Test with Java clients and real automation.

### 13.3. Private Key Access Permissions

The private key paired with a certificate carries server impersonation power in TLS. Ensure:

- Only the Tomcat user/service account or TLS endpoint process can read keys.
- Keys, keystore passwords, and secret files are never committed to version control.
- Private keys, passwords, keystore contents, or sensitive TLS data are never logged.
- Environment-appropriate secret managers, ACLs, filesystem permissions, or HSMs are used.
- File permissions are verified after every renewal; automation may create new keys with altered ownership/groups.
- Keys for sensitive hostnames are separated when blast radius must be minimized.

When `server.xml` references a relative path like `conf/tls/api.key`, it resolves against `CATALINA_BASE`. Across Tomcat upgrades or container images, verify files mount at the expected paths with proper read permissions and safe secret lifecycles.

### 13.4. TLS Versions and Cipher Policy

Restrict TLS versions according to current security standards and client support. Examples in this lesson use `TLSv1.2,TLSv1.3`. While that is a common baseline, final protocols/ciphers must match your JDK version, OpenSSL provider, organizational policy, and client ecosystem.

Do not enable SSLv3/TLSv1.0/TLSv1.1 merely to clear handshake failures with an old client without a risk assessment. If a client relies on deprecated protocols, plan a migration or a time-boxed isolated legacy endpoint.

When multiple `SSLHostConfig` elements on one Connector carry different TLS settings, test every hostname. A secure default does not guarantee every hostname enforces the same protocols/ciphers.

### 13.5. Client Certificate Authentication (mTLS) Differs from SNI

Mutual TLS (mTLS) requires clients to present certificates and the server to verify the client chain. SNI selects the server-side TLS virtual host. Both features can work together, yet remain distinct:

| Feature | Who Sends Certificate? | Purpose |
|---|---|---|
| HTTPS server certificate | Server | Client verifies TLS endpoint identity |
| SNI | Client sends hostname in `ClientHello` | Server selects TLS configuration/certificate |
| mTLS client certificate | Client | Server verifies client identity via PKI |

Tomcat `SSLHostConfig` provides `certificateVerification` and truststore/CA attributes for client certificate checks. Do not enable mTLS casually in an SNI tutorial setup, as browser/API clients lacking certificates will be rejected at the handshake.

### 13.6. ClientHello Size Limits and `sniParseLimit`

Tomcat NIO/NIO2 must buffer and parse `ClientHello` to extract SNI. The Connector's `sniParseLimit` attribute caps the first message size Tomcat examines; Tomcat 10.1 documentation lists a default of 65,536 bytes. If the message exceeds that limit, Tomcat may handle the connection **as if no SNI were sent**, falling back to the default `SSLHostConfig`.

Do not arbitrarily inflate the limit to "fix" certificate selection without checking `ClientHello` size, client extensions, TLS implementation, and memory consumption risks. For unusual handshakes, monitor logs and capture controlled reproducible diagnostics.

## 14. Renewing and Reloading Multiple Certificates

Managing multiple certificates means tracking multiple expiration dates, private keys, intermediate chains, and renewal pipelines. One expired certificate in an `SSLHostConfig` may impact just one hostname—yet if that host is the fallback, connections lacking SNI or with unmatched SNI will also hit the expired cert.

### 14.1. Separate Certificate Renewal from Config Updates

Distinguish two change types:

1. **Replacing cert/key/chain files at already-configured paths:** can use Tomcat's supported TLS configuration reload mechanisms.
2. **Adding, removing, or editing `SSLHostConfig`, hostnames, or paths in `server.xml`:** requires applying the updated Connector/Tomcat configuration; never assume a certificate reload operation re-reads `server.xml`.

Per Tomcat 10.1 docs, the Manager text interface provides an SSL reload endpoint when installed and properly secured, conceptually:

~~~text
/manager/text/sslReload?tlsHostName=api.example.test
~~~

This tells Tomcat to reload certificate/key files for the named TLS host (or all hosts if omitted per API), **without re-reading `server.xml`**. Never expose Manager endpoints to the Internet or use privileged Manager accounts from uncontrolled systems.

### 14.2. TLSCertificateReloadListener

Current Tomcat 10.1 offers `TLSCertificateReloadListener` to reload certificates renewed by an external process:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    <Listener
        className="org.apache.catalina.security.TLSCertificateReloadListener"
        checkPeriod="86400"
        daysBefore="14" />

    <!-- Services/Connectors configured separately -->
</Server>
~~~

This snippet **illustrates Listener placement** inside `Server`, not a complete `server.xml` nor advice to expose shutdown ports publicly. `checkPeriod` is in seconds (default `86400`), and `daysBefore` is the number of days before expiry to trigger checking/reloading (default `14`).

The Listener **does not issue or renew certificates itself**. It assumes another tool replaced the certificate/key files and performs a TLS configuration reload where supported. The Listener **does not re-read `server.xml`**. When Host or Connector structures change, follow a planned restart/rollout.

### 14.3. Safe Renewal Workflow

1. Track certificate expiration across all hostnames, including the fallback.
2. Obtain new certificates and chains from an approved PKI system.
3. Verify SAN, EKU, chain, validity dates, and matching private key.
4. Stage new files in a secure area; verify formats and permissions.
5. Swap files cleanly to avoid a "new certificate with old private key" mismatch.
6. Use an appropriate TLS reload mechanism or rolling restart.
7. **Open a fresh TLS connection** to each hostname to verify the live served certificate; existing connections may retain prior TLS state.
8. Monitor handshake errors, error rates, latency, and client compatibility.
9. Retain a rollback path to the prior valid cert/key if security policy permits.

If the old key was compromised or the certificate revoked, **never roll back** to it; reissue safely and handle as a PKI incident.

## 15. Troubleshooting: SNI Sends the Wrong Certificate

| Symptom | Possible Cause | Check |
|---|---|---|
| Every hostname receives the default certificate | Client omits SNI, `SSLHostConfig` `hostName` mismatch, or proxy drops upstream SNI | Run `openssl s_client -servername`, check topology and config names |
| Tomcat fails to start HTTPS Connector | No `SSLHostConfig` matches `defaultSSLHostConfigName`, duplicate hostnames, unreadable cert/key, or bad XML | Check Catalina startup logs and `server.xml` |
| Handshake succeeds yet browser shows hostname mismatch | Certificate SAN does not cover accessed name | Check leaf SAN vs. SNI/URL |
| Unknown SNI receives the `www` certificate | Fallback triggered per `defaultSSLHostConfigName` | Check default setting and policy for unknown hostnames |
| Only `api.example.test` gets the wrong certificate | API `SSLHostConfig` wrong `hostName`/path/alias or stale cert | Check config path, keystore alias, and `s_client` |
| New cert copied yet clients still see old one | TLS config not reloaded, proxy terminates TLS, or connection reused | Check frontend/backend, reload, open new connection |
| Handshake fails for certain clients | Differing TLS protocols, signature/cipher support, or chains | Test TLS 1.2/1.3, client capabilities, RSA/EC certs |
| PKCS12 with multiple entries picks wrong cert | Missing or wrong `certificateKeyAlias` | Run `keytool -list` and check `SSLHostConfig` `Certificate` |
| Cert/key mismatch | Certificate and private key are not a pair | Compare corresponding public keys |
| Java client reports `PKIX path building failed` | CA untrusted or missing intermediate | Check chain/Java trust store and CA file |
| HTTPS works yet hits wrong application | HTTP `Host`/`Context` mismatch, `Engine` `defaultHost`, or proxy rewrite | Run `curl --resolve` and check Host/Context mappings |
| Broken over proxy, works directly to backend | Public cert lives on proxy or wrong upstream SNI | Check TLS termination, proxy SNI, and trust |
| HTTP/2 fails while HTTP/1.1 works | ALPN/HTTP2 config or TLS/cipher incompatibility | Test SNI, ALPN, `h2`, and client independently |
| Long `ClientHello` gets default certificate | `sniParseLimit` exceeded or unparseable `ClientHello` | TLS debug, `ClientHello` size, `sniParseLimit` |
| Renewed certificate unreadable | Permissions, symlink/secret mount, PEM format, or wrong password | Check ownership, file integrity, and reload logs |

### 15.1. Pinpointing Which Layer Failed

An effective diagnostic sequence:

1. Identify the IP, port, and component **actually terminating TLS** for the failing URL.
2. Run `openssl s_client` with `-servername` to inspect the presented leaf certificate.
3. Verify SAN/CA/chain and client validation.
4. Once the certificate is right, run `curl --resolve` against the HTTP endpoint by hostname.
5. Check `Engine`/`Host`/`Context`/`Servlet` mappings if HTTP returns 404 or the wrong app.
6. If a proxy terminates TLS first, inspect certificates and SNI at the proxy before editing Tomcat.
7. If failures occur only on one TLS version/client, inspect ALPN, signature algorithms, cipher policies, and mTLS rules.
8. Confirm configs were restarted/reloaded and test with a fresh TLS connection.

Never conclude "SNI is broken" from an HTTP 404, or "the app is broken" when the TLS handshake failed before HTTP started.

### 15.2. Collecting Logs from the Right Place

Useful diagnostics to gather:

- Tomcat/JDK version and actual JSSE/OpenSSL TLS implementation.
- Connector name, port, `defaultSSLHostConfigName`.
- List of `SSLHostConfig` hostnames and certificate expiries/aliases (without exposing private keys).
- Timestamps of certificate reloads and config rollouts.
- Handshake failures, certificate warnings, and protocol/cipher incompatibilities.
- Requested SNI hostname, if observability tools capture it safely.
- HTTP `Host`, `Context`, and request ID once past TLS.

Do not leave verbose JSSE SSL debugging enabled continuously in production: logs grow massive and leak sensitive connection details. For hard-to-reproduce issues, enable diagnostics temporarily on the target instance only, then disable and purge logs per policy.

## 16. Full Configuration Testing and Rollout Plan

### 16.1. Minimum Test Matrix

| Case | SNI | Expected Result |
|---|---|---|
| Main website | `www.example.test` | `www` certificate with right SAN, valid chain |
| API | `api.example.test` | API certificate, HTTP `Host` routes to API Context |
| Admin | `admin.example.test` | Admin certificate, routes to Admin Context with auth |
| No SNI | None | Default certificate served |
| Nonexistent SNI | `unknown.example.test` | Fallback certificate; hostname verify fails if uncovered |
| Uppercase hostname | `API.EXAMPLE.TEST` | Hostname normalized; certificate verified |
| Wildcard subdomain | `v2.example.test` | Wildcard `SSLHostConfig` if configured, matching SAN |
| Multi-level name | `x.y.example.test` | Do not assume single-level wildcard covers it |
| TLS 1.2 | `api.example.test` | Handshake succeeds for supported clients |
| TLS 1.3 | `api.example.test` | Handshake succeeds when both sides support it |
| ALPN `h2` | `api.example.test` | HTTP/2 when configured and negotiated |
| Certificate renewed | `api.example.test` | New connections see updated certificate after reload |

### 16.2. Step-by-Step Rollout

1. Save baseline `server.xml`, keystore/PEM paths, and certificate fingerprints for every hostname.
2. Validate new certificates and keys/chains in staging.
3. Create each hostname's `SSLHostConfig` and set `defaultSSLHostConfigName` intentionally.
4. Dry-run with exact Tomcat/JDK/provider and backend routing.
5. Run the test matrix using OpenSSL, `curl --resolve`, real browsers, and Java clients.
6. Deploy to one canary node or an instance outside production traffic.
7. Watch handshake errors, 4xx/5xx, certificate warnings, and latency.
8. Shift traffic gradually once DNS/LB/proxy are ready.
9. Maintain expiry monitoring and renewal schedules for every hostname.
10. Prepare rollback configs and artifacts; roll back only to still-safe keys/certificates.

Changes to `server.xml` such as adding an `SSLHostConfig` must not be assumed hot-reloadable just because Tomcat can reload certificate files. Plan controlled rolling restarts when Connector structure changes. In multi-node clusters, ensure every node has matching certificates/chains and hostname configs before scaling traffic.

## 17. Production Checklist

- [ ] Verified IP/port and actual component terminating TLS.
- [ ] Audited all public hostnames and DNS/LB/backend topology.
- [ ] TLS Connector contains at least one valid `SSLHostConfig`.
- [ ] `SSLHostConfig` `hostName` values within the Connector are unique.
- [ ] `defaultSSLHostConfigName` matches a configuration with a valid certificate.
- [ ] Behavior documented when clients send no SNI or an unmatched SNI.
- [ ] Every hostname has a matching SAN certificate and CA chain.
- [ ] Leaf certificate matches its private key and is unexpired.
- [ ] Private keys are protected by filesystem ACLs/secret management.
- [ ] PEM/keystore/TLS styles are not mixed in violation of Tomcat rules.
- [ ] If an `SSLHostConfig` holds multiple `Certificate` elements, each `type` is unique.
- [ ] RSA/EC tested when dual algorithms are required.
- [ ] Wildcard `SSLHostConfig` and wildcard SAN verified separately.
- [ ] HTTP `Host`/`Context` configs align with TLS hostnames by design.
- [ ] SNI or HTTP `Host` header is never used as authorization proof.
- [ ] Tested `openssl s_client` with both `-servername` and `-noservername`.
- [ ] Tested `curl --resolve` without disabling certificate verification.
- [ ] Tested frontend HTTPS, backend, and every proxy/re-encryption hop.
- [ ] TLS versions/ALPN/HTTP2 verified against real clients.
- [ ] Certificate expiries and cert replacement/reload mechanisms verified.
- [ ] Reloading certificate files distinguished from `server.xml` changes.
- [ ] Test matrix, canary, logs/metrics, and safe rollback plan are in place.

## 18. Official References

- [Apache Tomcat 10.1 - HTTP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): SNI, `defaultSSLHostConfigName`, `SSLHostConfig`/`Certificate`, `sniParseLimit`, and JSSE/OpenSSL attributes.
- [Apache Tomcat 10.1 - SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html): certificate/keystore setup, TLS Connector, certificate renewal.
- [Apache Tomcat 10.1 - Lifecycle Listeners](https://tomcat.apache.org/tomcat-10.1-doc/config/listeners.html): `TLSCertificateReloadListener`, `checkPeriod`, and `daysBefore`.
- [Apache Tomcat 10.1 - Manager Application](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): SSL reload endpoint for configured TLS hosts.
- [Apache Tomcat 10.1 - Virtual Hosting How-To](https://tomcat.apache.org/tomcat-10.1-doc/virtual-hosting-howto.html): `Host`/`Context` and HTTP routing hostnames.
- [RFC 6066 - TLS Extensions](https://www.rfc-editor.org/rfc/rfc6066): Server Name Indication in `ClientHello`.
- [RFC 8446 - TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS 1.3 handshake structure and security.
- [RFC 7301 - Application-Layer Protocol Negotiation](https://www.rfc-editor.org/rfc/rfc7301): ALPN in TLS.
- [RFC 9525 - Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): matching service DNS identity against certificates.
- [OpenSSL - s_client Manual](https://docs.openssl.org/3.0/man1/openssl-s_client/): testing SNI, certificate validation, and ALPN.

Reference configurations use Apache Tomcat 10.1 and the NIO Connector as a baseline; defaults, TLS attributes, providers, and reload features vary across versions. Before deploying, consult documentation for your exact Tomcat/JDK/OpenSSL branch and inspect the effective configuration file.

**Conclusion:** SNI enables a single Tomcat HTTPS Connector to serve multiple per-hostname certificates by picking an `SSLHostConfig` right during the TLS handshake. Selecting a TLS config via SNI, validating the certificate's SAN, and selecting a web application via HTTP `Host` are **three separate steps**. A solid production configuration requires a clear default, secure certificates/keys/chains, verification using tools that send real SNI, accurate awareness of where TLS terminates, and observable renewal/rollback workflows.
