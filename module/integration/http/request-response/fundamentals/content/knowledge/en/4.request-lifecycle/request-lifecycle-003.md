# Establishing TLS, Verifying Certificates, and Negotiating Protocols via ALPN

A request to `https://api.example.com/v1/orders` is not sent as plain HTTP immediately after the client finds an IP address. With **HTTPS over TCP**, the client must also establish **TLS (Transport Layer Security)**, verify the identity of the endpoint it intends to contact, derive keys to protect the data, and determine the appropriate application protocol version. **ALPN (Application-Layer Protocol Negotiation)** is the mechanism that allows both sides to agree, for example, whether to use **HTTP/2** or **HTTP/1.1** over the TLS connection.

This lesson belongs to the **Request Lifecycle** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. The focus is the phase **after obtaining a connection path to the endpoint and before exchanging the HTTP request/response**: how the TLS handshake proceeds, how the client verifies certificates, how ALPN selects the protocol, and how to identify errors at the right layer. Understanding this part helps accurately analyze scenarios involving URLs, headers, status codes, bodies, redirects, caching, and transport errors in subsequent steps.

## 1. Where does TLS sit in the HTTP lifecycle?

Consider the URL:

```text
https://api.example.com:443/v1/orders?limit=10
```

For a **direct, new HTTPS connection over TCP**, the typical lifecycle is:

1. The client parses the URL: scheme `https`, host `api.example.com`, port `443`, path, and query.
2. The client determines an appropriate target IP via DNS/cache/configuration; it may try IPv4 and IPv6.
3. The client establishes a **TCP connection** to the chosen IP address and port.
4. The client and endpoint exchange a **TLS handshake**: agreeing on TLS version, algorithms/keys, and application protocol (via ALPN), while the client validates the server-side certificate.
5. Once TLS succeeds, the client exchanges protected application data: HTTP/1.1 messages or HTTP/2 frames depending on the chosen protocol.
6. The server processes the request and returns an HTTP response; only at this point do HTTP status, headers, and body exist.

```mermaid
flowchart TD
    A["URL: https://api.example.com/orders"] --> B["Determine IP address / choose endpoint"]
    B --> C{"Suitable usable TLS connection available?"}
    C -- "Yes" --> H["Send HTTP request over existing connection"]
    C -- "No" --> D["TCP three-way handshake"]
    D --> E["TLS handshake: version, key exchange, SNI, ALPN"]
    E --> F{"Certificate check and handshake succeed?"}
    F -- "No" --> X["Stop connection / report TLS error"]
    F -- "Yes" --> G{"Which protocol did ALPN select?"}
    G -- "h2" --> I["HTTP/2: preface, SETTINGS, frames/streams"]
    G -- "http/1.1" --> J["HTTP/1.1: request-line, headers, body"]
    G -- "None selected" --> K["Handle per both parties' capabilities and policies"]
    I --> H
    J --> H
    K --> H
```

The “none selected” branch only proceeds if the client and server have a valid way to determine the application protocol; otherwise, the connection must fail. The diagram also assumes HTTP over TCP; **HTTP/3** uses QUIC over UDP, with TLS 1.3 integrated into QUIC setup, so there is no separate TCP handshake.

**Not every HTTPS request performs a new TLS handshake.** A client can reuse an already-open TLS connection, including multiple HTTP/2 streams sharing one connection. When creating a new connection, TLS session resumption can reduce handshake overhead, but it still differs from reusing an existing connection.

## 2. What does TLS protect, and what does it not protect?

The three main goals of TLS in HTTPS are:

| Property | Practical meaning |
| --- | --- |
| **Confidentiality** | HTTP content sent over TLS is encrypted, preventing devices that merely forward packets from easily reading the request path, headers, and body. |
| **Integrity** | TLS records are authenticated, detecting tampering with protected data in transit. |
| **Authentication** | In standard HTTPS, the client verifies that the endpoint presents a certificate matching the expected hostname with a valid trust chain. Client authentication via mTLS can also be configured. |

