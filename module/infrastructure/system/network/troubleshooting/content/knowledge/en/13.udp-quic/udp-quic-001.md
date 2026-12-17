# Distinguishing No UDP Response from a Definitely Open or Closed Port

An engineer sends a UDP packet to a server and receives no response. Someone concludes “the port is closed”; someone else claims “there is no rejection packet, so the port is open.” **Both conclusions go beyond the evidence.** UDP has no handshake equivalent to TCP SYN → SYN-ACK → ACK, so a successfully sent datagram only proves that the operating system accepted the send operation; it does not prove the packet reached the destination, does not prove a program is listening, and does not prove the destination will reply.

This lesson belongs to the **UDP and QUIC** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to practice a workflow for identifying symptoms and blast radius, collecting logs/packet captures, checking IP, routing, UDP, and ICMP, and comparing with TCP, TLS, and HTTP when needed. Every conclusion about port state must be tied to **the exact protocol, address, port, payload, timestamp, and observation point**, avoiding guesswork changes to firewalls or applications.

The addresses `192.0.2.53`, `198.51.100.20`, `203.0.113.10`, and `.test` domain names are **illustrative documentation addresses/names**. Commands only have experimental meaning when replaced with addresses from a lab environment or systems you are authorized to test. Outputs in this lesson are constructed for learning, not live measurements.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **no UDP response** is not equivalent to “port open” or “port closed.”
2. Distinguish a valid UDP application response, **ICMP Destination Unreachable: Port Unreachable**, other ICMP unreachable messages, and timeouts.
3. Understand the difference between a **bound UDP socket** on a host, a **network-reachable port**, and an **application service actually responding**.
4. Choose probes with valid payloads for DNS/QUIC instead of sending random bytes and inferring port status.
5. Use `dig`, `tcpdump`, Wireshark, `ss`, `Get-NetUDPEndpoint`, and appropriate QUIC tests to gather evidence across multiple hops.
6. Correctly interpret statuses such as `open|filtered` from UDP scanning tools, the limits of TCP port tests, and the difference between QUIC/UDP 443 and HTTPS/TCP 443.
7. Write conclusions with stated confidence levels and a verification plan using controls, logs, and captures before intervening.

## 2. UDP Does Not Have a Port-Confirming Handshake Like TCP

### 2.1. Where Does a UDP Datagram Go?

UDP is a **connectionless** transport protocol in the sense that it does not use a TCP handshake to establish a session between two endpoints. A UDP header contains source port, destination port, length, and checksum; application data resides in the payload. When an application sends a datagram, the operating system can pass it through routing, firewalls, NAT, and network devices toward the destination.

```text
Client 10.10.20.25:53001                  Server 198.51.100.20:4444
          |                                          |
          | UDP: source=53001, dest=4444, payload   |
          |----------------------------------------->|
          |                                          |
          |                   May return UDP response|
          |<-----------------------------------------|
          |                                          |
   Or no response for many reasons
```

An application may **intentionally not reply** to an invalid payload, unauthenticated packet, malformed request, or dropped datagram. The port may still have a listener. Conversely, a program may receive UDP but fail during processing, causing the client to time out even though the transport path to the port is open.

**Sending UDP without an immediate error** from `sendto` or `UdpClient.Send` only confirms that the send operation was accepted by the OS at that moment; it is not confirmation of end-to-end delivery. Some OSes report asynchronous errors from ICMP on a subsequent socket operation, or do not report errors to the application depending on the socket and platform.

### 2.2. Compared to TCP, What Constitutes a Strong Signal?

| Probe Type | When There Is a Response | When There Is No Response |
|---|---|---|
| TCP SYN to an open and permitted port | Usually receives SYN-ACK; evidence that an endpoint/middlebox replied to the TCP handshake | SYN may be dropped or SYN-ACK lost; timeout does not prove the port is closed |
| TCP SYN to a non-listening port that responds | Usually receives a matching RST | Absence of RST does not prove the port is open |
| Well-formed UDP query | May receive a **protocol UDP response**, proving an application/endpoint processed enough to reply | Insufficient to classify the port; may be silent per protocol or policy |
| UDP to a port with no listener | A host may send **ICMP Port Unreachable** | ICMP may be blocked/rate-limited; silence does not prove the port is open |
| Valid QUIC Initial to a QUIC endpoint | May receive QUIC Initial/Retry/Version Negotiation depending on the case | No response has many causes, both valid and erroneous |

When troubleshooting, the first thing to know is not “is the port open or closed?”, but **whether the probe type matches the protocol expected by the destination host, and what response is actually observed and where.**

### 2.3. “Open UDP Port” Has at Least Three Meanings

- **Open at the socket:** the operating system has a UDP endpoint bound to a local IP/port, for example a server program listening/binding on `0.0.0.0:5353`. This is host-level evidence on the server; it does not prove a client from another network can reach it.
- **Network path to the port:** the client packet reaches the right interface/server and is not dropped by policy/routing. This evidence can be collected via capture on the server, though it does not yet prove the app received or replied.
- **Application functioning:** a valid payload reaches the right endpoint, the app processes it and returns a result per contract, and the client receives the result. This level is closest to the user's goal.

The labels `open`, `closed`, and `filtered` from port scanning tools have **observational meaning specific to the probe type**, not an absolute snapshot of state across every network and every point in time. A firewall may return ICMP unreachable when blocking a port that actually has a listener; NAT/proxies may reply on behalf of an endpoint.

## 3. Types of Responses and Diagnostic Meaning

### 3.1. Valid UDP Response

For request/response protocols, a valid UDP response with a matching transaction ID or identifier, from the expected source, and with proper protocol content is good evidence that **the round-trip path and an application-processing component** were working at the time of the test.

