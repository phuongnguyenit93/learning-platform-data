# Distinguishing DNS, IP, Transport, and Application-Protocol Errors

When an application fails to reach a service, the external symptoms often look identical: requests time out, pages fail to load, clients throw errors, or data never arrives. Yet the root cause can lie at very different layers. DNS may fail to resolve a name; IP may lack a route or packets may be blocked; TCP/UDP may fail to deliver data to the right socket; or the connection may succeed while the application protocol rejects the request.

An effective diagnostic approach breaks the path into stages and uses layer-appropriate evidence for each. **DNS resolves a name to an address; IP routes and delivers packets to that address; transport delivers data to the socket/port; the application protocol determines whether the request is valid and processed.** DNS is itself an application-layer protocol, but it is usually checked separately because it is a prerequisite before the client even knows the target address.

This lesson covers how to identify failures across four groups: DNS, IP, TCP/UDP transport, and application protocols such as TLS, HTTP, or business protocols. Example commands target Linux and Windows; replace hostnames, IPs, ports, and interfaces with values from the environment you are investigating.

## 1. The four error groups and their boundaries

| Group | Question to answer | Example errors |
|---|---|---|
| DNS | Does the service name resolve to the right address? | `NXDOMAIN`, `SERVFAIL`, timeout, wrong record |
| IP | Does the host have a route and deliver packets to the destination IP? | No route, bad gateway, ARP/ND failure, ICMP unreachable |
| Transport | Does TCP establish a connection or does UDP reach the right socket? | SYN timeout, RST, port unreachable, receive queue drop |
| Application protocol | Does the peer understand, authenticate, and process the request? | TLS alert, HTTP 401/404/429/500, wrong framing or schema |

These layers depend on one another. A typical HTTPS request passes through this chain:

~~~text
Service name
    |
    v
DNS: hostname -> IP address
    |
    v
IP: route and deliver packets to destination IP
    |
    v
TCP: establish connection to port 443
    |
    v
TLS: negotiate encryption session and verify certificate
    |
    v
HTTP: send request, receive status and response
    |
    v
Business logic: process data and return result
~~~

If DNS fails, the client may never send a packet to the service IP. If TCP fails, TLS and HTTP cannot run over that connection. If TCP is established and HTTP returns `401`, the network path may be completely healthy; the issue lies in request authentication or permissions.

## 2. Start by recording the symptoms

Before running commands, pin down exactly what is failing:

- Does the application use a hostname or an IP literal?
- Does the error affect all clients or just one host, subnet, or region?
- Is one specific port failing or is the entire host unreachable?
- Is the failure continuous or intermittent?
- Do connections time out, get rejected immediately, or return an application error?
- Have there been recent changes to DNS, routes, firewalls, certificates, deployments, or service config?
- Do small requests succeed while large responses hang?
- Can the issue be reproduced with an independent tool outside the application?

Record the timestamp and timezone, hostname, resolved IP, port, protocol, client/source network, verbatim error message, and request ID if available. Do not put tokens, passwords, cookies, or sensitive payloads into diagnostic logs.

### Distinguishing timeouts, refusals, and application errors

| Symptom | Common meaning | Next check |
|---|---|---|
| `Name or service not known`, `NXDOMAIN` | Record for queried name not found | DNS resolver, zone, and records |
| `No route to host`, `Network is unreachable` | No matching path or ICMP error returned | Routes, gateway, subnet, and ICMP |
| TCP connection timeout | SYN or reply did not arrive within deadline | Routes, firewall drop, server, and return path |
| `Connection refused` | RST received or OS rejected connection | Listener, port, bind address, and firewall reject |
| TCP established, request times out | Transport connected; app or response path may be stalled | TLS, protocol, server logs, queues, and backend |
| TLS certificate/handshake error | TCP usually connected; TLS did not finish | Certificate, SNI, system clock, TLS version |
| HTTP 401/403 | Server or gateway received and denied access | Credentials, roles, policies |
| HTTP 404 | Endpoint or resource does not exist in app routing | Path, Host header, API version |
| HTTP 429 | Rate limited | Rate limits and retry policies |
| HTTP 5xx | Server/gateway failed while handling request | Server logs, dependencies, and request ID |

