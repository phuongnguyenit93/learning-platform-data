# Using Test-NetConnection to Distinguish ICMP Checks from TCP Checks

A Windows user reports they cannot reach an HTTPS website. A technician runs `ping app.example.com`, sees `Request timed out`, and concludes the server has lost connectivity. Another technician runs `Test-NetConnection -ComputerName app.example.com -Port 443` and sees `TcpTestSucceeded : True`. The two results **do not contradict each other**: ICMP Echo and TCP connect test two different behaviors, which can be governed by different firewall rules, routes, and response policies.

Conversely, a successful ping does not guarantee a TCP service is listening. A successful TCP connect only proves **a TCP connection to the selected peer and port could be established at the time of the test**—it does not prove the TLS certificate, HTTP status, auth, gRPC, or backend health. Analysts must record the exact source, destination IP, interface, port, timestamp, and layer tested.

This lesson belongs to the **Windows Diagnostics** chapter of the **NETWORK_TROUBLESHOOTING** module: define symptoms and impact scope; verify DNS, IP, routing, TCP, TLS, and HTTP through measurements, packet captures, and logs to isolate root causes rather than guessing configuration changes.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **ICMP Echo Request/Reply** from **TCP SYN/SYN-ACK/ACK** and explain why ping and TCP connect can produce opposite results.
2. Use `Test-NetConnection` to test ICMP separately and TCP `-Port` separately; understand `-InformationLevel Detailed` and `Quiet`.
3. Correctly interpret `PingSucceeded`, `TcpTestSucceeded`, `RemoteAddress`, `RemotePort`, `SourceAddress`, and `InterfaceAlias`.
4. Interpret all four ICMP/TCP combinations without drawing conclusions beyond the data.
5. Check A/AAAA, IPv4/IPv6, VPN, interface, source address, default/specific routes, and proxies.
6. Understand the limits of a TCP probe: **it does not test UDP, TLS SNI/certificates, HTTP, gRPC, or business operations**.
7. Combine PowerShell, `Resolve-DnsName`, `curl.exe`, Windows Firewall/flow logs, Wireshark, and server listeners to isolate faults.
8. Design controlled probes, validate hypotheses with captures/logs, and make narrow changes with rollback if needed.

Names like `app.example.com`, `db.example.com` and addresses in `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` are **documentation data**, not real Internet test IPs. Only probe authorized systems, preferring read-only endpoints at low rates.

## 2. What Do ICMP and TCP Actually Test?

### 2.1. ICMP Echo has no TCP destination port

~~~mermaid
sequenceDiagram
    participant C as Windows client
    participant H as Host or edge
    C->>H: ICMP Echo Request
    H-->>C: ICMP Echo Reply if replies are permitted
    Note over C,H: No TCP port 443 in an Echo packet
~~~

ICMP Echo in IPv4 and ICMPv6 Echo in IPv6 are dedicated diagnostic messages. They **do not send a TCP SYN** to the service. A server may intentionally ignore Echo Replies while still serving HTTPS; a router may rate-limit ICMP while continuing to forward TCP. A failed ping **does not prove** the target host is down or port 443 is blocked.

A successful ping proves an Echo Reply returned for that test along the forward/return path, not that the listener/TLS/HTTP stack works.

### 2.2. TCP connect tests a specific port

~~~mermaid
sequenceDiagram
    participant C as Windows client
    participant S as TCP service or VIP
    C->>S: SYN to destination TCP/443
    S-->>C: SYN+ACK
    C->>S: ACK
    Note over C,S: TCP connection established
    Note over C,S: TLS/HTTP not yet verified
~~~

`Test-NetConnection -Port 443` performs a TCP connect to a chosen IP and port. `TcpTestSucceeded=True` typically indicates the socket connect completed during the measurement. However, the peer may be a load balancer or TCP proxy accepting connections even when backends are down; a successful TCP connection has not yet sent `GET /health` or verified a certificate.

### 2.3. Placing both test branches in the right place

~~~mermaid
flowchart TD
    A["DNS: which IP did the name resolve to?"] --> B["IP: source, route, VPN, NAT, interface"]
    B --> C["ICMP Echo: network-level echo response"]
    B --> D["TCP connect: specific IP and port"]
    D --> E["TLS: SNI, cert, trust, ALPN"]
    E --> F["HTTP/gRPC: status, auth, backend, business logic"]
~~~

ICMP and TCP are not sequentially dependent steps. **ICMP False, TCP True** can be completely normal; **ICMP True, TCP False** can also occur.

## 3. Essential PowerShell Commands

`Test-NetConnection` belongs to NetTCPIP on supported Windows systems and is commonly used in Windows PowerShell. Do not assume every Windows build, PowerShell 7 installation, or environment has identical commands and output. Check your tooling:

~~~powershell
Get-Command Test-NetConnection
Get-Help Test-NetConnection -Full
$PSVersionTable.PSVersion
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber
~~~

### 3.1. Testing ICMP separately

~~~powershell
Test-NetConnection -ComputerName app.example.com
Test-NetConnection -ComputerName app.example.com -InformationLevel Detailed
~~~

Ping-mode output typically includes `PingSucceeded`, `RemoteAddress`, `InterfaceAlias`, `SourceAddress`, and RTT details when an Echo Reply is received. Some fields may be absent depending on build and failure conditions; do not force every output into an assumed fixed schema.

### 3.2. Testing TCP separately

~~~powershell
Test-NetConnection -ComputerName app.example.com -Port 443
Test-NetConnection -ComputerName app.example.com -Port 443 -InformationLevel Detailed
~~~

The key field is **`TcpTestSucceeded`**. Even if a tool build includes `PingSucceeded` in port-test output, interpret them as **two separate signals**—never use ping as a substitute for the TCP result.

### 3.3. Detailed and Quiet

~~~powershell
$tcp = Test-NetConnection -ComputerName app.example.com -Port 443 -InformationLevel Detailed
$tcp | Format-List *
$tcp.TcpTestSucceeded
$tcp.RemoteAddress
$tcp.InterfaceAlias
$tcp.SourceAddress

$ok = Test-NetConnection -ComputerName app.example.com -Port 443 -InformationLevel Quiet
if ($ok) {
    'TCP connect succeeded'
} else {
    'TCP connect failed or could not be completed'
}
~~~

`Quiet` returns a Boolean for the requested test. `False` does not describe the cause; it could be DNS, routing, firewall, closed port, listener overload, or timeout. To investigate, preserve `Detailed` output and verbatim errors/warnings.

The alias `tnc` commonly exists on Windows, but in runbooks write `Test-NetConnection` in full for clarity. `Test-Connection` is a **different** cmdlet; its parameters and behavior vary by PowerShell version.

## 4. Sample Mock Outputs and Key Fields

**ICMP mode**, illustrative example only:

~~~text
PS> Test-NetConnection -ComputerName app.example.com -InformationLevel Detailed

ComputerName           : app.example.com
RemoteAddress          : 203.0.113.20
InterfaceAlias         : Ethernet
SourceAddress          : 192.0.2.10
PingSucceeded          : False
~~~

Echo Reply was **not confirmed** by this test. You cannot say the host or HTTPS is down. If RTT=0 or no RTT is shown upon failure, **do not interpret that as an actual 0 ms RTT**.

**TCP port mode**, assuming the same source/destination IPs:

~~~text
PS> Test-NetConnection -ComputerName app.example.com -Port 443 -InformationLevel Detailed

ComputerName     : app.example.com
RemoteAddress    : 203.0.113.20
RemotePort       : 443
InterfaceAlias   : Ethernet
SourceAddress    : 192.0.2.10
TcpTestSucceeded : True
~~~

This result supports stating that TCP connect from `192.0.2.10` to `203.0.113.20:443` succeeded **at the time of the test**. It does not prove a valid certificate, HTTP 200, or healthy backend business logic.

