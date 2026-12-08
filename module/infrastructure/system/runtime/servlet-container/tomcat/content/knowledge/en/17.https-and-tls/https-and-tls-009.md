# ALPN and HTTP/2 Negotiation

A Java web application running on Apache Tomcat can serve the same API over **HTTP/1.1** or **HTTP/2**. Both versions pass requests to Servlets, Filters, and business components, yet they differ markedly in how they use connections, frame data, and manage concurrent requests. Particularly with HTTPS, client and server must agree on **which application protocol to speak** before exchanging HTTP traffic.

That job belongs to **ALPN (Application-Layer Protocol Negotiation)**, a TLS extension enabling both sides to negotiate protocol names such as `h2` or `http/1.1` during the TLS handshake. In Tomcat, ALPN works with a TLS Connector and `Http2Protocol` so one HTTPS port can serve both HTTP/2 and HTTP/1.1 without building two apps or opening two separate ports.

This topic belongs to the **HTTPS and TLS** chapter of module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, focusing on Java servlet container architecture and operations: connectors, connection management, TLS, logging, monitoring, performance, and production troubleshooting. This lesson explains ALPN at the protocol level, Tomcat configuration, HTTP/2 over TLS vs. `h2c`, testing with real tools, reverse proxy effects, and operational limits.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **TLS handshake**, **ALPN**, and **HTTP protocol processing** within the same connection.
2. Explain why `h2` differs from `http/1.1` and `h2c`; know when HTTP Upgrade occurs and when it does not.
3. Describe `ClientHello`, `ServerHello`/`EncryptedExtensions`, and when the client learns the selected protocol.
4. Configure HTTP/2 on a Tomcat HTTPS Connector using `UpgradeProtocol` and a compatible TLS backend.
5. Distinguish **SNI** (selecting TLS virtual host/certificate) from **ALPN** (selecting application protocol).
6. Inspect the actual negotiated protocol using OpenSSL, `curl`, HTTP/2 clients, and logs.
7. Diagnose issues such as receiving only HTTP/1.1, ALPN not advertised, missing codecs/providers, incompatible ciphers/TLS, and wrong TLS termination layers.
8. Establish safe policies and understand stream multiplexing, concurrency limits, and how they differ from Servlet thread pools.

## 2. What Problem Does ALPN Solve?

A single TLS port, such as `443` or `8443`, can carry multiple application protocols. Before ALPN, clients and servers lacked a clean, standard TLS mechanism to mutually pick HTTP/2 right during the handshake. Older probing or negotiation techniques have been replaced by ALPN in modern HTTPS deployments.

ALPN was originally defined in RFC 7301 and uses registered protocol identifiers. Common identifiers:

| ALPN Identifier | Meaning |
|---|---|
| `h2` | HTTP/2 over TLS |
| `http/1.1` | HTTP/1.1 over TLS |
| `h3` | HTTP/3 over QUIC; not a traditional TCP/TLS HTTP/2 option |

Do not confuse `h2` with `h2c`. `h2c` denotes HTTP/2 over cleartext TCP; it is not a normal ALPN choice in HTTPS. HTTP/3 runs over QUIC with its own transport model, so **enabling HTTP/2 ALPN does not enable HTTP/3**.

### 2.1. Why Not Use HTTP Upgrade Inside HTTPS?

HTTP/1.1 has an `Upgrade` mechanism to switch protocols at the HTTP layer. However, **HTTP/2 over TLS** is negotiated via ALPN **before** transmitting the first HTTP request. The client does not send:

~~~http
Upgrade: h2c
Connection: Upgrade, HTTP2-Settings
HTTP2-Settings: ...
~~~

Those headers belong to cleartext HTTP/1.1 upgrading to `h2c`, not the standard way to run HTTPS over `h2`. Once ALPN selects `h2`, client and Tomcat exchange HTTP/2 frames directly over the TLS channel without sending an HTTP/1.1 request and switching mid-stream.

### 2.2. One Connector, Multiple HTTP Protocols

Tomcat typically starts with an HTTP/1.1 Connector such as `org.apache.coyote.http11.Http11NioProtocol`. Adding:

~~~xml
<UpgradeProtocol className="org.apache.coyote.http2.Http2Protocol" />
~~~

enables the Connector to handle HTTP/2. On HTTPS connections, ALPN inside the TLS backend decides whether the connection proceeds with HTTP/2 or HTTP/1.1. On non-TLS connections, the same protocol handler supports corresponding `h2c` modes when configured and supported by clients.

**Key point:** `UpgradeProtocol` is the name of Tomcat's extension point; **it does not mean** HTTPS HTTP/2 performs an HTTP/1.1 Upgrade on the wire. The same implementation supports both `h2` via ALPN and `h2c` in their respective contexts.

## 3. Where ALPN Sits in Tomcat's Architecture

~~~mermaid
flowchart TD
    C[Client: browser or HTTP library]
    C --> TCP[TCP connection]
    TCP --> TLS[TLS engine - JSSE or OpenSSL]
    TLS --> ALPN{Negotiated ALPN}
    ALPN -->|h2| H2[Coyote HTTP/2 connection and streams]
    ALPN -->|http/1.1 or compatible fallback| H1[Coyote HTTP/1.1 processor]
    H1 --> AD[Coyote Adapter]
    H2 --> AD
    AD --> CAT[Catalina Engine / Host / Context]
    CAT --> APP[Filter chain and Servlet]
~~~

Layers and responsibilities:

- **TCP/Endpoint:** accepts sockets, runs I/O, maintains connection state, and coordinates with the TLS engine.
- **TLS implementation:** negotiates TLS version, cipher suite, certificates, SNI, and ALPN.
- **ALPN selection:** passes the chosen protocol name to the HTTP Connector.
- **Coyote HTTP/1.1 or HTTP/2:** parses/serializes messages, manages framing, multiplexing, and HTTP semantics.
- **Catalina/Servlet:** routes requests to apps, Filters, Servlets, and responses.

Consequently, Servlets rarely need code changes merely because clients move from HTTP/1.1 to `h2`. However, operational assumptions like "each TCP connection carries only one active request at a time" break under HTTP/2.

### 3.1. ALPN Belongs to TLS, Not an HTTP Header

ALPN is a TLS handshake extension. It is **not** a standard HTTP request header for a Java Servlet to inspect via `request.getHeader("ALPN")`. Nor does an `Upgrade` header reflect `h2` chosen via TLS.

To check a request's HTTP protocol, applications can read:

~~~java
String protocol = request.getProtocol();
~~~

For HTTP/2 connections handled by the container, this normally returns `HTTP/2.0`; for HTTP/1.1 it returns `HTTP/1.1`. This reflects the HTTP protocol **received by Tomcat on its direct hop**, not necessarily the protocol the browser spoke in front of a reverse proxy.

### 3.2. When TLS Terminates at a Load Balancer

If the browser speaks `h2` to a load balancer while the proxy speaks HTTP/1.1 to Tomcat:

~~~text
Browser --TLS/ALPN h2--> Reverse proxy --HTTP/1.1--> Tomcat
~~~

the Servlet on Tomcat sees `request.getProtocol() == "HTTP/1.1"`. This **does not prove** the browser avoided HTTP/2. Each hop has its own protocol and ALPN decision.

## 4. How Is ALPN Negotiated During the TLS Handshake?

### 4.1. Conceptual Event Sequence