These signs are initial pointers only. For instance, `Connection refused` is usually an RST, though a firewall actively rejecting connections can also produce it; HTTP `502` may mean a reverse proxy could not reach its backend. Cross-check packets and logs to confirm.

## 3. Checking DNS: does the hostname resolve properly?

DNS maps domain or internal names to records such as A (IPv4), AAAA (IPv6), CNAME, SRV, or others. A client can fail before even initiating a connection if the resolver returns wrong data or fails to reply.

### Linux: using dig

~~~bash
# Query A and AAAA through system resolver
dig app.example.test A
dig app.example.test AAAA

# Query a specific resolver
dig @192.0.2.53 app.example.test A

# View concise answer
dig app.example.test A +noall +answer

# Test DNS over TCP
dig +tcp @192.0.2.53 app.example.test A

# Check SRV record if app uses service discovery
dig _service._tcp.example.test SRV
~~~

### Windows: using nslookup and Resolve-DnsName

~~~powershell
# Query through default resolver configuration
nslookup app.example.test

# Query a specific DNS server
nslookup app.example.test 192.0.2.53

# Query A/AAAA with PowerShell
Resolve-DnsName app.example.test -Type A
Resolve-DnsName app.example.test -Type AAAA

# Inspect local DNS cache
Get-DnsClientCache
~~~

Replace `app.example.test` and `192.0.2.53` with your actual domain and resolver. The `.test` domain and example addresses are illustrative values.

### Reading DNS response codes

| RCODE | Name | How to interpret |
|---:|---|---|
| 0 | NOERROR | DNS server processed the query successfully; check whether Answer contains the expected record |
| 1 | FORMERR | DNS server did not understand the query format |
| 2 | SERVFAIL | Server could not complete the query, possibly due to upstream, DNSSEC, or zone error |
| 3 | NXDOMAIN | Queried name does not exist according to DNS data |
| 4 | NOTIMP | Server does not support the requested operation |
| 5 | REFUSED | Server refused the query due to policy or permissions |

`NOERROR` does not always mean the hostname has an address. A `NOERROR` response with an empty Answer section may be `NODATA`: the name exists, but has no record of the queried type. For example, A may be empty while AAAA has records.

### Distinguishing DNS timeouts from NXDOMAIN

- **NXDOMAIN:** the resolver answered that the name does not exist. Check spelling, search suffixes, zones, split-horizon DNS, and records.
- **SERVFAIL:** the resolver answered, but could not resolve the query. Check upstream resolvers, authoritative servers, DNSSEC, and zone configuration errors.
- **Timeout:** no response arrived within the wait window. Check resolver IP, routes, UDP/TCP port 53, firewalls, and DNS service status.
- **Wrong IP returned:** DNS works, but records, caches, or internal views may not match the querying client.

Do not conclude DNS is broken merely because the application cannot connect. If the application uses an IP literal, DNS may not be in the execution path for that request at all.

### Checking caches and internal DNS

Clients can get differing results due to resolver caches, OS caches, DNS forwarders, split-horizon DNS, or DNS load balancing. Compare:

1. Results from the client's default resolver.
2. Results when querying the configured internal DNS server directly.
3. Results from the authoritative server if authorized to query it.
4. Separate A and AAAA results.
5. Record TTL and when records were last updated.

Never arbitrarily change production resolvers or flush caches on shared hosts without understanding the impact. Record baseline results before making changes so you can compare.

## 4. Checking IP: routing and reachability to destination IP

Once you have a destination IP, check whether the host has an appropriate route and can send packets out the right interface. IP is the routing layer; it does not ensure a port is open or an application is running.

### Inspecting addresses and routes

Linux:

~~~bash
# Interface addresses and status
ip address show

# Routing table
ip route show

# Route the kernel selects for a destination IP
ip route get 198.51.100.20

# IPv4/IPv6 neighbor cache
ip neigh show
~~~

Windows:

~~~powershell
# Address and gateway configuration
ipconfig /all

# Routing table
route print

# Inspect IPv4 routes
Get-NetRoute -AddressFamily IPv4 | Sort-Object RouteMetric
~~~

A destination IP may route through a different gateway than expected due to subnet masks, VPNs, policy routing, or route metrics. If only one subnet is affected, compare routes and gateways between a working host and a failing host.

