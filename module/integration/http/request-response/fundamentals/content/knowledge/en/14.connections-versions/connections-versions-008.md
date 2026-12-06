# HTTP/3: QUIC, Streams, and Relationship with TLS

A browser loads a product page over HTTPS: the first request fetches HTML, subsequent requests load images, and then the application calls `GET /v1/products/42` and `GET /v1/reviews?productId=42`. If the endpoint supports **HTTP/3**, these requests can travel over **multiple QUIC streams of a single QUIC connection**. When a packet carrying image data is lost, recovering data on the image stream does not necessarily block other API streams solely because all streams share one TCP byte stream—because HTTP/3 **does not use TCP**.

HTTP/3 is still **HTTP**: URLs, methods `GET`/`POST`, status codes `200`/`404`, `Content-Type`, `ETag`, `Cache-Control`, `Location`, and bodies retain HTTP protocol semantics. What changes is **how data is organized and how the connection is protected**. HTTP/3 transmits messages via **HTTP/3 frames over QUIC streams**; QUIC uses **UDP datagrams** to transport QUIC packets, while providing reliability, flow control, congestion control, and security based on **integrated TLS 1.3**.

This lesson belongs to the **Connections and Versions** chapter of the **HTTP request–response fundamentals** module. The goal is not merely memorizing "HTTP/3 = QUIC + UDP", but also reading a real request–response, distinguishing HTTP statuses from QUIC errors, explaining streams/connections/TLS, observing downgrade/fallback, and avoiding dangerous retries on write operations.

## 1. Learning Outcomes

After completing this lesson, you can:

1. Compare **HTTP/1.1**, **HTTP/2**, and **HTTP/3** across HTTP semantics, framing, transport, multiplexing, and security.
2. Distinguish **UDP datagram**, **QUIC packet**, **QUIC frame**, **QUIC stream**, **HTTP/3 frame**, and **HTTP request**.
3. Describe how HTTP/3 uses **client-initiated bidirectional streams** for request–responses and **unidirectional streams** for control/QPACK.
4. Explain how the **TLS 1.3 handshake resides inside QUIC CRYPTO frames**, the role of ALPN `h3`, and how QUIC protects packets once appropriate keys are established.
5. Understand why **QUIC Initial protection does not guarantee confidentiality** like authenticated 1-RTT data.
6. Describe connection phases, **0-RTT**, **1-RTT**, TLS resumption, **replay** controls, and risks with `POST`.
7. Explain **per-stream loss recovery**, shared congestion control, and shared flow control; compare HOL in HTTP/1.1/HTTP/2/HTTP/3.
8. Understand **connection IDs**, NAT rebinding, connection migration, path validation, idle timeouts, and graceful shutdown.
9. Read **HEADERS**, **DATA**, `:method`/`:status`, **QPACK**, **SETTINGS**, and **GOAWAY** at the right layer.
10. Use `curl`, browser DevTools, and Java to check HTTP/3 support without guessing upstream protocols or business state.

## 2. HTTP Semantics Do Not Change When Switching Versions

Consider the URL:

```text
https://api.example.test/v1/products/42?locale=vi
```

Request semantics:

- **Scheme:** `https`.
- **Authority:** `api.example.test`.
- **Path/query:** `/v1/products/42?locale=vi`.
- **Method:** `GET`.
- **Desired representation:** may include `Accept: application/json` and `Accept-Language: vi`.

Readable HTTP/1.1 representation:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi

```

**Logical** representation of the corresponding HTTP/3 header field section:

```text
:method         GET
:scheme         https
:authority      api.example.test
:path           /v1/products/42?locale=vi
accept          application/json
accept-language vi
```

Logical HTTP/3 response:

```text
:status         200
content-type    application/json; charset=utf-8
cache-control   public, max-age=60
etag            "product42-v7"
vary            accept-language

DATA body:
{"id":42}
```

This layout is for **human readability**, not raw HTTP/3 bytes sent literally as text lines over UDP. HTTP/3 encodes header fields using **QPACK**, places the field section in **HEADERS frames**, and sends the body via **DATA frames** on the QUIC request stream.

**HTTP/3 does not change the meaning of `200`, `304`, `404`, `307`, `308`, or `500`.** Nor does it make `POST` idempotent, automatically validate tokens, or make HTTP caches understand user permissions.

### 2.1. Quick Version Comparison

| Criterion | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| HTTP semantics | Methods/statuses/fields/body | Same semantics | Same semantics |
| Request line representation | HTTP/1.x text | Pseudo-headers | Pseudo-headers |
| Framing | Start line, headers, body/framing | Binary HTTP/2 frames | HTTP/3 frames over QUIC |
| Underlying transport | TCP | TCP | **QUIC over UDP** |
| Multiplexing on one connection | No stream IDs; FIFO pipelining exists | Interleaved HTTP stream frames | QUIC streams for multiple request–responses |
| Header compression | No built-in HPACK/QPACK | **HPACK** | **QPACK** |
| TLS with HTTPS | TLS over TCP | TLS over TCP, usually ALPN `h2` | **TLS 1.3 integrated in QUIC**, usually ALPN `h3` |
| Primary HOL | Pipelined response FIFO | TCP byte-order HOL on packet loss | Avoids inter-stream HOL from TCP byte order, yet other limits remain |
| Body termination | Content-Length/chunked/no-body rules | DATA/END_STREAM | HTTP/3 frames and closing QUIC stream direction |
| Connection migration | Not built into TCP like QUIC | Not built into TCP | QUIC connection IDs/path validation support under conditions |

Do not use this table to conclude HTTP/3 is always faster than HTTP/2; results depend on network, packet loss, RTT, endpoints, and implementations.

## 3. Layer Diagram: How Does HTTP/3 Differ from QUIC and TLS?

A common mistake is treating an "HTTP/3 frame", "QUIC frame", and "UDP packet" as the same object.

```mermaid
flowchart TB
    A["HTTP application\nGET /products, POST /orders, 200/404, JSON"] --> B["HTTP/3\nHEADERS, DATA, SETTINGS, GOAWAY, QPACK"]
    B --> C["QUIC streams\nIndependent ordered byte stream per stream"]
    C --> D["QUIC transport\nSTREAM/CRYPTO/ACK/MAX_DATA/... frames, packets"]
    D --> E["UDP datagrams\nIP/network"]
    T["TLS 1.3 handshake, key schedule\nintegrated into QUIC"] --> D
```

**Distinguish each unit:**

| Unit | Layer | Example | Common Trap |
| --- | --- | --- | --- |
| Logical HTTP request | HTTP semantics | `GET /v1/products/42` | Not synonymous with one packet |
| HTTP/3 HEADERS frame | HTTP/3 | QPACK field section containing `:method` | Not a QUIC STREAM frame |
| HTTP/3 DATA frame | HTTP/3 | Part of a JSON body | Not a UDP datagram |
| QUIC stream | QUIC | Request stream ID `0` | Can contain multiple HTTP/3 frames |
| QUIC STREAM frame | QUIC transport | Bytes of a stream at an offset | May carry only part of an HTTP/3 frame |
| QUIC packet | QUIC transport | Protected packet carrying multiple QUIC frames | One datagram can hold more than one QUIC packet |
| UDP datagram | UDP/IP | Data sent between address/port pairs | Does not provide reliability/ordering like TCP |
| TLS handshake message | TLS inside QUIC | ClientHello, ServerHello, Certificate... | Not sent as TLS records running over TCP |

**One HTTP/3 request does not equal one QUIC packet.** A request can span multiple HTTP/3 frames, multiple QUIC STREAM frames, multiple QUIC packets, and multiple UDP datagrams. Their boundaries **do not necessarily align**.

### 3.1. Conceptual Encapsulation Chain

```text
HTTP message:
  GET /v1/products/42

HTTP/3 request stream:
  HEADERS (:method=GET, :path=/v1/products/42, ...)
  [request body if any]

QUIC:
  STREAM frame(stream=0, offset=0, bytes of HTTP/3 HEADERS ...)
  ACK/control frames as needed

QUIC packet:
  QUIC packet header + protected payload

UDP:
  UDP datagram carrying one or more QUIC packets

IP:
  Deliver datagram across network to endpoint
```

In the reverse direction, each layer decodes its own portion so the HTTP application receives the same **method, URI, status, headers, and body** as in older versions.

## 4. What Is QUIC and Why Does HTTP/3 Use QUIC?

**QUIC** is a transport protocol capable of reliable data delivery over **UDP**, using streams and integrating TLS 1.3 security. QUIC is neither "raw uncontrolled UDP" nor a variant of TCP running at the application layer.

QUIC provides key functions:

1. **Connection establishment**, managing QUIC versions and transport parameters.
2. **Security**, key negotiation, and endpoint authentication based on TLS 1.3.
3. **Reliable delivery** for stream data per QUIC mechanics, with transport-level loss detection/ACK/retransmission.
4. **Multiplexing multiple streams** over one QUIC connection.
5. **Flow control** at connection and stream levels.
6. **Congestion control** to adapt to network conditions.
7. **Connection IDs**, supporting migration/path validation under conditions.
8. **Connection close** and error handling at transport scope.

### 4.1. Does "UDP Does Not Guarantee Delivery" Contradict Reliable QUIC?

No. UDP transfers **datagrams** without built-in byte-stream reliability like TCP. **QUIC implements reliability above UDP** using packet numbers, ACKs, loss detection, and retransmission of **data inside frames when needed**, without necessarily re-sending the exact lost QUIC packet verbatim.

```mermaid
sequenceDiagram
    participant C as QUIC sender
    participant N as Network
    participant S as QUIC receiver

    C->>N: Packet P1 carrying STREAM data (offset 0..999)
    N-->>S: P1 delivered
    C->>N: Packet P2 carrying STREAM data (offset 1000..1999)
    Note over N: P2 is lost
    C->>N: Packet P3 carrying STREAM data of another stream
    N-->>S: P3 arrives
    S-->>C: ACK info of received packets
    Note over C: Loss recovery detects missing data
    C->>S: New packet with STREAM bytes needing retransmission
    Note over S: Reassemble data by each stream's offset