~~~mermaid
sequenceDiagram
    participant B as Browser / Client
    participant T as Tomcat TLS Connector
    participant H as Tomcat HTTP Processor
    B->>T: TCP connect
    B->>T: TLS ClientHello - SNI + ALPN [h2, http/1.1]
    T->>T: Choose TLS version, cipher, certificate
    T->>T: Select supported application protocol
    T-->>B: TLS handshake with selected ALPN = h2
    B->>T: Encrypted HTTP/2 connection preface and SETTINGS
    T->>H: Route connection to Http2Protocol
    H-->>B: Encrypted HTTP/2 SETTINGS and frames
    B->>H: HEADERS + DATA on one or more streams
    H-->>B: HEADERS + DATA responses
~~~

This model omits full TLS handshake message sequences and frame details; it illustrates the handoff of responsibilities. TLS 1.2 and TLS 1.3 carry the server's ALPN selection differently:

- **TLS 1.2:** the server returns the selected ALPN in `ServerHello`.
- **TLS 1.3:** the ALPN selection is returned in `EncryptedExtensions`.

In both cases, the client learns the selected protocol before sending HTTP application data. TLS 1.3 encrypts additional handshake metadata after `ServerHello`; packet-capture visibility depends on TLS version and decryption keys.

### 4.2. ClientHello Proposes a List

The client sends an ordered list, for example:

~~~text
ALPN: ["h2", "http/1.1"]
SNI:  api.example.test
Supported TLS versions: TLS 1.3, TLS 1.2
~~~

This list indicates the protocols **the client is willing to speak**. It does not prove the server supports `h2`. Even when the client puts `h2` first, the server selects `h2` only if server capabilities and policy allow it.

### 4.3. Server Picks Exactly One Protocol

The server checks offered protocols against its supported list. Typical outcomes:

| Client Offer | Server Supports | Possible Outcome |
|---|---|---|
| `h2, http/1.1` | `h2, http/1.1` | `h2` if preferred/accepted |
| `h2, http/1.1` | `http/1.1` only | `http/1.1` |
| `http/1.1` only | `h2, http/1.1` | `http/1.1` |
| `h2` only | `http/1.1` only | No common protocol; TLS ALPN negotiation may fail |
| Omits ALPN | Server has `h2` and HTTP/1.1 | No ALPN `h2` selected; normally handled as HTTP/1.1 if permitted |

**There is no guarantee** client and server will "silently drop back to HTTP/1.1" when both use ALPN with zero overlapping protocol names. Under ALPN rules, the server can abort the handshake with a `no_application_protocol` alert. A client omitting ALPN entirely behaves completely differently from one sending ALPN with no compatible overlap.

### 4.4. The Selected Protocol Applies to That TLS Connection

ALPN is not renegotiated per request. On a TLS connection where `h2` was selected, the client uses HTTP/2 framing for all streams on that connection. Switching protocols generally requires opening a new connection and negotiating again.

TLS resumption or connection pooling does not alter this rule: a session/ticket does not authorize a client to switch HTTP protocols mid-connection. Both sides must adhere to the ALPN protocol chosen during that connection's handshake.

## 5. ALPN vs. SNI, TLS Version, and Certificate Validation

These concepts appear together around the TLS handshake yet solve different problems:

| Mechanism | Question Solved | Example |
|---|---|---|
| **SNI** (Server Name Indication) | Which TLS hostname does the client want to reach? | `api.example.test` |
| **ALPN** | Which application protocol will run inside TLS? | `h2` |
| **TLS version negotiation** | Which security protocol version do both sides use? | `TLSv1.3` |
| **Cipher suite selection** | Which cryptographic algorithms are used? | `TLS_AES_128_GCM_SHA256` |
| **Certificate validation** | Does the server prove valid identity/trust chain? | SAN matches hostname |
| **HTTP Host / :authority** | Which virtual host should receive the HTTP request? | `api.example.test` |

A single `ClientHello` can carry both SNI and ALPN. Tomcat can use SNI to select `SSLHostConfig`/certificate while the TLS engine picks the matching ALPN. A valid certificate does not mean `h2` was selected; conversely, selecting `h2` does not mean the client trusted the certificate.

### 5.1. SNI and HTTP/2 `:authority`

HTTP/2 uses the `:authority` pseudo-header to express request authority. SNI is the hostname in the **TLS handshake**, whereas `:authority` belongs to each HTTP request/stream. With client connection coalescing/reuse, they might not match character-for-character across every request, yet must still obey authority, certificate, and security boundary rules.

Tomcat enforces Host/authority and scheme consistency checks per protocol/config. Never disable these checks just to make a misconfigured proxy work; doing so can introduce routing bugs or HTTP request smuggling/confusion risks.

### 5.2. SNI Does Not Enable HTTP/2

Adding multiple `SSLHostConfig` elements for multiple domains does not register `Http2Protocol`. Likewise, configuring `h2` on the client will not turn on HTTP/2 in Tomcat if the Connector lacks `UpgradeProtocol` or the TLS backend lacks ALPN support.

## 6. Three Paths to HTTP/2: `h2`, `h2c` Upgrade, and `h2c` Prior Knowledge

| Mechanism | Transport | Negotiation | Typical Use Case |
|---|---|---|---|
| **h2** | TCP + TLS | ALPN in TLS handshake | Browser/HTTPS to Tomcat or reverse proxy |
| **h2c Upgrade** | Cleartext TCP | HTTP/1.1 `Upgrade: h2c` + `HTTP2-Settings` | Specialized HTTP client on controlled networks |
| **h2c prior knowledge** | Cleartext TCP | Client sends HTTP/2 preface directly without HTTP/1.1 Upgrade | Connections where server `h2c` support is known upfront |

### 6.1. `h2` over TLS

With `https://`, browsers and servers normally offer/select `h2` via ALPN. After the TLS handshake, the HTTP/2 client sends the connection preface and `SETTINGS` per the HTTP/2 spec. Everything travels inside encrypted TLS records.

### 6.2. `h2c` via HTTP Upgrade

The client starts with a cleartext HTTP/1.1 request asking to upgrade to `h2c`. When the server accepts, a `101 Switching Protocols` response signals the transition, and both sides exchange HTTP/2 frames. The `HTTP2-Settings` header and connection transition follow HTTP/2 rules.

Do not inject `h2c` Upgrade headers in frontend browser code expecting browsers to run HTTP/2 over HTTPS. Modern browsers use `h2` over TLS; `h2c` is mainly for backends, gateways, or specialized clients.

### 6.3. `h2c` Prior Knowledge

A client configured to know a server speaks `h2c` can send the HTTP/2 connection preface immediately. Current Tomcat docs state support for both `h2c` Upgrade and direct `h2c` when `Http2Protocol` is enabled.

**Security warning:** `h2c` does not encrypt traffic. Never expose `h2c` to the public Internet to get "free HTTP/2." If used between proxy and backend, rely on real network segmentation and trust boundaries; for sensitive data, use TLS or an appropriately protected transport.

### 6.4. Do Not Confuse HTTP/2 with WebSocket

WebSocket uses a different bootstrap mechanism. Traditional WebSocket over HTTP/1.1 uses `Upgrade: websocket`; WebSocket over HTTP/2 uses an extended `CONNECT` mechanism requiring support from client, server, and proxy. Enabling ALPN `h2` does not automatically enable every WebSocket/HTTP/2 mode, and WebSocket `Upgrade` is not HTTP/2 negotiation.

## 7. Prerequisites for Tomcat to Negotiate HTTP/2 via ALPN

For clients to receive `ALPN protocol: h2`, minimal prerequisites are:

1. Tomcat supports HTTP/2 on the Connector in use.
2. `Http2Protocol` is registered **inside that exact Connector** via `UpgradeProtocol`.
3. The HTTPS Connector is active with valid certificate and private key loaded.
4. The TLS implementation (JSSE/OpenSSL) supports ALPN negotiation.
5. The client offers `h2`, and TLS versions/cipher suites are secure and compatible.
6. Test traffic actually reaches that Connector without an intermediate reverse proxy changing protocols earlier.

