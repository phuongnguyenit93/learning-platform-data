# Limiting Sensitive Data and Controlling Packet Capture File Sharing

## Lesson Objectives

This lesson belongs to the **Packet Capture** chapter of the **NETWORK_TROUBLESHOOTING** module. When troubleshooting a DNS, TCP, TLS, HTTP, or gRPC incident, a packet capture file (`PCAP`/`PCAPNG`) offers stronger evidence than guesswork. Yet that same file can hold **identifying data, internal topology, authentication tokens, business payloads, unencrypted content, and metadata exposing user behavior**. A capture taken to answer "did SYN reach the server?" should never by default record entire request bodies or be posted to arbitrary sharing channels.

This lesson teaches how to **collect the minimum sufficient evidence**, recognize sensitive data, control file transfers and lifecycles, audit sanitized derivatives before sharing, and preserve diagnostic utility. The focus is on **responsible engineering practice during troubleshooting**, never on bypassing security controls or unauthorized decryption.

By the end of this lesson, you will be able to:

- Explain why **IPs, MACs, DNS QNAMEs, TLS SNI, HTTP headers, gRPC metadata, timing, and flow correlation** can remain sensitive even when payloads are encrypted.
- Choose the **least intrusive evidence**: filtered counters/logs, flow statistics, header-only captures, bounded captures, or formally approved full-payload captures.
- Configure **duration, interface, host/port, direction, snaplen, file size, and volume caps** with `tcpdump` or equivalent tools.
- Distinguish **capture filter**, **display filter**, **truncate**, **remove packets**, **anonymize**, and **redact**; never mistake UI hiding for removing data from a file.
- Design a lifecycle pipeline: **approval → collection → classification → analysis → derivative creation → verification → handoff → timely deletion**.
- Use checksums/hashes, manifests, access controls, protected transfer channels, and handoff logs to preserve evidence integrity and traceability.
- Identify when **raw PCAPs must not be sent** to vendors, AI/chat tools, public tickets, external emails, or personal laptops.
- Handle accidental exposure incidents and articulate residual risk after partial anonymization.

> **Core rule:** Collect enough to answer the **stated technical question**, not as much as possible. A PCAP is controlled data, not a harmless screenshot.

## 1. Why Are PCAPs Protected Data?

A PCAP file records actual packets observed at the capture point. Depending on location and snaplen, it may contain:

- MAC addresses, internal/public IPs, VLANs, ports, network layouts, management endpoints.
- DNS questions/answers, internal service hostnames, tenant names, or subdomains/identifiers embedded in QNAMEs.
- TCP sequence/ACK numbers, access timestamps, exchange lengths, retry patterns, and activity cadence.
- TLS ClientHello, SNI (when not hidden by ECH), ALPN, versions, partial certificates; note TLS 1.3 encrypts most handshake messages after ServerHello.
- Plaintext HTTP/1.1: URL paths, query strings, `Host`, `Authorization`, `Cookie`, headers, and unencrypted bodies.
- Cleartext HTTP/2/gRPC (`h2c`): headers, metadata, message bytes per framing and dissector support.
- Emails, credentials, API tokens, session identifiers, account numbers, order data, or personal records over unencrypted protocols.
- Encrypted payloads that still reveal **who talks to whom, when, for how long, byte volumes, and traffic patterns**.
- Highly sensitive bundles when paired with **TLS key logs/session secrets**, enabling decryption of matching streams.

**Never conclude "the file is safe because all HTTP uses HTTPS."** TLS protects data in transit yet does not hide all metadata across all versions/configs, does not scrub endpoint details, and never replaces capture access controls.

### 1.1. Sensitivity Depends on Context

A single internal IP means little outside a private network, yet a full PCAP linking **IP → hostname → service → access time → byte volume** reveals architecture and usage habits. A DNS QNAME can embed emails, device IDs, usernames, or tenant IDs in domain labels if an app constructs names that way.

Classify captures by **actual content and inference potential**, not just the `.pcap` extension, "encrypted," or "metadata-only."

### 1.2. Who Can Be Affected?

- **End users:** identities, login sessions, transaction content, and behavior.
- **Staff / operators:** admin IPs, workstation hostnames, service accounts, login traces.
- **Customers / partners:** service addresses, tenant IDs, API keys, business payloads.
- **Organization:** topology, inferable firewall policies, product/version inventories, TLS configs, and traffic patterns.

Incident-response PCAPs are simultaneously **operational evidence** and **sensitive data**. Collection and sharing workflows must satisfy both.

## 2. Classifying Information Potentially Present in Captures

| Layer | Common Examples | Sharing Risk | Initial Mitigation |
|---|---|---|---|
| L2 | MAC, VLAN, ARP/NDP, LLDP | Network topology and device identity | Capture only required interface; minimize out-of-scope L2 |
| L3 | Source/dest IP, TTL/Hop Limit, ICMP | Topology, NAT/source identity, logical placement | Scope to relevant hosts/pairs; alias when raw IPs unneeded |
| L4 | Source/dest port, TCP flags, seq/ack, timings | Flow linkage, service activity | Header-limited captures and brief windows |
| DNS | QNAME, A/AAAA, CNAME, TXT | Internal hostnames, tenant IDs, misused secret labels | Scope exact QNAME or use filtered DNS logs |
| TLS | SNI (if visible), ALPN, certificate details | Service hostnames, internal CAs, versions/routing | Capture approved handshake only; omit key logs |
| Unencrypted HTTP | URL, query, Cookie, Authorization, body | Tokens, PII, transaction payloads | Prefer redacted logs; tight snaplen and filters |
| Unencrypted HTTP/2 / gRPC | Metadata, methods, request/response messages | Tokens and business payloads | Isolate single flow; avoid full messages unless needed |
| QUIC / HTTP/3 | UDP endpoints, QUIC metadata, sizes/timing | Traffic analysis, endpoint correlation | Filter UDP/443 to exact endpoint; do not claim "no data" |
| Capture + key log | TLS secrets, key material | Enables content decryption | Never collect/attach key logs without separate approval |

**Example:** Distinguishing **TCP SYN missing SYN-ACK** from **TLS handshake timeout** usually requires only headers, TCP flags, timestamps, sizes, and selected TLS messages. There is no default reason to store **full HTTP request bodies** or key logs.

### 2.1. Encryption Does Not Hide All Metadata

```text
Client ---- TLS-over-TCP ----> Service
         |                  |
         |  IPs/ports, TCP flags, timing, packet sizes
         |  usually visible at intermediate routers/hops
         |
         +-- HTTP body and most headers encrypted by TLS
```

TLS 1.3 protects most handshake fields after ServerHello; ECH can conceal **inner ClientHello/SNI** when supported and negotiated. Even ECH never makes a PCAP anonymous: addresses, timestamps, sizes, outer names, and network relationships remain observable.

### 2.2. Tokens and Credentials Appear in Unexpected Places

- `Basic` Authentication / `Authorization` in plaintext HTTP.
- API tokens inside query parameters or custom headers.
- Session cookies, CSRF tokens, bearer tokens, signed URLs.
- Credentials in SMTP/FTP/Telnet/HTTP or legacy cleartext protocols.
- DNS TXT records or subdomains used by apps to pass metadata.
- gRPC metadata fields in non-TLS environments or post-termination endpoint captures.
- Packet dumps exported by a reverse proxy downstream of TLS termination.

Never rely on simplistic rules like "strip the word `Password`" or "filter only `Authorization`"; tokens come in endless formats and payloads can be compressed, split across TCP segments, encoded, or embedded inside other protocols.

## 3. Data-Minimization Principle Guided by Diagnostic Question

Before capturing, write **one testable question**. Example:

> "On the client side, did the SYN sent to `203.0.113.80:443` at 09:10 receive a SYN-ACK?"

From that question, derive the **minimum required packets and fields**: timestamps, IPs/ports, TCP flags, seq/ack, and retransmissions. If you only need SYN/SYN-ACK, you do not need full TLS payloads.

### 3.1. Ladder from Least to Most Intrusive Evidence

| Level | Option | Best Questions Answered | Cost / Risk |
|---|---|---|---|
| **0** | Counters and socket state: `ss`, interface errors, TCP metrics | Socket state, packet loss, routing? | Usually less sensitive than raw traffic |
| **1** | Filtered/redacted logs: DNS answers, proxy status, flow logs | HTTP status, upstream IP, rule ID, latency? | Requires log governance; lighter than PCAP |
| **2** | Header-limited packet capture | SYN, ACK, FIN, RST, routing, NAT tuple, RTT | Still exposes sensitive metadata |
| **3** | Selected handshakes / slightly wider capture | TLS negotiation, DNS questions, protocol framing | Increases hostname, options, payload exposure |
| **4** | Full packet capture of target flow | Response framing, specific byte-stream bugs | Can capture secrets/PII/transactions |
| **5** | Capture with TLS decryption / key log | Investigating encrypted payloads on authorized endpoint | High risk; requires separate approval and strict scope |

**Pick the lowest level yielding sufficient proof.** If firewall logs plus dual header-only captures already prove a firewall dropped SYN, TLS decryption is completely unnecessary.

### 3.2. Pre-Collection Decision Flow

```text
Is there a specific troubleshooting question?
     |
    No --> Gather context first; do not start full capture
     |
    Yes
     v
Can redacted logs/counters answer it?
     |
    Yes --> Use that evidence and note its limits
     |
    No
     v
Can header-only + exact 5-tuple + 20s suffice?
     |
    Yes --> Run tightly scoped capture, skip bodies
     |
    No
     v
Justify why snaplen/time/protocol must expand
     |
     v
Proper approval + storage/ACL/TTL + owner
     |
     v
Capture exact window, verify, analyze, build shareable derivative
```

### 3.3. Capture in the Right Place, Not Everywhere

A node-wide capture accidentally collects traffic from unrelated Pods or customers. Narrow down to:

- Exact interface, network namespace, and ingress/egress direction.
- Exact flow IP/port after verifying proxy/NAT and IPv4/IPv6.
- Exact time window covering the test/failing attempt.
- Client side vs. server side, or flanking the suspected firewall/LB boundary.
- Only the protocols relevant to the diagnosis.

If an app uses a proxy, a client→proxy capture cannot replace an upstream capture—yet neither must you capture all traffic on the proxy. Capture only the **upstream flow identified by request ID / connection ID**.

## 4. Five Dimensions of Capture Minimization

Reducing risk takes more than `host X`. Control **all five dimensions simultaneously**.

### 4.1. Network Scope

- **Source:** specific client/Pod/server, namespace, or VRF.
- **Destination:** failing application IP/port, accounting for pre/post NAT.
- **Protocol:** TCP, UDP, ICMP/ICMPv6, or DNS.
- **Direction:** ingress, egress, or bidirectional when checking return path.
- **Vantage point:** exact interface and side of proxy/tunnel.

Example capturing traffic to `203.0.113.80:443` on the right interface:

```bash
# Metadata-only capture over a controlled window.
sudo tcpdump -ni eth0 -s 128 -c 200 \
  -w /secure/incident/flow-01.pcap \
  'host 203.0.113.80 and tcp port 443'
```

`/secure/incident` is illustrative only; **use pre-provisioned authorized storage, never creating folders outside approved locations**. `-s 128` caps saved bytes at 128 per packet—it does not mean "scrubbed of PII" or guarantee all tunneled headers fit.

### 4.2. Time Limits

```bash
# Example capped at 20 seconds on Linux with GNU timeout.
sudo timeout 20 tcpdump -ni eth0 -s 128 \
  -w /secure/incident/flow-20s.pcap \
  'host 203.0.113.80 and tcp port 443'
```

Capture during brief reproduction tests rather than leaving captures running across an entire shift. For rare faults, use an approved **rotating capture** with quota, owner, and retention—never unbounded raw payload recording.

### 4.3. Size Limits

```bash
# ~10 MB per file and max 3 rotating files where supported.
sudo tcpdump -ni eth0 -s 128 \
  -C 10 -W 3 \
  -w /secure/incident/flow-ring.pcap \
  'host 203.0.113.80 and tcp port 443'
```

`-C` and `-W` units/semantics depend on `tcpdump` version and rotation mode; check `tcpdump --help` on the host beforehand. Rotation bounds volume, yet **never replaces access controls or retention policy**. Never write ring files onto critical OS partitions without permission.

### 4.4. Per-Packet Depth Limits (Snaplen)

`-s` sets **snapshot length** in bytes; low snaplen retains IP/TCP headers while omitting:

- IPv6 extension headers or long TCP options.
- Inner packets inside VXLAN/GRE/IPsec.
- TLS ClientHello/SNI or HTTP framing when needed.
- Post-header payloads.

No snaplen value is "universally safe." `-s 96` may cover simple IPv4 TCP while truncating needed headers; `-s 0` typically grabs full packets and raises exposure risk. Tune based on **technical need and approval**.

### 4.5. Access Limits on Capture Files

Even narrow captures must be:

- Stored on encrypted/protected volumes restricted to authorized groups/users.
- Kept off shared defaults or unmanaged personal laptops.
- Readable only by personnel **who need them to diagnose**.
- Assigned a clear owner for **publishing derivatives and deleting/purging**.
- Tagged in a controlled manifest with incident ID, purpose, and expiration; avoid putting sensitive strings in filenames.

## 5. Capture Filters Are Not Redaction

A **BPF capture filter** chooses which packets are saved; it never scrubs sensitive bytes **inside those saved packets**.

```bash
# Traditional DNS only for a known resolver.
sudo tcpdump -ni eth0 -s 160 -c 100 \
  -w /secure/incident/dns-01.pcap \
  'host 10.20.0.53 and (udp port 53 or tcp port 53)'

# TCP SYN without ACK only toward a specific target.
sudo tcpdump -ni eth0 -s 128 -c 100 \
  -w /secure/incident/syn-only.pcap \
  'dst host 203.0.113.80 and tcp dst port 443 and (tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn)'
```

**Technical note on SYN-only:** This records outbound connection attempts yet **omits SYN-ACK, FIN, and data**, so it cannot prove handshakes completed or replies dropped. When correlating SYN/SYN-ACK and retransmissions, capture the bidirectional flow `host ... and tcp port 443` rather than SYN-only.

### 5.1. Goal-Aligned Filters Without Over-Tightening

| Goal | Starting Filter | What Might Be Missed |
|---|---|---|
| TCP handshake to VIP | `host 203.0.113.80 and tcp port 443` | Post-DNAT traffic or proxied origin traffic |
| Traditional DNS debugging | `host 10.20.0.53 and port 53` | Cache, DoH/DoT, DNS to other resolvers |
| TCP/QUIC HTTPS | `tcp port 443 or udp port 443` + specific host | Proxy port 3128, HTTP/3 on alternate ports |
| ICMP PMTUD | `icmp or icmp6` in tight window | Associated TCP traffic unless also captured |
| Upstream backend | `host 10.30.0.25 and tcp port 8080` | Other pool backends, NAT/TLS on different upstream port |
| IPv6 endpoint | `ip6 and host 2001:db8:20::80` + protocol | IPv4 fallback and router ICMPv6 outside host filter |

