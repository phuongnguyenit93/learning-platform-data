# HPACK and QPACK: Header Compression Roles in HTTP/2 and HTTP/3

When a client calls dozens of endpoints on the same API, requests frequently repeat `:authority`, `accept`, `accept-language`, `user-agent`, `cookie`, or `authorization`. Sending these raw strings on every request can waste many bytes, especially for requests with tiny bodies. **HPACK** in HTTP/2 and **QPACK** in HTTP/3 address part of that cost by **encoding/compressing HTTP header fields**.

However, they **do not compress JSON bodies in place of `gzip`**, **are not HTTP caches**, **do not alter URL, method, or status semantics**, and **do not guarantee every request will be faster**. Interestingly, HPACK and QPACK share the goal of efficient header compression yet had to be designed differently because HTTP/2 transmits over **one ordered TCP byte stream**, whereas HTTP/3 places messages on **multiple independent QUIC streams**.

This lesson belongs to the **Connections and Versions** chapter of the **HTTP request–response fundamentals** module. To connect this knowledge to the complete request–response journey, we will look at URL, method, status, fields, body, caching, redirects, content negotiation, proxies, and transport errors. The focus is knowing **which fields are compressed, where compression tables live, which dependencies can make decoding wait, and how to read errors at the right layer**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **why compressing header fields is useful** when multiple HTTP requests share one connection.
2. Distinguish **header field**, **header field section**, **encoded header block**, **DATA/body**, **HTTP cache**, and **TLS encryption**.
3. Describe **HPACK**: static table, dynamic table, indexed/literal representations, Huffman coding, and encoder–decoder contexts.
4. Understand why HTTP/2 can use HPACK when header blocks have a **consistent transmission/decoding order on one connection**.
5. Describe **QPACK** in HTTP/3: static table, dynamic table, **encoder stream**, **decoder stream**, and field sections on request streams.
6. Explain **Required Insert Count**, **Base**, and **blocked streams** when a field section references an entry that has not yet reached the decoder.
7. Understand how `SETTINGS_QPACK_MAX_TABLE_CAPACITY`, `SETTINGS_QPACK_BLOCKED_STREAMS`, and decoder acknowledgments limit dependencies.
8. Compare HPACK and QPACK on transport mechanics, errors, resources, and security issues such as compression side channels.
9. Analyze HTTP semantics across proxies accurately: methods, pseudo-headers, statuses, `ETag`/`304`, `Vary`, redirects, and content negotiation.
10. Inspect versions/responses with Java `HttpClient` and `curl` without confusing decoded header output with raw wire bytes.

## 2. A Small HTTP Request That Repeats Lots of Metadata

Consider a familiar JSON request:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
User-Agent: ProductMobile/2.0
Authorization: Bearer <redacted>

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, max-age=30
ETag: "product42-v7"
Vary: Accept-Language

{"id":42}
```

If the client follows with `GET /v1/products/43`, fields such as `Host`, `Accept`, and `User-Agent` may stay identical. In HTTP/1.1, they are still normally expressed as text lines on every request. HTTP/2/3 offer a more byte-efficient representation by **referencing common fields or fields that appeared previously in the matching compression context**.

**Never use real tokens in learning examples.** `<redacted>` is a placeholder; credentials are sensitive data requiring dedicated policies for encoding and logging.

### 2.1. Field Compression Is Only One Layer of Request–Response

```mermaid
flowchart TB
    A["HTTP semantics\nGET, URL, 200/404, Content-Type, ETag"] --> B["Header field section\nPseudo-headers + regular fields"]
    B --> C{"HTTP version?"}
    C --> D["HTTP/2\nHPACK"]
    C --> E["HTTP/3\nQPACK"]
    D --> F["HEADERS/CONTINUATION frames\nHTTP/2 streams over TCP"]
    E --> G["HEADERS frames\nHTTP/3 streams over QUIC"]
    A --> H["Representation body\nJSON, HTML, PDF, bytes"]
    H --> I["Content-Encoding if any\ngzip/br"]
    I --> F
    I --> G
```

The diagram splits two branches:

- **Header field compression:** HPACK/QPACK handle HTTP message metadata.
- **Content coding:** `gzip`/`br` handle the representation body when negotiated and used.

A request can use **both** mechanisms, only one, or neither.

## 3. Four Foundational Concepts

| Term | Meaning | Example |
| --- | --- | --- |
| **Header field** | One field name and value per HTTP semantics | `accept: application/json` |
| **Header field section** | Set/sequence of fields in a message section, including applicable pseudo-headers | Request HEADERS on stream 1 |
| **Header compression context** | Encoder/decoder state, including dynamic table and limits | Entries added from prior field sections |
| **Encoded field block** | Compact representation of a field section sent via framing | HPACK/QPACK bytes in HEADERS |

Do not equate a **field section** with a single **frame**: a field section can contain many fields, and in HTTP/2 may span HEADERS plus CONTINUATION frames. In HTTP/3, a HEADERS frame holds a QPACK-encoded field section, yet decoding may also depend on **QPACK encoder-stream instructions**.

### 3.1. A Field Name Can Repeat with Different Values

Example:

```text
Stream 1 request:
  :method = GET
  :authority = api.example.test
  accept = application/json
  accept-language = vi

Stream 3 request:
  :method = GET
  :authority = api.example.test
  accept = application/json
  accept-language = en
```

Not every field matches identically:

- `:method=GET` and `accept=application/json` may match completely.
- `accept-language` has **different values**, so it may need a different encoding.
- `:path` usually differs between resources.
- `authorization` can differ per user and is sensitive, so it should not be referenced/indexed indiscriminately.

Field compression lowers representation overhead **without removing fields from HTTP semantics**. After decoding, the server must still observe exact metadata for each request.

## 4. Why Doesn't HTTP/1.1 Have HPACK?

HTTP/1.1 represents request/status lines and header fields as text:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

It supports persistent connections and body framing, yet **has no built-in HPACK or QPACK**. If you see `Content-Encoding: gzip` in an HTTP/1.1 response, that is compressing the **representation body** (e.g., HTML/JSON), not HPACK for header fields.

HTTP/2 replaces textual start lines with pseudo-headers and binary framing; because multiplexing repeats many header fields, it defines **HPACK**. HTTP/3 retains HTTP semantics and many frame/stream concepts while running on QUIC, so it adopts **QPACK**, designed for QUIC streams arriving at independent paces.

### 4.1. Versions Are Selected Per Hop

```mermaid
flowchart LR
    B["Browser"] -->|"HTTP/3 + QPACK"| E["CDN Edge"]
    E -->|"HTTP/2 + HPACK"| G["Gateway"]
    G -->|"HTTP/1.1 text headers"| O["Origin"]
```

In this architecture, **one logical HTTP request** may be **decoded and re-encoded multiple times**:

1. The CDN decodes QPACK from the browser.
2. The CDN converts the message to HTTP/2 toward the gateway using HPACK.
3. The gateway converts the message to HTTP/1.1 for the origin.

There is no **end-to-end HPACK/QPACK dynamic table** spanning across proxies. Each dynamic table belongs to its own connection/direction context.

## 5. What Is HPACK?

**HPACK** is HTTP/2's compression mechanism for **header field sections**. It exploits repeated fields by combining:

- **Static table:** a predefined table of common fields, identical on encoder and decoder.
- **Dynamic table:** a table of field entries added during exchanges on the same connection/direction.
- **Indexed representations:** referencing a field name/value already present in a table.
- **Literal representations:** sending the name/value (or just value) when no full matching entry exists.
- **Huffman coding:** an optional string-encoding scheme to shrink sizes when beneficial.
- **Table sizing and eviction rules:** preventing the dynamic table from growing unboundedly.

HPACK is specified in **RFC 7541**. It is part of the HTTP/2 framing ecosystem, not an HTTP method, status code, or header field named `HPACK`.

### 5.1. Static Table

HPACK defines a **static table** containing common entries such as frequent pseudo-header fields and common regular header names/values. Both encoder and decoder **know this table from the specification**, so table definitions never need to be sent over the network.

Conceptual example:

```text
Header field to represent: :method = GET
=> HPACK can represent this with one indexed static-table entry.

