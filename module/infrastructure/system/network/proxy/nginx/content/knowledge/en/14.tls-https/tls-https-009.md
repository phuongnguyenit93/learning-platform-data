# TLS Sessions, Session Resumption, and Performance Impact in Nginx

## 1. Why Does a New HTTPS Connection Have Overhead?

When a browser opens `https://app.example.test`, HTTP is not sent immediately in plaintext over the wire. The client and server must establish a TLS channel: negotiate version and cryptographic algorithms, authenticate the certificate, exchange key-derivation parameters, and only then protect application data.

In an Nginx reverse proxy architecture, the server **terminating TLS at Nginx** typically performs multiple tasks:

1. Accepts a TCP connection or QUIC connection matching the protocol.
2. Performs the TLS handshake for new HTTPS connections.
3. Selects a certificate via SNI when multiple TLS virtual hosts are configured.
4. Negotiates the application protocol via ALPN, such as HTTP/1.1 or HTTP/2.
5. Decrypts the HTTP request, chooses a `location`, and forwards the request to an `upstream`.
6. Encrypts the response before returning it to the client.

TLS provides confidentiality, integrity, and endpoint authentication for the established TLS hop, yet handshakes consume network round-trips and compute resources. When many clients frequently open new connections, this overhead can raise latency and CPU load.

**TLS session resumption** enables a client and server that previously established a valid TLS relationship to set up **a new TLS connection** with less work than a full handshake, depending on TLS version and supported mechanisms.

In the **NETWORK_PROXY_NGINX** module, this knowledge connects directly to HTTPS virtual hosts, multi-node Nginx load balancing, upstream HTTPS, latency, CPU, logging, and safe deployment choices.

**Learning objectives:** after this lesson, learners can distinguish TCP/HTTP keepalive connections from TLS session resumption, understand session IDs, session tickets, and PSKs, explain TLS 1.2/TLS 1.3 differences, configure Nginx appropriately, recognize 0-RTT risks, and measure resumed handshake ratios alongside performance impact.

## 2. Four Concepts Not to Conflate

| Concept | What Is Reused | Starts a New TLS Handshake? |
| --- | --- | --- |
| **HTTP keepalive / connection reuse** | Existing network connection between client and Nginx | **No**, if reusing the exact open TLS connection |
| **TLS session resumption** | TLS session state from an earlier connection | **Yes**, though potentially a shorter resumed handshake |
| **HTTP/2 multiplexing** | Multiple concurrent HTTP streams over one HTTP/2 connection | Does not start a new handshake per stream |
| **Application login cookie/session** | Identity or login state at the HTTP/application layer | Does not determine TLS handshake mechanics |

For example, when a user loads a web page with 30 assets:

- If the browser sends multiple requests over **one open HTTPS connection**, it usually does not need 30 TLS handshakes.
- Once that connection closes and the browser opens another HTTPS connection, the client can **resume a TLS session** if conditions match.
- If the TLS session cannot be resumed, the new connection performs a full handshake.
- The user can remain logged in via cookies even when a new TLS connection is not resumed; conversely, successful resumption **is not proof the user has application authorization**.

Distinction diagram:

~~~mermaid
flowchart TD
    A["Client wants to send HTTP request"] --> B{"Usable open TLS connection exists?"}
    B -->|"Yes"| C["Reuse connection: no new handshake"]
    B -->|"No"| D["Open new connection"]
    D --> E{"Valid resumption state & accepted by server?"}
    E -->|"Yes"| F["Resumed TLS handshake"]
    E -->|"No"| G["Full TLS handshake"]
    C --> H["HTTP request / response"]
    F --> H
    G --> H
~~~

**Key focus:** enabling TLS session resumption does not replace HTTP connection reuse optimizations. Conversely, good HTTP/2 and HTTP keepalive reduce new handshakes, thereby reducing both the need and opportunity for session resumption.

## 3. How Does a Full TLS Handshake Work?

### 3.1. Essence of the TLS Handshake

During a handshake, client and server negotiate protocol parameters, authenticate the server via its certificate chain, derive shared secrets for the connection, and confirm both sides are ready to exchange protected data.

A typical TLS connection depends on more than just Nginx CPU:

- **Network RTT:** round-trip message exchange time between client and server.
- **DNS:** client must resolve the destination IP beforehand if not cached.
- **TCP connection establishment:** adds overhead when running HTTPS over TCP.
- **Certificates:** long chains, signatures, algorithms, hardware, and caching can affect timing.
- **TLS library / hardware:** handles handshake math and record protection.
- **ALPN and HTTP protocol:** affects HTTP/2 multiplexing and how many new connections are opened.

If Nginx sits behind a TLS-terminating CDN/load balancer, browsers handshake with **the actual TLS terminator**, not necessarily with Nginx behind it.

