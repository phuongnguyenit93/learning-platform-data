# Using Test-NetConnection to Check TCP and Route Selection on Windows

When a user reports "this Windows machine cannot reach the API", immediately changing DNS, disabling firewalls, or disconnecting VPN can erase evidence of the root cause. First, answer three distinct questions: **which IP did the target name resolve to; which interface, source IP, and route does Windows intend to use; and does a TCP connection to that IP/port succeed?** The `Test-NetConnection` cmdlet helps gather this evidence, provided you pick the right mode and interpret outputs within their limits.

This lesson belongs to the **Diagnostic Toolkit** chapter of the `NETWORK_TROUBLESHOOTING` module. Its aim is practicing evidence-based isolation of DNS, IP, routing, TCP, TLS, and HTTP faults via measurements, packets, and logs instead of guessing config changes.

## 1. Learning Objectives

After this lesson, you will be able to:

- Test TCP reachability to a hostname or IP/port using `Test-NetConnection -Port`.
- Interpret `RemoteAddress`, `SourceAddress`, `InterfaceAlias`, `TcpTestSucceeded`, and `PingSucceeded`.
- Observe interface, source IP, and route selection with `-DiagnoseRouting`; distinguish route diagnostics from actual TCP testing.
- Correlate results with DNS, IPv4/IPv6 routing tables, adapter status, and packet traces on Windows.
- Build verifiable conclusions when Wi-Fi, VPN, firewalls, or backends could all contribute to a failure.

## 2. Scope and Modes of Test-NetConnection

`Test-NetConnection` is a PowerShell cmdlet in the `NetTCPIP` module on modern Windows versions. It offers these useful modes:

| Mode | Example Command | Question Answered | What It Does Not Prove |
| --- | --- | --- | --- |
| Basic check | `Test-NetConnection api.example.test` | How do DNS/ICMP behave toward the target? | Whether TCP/443 or HTTPS works |
| TCP check | `Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed` | Can TCP handshake with the chosen IP and port? | TLS, certificates, HTTP, or backend business logic |
| Route diagnostics | `Test-NetConnection -ComputerName 203.0.113.20 -DiagnoseRouting -InformationLevel Detailed` | Which source IP, interface, and route does Windows plan to use? | Whether packets complete the path or TCP succeeds |
| Quiet TCP check | `Test-NetConnection -ComputerName 203.0.113.20 -Port 443 -InformationLevel Quiet` | Did the TCP probe succeed or fail? | Specific reason why it failed |

**Essential rule to remember:** `-Port` and `-DiagnoseRouting` belong to **different parameter sets**, so they cannot be combined in one command. Run **two separate tests to the same IP**. Likewise, `-ConstrainInterface` and `-ConstrainSourceAddress` belong to route diagnostics; they do not force a `-Port` TCP probe over a specific interface.

Displayed fields may vary slightly across Windows versions depending on adapters, IPv4/IPv6, and connection state. Examples here show **illustrative, abbreviated** outputs.

## 3. Running Scenario: Laptop with Both Wi-Fi and VPN

An application on a Windows laptop calls `https://api.example.test/v1/orders`. The laptop is connected to corporate Wi-Fi and VPN simultaneously, and requests intermittently time out.

| Component | Example Value | Role |
| --- | --- | --- |
| Wi-Fi | IP `192.168.40.27/24`, interface index `14` | LAN network, gateway `192.168.40.1` |
| VPN | IP `10.8.0.27/24`, interface index `42` | Tunnel that may inject specific routes toward the API |
| Target hostname | `api.example.test` | Name called by the application |
| Lab target IP | `203.0.113.20` | IP returned by DNS in this scenario |
| Service | TCP `443` | HTTPS port to test |

The `.test` domain and `203.0.113.0/24` range are reserved for documentation. They are **not live public Internet systems you can probe directly**. When running commands, substitute an authorized lab name/IP; always look up interface indices on your actual host rather than copying `14` or `42` literally.

Suppose the default route goes via Wi-Fi, yet the VPN injects `203.0.113.0/24`. Windows can route `203.0.113.20` over VPN even while browser traffic to other Internet sites uses Wi-Fi. That is why you must measure the path **for the exact failing destination**.