TLS does not determine whether an API user is authorized to call `POST /orders`. **Application-layer authentication/authorization**, such as bearer tokens, session cookies, or resource access permissions, still needs to be checked separately. TLS also does not guarantee the server will return `200 OK`, schema-valid JSON, fresh cached results, or freedom from business errors.

TLS does not hide all connection metadata: destination IP address, timing, traffic size, and certain handshake details may still be observable. For instance, **traditional SNI** can expose the hostname in ClientHello. **Encrypted ClientHello (ECH)** can improve name hiding when client, server, and infrastructure all support it; do not assume every HTTPS connection already uses ECH.

**A server certificate is different from content encryption keys:** the certificate contains identity information and a public key supporting authentication during the handshake; the symmetric keys protecting HTTP traffic are established via the TLS session's key exchange mechanism.

## 3. TLS handshake: how do the two sides negotiate?

The TLS handshake occurs over a prepared transport channel. For standard HTTPS over HTTP/1.1 or HTTP/2, that is **TCP**. The following example illustrates **TLS 1.3** conceptually, with certificate-based server authentication and key exchange (commonly ECDHE).

### 3.1. Main messages of TLS 1.3

```mermaid
sequenceDiagram
    participant C as HTTPS client
    participant S as HTTPS server
    Note over C,S: TCP is ESTABLISHED
    C->>S: ClientHello: TLS versions, key_share, SNI, ALPN
    S-->>C: ServerHello: version, key_share, cipher suite
    Note over C,S: Handshake protection keys established
    S-->>C: EncryptedExtensions: selected ALPN (if any)
    S-->>C: Certificate: certificate chain
    S-->>C: CertificateVerify: proof of key possession
    S-->>C: Finished: verify handshake transcript
    Note left of C: Check chain, hostname, trust policy
    C->>S: Finished: verify handshake transcript
    Note over C,S: Can transmit HTTP application data over TLS
    C->>S: Encrypted HTTP request
    S-->>C: Encrypted HTTP response
```

* **`ClientHello`:** the client indicates supported TLS versions (via `supported_versions`), compatible cipher suites, key exchange data (`key_share` when used), the **SNI** extension with the server name, and the **ALPN** protocol identifier list such as `h2`, `http/1.1`.
* **`ServerHello`:** the server selects compatible parameters to derive session secrets and handshake protection keys; in TLS 1.3, messages after ServerHello are typically encrypted.
* **`EncryptedExtensions`:** the server returns session extensions, including the **selected ALPN** if ALPN was negotiated.
* **`Certificate` and `CertificateVerify`:** the server sends the required certificate/chain and proves possession of the corresponding private key; the client checks certificate constraints, signature chain, and hostname.
* **`Finished`:** both sides verify the integrity of the handshake transcript and conclude the setup phase; afterward, application data is protected with session keys.

The diagram omits key schedule details, post-handshake `NewSessionTicket` messages, and branches such as client certificate requests, resumed PSK, or HelloRetryRequest. In TLS 1.3, ClientHello may carry updated choices resent after HelloRetryRequest; the process is not necessarily a single simple round trip.

**Trust order matters:** the client must successfully validate the certificate and handshake against policy before treating the connection as authenticated HTTPS. “TCP connected” or “Certificate received” is not enough to consider the endpoint trustworthy.

### 3.2. Where does TLS 1.2 differ from TLS 1.3?

| Topic | TLS 1.2 | TLS 1.3 |
| --- | --- | --- |
| Parameter negotiation | Negotiated during the handshake with TLS 1.2 cipher suites. | Streamlined algorithm set; `supported_versions` and `key_share` are key extensions. |
| Server-selected ALPN | Normally announced in `ServerHello`. | Announced inside protected `EncryptedExtensions`. |
| Typical full handshake time | Typically needs about two RTTs before sending normal HTTP data. | Typically about one RTT for a full handshake; some branches may take longer. |
| Forward secrecy | Depends on the chosen cipher suite, e.g., ECDHE. | Design favors (EC)DHE key exchange; some PSK modes have different properties. |
| Handshake message protection | Many handshake messages are sent in the clear. | Most messages after `ServerHello` are encrypted. |