### Ping: helpful, not a final verdict

~~~bash
# Linux
ping -c 4 198.51.100.20
~~~

~~~powershell
# Windows
ping -n 4 198.51.100.20
~~~

`ping` uses ICMP Echo. A successful ping proves one type of ICMP packet can make a round trip to the destination, not that TCP port 443 is open or the application is healthy. A failed ping does not prove IP routing is broken: firewalls often block ICMP Echo while TCP/UDP traffic flows normally.

Use `ping` as a supporting check combined with route inspection, `traceroute`, transport tests, and packet capture.

### Traceroute: inspecting the path hop by hop

~~~bash
# Linux
traceroute -n 198.51.100.20

# Some systems provide tracepath to inspect PMTU
tracepath -n 198.51.100.20
~~~

~~~powershell
# Windows
tracert -d 198.51.100.20
~~~

`traceroute` leverages IPv4 TTL or IPv6 Hop Limit to elicit ICMP replies from hops. An unresponsive hop may simply filter or rate-limit ICMP; later hops can still forward packets. Thus, `*` at one hop does not prove the path breaks there.

Routing can be asymmetric: forward and return paths can traverse different devices. A one-way traceroute does not expose the entire return path.

### ARP and Neighbor Discovery

On a LAN, hosts resolve IPv4 next-hop addresses to MACs with ARP; IPv6 uses Neighbor Discovery over ICMPv6. If a neighbor entry stays `FAILED` or `INCOMPLETE`, the host cannot deliver frames to the gateway or same-subnet peer.

Linux:

~~~bash
ip neigh show
ip neigh get 192.0.2.1
~~~

Windows:

~~~powershell
arp -a
Get-NetNeighbor -AddressFamily IPv4
~~~

Clear neighbor caches only with a clear reason and understanding of the impact. First verify subnet masks, VLANs, gateways, duplicate IPs, and switch/port state.

## 5. ICMP helps identify IP and MTU errors

ICMP often carries IP-layer error diagnostics. Useful message types:

| Message | Common meaning | What to check |
|---|---|---|
| Destination Network Unreachable | No route to destination network | Routes, gateways, routing policies |
| Destination Host Unreachable | Cannot reach host/next-hop | Neighbors, LAN, gateway, or routes |
| Destination Port Unreachable | Target host reports no UDP listener or rejects port accordingly | UDP service and port |
| Time Exceeded | TTL/Hop Limit expired in transit or reassembly timed out | Routing loops, TTL, and traceroute |
| Fragmentation Needed (IPv4) | Packet with DF exceeds next-hop MTU | PMTU, ICMP filtering, and tunnel overhead |
| Packet Too Big (IPv6) | IPv6 packet exceeds next-link MTU | PMTU and ICMPv6 filtering |

IPv4 routers can return ICMP Fragmentation Needed when a DF-marked packet exceeds MTU. IPv6 routers do not fragment packets in transit; they return ICMPv6 Packet Too Big so the source reduces packet size. If firewalls block these required PMTU messages, connections can complete the handshake and then stall on large transfers—a PMTU black hole.

If small requests succeed while large responses hang, inspect MTU, VPN/tunnels, MSS, and ICMP. Do not prematurely blame DNS or ports.

## 6. Checking TCP transport: does the port accept connections?

TCP establishes connections via a three-way handshake. For a new connection, the client sends SYN; a server with a matching listener returns SYN-ACK; the client sends the final ACK. If the connection fails to establish, observing the handshake distinguishes drops, rejections, and missing listeners.

### Linux: checking ports

~~~bash
# Attempt to open a TCP connection to host and port
nc -vz -w 3 app.example.test 443

# View listening TCP sockets on the server
ss -ltnp

# View TCP connections and states
ss -tan
~~~

### Windows: checking ports

~~~powershell
Test-NetConnection app.example.test -Port 443 -InformationLevel Detailed

# View local TCP listeners
Get-NetTCPConnection -State Listen
~~~

`Test-NetConnection` can display DNS results, route/interface info, and TCP connect status. `TcpTestSucceeded: True` proves the TCP handshake succeeded at test time; it does not prove TLS, HTTP, or business logic works.

### Interpreting the TCP handshake

