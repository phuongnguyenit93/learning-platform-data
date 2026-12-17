# Using OpenSSL s_client to Inspect TLS Negotiation

An application reporting "cannot establish a secure connection" does not reveal whether the fault lies in DNS, the network path, TCP, TLS version, certificate, mutual authentication, or HTTP behind it. `openssl s_client` actively acts as a **TLS client**, connecting to a specified address/port and displaying negotiation details: whether the server accepts connections, which protocol version and cipher suite were chosen, which certificate was sent, whether trust-chain/hostname verification succeeded, and whether the server requested a client certificate.

This lesson belongs to the **Diagnostic Toolkit** chapter of the **NETWORK_TROUBLESHOOTING** module. Its focus is placing `s_client` inside an evidence-based diagnostic workflow: describe symptoms and impact scope; separate DNS/IP/routing/TCP from TLS; record results accurately; correlate with `curl`, packet captures, and server logs; and change configuration only after validating a hypothesis. Examples use `example.com` or illustrative subdomains and documentation-reserved IPs; substitute resources you are authorized to test.

## 1. Objectives and Tool Limitations

After this lesson, you will be able to:

1. Run TLS checks with **SNI** and **hostname verification** configured properly, without confusing receiving a certificate with validating it successfully.
2. Interpret **TLS version, cipher suite, certificate chain, verification, ALPN**, and alert/error messages; recognize which fields are symptoms rather than full root causes.
3. Compare individual IP addresses, TLS 1.2 vs. TLS 1.3, single vs. multiple SNI names, trust stores, and mTLS to isolate faults.
4. Test **STARTTLS** and proxy-tunneled paths when they belong to the real connection flow.
5. Combine `s_client` findings with DNS, TCP, `curl`, packet captures, and server logs to distinguish TLS issues from network/HTTP issues.
6. Document reproducible tests and post-fix verification rather than disabling TLS verification as a workaround.

`s_client` is not a web browser: it does not exercise full application logic, does not necessarily share trust stores, proxy rules, or TLS settings with browsers or mobile apps, and a successful TLS handshake does not prove HTTP requests succeed. Standard `-connect` tests check **TLS over TCP**, not **HTTP/3 over QUIC/UDP**.

## 2. Where Does It Fit in the Connection Chain?

A visit to `https://app.example.com:443` typically involves:

~~~mermaid
flowchart TD
    A["DNS lookup: hostname -> IP address"] --> B["IP/routing: choose path and source IP"]
    B --> C["TCP: SYN -> SYN-ACK -> ACK"]
    C --> D["TLS: ClientHello, ServerHello, verification, Finished"]
    D --> E["HTTP request / HTTP response"]
    A -. "DNS failure" .-> X["Isolate at corresponding layer"]
    C -. "TCP timeout/reset" .-> X
    D -. "Alert / verification failure" .-> X
    E -. "4xx/5xx or wrong payload" .-> X
~~~

For example, when `s_client` prints "CONNECTED" (or a version-specific socket connection banner), that generally proves **TCP connectivity was established**, not that the TLS handshake completed. Conversely, "Verification: OK" with a valid TLS version/cipher confirms TLS verification **from OpenSSL's perspective under that command's flags**; it does not confirm business logic works.

### Looking Inside Negotiation

Conceptually, for TLS 1.3:

~~~text
Client                                         Server
  |-------------- TCP connect ----------------->|
  |<------------- TCP established ---------------|
  |-- ClientHello ------------------------------->|  SNI, supported versions,
  |                                               |  cipher suites, groups, ALPN...
  |<-- ServerHello -------------------------------|  Selected version/cipher/key share
  |<-- EncryptedExtensions, Certificate,         |
  |    CertificateVerify, Finished --------------|  Server certificate and authentication
  |-- Finished ---------------------------------->|  Client completes handshake
  |<========== TLS Application Data ============>|  Application data
~~~

This diagram is simplified: some handshakes request a client certificate (mTLS), use session resumption, or apply other extensions. TLS 1.2 has a different message sequence and key schedule than TLS 1.3; do not read a TLS 1.3 transcript as TLS 1.2. In TLS 1.3, most messages after ServerHello are encrypted, so intermediate packet captures may **not see payloads** that `s_client` inspects at the endpoint.

Corresponding questions:

| Phase | Evidence Needed | Meaning |
| --- | --- | --- |
| DNS | Resolved IP, resolver, A/AAAA | Are we testing the right IP and IP family? |
| TCP | Socket connects, times out, or is refused | Can we reach the listener? |
| TLS hello | Does server reply with ServerHello or alert? | Can both sides negotiate TLS? |
| Certificate | Certificate chain, SAN, issuer, validity dates | Do endpoint identity and trust chain match? |
| Negotiation | TLS version, cipher suite, group, ALPN | Did both sides agree on desired parameters? |
| Verification | CA and hostname check results | Is the peer trusted under test policy? |
| Application | HTTP response, request ID, upstream logs | Does the service actually serve requests properly? |