```

This is a conceptual model omitting full QUIC ACK ranges, PTO, and congestion algorithms. It shows **QUIC still recovers data** even though the underlying transport is UDP.

### 4.2. QUIC Packet Numbers Are Not HTTP Request IDs

Each QUIC packet carries a packet number for transport, while each QUIC stream has its own ID; a logical request has a method/path/tracing ID.

| Identifier | Scope | Does Not Represent |
| --- | --- | --- |
| QUIC packet number | Matching packet number space of QUIC connection | HTTP request ID |
| QUIC stream ID | One stream on one QUIC connection | User ID, product ID |
| Connection ID | Identifies QUIC connection across valid path changes | Logged-in HTTP session |
| App request/trace ID | Cross-service correlation | QUIC packet/stream |
| `Idempotency-Key` | Per API contract to prevent duplicate side effects | Transport-level ACK |

Never use packet/stream IDs to authenticate users or infer whether a `POST` operation committed.

## 5. TLS 1.3 and QUIC: How Are They Integrated?

HTTP/3 uses QUIC, and **QUIC integrates TLS 1.3 for key negotiation and security**. This differs sharply from HTTP/2's model over **TLS records on TCP**.

### 5.1. HTTP/2/TLS/TCP vs HTTP/3/QUIC/TLS

```mermaid
flowchart LR
    subgraph H2["HTTPS + HTTP/2"]
      A2["HTTP/2 frames"] --> T2["TLS record layer"] --> C2["TCP"] --> U2["IP"]
    end
    subgraph H3["HTTPS + HTTP/3"]
      A3["HTTP/3 frames"] --> S3["QUIC streams/packets"] --> U3["UDP/IP"]
      T3["TLS 1.3 handshake + secrets"] --> S3
    end
```

- **HTTP/2 HTTPS:** TCP handshake, TLS handshake/record protection, HTTP/2 frames inside a TLS-protected TCP byte stream.
- **HTTP/3:** QUIC handles transport and packet protection; TLS 1.3 provides handshake messages and the key schedule used by QUIC. There is no identical **TLS record protocol** wrapping all HTTP bytes as commonly done over TCP.

### 5.2. TLS Handshake Messages Travel in CRYPTO Frames

In QUIC, TLS 1.3 handshake messages such as ClientHello, ServerHello, Certificate/CertificateVerify, and Finished are transported inside **QUIC CRYPTO frames** at appropriate encryption levels.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client QUIC/TLS
    participant S as Server QUIC/TLS

    C->>S: QUIC Initial, CRYPTO: TLS ClientHello (ALPN h3)
    S-->>C: Initial/Handshake: ServerHello and TLS handshake messages
    Note over C,S: Exchange certificates, authenticate, derive keys
    C->>S: Handshake: TLS Finished (per procedure)
    Note over C,S: Once 1-RTT keys exist and protocol conditions met
    C->>S: QUIC 1-RTT STREAM: HTTP/3 HEADERS request
    S-->>C: QUIC 1-RTT STREAM: HTTP/3 HEADERS/DATA response
```

This diagram simplifies packet steps and TLS/QUIC states rather than fixing every ACK or datagram order. Packet types and levels do not map 1:1 to how an application views a handshake.

### 5.3. ALPN h3 Identifies HTTP/3

In the TLS handshake over QUIC, **ALPN** selects the application protocol, usually `h3` for HTTP/3. Both sides simply "having QUIC" is not enough to claim the payload is HTTP/3: QUIC can carry other application protocols.

Distinguish:

- **QUIC version** (e.g., QUIC v1) refers to the transport version.
- **ALPN protocol `h3`** refers to HTTP/3 running over QUIC.
- **HTTP method/status** remains HTTP semantics, independent of QUIC packet numbers.
- **TLS certificate** must be verified for the endpoint/authority per applicable policy.

### 5.4. QUIC Initial Protection Does Not Mean Absolute Confidentiality

In QUIC v1, **Initial packets** are protected using keys derived from public connection information per rules. This helps protect against certain interference or formatting errors, yet **does not provide confidentiality equivalent to 1-RTT application traffic** against an observer able to derive Initial keys.

**Never place secret credentials arbitrarily into QUIC Initial** assuming "it's encrypted so nobody sees it". Normal HTTP/3 requests are protected by appropriate application data keys after the handshake or via conditional 0-RTT mechanisms.

### 5.5. TLS 1.3 Is Mandatory with HTTP/3 over QUIC

There is no "unencrypted plain-UDP HTTP/3" like ordinary cleartext HTTP/1.1 over `http`. QUIC integrates TLS 1.3 into handshake and packet protection, and HTTP/3 builds on that channel.

Even so:

- Having TLS **does not replace** `Authorization`/session checks.
- Having QUIC **does not guarantee** every upstream from CDN to origin also uses QUIC.
- Having a valid certificate **does not guarantee** routes, business logic, or returned data are right.
- Encrypted packets **do not completely hide** IP/port, sizes, timing, and some transport metadata; security threat models still apply.

## 6. Connection Phases: Initial, Handshake, 1-RTT

QUIC defines multiple packet types and **packet number spaces** for handshakes and loss recovery, commonly grouped into Initial, Handshake, and Application Data packet number spaces; 0-RTT and 1-RTT have defined relationships with the application data space per protocol.

### 6.1. A New Connection Journey

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as HTTP/3 Edge

    Note over B,E: 1. Client knows address and chooses to try h3
    B->>E: UDP/QUIC Initial: TLS ClientHello + ALPN h3
    Note over E: May perform address validation/Retry per policy
    E-->>B: QUIC Initial/Handshake messages
    B->>E: Complete handshake/proof as appropriate
    Note over B,E: Application data keys and ALPN h3 ready
    B->>E: HTTP/3 control stream: SETTINGS
    E-->>B: HTTP/3 control stream: SETTINGS
    B->>E: Request stream: HEADERS GET /v1/products/42
    E-->>B: Same stream: HEADERS :status=200 + DATA
```

This diagram illustrates conceptual sequence, not meaning every SETTINGS and request must strictly wait line-by-line before subsequent items appear. Stream/control setup and SETTINGS handling rules determine exact timing.

### 6.2. Initial, Handshake, and 1-RTT Are Not HTTP Statuses

| Concept | Layer | Meaning |
| --- | --- | --- |
| QUIC Initial packet | QUIC transport/TLS setup | Begins connection/exchanges initial handshake data |
| Handshake packet | QUIC transport/TLS setup | Carries handshake data at matching encryption level |
| 1-RTT protected packet | QUIC transport | Carries application data once appropriate keys exist |
| `:status=200` | HTTP/3 | Successful HTTP response |
| `:status=401` | HTTP/3 | HTTP authentication semantics |
| `:status=504` | HTTP/3 | Gateway timeout if a real HTTP response was generated |

Never read a QUIC handshake failure as "HTTP 500". If HTTP/3 never generated a response, the application may receive only a transport or TLS verification error.

## 7. 0-RTT: Sending Early Does Not Mean Safe on Replay

With **TLS 1.3 resumption**, a client holding necessary state from an earlier connection can use **QUIC 0-RTT** to send application data early before the new handshake completes. The goal is cutting latency under eligible conditions.

### 7.1. An Illustrative 0-RTT Flow

```mermaid
sequenceDiagram
    participant C as Client with resumption state
    participant S as HTTP/3 Server

    Note over C,S: Has TLS resumption context from prior connection
    C->>S: QUIC Initial ClientHello
    C->>S: 0-RTT application data (if allowed)
    Note over S: Server accepts or rejects early data
    S-->>C: Handshake/1-RTT responses per protocol
    Note over C: If 0-RTT is rejected, handle safe resending
```

0-RTT is **optional**, with no guarantee every HTTP/3 connection is permitted to use it. It is constrained by resumption, server settings, and threat models.

### 7.2. Replay Risk Is the Core Issue

0-RTT early data carries **replay risk**: under certain conditions an attacker can cause early data to be processed repeatedly. Therefore, never casually send operations **unsafe regarding side effects** such as `POST /v1/payments` or `POST /v1/orders` in 0-RTT just to save one RTT.

```text
GET /v1/products/42
  Usually safe/idempotent per HTTP semantics,
  yet check auth and origin policies.

POST /v1/payments
  May record monetary transactions.
  Not safe by default for 0-RTT or replay.

DELETE /v1/orders/123
  Idempotent in intended effect, yet not classified as
  a safe method; early-data policy must still be weighed.