Missing any single prerequisite can cause the server to select `http/1.1`, negotiate no ALPN, or fail the TLS handshake. **Seeing HTTPS succeed does not prove HTTP/2 is active.**

### 7.1. JSSE, OpenSSL, and Java Runtime

Tomcat supports HTTP Connectors NIO/NIO2 using Java JSSE or OpenSSL-compatible implementations. Valid combinations depend on Tomcat branch and JDK:

| Environment | What to Verify |
|---|---|
| Tomcat 11 on compatible JDK | JSSE supports ALPN; still requires `UpgradeProtocol` |
| Tomcat 10.1 on compatible JDK | JSSE includes ALPN; verify Connector/TLS provider |
| Tomcat 9 on Java 9+ | Can use JSSE ALPN on compatible Tomcat/JDK pairs |
| Tomcat 9 on Java 8 | Legacy Java 8 JSSE lacks required ALPN; typically uses OpenSSL TLS implementation |
| Tomcat with OpenSSL | Check OpenSSL version/library, loading, and startup logs |

This is directional guidance, **not an exhaustive support matrix**. Verify Java, TLS, and native library requirements for your exact release. A provider change after upgrading Tomcat or Java can change ALPN behavior.

### 7.2. Separating Errors by Layer

- **TLS completes, server chooses `http/1.1`:** `h2` is not ready or not offered/preferred.
- **TLS handshake fails:** do not jump to blaming HTTP/2; inspect certificate, TLS version, ciphers, SNI, and ALPN.
- **`h2` selected, then requests fail:** ALPN succeeded; investigate HTTP/2 frames, routes, streams, Servlets, or backend.
- **Browser shows HTTP/2 while Servlet logs HTTP/1.1:** a proxy likely terminated `h2` and spoke HTTP/1.1 to Tomcat.

## 8. Configuring HTTPS + HTTP/2 for Tomcat

Example Connector snippet in `server.xml` using NIO, JSSE, TLS 1.2/1.3, and PKCS12. This is a **lab configuration**; never use sample passwords or self-signed certificates in production.

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    sslImplementationName="org.apache.tomcat.util.net.jsse.JSSEImplementation"
    SSLEnabled="true"
    scheme="https"
    secure="true"
    maxThreads="200">

    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/tomcat-dev.p12"
            certificateKeystorePassword="LAB_ONLY_REPLACE_ME"
            certificateKeystoreType="PKCS12"
            type="RSA" />
    </SSLHostConfig>

    <UpgradeProtocol
        className="org.apache.coyote.http2.Http2Protocol" />
</Connector>
~~~

Place this Connector inside an **existing** `<Service>` rather than creating a duplicate Service. `conf/tomcat-dev.p12` is an example path; the file must exist and be readable by Tomcat relative to its base path.

| Component | Role |
|---|---|
| `Http11NioProtocol` | Base HTTP/1.1 Connector supporting both HTTP/1.1 and HTTP/2 |
| `SSLEnabled="true"` | Enables TLS |
| `sslImplementationName` | Pins the JDK JSSE TLS implementation |
| `SSLHostConfig` | TLS versions, cipher policy, and TLS virtual host |
| `Certificate` | Source of server certificate/private key from keystore |
| `UpgradeProtocol` | Registers the HTTP/2 handler so ALPN can select `h2` |
| `maxThreads` | Worker thread cap when not using a shared `Executor` |

### 8.1. No Separate Port Needed for `h2`

One properly configured HTTPS Connector can serve **both HTTP/1.1 and HTTP/2 on port 8443**. ALPN selects the protocol per connection. If you have multiple Connectors, configure HTTP/2 separately on each Connector where you want it enabled.

Never place `UpgradeProtocol` inside `web.xml`, `context.xml`, or a Servlet mapping; it is a **Connector** setting, not an application business declaration.

### 8.2. Generating a Lab Keystore

If your JDK includes `keytool`, run in a test environment with an existing `conf` directory:

~~~bash
keytool -genkeypair \
  -alias tomcat \
  -keyalg RSA -keysize 3072 \
  -storetype PKCS12 \
  -keystore conf/tomcat-dev.p12 \
  -validity 30 \
  -dname "CN=localhost, OU=Dev, O=Example, C=VN" \
  -ext "SAN=dns:localhost,ip:127.0.0.1"
~~~

Omit `-storepass` so the tool prompts interactively; replace the config placeholder with the matching password (in the lab only). However, **never store plaintext passwords in repositories** or pass passwords on production command lines. In live environments, use CA-chained certificates, protected files/secret managers, renewal workflows, and a least-privilege Tomcat service account.

### 8.3. When Using OpenSSL

Tomcat can use OpenSSL through supported implementations and native/backend components. Example (requiring valid PEM certs and an available OpenSSL backend):

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    sslImplementationName="org.apache.tomcat.util.net.openssl.OpenSSLImplementation"
    SSLEnabled="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateFile="conf/server-cert.pem"
            certificateKeyFile="conf/server-key.pem"
            type="RSA" />
    </SSLHostConfig>
    <UpgradeProtocol
        className="org.apache.coyote.http2.Http2Protocol" />
</Connector>
~~~

Setting `sslImplementationName` alone does not install OpenSSL. Verify Java/Tomcat backend compatibility and startup logs. Tomcat supports both JSSE and OpenSSL config styles subject to attribute-grouping rules; never mix TLS attribute sets carelessly inside one `SSLHostConfig`.

### 8.4. Certificates and Keys Do Not Directly Dictate ALPN Names

Clients must still verify certificates against hostname/SAN, trust chain, and validity. If a certificate is invalid, browsers can reject the connection even when the server selects `h2`. Conversely, a valid certificate does not enable `h2` by itself.

In production, never use `curl --insecure` to "resolve" certificate verification failures. Fix the trust chain, hostname, clock, certificate rotation, or TLS termination path.

## 9. Verifying ALPN with OpenSSL and curl

### 9.1. OpenSSL `s_client`: Inspecting Negotiated ALPN

~~~bash
openssl s_client \
  -connect localhost:8443 \
  -servername localhost \
  -alpn h2,http/1.1
~~~

When the server selects `h2`, output normally shows:

~~~text
ALPN protocol: h2
~~~

If only HTTP/1.1 is selected:

~~~text
ALPN protocol: http/1.1
~~~

If neither is chosen, output may say `No ALPN negotiated` or a TLS alert/error depending on OpenSSL and the scenario. Inspect the **entire handshake**—certificate, TLS version, and cipher—not just one line.

`-servername` sends SNI. With multiple TLS virtual hosts, omitting SNI can accidentally test the default certificate and protocol policy instead.

### 9.2. Testing HTTP/1.1 Fallback

~~~bash
openssl s_client \
  -connect localhost:8443 \
  -servername localhost \
  -alpn http/1.1
~~~

The client offers only `http/1.1`, so a server supporting HTTP/1.1 picks `h1`. This confirms `h2` and `h1` coexist on the same HTTPS port.

### 9.3. Offering `h2` Only

~~~bash
openssl s_client \
  -connect localhost:8443 \
  -servername localhost \
  -alpn h2
~~~

If the server supports only HTTP/1.1, no common protocol exists and the handshake **may** fail with `no_application_protocol`. That test differs from offering both `h2,http/1.1` and receiving `h1`.

### 9.4. OpenSSL Is Not an HTTP/2 Client

`openssl s_client` tests TLS/ALPN, but once `h2` is selected, typing `GET / HTTP/1.1` manually **will not** produce a valid HTTP/2 request. HTTP/2 requires connection preface, `SETTINGS`, and binary frames; use `curl` or `nghttp` to send actual HTTP/2 requests.