| Field | Meaning | Inference trap |
| --- | --- | --- |
| `ComputerName` | Requested target name/address | Not necessarily the actual socket IP |
| `RemoteAddress` | IP chosen by the probe | DNS may return multiple A/AAAA records |
| `RemotePort` | TCP port tested | Has no equivalent meaning for ICMP |
| `SourceAddress` | Local IP selected by routing | May differ after SNAT |
| `InterfaceAlias` | OS-selected interface | App/proxy may use a different path |
| `PingSucceeded` | Whether Echo test got a valid reply | Does not verify TCP service |
| `TcpTestSucceeded` | Whether TCP connect succeeded | Does not verify TLS/HTTP |
| `PingReplyDetails` | Echo Reply details if present | Not identical to TCP RTT |

A hostname can resolve to multiple addresses. Two invocations might test different IPs, different IP families, or routes altered by VPN/metrics. **Only compare ping and TCP as tests against the same target when RemoteAddress, SourceAddress, interface, and time window are sufficiently equivalent.**

## 5. ICMP/TCP Matrix and Limits of Conclusions

| PingSucceeded | TcpTestSucceeded | Valid conclusion | What is NOT yet proven |
| --- | --- | --- | --- |
| True | True | Both Echo Reply and TCP connect to tested port succeeded | TLS, HTTP, business operation |
| True | False | Echo path works, TCP connect failed | That the server is completely down or a firewall definitely blocks it |
| False | True | No Echo reply received, TCP connect still succeeded | That ICMP must be opened for the app to work |
| False | False | Both probes failed | That the IP is definitely unroutable; could be policy/probe differences |

Conditions for using this table: same client/vantage, **same destination IP**, exact TCP port, no proxy altering the path, and close time window.

### 5.1. ICMP False, TCP True

This can be intentional security design: a web server permits only TCP/443 and blocks ping from the Internet. Do not open all ICMP just to make `PingSucceeded=True`. An authorized HTTPS health check with certificate verification is the proper service probe.

### 5.2. ICMP True, TCP False

Possible causes include wrong port, no listener, host firewall, cloud security group, ACL, load balancer health, or TCP-specific routing. Inspect the server listener, firewall verdicts, and packet captures if needed to distinguish SYN not arriving vs. SYN-ACK not returning.

### 5.3. Both False

First check whether the name has a DNS answer, whether the source/interface/route is usable, and whether the IP is right. A timeout alone is insufficient to declare a server down. To isolate further, compare SYN captures at client and server alongside flow logs.

### 5.4. Both True

If the app still fails, move to TLS SNI/certificate/trust/ALPN, HTTP Host/path/status, WAF/auth, gRPC trailers, and backend dependencies. Do not close an incident simply because `TcpTestSucceeded=True`.



## 6. Limitations of a Successful TCP Connect

`TcpTestSucceeded=True` reflects that a single TCP connect to the peer and target port succeeded; it **does not imply** the backend, higher-layer protocols, or all subsequent calls will succeed:

- **Exact port:** TCP/443 does not prove TCP/8443, RDP/3389, SMB/445, or gRPC/50051 work.
- **Exact protocol:** `-Port 53` tests TCP/53, **not DNS UDP/53**. TCP/443 success **does not test QUIC/HTTP3 UDP/443**.
- **Exact point in time:** Connection success at one instant does not guarantee long-lived sessions, peak load, or other network regions are error-free.
- **Exact peer:** The TCP handshake may terminate at a VIP, reverse proxy, or load balancer while origin backends are dead.
- **Exact address:** If DNS has multiple A/AAAA records, one healthy IP does not prove all IPs are healthy.
- **Exact direction:** A connection succeeding from an admin laptop does not prove service-to-service traffic in another direction is allowed.
- **No TLS yet:** No ClientHello, SNI, certificate verification, mTLS, TLS version, or ALPN was tested.
- **No HTTP yet:** No Host/path/method, HTTP status, authorization, WAF, or business logic was tested.
- **No gRPC yet:** HTTP/2 trailers and `grpc-status` were not inspected; HTTP/2 `:status=200` alone is not enough for RPC success.

Proper reporting phrasing: **“At UTC T, from source X via interface I, TCP connect to Y:443 succeeded; TLS/HTTP and backend layers were not verified by this probe.”** Never report “system is healthy” from a single Boolean.

## 7. DNS: Which IP Is Actually Being Tested?

### 7.1. Querying A and AAAA from the right client

~~~powershell
Resolve-DnsName -Name app.example.com -Type A
Resolve-DnsName -Name app.example.com -Type AAAA
Get-DnsClientServerAddress

# Compare two runs at explicit timestamps.
[DateTimeOffset]::UtcNow.ToString('o')
Test-NetConnection -ComputerName app.example.com -Port 443 -InformationLevel Detailed
~~~

**Recording UTC timestamps:** `[DateTimeOffset]::UtcNow.ToString('o')` is widely compatible with Windows PowerShell; record both start and end times if a probe takes noticeable duration.

Common scenarios:

1. **Round-robin DNS/CDN:** Resolver returns multiple A/AAAA records; each probe hits a different edge.
2. **Split-horizon:** Machines on VPN receive an internal IP while off-VPN machines receive a public edge IP.
3. **Cache:** Client or browser holds old A/AAAA records after deployment, and TTL does not immediately break existing pooled connections.
4. **DNS-over-HTTPS:** Browsers may use their own resolver, not necessarily matching `Resolve-DnsName`.
5. **CNAME chain:** App resolves through an alias to an edge; a DNS failure at any hop affects it.
6. **IPv4/IPv6 selection:** Apps may use Happy Eyeballs/fallback while a probe picks an IP differently.
7. **Forward proxy:** The proxy may resolve the origin itself; DNS results on the laptop are not the IP the proxy dials.

### 7.2. Testing an IP literal to isolate DNS

~~~powershell
# Illustrative syntax only; replace with authorized test addresses.
Test-NetConnection -ComputerName '203.0.113.20' -Port 443 -InformationLevel Detailed
Test-NetConnection -ComputerName '2001:db8:10::20' -Port 443 -InformationLevel Detailed
~~~

This separates DNS from connecting to **a specific address**. However, subsequently calling `https://203.0.113.20/` can alter HTTPS Host/SNI/certificate matching, making the TLS test non-equivalent. To force a specific IP while keeping the TLS hostname, use an appropriate HTTP client tool such as cURL `--resolve` in an authorized environment.

### 7.3. Recording UTC and the selected peer

A minimal table for the same hostname:

| Time UTC | Client | Requested name | RemoteAddress | SourceAddress | Family | TCP/443 |
| --- | --- | --- | --- | --- | --- | --- |
| 09:00:00 | Laptop A | app.example.com | 203.0.113.20 | 192.0.2.10 | IPv4 | True |
| 09:00:04 | Laptop A | app.example.com | 203.0.113.21 | 192.0.2.10 | IPv4 | False |
| 09:00:10 | Laptop B | app.example.com | 2001:db8:10::20 | 2001:db8:100::5 | IPv6 | False |

All values/IPs are hypothetical. This table supports hypothesizing **a single IP/edge or address family fault**, instead of concluding DNS or the whole application is globally down.

## 8. Routes, Interfaces, VPN, and Source IP

### 8.1. Windows machines can have multiple egress paths

Corporate laptops typically have Ethernet, Wi-Fi, VPN, vEthernet, IPv6, and virtual network adapters. Windows picks routes by destination prefix, metrics, and policy. An application using a VPN or proxy may behave differently from PowerShell running outside that context.

~~~powershell
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv6

Get-NetIPInterface -AddressFamily IPv4
Get-NetIPInterface -AddressFamily IPv6

Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
~~~

Cross-check `InterfaceAlias`, `SourceAddress`, and `RemoteAddress` in `Test-NetConnection` output against route data. An adapter having IPv4/IPv6 does not prove a path to the endpoint exists; a default route can be overridden by a more specific route or VPN policy.

### 8.2. DiagnoseRouting is not a TCP/443 test

On supported Windows versions:

~~~powershell
Test-NetConnection -ComputerName app.example.com -DiagnoseRouting -InformationLevel Detailed