### 3.2. TLS 1.2 and TLS 1.3 Differ in Round-Trips

| Scenario | Typical TLS Handshake RTTs | Meaning |
| --- | --- | --- |
| TLS 1.2 full handshake | ~2 RTTs for TLS part | Client/server require more back-and-forth steps |
| TLS 1.2 resumed handshake | ~1 RTT for TLS part | Cuts round-trips and handshake work |
| TLS 1.3 full handshake | ~1 RTT for TLS part | Lower handshake latency than TLS 1.2 full |
| TLS 1.3 resumed handshake | Still ~1 RTT normally if **not using 0-RTT** | Can reduce cryptographic work, though doesn't drop another RTT by default |
| TLS 1.3 0-RTT early data | Can send some application data before handshake finishes | Carries replay risk; must be explicitly enabled and handled |

This models **RTTs for the TLS phase alone**, excluding full DNS, TCP, application latency, intermediate proxies, and transport behavior. Do not deduce from the table that every TLS 1.3 resume saves an entire RTT automatically.

### 3.3. Illustration of a TLS 1.3 Full Handshake

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx TLS
    C->>N: ClientHello (TLS version, key share, SNI, ALPN)
    N-->>C: ServerHello + auth/key parameters
    N-->>C: Certificate, CertificateVerify, Finished
    C->>N: Verify certificate and send Finished
    C->>N: TLS-protected HTTP request
    N-->>C: TLS-protected HTTP response
~~~

This diagram shows only the main messages. TLS 1.3 encrypts many handshake messages after ServerHello; exact sequencing and application-data framing can vary by packetization/segmentation.

## 4. How Does TLS Session Resumption Work Conceptually?

After a successful handshake, client and server may save or exchange **resumption state**. On a new TLS connection:

1. The client presents a resumable session indicator/state, such as a session ID or ticket depending on version.
2. The server checks whether that state remains valid and acceptable.
3. If accepted, both sides perform a resumed handshake instead of a full handshake.
4. If rejected, the client can proceed with a valid full handshake; failed resumption **does not normally break HTTPS**.

Influencing conditions include:

- The session has not expired and the client still holds valid state.
- TLS version, algorithms, and security policies remain compatible on both sides.
- The server still holds session state in cache or the matching key to decrypt/verify the session ticket.
- The client lands back on a system/pool able to accept that resumption state.
- The server may decline resumption after certificate/policy/config changes per deployment rules.

**Do not confuse this with reusing encryption keys across connections.** TLS derives per-connection traffic protection keys; resumption leverages prior established state to trim handshake overhead rather than infinitely reusing one old TCP connection's traffic key.

## 5. Session ID, Session Ticket, and TLS 1.3 PSK

### 5.1. TLS 1.2 Session ID: Server Remembers the Session

In **session ID** resumption, the server stores session state in a session cache. The client retains the session identifier and proposes reusing it on a new connection.

~~~text
Connection 1:
Client --full handshake--> Nginx
Nginx stores session state in cache
Client stores session ID

Connection 2:
Client --session ID--> Nginx
Nginx looks up session cache
If found & valid -> resumed handshake
~~~

Operational consequences:

- If the cache fills up, evicts entries, or entries expire, resumption won't happen.
- With multiple Nginx workers, session state must be shared appropriately within the server.
- Across multiple **independent Nginx hosts**, one host's local cache does not automatically sync session state to other hosts.

### 5.2. TLS 1.2 Session Ticket: Server Offloads Per-Session State

With **session tickets**, the server issues a cryptographically protected ticket containing/referencing the state needed to resume. The client stores the ticket and sends it back on a new connection; the server needs the matching ticket key to process it.

~~~text
Connection 1: Full handshake -> Nginx issues session ticket to client
Connection 2: Client sends ticket -> Nginx verifies/decrypts -> resumes if valid
~~~

Benefits can include reduced dependence on per-client server session caches. In return, **ticket key management** becomes critical. Widely shared, unrotated, or leaked keys weaken security; deployments need strict key generation, distribution, storage, and retirement policies.

### 5.3. TLS 1.3: Ticket/PSK-Based Resumption

TLS 1.3 uses a **pre-shared key (PSK) mechanism for resumption**, typically delivered via `NewSessionTicket` after the handshake. Clients use the ticket to propose a resumed handshake on a subsequent connection.

Key takeaways:

- TLS 1.3 does not use TLS 1.2 session ID resumption identically.
- The client must actually **receive the ticket**; a successful initial handshake alone does not guarantee the client got enough state to resume next time.
- Resumed TLS 1.3 handshakes can still perform fresh key exchange (e.g., PSK + ephemeral Diffie–Hellman) to preserve desired security properties.
- A resumed TLS 1.3 handshake is **not automatically 0-RTT**. 0-RTT is a separate feature, normally unnecessary to benefit from resumption.
- Turning off session tickets can disable TLS 1.3 ticket-based resumption, depending on stack and policy.