### 9.5. Using `curl` to Verify `h2` Responses

Check whether `curl` supports HTTP/2:

~~~bash
curl --version
~~~

Look for the `HTTP2` feature. Then in a lab with a self-signed certificate:

~~~bash
curl -vk --http2 https://localhost:8443/
~~~

Verbose logs should show `ALPN: server accepted h2` and a response like `HTTP/2 200` (or another HTTP/2 status depending on the route). **HTTP status 404 can still mean ALPN `h2` succeeded**; missing `/` in the app is a separate routing issue.

Test forcing HTTP/1.1:

~~~bash
curl -vk --http1.1 https://localhost:8443/
~~~

`-k` is for labs only; in production let `curl` verify certificates fully. If `curl` was compiled without HTTP/2 support, `--http2` may have no effect; use an HTTP/2-capable build.

### 9.6. Printing the Actual Version Used by curl

~~~bash
curl --http2 -sS -o /dev/null \
  -w 'HTTP version: %{http_version}\n' \
  https://api.example.test/health
~~~

This normally prints `2` when `h2` is used, or `1.1` if fallback succeeded. This reports the version on the **curl-to-endpoint hop**, not necessarily every backend hop behind it.

### 9.7. Dedicated HTTP/2 Tooling

If `nghttp` is available:

~~~bash
nghttp -nv https://api.example.test/
~~~

The tool displays HTTP/2 `SETTINGS`, `HEADERS`, `DATA`, and stream IDs; very helpful when ALPN picks `h2` yet requests fail at HTTP/2 framing.

## 10. ALPN with a Reverse Proxy

~~~mermaid
flowchart LR
    B[Browser] -->|TLS ALPN h2| P[Load balancer / reverse proxy]
    P -->|HTTP/1.1, h2c or TLS h2| T[Tomcat]
    T --> A[Servlet]
~~~

Several topologies exist:

**TLS terminated at Tomcat**

~~~text
Client --TLS/ALPN h2--> Tomcat
~~~

Tomcat negotiates `h2` directly. Observe ALPN at the Connector.

**TLS terminated at proxy, HTTP/1.1 backend**

~~~text
Client --TLS/ALPN h2--> Proxy --HTTP/1.1--> Tomcat
~~~

The browser uses `h2`, while `request.getProtocol()` on Tomcat is `HTTP/1.1`. That is completely normal.

**Two HTTPS hops**

~~~text
Client --TLS/ALPN h2--> Proxy --TLS/ALPN h2 or http/1.1--> Tomcat
~~~

There are **two TLS handshakes and two independent ALPN decisions**. A proxy can speak `h2` on the frontend and `h1` on the backend.

### 10.1. AJP Differs from HTTP/2

If the proxy forwards to Tomcat over AJP, the backend uses the AJP protocol, not HTTP/2 over ALPN. Seeing `h2` on frontend proxy logs does not mean Tomcat Coyote is running `h2`.

### 10.2. Must `h2` Always Be Enabled on the Backend?

No. When a proxy speaks `h2` with browsers and pools HTTP/1.1 keep-alive connections efficiently to the backend, many apps already achieve low latency. Enable backend `h2` or `h2c` only after confirming support in both proxy and Tomcat and benchmarking your workload.

### 10.3. Forwarded Headers Do Not Prove ALPN

`X-Forwarded-Proto: https` reports the proxy's scheme; it **does not** prove the client negotiated `h2`. Measure client protocol at the TLS terminator, and Tomcat backend protocol at the Connector/Servlet. Never trust client-generated forwarded headers; restrict trusted proxies and block direct backend access.

## 11. What Does HTTP/2 Do Once ALPN Picks `h2`?

ALPN only selects the **protocol name**. HTTP/2 performance mechanisms kick in once both sides actually exchange HTTP/2 frames:

- **Binary framing:** HTTP messages are carried as frames such as `SETTINGS`, `HEADERS`, `DATA`, `WINDOW_UPDATE`, `RST_STREAM`, `PING`, and `GOAWAY`.
- **Multiplexing:** one TCP connection can carry multiple concurrent, independent HTTP/2 streams.
- **HPACK:** compresses HTTP header fields, distinct from gzip/Brotli used for response bodies.
- **Flow control:** caps `DATA` bytes in flight per stream and across the entire connection.
- **Stream lifecycle:** each stream tracks its own state; ending one stream need not close the connection.

~~~mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant T as Tomcat HTTP/2
    Note over C,T: TLS handshake selected ALPN h2
    C->>T: Connection preface + SETTINGS
    T-->>C: SETTINGS
    C->>T: SETTINGS ACK
    T-->>C: SETTINGS ACK
    par Stream 1
        C->>T: HEADERS GET /api/orders stream=1
        T-->>C: HEADERS + DATA stream=1
    and Stream 3
        C->>T: HEADERS GET /assets/site.css stream=3
        T-->>C: HEADERS + DATA stream=3
    end
    Note over C,T: One TCP/TLS connection, multiple streams
~~~

This conceptual diagram does not depict every valid frame or ACK sequence. The client must send the HTTP/2 connection preface per spec, and the server sends initial `SETTINGS`. Multiple concurrent streams do not mean Servlets automatically execute asynchronously.

### 11.1. HTTP/1.1 vs. HTTP/2 on One Connection

| Property | HTTP/1.1 | HTTP/2 |
|---|---|---|
| Framing | Text start line/headers, `Content-Length` or chunked | Binary frames |
| Concurrency unit | Usually sequential requests per connection, barring pipelining | Multiple concurrently active streams |
| Header compression | No HPACK | HPACK |
| Response termination | Body length/chunked/connection close | Stream state and `END_STREAM` |
| Backpressure | TCP and application | TCP **and** HTTP/2 stream/connection flow control |
| Closing one request | Can affect connection reuse | Can reset/finish one stream while keeping connection alive |
| HTTP-level error | Can break parser/connection | Many errors stay isolated per stream; some force connection close |

HTTP/2 multiplexing avoids **HTTP/1.1 request serialization** bottlenecks, yet all streams on one HTTP/2 connection still share one TCP connection. When TCP packet loss occurs, **TCP-level head-of-line blocking can still stall the entire connection**. HTTP/2 cannot cure every cause of latency.

### 11.2. Do Not Use Chunked Transfer Encoding in `h2`

Once `h2` is selected, HTTP/2 `DATA` frames carry the body. HTTP/2 never uses `Transfer-Encoding: chunked`; connection-specific headers like `Connection`, `Keep-Alive`, `Proxy-Connection`, and `Upgrade` do not belong in HTTP/2 requests/responses as in HTTP/1.1.

HTTP/2 header fields use pseudo-headers such as:

~~~text
:method: GET
:scheme: https
:authority: api.example.test
:path: /orders/42
accept: application/json
~~~

Never construct HTTP/2 frames manually inside a Servlet. The container/HTTP client handles wire-format translation. When a proxy translates `h2` ↔ HTTP/1.1, it must translate semantics and framing properly; careless proxy header forwarding can cause protocol errors or request smuggling.

### 11.3. HTTP/2 Does Not Change the Servlet Contract

Servlets still read `HttpServletRequest`, write `HttpServletResponse`, and execute in worker threads or `AsyncContext` per config. An endpoint may observe `request.getProtocol() == "HTTP/2.0"`, yet business logic should not grant different access permissions based on HTTP/1.1 vs. `h2` unless explicitly architected and approved.

ALPN does not replace authentication, authorization, CSRF, token validation, or TLS certificate verification. Every `h2` request still requires full application policy enforcement.

## 12. HTTP/2 Multiplexing and Tomcat's Thread Model