# Inspect route table (read-only).
Get-NetRoute -AddressFamily IPv4 | Sort-Object RouteMetric, InterfaceMetric
~~~

`-DiagnoseRouting` analyzes route/source selection; it **does not replace `-Port 443`**. `Test-NetConnection` parameter sets do not allow arbitrarily combining `-Port`, `-TraceRoute`, `-DiagnoseRouting`, and constraint options; check `Get-Help` on your target host. Do not “force source interface” by altering routes unless you have proven a routing policy issue.

### 8.3. Traceroute and ICMP do not pinpoint TCP drops

~~~powershell
Test-NetConnection -ComputerName app.example.com -TraceRoute
tracert -d 203.0.113.20
~~~

Traceroute generally relies on TTL/Hop Limit and ICMP replies. A hop showing `*` may simply rate-limit or suppress ICMP Time Exceeded while TCP traffic passes normally. Paths through VPNs, service meshes, or proxies may also differ from what traceroute observes. To pinpoint a TCP drop, use packet captures and flow logs for the exact IP/port in both directions.

### 8.4. Split-tunnel produces different results

In a split-tunnel VPN, routes for `10.20.0.0/16` may traverse the VPN while Internet `0.0.0.0/0` goes direct. A public/app hostname with both internal and external A records will choose paths depending on DNS/resolver/VPN policy. Before disconnecting VPN or editing routes “to test”, record route prefixes, source, and policy; changing VPN state can expose traffic outside protected boundaries.

## 9. Firewall: ICMP and TCP Use Different Rules

### 9.1. ICMP Echo and TCP/443 do not share the same rule

Windows Defender Firewall, a cloud security group, a NACL, or an enterprise firewall can have:

~~~text
ALLOW TCP source = approved users -> destination app VIP:443
DENY  ICMP Echo Request from untrusted zones
ALLOW/track stateful return traffic for permitted TCP connections
~~~

Under that model, `PingSucceeded=False` and `TcpTestSucceeded=True` is expected. Do not **disable Windows Firewall machine-wide**, turn off antivirus, or open any/any just “to make ping green”; that exceeds diagnostic scope and introduces major risk.

### 9.2. Reading active rules within permissions

~~~powershell
Get-NetFirewallProfile

# Read-only command; output may span many lines.
Get-NetFirewallRule -PolicyStore ActiveStore |
  Where-Object { $_.Enabled -eq 'True' -and $_.Direction -eq 'Outbound' } |
  Select-Object -First 20 DisplayName, Action, Profile

# For a known real rule name authorized for inspection:
Get-NetFirewallRule -DisplayName 'Allow App HTTPS' | Get-NetFirewallPortFilter
~~~

`Allow App HTTPS` is an example name; do not assume it exists on a real host. Effective firewall policy can come from Group Policy/MDM and other layers, not just local static rules. Seeing TCP/443 in a port filter **does not prove the rule matches the right interface/remote address/app** when address filters, program/service filters, profiles, precedence, or other policy sources apply.

### 9.3. TCP port failure is not necessarily a firewall

If no process is listening on the server, the OS TCP stack may reject the connection; if a firewall DROPs packets, the client may time out. However, `Test-NetConnection` normally reports a Boolean without packet-level detail to separate **RST from a closed port** vs. **dropped SYN** along a hop. Combine:

- Server listener and process/service state;
- Packet captures on client and server for the same 5-tuple;
- Firewall rule ID, action/verdict, flow logs, and NAT mappings;
- Connection attempts over time, retransmissions, and firewall/session state;
- Forward path **and return path**.

**Absence of a deny log** does not rule out a firewall: logging may be off/sampled, or the packet never reached that inspection point. **Presence of a deny log** must still match timestamp, source/destination IP/port, and protocol to avoid attributing a different request.

## 10. Checking the TCP Listener on the Target Server

### 10.1. If the server also runs Windows

On an authorized server, read listening sockets and processes:

~~~powershell
Get-NetTCPConnection -State Listen |
  Sort-Object LocalPort |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Show only port 443 listeners if present:
Get-NetTCPConnection -State Listen -LocalPort 443

# If a PID is known from the output and authorized for inspection:
Get-Process -Id 1234
~~~

PID `1234` is an example; substitute the real PID. `LocalAddress=0.0.0.0` means IPv4 wildcard bind, not automatically IPv6; `::` is IPv6 wildcard, where IPv4-mapped acceptance depends on stack/socket options. A listener on `127.0.0.1:443` generally cannot accept external connections directly.

### 10.2. Linux or container servers

~~~bash
# On an authorized Linux server.
ss -lntp
ss -lntp -4
ss -lntp -6
~~~

If a service listens only on localhost inside a container or different host network namespace, remote clients can fail even while the process is running. Check load balancer service mappings, container port publishing, security groups, and the actual selected listener.

### 10.3. Having a listener is still not enough

A process listening on 443 may accept TCP and then send a TLS alert or HTTP 503 due to an empty backend pool. A firewall or load balancer may terminate TCP ahead of the backend. To verify the application, test HTTP/TLS at the exact hostname/path rather than relying only on the server socket table.

## 11. Moving from TCP Connect to TLS and HTTP

### 11.1. Using curl.exe with the real hostname

On Windows builds with `curl.exe`:

~~~powershell
# Observe TLS/HTTP with the real hostname, without disabling cert verification.
curl.exe -v --connect-timeout 5 --max-time 15 https://app.example.com/health

# Summarize actual IP and cURL timing milestones.
curl.exe -sS -o NUL -w 'remote=%{remote_ip} http=%{http_code} tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s' https://app.example.com/health
~~~

In classic Windows PowerShell, `curl` may be an alias for `Invoke-WebRequest`; invoke `curl.exe` when you want the actual cURL CLI. Never pass `-k`/`--insecure` to skip certificate validation and declare HTTPS healthy. For HTTPS, the hostname in the URL governs **SNI, HTTP Host, and certificate hostname verification**.

`time_connect`/`time_appconnect`/`time_total` are cumulative milestones under cURL semantics; do not add them together as independent durations. If HTTP code is `000` or cURL returns an error, inspect stderr and the exit code rather than assuming every failure is network-level.

### 11.2. Invoke-WebRequest has its own HTTP/TLS behavior

~~~powershell
try {
    $response = Invoke-WebRequest -Uri 'https://app.example.com/health' -Method Get -TimeoutSec 15 -UseBasicParsing
    'HTTP status: ' + $response.StatusCode
} catch {
    'HTTP/TLS/error: ' + $_.Exception.Message
}
~~~

`-UseBasicParsing` aids compatibility with Windows PowerShell 5.1; newer PowerShell versions may behave differently. HTTP 401/403/500 can cause PowerShell to throw in some versions, yet **receiving an HTTP response** proves progression to L7, unlike a TCP connect failure. Use a read-only GET per contract; never send side-effecting production POSTs as health probes.

### 11.3. Keeping the hostname while pinning an IP address

To compare individual A records while preserving SNI/cert validation on cURL builds that support it:

~~~powershell
curl.exe --resolve app.example.com:443:203.0.113.20 -v https://app.example.com/health

# With an IPv6 literal in the mapping:
curl.exe --resolve 'app.example.com:443:[2001:db8:10::20]' -v https://app.example.com/health
~~~

This is illustrative syntax only; documentation addresses do not operate on the Internet. If the client traverses a **forward proxy**, the proxy may resolve the origin itself and `--resolve` will not test the hop you expect; check proxy logs and the actual remote IP.

### 11.4. HTTP/3 and gRPC

HTTP/3 uses QUIC over UDP/443, so TCP/443 True does not test QUIC. gRPC typically runs over HTTP/2/TLS, and HTTP/2 status 200 is insufficient if `grpc-status` in trailers is non-zero. Use an approved gRPC client/health check and backend logs instead of inferring from a TCP Boolean.

## 12. Windows PowerShell Script to Contrast Both Probes

A minimal read-only script that records UTC timestamps and **keeps both probes separate**:

~~~powershell
$target = 'app.example.com'
$port = 443
$timeUtc = [DateTimeOffset]::UtcNow.ToString('o')

$icmp = Test-NetConnection -ComputerName $target -InformationLevel Detailed
$tcp = Test-NetConnection -ComputerName $target -Port $port -InformationLevel Detailed

[pscustomobject]@{
    TimestampUtc     = $timeUtc
    ComputerName     = $target
    IcmpRemoteIP     = [string]$icmp.RemoteAddress
    IcmpSourceIP     = [string]$icmp.SourceAddress
    IcmpInterface    = $icmp.InterfaceAlias
    PingSucceeded    = $icmp.PingSucceeded
    TcpRemoteIP      = [string]$tcp.RemoteAddress
    TcpSourceIP      = [string]$tcp.SourceAddress
    TcpInterface     = $tcp.InterfaceAlias
    TcpPort          = $port
    TcpTestSucceeded = $tcp.TcpTestSucceeded
    SameRemoteIP     = ([string]$icmp.RemoteAddress -eq [string]$tcp.RemoteAddress)
} | Format-List
~~~

Limitations of this script:

- It runs **two sequential probes**, not a truly simultaneous measurement; `TimestampUtc` is the start time—add start/end times per probe if needed.
- If a probe throws an exception or returns null, verify error handling and output before drawing Boolean conclusions; this script is illustrative only.
- `SameRemoteIP=False` means **you should not interpret the matrix as testing the same endpoint** before probing each specific IP individually.
- Do not infer packet loss or RTT statistics from a single sample; reliability requires multiple controlled samples without creating disruptive probe traffic.
- Do not accidentally persist sensitive data from logs; in production record only authorized hostnames/IPs according to retention policy.



## 13. Observing SYN/SYN-ACK/RST: Distinguishing Timeouts from Active Rejects

### 13.1. Why Boolean False is not enough

A `TcpTestSucceeded=False` result can correspond to many different paths:

~~~text
A. No DNS answer -> no IP selected -> no TCP SYN sent
B. DNS has IP, local route unreachable -> never reaches next hop
C. Client sends SYN, firewall drops -> SYN retransmissions, timeout
D. Server receives SYN, port not listening -> server or firewall sends RST
E. Server receives SYN, sends SYN-ACK, reply blocked -> client timeout
F. TCP handshake completes then service closes immediately -> probe may report True,
   yet subsequent app TLS/HTTP still fails
~~~

To distinguish these, you need **packet captures, server listener state, or flow logs** matching client, source port, destination IP/port, and UTC. You cannot reliably deduce the exact cause of a drop from `TcpTestSucceeded=False` output alone.

### 13.2. Capturing with Wireshark or approved tools

On an authorized host with appropriate capture permissions:

~~~text
Capture filter (libpcap/BPF):
tcp and host 203.0.113.20 and port 443

Display filters (Wireshark):
tcp.port == 443
ip.addr == 203.0.113.20
tcp.flags.syn == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
~~~

**Capture filters and display filters use different syntax**. `tcp.stream==N` is an index Wireshark assigns after dissection and does not exist on the wire; do not put it in a capture filter.

On modern Windows, `pktmon`/ETW may be used where standardized by the organization, though syntax, privileges, capture stages, and traffic overhead vary by Windows build. Never run long-lived system-wide captures or alter drivers/firewalls on production casually. Store PCAPs under access control: internal IPs, TLS metadata, unencrypted cookies/tokens, and payloads can be sensitive data.

### 13.3. Reading TCP signals accurately

| Client PCAP | Server PCAP / flow logs | Evidence-based assessment |
| --- | --- | --- |
| No SYN during probe window | No SYN | DNS/source/route/app did not emit SYN, or wrong capture |
| Client SYN repeats, server sees none | No SYN at server | Likely dropped in transit, or capture missed packet |
| SYN reaches server, RST/ACK returns | Port not listening or REJECT | Active rejection point; verify RST origin |
| Server sees SYN and sends SYN-ACK, client sees no reply | Server egress has SYN-ACK | Return path, NAT, stateful firewall |
| SYN/SYN-ACK/ACK all present | Established | Proceed to TLS/HTTP; do not call it TCP timeout |
| TCP established then RST | Session established then aborted | Client/server/proxy timeout or app close; check logs |

A PCAP on the client alone **cannot prove whether the server received the SYN**. Missing packets can be caused by wrong interface, filter, VPN tunnel, cloud mirroring, clock skew, or capture drops. When two hosts have clock skew, never subtract timestamps across two PCAPs to claim absolute one-way delay.

### 13.4. Source port and NAT alter observable tuples

A client `192.0.2.10:53120` connecting to `203.0.113.20:443` may be translated via SNAT to `198.51.100.5:42310`. Server-side captures see the **post-NAT tuple**, not the original source. Correlate NAT translation logs or flow IDs; do not claim the server never received traffic because you filtered on the wrong source IP/port.

## 14. Distinguishing Test-NetConnection from Real Application TCP Sessions

### 14.1. A short probe does not represent a long-lived connection

`Test-NetConnection -Port 443` typically performs a short TCP connect and closes without **sending real application TLS/HTTP requests**. A long-lived WebSocket, gRPC stream, or database session can fail due to idle timeouts, NAT state expiration, middlebox resets, or resource pressure **after the connection is already established**.

~~~text
Test-NetConnection probe:
  TCP connect -> True -> close probe

Application transaction:
  TCP connect -> TLS -> auth -> HTTP request
  -> backend wait -> streaming payload -> idle timer
  -> response / RST / timeout
~~~

To investigate long-lived issues, capture **the actual protocol over the relevant duration** using approved tooling; a single ping or TCP probe is insufficient.

### 14.2. TCP connect to a load balancer can succeed even if origin is dead

~~~mermaid
flowchart LR
    C["Windows client"] -->|"TCP connect True"| V["VIP / reverse proxy"]
    V -->|"TCP or HTTP upstream fail"| B["Backend service"]
    V -->|"HTTP 502/503/504"| C
~~~

An edge may return TCP SYN-ACK quickly even when the backend pool is unhealthy. When clients get HTTP 502/503/504, inspect selected upstream, target health, proxy logs, and DNS/routes/policies between proxy and backend. Do not open additional ports on the client if TCP and TLS to the edge already succeed.

### 14.3. TLS errors are not fixed by ping

You can see `TcpTestSucceeded=True` followed by cURL reporting a certificate hostname mismatch or trust chain error. That proves transport to a peer succeeded and points to **TLS identity/trust** or hitting the wrong edge. Test with the real hostname and proper SNI; never skip certificate verification with `-k` just to “pass” a health check.

### 14.4. HTTP status codes are not TCP failures

- **401**: HTTP response from server/proxy, likely missing/invalid authentication.
- **403**: HTTP response denied by authorization/WAF policy.
- **404**: Wrong Host/path/route or missing resource.
- **429**: HTTP/application-level rate limiting.
- **500/502/503/504**: Application/proxy/upstream/backend error or unavailability; inspect logs.
- **Non-zero gRPC status**: RPC failed even though HTTP/2 headers may carry status 200.

These statuses do not represent TCP connect failures; investigate the right layer instead of editing L3/L4 ICMP/firewall rules without evidence of a TCP block.

## 15. Very Common Misdirected Tests

### 15.1. “Port 53 is open” does not prove UDP DNS is healthy

~~~powershell
Test-NetConnection -ComputerName '192.0.2.53' -Port 53
~~~

This tests **TCP/53**. Most DNS queries use **UDP/53**, while others use TCP/53, DoT, or DoH depending on client/network. TCP/53 True can occur while UDP/53 is blocked; TCP/53 False does not mean all DNS queries fail. To test DNS, use `Resolve-DnsName` against the target server/record and inspect resolver/packet evidence, distinguishing the actual protocol.

### 15.2. “Port 443 is open” does not prove UDP/443 QUIC is healthy