These RTT figures are **protocol estimates** only, excluding DNS, TCP handshake, packet loss, processing time, and client/server policies. Do not treat “TLS 1.3 = always faster by exactly one RTT” as true for every API call.

For HTTP/2 over TLS (protocol identifier `h2`), client and server must also satisfy protocol constraints, including TLS requirements and applicable cipher suites. TLS 1.3 is commonly the modern choice; the TLS version should be checked from actual connection output rather than inferred from the HTTP version.

### 3.3. TLS session reuse, 0-RTT, and request safety

Three mechanisms must be distinguished:

1. **Connection reuse:** a new request uses an already-open TCP/TLS connection; no new TCP connection or TLS handshake is needed.
2. **TLS session resumption:** opens a new connection but uses prior session state to shorten the handshake if both sides permit it.
3. **TLS 1.3 early data (0-RTT):** under supported conditions with suitable session state, the client may send some application data early before completing the normal handshake.

**0-RTT carries a replay risk** (data can be replayed) and is unsuitable for state-changing operations without proper anti-replay defenses. Do not assume a client will send `POST /payments` using early data, or that servers will always accept early data. Systems usually enforce explicit restriction policies.

## 4. Certificate verification: from public key to requested domain

When opening `https://api.example.com/`, the client must determine that the server completing the TLS handshake has an identity matching **`api.example.com`**, not merely “the server presented some certificate”.

A common certificate structure:

```text
                 Trust anchor installed in the client's trust store
                                Root CA
                                   |
                           signs certificate
                                   v
                            Intermediate CA
                                   |
                           signs certificate
                                   v
                         Leaf / server certificate
                         SAN: DNS:api.example.com
                         Public key: ...
                         Validity: notBefore → notAfter
```

The server typically sends the **leaf certificate** along with necessary intermediate certificates; the root CA/trust anchor is normally already in the OS, browser, or runtime trust store. The chain sent over the wire does not always include the root, and clients may locate intermediates via caches or other mechanisms depending on implementation.

### 4.1. Key verification checks

| Check | Question to answer | If it fails |
| --- | --- | --- |
| **Signature chain and trust anchor** | Can a valid certification path be built from the leaf through intermediates to a CA trusted by the client? | `Unknown issuer`, `unable to get local issuer certificate`, or equivalent error. |
| **Hostname in SAN** | Does `subjectAltName` contain `DNS:api.example.com` matching the URL hostname? | Hostname mismatch. |
| **Validity period** | Is the current time within the valid `notBefore`–`notAfter` range? | `Certificate expired` or `not yet valid`. |
| **Purpose and algorithms** | Do the certificate/CA have appropriate permissions and attributes for server authentication; do signatures, keys, and algorithms meet policy? | Certificate rejected by policy. |
| **Revocation and client rules** | Are there revocation/CT statuses or other safety policies required by the client? | Rejected or warned depending on client and deployment. |
| **Proof of key possession** | Did the endpoint prove during the handshake that it possesses the private key corresponding to the leaf certificate? | TLS handshake cannot authenticate successfully. |

On modern HTTPS clients, **`subjectAltName` (SAN)** is the primary basis for name checks; do not rely on **Common Name (CN)** as a dependable substitute. Behavior regarding certificate revocation (CRL/OCSP), Certificate Transparency, and trust policy strictness **depends on each client/browser/runtime**; do not promise that every environment immediately rejects every revoked certificate.

For multi-level names, wildcards must follow certificate name-matching rules. For example, `*.example.com` can match `api.example.com` but **does not automatically** match `a.b.example.com` or `example.com`.

