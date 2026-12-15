# Reading HTTP Requests in Authorized Environments: From Packet Capture to Proper Evidence Interpretation

Within the **Packet Capture and Traffic Analysis** chapter of the **SECURITY_NETWORK_SECURITY** module, being able to read an **HTTP request** helps learners understand how applications communicate across networks, diagnose proxy/firewall faults, investigate incidents, and correlate authorized activity with network, application, and security logs. An HTTP request can contain **a method, request-target, HTTP version, header fields, and body**, though those components **do not automatically appear as readable text in every packet**.

Two principles run throughout this lesson:

1. **Collect and analyze only traffic you own or are explicitly authorized to monitor.** Labs use **localhost and synthetic data**; never sniff others' credentials, cookies, or request payloads.
2. **Separate direct observation from inference.** One TCP packet does not equal one HTTP request; a TLS ClientHello contains no HTTP URL/path; HTTP 200 sits in the response, not the request; and proxy logs often see more than passive network sensors.

**After this lesson, you will be able to:**

- Accurately read an **HTTP/1.1 request line, `Host`, headers, CRLF, message framing, and body**.
- Distinguish **Ethernet frame → IP packet → TCP segment → TCP byte stream → HTTP message**, understanding TCP reassembly and retransmissions.
- Use **`curl`, `tcpdump`, Wireshark, TShark, Zeek, and application/proxy logs** on authorized systems to correlate the same request.
- Explain the differences among **plaintext HTTP/1.1, HTTPS, HTTP/2, and HTTP/3**, as well as visibility limits without an authorized decryption point.
- Determine how **forward/reverse proxies, load balancers, NAT, WAFs, and service meshes** alter traffic and trust boundaries.
- Interpret **URI encoding, `Content-Length`, `Transfer-Encoding: chunked`, JSON, forms/multipart, compression, and keep-alive**.
- Set up a **loopback lab**, generate requests, and safely inspect PCAPs/logs with verification tests and troubleshooting.

Hostnames ending in `.example` and documentation-range addresses are illustrative fixtures; no real credentials or external services need to be contacted.

## 1. What Does "Authorized Environment" Mean?

**PCAPs can contain more data than expected**: URL query parameters, session IDs, `Cookie`s, `Authorization` headers, request bodies, API keys, or user data. Having access to a server **does not automatically grant permission** to record traffic from every user traversing that host.

| Context | Appropriate Practice | Boundaries to Maintain |
| --- | --- | --- |
| **localhost lab** | Self-created client/server, synthetic data | Loopback and lab ports only |
| **Organization-owned staging** | Ticket, owner, approved capture scope and duration | Do not pull out-of-scope production data |
| **Production troubleshooting** | Prefer redacted logs/metrics; narrow approved capture | RBAC, retention, evidence protection |
| **Third-party/SaaS** | Use partner-authorized APIs/logs via proper workflow | Never sniff or attempt to decrypt others' traffic |
| **Enterprise TAP/SPAN** | Authorized sensors with data governance | Never collect employee traffic outside approved scope |

### 1.1. Collection Minimization

- **Scope:** specify interface, IP/port, protocol, duration, and system owner.
- **Content:** use test data only; never use real passwords/tokens/cookies.
- **Storage:** PCAPs/logs protected with RBAC, encryption where needed, retention, and policy-driven cleanup.
- **Evidence:** record UTC timestamps, packet loss, capture filters, tool versions, and data sources.
- **Stop handling:** if out-of-scope sensitive data appears, never paste it into chats/tickets; handle per approved procedure.

### 1.2. Visibility Does Not Equal Permission to Exploit Data

Even when packet capture technically exposes plaintext HTTP, the data may belong to another user. The goal here is **reading protocol structure and verifying behavior in authorized systems**, not extracting personal information or reusing session credentials.

## 2. Which Layer Does an HTTP Request Reside In?

HTTP/1.1 runs over TCP as **an ordered byte stream**. TCP breaks the stream into segments, IP wraps them in packets, and the link layer transmits frames.

~~~mermaid
flowchart TD
    A["Application builds HTTP/1.1 request"] --> B["TCP byte stream"]
    B --> C["TCP segments and retransmissions"]
    C --> D["IP packets"]
    D --> E["Ethernet/Wi-Fi frames"]
    E --> F["Capture at host/TAP/SPAN"]
    F --> G["TCP reassembly and HTTP parser"]
    G --> H["One or more HTTP messages"]
~~~

**There is no 1:1 relationship** between a TCP packet and an HTTP request. One request can span multiple segments; one segment can hold bytes from multiple HTTP messages; and one TCP connection can serve multiple requests via keep-alive.

### 2.1. Requests and Responses Differ

~~~text
Client                                  HTTP server
  |                                         |
  |---- GET /health HTTP/1.1 -------------->|
  |     Host: 127.0.0.1:18080               |
  |                                         |
  |<--- HTTP/1.1 200 OK --------------------|
  |     Content-Type: text/plain            |
  |     Body: lab-ok                         |
~~~

A **request** describes the action the client asks for; a **response** reports the server's result. Confirming whether a request was actually processed requires checking **responses, application logs, and application semantics**, never the request line alone.

### 2.2. Protocols/Transports and Observable Content

| Protocol | Transport | Can Passive Packet Capture See HTTP Content? |
| --- | --- | --- |
| **HTTP/1.1 without TLS** | TCP | Yes, if capture retains full byte stream and reassembles cleanly |
| **HTTPS HTTP/1.1** | TLS/TCP | **No**, unless authorized decryption/termination exists |
| **Plaintext HTTP/2 (`h2c`) in lab** | TCP | Parseable via HTTP/2-aware tools; not HTTP/1.1 text |
| **HTTP/2 over TLS** | TLS/TCP | HTTP headers/bodies unreadable via standard passive capture |
| **HTTP/3** | QUIC/UDP with TLS 1.3 | HTTP requests unreadable from standard passive packets |

Ports **80/443/18080** are hints only and do not guarantee a parser can infer the protocol solely from port numbers.

## 3. Anatomy of an HTTP/1.1 Request

A typical HTTP/1.1 request contains a **request line**, **header fields**, a **blank line**, and an optional **body**.