### 5.4. Comparison Table

| Mechanism | Where Does Critical State Live? | Operational Considerations |
| --- | --- | --- |
| TLS 1.2 session ID | Server cache and client ID | Capacity, lifetime, sharing across workers/servers |
| TLS 1.2 session ticket | Ticket on client, ticket key on server | Key management/rotation, trust scope |
| TLS 1.3 PSK from ticket | Ticket/PSK on client and server handling | Ticket issuance, key rotation, TTL, resumption support |

Never say "TLS session" when referring to a login cookie: those two states do not substitute for one another and live at different layers.

## 6. Nginx: `ssl_session_cache` and `ssl_session_timeout`

### 6.1. Baseline Config for an HTTPS Virtual Host

Example where Nginx terminates TLS on port 443 and forwards HTTP to an internal backend:

~~~nginx
# Placed inside http; cert paths and backend are lab examples.
upstream web_backend {
    server 127.0.0.1:8080;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_cache shared:TLSCache:20m;
    ssl_session_timeout 30m;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://web_backend;
    }
}
~~~

This is an illustrative config and **cannot run verbatim** without valid certificates, TLS folders, and a real backend listening on port 8080. `ssl_protocols TLSv1.2 TLSv1.3;` requires an Nginx/OpenSSL build supporting both versions; verify before deploying.

In this example:

- `ssl_session_cache shared:TLSCache:20m;` allocates a shared memory zone for cacheable session info supported by Nginx. Multiple workers in **the same Nginx instance** share this zone.
- `ssl_session_timeout 30m;` sets the configured lifetime during which TLS sessions may be reused. Ticket/PSK policies and clients can still impose tighter limits.
- These directives affect **client → Nginx HTTPS connections**. They do not govern HTTP/HTTPS connections from Nginx to the backend.

### 6.2. Common Values for `ssl_session_cache`

| Setting | General Meaning | Considerations |
| --- | --- | --- |
| `ssl_session_cache off;` | Disables session cache and forbids reuse per this setting's semantics | Can prevent resumption; do not enable thinking it is automatically safer |
| `ssl_session_cache none;` | Does not store sessions in cache under this mode | Differs from `off` in signaling resumption support; check version docs |
| `ssl_session_cache builtin:...` | Uses TLS library built-in local cache | Scope per worker/process and performance may vary |
| `ssl_session_cache shared:NAME:SIZE;` | Cache zone shared across workers of one Nginx instance | Usually suitable so multiple workers resume via a common cache |

Implementation behavior can shift across Nginx versions, OpenSSL builds, and ticket configs. Never assume **having a `shared` cache** guarantees every new TLS connection resumes.

### 6.3. Is `shared` Cache Shared Across Multiple Machines?

**No.** `shared:TLSCache:20m` defines a shared memory zone inside one Nginx instance; it does not magically create a distributed cache between:

~~~text
Nginx Edge A: shared:TLSCache:20m
Nginx Edge B: shared:TLSCache:20m
~~~

If a client full-handshakes on A and a load balancer sends its next connection to B, B lacks the session state to resume via session ID. With tickets, cross-node resumption between A/B depends on whether both nodes share **compatible ticket keys and policies**.

Multi-node TLS termination designs must weigh ticket-key security alongside client node hopping—not merely copy identical cache names into two `nginx.conf` files.

### 6.4. What Session Lifetime Is Reasonable?

There is no single optimal `ssl_session_timeout` for every application:

- Shorter lifetimes cap how long sessions stay resumable, increasing full handshakes for returning users.
- Longer lifetimes raise resumption opportunities, yet extend how long old session state remains acceptable if other factors stay valid.
- Clients can close browsers, wipe state, rotate tickets, or enforce shorter caches independently of Nginx.
- Rotating certificates, changing security policy, or rotating ticket keys can invalidate sessions before timeout expires.

Measure **actual resumption ratios and CPU load**, then tune lifetime around traffic patterns, key-rotation policy, and acceptable risk.

## 7. `ssl_session_tickets` and the Key-Rotation Problem

### 7.1. What Do Session Tickets Help With?

Session tickets let clients present resumption state when reconnecting. Operationally, an Nginx node can handle many new connections without storing every session in memory as with session IDs.

Nginx provides:

~~~nginx
ssl_session_tickets on;
~~~

Or:

~~~nginx
ssl_session_tickets off;
~~~