If the URL uses an **IP address literal**, such as `https://192.0.2.10/`, identity verification must match an **IP address SAN** according to IP verification rules. A certificate containing only `DNS:api.example.com` is normally invalid for a direct-IP URL, even if DNS for that hostname points to that IP.

### 4.2. Why are DNS IP, SNI, and the verified hostname not the same?

Imagine:

```text
Requested URL:   https://api.example.com/orders
DNS returned:    203.0.113.20
TCP to:          203.0.113.20:443
TLS SNI:         api.example.com
Certificate SAN: DNS:api.example.com
HTTP Host or :authority: api.example.com
```

Three distinct meanings:

- **Target IP** is the network address chosen to establish the connection; a single address may serve many hostnames via a reverse proxy, CDN, or virtual hosting.
- **SNI (Server Name Indication)** is a TLS ClientHello extension indicating which server name the client wishes to contact, helping the server select the appropriate certificate/configuration. **SNI is only requested hint information**, not proof of identity or a verification result.
- **The name to verify** usually comes from the hostname of the initial URL the client is calling. The client must verify the certificate against this name using proper validation rules, even if DNS uses a CNAME pointing to another hostname. After TLS succeeds, the name in HTTP `Host` (HTTP/1.1) or `:authority` (HTTP/2) routes the request at the HTTP layer.

Changing DNS from IP A to IP B does not alter the hostname in the URL, SNI, or the identity to verify. Conversely, typing the origin's IP directly into the URL changes **the verified name**, easily causing a certificate mismatch.

> **Remember:** `DNS succeeded`, `TCP connected`, `TLS verified`, and `HTTP response succeeded` are four different states. Never use evidence from an earlier layer to conclude a later layer succeeded.

### 4.3. Public CAs, internal CAs, and self-signed certificates

- **Public CA:** typically trusted by browsers/runtimes if the CA's root is in the trust store and the certificate complies with policies.
- **Internal CA:** can be used for enterprise services; clients must be configured to trust the appropriate root. One machine trusting an internal CA does not mean external clients trust it.
- **Self-signed leaf certificate:** can be trusted by a client when configured as a trust anchor or pinned via an appropriate mechanism, but by default it is generally not trusted by public clients.

In development environments, adding an internal CA to the trust store in a controlled manner preserves TLS verification. Options that skip certificate checks such as `curl -k`/`--insecure` disable critical verification; never use that as a production solution.

### 4.4. Mutual authentication (mTLS)

In standard HTTPS, **the client authenticates the server**; the server can authenticate the application using tokens/cookies at the HTTP layer. With **mutual TLS (mTLS)**, the server also requires the client to present a certificate and prove possession of the corresponding private key. The server applies its own trust/identity policies to decide whether to accept the client.

mTLS authenticates the client at the connection layer, yet it still does not automatically resolve all per-resource **authorization** rules (such as which orders user A is allowed to read). A system may use both mTLS and OAuth/tokens in HTTP.

## 5. ALPN: negotiating HTTP/1.1 or HTTP/2 inside TLS

ALPN is a **TLS extension for negotiating the application protocol** over a TLS connection. The client sends **a list of protocols it is willing to use**, and the server selects a compatible protocol if possible.

Example:

```text
ClientHello:
  SNI  = api.example.com
  ALPN = ["h2", "http/1.1"]

Server selects:
  ALPN = "h2"

After TLS:
  Client sends HTTP/2 connection preface and HTTP/2 frames
```

Another session may select `http/1.1` if the server does not support `h2` or per server policy:

```text
ClientHello:
  ALPN = ["h2", "http/1.1"]

Server selects:
  ALPN = "http/1.1"

After TLS:
  Client sends "GET /v1/orders HTTP/1.1" + headers + CRLF...
```

**ALPN does not select the TLS version.** The TLS version such as 1.2/1.3 is negotiated by TLS's own mechanism; `h2`/`http/1.1` selects the **HTTP application protocol**. `Accept: application/json` is **HTTP-layer content negotiation** and has no effect on choosing HTTP/2 via ALPN.