Browsers may prefer HTTP/3/QUIC over UDP/443, hit a UDP block, and fall back to HTTP/2/TCP or fail by deadline. `Test-NetConnection -Port 443` does not use UDP, so it only confirms **TCP/443**. Use a QUIC-capable client and UDP logs/captures if the incident involves HTTP/3.

### 15.3. “I can ping the website” does not mean website TLS is healthy

Ping may hit a different A record than HTTPS, uses no Host/SNI, and validates no certificates. If certificates, mTLS, or WAF fail, ping can still be True. Do not assume a TLS error must be network-layer because ping passes.

### 15.4. Testing from the server itself can still use the wrong source

A command run from the backend to its own localhost or VIP may take **loopback/hairpin/short routes**, unlike users on a VPN or ISP. To simulate users, run from the true **source network/identity** or an equivalent vantage, recording the path and firewall/NAT locations.

### 15.5. Testing a public hostname inside vs. outside VPN

A VPN may provide a private DNS A record and dedicated routes, whereas off-VPN Internet DNS points to a CDN. Comparing by hostname without recording the resolved IP/source/VPN state easily produces false contradictions. Always record `RemoteAddress`, `SourceAddress`, `InterfaceAlias`, and resolver.

## 16. Eight-Step Evidence-Based Diagnostic Workflow

### Step 1 — Define symptom and scope

Record application/URL/port/protocol, verbatim error, UTC timestamp, client/OS/VPN, user network, number of affected users, and recent DNS/firewall/deployment changes. Distinguish “website fails to load” from “RDP port 3389 cannot connect” or “UDP DNS query timed out”.

### Step 2 — Record hostname and resolved address

Run `Resolve-DnsName` for A/AAAA from the real client, check CNAME/resolver, and pick a specific endpoint. If DNS fails, troubleshoot the resolver first; do not expect a TCP probe by hostname to fix a DNS issue.

### Step 3 — Read source/interface/route

Inspect `SourceAddress`, `InterfaceAlias`, and `RemoteAddress` in Detailed output, cross-checking `Get-NetIPConfiguration`, `Get-NetRoute`, VPN split-tunneling, and IPv4/IPv6 source family. An admin laptop probe is only a single vantage point.

### Step 4 — Separate ICMP and TCP

Run an ICMP test **without `-Port`** and a TCP test **with `-Port`**. Record each separately. If the two calls picked different IPs, re-test against one verified IP literal instead of filling out an invalid matrix.

### Step 5 — If TCP is False, verify where SYN stops

Inspect server listeners, firewall/flow logs, NAT mappings, forward/return routing, and packet captures matching source/dest/port/UTC. Do not disable the firewall or flush routes to test.

### Step 6 — If TCP is True, move up to TLS/HTTP/gRPC

Use `curl.exe`/`Invoke-WebRequest` against the real hostname/path without disabling certificate verification; record TLS errors, HTTP status, request ID, and proxy target. With multiple A/AAAA records, test each IP while keeping SNI.

### Step 7 — Verify before/after a narrow fix

If logs prove a policy wrongly denies the flow, adjust only the rule matching the specific source/dest/port/protocol/zone with approval. Verify **positive flows** pass and out-of-scope **negative controls** remain denied. Apply the same minimal-change principle to DNS/route/listener/TLS/app fixes.

### Step 8 — Report limitations and post-change verification

Document name/IP/source/interface/time, individual ICMP/TCP/TLS/HTTP results, matched rules/logs/captures, what was proven, and remaining gaps. Monitor under representative load/reproduction window; never declare “fixed” from a single post-change TCP connect True.

## 17. Tool-Selection Matrix by Symptom

| Symptom | First probe | Why |
| --- | --- | --- |
| Cannot resolve hostname | `Resolve-DnsName`, DNS server config | No IP yet to compare ICMP/TCP |
| Ping fails but HTTPS may work | `Test-NetConnection -Port 443` and HTTPS GET | Separate ICMP policy from TCP/HTTP |
| Ping passes, port 443 False | TCP listener + firewall logs + capture | ICMP does not test ports |
| Port 443 True, browser cert error | `curl.exe -v`/TLS logs | TCP passes; TLS identity/trust failed |
| Port 443 True, HTTP 503 | HTTP/edge/backend trace | 503 is an HTTP-layer result |
| Fails only over VPN | `SourceAddress`/`InterfaceAlias`/routes/DNS | Split DNS/tunnel/path |
| Only one IP of multiple A records fails | Per-IP TCP and HTTPS preserving hostname | Isolate a specific edge/route |
| IPv6 fails, IPv4 passes | A/AAAA, v6 routes, per-IP TCP/HTTPS | Different IPv4/IPv6 policies |
| DNS works, UDP service fails | UDP test / protocol-specific client | `-Port` does not test UDP |
| TCP connects then resets after idle | PCAP/flow logs and app keepalives | Short probe misses long-session timeouts |
| Only one user subnet fails | Probe from right source subnet + policy | Source/zone-specific rules or routes |
| Only gRPC fails, HTTPS GET passes | gRPC health/client, ALPN, trailers | HTTP/2 routing and RPC semantics |

## 18. Building a Repeatable Measurement Table

Record one row per probe:

| Field | Example | Reason |
| --- | --- | --- |
| `timestamp_utc` | 2026-12-08T09:00:00Z | Align packets/counters/app logs |
| `client` | Win11-Laptop-A, VPN enabled | Vantage and network context |
| `hostname` | app.example.com | Identify service |
| `remote_ip` | 203.0.113.20 | One DNS record may fail individually |
| `source_ip` | 192.0.2.10 | Source identity/route |
| `interface` | Ethernet | Path/VPN selection |
| `test_type` | ICMP Echo or TCP connect | Never mix protocols |
| `dest_port` | 443 for TCP only | Service port |
| `result` | Ping False, TCP True | Separate results |
| `tls_http` | cert valid / HTTP 200 if tested | Higher-layer verification |
| `evidence` | request ID, frame #, rule ID | Reproducible audit trail |
| `limit` | single IP, single point in time | Avoid overgeneralization |

Do not write “port open” solely from a request count or ping reply; record exact **source/dest/protocol** and timestamps.



## 19. Scenario A — Ping Fails Yet HTTPS Is Actually Healthy

**Hypothetical context:** A server `app.example.com` in a DMZ allows users to connect only over HTTPS and intentionally blocks ICMP Echo from the Internet. A user claims “ping doesn't work, you have to open ICMP before the web works”.

~~~text
09:00 UTC, source laptop 192.0.2.10
Resolve-DnsName A: app.example.com -> 203.0.113.20

Test-NetConnection app.example.com (ICMP):
  RemoteAddress=203.0.113.20, PingSucceeded=False

Test-NetConnection app.example.com -Port 443:
  RemoteAddress=203.0.113.20, TcpTestSucceeded=True

curl.exe -v https://app.example.com/health:
  TLS certificate verified, HTTP 200, valid health payload
~~~

**Analysis:** ICMP receives no Echo Reply, yet TCP/443, TLS, and HTTP all succeed from the same client. This **supports a restricted-ICMP configuration that does not affect HTTPS**. No firewall relaxation is needed if security policy intentionally blocks Echo and the objective is strictly web availability.

**Additional evidence if needed:** Firewall deny matched only ICMP Echo, allow matched TCP/443, and no app errors. If `/health` returns 200 while another business endpoint fails, test that exact API route; ping will not diagnose that layer.

**Report conclusion:** “ICMP Echo Reply was not confirmed from the test source; TCP/443 connect succeeded and HTTPS health returned 200 with a valid certificate. There is no evidence that blocked ping causes an application failure.”

## 20. Scenario B — Ping Passes, TCP/443 Does Not Connect

**Hypothetical context:** A newly deployed server responds to ping, yet browsers report they cannot connect.

~~~text
Client:
  PingSucceeded=True
  TcpTestSucceeded=False (203.0.113.20:443)

Server:
  Get-NetTCPConnection -State Listen -LocalPort 443 -> no listener
  App not started, or currently listening on port 8443
  Firewall has separate policies for 443/8443
~~~