These two lines are **mutually exclusive alternatives**, never placed side by side. Deciding on/off must weigh TLS 1.2, TLS 1.3, Nginx/OpenSSL version, ticket-key management, and security policy.

**There is no simple rule that "turning tickets off is always best."** In TLS 1.3, resumption relies heavily on tickets/PSKs; disabling tickets can sharply cut TLS 1.3 resumption. Conversely, leaving static long-lived or poorly protected ticket keys is a serious security risk.

### 7.2. `ssl_session_ticket_key` Is Sensitive Material

Some Nginx configurations accept ticket keys from files:

~~~nginx
# Syntax illustration ONLY; NEVER use placeholder paths/keys
# in production or derive keys from predictable strings.
ssl_session_ticket_key /etc/nginx/secret/ticket-current.key;
ssl_session_ticket_key /etc/nginx/secret/ticket-previous.key;
~~~

This is **illustrative syntax**: key files are not created in this lesson. Supplying multiple keys supports key rotation in compatible Nginx versions/modes; verify **key ordering for encrypting new tickets vs. decrypting old tickets** in your Nginx version docs.

Key rules:

1. Generate keys from a cryptographic CSPRNG in the exact format/length Nginx requires.
2. Restrict key file reads strictly to required processes; never commit to Git, public container images, logs, or unprotected backups.
3. Maintain a controlled rotation schedule limiting old-key acceptance windows while preserving safe rollback.
4. Multiple TLS terminators need secure key distribution/sync if cross-node ticket resumption is desired.
5. Rotating keys can fail in-flight resumption and trigger full handshakes; treat that as an expected trade-off, not an HTTPS outage.

### 7.3. Automatic Ticket Keys and Nginx Versions

In modern Nginx releases, when using a shared TLS session cache without explicit custom ticket keys, Nginx can **automatically generate, store, and rotate session ticket keys** via supported mechanisms (introduced in Nginx 1.23.2). Therefore, do not mechanically apply old static-key habits while ignoring modern release behavior.

In multi-node Nginx setups, keys auto-generated per instance are not automatically shared across machines. Choosing cross-node resumption versus per-node key isolation must fit your architecture, security posture, and secret-management capability.

## 8. TLS 1.3 0-RTT: Lower Latency With Replay Risk

### 8.1. What Is 0-RTT?

With TLS 1.3 resumption, a client may hold a valid PSK/ticket. If both sides support and enable **0-RTT early data**, the client can transmit application data right away before the new handshake completes.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx TLS 1.3
    Note over C,N: Client already holds ticket/PSK from prior connection
    C->>N: ClientHello + early data
    N->>N: Check whether 0-RTT is acceptable
    N-->>C: Handshake response
    Note over C,N: New channel finishes handshake
    C->>N: Subsequent application data
~~~

0-RTT does not guarantee the application accepts early data: the server may reject it or force the client to resend post-handshake. More importantly, **early data can be replayed** under certain attack models; TLS does not offer the same replay protection on 0-RTT data as on post-handshake data.

### 8.2. Business Risks

| Request | Impact If Early Data Is Replayed | Assessment |
| --- | --- | --- |
| `GET /assets/logo.svg` | Re-fetches a public static file | Lower risk if genuinely side-effect-free |
| `GET /api/export` | May trigger reports or consume quota | Never assume safe merely because method is GET |
| `POST /api/orders` | May create duplicate orders | High risk |
| `POST /api/payments` | May process duplicate payments | Very high risk |
| `POST /api/login` | May alter auth state and brute-force limits | Needs explicit assessment |

If an app must guard against side effects, enforce idempotency/anti-replay and state controls. Even so, **the safe starting position for most APIs is leaving 0-RTT disabled** until you have a measured need and dedicated policy.

### 8.3. Nginx and `ssl_early_data`

Nginx provides `ssl_early_data` in supporting versions and TLS builds. By default, 0-RTT is not required to use session resumption:

~~~nginx
# Enable deliberately only when the application handles replay.
# Never treat as a universal recommended setting:
ssl_early_data on;
~~~

Where early data is accepted, the application/gateway must distinguish early-data requests to allow, reject, or demand retries. In some Nginx setups, `$ssl_early_data` forwards a signal to the backend, yet **merely passing a header while still processing POSTs normally is unsafe**.

In foundational HTTPS practice, leave 0-RTT disabled and focus on TLS 1.3 + standard session resumption. Enabling 0-RTT warrants dedicated security review.

## 9. Session Resumption on the Nginx → HTTPS Upstream Hop

A system can run **two independent TLS sessions**:

~~~text
Client -- TLS A --> Nginx -- TLS B --> Backend
~~~

TLS A protects client ↔ Nginx. TLS B protects Nginx ↔ backend. Resuming TLS A does not automatically resume TLS B.