Before widening capture scope, verify **real endpoint IPs/ports** from routes, sockets, and proxy logs. A wrong filter creates empty files and misleads investigators.

### 5.2. Wireshark Display Filters Do Not Delete Bytes from Files

In Wireshark:

```text
ip.addr == 203.0.113.80
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.analysis.retransmission
dns.qry.name contains "example.com"
http.request.method == "GET"
tls.handshake.type == 1
```

These expressions only **show/hide packets in the viewer**. Saving or sharing the original PCAP still delivers every hidden packet.

**Distinguish four actions:**

1. **Capture filter:** prevents non-matching packets from ever being recorded.
2. **Display filter:** alters only what is visible on screen.
3. **Export selected/displayed packets:** writes a new file with chosen packets, **leaving bytes inside those packets untouched** unless further processed.
4. **Redaction/anonymization/truncation:** replaces, strips, or shortens data; requires verification and documented methodology.

A file showing "only DNS" in Wireshark does not magically become a sanitized DNS-only file on disk.

## 6. What Snaplen Can Protect—and Cannot

### 6.1. Truncation Cuts Bytes Blindly, Without Understanding Secrets

Consider a plaintext HTTP request:

```http
POST /orders?customer_id=demo-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <REDACTED-DEMO>
Cookie: session=<REDACTED-DEMO>
Content-Type: application/json

{"account":"demo","amount":100}
```

If snaplen covers IP/TCP headers plus **the start of the HTTP header**, tokens near the top still get saved. Shorter snaplen might cut the token while leaving query strings `customer_id=...` or `Host`. Snaplen **never classifies content sensitivity**—it slices purely at a byte offset.

Likewise, short tokens inside UDP DNS queries or secrets in TCP options / custom headers can sit right near the beginning of a packet.

### 6.2. Challenges with IPv6 and Tunnels

In IPv6, extension headers shift TCP/UDP offsets. In VXLAN/GRE, inner L3/L4 headers sit past outer headers; a low snaplen keeps only outer UDP and fails to identify the inner app under investigation.

**Rule:** when picking header-only snaplen, verify on a sample that the file **still answers your question**: TCP flags intact? right src/dst? VLAN/tunnel metadata preserved? room for SYN-ACK/PMTUD? If insufficient, raise within approved bounds or switch to logs/another capture point.

### 6.3. Header-Only Captures Are Still Sensitive Data

A file holding only IPs, ports, timestamps, DNS, and SNI still reveals:

- Connections to payment systems, admin panels, and internal services.
- Login times and business transaction cadence.
- Tenant/source ↔ API pairings.
- Patterns identifying systems or user sessions.

Therefore, **header-only ≠ public**. Classification, encryption, ACLs, and retention still apply.

## 7. Prepare Storage Before Clicking Start

A controlled capture workflow prepares storage **before any packets are written**.

### 7.1. Pre-Capture Checklist

- **Purpose:** technical question and incident ID.
- **Owners:** who approves, who executes, who receives output.
- **Scope:** interface, namespace, IP/port, protocol, duration, snaplen.
- **Data level:** header-only vs. payload; which users/tenants may appear.
- **Privilege:** least-privileged account/service authorized to capture, avoiding broad root misuse.
- **Storage:** encrypted volume, ACLs, disk quota, and retention.
- **Transfer channel:** approved upload/download path.
- **Analysis environment:** internal vs. third-party tools; is external transfer permitted?
- **Stop plan:** Ctrl+C / time limit / stop trigger, plus disk-full handling.
- **Post-capture:** hashing, derivative creation, secret review, and timely deletion.

### 7.2. Storage Directory Permissions

On Linux, these commands are **examples for admin-approved environments/paths**, not instructions to alter production hosts arbitrarily:

```bash
# Inspect existing permissions; read-only.
stat /secure/incident
ls -ld /secure/incident
getfacl /secure/incident

# Post-capture, verify file metadata and permissions.
stat /secure/incident/flow-01.pcap
ls -l /secure/incident/flow-01.pcap
```

Creating or changing production permissions must follow change procedures. `umask 077` in controlled shells helps keep new files unreadable to group/others, though it never replaces ACLs or volume encryption and varies across tools.

### 7.3. Locations to Avoid by Default

- Unmanaged personal laptop Downloads/Desktop folders.
- Public object buckets or unrestricted shareable file links.
- Support tickets readable by broad collaborators or external partners.
- Pastebins, public online PCAP analyzers, or chat groups lacking DLP/retention.
- Auto-published CI artifacts or broadly readable build-host logs.
- Unencrypted temp volumes swept into out-of-scope backups/snapshots.

If a file already landed in an under-protected location, **restrict access per procedure and notify security owners** rather than hastily deleting it in a way that breaks incident evidence chains.

## 8. Collect and Analyze: Preserve Originals, Create Working Copies

### 8.1. Two Artifacts with Distinct Roles

```text
CAPTURE ORIGINAL (restricted)
  - unmodified bytes, authorized personnel only
  - hash + source + window + command/filter
  - used for internal verification

          |
          | classify / minimize / anonymize in authorized environment
          v

SHAREABLE DERIVATIVE (restricted-by-purpose)
  - selected packets, payload truncated/redacted/anonymized as needed
  - distinct hash + transformation method + conclusion bounds
  - approved recipients and transfer channels only
```

Never edit and overwrite the **original** when it serves as incident evidence. Every derivative gets its own filename, hash, and manifest; its access list may differ from the original yet it is still never "public" by default.

### 8.2. Integrity Verification via Hashing

```bash
# Generate fingerprint to verify with recipient; does not encrypt the file.
sha256sum /secure/incident/flow-01.pcap

# Verify received file matches hash via trusted channel.
sha256sum /secure/incident/flow-01-received.pcap
```

In Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'C:\Secure\Incident\flow-01.pcap'
```

Hashes **never replace digital signatures, access controls, or encryption**. Someone able to tamper with both a file and an unauthenticated hash string can still deceive recipients. Share hashes over **authenticated channels** or managed audit vaults.

### 8.3. Filenames and Manifests

Never embed emails, tokens, account numbers, or sensitive user IDs in filenames. Reasonable names:

```text
INC-2042-capture-original.pcapng
INC-2042-packets-selected.pcapng
INC-2042-metadata-only.txt
```

Sample manifest (**illustrative report content**, not a mandatory file format):

```text
Incident ID       : INC-2042
Capture owner     : On-call network team
Purpose           : Verify TCP SYN/SYN-ACK on upstream 443
Point             : Host app-01, host namespace, interface ens160
Scope             : 203.0.113.80 TCP/443, 20s, snaplen 128
Time window       : 2026-12-08 09:10:00–09:10:20 ICT (UTC+07:00)
Clock             : NTP synchronized (verified)
Command/filter    : Saved in restricted security ticket
Dropped packets   : 0 per tcpdump counter (does not guarantee zero loss elsewhere)
Original hash     : SHA256=<actual hash, never fabricated>
Classification    : Internal restricted / sensitive metadata
Storage owner     : Incident evidence vault
Retention         : Per policy, explicit expiry date
Sharing allowed   : Designated incident response team
Derivative status : Not published externally
```

Record timezone, source, tool version, and filter bounds. **A PCAP without a manifest invites misinterpretation of location and time**, causing bad engineering decisions.

## 9. Selecting Packets for Derivatives Instead of Sending Everything

### 9.1. Analyze Internally First on Bounded Artifacts

A busy flow carries extensive user data. If you only need to prove TCP SYN went out and SYN-ACK never returned, the report might need only:

- A table of timestamps/5-tuples/TCP flags with IPs replaced by aliases where authorized.
- Screenshots where sensitive regions are **permanently masked in the exported raster**, not reversibly blurred layers.
- A minimal selected packet excerpt after sensitive-data review.

Filtered logs and timestamps often suffice; **attaching a PCAP is not mandatory**.

### 9.2. Filtering Packets Out of an Existing File

Reading an original and writing a **target-only derivative** inside an authorized workspace:

```bash
# BPF read-filter: keeps only packets matching host and TCP port 443.
tcpdump -r /secure/incident/original.pcap \
  -w /secure/incident/selected.pcap \
  'host 203.0.113.80 and tcp port 443'
