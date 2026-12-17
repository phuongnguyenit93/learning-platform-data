# ping, traceroute, and the Limits of Inferring TCP/UDP Quality

`ping` and `traceroute` are foundational tools for observing reachability to an IP address and the path packets may have traversed. They are helpful when starting a network investigation, but their results do not by themselves prove a TCP or UDP service is healthy. `ping` typically measures ICMP Echo replies; `traceroute` infers hops by incrementing TTL (IPv4) or Hop Limit (IPv6). ICMP, TCP, and UDP traffic may be treated differently by firewalls, routers, QoS, or load balancers.

To evaluate an application, use `ping`/`traceroute` as background context, then test the actual transport, port, and application protocol. A successful ping does not prove a TCP port is open; a failed ping does not prove a server is unreachable. Likewise, an unresponsive hop in `traceroute` does not necessarily mean application packets are being dropped.

## 1. What does ping measure?

`ping` normally sends an ICMP Echo Request to a destination address and waits for an ICMP Echo Reply. It measures the elapsed time from sending the request to receiving the reply, usually displayed as round-trip time (RTT). It also counts how many requests received no reply within the timeout.

Example on Linux:

```bash
ping -c 5 198.51.100.20
```

Hypothetical output:

```text
5 packets transmitted, 5 received, 0% packet loss
rtt min/avg/max/mdev = 18.2/20.1/23.8/1.9 ms
```

Common fields:

- **transmitted/received:** number of Echo Requests sent and Echo Replies received.
- **packet loss:** percentage of requests that did not receive a reply within the tool's timeout window.
- **min/avg/max:** minimum, average, and maximum RTT among received replies.
- **mdev/stddev:** RTT variation metric as calculated by the tool.

RTT is round-trip time, not one-way latency. It includes both the forward and return paths, plus reply-processing time at the endpoint. You cannot divide RTT in half and treat the result as one-way latency unless you know both directions have equivalent delay.

## 2. ICMP Echo is not a TCP handshake

ICMP is an IP-layer control protocol, not TCP or UDP. `ping` does not open a TCP connection, does not inspect port listener state, and does not send application-formatted requests.

| ping result | What you can conclude | What you cannot yet conclude |
| --- | --- | --- |
| Ping succeeds | An ICMP Echo exchange path exists between the two endpoints at measurement time | TCP port is open, UDP service works, TLS succeeds, or the application is healthy |
| Ping fails | No Echo Reply was received under current timeout/configuration | The host is definitely down or all TCP/UDP traffic is blocked |
| Ping shows loss | ICMP Echo/Reply was lost, filtered, rate-limited, or the path has issues | The exact same loss rate affects application TCP/UDP traffic |
| High ping RTT | ICMP round-trip is currently slow | Application requests share the exact same latency or the server is slow to process |

A server may block ICMP Echo yet still serve HTTPS on TCP 443. Conversely, a server may respond normally to ping while the HTTPS service is stopped, the port is blocked by a firewall, or the TLS handshake is failing.

## 3. Why can ICMP be treated differently from application traffic?

Routers and firewalls can apply separate policies to ICMP. Some devices rate-limit router-generated ICMP messages, deprioritize control traffic, or block Echo Requests at network boundaries. That can cause ping or traceroute replies to drop while packets forwarded through the device pass normally.

Common causes:

- Host or network firewall blocks ICMP Echo Request/Reply.
- Router rate-limits ICMP Time Exceeded or Echo Reply.
- Router control plane is busy and processes ICMP replies slower than forwarding traffic.
- QoS classifies ICMP differently from TCP/UDP or the application uses a different DSCP.
- Forward/return path for ICMP differs from the application traffic path.
- Endpoint responds to ICMP, but the service process or listener is down.

Therefore, `ping` is a useful check of ICMP reachability, not a substitute for testing application transactions.

## 4. How do TTL and Hop Limit work?

In IPv4, the **Time To Live (TTL)** field is decremented by at least one when a packet is forwarded by a router. In IPv6, the corresponding field is **Hop Limit**. When the value reaches 0, the router discards the packet and typically sends an ICMP Time Exceeded message back to the source address, if policy permits.

TTL/Hop Limit prevents packets from looping endlessly in a network. Traceroute exploits this behavior by sending probes with progressively increasing TTL/Hop Limit values:

1. The first probe has TTL/Hop Limit = 1; the first-hop router decrements it to 0 and may return Time Exceeded.
2. The next probe uses value 2; the second hop may reply.
3. The tool keeps incrementing the value to discover subsequent hops.
4. When a probe reaches the destination, the final reply depends on the probe type and how the endpoint handles it.

```mermaid
sequenceDiagram
    participant C as Traceroute host
    participant R1 as Router hop 1
    participant R2 as Router hop 2
    participant D as Destination
    C->>R1: Probe TTL=1
    R1-->>C: ICMP Time Exceeded
    C->>R1: Probe TTL=2
    R1->>R2: Remaining TTL=1
    R2-->>C: ICMP Time Exceeded
    C->>R1: Probe TTL=3
    R1->>R2: Remaining TTL=2
    R2->>D: Remaining TTL=1
    D-->>C: Final reply per probe type
```

Traceroute does not require routers to expose their full routing tables. It only infers hops from replies received for those specific probes.

## 5. Traceroute probe types

Traceroute has multiple modes. They differ in the probe protocol and the reply used to recognize the destination:

| Probe type | General behavior | Limitations to remember |
| --- | --- | --- |
| UDP-based | Sends UDP probes with increasing TTL; destination may reply with ICMP Port Unreachable if no service listens on that port | Firewalls may block UDP or ICMP; probe ports do not represent real UDP applications |
| ICMP-based | Sends ICMP Echo or ICMP probes with increasing TTL | May be subject to ICMP policies differing from application traffic |
| TCP-based | Sends TCP SYN probes to a chosen port; TCP/ICMP replies identify the destination or hops | Closer to the TCP path to that port, yet still does not replace full connection/TLS/request checks |

On Linux, `traceroute` usually provides options to pick UDP, ICMP, or TCP depending on version/package. Read `traceroute --help` or the man page on your machine because syntax and defaults vary. Common examples:

```bash
# Default traceroute for installed build
traceroute -n 198.51.100.20

# Use ICMP probes
traceroute -I -n 198.51.100.20

# Use TCP SYN probes to HTTPS port
traceroute -T -p 443 -n 198.51.100.20
```

Not every OS supports the same flags. On Windows, `tracert` uses ICMP Echo Requests with increasing TTL; `pathping` adds time-based statistics. For IPv6, use `ping -6`/`ping6` and `traceroute6`/`traceroute -6` depending on platform.

## 6. Reading each hop in traceroute correctly

Each hop line typically shows the hop number, responding router address, and RTT for each probe. Illustrative example:

```text
 1  192.0.2.1       1.2 ms   1.0 ms   1.1 ms
 2  198.51.100.1    8.4 ms   8.1 ms   8.6 ms
 3  *               *        *        (no reply)
 4  203.0.113.9    18.5 ms  18.1 ms  18.8 ms
 5  198.51.100.20  20.0 ms  19.7 ms  20.3 ms
```

Hop 3 did not reply to probes, yet hop 4 and the destination still replied. That usually indicates hop 3 did not generate or allow traceroute replies; it does not prove forwarded packets through hop 3 were lost. A router can forward traffic normally while rate-limiting or filtering ICMP Time Exceeded.

The RTT at each hop is the time from the source to that hop and back to the source, not the incremental time spent traversing that router. If hop 2 shows 8 ms RTT and hop 4 shows 18 ms RTT, you cannot conclude hop 3 adds exactly 10 ms. Each router's ICMP reply may return along a different path and experience different queuing/control-plane delay.

If one hop shows high RTT while subsequent hops and the destination have consistently low RTT, that router may simply be slow to generate ICMP replies or deprioritize them. If RTT jumps starting at a point and stays elevated across all subsequent hops, that is a clue about path change or queuing, though it still needs confirmation with application traffic and packet captures.

## 7. An asterisk `*` does not mean packet loss

An asterisk `*` usually means no reply was received for that probe before the timeout. Possible reasons include:

- The router does not generate ICMP Time Exceeded for the probe.
- A firewall filters the probe or the ICMP reply.
- Control-plane rate limiting drops replies.
- The probe or reply was lost on the forward or return path.
- The router does not reply to that probe type.
- The destination does not return the response type traceroute expects.

If subsequent hops or the destination reply consistently, do not report a `*` hop as a traffic loss point. If all hops from a point onward fail to reply, there may be filtering or a broken path, though traceroute alone cannot identify the exact dropping device.