Example: a client queries a DNS resolver over UDP/53 and receives a DNS response with a matching transaction ID/question. However, that response could still be returned by a **DNS cache/forwarder**, which does not prove the upstream authoritative servers are all healthy. A DNS `SERVFAIL` response proves the resolver replied over UDP, yet resolution still failed at the DNS layer.

A UDP application may deliberately remain silent on malformed payloads; therefore, **sending the text `hello` to UDP/53 and seeing no reply** is not a valid test to classify a DNS service.

### 3.2. ICMP Port Unreachable: A Conditional Signal About the Port

When a UDP datagram reaches a host with no matching socket receiving on the destination port, the host can often emit an ICMP error:

- **IPv4:** ICMP Destination Unreachable (**Type 3, Code 3** – Port Unreachable).
- **IPv6:** ICMPv6 Destination Unreachable (**Type 1, Code 4** – Port Unreachable).

```text
Client                          Target Host
  | UDP dst 4444 ----------------> |
  |                                | No matching UDP listener
  | <--------- ICMP Port Unreachable
```

This is **stronger evidence than a timeout** that no endpoint received the datagram under the measurement conditions, provided the ICMP was generated by the **actual destination host** and embeds an original header matching the probe.

However, caution is required:

- **A firewall/router** can also return ICMP unreachable or a policy reject, so the source IP, embedded original packet, and capture location must be verified.
- A listener might be bound to a different IP/interface, inside another VRF/namespace/container, or an ACL might allow only a subset of sources.
- State can change after the time of measurement.
- The ICMP response may have its address rewritten by NAT, be rate-limited, filtered, or generated by a middlebox.

State it as: **“Received ICMP Port Unreachable matching the probe at time X; need to verify the generating device and policy to conclude about the listener/port at the destination.”** Do not claim “UDP port 4444 is permanently closed” from a single packet.

### 3.3. Other ICMP Unreachable Messages Do Not Mean “Port Closed”

| Response | Suggested Meaning | Must Not Be Equated With |
|---|---|---|
| IPv4 Type 3 Code 3 / IPv6 Type 1 Code 4 | Port unreachable | Every UDP port being closed from all sources |
| Network/Host Unreachable | Network path or host unreachable according to the reporting device | No UDP application listener |
| Administratively Prohibited | Policy is blocking a flow as reported by a device | Physical port or UDP socket definitely closed |
| IPv4 Fragmentation Needed / IPv6 Packet Too Big | PMTU/path cannot carry a packet of that size | UDP port not open |
| TTL Exceeded / Hop Limit Exceeded | Packet exhausted its hop limit in transit | Destination port closed |
| No ICMP or UDP reply | No matching response observed within the wait window | Definitive proof that the port is open or closed |

ICMP can be rate-limited on hosts/routers, blocked by policy, or omitted under certain conditions. For UDP broadcast, multicast, or invalid packets, ICMP response behavior can differ from ordinary unicast. Hence, **silence is an unclassifiable result without additional evidence**.

## 4. Where Can “No Response” Come From?

A UDP test has at least two directions to check:

```text
Client --> NIC --> switch/VLAN --> gateway --> firewall/NAT
          --> network --> server UDP socket / application
          <-- server reply / ICMP error
          <-- return path, NAT state, firewall policy
Client <--
```

Competing hypotheses that can all produce a timeout:

1. The client did not send the datagram due to routing/interface/permissions or misusing the test tool.
2. The datagram was sent to the wrong IP, wrong UDP port, wrong IPv4/IPv6 family, or wrong proxy/VPN path.
3. A firewall blocked the **outbound direction** without generating ICMP.
4. The path to the server is broken, or routing/ECMP fails only for certain tuples.
5. The server received the packet but has **no listener**, while ICMP Port Unreachable is filtered or rate-limited.
6. The server has a listener, but the **application intentionally does not reply** to an invalid or unauthorized payload.
7. The server sent a response, but the **return path** is broken, NAT timed out, stateful policy dropped it, or routing is asymmetric.
8. A large datagram was fragmented and a fragment was lost; the response could not be reassembled.
9. The application is processing too slowly, overloaded, or experiencing queuing/drops at the NIC/socket/kernel.
10. The capture/tool monitored the wrong interface, filtered on the wrong post-NAT tuple, or captured only one direction, so **there was a response but it was not seen**.

Therefore, from `no response` you must shift to asking **“How far did the packet get, which device received/failed to forward it, what did the application do, and was there a response on the return path?”**

## 5. Concepts to Standardize Before Measuring

### 5.1. Identifying a Flow by 5-Tuple and Payload

| Field | UDP DNS Example | Why It Is Needed |
|---|---|---|
| Source IP | `10.10.20.25` | ACL/NAT/policy per source network |
| Source Port | `53001` | NAT mapping, correlating the response |
| Destination IP | `192.0.2.53` | Must be the actual target resolver |
| Destination Port | `53/UDP` | `53/TCP` is a different transport service |
| Protocol | UDP (IP protocol 17) | Avoid confusing with TCP/53 or TCP/443 |
| Payload/transaction ID | DNS query ID and QNAME/QTYPE | Server may only respond to valid requests |
| Timestamp | ISO 8601 with timezone | Correlating captures and firewall logs |

For QUIC, record the **UDP 5-tuple**, QUIC version, **Destination Connection ID / Source Connection ID** (when readable), and packet type. QUIC supports connection IDs to manage connections, especially when IP addresses/ports change; changing the 5-tuple **does not necessarily** create a new QUIC connection. Conversely, network devices/firewalls may inspect only the UDP 5-tuple and expire state per port.

### 5.2. Meaningful Controls