| Observation in capture | Possible interpretation |
|---|---|
| Repeated SYNs, no reply | Packets or replies dropped; routing, firewall, or unresponsive server |
| SYN followed by RST from target | No listener on port or endpoint actively rejecting |
| SYN -> SYN-ACK -> ACK | TCP connection established |
| SYN-ACK arrives, final ACK never returns | Return path, firewall/state tracking, or client path may have issues |
| Handshake completes, immediate FIN/RST | Peer or app closed connection; check application/log reason |
| Connection established, no payload | App not sending yet, waiting, or stalled before next protocol step |

Firewalls can DROP (silently) or REJECT (return an error). DROP usually manifests as a timeout; REJECT can generate RST or ICMP. Device policy dictates the observed behavior.

## 7. Checking UDP transport: no handshake

UDP has no three-way handshake. A successful datagram send only means the local OS accepted the data at the API layer; it does not verify the datagram reached the peer or the application processed it.

For UDP, check:

- Do datagrams leave the sender interface?
- Do datagrams arrive at the receiver interface?
- Does the receiver have a socket bound to the right IP/port?
- Are kernel receive-buffer drop counters rising?
- Does the application reply per protocol?
- Are ICMP Port Unreachable or ICMPv6 Destination Unreachable packets returned?
- Does the application include sequence numbers/request IDs to detect loss or reordering?

Useful checks:

~~~bash
# Inspect UDP sockets and queues on Linux
ss -u -a -m

# UDP counters on Linux
netstat -su

# Capture UDP and ICMP
sudo tcpdump -ni eth0 -s 0 -w udp-check.pcap 'udp or icmp or icmp6'
~~~

~~~powershell
# Inspect UDP endpoints on Windows
Get-NetUDPEndpoint

# UDP statistics
netstat -s -p udp
~~~

You cannot infer a UDP port is open solely from the absence of ICMP Port Unreachable. ICMP may be filtered or rate-limited; the app may silently ignore packets; or datagrams may be lost in transit.

## 8. Separating DNS errors from IP/transport errors with IP literals

One way to isolate DNS is to test the exact same service by IP literal while preserving the application-layer hostname when the protocol requires a Host header or TLS SNI.

Example with HTTPS:

~~~bash
# Normal hostname request
curl -v --connect-timeout 3 --max-time 10 https://app.example.test/health

# Pin hostname to a specific IP while preserving URL Host/SNI
curl -v --connect-timeout 3 --max-time 10 \
  --resolve app.example.test:443:198.51.100.20 \
  https://app.example.test/health
~~~

If the second command works while the first fails, DNS resolution or IP selection is likely involved. If both fail, the problem lies in routing, transport, TLS, or the application.

Do not swap the URL to `https://198.51.100.20/` for direct comparison if the server uses virtual hosting or hostname-based certificates. Using an IP literal changes the Host header and SNI, creating different TLS/app errors than the original DNS issue.

## 9. Checking application protocols: connection is open, is the request valid?

Once TCP connect succeeds, check the protocols running on top. For HTTPS, steps typically include the TLS handshake, certificate validation, ALPN selection, sending the HTTP request, and receiving status and body.

### TLS: certificates, SNI, and ALPN

~~~bash
# Inspect TLS handshake, certificate, and SNI
openssl s_client -connect app.example.test:443 \
  -servername app.example.test -showcerts

# Test ALPN negotiation for HTTP/2 or HTTP/1.1
openssl s_client -connect app.example.test:443 \
  -servername app.example.test -alpn h2,http/1.1
~~~

Common TLS issues:

- Certificate expired, not yet valid, or hostname missing from SANs.
- Client lacks trusted CA or server sends an incomplete chain.
- Skewed system clock causing certificate validity checks to fail.
- Missing/wrong SNI causing the server to serve a different virtual host/certificate.
- Incompatible TLS versions or cipher suites.
- ALPN failing to agree on the expected application protocol.
- Proxy/TLS inspection interfering with the handshake.

Never disable certificate verification as a permanent "fix". You can bypass verification briefly during a controlled isolation test to classify the root cause, but always restore verification and fix the trust chain or hostname properly.

### HTTP: status codes as application-layer evidence

~~~bash
# View detailed request/response
curl -v --connect-timeout 3 --max-time 10 \
  https://app.example.test/health