```

Clients and servers must adhere to **early data** requirements, replay controls, and API contracts. The `Early-Data` field / `425 Too Early` status can appear in relevant HTTP mechanisms when a server refuses to process a request exposed to early-data replay risk.

### 7.3. 425 Too Early Is Not a QUIC Packet Error

`425 Too Early` is an **HTTP response status**, used when appropriate to reject processing a request vulnerable to replay from early data. It is not a QUIC frame type or TLS alert.

Do not assume every `425` comes only from HTTP/3: early data concerns HTTP/TLS generally, and whether the status appears depends on servers and middleboxes.

### 7.4. Idempotency Keys Do Not Erase All Replay Risks

`Idempotency-Key` can help APIs avoid duplicate side effects if the server implements it properly. However, this header **does not automatically make every operation safe under 0-RTT replay**. You still need early-data acceptance policies, authentication, idempotency key storage, key lifetimes, and outcome verification.

**Message:** 0-RTT is an optimization opportunity for **latency**, not an exactly-once processing guarantee.

## 8. HTTP/3 Streams: Request Streams and Control Streams Differ

A QUIC connection can contain **bidirectional** and **unidirectional streams**. HTTP/3 uses them for distinct purposes.

### 8.1. Client-Initiated Bidirectional Streams for HTTP Requests

An ordinary HTTP/3 request is sent by the client on a **client-initiated bidirectional QUIC stream**. The client sends the request in one direction, and the server returns the response in the reverse direction of **the same stream**.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    Note over C,S: QUIC connection A
    C->>S: Bidi stream 0: HEADERS GET /slow
    C->>S: Bidi stream 4: HEADERS GET /fast
    C->>S: Bidi stream 8: HEADERS GET /image
    S-->>C: Bidi stream 4: :status=200 + DATA + FIN
    S-->>C: Bidi stream 8: :status=200 + DATA + FIN
    S-->>C: Bidi stream 0: :status=200 + DATA + FIN
```

In QUIC v1, **client-initiated bidirectional stream IDs** take the form `0, 4, 8, 12, ...`. This **differs from HTTP/2** (where client-created streams typically have odd IDs like 1, 3, 5).

Stream IDs have meaning only on the **corresponding QUIC connection**, not as HTTP user IDs or order IDs.

### 8.2. QUIC Stream ID Rules

QUIC stream IDs encode **initiator** and **directionality** in their bits. Example table:

| QUIC Stream Type | Example ID Sequence | Possible Role |
| --- | --- | --- |
| Client-initiated bidirectional | `0, 4, 8, 12, ...` | HTTP/3 request streams |
| Server-initiated bidirectional | `1, 5, 9, ...` | Supported by QUIC; not used by HTTP/3 as ordinary request streams |
| Client-initiated unidirectional | `2, 6, 10, ...` | Client control/QPACK streams |
| Server-initiated unidirectional | `3, 7, 11, ...` | Server control/QPACK/push streams where applicable |

Never assume `stream 0 = connection control` like HTTP/2: **QUIC stream 0 is a valid client-initiated bidirectional stream and is usually the first request**.

### 8.3. Unidirectional Streams for HTTP/3 Control

Each HTTP/3 endpoint uses a dedicated **unidirectional control stream** to send connection-control frames such as `SETTINGS` and `GOAWAY`.

```mermaid
flowchart LR
    C["HTTP/3 Client"] -->|"Client control uni stream\nSETTINGS, ..."| S["HTTP/3 Server"]
    S -->|"Server control uni stream\nSETTINGS, GOAWAY, ..."| C
    C -->|"Bidi request stream 0\nGET /products"| S
    S -->|"Response on same bidi stream 0\n:status=200 + DATA"| C
```

- A control stream is **not** an ordinary HTTP request.
- HTTP/3 `SETTINGS` are sent on the control stream per rules (first frame after stream type).
- Failing to properly receive control stream/SETTINGS or finding frames in disallowed locations can trigger an **HTTP/3 connection error**, not automatically a `400` for one request.
- **HTTP/3 PING** is not an HTTP/3 frame equivalent to HTTP/2 PING; QUIC provides PING at the transport layer.

### 8.4. QPACK Encoder/Decoder Streams

HTTP/3 uses **QPACK** to compress header field sections. QPACK has dedicated **unidirectional streams** for encoder instructions and decoder feedback:

```text
Client-to-server:
  HTTP/3 request bidi streams
  HTTP/3 control uni stream
  QPACK encoder uni stream
  QPACK decoder uni stream

Server-to-client:
  Same request bidi streams (response direction)
  HTTP/3 control uni stream
  QPACK encoder uni stream
  QPACK decoder uni stream
```

The QPACK dynamic table is directional; an HTTP/3 HEADERS field section may wait if it references an entry that has not yet reached the decoder. This is **compression-level blocking**, even though QUIC streams are independent at transport.

### 8.5. Push Streams May Exist, Yet Do Not Rely on Server Push

HTTP/3 defines a push mechanism in the protocol using additional streams and control metadata, yet many modern browsers do not support or discourage relying on server push. A typical REST API should optimize caching, HTTP requests, and preloading as needed rather than assuming every HTTP/3 client accepts server push.

## 9. HTTP/3 Frames on a Request Stream: HEADERS, DATA, Trailers

HTTP/3 defines **HTTP/3-layer frame types**, distinct from **QUIC frames**.

| HTTP/3 Frame | Where It Typically Appears | Role |
| --- | --- | --- |
| **HEADERS** | Request stream or permitted locations | Carries QPACK-encoded header field section |
| **DATA** | Request stream | Carries body bytes |
| **SETTINGS** | Control stream | Sets HTTP/3 parameters |
| **GOAWAY** | Control stream | Signals stopping new requests/graceful shutdown |
| **MAX_PUSH_ID** | Control stream | Related to push mechanism if used |
| **CANCEL_PUSH** | Control stream | Related to canceling push |
| **PUSH_PROMISE** | Request stream in applicable push cases | Announces push promise |

Frames like `STREAM`, `ACK`, `CRYPTO`, `MAX_DATA`, or `PATH_CHALLENGE` belong to **QUIC transport**, **not** HTTP/3 frame types.

### 9.1. Bodyless GET Request

```text
Client bidi stream 0, send direction:
  HTTP/3 HEADERS:
    :method    GET
    :scheme    https
    :authority api.example.test
    :path      /v1/products/42
    accept     application/json
  QUIC stream FIN (ends request direction)

Server bidi stream 0, response direction:
  HTTP/3 HEADERS:
    :status      200
    content-type application/json
  HTTP/3 DATA:
    {"id":42}
  QUIC stream FIN (ends response direction)
```

The text layout shows **values after QPACK decoding**. On the wire, the field section is encoded rather than sent as literal `:method GET` text lines.

### 9.2. POST with Request Body and Response Body

```mermaid
sequenceDiagram
    participant C as HTTP/3 Client
    participant O as HTTP/3 Origin

    C->>O: Bidi stream 4: HEADERS (:method POST, :path /v1/orders)
    C->>O: Bidi stream 4: DATA JSON request body
    C->>O: Bidi stream 4: QUIC FIN request direction
    Note over O: Auth, validate, transaction
    O-->>C: Bidi stream 4: HEADERS (:status=201, location=...)
    O-->>C: Bidi stream 4: DATA JSON response
    O-->>C: Bidi stream 4: QUIC FIN response direction
```

**Note:** QUIC's FIN marks the end of a **stream direction**, not closing the entire QUIC connection. Other request streams can continue operating.

### 9.3. No END_STREAM Bit Like HTTP/2

HTTP/2 uses the `END_STREAM` flag on HTTP/2 HEADERS/DATA frames. HTTP/3 uses framing over **QUIC streams**, and when one side finishes its sending direction, the QUIC stream ends with **FIN** per transport rules.

**Do not write HTTP/3 parsing code looking for `END_STREAM` on HEADERS frames** as in HTTP/2. That is an important difference when studying low-level protocol behavior.

### 9.4. Header Trailers

An HTTP/3 message can carry a **trailer field section** via a HEADERS frame in the appropriate trailing position after DATA. Pseudo-headers like `:method` or `:status` must not be placed in trailers to "change" request/response status mid-way.

```text
Response stream:
  HEADERS :status=200, content-type=application/octet-stream
  DATA    body part A
  DATA    body part B
  HEADERS checksum=... (trailers if supported)
  FIN
```

Trailers are part of **the same HTTP response**, not a new response on the same stream.

## 10. Content-Length, Transfer-Encoding, and Body Boundaries

HTTP/1.1 can use `Content-Length`, `Transfer-Encoding: chunked`, or close-delimited framing for responses. HTTP/3 **does not use chunked transfer coding** to delimit bodies, because QUIC streams and HTTP/3 DATA framing already define boundaries.

### 10.1. HTTP/3 Bodies Are Not "Chunked" per HTTP/1.1

```http
HTTP/1.1 200 OK
Content-Type: application/json
Transfer-Encoding: chunked

9
{"id":42}
0

```

The snippet above is a **wire-style HTTP/1.1 example** with chunk size `9` for a 9-byte ASCII body. Never send raw `Transfer-Encoding: chunked` when the next hop is HTTP/3.

Equivalent HTTP/3 model:

```text
HEADERS:
  :status      200
  content-type application/json

DATA:
  {"id":42}

QUIC FIN response direction
```

`Transfer-Encoding` is an HTTP/1.x hop-by-hop field and must not be forwarded verbatim into HTTP/3 as an ordinary application header.

### 10.2. Content-Length May Exist, Yet Must Match

```text
HEADERS:
  :status         200
  content-type    application/json
  content-length  9

DATA:
  {"id":42}
FIN
```

`Content-Length`, if sent, must obey rules counting **body bytes**, not Java String Unicode character counts. In HTTP/3, stream/framing handles transmission and termination, while `Content-Length` is metadata that must match the actual body. If inconsistent, the HTTP message is invalid.

### 10.3. You Cannot Read Status/Body by Inspecting Raw UDP

- UDP packets can be lost or arrive out of order.
- QUIC STREAM frames carry offsets and may encapsulate only part of an HTTP/3 frame.
- HTTP/3 HEADERS require a QPACK decoder.
- Bodies can span multiple DATA frames.
- Connection/TLS protection encrypts payloads, so packet captures do not show JSON or `:status` in plaintext by default.