More concurrent streams do not eliminate worker threads. Current Tomcat docs note the HTTP/2 Connector uses nonblocking I/O for connections, yet **synchronous Servlet APIs may still occupy one worker thread for the duration of each stream's execution**.

Example:

~~~text
1 TCP/TLS connection
  ├── stream 1  -> GET /api/reports  -> worker-1 (blocking DB)
  ├── stream 3  -> GET /api/orders   -> worker-2
  └── stream 5  -> GET /assets/app.js -> worker-3
~~~

Fewer TCP connections do not mean fewer active Servlet requests or worker threads. When clients open many parallel streams, Tomcat must still bound concurrency, frame/header memory, connection windows, and downstream pools.

### 12.1. Selected `Http2Protocol` Parameters

Example:

~~~xml
<UpgradeProtocol
    className="org.apache.coyote.http2.Http2Protocol"
    maxConcurrentStreams="100"
    maxConcurrentStreamExecution="20"
    initialWindowSize="65535"
    keepAliveTimeout="20000" />
~~~

These attributes belong to `Http2Protocol` and carry different semantics from HTTP/1.1 Connector limits. In current Tomcat 11 docs, typical documented defaults include:

| Attribute | Meaning | Example / Documented Tomcat 11 Default |
|---|---|---|
| `maxConcurrentStreams` | Max concurrently active streams **per HTTP/2 connection** | `100` |
| `maxConcurrentStreamExecution` | Max streams per connection allocated worker threads simultaneously | `20` |
| `initialWindowSize` | Initial flow-control window size per stream | `65535` bytes |
| `keepAliveTimeout` | Idle time between HTTP/2 frames when **no streams are active** | `20000` ms |
| `streamReadTimeout` | Wait for `DATA` when app performs a blocking read | `20000` ms |
| `streamWriteTimeout` | Wait for `WINDOW_UPDATE` when blocking write hits flow control | `20000` ms |

These reference defaults apply only to the matching Tomcat version/docs. **Never copy Tomcat 11 defaults onto Tomcat 9 or another version without checking.**

### 12.2. Distinguishing `maxConcurrentStreams` from `maxThreads`

- `maxConcurrentStreams`: active streams on **one HTTP/2 connection**.
- `maxConcurrentStreamExecution`: streams on that connection allowed worker threads simultaneously.
- `maxThreads` on the Connector or shared `Executor`: overall worker thread cap for request processing.
- `maxConnections`: max **connections** on the Endpoint, not HTTP/2 streams.

For example, a proxy holding 200 HTTP/2 connections with multiple streams per connection can generate far more concurrent requests than connections; raising `maxConnections` will not fix worker-pool or database-pool saturation.

### 12.3. Flow Control and Slow Requests

HTTP/2 applies flow control to `DATA` frames. If the receiver stops granting window space, the sender must pause. For large responses, Tomcat may wait on `WINDOW_UPDATE`; if a client reads very slowly, worker threads or blocking writes can stall.

Monitor throughput, slow clients, `streamReadTimeout`, `streamWriteTimeout`, connection/stream windows, and I/O errors. Never crank windows arbitrarily high just for one benchmark; larger windows increase memory pressure and in-flight bytes.

### 12.4. Graceful Shutdown with GOAWAY

HTTP/2 uses `GOAWAY` frames to signal that a connection is stopping acceptance of new streams during shutdown/draining. Tomcat provides graceful shutdown controls such as `drainTimeout` on supporting versions. During rolling deploys:

1. Stop sending new connections from the load balancer.
2. Allow in-flight requests/streams to complete within policy limits.
3. Send/honor proper HTTP/2 shutdown signals.
4. Close connections and stop Tomcat after draining or reaching the deadline.

Never assume abruptly closing TCP connections is "graceful"; clients may suffer resets mid-request.

## 13. Security Requirements for TLS and HTTP/2

ALPN itself neither encrypts data nor authenticates servers; it merely selects a protocol. HTTPS security still relies on TLS certificates, trust chains, TLS versions, cipher suites, key management, and endpoint controls.

### 13.1. TLS Versions and Cipher Suites

In modern systems, prefer **TLS 1.3** and keep secure TLS 1.2 where needed for client compatibility. HTTP/2 over TLS imposes stricter protocol/cipher requirements, especially on TLS 1.2; weak or disallowed ciphers can cause clients to reject or abort at the HTTP/2 layer even after TLS setup.

Principles:

- Disable deprecated TLS versions per policy and client compatibility.
- Permit only secure cipher suites supported by your OS/JDK/Tomcat per organizational policy.
- Never downgrade cipher security just to force an old client onto HTTP/2.
- Test both TLS 1.2 and TLS 1.3 if both remain permitted.
- Monitor certificate expiry, hostname/SAN, trust chain, and key rotation.

If a client cannot negotiate `h2` with approved ciphers, let it use HTTP/1.1 over HTTPS under secure policy or require a client upgrade. Never treat `h2` as an excuse to accept weak TLS.

### 13.2. HTTP/2 Attack Surface

HTTP/2 introduces stream multiplexing, `SETTINGS`, `CONTINUATION`, `WINDOW_UPDATE`, `PING`, `RST_STREAM`, HPACK, and flow control. Malicious clients can attempt to spawn excessive streams, flood tiny frames, reset streams rapidly, or exhaust container CPU/memory.

Current Tomcat versions include limits and frame-overhead protections in `Http2Protocol`, such as:

- `maxConcurrentStreams` and `maxConcurrentStreamExecution`.
- `maxHeaderCount`, `maxTrailerCount`, and HTTP request header limits.
- `overheadCountFactor`, `overheadResetFactor`, and frame-related thresholds.
- `readTimeout`, `writeTimeout`, and stream timeouts.

**Never disable frame-abuse protections just to let a buggy client pass.** If thresholds trigger resets/`GOAWAY`, identify the traffic source, inspect the client/proxy implementation, and benchmark any adjusted thresholds in a test environment.

### 13.3. `h2` Does Not Replace Authorization

Parallel streams still carry independent request headers, cookies, `Authorization` tokens, and URLs. Tomcat/applications must validate every request/stream:

- Route and resource authentication and authorization.
- Session/token validity and tenant isolation.
- Rate limits by user, client, tenant, and endpoint—not solely by TCP connection count.
- Limits on uploads, request bodies, header counts, and response sizes.

One connection can carry many requests from the same client, and client pools reuse connections. Never treat "an already-authenticated connection" as authorizing all streams on it for every resource.

### 13.4. Reverse Proxies and Request Smuggling/Confusion

When proxies translate `h2` ↔ HTTP/1.1, pay close attention to normalizing `:authority`, `Host`, `:path`, `Content-Length`, and headers illegal in `h2`. Some HTTP request smuggling variants arise when frontend and backend disagree on message boundaries.

Keep proxies and Tomcat patched to current security releases. Enable only needed protocols/hops, disable public `h2c` unless explicitly architected, and test proxy paths under hardening rules.

## 14. SNI and Multiple TLS Hosts on One Connector

Tomcat can serve multiple domains over one HTTPS Connector using separate `SSLHostConfig` elements. SNI selects the certificate/host config, and ALPN selects the HTTP application protocol for the **connection after applying the matched TLS config**.

~~~mermaid
flowchart TD
    CH[ClientHello]
    CH --> SNI{SNI hostname}
    SNI -->|api.example.test| HOSTA[SSLHostConfig A and certificate A]
    SNI -->|admin.example.test| HOSTB[SSLHostConfig B and certificate B]
    HOSTA --> ALPN{Common ALPN offered and accepted?}
    HOSTB --> ALPN
    ALPN -->|h2| P2[HTTP/2 processor]
    ALPN -->|http/1.1| P1[HTTP/1.1 processor]
~~~