**Analysis:** Passing ping only proves the host replies to Echo; TCP/443 failure may simply be **no process listening on 443** or an incorrect VIP/port mapping. Do not blame the firewall when the server listener is absent. If a packet capture shows RST/ACK from the host right after SYN, that proves active rejection; inspect the RST source and logs.

**Narrow fix:** Adjust the application listener or LB port mapping per the approved service contract rather than “opening all TCP ports”. Before switching 443→8443, verify URL/health checks, TLS certificates, reverse proxies, and security constraints.

**Acceptance check:** From the client, TCP/443 succeeds if 443 is the intended port; TLS and HTTP routes work; unauthorized ports remain blocked.

## 21. Scenario C — Both Ping and TCP Fail Due to Wrong VPN Route

**Hypothetical context:** A user works over a split-tunnel VPN. `app.example.com` resolves via internal DNS to private IP `10.60.20.25`; the VPN route for `10.60.20.0/24` was withdrawn after a policy change. The laptop still reaches the Internet normally over Wi-Fi.

~~~text
Source client:
  VPN: Connected
  DNS A: app.example.com -> 10.60.20.25
  Test-NetConnection ping -> False
  Test-NetConnection -Port 443 -> False
  SourceAddress/InterfaceAlias: Wi-Fi outside VPN or wrong route
  Route table: no specific route to 10.60.20.0/24 via VPN
~~~

**Analysis:** Both probes can fail because **the path to the private IP is not routed properly**, not because the backend is dead. Successfully pinging a public website also does not prove the VPN path to the application subnet is intact.

**Investigation:** Check DNS/routes from the exact VPN profile, prefixes/metrics, source address, and tunnel policy; compare against a colleague's machine with a working VPN route. Any route/VPN configuration change must follow change control; do not “test” by disabling security or exposing a private app to the Internet.

**Acceptance check:** Client source selects the right VPN interface/route, TCP/443 to the private IP completes, and HTTPS routes properly; off-VPN access remains restricted by policy.

## 22. Scenario D — DNS Has Two A Records, One Edge Fails

**Hypothetical context:** `app.example.com` returns `203.0.113.20` and `203.0.113.21`. `.20` has healthy TCP/443, whereas `.21` lost its listener or has a misapplied security rule. Users see intermittent failures depending on DNS selection.

~~~powershell
Resolve-DnsName -Name app.example.com -Type A

# Test each authorized IP individually, separating DNS selection from transport.
Test-NetConnection -ComputerName '203.0.113.20' -Port 443 -InformationLevel Detailed
Test-NetConnection -ComputerName '203.0.113.21' -Port 443 -InformationLevel Detailed

# Test HTTPS preserving hostname/SNI per IP (supported cURL builds).
curl.exe --resolve app.example.com:443:203.0.113.20 -v https://app.example.com/health
curl.exe --resolve app.example.com:443:203.0.113.21 -v https://app.example.com/health
~~~

**Evidence:** `.20` TCP True, TLS/HTTP 200; `.21` TCP False or separate TLS/HTTP failure. User DNS resolvers may alternate between IPs across attempts, and browsers maintain caches/existing connections.

**Analysis:** Saying “sometimes PingSucceeded is True” fails to identify **which edge is broken**. Gather per-IP/region logs, host listener/firewall state, selected backend, and bidirectional routing.

**Remediation:** Fix edge `.21` or drain/remove record `.21` per change control/TTL/rollback if mitigation is needed. Do not delete all A records or relax all firewall rules when only one edge is faulty.

**Acceptance check:** Every remaining published IP passes TCP/TLS/HTTP without regressions on the healthy edge.

## 23. Scenario E — TCP/443 True, Yet TLS Certificate Mismatch

**Hypothetical context:** Infrastructure updated an LB TLS listener. The TCP port remains open, but users receive certificate hostname mismatch errors.

~~~text
Test-NetConnection app.example.com -Port 443:
  TcpTestSucceeded=True

curl.exe -v https://app.example.com/health:
  TCP connected
  TLS peer certificate: missing SAN app.example.com
  TLS hostname verification: FAIL
  HTTP request: did not complete securely
~~~

**Analysis:** TCP connect passes, yet **TLS identity is wrong**. Whether ICMP ping is True or False does not explain a certificate mismatch. Causes include the hostname pointing to the wrong IPv4/IPv6 VIP, the LB serving a default cert, misconfigured SNI routing, or inconsistent cert/chain deployment.

**Verification:** Run cURL/OpenSSL with the exact hostname/SNI, inspect certificate Subject Alternative Names, chain/trust, listener, and edge IP. Never add `--insecure`/`-k` to force health checks to pass; that hides the defect and weakens security.

**Narrow fix:** Fix the TLS listener/certificate/vhost on the specific edge proven faulty. **Acceptance check:** TCP, TLS verification, and HTTP routing succeed; do not alter DNS/firewalls without related evidence.

## 24. Scenario F — TCP/443 True, Application Returns HTTP 503

**Hypothetical context:** Behind a reverse proxy, client TCP and TLS both pass, yet the API returns 503 because the backend pool has no healthy targets.

~~~text
Client:
  TcpTestSucceeded=True
  TLS cert valid
  GET /api/items -> HTTP 503
  response request-id=req-2459

Proxy logs:
  frontend 203.0.113.20:443 accepted
  upstream group app-backend: no healthy targets
  HTTP status=503, request-id=req-2459
~~~

**Analysis:** TCP/443 is healthy **only up to the frontend**. Root cause lies in target health, upstream application, or proxy-to-backend routing—not ICMP Echo policy. If proxy→backend TCP/8443 fails, that is a **separate flow**: proxy source, backend destination, and upstream port must be tested from the proxy's source/zone.

**Verification:** Check target group health checks, backend listener, firewall between proxy and backend, request ID, and app logs; avoid production POSTs when a health probe suffices.

**Conclusion:** “Client-to-LB TCP/TLS passes; HTTP 503 is generated by the proxy due to no healthy upstream targets; investigate the LB→backend hop separately.”

## 25. Scenario G — TCP/53 Is Not the Same as DNS UDP/53

**Hypothetical context:** A client fails to resolve `db.example.com` through a resolver. Operations runs `Test-NetConnection -ComputerName resolver -Port 53`, sees success, and concludes the DNS service cannot be at fault.

~~~text
Test-NetConnection 192.0.2.53 -Port 53:
  TcpTestSucceeded=True

Resolve-DnsName db.example.com -Server 192.0.2.53:
  times out on the query path under test
DNS/flow log:
  UDP/53 blocked by rule at an intermediate hop
~~~

**Analysis:** TCP/53 and UDP/53 are separate transports. Standard recursive DNS queries may use UDP; EDNS, TCP fallback, and DoT/DoH have distinct behaviors. `Test-NetConnection` does not test UDP. Hence TCP True **does not rule out UDP filtering**.

**Verification:** Identify the real resolver, record type and transport used, UDP/53 packet captures, and firewall verdicts instead of relying solely on a TCP port check. If policy changes are required, permit only the approved DNS flow and network zones; do not open all UDP traffic.

**Conclusion:** “TCP/53 connects, but DNS queries over the active transport still fail; fix the DNS resolver/UDP policy based on evidence.”

## 26. Scenario H — IPv4/TCP Passes, IPv6/TCP Fails

**Hypothetical context:** A website publishes both A and AAAA records. The IPv4 frontend runs smoothly; the IPv6 VIP lacks a default return route or TCP/443 ingress rule. Dual-stack browsers sometimes load via IPv4 fallback.

~~~text
A record:    203.0.113.20
AAAA record: 2001:db8:10::20

Test-NetConnection '203.0.113.20' -Port 443:
  TcpTestSucceeded=True

Test-NetConnection '2001:db8:10::20' -Port 443:
  TcpTestSucceeded=False

Client browser:
  Page may open after IPv4 fallback
~~~

**Analysis:** Sharing a hostname does not mean both address families share routes, firewalls, or listeners. An IPv6 `PingSucceeded=False` alone cannot prove TCP failure; here a **dedicated IPv6 TCP port test** reveals the transport discrepancy. Check IPv6 source, routes/ND, default gateway, IPv6 firewall, listener, and return path.