Use proper HTTP client/QUIC stacks or tooling for analysis. Never stitch UDP datagrams together searching for the string `HTTP/3 200 OK`; that start line **never appears on the wire** as in HTTP/1.x.

## 11. QPACK: Header Compression and Blocking Risks at the Compression Layer

HTTP/3 uses **QPACK**, not HTTP/2's HPACK. QPACK includes:

- A **Static table** of common field entries.
- A **Dynamic table** when granted capacity.
- An **Encoder stream** to push dynamic entry updates.
- A **Decoder stream** sending feedback/acknowledgments.
- **Required Insert Count** and mechanisms to decode dynamic references.
- A **Blocked-stream budget**, including `SETTINGS_QPACK_BLOCKED_STREAMS`.

### 11.1. Why Not Reuse HPACK Directly for QUIC?

HPACK relies on the order of header blocks on one TCP byte stream. QUIC request streams can progress independently, so a field section referencing a dynamic entry can arrive **before** the instruction creating that entry on the QPACK encoder stream.

```mermaid
sequenceDiagram
    participant E as QPACK encoder
    participant R as HTTP/3 request stream
    participant ES as QUIC QPACK encoder stream
    participant D as QPACK decoder

    E->>ES: INSERT entry A
    E->>R: HEADERS referencing A
    R->>D: Field section arrives before INSERT A
    Note over D: Cannot decode field needing A yet → temporarily blocked
    ES->>D: INSERT A arrives
    Note over D: Can now continue decoding HEADERS
```

Key lesson: **QUIC avoids one form of transport HOL, which does not mean waiting cannot happen at the QPACK**, application, or congestion layers.

### 11.2. QPACK Is Not an HTTP Cache

| Mechanism | Stores/Controls What? |
| --- | --- |
| QPACK dynamic table | Field entries for **metadata compression** within connection context |
| Browser HTTP cache | Cacheable representations per HTTP semantics |
| CDN shared cache | Response representations shared across clients if policy permits |
| Application cache/Redis | Application data per custom TTL/invalidation |
| TLS resumption state | Info assisting subsequent secure connection handshakes |
| QUIC connection ID | Identifies transport connection across path changes |

Never use the QPACK dynamic table to infer whether an `ETag` is fresh or a user is logged in. Cache/session semantics remain independent.

## 12. Why Does HTTP/3 Reduce Transport Head-of-Line Blocking?

**Head-of-line blocking (HOL)** must be distinguished by layer.

### 12.1. HTTP/1.1 Pipelining: Waiting Due to Response Order

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 Client
    participant S as Server
    C->>S: GET /slow
    C->>S: GET /fast (pipelined)
    Note over S: /fast is ready yet responses must be FIFO
    S-->>C: Response /slow
    S-->>C: Response /fast
```

HTTP/1.1 pipelining on **the same TCP connection** requires final responses strictly in request order, so a fast response behind cannot overtake a slow response ahead.

### 12.2. HTTP/2: Multiplexing Solves HTTP-Layer FIFO

HTTP/2 uses stream IDs to interleave frames and can complete `/fast` before `/slow`. Yet HTTP/2 frames travel inside **one ordered TCP byte stream**: if an earlier TCP segment is lost, the TCP receiver holds back subsequent bytes until the gap is recovered, forcing multiple HTTP/2 streams to wait at transport.

### 12.3. HTTP/3: QUIC Streams Are Reassembled Independently

In QUIC, each stream has its own offsets and reassembly. Packet loss missing data on stream A **does not automatically stop the receiver from delivering complete data already received for stream B** merely because A has missing bytes.

```mermaid
sequenceDiagram
    participant C as QUIC Sender
    participant N as Network
    participant S as QUIC Receiver

    C->>N: Packet carrying initial STREAM A bytes
    N-->>S: Initial A bytes received
    C->>N: Packet carrying next STREAM A bytes
    Note over N: This packet is lost
    C->>N: Packet carrying complete STREAM B bytes
    N-->>S: All of B received
    Note over S: B can progress despite A's gap
    C->>S: Retransmit missing STREAM A bytes
    Note over S: A continues once offset data is complete
```

This diagram does not claim the two streams use separate network paths; they still share **QUIC connection/congestion control**.

### 12.4. Bottlenecks HTTP/3 Still Faces

- **Shared congestion control:** packet loss or RTT shifts can reduce sending rates for **the entire connection**.
- **Connection/stream flow control:** senders must respect receiver quotas.
- **QPACK blocked references:** HEADERS may wait for dynamic inserts.
- **CPU/memory:** parsers, TLS, JSON, and backends still consume resources.
- **Server queueing/database:** a slow query stays slow even over QUIC.
- **Application dependencies:** order-creating `POST` followed by `GET` order depends on transaction completion.
- **UDP filtering/middleboxes/NAT:** HTTP/3 may fail to connect or become unstable on some network paths.

**HTTP/3 reduces one type of HOL; it does not guarantee every response completes in total isolation.**

## 13. Flow Control and Congestion Control: Do Not Confuse Them

QUIC has **flow control** to protect the receiver and **congestion control** to adapt to the network path. These are two distinct sets of limits.

### 13.1. Per-Stream and Whole-Connection Flow Control

QUIC enforces data limits per stream and per connection, signaled via transport frames such as:

- `MAX_STREAM_DATA`: grants additional data offset quota on a specific stream.
- `MAX_DATA`: grants additional total STREAM data across the whole connection.
- `MAX_STREAMS`: raises the limit on streams a peer may open by stream type.
- `STREAM_DATA_BLOCKED`/`DATA_BLOCKED`: signals sent when the sender is blocked by a quota.

```mermaid
flowchart TD
    Q["QUIC connection\nMAX_DATA window"] --> A["Request stream 0\nMAX_STREAM_DATA"]
    Q --> B["Request stream 4\nMAX_STREAM_DATA"]
    Q --> C["Request stream 8\nMAX_STREAM_DATA"]
    A --> DA["HTTP/3 DATA /slow"]
    B --> DB["HTTP/3 DATA /fast"]
    C --> DC["HTTP/3 DATA /image"]
```

An application reading a response slowly can keep a stream's flow-control window from advancing promptly. If the connection-level window also fills, **other streams** can be affected.

### 13.2. Congestion Control

Congestion control uses ACK/loss/RTT observations and algorithms implemented by the QUIC stack to regulate bytes in flight across the network. **Multiple streams share connection-level congestion control**, so a small stream cannot consume unlimited bandwidth when the path is congested.

"HTTP/3 uses UDP" does not mean it skips congestion control. QUIC transport must still enforce proper congestion control.

### 13.3. Concurrency Limits Are Not a Permanent Fixed Constant

QUIC regulates how many streams may be opened; HTTP/3 also needs unidirectional control/QPACK streams. Clients may wait when stream limits are reached, and servers can adjust limits dynamically per policy.

Never conclude **a QUIC connection allows infinite concurrent requests**, or "one socket means the server uses no memory".

## 14. Connection ID, NAT Rebinding, and Connection Migration

A TCP connection is normally identified by the endpoint address/port tuple. When a client switches from Wi-Fi to cellular, the old TCP connection generally cannot continue as before.

QUIC uses **connection IDs** so a connection can be identified **without depending strictly on the IP/port tuple** when a path changes validly.

### 14.1. Network Switching Example

```mermaid
sequenceDiagram
    participant C as Phone
    participant S as HTTP/3 Server

    Note over C,S: QUIC connection A over Wi-Fi
    C->>S: QUIC packets, source path Wi-Fi
    Note over C: Switch to cellular / NAT rebinding
    C->>S: QUIC packets with valid connection ID/new path
    Note over S,C: QUIC performs path validation as needed
    S-->>C: Responses on new path once permitted
    Note over C,S: May continue connection A, depending on conditions
```

This is a **capability** of QUIC, not a guarantee every network switch is seamless. Success depends on endpoints, connection IDs, transport parameters, server policy, path validation, NAT/firewalls, and application state.

### 14.2. QUIC PATH_CHALLENGE and PATH_RESPONSE

QUIC includes **`PATH_CHALLENGE`** and **`PATH_RESPONSE`** transport frames to verify reachability on a path. This guards against address spoofing and determines whether to use a new path.

**Do not confuse** PATH_CHALLENGE with the HTTP authentication challenge `401 WWW-Authenticate`. One belongs to transport path validation; the other belongs to HTTP semantics.

### 14.3. Connection ID Is Not a Session Token

- Connection ID operates at **transport**, and can be rotated/changed per policy.
- Session cookies or bearer tokens operate at the **application**.
- One user can open multiple QUIC connections.
- One QUIC connection can carry multiple HTTP request streams.
- CDNs/gateways still separate hops; there is no single end-to-end connection ID.

Never use connection ID as the sole key authorizing `/v1/orders/123`.

## 15. Address Validation, Retry, and Anti-Amplification

Before confirming a client actually receives data at its claimed address, a QUIC server must limit the risk of being abused to flood a spoofed address.

### 15.1. Anti-Amplification Limit

In QUIC v1, while a **client address is not yet validated** per rules, the server is limited to sending **at most three times the bytes received** to that unvalidated address.

Model:

```text
Server has received 1,200 bytes from an unvalidated address.

=> Related amplification limit is at most 3 × 1,200 = 3,600 bytes
   sent before address validation completes,
   per matching QUIC rules and state.