- **Same client, same server, UDP probes with different payloads:** A protocol-valid payload may receive a response while a random payload is dropped.
- **Same valid payload, different client/VLAN/VPN:** Helps isolate differing policies or paths.
- **Same client, UDP and TCP for the same service when supported:** For example, DNS uses both UDP/53 and TCP/53; TCP success does not prove UDP is healthy.
- **Same UDP IP/port at different times:** Distinguishes transient errors from persistent errors, assuming server/policy are unchanged.
- **IPv4 vs. IPv6:** Listeners and firewall policies may differ.
- **QUIC HTTP/3 vs. HTTP/2 over TCP:** Useful for separating UDP/443 and TCP/443 flows, though the two modes may hit different endpoints/LBs or application policies.

Do not take a single-packet sample as a long-term packet loss rate. If measurements generate many requests, rate-limit the traffic and only target authorized systems/destinations.

## 6. Linux Tools: Verifying Source Address, Route, and UDP Sockets

### 6.1. Route and NIC State Before Testing

```bash
# View active IPs/interfaces
ip -br addr

# Expected route and source IP to the simulated destination IP
ip route get 192.0.2.53

# For IPv6 (if an IPv6 path exists in the lab)
ip -6 route
ip -6 neigh
```

`ip route get` shows the **expected route selection** in the current context; it does not prove a packet reached the resolver or application. Linux may use VRFs, policy routing, network namespaces, containers, or VPNs, making the app's path differ from the host's. If the application runs in a container, check the **exact network namespace** and the actual source IP where the packet exits the node.

### 6.2. Inspecting UDP Listeners on a Linux Server

```bash
# Bound UDP sockets, read-only
ss -lun

# If permitted to view processes using the ports
ss -lunp

# Example: only local sockets using port 4444
ss -lun 'sport = :4444'
```

A UDP socket showing `UNCONN` in `ss` output **does not mean the port is “not open”**: UDP typically has no `ESTABLISHED` state in the traditional TCP sense, and `UNCONN` is the state of a socket not connected to a specific peer.

Read the **local address**: a socket bound to `127.0.0.1:4444` will not automatically receive datagrams sent to the server's Ethernet IP. Binding to `0.0.0.0:4444` can listen on IPv4 interfaces in that namespace, subject to firewalls, policies, socket configuration, and application handling. An IPv6 socket `[::]:4444` may behave as dual-stack or IPv6-only depending on OS/configuration.

**A socket shown in `ss` is host-level evidence**; it does not prove a client on another VLAN is allowed to reach it. Conversely, not seeing a socket in the host namespace does not prove there is no UDP endpoint inside a container/NAT/sidecar in another namespace.

## 7. Testing UDP with Valid Data: DNS as an Easily Verifiable Example

Classic DNS has a clear request/response standard, making it useful as a UDP diagnostic example. In a lab with resolver `192.0.2.53` and a configured zone `lab.test`:

```bash
# Query DNS over UDP/53: dig usually uses UDP by default
dig @192.0.2.53 app.lab.test A +time=2 +tries=1 +comments +stats

# Same resolver, same QNAME/QTYPE, forced over TCP for comparison
dig +tcp @192.0.2.53 app.lab.test A +time=2 +tries=1 +comments +stats

# Test large/EDNS responses if DNSSEC is present in the lab
dig @192.0.2.53 signed.lab.test DNSKEY +dnssec +bufsize=1232
```

### 7.1. Three Outcomes to Separate

| UDP DNS Outcome | Correct Interpretation | Next Step |
|---|---|---|
| Receive `NOERROR` and valid answer | The round-trip UDP path to the responder worked in this test, and DNS returned an answer | Verify answer contents and confirm the application uses the same resolver |
| Receive `SERVFAIL` / `REFUSED` / `NXDOMAIN` | **There is a DNS reply** even though resolution/name/policy may have failed | Check DNS RCODE/view/DNSSEC/upstream; do not call it a UDP timeout |
| `connection timed out; no servers could be reached` | No valid answer received within the tool's timeout | Capture query/response, ICMP, routing, ACLs, resolver, and return path |

A UDP DNS reply does not say “all UDP ports are open” and does not say “TCP/53 is also open.” `dig +tcp` can succeed when UDP/53 is blocked, and conversely UDP can reply while TCP/53 is not permitted.

### 7.2. Do Not Confuse DNS Truncated with a Closed UDP Port

For large responses, a DNS server may send a UDP response with the **TC=1** (truncated) flag set, prompting the client to retry over **TCP/53**. This is a valid UDP response indicating the DNS message length limit; **it is not a closed UDP port**. Some versions of `dig` automatically retry over TCP and ultimately print the TCP answer; a packet capture reveals the protocol switch.

If a UDP response is IP-fragmented and a fragment is missing, the client may **time out without receiving TC=1**. To distinguish this, inspect captures at server egress and client ingress, datagram size, EDNS(0), PMTU, relevant ICMP, and TCP fallback. Do not arbitrarily increase the EDNS buffer as a way to “open the UDP port.”

## 8. Why Sending Arbitrary UDP with netcat Easily Misleads

Some `nc`/`netcat` implementations provide a `-u` mode:

```bash
# Use only in a lab with a self-hosted UDP echo/service authorized for testing
# Specific nc flags vary across OpenBSD, GNU, BusyBox, Ncat, etc.
printf 'test\n' | nc -u -w 2 198.51.100.20 4444
```

**Not receiving the text “test” back says nothing about whether the port is open or closed.** The server may not be an echo server or may drop unmatched payloads. The fact that `nc -u` exits with code 0, or `-z -u` reports success, **does not necessarily** mean a program is listening: many netcat builds cannot confirm UDP connectivity from a test with no response.

To test a UDP application with a clear request/response contract, use a **protocol-appropriate client** (a DNS client for DNS, a QUIC/HTTP3 client for QUIC), capturing the application response alongside packet captures on client/server. Only use a custom UDP echo server in a lab when the endpoint is designed to echo payloads and is authorized to run.

### 8.1. What Does `open|filtered` Mean in a UDP Port Scan?