**Remediation:** Fix the proven IPv6 route/ACL/listener issue, or adjust AAAA under change control while evaluating IPv6-only users. Do not open `::/0` on all ports or disable IPv6 organization-wide.

**Acceptance check:** TCP/TLS/HTTP succeed per contract over each family, IPv4 shows no regressions, and out-of-scope negative controls remain denied.



## 27. Self-Check Exercises and Answers

### Exercise 1 — Which port does ICMP Echo test?

When running `Test-NetConnection -ComputerName app.example.com` without `-Port`, does the test check TCP/443 or ICMP?

**Answer:** Basic connectivity mode uses ICMP Echo (per tool/OS support), which has no destination TCP port. Ping success does not prove TCP/443 works.

### Exercise 2 — TCP/443 differs from HTTPS health

`Test-NetConnection app.example.com -Port 443` yields `TcpTestSucceeded=True`. Can you state HTTP 200 and certificate validity?

**Answer:** Not yet. TCP connect does not send a full TLS handshake with certificate validation or an HTTP request. You must test HTTPS against the exact hostname/path using a tool like `curl.exe`.

### Exercise 3 — Ping False, TCP True

Ping fails while TCP/443 succeeds from the same source IP to the same destination IP. Is this necessarily contradictory?

**Answer:** No. ICMP Echo can be blocked or rate-limited independently while TCP/443 is permitted. If HTTPS works properly, there is no need to open ping just to flip a Boolean.

### Exercise 4 — Ping True, TCP False

The server replies to ping, yet TCP connect to 8443 fails. Name three plausible hypotheses.

**Answer:** Wrong port or no listener running, firewall/ACL blocks only TCP/8443, or TCP routing/return path/policy differs from ICMP. You need listener checks, packet captures, and verdict logs rather than blaming the client solely from ping.

### Exercise 5 — Both False

If `PingSucceeded=False` and `TcpTestSucceeded=False`, is the IP definitely unreachable?

**Answer:** No. Both ICMP and TCP can be blocked independently by firewalls, or DNS/route/source could be wrong. Check `RemoteAddress`, `SourceAddress`, interface, DNS, and packet path first.

### Exercise 6 — Both True

Ping and TCP/443 succeed, yet the API returns HTTP 500. Should you loosen Windows Firewall?

**Answer:** Not by default. An L7 HTTP response was received; investigate the app/backend/database, request ID, and HTTP logs. Modify firewall rules only when evidence implicates a specific rule.

### Exercise 7 — Which command tests TCP?

Among the following commands, which tests TCP/3389?

~~~powershell
Test-NetConnection -ComputerName rdp.example.com
Test-NetConnection -ComputerName rdp.example.com -Port 3389
~~~

**Answer:** The second command. The first performs a basic ICMP check. Testing RDP/3389 should only be run against authorized systems, and TCP True does not prove RDP login works.

### Exercise 8 — Quiet vs. Detailed

Why is `-InformationLevel Quiet` unsuitable as sole evidence in a complex ticket?

**Answer:** It typically returns only a Boolean, omitting source/destination IP, interface, and context. Use `Detailed`, preserving warnings/errors, UTC timestamps, and application-layer results.

### Exercise 9 — DNS with multiple A records

A domain returns two A records. Could `PingSucceeded=True` on the first run and `TcpTestSucceeded=False` on the second be comparing two different endpoints?

**Answer:** Yes. Inspect `RemoteAddress` on each probe, test each IP literal within authorized scope, and preserve hostname/SNI when testing HTTPS.

### Exercise 10 — SourceAddress differs from what the server sees

The client reports `SourceAddress` `192.0.2.10`, while backend logs show source `198.51.100.5`. Are the logs definitely wrong?

**Answer:** No. SNAT/NAT gateways can translate source IP and port. Correlate NAT translation/flow logs and pre-/post-NAT 5-tuples.

### Exercise 11 — IPv4 vs. IPv6

TCP/443 to the A record is True, while to the AAAA record it is False. What should you check?

**Answer:** IPv6 source address/route/ND, IPv6 firewall, and listener/return path; do not treat IPv4 TCP/443 True as guaranteeing IPv6, and do not open `::/0` on all ports.

### Exercise 12 — VPN split-tunnel

A host outside VPN reaches the public edge (True), but inside VPN reaching the private A record returns False. Can you conclude the backend is definitely dead?

**Answer:** Not yet. Compare DNS, `RemoteAddress`, `SourceAddress`, `InterfaceAlias`, and routes/VPN policy; the route to the private subnet may be missing.

### Exercise 13 — TCP/53

`Test-NetConnection -Port 53` is True, yet DNS resolver queries time out. Is this illogical?

**Answer:** No. The command tests TCP/53, whereas DNS queries may use UDP/53, DoT, or DoH. Test the exact resolver/protocol and review flow logs.

### Exercise 14 — UDP/443 QUIC

TCP/443 is True, yet HTTP/3 in the browser fails. Has `Test-NetConnection` proven UDP/443 is allowed?

**Answer:** No. QUIC uses UDP, requiring QUIC/HTTP3 tools, UDP policy checks, and packet captures; a TCP probe does not verify UDP.

### Exercise 15 — TLS certificate mismatch

`TcpTestSucceeded=True`, and `curl.exe` reports the certificate does not match the hostname. Where could the root cause lie?

**Answer:** TLS listener/vhost/SNI/certificate SAN/trust or hitting the wrong edge IP. Never disable certificate verification to turn the failure into a “pass”.

### Exercise 16 — HTTP 503

Client TCP/TLS to the VIP succeeds, but the proxy returns HTTP 503 due to no healthy upstreams. Should you enable ICMP Echo on the VIP?

**Answer:** No. Check backend target health, proxy→backend connectivity, listener, and L7 logs; ICMP Echo does not fix upstream 503s.

### Exercise 17 — TCP SYN without SYN-ACK

Client capture shows SYN retransmissions; server capture shows no SYN. Is that enough to conclude firewall F blocked it?

**Answer:** Not yet. It suggests packets are not arriving at the server or captures missed them; check NAT mappings, routes/ACLs, and intermediate captures/flow logs to pinpoint the hop.

### Exercise 18 — Server sends SYN-ACK but client never receives it

What should be investigated first?

**Answer:** Return path, NAT mappings, asymmetric routing, stateful inspection, client-side ingress, and captures on the right interface/UTC window. Do not focus only on the server listener since the server already replied.

### Exercise 19 — SYN→RST/ACK

The client receives TCP RST/ACK right after SYN. Can you say the port is silently dropping packets?

**Answer:** No. Something actively rejected the connection (no listener or a REJECT policy). Identify the RST origin; a firewall can forge RST on the server's behalf.

### Exercise 20 — Windows listener on localhost

The server has a `127.0.0.1:443` listener and public IP ping is True; public client TCP/443 is False. Why?

**Answer:** A loopback listener does not directly accept traffic arriving on an external NIC. Inspect bind address, port publishing/LB, and firewalls per approved architecture.

### Exercise 21 — App uses a forward proxy

`Test-NetConnection -ComputerName origin.example.com -Port 443` is False, yet browser HTTPS via proxy succeeds. Is there a contradiction?

**Answer:** No. The PowerShell probe may go direct to origin while the browser uses a proxy that connects to the origin itself. Separate client→proxy and proxy→origin hops, each with its own source/port policies.

### Exercise 22 — Connection timeout after idle

A single TCP/443 probe is True, yet a long-lived gRPC stream resets after 60 seconds idle. Can you declare the TCP layer fully verified?

**Answer:** No. A short probe does not test idle timeouts/session expiration, TCP keepalives, HTTP/2 PING, or proxy/backend state. Gather flow timelines/captures and authorized long-lived tests.

### Exercise 23 — gRPC error while HTTPS GET is healthy

GET `/health` returns 200, while a gRPC call returns `grpc-status: 14`. Does TNC TCP True identify the cause?