This is NOT a 3,600-byte cap on HTTP/3 response bodies.
```

The limit adjusts as the server receives more data or validates the address. It is a **transport protection**, not an API quota.

### 15.2. QUIC Retry

A server can use **Retry** to require a client to prove reachability at its address before continuing connection setup under policy.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as QUIC Server

    C->>S: Initial (ClientHello)
    S-->>C: Retry token (if server chooses this mechanism)
    C->>S: Subsequent Initial carrying token
    Note over S: Verify token/address per rules
    S-->>C: Continue TLS/QUIC handshake
```

Retry is a QUIC transport mechanism; **it is not HTTP `307 Temporary Redirect`** and does not alter the business request's URL or method.

### 15.3. Why Can Handshakes Be Slower Than Expected?

- UDP blocked or packet loss.
- Server requires Retry/address validation.
- Server has not received all Initial bytes or certificate/handshake flights.
- TLS certificate validation or ALPN mismatch.
- High network RTT and policy disallows 0-RTT.
- Middlebox/MTU/packet-size issues.

Do not blame handshake slowness on the HTTP controller or database; the request might **not yet have reached the HTTP layer**.

## 16. How Is an HTTP/3 Connection Discovered and Selected?

An HTTPS URL **does not by itself prove** a client uses HTTP/3. The client must discover endpoint support and establish QUIC/ALPN appropriately. Several capability discovery mechanisms exist, yet the principle is that **HTTP/3 is chosen by client + server + network**, not forced by users via API path strings.

### 16.1. Alt-Svc

A server responding over HTTP/1.1 or HTTP/2 can advertise HTTP/3 via:

```http
HTTP/1.1 200 OK
Alt-Svc: h3=":443"; ma=86400
Content-Type: text/plain
Content-Length: 2

OK
```

`Alt-Svc` announces an **alternative service** supporting `h3` at that port for the suggested duration; the client can choose to try it per policy. It is **not an HTTP redirect**: the browser does not change the URL, and no `301`/`308` response occurs simply because `Alt-Svc` is present.

Some environments also provide DNS HTTPS records or prior-session info to aid discovery. Never treat a single `Alt-Svc` header as a guarantee that UDP/QUIC is open across every network.

### 16.2. UDP 443 and Fallback

HTTP/3 commonly uses UDP port **443** on HTTPS endpoints. If UDP is filtered, QUIC fails to establish, ALPN does not select `h3`, or the server lacks H3 config, the client may **fall back to HTTP/2/TCP/TLS or HTTP/1.1** depending on policy and tooling.

```mermaid
flowchart TD
    U["Client has HTTPS URL"] --> D{"Knows/can try HTTP/3?"}
    D -->|"Yes"| Q["Try QUIC + TLS1.3 + ALPN h3"]
    Q --> S{"Connection succeeded?"}
    S -->|"Yes"| H3["HTTP/3 streams over QUIC"]
    S -->|"No"| F["Try another protocol if client policy permits"]
    D -->|"No"| F
    F --> H2["HTTP/2 over TLS/TCP if negotiated"]
    F --> H1["HTTP/1.1 over TCP/TLS if applicable"]
```

This diagram shows general possibilities, not every **Happy Eyeballs** or parallel-racing nuance in specific browsers.

### 16.3. HTTP/3 Is Not Simply "Flipping an h3 Flag" in Application Code

To serve h3, an endpoint/gateway needs:

- A QUIC-capable HTTP/3 stack.
- UDP listeners and appropriate routing.
- TLS certificates/trust and ALPN `h3`.
- Config for HTTP/3 control/QPACK and stream/connection limits.
- LB/CDN/firewall infrastructure that understands or forwards UDP/QUIC as designed.
- Appropriate metrics and retry/fallback/timeout policies.

A plain Spring MVC controller does not automatically open a UDP listener or QUIC endpoint just by having `@GetMapping`.

## 17. HTTP/3 Through CDN, Gateway, and Origin: Version Is Per Hop

```mermaid
flowchart LR
    B["Browser"] -->|"HTTP/3 + QUIC/UDP + TLS1.3"| E["CDN Edge"]
    E -->|"HTTP/2 + TLS/TCP"| G["API Gateway"]
    G -->|"HTTP/1.1 TCP/TLS"| O["Java Origin"]
```

In this architecture:

- The **Browser** sees an h3 connection.
- The **CDN** decodes the HTTP/3 request, potentially using QPACK for browser-hop header fields.
- **CDN → gateway** can speak HTTP/2/HPACK.
- **Gateway → origin** can speak HTTP/1.1 text framing.
- The **Origin** still processes the same method/URI/body, without having the browser's QUIC connection ID as its peer socket.

### 17.1. One Request Across Three Framing Mechanisms

```mermaid
sequenceDiagram
    participant C as Client HTTP/3
    participant E as CDN Edge
    participant G as Gateway HTTP/2
    participant O as Origin HTTP/1.1

    C->>E: QUIC stream 0: HEADERS GET /v1/products/42
    Note over E: QPACK decode + route/cache policy
    E->>G: HTTP/2 stream 1: HEADERS GET /v1/products/42
    Note over G: HPACK decode + route
    G->>O: GET /v1/products/42 HTTP/1.1
    O-->>G: HTTP/1.1 200 + body
    G-->>E: HTTP/2 :status=200 + DATA
    E-->>C: HTTP/3 :status=200 + DATA/FIN
```

Arrows depict **logical** exchanges; do not assume every request shares a single upstream socket. If the CDN serves a cache HIT, calls to gateway/origin **may not happen at all**.

### 17.2. Hop-by-Hop Metadata and TLS Boundaries

- `Connection: keep-alive` and `Transfer-Encoding: chunked` from HTTP/1.1 are invalid to copy verbatim as HTTP/3 fields.
- `:authority`, `:scheme`, and `:path` are translated per target URI and routing policy.
- TLS/QUIC security to the CDN **does not extend automatically to the origin**; each hop has separate transport/security.
- `Forwarded`/`X-Forwarded-Proto` should only be trusted when generated/normalized by trusted proxies at trust boundaries.
- Proxies must never rely on client-controlled forwarded hosts to build unsafe redirects/authorities or internal access checks.

### 17.3. Stream IDs and Connection IDs Do Not Travel End-to-End

QUIC stream 0 at the browser may become HTTP/2 stream 1 at CDN → gateway, and then an HTTP/1.1 request at the origin. **There is no unified stream ID or QPACK table spanning hops.**

For correlation, use properly designed request/trace IDs such as `traceparent`, with sensitive-data protection and source verification per policy.

## 18. HTTP Cache, ETag, 304: Independent of Transport

HTTP caching still applies when clients use HTTP/3. For instance, an origin returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product42-v7"
Vary: Accept-Language

{"id":42}
```

Client-side HTTP/3 receives the equivalent representation as `:status=200` and regular fields `content-type`, `cache-control`, `etag`, `vary` with DATA body.

### 18.1. Cache HIT Needs No QUIC Request to Origin

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as CDN Cache
    participant O as Origin

    B->>E: HTTP/3 GET /v1/products/42
    alt Valid fresh cached entry exists
        E-->>B: HTTP/3 200 + DATA from cache
        Note over O: No upstream request this turn
    else Cache stale, has ETag
        E->>O: Conditional GET + If-None-Match
        O-->>E: 304 Not Modified, no body
        E-->>B: HTTP/3 200 + DATA from stored representation
    else Cache MISS
        E->>O: GET /v1/products/42
        O-->>E: 200 + body
        E-->>B: HTTP/3 200 + DATA
    end
```

`304 Not Modified` **has no response body**. The cache uses its stored copy when the validator matches, never using the QPACK dynamic table to fetch JSON.

### 18.2. Cache-Control Differs from TLS/QUIC

| Header/Mechanism | Effect |
| --- | --- |
| `Cache-Control: public, max-age=60` | Governs storability and freshness per HTTP semantics |
| `Cache-Control: private` | Restricts shared caches from storing user-specific responses |
| `Cache-Control: no-store` | Instructs caches not to store per rules |
| `ETag` / `If-None-Match` | Representation revalidation |
| `Vary: Accept-Language` | Distinguishes cached variants by request fields |
| QUIC connection ID | Identifies transport connection |
| QPACK dynamic table | Compresses header field sections |
| TLS session resumption | Speeds up future security handshakes |

Never mark private personal data as `public`; APIs with tokens/cookies must design cache policies matching what may safely be shared.

## 19. Redirects, Content Negotiation, and HTTP/3

### 19.1. Redirects Are Still HTTP 3xx Responses

```text
HTTP/3 response stream:
  HEADERS:
    :status  308
    location /v2/products/42
  FIN
```

If the client follows the redirect, it creates a **new HTTP request**, typically on a new stream of an eligible connection if destination/policy allow. A redirect is not QUIC Retry. **QUIC Retry** validates client address during connection setup and never carries `Location` to another URL.

Recap:

- `307`/`308`: preserve method/body when client auto-follows.
- `303`: typically transitions to GET, except HEAD.
- `301`/`302`: historical compatibility behaviors for certain POSTs.
- Redirecting to another authority: protect credential/cookie scope, TLS, and origin authorization.

### 19.2. Content Negotiation

HTTP/3 request:

```text
:method          GET
:scheme          https
:authority       api.example.test
:path            /v1/reports/7
accept           application/pdf
accept-language  vi
accept-encoding  gzip, br
```

Response may be:

```text
:status          200
content-type     application/pdf
content-language vi
vary             accept, accept-language
DATA             PDF bytes
FIN
```

**Content negotiation does not depend on QUIC stream ID.** Across two streams with the same path yet different `Accept-Language`, the server can select two different representations. Shared caches need `Vary` and proper caching policies to avoid returning the wrong variant.

`Accept-Encoding` and `Content-Encoding` govern **body content coding** (gzip/br), not **QPACK compressing header field sections**.