This is a conceptual model; exact selection details depend on implementation. Verify:

1. The client sends the right SNI and the server has an `SSLHostConfig`/certificate for it.
2. The certificate SAN matches the hostname the client requested.
3. `UpgradeProtocol` is present on the active Connector.
4. The client offers `h2`.
5. TLS versions/ciphers on that host config are compatible.

If hostname A negotiates `h2` on the same IP:port while B does not, compare `openssl s_client -servername A` vs. `-servername B`, the certificates received, virtual host configs, and proxy routes.

Do not confuse SNI hostnames with HTTP/2 `:authority`: handshake and request routing are two distinct steps. Avoid relaxing scheme/authority consistency checks unless behind a trusted proxy and you understand why those checks exist.

## 15. ALPN/HTTP/2 Troubleshooting Table

| Symptom | Possible Cause | What to Check |
|---|---|---|
| `curl --http2` returns only `HTTP/1.1` | Tomcat lacks `Http2Protocol`, client/provider lacks `h2`, or proxy downgrades | `curl --version`, `openssl s_client -alpn`, Connector config |
| `No ALPN negotiated` | Client omitted ALPN, TLS backend lacks/advertises no ALPN, config not applied | `ClientHello`, startup logs, exact Connector and provider |
| TLS alert `no_application_protocol` | Client and server share no common ALPN identifier | Compare client offer against server-supported list |
| `curl` says `--http2` unsupported | `libcurl` compiled without HTTP/2 support | `curl --version`, use a build with HTTP/2 |
| TLS handshake fails before HTTP | Bad cert/key, SNI, TLS versions/ciphers, trust chain, or ALPN mismatch | `openssl s_client`, TLS logs, exact hostname |
| Java 8 + Tomcat 9 gets only `h1` | Java 8 JSSE lacks required ALPN | Use Tomcat-supported OpenSSL TLS backend or newer JDK |
| Direct to Tomcat gets `h2`, via proxy gets `h1` | Proxy lacks HTTP/2 frontend/upstream or hits different TLS listener | Inspect each hop and ALPN at the TLS terminator |
| Browser speaks `h2` while Servlet sees `h1` | Proxy terminates `h2` and speaks HTTP/1.1 to Tomcat | Proxy upstream config, `request.getProtocol()` |
| `h2` chosen, endpoint returns 404 | Wrong context path, Host mapping, or route | Servlet mapping/access logs; **not** an ALPN error |
| `h2` chosen, client sees `PROTOCOL_ERROR` | Invalid frame/header/pseudo-header or proxy translation bug | HTTP/2 frame logs, proxy version, and request headers |
| `INADEQUATE_SECURITY` or `h2` rejected | TLS/cipher policy disallowed by HTTP/2 | TLS 1.2 ciphers, TLS version, client/server security policy |
| `h2` active yet requests remain slow | DB, worker threads, stream flow control, slow proxy/client | Thread pools, stream metrics, downstream latency |
| Connection reset during deploy | Insufficient shutdown/draining; proxy/client opens new streams | `GOAWAY`, timeout/drain configs, deploy sequencing |
| SNI A gets `h2`, SNI B does not | Different HostConfig/cert/policy or hitting different virtual host | `-servername`, cert, Connector/`SSLHostConfig` |
| `h2c` fails over HTTPS | Using `h2c` Upgrade where ALPN `h2` is required | Keep TLS `h2` distinct from cleartext `h2c` |
| `h2` works yet some streams reset | Exceeded `maxConcurrentStreams` or frame overhead threshold | `Http2Protocol` config, client concurrency, logs |

### 15.1. Outside-In Diagnostic Process

Diagnosing in order avoids changing TLS, Connectors, and app code all at once:

1. **Identify exact hostname, IP, port, and hop.** Testing Tomcat directly or via proxy?
2. **Verify client.** Does `curl --version` show `HTTP2`? Does OpenSSL support ALPN?
3. **Verify TCP and TLS.** Does the handshake pass; which cert, SNI, TLS version, and cipher?
4. **Verify ALPN.** What did the client offer, and did the server pick `h2`, `http/1.1`, or nothing?
5. **Verify HTTP/2 handler.** Is `UpgradeProtocol` inside the active Connector? Any config errors in Tomcat startup logs?
6. **Verify request handling.** Once ALPN selects `h2`, hit a simple endpoint to separate framing faults from app faults.
7. **Compare proxy/backend.** Inspect every TLS hop; never infer Tomcat behavior from the browser alone.
8. **Check limits/metrics.** If errors appear only under load, watch streams, worker pools, downstream pools, and timeouts.
9. **Fix cleanly.** Change one factor at a time, re-test, and record configs/certs/log IDs as evidence.

~~~mermaid
flowchart TD
    A[Client cannot use HTTP/2?] --> B{TLS handshake succeeds?}
    B -->|No| T[TLS / SNI / certificate / cipher / ALPN overlap]
    B -->|Yes| C{Selected ALPN is h2?}
    C -->|No| D[Client ALPN list, TLS backend, Connector UpgradeProtocol, proxy]
    C -->|Yes| E{HTTP/2 request succeeds?}
    E -->|No| F[Frames, stream limits, route, server/proxy errors]
    E -->|Yes| G{Correct application response?}
    G -->|No| H[Servlet mapping, auth, context path and business logic]
    G -->|Yes| I[Measure load, stream concurrency and latency]
~~~

### 15.2. Do Not Rush to Swap TLS Providers

When seeing only HTTP/1.1:

- Maybe `UpgradeProtocol` was omitted from the Connector.
- Maybe `curl` lacks the `HTTP2` feature.
- Maybe requests hit a reverse proxy without `h2` enabled on that listener.
- Maybe the ALPN offer contained only `http/1.1`.

Switching JSSE to OpenSSL before ruling out the above introduces extra differences in certificates, ciphers, and native libraries, complicating diagnosis.

### 15.3. TLS Handshake Succeeds but ALPN Picks `h1`

Suppose:

~~~text
TLSv1.3 established
Certificate verified
ALPN protocol: http/1.1
HTTP/1.1 200 OK
~~~

This confirms **HTTPS works** and the app serves requests, yet **`h2` was not chosen**. Inspect `UpgradeProtocol`, ALPN offer lists, and SSL implementation. Never edit Filters/Servlets before verifying the HTTP/2 handler is advertised.

### 15.4. ALPN Succeeds but HTTP/2 Requests Fail

Suppose:

~~~text
ALPN protocol: h2
HTTP/2 stream reset: PROTOCOL_ERROR
~~~

ALPN is not the root fault here. Focus on HTTP/2 frames/headers, proxy protocol translation, request sizes, `Http2Protocol` limits, and stream-processing logs. If the response is `HTTP/2 500`, the Servlet or backend likely threw an error just as in HTTP/1.1; inspect stack traces and correlation IDs.

## 16. Logging and Observability

### 16.1. What to Observe at Each Layer

| Layer | Fields to Watch | Do Not Confuse With |
|---|---|---|
| TLS termination | SNI, TLS version, cipher, selected ALPN, handshake failures | HTTP response status |
| Tomcat Connector | HTTP protocol, active connections, errors, busy threads | Stream count if counting sockets alone |
| `Http2Protocol` | Active streams, resets, flow-control waits, `GOAWAY`, frame overhead when instrumented | Every application error |
| Reverse proxy | Frontend HTTP version and upstream HTTP version | One single protocol across the whole path |
| Servlet | `request.getProtocol()`, route, status, latency, request ID | Client-side ALPN in front of a proxy |
| Downstream service/DB | Pool usage, latency, timeouts, errors | Frontend TLS negotiation failures |