### 5.1. Practical decision table

| Client offers | Server supports/selects | Outcome when TLS connection succeeds |
| --- | --- | --- |
| `h2` and `http/1.1` | Selects `h2`. | Uses HTTP/2 frames, multiplexing, and streams. |
| `h2` and `http/1.1` | Selects `http/1.1`. | Uses HTTP/1.1 request/response framing. |
| `http/1.1` only | Selects `http/1.1`. | HTTP/1.1; does not switch to HTTP/2. |
| `h2` only | Server cannot/will not accept `h2`. | May fail due to no common protocol, depending on policy/implementation. |
| No ALPN used | Both have another valid convention/method to pick the protocol. | May use HTTP/1.1 per configuration; cannot automatically assume HTTP/2. |

A server supporting HTTP/2 on one endpoint does not mean every proxy, client, and network path will negotiate `h2`. Conversely, enabling `--http2` in a tool does not guarantee actual HTTP/2; observe the **accepted ALPN and the HTTP version actually used**.

### 5.2. After ALPN, how does HTTP data differ?

**If `http/1.1` is selected**, the client sends an HTTP/1.1 request-line and headers:

```http
GET /v1/orders?limit=10 HTTP/1.1
Host: api.example.com
Accept: application/json

```

**If `h2` is selected**, the client must follow HTTP/2: connection preface, SETTINGS, frames, and streams. The request is represented using pseudo-headers and headers in binary framing; logical illustration:

```text
:method: GET
:scheme: https
:authority: api.example.com
:path: /v1/orders?limit=10
accept: application/json
```

This is not a text block you can simply write raw to a socket to make an HTTP/2 request. HTTP/2 encodes header blocks and wraps them in frames. **When `h2` is chosen, do not send an HTTP/1.1 request-line**, and **when `http/1.1` is chosen, do not send an HTTP/2 preface**.

HTTP/2 allows multiplexing multiple streams over a single TLS/TCP connection, though it still suffers from TCP-level head-of-line blocking if a segment is lost. HTTP/1.1 typically reuses persistent connections to send requests sequentially.

### 5.3. Exceptions to recognize

- **Cleartext HTTP/2 (`h2c`):** can operate over `http://` via prior knowledge or HTTP/1.1 Upgrade in supporting implementations; there is no TLS, so **no TLS ALPN is used** in that case. Browsers and public proxies do not necessarily support `h2c`.
- **HTTP/3:** uses **QUIC/TLS 1.3**, with the ALPN protocol identifier typically `h3` (variants may exist per implementation mechanics). Do not place HTTP/3 onto an HTTP/2 TCP connection. How the client learns the server supports HTTP/3 can come from `Alt-Svc`, DNS HTTPS/SVCB records, or configuration.
- **WebSocket:** when a connection uses HTTP/1.1, upgrading happens via HTTP messages; with HTTP/2 there is a dedicated mechanism such as extended CONNECT. This is an HTTP-layer feature, not choosing WebSocket instead of HTTP via ALPN in ordinary HTTPS.

## 6. Distinguishing TLS errors from HTTP errors and connection errors

An error during the TLS stage can prevent the client from **even sending an HTTP request**, so there will be no HTTP `401`/`404`/`500` from the origin to inspect. The following table places errors at the right layer:

| Symptom | Typical stage | Troubleshooting direction |
| --- | --- | --- |
| `Could not resolve host` / `NXDOMAIN` | Name resolution. | URL hostname, DNS/cache, VPN, proxy. |
| `Connection refused` / TCP timeout | TCP/network path. | IP, port, route, firewall, listener. |
| TLS protocol version/cipher mismatch | TLS handshake. | TLS versions, cipher suites, server and client configs. |
| `certificate verify failed`, unknown CA | Certificate validation. | Chain/intermediates, trust store, private CA, CA bundle. |
| `hostname mismatch` | Server identity verification. | URL hostname, leaf SAN, SNI, use of IP literals. |
| `certificate expired` / not yet valid | Certificate validity check. | Certificate expiration dates and system clock. |
| `no application protocol` / ALPN failure | Application protocol negotiation. | Offered ALPN, HTTP/2/HTTP/1.1 policies, TLS configuration. |
| TLS succeeds, ALPN picks `http/1.1` despite expecting `h2` | Protocol negotiation. | Whether client supports h2, whether server/proxy has h2 enabled. |
| Received HTTP `301`/`404`/`503` | HTTP layer after connection exists. | Redirect, URL path, application, gateway, upstream. |
| `HTTP/2 PROTOCOL_ERROR` | HTTP/2 framing/control. | Frames, SETTINGS, proxy, stream lifecycle. |

**Not every HTTP error is generated by the origin.** A proxy, CDN, or gateway can send HTTP responses and status codes. When an error appears after TLS, identify whom the client handshook with and which component actually returned the response.

### 6.1. Why does entering an IP directly often cause a certificate error?

Suppose `api.example.com` resolves to `203.0.113.20`. Entering `https://203.0.113.20/orders` directly changes **the URL's hostname** to the IP. The client checks the certificate against this IP using IP verification rules. If the leaf only contains `DNS:api.example.com`, verification rightly fails, even though that IP truly belongs to the service's server.

To test a specific IP in a controlled environment, tools may support **pinning the connection IP while preserving the URL hostname/SNI/HTTP authority**. That differs from skipping certificate validation.

### 6.2. HTTPS through a proxy and TLS termination

Two scenarios are easily confused:

**Forward proxy supporting CONNECT:** the client establishes TCP to the proxy and sends a CONNECT request; once the tunnel is established, TLS to the origin runs **through the tunnel**. The client still validates the origin's hostname. The TCP connect measured by tools may point to the proxy, so inspect the specific logs.

**Reverse proxy/load balancer terminating TLS (TLS termination):** the client handshakes TLS with an entry endpoint (e.g., a CDN or ingress) holding a valid certificate for the public hostname. This endpoint decrypts and forwards the request to the backend over a separate connection. The backend connection may be HTTP or HTTPS depending on architecture and internal security policy.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Edge / reverse proxy
    participant B as Backend
    C->>E: TCP connect + TLS (SNI, ALPN)
    E-->>C: Certificate for public hostname
    Note over C,E: Client verifies TLS endpoint at edge
    C->>E: Encrypted HTTPS request
    E->>B: Internal HTTP or HTTPS request
    B-->>E: Response from backend
    E-->>C: Encrypted HTTPS response
```

Therefore, TLS success between client and edge **does not prove** the internal backend also uses TLS. Observe each hop rather than assuming a single end-to-end encrypted connection across the entire system.

### 6.3. Redirects and connection reuse

When receiving a redirect response to a **different origin** (`https://api.example.com` → `https://auth.example.org`), the client typically must locate a suitable connection for the target origin; new DNS, TCP, and TLS handshakes may be needed. A certificate verified for the old hostname must not be assumed valid for the new hostname.

If a new request uses the same already-verified and eligible TLS connection, the client **does not need to repeat certificate verification on every request**. Some HTTP/2 clients can coalesce connections across origins when strict conditions regarding certificates, authority eligibility, and policies are met; do not assume different hostnames always require a new connection in every case.

## 7. Hands-on: inspecting certificates, TLS version, and ALPN

The examples use `example.com`, a domain reserved for documentation and practice. Results vary by network, tool version, and endpoint capabilities. If the environment routes through a proxy, output may show multiple connection steps.

### 7.1. Reading TLS/HTTP with curl

**Windows PowerShell:**