# View response headers only
curl -sS -D - -o /dev/null https://app.example.test/health
~~~

| HTTP status | Common meaning | What to check |
|---|---|---|
| 200–299 | Request processed per endpoint semantics | Payload content and business state |
| 301/302/307/308 | Redirect | `Location`, scheme, hostname, and redirect loops |
| 400 | Malformed request or missing data | Method, path, headers, body/schema |
| 401 | Unauthenticated or invalid credentials | Token, session, authentication scheme |
| 403 | Authenticated/identified but unauthorized | Roles, policies, ACLs, and authorization |
| 404 | Resource or route does not exist | Path, Host header, API version, and routing |
| 405 | Method not supported by endpoint | GET/POST/PUT/PATCH/DELETE |
| 408 | Server timed out waiting for request | Slow client send, proxy, and server timeouts |
| 409 | State conflict | Version, duplicate operation, or concurrency |
| 413 | Payload too large | Proxy/server body size limits |
| 429 | Rate limit | Quotas, bursts, and `Retry-After` |
| 500 | Internal server error | Application logs and exceptions |
| 502 | Gateway received invalid response from upstream | Proxy-to-backend transport/protocol |
| 503 | Service temporarily unavailable | Health, overload, maintenance |
| 504 | Gateway timed out waiting for upstream | Backend latency, routing, and timeout chains |

HTTP `4xx`/`5xx` are application-layer or gateway responses. Receiving a status means at least the DNS/IP/transport/TLS path worked well enough for the request to reach the component generating the response. Still, a proxy can return an error even when the backend behind it is unreachable.

### Other application protocols

Other protocols exhibit their own signatures:

- SSH: host key errors, authentication failures, or algorithm mismatches usually occur after TCP connects.
- SMTP: `4xx`/`5xx` reply codes represent mail transaction states; distinguish port connectivity from rejected SMTP commands.
- Database protocols: authentication, schema, transaction, or query errors occur after TCP/TLS is already working.
- DNS: `RCODE` and Answer sections show DNS protocol outcomes.
- QUIC: runs over UDP, yet maintains its own handshake, TLS, and transport/application errors; UDP reachability alone does not prove a QUIC session succeeds.

## 10. Evidence-based diagnostic matrix

| Observed evidence | DNS | IP | TCP/UDP | Application |
|---|---|---|---|---|
| Hostname fails to resolve, IP literal works | High suspicion | Likely working | Likely working | Not yet fully tested |
| DNS returns right IP, no route exists | Passed resolution | High suspicion | Inconclusive | Not reached |
| TCP SYN gets no reply | Not DNS failure if IP is known | Possible issue | Suspect drop/path/listener | Not reached |
| TCP receives immediate RST | Not DNS failure | IP delivered the RST | Port/listener/reject | Likely not reached |
| TCP handshake succeeds | Does not prove all DNS records are right | Bidirectional IP path works for handshake | TCP works | Does not prove TLS/app |
| TLS alert/certificate error | DNS likely right | IP path likely right | TCP works | TLS error |
| HTTP 401/403/404 | DNS did not block this request | IP path works | Transport works | Auth/authorization/routing error |
| HTTP 502/504 | Client DNS likely right | Path to gateway works | Gateway may fail reaching backend | Inspect upstream |
| UDP request gets no response | Likely resolved | Uncertain | UDP has no handshake; may be lost/dropped | May intentionally not reply |
| ICMP Port Unreachable after UDP | Address reached the host generating ICMP | Path exists to that host | No UDP listener or rejected | Request not processed |

One clue does not always uniquely pinpoint a single layer. Record the exact capture point and which component generated the response.

## 11. Step-by-step error isolation workflow

~~~mermaid
flowchart TD
    A[Application reports error] --> B{Client uses hostname?}
    B -->|Yes| C[Query A/AAAA and DNS response]
    B -->|No, uses IP| D[Destination IP known]
    C --> E{Correct record and response?}
    E -->|No| F[Investigate DNS resolver, zone, cache]
    E -->|Yes| D
    D --> G[Check routes, gateway, neighbors, and ICMP]
    G --> H{IP path valid?}
    H -->|No| I[Investigate routes, VLAN, firewall, MTU]
    H -->|Yes| J{TCP or UDP?}
    J -->|TCP| K[Check SYN/SYN-ACK/RST and listener]
    J -->|UDP| L[Capture datagrams, socket queues, ICMP]
    K --> M{TCP handshake succeeds?}
    M -->|No| N[Investigate port, listener, firewall, and return path]
    M -->|Yes| O[Check TLS and application protocol]
    L --> P{Application responds?}
    P -->|No| Q[Investigate protocol, receiver, drops, and timeouts]
    P -->|Yes| O
    O --> R[Read TLS alerts, HTTP status, app logs, and request ID]