Some scanning tools, such as Nmap during a UDP scan, display states like `open`, `closed`, `filtered`, and **`open|filtered`**. The `open|filtered` label indicates that **the tool cannot distinguish between an open port whose application stays silent and a port/packet being filtered/dropped by a device**, based on the probe outcome and ICMP received.

This is **not** a label proving “the port is half open,” nor a 50% probability. A valid UDP response can support a stronger classification; an ICMP Port Unreachable matching the probe can lead to a `closed` state under the scan's methodology. Firewalls and ICMP rate limits still affect the conclusion.

Syntax example in an **authorized lab**, not for scanning out-of-scope systems:

```bash
# Only a single host and a single UDP port in an authorized test lab
nmap -sU -Pn -p 4444 198.51.100.20
```

`-Pn` skips host discovery before scanning and **does not** improve certainty about the UDP port's state. Without scanning authorization, prioritize endpoint logs, socket/capture inspection, and authorized functional tests; do not automatically scan entire port/IP ranges.

## 9. Taking Packet Captures: Stronger Evidence Than Exit Codes

### 9.1. On a Linux Client

```bash
# Capture UDP packets to/from the exact endpoint and related ICMP;
# must select the right interface and have capture permissions
sudo tcpdump -ni eth0 -tttt \
  '(host 198.51.100.20 and udp port 4444) or icmp or icmp6'

# Traditional DNS: UDP/53, TCP/53, and ICMP
sudo tcpdump -ni eth0 -tttt \
  '(host 192.0.2.53 and (udp port 53 or tcp port 53)) or icmp or icmp6'
```

`tcpdump` shows packets **observed at the capture point**, without guaranteeing they actually left the NIC under TX offload or arrived at the NIC under RX offload. Wrong interfaces, VLANs/tunnels, namespaces, SPAN direction, or filters can hide packets in the capture even when traffic took another path. When IP fragmentation is suspected, a `udp port X` filter can miss **non-initial fragments** because those fragments lack a UDP header; capture more broadly at the IP layer by address/protocol and analyze fragments at both ends.

### 9.2. Suggested Wireshark Display Filters

```text
udp
udp.port == 4444
ip.addr == 198.51.100.20 && udp.port == 4444
icmp.type == 3 && icmp.code == 3
icmpv6.type == 1 && icmpv6.code == 4
quic
udp.port == 443
```

The tool usually decodes ICMP and displays the **quoted original UDP packet header embedded inside the ICMP error**, which is crucial for matching Port Unreachable to the exact datagram. For ICMPv6 and IPv4, verify type/code according to the IP version. In practice, filter names/versions may differ; inspect packet details directly if a display filter yields nothing.

### 9.3. Observing the Same Flow at Multiple Points

```text
Client                  Firewall/NAT                  UDP Server
  | UDP query ---------------->|                          |
  |                            |---- UDP query ---------->|
  |                            |<--- UDP response --------|
  | <--- UDP response ---------|                          |
```

To pinpoint where the failure occurs, compare sequentially:

1. Did client egress emit the UDP datagram with the right tuple/payload?
2. Did firewall ingress receive the packet and which rule applied?
3. Did firewall egress forward the packet (post-NAT) to the server?
4. Did server ingress receive it and did the application/socket process it?
5. Did server egress emit UDP/ICMP?
6. Did the response traverse the return path, NAT state, and reach the client?

A client capture showing **no response** may be caused by the reply being lost downstream of the server. If the server capture shows the request arriving with no reply, check **protocol semantics, app logs, socket receive queue, host ACLs, and resources** before replacing a router. If the server did send a response, look for it at intermediate hops along the return path.

**Synchronize timestamps** across client/server/firewall; when NAT alters the tuple, use session IDs, translation logs, protocol fields, and timestamps to correlate rather than filtering on a single source port everywhere.

## 10. Windows: Inspecting UDP Endpoints and Avoiding Misuse of TCP Tests

### 10.1. A Bound UDP Endpoint Does Not Mean the Network Path Is Open

On a Windows server (PowerShell), use read-only observation commands:

```powershell
# UDP sockets and process IDs on the local host
Get-NetUDPEndpoint |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Check an example port 4444 on the server itself
Get-NetUDPEndpoint -LocalPort 4444

Get-NetIPConfiguration
Get-NetRoute
```

`Get-NetUDPEndpoint` shows sockets registered by the OS, but does not prove packets from another network can reach them or that the application will answer arbitrary payloads. Check local addresses, firewall profiles, processes, containers/VMs, and the actual protocol. Not finding an endpoint in the host namespace does not rule out an endpoint inside a virtualization layer or separate proxy.

### 10.2. Test-NetConnection -Port Tests TCP, Not UDP

```powershell
# TCP/443, NOT UDP/443
Test-NetConnection -ComputerName 198.51.100.20 -Port 443

# TCP/53, NOT a UDP DNS test
Test-NetConnection -ComputerName 192.0.2.53 -Port 53

# Test actual DNS through the chosen resolver
Resolve-DnsName -Name app.lab.test -Type A -Server 192.0.2.53

# Contrast with a DNS query over TCP if the cmdlet supports it
Resolve-DnsName -Name app.lab.test -Type A -Server 192.0.2.53 -TcpOnly
```

`TcpTestSucceeded=True` only indicates that a TCP handshake test to the endpoint on that port succeeded; **it does not confirm UDP on the same port number**. HTTP/3 uses QUIC/UDP 443, distinct from HTTP/2/TCP 443. If TCP works and UDP times out, that alone is insufficient to say a firewall blocks UDP: the server might not support QUIC or the test payload might be wrong.

Wireshark/Npcap, Packet Monitor (`pktmon`), or `netsh trace` can capture UDP/ICMP on Windows if authorized. Some operations produce trace files containing private information and require administrator privileges. Select the right NIC/VPN interface, limit duration/size, preserve timestamps, and correlate with firewall/server logs.

## 11. QUIC Is a UDP Protocol With Its Own Handshake, Not UDP Echo