### 19.3. HTTP Statuses and QUIC Errors Are Two Different Things

`404 Not Found` or `415 Unsupported Media Type` remain HTTP statuses inside the response's `:status` field. QUIC connection failures, TLS alerts, or QPACK decode errors can happen **before any HTTP response exists**.

Do not invent "HTTP 0" as a standard HTTP status when no response is received; an SDK may use `0` as a private convention, but make clear it is **not** an HTTP status.

## 20. Stream Cancellation, Graceful Shutdown, and Errors

HTTP/3 has errors at **request stream scope**, **HTTP/3 connection scope**, and **QUIC transport scope**. Determine which layer failed and whether the request received a complete response.

### 20.1. Canceling One Stream Need Not Close the Whole Connection

QUIC provides mechanisms such as **RESET_STREAM** and **STOP_SENDING**, each with its own meaning and direction. They can terminate one stream's data while other streams continue operating.

```mermaid
sequenceDiagram
    participant C as HTTP/3 Client
    participant S as HTTP/3 Server

    C->>S: Stream 0: GET /download
    C->>S: Stream 4: GET /status
    S-->>C: Stream 0: HEADERS :status=200
    Note over C,S: Stream 0 canceled/reset before full body
    S-->>C: Stream 4: HEADERS :status=200 + DATA + FIN
    Note over C,S: QUIC connection can continue with stream 4
```

If the client receives `:status=200` and the stream resets before the complete body arrives, **never treat the download as successful**. Handle truncated transfers, checksums/expected lengths, or application contracts.

### 20.2. HTTP/3 GOAWAY

HTTP/3 sends a **GOAWAY** frame on the control stream to signal stopping new request creation on the connection per rules. This aids graceful shutdown/draining and tells the client to open another connection for future requests.

```mermaid
sequenceDiagram
    participant C as HTTP/3 Client
    participant S as HTTP/3 Server

    C->>S: Bidi stream 0: GET /a
    C->>S: Bidi stream 4: GET /b
    Note over S: Preparing to drain
    S-->>C: Control uni stream: GOAWAY
    Note over C: Do not open new request streams past GOAWAY limit
    S-->>C: Return responses that can finish per rules
    Note over C,S: Close QUIC connection when appropriate
    C->>S: On new QUIC connection: GET /c
```

The final arrow belongs to a **new connection**, not a new stream on the draining connection. GOAWAY is not HTTP `503` and does not guarantee every in-flight request succeeds.

### 20.3. QUIC CONNECTION_CLOSE

QUIC provides **CONNECTION_CLOSE** to terminate the transport connection, carrying an appropriate transport or application error code. It differs from HTTP/3 GOAWAY:

| Signal | Layer | General Meaning |
| --- | --- | --- |
| `GOAWAY` | HTTP/3 | Gracefully stop accepting new streams/requests |
| `RESET_STREAM` | QUIC transport | One stream was reset |
| `STOP_SENDING` | QUIC transport | Peer wants the other side to stop sending data on the stream |
| `CONNECTION_CLOSE` | QUIC transport | Closes the entire QUIC connection |
| HTTP `503` | HTTP semantics | A real HTTP response status |
| HTTP `504` | HTTP semantics | Gateway timeout if this response is generated |

Never map every QUIC error to HTTP `500`; many failures occur **with no HTTP response**.

### 20.4. H3 Error Codes and QUIC Error Codes

HTTP/3 defines application error codes such as `H3_REQUEST_REJECTED`, `H3_FRAME_UNEXPECTED`, and `H3_MESSAGE_ERROR` for applicable situations. QUIC transport also defines its own transport error codes.

**`H3_REQUEST_REJECTED`** has special importance for retries: it indicates the request was rejected **before any application processing** per protocol meaning. However, **never assume every stream reset means unprocessed**; check the exact code and timing.

## 21. Retries, Idempotency, and Lost Responses

QUIC loss recovery delivers bytes reliably while the connection stays up, yet **does not guarantee exactly-once effects for business operations**.

### 21.1. A Committed POST Whose Response Is Lost

```mermaid
sequenceDiagram
    participant C as Mobile Client h3
    participant E as CDN/Gateway
    participant O as Order Service
    participant D as Database

    C->>E: HTTP/3 POST /v1/orders
    E->>O: Forward POST
    O->>D: COMMIT order #123
    D-->>O: Write succeeded
    Note over C,E: QUIC path error/stream reset before response reaches client
    O-->>E: 201 Created + Location
    Note over C: Uncertain whether side effect occurred
```

The client not receiving `201` **does not prove** the order was not created. Retrying `POST` without an idempotency contract carries the same risk of duplicate orders as in HTTP/1.1/2.

### 21.2. Retrying by Method and Actual Outcome

| Method | HTTP Semantics | Retry After QUIC Error |
| --- | --- | --- |
| `GET`/`HEAD` | Safe/idempotent | Generally safe to retry in controlled fashion if transient error and server obeys semantics |
| `PUT`/`DELETE` | Idempotent in intended effect | Check preconditions and side effects; status may differ on next attempt |
| `POST` | Not idempotent by default | Needs server-backed idempotency key or reconciliation |
| `PATCH` | Not idempotent by default | Depends on patch semantics and contract |
| Stream rejected prior to processing per matching code | Dedicated protocol signal | Client may consider retry per rules and API contract |
| Connection lost after sending request | Processing state may be unknown | Never blindly retry write operations |

### 21.3. Idempotency-Key

An API can define:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: create-order-req-001

{"productId":42,"quantity":1}
```

HTTP/1.1 format above is for readability. In HTTP/3, `Idempotency-Key` is a regular header field QPACK-encoded, not a QUIC transport frame.

The server must implement key recognition, payload verification, transaction state storage, and returning the matching outcome. **Simply sending this header does not guarantee exactly-once processing.**

### 21.4. Avoiding Retry Amplification

If client, CDN, gateway, and internal service each retry 3 times on downstream failures, request volume can amplify dramatically. Define the layer responsible for retries, attempt limits, total deadlines, and exponential backoff with jitter, plus reconciliation when responses are lost.

**0-RTT, stream migration, and QUIC ACKs do not replace business retry policies.**

## 22. Connection Timeouts, Idle Timeouts, and Keeping Connections Open

QUIC manages **idle timeouts** and connection state via transport parameters; the application HTTP client may enforce separate request deadlines. These two timers **are not identical**.

| Timeout/Limit Type | Relates To | When Triggered |
| --- | --- | --- |
| DNS/connect attempt | Client/network | Cannot reach endpoint within limit |
| QUIC handshake timeout | QUIC/TLS setup | Connection establishment does not finish |
| QUIC idle timeout | Connection lacks qualifying activity | Connection terminates while idle per policy |
| HTTP request deadline | API/HTTP client | Cancels/times out specific request |
| Application read/write timeout | HTTP stack/IO | No I/O progress per policy |
| Server request processing timeout | Backend handler | Request takes too long to process |
| QPACK blocked-stream wait | Header decoder | HEADERS waiting for dynamic inserts |
| Connection migration/path validation | QUIC transport | Must verify new path, potentially affecting latency |

QUIC has a PING transport frame and policy-driven keepalive capabilities, **not HTTP/1.1 `Connection: keep-alive`**. Never send `Connection: close` as an HTTP/3 header to tell the server to close a UDP socket: HTTP/1.x connection-specific fields are invalid in h3.

## 23. Java: What Java 17 HttpClient Can and Cannot Do

**Java 17**'s `java.net.http.HttpClient` supports HTTP/1.1 and HTTP/2; **it has no `HttpClient.Version.HTTP_3` in the standard Java 17 API**. Thus you cannot take a JDK 17 snippet and claim it opened QUIC/HTTP/3.

### 23.1. Using Java 17 to Practice HTTP Semantics and Check h2/h1 Fallback

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class HttpSemanticsClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest req = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/products/42?locale=vi"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .header("Accept-Language", "vi")
            .GET()
            .build();

        HttpResponse<String> res = client.send(
            req, HttpResponse.BodyHandlers.ofString());

        System.out.println("Actual HTTP version: " + res.version());
        System.out.println("HTTP status: " + res.statusCode());
        System.out.println("Content-Type: " +
            res.headers().firstValue("Content-Type").orElse("(absent)"));
        System.out.println(res.body());
    }
}
```

Explanation:

1. `Version.HTTP_2` requests/prefers h2 per JDK policy; actual outcome may be HTTP/2 or HTTP/1.1 depending on endpoint.
2. `res.version()` only reports the version **on the Java client hop**, not what an origin behind a gateway uses.
3. `res.statusCode()` is the HTTP status, not a QUIC error code.
4. JDK 17 does not magically upgrade the request to HTTP/3 just because the server supports h3.
5. `api.example.test` is an illustrative domain; replace it with an active endpoint you are allowed to test.
6. `BodyHandlers.ofString()` reads the representation body into a string without parsing JSON into objects or proving the CDN called the origin.

### 23.2. Using HTTP/3 in Java Applications Requires a Supporting Implementation

To run an HTTP/3 client/server in Java, you need an **HTTP/3 + QUIC implementation** supported by an appropriate runtime, framework, library, or proxy. Technical requirements can include:

- QUIC transport and integrated TLS 1.3.
- HTTP/3 frames, QPACK, and control/request streams.
- ALPN `h3` and certificate validation.
- UDP networking, connection lifecycle, and flow control/recovery.
- Safe fallback, observability, and retries.

You cannot use a plain Java TCP `Socket` or `SSLSocket` to manually build a QUIC connection; nor is adding an `Upgrade: h3` header like an HTTP/1.1 upgrade sufficient.

