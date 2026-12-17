# When DNS Uses UDP and When It Switches to TCP

Traditional DNS sends queries and receives replies over UDP port 53 because most queries are short, require few round trips, and do not need persistent connections. However, DNS must also support TCP port 53. When a UDP reply is truncated and the server sets the **TC (Truncated)** flag, the resolver typically resends the query over TCP to fetch the full data. TCP is also used for operations like DNS zone transfers (AXFR) and for resolver configurations that proactively prefer TCP.

Choosing UDP or TCP depends on message size, path characteristics, query type, and resolver policy. EDNS(0) allows DNS to advertise UDP payload sizes larger than the classic 512-byte limit, yet oversized datagrams risk fragmentation or filtering. TCP provides a reliable stream capable of carrying larger DNS messages, at the cost of connection setup and state management.

After this lesson, you will be able to:

- Explain why traditional DNS typically starts with UDP.
- Describe the classic 512-byte limit and the role of EDNS(0).
- Identify the `TC` flag and the resolver's TCP retry workflow.
- Analyze the impact of DNSSEC, response sizes, and IP fragmentation.
- Explain how DNS over TCP frames messages using a 2-byte length prefix.
- Distinguish standard queries, zone transfers, and encrypted DNS protocols.
- Inspect UDP/TCP selection with `dig`, `nslookup`, Wireshark, and `tcpdump`.

## 1. Why Does DNS Usually Start With UDP?

DNS resolves names to IP addresses and serves many other record types. A common query such as looking up an `A` or `AAAA` record is small, and the answer usually fits inside a single UDP datagram. UDP fits because:

- No TCP handshake is required before sending a query.
- One query and one reply usually exchange in a single datagram pair.
- No connection state needs to be maintained for each short name lookup.
- The UDP header is small and operational overhead is low.
- Resolvers can handle many independent queries with low per-connection cost.

In traditional DNS, a client sends a query from an ephemeral UDP source port to UDP port 53 on the DNS server. The server replies from port 53 back to the client's source port. The DNS transaction ID inside the message pairs replies with queries; resolvers also validate the question section and endpoints to avoid accepting unrelated replies.

```text
Stub resolver                  Recursive resolver
     |                                  |
     |--- UDP, source port ephemeral -->| UDP destination port 53
     |                                  |
     |<-- UDP response -----------------| source port 53
     |                                  |
```

Using UDP does not mean DNS ignores reliability altogether. Resolvers maintain timeouts and can retry or query another server if no reply arrives. However, UDP does not acknowledge or retransmit datagrams itself; the DNS resolver logic governs retries.

## 2. The Classic 512-Byte UDP Limit in DNS

Classic DNS specifies a maximum UDP message size of 512 bytes. If an answer exceeds what the server can send under the client's advertised limit, the server may send a partial reply and set the **TC** bit in the DNS header to signal truncation.

The DNS header contains a Flags field, of which `TC` is one bit. When `TC` equals 1, the client knows the current answer is incomplete. The resolver can open a TCP connection to the same DNS server and resend the query to obtain the full answer.

For example, a standard `A` query returning a few IPv4 addresses easily fits in 512 bytes. By contrast, replies carrying multiple `TXT` records, long address lists, DNSSEC signatures, or extra records can be substantially larger.

The 512-byte limit is the classic pre-EDNS(0) UDP limit, not a universal limit for all DNS messages. DNS over TCP uses its own framing and can carry much larger DNS messages.

## 3. EDNS(0) Expands UDP Payload Size

EDNS(0) (Extension Mechanisms for DNS) lets a client advertise support for DNS UDP payloads larger than 512 bytes. The client signals this using an `OPT` pseudo-resource record in the query's Additional section. The UDP payload size field in `OPT` indicates the maximum UDP payload size the client is willing to accept.

For instance, a resolver may advertise 1232 bytes or 4096 bytes. The server uses that value to decide how large a UDP response it can return before truncating or prompting a switch to TCP.

EDNS(0) reduces how often moderately large replies must fall back to TCP. Still, an advertised value does not guarantee the network path can deliver datagrams that large. Path MTU, tunnels, firewalls, and middleboxes can still restrict packet size.

### 3.1. Why Do Many Resolvers Pick Around 1232 Bytes?

A common DNS UDP payload size is 1232 bytes. This derives from the minimum IPv6 MTU of 1280 bytes minus the 40-byte IPv6 base header and 8-byte UDP header:

\[
1280 - 40 - 8 = 1232\text{ bytes}
\]