~~~http
POST /api/check?source=lab HTTP/1.1
Host: 127.0.0.1:18080
User-Agent: curl/lab
Accept: */*
Content-Type: application/json
Content-Length: 15
X-Lab-Trace: read-http-007

{"event":"lab"}
~~~

This is a **human-readable display**. On the wire, HTTP/1.1 uses **CRLF** (carriage return + line feed) to end each header line, and **CRLF CRLF** to end the header section. The JSON body here is **15 ASCII bytes**.

### 3.1. Request Line

~~~text
POST /api/check?source=lab HTTP/1.1
^^^^ ^^^^^^^^^^^^^^^^^^^^^ ^^^^^^^^
 |            |                |
method   request-target  HTTP version
~~~

- **Method** indicates request semantics, such as `GET` or `POST`.
- **Request-target** here is the path and query string, excluding scheme/hostname.
- **HTTP version** specifies the HTTP/1.x version of this text message.

### 3.2. Header Fields

Fields such as **`Host`**, **`Content-Type`**, **`Content-Length`**, and **`X-Lab-Trace`** support routing, message framing, or tracing. HTTP header field names are **case-insensitive**, though server/proxy handling consistency still warrants verification.

### 3.3. Blank Line and Request Body

The blank line separates the **header section** from **message content**. `GET` typically omits a body while `POST`/`PUT`/`PATCH` typically carry one; however, **never assume the method alone dictates body presence**.

Content may be JSON, form data, multipart, compressed bytes, or binary; **`Content-Type`** declares the media type without proving the body is valid.

## 4. Request-Target Forms: Path vs. Full URL

HTTP/1.1 defines several key request-target forms:

| Form | Illustration | Context |
| --- | --- | --- |
| **origin-form** | `GET /items?page=1 HTTP/1.1` | Sent directly to origin server |
| **absolute-form** | `GET http://service.example/items HTTP/1.1` | Typically used with forward HTTP proxies |
| **authority-form** | `CONNECT service.example:443 HTTP/1.1` | Establishes an HTTP CONNECT tunnel |
| **asterisk-form** | `OPTIONS * HTTP/1.1` | Targets server itself per OPTIONS semantics |

### 4.1. Origin-Form and Host

~~~http
GET /catalog?lang=vi HTTP/1.1
Host: shop.example

~~~

A direct request normally carries the **path in the request line** and the **target authority in the `Host` header**. Searching only the request line for a hostname misses `Host`.

### 4.2. Absolute-Form Through a Forward Proxy

~~~http
GET http://service.example/catalog HTTP/1.1
Host: service.example

~~~

In a client-side capture, the **destination IP may be the proxy**, not the actual server for `service.example`. Separate the two network hops and proxy logs for attribution.

### 4.3. CONNECT Does Not Expose HTTP Paths Inside TLS

~~~http
CONNECT service.example:443 HTTP/1.1
Host: service.example:443

~~~

Once `CONNECT` succeeds, the client establishes **TLS inside the tunnel**. A passive sensor on client→proxy sees the `CONNECT` authority if unencrypted, yet **cannot read HTTPS paths/headers/bodies inside the tunnel**.

### 4.4. URL Encoding and Normalization

A raw path like **`/docs/report%20a.txt`** uses percent-encoding; query strings can include **percent-encoded UTF-8**, plus signs, or repeated keys. Always separate:

- **Raw request target** observed in the capture.
- **Decoded/normalized target** produced by a proxy, framework, or application.
- **Actual route/handler** selected after normalization.

Never overwrite raw URL evidence with a decoded path without preserving the original. When hops normalize differently, routing faults and security policy bypasses can occur.

## 5. HTTP Methods and Security Semantics

| Method | Typical Semantics | Interpretation Caveats |
| --- | --- | --- |
| **GET** | Retrieve representation | Safe per HTTP semantics, though flawed apps may trigger side effects |
| **HEAD** | Retrieve metadata like GET, no response content | Do not assume low byte count means failed request |
| **POST** | Submit data for resource processing | Not idempotent by default, nor proof object creation succeeded |
| **PUT** | Create/replace target resource state | Idempotent, though retries still generate logs/counters |
| **PATCH** | Apply partial modifications | Not idempotent by default |
| **DELETE** | Delete target resource per semantics | Idempotency does not imply the first call succeeded |
| **OPTIONS** | Query options/capabilities | May be CORS preflight, though not exclusively |
| **CONNECT** | Establish tunnel | Insufficient to inspect contents inside TLS tunnel |
| **TRACE** | Loopback diagnostics | Never test on out-of-scope servers; commonly restricted |

**Safe, idempotent, and cacheable** are distinct properties. Method is triage input, **not proof that a business operation succeeded**.

### 5.1. POST Does Not Prove Data Was Persisted

Seeing a `POST` to `/api/orders` in a capture could still end in a WAF block, HTTP 401/400/500, transaction rollback, or client disconnect. Stating "the order was created" requires **response status + appropriate app/DB transaction audits**.

### 5.2. Separating Application Retries from TCP Retransmissions

TCP can retransmit identical bytes due to missing ACKs while the application **never re-called the API**. Conversely, an HTTP client retry generates a **new request**. Distinguish them using TCP sequence numbers, stream boundaries, and application correlation IDs when available.

## 6. Key Headers When Reading Requests

| Header | Purpose | Caveats / Watch-Outs |
| --- | --- | --- |
| **`Host`** | HTTP/1.1 target authority | Client-supplied; server must validate |
| **`User-Agent`** | Client self-reported software | Not a trustworthy software identity |
| **`Accept`** | Desired response media types | Does not prove response matched |
| **`Accept-Encoding`** | Content codings accepted by client | Does not mean the request body is compressed |
| **`Content-Type`** | Media type of sent content | May mismatch actual body; requires validation |
| **`Content-Length`** | Content length in octets | Not total TCP packet size |
| **`Transfer-Encoding`** | HTTP/1.1 transfer coding | Requires understanding framing and parser alignment |
| **`Authorization`** | Credentials / auth scheme | **Secret**; never paste real values into reports |
| **`Cookie`** | State/session tokens | May contain credentials or PII |
| **`Origin`** | Browser-enforced origin | Does not replace authentication/authorization |
| **`Referer`** | Referring URI if sent | May be absent, truncated, or hold sensitive data |
| **`Forwarded` / `X-Forwarded-For`** | Proxy hops / client IP info | Requires trusted proxy chain; never trust raw client headers |
| **`X-Request-ID` / `traceparent`** | Request correlation | Client can inject arbitrary values; validate/normalize |
| **`Connection`** | HTTP/1.x connection control | Does not carry over unchanged to HTTP/2/3 |
| **`Upgrade`** | Protocol upgrade proposal | Does not mean the server accepted it |

### 6.1. Redacting Authorization and Cookie Values

~~~http
GET /profile HTTP/1.1
Host: app.example
Authorization: Bearer [REDACTED]
Cookie: session=[REDACTED]

~~~

In documentation, record only **header presence, scheme, and policy outcome**, never real tokens/cookies. `Authorization` or `Cookie` values grant access much like passwords.

### 6.2. `X-Forwarded-For` Is Not Automatically a Trusted Client IP

Seeing **`X-Forwarded-For: 192.0.2.60`** does not prove the real sender owns that IP. Verify **source socket IP**, trusted reverse-proxy peers, header overwrite/append rules, and **NAT mappings**.

### 6.3. CORS Preflight Is a Separate Request

~~~http
OPTIONS /api/inventory HTTP/1.1
Host: api.example
Origin: https://portal.example
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type

~~~

This is a browser **CORS preflight**, not the actual `POST` action the frontend intends to perform. CORS never replaces server-side authorization.

## 7. `Content-Length`, Chunked Encoding, JSON, Forms, and Multipart

### 7.1. `Content-Length` Counts Bytes

~~~http
POST /api/check HTTP/1.1
Host: 127.0.0.1:18080
Content-Type: application/json
Content-Length: 15

{"event":"lab"}
~~~

`Content-Length` counts content **octets**, not Unicode characters. In UTF-8, accented characters span multiple bytes. Rely on HTTP libraries to compute framing rather than calculating manually.

### 7.2. `Transfer-Encoding: chunked`

~~~http
POST /stream HTTP/1.1
Host: 127.0.0.1:18080
Transfer-Encoding: chunked
Content-Type: text/plain

4
test
3
123
0

~~~

On the wire, chunk-size lines, chunk data, and chunk boundaries use **CRLF** per spec; `4` and `3` are **hexadecimal chunk sizes**, `0` terminates chunks, optionally followed by trailers. Text dumps can obscure CRLFs; rely on parsers and raw bytes.

### 7.3. Ambiguous Framing Is a Critical Signal

When proxies and backends interpret **`Content-Length`/`Transfer-Encoding`** inconsistently, message boundaries diverge, enabling flaws like request smuggling. If anomalous duplicate lengths, conflicting headers, or parser disagreements appear:

- Preserve **sanitized raw request evidence** and parser logs per authorization.
- Never guess boundaries intuitively.
- Enforce **strict HTTP parsing**, rejecting ambiguous messages.
- Verify with **safe lab fixtures**, never sending exploit payloads to out-of-scope systems.

This lesson focuses on **reading structure and spotting anomalies**, not providing offensive request-smuggling payloads.

### 7.4. JSON, Form/Multipart, and Compression

Bodies may use **`application/json`**, **`application/x-www-form-urlencoded`**, **`multipart/form-data`** (parts, files, boundaries), binary, or compressed bytes. **`Content-Encoding: gzip`** is representation compression, distinct from **`Transfer-Encoding`** and **TLS encryption**.

If a plaintext dump looks "unreadable," check **compression, content type, encoding, framing, and TCP reassembly** before assuming TLS encryption.

## 8. TCP Reassembly: Why One Packet Is Not One Request

### 8.1. Segmented Request Example

~~~text
TCP stream client -> server:

Segment A: POST /api/check HTTP/1.1\r\nHost: 127.0.0.1:
Segment B: 18080\r\nContent-Length: 15\r\n\r\n{"event":
Segment C: "lab"}

Reassembled byte stream:
POST /api/check HTTP/1.1
Host: 127.0.0.1:18080
Content-Length: 15

{"event":"lab"}
~~~

Segment splits here are illustrative—**never assume TCP always splits at these exact offsets**. TCP segmentation depends on MSS, Nagle, TCP segmentation offload, congestion, retransmissions, and scheduling.

### 8.2. Logical Decoding Steps

1. Identify **transport** and flow via source/destination IPs, ports, protocol, and vantage.
2. Reconstruct the **client → server** stream via TCP sequence numbers.
3. Deduplicate **retransmissions and out-of-order segments** by byte range without double-counting.
4. Parse the **HTTP request line and header section** once sufficient bytes arrive.
5. Locate message body boundaries using **HTTP framing rules**.
6. Inspect subsequent requests on the same connection when **keep-alive/reuse** applies.
7. Correlate the **response direction** and app/proxy logs to determine outcomes.

### 8.3. Separating TCP Retransmissions from HTTP Retries

- **TCP retransmission:** transport resends identical byte ranges; does not generate a new business request.
- **HTTP retry:** client or proxy initiates a new request; may carry identical URI/body as a separate attempt.
- **Application transaction:** an operation handled by the server; may not equal HTTP attempt counts when retries/idempotency apply.

Counting every packet containing `POST` will **overcount** split or retransmitted headers and **miss** unreassembled requests.

### 8.4. Typical Reassembly Problems

| Symptom | Possibility | Required Evidence |
| --- | --- | --- |
| Only middle of request visible | Capture started midstream | TCP SYN, start time |
| Truncated header | Packet loss or snaplen too short | Captured vs. original length, drops |
| Request appears twice | Retransmission or HTTP retry | TCP seq/stream, request ID |
| HTTP not parsed | Traffic is TLS or non-standard port | TLS handshake, TCP payload, protocol decode |
| Incomplete body | Capture stopped early, missing segments, streaming | Reassembly diagnostics, end-of-message |
| Multiple requests in one stream | Keep-alive or pipelining | Message boundaries and response alignment |
| Server response missing | One-way capture / asymmetric route | Interface, return path, app logs |

### 8.5. TCP Stream ID Is Tool-Local Only

Wireshark/TShark assign **`tcp.stream`** to group packets inside one capture. That ID applies **only inside the open PCAP**, not across NAT, proxies, separate captures, or application transactions. Multi-hop investigations require **flow tuples + timestamps + NAT/proxy/app correlation IDs**.

## 9. Sensor Placement Changes What You Can Read

~~~mermaid
flowchart LR
    A["Client workstation"] --> T["TAP/SPAN on LAN"]
    T --> F["Firewall / NAT"]
    F --> P["Forward/reverse proxy"]
    P --> S["Backend HTTP server"]
    T -. "Client IP/transport" .-> L["Network PCAP"]
    F -. "Allow/deny + NAT translations" .-> N["Firewall/NAT logs"]
    P -. "HTTP context if terminated appropriately" .-> X["Proxy/WAF logs"]
    S -. "Route, user, application result" .-> Y["App logs"]
~~~

### 9.1. Pre-NAT and Post-NAT

Pre-NAT sensors see the host's **private source IP**. Post-NAT, many hosts share one **public source IP**. Never blame all requests from a public IP on one user; correlate **NAT mappings with timestamps and source ports**, alongside asset/identity evidence.

### 9.2. Before and After a Reverse Proxy

A client sends a request to a reverse proxy, which opens a new connection to the backend:

~~~text
Hop A:
  client:51530 -> reverse-proxy:443  (TLS session #1)

Hop B:
  reverse-proxy:41220 -> backend:8080 (plaintext HTTP in lab zone
                                    or TLS session #2 per architecture)
~~~

A sensor at **Hop A** cannot read the HTTPS request without authorized decryption. A sensor at **Hop B** can read plaintext HTTP if the backend leg runs unencrypted. Both belong to **one logical request**, yet carry **distinct 5-tuples, TCP streams, and TLS sessions**.

### 9.3. Forward Proxies and CONNECT

A forward proxy sees **absolute-form HTTP requests** or **CONNECT authorities**. When CONNECT merely tunnels TLS, the proxy **does not automatically see inner HTTP paths/bodies**. When enterprises deploy TLS termination/inspection, that introduces a **separate trust and data-handling boundary** requiring governance and attention to certificate pinning, mTLS, and privacy.

### 9.4. Service Meshes and Sidecars

Inside a mesh, one application request spans **workload proxy → gateway → backend** hops with separate mTLS. The source IP seen by the backend may be the sidecar/gateway rather than the client. For **workload identity**, consult mesh/authenticated proxy telemetry rather than binding identity mechanically to TCP source IPs.

### 9.5. Asymmetric Routing and One-Way Captures

When forward and return traffic take different routes, a sensor may capture requests without responses. Missing HTTP 200 in a capture **does not prove the server failed to reply**. Check **vantage, NIC mirroring, VLANs, VPC traffic mirrors, return paths, and packet drop counters**.

## 10. Localhost Lab: Generating HTTP Requests Without Internet Access

**Goal:** generate clear HTTP/1.1 requests on **`127.0.0.1:18080`**, capture packets on loopback, and compare **server logs, curl verbose output, TCP captures, and HTTP parsers**.

**Scope:** run solely on hosts/labs you are authorized to use. Never use real credentials, real user data, or third-party endpoints. Shell examples below target **Linux**; macOS normally uses **`lo0`**, while Windows requires selecting the **Npcap Loopback Adapter** and running **`curl.exe`** rather than the PowerShell alias.

### 10.1. Create a Minimal HTTP Server

Save the following as **`lab_http.py`** in **your own learning workspace**, not in the lesson data repository:

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "127.0.0.1"
PORT = 18080
MAX_BODY_BYTES = 1024


class LabHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def respond(self, code: int, message: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(message)))
        self.end_headers()
        self.wfile.write(message)

    def do_GET(self) -> None:
        # Log only test method/path, never Cookie/Authorization.
        print("LAB GET", self.path)
        self.respond(200, b"lab-ok")

    def do_POST(self) -> None:
        raw_length = self.headers.get("Content-Length")
        if raw_length is None or not raw_length.isdecimal():
            self.respond(411, b"content-length-required")
            return

        content_length = int(raw_length)
        if content_length > MAX_BODY_BYTES:
            self.respond(413, b"body-too-large")
            return

        payload = self.rfile.read(content_length)
        # Print only byte count, avoiding logging body/credentials to console.
        print("LAB POST", self.path, "body_bytes=", len(payload))
        self.respond(200, b"lab-ok")


if __name__ == "__main__":
    print(f"Listening only on http://{HOST}:{PORT}")
    ThreadingHTTPServer((HOST, PORT), LabHandler).serve_forever()
~~~

**Lab server limits:** supports only `GET` and `POST` with `Content-Length`, **does not handle chunked encoding**, lacks authentication/TLS, and must never run as a production server. It binds **`127.0.0.1`** to avoid exposing ports to LAN/Internet. This sample code was not executed while authoring the lesson; it is a **standalone learner exercise**.

### 10.2. Start the Server in Terminal A

~~~bash
python3 lab_http.py
~~~

Confirm the console prints **`Listening only on http://127.0.0.1:18080`**. If the port is occupied, pick another lab port and update capture and curl commands consistently.

### 10.3. Capture Loopback Packets in Terminal B

~~~bash
# Linux: capture bounded by interface/host/port.
# Stop with Ctrl+C immediately after running the lab requests.
sudo tcpdump -i lo -nn -s 0 -w lab-http.pcap \
  'tcp port 18080 and host 127.0.0.1'
~~~

**`-i lo`** selects Linux loopback; **`-nn`** skips name/port resolution; **`-s 0`** requests full snaplen; **`-w`** writes PCAP. Even lab PCAPs count as **sensitive files** if real credentials are accidentally sent.

Depending on OS, loopback captures may format or display bidirectional frames differently. Never conclude two HTTP requests occurred merely because capture frames appear duplicated.

### 10.4. Send a GET with curl in Terminal C

~~~bash
curl --http1.1 --noproxy '*' -v \
  -H 'X-Lab-Trace: read-http-007-get' \
  'http://127.0.0.1:18080/health?source=lab'
~~~

In **`curl -v`**, lines starting with **`>`** show request headers sent by curl, while **`<`** lines show response headers. Verbose output reflects the **client's perspective**, not a raw packet capture. Never use **`-v`** with real credentials and share the full output.

### 10.5. Send a JSON POST with `Content-Length`

~~~bash
curl --http1.1 --noproxy '*' -v \
  -H 'Content-Type: application/json' \
  -H 'X-Lab-Trace: read-http-007-post' \
  --data-binary '{"event":"lab"}' \
  'http://127.0.0.1:18080/api/check?source=lab'
~~~

**`--data-binary`** transmits exact JSON bytes. Curl selects `POST` automatically when given data without needing a manual override. In the lab server log you will see **`body_bytes=15`** without printing the body.

### 10.6. Stop Capture and Server

After both requests complete:

1. Stop **`tcpdump`** with Ctrl+C.
2. Stop the **lab server** with Ctrl+C.
3. Document **time, port, PCAP filename, and command/test ID**.
4. Never upload PCAPs to public services or chats without reviewing contents.
5. Delete files when finished or retain per policy.

**Expected result:** GET and POST hit loopback, the server returns **200** for both, PCAP holds the matching TCP packets, and the HTTP/1.1 parser reassembles request lines, headers, and body under complete capture conditions.

## 11. Reading the PCAP in Wireshark

### 11.1. Open the File and Pick the Right Protocol

Open **`lab-http.pcap`** in Wireshark. Because the server listens on port 18080, Wireshark may auto-detect HTTP or require **Decode As → HTTP** on that TCP stream.

Useful display filters:

~~~text
tcp.port == 18080
http.request
http.request.method == "POST"
http.host == "127.0.0.1:18080"
ip.addr == 127.0.0.1
~~~

**Display filters** filter already-captured packets; they **do not alter** recorded data. If an HTTP filter matches nothing, first check **`tcp.port == 18080`**, inspect actual payloads, reassembly, and Decode As before concluding no request exists.

### 11.2. Panes to Inspect

| Pane | What You See | Purpose |
| --- | --- | --- |
| **Packet List** | Frame number, timestamp, source/dest, protocol, summary | Locate requests and responses |
| **Packet Details** | Ethernet/IP/TCP/HTTP parsed fields | Verify method, Host, Content-Type, Content-Length |
| **Packet Bytes** | Hex and ASCII bytes | Inspect raw bytes and CRLFs; avoid copying secrets |
| **Follow TCP Stream** | Reassembled TCP bytes by direction | View message boundaries and requests/responses in one connection |
| **Expert Information** | Hints for malformed, retransmissions, handshakes | Guides investigation without replacing evidence |

### 11.3. Follow TCP Stream

Select a packet in the lab flow and choose **Follow → TCP Stream**. Wireshark color-codes client vs. server bytes; requests and responses appear in the same window.

**Do not confuse:**

- Reassembled TCP bytes with **a single packet**.
- A stream holding **multiple HTTP requests** with one transaction.
- Reassembly output holding real application data with evidence safe to share broadly.
- Encrypted TLS byte streams on TCP/443 with plaintext HTTP.

### 11.4. Checking Request/Response Association

In complete captures, GET/POST requests pair with responses by TCP stream, HTTP message ordering, or parser tracking. Still, **connection reuse, pipelining, proxy hops, incomplete captures, and HTTP/2 multiplexing** complicate association; never grab the nearest HTTP 200 frame and assume it answers the request under review.

## 12. Extracting Request Details from Lab PCAPs with TShark

TShark is the CLI counterpart using Wireshark dissectors. Examples read only **authorized lab capture files**.

### 12.1. Filter Requests and Fields

~~~bash
tshark -r lab-http.pcap \
  -Y 'http.request' \
  -T fields \
  -e frame.number \
  -e frame.time_epoch \
  -e tcp.stream \
  -e http.request.method \
  -e http.host \
  -e http.request.uri
~~~

With complete capture and parsing, you will see **GET** and **POST** along with Host/path. **`tcp.stream`** is only local to this PCAP file.

### 12.2. Extract Message Framing Details

~~~bash
tshark -r lab-http.pcap \
  -Y 'http.request' \
  -T fields \
  -e http.request.method \
  -e http.request.uri \
  -e http.content_length
~~~

A field may print blank because **no header existed**, the parser missed it, or the capture truncated it. Never interpret an empty value as "0" without verifying.

### 12.3. Isolate One TCP Stream

~~~bash
# Replace stream number with actual value observed in lab.
tshark -r lab-http.pcap -Y 'tcp.stream == 0'
~~~

For deeper details, export within the lab environment, **never pasting full bytes/cookies/tokens** into tickets. Proving a request usually needs only redacted **time, method, route template, Host, connection ID, and app response**.

### 12.4. Capture Filters Differ from Display Filters

| Type | Example | When Applied |
| --- | --- | --- |
| **BPF capture filter** | `tcp port 18080 and host 127.0.0.1` | Before/while `tcpdump` saves packets |
| **Wireshark/TShark display filter** | `http.request.method == "POST"` | After packets are captured and dissected |

**BPF filters** do not parse HTTP methods in payloads. Overly narrow capture filters drop packets needed for reassembly; display filters cannot recover them later.

## 13. Zeek HTTP Logs and Limitations Compared to PCAP

Zeek can parse plaintext HTTP and emit **`http.log`** events linked to connections by UID depending on version/config. An HTTP log typically provides **`method`, `host`, `uri`, `status_code`, `user_agent`, `request_body_len`**, and timestamp.

### 13.1. Normalized Record Example

~~~json
{
  "source": "zeek-http-normalized-demo",
  "connection_uid": "C-demo-http-007",
  "client_ip": "127.0.0.1",
  "server_ip": "127.0.0.1",
  "server_port": 18080,
  "method": "POST",
  "host": "127.0.0.1:18080",
  "uri": "/api/check?source=lab",
  "request_body_length": 15,
  "response_status": 200,
  "content_capture": "not_collected",
  "lab_test_id": "read-http-007"
}
~~~

This is an **illustrative pipeline schema**, not a guarantee that every Zeek version outputs identical field names. If Zeek outputs only **`conn.log`** without `http.log`, check **protocol detection, capture integrity, TLS, packet loss, and config** rather than assuming HTTP never occurred.

### 13.2. Is Logging Request Contents Mandatory?

No. An HTTP-aware sensor can parse method/path/status **without saving request bodies or `Authorization`/`Cookie` headers**. That aligns with **data minimization**, and application/endpoint audits often prove more reliable than PCAP for business investigations.

### 13.3. How Zeek, Suricata, Firewalls, and WAFs Differ

- **Zeek:** primarily network protocol metadata and programmatic analysis.
- **Suricata:** IDS/IPS, signature matching, EVE events, optionally logging HTTP/flow metadata.
- **Firewalls/NetFlow/IPFIX:** network 5-tuples, byte counters, allow/deny, NAT—usually **lacking** request lines/bodies.
- **WAFs/reverse proxies:** hold HTTP context **when** terminating/parsing the application layer.

Never expect a data source to answer questions outside the layer it observes.

## 14. Reading HTTP Requests from Application/Proxy Logs When Appropriate

In production, **application access logs** or **redacted reverse-proxy logs** are normally far better suited than full PCAP to answer "what was the URL/HTTP method/status of a legitimate request?".

### 14.1. Minimal Log Example

~~~json
{
  "event_time": "2026-11-28T07:20:00Z",
  "resource": "finance-api",
  "method": "POST",
  "route_template": "/api/check",
  "response_status": 200,
  "request_bytes": 15,
  "duration_ms": 12,
  "trusted_client_identity": "lab-test-user",
  "request_id": "req-demo-007",
  "request_body_logged": false,
  "secrets_redacted": true
}
~~~

This is a **hypothetical application schema**. Real production logs have different fields; never set **`secrets_redacted=true`** unless redaction is verified.

### 14.2. Prefer Route Templates Over Raw URLs

Raw URLs can expose **search text, emails, personal IDs, or tokens in query strings**. For KPIs and correlation, **route templates** like `/users/{id}` and request IDs usually suffice while lowering data-retention risk.

### 14.3. Limitations of Proxy Access Logs

Proxy logs may:

- Record requests only after **TLS termination**.
- Omit requests dropped upstream of the proxy.
- Record **upstream retries** as multiple backend attempts.
- Log client IPs from untrusted headers if misconfigured.
- Apply **sampling** or drop logs under overload.

To prove "all traffic goes through the proxy," check **direct network paths**, not just proxy logs.

## 15. HTTP Responses and Correlating with Requests

A typical HTTP/1.1 response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 6

lab-ok
~~~

**200** is the response status code. When interpreting:

| Status Family | General Meaning | Caution Required |
| --- | --- | --- |
| **1xx** | Informational/protocol control | `100 Continue` may precede the final response |
| **2xx** | Request processed successfully per semantics | Does not prove external downstream business jobs succeeded |
| **3xx** | Redirection/conditional action | One user action can trigger follow-up client requests |
| **4xx** | Client-side request/auth/framing error generally | For 401/403/404/429, pinpoint which hop generated status |
| **5xx** | Server/gateway/upstream failure | 502/503/504 can originate from proxy or backend |

### 15.1. `100 Continue` and Request Bodies

A client may send **`Expect: 100-continue`** so the server decides before the client transmits the body. Seeing a `100` response in a capture is **not the final outcome**. Locate the subsequent response and check whether the body was actually transmitted.

### 15.2. Redirect Chains

A `GET` receiving `301/302/307/308` prompts the client to issue another request to the resolved `Location`. **HTTP request counts do not equal user clicks**; browsers trigger preflights, redirects, subresource fetches, favicons, and telemetry.

### 15.3. Errors Can Originate at Multiple Layers

A reverse proxy returning **403** could originate from a WAF rule, a proxy `AuthorizationPolicy`, or the application itself. A **504** could be a gateway timeout before backend completion. Correlate **gateway request IDs, response source headers/logs, upstream statuses, and app logs** to pinpoint origin.

### 15.4. Do Not Substitute HTTP Status for Transaction Audits

For payments, privilege changes, or data deletion, **HTTP 200/201/204** proves only part of the exchange; an app might return success while an async job later fails. Final proof requires **business event logs + transaction ID + data-store audit**.

## 16. How Plaintext HTTP/1.1 Differs from HTTPS

**HTTPS** is HTTP protected by TLS (over TCP in standard cases; HTTP/3 uses QUIC and TLS 1.3). When analyzing a packet capture, the first question is not "which frame holds the HTTP request?", but **"at this capture point, is the HTTP message actually plaintext?"**.

### 16.1. Sensor Upstream of TLS Termination

~~~mermaid
flowchart LR
    C["Browser / API client"] -->|"TLS encrypted"| T["Passive TAP / NDR"]
    T -->|"TLS encrypted"| G["TLS terminating proxy / server"]
    G -->|"App request after decryption"| A["Application"]
    T -. "IP, port, timing, TLS handshake metadata" .-> N["Network analytics"]
    G -. "Selectively logged HTTP method/route/status" .-> L["Proxy/app logs"]
~~~

A TAP sensor can see **TCP flows, TLS ClientHellos, visible SNIs, packet sizes, and durations**, yet cannot read **HTTP methods, paths, cookies, or request bodies** of a proper HTTPS connection via PCAP alone.

### 16.2. TLS 1.2, TLS 1.3, and ECH

- TLS 1.2 full handshakes expose **some TLS metadata** and server certificates to passive sensors.
- TLS 1.3 encrypts most handshake messages after ServerHello, including **Certificate**, so never conclude "no certificate = server lacks a cert."
- **Encrypted ClientHello (ECH)** hides **`ClientHelloInner`** and real SNI hostnames; outer SNI may not match the application hostname.
- Handshake fields can be missing due to **resumption, midstream capture, packet loss, client omission, or parser limits**.
- Seeing zero plaintext HTTP in HTTPS is an **intended security property**, not a sniffer bug.

### 16.3. A Server Private Key Does Not Decrypt Every Session

In TLS 1.3 and key exchanges with **forward secrecy**, possessing the server certificate's private key **is normally insufficient** to passively decrypt captured sessions. Authorized lab setups may export **session secrets** for analysis tools, yet that is a privileged diagnostic mechanism, not a default packet capture capability.

### 16.4. When HTTP Method/Path Is Needed in Production

Prefer **TLS terminator/reverse proxy/WAF access logs or application audits**, where requests are already decrypted by architecture and can be sanitized. Never deploy unauthorized TLS interception or disable certificate verification just to read HTTP contents.

## 17. HTTP/2: Requests Exist Without Text Request Lines

HTTP/2 differs from HTTP/1.1 through **binary framing, multiplexed streams, and HPACK header compression**. An HTTP/2 request uses binary frames carrying headers such as **`:method`, `:scheme`, `:authority`, `:path`** and content frames, never literal text like **`GET /path HTTP/1.1`**.

### 17.1. Conceptual Model

~~~text
HTTP/1.1 (text form):
  GET /api/items HTTP/1.1
  Host: api.example

HTTP/2 (logical headers, not literal TCP text):
  :method    GET
  :scheme    https
  :authority api.example
  :path      /api/items
~~~

With HTTP/2 over TLS, **both header blocks and DATA frames are encrypted on the wire**. Even in `h2c` labs, an **HTTP/2-aware dissector** is required; grepping TCP payloads for `GET` is meaningless.

### 17.2. Streams and Multiplexing

- One TCP connection can carry **many concurrent HTTP/2 streams**.
- Wireshark's **`tcp.stream`** ID is **not the HTTP/2 stream ID**.
- Response matching must use **HTTP/2 stream IDs**, not mere frame order.
- **Header compression** alters wire bytes away from readable text headers.
- HTTP/2 header names are lowercase and apply distinct rules for connection-specific fields.

Never use TCP connection counts as HTTP/2 request counts.

### 17.3. HTTP/2 Through a Reverse Proxy

A front proxy may accept **HTTP/2 over TLS** and forward **plaintext HTTP/1.1** to a lab backend, or vice versa. Always record the **HTTP version per hop** rather than stating "the browser sent HTTP/1.1 GET" just because backend captures show text GETs.

### 17.4. Lab `h2c` Does Not Represent the Internet

Internal/test setups sometimes run **cleartext HTTP/2 (`h2c`)**, allowing parsers to read unencrypted HTTP/2 frames; never extrapolate that **Internet HTTP/2** runs plaintext. Document protocol and transport separately.

## 18. HTTP/3 and QUIC: Why TCP Follow Stream Is Insufficient

HTTP/3 uses **QUIC over UDP** with **QPACK** header compression. Filtering only **`tcp.port == 443`** or looking for request lines in TCP streams misses all HTTP/3 traffic.

### 18.1. What Passive Sensors Typically See

| Field | Observability | Limitations |
| --- | --- | --- |
| UDP source/destination IP/port | Visible at capture point | UDP/443 is not always QUIC |
| Packet size/timing | Visible | Does not reveal URLs or file contents |
| QUIC headers/version/connection IDs | Visible for exposed fields | CID is not user identity |
| QUIC Initial handshake | Parsers can extract some TLS ClientHello fields in QUIC v1 | ECH can still conceal inner SNI |
| HTTP/3 `:method`, `:path`, headers/body | Invisible via standard encrypted passive capture | Requires authorized endpoint/proxy/app telemetry |

### 18.2. HTTP/3 Multiplexing

HTTP/3 multiplexes request streams over one QUIC connection. **QUIC connection migration** can change IPs/ports while keeping the logical connection alive; request counts cannot be inferred from UDP 5-tuples.

### 18.3. QUIC Fallback

Clients may try QUIC/HTTP3 and fall back to HTTP/2 over TLS/TCP due to firewalls, server support, or network conditions. This can produce **multiple connection attempts for a single user action**, which is not proof of replays or scanning.

### 18.4. Choose the Right Evidence Source

For production HTTP/3 **methods/paths/statuses**, consult **authorized browser/endpoint, CDN/edge, reverse proxy, or app logs**, rather than expecting TShark to decrypt request bodies from a UDP capture.

## 19. Correlating Across NAT, Proxies, and Applications

One logical request can surface across multiple sources:

~~~text
User/client process
   |  request/trace ID (if emitted by app)
   v
Local host TCP flow
   |  client private IP, ephemeral port
   v
NAT / corporate proxy
   |  translated source or proxy egress IP/port
   v
Reverse proxy/WAF
   |  authenticated principal, route, policy decision
   v
Application
   |  app session and business transaction
   v
Database / service dependencies
~~~

### 19.1. A Provenance-Aware Data Contract

~~~json
{
  "event_id": "http-lab-demo-007",
  "event_time": "2026-11-28T07:30:00Z",
  "network_observation": {
    "capture_point": "loopback-lab",
    "source_ip": "127.0.0.1",
    "destination_ip": "127.0.0.1",
    "destination_port": 18080,
    "protocol": "TCP",
    "tcp_stream_local_id": 1,
    "complete_request_bytes": true
  },
  "http_observation": {
    "source_type": "http1_plaintext_parser",
    "method": "POST",
    "request_target": "/api/check?source=lab",
    "host": "127.0.0.1:18080",
    "content_type": "application/json",
    "content_length_bytes": 15,
    "body_stored": false
  },
  "app_observation": {
    "request_id": "read-http-007-post",
    "response_status": 200,
    "recorded_by": "authorized_lab_server"
  },
  "data_quality": "lab_only_complete"
}
~~~

This is an **illustrative schema**, not raw tool output. Fields like **`complete_request_bytes`, `response_status`, `recorded_by`** require parser/server evidence—never set `true` simply because one packet contained `POST`.

### 19.2. Correlation Keys

| Source | Correlation Key | Notes |
| --- | --- | --- |
| **PCAP/TCP** | 5-tuple + timestamp + capture-local stream ID | NAT/reuse/port shifts |
| **NAT/firewall** | Translated source/dest mapping and time | Many users share one public IP |
| **Proxy** | Proxy connection/transaction ID | HTTP/2 multiplexing and upstream retries |
| **App** | Request ID/trace ID, authenticated user, route | Client-supplied IDs can be spoofed unless normalized |
| **Service mesh** | Workload identity, trace context, and hop IDs | mTLS identity differs from end-user identity |
| **Database/business** | Transaction ID, committed action | Never infer transaction commits solely from HTTP status |

### 19.3. Clock Synchronization

Sensors, NATs, proxies, EDRs, applications, and DBs can exhibit **clock skew**. When correlating, record **UTC event time, ingest time, clock skew estimate, and time window**, avoiding joining two requests solely by shared source IP and close timestamps.

### 19.4. Request IDs Require Source Verification

A client-supplied `X-Request-ID` can be arbitrary. At shared trust boundaries, gateways should **validate, replace, or normalize** it per policy so a client cannot inject a duplicate ID matching someone else's transaction and confuse SIEM correlation.

### 19.5. NAT Does Not Prove Individual Identity

Seeing an HTTP request from a public IP does not reveal which person sent it. Correlate **device inventory, NAT mappings, authenticated proxy/app identities**, and time context; never attribute sensitive actions to an individual solely from a public IP.

## 20. Security Use Cases for Reading HTTP Requests

### 20.1. Investigating WAF Rules and False Positives

A WAF decides based on **method, path, headers, body size, and content type** where HTTP is readable. When a legitimate request is blocked, collect:

- Policy/rule ID and action.
- **Normalized route**, host, and method.
- Content volume, encoding, and parser errors.
- **Request ID** linking application and gateway.
- Client-facing error and response source/status.
- Evidence of **authorized account/test permission**, without raw credentials/bodies.

Never disable an entire WAF just to let one test pass; use a narrow exception with an owner/TTL and positive/negative regression tests.

### 20.2. Investigating Unexpected Methods/Paths

An endpoint normally receiving GET suddenly showing PUT/PATCH/DELETE or strange request-targets merits review. Still, bots, health checks, and developer tools also generate odd traffic. Correlate **app routes, authenticated principals, source environments, deployment changes, and response outcomes** before classifying.

### 20.3. Verifying Authentication and Authorization

A packet capture can show a plaintext HTTP request carrying an `Authorization` header, yet **cannot prove the token is valid or the user is authorized**. Consult **IdP/app auth logs and response/operation audits**. Never read or copy tokens during triage.

### 20.4. Inspecting Request Framing and Proxy/Backend Parsers

Discrepancies in how hops parse **`Host`, `Content-Length`, `Transfer-Encoding`, URL normalization, and duplicate headers** cause bugs and vulnerabilities. When spotted:

1. Record **request ID, timestamp, and sanitized request line/headers**.
2. Identify which hop accepted or rejected via policy logs.
3. Test with **harmless fixtures in staging**, never sending malformed exploits to out-of-scope systems.
4. Enforce strict validation/consistent parsing and run regression tests.

### 20.5. Spotting Secret Exposure via URLs

If access logs show **tokens/passwords/PII in query strings**, the root issue is application design, not just logging. Move secrets out of URLs/queries and apply **redaction, proper token handling, short TTLs, and rotation as needed**, rather than merely masking a column in dashboards.

### 20.6. Distinguishing Policy Enforcement from Traffic Telemetry

- **Passive IDS/NDR** detects anomalies and alerts on the wire.
- **IPS/WAF/proxies** block traffic when inline with enforced policies.
- **Application authz** decides what data a user may manipulate.

A "request observed" log does not mean the request was allowed; a "403" log does not prove a network firewall blocked at the IP layer.

## 21. Case Study 1: Wireshark Sees Zero GETs Even Though Browser Loads Page

### 21.1. Hypothetical Context

An authorized staff member investigates an internal app connection. The browser opens **`https://portal.example`** cleanly, yet applying display filter **`http.request`** in Wireshark on the client interface shows zero packets.

### 21.2. Hypotheses to Distinguish

| Hypothesis | Verification Data |
| --- | --- |
| Browser uses **HTTPS/TLS** | TCP 443 and TLS handshake; zero plaintext HTTP |
| Browser uses **HTTP/3/QUIC** | UDP 443, QUIC Initial/header parsing |
| Captured wrong interface | NIC, VPN tunnel, virtual adapter, routes |
| Capture started post-handshake | Start time, TCP SYN, packet chronology |
| BPF capture filter dropped packets | Filter on interface, expected 5-tuple |
| Intermediary proxy/agent | Proxy settings, CONNECT/TLS hops |
| HTTP dissector missed custom port | Protocol decoding and Wireshark configuration |

### 21.3. Resolution Workflow

1. Record **URL scheme, destination resolution, proxy settings, and time**.
2. Use basic network filters like **`tcp.port == 443`** or **`udp.port == 443`** within authorized scope.
3. Check for **TLS/QUIC** instead of forcing HTTP text decoding.
4. When method/path/status are needed, request redacted **reverse-proxy/application access logs** with request IDs.
5. Correlate app logs with network flows via **timestamps, proxy/NAT mappings, and correlation IDs**.
6. Never bypass TLS verification or collect real users' session secrets.

**Proper conclusion:** "Passive capture of a TLS/QUIC-protected connection does not expose plaintext HTTP requests"; not "the browser never sent HTTP."

## 22. Case Study 2: One POST Counted Twice Due to TCP Retransmission

### 22.1. Context

A custom script searches raw packets for **`POST /api/check`**. After a lab packet-loss event, a dashboard reports **two POSTs** on the same connection, while server logs record only **one request**.

### 22.2. Evidence

~~~text
Raw packet capture:
  seq 1000..1199 -> bytes containing request header/body
  seq 1000..1199 -> retransmission of same byte range

Reassembled TCP byte stream:
  one contiguous request message

Server application log:
  one request handled, one response recorded
~~~

This is an illustrative example, not a live capture from a specific host.

### 22.3. How to Distinguish

- Check **TCP sequence/ack numbers and retransmission analysis**.
- Use **Follow TCP Stream** or a reassembling protocol parser.
- Correlate **application request ID** and actual server-processed request counts.
- Check whether any **HTTP client retry** opened a **new request** on another stream.
- Never count raw packets containing `POST` as record-creation events.

### 22.4. Lesson

**Transport-layer retransmission does not equal application-layer retry.** Accurate request-level metrics require **byte-stream HTTP parsing**, deduplication, and app audits where needed.

## 23. Case Study 3: `X-Forwarded-For` Misleads Client Attribution

### 23.1. Context

An app behind a reverse proxy logs:

~~~text
remote_addr: 10.0.4.20     (proxy IP in example)
x_forwarded_for: 192.0.2.60
request: GET /admin HTTP/1.1
~~~

An analyst starts concluding the user at **`192.0.2.60`** accessed `/admin`. However, the client could have injected **`X-Forwarded-For`** before hitting the reverse proxy.

### 23.2. Mandatory Questions

1. Does the reverse proxy **strip/overwrite** untrusted forwarding headers from clients?
2. How many **trusted proxy hops** exist, and which proxy sets the verified source IP?
3. What is the **TCP peer** IP at the gateway?
4. Are there NAT/VPN source translations and time-aligned mappings?
5. Does the application log extract client IP from the **socket** or the header?
6. Is there independent **mTLS/SSO/authenticated app identity** supporting attribution?

### 23.3. Appropriate Output

Without a verified trusted proxy chain, write:

> Request appeared at reverse proxy with self-reported `X-Forwarded-For` as shown; real client IP is **unconfirmed**.

Proceed with attribution only when backed by LB/proxy/NAT/auth evidence—never from a client-controlled header alone.

### 23.4. Lesson

**A header is not trustworthy merely because an HTTP log printed it.** Distinguishing client-supplied from proxy-verified fields is core security architecture.

## 24. Case Study 4: Server Sees Truncated Body Despite `Content-Length`

### 24.1. Situation

A test app sends an HTTP/1.1 POST body; the proxy logs a malformed request and the server logs missing bytes. Operations sees **`Content-Length`** and assumes the entire body reached the server.

### 24.2. Possible Causes

- Capture **missed segments** or stopped early while the server actually received the body.
- Client **declared `Content-Length` yet disconnected before sending all bytes**.
- Proxy/body-size limits rejected/truncated the request per policy.
- Request carried both **`Transfer-Encoding`** and `Content-Length`, parsed inconsistently.
- **Chunked encoding** logged chunks separately and the analyst summed bytes incorrectly.
- **`Expect: 100-continue`** caused the client to withhold the body after an early reject.
- **`Content-Encoding`** kept compressed bytes unreadable as text even when received in full.

### 24.3. Investigation Steps

| Step | Evidence |
| --- | --- |
| Identify request ID/hop | Client logs, proxy transaction, backend request |
| Inspect byte stream | TCP reassembly, missing segments, completeness flags |
| Inspect HTTP framing | `Content-Length`, `Transfer-Encoding`, chunk boundaries |
| Inspect gateway policy | Request-body limits, timeouts, parser reject rules |
| Inspect app parser | Actual bytes read, error codes, request completion |
| Inspect response | `100 Continue`, 4xx/5xx, connection resets |
| Verify outcome | Controlled positive fixture and server logs without real bodies |

### 24.4. Lesson

**`Content-Length` is a framing declaration**, not proof the server received every byte. Check **actual bytes, transport, intermediary behavior, and application outcomes**.

## 25. Case Study 5: WAF Logs 403 While Application Reports No Request

### 25.1. Context

A user hits HTTP 403 on an API; WAF logs show method/path, while the backend app lacks any matching request ID. One team blames app authorization.

### 25.2. Possible Explanation

A WAF/reverse proxy can emit **403 directly at the edge** before routing upstream, due to:

- Source/identity/rate policies.
- Path/header/body validation.
- Bot or anomaly rules.
- CORS/configuration mismatches.
- Parser rejections.

When the WAF generates the reply, **the backend never receives the request**.

### 25.3. Proper Layer-Specific Investigation

1. Collect **gateway/WAF transaction ID**, policy rule, and timestamp.
2. Confirm whether 403 came from **WAF or backend** via logs/response sources.
3. Compare redacted **request method, normalized path, `Host`, content length, and client identity**.
4. Verify **policy alignment with roles/sources/app contracts**.
5. Use a **test identity and valid request fixture** in staging to confirm false positives.
6. If an exception is needed, apply a **narrow scope with owner, TTL, and negative test**, never disabling the whole WAF.

### 25.4. Lesson

An HTTP 403 in a client trace **does not prove the backend rejected the request**. Pinpoint the **exact hop that generated the response**.

## 26. Case Study 6: POST Upload Leaks Data Through Support PCAP

### 26.1. Situation

During a slow-upload incident over internal plaintext HTTP, an engineer takes a **full PCAP** on the server interface and shares the file with a large group to inspect. The PCAP holds **multipart form fields**, filenames, and real document data.

### 26.2. Problem

The issue extends beyond HTTP latency. Broadly sharing raw PCAPs creates a **new data exposure incident**:

- Multipart payloads contain **file bytes**.
- Queries/bodies contain **PII, tokens, session IDs**.
- Captures hold **unrelated concurrent requests**.
- Files linger past incident closure.
- Readers investigating framing inadvertently view full contents.

### 26.3. Proper Handling

1. Halt broad distribution and restrict access under the **incident/data-handling process**.
2. Prefer **request IDs, methods, route templates, body sizes, durations, retries, and statuses** over raw payloads.
3. When raw bytes are truly needed, bound **scope, approver, retention, encryption, and chain of custody**.
4. Sanitize artifacts before placing them in tickets/QA docs, ensuring zero real credentials or files remain.
5. Assess whether **rotation/incident notification** is required if sensitive data left authorized scope.
6. Afterward, reduce recurrence via **logging standards, packet capture SOPs, and training**.

### 26.4. Lesson

**Being able to read plaintext HTTP is a sensitive capability** that must be task-scoped; protecting request contents is part of network monitoring duty.

## 27. Measuring Capture Quality and HTTP Parser Reliability

A packet analyzer can display **seemingly valid requests with low confidence** if captures missed stream starts, dropped packets, or missed paths. Measure data source quality before turning it into security KPIs.

### 27.1. Useful Metrics

| Metric | What to Measure | Interpretation Risk |
| --- | --- | --- |
| **In-scope path coverage** | % of monitored paths with sensor/flow evidence | One online sensor does not cover every subnet |
| **Bidirectional capture coverage** | % of test flows with client→server and server→client | Missing responses don't prove silent servers |
| **Packet drop rate** | Sensor/interface drops/overruns where available | Missing counters do not mean 0 drops |
| **Full-stream observation** | % of eligible connections with complete handshake/stream start | Midstream cannot parse initial request |
| **HTTP decode rate** | % of eligible plaintext HTTP flows decoded by parser | Never count encrypted TLS as parser failure |
| **Request message completeness** | % of parsed requests with full headers and framing | Bodies may stream or be omitted for privacy |
| **Application correlation rate** | % of requests mapped to app request IDs | Client-supplied IDs can mislead |
| **Timestamp/clock quality** | Event-time skew and ingestion lag | Time drift produces false joins |
| **Schema/parser version coverage** | % of events tagging parser source/version | Upgrades change field semantics |
| **PII/credential redaction compliance** | % of logs meeting data-handling policies | Full payloads increase security risk |

### 27.2. Denominators Must Specify Traffic Types

For example:

\[
\text{HTTP/1.1 parse coverage} =
\frac{\text{plaintext HTTP/1.1 connections with sufficient data decoded by parser}}
{\text{eligible plaintext HTTP/1.1 connections observed}} \times 100\%
\]

This metric **excludes** HTTPS/HTTP2/HTTP3 where passive sensors are not designed to read plaintext. Report **`not observable by design`**, **`unsupported parser`**, and **`not captured`** separately.

### 27.3. Data Quality Has Multiple States

~~~text
observed_full_http_request
observed_partial_http_request
connection_observed_no_http_parse
encrypted_transport_no_plaintext
protocol_not_supported
capture_incomplete_or_asymmetric
not_in_instrumented_path
unknown
~~~

Never collapse all these states into **"the request never occurred."**

### 27.4. Confidence-Bounded Conclusions

An incident note might read:

> On sensor S1 during the specified UTC window, one plaintext HTTP/1.1 POST to `/api/check` was completely reassembled with valid body framing. Application logs sharing the same request ID confirm the server returned 200. These sources contain no evidence of downstream operations beyond app-log scope.

This beats "PCAP shows POST so data was saved" by specifying **source, hop, outcome, and limits**.

## 28. Runbook When Reading HTTP Requests for Incidents

### 28.1. Phase 1 — Define Question and Access Scope

Before capturing, document:

- **Question:** verify method/path? Where do 4xx/5xx originate? Body truncation? Proxy rewriting `Host`?
- **Resource owner** and incident time.
- Expected **source/destination/port/protocol**; IPv4/IPv6, VPN/NAT/proxy.
- **Legal/internal scope**: are plaintext headers/bodies authorized?
- Can **access logs or trace IDs** replace PCAP?
- If PCAP is needed: pick **capture point, filter, duration, storage, and retention**.

### 28.2. Phase 2 — Pinpoint Exact Hop and Protocol

~~~mermaid
flowchart TD
    A["Need to verify HTTP request"] --> B{"Valid app/proxy logs have enough detail?"}
    B -->|Yes| C["Use redacted logs + request ID"]
    B -->|No| D{"Authorized capture scope?"}
    D -->|No| E["Stop and request approval/scope"]
    D -->|Yes| F{"Plaintext HTTP at vantage?"}
    F -->|Yes| G["Narrow capture → TCP reassembly → HTTP parse"]
    F -->|No, HTTPS/HTTP2/3 encrypted| H["Use authorized endpoint/terminator logs"]
    G --> I["Correlate response/application outcome"]
    H --> I
    C --> I
~~~

### 28.3. Phase 3 — Collect Evidence Safely

1. Start capture **before reproduction** to catch connection start.
2. Enforce **host/port/interface/time bounds** and check counters.
3. Use a **test identity** and non-sensitive payloads.
4. Record **UTC timestamps and capture point**, tracking host clock skew.
5. Run requests from an authorized client, logging sanitized **`curl` request/response details**.
6. Inspect **message body size/framing** rather than saving raw payloads unnecessarily.
7. Stop capture immediately once sufficient evidence exists.

### 28.4. Phase 4 — Analyze and Confirm

| Question | Primary Source | Corroborating Source |
| --- | --- | --- |
| Did client send GET/POST? | Client logs / plaintext HTTP capture | Proxy/app logs |
| What were Host/path? | HTTP parser at plaintext hop | App routing logs |
| Was body complete? | TCP reassembly + HTTP framing | Server bytes-read/error logs |
| Where did 403 originate? | Proxy/WAF response event | Backend request absence / authz logs |
| Did server receive request? | Backend access logs | App traces/transactions |
| Which user/device sent it? | Authenticated proxy/app identity | NAT/EDR/IdP correlation |
| Was there a direct bypass? | Firewall/flow evidence | PEP/proxy/access inventory |
| Was request HTTP/2/3? | ALPN/proxy/browser/app logs | Protocol-aware parser/terminator evidence |

### 28.5. Phase 5 — Conclude and Clean Up

- Explicitly mark **observed / inferred / confirmed**, observation point, and quality caveats.
- Never paste **`Authorization`, `Cookie`, private user data, or API keys** into reports.
- Assign **owner and remediation** per finding plus revalidation evidence.
- Check whether out-of-scope **PCAPs/data dumps** were created and handle appropriately.
- Close labs/captures, purge temp data per retention, and never leave demo ports open long-term.

### 28.6. Incident Evidence Template

~~~text
Case ID / owner / UTC time window:
Approved resource and scope:
Network vantage / interface / capture filter:
Transport, IPs/ports, NAT/proxy hops:
Plaintext HTTP or TLS/QUIC:
Request method, target, Host (redacted if sensitive):
Header/body framing, completeness and parser version:
Response status and source hop:
Proxy transaction ID / app request ID:
Authenticated principal (source and confidence):
Packet drops / asymmetric path / unknowns:
Observed facts, hypotheses and confirmed application outcome:
Fix, positive/negative validation, rollback:
PCAP/log access controls and retention:
~~~

## 29. Lab Test Matrix for Reading HTTP Requests

All tests use **localhost or authorized staging**, bounded runs/packets, and zero real credentials. For `h2c`/HTTP3 and TLS variants, use servers supporting them; the Python server in Section 10 **handles plaintext HTTP/1.1 only**.

| Test | Scenario | Expected Evidence |
| --- | --- | --- |
| **P1 – HTTP/1.1 GET** | `curl` to localhost `/health` | Parser sees GET, Host, URI; server 200 |
| **P2 – HTTP/1.1 POST** | 15-byte JSON to `/api/check` | Parser sees POST, Content-Length=15, server reads 15 bytes |
| **P3 – Query encoding** | Path/query with synthetic percent-encoding | Raw request target preserved, normalized path noted separately |
| **P4 – Keep-alive** | Two valid requests on one test connection | Two HTTP messages, one TCP stream if client reuses |
| **P5 – Header case-insensitivity** | `Host` vs. `host` in lab | Parser handles identical field semantics |
| **P6 – Separate response** | GET request returns 200 | Status resides in response, not request |
| **P7 – TCP segmentation** | Lab splits header/body across segments | Reassembly reconstructs one request |
| **P8 – TCP retransmission** | Controlled loss/retransmission in lab | Does not double HTTP request count |
| **N1 – Partial capture** | Intentional midstream capture | Parser marks incomplete; does not fabricate request |
| **N2 – Capture truncation** | Low lab snaplen | Missing fields/body flagged with quality warning |
| **N3 – Wrong interface/filter** | Capture wrong loopback/port in lab | Flow absent; verify vantage before concluding |
| **N4 – TLS encrypted** | Owned HTTPS lab endpoint | Passive capture cannot read HTTP method/path/body |
| **P9 – Authorized TLS termination** | Lab reverse proxy with access logs | Proxy logs HTTP details; upstream passive stays encrypted |
| **P10 – HTTP/2 capable lab** | Supporting h2/h2c server and client | Request uses pseudo-headers/streams, not HTTP/1.1 text lines |
| **P11 – HTTP/3 capable lab** | QUIC/HTTP3-capable endpoints | UDP/QUIC observed; HTTP request unreadable passively |
| **P12 – CONNECT** | Organization-owned forward proxy test | CONNECT authority visible on HTTP hop; inner HTTPS hidden |
| **N5 – Untrusted XFF** | Test client sends spoofed `X-Forwarded-For` | Gateway/app rejects IP outside trusted chain |
| **N6 – `Content-Length` mismatch** | Safe invalid-body fixture in staging | Parser/server rejects or handles consistently per policy |
| **P13 – `100 Continue`** | Supporting owned client/server | `100` interim and final response distinguished |
| **P14 – Multipart test** | Dummy files/test fields | Multipart parser handles boundaries; PCAP protected |
| **P15 – Compression** | Synthetic gzip payload to supporting lab endpoint | `Content-Encoding` explains body bytes |
| **P16 – Proxy/WAF deny** | Controlled policy deny in staging | Proxy 403 has transaction ID; backend may see nothing |
| **N7 – Data protection** | Recognizable dummy token/cookie | Logs/reports mask token; raw captures handled per policy |
| **P17 – NAT correlation** | Two test clients behind known NAT | Shared public IP not assigned to one user |
| **F1 – Sensor outage** | Controlled collector failure | Monitoring flags lost coverage, not "0 traffic" |

### 29.1. Positive Controls Are Mandatory

If a negative test fails to connect, the cause could be **app down, broken DNS, or broken routing**, not firewall/authorization. Run a **concurrent positive control** proving the resource is healthy and **the deny event came from the intended enforcement point**.

### 29.2. Test Passes Carry Exact Scope

Reporting "P1–P17 all PASS" does not prove production is invulnerable. It proves **the selected suite passed in the defined environment, config, and window**. Revalidate whenever apps, parsers, proxy routes, or policies change.

### 29.3. Record Parser Version and Source

TShark/Wireshark, Zeek, Suricata, proxies, and application logs have **different schemas/capabilities**. Standard test records document **tool version, protocol, capture point, IP/port, request ID, privacy handling, and unobservable fields**.

## 30. Governing HTTP Contents, PCAPs, and Evidence

### 30.1. Plaintext HTTP Can Expose Secrets in the Request Line

Not just `Authorization`/`Cookie`, **query strings** can also carry API tokens, personal IDs, password-reset links, or transaction codes. Therefore:

- Avoid logging raw URLs broadly when **route templates** suffice.
- Avoid printing **bodies** to console or SIEM when merely checking latency.
- Use **request IDs**, methods, sanitized paths, content types/lengths, statuses, and timestamps.
- For genuine content investigations, enforce **least-privilege task access**, strict retention, and encrypted/controlled storage.

### 30.2. A PCAP Rarely Contains Only the Target Request

With broad capture filters, files capture requests from **multiple unrelated users or systems**. When unsure, never drop raw PCAPs into team chats. Share **sanitized summaries** or have authorized personnel inspect the original per workflow.

### 30.3. Separating Capture, Analysis, and Release Privileges

| Capability | Required Controls |
| --- | --- |
| **Capture packets** | Authorized source/network, ticket, and bounded scope |
| **Read contents** | Data classification, approved analyst role |
| **Decrypt TLS** | Authorized points/keys, dedicated TLS/PKI/Privacy approval |
| **Publish reports** | Redaction, provenance, confidence, approved recipients |
| **Store PCAPs/key material** | Encryption, RBAC, audit, retention, deletion |
| **Share with vendors** | Contract, DPA/approval, field minimization |

### 30.4. Technical Evidence Must Preserve Provenance

Record **original file hash/integrity metadata**, source, filter, sensor ID, timestamps, and parser version per procedure. When generating slices or sanitized PCAPs, separate **originals** from **reporting copies**—never silently alter originals.

### 30.5. Never Treat Decryption as a Universal Fix

Enabling TLS inspection can break **certificate pinning, mTLS, and HTTP/2/3 compatibility**, add latency, and create plaintext retention risks. When you only need **method/path/status** for organization-owned apps, **redacted server-side access logs** carry lower risk and higher reliability than blanket inspection.

## 31. Common Mistakes

1. **"One packet holds an entire HTTP request."** Requests are built over TCP byte streams.
2. **"HTTP requests and HTTP responses are the same thing."** Requests carry method/target; responses carry status.
3. **"Seeing POST means the transaction succeeded."** Verify the response and application audit.
4. **"Every HTTP request line looks like `GET /path HTTP/1.1`."** HTTP/2/3 use binary frames and pseudo-headers.
5. **"TCP port 80 is always HTTP."** Ports do not prove protocols.
6. **"TCP/443 always holds readable HTTP bodies."** HTTPS encrypts application content.
7. **"Wireshark shows no `http.request`, so there was no HTTP."** Could be TLS/QUIC, wrong capture, or missing parser.
8. **"HTTP/3 rides inside TCP streams."** HTTP/3 runs over QUIC/UDP.
9. **"Since QUIC Initial is readable, HTTP/3 paths are readable too."** HTTP contents remain protected.
10. **"ClientHello SNI proves a specific HTTP URL."** SNI is not path/query/body.
11. **"Server TLS private keys decrypt any TLS 1.3 PCAP."** Forward secrecy invalidates this.
12. **"`Content-Length` is character count or total packet bytes."** It counts content octets per framing.
13. **"Every POST uses `Content-Length`."** Chunked/other framing applies too.
14. **"The body begins right after the first header."** Bodies follow the header terminator `CRLF CRLF`.
15. **"A blank line means a body always exists."** Requests can have empty content.
16. **"GET never carries message content."** Do not make absolute rules solely from method; GET body semantics are undefined/unusual.
17. **"`Content-Type` guarantees valid data format."** It is client-supplied; parsers must validate.
18. **"`Content-Encoding: gzip` is TLS encryption."** Compression and transport encryption are separate layers.
19. **"Chunk sizes are decimal."** In HTTP/1.1 chunked encoding, sizes are hexadecimal.
20. **"`Content-Length` and `Transfer-Encoding` never need review."** Parser disagreements create ambiguity.
21. **"A retransmitted segment is a new HTTP request."** TCP retransmission only resends bytes.
22. **"One TCP connection equals one HTTP request."** Keep-alive and pipelining/multiplexing break that 1:1 link.
23. **"TCP stream ID is a global transaction ID."** It is local to one capture file.
24. **"HTTP 200 sits in the request."** `200` belongs to the response.
25. **"HTTP 403 always comes from the backend."** Proxies, WAFs, or gateways also return 403.
26. **"Seeing `100 Continue` means the operation finished."** It is an interim response.
27. **"GET 301 then GET 200 means the user clicked twice."** Redirects trigger follow-up requests.
28. **"`Host` and `X-Forwarded-For` prove identity."** Clients can spoof both values.
29. **"Forward proxy destination IP is always the app server IP."** It may be the proxy hop.
30. **"`CONNECT` reveals URLs inside an HTTPS tunnel."** Normally only authority/tunnel setup is visible.
31. **"Same NAT IP means the same person."** Many clients share one source IP.
32. **"Missing response in PCAP means server never replied."** Captures can be one-directional.
33. **"Reading payload in Packet Bytes is easier than Follow TCP Stream."** Segmentation and retransmissions distort single packets.
34. **"Display filters can recover uncaptured packets."** They only filter already-captured packets.
35. **"BPF capture filters can filter by `http.request.method`."** Standard BPF does not parse HTTP methods like display filters.
36. **"HTTP/2 `Connection` headers work identically to HTTP/1.1."** HTTP/2 imposes strict rules banning connection-specific headers.
37. **"Every Zeek `http.log` records bodies and credentials."** Configs/schemas often log metadata only.
38. **"NetFlow/IPFIX equals detailed PCAP."** Flow aggregation differs from packet-level capture.
39. **"No app log means the request never hit the server."** Log sampling, ingestion delay, or another hop may explain it.
40. **"Client-supplied request IDs are unforgeable proof."** Enforce normalization and trust boundaries.
41. **"Wider captures are always better."** Pulls out-of-scope data, raising privacy/retention risk.
42. **"Encrypted PCAPs aren't sensitive."** Metadata, DNS, and out-of-band session keys remain sensitive.
43. **"Sharing `curl -v` logs containing real tokens is harmless."** Verbose output leaks secrets.
44. **"Having decryption capability means authorization to read contents."** Technical capability differs from authorization.
45. **"A valid HTTP request means an authorized request."** App and gateway authentication/authorization govern access.
46. **"No positive control is needed when a negative test times out."** Timeout may stem from app outage rather than policy.
47. **"One passing parser test proves all production traffic is monitored."** Requires coverage/quality/unknown tracking across all protocols.
48. **"TLS inspection is always good for every app."** Conflicts with mTLS, pinning, privacy, and availability.

## 32. Practice Exercises and Suggested Answers

### Exercise 1 — Reading a Request Line

Given:

~~~http
GET /reports?month=11&format=json HTTP/1.1
Host: portal.example
Accept: application/json

~~~

**Questions:** What is the method? What is the request-target? Where is the Host? Is an HTTP status present here?

**Hint:** method **`GET`**; target **`/reports?month=11&format=json`**; authority in **`Host`**; no response is shown so **no status exists**.

### Exercise 2 — Body Length

A lab POST has:

~~~http
POST /api/check HTTP/1.1
Host: 127.0.0.1:18080
Content-Type: application/json
Content-Length: 15

{"event":"lab"}
~~~

**Questions:** What does 15 count? Does it include headers? If a UTF-8 body contains accented Vietnamese characters, can you count character count instead?

**Hint:** `Content-Length` counts **content octets**, excluding headers; in UTF-8, single characters can occupy multiple bytes.

### Exercise 3 — Separating Request and Response

Wireshark displays **`POST /api/check HTTP/1.1`**, followed by **`HTTP/1.1 403 Forbidden`**. Can you conclude the backend denied it for missing permissions?

**Hint:** not yet. The status could come from a WAF, proxy, or backend; check **proxy transaction logs + app logs + policy reason**.

### Exercise 4 — CONNECT and HTTPS

A forward proxy log shows the client sent **`CONNECT api.partner.example:443`**. An analyst concludes the client POSTed to **`/payments/transfer`**.

**Hint:** conclusion goes beyond evidence. `CONNECT` shows the tunnel authority; **HTTP paths inside TLS** are invisible unless the proxy terminates TLS or authorized app logs exist.

### Exercise 5 — TCP Retransmission

A PCAP shows two TCP segments with the **same sequence byte range** and identical request start. The server logs one request.

**Hint:** likely a transport retransmission of identical bytes; use TCP reassembly and server logs rather than counting packets as HTTP requests.

### Exercise 6 — Header Trust

Server access logs record `X-Forwarded-For` **`192.0.2.30`**, while the server's TCP peer is **`10.0.1.5`**. Can you immediately confirm the client IP is `192.0.2.30`?

**Hint:** not yet. Verify **trusted proxies, NAT mappings, overwrite policies**, and authenticated identity. Headers can be spoofed by clients.

### Exercise 7 — Chunked

In HTTP/1.1, a chunk-size line shows **`A`** followed by 10 bytes of content. Is anything wrong?

**Hint:** hex **`A`** equals decimal **`10`**, matching chunk-size semantics. Still check **CRLF/chunk boundaries** and subsequent chunks.

### Exercise 8 — No HTTP Visible Over HTTPS

A sensor sees a TCP handshake and TLS 1.3 ClientHello to a server, yet zero HTTP methods/paths. Should you mark "HTTP parser failed"?

**Hint:** no; when passive sensors lack decryption, request content is protected **by design**. Use authorized **proxy/app logs** or lab HTTPS endpoint diagnostics if needed.

### Exercise 9 — HTTP/2 and Request Count

One `h2` connection carries 12 application requests multiplexed into HTTP/2 streams. A dashboard shows only 1 TCP connection.

**Hint:** TCP connection count **does not equal HTTP request count**; measure HTTP/2 streams/requests in parsers or application logs.

### Exercise 10 — Designing an Auditable Lab

Propose steps to measure a lab app using HTTP/1.1 GET and POST:

1. Select interface/port and **bind only `127.0.0.1`**.
2. Build a server avoiding logging raw bodies/tokens and test with `curl`.
3. Capture narrowly with `tcpdump`; record source/destination and timestamps.
4. Inspect with Wireshark, **Follow TCP Stream**, and TShark.
5. Separate headers, body, responses, and TCP retransmissions.
6. Correlate with app logs via a lab-controlled **`X-Lab-Trace`**.
7. Present **observed, inferred, unknown**.
8. Stop captures, redact sensitive content, and clean up lab files.

**Hint:** focus on proving **the exact same request from client→packet→server response**, instead of capturing unrelated traffic.

### Exercise 11 — Framing Error Needing Investigation

A proxy logs "request framing invalid," and the app has zero request logs. A text dump shows conflicting **`Content-Length` and `Transfer-Encoding`** markers.

**Hint:** preserve sanitized raw evidence, check proxy parser/rejection logs, verify capture completeness, and use a **safe staging fixture** to verify strict parsing—never send exploit payloads to production.

### Exercise 12 — Choosing Evidence Sources

The SOC needs to verify whether an account modified **admin privileges** in an app over HTTPS. Passive PCAP shows only TLS handshakes/bytes and destination IP.

**Hint:** use **application authorization/operation audits**, proxy/gateway request IDs, and identity events; PCAP supports only network path/timing. Never claim privileges changed from encrypted traffic volume.

## 33. Safe HTTP Request Reading Checklist

| Question | Expected Evidence / Outcome |
| --- | --- |
| Authorized to collect and analyze this resource? | Ticket, owner, scope/retention |
| Capture bounded by host/port/interface/time? | BPF filter and timestamps |
| Used test data instead of real credentials? | Synthetic data, data-classification review |
| Know if traffic uses HTTP/1.1, HTTP/2, HTTP/3, or TLS? | Protocol detection and app/client context |
| Selected right network vantage and bidirectional capture? | Route/NAT/proxy diagram, capture point |
| Captured start of TCP stream and handshake where needed? | SYN, sequence, packet completeness |
| Does tooling support the analyzed protocol/port? | Parser/Decode As and version |
| Request line split cleanly into method/target/version? | HTTP parser output |
| Host/authority interpreted accurately per HTTP version? | Headers/pseudo-headers |
| Raw and normalized URLs kept distinct? | Request-target + app route |
| Message body framing matches `Content-Length`/chunked? | Actual bytes, protocol validation |
| JSON/form/multipart/compression distinguished? | `Content-Type`, `Content-Encoding`, parser |
| TCP retransmissions/out-of-order handled? | TCP reassembly evidence |
| Avoided equating connection count with request count? | HTTP messages/HTTP2 streams |
| Response status paired with the right request? | Stream/transaction mapping and app logs |
| Separated gateway/WAF responses from backend responses? | Rule IDs/upstream statuses |
| Proxy headers trusted only across verified chains? | Trusted peer policy and NAT correlation |
| Client/session identity backed by trustworthy sources? | Authenticated app/gateway records |
| Noted when PCAP lacks requests due to TLS by design? | TLS/QUIC classification |
| Separated partial/midstream captures from unsent requests? | Data-quality flags |
| CORS preflight/redirects separated from app actions? | Request/response chain |
| Critical findings paired with a positive control? | App health + policy deny evidence |
| Logs stripped of `Authorization`, `Cookie`, PII, and bodies? | Redaction review |
| Is retaining full PCAP actually necessary? | Minimal evidence and retention decision |
| Parser/sensor versions and unknown fields documented? | Schema provenance |
| Owner, remediation, and regression tests assigned? | Incident ticket + validation |
| Lab server/captures stopped and artifacts cleaned up? | Cleanup record |

## 34. Summary

**Reading HTTP requests in authorized environments** starts with understanding **HTTP message semantics**, not grepping random packets for "GET" or "POST." For plaintext HTTP/1.1, analysts reassemble the **TCP byte stream**, read the **request line, `Host`, headers, CRLF, content framing, and body**, and correlate **responses and application outcomes** so a transmitted request is never confused with a completed business action.

HTTP/2 uses **binary frames, pseudo-headers, and multiplexing**; HTTP/3 runs over **QUIC/UDP**; and HTTPS protects methods/paths/headers/bodies inside TLS. A passive sensor may observe network/TLS metadata while **lacking permission or capability to see plaintext HTTP**. When application-layer answers are needed, turn to **authorized proxy/TLS terminator/app audit logs** rather than guessing from IPs/ports/SNIs or decrypting out-of-scope traffic.

In the **SECURITY_NETWORK_SECURITY** module, this skill supports **packet capture, traffic analysis, WAF/firewall/IDS/IPS troubleshooting, proxy trust boundaries, network threat investigations, and security monitoring**. A trustworthy conclusion states **what was observed, at which hop, using which parser, how complete the capture was, and how responses/identities were verified**, alongside what remains **unknown**.

Because plaintext HTTP can expose secrets and user data, technical rigor must pair with **authorization, minimal capture, redaction, evidence preservation, and explicit retention**. The best approach is practicing on **authorized localhost/staging**, corroborating **PCAP + client + proxy/app logs**, running **positive/negative tests**, and clearly documenting inference limits—reading HTTP requests accurately to strengthen network security while protecting privacy and data.