### 11.1. At Which Layer Do QUIC and HTTP/3 Operate?

**QUIC** is a transport protocol over UDP with connection establishment, integrated **TLS 1.3** encryption, stream multiplexing, and packet loss detection/recovery. **HTTP/3** runs over QUIC; HTTP/1.1 and HTTP/2 typically run over TCP/TLS. QUIC does not have a TCP-style three-packet `SYN, SYN-ACK, ACK`.

```text
HTTPS over HTTP/2                  HTTPS over HTTP/3
  TCP handshake                     UDP datagrams
        |                                 |
  TLS handshake                   QUIC Initial/Handshake
        |                         (integrated TLS 1.3)
    HTTP/2                              |
                                      HTTP/3
```

The same hostname may resolve to TCP/443 and UDP/443, but the two transports may be served by different listeners, proxies, LBs, or firewall policies. Browsers can use **Alt-Svc** or **HTTPS/SVCB** DNS records to discover HTTP/3 and may fall back to HTTP/2/TCP. Therefore, a webpage loading does not prove HTTP/3 worked.

### 11.2. A QUIC Initial Is Not a Random UDP Payload

```text
QUIC Client                              QUIC Server
    |                                         |
    | UDP: QUIC Initial (TLS ClientHello) --> |
    |                                         |
    | <-- QUIC Initial/Handshake, or Retry    |
    |                                         |
    | --> QUIC Handshake/ACK ...              |
    | <======== 1-RTT / HTTP/3 =============> |
```

Real flows can coalesce multiple QUIC packets into one UDP datagram, send additional flights, or use Retry/Version Negotiation. A QUIC listener can **drop invalid packets** that lack a properly formatted QUIC Initial, version, token, or context, so it will not reply to the string `hello` sent to UDP/443.

In **QUIC v1**, a UDP datagram carrying a **client Initial** must have a **UDP payload of at least 1200 bytes** (using padding when needed). This is neither the IP MTU nor the Ethernet frame size; nor are all QUIC UDP datagrams 1200 bytes long. A VPN network that handles large UDP packets poorly can cause QUIC Initial to fail even though small DNS A queries over UDP/53 succeed.

### 11.3. How Far Do QUIC Responses Take the Diagnosis?

| Response | What Can Be Stated | What Cannot Yet Be Stated |
|---|---|---|
| QUIC Initial/Handshake from endpoint | A QUIC-processing component exists and is exchanging part of the handshake | Business HTTP/3 request definitely succeeded |
| **Retry** | Endpoint is asking the client for a token/address validation before proceeding | TLS/QUIC connection has completed |
| **Version Negotiation** | Responding component indicates incompatibility with incoming packet version | Server accepted a valid QUIC session |
| QUIC CONNECTION_CLOSE (readable) | Connection terminated with a transport/app reason code | Definite physical/firewall cause |
| ICMP Port Unreachable matching UDP/443 | Reporting device rejected/had no matching listener under test conditions | All clients are unable to use QUIC |
| No response at all | Client received no matching response before timeout | Port is definitely open or definitely closed |

QUIC supports **stateless reset** in certain situations where connection state no longer exists; the packet can be hard to distinguish without the matching reset token. Do not label a packet as a stateless reset solely because a UDP packet contains random-looking data.

### 11.4. Anti-Amplification, Tokens, and Connection Migration

Before validating an address, QUIC limits how many bytes a server can send—generally no more than **three times the number of bytes received from the unvalidated address** under the anti-amplification mechanism. If the server lacks enough data or has not validated the client, it may temporarily **stop sending packets** even though the QUIC socket exists. Retry, rate limiting, and anti-DDoS policies also affect responses.

QUIC uses **connection IDs** to manage connections when source IP/port changes, such as NAT rebinding or Wi-Fi roaming. A QUIC connection can continue across a new 5-tuple; filtering on a single fixed UDP source port can make a capture appear as though traffic vanished. Check connection IDs, path validation, and client/server logs rather than assuming a source port change starts a new connection.

Most QUIC traffic after the handshake is encrypted; captures typically show the IP/UDP tuple, QUIC long-header fields when present, and packet sizes/timestamps. Some QUIC v1 Initial packets can be decrypted using keys derived per specification, but **full HTTP/3/TLS contents are not readable by default**. Use QUIC endpoint logs or qlog (if supported) to distinguish packet loss, TLS alerts, and application errors.

## 12. Testing HTTP/3 With a Real Client, Avoiding Misleading Fallbacks

### 12.1. curl Supports HTTP/3 Depending on Build

```bash
# Check features/protocols of available curl
curl -V

# Use only on a lab endpoint with HTTP/3 and a supporting curl build
curl --http3-only -v --connect-timeout 5 --max-time 15 \
  https://app.lab.test/health

# Contrast with HTTP/2/TCP if server and curl support it
curl --http2 -v --connect-timeout 5 --max-time 15 \
  https://app.lab.test/health
```

`--http3-only` mandates HTTP/3 instead of silently falling back to HTTP/2; if the current curl build does not support the option/HTTP3, record it as **tool does not meet requirements**, and do not treat a tool error as a UDP timeout. With `--http3` (without `-only`), some builds may fall back to TCP; always inspect the negotiated protocol in the output.

When using an HTTPS hostname, verify the actual destination IP, SNI, proxy, VPN, and IPv4/IPv6 selection mechanisms. TCP and UDP/443 may reach different backends behind a load balancer; testing both remains a **transport control**, not necessarily two requests hitting the same backend host.

### 12.2. Separating UDP Path Issues from QUIC Handshake Issues