```

**What this does:** keeps matching packets. **What it does NOT do:** strip `Authorization`/`Cookie`/bodies inside kept packets, mask IPs/hostnames, or scan for personal data. The derivative can remain just as sensitive as the original.

### 9.3. Selecting Packets in Wireshark Does Not Strip Payloads

Manual internal workflow:

1. Open the original in an updated, authorized tool.
2. Apply display filter for the exact TCP/UDP stream and packet range.
3. Confirm only the target diagnostic flow is included.
4. Export selected/displayed packets **into a new derivative file**, keeping the original untouched.
5. Re-open the derivative in an authorized session and **inspect every packet and decoded field**.
6. Check for remaining HTTP payloads, DNS QNAMEs, TLS metadata, or sensitive addresses.
7. Share only after classification and approval.

**Never** take a screenshot of a "filtered" view and assume the underlying original file is safe to attach.

### 9.4. Truncation on Derivatives

Tools like `editcap` can cap packet length when writing a new file. Verify exact syntax via `editcap -h` in your authorized environment and inspect the output file—**never equate truncation with "anonymized."**

Conceptual flow:

```text
original.pcap  -> select exact TCP stream -> copy derivative
               -> truncate packet bytes per requirement
               -> verify content + format + hash
               -> publish metadata/report to recipient
```

**Important:** truncating trailing bytes breaks payload dissection/reassembly and can break checksums or parser consistency. Document `"truncated for privacy; payload analysis unavailable"` so recipients do not mistake truncation for wire corruption.

## 10. Anonymizing IPs/MACs/Hostnames: Handle Both Structure and Context

### 10.1. Why Raw String Replacement Is Unsafe

An IP like `10.10.1.15` can appear in:

- IPv4 header source/destination.
- Quoted payloads inside ICMP errors.
- ARP/ND metadata or GRE/inner tunnels.
- DNS answers, HTTP headers, or text-encoded app payloads.
- Packet comments, interface names, capture metadata.
- Accompanying logs, manifests, or screenshots.

Running text-editor find-and-replace on binary PCAPs **corrupts file structure** and misses binary encodings. Never treat string search-and-replace as valid anonymization.

### 10.2. Consistency During Anonymization

To preserve flow analysis, mappings should:

- **Be consistent within approved scope:** identical addresses map identically within the dataset.
- **Keep secret lookup tables hidden** from unauthorized recipients.
- Preserve required relationships—e.g., all packets from one client keep the same alias.
- Preserve source/destination roles, protocols, ports, and packet order unless explicitly noted.
- Account for linking pre/post-NAT captures or multi-day traces; do not reuse pseudonyms indefinitely across unrelated incidents by default.

Example narrative replacement:

```text
Original (restricted):
  10.10.1.15:51500 -> 203.0.113.80:443 SYN

Shareable narrative:
  CLIENT-A:51500 -> SERVICE-VIP:443 SYN
  09:10:07.351: SYN sent, no corresponding SYN-ACK
```

An aliased narrative is often clearer and far safer than shipping a complex rewritten PCAP.

### 10.3. Anonymization Does Not Eliminate Re-Identification Risk

Even with rewritten IPs, **hostnames, timing, payloads, packet sizes, and traffic fingerprints** can re-identify tenants or services. MAC OUIs expose hardware vendors; TCP options and certificates expose stack/system details.

A pseudonymized file that can still be linked back to real users or systems via auxiliary info remains controlled data. Distinguish **true anonymization** from **pseudonymization**.

### 10.4. Anonymization Tools and Checksum Risks

Some tools rewrite PCAP addresses and recompute affected checksums. Yet:

- Not all inner/outer tunnel protocols are supported.
- Rewriting outer IPs may leave inner tunnel IPs intact.
- Integrity-protected or encrypted protocols may fail dissection or verification afterward.
- DNS QNAME, SNI, HTTP `Host`, certificate SANs, and app payloads may survive intact.
- Path-specific signatures or hashes may break.

Therefore **never release a file solely because a tool printed "anonymization complete."** Run manual verification and obtain data-owner sign-off.

## 11. Verifying Derivatives Before Sharing

### 11.1. Two-Tier Verification Process

**Technical tier:**

1. File opens cleanly in the intended PCAP/PCAPNG tool.
2. Correct capture point, time window, and packet selection.
3. No out-of-scope flows remain.
4. Needed diagnostic fields (TCP flags, timings, directions) remain intact.
5. If rewritten, mappings stay consistent and checksums/decoding remain interpretable.
6. Derivative has its own hash and manifest distinct from the original.

**Security / privacy tier:**

1. Verify target addresses, hostnames, ports, tokens, and identifiers were masked.
2. Inspect **payloads and reassembled streams** where authorized; secrets can span TCP segments.
3. Inspect HTTP headers, query strings, DNS TXT, gRPC metadata, and packet comments.
4. Inspect `pcapng` container blocks such as interface names, descriptions, and notes.
5. Review all companion files: CSV/JSON exports, TLS key logs, screenshots, manifests, and ticket text.
6. Document **residual risk**; never claim "fully anonymous" without basis.

### 11.2. Never Rely Solely on `grep` to Prove Cleanliness

`grep -a` or `strings` on a PCAP catches **some ASCII secrets**, yet:

- Tokens may be binary, compressed, or split across packets.
- Text may be encoded or use a different charset.
- Data may reside in `pcapng` options or custom blocks.
- Binary IPv4/IPv6 addresses will not match ASCII searches.
- TLS-encrypted payloads cannot be verified by plaintext inspection, yet metadata remains sensitive.

"Zero `grep` hits for `token`" **never proves a file contains no sensitive data**.

### 11.3. Post-Export Checks

Read-only examples:

```bash
# Prints packet overview (may expose metadata to terminal/logs);
# run only in authorized internal environments.
capinfos /secure/incident/selected.pcap

# Quick protocol hierarchy check if available.
tshark -r /secure/incident/selected.pcap -q -z io,phs