### 9.1. Directives for HTTPS Upstreams

In the HTTP proxy module, Nginx provides `proxy_ssl_session_reuse` to govern TLS session reuse when connecting to HTTPS upstreams:

~~~nginx
upstream secure_api_pool {
    server 10.42.0.11:8443;
    server 10.42.0.12:8443;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    ssl_session_cache shared:TLSCache:20m;

    location /api/ {
        proxy_ssl_server_name on;
        proxy_ssl_name api.internal.example;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls/backend-ca.pem;

        proxy_ssl_session_reuse on;
        proxy_pass https://secure_api_pool;
    }
}
~~~

In the snippet above:

- Both backends must **actually speak TLS** on port 8443.
- Upstream certificates must be valid for `api.internal.example` against the trusted CA.
- `proxy_ssl_server_name on` sends SNI per configuration.
- `proxy_ssl_session_reuse on` enables session reuse on **outgoing TLS connections**; it does not replace client-side `ssl_session_cache`.
- `proxy_pass https://secure_api_pool;` has no URI suffix, preserving the URI per standard prefix location rules.

Actual upstream session reuse also depends on the TLS library, backend, load balancing, tickets, and connection reuse behavior.

### 9.2. Distinguishing Upstream TLS Session Reuse From Upstream TCP Keepalive

| Mechanism | Needs a New TCP Connection? | Primary Effect |
| --- | --- | --- |
| Upstream TCP keepalive | No, if an appropriate open socket remains | Avoids creating a new TCP/TLS connection entirely |
| `proxy_ssl_session_reuse` | Possibly, whenever a new TLS connection opens | Can shorten TLS handshakes between Nginx and backend |
| HTTP load balancing | May select another backend | Decides which host handles the request; doesn't ensure TLS resumption |

Sound optimization evaluates **reducing new connections first**, then improving resumed handshake rates on connections that genuinely must open fresh.

If multiple HTTPS backends lack shared ticket-key state, hitting another backend won't resume; a valid full handshake still succeeds. Never disable certificate verification or share secret keys carelessly just to boost resumption metrics.

## 10. Multiple Nginx TLS Terminators Behind a Load Balancer

Suppose users reach one hostname served by two nodes:

~~~mermaid
flowchart TB
    C["HTTPS Client"] --> LB["L4 Load Balancer"]
    LB --> A["Nginx Edge A"]
    LB --> B["Nginx Edge B"]
    A --> UA["Session cache A / ticket keys A"]
    B --> UB["Session cache B / ticket keys B"]
    A --> API["API upstream"]
    B --> API
~~~

A handshake on Edge A does not make Edge B aware of session state:

- Session ID cache is scoped to the local process/instance, **not shared across machines**.
- Session tickets can be accepted on node B if key management and policy permit. If both nodes use distinct keys, B rejects resumption and runs a full handshake.
- Load balancer connection affinity can raise resumption rates compared to cross-node hopping, though affinity introduces load-distribution and failover trade-offs.
- TLS/certificate/policy settings across nodes must align. Sharing one hostname does not automatically equalize every setting.

Design should prioritize **key-management security and availability** over chasing a 100% resumption rate. Unresumed state falls back cleanly to a full handshake; hard failures occur only when certificates, protocols, networking, or backends break.

## 11. Relationship Between TLS Session Resumption and Performance

### 11.1. Cost Components to Separate

Conceptually break down client-observed latency:

~~~text
Request completion time
  ≈ DNS + transport setup
    + TLS handshake (when opening a new connection)
    + sending HTTP request
    + Nginx/backend processing
    + transferring HTTP response
~~~

This is a mental model, not a strict additive equation across protocols: DNS caches, steps pipeline/overlap, HTTP/2 multiplexes, and TLS 1.3 optimizes round-trips.

TLS resumption **can reduce**:

- Cryptographic work needed to start a new TLS connection.
- Round-trips on certain handshakes, most notably TLS 1.2 resumed vs. TLS 1.2 full.
- Initial delay before sending application data, especially at high RTT.

TLS resumption **does not automatically reduce**:

- Slow database queries, locks, or business logic.
- Large file download times on low-bandwidth links.
- Outages where no upstream backend is healthy.
- Requests requiring application authentication/authorization.
- Per-byte TLS record encryption overhead of application payloads.

### 11.2. CPU Load and New Connection Rate

Suppose a system serves 10,000 HTTP requests per minute:

- Pattern A: many requests flow over a small pool of keepalive/HTTP/2 connections.
- Pattern B: clients/proxies open thousands of new TLS connections due to premature closes.

Even with identical request counts, **handshake rate** in B is vastly higher. TLS resumption eases handshake cost in B, yet **you should not churn connections carelessly expecting resumption to erase all cost**.