Header field to represent: content-type = application/json
=> Can use name from matching table + literal value,
   or another encoding chosen by the encoder.
```

**Do not infer numeric indices from this textual illustration.** Actual index values, flagging rules, and wire bytes require an RFC-compliant HPACK decoder; this is strictly a logical explanation.

### 5.2. Dynamic Table

The dynamic table holds entries the encoder chooses to insert into the context so **subsequent** header blocks can reference them:

```text
Header section A:
  :authority = api.example.test
  accept = application/json
  x-client-version = 2.0

The encoder may choose to index appropriate entries.

Header section B:
  :authority = api.example.test
  accept = application/json
  x-client-version = 2.0

Known entries can be referenced, saving transmitted bytes.
```

"May" is deliberate because **an encoder is not forced to index every header**. It may opt for static-table references, literal without indexing, or avoid indexing volatile and sensitive fields.

### 5.3. Size of a Dynamic Table Entry

An entry has accounting overhead beyond raw text byte length:

```text
Entry size in the HPACK model:
  32 + byte_length(field_name) + byte_length(field_value)
```

The **32-byte overhead** covers per-spec accounting. If an entry exceeds table capacity, encoder/decoder follow capacity/eviction rules; additions cannot grow endlessly.

**Note:** this is the size calculation of a **dynamic table entry**, not HTTP body `Content-Length` or HTTP cache storage capacity.

### 5.4. Eviction and Table Lifecycle

The dynamic table operates with size limits and evicts older entries when needed:

```mermaid
flowchart TD
    A["Encoder wants to add field entry"] --> B{"Entry fits capacity?"}
    B -->|"No"| X["Cannot retain that entry in table per rules"]
    B -->|"Yes"| C{"Space available in table?"}
    C -->|"Yes"| D["Insert entry"]
    C -->|"No"| E["Evict old entries per rules"]
    E --> D
    D --> F["Later header blocks can reference entry"]
```

Key things to remember:

- Entries can persist across **many HTTP requests** on the same connection/direction.
- Entries can be evicted when the table needs room.
- A new connection starts a **fresh compression context**; never assume old table state transfers to a new connection.
- The dynamic table is a **compression tool**, not a user session store or HTTP response cache.

## 6. HPACK Encoding: Indexed, Literal, and Never-Indexed

An HPACK encoder has multiple ways to represent a field.

### 6.1. Indexed Field

When a complete field name/value already exists in a table, the encoder can emit an **index reference**. Instead of resending name and value as raw strings, it sends a shorter reference.

```text
Before:
  :method = GET

Encoded model:
  INDEX(static-table entry for :method=GET)

After decoding:
  :method = GET
```

This is learning pseudocode, **not HPACK wire syntax**.

### 6.2. Literal with Indexing

When a field is likely to repeat in later requests, the encoder can **send the literal name/value and add an entry to the dynamic table**. The decoder performs the matching update while decoding, keeping both sides synchronized.

```text
Field: x-client-version = 2.0
Encoder: literal with incremental indexing
Decoder: recover field + update dynamic table

Next header section:
Encoder: can reference that dynamic entry
```

Indexing a custom field like `x-client-version` is merely an illustration. In production, whether to index a field depends on repetition frequency, size, variability, and security.

### 6.3. Literal Without Indexing

Fields that rarely repeat or should not stay in the table can be encoded as literal **without indexing**. They are still transmitted and decoded at the receiver, without creating a future dynamic entry via that mechanism.

### 6.4. Never Indexed and Sensitive Information

HPACK defines a **never-indexed** literal form to indicate a field must not be re-encoded with indexing by intermediaries. This helps when sensitive data poses risks if placed into a shared compression table.

```text
Authorization: Bearer <redacted>

Design goal:
  Avoid placing secrets into the dynamic table for later reuse.
  Consider safe never-indexed/literal forms.

Does not mean:
  Secrets are automatically end-to-end encrypted.
  No compression side channels exist.
  TLS or log-redaction policies become unnecessary.
```

**Never-indexed is not a magic privacy switch.** It mitigates certain referencing/indexing risks yet **does not replace TLS, data minimization, or threat-model-appropriate side-channel controls**.

### 6.5. Huffman Coding

HPACK includes Huffman coding to encode strings when advantageous. Huffman here is a **character-encoding scheme for field names/values inside header blocks**; it does not mean the server automatically compresses JSON response bodies.

Encoders choose whether to apply it; never conclude a field "is Huffman-coded" merely because a request runs over HTTP/2.

## 7. HPACK Is Stateful per Connection and Direction

An HTTP/2 connection transmits **bidirectionally**. Each header-compression direction has **its own encoder–decoder context**, because client and server send different sets of headers.

```mermaid
flowchart LR
    CE["Client encoder\nTable for C→S direction"] -->|"HPACK header blocks"| SD["Server decoder\nMatching C→S table"]
    SE["Server encoder\nTable for S→C direction"] -->|"HPACK header blocks"| CD["Client decoder\nMatching S→C table"]
```

There is no single global dynamic table shared across both directions that client and server mix together. One context serves request headers in one direction, and another serves response headers in the opposite direction, each maintaining its own state.

### 7.1. State Synchronization via Header Block Order

In HTTP/2, frames from multiple streams travel over **one ordered TCP byte stream**. Header blocks are received and decoded in connection order. If the encoder adds an entry in one header block and references it in a later header block, the decoder reconstructs the matching table in sequence.

```mermaid
sequenceDiagram
    participant C as HTTP/2 Encoder
    participant S as HTTP/2 Decoder

    Note over C,S: One direction of one TCP connection
    C->>S: Stream 1 HEADERS: literal + indexing entry A
    Note over S: Decode and update dynamic table A
    C->>S: Stream 3 HEADERS: index referencing A
    Note over S: Has A so recovers header field
```

This logical example shows HPACK relies on **ordered state synchronization**. It does not mean each request must wait for the previous request's **final response**: HTTP/2 still multiplexes requests and responses using stream IDs.

### 7.2. HTTP/2 HEADERS and CONTINUATION

A header block can span multiple frames:

```text
Stream 1:
  HEADERS (starts header block, no END_HEADERS yet)
  CONTINUATION (next part)
  CONTINUATION (final part, END_HEADERS)
```

In HTTP/2, while a header block is incomplete, required CONTINUATION frames must appear **contiguously per rules**; never interleave DATA of another stream inside a sequence lacking `END_HEADERS`.

This ensures the decoder ingests header blocks in clean order, while **streams** still multiplex at valid boundaries.

### 7.3. HEADERS Differs from DATA

```text
HTTP/2 request stream 1:
  HEADERS (HPACK field section)    :method GET, :path /v1/products/42
  END_STREAM for bodyless request direction

HTTP/2 response stream 1:
  HEADERS (HPACK field section)    :status 200, content-type application/json
  DATA                             {"id":42}
  END_STREAM