Exact metrics vary by Tomcat version, JMX exposure, access logs, proxies, and monitoring stacks. Never assume a single fixed JMX attribute name across every HTTP/2 release; inspect your live MBeans.

### 16.2. Access Logs and Request Protocol

Tomcat `AccessLogValve` can log the request line or protocol per supported pattern. Example log lines:

~~~text
GET /orders/42 HTTP/2.0 200 18ms
GET /orders/42 HTTP/1.1 200 21ms
~~~

This is an illustrative format, not the default pattern. The HTTP protocol Tomcat logs is the protocol of the **hop into Tomcat**. If a proxy uses `h1` to the backend, Tomcat access logs will not reflect browser-side `h2`.

### 16.3. Querying Version in a Servlet

For quick validation in a test environment, add a Servlet returning the protocol seen by the container:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/_diag/protocol")
public class ProtocolDiagnosticServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        response.setContentType("text/plain; charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().println(request.getProtocol());
    }
}
~~~

In production, never leave internal diagnostic endpoints publicly exposed without authorization. Never echo `Authorization` headers, cookies, session tokens, or certificate/private key details in responses/traces.

On Tomcat 9, imports use `javax.servlet.*`; Tomcat 10.1/11 use `jakarta.servlet.*` per specification.

### 16.4. Counting Requests vs. Counting Connections

One HTTP/2 TLS connection can carry many streams and numerous requests over time. If a proxy multiplexes requests onto fewer connections, a drop in "TCP connections" does not necessarily mean "traffic dropped." Measure throughput by **request count**, concurrency by **active streams/requests**, and resources by **worker usage and socket counts**.

### 16.5. Latency Comparisons Must Match Workloads

Measure with identical:

- Application and dataset.
- Concurrent clients/users.
- Keep-alive, TLS session reuse, and proxy backend pooling settings.
- Response sizes and request counts per page/view.
- Tomcat worker threads, CPU, memory, network, and database capacity.

HTTP/2 can lower multi-connection overhead, yet `h2` also spends CPU on frame processing/HPACK and remains subject to TCP-level HOL. Never conclude "`h2` is always faster than `h1`" from one `curl` call.

## 17. Lab: Enabling and Verifying ALPN

### 17.1. Preparation

Environment:

- A Tomcat version supporting HTTP/2, compatible JDK, no heavy app required.
- Port 8443 free; read permission on the keystore.
- `openssl` and `curl` with `HTTP2` feature; `nghttp` if frame-level debugging is needed.
- A WAR or ROOT app with a health endpoint such as `/orders/health`.
- A lab certificate with a SAN for the test hostname.

Never perform experiments on production without a change plan. When modifying a real Tomcat `server.xml`, maintain operator backups and stay strictly within task scope.

### 17.2. Step 1: Enable HTTPS Without `h2`

Create an HTTPS Connector with `SSLEnabled=true` and certificate, **without adding** `UpgradeProtocol`. Run:

~~~bash
openssl s_client -connect localhost:8443 -servername localhost \
  -alpn h2,http/1.1
~~~

If the server advertises HTTP/1.1 via ALPN, expect `http/1.1`. Some TLS providers/configs may skip ALPN negotiation when no protocol extension is enabled; in that case note `No ALPN negotiated` and verify HTTP/1.1 with `curl`. Do not treat that as an SSL failure if requests still succeed over `h1`.

### 17.3. Step 2: Add `Http2Protocol`

Inside the **same HTTPS Connector**:

~~~xml
<UpgradeProtocol className="org.apache.coyote.http2.Http2Protocol" />
~~~

Restart or apply configuration following your Tomcat deployment process. Verify startup logs show no TLS/Connector errors and the app deploys cleanly. `server.xml` edits generally require restarting the Connector/Tomcat, not merely reloading a WAR.

### 17.4. Step 3: Verify `h2` and `h1` Fallback

~~~bash
openssl s_client -connect localhost:8443 -servername localhost \
  -alpn h2,http/1.1
~~~

If `h2` is active, output shows `ALPN protocol: h2`. Next:

~~~bash
curl -vk --http2 https://localhost:8443/orders/health
curl -vk --http1.1 https://localhost:8443/orders/health
~~~

Expect the business endpoint to serve both protocols. Compare statuses/response bodies; if one fails, check Connector, proxy, and Servlet logs. Never infer ALPN from response bodies when direct protocol-inspection tools are available.

### 17.5. Step 4: Verify SNI and TLS Versions

If Tomcat hosts multiple TLS virtual hosts, vary `-servername` to check each certificate and ALPN policy. Where TLS 1.2/1.3 are allowed, test:

~~~bash
openssl s_client -connect localhost:8443 \
  -servername localhost -tls1_2 -alpn h2,http/1.1

openssl s_client -connect localhost:8443 \
  -servername localhost -tls1_3 -alpn h2,http/1.1
~~~

Outcomes depend on OpenSSL, JDK, certificates, and cipher support; failures on one TLS version require inspecting the TLS handshake before blaming ALPN. Never weaken production security policies just to make a lab experiment pass.

### 17.6. Step 5: Observe Behind a Proxy

Place Tomcat behind an authorized test reverse proxy and compare:

1. `curl` against the public HTTPS listener: frontend protocol and ALPN.
2. `curl` directly against Tomcat's HTTPS listener (if active) on the test network: backend protocol.
3. Proxy access logs: frontend protocol vs. upstream protocol.
4. Servlet `request.getProtocol()`: backend HTTP protocol received.

Explain why the two values can differ. This is the single most valuable exercise to prevent "we turned on `h2` yet Tomcat dashboards still show 100% HTTP/1.1."

### 17.7. Step 6: Test Stream Limits

In staging, use a dedicated client to open multiple concurrent streams on one connection while watching worker pools and HTTP/2 stream resets. Try setting `maxConcurrentStreams` to a small controlled value to watch the server reject excess streams.

Never simulate frame floods, reset floods, or heavy load tests on shared infrastructure. For security testing, use isolated environments and approved tools.

## 18. HTTP/2 on Embedded Tomcat

In Spring Boot apps running embedded Tomcat, the Connector does not necessarily come from an external `$CATALINA_BASE/conf/server.xml`. The application/framework builds Connectors programmatically from `application.properties`, environment settings, or customizers.

Common Spring Boot properties:

~~~properties
server.port=8443
server.ssl.enabled=true
server.ssl.key-store=file:/etc/orders/tls/server.p12
server.ssl.key-store-type=PKCS12
server.http2.enabled=true
~~~

This snippet has **incomplete secret configuration**. Keystore passwords and related secrets must come from environment/secret managers supported by the framework, such as `SERVER_SSL_KEY_STORE_PASSWORD` if supported. Never commit passwords or private keys to repositories.

`server.http2.enabled=true` requests framework HTTP/2 support, yet **does not bypass** JDK, SSL backend, certificate, TLS policy, or compatible embedded Tomcat requirements. A Spring Boot WAR deployed into an external Tomcat uses the external Tomcat Connector; `server.port` or `server.http2.enabled` inside the app **does not alter** an external Connector not managed by the framework.

### 18.1. How Embedded Debugging Differs from External

| External Tomcat WAR | Embedded Tomcat JAR |
|---|---|
| Connector in `server.xml` or container-level server config | Connector instantiated by Spring Boot/Java code |
| `UpgradeProtocol` declared under Connector in Tomcat XML | Framework flag or Tomcat customizer registers HTTP/2 |
| TLS keystore usually managed by Tomcat ops team | TLS config owned by the service/app and deployment platform |
| Upgrading Tomcat runtime can affect multiple WARs | Upgrading embedded Tomcat dependency and rebuilding the service |

In both models, inspect the **live traffic-receiving socket** with `curl`/`openssl s_client` to observe real ALPN rather than guessing from build artifact names.