~~~mermaid
flowchart LR
    A["Windows process"] --> B["DNS picks target IP"]
    B --> C{"Select route for target IP"}
    C -->|"Default route"| W["Wi-Fi, LAN source IP"]
    C -->|"Specific route"| V["VPN, tunnel source IP"]
    W --> D["Test TCP to target:443"]
    V --> D
    D -->|"Succeeded"| E["Check TLS and HTTP"]
    D -->|"Failed"| F["Capture, ACL, listener, return path"]
~~~

## 4. Checking DNS and TCP on the Source Host

### 4.1. Pin Down Target and Actual Process Environment

Record URL, hostname, port, timestamp with timezone, host/VM/container running the app, adapters, VPN state, and HTTP proxy if present. PowerShell running on the host may not reflect an app inside a container, VM, or configured with a forward proxy.

~~~powershell
# Check DNS answers for both address families
Resolve-DnsName api.example.test -Type A
Resolve-DnsName api.example.test -Type AAAA

# Check addresses, interfaces, and default gateways
Get-NetIPConfiguration

# Record timestamp for log correlation
Get-Date -Format o
~~~

`Resolve-DnsName` returns an answer at test execution time; the failing process could use cache, hosts files, private DNS, or pick IPv6 instead of IPv4. When multiple IPs exist, never assume the first returned IP is the exact one the app selected.

### 4.2. Testing TCP by Hostname and Reading Each Field

~~~powershell
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed
~~~

**Illustrative** output (fields vary by Windows build):

~~~text
ComputerName     : api.example.test
RemoteAddress    : 203.0.113.20
RemotePort       : 443
InterfaceAlias   : VPN
SourceAddress    : 10.8.0.27
PingSucceeded    : False
TcpTestSucceeded : True
~~~

Interpretation:

- `RemoteAddress` is the IP used by the TCP probe; `RemotePort` is the destination port.
- `SourceAddress` is the source IP selected by the client; `InterfaceAlias` shows the chosen adapter. Downstream NAT may change the IP/port seen by the server.
- `TcpTestSucceeded : True` proves the TCP handshake to **that IP/port at that instant** succeeded. It does **not** prove valid TLS certificates, right HTTP routes, healthy backends, or working business logic.
- `PingSucceeded : False` can coexist with `TcpTestSucceeded : True` because ping uses ICMP while the service uses TCP.
- `TcpTestSucceeded : False` only proves the probe failed to establish TCP. You cannot blame a firewall, missing listener, dead server, or missing return route without further evidence.

To isolate DNS from TCP, test the resolved IP literal directly:

~~~powershell
Test-NetConnection -ComputerName 203.0.113.20 -Port 443 -InformationLevel Detailed
~~~

Testing an IP skips hostname lookup, yet it also **does not test** TLS/SNI or HTTP Host. If the hostname fails while the IP succeeds, compare actual `RemoteAddress`, IPv4/IPv6 selection, DNS, and proxies before blaming DNS.

Quiet mode helps in screening scripts:

~~~powershell
$tcpOK = Test-NetConnection -ComputerName 203.0.113.20 -Port 443 -InformationLevel Quiet
if ($tcpOK) {
    'TCP connect succeeded'
} else {
    'TCP connect failed; collect detailed diagnostics'
}
~~~

A Boolean result does not identify **which segment** broke connectivity. On failure, use `-InformationLevel Detailed`, device logs, and captures to dig deeper.

## 5. Which Route Will Windows Pick?

### 5.1. Running DiagnoseRouting to the Same IP

~~~powershell
Test-NetConnection -ComputerName 203.0.113.20 -DiagnoseRouting -InformationLevel Detailed
~~~

Abbreviated example output if Windows picks VPN:

~~~text
RemoteAddress             : 203.0.113.20
SelectedSourceAddress     : 10.8.0.27
OutgoingInterfaceIndex    : 42
SelectedNetRoute          : ... DestinationPrefix : 203.0.113.0/24 ...
RouteDiagnosticsSucceeded : True
~~~

PowerShell may display `SelectedNetRoute` as a multi-line object showing `DestinationPrefix`, `NextHop`, `InterfaceIndex`, and metrics. Distinguish:

| Property | Reveals | Does Not Reveal |
| --- | --- | --- |
| `SelectedSourceAddress` | Source IP chosen by route diagnostics | What IP the server sees after NAT |
| `OutgoingInterfaceIndex` | Index of the expected egress interface | Whether packets traverse the gateway or VPN |
| `SelectedNetRoute` | Winning route selected | Whether bidirectional path works across all hops |
| `RouteDiagnosticsSucceeded` | Route-selection diagnostics succeeded | Whether TCP to the destination succeeds |

If the TCP check used a hostname while route diagnostics targeted a different IP, the two results cannot be compared directly. Take `RemoteAddress` from the TCP check and pass **that exact IP** to `-DiagnoseRouting` under the same network/VPN state.

### 5.2. Cross-Checking Interfaces and Routing Tables

~~~powershell
# Confirm IPv4 adapter indices, status, and metrics
Get-NetIPInterface -AddressFamily IPv4 |
    Select-Object ifIndex, InterfaceAlias, ConnectionState, InterfaceMetric |
    Format-Table -AutoSize

# Inspect prefixes, next hops, interfaces, and route metrics
Get-NetRoute -AddressFamily IPv4 |
    Select-Object DestinationPrefix, NextHop, InterfaceIndex, RouteMetric |
    Format-Table -AutoSize

# Classic IPv4 routing table
route print -4
~~~

Suppose two routes exist:

| Route | Interface | Consequence for `203.0.113.20` |
| --- | --- | --- |
| `0.0.0.0/0` via Wi-Fi gateway `192.168.40.1` | Index `14` | Default route; applies only when no more-specific route matches |
| `203.0.113.0/24` via VPN | Index `42` | Longer prefix match normally wins |

The core rule is **longest matching prefix wins**, followed by effective metric and tie-breakers among equal-prefix candidates. Both route metric and interface metric factor in. Hence a default route with metric 10 does not beat a `/24` route with metric 100. Inspect `SelectedNetRoute` to confirm what Windows actually chose.

Important caveats:

- Adapter status "Connected" only proves local link state, not destination reachability.
- An `On-link` route indicates the target is considered directly reachable on that interface; on VPN/tunnel adapters, next-hop representation can differ from Ethernet.
- If traffic actually uses IPv6, inspect `Get-NetRoute -AddressFamily IPv6`. `route print -4` omits IPv6 routes.
- Route policies, split-tunnel VPNs, interfaces/compartments, bound source addresses, and VM/container networking can alter route choices compared to naive expectations.

### 5.3. Querying Route Diagnostics Constrained to an Interface or Source IP

After retrieving the actual interface index on the host, you can run:

~~~powershell
# Diagnose routing only if constrained to VPN interface index 42
Test-NetConnection -ComputerName 203.0.113.20 -DiagnoseRouting -ConstrainInterface 42 -InformationLevel Detailed

# Diagnose routing only if constrained to the VPN source IP
Test-NetConnection -ComputerName 203.0.113.20 -DiagnoseRouting -ConstrainSourceAddress 10.8.0.27 -InformationLevel Detailed
~~~

These constraint flags help test hypotheses about routing and source selection; they **do not reconfigure Windows**. If diagnostics find no route matching those constraints, examine route/interface policies. Even if constrained route diagnostics succeed, still test TCP separately and check packets/middleboxes when errors occur. Never claim `-ConstrainInterface` "forces TCP port 443 over VPN" because it cannot be paired with `-Port`.

## 6. Correlating TCP and Route Evidence

Collect both measurements under identical conditions:

~~~powershell
Test-NetConnection -ComputerName 203.0.113.20 -Port 443 -InformationLevel Detailed
Test-NetConnection -ComputerName 203.0.113.20 -DiagnoseRouting -InformationLevel Detailed
~~~

| Observation | Sound Conclusion | Next Measurement |
| --- | --- | --- |
| TCP `True`, expected source IP/route | TCP to destination worked at measurement time | If app fails, inspect TLS, HTTP, and backend |
| Ping `False`, TCP `True` | ICMP did not reply yet TCP connected | Do not use ping failure as evidence HTTPS is down |
| TCP `False`, route unexpectedly picks VPN | Selected route differs from hypothesis; does not yet prove VPN blocked it | Inspect VPN policy, capture SYN, check device logs and return path |
| TCP `False`, route looks right | Local route selected cleanly yet connection failed | Capture at source/destination, check ACLs, RST, listener, and NAT |
| IP literal TCP `True`, hostname TCP `False` | Likely differs in chosen IP, IPv6, DNS, or proxy | Compare `RemoteAddress`, A/AAAA, proxy, timestamps |
| TCP `True`, HTTPS reports cert error | TCP works, TLS/identity has an issue | Check hostname, SNI, CA chain, certificate validity |
| TCP `True`, HTTP `502` or `504` | TCP reached endpoint; proxy/upstream may be failing | Correlate request IDs, gateway/proxy and backend logs |