### 23.3. Spring Controllers Retain REST Logic

In an architecture with an HTTP/3 gateway in front of a Java origin, controllers can stay unchanged:

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProductController {
    @GetMapping("/v1/products/{id}")
    Map<String, Object> getProduct(@PathVariable long id) {
        return Map.of("id", id, "name", "Product " + id);
    }
}
```

The browser can speak HTTP/3 to the gateway; the gateway decodes and forwards HTTP/2/1.1 to the origin; the controller still receives method/path/headers/body per HTTP semantics.

**Having Spring annotations does not mean the service directly supports UDP/QUIC**; verify infrastructure capabilities and per-hop protocols.

## 24. curl: Checking HTTP/3 on Real Network Paths

Use a `curl` build with HTTP/3/QUIC support to practice against authorized endpoints. Some curl binaries **are not built with HTTP3**; check capabilities first.

### 24.1. Check Build and Protocols

```bash
curl --version
```

Look for the `HTTP3` feature and matching QUIC/TLS backend info. If absent, `--http3` may report **unsupported by binary**, not proof the server lacks support.

### 24.2. Comparing h1/h2/h3

```bash
# Replace illustrative hostname with a real endpoint you are allowed to test.
curl --verbose --http1.1 \
  'https://api.example.test/v1/products/42'

curl --verbose --http2 \
  'https://api.example.test/v1/products/42'

# Only if curl build includes HTTP/3/QUIC:
curl --verbose --http3 \
  'https://api.example.test/v1/products/42'

# Strict HTTP/3 only, no fallback per tool option:
curl --verbose --http3-only \
  'https://api.example.test/v1/products/42'
```

**`--http3` and `--http3-only` differ**: the former permits curl's supported fallback mechanisms; the latter forces attempting h3 exclusively. If UDP is blocked, `--http3-only` can fail while `--http2` succeeds.

### 24.3. Print Actual Version and Status

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version}\n' \
  --http3 'https://api.example.test/v1/products/42'
```

Read the actual version of the request, **not just the flag passed**. If fallback occurred, the result may be HTTP/2 or 1.1.

### 24.4. Observing Alt-Svc and Headers

```bash
# View response headers; endpoint may or may not advertise Alt-Svc.
curl --include --http2 \
  'https://api.example.test/v1/products/42'

# Use a dedicated Alt-Svc cache for the lab exercise, if curl supports it.
curl --verbose --alt-svc altsvc-cache.txt \
  'https://api.example.test/v1/products/42'
```

**Note:** the `altsvc-cache.txt` example may create a local file in a learner's practice environment; it is not an action performed by a worker in this repository. Use it only in a lab directory when specifically observing Alt-Svc; cache contents are managed by the tool.

`Alt-Svc` is an alternative-service hint, **not a redirect**, and does not guarantee curl switches immediately to h3 if backend or network lacks support.

### 24.5. Do Not Confuse Content Compression with QUIC/TLS

```bash
curl --include --compressed --http3 \
  'https://api.example.test/v1/products/42'
```

`--compressed` involves `Accept-Encoding` and handling response **content coding**. It does not "enable QUIC encryption" and is not a flag to "turn on QPACK". QPACK is part of HTTP/3 framing whenever the actual version is h3.

### 24.6. Protect Data in Verbose Logs

`curl --verbose`/`--trace` can print Authorization, cookies, tokens, queries, or personal content if real requests carry them. Mask sensitive data when sharing logs; never put real bearer tokens/secrets into public examples.

## 25. Browser DevTools and Observing the Right Hop

The browser Network panel can show protocols `h3`, `h2`, or `http/1.1`. Behind a CDN:

- **`h3` in the browser** refers to the browser → edge hop.
- It does not prove **edge → origin** uses QUIC.
- It does not prove the response came from the origin rather than CDN cache.
- It does not prove every request on the page used a single QUIC connection.
- A browser can attempt HTTP/3 and fall back depending on network, so different requests can show different versions.

### 25.1. Useful Metrics

| Category | Examples to Inspect | Question Answered |
| --- | --- | --- |
| Protocol adoption | h3/h2/h1 requests, fallback rate | Are clients actually using h3? |
| QUIC handshake | handshake RTT/time, failure reasons | Where is setup slow? |
| UDP/network | loss, RTT, MTU/path issues | Is there network impairment? |
| QUIC streams | active/reset/blocked streams | Are streams canceled or stalled? |
| QPACK | dynamic table usage, blocked header decode | Are HEADERS waiting on inserts? |
| Flow/congestion | MAX_DATA/MAX_STREAM_DATA, bytes-in-flight | Are receive/send limits constraining flow? |
| CDN/cache | HIT/MISS/revalidation, `Age` | Did the request reach the origin? |
| HTTP status | 2xx/3xx/4xx/5xx per hop | Who generated the response? |
| Application | handler/DB latency, transaction state | What was the actual business outcome? |
| Retry | retries, duplicate detection, idempotency | Is there request/side-effect amplification? |

**Do not equate** HTTP/3 handshake success rate with order-creation transaction success rate. Those two metrics live at completely different layers.

## 26. An End-to-End Error Diagnostic Table

| Symptom | Reasonable Hypothesis | What to Verify |
| --- | --- | --- |
| `curl --http3-only` cannot connect | Binary lacks support, UDP blocked, endpoint lacks QUIC/h3 | `curl --version`, UDP path, server config, logs |
| HTTPS h2 works yet h3 fails | QUIC/UDP/ALPN/path issue, not necessarily HTTP API bug | h3 endpoint, network policy, certificate/ALPN |
| First HTTP/3 request is slow | Handshake RTT, Retry, no resumption yet, path loss | Handshake timing, server Retry/validation |
| Requests interrupted on Wi-Fi→cellular switch | Migration/path validation failed or policy restricted | Connection ID/path logs, network transition |
| One download stream stalls, other APIs run | Per-stream loss/flow control/slow handler | Offsets, flow windows, server spans |
| Many streams are all slow | Shared congestion/connection flow control/CPU | RTT/loss, MAX_DATA, backend load |
| HEADERS have not entered HTTP handler | QPACK blocked/decode issue or upstream queue | Encoder stream state, QPACK logs |
| `:status=200` yet body truncated | Unrecovered stream reset/loss, app/gateway cut body | FIN, Content-Length, stream errors |
| H3/QUIC error with no HTTP status | Protocol/transport failure prior to HTTP response | Error code, close/reset, traces |
| Gateway returns `502` | Upstream error | Proxy and origin logs, version translation |
| Gateway returns `504` | Upstream timeout | Backend latency, deadlines, network |
| Browser shows h3, origin shows h1 | Each hop uses a different version | CDN/gateway config |
| CDN returns wrong English variant | Cache variant handling | `Vary: Accept-Language`, cache key |
| POST executed twice | Retry/0-RTT/replay/missing idempotency | Transaction logs, key store, retry settings |

### 26.1. Practical Diagnostic Checklist

1. **URL/authority:** did the client call the right scheme, host, port, path, and query?
2. **Actual protocol:** was `h3` negotiated, or did h2/h1 fallback occur?
3. **TLS 1.3 and ALPN:** did handshake/certificate verification succeed?
4. **UDP/QUIC path:** any packet loss, Retry, anti-amplification, or NAT issue?
5. **Request stream:** stream ID/direction, could HEADERS be decoded?
6. **HTTP/3 framing:** were DATA/trailers/FIN complete?
7. **QPACK:** any blocked header field section or decoder error?
8. **Flow control/congestion:** did stream/connection windows or congestion halt progress?
9. **CDN cache:** HIT/MISS/revalidate? Was an upstream request actually sent?
10. **Proxy:** HTTP version on each hop? Were hop-by-hop fields translated cleanly?
11. **HTTP response:** was a real `:status` returned or only a reset/close/error?
12. **Application:** how far did origin route/auth/DB/transaction execute?
13. **Retry:** is the method idempotent, and are keys/deadlines appropriate?
14. **Privacy:** do traces leak Authorization/cookies/customer data?
15. **Summary:** state the cause backed by per-hop evidence instead of blaming "QUIC bug" for a `504`.

## 27. Common Misconceptions