```powershell
# Check curl build features first
curl.exe --version

# Inspect connection, TLS, certificate verification, ALPN, and HTTP response
curl.exe -v https://example.com/

# Force client to use HTTP/1.1 over HTTPS
curl.exe -v --http1.1 https://example.com/

# Request HTTP/2 if the build supports it
curl.exe -v --http2 https://example.com/

# Measure cumulative timing milestones
curl.exe -sS -o NUL -w 'tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total} http=%{http_version}\n' https://example.com/
```

**Linux/macOS:**

```bash
curl --version
curl -v https://example.com/
curl -v --http1.1 https://example.com/
curl -v --http2 https://example.com/

curl -sS -o /dev/null \
  -w 'tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total} http=%{http_version}\n' \
  https://example.com/
```

How to read:

1. `curl --version` shows whether the tool was compiled with HTTP/2 support. Without the HTTP2 feature, `--http2` cannot prove anything about the server.
2. In `-v`, identify the connected address, TLS version, certificate verification info, ALPN offered by the client, and protocol accepted by the server. Detail level varies by `curl` version/build.
3. Look for a response line like `HTTP/2 200` or `HTTP/1.1 200 OK`. ALPN is a key clue; the HTTP version line confirms the protocol actually used on the client side.
4. `time_connect` and `time_appconnect` are **cumulative milestones** from the start of the transfer. On a new HTTPS/TCP connection, their difference can reflect TLS time. When proxies, reuse, or other protocols are involved, inspect logs before drawing conclusions.
5. `-v` may display certain request headers and sensitive info; strip tokens, cookies, API keys, and personal data before sharing logs.

Never use `--insecure`/`-k` to make a test “pass” when the goal is verifying TLS correctness. That option bypasses certificate validation and hides the root cause.

### 7.2. Observing the certificate chain and ALPN with OpenSSL

On systems with a suitable `openssl` installation:

```bash
openssl s_client \
  -connect example.com:443 \
  -servername example.com \
  -alpn h2,http/1.1 \
  -verify_hostname example.com \
  -verify_return_error \
  -showcerts
```

Meaning of options:

| Option | Purpose |
| --- | --- |
| `-connect example.com:443` | Selects the socket endpoint to open the connection. |
| `-servername example.com` | Sends SNI so the server picks the corresponding certificate/config. |
| `-alpn h2,http/1.1` | Offers the list of HTTP application protocols via ALPN. |
| `-verify_hostname example.com` | Checks the certificate's hostname against the expected name. |
| `-verify_return_error` | Fails with an error on certificate verification failure instead of continuing past it. |
| `-showcerts` | Displays certificates sent by the server over TLS; does not mean the server sent the trust root. |

Look for `ALPN protocol: h2` or `ALPN protocol: http/1.1` and verification results such as `Verify return code: 0 (ok)`, and read any warnings/errors. Note that `s_client` is a **TLS diagnostic tool**; a successful handshake itself does not mean you have sent a valid HTTP request.

If testing a connection to a specific IP while validating a hostname, keep **SNI and hostname verification** set to the service name; do not conflate `-connect` with `-servername`. The following example only illustrates structure; the IP is from a documentation range and is **not a command to test a real service**:

```text
openssl s_client -connect 203.0.113.20:443 \
  -servername api.example.com \
  -verify_hostname api.example.com
```

### 7.3. Sample log reading scenario

Suppose a client reports:

```text
TCP: connected to 203.0.113.20:443
TLS: negotiated TLSv1.3
Certificate subjectAltName: DNS:api.example.com (matched)
Certificate chain: verified
ALPN: server accepted h2
HTTP: response 200 on stream 1
```

You can conclude:

- The TCP path to the endpoint was established.
- The client completed TLS and accepted the certificate under the active verification policy.
- The connection uses HTTP/2; the request and response belong to the HTTP layer after TLS.
- Status `200` is the HTTP response observed by the client; it is not enough to conclude all backends behind a proxy are healthy or also use TLS.

If “certificate chain: verified” were replaced by “`certificate verify failed`”, you must troubleshoot the certificate even though TCP connect succeeded. If ALPN selected `http/1.1`, the client must send HTTP/1.1 and not unilaterally send HTTP/2 frames.