```

Never feed DATA bytes into an HPACK decoder. **Header compression applies only to field sections**, not message bodies.

## 8. HPACK Limits: Table Size, Header Size, and CPU

### 8.1. SETTINGS_HEADER_TABLE_SIZE

HTTP/2 defines `SETTINGS_HEADER_TABLE_SIZE` to advertise the **peer's dynamic table size limit per rules**. The default is typically specified as **4096 octets** before SETTINGS changes take effect; actual configured sizes vary by implementation and direction.

A larger table **is not automatically faster**:

- It can leverage more repeated entries.
- It consumes more memory.
- It incurs maintenance/eviction and lookup costs.
- Rapidly changing fields can cause table "thrashing", lowering compression efficiency.
- Sensitive fields require cautious representation policies, not "index everything to save bytes".

### 8.2. Small Compressed Size Does Not Mean Few Decoded Fields

An encoded header block can be **tiny** due to table references, yet expand upon decoding into **many fields or huge values**. Servers must enforce resource limits on the **decoded header list**, not only inspect compressed wire bytes.

Relevant limits include:

- Maximum field section / header list size per HTTP version/stack.
- Field count limits.
- Field name/value size limits.
- Decoding CPU and memory allocation caps.
- Header count/metadata policies at CDN, gateway, and origin.

`431 Request Header Fields Too Large` may be returned when the server sends an HTTP response for oversized headers, though some protocol/framing violations can also trigger stream/connection errors **with no HTTP status**.

### 8.3. Wire Size Differs from Application Processing Cost

Header compression reduces **transmitted bytes**, yet the server must still:

1. Decode the header block.
2. Validate pseudo-headers and field syntax.
3. Authenticate, authorize, and route.
4. Determine content negotiation and caching policies.
5. Run business logic and return a response.

HPACK does not eliminate the cost of checking authorization, deserializing bodies, or querying databases.

## 9. Why Does HTTP/3 Need QPACK Instead of Keeping HPACK?

HTTP/3 runs over **QUIC over UDP** and uses multiple QUIC streams. QUIC allows one stream's data to be delivered up to the application **more independently** of other streams' data, even though they share one QUIC connection and congestion control.

If header compression relied strictly on "header block A must always decode before header block B" across independent streams, a problem could arise:

- Request B arrives before request A because QUIC streams progress independently.
- B references a dynamic entry the decoder only learns after processing A.
- B has to wait for A, inadvertently reintroducing **head-of-line blocking at the header compression layer** back into HTTP/3.

**QPACK** was designed for header sections and table updates arriving **out of order across QUIC streams**. It separates dynamic table updates from HEADERS field sections onto a **dedicated encoder stream**, paired with acknowledgments and dependency limits.

QPACK is specified in **RFC 9204**. QPACK and HPACK are not two names for the same byte format: **they differ in synchronization mechanics, static tables, and wire representation**.

### 9.1. The Transport Path Changes

```mermaid
flowchart TB
    H["Same HTTP semantics\nGET, :status, ETag, body"] --> V{"Version"}
    V --> A["HTTP/2: HPACK"]
    A --> T["HEADERS/CONTINUATION\nOne TCP byte stream"]
    V --> B["HTTP/3: QPACK"]
    B --> Q["HTTP/3 HEADERS frames on QUIC request streams"]
    B --> E["QPACK encoder stream\nTable updates"]
    B --> D["QPACK decoder stream\nACK/feedback"]
    Q --> U["QUIC over UDP"]
    E --> U
    D --> U
```

HTTP/3 has HEADERS frames, yet **does not use HTTP/2 CONTINUATION frames** for header blocks in the old way. An HTTP/3 HEADERS frame holds a QPACK-encoded field section; the decoder may need to wait for matching table data.

## 10. QPACK: Three Operational Components

QPACK relies on:

1. QPACK's **Static table**: a predefined set of common fields known to both encoder and decoder.
2. **Dynamic table**: field entries that can be inserted/duplicated and referenced to shrink later field sections.
3. **Two dedicated unidirectional streams** per compression direction: the **encoder stream** carrying table management instructions and the **decoder stream** returning feedback on field sections/table state.

### 10.1. QPACK Static Table

QPACK has **its own static table**; you cannot port HPACK index numbers to QPACK. It holds entries common in HTTP/3, such as pseudo-headers and frequent regular header values.

```text
Conceptual example:
  :method = GET
  :status = 200
  content-type = application/json

A QPACK encoder can use static-table references
if the matching entry exists, or encode an appropriate literal.
```

No dynamic-table update is needed to use the static table. Therefore, static references are useful when wanting to **avoid depending on instructions not yet received by the decoder**.

### 10.2. QPACK Dynamic Table

Similar in goal, the dynamic table stores entries for future reference. However, QPACK transmits **table-update instructions on the encoder stream**, rather than only implicitly updating the table in the decoding order of header blocks like HPACK.

This is a major architectural difference.

### 10.3. Encoder Stream

An endpoint sends **encoder instructions** over a **dedicated unidirectional QUIC stream** to the receiver. Instructions can:

- Insert a field entry using a **name reference**.
- Insert an entry with a **literal name**.
- **Duplicate** a dynamic table entry.
- **Set Dynamic Table Capacity** within negotiated bounds.

The encoder stream **does not carry JSON HTTP responses** and is not a QUIC request stream.

### 10.4. Decoder Stream

The decoding peer uses a **unidirectional QUIC stream in the reverse direction** to send feedback to the encoder, such as:

- **Section Acknowledgment:** signals a field section has been decoded per rules.
- **Stream Cancellation:** signals a field section/stream was canceled so references may be released.
- **Insert Count Increment:** informs the encoder of progress on dynamic table inserts received/applied.

Feedback lets the encoder track which entries the decoder knows about and manage eviction and blocked-stream budgets safely.

### 10.5. Each Direction Has Its Own Encoder/Decoder Pair

```mermaid
flowchart LR
    CE["Client QPACK encoder"] -->|"Encoder stream C→S"| SD["Server QPACK decoder"]
    SD -->|"Decoder stream S→C: ACK/cancel/increment"| CE
    SE["Server QPACK encoder"] -->|"Encoder stream S→C"| CD["Client QPACK decoder"]
    CD -->|"Decoder stream C→S: ACK/cancel/increment"| SE
```

The client has an encoder to compress **request field sections** and a decoder to decompress **response field sections**. The server has the opposite roles. These contexts **never share one global dynamic table across all users or connections**.

## 11. QPACK Field Sections Are Sent on HTTP/3 Request Streams

An ordinary HTTP/3 request may look like:

```text
HTTP/3 request stream:
  HEADERS frame:
    QPACK-encoded field section
    :method    GET
    :scheme    https
    :authority api.example.test
    :path      /v1/products/42
    accept     application/json

  DATA frames if request has a body
```

An equivalent HTTP/3 response:

```text
Same HTTP/3 request stream:
  HEADERS frame:
    QPACK-encoded field section
    :status       200
    content-type  application/json

  DATA frame:
    {"id":42}

  Stream terminates per HTTP/3/QUIC rules.
```

The field names/values shown here are **logical decoded representations**. An actual QPACK field section is encoded bytes, not text lines with `:` sent verbatim over UDP.

### 11.1. A Field Section Can Use Only Static/Literal Entries

An encoder can choose **not to reference dynamic entries**:

```text
HEADERS on stream 0 (request stream model):
  static reference   :method=GET
  literal            :authority=api.example.test
  literal            :path=/v1/products/42
  static/literal     accept=application/json

The decoder has everything needed to process without waiting for dynamic inserts.
```

"Stream 0" here is an **illustrative QUIC stream identifier**, not HTTP/2's stream 0 reserved for connection frames. QUIC stream IDs follow their own numbering; never mechanically apply "HTTP/2 stream 0 cannot carry requests" to QUIC.

### 11.2. Field Section Referencing the Dynamic Table

When a field section references a dynamic entry:

```text
Encoder stream:
  INSERT entry A: :authority = api.example.test

HTTP/3 request stream:
  HEADERS: reference dynamic entry A
```

The decoder must have entry A before it can recover that field. If HEADERS arrives **before** the instruction creating A, the decoder must **wait** per QPACK rules. This is the source of a **QPACK blocked stream**.

## 12. Required Insert Count and Base: Meaning to Understand

A QPACK field section carries a **prefix** telling the decoder what it needs to interpret dynamic references, specifically:

- **Required Insert Count:** the number of inserts the decoder must possess to decode a field section referencing dynamic entries.
- **Base:** the reference point for resolving relative dynamic-table indices inside the field section.

Actual values are encoded per QPACK rules with required transforms and bounds; this lesson focuses on meaning, **not simulating raw wire bytes**.

### 12.1. Why Required Insert Count Matters

```text
Decoder knows dynamic entries after 5 inserts.

A HEADERS field section needs an entry from insert #7:
  The matching Required Insert Count exceeds current known state.

=> Cannot fully decode the field section yet.
=> Wait for missing encoder-stream instructions,
   within configured blocked-streams limits.