There is no fixed multiplier like "resumption doubles speed." Gains depend on RTT, TLS version, ciphers, node count, browsers, concurrency, and cache/ticket hit rate.

### 11.3. When Is TLS Resumption Barely Noticeable?

- Clients hold long-lived HTTP/2 connections and rarely reconnect.
- Backend request processing takes seconds, dwarfing millisecond handshakes.
- Clients sit at low RTT and servers have ample spare CPU.
- New connections bounce across different hostnames/edge nodes or clients drop tickets.
- Session cache/ticket settings mismatch, leaving most handshakes full.

In such cases, improving connection reuse, backend latency, query efficiency, or response caching yields bigger wins.

## 12. Measuring: Are Sessions Actually Being Resumed?

### 12.1. Nginx `$ssl_session_reused` Variable

Nginx exposes:

~~~text
$ssl_protocol
$ssl_cipher
$ssl_session_reused
~~~

`$ssl_session_reused` is typically **`r`** when a TLS session was reused and **`.`** when it was not. Define a log format in `http`:

~~~nginx
log_format tls_trace
    '$remote_addr "$request" status=$status '
    'tls=$ssl_protocol cipher=$ssl_cipher '
    'reused=$ssl_session_reused '
    'request_time=$request_time upstream_time=$upstream_response_time';

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_cache shared:TLSCache:20m;
    ssl_session_timeout 30m;

    access_log /var/log/nginx/tls-trace.log tls_trace;

    location / {
        proxy_pass http://127.0.0.1:8080;
    }
}
~~~

If Nginx already has an HTTPS server, just add `log_format` in `http` and attach `access_log` to the right server to avoid duplicate virtual hosts. This is a **standalone snippet**, not meant to be pasted alongside every earlier example verbatim.

### 12.2. Reading Logs Correctly

Illustrative entries:

~~~text
GET / HTTP/1.1 status=200 tls=TLSv1.3 cipher=TLS_AES_256_GCM_SHA384 reused=.
GET / HTTP/1.1 status=200 tls=TLSv1.3 cipher=TLS_AES_256_GCM_SHA384 reused=r
~~~

The `r` flag tracks TLS session reuse, yet **access logs record per HTTP request, not per unique handshake**. One keepalive connection carries many requests that all inherit that connection's `$ssl_session_reused` value.

Therefore:

- Never divide `reused=r` lines by total access log lines to claim an exact **resumed TLS handshake percentage**.
- To measure resumption ratio accurately, count **new TLS connections** or use dedicated edge/TLS-handshake metrics.
- Separate TLS 1.2 and TLS 1.3, noting different clients/proxies handle tickets differently.
- `$request_time` **does not directly measure full TLS handshake duration**; it tracks Nginx HTTP request processing per variable definition. Do not use it alone to quantify TLS handshake savings.

### 12.3. Metrics to View Side by Side

| Metric | Purpose |
| --- | --- |
| New TLS connections/sec | Reveals whether handshake load is significant |
| Full vs. resumed handshakes per connection | Shows how much resumption is actually occurring |
| Edge CPU vs. application CPU | Separates crypto load from business-logic load |
| Client-side connect/TLS handshake latency | Measures direct user-facing impact |
| TTFB and p95/p99 request latency | Reflects end experience without blaming TLS for everything |
| Upstream timing/errors | Checks whether backends are the real bottleneck |
| Handshake failure/cert alert rate | Ensures resumption tuning didn't break HTTPS |

**Compare optimizations under equal load, network paths, and client behavior**—avoid changing DNS, keepalive, TLS config, and worker counts simultaneously or you won't know what moved the needle.

## 13. Practical Testing of TLS Resumption With OpenSSL and Curl

### 13.1. Verify HTTPS and Certificates First

In a lab with `app.example.test`, Nginx on port 443, and a cert signed by a trusted lab CA:

~~~bash
curl -v --resolve app.example.test:443:127.0.0.1 \
  --cacert /path/to/lab-ca.pem \
  https://app.example.test/
~~~

Run this only once you have a real lab Nginx server and CA/cert configured. **Never habitually pass `curl -k`** to skip cert checks in TLS security lessons. If Nginx runs on another host, substitute its test IP for `127.0.0.1`.

`curl -v` displays the TLS version and connection reuse across multiple requests in one command, yet **multiple requests on one connection** do not test TLS session resumption across new connections.

### 13.2. TLS 1.2: Test Reconnecting Across New Connections

On systems with a compatible OpenSSL CLI:

~~~bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_2 \
  -reconnect \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile /path/to/lab-ca.pem
~~~

Depending on OpenSSL version, output shows **`New`** or **`Reused`** across reconnect iterations. Check both certificate verification messages and handshake errors. `Reused` is meaningful only when the first connection establishes a session accepted on subsequent attempts.