The goal is reducing the likelihood of IP fragmentation on paths that only support the minimum IPv6 MTU. It is a conservative modern default rather than a guarantee that no path will fragment or that every resolver must advertise exactly 1232 bytes.

Some resolvers or environments use different values. What matters is matching the advertised EDNS size to the real network and how the resolver handles oversized replies.

## 4. The `TC` Flag and Switching From UDP to TCP

A typical fallback sequence unfolds as follows:

1. The resolver sends a DNS query over UDP port 53, optionally including an `OPT` record advertising payload size.
2. The server builds the answer.
3. If the answer fits within the applicable UDP limit, the server sends the complete UDP reply.
4. If the answer cannot fit over UDP under the active limit, the server sends a truncated reply with `TC=1`.
5. The resolver receives the reply with `TC` set, opens a TCP connection to the DNS server, and resends the query.
6. The server replies over TCP; the resolver reads the full message and continues processing.

```mermaid
sequenceDiagram
    participant R as Resolver
    participant D as DNS server
    R->>D: DNS query via UDP/53 (possibly with EDNS)
    D-->>R: UDP response, TC=1
    Note over R: Reply incomplete
    R->>D: TCP SYN to port 53
    D-->>R: SYN-ACK
    R->>D: ACK; TCP connection established
    R->>D: DNS query over TCP
    D-->>R: Complete DNS response over TCP
    Note over R: Read full message and process answer
```

TCP fallback is the standard response when a resolver receives a reply with `TC` set. Resolvers may apply custom policies for retries, alternate servers, or timeouts, so do not assume every UDP timeout automatically switches to TCP.

## 5. `TC` vs. Timeouts or Packet Loss

This distinction is vital during troubleshooting:

| Observation | Meaning | Possible Outcome |
|---|---|---|
| UDP response with `TC=1` | Server explicitly signaled the reply was truncated | Resolver typically retries the same query over TCP |
| No UDP response | Query or response was lost, filtered, or server did not respond | Resolver waits for timeout, retries, or queries another server per policy |
| UDP response with `TC=0` yet app reports error | DNS message was not marked truncated; error may lie in content, validation, or another layer | Check RCODE, DNSSEC validation, parsing, and resolver logs |
| TCP connect to port 53 fails | Fallback cannot complete over the TCP path | Check firewalls, ACLs, server listeners, and routing |

If a UDP response undergoes IP fragmentation and one fragment drops, the receiver generally never gets the full IP datagram to read the `TC` flag. That manifests as a timeout rather than a truncated reply. The resolver may retry per policy, yet switching to TCP is not guaranteed for every UDP timeout.

Therefore, when you see repeated UDP queries without a TCP `SYN`, check whether the resolver actually received a DNS reply with `TC` set. If no reply arrived, the root cause may be loss or firewall filtering rather than `TC` fallback.

## 6. DNSSEC Makes Replies Larger

DNSSEC adds cryptographic metadata to validate authenticity and integrity of DNS data, such as `DNSKEY`, `RRSIG`, `DS`, and `NSEC`/`NSEC3` records. Keys and signatures can make answers much larger than unsigned DNS responses.

Consequently, DNSSEC increases the chance that a reply exceeds the advertised UDP limit. EDNS(0) lets resolvers receive UDP replies above 512 bytes; if the reply still does not fit, the server can set `TC` and the resolver falls back to TCP.

DNSSEC and TCP solve two distinct problems:

- DNSSEC authenticates DNS data using signatures and a chain of trust.
- TCP provides stream transport with acknowledgments and retransmission.

TCP does not verify whether DNS data is authentic under DNSSEC. Conversely, DNSSEC does not replace transport selection or packet-loss handling.

## 7. Why Does IP Fragmentation Make UDP DNS Fragile?

If a DNS UDP response exceeds Path MTU, IP may fragment the packet. For the receiver to reconstruct the datagram, every fragment must arrive and reassemble cleanly. Losing or filtering even a single fragment prevents the entire UDP datagram from reaching the DNS resolver.

This creates a subtle failure mode: the server sent a response, yet the resolver never gets the DNS message to see `TC=1`. The resolver sees only a timeout or missing answer.

Network devices may drop IP fragments due to firewall rules or fragment filtering. Paths can also have lower MTUs because of VPNs, tunnels, or encapsulation. Advertising overly large EDNS payloads can therefore increase fragmentation risk.

Mitigations include:

- Advertising an EDNS UDP size suited to Path MTU, often a conservative value such as 1232 bytes on the public Internet.
- Supporting standard TCP fallback properly.
- Ensuring firewalls permit TCP/53 between resolvers and DNS servers.
- Using Path MTU Discovery and auditing tunnels/overlays when responses are large.
- Never assuming large UDP replies traverse the network safely just because the sender logged no error.

## 8. How Does DNS Over TCP Work?

DNS messages over TCP are framed by a 2-byte length prefix preceding each DNS message. That field encodes the length of the DNS message in bytes, excluding the two prefix bytes themselves.

```text
TCP byte stream
+--------------------+-----------------------------+
| Length (16 bit)    | DNS message (Length bytes)  |
+--------------------+-----------------------------+
| Length (16 bit)    | Next DNS message            |
+--------------------+-----------------------------+
```

Because TCP is a byte stream, the receiver cannot assume one `recv()` returns exactly one DNS message. It must read both prefix bytes, decode the length, and then read that exact byte count. A single read might return part of the prefix, part of the payload, or bytes spanning past the message end.

The DNS message length prefix is 16 bits, allowing a maximum DNS message length of 65,535 bytes over TCP. That differs from the classic 512-byte UDP limit.

TCP also allows reusing one connection across multiple queries, supporting pipelining and avoiding a TCP handshake per query. Resolvers and servers match responses to queries using DNS transaction IDs and connection state rather than assuming each `recv()` matches one answer.

## 9. When Does DNS Use TCP From the Start?

Not every DNS TCP connection is a fallback triggered by `TC`. Several scenarios use TCP directly or routinely:

### 9.1. Zone Transfer (AXFR)

AXFR transfers an entire DNS zone's contents from a primary/master server to a secondary/slave server. Zone data can be very large, spanning many records and requiring continuous transfer. AXFR uses TCP by design for long, reliable streaming—not merely because a UDP reply was truncated.

### 9.2. Incremental Zone Transfer (IXFR)

IXFR transfers only changes since a known serial number, usually cutting transfer volume compared to AXFR. IXFR commonly runs over TCP in zone synchronization operations, though the protocol permits UDP exchanges when messages fit and conditions allow; if a reply overflows, truncation/TCP fallback can apply. Do not equate IXFR with a strict TCP-only requirement in every scenario.

### 9.3. Resolvers Explicitly Configured for TCP

Administrators or libraries may configure resolvers to query over TCP to handle UDP-filtered environments, test fallback, or enforce network policy. Some systems also reuse TCP connections to reduce overhead across sequential queries.

### 9.4. Large Responses or Troubled UDP Paths

When a resolver anticipates large replies or has experienced UDP fragmentation/EDNS issues along a path, it may try TCP directly per policy. TCP can also be necessary when queries/responses or extensions produce messages beyond practical UDP limits.

## 10. TCP/53 Must Be Permitted, Not Just UDP/53

A classic misconfiguration is allowing only UDP/53 on firewalls because most routine DNS queries use UDP. Small queries continue to work, while truncated replies fail to fall back, zone transfers break, or TCP-configured resolvers fail.

In both directions as applicable, network policies must permit:

- UDP/53 for traditional DNS queries and responses.
- TCP/53 for fallback, zone transfers, and TCP-based DNS queries.

When opening firewalls, restrict sources and destinations according to resolver and DNS server architecture, especially for AXFR. Zone transfers must be protected via ACLs, TSIG, or proper authentication; never leave AXFR open to arbitrary public clients.

## 11. Comparing UDP and TCP in DNS

| Criterion | DNS over UDP | DNS over TCP |
|---|---|---|
| Default port | UDP/53 | TCP/53 |
| Setup | No connection handshake | Requires TCP handshake |
| Transfer unit | One DNS message in one UDP datagram | DNS messages framed in a byte stream with a 2-byte length prefix |
| Transport reliability | UDP has no ACK/retransmit; resolver manages timeouts/retries | TCP provides sequences, ACKs, retransmission, and ordered bytes |
| Size | 512 bytes classic DNS; EDNS(0) advertises larger payloads | 16-bit length prefix allows DNS messages up to 65,535 bytes |
| Overhead | Low for short, independent queries | Higher on connection open; amortized via connection reuse |
| Common uses | Small queries and replies | `TC` fallback, AXFR, explicit TCP configuration |
| Watchouts | Timeouts, fragmentation, EDNS, packet loss | TCP/53 firewalls, handshakes, connection management, stream framing |

TCP is not always slower than UDP, nor is UDP always better. For a single short query, UDP usually has lower latency by skipping the handshake. When carrying large replies, avoiding fragmentation, or transferring zone data, TCP can be more reliable and effective overall.