| Evidence-Backed Observation | Next Investigation Direction |
|---|---|
| Client emits Initial, server does not receive | Route/ACL/NAT, MTU/VPN, capture interface, and outbound direction |
| Server receives Initial but does not reply | Payload/version/token, rate limiting, QUIC config, server logs |
| Server emits Retry/Initial, client does not receive | Return path, stateful firewall, NAT mapping, asymmetric routing |
| Both sides exchange QUIC but handshake does not complete | TLS/QUIC version, transport parameters, ALPN, certificate, and QUIC logs |
| QUIC completes, HTTP/3 returns 403/503 | Auth, WAF, reverse proxy/backend, or business logic |
| HTTP/2/TCP works, HTTP/3/UDP times out | UDP policy/path or QUIC endpoint; do not conclude firewall block without logs |
| HTTP/3 works, TCP/443 times out | TCP listener/firewall/routing may differ; do not blame UDP ports |

Tests should be run in the same time window and against the same destination IP when possible. Avoid disabling QUIC organization-wide or opening UDP/443 automatically before having evidence and change approval.

## 13. Large UDP Packets, MTU, and QUIC Over VPN

A network path may carry small DNS UDP packets while dropping large UDP datagrams due to **PMTU, IP fragmentation, VPN tunnel overhead, or firewall fragment handling**. Over IPv4, packets may be fragmented where permitted; IPv6 intermediate routers do not fragment, relying on ICMPv6 Packet Too Big and PMTUD.

**Controlled verification steps:**

1. Lock down source, endpoint, protocol/version, and observed UDP datagram size.
2. Compare captures at client VPN egress, VPN gateway, and server ingress; are there fragments, ICMP Packet Too Big, or fragmentation-needed messages?
3. Check return path and NAT/session state before blaming MTU.
4. Compare against the same endpoint outside the VPN, using the same QUIC tool and close in time.
5. Check the system's MTU/PMTU design docs, tunnels, and ICMP handling policy; only propose approved changes.

**Do not conclude “VPN MTU is definitely wrong” merely because small DNS UDP/53 succeeds while QUIC UDP/443 does not respond.** Different ports, endpoints, and policies could explain the situation. If TCP/443 works, that also does not prove all large UDP packets will pass.

## 14. Practice Scenario A: UDP Does Not Reply Because of Wrong Payload

**Simulated context:** Server `198.51.100.20` runs a custom UDP service on port `4444`. A client sends the string `hello` via netcat, sees a timeout, and immediately writes in the ticket “UDP 4444 closed.”

### Step 1 — Preserve the Observation

```text
09:10:00.000 client 10.10.20.25:53001 -> 198.51.100.20:4444 UDP
Payload: ASCII "hello"
Result: no UDP/ICMP reply within a 2-second window
```

You can only conclude **the client received no matching response at the time of measurement**, not classify the port.

### Step 2 — Inspect Sockets and Packets on the Server

```bash
# On the Linux server, if authorized to inspect the app
ss -lunp 'sport = :4444'

# Capture ingress and response packets
sudo tcpdump -ni eth0 -tttt 'udp port 4444 or icmp'
```

Suppose `ss` shows a UDP socket bound to `0.0.0.0:4444`; the server capture receives the UDP request; and the app log records `invalid message type, ignored`. That is evidence that **the port has a listener and the request arrived, but the application did not reply due to an invalid payload**. Netcat is not a health check for a proprietary protocol.

### Step 3 — Test With a Valid Request

Use the official application/client to send a properly formatted request accepted by the lab service. Record the request ID and response ID. If the server returns a response and the client receives it, the round-trip UDP path and application are verified for that request type.

If server logs show a response was sent but the client still times out, shift to capturing the return path/NAT/firewall. **Do not change ports, restart the app, or open rules just because netcat was silent.**

## 15. Practice Scenario B: Genuine ICMP Port Unreachable From the Target Host

**Simulated context:** A test host at IP `198.51.100.20` has no matching UDP socket on port `4444`. The client sends a unicast UDP packet with a payload matching test requirements.

```text
09:12:00.100 client:53001 -> server:4444 UDP payload len 40
09:12:00.105 server -> client ICMPv4 type 3 code 3
              Destination Unreachable: Port Unreachable
              Embedded original header: client:53001 -> server:4444 UDP
```

If a capture **directly on the server** shows the datagram arriving and ICMP Port Unreachable leaving, and `ss -lun` shows no socket bound to the required local IP/port, there is basis to conclude **the destination host was not accepting UDP datagrams on that port at the time of measurement**.

Still check the actual IP, network namespace, source interface, and firewall reject rules. If the ICMP was instead generated by a router/firewall, the situation only proves **a policy or intermediate device rejected the probe**, not that the server lacks a listener.

**Takeaway:** Probe-matching ICMP is positive evidence, completely different from silence; however, the conclusion must still be tied to the ICMP-emitting device, timestamp, and flow.

## 16. Practice Scenario C: HTTP/2 Works, HTTP/3 Fails From One VLAN

**Simulated context:** System `app.lab.test` supports HTTP/3/QUIC over UDP/443 and HTTP/2 over TCP/443. Users on VLAN 20 report slow page loads as browsers try QUIC then fall back; VLAN 10 is unaffected.

### Step 1 — Separate the Two Transport Paths

```text
Client VLAN 20 10.10.20.25 -> VIP 198.51.100.20 UDP/443: QUIC timeout
Client VLAN 20 10.10.20.25 -> VIP 198.51.100.20 TCP/443: HTTP/2 succeeded
Client VLAN 10 10.10.10.25 -> VIP 198.51.100.20 UDP/443: HTTP/3 succeeded
```

**Observation:** difference by source network and protocol, not a total failure to the host. Insufficient to blame a firewall without logs or captures.

### Step 2 — Capture and Firewall Logs

Suppose the client capture shows QUIC Initial sent to the right VIP and firewall ingress receives the packet. Firewall logs record:

```text
09:15:01 src=10.10.20.25 sport=54822 dst=198.51.100.20 dport=443
proto=udp action=deny matched-rule=VLAN20-HTTPS-TCP-ONLY
```