## 8. Self-check exercises

### Scenario 1: Valid IP but certificate mismatch

A client opens `https://api.example.com/data`. DNS returns `203.0.113.20`, and TCP to port 443 succeeds. The server sends a leaf certificate containing only `DNS:other.example.com`. The client reports a hostname mismatch.

**Question:** Is the error in DNS, TCP, TLS, or HTTP? Would changing the HTTP method from GET to POST help?

**Answer:** The error is in **server identity verification in TLS**; IP/TCP worked. The certificate does not match the hostname in the URL. Changing the method will not fix it because the HTTP request has not been sent over a valid TLS connection.

### Scenario 2: HTTP/2 only works in one environment

For the same HTTPS URL, environment A records `ALPN: h2`; environment B records `ALPN: http/1.1`. Both receive HTTP `200`.

**Question:** Can we state environment B has a TLS error?

**Answer:** No. Both may have validated TLS successfully while negotiating **different HTTP versions**. Check the client's HTTP/2 capability, server configuration, proxies, and both sides' ALPN lists.

### Scenario 3: Using a CDN's IP instead of hostname

An engineer enters `https://203.0.113.20/` instead of `https://api.example.com/` to “go straight to the machine”. The server returns a valid certificate for `api.example.com`, yet the client rejects it.

**Question:** Why does connecting to the right IP still produce an error?

**Answer:** The certificate must match **the identifier in the URL being accessed**. An IP literal in the URL requires a certificate with a matching IP SAN. When debugging a specific endpoint, use a tool that pins the connection IP while keeping the hostname/SNI/verification intact.

### Scenario 4: API error after TLS succeeds

Logs record `TLSv1.3 established; ALPN h2`, then the request receives `HTTP/2 503`.

**Question:** Should the client modify its trust store to fix the `503`?

**Answer:** There is no basis to do so. The TLS connection already succeeded; `503 Service Unavailable` is an **HTTP response** returned by an HTTP component. Investigate the server, gateway, upstream, and appropriate retry policies for the request.

### Scenario 5: Enabling 0-RTT to speed up payments

A service wants to send transaction-creating payment requests using TLS 1.3 early data because “it is already encrypted so it is definitely safe”.

**Question:** What risk is being overlooked?

**Answer:** **Replay of early data**. Encryption alone does not eliminate the risk of data being replayed. State-changing endpoints need policies to reject/control early data along with appropriate anti-replay and idempotency mechanisms.

## 9. Lifecycle summary

1. For HTTPS over TCP, the **TCP handshake happens first**, followed by the **TLS handshake**, and only then is ordinary HTTP data sent over the verified connection.
2. TLS provides transport data protection and **endpoint authentication**; the client must verify the certificate chain, host identity via SAN, validity period, and applicable trust policies.
3. **Target IP, SNI, and the verified hostname** have different roles. DNS returning an IP cannot replace certificate identity checks.
4. **ALPN selects the application protocol**, such as `h2` or `http/1.1`; ALPN is distinct from TLS version negotiation and distinct from the `Accept` header of content negotiation.
5. **HTTP/2 over TLS still uses TCP** in the `h2` case; HTTP/3 uses QUIC/TLS 1.3 and has no TCP handshake.
6. **Not every request performs a new TLS handshake** because persistent connections/HTTP/2 multiplexing can reuse established connections. Resumption and 0-RTT are separate mechanisms with their own security characteristics.
7. When debugging, follow the order **DNS → TCP → TLS + certificate verification → ALPN → HTTP request/response**. Errors at each step need corresponding fixes; an HTTP status code only has meaning once the HTTP exchange layer is reached.

Mastering TLS, certificate validation, and ALPN helps you read HTTPS logs accurately, avoid confusing connection errors with application errors, and explain why two clients calling the same URL can end up using HTTP/1.1 or HTTP/2 differently.