```

You cannot skip an unknown entry and route a request with a missing `:authority`: doing so could select the wrong resource, break authorization, or create parsing ambiguity.

### 12.2. Base Is Not an HTTP Base URL

The name **Base** in QPACK is **not** an HTML base URL, request scheme/authority, or application `Content-Base`. It is the anchor point used to resolve relative dynamic-table references in a header field section.

Distinguish:

| Term | Meaning |
| --- | --- |
| QPACK **Base** | Anchor for decoding dynamic table indices |
| URL scheme | `http`/`https` of target URI |
| URI authority | Host/port of resource |
| `:path` | Path and query of request |
| Required Insert Count | Dynamic table insert count needed to decode |

### 12.3. Do Not Compute Indices from Request Sequence Numbers

The second request does not mean QPACK index equals 2; stream ID 5 does not mean five dynamic inserts happened. **Stream IDs**, **insert counts**, and **HTTP request IDs** are independent identifier spaces.

## 13. A QPACK Blocked Stream Scenario: Why Does It Happen?

Suppose a client sends two QUIC streams sharing an authority. The encoder decides to add dynamic entry A and reference it in a HEADERS field section.

```mermaid
sequenceDiagram
    participant CE as Client QPACK encoder
    participant ES as QUIC encoder stream C→S
    participant RS as QUIC request stream C→S
    participant SD as Server QPACK decoder

    CE->>ES: INSERT A (:authority=api.example.test)
    CE->>RS: HEADERS field section referencing A
    Note over RS,SD: HEADERS arrives before INSERT A instruction
    RS->>SD: Field section needs dynamic entry A
    Note over SD: A unknown → stream is blocked until entry arrives
    ES->>SD: INSERT A arrives and is processed
    Note over SD: Field section can now finish decoding
    SD-->>CE: Section Acknowledgment via decoder stream
```

This diagram **does not depict exact real packet ordering**. It illustrates that encoder-stream data and request-stream data can reach the decoder at different paces in QUIC, so HEADERS may wait for table updates.

**Blocked stream** here means **the QPACK decoder cannot yet decode that stream's field section**. It does not mean:

- The database is slow.
- The gateway returned HTTP `504`.
- TCP-level HOL on a single byte stream.
- Every QUIC stream is stuck together.
- The application is permanently deadlocked.

Once the table update arrives in time within allowed limits, the decoder proceeds normally.

## 14. QPACK Reduces Dependencies with Encoding Choices

QPACK does not blindly chase maximum compression at all costs. Encoders balance **compression ratio**, **waiting risk**, **bandwidth**, and **resources**.

### 14.1. Use Static Table or Literals

To avoid dynamic dependencies, fields can be encoded using **static references** or **literals**. Such field sections decode more predictably since they do not wait on unarrived dynamic table entries.

### 14.2. Reference Only Entries Known to the Decoder

An encoder can restrict itself to dynamic entries confirmed known by the decoder, reducing the chance of blocked streams.

### 14.3. Limit How Many Streams May Block

HTTP/3/QPACK defines `SETTINGS_QPACK_BLOCKED_STREAMS`. It advertises the maximum number of streams permitted to block awaiting dynamic entries unknown to the decoder per QPACK mechanics.

**Its default when unadvertised is 0** per rules. That means the encoder must not create dependencies that would cause blocked streams beyond the limit. When a peer advertises a higher limit, the encoder can leverage dynamic referencing more aggressively within bounds.

### 14.4. Precondition for Using the Dynamic Table

`SETTINGS_QPACK_MAX_TABLE_CAPACITY` advertises the maximum dynamic table capacity the decoder supports. Without SETTINGS granting dynamic table capacity, **the default limit is 0**.

That does not mean HTTP/3 lacks header compression: **QPACK still has its static table and literal encodings**. It only restricts **dynamic table** usage when capacity has not been granted.

### 14.5. Three Strategy Selection Scenarios

| Situation | Possible Choice | Trade-off |
| --- | --- | --- |
| First request, few repeated fields | Static + literal | Fewer dependencies, possibly more bytes |
| Repeated authority and client metadata | Appropriate dynamic entries | Saves bytes later, requires table state |
| Lossy network, low-latency requirement | Avoid unacknowledged refs | Fewer blocked streams, potentially lower compression ratio |
| Sensitive/highly variable fields | Appropriate literal/never-indexed policy | Avoids storing secrets, forfeits some compression gain |
| Decoder dynamic capacity = 0 | Static/literal | No dynamic table used |
| Max blocked streams = 0 | No blocking refs | Relies on ACK/known state or static/literal |

**No single configuration suits all workloads.** Tuning for header-heavy HTML differs from APIs with tiny request bodies and high packet loss.

## 15. Decoder Acknowledgments and Eviction in QPACK

An encoder inserting dynamic entries must know when it may safely **evict** or reuse space without breaking references in outstanding field sections.

### 15.1. Section Acknowledgment

Once a field section is decoded per rules, the decoder can send a **Section Acknowledgment** on the decoder stream. The encoder uses this feedback to track references and outstanding state.

### 15.2. Stream Cancellation

If a request/response stream is canceled, the decoder can send **Stream Cancellation** to notify the encoder that associated references no longer need to be held for that stream.

### 15.3. Insert Count Increment

**Insert Count Increment** informs the encoder of progress applying dynamic table inserts at the decoder, guiding referencing and blocked-stream budget decisions.

```mermaid
sequenceDiagram
    participant E as QPACK encoder
    participant D as QPACK decoder

    E->>D: Encoder stream: Insert entry A
    E->>D: Request stream: HEADERS referencing A
    D-->>E: Decoder stream: Insert Count Increment (when applicable)
    D-->>E: Decoder stream: Section Acknowledgment
    Note over E: Has info to manage refs/eviction
```

This diagram is illustrative. **Not every insert maps 1:1 to a separate ACK**, nor must every sequence unfold in this simplified order. Real encoders/decoders follow QPACK rules on known received counts, acknowledgments, and reference tracking.

### 15.4. Never Evict Entries Still Needed by Unfinished Field Sections

Dynamic table entries can be evicted to free capacity, yet the encoder must protect entries still referenced by outstanding field sections. Dropping an entry needed for decoding before the decoder processes it corrupts QPACK state and can trigger a protocol error.

## 16. HPACK and QPACK: Core Comparison Table

| Criterion | HPACK (HTTP/2) | QPACK (HTTP/3) |
| --- | --- | --- |
| Protocol used in | HTTP/2 | HTTP/3 |
| Underlying transport | TCP (usually TLS for HTTPS) | QUIC over UDP, integrated TLS 1.3 |
| Compresses | Header field sections | Header field sections |
| JSON/PDF bodies | **Does not compress directly** | **Does not compress directly** |
| Static table | Yes, HPACK-specific table | Yes, QPACK-specific table |
| Dynamic table | Yes | Yes if granted capacity |
| Context | Per connection and direction | Per QUIC connection and direction |
| Header data | HEADERS/CONTINUATION frames | HTTP/3 HEADERS frames |
| Table updates | Inline in ordered header blocks | On a separate **QPACK encoder stream** |
| Decoder state feedback | No separate decoder stream like QPACK | Separate **QPACK decoder stream** |
| Ordering concern | Header blocks decode sequentially per connection | Field sections can arrive before dynamic inserts |
| Blocking protection | Relies on ordered TCP/HPACK state | Required Insert Count, settings, feedback, blocked-stream limit |
| Dependency avoidance | Literal/static or adjust indexing | Static/literal or reference only acknowledged entries |
| Errors | HPACK/HTTP/2 protocol/compression errors | QPACK decoder/encoder stream errors, blocked dependencies |
| Similarity | Reduces metadata bytes for repeated fields | Reduces metadata bytes for repeated fields |

**Never swap HPACK-encoded bytes and QPACK-encoded bytes.** A proxy bridging HTTP/2 and HTTP/3 must decode HTTP message fields and re-encode them per each hop's protocol.

## 17. Compression Ratio Is Not the Only Performance Metric

A batch of small requests can save significant header bytes, yet **latency** is not determined solely by metadata byte count:

```text
Total perceived time ≈
  connection establishment (if any)