The QUIC server sees no Initial from VLAN 20, while seeing Initials and returning HTTP/3 for VLAN 10. This is evidence that **the VLAN 20 UDP/443 deny policy** explains the difference. However, ask the policy governance team: is VLAN 20 **supposed to allow HTTP/3**? If not, TCP fallback may be the intended behavior.

### Step 3 — Verify After a Policy-Compliant Change

If the organization approves HTTP/3 for VLAN 20 and the rule was a misconfiguration, adjust the exact source/destination/protocol under change control. Then verify two-way QUIC Initial/Handshake, HTTP/3 actually negotiated (no fallback), business response code/body, and regression checks for TCP/443 and other VLANs. **Do not open all UDP ports to all sources.**

## 17. Practice Scenario D: Server Replies via UDP, but NAT Drops the Return Path

**Simulated context:** A client with private IP `10.10.20.25` sends a valid request through NAT to server `198.51.100.20:4444`. Server logs show it received the request and sent a reply, but the client never sees it.

```text
Client 10.10.20.25:54001
       |
NAT 203.0.113.10:62015
       |
Server 198.51.100.20:4444
       |
Reply -> 203.0.113.10:62015
       |
NAT: mapping expired or policy drop -> client receives nothing
```

UDP NAT state typically has a timeout defined by vendor and configuration. If the response arrives **after the mapping expires**, NAT may drop the reply. Besides timeout, asymmetric routing, firewall policy, or mis-translated tuples can also occur.

**To prove it:** compare pre/post-translation tuples, issue requests with an ID, capture NAT ingress/egress, and log session lifetime alongside when the server emits the response. If NAT ingress receives the response while NAT egress does not emit it and logs show expired mapping/drop, that provides grounds to propose adjusting the policy **for that specific application**. Do not increase UDP timeouts system-wide without identifying why the session expired.

## 18. Practice Scenario E: No Response Because the App Intentionally Rate-Limits

**Simulated context:** A UDP service on the server has a listener and replies to valid requests, but when a client sends too many datagrams in a short period, some requests go unanswered. Server stats show `rate limited` or queue drops, while the client sees timeouts.

Unlike packets blocked on the network, server ingress still sees the requests; app logs/counters prove **it received them but did not process/reply** to a subset. Inspect rate-limit thresholds, traffic sources, CPU, UDP receive buffers, and queues instead of blaming the firewall. If server egress emits replies that the client does not receive, return to checking the network return path.

On Linux, depending on the environment, statistics such as the following may be available:

```bash
# UDP stack statistics, if netstat is installed
netstat -su

# Socket/queue info; not every kernel/driver displays identically
ss -u -a -n
```

Cumulative counters must be compared at **two timestamps** within the failure window, distinguishing kernel receive drops from intentional application rate-limiting. Do not raise buffers, disable throttling, or flood-test a server before knowing safe load levels and obtaining approval.

## 19. End-to-End UDP Timeout Isolation Workflow

### 19.1. Decision Flowchart

```mermaid
flowchart TD
    A["No UDP response"] --> B["Lock down source, dest, port, valid payload, and timestamp"]
    B --> C{"Did client emit UDP on real interface?"}
    C -->|"No"| D["Check app, socket, route, VPN/namespace"]
    C -->|"Yes"| E{"Any ICMP error matching probe?"}
    E -->|"Port Unreachable"| F["Verify ICMP sender, bound socket, and policy"]
    E -->|"Other"| G["Check code: route, ACL, host unreachable, MTU"]
    E -->|"None"| H["Capture at firewall and server ingress/egress"]
    H --> I{"Did server receive request?"}
    I -->|"No"| J["Find first hop missing packet, NAT, route, ACL"]
    I -->|"Yes"| K{"Did app/server emit response?"}
    K -->|"No"| L["Check payload, auth/token, rate limit, app logs"]
    K -->|"Yes"| M["Check return path, NAT state, ACL, route, packet loss"]
    D --> N["Record observations, hypotheses, and discriminating tests"]
    F --> N
    G --> N
    J --> N
    L --> N
    M --> N
    N --> O["Apply scoped change per process and verify real protocol"]
```

### 19.2. Drawing Conclusions With Stated Confidence

| Evidence | Appropriate Conclusion |
|---|---|
| Client sends UDP, no reply/ICMP | “No valid response observed within timeout”; **port cannot be classified** |
| Client receives ICMP Port Unreachable matching probe | “A device returned Port Unreachable”; verify emitter and logs |
| Server capture shows UDP request ingress and bound socket | “Packet reached server, bound endpoint exists”; unknown yet if app processed it |
| Server log shows `invalid payload, ignored` | “App dropped malformed request”; no need to treat as closed port |
| Server egress shows UDP reply but client ingress does not | “Suspected return-path loss/block”; verify NAT, route, and mid-path captures |
| QUIC Initial reaches server, server does not reply | “Endpoint has not sent a response”; check valid Initial, token, rate limit, anti-amplification, logs |
| QUIC/HTTP3 succeeds, HTTP 503 | “HTTP3 connection/flow reached the component returning 503”; check backend |

Always state the timestamp, device, and capture point. An “UDP 443 filtered” output from a scanner is only a **probe-based classification**, not a substitute for service logs, policies, or packets.

## 20. Sample UDP/QUIC Diagnostic Report