# List TCP conversations inside derivative.
tshark -r /secure/incident/selected.pcap -q -z conv,tcp
```

These catch **unwanted leftover flows**, not redacted secrets inside kept packets. Pair with manual review and DLP checks matched to data sensitivity. If shell/CI logs capture terminal output, protect that output too.

## 12. Sharing Permissions: Who Needs What, and Which Version?

Never use an "anyone with the link" URL for captures. Before sending, ask:

1. **Who is the recipient?** Internal on-call, security team, vendor, partner, or public channel?
2. **What is the specific goal?** Confirm TCP retransmissions or inspect HTTP framing?
3. **Do they need raw packets, or will a summary table suffice?**
4. **Are content and external storage approved?**
5. **Is the transfer channel encrypted, authenticated, time-limited, and audited?**
6. **Do NDAs, DPAs, contracts, or internal policies govern it?** Answer per organizational policy rather than guessing legal rules by geography.
7. **How long may they retain it, and is onward sharing barred?**
8. **Who owns revoking/deleting shared copies and confirming completion?**

### 12.1. Practical Sharing Matrix

| Recipient | Preferred Artifact | Prerequisite Before Sharing More |
|---|---|---|
| Same-incident engineers | Logs/metadata, scoped PCAP via internal vault | Role-based ACL, ticket, audit, retention |
| Network / security teams | PCAP scoped to relevant rules/flows | Need-to-know, secure workspace, evidence handling |
| App developers | Timestamps, request IDs, HTTP/TLS stage, sanitized trace | Payloads only when strictly needed and approved |
| Equipment vendors | Sanitized reproduction / minimal PCAP | Vendor-sharing approval, contract/restricted portal |
| External partners | Written report / redacted evidence | Data/partner approval, stated purpose, recipient, retention |
| Broad chat / tickets | Technical summary, pseudonyms | Never attach raw PCAPs by default |
| AI tools / external analytics | Text description / synthetic data, no raw files | Real data only if explicitly permitted and fully controlled |

**Never assume** "TLS and a password" justify sending customer traffic externally. You need **approved processing scope, verified recipient identity, and policy compliance**.

### 12.2. Transfer Channels and Controls

Prefer official platforms supporting:

- **Authentication/SSO** and MFA where appropriate.
- Ticket/group-scoped ACLs with least privilege.
- Encryption in transit and at rest with managed keys.
- Audit logs covering upload, download, share, revoke, and delete.
- Expiring share links and access revocation.
- Download/forwarding restrictions where supported.
- Single accountable point of contact for external/vendor handling.

A file downloaded to a recipient's laptop **does not vanish** when you revoke a link. Restrict distribution upfront.

### 12.3. Never Paste Sensitive Tool Output Directly

Derived outputs can be just as sensitive as raw PCAPs:

- `tshark -V` dumps verbose fields and payloads.
- "Follow TCP Stream" exposes `Authorization`, `Cookie`, and bodies.
- Screenshots showing unmasked tokens or internal addresses.
- Wireshark CSV/JSON exports.
- CLI output captured automatically in terminal recordings or ticket logs.

Before pasting into chat, **redact outputs** and inspect both text and images for stray secrets. Never treat "disappearing messages" in chat apps as security controls.

## 13. Chain of Custody: Preserving Evidence and Auditability

When a PCAP supports root-cause conclusions or major incidents, you must be able to answer: **who captured what, where, when, with what tool, and who handled or received which copy afterward?**

### 13.1. Handoff Chain Diagram

```mermaid
flowchart LR
    A["Approval & scope<br/>Incident ID"] --> B["Capture at chosen point<br/>Privileges & time cap"]
    B --> C["Restricted original<br/>Hash + manifest"]
    C --> D["Analysis in approved environment"]
    D --> E["Derived minimal evidence<br/>Select / redact / verify"]
    E --> F["Approval per recipient & purpose"]
    F --> G["Encrypted transfer + ACL + audit"]
    G --> H["Expiry / revoke / delete / audit record"]
```

Original hashes verify byte integrity across storage and handoff. Every transformation creating a new file produces a **new hash**—never claim a truncated/anonymized file "still matches the original."

### 13.2. Sample Handoff Log

| Time | Person / Team | Action | Artifact | Evidence |
|---|---|---|---|---|
| 09:00 | Incident owner | Approve 20s TCP/443 scope | None yet | Ticket approval |
| 09:10 | Network on-call | Capture on `ens160` | Original PCAP | Command, clock, hash |
| 09:15 | Analyst | Analyze SYN/SYN-ACK | Restricted original | Read access audit |
| 09:20 | Analyst | Build summary & selected packets | Derivative | Filter, review, new hash |
| 09:30 | Security reviewer | Approve vendor artifact | Derivative only | Approval record |
| 09:35 | Support owner | Upload to expiring vendor portal | Derivative | Recipient & audit ID |
| Expiry | Evidence owner | Enforce retention/deletion | Both copies | Deletion/retention log |

Timestamps are **illustrative**, not a default SLA for every organization.

### 13.3. Integrity Differs from Confidentiality

- **Hashes/checksums** detect byte changes; they do not encrypt.
- **Encryption** prevents unauthorized reading; it does not excuse sending to wrong recipients.
- **ACLs/identity** limit access; they cannot pull back already-downloaded copies.
- **Audit logs** record actions; they do not stop leaks when permissions are too broad.
- **Retention/deletion** shrinks exposure windows; account for backups/snapshots/legal holds per policy.

Strong governance layers these controls rather than relying on one feature.

## 14. Security When Handling TLS Key Logs and Decrypted Data

### 14.1. TLS Key Logs Dramatically Change Sensitivity

When an app supports exporting TLS session secrets for debugging, a key log enables Wireshark to decrypt **matching sessions** alongside a packet capture. Therefore:

- **Never enable** TLS secret/key-log export on production arbitrarily.
- Never attach a key log alongside a PCAP just because "Wireshark needs to read HTTP."
- Never store key logs in broadly shared folders.
- When strictly required, obtain **dedicated purpose approval**, tight ACLs, short retention, and a named key custodian.
- Never ask users for server private keys or app tokens to solve TCP connect failures.

Diagnosing TCP SYN timeouts or TLS certificate verification errors normally requires zero HTTP payload decryption.

### 14.2. SNI, Certificates, and Trust Stores Still Reveal Data

TLS ClientHello exposes SNI when ECH is off; certificates expose internal SANs depending on TLS version/config. Avoid attaching multi-service handshakes if the question is only **did ClientHello leave the client?**

### 14.3. Never Mix Secret Classes

- **TLS session secrets / key logs** decrypt specific captured streams.
- **Certificate private keys** are long-term secrets carrying far broader risk and are never default troubleshooting artifacts.
- **HTTP `Authorization` tokens** are application credentials.
- **SSH keys** and `kubeconfig` tokens are administrative credentials.

Protect each under its proper policy; never label a file "debug" to justify transferring secrets casually.

## 15. PCAPNG Metadata, Custom Blocks, and Companion Files

### 15.1. PCAPNG Stores More Metadata Than Classic PCAP

Depending on the writer, `pcapng` can hold:

- Interface Description Blocks: interface names, link types, options.
- Timestamp resolution and multi-interface tables.
- Packet/section comments.
- Capture-tool name, OS, hardware, or hostnames in metadata.
- Name Resolution Blocks or other option blocks when enabled.
- Decryption Secrets Blocks in tools configured to embed secrets.

**Do not assume every `pcapng` includes all of these.** Still, before sending a derivative externally, **audit container metadata** beyond packet payloads. A file with seemingly "harmless" packets can still expose an operator hostname or file path in comments.

### 15.2. Companion Files Can Undo Redaction

Suppose an analyst scrubs IPs in a PCAP yet attaches:

```text
capture-anonymized.pcapng
nat-mapping-original.csv
gateway-access-logs.txt
tls-session-secrets.log
wireshark-follow-stream.png
incident-report.md
```

`nat-mapping-original.csv` restores every IP mapping; `tls-session-secrets.log` unlocks payloads; screenshots expose tokens. Review the **entire bundle of attachments**, not just the PCAP file alone.

### 15.3. Using ZIP / Encrypted Archives

Password-protected ZIPs help only when using strong encryption (e.g., AES) with passwords sent out-of-band. Never rely on legacy weak ZipCrypto by default. Archives still need ACLs, retention, and audits.

Filenames, password hints, and archive comments can still leak context, and encrypting a file **never grants authorization** to send it to unapproved recipients.

## 16. Workflow for Sharing with Vendors or Partners

### Step 1 — Formulate the Vendor's Technical Question

Example:

> "At FW-LB, why does the same post-NAT 5-tuple show SYN ingress with no SYN egress even though policy logs show allow?"

If the vendor only needs TCP flags and flow state, send **summaries, timings, and sanitized tuples**—not HTTP payloads.

### Step 2 — Confirm Permitted Sharing Scope

Ask data owners, security, and the incident owner: does the file hold customer traffic? Is the vendor an approved processor? Do NDAs, processing terms, data residency, retention, or non-forwarding rules apply? Never assume a general support contract authorizes arbitrary raw PCAPs.

### Step 3 — Build Synthetic / Minimal Reproductions When Possible

If a lab reproduces the behavior using documentation IPs and synthetic payloads, prefer the lab PCAP. Note that synthetic PCAPs demonstrate mechanism in lab and **do not replace** production proof when root-causing a live incident. Label synthetic data clearly.

### Step 4 — Build and Verify the Derivative

Filter exact packets, scrub addresses/hostnames/payloads as required, and audit metadata plus attachments. Open the output and verify an outsider can read the needed technical evidence without seeing restricted fields.

### Step 5 — Approve, Transfer, and Audit

Upload solely via approved vendor portals with ACLs, expiry, and audit logs. Record recipient/account, case ID, hash, classification, timestamp, and approved scope. Never use public URLs or personal email addresses without authorization.

### Step 6 — Follow Up and Revoke

Once diagnosis finishes, confirm outcomes, access revocation, and deletion per policy/contract. Revoking an internal share link **does not guarantee downloaded copies were deleted**; follow up through formal vendor contacts.

## 17. Handling Accidental PCAP Exposure

Never treat a leaked PCAP as "just sending the wrong technical file." Follow standard response:

1. **Halt further sharing** and notify security / incident owners immediately.
2. **Document exact facts:** which file/hash, where sent, when, recipient/link ACL, and download count if known.
3. **Restrict access / revoke links** within authorized controls without assuming downloaded copies vanished.
4. **Assess potential exposure:** tokens, session cookies, HTTP plaintext, customer data, IPs/topology, TLS key logs, metadata.
5. **Preserve audit logs and evidence**; never delete logs to hide the mistake. Purge unauthorized copies as directed.
6. If credentials/session secrets leaked, coordinate with app owners to **revoke/rotate** per impact and change-management rules.
7. Fulfill notification/legal assessments per policies determined by governance teams; no single rule covers every jurisdiction.
8. Update runbooks: default capture scopes, sharing permissions, review gates, expiry, and training.

**What NOT to do:** silently edit tickets to cover up the upload, delete original incident evidence, or forward the sensitive file to more people asking "does this have anything dangerous in it?"

## 18. Seven Practical Scenarios

### Scenario A — Only Need to Prove SYN Loss, Yet Colleague Wants Full Capture

**Context:** Client `10.10.1.15` connecting to `203.0.113.80:443` times out. A teammate suggests a 30-minute full-payload interface capture.

**Assessment:** The question is **did SYN leave client, reach firewall, and did SYN-ACK return?** No request bodies or secrets are needed. Capturing 20 seconds on the exact host/port with header snaplen flanking the suspected boundary is far better.

**Practice:**

```bash
sudo timeout 20 tcpdump -ni eth0 -s 128 \
  -w /secure/incident/tcp-handshake.pcap \
  'host 203.0.113.80 and tcp port 443'