+ request / header / body transmission time
+ decompression wait time (if blocked dependency exists)
+ routing / auth / caching / business logic
+ response / body transmission time
+ packet loss, retries, queueing, flow/congestion control
```

This is an analytical breakdown, **not an exact timing formula**; several stages can overlap.

### 17.1. When Header Compression Delivers High Value

- Many requests to the same authority.
- Fields like `accept`, `user-agent`, and `content-type` repeat often.
- Small request/response bodies where metadata dominates byte volume.
- Constrained bandwidth networks where shrinking bytes helps.
- Connections reused long enough for the dynamic table to pay off.

### 17.2. When Compression Yields Little Benefit or Adds Cost

- A connection opens for one request and immediately closes.
- Header fields vary wildly with few repeated entries.
- Many sensitive fields must avoid indexing.
- The server decoder has low capacity or blocked-stream limits.
- QPACK depends on unarrived dynamic inserts, stalling HEADERS.
- Header decoding CPU/memory or excessive field counts become a bottleneck.
- Huge bodies or database queries dominate total latency.

**HPACK/QPACK do not replace optimizing queries, cache keys, body sizes, or retry policies.**

## 18. Security: Header Compression Can Create Side Channels

Header compression shrinks wire bytes, yet **varying message length based on secret data** can leak information under certain threat models. This class of risks is called **compression side channels**.

### 18.1. Why Does the Risk Exist?

Suppose an attacker can control part of a field value or inject requests with varying metadata while observing transmitted lengths/patterns under suitable conditions. If secrets and attacker-controlled inputs share compression state, **size differences** can reveal leakage signals.

Not **every** system using HPACK/QPACK has an exploitable flaw, yet encoders must account for trust boundaries, observability, and field types.

### 18.2. Safe Practices

- **Never index secrets indiscriminately**, such as `authorization`, session cookies, or API keys.
- Use **never-indexed**/literal encodings appropriately where the HTTP stack supports them.
- Isolate compression contexts/connections when security boundaries require it; never treat shared compression state as shared sessions.
- Enforce bounds on field count, field list size, dynamic table memory, blocked streams, and decoder CPU.
- Use proper TLS/QUIC security, understanding **encryption does not hide length-based side channels**.
- Never put tokens/secrets in query strings, logs, traces, or public tests.
- Avoid mixing attacker-controlled data and secrets into the same field value without strong justification and controls.
- Keep HTTP libraries and reverse proxies patched to handle malformed protocol and invalid compression inputs.

### 18.3. Separating Transport, HTTP, and Business Security

| Layer | Purpose | Does Not Replace |
| --- | --- | --- |
| TLS/QUIC | Protects transport channel, authenticates endpoint per policy | Per-resource authorization |
| HPACK/QPACK policies | Cuts overhead, restricts indexing secrets/side channels | Encryption, session management |
| HTTP parser/limits | Rejects malformed fields, prevents resource abuse | Business validation |
| Authentication/authorization | Determines who may do what with a resource | Connection/stream ID |
| Idempotency key | Prevents duplicate side effects per API contract | Compression and transport |

## 19. Header Compression and Errors: Reading at the Right Layer

An HTTP/2 or HTTP/3 request can fail **before the application ever sees decoded headers**.

### 19.1. HTTP/2: HPACK/Compression Errors

If an HPACK decoder cannot decode a valid header block due to malformed encoded data or inconsistent dynamic state, the peer may signal an **HTTP/2 compression/protocol error** per rules. This error is **not automatically a `400` response**, because a valid HTTP message might not even have been constructed yet.

Implementers must distinguish:

- **Corrupted encoded header block** → handled by the protocol decoder.
- **Headers decoded yet pseudo-headers violate rules** → malformed HTTP/2 message/stream error depending on case.
- **Valid request yet malformed JSON body** → application can return HTTP `400`.
- **Valid request yet missing resource** → application can return HTTP `404`.

### 19.2. HTTP/3: QPACK Errors or Blocked Dependencies

In QPACK, you may encounter:

- **Encoder stream error:** invalid table-update instruction from encoder or violated bounds.
- **Decoder stream error:** invalid feedback from decoder.
- **Decompression failure:** field section cannot be decoded validly.
- **Temporarily blocked stream:** awaiting dynamic inserts, **not necessarily an error yet**.
- **Fatal connection error:** can impact multiple request streams.

Never equate a blocked stream with HTTP status `504 Gateway Timeout`. `504` is an **HTTP response** generated by a gateway when upstream times out; QPACK blocking is a protocol field-section decoding state.

### 19.3. HTTP Statuses Differ from Framing Error Codes

| Observation | HTTP Response Status Present? | Interpretation |
| --- | --- | --- |
| `:status=200` + full body | Yes | Successful response |
| `:status=304`, no body | Yes | Cache revalidation semantics |
| `:status=404` | Yes | Resource not found / hidden per policy |
| `:status=429` | Yes | Rate limiting |
| HTTP/2 `RST_STREAM` from framing error | Not necessarily | Stream error/abort; may lack HTTP response |
| HPACK decode error | Not necessarily | HTTP/2 compression/protocol issue |
| QPACK decompression failure | Not necessarily | HTTP/3/QPACK protocol issue |
| QPACK stream temporarily blocked | Indeterminate yet | Waiting for table state |
| QUIC connection error | Not necessarily | Transport/HTTP3-level issue |
| DNS/TLS failure | No | Prior to receiving HTTP response |
| Gateway `502`/`504` | Yes if gateway sent response | Upstream error/timeout expressed as HTTP status |

Receiving status `200` before a DATA body resets **does not guarantee** a complete response body. Do not look for a standard "HTTP status 0" when transport fails; if an SDK uses 0, it is a private convention.

### 19.4. Why Can a Compression Error Affect Multiple Requests?

Both HPACK and QPACK dynamic tables maintain **shared state within a connection direction**. If compression state falls out of sync, the error can affect multiple field sections. That differs from a business handler simply returning `404` for one product ID.

Metrics are therefore valuable:

- HPACK/QPACK decoder error counts.
- QPACK blocked stream counts and limit hits.
- Connection closures/GOAWAY/retries.
- Decoded field section sizes and table capacities.
- Protocol distribution per hop.
- HTTP status distribution separated from transport/protocol errors.

## 20. Real Request–Response: Caching, Redirects, and Content Negotiation

HPACK/QPACK do not alter **HTTP semantics**. The same field may be compressed differently across hops, yet origin/gateway must understand the exact same request.

### 20.1. Conditional GET and ETag

First, the client receives:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product42-v7"
Vary: Accept-Language

{"id":42}
```

Next time, a cache may send:

```text
Decoded HTTP/2 or HTTP/3 request field section:
  :method       GET
  :scheme       https
  :authority    api.example.test
  :path         /v1/products/42
  if-none-match "product42-v7"
```

Origin may respond:

```text
Response field section:
  :status 304
  etag    "product42-v7"

No response body.
```

`ETag`/`If-None-Match` act as validators for a **representation**. HPACK/QPACK may compress those field names/values, yet **never turn them into cache entries**.

```mermaid
sequenceDiagram
    participant C as Browser
    participant E as CDN Cache
    participant O as Origin

    C->>E: GET /v1/products/42 (possibly h3 + QPACK)
    Note over E: Cached copy stale, ETag retained
    E->>O: Conditional GET If-None-Match (h2 + HPACK or h1)
    O-->>E: 304 Not Modified (no body)
    E-->>C: 200 OK + stored body
```

The client in this diagram **sent no precondition**, so the CDN can return `200` with the cached body after revalidation. If the client itself sends conditional GET, it may also receive `304` per semantics.

### 20.2. Content Negotiation and Vary

Two requests:

```text
Stream A:
  :method = GET
  :path = /v1/reports/7
  accept = application/pdf
  accept-language = vi

Stream B:
  :method = GET
  :path = /v1/reports/7
  accept = application/json
  accept-language = en
```

Even sharing an HTTP/2/3 connection and header compression, **the two requests can receive two different representations**. The server uses appropriate `content-type` and `content-language`; caches use `Vary` to distinguish request fields affecting selection.