| Field | Simulated Example |
|---|---|
| Ticket, time, and timezone | INC-UDP-001, 2026-12-08 09:15 GMT+7 |
| Symptom | HTTP/3 timeouts from VLAN 20, HTTP/2/TCP works |
| Client/source | `10.10.20.25`, VLAN 20, VPN off |
| Destination | `app.lab.test` → `198.51.100.20`, UDP/443 |
| Protocol/payload | Valid QUIC v1 Initial, HTTP/3 client |
| Observed 5-tuple | `10.10.20.25:54822 -> 198.51.100.20:443/UDP` |
| Control | VLAN 10 runs the same HTTP/3 test successfully |
| Client capture | Initial egress; no QUIC reply received |
| Firewall ingress | Saw Initial and rule match |
| Firewall log | `deny UDP 443 VLAN20-HTTPS-TCP-ONLY` |
| Server ingress | Received no VLAN 20 Initial in test window |
| Evidence-backed conclusion | UDP/443 dropped by deny rule on tested path; check design policy |
| Approved action | Adjust specific rule if policy requires HTTP/3 |
| Verification | HTTP/3 negotiated, correct app response, HTTP/2 and other VLANs unaffected |

If no captures exist on the firewall/server side, the “root cause” column must state **undetermined** rather than guessing from a curl/netcat timeout. With NAT, include translation mappings; with QUIC roaming, include connection IDs and paths before/after the 5-tuple change.

## 21. Self-Check Exercises With Answers

**Exercise 1.** You send UDP to server:4444 and receive no UDP or ICMP reply. Can you confirm the port is open?

*Answer:* No. The listener might be silent, a firewall might drop it, packets might be lost, the server might not listen while ICMP is blocked, or replies might be lost on the return path. You only know no matching response was received within the wait window.

**Exercise 2.** Client receives IPv4 ICMP Type 3 Code 3 with an embedded UDP packet matching the request. How does that differ from a timeout?

*Answer:* There is a **positive Port Unreachable response**. You must verify whether the target host or a middlebox generated the ICMP, along with policy and socket bindings at that time; do not label the port “permanently closed” from a single test.

**Exercise 3.** A Linux server's `ss -lun` shows `0.0.0.0:4444`, and netcat sending `hello` gets no response. Is the listener broken?

*Answer:* Not necessarily. The application may require a specific format, token, or authentication and drop invalid payloads. Test with a protocol-compliant client, inspect packet ingress, and check app logs.

**Exercise 4.** `Test-NetConnection -Port 443` returns True. Is UDP/443 QUIC guaranteed to work?

*Answer:* No. That command tests **TCP/443**, not UDP/443. Use a real QUIC/HTTP3 client and UDP captures/logs.

**Exercise 5.** `nmap -sU` returns `open|filtered`. Can you report “the port is definitely open”?

*Answer:* No. The tool cannot distinguish a silent service port from filtered packets; you need valid probes, endpoint logs, and captures.

**Exercise 6.** DNS A over UDP returns `SERVFAIL`. Can you conclude UDP port 53 is blocked?

*Answer:* No. There was a DNS **response** over UDP; SERVFAIL belongs to DNS resolution/validation/upstream processing or policy—check resolver logs.

**Exercise 7.** HTTP/2/TCP succeeds and HTTP/3/UDP times out; client QUIC Initial does not reach the server, and firewall logs show a matching UDP/443 deny. What is an appropriate conclusion?

*Answer:* There is evidence that the firewall rule blocked UDP/443 on the tested path. You still must confirm the intended security policy before changing anything; do not automatically assume blocking QUIC is wrong.

**Exercise 8.** A QUIC client switches from Wi-Fi to 5G and its source port changes; a capture filtered on the old port shows no more packets. Has the connection definitely ended?

*Answer:* No. QUIC has connection IDs and supports migration/NAT rebinding; inspect CIDs, path validation, and server/client logs across both tuples.

**Exercise 9.** The server receives a UDP request and sends a response; NAT ingress sees the reply, but NAT egress does not forward it and logs an expired mapping. Where is the fault?

*Answer:* There is evidence of return-path reply loss at the NAT/session step, not “the server port is closed.” Inspect policy and mapping lifetime per application before making changes.

**Exercise 10.** Small UDP DNS works, but QUIC Initial over VPN fails. Is PMTU definitely wrong?

*Answer:* No. QUIC differs in port, endpoint, payload, token, and policy. Capture Initial packets, fragments/ICMP, server responses, and firewalls before concluding MTU.

## 22. End-of-Lesson Checklist

- [ ] Recorded symptom, timestamp, source/destination, UDP port, and **appropriate payload/protocol**.
- [ ] Understood that a successful UDP `send` only indicates OS acceptance for sending, **not a destination ACK**.
- [ ] If no response is seen, **refrained** from concluding the port is open or closed.
- [ ] Looked for valid UDP replies, ICMP Port Unreachable, or other ICMP errors and matched embedded headers to the probe.
- [ ] If ICMP Port Unreachable is present, verified the **emitter** and policy before concluding about the listener.
- [ ] When checking sockets, checked the **correct host, bind IP, namespace/container, and timestamp**.
- [ ] Avoided using `Test-NetConnection -Port`, `nc -u` exit codes, or `open|filtered` to prove a UDP port is definitely open.
- [ ] For QUIC, used a version-capable HTTP/3 client, checked Initial/Retry/Handshake, and avoided hidden TCP fallback.
- [ ] Recorded IPv4/IPv6, NAT mapping, forward/return routes, VPN, and potential IP fragmentation/PMTU.
- [ ] Compared **client egress, firewall ingress/egress, server ingress/egress, and return path** where needed.
- [ ] Collected protocol-appropriate application, firewall, QUIC/qlog, DNS logs, or socket counters.
- [ ] Included controls with the same payload/destination/time and verified real application results after approved changes.

**Conclusion:** **No UDP response is an underdetermined state**, not proof that a port is definitely open or closed. Protocol-valid application responses, authenticated-origin ICMP Port Unreachable, server-side sockets/captures, and intermediate logs each provide **different levels of evidence**. For QUIC, analyze Initial/Retry/Handshake/HTTP3 and the two-way UDP path rather than inferring from TCP/443. The most effective workflow is to pin down the exact flow, place observations at multiple hops, separate transport errors from application errors, and only make changes once you have proved where data is dropped or left unprocessed.