~~~

Practical workflow:

1. Reproduce the failure and record hostname, port, protocol, timestamp, and verbatim error.
2. If using a hostname, inspect A/AAAA/CNAME/SRV and RCODE via the active resolver.
3. If needed, use `curl --resolve` or an equivalent tool to test the same endpoint by IP while keeping hostname/SNI.
4. Inspect routes and next-hop on the client; verify gateway and neighbors if on the same LAN.
5. Probe the TCP port or observe UDP datagrams on both sender and receiver.
6. Once TCP connects, check the TLS handshake before reading HTTP/protocol responses.
7. Correlate packet captures with application logs using timestamps and request IDs.
8. Compare against a working client or network path.
9. Change configuration only after evidence identifies the layer or component needing a fix.
10. Re-run the exact same test after the change and preserve before/after results.

## 12. Practical example: unreachable website

A client opens `https://app.example.test` and reports a timeout. Investigate in order:

**Step A — DNS**

~~~bash
dig app.example.test A
dig app.example.test AAAA
~~~

If `NXDOMAIN`, check name and zone. If `SERVFAIL`, check resolver/upstream. If IPs are returned, record all addresses; clients may try IPv6 before IPv4.

**Step B — IP path**

~~~bash
ip route get 198.51.100.20
ping -c 3 198.51.100.20
traceroute -n 198.51.100.20
~~~

`ping` may be blocked, so combine route and traceroute findings with port checks.

**Step C — TCP port**

~~~bash
nc -vz -w 3 198.51.100.20 443
~~~

If it times out, inspect SYNs at client and server, firewalls, bidirectional routes, and listeners. If refused, verify the server listens on the right address/port or whether a firewall rejects traffic.

**Step D — TLS/HTTP**

~~~bash
curl -v --connect-timeout 3 --max-time 10 \
  --resolve app.example.test:443:198.51.100.20 \
  https://app.example.test/health
~~~

If TLS certificate validation fails, inspect SANs, CA chain, system clock, and SNI. If HTTP `401` returns, network and TLS delivered the request to the endpoint; check credentials. If `502` returns, inspect the gateway and upstream backend.

## 13. Practical example: UDP query receives no response

A client sends a UDP request to port 9000 and sees no response. UDP has no handshake, so you cannot tell from client socket state alone whether the server received the request.

Workflow:

1. Verify the hostname resolves to the right server IP.
2. Check routes and egress interface.
3. Capture UDP at the client to confirm datagrams leave the host.
4. Capture at the server to confirm datagrams arrive at the interface.
5. Inspect `ss -u -a -m` and the listener bind address/port.
6. Check firewalls, ICMP Port Unreachable, and receive-buffer drop counters.
7. Check application logs: did the request parse, or was it rejected by schema/auth?
8. If the server sends a response, capture the return direction and inspect return routes/firewalls.

If datagrams leave the client but never reach the server, focus on IP path, firewalls, and middleboxes. If datagrams reach the server yet the app does not reply, inspect socket binding, receive queues, parsers, policies, and logs. If the server sends a reply that the client never sees, investigate the return path and NAT/firewall state.

## 14. Capture tools and display filters

### tcpdump

~~~bash
# DNS over UDP or TCP port 53
sudo tcpdump -ni eth0 -s 0 'port 53'

# ICMP/ICMPv6
sudo tcpdump -ni eth0 'icmp or icmp6'

# TCP to port 443
sudo tcpdump -ni eth0 -s 0 'tcp port 443'

# UDP to port 9000
sudo tcpdump -ni eth0 -s 0 'udp port 9000'

# Save capture to open in Wireshark
sudo tcpdump -ni eth0 -s 0 -w incident.pcap \
  'port 53 or tcp port 443 or udp port 9000 or icmp or icmp6'