There is no "connection-wide `Accept`" merely because the static/dynamic table contains an `accept=application/json` entry.

### 20.3. Redirects

An HTTP/3 response can contain:

```text
:status   = 308
location  = /v2/products/42
```

If the client follows the redirect, it creates a **new HTTP request**, possibly on a new QUIC stream of the same connection if destination and policy permit. `307`/`308` require preserving method/body when auto-following; `303` typically transitions to GET except HEAD. `301`/`302` have historical behaviors for some POSTs. Control credentials when redirecting to a different host.

HPACK/QPACK only compress metadata like `location`; they **do not execute redirects on behalf of the client**.

### 20.4. Status and Content Coding

`Content-Encoding: gzip` can apply to JSON/HTML in HTTP/1.1, HTTP/2, or HTTP/3. `Accept-Encoding` lets clients negotiate content coding. Meanwhile:

- HPACK/QPACK: **compress HTTP field sections**.
- gzip/br: **compress representation bodies**.
- HTTPS/TLS/QUIC security: **transport security**.
- ETag/Vary/Cache-Control: **HTTP caching semantics**.

## 21. Illustrating a Proxy Converting QPACK to HPACK

Suppose a browser calls a REST API through a CDN:

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant E as CDN Edge
    participant G as API Gateway
    participant O as Java Origin

    Note over B,E: HTTP/3 + QPACK / QUIC
    B->>E: GET /v1/products/42, QPACK field section
    Note over E: QPACK decode → HTTP request fields
    Note over E,G: HTTP/2 + HPACK / TCP
    E->>G: HEADERS (HPACK), GET /v1/products/42
    Note over G: HPACK decode → method, URI, headers
    Note over G,O: HTTP/1.1
    G->>O: GET /v1/products/42 + Host + headers
    O-->>G: HTTP/1.1 200 + JSON
    G-->>E: HTTP/2 :status=200 + DATA (HPACK for fields)
    E-->>B: HTTP/3 :status=200 + DATA (QPACK for fields)
```

In this diagram:

1. Browser and CDN have **per-hop QPACK contexts**.
2. CDN and gateway have **per-hop HPACK contexts**.
3. Gateway ↔ Java origin uses HTTP/1.1, with no HPACK/QPACK wire compression.
4. `:method`/`:authority`/`:path` and `:status` are **mapped into each hop's representation**; HTTP semantics remain intact unless rewritten.
5. HTTP/1.x connection-specific fields like `Connection`/`Transfer-Encoding: chunked` must be handled per hop and **never copied verbatim into HTTP/2/3**.
6. Gateway/edge can generate `401`/`429`/`502`/`504` when needed, so the status the browser sees does not always come from the origin.
7. The CDN can serve a **cache HIT**, in which case no arrows go to gateway/origin for that request.

**Dynamic tables do not cross proxy boundaries.** A field value can be HPACK-indexed on hop E→G and QPACK-literal on hop B→E while preserving identical semantics.

## 22. Java 17 Example: Header Fields and Observable HTTP Version

JDK 17's `java.net.http.HttpClient` supports HTTP/1.1/HTTP/2 and **does not offer HTTP/3 in the standard API shown here**. Apps provide URI, method, and regular header fields; the HTTP stack handles HPACK, pseudo-headers, frames, and the connection pool.

### 22.1. Requesting HTTP/2 and Reading the Response

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class Http2HeaderCompressionDemo {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/products/42"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .header("Accept-Language", "vi")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Preferred: HTTP_2");
        System.out.println("Actual version: " + response.version());
        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Content-Type: " +
            response.headers().firstValue("Content-Type")
                .orElse("(absent)"));
        System.out.println("Body: " + response.body());
    }
}
```

Takeaways:

1. `Version.HTTP_2` is the desired/preferred version, **not a guarantee the server chooses h2**; inspect `response.version()`.
2. `Accept` and `Accept-Language` are **regular HTTP fields**; the library encodes them via HPACK when h2 is actually used.
3. `response.statusCode()` reads the **HTTP status**, not an HPACK index or frame error code.
4. `BodyHandlers.ofString()` reads the body as a string, **not an HPACK decoder API**.
5. `Redirect.NEVER` shows the initial `3xx` instead of auto-following redirects.
6. `api.example.test` is an illustrative host; to run it, change to an actual HTTPS endpoint you are permitted to test.
7. A `200` response does not reveal what compression ratio HPACK achieved. The standard Java API does not expose raw header-block bytes or indexing decisions directly to applications.

### 22.2. Multiple Requests and Potential Dynamic Table Use

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;

public final class RepeatedHttp2HeadersDemo {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        List<String> urls = List.of(
            "https://api.example.test/v1/products/42",
            "https://api.example.test/v1/products/43",
            "https://api.example.test/v1/products/44"
        );

        var futures = urls.stream().map(url -> {
            HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .timeout(Duration.ofSeconds(6))
                .header("Accept", "application/json")
                .header("Accept-Language", "vi")
                .GET()
                .build();
            return client.sendAsync(
                req, HttpResponse.BodyHandlers.ofString());
        }).toList();

        CompletableFuture.allOf(
            futures.toArray(new CompletableFuture[0])
        ).join();

        for (int i = 0; i < futures.size(); i++) {
            HttpResponse<String> response = futures.get(i).join();
            System.out.println(urls.get(i) + ": " +
                response.statusCode() + " / " +
                response.version());
        }
    }
}
```

**What this example demonstrates:** a single HTTP client object can manage connection reuse and multiple HTTP/2 requests carrying repeated header fields.

**What cannot be concluded:** that all three requests strictly shared **one TCP connection**, that the dynamic table definitely stored `accept-language=vi`, or that the second request's header bytes were smaller than the first's. Those depend on **encoder choices, pooling, negotiated version, server settings, and actual traces**.

### 22.3. Never Manually Assign HPACK/QPACK Indices via Regular APIs

Do not do this:

```java
// Conceptually wrong: apps do not set compression indices via HTTP headers.
HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/v1/products/42"))
    .header("HPACK-Index", "7")
    .GET();
```

A custom header named `HPACK-Index` (if accepted by the library) is merely **regular HTTP metadata** with no effect on the HPACK decoder. Never inject custom `:method` or `:status`; pseudo-headers and compression formats are managed by the HTTP stack.

### 22.4. Spring Controllers Need Not Know Indices

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProductController {
    @GetMapping("/v1/products/{id}")
    Map<String, Object> get(@PathVariable long id) {
        return Map.of("id", id, "name", "Product " + id);
    }
}
```

An HTTP/2-capable server runtime decodes HPACK before the controller sees the request; an HTTP/3-capable edge/runtime decodes QPACK per hop. The controller works with **method, path, headers, and body already normalized by the HTTP stack**, without ever looking up dynamic table entries directly.

## 23. Practice with curl: Distinguishing HTTP/2 and HTTP/3

### 23.1. Check Your curl Build

```bash
curl --version
```

Check for **HTTP2** and **HTTP3**/QUIC features if available. Some binaries are not built with HTTP/3 support; an error when passing `--http3` can be a **binary limitation**, not lack of server support.

### 23.2. Observing Actual Version

```bash
# Replace illustrative endpoint with a real HTTPS URL you are permitted to test.
curl --verbose --http1.1 \
  'https://api.example.test/v1/products/42'

curl --verbose --http2 \
  'https://api.example.test/v1/products/42'

# Run only if curl supports HTTP/3/QUIC:
curl --verbose --http3 \
  'https://api.example.test/v1/products/42'

# Force HTTP/3 mode (if your curl build supports it):
curl --verbose --http3-only \
  'https://api.example.test/v1/products/42'
```

**`--http3` and `--http3-only` are not equivalent**: fallback-permitting mode and HTTP/3-only mode behave differently depending on the tool. If the network blocks UDP/QUIC, HTTP/3 can fail to establish even while HTTPS/TCP to the same server succeeds.

A way to print version/status:

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version}\n' \
  --http2 'https://api.example.test/v1/products/42'