`-reconnect` tests CLI reconnection behavior; it does not prove all production clients/browsers resume at the identical rate.

### 13.3. TLS 1.3: Tickets Often Arrive Post-Handshake

In TLS 1.3, `NewSessionTicket` may arrive **after the initial handshake finishes**, so closing the socket immediately can produce a session file missing the ticket needed next time.

Illustrative procedure:

~~~bash
# First connection: stay open long enough to receive NewSessionTicket.
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_3 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile /path/to/lab-ca.pem \
  -sess_out tls13-session.pem

# Subsequent connection, once the session file has valid data:
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_3 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile /path/to/lab-ca.pem \
  -sess_in tls13-session.pem
~~~

In practice, hold the first connection open until ticket receipt is printed and the session file is populated; stdin handling and post-handshake ticket timing vary across `openssl s_client` versions. Use interactive mode if needed so the socket doesn't close before the ticket arrives.

Confirm `Reused` or check `$ssl_session_reused` in Nginx logs. Do not assume `New` means Nginx is broken: ticket delay, expiry, rejection, or client/edge policy mismatches are all possible causes.

### 13.4. Verify the Exact Nginx Configuration

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -T
~~~

- `nginx -V`: inspects binary, version, modules, and linked libraries.
- `nginx -t`: checks syntax and filesystem readiness.
- `nginx -T`: prints included configs and active server/location blocks.

If Nginx runs inside a container or with custom `-p`/`-c`, target **that exact binary and config file**. `nginx -T` can reveal key/cert paths and secrets; never share raw dumps publicly.

Passing syntax checks **does not prove TLS sessions are resuming**. Open fresh test connections and inspect logs/metrics.

## 14. Commonly Misdiagnosed Cases

| Symptom | Possible Causes | Diagnostic Steps |
| --- | --- | --- |
| HTTPS returns 200 yet `reused=.` dominates | Fresh clients, expired cache/ticket, cross-node routing, or no ticket | Measure new TLS connections, tickets, cache size, and lifetime |
| High request rate yet low TLS CPU | HTTP/2/keepalive is reusing connections effectively | Count connections/handshakes rather than just requests |
| Tuning `ssl_session_cache` didn't change latency | Backend/network/RTT dominates over handshakes | Separate handshake latency from request latency |
| Resumption drops after scaling Nginx | Clients hop nodes; differing session caches/ticket keys | Check load-balancer routing and key management |
| TLS 1.3 test shows zero resumption | Client closed before ticket, expired ticket, or tickets disabled | Keep connection open for `NewSessionTicket`, inspect logs and ticket config |
| Enabling `ssl_session_tickets off` drops TLS 1.3 reuse | TLS 1.3 resumption depends on tickets/PSKs | Re-evaluate ticket policy and safe key rotation |
| Browser logs user out after TLS session expires | Almost never caused directly by TLS TTL | Debug cookies, session store, and auth/tokens |
| Upstream SSL fails despite healthy client TLS | Client–Nginx TLS differs from Nginx–backend TLS | Check `proxy_ssl_*`, SNI, CA/certs, backend port |
| One HTTPS backend fails to resume | Differing ticket keys/policies on that backend | Inspect outbound reuse and deployment parity |
| TTFB rises after enabling 0-RTT | Backend rejects early data, anti-replay delays, or unrelated factors | Never assume 0-RTT is always faster; measure and verify safety |
| Resumption resets after reload | State/key changed or old sessions invalidated | Check shared cache scope, ticket-key rotation, and worker lifecycle |
| HTTP 502 after TLS changes | Bad cert, library mismatch, or upstream handshake failure | Inspect Nginx error log, SNI, trust chain, and backend listener |

A system with **low resumption yet strong security and fast latency** still runs cleanly. Conversely, high resumption never compensates for broken app sessions, plaintext upstreams, or poorly protected ticket keys.

## 15. Practice Exercises With Solutions

### Exercise 1 — HTTP Keepalive or TLS Resumption?

A browser sends 12 requests over one HTTPS connection, closes it, opens a new HTTPS connection, and successfully reuses its old ticket.

**Question:** how many times was TLS session resumption used in this sequence?

**Answer:** The first 12 requests reused one **HTTPS connection** without running a resumed handshake per request. When the browser opened a **new HTTPS connection** and the ticket was accepted, one **TLS session resumption** occurred. They are distinct concepts.

### Exercise 2 — Distinguishing Session ID and Ticket

Given two descriptions:

1. The server stores session state in a cache; the client sends an ID to look it up.
2. The client stores a server-issued ticket; the server uses a matching ticket key to accept resumption.