## 3. Preparing a Reproducible Test

Before running commands, record **test source**, timestamp and timezone, hostname, port, actual destination IP, active network/VPN/proxy, application behavior, and verbatim errors. If DNS returns multiple IPs or load-balancer nodes, record results per IP separately.

Check the installed OpenSSL version and supported flags:

~~~bash
openssl version -a
openssl s_client -help
~~~

Linux/macOS systems may ship OpenSSL or variants; Windows may install OpenSSL separately. Some flags and output formatting vary across versions. Before comparing two hosts, note `openssl version`, OS, trust store, and proxy policies. Do not conclude the server's TLS changed simply because two machines use different OpenSSL builds or CA bundles.

Assume the authorized test endpoint is `app.example.com:443`:

~~~bash
# Baseline TLS test; close stdin to avoid an interactive prompt waiting for input.
openssl s_client \
  -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error \
  -brief </dev/null
~~~

**Exact meaning of each parameter:**

- `-connect app.example.com:443`: where the tool opens TCP. Host DNS may determine which IP is chosen.
- `-servername app.example.com`: sets **SNI (Server Name Indication)** in ClientHello so the server/load balancer picks the right virtual host/certificate; specify it explicitly rather than relying on version defaults.
- `-verify_hostname app.example.com`: checks that the server certificate matches **the expected hostname** (normally via Subject Alternative Name, SAN).
- `-verify_return_error`: causes the command to fail when OpenSSL detects certificate chain/hostname verification errors instead of printing a warning and continuing; vital when using `s_client` as an automated check.
- `-brief`: prints a compact summary of handshake, version, cipher, and verification state; omit `-brief` or add options below when deep chain/alert inspection is needed.
- `</dev/null`: sends EOF to stdin in Bash-style shells so OpenSSL exits cleanly instead of waiting for user input; this is shell redirection, not an OpenSSL flag.