## 8. Asymmetric routing and the probe return path

Traceroute observes replies returning from routers/destinations back to the source. The return path may differ from the forward path the probe took to reach that hop. Hence, the displayed RTT reflects both directions plus reply-generation time.

In networks with multiple ISPs, ECMP, VPNs, or policy-based routing:

- ICMP probes may follow a different route than TCP traffic to the same address.
- TCP SYN probes to port 443 may hash to a different ECMP branch than UDP probes.
- Replies from a router may return via a different gateway.
- NAT or stateful firewalls may allow one direction while dropping the other.
- Routes may shift between runs due to ECMP, failover, or topology changes.

To analyze a specific application, pin as many variables as possible: destination address, source interface/address, protocol, and port. Use TCP traceroute to the application's exact port when you need a path closer to the TCP flow, while still verifying with real connections.

## 9. ECMP and path variation across probes

Routers using ECMP may select next hops based on a hash of the flow tuple. If traceroute varies source ports or other fields between probes, individual probes may traverse different branches. As a result, a single hop number can show multiple router addresses or fluctuating RTT.

Some tools keep flow fields constant (an approach commonly associated with Paris traceroute) to reduce probes hashing across different branches. However, keeping tuples constant does not guarantee every device along the path uses the same hash algorithm or that the topology remains static.

When hops change across runs:

1. Check whether the tool varies source port/flow identifiers between probes.
2. Try a flow-preserving mode if supported by the tool.
3. Compare multiple runs within the same time window.
4. Inspect routes/ECMP on routers if you have administrative access.
5. Do not rush to conclude a routing loop just because probe paths vary.

## 10. Ping with packet size and PMTU

`ping` normally sends small payloads. An application may send larger packets and encounter MTU/Path MTU Discovery issues even when default `ping` succeeds.

You can test different payload sizes or disallow fragmentation depending on the tool/OS. Example on Linux IPv4:

```bash
# Ping with 1200-byte ICMP payload
ping -s 1200 -c 3 198.51.100.20

# Attempt to set Don't Fragment (depends on ping/kernel version)
ping -M do -s 1472 -c 3 198.51.100.20
```

`1472` is a common example for IPv4 over a 1500 MTU with a 20-byte IPv4 header and 8-byte ICMP header; it is not suitable for every path. Tunnels/VPNs, IPv6, IP options, or extension headers change usable payload size. A large ICMP packet succeeding also does not prove UDP/TCP payloads of the same size will succeed, because policies and paths can differ.

`tracepath` on Linux can assist with Path MTU discovery using UDP- and ICMP-related mechanisms. PMTU troubleshooting also requires checking ICMP Fragmentation Needed (IPv4) or Packet Too Big (IPv6), since blocking those messages can cause a PMTU black hole.

## 11. Testing an actual TCP service

To find out whether a TCP port accepts connections, attempt a TCP connect to the exact address and port. On Linux/macOS, if netcat is available:

```bash
# Test TCP connect to HTTPS
nc -vz -w 3 198.51.100.20 443
```

A successful TCP connect only confirms the TCP handshake completed at the responding endpoint. It does not prove the TLS certificate is valid, the HTTP route works, or the backend processes requests correctly.

To test HTTPS at the application layer:

```bash
curl -v --connect-timeout 3 --max-time 10 https://example.com/
```

Or inspect the TLS handshake and certificate chain with OpenSSL:

```bash
openssl s_client -connect example.com:443 -servername example.com
```

On Windows PowerShell:

```powershell
Test-NetConnection example.com -Port 443 -InformationLevel Detailed
```

`TcpTestSucceeded` indicates whether the TCP connection test succeeded; it does not verify full HTTP semantics or application authentication.

## 12. Testing an actual UDP service

UDP has no handshake equivalent to TCP. A successful datagram send call only indicates the local stack accepted the data for transmission; it does not prove the datagram reached the server or the server processed it.

To test UDP, send a valid request in the application protocol and wait for the corresponding response. For example, test DNS with `dig`:

```bash
dig @198.51.100.53 example.com A +time=2 +tries=1
```

This command tests a DNS transaction against the specified server; results still depend on DNS transport, policy, recursion, and query content. If you need to distinguish UDP vs. TCP, specify transport explicitly using the tool's option, such as `+tcp` for TCP.