Record exact timestamps: if VPN toggles or DHCP renews between runs, route and TCP results may reflect **two different network states**.

~~~mermaid
flowchart TD
    A["App reports connection error"] --> B["Verify hostname, IP, port"]
    B --> C{"TCP/port succeeds?"}
    C -->|"Yes"| D["Check TLS, HTTP, proxy, app logs"]
    C -->|"No"| E["DiagnoseRouting for same target IP"]
    E --> F{"Route and source IP match expectation?"}
    F -->|"No"| G["Inspect VPN, routes, interfaces, policies"]
    F -->|"Yes"| H["Capture SYN/SYN-ACK, check ACL, listener, return path"]
    G --> H
    H --> I["Conclude at evidence-backed fault boundary"]
~~~

## 7. Three Real-World Scenarios

### Scenario A — Ping Fails, TCP/443 Succeeds

Output shows `PingSucceeded=False` yet `TcpTestSucceeded=True`. The destination may ignore ICMP while still accepting TCP. If users still cannot open the API, check TLS and HTTP next:

~~~powershell
curl.exe -v -o NUL https://api.example.test/v1/orders
~~~

On Windows, `curl.exe` invokes the real curl binary rather than the PowerShell alias `curl`. Inspect connected IP, certificate details, and HTTP status. For sensitive APIs, choose safe methods/test targets; the illustrative command uses GET. **Never skip certificate verification** just to bypass TLS failures.

### Scenario B — API Times Out After Enabling VPN

Before enabling VPN, TCP/443 succeeds over Wi-Fi. After enabling VPN, `-DiagnoseRouting` selects index 42 and source `10.8.0.27`, and TCP turns `False`. Proven fact: the selected route changed at the same time TCP connectivity failed. You cannot blame the VPN/firewall yet without packet evidence.

~~~powershell
Get-NetIPInterface -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4 |
    Where-Object { $_.DestinationPrefix -in @('0.0.0.0/0', '203.0.113.0/24') }
route print -4
~~~

Collect packet captures on the laptop, VPN gateway, or VIP if authorized. If SYN leaves the laptop with no SYN-ACK, verify whether SYN reaches the target and whether replies have a return route. If RST appears, identify which endpoint/device sent the reset. Propose policy changes only once ACL logs/captures pinpoint the blocking point.

### Scenario C — Two Machines in the Same Office Give Different Results

Laptops A and B both resolve the hostname to `203.0.113.20`. TCP succeeds on A and fails on B. Both route over Wi-Fi, yet their source IPs or VLANs differ. Never conclude "the service is down" when A connects via TCP.

Log source IP, interface, subnet, VPN/proxy, and timestamps on both hosts. Check active TCP sockets on B during traffic:

~~~powershell
Get-NetTCPConnection -RemoteAddress 203.0.113.20 -RemotePort 443 |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
~~~

`Get-NetTCPConnection` only lists sockets **present at execution time**. Seeing zero rows does not prove SYN was never sent, because failed or closed connections disappear rapidly. Use an authorized packet capture tool (Wireshark, Packet Monitor, or approved tooling), then compare SYN, SYN-ACK, RST, and retransmissions with firewall/server logs.

## 8. Collecting a Repeatable Diagnostic Record

The PowerShell snippet below runs both probes against the exact same IP and summarizes useful fields. It **does not modify routes, DNS, or firewalls**:

~~~powershell
$destination = '203.0.113.20'   # Replace with authorized service IP
$port = 443
$measuredAt = Get-Date -Format o

$tcp = Test-NetConnection -ComputerName $destination -Port $port -InformationLevel Detailed
$routeDecision = Test-NetConnection -ComputerName $destination -DiagnoseRouting -InformationLevel Detailed