```

This is the **HTTP version of the hop curl connects to**, not proxy → origin hops.

### 23.3. Logs Show Decoded Headers, Not Raw HPACK/QPACK

With HTTP/2/3, verbose output may show:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/products/42
accept: application/json
```

This is an **interpreted human-readable view**. These text lines are not sent verbatim over TCP/UDP. To measure exact header-block byte counts, entries, and blocking, use proper HTTP/2/HTTP/3 frame/encoder-level tooling in an authorized environment rather than counting characters in verbose text.

### 23.4. Observing Caching and Content Coding Independently

```bash
# Observe conditional request at the HTTP semantics layer:
curl --include --http2 \
  --header 'If-None-Match: "product42-v7"' \
  'https://api.example.test/v1/products/42'

# Response content coding differs from header compression:
curl --include --compressed --http2 \
  'https://api.example.test/v1/products/42'
```

`--compressed` controls compressing/decoding the **response representation**, **not enabling HPACK** (when HTTP/2 is used, HPACK belongs to protocol framing). Never conclude from `Content-Encoding: gzip` that QPACK is using a dynamic table.

### 23.5. Keep Debugging Safe

`curl --verbose`/traces can print `Authorization`, cookies, URL queries, or personal info. Never share raw logs containing secrets. When running labs comparing bytes/headers, use dummy data and endpoints you own or have permission to test.

## 24. Combined Scenario: Header Compression, Caching, and Errors

Consider a scenario where a browser calls a cart API over HTTP/3 to a CDN, and the CDN forwards HTTP/2 to a gateway:

```mermaid
sequenceDiagram
    participant B as Browser h3/QPACK
    participant E as CDN h3/h2
    participant G as Gateway h2/HPACK
    participant O as Order Origin

    B->>E: GET /v1/cart (QPACK HEADERS)
    Note over E: QPACK decode + check cache policy
    E->>G: GET /v1/cart (HPACK HEADERS)
    G->>O: GET /v1/cart (upstream HTTP)
    O-->>G: 200 JSON, Cache-Control: private
    G-->>E: 200 JSON (h2, HPACK fields)
    E-->>B: 200 JSON (h3, QPACK fields)
```

Questions to answer:

1. What does `Cache-Control: private` govern? It **restricts shared caches** from storing the response, unrelated to QPACK dynamic table capacity.
2. If user B's next request uses the same QUIC connection, must `:authority` be sent as full text again? **Not necessarily**; the QPACK encoder chooses an appropriate encoding.
3. If a QPACK dynamic entry has not yet reached the CDN decoder, what happens? **The header field section may be blocked** within QPACK limits, not yet HTTP `504`.
4. If the gateway returns `401` for an invalid token, does HPACK make the token valid? **No**.
5. If the origin commits a write operation and the response is lost, does QPACK ensure exactly-once? **No**; idempotency is required.
6. If the CDN receives h3, does the origin know the browser's QPACK state? **No**, unless the system explicitly passes observability metadata; protocol/compression are per hop.

## 25. Practical HPACK/QPACK Diagnostic Checklist

1. **Protocol per hop:** is client ↔ CDN h2/h3? What do CDN ↔ gateway and gateway ↔ origin use?
2. **Negotiated version:** verify actually via logs/DevTools/`curl`, never infer from config flags.
3. **Encoded header size:** measure with proper tooling, distinct from **decoded header list size**.
4. **HPACK state:** dynamic table size, SETTINGS_HEADER_TABLE_SIZE, decoder errors, and connection reset timing.
5. **QPACK settings:** `SETTINGS_QPACK_MAX_TABLE_CAPACITY` and `SETTINGS_QPACK_BLOCKED_STREAMS`.
6. **QPACK blocked streams:** are field sections waiting on encoder inserts? For how long and why?
7. **Encoder/decoder stream health:** proper instructions/ACKs, or stream/connection errors?
8. **Sensitive fields:** are authorization/cookies handled with safe no-index policies?
9. **Pseudo-header validity:** are `:method`/`:scheme`/`:authority`/`:path`/`:status` valid in context and order?
10. **Hop-by-hop conversion:** did the proxy strip `Connection`/`Transfer-Encoding` when moving to h2/h3?
11. **Flow control vs compression:** are HTTP/2 WINDOW_UPDATE or QUIC congestion stalling the body?
12. **Status vs error:** did the client actually receive `:status` or only a stream/connection error?
13. **Cache/revalidation:** did the request reach the origin or did the CDN serve a HIT/`304`?
14. **Redirects/content negotiation:** are `Location`, `Accept`, and `Vary` semantically right?
15. **Retries/idempotency:** did POST/PATCH cause side effects; is retrying safe after a lost response?
16. **Security:** do logs/traces leak credentials, tokens, personal data, or sensitive payloads?
17. **Impact metrics:** p50/p95/p99 latency, success rate, header bytes, decoder CPU/memory, and fallback rate.
18. **Resource limits:** inspect max header list size, field count, table capacity, and QPACK blocked-stream budget.

### 25.1. When Should Header Compression Be Suspected as the Cause?

| Symptom | Reasonable Hypothesis | Do Not Jump to Conclusions |
| --- | --- | --- |
| HTTP/3 HEADERS arrive yet request enters handler late | QPACK decoder blocked waiting for insert | "Database is definitely slow" |
| HTTP/2 hits compression errors after proxy deploy | HPACK state/codec/SETTINGS mismatch | "Client sent invalid JSON" |
| QPACK connection error fails many streams | Encoder/decoder stream instruction/state issue | "Every endpoint returned HTTP 500" |
| Large header bytes despite many requests | Encoder chose literals, few repeated fields, tiny capacity | "HPACK/QPACK isn't working" |
| Many HEADERS refs yet small table size | Eviction/thrashing, header variability | "Increasing table size definitely makes it faster" |
| Server returns `431` | Decoded header list too large per policy | "Compression failed because of `431`" |
| HTTP `504` observed | Gateway/upstream timeout | "This is a QPACK error by definition" |
| Client sees `200` and truncated body | Stream/transport reset or truncated transfer | "Missing header compression caused missing body" |

## 26. Common Misconceptions

- **"HPACK and QPACK compress JSON bodies."** False. They compress header field sections; `Content-Encoding` handles body coding.
- **"Having HPACK means having an HTTP cache."** False. The dynamic table compresses metadata; it does not store representations.
- **"HPACK is used in HTTP/3."** False. HTTP/3 uses QPACK.
- **"QPACK is just a renamed HPACK with compatible bytes."** False. State synchronization and wire formats differ.
- **"QPACK has no dynamic table."** False. It does, subject to capacity/settings/feedback.
- **"The HPACK dynamic table is one global table for the whole app."** False. It belongs to a connection/compression direction.
- **"Client and server share one dynamic table for both directions."** False. Each direction has its own context.
- **"Changing HTTP method from GET to POST makes compression ensure idempotency."** False. Business/method semantics do not change.
- **"Every header must be indexed in the dynamic table."** No. Encoders may choose static/literal/never-indexed.
- **"HPACK Huffman coding is the same as `gzip` responses."** False. Huffman encodes field strings.
- **"HPACK/QPACK encrypt secrets so TLS is unneeded."** False. Compression does not replace encryption.
- **"Never-indexed eliminates all compression side channels."** False. It is one threat-dependent mitigation.
- **"A small compressed header block cannot use much decoder RAM."** False. The decoded field list can still be huge.
- **"The QPACK encoder stream is an HTTP request stream."** False. It is a dedicated unidirectional QUIC stream.
- **"The QPACK decoder stream carries JSON responses."** False. It carries feedback on field sections/table state.
- **"Required Insert Count is the number of HTTP requests sent."** False. It relates to dynamic table insert state.
- **"Base is the base URL."** False. Base is the reference anchor for dynamic table indices.
- **"A QPACK blocked stream means HTTP 504."** False. It may simply be waiting for inserts.
- **"QPACK can create unlimited blocked streams."** False. SETTINGS_QPACK_BLOCKED_STREAMS bounds them.
- **"QPACK's static table is identical to HPACK's static table."** False. Two distinct tables; indices are not interchangeable.
- **"HTTP/3 HEADERS needs HTTP/2 CONTINUATION frames."** False. Framing differs.
- **"HTTP/2/3 permit `Transfer-Encoding: chunked` as a regular field."** False. Body framing uses DATA/stream rules.
- **"HTTP/2 has multiplexing so TCP packet loss doesn't affect other streams."** False. TCP-level HOL can still occur.
- **"HTTP/3 eliminates all head-of-line blocking."** False. QPACK references can induce waiting at header decode, and congestion/flow control still exist.
- **"`RST_STREAM` means HTTP status 500 was received."** False. There may only be a protocol/stream error.
- **"CDN h3 means the origin also uses QPACK."** False. Proxies can convert h3 → h2 → h1.
- **"ETag is a dynamic table index."** False. ETag is an HTTP representation validator.
- **"Vary doesn't matter because HPACK already knows accept-language."** False. Vary governs cache keys, not compression.
- **"Retrying POST after a disconnect is always safe on HTTP/3."** False. Idempotency contracts and reconciliation are still needed.