**Answer:** It only supports that TCP connects. Inspect HTTP/2 ALPN, `grpc-status`/trailers, deadlines, backend method/routing, and service logs.

### Exercise 24 — Test-NetConnection -TraceRoute

One traceroute hop shows three asterisks. Is that definitely where TCP/443 is dropped?

**Answer:** No. TTL/Hop Limit/ICMP Time Exceeded may be filtered or rate-limited. Traceroute is not equivalent to the TCP port flow; use captures/flow logs along the real path.

### Exercise 25 — Controlled policy change

Once logs prove a rule wrongly denies TCP/8443 from an authorized subnet, what minimum details belong in the change?

**Answer:** Exact source identity/CIDR, destination IP/zone, TCP/8443, direction, NAT stage, rule priority/owner, logging, time window, and rollback. Test allowed positive flows and verify negative controls outside source/port/destination remain denied.

### Exercise 26 — Is the port open when PingSucceeded=False?

A script does `if (-not $icmp.PingSucceeded) { throw 'Host down' }` before testing the TCP port. What is the flaw?

**Answer:** The script treats ICMP Echo as an artificial prerequisite for TCP; it produces false negatives on servers that legitimately block ping. Record both results separately and never abort TCP checks on ICMP failure when the target is a TCP service.

### Exercise 27 — Does one pass represent the whole day?

TCP/443 is True at 10:00, yet failures happen under load from 16:00–17:00. What is the right conclusion?

**Answer:** The failure window has not been verified yet. Measure during the active load/window, capturing source group, selected IP, latency/error rate, and session state without launching unbounded probes that worsen the incident.

### Exercise 28 — Security when collecting PCAPs

A PCAP contains private IPs, hostnames, unencrypted HTTP cookies, and TLS metadata. Can you attach it to a public ticket?

**Answer:** No. Store it in an access-controlled repository, redact/tokenize sensitive items, enforce retention limits, and capture only necessary flows; never share credentials or TLS key material.

## 28. Layer-by-Layer Windows Diagnostic Report Template

~~~text
INCIDENT:
Ticket, owner, UTC timestamp, duration, and error rate:
Client device/OS/PowerShell version:
Source network, VPN status, proxy setting, and interface:
Application hostname, URL, method/path, protocol, and port:
Verbatim error message from user/app:
Recent DNS/firewall/VPN/LB/service changes?

DNS:
Client resolver, A, AAAA, CNAME, RCODE/cache:
Actual IP selected by app and TTL/split DNS/DoH:
Multiple IPs/edges? Tested per IP?

ICMP PROBE (separate):
Command and UTC timestamp:
ComputerName, RemoteAddress, SourceAddress, InterfaceAlias:
PingSucceeded, RTT if available, warnings/errors:
Matched exact IP/source with TCP probe?
Echo test limitations:

TCP PROBE (separate):
Test-NetConnection command with -Port:
RemoteAddress, RemotePort, SourceAddress, InterfaceAlias:
TcpTestSucceeded and warnings/errors:
TCP 5-tuple/source port if captured:
Packet capture: SYN, SYN-ACK, ACK, RST, retransmissions:
Server listener and firewall verdict/flow ID:
NAT mapping, forward/return routes if failed:

APPLICATION FOLLOW-UP:
TLS SNI, certificate trust/hostname, ALPN:
HTTP URL Host/path, status, request ID:
gRPC status/trailers if applicable:
Forward proxy/CDN/LB chosen upstream/target health:
UDP/53 or UDP/443 if actual protocol uses UDP:
Backend/service logs and business result:

HYPOTHESIS/CHANGE:
What is proven and first failing layer:
Unverified hypotheses:
Narrow change, source/dest/port/protocol/zone/owner:
Positive tests, negative controls, and regression checks:
Canary/time window, rollback, and stop criteria:

POST-CHANGE:
Retest on same client/source/RemoteAddress/port/UTC:
Separate Ping/TCP/TLS/HTTP results:
Error rate/p95 in previously failing window:
Rule verdict, listener/route/selected backend:
No impact on out-of-scope traffic:
Verifier, monitoring duration, and remaining limits:
~~~

**Example evidence-based conclusion:** “At 09:00 UTC on laptop A (SourceAddress 192.0.2.10, Ethernet), hostname `app.example.com` resolved to `203.0.113.20`. `Test-NetConnection` without `-Port` gave `PingSucceeded=False`; TCP/443 check to the same IP gave `TcpTestSucceeded=True`. cURL to the real hostname URL verified a valid certificate and `GET /health` returned HTTP 200. Results indicate ICMP Echo is unanswered while TCP/TLS/HTTP health works at test time. All API routes and peak hours remain unverified; there is no basis to open ICMP Echo to fix the app.”

## 29. Acceptance Checklist

- [ ] Title and content match objective: **ICMP Echo differs from TCP connect to a port**.
- [ ] Separated `Test-NetConnection` ping mode from `-Port` mode.
- [ ] Read `PingSucceeded` and `TcpTestSucceeded` independently without substituting one for the other.
- [ ] Recorded `ComputerName`, `RemoteAddress`, `SourceAddress`, `InterfaceAlias`, TCP port, and timestamp.
- [ ] Verified same destination IP when comparing ICMP/TCP; tested per IP when multiple A/AAAA exist.
- [ ] Checked DNS resolver, split DNS, DoH/cache, or IPv4/IPv6 selection when indicated.
- [ ] Distinguished Boolean `Quiet` from `Detailed` with context and build-dependent output.
- [ ] Checked source/interface/routes, VPN, and NAT mappings from the right network vantage.
- [ ] Did not treat ICMP traceroute as direct proof that a TCP port is blocked.
- [ ] Understood TCP/53 does not represent DNS UDP/53; TCP/443 does not represent QUIC UDP/443.
- [ ] Did not treat TCP True as proving TLS/HTTP/gRPC or backend origin health.
- [ ] When TCP is True yet the app fails, inspected certificate/SNI/Host/path/status and backend logs.
- [ ] When TCP is False, distinguished listener/RST from drop/SYN retransmissions and return-path issues.
- [ ] If packet capturing, ensured right interface, 5-tuple, NAT, UTC clock sync, and data security.
- [ ] Did not use ping failure to justify disabling Windows Firewall or opening any/any.
- [ ] Identified effective firewall profile/rule/zone before policy changes and preserved default deny.
- [ ] Every change has owner, approval, narrow scope, canary/rollback, and negative controls.
- [ ] Tested from the true source/client/subnet, not only an admin laptop or local loopback.
- [ ] Distinguished short TCP probes from long sessions subject to idle timeout, proxies, auth, and DBs.
- [ ] Tested real application behavior with read-only requests or test tenants without production side effects.
- [ ] Post-fix verification covers TCP, TLS, HTTP/business checks, and regressions at matching time/load.
- [ ] Report clearly states **what was proven, limitations, and follow-up checks**, avoiding generalization from a Boolean.

## 30. Summary of Result Interpretation

~~~text
Start from a specific endpoint:
  1) Which IP did DNS return? IPv4 or IPv6?
  2) Which source IP/interface and route/VPN apply?
  3) Did ICMP Echo reply? (an independent test)
  4) Did TCP connect to IP:PORT succeed?
  5) If TCP fails: SYN never left client, drop, RST, or return-path fault?
  6) If TCP passes: are TLS SNI/cert/ALPN valid?
  7) Are HTTP/gRPC business responses and selected backend healthy?
  8) Compare same source/path/time, apply narrow change, then verify post-change.
~~~

**Core principle:** **Ping tests ICMP Echo Reply reachability; `Test-NetConnection -Port` tests TCP connect to a destination port.** Neither test replaces the other, and neither alone confirms the entire application. Always preserve **selected hostname/IP, source/interface, timestamp, and protocol**, keep `PingSucceeded` separate from `TcpTestSucceeded`, and continue verifying DNS/routing, TLS, and HTTP via captures, logs, and controlled probes instead of disabling firewalls or guessing config changes.
