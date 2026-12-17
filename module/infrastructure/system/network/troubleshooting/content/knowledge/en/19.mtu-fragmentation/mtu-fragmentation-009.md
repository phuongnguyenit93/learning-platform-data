# Verifying Large Bidirectional Transfers After Remediation

An HTTPS service had its VPN path MTU adjusted after users reported "small requests work, large file downloads stall halfway." Operations ran `ping` with small packets, got replies, and declared the incident closed. Yet after deployment, **a 100 MiB download succeeded while a 100 MiB upload still timed out**. Send- and receive-direction MTUs might be mismatched, ICMP Packet Too Big might be blocked in one direction, a proxy might be buffering the request body, or an HTTP-layer size limit might still exist.

This lesson belongs to the **MTU and Fragmentation** chapter of the `NETWORK_TROUBLESHOOTING` module. The goal is not merely "how much to tune MTU," but designing a **post-remediation verification workflow for large bidirectional data transfers** with controls, measurements, data-integrity confirmation, and incident closure criteria. We follow the module's direction: start from symptoms and blast radius; check DNS, IP, routing, TCP, TLS, and HTTP; use tests, packet captures, and logs to isolate causes rather than altering config by guesswork.

## 1. Learning outcomes

After this lesson, you can:

1. Explain why small pings, TCP handshakes, or short HTTP responses **do not prove** large transfers have recovered.
2. Distinguish **client→server** from **server→client** and identify the primary data sender in uploads, downloads, gRPC, or QUIC.
3. Plan post-fix verification with baselines, test matrices, test datasets, reasonable load, SLOs, and pass/fail criteria.
4. Verify MTU, PMTU, TCP MSS, Path MTU Discovery (PMTUD), and Packetization Layer PMTUD (PLPMTUD) without conflating ICMP data with application outcomes.
5. Test large files bidirectionally with `curl`, verifying HTTP status, byte counts, hashes, and server/gateway logs.
6. Use `iperf3`, `ss`, `tcpdump`, interface counters, and monitoring to distinguish packet drops/PMTU from quotas, congestion, TLS, and application issues.
7. Identify packet-capture limitations from offload, tunnel encapsulation, reverse proxies, CDNs, and path asymmetry.
8. Report full before/after comparisons, run multi-source/destination regression checks, and decide on rollback/escalation if failures remain.

> **Testing safety:** All hostnames like `upload.test.example`, `download.test.example`, `test-server.internal.example` and addresses `203.0.113.50`, `198.51.100.20`, `2001:db8:50::50` are examples only. Tests with large files, `iperf3`, UDP, or packet captures can consume bandwidth, resources, storage, and expose sensitive data. Run only against **authorized test targets** with bounded volume, rate, duration, concurrency, and an assigned owner. Do not disable TLS checks, open firewalls, or alter production MTU just to get a "PASS".

---

## 2. Why does "ping works" fail to prove a fix is complete?

An application connection passes through multiple phases:

```text
Client                  Gateway/VPN/Proxy                   Server
  | DNS, route                  |                              |
  | TCP SYN / SYN-ACK           |                              |
  | TLS ClientHello/Finished    |                              |
  | GET /small                  |                              |
  |<---- 200 OK, 1 KiB body ----|----------------------------- |
  |                             |                              |
  | POST 64 MiB body ---------->|---- ... large pkt drop? ---> |
  |<-------- timeout -----------|                              |
  |                             |                              |
  | GET /large                  |                              |
  |<--- 64 MiB body ------------|---- return PMTU? ------------|
```

DNS, TCP SYN, and many TLS messages can be small enough to cross a Path MTU-constrained link. Once app data grows large, TCP or UDP/QUIC can emit packets near the MTU ceiling, triggering failures **only after the connection is established**.

Common "false fix" patterns:

- Running only `ping -c 3` with a small default payload.
- Checking only `curl -I` (HEAD) without downloading a GET body.
- Uploading a few KiB and concluding multi-GiB uploads are fine.
- Measuring only **downloads** without measuring **uploads**.
- Checking only that the app returns HTTP 200 without comparing byte count or checksum.
- Testing only IPv4 while ignoring IPv6 with different PMTU/policies.
- Testing only one edge/CDN/proxy while ignoring the affected users' path.
- Running `iperf3 -R` successfully and concluding "all bidirectional apps are healthy".
- Temporarily lowering TCP MSS in a test tool without testing the real application transfer path.
- Closing the incident right after fixing without monitoring recurrence when routes/VPNs shift.

**Principle:** Verification must reproduce the **exact failing characteristics** (volume, data direction, protocol, client, network path, session length), while also confirming previously healthy paths were not broken.

## 3. Distinguishing MTU, MSS, PMTU, fragmentation, and black holes

### 3.1. MTU is a limit of a single link/layer

MTU (Maximum Transmission Unit) is normally the maximum size of an **IP packet** that an interface/link-layer path can transmit without fragmentation at that IP layer. On standard Ethernet, **L3 MTU 1500 bytes** differs from the Ethernet frame size on the wire, which also includes headers/trailers and possibly VLAN tags.

In a VPN/tunnel, inner IP payloads sit inside encapsulated packets. Outer headers (IP, UDP, ESP, WireGuard, VXLAN, GRE, etc.) consume part of the underlying link's capacity. Therefore:

```text
Underlay IP MTU = 1500 bytes (example)
    |
    +-- outer IP + UDP/ESP/tunnel overhead
    |
    +-- inner IP packet traveling inside tunnel
             |
             +-- TCP/UDP headers
             +-- application bytes
```

If inner MTU is set larger than post-encapsulation capacity allows, packets may be dropped, fragmented under certain conditions, or require Path MTU signals to the sender.

**No single "subtract 80 bytes" rule fits every tunnel.** Overhead depends on protocol, cipher, outer IPv4/IPv6, padding, VLANs, provider, and tunnel features.

### 3.2. Path MTU is the smallest limit along the path

**PMTU** is the maximum IP packet size the path from sender to receiver can carry under current path conditions. It can differ between:

- Client→server and server→client.
- IPv4 and IPv6.
- One CDN edge and another edge.
- VPN on vs. off, or the same VPN across different ECMP routes.
- TCP traffic and QUIC UDP traffic due to policies/tunnels/ECMP.

Saying "link MTU 1500" does not prove **end-to-end PMTU** is 1500.

### 3.3. TCP MSS and application size

TCP MSS (Maximum Segment Size) describes the maximum **TCP payload** announced in SYN (and SYN-ACK in the reverse direction). For IPv4 without IP/TCP options and IP MTU 1500, the usual math is:

```text
IPv4 IP MTU           = 1500
Minimum IPv4 header   = 20
Minimum TCP header    = 20
Illustrative TCP MSS  = 1460 bytes
```

For IPv6 IP MTU 1500 and minimum TCP/IP headers:

```text
IPv6 IP MTU           = 1500
IPv6 header           = 40
Minimum TCP header    = 20
Illustrative TCP MSS  = 1440 bytes
```

These are **illustrative figures**, not proof every SYN must advertise 1460/1440. TCP options, encapsulation, system policies, and PMTU can alter real segment sizes. Do not divide HTTP body bytes by 1460 to compute exact wire packet counts.

### 3.4. PMTUD, ICMP, and black holes

When a packet is too large for a path:

- IPv4: routers may fragment if permitted, yet with **DF (Don't Fragment)** set and a lower path MTU, devices normally must drop and emit ICMP Destination Unreachable, Fragmentation Needed (Type 3, Code 4).
- IPv6: intermediate routers **do not fragment** packets. Devices may send ICMPv6 Packet Too Big (Type 2) to the sender. Only the source can create IPv6 Fragment headers conditionally; IPv6 does not work like IPv4 router fragmentation.
- The sender uses this info to update PMTU/packet size, or alternative mechanisms like PLPMTUD use transport-layer feedback to discover usable sizes.

A **PMTU black hole** can happen when oversized packets are dropped yet size-reduction info fails to reach the sender or is never applied. Symptoms: small packets succeed, large transfers time out/retransmit repeatedly, sometimes failing in one direction only.

**Do not "fix" this by blocking all ICMP.** ICMPv4 Fragmentation Needed and ICMPv6 Packet Too Big play vital roles; firewall policies should handle exact types/codes, guard against spoofing, and consider security rather than blindly allowing/blocking everything with one rule.

### 3.5. Fragmentation is not the default solution

IPv4 fragmentation can move some datagrams across certain paths, yet adds overhead, raises the chance of losing whole datagrams if one piece drops, and interacts poorly with NAT, firewalls, and IDS. Some gear drops fragments by policy. In IPv6, routers do not perform fragmentation.

After remediation, the goal is normally **stable large app transfers with PMTU-appropriate packetization**, not proving routers are fragmenting as much as possible.

## 4. Two transfer directions: define accurately so tests do not skew

"Upload" and "download" should be defined by **who sends the bulk of application bytes**, not merely who sent SYN.

| Flow | Who initiates TCP connection? | Who sends large data? | Key observations |
|---|---|---|---|
| HTTP GET file download | Usually client | **Server→client** | Server packet size/MSS, return path, client gets full body |
| HTTP POST/PUT upload | Usually client | **Client→server** | Client packet size/MSS, proxy buffering, server gets full body |
| Standard TCP `iperf3` | `iperf3` client | **`iperf` client→`iperf` server** | Measures client-sending direction |
| TCP `iperf3 -R` | Client usually initiates control | **`iperf` server→`iperf` client** | Measures reverse direction |
| gRPC unary small req, large resp | gRPC client | **Server→client** | Response stream/trailers |
| gRPC client streaming | gRPC client | **Client→server** | Streaming request/deadline/flow control |
| QUIC upload/download | Client usually initiates connection | Depends on request/response | UDP path, congestion, packet loss |
| Backup/replication | Architecture-dependent | Each direction at different times | Progress logs, byte counts, checksums |

An HTTP GET still sends requests and ACKs client→server. Yet that **does not equal pushing a 100 MiB payload to the server**. Conversely, a POST upload receives a small response from the server without testing large downloads.

### 4.1. Path asymmetry is a real phenomenon

Client→server and server→client can traverse:

- Different BGP routes.
- Different ECMP hashes by 5-tuple.
- Differently configured tunnel ingress/egress.
- Different directional firewall ACLs or NAT states.
- Different WAN shaping/policing for upload vs. download.
- Different proxy/CDN body handling by direction.

Do not take passing `ping` Echo Request/Reply as proof both directions treat large TCP data identically. Small ICMP Echoes and large TCP/UDP packets can follow different routes or policies.

### 4.2. Verification requires a bidirectional matrix

At minimum, with a real client and an authorized endpoint:

1. **C→S:** Upload sufficiently large data; server confirms full byte receipt and matching checksum.
2. **S→C:** Download data of the same size; client confirms full byte receipt and matching checksum.
3. **Persistence:** repeat after idle periods, on reused connections, and on new connections if the original failure was time-dependent.
4. **Variants:** IPv4/IPv6, VPN on/off, direct/required proxy, different edges **where practically relevant and authorized**.
5. **Real app:** verify SLOs and critical requests, not only synthetic tools.

## 5. Freezing conditions before and after remediation

Before running post-checks, record the **approved change** and initial conditions:

| Item | What to keep in the report | Reason |
|---|---|---|
| Pre-fix symptom | e.g., 64 MiB upload timed out at ~40 MiB, 64 MiB download OK | Clear regression target |
| Verified hypothesis | PMTU/ICMP drop, tunnel overhead, or proxy? | Avoid equating "changed MTU" with root cause |
| Change point | Client interface MTU, VPN inner MTU, MSS clamp, ICMP policy, NAT? | Confirm active effective configuration |
| Deployment time | ISO 8601 and target devices/replicas | Correlate logs, rollout, rollback |
| Source | Host/pod, source IP, namespace, VPN/proxy | Avoid testing the wrong path |
| Destination | Hostname, IP, port, server/edge | Ensure exact target |
| Protocol | TCP/TLS/HTTP2, UDP/QUIC HTTP3 | MTU can affect transports differently |
| Test data | Byte count, digest, file type, Content-Encoding | Catch truncation or content alteration |
| Load and duration | Requests/concurrency, rate, test duration | Limit load and compare fairly |
| Pass thresholds | Throughput SLO, errors, integrity, tail latency | Objective PASS/FAIL criteria |

### 5.1. Before/after results must compare apples to apples

Do not compare "pre-fix 16 KiB upload failed" with "post-fix 10 MiB download passed": those are two different tests. Preserve the same endpoint, source, size, and protocol before/after whenever possible, or explicitly note **baseline missing/differing** if reproducing the old failure carries risk.

**Do not roll back solely to prove failure** if doing so disrupts production. Use pre-fix telemetry/captures plus safe post-fix tests to substantiate.

### 5.2. Multi-step test levels

Recommended incremental ramp, e.g.:

- Level 1: a few KiB GET/POST to confirm DNS, TCP, TLS, auth, route.
- Level 2: 64–256 KiB to exceed handshake scale and a couple of TCP windows.
- Level 3: 1–8 MiB to exercise multiple segments and ACK/loss recovery.
- Level 4: 16–128 MiB or the actual failing size, **only when authorized and system capacity allows**.
- Level 5: load equivalent to SLO/peak hour in a bounded test, avoiding production spikes.

These levels are **illustrative**, not mandatory standards. For an API with an 8 MiB body limit, do not send 128 MiB and blame `413 Payload Too Large` on MTU.

## 6. Designing safe large-data test endpoints

### 6.1. Separating test files from production data

Prefer test endpoints provided by the owner, e.g.:

```text
GET  /diagnostics/blob/16MiB
POST /diagnostics/upload
GET  /diagnostics/receipt/{test-id}
```

A good test endpoint:

- Authenticates the runner/role, enforcing size and rate limits.
- Does not overwrite business data.
- Returns exact `bytes_received` and SHA-256 digest computed by the server from actual received bytes; includes correlation ID.
- For downloads, serves a **fixed file with a known digest** without dynamically altering content.
- Disables or explicitly logs `Content-Encoding`/compression when byte-for-byte checks are needed; enforces file retention/cleanup policy.
- Logs host/edge, proxy hops, transport, timestamp, and status.
- Sets sensible timeouts/capacity, avoiding disguised load testing.

Without a safe endpoint, **do not send large POSTs/PUTs to arbitrary APIs**. Coordinate with the owner to define a proper test path.

### 6.2. Preparing synthetic payloads when authorized in lab

The commands below are examples for generating test files **in a lab workspace**, never run on production or a service's source workspace without permission:

```bash
# Linux lab only: 16 MiB synthetic data, high entropy to avoid heavy compression
dd if=/dev/urandom of=payload-16MiB.bin bs=1M count=16 status=progress

# Measure bytes and digest of source file; never use real customer data
stat -c '%s bytes' payload-16MiB.bin
sha256sum payload-16MiB.bin
```

On macOS, `stat -f '%z bytes'` has different syntax; on Windows use `Get-Item` and `Get-FileHash -Algorithm SHA256`. Not all `dd` versions support `status=progress`.

Suppose the source file is `16 × 1,048,576 = 16,777,216 bytes`. Record **MiB** ($2^{20}$ bytes) accurately, distinct from MB ($10^6$ bytes), to avoid size mismatches.

**Warning:** Easily compressible data may transmit only a few KiB on the wire despite reporting a large decompressed body. To test large-data paths, use low-compressibility payloads and record `Content-Encoding`; standard TLS 1.3 has no TLS compression, yet proxies may alter encoding.

## 7. Verifying large uploads: client → server

### 7.1. Curl POST with test file

Use authorized endpoints only, e.g.:

```bash
curl --http1.1 -v \
  --connect-timeout 5 --max-time 120 \
  -H 'Content-Type: application/octet-stream' \
  -H 'Accept: application/json' \
  --data-binary @payload-16MiB.bin \
  -o upload-result.json \
  -w 'http=%{http_code} version=%{http_version} ip=%{remote_ip} sent=%{size_upload} total=%{time_total} speed_up=%{speed_upload}\n' \
  https://upload.test.example/diagnostics/upload
```

Explanation:

- `--data-binary @file` sends the body as raw file bytes rather than an assumed JSON object.
- `--http1.1` pins this test's protocol; if production uses HTTP/2, test HTTP/2 separately.
- `--connect-timeout` and `--max-time` bound duration; match them to expected speeds and test policy to avoid false negatives from overly tight timeouts.
- `size_upload` shows how many bytes `curl` reports sending; **it does not prove the server stored or verified integrity**.
- `speed_upload` is average speed as defined by `curl` for the transfer; do not equate it with physical link bandwidth.
- Inspect `http_code` and response file; HTTP 200/201/204 does not guarantee all data was verified.

If the system requires auth, supply tokens/mTLS via approved secure mechanisms; do not put secrets inline in example commands or enable traces that log credentials.

### 7.2. Verifying byte count and SHA-256 on the server

A well-designed test response might return:

```json
{
  "test_id": "mtu-check-20261208-001",
  "bytes_received": 16777216,
  "sha256_received": "digest-computed-by-server-from-actual-bytes",
  "complete": true
}
```

Compare:

1. Source payload size: `16,777,216 bytes`.
2. Source digest `sha256sum payload-16MiB.bin`.
3. Actual `bytes_received` counted by the server.
4. Digest computed by the server **after full receipt**.
5. HTTP status, request ID, and server error logs.
6. If durable storage is the goal, verify durable write/read-back per app criteria.

A server might return 200 for a **queued request** without ensuring data was saved completely. Thus the **digest computation point** must be defined by the test endpoint.

### 7.3. Watch out for proxy buffering and HTTP 100-continue

On large uploads, behavior may look like:

```text
Client --upload 16 MiB--> Reverse proxy (receives all and buffers)
Proxy --upload upstream--> Backend service
Backend --status/receipt--> Proxy --> Client
```

When the client finishes uploading to the proxy, the backend **has not necessarily** received everything yet. Check proxy and backend logs by request ID, recording bytes received at each hop and where time is spent.

Some HTTP/1.1 clients use `Expect: 100-continue` for large requests, introducing a pause before sending the body. HTTP/2 has its own flow control; **do not confuse Expect/flow-control delays with PMTU** when captures and logs show no packet loss.

### 7.4. PUT against an authorized test path

If the test server expects PUT:

```bash
# PUT to owner-allocated test object/path; never overwrite real objects
curl --http1.1 --upload-file payload-16MiB.bin \
  --connect-timeout 5 --max-time 120 \
  -o upload-result.json \
  -w 'http=%{http_code} sent=%{size_upload} total=%{time_total}\n' \
  https://upload.test.example/diagnostics/objects/mtu-case-001
```

`--upload-file` typically uses PUT on HTTP URLs, though semantics depend on the server; verify the upload is accepted and reading the object back yields matching bytes/hash. If it times out, **do not blindly retry** side-effecting writes; check idempotency/receipts and object state before resending.

## 8. Verifying large downloads: server → client

### 8.1. Downloading a fixed blob

```bash
curl --http1.1 -v \
  --connect-timeout 5 --max-time 120 \
  -H 'Accept-Encoding: identity' \
  -o download-16MiB.bin \
  -w 'http=%{http_code} version=%{http_version} ip=%{remote_ip} received=%{size_download} total=%{time_total} speed_down=%{speed_download}\n' \
  https://download.test.example/diagnostics/blob/16MiB
```

Explanation:

- GET makes the server send the main payload in the server→client direction.
- `-o download-16MiB.bin` saves the body for hash verification instead of printing binary to the terminal.
- `Accept-Encoding: identity` requests no content coding if the server honors it; **verify actual `Content-Encoding` and bytes**, as proxies/servers may behave differently.
- `size_download` reflects downloaded bytes per `curl` definition, which may not equal `Content-Length` if compressed/chunked, ranged, or transformed.
- Compare HTTP 200/206, `Content-Range`, response headers, ETag/checksum, and file size against the **expected object**.
- If the endpoint streams responses, `Content-Length` may be absent; check completion markers and final byte count/hash.

### 8.2. Checking whether the received file has all bytes

```bash
stat -c '%s bytes' download-16MiB.bin
sha256sum download-16MiB.bin
```

Compare against the **independently known** digest of the file on the server/test repository. Do not "hash the downloaded file, see a hash exists" and conclude it transferred right: any file, even a truncated one, has a SHA-256. Know the expected digest from the server or trusted manifest.

### 8.3. HTTP HEAD does not replace GET

```bash
# Reads headers only, DOES NOT transfer large body
curl -I https://download.test.example/diagnostics/blob/16MiB
```

HEAD can return 200 with `Content-Length: 16777216` without **proving** the body transferred. If you want GET while discarding output, `-o /dev/null` performs GET, though you cannot verify file hashes without a streaming hash/receipt mechanism.

### 8.4. File size, Content-Length, and Range

Situations that complicate results:

- Chunked `Transfer-Encoding` (HTTP/1.1) may omit `Content-Length`.
- HTTP/2 does not use HTTP/1.1 chunked framing; DATA frames and stream states differ.
- `Content-Encoding` gzip/br makes wire bytes differ from decompressed representation size.
- A client may send Range and receive `206 Partial Content` instead of the full object.
- CDN/edge caches may serve a different object version with a different ETag.
- Download resume may stitch multiple fetches; verify the complete final file.
- TLS records, TCP segments, and HTTP bodies are distinct framing layers.

Therefore post-checks should use **a known object, consistent response metadata, and end-to-end hashes/bytes**.

## 9. Testing upload and download on the same network path

Uploading via `upload.test.example` and downloading via `download.test.example` may hit **two different backend/CDN paths**. When evaluating MTU on the **same path**, prefer the same virtual host/VIP/edge when architecture permits:

```text
Test client
  |
  | TCP/TLS to test-server.internal.example:443
  v
Same gateway/proxy/VPN path
  |---- POST /diagnostics/upload  -> server receives 16 MiB
  |<--- GET  /diagnostics/blob    <- server sends 16 MiB
```

Record completely:

- Actual remote IP and hostname.
- Egress interface, tunnel, proxy route.
- Source IP/port and NAT mapping per connection.
- Certificate/SNI, HTTP version, auth context.
- Request IDs at gateway and backend.
- Response codes, bytes/hashes in both directions.

Do not assume **same hostname** means same backend: load balancers can pick different nodes per connection or HTTP request. To pin a specific endpoint, use authorized routing/backend logs; `curl --resolve` pins IPs on direct paths yet cannot force backend selection behind an LB.

## 10. Using iperf3 to separate transport paths from HTTP

`iperf3` measures throughput and helps verify bidirectional TCP/UDP between two **authorized** endpoints. It **does not replace** HTTP/TLS/app tests: protocols, sockets, ports, proxy paths, or QoS classes can differ.

### 10.1. Deployment conditions

- Receiver runs `iperf3 -s` on an owner-approved **test host**, on a dedicated port (usually 5201).
- Firewalls open for exact source/dest/port **within the approved test scope**; never open production ports casually.
- Record `iperf3 --version` on both sides and system timestamps.
- Pick duration, concurrency, and rate that avoid overloading.

The following commands are templates for **lab environments only**:

```bash
# Run on authorized test server
iperf3 -s -p 5201

# On test client: TCP client -> server
iperf3 -c test-server.internal.example -p 5201 -t 20

# On test client: TCP server -> client
iperf3 -c test-server.internal.example -p 5201 -t 20 -R
```

`-R` is a **reverse test**: the `iperf3` server sends test data back to the client. While the client still opens the control connection, **primary payload direction** reverses. This is a quick way not to miss the download direction.

Some versions support `--bidir`, though it is optional; when comparing directions separately and isolating causes, running **two sequential runs** is usually easier to analyze.

### 10.2. Metrics to record

| Metric | Meaning | What must not be inferred |
|---|---|---|
| sender throughput | Rate recorded by sender | Server processed equivalent HTTP |
| receiver throughput | Actual rate received by receiver | App file passed SHA-256 integrity |
| TCP retransmits | Statistically retransmitted TCP data segments | Every retransmit is MTU-related |
| RTT/cwnd if shown | Transport state during test | Exact for every app/flow |
| interval throughput | Per-interval speed; reveals stalls | A single slow second is root cause |
| reverse test | Server sends primary payload | Path/NAT matches HTTP GET identically |
| test port 5201 | `iperf3` flow ran on this port | TCP/443/proxy policies were verified |

### 10.3. Why not rely solely on `iperf3` PASS?

A tunnel/firewall may classify TCP/5201 differently from HTTPS/TCP443, proxies apply only to HTTP, and load balancers sit outside the `iperf3` flow. Thus:

- Bidirectional `iperf3` PASS, curl upload FAIL → investigate proxy buffering, HTTP request body limits, server quotas, TLS/app semantics.
- One-way `iperf3` FAIL, curl in that direction also FAIL → suspect transport/path, yet correlate routes and packets.
- `iperf3 -P 8` fast, `-P 1` stalls → multi-flow can mask single-flow/congestion issues; not enough to declare MTU fixed.
- `iperf3 -M <mss>` can **pin test MSS** on some platforms; using it may make a test PASS via a workaround real apps lack. If testing a different MSS, note it as a distinguishing diagnostic test, not full acceptance verification.

### 10.4. UDP `iperf3` and QUIC are not the same

If an incident involves UDP datagrams, `iperf3 -u` can measure loss/jitter/rate yet cannot replace QUIC/HTTP3:

```bash
# Only when owner approves 2 Mbit/s load for 15s on test network
iperf3 -c test-server.internal.example -p 5201 -u -b 2M -t 15

# Reverse UDP as supported by version
iperf3 -c test-server.internal.example -p 5201 -u -b 2M -t 15 -R
```

`-b` caps target send rate. Never run uncapped UDP or flood to measure. UDP loss/jitter can rise due to QoS, policers, congestion, or test-host CPU; not all loss is MTU. If the problem is QUIC, add strict HTTP/3, QUIC logs, packet sizes, PTO, and handshakes.

## 11. PMTU probes: helpful yet not the sole PASS criterion

### 11.1. Linux IPv4: ping with DF

Assuming an IPv4 path with IP MTU 1500, minimum 20-byte IPv4 header, and 8-byte ICMP Echo header:

```text
IP MTU 1500
- IPv4 header 20
- ICMP header 8
= ICMP Echo payload 1472 bytes
```

Illustrative Linux commands:

```bash
# IPv4 ICMP Echo, DF via iputils -M do; 3 times only, lab example
ping -4 -M do -s 1472 -c 3 203.0.113.50

# Compare a few smaller sizes if permitted
ping -4 -M do -s 1400 -c 3 203.0.113.50
ping -4 -M do -s 1200 -c 3 203.0.113.50
```

Important notes:

- `-s` is ICMP Echo **data payload**, not the entire IP packet.
- Figures assume **no IPv4 options, extra tunnel overhead on inner path, or other headers**.
- If interface/path MTU is not 1500, the math changes.
- If ICMP Echo is blocked by policy or responder rate-limits, ping timeouts **do not prove PMTU is too small**.
- When seeing errors like `Frag needed and DF set` or `message too long`, distinguish **local kernel** MTU reports from ICMP returned by in-path devices.

### 11.2. IPv6 requires different header math

With IPv6 MTU 1500, 40-byte basic IPv6 header, and 8-byte ICMPv6 Echo header:

```text
1500 - 40 - 8 = 1452 bytes ICMPv6 Echo payload (assuming no extensions)
```

Example:

```bash
# IPv6 ICMP Echo probe; does not imply verifying TCP MSS
ping -6 -s 1452 -c 3 2001:db8:50::50
```

Not all `ping` tools and OSes share the same flags. IPv6 Packet Too Big (ICMPv6 Type 2) must be handled properly; passing small pings does not test HTTP/3 flows or large TCP transfers.

### 11.3. `tracepath` and observed PMTU

On Linux, `tracepath` can report PMTU info on supported routes:

```bash
tracepath -n 203.0.113.50
```

Yet `tracepath` probes do not necessarily match HTTPS flows/hashes/policy paths; routers may limit control-plane ICMP. `no reply` or unresponsive hops do not pinpoint exact drops. Use as supplemental data; **do not close an incident merely because `tracepath` prints expected `pmtu`**.

### 11.4. PMTU test direction must be explicit

When client pings server, there are both client→server Echo Requests and server→client Echo Replies. If either direction drops, failing pings alone do not isolate the failing direction. To test one direction sending large data, you need:

- The real sender transmitting large payloads in the suspected direction.
- Captures/metrics at sender and receiver, plus intermediate devices if available.
- ICMP PTB/Frag Needed returning **to the exact sender** in that direction.
- Verification of retransmissions/loss/ACK progress or full body receipt by the app.

## 12. Post-fix MSS clamping: verify effectiveness on both ends

A common mitigation for TCP PMTU over tunnels is **MSS clamping** matched to expected PMTU. Yet:

- MSS is info in TCP SYN/SYN-ACK defining a peer's segment receive capacity for **each data direction**.
- Clamping in one direction does not mean both directions are configured right.
- Rules may apply only to one source subnet, interface, tunnel, or TCP/IPv4 while missing IPv6 or proxy paths.
- Connections already established prior to a rule change retain their old negotiated MSS; test **new connections**.
- MSS clamping affects only **TCP**, not directly fixing QUIC/UDP datagram sizes or ICMP black holes in other protocols.

### 12.1. Observing SYN/MSS

Linux example at an authorized capture point:

```bash
# Observe SYN/SYN-ACK and MSS options on TCP/443
sudo tcpdump -ni enp1s0 -tttt -vv -s 160 -c 60 \
  'host 203.0.113.50 and tcp port 443 and (tcp[tcpflags] & tcp-syn != 0)'
```

An MSS advertised in SYN from the **client** states the TCP payload size the client can **receive**; it governs what the **server sends back to the client**. MSS in SYN-ACK from the server states what the server can receive, governing the **client→server upload direction**. These two are very easily inverted during diagnosis.

Actual used MSS also depends on PMTU, TCP options, congestion, routes, and sender implementation. Do not infer final segment sizes from one SYN option alone.

### 12.2. Why test both upload and download after clamping?

Hypothetical example:

```text
Client SYN MSS option observed after clamp:    1360
Server SYN-ACK MSS option observed:             1460
Client->server path usable TCP data MSS:        1340
```

Server→client may be bounded by the client-advertised MSS 1360 so downloads run fine, while client→server is governed by SYN-ACK/server options and path PMTU so large uploads still stall. This is only **a hypothesis to test**, not a conclusion drawn from a SYN table without packets/counters.

### 12.3. Measure with real config, do not force MSS in acceptance tests

If production apps do not force MSS overrides, final PASS criteria must run with the application's **normal transport behavior**. MSS overrides in test tools are valuable for isolation yet can **mask unfixed gateway bugs**. Label clearly which tests are diagnostic overrides vs. acceptance tests.

## 13. Bidirectional packet captures during large transfers

### 13.1. Choosing the right boundaries

For a VPN with tunnel and WAN underlay interfaces:

```text
Client process
   |
   v
Client inner VPN interface (pre-encapsulation IP packets)
   |
   v
Client outer physical interface (post-encapsulation tunnel packets)
   |
   v
VPN gateway outer interface
   |
   v
VPN gateway inner interface (post-decapsulation IP packets)
   |
   v
Server / reverse proxy / application
```

Capturing on the physical interface may show only **outer ESP/UDP tunnel traffic**, hiding inner TCP/443. Capturing on the inner VPN interface shows inner IP packets without directly showing on-wire outer sizes under encapsulation and offload.

**Always document the capture point** instead of saving pcap files without knowing the interface.

### 13.2. Bounded TCP and ICMP capture

```bash
# On appropriate interface; packet count/snaplen illustrative
sudo tcpdump -ni enp1s0 -tttt -vv -s 160 -c 200 \
  'host 203.0.113.50 and (tcp port 443 or icmp or icmp6)'
```

This BPF filters by host and protocol, suitable for watching TCP flags, IP lengths, ICMP PTB/Fragmentation Needed, and partial headers. For IPv6, verify the actual target IPv6 rather than using an IPv4 literal filter. With NAT, pre/post IPs differ; adjust filters per interface.

When analyzing a specific flow, use pre/post-NAT 5-tuples and timestamps; never merge connections arbitrarily by hostname.

### 13.3. Recognizing symptoms in packet captures

| Trace pattern | Suggests | Cannot immediately conclude |
|---|---|---|
| TCP SYN/SYN-ACK succeed, heavy retransmissions after large data | Data path/loss/cwnd/PMTU | PMTU is definitely the sole cause |
| ICMPv4 Type 3 Code 4 with next-hop MTU | Sender was notified of size limit | Sender received/processed the notice properly |
| ICMPv6 Packet Too Big Type 2 | IPv6 path reported oversized packet | Rest of IPv6 path is error-free |
| Large packets disappear at tunnel boundary | Size/ACL/offload/tunnel issue | All large packet sizes will drop |
| Receiver gets all bytes yet proxy returns 502 | Upstream/app/proxy timing | Client data path hit MTU |
| Upload stalls, download still flows | Path asymmetry or body handling | Always tunnel MTU rather than proxy quota |
| Zero window / flow-control stalls | Receiver/app not draining data fast enough | Network packet size |
| RST/FIN/GOAWAY/RST_STREAM | Peer/proxy/app closed/aborted | MTU black hole |
| Large ICMP Echo works, large HTTP fails | Small control-plane good, data-plane/app needs investigation | Ping replaces post-fix verification |

To prove **packets are dropped at a device**, observe packets arriving near the boundary and failing to exit at a trustworthy observation point, backed by matching counters/logs after ruling out capture drops and offload.

### 13.4. Offload makes host packet captures misleading

TSO/GSO/GRO/LRO can produce packet captures exceeding interface MTU on a host because the OS/NIC splits or coalesces data underneath. Bad-checksum warnings in sender-side captures often come from checksum offload. **Do not conclude 64 KiB IP packets went on the wire merely because host `tcpdump` showed a large skb.**

If production offload cannot be disabled (and should not be arbitrarily), capture at an independent/intermediate point or use reliable on-wire counters; note observation limits.

### 13.5. TLS hides payload, not all transport metadata

TLS encrypts HTTP bodies; packet captures normally cannot read app bytes/hashes without key material and authorization. You can still observe:

- TCP sequences/ACKs and retransmissions on sufficiently captured connections.
- Packet sizes/timings, ICMP PTB, IP fragments/flags (per interface).
- SYN MSS options.
- Server/client IP:ports and NAT mappings.
- TCP RST/FIN, flow control, RTT estimates.

To prove data integrity, **prefer app-layer hashes before sending and after receiving**, without needing to decrypt production sessions. Never enable TLS keylogging broadly; secrets expose sensitive data.

## 14. Observing Linux TCP and interface counters

Read-only commands when authorized:

```bash
# Snapshot of TCP socket info (may include RTT, cwnd, retransmits depending on kernel)
ss -ti

# Network stack counters per current kernel
nstat -az

# Interface MTU/bytes/drops/errors
ip -d link show dev enp1s0
ip -s link show dev enp1s0

# Driver/NIC counters, requires privilege and matching interface name
sudo ethtool -S enp1s0
```

Not every system provides all tools or fields; some counters accumulate since boot, so compare **deltas across the test window** rather than quoting totals.

### 14.1. Metrics to understand

| Metric | What it can tell you | Notes |
|---|---|---|
| Rising TCP retransmits | Segments/bytes needed resending | Loss from congestion, receiver, route, PMTU, policer, etc. |
| Rising RTT | Measured delay on flow increased | App queuing and ACK behavior also contribute |
| RTO/PTO timeouts | Retransmissions/probes delayed | Inspect corresponding transport |
| Interface tx/rx drops | Packets dropped at a queue/driver/point | Does not prove same flow or PMTU |
| ICMP PTB/Frag Needed | Path signals size reduction | Check type/code and whether sender processed it |
| IP fragmentation/reassembly failures | Counter-tracked reassembly errors | Not every TCP stall is fragmentation |
| cwnd/ssthresh | Socket congestion control state | Does not directly reflect effective MSS |
| Application read/write errors | Endpoint failed to read/send all bytes | Correlate with packets and proxy logs |

### 14.2. Watching socket state does not measure the full path

`ss -ti` shows TCP sockets **on the host where it runs**. With a forward proxy, the client socket is client→proxy; the origin server has a separate proxy→server socket. Client TCP stats do not describe the upstream leg. To isolate, inspect each session/gateway per authorization.

## 15. Diagnosing proxies and gateways under large transfers

### 15.1. Two separate connections when a proxy exists

```text
Client --(large TLS/HTTP body)--> Reverse proxy/Ingress
                             |
                             | buffering, rate/quota/body-size checks
                             v
                             Backend server
```

A proxy can:

- Terminate TLS and open a separate upstream connection.
- Buffer the entire upload body in RAM/disk before forwarding.
- Buffer download responses and stream to the client under flow control.
- Enforce `max body size`, header/body read timeouts, idle timeouts.
- Reject requests with HTTP 413 or 502/504 depending on condition.
- Limit concurrent HTTP/2 or HTTP/3 streams.
- Compress/decompress content, cache files, and alter `Content-Encoding`.

If a 64 MiB upload fails at the proxy, lowering MTU in the client VPN **cannot solve** a body-size limit. Post-fix verification must inspect proxy and backend logs by request ID.

### 15.2. How HTTP 413/429/502/504 differ from PMTU

| Response | Likely cause | Distinguishing evidence |
|---|---|---|
| `413 Payload Too Large` | Body size limit at proxy/app | Size threshold and policy config/logs |
| `429 Too Many Requests` | Rate/quota | Proxy/app metrics, Retry-After if present |
| `502 Bad Gateway` | Upstream error, TLS/protocol/reset | Proxy upstream reason/request ID |
| `503 Service Unavailable` | No healthy upstream/overload | Pool health, backend logs |
| `504 Gateway Timeout` | Proxy waited too long for upstream | Upstream connect/read timeout stage |
| HTTP 200 yet incomplete body | Truncated transfer, app/proxy bug, or client cut | Expected bytes/hash, errors, logs |
| `curl 28` timeout with no HTTP response | Could be DNS/TCP/TLS/body stall | Trace timeline, capture, app logs |

Do not blame every 5xx status on MTU merely because it occurred after increasing request size.

### 15.3. Curl via forward proxy can measure a different path than direct

If the app must traverse a forward proxy, `curl --noproxy '*'` yielding a different result **is not** a fix. Direct paths may be blocked by policy, and direct tests use different routes/NAT. Record the approved path, proxy CA/origin CA, and exact hostname/SNI.

## 16. Verifying HTTP/2, gRPC, and streaming

### 16.1. HTTP/2 has separate flow control and resets

HTTP/2 multiplexes streams inside one TCP connection with stream/connection-level flow control. Under large transfers:

- One stream can receive `RST_STREAM` while the TCP connection stays alive.
- Proxies can limit header size, stream duration, or buffers.
- Window updates may lag due to the app/receiver, causing stalls **unrelated to MTU**.
- `curl --http2` over TLS may fall back to HTTP/1.1 if ALPN disagrees; check actual HTTP version.

```bash
# Authorized endpoint only; verify real protocol and download body
curl --http2 -v \
  --connect-timeout 5 --max-time 120 \
  -o download-h2.bin \
  -w 'http_version=%{http_version} code=%{http_code} bytes=%{size_download} total=%{time_total}\n' \
  https://download.test.example/diagnostics/blob/16MiB
```

Compare against HTTP/1.1 using the **same hostname, remote IP, CA, body, and route** to isolate HTTP/2.

### 16.2. gRPC streaming must verify `grpc-status`

For gRPC client-streaming or server-streaming, completeness is not just HTTP status. A stream can return HTTP/2 `:status 200` yet `grpc-status: 4` (DEADLINE_EXCEEDED) or `14` (UNAVAILABLE).

A gRPC verification plan needs to:

- Use a gRPC client or `grpcurl` that understands schemas/streaming methods; `curl -H 'Content-Type: application/grpc' -d ...` is usually insufficient.
- Send controlled message/byte volumes client→server.
- Receive message/byte volumes server→client.
- Verify `grpc-status=0`, application checksum or ack, and deadlines.
- Record proxy/mesh HTTP/2 flow control, upstream routes, and mTLS status.
- Preserve exact HTTP/2 `:authority`, SNI, and bearer token/mTLS identity.

If a service sends both ways in a bidirectional stream, verify **request volume and response volume independently**, not just that the stream opened.

### 16.3. Connection reuse makes verification differ

When MTU/MSS/PMTU policies change, new connections and existing open connections can behave differently:

- TCP MSS is exchanged in SYN/SYN-ACK and does not "renegotiate" on an existing connection.
- Proxies/HTTP2 may reuse long-lived connections opened before the change.
- QUIC maintains its own PMTU/congestion/path-validation logic and state.
- An app with connection pooling may keep using stale sessions until restarts expose issues.

Therefore verification should include **fresh connections** and **reused connections** when relevant to real symptoms. Do not restart services to wipe evidence before recording pool/session state.

## 17. QUIC/HTTP3: large datagrams need dedicated tests

### 17.1. QUIC uses UDP so it has no TCP MSS

QUIC runs over UDP and provides its own packetization, ACKs, loss detection, and congestion control. QUIC v1 requires datagrams carrying client Initial to have a UDP payload of **at least 1200 bytes** under standard conditions; that does not mean **every** QUIC datagram must be 1200 bytes.

If an MTU issue was fixed via TCP MSS clamping, HTTP/2/TCP may recover while HTTP/3/QUIC still fails. Test independently:

```bash
# Requires curl with HTTP/3 support and test endpoint supporting h3
curl -V
curl --http3-only -v \
  --connect-timeout 5 --max-time 120 \
  -o download-h3.bin \
  -w 'version=%{http_version} code=%{http_code} bytes=%{size_download} total=%{time_total}\n' \
  https://download.test.example/diagnostics/blob/16MiB
```

To test QUIC uploads, use `--http3-only` against an authorized upload endpoint and compare server checksums like TCP. If the `curl` build lacks HTTP/3 support, option failure **does not prove UDP is blocked**.

### 17.2. Path MTU behaves differently for UDP vs. TCP

Oversized UDP datagrams can be dropped or require app/transport packet-size adjustment. TCP stacks auto-segment using MSS, whereas UDP senders must understand datagram limits or use a transport like QUIC with proper PMTU mechanisms.

Signals to collect from QUIC endpoints/qlogs:

- Packet numbers/sizes, RTT, PTO, loss, ACKs.
- Whether handshake completes.
- Path MTU discovery, ICMP PTB if present, and validation.
- Connection IDs/path migration/NAT rebinding if the path shifts.
- Application-layer stream response status, bytes, and hashes.

Do not assume QUIC "works because TCP works" or "UDP is open because `nc -u` returned success".

## 18. Verifying at both client and server, not just the client

A trustworthy check needs two perspectives:

| Layer | Client records | Server/proxy records |
|---|---|---|
| DNS/route | Hostname, remote IP, local route | IP seen by server, proxy upstream destination |
| TCP/TLS | Connected, TLS verified, ALPN, timeout | Accepted connection, mTLS verification |
| Upload | Bytes sent per client, HTTP status | Actual bytes received, digest, storage receipt |
| Download | Bytes received, digest | Bytes sent, object digest/version |
| Network loss | TCP retransmissions/RTT, ICMP | NIC/firewall counters, receive drops, retransmits |
| HTTP/gRPC | Status, final URL, `grpc-status` | Request ID, backend status, application errors |
| Resource | Client CPU/network utilization | CPU, disk, network, proxy buffering/quota |

### 18.1. "Client sent everything" and "server received everything" are two statements

An application write call can return success once data enters the socket buffer, **without** guaranteeing the remote app processed or durably saved it. Confirming upload completion requires a server-side app receipt/hash or reading back the stored object.

### 18.2. "Server sent everything" does not prove the client received it

A server log may show expected `Content-Length` or queuing the whole response, yet the client can still time out mid-body. Compare actual `bytes_received` and checksum at the client against the expected server object. If failures occur only when the client reads slowly, inspect receive buffers/windows and resources rather than defaulting to PMTU.

### 18.3. Clock synchronization

When comparing client/server/firewall pcaps and logs, align timestamps by timezone and skew. For example, `2026-12-08T10:20:00+07:00` equals `2026-12-08T03:20:00Z`. If NTP drifts, record the offset; a packet missing from a log window may be due to clock skew.

## 19. Acceptance criteria instead of "looks fine"

There is no single universal "PASS" throughput or packet-loss threshold across all infrastructures. Pick thresholds by **SLO, link, load, and incident goal**.

### 19.1. Minimum criteria set

- Both **upload and download** at previously failing sizes finish within reasonable timeouts.
- Zero missing bytes: expected size and actual size match.
- Source/destination SHA-256 match, or equivalent application integrity check.
- HTTP 2xx from exact endpoint or `grpc-status=0` per business contract; not just `CONNECT 200`.
- TLS verification and mTLS identity (if used) remain enabled/valid.
- No abnormal spikes in retransmissions/ICMP errors/drops/CPU or buffer queues during the test window vs. baseline.
- Speed and P95/P99 latency meet **agreed thresholds**, not inferred from one fast run.
- No regressions introduced for previously healthy protocols/paths: download, upload, DNS, IPv6, QUIC, proxy.
- Relevant replicas/paths/VPNs show consistent results.
- Tested on fresh sessions and post-idle/connection reuse when initial symptoms require it.

### 19.2. Example internal rubric (hypothetical)

| Item | Illustrative PASS threshold | FAIL or needs review |
|---|---|---|
| 16 MiB Upload | 10/10 complete, digest matches | Any missing bytes/hash mismatch |
| 16 MiB Download | 10/10 complete, digest matches | Truncated/timeout |
| 64 MiB Upload | 5/5 complete within 90 s | Incomplete runs/timeout |
| 64 MiB Download | 5/5 complete within 90 s | Infinite retries |
| HTTP/TLS | Cert verified, HTTP status exact | Using `-k`/403/502 |
| Bidirectional `iperf3` | Throughput near approved baseline | One direction drops sharply vs. baseline |
| TCP health | Retransmit rate and RTT not meaningfully worse | Repeated spikes matching failures |
| PMTU/control | No black holes left in either direction | PTB dropped and stalls recur |
| Regression | Relevant clients/subnets/VPNs/edges PASS | Tested only one path |

**These are examples**, not rigid 90-second or 10/10 mandates. A product with different SLOs might use 99.9% success over a larger sample and check error budgets; document the calculation method and actual sample size.

### 19.3. Why include both functional and quality criteria?

A 64 MiB download that eventually finishes after 20 retransmissions yet takes 8 minutes against a 30-second SLO still **FAILs** user experience. Conversely, high throughput with a digest mismatch also FAILs. Hence:

```text
ACCEPTANCE = functional completion
           + data integrity
           + performance/SLO
           + security context
           + absence of regression
```

## 20. Post-fix test matrix: from minimal to realistic

A test table for a VPN path and test endpoint:

| ID | Source | Dest | Bulk data direction | Size | Protocol | What to prove |
|---|---|---|---|---:|---|---|
| T01 | VPN client | Test server | C→S upload | 64 KiB | HTTPS/TCP | Baseline, no MTU stall |
| T02 | VPN client | Test server | S→C download | 64 KiB | HTTPS/TCP | Return baseline |
| T03 | VPN client | Test server | C→S upload | 16 MiB | HTTPS/TCP | Bytes/hash/server receipt |
| T04 | VPN client | Test server | S→C download | 16 MiB | HTTPS/TCP | Bytes/hash/client receipt |
| T05 | VPN client | Test server | C→S upload | 64 MiB | HTTP/2/TLS | Regression on prior failing size |
| T06 | VPN client | Test server | S→C download | 64 MiB | HTTP/2/TLS | Download regression |
| T07 | VPN client | `iperf3` server | C→S | 20 s | TCP test port | Sending throughput/loss |
| T08 | VPN client | `iperf3` server | S→C | 20 s | TCP `-R` | Return throughput/loss |
| T09 | VPN client | Test server | C→S upload | 16 MiB | HTTP/3/QUIC | If production uses h3 |
| T10 | VPN client | Test server | S→C download | 16 MiB | HTTP/3/QUIC | If production uses h3 |
| T11 | Other-subnet client | Test server | Bidirectional | Per SLO | Exact app protocol | Blast radius check |
| T12 | VPN client post-idle | Test server | Bidirectional | Per SLO | Exact app protocol | State/session regression |

You do not need to run all 12 cases if infrastructure lacks support or lies outside incident scope; yet **both directions**, symptom-relevant sizes, and the real path **must** be covered. Record reasons and unverified scope for skipped cases.

### 20.1. Per-run result format

```text
test_id=T05
timestamp=2026-12-08T10:22:00+07:00
source=client-vpn-17
source_ip=10.20.4.18
vpn_tunnel=on
target_ip=203.0.113.50
hostname=upload.test.example
protocol=HTTP/2 over TLS
direction=C_to_S
payload_bytes_expected=67108864
client_bytes_uploaded=67108864
server_bytes_received=67108864
sha256_match=true
http_code=201
curl_exit=0
duration_s=9.7
retry_count=0
notes=none
```

Without a server receipt or independent hash, set that field to `unknown` rather than guessing `true`.

## 21. 10-step post-fix verification workflow

### Step 1 — Record initial evidence and changes

Record incident ID, pre-fix symptoms, identified boundaries, changed configs (MTU/MSS/ICMP policy/tunnel/gateway), owner, rollout time, and rollback conditions. Avoid changing additional settings during measurement unless necessary.

### Step 2 — Lock source, destination, and security context

Use exact client/namespace/VPN/proxy, URL/hostname/SNI, CA, test token, HTTP version, path, and DNS endpoint. If pinning IPs with `curl --resolve`, do so only on permitted direct paths; never use `-k`.

### Step 3 — Measure basic network control-plane

Check interface MTU, routes, DNS, TCP connect, TLS certificate verification, and bounded ICMP probes. Note that this step is **only a precheck**, not large-transfer verification.

### Step 4 — Run small upload and small download

Verify both directions work under minimal conditions; avoid jumping to large tests if auth/body limits fail first.

### Step 5 — Run large upload matching prior symptom

Send a test file with a known digest; record client-sent bytes, server-received bytes, SHA-256, and HTTP/gRPC result. If it fails, pinpoint whether client, proxy, or backend stopped.

### Step 6 — Run equivalent large download

Use a fixed object with a known digest; verify bytes/hash, response completeness, throughput, and server logs. Never substitute HEAD for GET.

### Step 7 — Observe transport in both directions

Check TCP SYN MSS if clamping changed, packet/ICMP PTB, retransmissions, RTT/cwnd, interface drops, and NAT/conntrack along a timeline; correlate where packets are lost. Do not conclude root cause from a single cumulative counter.

### Step 8 — Test relevant protocols and path variants

HTTP/2, HTTP/3/QUIC, gRPC streaming, IPv4/IPv6, VPN/edge/proxy, and connection reuse per incident scope. Never run policy-prohibited bypass paths.

### Step 9 — Evaluate SLO, quality, and regressions

Compute success rate across N runs, p50/p95/p99 latency when sample sizes suffice, throughput, bytes/hashes, retransmission deltas, timeouts, and CPU/queues. Compare against baseline and peer groups. If failures or evidence gaps remain, mark `PARTIAL/FAIL` instead of forcing PASS.

### Step 10 — Conclude, hand off, and monitor

Record test cases, outcomes, evidence, anomalies, untested scope, and owner/rollback. Once the owner confirms criteria are met, monitor production metrics for an agreed window. Never promise "permanently fixed" from a single test batch.

## 22. Practical case A — Download healthy yet large upload still stalls

### 22.1. Context

A VPN path just had its inner MTU lowered. Post-fix test:

```text
GET 64 MiB (server -> client): PASS, 64 MiB, SHA256 OK, 12 s
POST 64 MiB (client -> server): FAIL at ~31 MiB, curl 28 timeout
Client TCP: repeated retransmissions after application data
Server TCP: no new bytes after offset ~31 MiB
```

### 22.2. Hypotheses

- Client→server PMTU or server-advertised MSS is still mismatched.
- Tunnel handles client→server differently from the return path.
- ICMP PTB back to the client is blocked.
- Proxy upload buffering or backend body-read timeout.
- NIC offload/capture point misleads if only inspecting host packet sizes.

### 22.3. Decisive tests

1. Keep same source/edge/proxy, inspect SYN and SYN-ACK MSS, tunnel routes.
2. Capture before and after VPN in the client→server direction.
3. Inspect ICMP PTB/Frag Needed sent to **client**, firewall counters, and packet loss.
4. Compare bytes received by proxy vs. bytes received by backend.
5. Run C→S `iperf3` on an authorized test port for supplemental transport evidence.
6. Verify the app receives the full hash once the exact boundary is fixed.

**Do not conclude** a passing download means two-way MTU is fixed. This is a **post-fix FAIL** for the large-upload objective.

## 23. Practical case B — Upload healthy, download breaks at a size threshold

### 23.1. Data

```text
POST 32 MiB: client sent 32 MiB, server receipt SHA256 OK
GET 32 MiB: client received 4,718,592 bytes then curl 28 timeout
Server log: response streaming started, no HTTP app exception
WAN gateway: many retransmissions server -> client
```

### 23.2. Interpretation

The fault sits in the **server→client** path or response delivery mechanics (proxy buffering/receiver flow control); it cannot be called an upload failure. Measure MSS advertised in the **client SYN** (governing server→client segments), return PMTU, WAN/inner VPN captures, and receiver window.

If the server receives ICMP PTB in that direction yet keeps emitting oversized segments, check server/tunnel routing and PMTU cache. If the client receives all TCP data yet the app fails to write the full file, prioritize application/disk errors.

## 24. Practical case C — Small ping PASS, large DF probe FAIL

### 24.1. Context

Tunnel underlay L3 MTU 1500, encapsulation lowers inner PMTU. After firewall fixes, small ping PASSes; IPv4 payload 1472 with DF fails over VPN; payload 1300 PASSes. 16 MiB upload/download from the same client PASSes after TCP MSS clamping.

### 24.2. Accurate conclusion

- The 1472 probe requires an ~1500-byte IPv4 packet pre-tunnel, which can **exceed inner PMTU**. That probe FAILing **does not prove the fix failed**, if inner PMTU is intentionally lower by design and TCP packetizes properly.
- Conversely, passing 16 MiB TCP upload/download does not guarantee all large UDP datagrams are fine.
- TCP application criteria can PASS if both data directions match hashes/SLOs and PMTU behavior matches design.
- Document expected inner PMTU confirmed by the system owner rather than trying to "push 1472 through" by enabling unrestricted fragmentation.

## 25. Practical case D — Bidirectional iperf3 PASS, large HTTP POST returns 413

### 25.1. Observation

```text
iperf3 TCP C->S: 800 Mbit/s, no significant loss
iperf3 TCP S->C (-R): 780 Mbit/s, no significant loss
HTTP POST 64 MiB: 413 Payload Too Large
Proxy configured max request body: 32 MiB
HTTP GET 64 MiB: 200, SHA256 OK
```

### 25.2. Conclusion

Transport tests on the `iperf3` path/port look great, yet the POST fails due to the proxy's **body-size policy**, not a PMTU black hole. If the incident goal is uploading 64 MiB through the proxy, verification **still FAILs** despite `iperf3` PASSing. Ownership sits with proxy/app owners with risk review to adjust body limits; do not lower MTU or tune MSS to fix 413.

## 26. Practical case E — Fails only on HTTP/3, TCP recovered

### 26.1. Symptoms

After enabling MSS clamping:

```text
HTTP/2 over TCP upload 16 MiB: PASS
HTTP/2 over TCP download 16 MiB: PASS
HTTP/3-only upload 16 MiB: FAIL timeout
HTTP/3-only download 16 MiB: FAIL initial/handshake timeout
```

### 26.2. Analysis

MSS clamping only governs TCP behavior. QUIC runs over UDP, has its own packetization/PMTU discovery, and can be blocked on UDP/443 or ICMP PTB. Inspect QUIC Initial/Handshake, 1200-byte Initial datagrams, UDP NAT/firewall policy, tunnel outer MTU, and qlogs.

**Do not mark complete** if production apps/browsers expect HTTP/3 and failures cause fallback delays breaching SLOs. However, if the org **intentionally** does not support HTTP/3 on that path, document the design and verify approved fallback instead of opening UDP yourself.

## 27. Practical case F — Large IPv4 transfers stable, IPv6 still has black hole

### 27.1. Data

Hostname has both A and AAAA. From the same client:

```text
curl -4 GET 32 MiB: PASS
curl -4 POST 32 MiB: PASS
curl -6 GET 32 MiB: timeout after partial body
curl -6 POST 32 MiB: intermittent failure
Firewall: ICMPv6 Packet Too Big filtered on return path (observed)
```

### 27.2. Evidence-based handling

Verify rules/counters for exact flow-matched **ICMPv6 Type 2**, IPv6 routes, source/dest, PMTU/tunnel, and boundary captures. IPv6 routers do not fragment, so blocking PTB creates black holes when senders emit large packets.

Do not disable IPv6 network-wide or open all ICMPv6 without controls. Network/security owners approve the required policy, then retest **IPv6 upload/download** with bytes/hashes/SLOs.

## 28. Practical case G — VPN healthy one way because two egress branches differ

### 28.1. Context

Test downloads route through gateway A, while uploads to the backend take gateway B due to policy routing/ECMP. Gateway A received the MTU fix; gateway B did not.

```text
Client -> test host upload: route via gateway B (old inner MTU)
Test host -> client download: route via gateway A (new inner MTU)
```

This is a conceptual case: in practice forward and return paths can be asymmetric depending on BGP/routing.

### 28.2. Tests

- Collect traceroute/route/policy logs strictly as supplemental info.
- Observe packets at the exact gateways rather than only the client interface.
- Compare tunnel/MTU/ICMP config across every replica.
- Run tests across representative flows/paths within authorized scope.
- After approved rollout, verify both directions and every involved gateway.

Do not conclude one gateway being "fixed" means the whole system is consistent.

## 29. Practical case H — Compression makes a 100 MiB test not truly large on the wire

### 29.1. Phenomenon

An API returns repetitive JSON that compresses heavily. The app reports "100 MiB file downloaded in 0.5 seconds," yet WAN counters rise by only 1 MiB. Operations declares large transfers perfected.

### 29.2. Explanation

**100 MiB post-decompression** does not mean 100 MiB of bytes on the wire. If the goal is checking PMTU/loss effects under heavy load, highly compressible files may **not generate enough traffic**.

Record `Content-Encoding`, `size_download` per client definition, wire bytes, and payload hash. Use test blobs with known entropy and real transfer size; never disable production compression outside approved scope.

## 30. Practical case I — Data complete yet throughput misses SLO

### 30.1. Data

After fixing MTU, 64 MiB upload/download both match SHA256, yet:

```text
Baseline before incident (healthy):
  download 64 MiB p95 = 4 s
After fix:
  download 64 MiB p95 = 38 s
  repeated TCP retransmits, RTT spikes
  interface queue drops increased during tests
```

### 30.2. Conclusion

Function and integrity may PASS, yet performance **FAILs** if the p95 SLO is 5 seconds. Investigate congestion, queuing, QoS, policing, receiver flow control, or lingering MTU issues; do not close the incident simply because requests stopped timing out.

**State explicitly:** "Full bytes delivered, performance/SLO not yet recovered."

## 31. Practical case J — Fresh path PASS, old connections still fail

### 31.1. Context

NAT gateway/MSS rules were updated per change plan. `curl` opening fresh connections PASSes upload/download, yet an application holding a long-lived HTTP/2 connection pool still hits stalls.

### 31.2. Analysis

MSS was exchanged during the old connection's TCP handshake; some proxies/connection pools retain old state. Compare **fresh connections** vs. **reused pooled connections**, app/sidecar logs, and incident sequence. If the fix only affects new connections, production regression verification is incomplete while old sessions persist during transition.

Do not restart all services before preserving evidence; any connection pool changes/restarts need owner coordination and disruption assessment.

## 32. Practical case K — Upload hash differs despite HTTP 200

### 32.1. Observation

```text
Client file:
  bytes=16777216
  SHA256=A

curl upload:
  sent=16777216
  HTTP status=200

Server receipt:
  bytes_received=16777216
  SHA256=B (B != A)
```

### 32.2. Conclusion

**Integrity FAIL** despite matching byte count and HTTP 200. Yet a hash mismatch **does not automatically prove the network misconfigured MTU**: TCP/TLS normally catch transit corruption, so check proxy/body transformations, content encoding, server parsing/storage, source files changing mid-read, and test protocols.

Preserve request IDs, payload versions/digests, server raw-byte hashes at the exact processing point, and response semantics. Never ignore mismatches due to high throughput.

## 33. Practical case L — Only one CDN edge fails on large downloads

### 33.1. Data

```text
api.test.example -> edge A 203.0.113.50: 10/10 64 MiB downloads PASS
api.test.example -> edge B 198.51.100.20: 4/10 downloads stall
Both edges: small GET 1 KiB 10/10 PASS
Edge B VPN path: ICMP PMTU related drops seen in matching window
```

### 33.2. Test

Preserve hostname/SNI/certificate verification; if direct paths are authorized, `curl --resolve api.test.example:443:IP` pins the edge for testing, though backends behind the LB can still vary. Record cache status, object version, `Content-Length`/Encoding, egress path, packets/ICMP, and edge logs. If going through a forward proxy, client-side `--resolve` does not ensure the proxy picks that edge.

One edge PASSing **is not enough to close the incident** while users hit edge B. After remediation, test edge B under identical conditions and check routing/traffic distribution.

## 34. Evaluation checklist before closing the incident

When reviewing the report, reviewers should be able to answer:

1. Was the initial symptom large transfers, and which size threshold previously failed?
2. Where was the change applied, at what time, and what data confirms it took effect?
3. Were **both upload and download** tested from the exact source/destination/proxy/VPN?
4. Are sent/received volumes **actual application bytes** or merely headers/post-decompression sizes?
5. Are there two-sided checksums/receipts confirming complete, accurate content?
6. Which HTTP/1.1, HTTP/2, HTTP/3, gRPC, or `iperf3` test ran? Does it match the production protocol?
7. Were both **fresh and reused** connections tested if the app uses pooling?
8. Were TCP MSS in SYN and SYN-ACK observed if the fix involved MSS clamping?
9. Were PMTU/ICMP PTB/Frag Needed checked on the exact sending side per direction?
10. Are there asymmetric devices/tunnels/NAT/routes?
11. Were proxy/body limits/quotas properly ruled out?
12. Were IPv4/IPv6, affected edges, and affected user networks represented?
13. Were throughput, p95/p99 latency, retransmits, drops, and error rates measured with adequate sample size?
14. Did testing or fixing impact security/allowlists/TLS?
15. If any case still FAILs, does the report clearly classify it and assign the next owner?

If multiple items lack data, mark **incomplete validation**. "Ping is fine and curl 200" is never a bidirectional large-transfer verification result.

## 35. MTU/PMTU post-fix verification report template

```text
Incident: Large payload stalls over site-to-site VPN
Window: 2026-12-08T10:00:00+07:00 -> 10:45:00+07:00
Owner: network/VPN + app team
Source: client-vpn-17, 10.20.4.18, tunnel vpn0
Target: test-server.internal.example -> 203.0.113.50:443
Protocol: HTTPS over HTTP/2/TCP (ALPN h2 checked)
TLS: verified, no insecure flags
Change applied:
  VPN tunnel inner MTU updated per approved design;
  PMTU-related ICMP policy adjusted through change control
Change window:
  2026-12-08T10:10:00+07:00
Baseline before:
  upload 64 MiB repeatedly timed out; download 64 MiB succeeded
Expected:
  upload + download 64 MiB each complete, SHA-256 exact, within SLO
Inputs:
  payload=64 MiB synthetic, expected SHA256 from manifest
  source and destination verified, proxy route unchanged
After test matrix:
  T01 small upload: PASS
  T02 small download: PASS
  T03 16 MiB upload: PASS, server receipt bytes+digest match
  T04 16 MiB download: PASS, client bytes+digest match
  T05 64 MiB upload: PASS 5/5, p95 under approved SLO
  T06 64 MiB download: PASS 5/5, p95 under approved SLO
  T07 iperf3 C->S: PASS versus baseline, 20 s
  T08 iperf3 S->C (-R): PASS versus baseline, 20 s
  T09 HTTP/3: NOT IN SCOPE; h3 not used by production
  T10 IPv6: NOT IN SCOPE; endpoint has no IPv6 route
Evidence:
  gateway tunnel interface, route, counters, 2-sided pcap snapshot
  SYN/SYN-ACK MSS and ICMP PMTU evidence from approved test window
  curl HTTP status, sizes, digests and request IDs
  retransmissions, RTT and NIC drops delta monitored
Result:
  PASS for documented IPv4/HTTP2 client <-> server production path
Remaining risk:
  Other regions/edge paths untested; separate rollout owned by network
Security:
  TLS verify enabled, no keys or real customer data in test
Next:
  Monitor error rate and throughput under agreed operations window
```

Numbers in the template are illustrative only. Real reports require actual measured data; if 5/5 uploads succeed without an independent server receipt, never fabricate "digest match". If an important protocol/path was not measured, explicitly state the unverified scope.

## 36. Practice exercises with answers

### Exercise 1 — Small ping succeeds; is MTU fixed?

**Prompt:** After changing tunnel MTU, `ping -c 3` to the server replies and a 1 KiB GET gets 200.

**Answer:** Insufficient. That is only a small DNS/IP/ICMP/HTTP precheck. You need large uploads and downloads matching the original failure, verified bytes/hashes and SLOs, plus TCP/ICMP observation as needed.

### Exercise 2 — 64 MiB POST fails, 64 MiB GET works

**Answer:** Bidirectional PASS not achieved. Client→server is still broken or proxy/backend upload path differs. Check server-advertised MSS, client PMTU, gateway/proxy upload buffering, receiver bytes, and packets.

### Exercise 3 — Which MSS governs server-to-client sending?

**Answer:** The MSS **advertised by the client in SYN** governs the TCP payload the server peer can send to the client. MSS advertised by the server in SYN-ACK governs client→server uploads. Sender PMTU and TCP options also apply.

### Exercise 4 — 1472 IPv4 DF probe FAILs over VPN while large HTTP/TCP PASSes

**Answer:** The 1472 probe requires an ~1500-byte IP packet in a no-options model; inner PMTU over the tunnel can be lower. If TCP segments properly and upload/download meet hashes/SLOs, failing a probe above design size is not automatically an unfixed bug. Record expected PMTU and the TCP/UDP distinction.

### Exercise 5 — Receiver checksum exists; is that enough?

**Answer:** No. Every file including truncated ones has a SHA-256. Compare the digest against an independently known expected value from the source or manifest, along with byte count.

### Exercise 6 — Does HTTP 200 on upload prove the server stored everything?

**Answer:** Not by default. The endpoint might simply acknowledge receiving/queuing the request. You need server receipt bytes/hash and durable object verification if SLO requires it.

### Exercise 7 — Which direction does `iperf3 -R` test?

**Answer:** In normal `iperf3` tests, `-R` makes the server send payload back to the client. It measures server→client yet still uses the `iperf3` test port/path, without replacing HTTP GET.

### Exercise 8 — `iperf3` succeeds yet HTTP upload returns 413

**Answer:** Likely a proxy/app body-size limit, not PMTU. Check rules and logs, and raise limits only via approved change control if business requires it.

### Exercise 9 — TCP upload/download healthy, HTTP/3-only times out

**Answer:** TCP MSS clamping does not test QUIC/UDP PMTU. Check with an actual HTTP/3 client, QUIC logs, UDP captures/policies, ICMP PTB, and server support. If h3 is unsupported by policy, record the exception/fallback instead of opening UDP yourself.

### Exercise 10 — IPv4 healthy, IPv6 large data fails

**Answer:** Test IPv6 in both directions, check ICMPv6 Packet Too Big/routes/MTU/ACLs, rather than declaring the whole network broken or disabling IPv6 arbitrarily.

### Exercise 11 — Do rising TCP retransmissions definitely mean wrong PMTU?

**Answer:** No. Retransmissions can come from congestion, queues, policing, loss, asymmetric routes, or slow receivers. Correlate packet sizes, PTB, drop boundaries, and baselines.

### Exercise 12 — `tcpdump` shows 64 KiB packets on a 1500-MTU NIC

**Answer:** Likely TSO/GSO/GRO or host offload; does not prove 64 KiB IP-length packets went on the wire. Check an independent capture point/driver metrics and encapsulation.

### Exercise 13 — 100 MiB transfer compressed down to 1 MiB

**Answer:** Not equivalent to testing 100 MiB of bytes on the wire. Record `Content-Encoding` and wire bytes; use low-compressibility test data when measuring path behavior under bulk load.

### Exercise 14 — HTTP/2 GET returns 200 yet file is missing 1 MiB

**Answer:** Completeness FAIL. Check `curl` exit code, actual bytes, response length/chunking, server/object digest, and proxy logs; a 200 alone never proves proper transfer.

### Exercise 15 — Using `--resolve` to pin a CDN edge through a forward proxy

**Answer:** Local `--resolve` does not ensure the proxy uses that specified IP, since the proxy may resolve origin DNS itself. Check proxy upstream logs or an authorized direct path while preserving hostname/SNI/TLS verification.

### Exercise 16 — Speed SLO still poor despite matching hashes

**Answer:** Function/integrity PASS yet performance may FAIL. Compare p95/p99/throughput and retransmits/loss/queues against SLO before closing the incident.

### Exercise 17 — Client uploaded bytes match, server has no receipt

**Answer:** Proves only what the client reports sending, **not that the server received and verified everything**. Use endpoint receipts/object read-backs or server logs; record missing evidence if unavailable.

### Exercise 18 — HTTP/2 gRPC status 14 despite HTTP status 200

**Answer:** The RPC failed; read `grpc-status` and transport/stream logs. Never call PASS solely because HTTP status is 200.

### Exercise 19 — Fresh connections PASS, old connection pools fail

**Answer:** Verification is incomplete. MSS is exchanged at TCP handshake; old pools may retain stale state, requiring checks on both fresh and reused sessions plus owner-approved draining/restarts.

### Exercise 20 — Is enabling full-payload packet capture in production necessary?

**Answer:** Usually no. Metadata/headers and app-side digests suffice for integrity proof; TLS keylogs/full payloads pose security risks and require approved permissions, scope, and retention/deletion.

## 37. End-of-lesson checklist

- [ ] Recorded symptoms, timestamps, **remediated** config/boundary, and change owner.
- [ ] Defined PASS/FAIL targets by SLO, not just "ping works".
- [ ] Used exact client, host/namespace, VPN, proxy, DNS, IP, TLS/SNI, and HTTP version.
- [ ] Tested **large client→server upload** with server-confirmed size and hash.
- [ ] Tested **large server→client download** with client-confirmed size and hash.
- [ ] Tested both directions on representative paths without comparing mismatched edges/backends unnoted.
- [ ] Checked whether payload size truly crossed the wire or was compressed/cached/Ranged.
- [ ] Recorded HTTP or gRPC status, `curl` exit code, bytes, timings, and request IDs.
- [ ] Checked SYN and SYN-ACK MSS when fixes involved MSS clamping, understanding directional impact.
- [ ] Checked PMTU/ICMPv4 Fragmentation Needed and ICMPv6 Packet Too Big on the exact sending side when needed.
- [ ] Collected bidirectional packet captures/metrics, accounting for tunnels, NAT, proxies, and offload.
- [ ] Avoided blaming every retransmission, timeout, or 5xx on MTU without ruling out congestion, quotas, TLS, proxies, and app bugs.
- [ ] If production uses UDP/QUIC, did not verify TCP alone.
- [ ] If production uses IPv6, did not verify IPv4 alone.
- [ ] If production uses connection pooling, tested both fresh and reused connections.
- [ ] If multiple sites/edges/replicas exist, covered affected paths in verification.
- [ ] Ran enough iterations to assess stability, throughput, p95/p99 per SLO, and non-regression.
- [ ] Avoided traffic floods, disabling TLS verify, bypassing proxies, flushing conntrack, or arbitrary MTU edits to pass tests.
- [ ] Conclusions explicitly state PASS items, FAIL/PARTIAL items, evidence, untested risks, and next owner.

**Conclusion:** MTU/fragmentation remediation is only truly proven when **large data flows over the exact application path work in both directions**, confirmed by byte counts, integrity, timing, and post-change transport metrics. Small pings or a single HTTP 200 are insufficient. Test uploads and downloads independently, measure directional MSS/PMTU/ICMP and packet loss, separate proxy/application faults from network issues, and run regression checks across IPv4/IPv6, TCP/QUIC, edges, and fresh/reused sessions when relevant. Closing incidents on this evidence reflects the core `NETWORK_TROUBLESHOOTING` method: measure, isolate, and verify instead of changing configuration by guesswork.