## 12. Distinguishing Classic DNS Over TCP From DoT, DoH, and DoQ

DNS over TCP port 53 sends DNS messages directly over TCP without TLS encryption or server authentication. Encrypted DNS protocols use different transports:

| Protocol | Common Transport | Common Port | Characteristics |
|---|---|---:|---|
| Classic DNS over UDP | UDP | 53 | Small queries, unencrypted transport |
| Classic DNS over TCP | TCP | 53 | Fallback, zone transfers, and TCP queries |
| DNS over TLS (DoT) | TLS over TCP | 853 | Encrypts the DNS channel between client and resolver |
| DNS over HTTPS (DoH) | HTTPS | 443 | Sends DNS inside HTTP; HTTP/2 or HTTP/3 depending on implementation |
| DNS over QUIC (DoQ) | QUIC over UDP | 853 | Sends DNS messages over QUIC with QUIC encryption and transport reliability |

DoT, DoH, and DoQ are not simply UDP DNS switched to TCP after `TC`. They are dedicated DNS transport protocols with their own security and framing. When diagnosing, identify the exact protocol and port rather than looking solely at UDP/53 or TCP/53.

## 13. Practicing With `dig`

`dig` lets you select transports to observe DNS behavior.

Standard query, defaulting to UDP where appropriate:

```bash
dig example.net A
```

Advertise a 1232-byte EDNS UDP payload and request DNSSEC records:

```bash
dig +dnssec +bufsize=1232 example.net DNSKEY
```

Force the query over TCP:

```bash
dig +tcp example.net DNSKEY
```

To observe a truncated response without automatically retrying over TCP, use `+ignore` with a small UDP buffer size in a test environment:

```bash
dig +dnssec +bufsize=512 +ignore example.net DNSKEY
```

`+ignore` tells `dig` not to retry automatically over TCP when receiving a truncated response, letting you inspect the `TC` flag in the output. Exact behavior and formatting depend on the BIND `dig` version. If the full server response fits under 512 bytes, the query will not trigger `TC`.

To verify TCP fallback, rerun the query with `+tcp` and compare response contents. In production environments, do not shrink buffer sizes arbitrarily without understanding the impact on resolvers and DNS traffic.

## 14. Practicing With `nslookup` on Windows

Windows `nslookup` can force TCP using the virtual circuit option:

```powershell
nslookup -vc example.net 1.1.1.1
```

In interactive mode, use:

```text
nslookup
server 1.1.1.1
set vc
example.net
```

`set vc` requests a virtual circuit (TCP) for queries. Without it, `nslookup` typically uses UDP where appropriate. Syntax and server selection may vary across Windows versions; check `nslookup help` or system documentation to confirm.

## 15. Observing Fallback in Wireshark

Capture DNS traffic between the resolver and server, then apply display filters:

```text
dns
udp.port == 53
tcp.port == 53
dns.flags.truncated == 1
```

A typical fallback sequence shows:

1. UDP query from an ephemeral source port to server port 53.
2. UDP response with `TC=1`.
3. TCP `SYN` to the same server port 53.
4. TCP three-way handshake completes.
5. DNS query resent inside the TCP stream.
6. Full DNS response returned over TCP.

For TCP, Wireshark typically reassembles the byte stream and decodes DNS using the length prefix. If the capture drops segments, you may see TCP reassembly warnings or incomplete DNS messages.

When you see repeated UDP queries without a TCP `SYN`, verify whether responses carry `TC`. If there is no response, suspect packet loss or a firewall timeout. If `TC` is present yet no TCP `SYN` appears, the resolver may not fall back, local policy may block TCP, or the capture may be watching the wrong interface or direction.

## 16. Capturing DNS With `tcpdump`

On Linux, capture both UDP and TCP port 53:

```bash
sudo tcpdump -nn -i any '(udp port 53 or tcp port 53)' -s 0 -w dns-transport.pcap
```

Quick live packet inspection:

```bash
sudo tcpdump -nn -vv '(udp port 53 or tcp port 53)'
```

To focus on one resolver, filter by source/destination host to reduce noise:

```bash
sudo tcpdump -nn -i any 'host 192.0.2.53 and (udp port 53 or tcp port 53)' -s 0 -w dns-resolver.pcap
```

Replace the example address with the DNS server under investigation. Capturing on a recursive resolver may miss traffic between a stub client and the resolver if they run on separate hosts or communicate via DoH/DoT.