[pscustomobject]@{
    MeasuredAt                  = $measuredAt
    Target                      = ('{0}:{1}' -f $destination, $port)
    TcpTestSucceeded            = $tcp.TcpTestSucceeded
    RemoteAddress               = $tcp.RemoteAddress
    TcpSourceAddress            = $tcp.SourceAddress
    TcpInterfaceAlias           = $tcp.InterfaceAlias
    RouteDiagnosticsSucceeded   = $routeDecision.RouteDiagnosticsSucceeded
    RouteSourceAddress          = $routeDecision.SelectedSourceAddress
    RouteInterfaceIndex         = $routeDecision.OutgoingInterfaceIndex
    SelectedNetRoute            = $routeDecision.SelectedNetRoute
} | Format-List
~~~

For complete tickets, also add: measured app/process, hostname and DNS A/AAAA, actual IP used by the app, network/VPN/proxy, verbatim errors, timestamp and timezone, request ID, and supporting logs/captures if available. When DNS returns multiple IPs or clients retry across them, measure each IP separately instead of blending results.

### Example Conclusion Note

> **Symptom:** Laptop B times out calling `https://api.example.test/v1/orders` since 09:25 +07:00; Laptop A succeeds.
>
> **Observed:** B resolves hostname to `203.0.113.20`, TCP/443 fails; `-DiagnoseRouting` picks VPN index 42 and source `10.8.0.27`. A completes TCP over Wi-Fi. No capture yet from the VPN gateway.
>
> **Interim conclusion:** Failure occurs during TCP establishment from B over the VPN path. Insufficient evidence to blame firewall or backend. **Next test:** compare SYN packets on B and VPN gateway, check return routes and ACL policies for B's source IP.

## 9. Misconceptions to Avoid

| Misconception | Correct Usage |
| --- | --- |
| "Ping failed proves the server is broken" | Ping is ICMP; check `TcpTestSucceeded` on the actual service port |
| "TCP True proves HTTPS works" | TCP is transport only; check TLS/HTTP and app logs |
| "Default gateway is Wi-Fi so API always uses Wi-Fi" | A more-specific VPN route may match the service IP |
| "RouteDiagnosticsSucceeded True means the network is open" | Only proves local route selection ran, not TCP handshake |
| "ConstrainInterface forces port 443 over VPN" | That constraint applies to **route diagnostics mode**, never with `-Port` |
| "TCP False is definitely a firewall" | Could be bad route/return path, packet loss, RST, no listener, or overloaded target |
| "Testing hostname and testing IP are always identical" | DNS may return multiple IPs/IPv6; IP literals bypass name resolution |
| "Test-NetConnection on the host represents every app" | VMs, containers, proxies, VPNs, and socket binds can change paths |

## 10. Self-Check Exercises

**Exercise 1.** `PingSucceeded=False`, `TcpTestSucceeded=True` to `203.0.113.20:443`. Do you need to enable ICMP for HTTPS to work?

*Hint:* No evidence suggests ICMP is needed. TCP/443 connected; if the API still fails, move to TLS/HTTP and logs.

**Exercise 2.** Default route `0.0.0.0/0` over Wi-Fi has metric 10; route `203.0.113.0/24` over VPN has metric 100. Which route will destination IP `203.0.113.20` normally pick?

*Hint:* The `/24` route normally wins due to longer prefix match. Confirm with `SelectedNetRoute`, checking policies/context if results differ.

**Exercise 3.** `RouteDiagnosticsSucceeded=True` yet `TcpTestSucceeded=False`. Do these conflict?

*Hint:* No. Route diagnostics answers **which path Windows wants to send on**; TCP checks **whether a handshake completes**. Gather captures and logs to find where packets drop or are refused.

**Exercise 4.** Why should you pass the same IP literal when pairing two tests rather than using a hostname in one command and a random IP in the other?

*Hint:* A hostname can map to multiple IPs, include IPv4/IPv6, or change over time. Testing different addresses ends up testing different network paths.

## Key Takeaways

Short workflow: **confirm name/IP/port → test TCP with `-Port` → diagnose route to that same IP with `-DiagnoseRouting` → cross-check interface, source IP, VPN, and routing table → use captures/logs or TLS/HTTP checks to isolate the failing leg**. Every conclusion should cite the measurement, vantage point, timestamp, and the first boundary not yet proven healthy; that provides a safe, purposeful foundation for configuration changes.