~~~

Use the right interface and narrow filters to minimize captured volume. Payload captures can contain sensitive data; follow organizational access, retention, and data-handling policies.

### Wireshark display filters

~~~text
# DNS queries/responses
dns

# DNS responses with errors
dns.flags.rcode != 0

# ICMP and ICMPv6
icmp || icmpv6

# TCP handshake SYN
tcp.flags.syn == 1

# TCP resets
tcp.flags.reset == 1

# TCP retransmissions flagged by Wireshark
tcp.analysis.retransmission

# HTTP responses
http.response

# TLS handshake
tls.handshake

# UDP traffic
udp
~~~

Wireshark display filters only filter packets already captured. If capture started after the handshake or DNS query occurred, those earlier packets will not appear. Clocks on capture and application hosts can also drift; use synchronized time sources or correlation IDs when matching logs.

## 15. Common mistakes

| Mistake | Why it is wrong | Accurate understanding |
|---|---|---|
| Ping works means the app works | ICMP does not test listeners, TLS, or HTTP | Test transport and application next |
| Ping fails means IP routing is broken | ICMP Echo may be blocked | Use routes, traceroute, and port tests |
| DNS returns NOERROR means an IP exists | Answer may be empty (NODATA) or hold another record type | Inspect Answer and query A/AAAA separately |
| TCP port is open means HTTPS works | TCP only confirms transport connectivity | Check TLS, HTTP, and business logic |
| UDP does not respond means port is closed | UDP has no handshake; ICMP may be filtered | Capture both ends and check listener/app |
| HTTP 401 is a network error | Request reached the component returning the HTTP response | Check authentication |
| HTTP 502 is definitely a client bug | Gateway may fail to connect to backend | Inspect proxy-to-upstream path and backend |
| One silent traceroute hop means the link is broken there | Routers can filter ICMP yet still forward traffic | Check later hops and test the destination |
| Changing DNS immediately on a timeout | Timeout can occur in routing, transport, or app | Isolate the layer before changing configs |
| Using an IP literal without hostname/SNI | Virtual hosts may return a different certificate or site | Use `--resolve` to preserve Host/SNI during checks |

## 16. Self-check

1. **`dig` returns NXDOMAIN.** The resolver replied; check the name, zone, and records rather than starting with TCP port probes.
2. **DNS returns NOERROR with an empty Answer for A.** Possibly `NODATA`; check AAAA, CNAME, and the record type the app expects.
3. **No route exists to the destination IP.** Investigate the IP layer, subnets, gateways, VPN, or policy routing.
4. **Ping fails, yet `nc -vz host 443` succeeds.** ICMP may be blocked; the TCP port is still reachable.
5. **Repeated SYNs with no SYN-ACK or RST.** Suspect dropped packets/replies, firewalls, or return-path issues; capture on both ends to isolate.
6. **Server returns RST immediately when the client connects.** Check the listener, bind address, port, and firewall reject rules.
7. **TCP handshake succeeds, yet TLS reports a hostname mismatch.** Transport works; check SNI and certificate SANs.
8. **HTTPS returns 403.** The request reached an HTTP-responding component; inspect authorization, policies, and permissions.
9. **UDP datagrams arrive at the server interface with no response.** Check socket binding, receive queues, parsers, authentication, and application logic.
10. **Small requests succeed, yet large payloads stall.** Check PMTU, fragmentation, ICMP Packet Too Big/Fragmentation Needed, and tunnel overhead.

## 17. Key takeaways

Layered diagnostics prevent changing the wrong component. DNS answers where a hostname maps; IP answers whether packets have routes and reach the next-hop/destination; TCP/UDP answers whether data reaches the right socket/port under transport semantics; application protocols answer whether the peer understands and processes the request.

Use `dig`/`nslookup` for DNS, `ip route`/`ping`/`traceroute` for IP, `nc`/`Test-NetConnection`/`ss` and packet captures for transport, and `curl`/`openssl` alongside application logs for TLS and protocols. Always correlate results across multiple vantage points and distinguish timeouts, rejections, protocol errors, and business statuses. A successful TCP connection does not prove an application is healthy; a failed ping does not prove routing is broken; and a UDP timeout does not by itself reveal where packets were lost.