```

Report route/point, TCP flags/times, capture loss, and firewall logs. Expand scope for TLS handshakes only with approval if needed.

**Takeaway:** PCAP size does not drive diagnostic quality; **right flow and right two points** do.

### Scenario B — Plaintext HTTP PCAP Captures Bearer Tokens

**Context:** A developer captures TCP/8080 between ingress and backend to debug HTTP 502. The capture contains `Authorization: Bearer ...` headers and Cookies.

**Risk:** The file holds live credentials despite external HTTPS, because ingress terminated TLS into internal plaintext HTTP. Never attach raw files to broad support tickets or send externally.

**Handling:** Lock down file access, classify, and check if proxy upstream status/timing/reset logs suffice. If packet sequences are needed, build a tightly reviewed minimal derivative; any retained credentials remain a risk. If shared prematurely, trigger incident handling and rotate tokens with the system owner.

### Scenario C — Header-Only PCAP Still Exposes Sensitive Hostnames

**Context:** A `-s 160` capture holds mostly TLS ClientHello/metadata and no HTTP body. Analyst says "no PII, so it's safe to make public." Yet the trace shows `payroll.internal.example`, `admin.corp.example`, and access timings.

**Analysis:** Visible SNI, DNS QNAMEs, IPs, and timestamps still reveal topology and user activity. Even ECH does not clear all metadata. The file remains classified and need-to-know.

**Conclusion:** "No payload" **does not equal** "no sensitive data." Share an aliased summary instead of the raw PCAP.

### Scenario D — Applying a Display Filter, Then Sending the Original File

**Context:** Engineer opens a huge PCAP in Wireshark, filters `tcp.stream == 7` so one flow shows, and emails the original file to a vendor.

**Problem:** Display filters change only the screen; **they strip zero packets from the original file**. The vendor received all unrelated traffic.

**Fix:** Export selected/displayed packets to a derivative, verify conversation counts, audit payloads/metadata, sanitize per approval, and send via controlled channels. If the raw file already went out, start the accidental-sharing procedure—recalling email alone is not enough.

### Scenario E — IPs Rewritten, Yet Identifying Data Remains

**Context:** An anonymizer rewrites IPv4 source/dest yet leaves DNS QNAME, HTTP `Host`, MACs, and `pcapng` comments intact. The vendor can still identify services/tenants.

**Analysis:** Rewriting outer IPs does not anonymize a file. ICMP quotes hold inner IPs; headers/payloads hold identifiers; companion logs can reverse-map aliases.

**Handling:** Inspect every protocol, inner tunnel, `pcapng` metadata block, and companion attachment. If thorough sanitization destroys diagnostic value, switch to a **sanitized narrative or synthetic reproduction**.

### Scenario F — TLS Key Log Attached "To Make Debugging Easier"

**Context:** Debugging HTTP/2 request timeouts, an analyst attaches `flow.pcapng` plus the TLS session key log to a widely readable ticket.

**Risk:** Recipients holding matching secrets can decrypt those TLS sessions—far riskier than exposing TCP flags.

**Handling:** Never attach key logs when verifying TCP/TLS stages; revoke access if sent, assess exposure with security, and update secret handling. Where decryption is truly warranted, obtain explicit purpose approval, isolate session scope, store separately, and enforce tight retention.

### Scenario G — Vendor Demands Full Ingress Raw PCAP Because "Can't See the Bug"

**Context:** Vendor replies the sanitized PCAP lacks payload. Ops considers sending a full API Gateway capture carrying multi-tenant traffic.

**Analysis:** Missing evidence can be a valid technical need, yet multi-tenant full capture violates least privilege. First ask the vendor **exactly which field, packet, or stream they need**. Build a dedicated reproduction or capture a single controlled flow/request solely from an approved tenant/endpoint. Share more **only after approval and review**, never bypassing rules for support convenience.

**Takeaway:** Expanding scope must come from a new technical question and proper authorization, not "grab everything just in case."

## 19. Advanced Scenario: Preserving Evidence Without Spreading Raw Captures

Tough incident: an API returns HTTP 504 after 3 seconds, yet the backend may still have committed the order. The LB vendor needs to know why the response never returned.

**Actual technical needs:**

- Request/attempt ID and timeline.
- TCP sequence, ACK, and retransmissions on proxy→backend.
- Upstream connect/read timeouts and LB session state.
- Whether the backend received the request, sent a response, or committed.

**Not needed by default:**

- Full order JSON payloads.
- `Authorization` tokens, Cookies, personal addresses.
- Other tenants' requests on the shared proxy.
- Application-wide TLS decryption secrets.

An effective handoff looks like:

```text
Flow A (downstream):
  CLIENT-A -> GATEWAY:443
  HTTP 504 at 09:10:03.100