For custom UDP services, use a protocol-aware client with timeouts and request IDs. Server logs or captures on both ends help verify whether datagrams arrived and responses returned. `nc -u` sends datagrams, but without a protocol-level response, the result does not prove delivery.

## 13. Using MTR/pathping to observe over time

`mtr` combines traceroute and repeated pings to observe RTT/loss per hop over a time window. On Windows, `pathping` performs a similar analysis in its own way.

Linux example:

```bash
# MTR in report mode
mtr -r -c 50 198.51.100.20

# MTR using TCP probes to port 443 if supported by installed build
mtr -T -P 443 -r -c 50 198.51.100.20
```

Windows example:

```powershell
pathping -n 198.51.100.20
```

`mtr`/`pathping` are useful for spotting trends over time, but packet loss shown at an intermediate hop may simply reflect router control-plane reply rate limiting. If subsequent hops and the destination show no corresponding loss, do not treat loss at that hop as forwarding loss.

## 14. Interpretation table for common scenarios

| Result | Reasonable inference | Next check |
| --- | --- | --- |
| Ping fails, TCP 443 succeeds | ICMP may be blocked/rate-limited while TCP is allowed | Test the HTTPS application and ICMP policy |
| Ping succeeds, TCP 443 fails | Host answers ICMP, but port/service or TCP path has an issue | `nc -vz`, `Test-NetConnection`, firewall, and server listener |
| TCP connect succeeds, HTTPS fails | TCP path works, but TLS/HTTP/application has an error | `curl -v`, `openssl s_client`, server logs |
| UDP request times out, ping succeeds | ICMP reachability does not prove the UDP service works | Send valid UDP request, capture both ends, check NAT/firewall |
| Traceroute has `*` at one hop, destination replies | Hop does not return probes/ICMP; forwarding may still be fine | Compare subsequent hops, probe type, and device policy |
| One hop has high RTT, later hops are lower | Router may reply to ICMP slowly or rate-limit replies | Evaluate destination RTT and application traffic rather than one hop |
| Loss starts at one hop and continues to destination | There may be path loss from that segment onward | Repeat tests, probe same flow, and capture at both ends |
| UDP traceroute differs from TCP traceroute | Policy/ECMP may handle the two traffic types differently | Check the application's exact port/protocol and routing policy |

## 15. Systematic diagnostic workflow

1. Pinpoint the exact symptom: host unreachable, TCP connect failure, UDP request timeout, TLS failure, or slow application response.
2. Run `ping` with enough samples to observe RTT/loss; record source interface/address if the host has multiple outbound paths.
3. Run `traceroute` to the same address; try ICMP and TCP probes to the application port if supported.
4. Read `*` as "no probe reply received", not automatically as lost application packets.
5. Test the actual transport: TCP connect to the real port; UDP using a valid service request and expected reply.
6. If MTU is suspected, test controlled payload sizes and check PMTU/ICMP errors.
7. If asymmetric routing or ECMP is suspected, capture on both ends, keep flow tuples constant, and check routes in both directions.
8. Compare network RTT against TLS/HTTP/DNS/application latency and server-side logs.
9. Repeat measurements over time and from multiple vantage points; record timestamps, source, destination, protocol, port, and tool options.

## 16. Points to remember

- `ping` typically measures ICMP Echo RTT/loss, not TCP ports or UDP application transactions.
- A successful ping does not prove a service is healthy; a failed ping does not prove a host or all transports are unreachable.
- `traceroute` uses increasing IPv4 TTL or IPv6 Hop Limit to infer hops from Time Exceeded replies.
- `traceroute` can use UDP, ICMP, or TCP probes; results depend on probe type and network policies.
- Each hop's RTT is round-trip from source to that hop and back, not that router's standalone latency.
- An asterisk `*` means no probe reply was received; the router may still forward traffic normally.
- ECMP, asymmetric routing, firewalls, and ICMP rate limiting can cause `traceroute` outputs to differ between runs.
- Small ping packets do not rule out MTU/PMTU issues for larger traffic.
- Test TCP by connecting to the exact port; test UDP with protocol-valid request/response exchanges.
- Combine `ping`, `traceroute`/`mtr`, packet captures, transport-specific tests, and application logs before drawing conclusions about TCP/UDP quality.