- **"HTTP/3 is HTTP/2 with TCP swapped for UDP."** Inaccurate. HTTP/3 has its own framing/control/QPACK and QUIC stream/connection semantics.
- **"UDP is unreliable so HTTP/3 is unreliable."** False. QUIC implements ACKs, loss recovery, and reliable streams.
- **"Every HTTP/3 request is one UDP datagram."** False. A request lives on a stream and can span many frames/packets/datagrams.
- **"A QUIC STREAM frame is an HTTP/3 DATA frame."** False. One is a transport frame; the other is an HTTP frame inside the stream's bytes.
- **"HTTP/3 uses the same stream IDs as HTTP/2."** False. Client QUIC bidi streams may be 0,4,8..., while HTTP/2 client streams are typically 1,3,5...
- **"HTTP/3 stream 0 is reserved for SETTINGS like HTTP/2."** False. QUIC stream 0 is a valid client-initiated bidirectional stream.
- **"HTTP/3 uses HTTP/2 CONTINUATION frames."** False. HTTP/3 HEADERS/QPACK use different framing.
- **"HTTP/3 bodies must use `Transfer-Encoding: chunked`."** False. HTTP/3 DATA frames and QUIC stream termination do not use chunked transfer coding.
- **"`Content-Length` is Unicode character count."** False. It relates to byte count per HTTP rules.
- **"Plaintext HTTP/3 can omit TLS like HTTP/1.1 over `http`."** False. QUIC integrates TLS 1.3; no such standard plain-UDP h3 exists.
- **"QUIC's TLS 1.3 is TLS records over TCP."** False. TLS handshake messages travel in QUIC CRYPTO frames.
- **"QUIC Initial encryption makes all data immediately confidential."** False. Initial keys can be derived from public info per QUIC v1.
- **"ALPN `h3` is the name of a QUIC version."** False. ALPN selects the application protocol.
- **"A successful QUIC handshake guarantees HTTP GET returns 200."** False. Routing, auth, caching, and business logic still apply.
- **"HTTP/3 never experiences packet loss."** False. It handles loss via QUIC retransmission/recovery.
- **"HTTP/3 has no HOL at any layer."** False. QPACK, shared congestion/flow control, and applications can still wait.
- **"0-RTT guarantees every request arrives fast without replay."** False. It is optional, rejectable, and carries replay risk.
- **"`POST` over 0-RTT is always safe because TLS is present."** False. Early-data policies, idempotency, and replay protection are required.
- **"QUIC connection migration is always uninterrupted."** False. Depends on path validation, policies, and infrastructure.
- **"Connection ID is the user ID."** False. It is a transport identifier.
- **"QUIC Retry is HTTP redirect 307."** False. Retry handles address validation.
- **"`GOAWAY` is status 503."** False. GOAWAY manages the HTTP/3 connection lifecycle.
- **"`RESET_STREAM` forces closing the whole QUIC connection."** Not necessarily. Just one stream may be canceled.
- **"HTTP status 200 proves the body is complete."** False. Complete DATA and stream termination are required.
- **"Java 17 HttpClient supports `Version.HTTP_3`."** False. Standard Java 17 API lacks `HTTP_3`.
- **"`curl --http3` always forces h3 to succeed."** False. Depends on build, tooling, network, endpoint, and fallback policy.
- **"`Alt-Svc` is a redirect."** False. It is an alternative-service advertisement.
- **"Browser seeing h3 means Java origin also uses h3."** False. CDNs/gateways can translate versions.
- **"HTTP/3 changes `Cache-Control`/`ETag`/`304` rules."** False. HTTP caching semantics stay identical.
- **"Using QPACK means JSON is already gzipped."** False. QPACK compresses header fields; content coding compresses bodies.
- **"Losing a POST response means the origin did not commit."** False. Reconciliation/idempotency checks are needed before retrying.

## 28. Self-Check Scenarios

**Scenario A.** A client sends three GETs over a single QUIC connection using client bidi stream IDs 0, 4, and 8. How many HTTP requests are there? How many TCP connections?

**Scenario B.** A QUIC packet carrying STREAM bytes of stream 0 is lost. Stream 4 has received all bytes needed to decode and process. Must stream 4 wait for stream 0 to retransmit solely because packet 0 was lost?

**Scenario C.** HTTP/3 HEADERS for a stream arrive, yet the QPACK decoder lacks the needed dynamic entry. Is this HTTP error 504 or another state?

**Scenario D.** Through which QUIC frame does HTTP/3 TLS ClientHello travel? Is it a TLS record wrapping TCP?

**Scenario E.** QUIC Initial packets are key-protected. Can we conclude Initial contents are confidential against a passive observer?

**Scenario F.** Client and server both support QUIC, yet ALPN does not choose `h3`. Can we call that an HTTP/3 connection?

**Scenario G.** A server advertises `Alt-Svc: h3=":443"; ma=86400`. Is this a redirect? Must the client switch to h3 immediately?

**Scenario H.** `curl --http3-only` fails while `curl --http2` succeeds. Can we declare the REST API broken? What are the first three checks?

**Scenario I.** Java 17 `HttpClient.Version.HTTP_2` sends a request to a domain where browsers use h3. Does Java automatically switch to HTTP/3?

**Scenario J.** An HTTP/3 response has `:status=200`, `content-length=9`, yet the client receives only 5 body bytes before stream reset. Is the response complete?

**Scenario K.** A QUIC connection moves from Wi-Fi to cellular. How can connection IDs and path validation help? Why is success still not guaranteed?

**Scenario L.** A QUIC server has not yet validated a client's address and has received 1,200 bytes. What does the 3× anti-amplification limit mean? Does it cap HTTP body sizes?

**Scenario M.** An HTTP/3 payment POST is sent in 0-RTT. What is the impact of replay and how should the API prevent it?

**Scenario N.** An endpoint returns `425 Too Early` for early data. Is that an HTTP status or a QUIC error code?

**Scenario O.** An HTTP/3 control stream sends SETTINGS. Is that an HTTP `GET` request on stream 0?

**Scenario P.** A gateway receives h3/QPACK from a browser and forwards h2/HPACK to the origin. Do QPACK and HPACK share dynamic tables?

**Scenario Q.** A browser sends a conditional GET with `If-None-Match`, and the origin returns `304`. Does HTTP/3 make `304` carry a JSON body?

**Scenario R.** A CDN gets a cache HIT when a browser calls HTTP/3 GET. Can we conclude the origin just received an HTTP/3 request?

**Scenario S.** A QUIC connection has two streams; one gets `RESET_STREAM`, while the other completes. Must the whole connection be considered failed?

**Scenario T.** An HTTP/3 server sends GOAWAY and prepares to shut down. Do all in-flight requests necessarily receive HTTP 503?

**Scenario U.** A gateway returns `504 Gateway Timeout` to a browser using h3. Can we conclude this is a QUIC handshake failure?

**Scenario V.** A client receives HTTP/3 `308` with `Location`. Does following the redirect belong to QUIC transport or HTTP client semantics?

**Scenario W.** An HTTP/3 response stream contains `content-encoding=br` and a QPACK field section. Which mechanism compresses the body, and which compresses headers?

**Scenario X.** A client receives `201 Created` from a gateway for an order-creation POST, and then the connection closes. Does that automatically turn `201` into an error?

**Scenario Y.** A client's order-creation POST reached the origin; the origin committed, yet the client never received the response due to a path failure. May the exact request be retried without checking anything?

**Scenario Z.** A client uses the same QUIC connection for two requests with `accept-language=vi` and `en`. Can the server return different languages? What must caches watch out for?

### Suggested Answers

1. **A:** Three HTTP requests on three bidirectional QUIC streams, sharing **one QUIC connection over UDP**, with zero TCP connections needed for that h3 hop.
2. **B:** Not necessarily. QUIC reassembles per stream, so stream 4 can progress once it has valid data, though streams still share congestion/flow limits.
3. **C:** Likely **QPACK blocked header decode** waiting for an insert, not automatically HTTP `504`.
4. **D:** QUIC **CRYPTO frames** at appropriate encryption levels, not a TLS record layer over TCP.
5. **E:** No. QUIC v1 Initial protection uses keys derived from public info, unlike confidentiality of protected 1-RTT application data.
6. **F:** Insufficient to call it h3; ALPN `h3` and HTTP/3 semantics/frames over QUIC are required.
7. **G:** Not a redirect. The client may choose to try the alternative service per policy; immediate switching is not mandatory.
8. **H:** No. Check curl's HTTP3 build support, UDP/network path, and h3 endpoint/ALPN/certificate.
9. **I:** No. Standard Java 17 API only supports h1/h2; browsers can use h3 via another stack.
10. **J:** No. Body is short relative to metadata/framing and reset before completion.
11. **K:** Connection ID/path validation help keep the connection alive when the path changes, subject to server policy, network, NAT, and transport state.
12. **L:** Limits the server from sending too many bytes to an unvalidated address; not a cap on HTTP response body size for the whole session.
13. **M:** Early data can be replayed, causing duplicate payments. Never blindly allow unsafe operations in 0-RTT; enforce anti-replay, idempotency, and reconciliation.
14. **N:** `425 Too Early` is an HTTP response status.
15. **O:** No. A control stream is a unidirectional QUIC stream for HTTP/3 SETTINGS/GOAWAY, not an HTTP request.
16. **P:** No. Each hop/direction has its own compression context; the proxy decodes and re-encodes.
17. **Q:** No. `304` has no response body; the cache uses its stored representation.
18. **R:** No. The CDN may serve from cache without forwarding to the origin.
19. **S:** Not necessarily. QUIC can cancel one stream while other streams keep running.
20. **T:** No. GOAWAY relates to draining and accepting new streams, rather than generating HTTP `503` for all requests.
21. **U:** No. `504` is an HTTP response generated by a gateway on upstream timeout; handshake failures typically lack an HTTP status.
22. **V:** Following redirects belongs to HTTP client semantics; a new request to Location may use an appropriate connection.
23. **W:** `br` compresses the representation/body; QPACK compresses the field section.
24. **X:** No. Once the `201` response is complete, closing the connection afterward can be normal.
25. **Y:** No. The server may have committed; check idempotency key/transaction state before retrying.
26. **Z:** Yes. Header fields belong to each request/stream; caches need `Vary: Accept-Language` when variants depend on language.

---

**Remember:** **HTTP/3 preserves HTTP semantics** while transmitting messages as **HEADERS/DATA frames over QUIC streams**. **QUIC runs over UDP**, providing reliability, flow/congestion control, connection IDs/path validation, and **integrated TLS 1.3** via CRYPTO frames, typically negotiating **ALPN `h3`**; it is not TLS records wrapping TCP. **Bidirectional request streams** let multiple responses progress on one connection without being bound by a shared TCP byte order, yet **QPACK, flow control, congestion, and backends** can still introduce waits. **0-RTT carries replay risk**, migration does not guarantee every path, and closing one stream does not mean closing the whole connection. When investigating errors, identify **whether it is an HTTP status or QUIC/TLS error, whether the request completed, which hop used which protocol, and whether business side effects may have occurred** before retrying.