## 19. Commonly Confused Questions

**"Does HTTPS automatically include HTTP/2?"** No. HTTPS only provides TLS; server and client must also support `h2`, ALPN, and matching HTTP/2 configuration.

**"If the server enables `Http2Protocol`, does `curl` always get HTTP/2?"** No. `curl` must have HTTP/2 support, offer `h2`, and hit the right HTTPS Connector/TLS backend; a proxy in between can change protocols.

**"Does seeing ALPN always mean `h2`?"** No. ALPN can negotiate `http/1.1` or another protocol. Check the **selected** protocol, not just the client's offered list.

**"Does `h2c` use ALPN like `h2`?"** No. `h2c` runs cleartext using HTTP Upgrade or prior knowledge; `h2` over TLS uses ALPN per HTTPS.

**"Does HTTP/2 require a different port from HTTP/1.1?"** No. One HTTPS Connector can serve both `h2` and HTTP/1.1 on the same port.

**"Is SNI the same as ALPN because both are in `ClientHello`?"** No. SNI selects the TLS hostname; ALPN selects the application protocol.

**"Does ALPN `h2` mean the certificate is valid?"** No. Certificate validation is a separate task of the TLS client. Never skip cert checks to enable HTTP/2.

**"Do all HTTP/2 requests run on one Java thread since there is one TCP connection?"** False. Multiple streams execute concurrently; synchronous Servlet code still occupies multiple worker threads.

**"Is HTTP/2 always faster than HTTP/1.1?"** No. Results depend on request count, concurrency, TLS reuse, proxy pooling, CPU, packet loss, app/DB latency, and flow control settings.

**"Is it a bug if the browser shows HTTP/2 while Tomcat logs HTTP/1.1?"** Not necessarily. When a proxy terminates `h2` and sends `h1` to Tomcat, that topology is completely valid.

**"Does enabling HTTP/2 also enable HTTP/3?"** No. HTTP/3 runs over QUIC with its own stack.

**"Can I type HTTP/1.1 text into `openssl s_client` after ALPN picks `h2`?"** No. Once `h2` is selected, clients must send the binary HTTP/2 preface and frames.

## 20. Production Operations Checklist

- [ ] Clearly identified where TLS terminates: Tomcat, reverse proxy, or both.
- [ ] Identified exact URL/hostname/SNI/port for every hop under test.
- [ ] Tomcat/JDK/TLS provider combination is supported and security-patched.
- [ ] HTTPS Connector has `SSLEnabled=true` and valid certificate/chain/key.
- [ ] `Http2Protocol` added to the right Connector and config applied/restarted cleanly.
- [ ] TLS 1.2/1.3 and cipher policies compliant, with no weak TLS enabled for compatibility.
- [ ] OpenSSL/JSSE ALPN capability verified via live handshake.
- [ ] Client supports HTTP/2; `curl --version` lists `HTTP2`.
- [ ] `openssl s_client -alpn h2,http/1.1` selects `h2` on target endpoints.
- [ ] `curl --http2` confirms requests use HTTP/2 and the app responds properly.
- [ ] `curl --http1.1` confirms `h1` fallback works if permitted by policy.
- [ ] Not confusing `X-Forwarded-Proto`, Host/SNI, and `request.getProtocol()`.
- [ ] Tracking **requests/streams** and **connections** separately; monitoring busy threads.
- [ ] `maxConcurrentStreams`, stream execution limits, and timeouts monitored under load.
- [ ] HTTP/2 frame/header overhead and abuse limits left enabled.
- [ ] Request/response headers and body framing valid when proxies translate `h2` ↔ `h1`.
- [ ] Cleartext `h2c` not exposed publicly without dedicated network/security controls.
- [ ] Rolling deploys include connection draining/`GOAWAY` handling as needed.
- [ ] Tested certificate renewals, SNI hosts, JDK upgrades, and TLS provider changes.
- [ ] `h2`/`h1` smoke tests and rollback checklist ready before modifying `server.xml`.

## 21. Decision Summary

| Goal | What to Configure / Verify | Tool |
|---|---|---|
| Allow direct HTTPS HTTP/2 on Tomcat | TLS Connector + `Http2Protocol` + ALPN-capable TLS backend | `server.xml`, startup logs |
| Confirm ALPN selects `h2` | Offer `h2,http/1.1` and check selected protocol | `openssl s_client` |
| Confirm live HTTP response uses `h2` | HTTP2-capable client + real request | `curl --http2`, `nghttp` |
| Keep HTTP/1.1 fallback | Connector still supports HTTP/1.1 and policy allows it | `curl --http1.1` |
| Forward HTTP/2 between proxy and Tomcat | Check upstream hop support; TLS `h2` vs. `h2c` per topology | Proxy config, per-hop logs |
| Diagnose slowdowns under `h2` load | Streams, worker threads, flow control, DB/HTTP pools | JMX/metrics, thread dumps, load tests |
| Resolve handshake failure | SNI, cert/key/trust, TLS versions, ciphers, ALPN overlap | OpenSSL output and TLS logs |
| Resolve `h2` frame errors | Request headers/framing, stream limits, proxy translation | HTTP/2 frame logs, `nghttp` |

## 22. Key Takeaways

**ALPN is the mechanism for negotiating the application protocol name inside the TLS handshake.** To run HTTP/2 over HTTPS, the client offers `h2`, Tomcat needs a compatible TLS Connector with `org.apache.coyote.http2.Http2Protocol` registered, and the server selects `h2` via ALPN. If `h2` is unavailable while `http/1.1` intersects, the connection proceeds over HTTP/1.1.

Separate three concepts: **SNI selects the TLS hostname**, **ALPN selects the HTTP application protocol**, and **HTTP/2 frames/streams execute HTTP exchanges after the handshake**. `h2c` does not use TLS ALPN; reverse proxies can negotiate `h2` on the client side while speaking `h1` to Tomcat.

In production, verify using **live tool output** from OpenSSL/`curl` rather than just reading XML. HTTP/2 multiplexing cuts connection overhead, yet still requires stream limits, worker-pool monitoring, flow-control awareness, and timely security patches. Proper `h2` setups must pair with strong TLS, certificate verification, access policies, and observability on the exact right hop.

## References

- **Apache Tomcat – The HTTP Connector**, HTTP/2 Support and TLS Connector sections:
  https://tomcat.apache.org/tomcat-11.0-doc/config/http.html
- **Apache Tomcat – The HTTP/2 Upgrade Protocol**, stream parameters, flow control, and timeouts:
  https://tomcat.apache.org/tomcat-11.0-doc/config/http2.html
- **Apache Tomcat – SSL/TLS Configuration HOW-TO**, JSSE/OpenSSL and `SSLHostConfig`:
  https://tomcat.apache.org/tomcat-11.0-doc/ssl-howto.html
- **Apache Tomcat – Which Version Do I Want?**, JDK and Servlet/Jakarta generation matrix:
  https://tomcat.apache.org/whichversion
- **RFC 7301 – TLS Application-Layer Protocol Negotiation (ALPN) Extension**:
  https://www.rfc-editor.org/rfc/rfc7301
- **RFC 9113 – HTTP/2**, framing, streams, and protocol identifiers:
  https://www.rfc-editor.org/rfc/rfc9113
- **RFC 8446 – TLS 1.3**, handshake and `EncryptedExtensions`:
  https://www.rfc-editor.org/rfc/rfc8446

Configuration examples use modern Tomcat/Java as a baseline. When operating Tomcat 9/10.1/11, JDK 8/11/17+, or OpenSSL, verify APIs, TLS backends, defaults, and compatibility for the **exact deployed versions**. Content here illustrates architecture and workflows and does not replace testing on a real system before production rollout.