**Compatibility note:** in Windows PowerShell 5.1, `\` line continuation and `</dev/null` do not work like Bash. Write the command on **a single line** without redirection and press Ctrl+C after reading the output, or run inside Bash/WSL/Git Bash as appropriate. Never mistake a shell syntax error for a TLS error.

## 4. Reading Output: Separating Connect, Negotiation, and Verification

### 4.1. Successful Output (Illustrative)

Exact wording varies by OpenSSL version and endpoint configuration:

~~~text
CONNECTION ESTABLISHED
Protocol version: TLSv1.3
Ciphersuite: TLS_AES_256_GCM_SHA384
Peer certificate: CN = app.example.com
Hash used: SHA256
Signature type: RSA-PSS
Verification: OK
~~~

Interpretation:

1. A connection was established and the handshake completed under this tool's settings.
2. Both sides negotiated **TLS 1.3** and the listed cipher suite; this does not mean the server *only* supports TLS 1.3.
3. `Peer certificate` shows the certificate sent by the server; a `CN` value does not replace SAN/hostname verification.
4. `Verification: OK` is only valid within **the context of the verification flags and CA store used**. Without `-verify_hostname`, "verify OK" may mean **hostname matching was never checked**. If run behind a TLS-intercepting proxy trusted via an internal CA, verification succeeds against the proxy's certificate, not necessarily the origin server's.

### 4.2. Detailed Output

~~~bash
openssl s_client \
  -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error \
  -showcerts </dev/null
~~~

Look for these sections:

- `Certificate chain` / `-----BEGIN CERTIFICATE-----` blocks: the chain **sent by the peer**; the server does not always include the root CA. `-showcerts` alone does not prove a complete trusted path.
- `subject` / `issuer`: certificate identity and issuing authority; never rely on a recognizable issuer string alone as proof of trust.
- `Protocol`, `Cipher`, `Server Temp Key`: session and key-exchange parameters; output format differs between TLS 1.2 and TLS 1.3.
- `ALPN protocol`: application protocol chosen by the server if ALPN was negotiated.
- `Verify return code: 0 (ok)`: OpenSSL certificate validation passed; includes hostname only if explicitly requested via `-verify_hostname` (or equivalent).
- `SSL-Session` or `New/Reuse`: session details, which vary with TLS 1.3 session tickets/resumption; not an identity verification check.

Do not depend on fragile text scraping like matching `"Cipher is ..."` in scripts, because OpenSSL versions/providers format lines differently. Check **process exit code**, certificate fields, and transaction outcome; for automated checks, always pass `-verify_return_error` and inspect stderr on failure.

### 4.3. Extracting Leaf Certificate Metadata

The example below summarizes **the first certificate** returned by the peer. Run on Linux/macOS with shell pipelines:

~~~bash
openssl s_client \
  -connect app.example.com:443 \
  -servername app.example.com \
  -showcerts </dev/null 2>/dev/null |
openssl x509 -noout \
  -subject -issuer -dates -ext subjectAltName -fingerprint -sha256
~~~

This is **metadata inspection**, not a substitute for full TLS verification in Section 3: the pipeline deliberately silences `s_client` stderr, and `x509` parsing can succeed even when the TLS handshake failed. To prove certificate trust and hostname match, run `s_client` with `-verify_hostname` and `-verify_return_error` and check its exit status.

Key fields:

- `notBefore` / `notAfter`: validity window; skewed system clocks can also cause verification errors.
- `subjectAltName`: DNS names/IP addresses declared by the certificate; wildcards follow strict matching rules and do not match arbitrary subdomain depths.
- `issuer`: who signed the certificate; multiple intermediates may sit below the root.
- `SHA256 Fingerprint`: uniquely identifies the certificate when comparing nodes; does not prove CA trust or hostname validity.

Do not paste full certificate chains, private keys, or logs containing internal identifiers onto public forums without checking sharing policies.

## 5. SNI, Hostname, and Destination IP Are Three Distinct Variables

A common mistake when debugging HTTPS is connecting to an IP without SNI, receiving the server's default certificate, and falsely concluding all clients hit that error.

### 5.1. Connecting to a Specific IP While Verifying the Hostname

Suppose a hostname resolves to two IPs and node `192.0.2.40` is suspected:

~~~bash
openssl s_client \
  -connect 192.0.2.40:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error \
  -brief </dev/null
~~~

`192.0.2.0/24` is reserved for documentation; substitute an actual authorized target IP. This command separates three concepts:

| Element | Value | Role |
| --- | --- | --- |
| Connection IP | `192.0.2.40` | Selects the exact node/TCP path instead of letting DNS decide. |
| SNI | `app.example.com` | Tells the server which virtual host to serve. |
| Verified hostname | `app.example.com` | Checks DNS identity in the certificate returned by the server. |

If IP A succeeds while IP B fails under identical flags, compare **certificate fingerprint, chain, TLS version, cipher, SNI behavior, and node logs**. This isolates configuration differences by node, without automatically proving whether software, firewalls, or trust stores caused it.

### 5.2. When Hostname and IP Intentionally Differ

An app calls `api.example.com` using internal IP `10.20.30.40` via split-horizon DNS. On the server, the certificate normally lists `api.example.com` (not necessarily the IP). Thus run:

~~~bash
openssl s_client \
  -connect 10.20.30.40:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error </dev/null
~~~

Do not change `-verify_hostname` to an IP just because `-connect` uses an IP, unless you genuinely intend to verify an **IP SAN** in the certificate using the version-appropriate IP verification flag. For normal HTTPS, the expected identity is the URL hostname.

### 5.3. Common Pitfalls

- `-servername` **does not verify** hostname match; it is only the TLS extension telling the server which config to pick.
- `-verify_hostname` **does not choose** the target IP; it only validates the peer's expected name.
- Behind a TLS termination proxy, `s_client` inspects the certificate of whichever TLS terminator it actually talks to.
- A certificate with a "clean" CN can still fail due to missing/wrong SAN, expiration, or untrusted CA.
- Multiple DNS IPs may reflect geo-DNS, anycast, or load balancing; test from relevant vantage points and record exact IPs and timestamps. Do not assume the order of A/AAAA records matches the order applications connect.

## 6. Testing TLS Version, Cipher, and ALPN Compatibility

### 6.1. Explicitly Testing TLS 1.2 and TLS 1.3

Keep host/IP, SNI, and verification criteria identical:

~~~bash
# Force the test to use TLS 1.2 only.
openssl s_client -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error -tls1_2 -brief </dev/null

# Force the test to use TLS 1.3 only.
openssl s_client -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error -tls1_3 -brief </dev/null
~~~

Suppose TLS 1.3 succeeds while TLS 1.2 fails:

- The server may permit TLS 1.3 only; if clients require TLS 1.2 support, check published policy.
- TLS 1.2 may be failing due to cipher, signature algorithm, certificate type, load balancer policy, or middleboxes. Read alerts and logs before assuming "the server doesn't support TLS 1.2".
- If an older client fails while a newer client succeeds, inspect library versions, cryptography policies, and supported cipher suites.

Do not re-enable TLS 1.0/1.1 or weak ciphers in production just to "solve" legacy client errors. Evaluate upgrading the client or an approved compatibility plan after security review.

### 6.2. Cipher Suites by TLS Generation

OpenSSL builds allow restricting test ciphers:

~~~bash
# TLS 1.2 example: -cipher controls TLS 1.2 and earlier cipher lists.
openssl s_client -connect app.example.com:443 \
  -servername app.example.com -tls1_2 \
  -cipher 'ECDHE-RSA-AES128-GCM-SHA256' \
  -verify_hostname app.example.com -verify_return_error \
  -brief </dev/null

# TLS 1.3 example: -ciphersuites controls TLS 1.3 cipher suites.
openssl s_client -connect app.example.com:443 \
  -servername app.example.com -tls1_3 \
  -ciphersuites 'TLS_AES_128_GCM_SHA256' \
  -verify_hostname app.example.com -verify_return_error \
  -brief </dev/null
~~~

These two examples are **scoped compatibility probes**, not general recommended cipher policies. TLS 1.3 separates cipher suites from key exchange/signature mechanisms; `-cipher` does not filter TLS 1.3 cipher suites. In TLS 1.2, `ECDHE-RSA` depends on server capabilities and certificate key type (e.g., RSA vs. ECDSA); lack of support for a single suite does not prove weak security. Record verbatim errors and compare with real client/app requirements.

### 6.3. ALPN: TLS Succeeds Yet HTTP Can Still Be Incompatible

ALPN (*Application-Layer Protocol Negotiation*) lets both sides pick the application protocol over TLS, commonly `h2` or `http/1.1`:

~~~bash
openssl s_client -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com -verify_return_error \
  -alpn h2,http/1.1 </dev/null
~~~

Seeing `ALPN protocol: h2` means the server selected HTTP/2 for this test session. Seeing `No ALPN negotiated` or no ALPN line calls for checking whether the server enables ALPN and the client sent the right list. A TLS handshake can complete without ALPN, while **the application** enforces which HTTP protocol is allowed.

Never manually type `GET / HTTP/1.1` into a session that negotiated `h2`: HTTP/2 uses binary framing. To test full HTTP/2 or HTTP/1.1 exchanges, use `curl --http2`/`--http1.1` where supported and check HTTP status codes.

## 7. Certificates, Chains, CAs, and System Time

### 7.1. "Server Sent a Certificate" Differs from "Client Trusts the Certificate"

A server can send a syntactically valid leaf certificate that clients still reject because:

- No matching trust anchor (root CA) exists in the active trust store.
- An intermediate certificate is missing or sent out of order, preventing path construction.
- The certificate is expired, not yet valid, or the client clock is skewed.
- SAN does not match the expected hostname; SNI selected the wrong certificate.
- Key algorithm/size or key usage fails policy; revocation handling depends on client implementation.

Example output:

~~~text
verify error:num=20:unable to get local issuer certificate
...
Verify return code: 20 (unable to get local issuer certificate)
~~~

This is a **chain-building error** given the trust store and chain seen by OpenSSL; it may mean the server omitted an intermediate or the client lacks the root CA/trust config. You cannot conclude for certain the server is misconfigured from this line alone.

### 7.2. Testing with an Approved Internal CA

When a system uses a private CA, `-CAfile` points to the approved CA bundle for testing:

~~~bash
openssl s_client \
  -connect internal.example.com:443 \
  -servername internal.example.com \
  -verify_hostname internal.example.com \
  -verify_return_error \
  -CAfile /path/to/approved-ca-bundle.pem \
  -brief </dev/null
~~~

Only use CA bundles managed/verified by your organization. Passing `-CAfile` changes the trust chain relative to OS defaults or browsers; always document this condition in reports. Never blindly trust a server leaf certificate as a root CA just to clear an error, as doing so hides missing intermediates or broken trust models.

In test scripts, avoid checking output solely via `grep 'Verify return code: 0'`: not every failure prints the same line format. Verify the handshake, hostname parameters, chain, and exit code—especially remembering `-verify_return_error`.

### 7.3. OCSP Stapling Is Not Complete Revocation Verification

~~~bash
openssl s_client -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com -verify_return_error \
  -status </dev/null
~~~

`-status` asks the server for an **OCSP stapled response** if supported by config and protocol. No stapled response does not prove a certificate is revoked, and receiving one does not replace the application's full revocation policy. Separate "server did not staple" from "client failed revocation checking as configured".

## 8. mTLS: The Server Also Verifies the Client Certificate

In **mutual TLS (mTLS)**, the server generally asks the client to present a certificate and prove possession of its private key. Without an acceptable client cert, the server may reject the handshake or the app/proxy may reject the request, depending on implementation and TLS version.

Example when using an authorized test client certificate and key:

~~~bash
openssl s_client \
  -connect api.internal.example.com:443 \
  -servername api.internal.example.com \
  -verify_hostname api.internal.example.com \
  -verify_return_error \
  -CAfile /path/to/approved-ca-bundle.pem \
  -cert /secure/path/client-test.crt \
  -key /secure/path/client-test.key \
  -brief </dev/null
~~~

Separate the two verification directions:

| Verifying Party | What Is Checked? | Evidence |
| --- | --- | --- |
| Client/OpenSSL | Server certificate chain and hostname | `-verify_hostname`, `-verify_return_error`, verify output. |
| Server | Client certificate, CA, EKU/key usage, identity policy | TLS alert, server logs, client identity mapping, access result. |

Seeing `Acceptable client certificate CA names` lists CAs the server hints/accepts at the handshake layer, not necessarily the complete authorization policy. In TLS 1.3, alerts like `certificate required` suggest mTLS; correlate with **server logs** before concluding. A successful mTLS handshake also does not prove that client certificate is **authorized** to call a given API.

**Key protection:** never print private keys to screens/logs, never paste keys into tickets, and never substitute disabling peer verification. Files passed to `-key` must follow strict access controls; do not commit sample keys to source repos or attach pcaps containing secrets.

## 9. STARTTLS and Proxies: Not Every Port Starts with TLS

### 9.1. STARTTLS

Some protocols start in plaintext and upgrade to TLS after a STARTTLS command, such as SMTP submission on port 587:

~~~bash
openssl s_client \
  -starttls smtp \
  -connect mail.example.com:587 \
  -servername mail.example.com \
  -verify_hostname mail.example.com \
  -verify_return_error \
  -brief </dev/null
~~~

`-starttls smtp` makes OpenSSL perform the initial SMTP exchange before starting TLS. Calling `-connect mail.example.com:587` directly and sending ClientHello immediately can trigger `wrong version number` or disconnects because the peer expects an SMTP command. Similar mechanics apply to IMAP/LDAP/POP3 with their STARTTLS modes, depending on version/app support.

Receiving an SMTP banner does not prove TLS upgrade worked; separate **SMTP greeting/EHLO, STARTTLS acceptance, TLS handshake, certificate verification**. Never send real passwords over connections before confirming TLS and verification policies.

### 9.2. Proxy CONNECT, TLS Interception, and the True Endpoint

In corporate networks, clients may connect to an HTTP proxy, issue CONNECT, and tunnel TLS inside it, or the proxy may terminate TLS and issue replacement certificates. If your OpenSSL build supports `-proxy`:

~~~bash
openssl s_client \
  -proxy proxy.internal.example.com:3128 \
  -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error -brief </dev/null
~~~

For accurate conclusions, document:

- Whether the test went **direct** or **via proxy**; success on one path does not prove the other works.
- Whether the proxy required authentication; `407 Proxy Authentication Required` is a proxy negotiation failure, not a TLS alert from the origin server.
- Whether the presented certificate belongs to origin or a TLS-inspecting proxy. Managed devices trusting an enterprise CA may pass while unmanaged devices reject the proxy CA.
- CONNECT logs, proxy policies, upstream routes, and timeouts, if accessible.

Never install a proxy CA outside organizational processes. If an app uses a PAC file or proxy environment variables, `s_client` will not automatically follow them; explicitly mirror the real connection path.

## 10. Increasing Handshake Detail When Errors Are Unclear

Sometimes summary output is insufficient. You can enable state transitions or raw TLS message tracing:

~~~bash
# State transitions inside the TLS library.
openssl s_client -connect app.example.com:443 \
  -servername app.example.com -state </dev/null

# Handshake message details; verbose output, use selectively.
openssl s_client -connect app.example.com:443 \
  -servername app.example.com -msg </dev/null
~~~

`-state` pinpoints whether the handshake stalled around ClientHello, certificate processing, Finished, etc. `-msg` dumps low-level TLS messages and can be noisy. Exact state names and detail depend on OpenSSL version; do not blame the server solely from one printed line.

Common scenarios:

- **Only ClientHello sent, no TLS reply:** packets may be dropped outbound/inbound, the listener is non-TLS, a proxy/IDS dropped the flow, the server hung, or capture/logging is incomplete. Check two-ended TCP sequence captures and server logs.
- **TLS alert received after ClientHello:** the server or middlebox explicitly sent a TLS rejection; read the alert and policy rather than calling it generic "network loss".
- **Certificate received then verification failed:** focus on SAN, chain, trust store, expiration, and clock before editing routes/firewalls.
- **TLS handshake completes yet HTTP still fails:** move to HTTP endpoints, request headers, auth, upstream dependencies, and application logs.

Packet captures via `tcpdump` help distinguish outbound vs. return paths; keep in mind TLS 1.3 encrypts most handshake messages after ServerHello, so do not expect plaintext alerts/certificates on the wire. Do not share captures, `-msg` dumps, or logs containing identifiers, cookies, or tokens without internal policy approval.

## 11. Combining s_client with DNS, TCP, and HTTP to Isolate Faults

Run a narrow-to-broad sequence, always recording timestamps and source details.

### Step 1 — Confirm DNS and Target IP Being Tested

~~~bash
dig +time=2 +tries=1 app.example.com A
dig +time=2 +tries=1 app.example.com AAAA
~~~

DNS NXDOMAIN/SERVFAIL/timeout belongs to name resolution; a valid A record does not guarantee AAAA or the application's resolver works. If multiple IPs exist, repeat `s_client -connect IP:443 -servername HOST -verify_hostname HOST` per IP under investigation.

### Step 2 — Check TCP Before TLS

~~~bash
# Only tests opening the TCP port, does not test TLS.
nc -vz -w 3 app.example.com 443

# With appropriate permissions/tools, check local expected route.
ip route get 192.0.2.40
~~~

`nc` succeeding only confirms a TCP connection could open at test time. If TCP times out, `s_client` cannot complete TLS either; investigate routes/firewalls/endpoints first. `ip route get` shows the local routing decision, not the full path.

### Step 3 — Run Full Authenticated TLS Verification

~~~bash
openssl s_client -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error -brief </dev/null
~~~

Record TLS version/cipher, verification result, actual IP, timestamp, exit code, and error string. Repeat from at least one control source if the issue affects only one network/ISP.

### Step 4 — Test Real HTTP and Phase Timings

~~~bash
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  https://app.example.com/health
~~~

cURL's timing fields are **cumulative milestones from request start**; for instance, estimate the TLS phase via `time_appconnect - time_connect` on fresh HTTPS/TCP connections. Never add milestones together, and never attribute all of TTFB to the network. `http=000` only means no complete HTTP response was captured: check exit code and stderr.

If suspecting one specific IP:

~~~bash
curl --resolve app.example.com:443:192.0.2.40 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} total=%{time_total}s\n' \
  https://app.example.com/health
~~~

`--resolve` keeps the URL hostname intact for HTTP Host/SNI while pinning the IP; results still depend on proxies and network policies. Never use `curl -k` as a "fix" because it disables certificate checking.

### Step 5 — When Needed, Test Manual HTTP/1.1 Over the TLS Session

If the endpoint truly speaks HTTP/1.1 and you want to verify data passes over TLS to the server:

~~~bash
printf 'GET /health HTTP/1.1\r\nHost: app.example.com\r\nConnection: close\r\n\r\n' |
openssl s_client \
  -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error \
  -alpn http/1.1 -quiet
~~~

Inspect **both the TLS verification result and HTTP response**. `-quiet` suppresses much of the handshake output, so it does not replace detailed `-brief`/`-showcerts` runs. This is a bare request unsuitable for endpoints needing auth, HTTP/2 framing, complex redirects, or custom app headers. For functional checks, prefer `curl` or the real application client.

## 12. Common Errors and How to Cross-Check Them

Exact wording depends on OpenSSL version, OS, TCP stack, server, and alert origin; the table below points to **testable hypotheses**.

| Symptom in Test | Possible Causes | Next Evidence / Isolation |
| --- | --- | --- |
| `connect: Connection refused` / similar connect error | TCP port not listening, RST from endpoint or middlebox. | `nc`, firewall/host logs, listener on exact IP/port. |
| `Connection timed out` before TLS | Lost SYN/SYN-ACK, route/ACL, unresponsive service; possibly return path. | Two-ended TCP capture, routes, and firewall state. |
| `wrong version number` | Speaking TLS directly to a plaintext/STARTTLS service, proxy, or misconfigured endpoint/gateway. | Confirm port, protocol, STARTTLS/CONNECT, capture first bytes. |
| `tlsv1 alert protocol version` or similar alert | Peer rejects proposed protocol version/policy; sometimes middlebox sends alert. | Compare `-tls1_2` / `-tls1_3` vs. policy, server TLS logs. |
| `no shared cipher` / `handshake failure` | No overlapping cipher/signature/group, mTLS, wrong SNI, or policy mismatch. | Controlled version/cipher checks, SNI, server logs, and mTLS. |
| `unable to get local issuer certificate` | Chain/trust store cannot build a valid path. | `-showcerts`, CA bundle, intermediates, compare with real client. |
| `certificate has expired` / `not yet valid` | Certificate expiry or skewed system clock. | `notBefore/notAfter`, NTP/clock, certificates per node. |
| `hostname mismatch` / verify hostname failure | Wrong SAN, wrong SNI, hitting default virtual host, or TLS interception. | Compare URL hostname, `-servername`, `-verify_hostname`, SAN, and target IP. |
| `alert certificate required` / `bad certificate` | Server likely requires a client certificate or rejected the credential. | Test with valid authorized client cert, mTLS/server logs, client CA, EKU, validity. |
| `no peer certificate available` | Handshake did not reach peer certificate presentation; do not assume server lacks a cert. | Inspect alerts, tcpdump, and server logs to see where it stopped. |
| `unexpected eof while reading` / reset | Peer/middlebox closed connection unexpectedly before completion. | Capture RST/FIN, SNI, TLS version, idle timeout, server logs. |
| TLS verify OK yet HTTP 502/503/504 | Fault likely in proxy, upstream TCP/TLS, backend, or timeout. | `curl`, gateway upstream logs, request ID, backend traces. |

Classic examples: if the server supports TLS 1.3 only while the client sends TLS 1.2, the client may get a version/handshake failure alert. If the client sends the wrong SNI, the server may serve the default host's certificate and fail hostname verification. Two identical "HTTPS won't open" symptoms lead to **very different** investigations.

## 13. Three Evidence-Based Practice Cases

### Case A — HTTPS Fails on One IP of a Load-Balanced Pool

**Symptom:** using the same app, clients calling `app.example.com` intermittently get a certificate hostname mismatch. DNS returns two valid IPs. Many requests still succeed.

**Measurements:**

1. Record DNS responses and the actual IP used during failing attempts.
2. Run `s_client -connect <IP_A>:443 -servername app.example.com -verify_hostname app.example.com -verify_return_error` and repeat for IP B.
3. Omit `-brief`, use `-showcerts` and metadata to compare SAN/fingerprint per IP. Inspect per-node server/load balancer logs.

**Hypothetical evidence:** IP A serves a cert with SAN `app.example.com` and verifies OK; IP B serves SAN `legacy.example.com` and fails hostname verification. Both complete TCP.

**Bounded conclusion:** **intermittent failure tied to destination IP**, caused by certificate/SNI config on node B within test scope; not unresolved DNS or unreachable TCP. Update cert/virtual host config on node B per change process.

**Verification:** test all DNS IPs from affected networks using both `s_client` and `curl`; confirm valid certificate identity and working HTTP business operations.

### Case B — Host A Succeeds, Host B Fails with "unable to get local issuer"

**Symptom:** two machines on the same network test the same hostname/IP/SNI, TLS version, and cipher; Host A verifies OK while Host B fails issuer verification.

**Measurements:**

1. Compare `openssl version -a`, CA trust stores, and clocks across both machines.
2. Use `-showcerts` to record the chain sent to each machine; compare leaf and intermediate fingerprints.
3. Test the organization-approved CA bundle via `-CAfile` on Host B without disabling verification.
4. Check whether browsers/apps on Host B use a different trust store.

**Hypothetical evidence:** the server sends the exact same chain, yet Host B lacks the approved internal root CA; with the official CA bundle, `-verify_return_error -verify_hostname` succeeds.

**Conclusion:** discrepancy lies in Host B's trust store; no evidence to replace the server cert or change routes. Remediate by distributing the official CA via device management, not by manually trusting arbitrary certs.

**Verification:** after policy-compliant trust update, both `s_client` and apps on Host B verify cleanly; remove temporary test CA files.

### Case C — TLS Succeeds Yet the API Still Errors

**Symptom:** `s_client` verifies OK with TLS 1.3 and ALPN h2 on the gateway; users calling `/orders` receive HTTP 504 after ~10 seconds.

**Measurements:**

1. Run `curl` against the real endpoint, recording `time_connect`, `time_appconnect`, `time_starttransfer`, HTTP status, and request ID.
2. Pull gateway logs by request ID: upstream address, upstream connect/TLS times, timeout.
3. Check whether the gateway opens a **separate** connection to the backend and inspect that leg's TCP/TLS directly rather than inferring from client→gateway.
4. Correlate backend logs, connection pools, DB latency, and load state.

**Hypothetical evidence:** client→gateway TLS is healthy; the gateway timed out waiting for the upstream HTTP response because backend queues backed up. No abnormal TCP loss on the front leg.

**Conclusion:** client-to-gateway TLS **is not the observed failure point**; address the evidence-backed upstream bottleneck. A clean TLS handshake is not a blanket guarantee that "network and app are healthy".

**Verification:** after fixing the right layer, rerun the transaction and verify latency, HTTP 2xx codes, and backend logs under comparable load.

## 14. Standard On-Call Workflow

Follow this short sequence whenever handling an HTTPS/TLS failure:

1. **Capture context:** who is affected, from which network, to which hostname/port, start time, IPv4/IPv6, proxy/VPN, error rate, recent changes, and business impact.
2. **Confirm DNS/IP and TCP:** resolve A/AAAA, note actual IP, test port, routes, and TCP reachability. If TCP fails, stop speculating about certificates.
3. **Run verified baseline:** `s_client -connect ... -servername ... -verify_hostname ... -verify_return_error -brief`; record verbatim errors and exit code.
4. **Branch by output:** cert error → SAN/chain/CA/expiry/clock; alert/protocol → TLS version/cipher/SNI/mTLS; no reply → two-ended capture; handshake OK but app fails → HTTP/proxy/backend.
5. **Create controls:** same host across IP A/B; same IP from different networks; TLS 1.2 vs. TLS 1.3; direct vs. proxy; with/without test client cert; change **only one factor per test**.
6. **Isolate with logs/packets:** align timestamps, 5-tuples across NAT, source/destination, TLS alerts, server and gateway logs. When capturing packets, filter by protocol/host/time to minimize sensitive data.
7. **Fix and retest:** apply controlled changes, compare before/after under matching conditions; verify not only TLS but also HTTP and real transactions long enough to catch intermittent issues.

When failures are sporadic or load-dependent, a single passing `s_client` run is not enough. Measure repeatedly, log hostname/IP, and group results by backend node, source network, and load; avoid firing thousands of concurrent handshakes at production just to reproduce.

## 15. Test Report Template

~~~text
INCIDENT / SYMPTOM:
Timestamp, timezone, and observation window:
Test source (host, subnet, VPN/proxy/ISP):
OpenSSL version and platform:
Expected application hostname:
Actual IP / port and IP version:
Protocol (direct TLS vs. STARTTLS) / proxy path:

VERBATIM S_CLIENT COMMAND:
- -connect:
- -servername:
- -verify_hostname:
- -verify_return_error: yes/no
- CAfile/trust store:
- Forced or negotiated TLS version/cipher/ALPN:
- Client certificate used (DO NOT include private key):

RESULTS:
- TCP connect:
- ServerHello/TLS alert observed:
- Negotiated TLS version/cipher:
- Leaf certificate SAN/issuer/notAfter/fingerprint:
- Chain/intermediates sent by server:
- Verification result, exit code, and verbatim error:
- ALPN and client cert request (if any):
- HTTP response (verified via separate HTTP tool):

CONTROLS:
- IP A vs. IP B:
- Network A vs. Network B:
- TLS 1.2 vs. 1.3 / proxy vs. direct / mTLS:
- Gateway/server logs and trace/request ID:

EVIDENCE-BACKED CONCLUSION:
Verified hypothesis:
Remaining uncertainties:
Remediation action and rollback plan:
Post-fix verification results (TLS + HTTP + user group):
~~~

**Example strong conclusion:** "From client C at 09:20 UTC, TCP to IP B:443 succeeded, yet `s_client` with SNI and hostname `app.example.com` reported a SAN mismatch; IP A verified OK with the same CA store. Node B is serving an old host's certificate; fix TLS config on node B and retest both IPs." This cites conditions, data, and remediation target rather than saying "SSL broke".

## 16. Exercises and Guided Answers

**Exercise 1.** `s_client -connect 192.0.2.40:443 -brief` returns a certificate for `default.example.com`, while users access `app.example.com`. What flags must you add before concluding the server is wrong?

*Answer:* Add `-servername app.example.com` so the server picks the right virtual host and `-verify_hostname app.example.com -verify_return_error` to validate identity/trust; retest the same IP. Never treat the default certificate (returned without SNI) as representative of real application connections.

**Exercise 2.** An engineer claims "`Verify return code: 0 (ok)` proves HTTPS matches the domain name." Critique this.

*Answer:* Incomplete. `s_client` can report chain verification OK without checking the hostname if not instructed. Enable `-verify_hostname HOST`, `-verify_return_error`, and the proper CA trust store; HTTP/application behavior still requires separate testing.

**Exercise 3.** With `-tls1_3`, the handshake succeeds; `-tls1_2` triggers a protocol version alert. What should you do?

*Answer:* Note that the server accepts TLS 1.3 in this test and does not negotiate TLS 1.2 with current parameters. Check TLS policy and server logs to see whether TLS 1.2 is disabled or blocked by cipher/signature rules; verify client requirements. Never blindly enable weak TLS versions.

**Exercise 4.** SMTP submission runs on port 587; `openssl s_client -connect mail.example.com:587` prints `"wrong version number"`. What is the priority hypothesis?

*Answer:* The port likely begins with plaintext SMTP and requires STARTTLS. Retest with `-starttls smtp -servername mail.example.com -verify_hostname mail.example.com -verify_return_error`, observe the upgrade, and check mail server logs.

**Exercise 5.** An API requires mTLS; the client sends no certificate and gets a TLS alert. `s_client` already verified the server certificate OK. Does that mean the request should be accepted?

*Answer:* No. Verifying the server and the server authenticating/authorizing the client are **two distinct checks**. Test with an authorized client cert/key, correlate mTLS/server logs and API policies. Server verify OK does not equal client authn/authz success.

**Exercise 6.** `s_client` TLS 1.3 verifies OK to the gateway, yet HTTP `/checkout` gets 504. What are the next three steps?

*Answer:* (1) Use `curl` against the real transaction/endpoint and record timings, status, and request ID; (2) inspect gateway logs/traces and the gateway→upstream leg; (3) measure route/TCP/TLS/latency/backend queues where the timeout occurs. Do not swap gateway certificates without evidence linking them to the 504.

## Conclusion

`openssl s_client` is a sharp instrument for **observing and explicitly controlling TLS handshake parameters**. Its greatest diagnostic value comes from pairing `-connect`, `-servername`, `-verify_hostname`, and `-verify_return_error`, understanding trust stores, reading alerts, and correlating with application checks.

When reporting incidents, answer with evidence: **which IP was connected, with which SNI, which certificate was sent, which CA verified it, did TLS finish or where did it stall, and did the HTTP request succeed?** Complete answers move troubleshooting from guesswork to reproducible, verifiable isolation.