## 27. Self-Check Exercises

**Scenario A.** An HTTP/2 client sends 50 GETs with the same `:authority` and `accept`. How can HPACK help? Must both fields be indexed into the dynamic table?

**Scenario B.** A JSON response has `content-encoding: gzip`, and its HTTP/2 header block uses HPACK. Which mechanism acts on the body? Which acts on the headers?

**Scenario C.** An HPACK encoder sends a literal field with incremental indexing, and a later header block references that dynamic entry. Why can the decoder recover the exact entry on the same HTTP/2 connection?

**Scenario D.** A browser opens a new TCP connection to a CDN. Does the old connection's HPACK dynamic table automatically transfer to the new connection?

**Scenario E.** An `authorization` field carries a real token. Why should it not be indexed arbitrarily, and why should the token never appear in `curl --verbose` logs?

**Scenario F.** An HTTP/3 request HEADERS frame references entry A, yet the decoder has not received QPACK INSERT A. What state occurs? Must the server return HTTP `504`?

**Scenario G.** In QPACK, what data travels on the encoder stream, what travels on the decoder stream, and where does the HTTP request body travel?

**Scenario H.** QPACK `SETTINGS_QPACK_MAX_TABLE_CAPACITY=0` (or this setting is unadvertised). Can the client use the dynamic table? Can it still compress using static/literal?

**Scenario I.** Does `SETTINGS_QPACK_BLOCKED_STREAMS=0` mean every HTTP/3 request stream is blocked?

**Scenario J.** The decoder stream sends a Section Acknowledgment. Why does the encoder care about this information?

**Scenario K.** Is `Required Insert Count` the number of concurrent requests or the number of table entry inserts a field section must know? Is `Base` a URI base?

**Scenario L.** A response hits an HTTP/3 stream reset after the client saw `:status=200` and received half the body. Is the response complete?

**Scenario M.** A CDN receives QPACK HEADERS from a browser, forwards the request to a gateway with HPACK, and the origin uses HTTP/1.1. Is there a shared dynamic table across the three hops?

**Scenario N.** A cache receives `304 Not Modified` after `If-None-Match`. What role do HPACK/QPACK dynamic tables play in deciding whether the representation is fresh?

**Scenario O.** Two requests share `:authority` yet have `accept-language` set to `vi` and `en`. What does a shared cache use to distinguish representations?

**Scenario P.** A malformed HTTP/2 field section causes a compression error before decoding finishes. Will the client necessarily receive JSON `400 Bad Request`?

**Scenario Q.** Java sets `HttpClient.Version.HTTP_2`, yet `response.version()` shows `HTTP_1_1`. Can we conclude HPACK was used?

**Scenario R.** Running `curl --http3` reports an unsupported-feature error. Is that sufficient evidence the server lacks HTTP/3 support? What should be checked first?

**Scenario S.** A `308 Permanent Redirect` response includes `Location`. Does QPACK automatically issue the redirected request?

**Scenario T.** In HTTP/3, a decoder receives a field section containing only static references and no dynamic references. Must it wait for new QPACK encoder stream inserts to decode?

**Scenario U.** A huge header list compresses so well it takes only a few hundred bytes on the wire. Does the server still need to bound decoded header size?

**Scenario V.** An app `POST /v1/orders` commits successfully, yet the QUIC connection fails before the response reaches the client. Can it retry safely solely because QPACK and HTTP/3 are used?

**Scenario W.** HTTP/2 can suffer TCP-level HOL; HTTP/3 reduces HOL in QUIC transport. Why does QPACK still need a blocked-stream budget mechanism?

**Scenario X.** An HTTP/3 HEADERS frame holds a QPACK field section; a developer manually adds a `qpack-index: 5` field to the request. Does this field force the encoder to reference entry 5?

### Suggested Answers

1. **A:** HPACK can cut repeated bytes via static/dynamic references. Indexing both is not mandatory; the encoder selects appropriate encodings.
2. **B:** `gzip` compresses the representation/body; HPACK compresses the header field section.
3. **C:** HPACK header blocks are processed sequentially per connection state; the decoder updates its table when decoding incremental-indexed literals, so later references can resolve the entry.
4. **D:** No. Each new connection/direction starts a new compression context.
5. **E:** Indexing can place secrets into shared compression state, risking side channels. Verbose logs can leak tokens and must be redacted.
6. **F:** The field section may become **blocked** waiting for insert A within QPACK limits; it does not automatically generate HTTP `504`.
7. **G:** The encoder stream carries dynamic table updates; the decoder stream carries ACK/cancel/increment feedback; HTTP bodies travel in DATA frames on request/response streams.
8. **H:** The dynamic table cannot be used if capacity is not granted; static/literal encoding remains available.
9. **I:** No. It means the encoder must not create refs causing blocked streams above 0; it does not block all streams.
10. **J:** ACKs help track outstanding dynamic references, table entry lifecycles, and safe eviction/future encoding.
11. **K:** Required Insert Count relates to needed inserts; Base is the dynamic-reference anchor, not a URI base.
12. **L:** No. Seeing a status does not guarantee a complete body; mid-body stream resets must be handled.
13. **M:** No. Each hop maintains its own compressor/decoder state and can re-encode completely.
14. **N:** HPACK/QPACK may compress `etag`/`if-none-match` yet do not determine freshness; caching semantics and validators govern that.
15. **O:** `Vary: Accept-Language` when representation selection depends on that field.
16. **P:** No. Protocol/compression errors can occur before any HTTP response/status exists.
17. **Q:** No. If HTTP/1.1 was actually used, HPACK framing was not used for that response.
18. **R:** Not yet. Check `curl --version` and your build's HTTP3/QUIC capabilities first.
19. **S:** No. Redirects create new requests if the client chooses to follow; QPACK only encodes the `location` field.
20. **T:** No waiting for dynamic inserts is needed to decode a valid field section using only static/literal encodings.
21. **U:** Yes. Small encoded bytes do not rule out huge decoded header lists and CPU/memory risks.
22. **V:** No. Compression does not make POST idempotent; server-supported idempotency keys or reconciliation per contract are needed.
23. **W:** Because field sections can reference dynamic entries arriving later on the encoder stream, creating decode wait dependencies in QPACK even though QUIC streams are independent.
24. **X:** No. `qpack-index` is merely an arbitrary custom regular field (if accepted), not a command to the QPACK encoder.

---

**Remember:** **HPACK** compresses **HTTP/2 header field sections** via static/dynamic tables and indexed/literal encodings, relying on ordered header-block synchronization within **one TCP connection/direction**. **QPACK** compresses **HTTP/3 header field sections**, separating dynamic table instructions onto an **encoder stream** and feedback onto a **decoder stream** to fit QUIC; when a field section needs an unarrived insert, its request stream can **temporarily block** within settings limits. Neither **compresses JSON in place of `Content-Encoding`**, **acts as an HTTP cache**, **alters HTTP semantics**, nor **guarantees secret safety or safe retries**. When investigating, separate **header compression state**, **transport/stream errors**, **HTTP response status**, and **business outcomes**, while always identifying the **protocol of each hop** from client through proxies to origin.