Flow B (upstream):
  GATEWAY:40110 -> BACKEND-B:8443
  09:10:00.100 request bytes sent
  09:10:01.200 ACK received
  09:10:03.100 gateway deadline expires
  09:10:04.100 backend logs commit completed

Evidence:
  - Header/timing-only selected packets for Flow B
  - Upstream logs with agreed redacted request/attempt IDs
  - No HTTP body, Cookie, Authorization, or TLS key log

Limit:
  - Cannot infer full application response from truncated PCAP
  - Backend commit must be confirmed from authorized app/DB logs
```

Key takeaway: **minimal data can still deliver strong technical proof**, and explicit derivative limitations prevent over-claiming.

## 20. Standard Lifecycle from Capture Request to Expiration

### Step 1 — Document Problem and Hypothesis

E.g., "Client sends SYN, yet SYN-ACK never returns past LB." Note source, dest, protocol, time, and failing layer; never capture without a goal.

### Step 2 — Check Whether Less Sensitive Data Suffices

Check DNS/status logs, routes, sockets, firewall/LB counters, or proxy error logs. If sufficient, conclude and **skip creating a PCAP**.

### Step 3 — Assess Data Sensitivity in Scope

Plaintext HTTP or TLS termination? Multi-tenant interface? Tokens/PII, internal DNS names, or management traffic? Does this need higher-level approval?

### Step 4 — Assign Owners and Approvals

Who can capture, who can read, who approves sharing, and when does it expire? Pick the right host/namespace/interface along the app's real path.

### Step 5 — Configure Concrete Limits

Set BPF filter, snaplen, duration, max packet/file size, encrypted volume, and ACLs. Log exact commands in the ticket; never put credentials in CLI args or filenames.

### Step 6 — Capture the Exact Window with Metadata

Start before reproducing an authorized read request. Record timestamp/timezone, capture point, NAT mapping, capture loss, and tool/version. Stop on plan.

### Step 7 — Safeguard the Original

Store in controlled vault with hash, manifest, and strict ACLs. Never distribute originals by default; never modify original bytes if preserved as evidence.

### Step 8 — Analyze and Create Derivatives

Select minimal packets directly answering the question. Perform any anonymization/redaction/truncation in authorized environments and log transformations.

### Step 9 — Audit Derivative Content and Metadata

Re-open the output file; check protocol hierarchy/streams, payloads, DNS, TLS metadata, `pcapng` options, and attachments. State inference limits introduced by truncation/scrubbing.

### Step 10 — Share by Purpose, Audit, and Expire

Verify recipient, approval, and protected channel. Log hash, identity, timestamp, share link, expiry, and enforce retention/deletion/backup rules per policy. Never leave files lingering forever in tickets/chat.

## 21. PCAP Diagnosis and Sharing Record Template

All addresses, times, and names below are illustrative:

```text
INCIDENT ID            : INC-DEMO-PCAP-010
Goal                   : Determine whether SYN/SYN-ACK drops on client -> firewall
Service                : api.example.com:443 HTTPS
Real source            : Host app-01, 10.10.1.15, host netns
Destination            : 203.0.113.80:443 TCP/IPv4
Capture point A        : app-01 eth0 outbound + inbound
Capture point B        : authorized fw-edge inside/outside
Time window            : 2026-12-08 09:10:00–09:10:20 ICT (UTC+07:00)
Clock                  : NTP status verified
Filter                 : host 203.0.113.80 and tcp port 443
Snaplen                : 128 bytes; sufficient for TCP flags/IP tuples without tunnels
Limits                 : 20 seconds, max 200 packets per point
Application payload    : No need to save full HTTP/TLS bodies
NAT/proxy              : Unverified; collect mappings if present
Original storage       : Restricted evidence vault, encrypted/ACL
Original SHA256        : Fill actual hash post-capture only
Packet loss counters   : Record per capture output, never guess
Result                 : Client SYN; FW ingress SYN; egress not seen
Inference limits       : Missing firewall DROP logs; verify egress interface
Next test proposal     : FW policy counters, routes, and NAT/egress capture
Derivative             : Selected TCP flag/timing evidence; no bodies
Derivative SHA256      : Actual hash post-derivative creation
Data classification    : Restricted internal network metadata
Approved recipients    : Network on-call and security reviewer
External sharing       : Not currently approved
Retention owner        : Incident evidence owner
Retention end          : Per applicable policy; record exact date in ticket
Deletion confirmation  : Upon expiry including backup/legal-hold policy checks
```

### 21.1. Data Transfer Approval Request Template

```text
Recipient              : Vendor support case CASE-DEMO-123
Question               : Explain SYN ingress without egress
Data requested         : TCP flags/timestamps, NAT tuple if needed
Minimum alternative    : Timeline + sanitized table
Raw PCAP necessary?    : Not yet proven
Potential exposure     : Internal IPs, timing, hostnames, session metadata
Sanitization plan      : Selected packets + payload review + IP aliases
Review                 : Security/data owner approval
Transfer channel       : Approved vendor portal, ACL, expiry, audit
Retention/redistribution: Bound by contract/policy
Status                 : Do not send until review PASS
```

### 21.2. Metadata-Only Report Instead of a PCAP

When sharing a PCAP is unauthorized, support teams can still work from:

| Illustrative Time | Source → Destination | Packet / Outcome | Measurement Point |
|---|---|---|---|
| 09:10:01.000 | CLIENT-A → VIP-A | TCP SYN | Client |
| 09:10:01.003 | CLIENT-A → VIP-A | TCP SYN | Firewall ingress |
| 09:10:01.003–09:10:02 | — | No SYN seen at valid egress | Firewall egress |
| 09:10:02.000 | CLIENT-A → VIP-A | SYN retransmission | Client |
| 09:10:03.000 | — | Client connect timeout | Client app |

Report conclusion: **"SYN was observed at ingress with no egress evidence; check rule/drop counters, routing, and NAT to isolate drop point."** Never write "firewall definitely DROPPED it" solely from absence in one capture.

## 22. Common Mistakes

- **"HTTPS means the PCAP holds nothing sensitive."** Metadata, IPs, SNI, and timings stay sensitive; captures at TLS termination expose plaintext.
- **"Using `-s 96` anonymizes the file."** Snaplen slices bytes blindly; tokens can appear near payload start.
- **"Display filters deleted the other packets."** Display filters never modify original file bytes.
- **"Exporting selected packets redacts them."** Kept packets may still carry `Authorization`/`Cookie`/bodies.
- **"Rewriting IPs makes it safe to publish."** DNS, SNI, MACs, comments, inner IPs, and payloads can re-identify.
- **"Just check for `password` with `grep`."** Secrets can be binary, in other headers, split across segments, or in metadata.
- **"`.pcapng` contains only packet payloads."** `pcapng` can hold interface names, comments, name resolution, and even secrets blocks.
- **"SHA-256 hash means encrypted."** Hashes verify integrity, not confidentiality.
- **"Zipped means nobody can read it."** ZIP lacks strong encryption by default and still needs ACLs and key management.
- **"Enable TLS key logs to debug TCP handshakes."** TCP flags need no TLS decryption; key logs broaden exposure.
- **"We captured 10 minutes, send it all to the vendor."** Ask for their exact technical question and minimize shared data.
- **"Only one VLAN/source IP so it's harmless."** Still exposes topology, identity, and activity.
- **"Posting to internal tickets is always safe."** Tickets can have broad visibility, forwarding, exports, and backups.
- **"Revoked the link so recipients have no copy."** Downloaded copies can persist on recipient machines.
- **"Deleting local file removes all copies."** Backups, snapshots, mirrors, caches, and attachments may persist; follow retention policy.
- **"Keep everything forever for convenience."** Expands risk and violates purpose limitation.
- **"No plaintext HTTP so paste raw packets into any AI tool."** Requires authorization plus metadata and client/tenant privacy checks.
- **"Sharing key logs equals sharing server private keys."** Both are sensitive with distinct risk profiles—never share either casually.
- **"More raw data makes analysis better."** Wrong interface/filter or capture loss still misleads; minimal targeted points matter most.
- **"Full PCAP is faster so skip approval."** Access and sharing approvals are mandatory controls, not optional.
- **"Blurring a screenshot on screen is enough."** Verify exported pixels and metadata so layers cannot undo masks.
- **"A derivative is safe because the anonymizer exited cleanly."** Audit protocols, metadata, payloads, and residual risk.
- **"Delete the original right after sanitizing."** For incident records, follow retention and chain-of-custody policies rather than deleting arbitrarily.
- **"To fix an accidental PCAP leak, just ask the recipient to delete it."** Report the incident, audit, assess risk, and rotate leaked credentials if applicable.

## 23. Self-Assessment Exercises

### Exercise 1 — Bounding by Technical Question

You only need to know whether TCP SYN to `203.0.113.80:443` received a SYN-ACK. Should you run a 30-minute `-s 0` full-interface capture?

**Answer:** No. Capture the exact 5-tuple bidirectionally over a brief window with header-sufficient snaplen, adding firewall/server points if needed. Full payloads are unnecessary for handshakes.

### Exercise 2 — What Can HTTPS Expose?

A TLS 1.3 PCAP contains no decrypted HTTP. Can you share it publicly because payloads are encrypted?

**Answer:** No. IPs, ports, timings, packet sizes, DNS, TLS ClientHello/outer metadata, and hostnames can remain sensitive. TLS 1.3 never turns a PCAP into public data.

### Exercise 3 — Do Display Filters Delete Data?

Wireshark displays `tcp.stream == 5`. You send `original.pcapng`. Does the recipient see only stream 5?

**Answer:** No. Display filters leave the original untouched. You must export selected/displayed packets to a new file and inspect it; even kept packets can still hold secrets.

### Exercise 4 — Does Snaplen 128 Guarantee No Tokens?

A plaintext HTTP packet carries `Authorization: Bearer ...` near payload start, and you capture with `-s 128`. Are tokens guaranteed excluded?

**Answer:** No. Snaplen cuts at a fixed byte offset with no awareness of "technical" vs. "sensitive" headers. Inspect actual bytes, or use other evidence if only TCP flags are needed.

### Exercise 5 — Is Rewriting IPs Enough to Anonymize?

You replaced source/dest IPv4s in a PCAP, yet DNS QNAME still shows `payroll.internal.example` and HTTP `Host` names a tenant. Should you send it to a vendor?

**Answer:** Not yet. Review QNAME/SNI/HTTP fields, MACs/inner IPs, `pcapng` comments, and attachments; if clean scrubbing removes diagnostic utility, use a sanitized report or synthetic reproduction.

### Exercise 6 — Do Hashes Protect Confidentiality?

You share a raw PCAP via a public link and include its SHA-256 hash. Is the file better protected against unauthorized access?

**Answer:** No. SHA-256 verifies byte integrity without encrypting or authenticating recipients. Use encrypted storage, proper ACL/SSO/MFA, expiring links, and approved channels.

### Exercise 7 — Full Capture on Multi-Tenant Gateway

A vendor requests 1 hour of full API Gateway traffic when the incident affects one backend and one request. What should you do?

**Answer:** Ask which fields/flows/packets are actually needed; prefer logs plus an authorized reproduction, or capture solely the upstream backend/incident window. Obtain approval before widening scope, considering other tenants, retention, and vendor-sharing policy.

### Exercise 8 — TLS Key Log in Attachment

You need to prove the client sent TCP SYN and got RST. Should you attach a TLS key log?

**Answer:** No. SYN/RST are TCP-layer signals observable from metadata. Key logs are high-sensitivity secrets enabling decryption of matching TLS sessions; collect/share only under dedicated approval.

### Exercise 9 — Empty PCAP After Wrong Filter

A PCAP captured `tcp port 443`, while the app used HTTP/3/QUIC on UDP/443. Does the empty file prove the app sent nothing?

**Answer:** No. The filter missed QUIC/UDP. Verify actual protocol, interface, and IP/port, then build a short-window matching filter instead of opening an unfiltered capture.

### Exercise 10 — Saving to Personal Laptops

An engineer captures customer traffic into a PCAP and downloads it to a personal laptop to open Wireshark because production lacks a GUI. Is this advisable?

**Answer:** Not by default. Follow organizational policy: managed analysis environments, encryption/ACL, data-transfer approvals, and endpoint controls. Use CLI tools or an approved secure analysis workspace instead of personal machines.

### Exercise 11 — Does Revoking a Link Delete Copies?

You accidentally shared a PCAP via a public link for 2 hours, then deleted the link. Can you conclude nobody kept a copy?

**Answer:** No. Files may have been downloaded or mirrored. Audit logs, alert security contacts, assess exposed data, follow deletion outreach procedures, and rotate exposed secrets.

### Exercise 12 — Technical Limits of Truncated Derivatives

You truncated a PCAP to drop HTTP bodies. The vendor says they cannot inspect HTTP response framing. Should you claim the original also lacked response bodies?

**Answer:** No. Truncation removed bytes in the **derivative**, not on the wire. Note `"payload removed"` explicitly and use logs/statuses or an authorized supplemental check.

### Exercise 13 — PCAPNG Metadata

After deleting HTTP packets, a `pcapng` still holds comments naming an admin host and interface descriptions. Can you ignore them?

**Answer:** No. Audit metadata/options, name resolution blocks, comments, and secrets blocks if present. Packet filtering does not scrub container metadata.

### Exercise 14 — Alias Consistency Across NAT

You assigned different pseudonyms to the same client IP in pre- and post-NAT PCAPs so engineers can no longer match the flow. What should you do?

**Answer:** Maintain consistent pseudonyms within approved scope and keep NAT relationships in restricted mappings or sanitized reports. Never expose secret lookup tables to unauthorized recipients, and state limits clearly if anonymization breaks correlation.

### Exercise 15 — Chain of Custody When Editing Originals

An analyst opens an original PCAP and overwrites it after deleting several packets to "minimize data." Is this proper when the PCAP is incident evidence?

**Answer:** No. Preserve the unmodified original in a restricted vault with hash/manifest, then write a separate derivative with its own hash and transformation log. Follow owner retention/deletion policy rather than overwriting originals.

### Exercise 16 — Duty Upon Discovering Credentials in a Shared PCAP

You discover a live bearer token inside a PCAP already uploaded to a multi-team ticket. What should you do?

**Answer:** Halt wider distribution, notify security/incident owners, review access and audit logs, coordinate with the app owner to revoke/rotate the token if needed, move the file to restricted storage, and update records. Never paste the token into another channel "for someone to check."

---

**Key takeaway:** Capturing packets to troubleshoot is more than `tcpdump -i ... -w ...`. Every capture must answer six questions: **(1) Why is a capture needed instead of logs/counters? (2) Which exact fields, flows, and timestamps must be kept? (3) What sensitive data could surface at that point? (4) How is the original protected and verified? (5) Was the shareable derivative genuinely scoped, scrubbed, and reviewed? (6) Who may receive it, when does it expire, and who owns deletion?** Following this discipline isolates DNS, IP, routing, TCP, TLS, and HTTP/gRPC faults with trustworthy evidence **without turning troubleshooting into a data breach**.