**Answer:** (1) TLS 1.2-style session ID resumption; (2) session ticket. In TLS 1.3, standard resumption uses PSKs and tickets.

### Exercise 3 — Two Nodes Sharing Cache Names

Two Nginx Edge nodes A/B share:

~~~nginx
ssl_session_cache shared:TLSCache:20m;
ssl_session_timeout 30m;
~~~

A client full-handshakes with A, then opens a new connection routed to B.

**Question:** Is B guaranteed to resume this session?

**Answer:** No. `shared` cache is memory shared **within each individual Nginx instance**, not distributed across machines. For tickets, whether B accepts them depends on compatible ticket keys/policies; otherwise B performs a full handshake.

### Exercise 4 — Why Keep 0-RTT Off for Payment APIs?

Someone proposes `ssl_early_data on` across all HTTPS endpoints to shave off one RTT.

**Answer:** Early data carries replay risk; state-changing requests like creating payments or orders can trigger duplicate side effects. 0-RTT is not safe by default and isn't needed for normal TLS 1.3 resumption. Anti-replay enforcement and early-data awareness in the app are required before considering it.

### Exercise 5 — Which TLS Hop Is Being Optimized?

Deployment:

~~~text
Browser --HTTPS--> Nginx --HTTPS--> API
~~~

An operator adds `ssl_session_cache shared:SSL:20m;` assuming session reuse with the API is now enabled.

**Answer:** Incorrect conclusion. `ssl_session_cache` governs **client-facing TLS terminated by Nginx**. On the Nginx → HTTPS API hop, inspect `proxy_ssl_session_reuse` and upstream TLS/backend policy—alongside upstream certificate verification and proper keepalive.

### Exercise 6 — Is a Resumption Rate Computed From Access Logs Reliable?

Nginx logs 9,000 HTTP requests in access logs, with 6,000 showing `reused=r`. A report claims "66.7% of TLS handshakes were resumed."

**Answer:** The report lacks solid evidence. Access logs can contain **multiple requests per single TLS connection**, so log-line ratios do not equal handshake ratios. Count new connections or use dedicated TLS handshake metrics instead.

### Exercise 7 — Is Increasing Timeout Always Better?

A team raises `ssl_session_timeout` from 10 minutes to several hours to save CPU.

**Analysis hint:** Measure intervals between client reconnects, current resumption rates, handshake CPU load, and ticket-key rotation policy. Longer timeouts may boost resumption yet widen the acceptance window for old session/ticket state; clients may discard tickets anyway or hit different nodes. Never raise timeouts blindly without metrics.

### Exercise 8 — Testing TLS 1.3 Without Seeing `Reused`

A tester runs `openssl s_client -tls1_3`, disconnects right after seeing the certificate, then runs `-sess_in` and fails to resume.

**Answer:** TLS 1.3 tickets can be sent post-handshake; the tester exited before receiving/saving `NewSessionTicket`. Hold the initial connection open long enough to receive the ticket, verify the session file, then re-test against the same hostname and compatible config.

## 16. HTTPS Deployment Checklist and Summary

Before tuning session resumption:

1. **Where does TLS sit?** Do clients terminate at CDN, load balancer, or Nginx? Does upstream use independent HTTPS?
2. **Are many new connections opening?** Good HTTP keepalive/HTTP/2 may already keep handshake rates low.
3. **Which TLS features are supported?** Are TLS 1.2, TLS 1.3, OpenSSL, and certificate policies compatible with clients?
4. **Which resumption mechanism?** Session ID cache, tickets, or TLS 1.3 PSK; do `ssl_session_cache` and `ssl_session_timeout` behave as expected on your Nginx version?
5. **How are ticket keys protected and rotated?** Are custom keys set, and in multi-node setups are keys safely managed without leakage?
6. **Is 0-RTT enabled unintentionally?** If enabled, has the application been built to prevent replay on side-effecting endpoints?
7. **Are measurements accurate?** Distinguish request logs from connection/handshake metrics; track CPU, latency, and full/resumed rates.
8. **Is TLS security preserved?** Never skip cert verification, re-enable weak protocols, or share ticket keys recklessly just for higher reuse.
9. **What happens on scale/reload?** Are session caches and ticket keys scoped safely, how are active connections drained, and do clients fall back cleanly to full handshakes?

**Conclusion:** TLS session resumption cuts the cost of establishing **new TLS connections** by reusing valid cryptographic state. In Nginx, understand session caches, session tickets/PSKs, timeouts, and scopes across workers/machines. HTTP keepalive and HTTP/2 **avoid opening new connections**, whereas TLS resumption **lowers the cost when new connections must open**. Good designs measure real metrics, preserve strict certificate verification and safe ticket-key rotation, and keep 0-RTT off for unguarded state-changing operations.