## 17. Troubleshooting Workflow When UDP DNS Works but TCP Fails

Common symptom: small `A`/`AAAA` queries succeed, while DNSSEC queries or large responses time out.

1. **Identify query types:** compare small replies against `DNSKEY`, `TXT`, or queries returning many records.
2. **Check EDNS:** inspect the `OPT` record and advertised UDP payload size.
3. **Check `TC`:** determine whether the server returns a `TC=1` reply.
4. **Check TCP/53:** verify whether the resolver sends `SYN` and the server replies with `SYN-ACK`.
5. **Check bidirectional firewalls:** confirm TCP/53 is permitted between the resolver and the relevant authoritative/recursive servers.
6. **Check fragmentation:** check whether large UDP responses undergo IP fragmentation and whether all fragments arrive.
7. **Check the DNS server:** review logs, response limits, ACLs, and TCP listener support.
8. **Check the resolver:** verify fallback policy, timeouts, and server selection.
9. **Check zone transfers separately:** for AXFR, verify ACL/TSIG and TCP reachability between secondary and primary.
10. **Retest:** compare UDP queries, forced TCP queries, and response sizes under identical conditions.

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Small queries work, DNSSEC replies fail | Large UDP replies, `TC` fallback, or fragmentation | EDNS size, `TC` bit, and TCP/53 |
| `TC=1` observed, no TCP `SYN` | Resolver does not fall back or TCP is blocked before capture point | Resolver logs, local policy, and interface capture |
| Repeated TCP `SYN`, no `SYN-ACK` | Firewall, routing, or server not listening on TCP/53 | Dual-endpoint captures, ACLs, and listeners |
| TCP handshake succeeds, query gets no reply | DNS server, framing, timeout, or app policy | TCP stream, server logs, and DNS transaction ID |
| Large UDP reply vanishes completely without `TC` | IP fragmentation or packet drops | Dual-endpoint captures, IP fragments, and Path MTU |
| AXFR fails while `A` queries succeed | TCP/53 or zone transfer ACL/TSIG | Primary/secondary TCP reachability and transfer logs |
| TCP DNS works while UDP DNS times out | UDP/53 filtered or NAT/firewall mishandling | UDP ACLs, mappings, and request/response capture |

## 18. Common Misconceptions

- **“DNS always uses UDP.”** Traditional DNS supports both UDP and TCP; AXFR uses TCP, and resolvers normally fall back on `TC`.
- **“Every UDP timeout causes resolvers to switch to TCP.”** `TC` is an explicit truncation signal; timeouts can trigger retries or failover to another server per policy.
- **“EDNS(0) completely eliminates the need for TCP.”** Replies can still exceed UDP limits or run into Path MTU and firewall issues.
- **“`TC` means the server crashed or errored.”** `TC` simply indicates the reply was truncated so the client can fetch the full answer over a suitable transport.
- **“DNS over TCP needs no framing.”** DNS over TCP uses a 2-byte length prefix because TCP is a byte stream.
- **“TCP/53 only needs to be open for zone transfers.”** Resolvers need TCP/53 for fallback and regular TCP queries too.
- **“DNS over TCP is automatically encrypted.”** Classic DNS over TCP/53 has no TLS; DoT/DoH/DoQ are separate protocols.
- **“DNSSEC replaces TCP.”** DNSSEC authenticates data; TCP reliably transports large messages.
- **“All IXFR transfers strictly require TCP.”** IXFR commonly uses TCP operationally, yet can run over UDP where appropriate; AXFR is the case requiring TCP.
- **“Seeing a DNS reply in a capture means the resolver received it completely.”** IP fragmentation or TCP reassembly may be incomplete; verify datagrams/streams and resolver logs.

## 19. Key Takeaways

Traditional DNS usually starts on UDP/53 because typical queries are small and need no handshake. The classic UDP limit is 512 bytes; EDNS(0) lets clients advertise larger payloads, though Path MTU and IP fragmentation can still break large replies. When a server returns a reply with `TC=1`, the resolver usually resends the query over TCP/53 to receive complete data.

TCP is also used directly for AXFR, TCP-configured resolvers, and certain large responses. DNS over TCP uses a 2-byte length prefix to frame messages in a byte stream and can reuse connections. When troubleshooting, distinguish `TC` fallback from UDP timeouts, check EDNS size, fragmentation, TCP/53 firewalls, and resolver logs. Traditional TCP/53 is unencrypted; DoT, DoH, and DoQ are separate secure DNS protocols.
