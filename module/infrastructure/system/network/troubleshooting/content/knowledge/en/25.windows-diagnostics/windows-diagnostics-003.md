# Checking Name Resolution with Resolve-DnsName and the Hosts File

A Windows host gets a timeout accessing `https://api.internal.example`, while a colleague's machine connects normally. A technician runs `nslookup api.internal.example`, sees the DNS server return `10.20.30.50`, and concludes DNS is fine. However, the failing machine has an entry in its **hosts file** pointing that name to an old IP `10.20.30.10`. The application may use that local result and send TCP SYN packets to a retired server. A correct DNS server response **does not prove the application chose the right IP**.

Conversely, `Resolve-DnsName` may return the right IP while a browser uses DNS-over-HTTPS (DoH), its own DNS cache, an HTTP forward proxy, or VPN split DNS, meaning PowerShell output does not reflect the request's actual path. You must distinguish **DNS server response**, **Windows resolver result**, **hosts mapping**, **cache**, and **the actual remote IP**.

This lesson belongs to the **Windows Diagnostics** chapter of the `NETWORK_TROUBLESHOOTING` module. Following module guidelines, we isolate faults using hypotheses and evidence across DNS, IP, routing, TCP, TLS, HTTP, packet captures, and logs rather than guessing configuration edits. This lesson focuses on **checking name resolution with Resolve-DnsName and the hosts file**, along with necessary controls.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Read A, AAAA, CNAME records and the key output fields of `Resolve-DnsName`.
2. Distinguish `-NoHostsFile`, `-DnsOnly`, `-Server`, `-CacheOnly`, and `-TcpOnly` modes.
3. Read the standard hosts file at `C:\Windows\System32\drivers\etc\hosts` without modifying it.
4. Spot stale mappings, comments, aliases, misnamed files with extensions, and IPv6 mappings.
5. Inspect DNS cache, per-adapter DNS servers, search suffixes, NRPT, and VPN split DNS.
6. Understand why browsers/DoH/proxies/app caches can produce results different from PowerShell.
7. Distinguish NXDOMAIN, NODATA, SERVFAIL, REFUSED, and timeouts from TCP/TLS/HTTP failures.
8. Verify the actual destination IP chosen by an application and isolate post-DNS faults.
9. Use read-only commands without flushing DNS or editing hosts by guesswork.
10. Write reports with comparison controls, inference limits, and remediation owners.

> **Safety:** Documentation addresses in `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, private addresses, and `*.example` hostnames in this lesson are illustrative. DNS/TCP probes generate traffic; test only on authorized systems. Never modify the hosts file, clear DNS cache, change DNS servers, disable VPN/DoH/proxies, or skip TLS verification on production. Output may expose internal domain names: protect data and share only necessary excerpts.

---

## 2. A Hostname Can Have Multiple Resolution Sources

```text
URL: https://api.internal.example/v1/health
      |
      v
Application selects name, proxy mode, cache or reused connection
      |
      +--- Browser cache or DoH?
      +--- Forward proxy resolves origin?
      |
      v
Windows name resolution path (if application uses it)
      |
      +--- Hosts file / DNS Client cache
      +--- DNS suffix, interface DNS servers, NRPT/VPN
      +--- A/AAAA/CNAME DNS queries
      +--- Some LLMNR/NetBIOS fallback cases
      |
      v
IP address chosen by application
      |
      v
Routing -> TCP or QUIC -> TLS -> HTTP/gRPC
```

These are **possible** sources/steps, not an immutable order across every Windows version, API, and application.

- `nslookup` is useful for querying a DNS server, but does not fully simulate hosts/application caches.
- `Resolve-DnsName` returns results according to the cmdlet's context and flags.
- Browsers may keep their own cache or use DoH; services may reuse open TCP connections.
- When a forward proxy is used, the client may only resolve the **proxy name** while the proxy resolves the origin.
- A VPN may configure its own DNS servers, NRPT, and suffixes.
- Multiple A/AAAA records: an app may choose a different IP than the first record printed.

**Ask precise questions:** which app, which name, when, which adapter/VPN, which resolver, which IP, and which step failed?

## 3. Standardizing Symptoms Before Measuring

| Attribute | Hypothetical example | Purpose |
|---|---|---|
| Windows host | `client-win-17` | Identify affected machine |
| Application | Browser/agent/Windows service | Resolvers and caches differ |
| URL | `https://api.internal.example:443/v1/health` | Record exact hostname, port/path |
| Timestamp | `2026-12-08T10:20:00+07:00` | Correlate TTL, VPN, DNS logs |
| Network | Corporate Wi-Fi + VPN | Split DNS and adapter differences |
| Expected DNS | `10.20.30.50` confirmed by owner | Never guess expected IP |
| Actual error | Resolve error/TCP timeout/TLS error/HTTP 403 | Select diagnostic layer |
| Scope | Single laptop, subnet, or org-wide | Bound the blast radius |

An HTTP 403 with a request ID shows the request reached an HTTP endpoint, even if it hit the wrong backend; it is completely different from failing to resolve a name.

## 4. Resolve-DnsName: Commands and Output

The cmdlet is commonly available on modern Windows via the `DnsClient` module, though module/flag support can vary across OS/PowerShell versions.

```powershell
# Query name using the cmdlet's default behavior
Resolve-DnsName -Name "api.internal.example"

# Distinguish IPv4 and IPv6
Resolve-DnsName -Name "api.internal.example" -Type A
Resolve-DnsName -Name "api.internal.example" -Type AAAA

# Query alias record
Resolve-DnsName -Name "api.internal.example" -Type CNAME
```

Hypothetical output:

```text
Name                    Type TTL Section IPAddress
----                    ---- --- ------- ---------
api.internal.example    A    120 Answer  10.20.30.50
```

Field meanings:

- `Name`: name in the response, which may differ from the query when CNAMEs exist.
- `Type`: record type such as A, AAAA, CNAME, TXT, MX, SRV, PTR…
- `TTL`: TTL from the record/response context; does not guarantee apps cache for that exact duration.
- `Section`: Answer/Authority/Additional depending on returned records.
- `IPAddress`: A/AAAA address; `NameHost` holds the target name for CNAME/PTR.

**Command success does not prove** TCP/443, TLS, or HTTP work, or that the app actually used that IP.

### 4.1. Different record types

| Type | Meaning | Misconception to avoid |
|---|---|---|
| A | IPv4 | App definitely selects IPv4 |
| AAAA | IPv6 | IPv4 does not exist |
| CNAME | Alias to another name | CNAME is an IP |
| PTR | Reverse name | Valid PTR is mandatory for HTTPS |
| MX | Mail exchanger | HTTP clients use MX by default |
| SRV | Service discovery metadata | Every app queries SRV |
| TXT | Custom metadata | TXT dictates TCP routing |

A hostname can have multiple A/AAAA records; the IP chosen by an app may differ from display order due to resolver/cache/Happy Eyeballs. Verify the actual remote IP before concluding.

### 4.2. Recording information in reports

```powershell
(Get-Date).ToString("o")

Resolve-DnsName -Name "api.internal.example" -Type A |
    Format-Table Name, Type, TTL, Section, IPAddress -AutoSize
```

Include hostname, DNS server/VPN context, timestamp, and record type. Two queries taken minutes apart are not the same snapshot.

## 5. Windows Hosts File: Path and Syntax

Location:

```text
C:\Windows\System32\drivers\etc\hosts
```

This is a plain text file **with no `.txt` extension**. Illustrative content:

```text
# Static mappings for an approved lab
127.0.0.1       localhost
::1             localhost
10.20.30.10     api.internal.example api-old.internal.example
2001:db8:20::7  ipv6-lab.internal.example
```

- Lines starting with `#` are comments.
- Fields are typically separated by spaces/tabs; multiple aliases can follow the IP address.
- Hosts has no ports/paths, DNS TTLs, CNAMEs, wildcard zones, or DNSSEC.
- IPv4 and IPv6 mappings are independent; the server at an IP must still present a matching TLS certificate/Host.
- The hosts file is a static mapping source, not proof about DNS servers as a whole.

### 5.1. Standard read-only commands for hosts

```powershell
$hostsPath = Join-Path $env:SystemRoot "System32\drivers\etc\hosts"

Get-Content -LiteralPath $hostsPath

Select-String -LiteralPath $hostsPath -Pattern "api.internal.example"
```

`Select-String` can match comments or substrings of longer names. Read the full line and verify syntax rather than assuming a mapping is active just because the string appears.

### 5.2. Common pitfalls

- Stale mappings left behind after migrations.
- Commented lines that operators believe are active.
- Aliases after the primary name getting overlooked.
- A new `hosts.txt` created alongside the real `hosts` file.
- Windows Explorer hiding extensions, causing the wrong file to be edited.
- Duplicate entries for the same hostname or across IP families.
- EDR/endpoint management automatically restoring the file per policy.
- Malware or unauthorized changes hijacking names.

**Do not delete unfamiliar mappings by guesswork.** Record owner, change history, and current behavior before proposing an edit.

## 6. Isolating with -NoHostsFile

`-NoHostsFile` tells resolution to skip the hosts file, helping isolate one mapping source.

```powershell
# A: default Resolve-DnsName behavior
Resolve-DnsName -Name "api.internal.example" -Type A

# B: exclude hosts file from resolution
Resolve-DnsName -Name "api.internal.example" -Type A -NoHostsFile
```

Hypothetical results:

```text
Resolve-DnsName default:           10.20.30.10
Resolve-DnsName -NoHostsFile:      10.20.30.50
hosts file entry:                 10.20.30.10 api.internal.example
```

Three consistent pieces of evidence **support** a hosts override within the cmdlet's context. Yet you still need to verify which IP the application used at failure time. A browser using DoH or a proxy's upstream resolver may yield a different result.

**Important:** `-NoHostsFile` only excludes the hosts file from that lookup; it does not guarantee bypassing all DNS caches, NRPT, resolver policies, or querying the authoritative server directly. To see what a specific DNS server returns, query with `-Server`.

### 6.1. What if both commands return the same IP?

That does not prove the hosts file is empty. The mapping could be commented out, misspelled, IPv6-only, or identical to current DNS. If hosts has multiple lines/aliases, read the file and compare per name and family. Never claim hosts has no effect on any app solely because two A lookups matched.

### 6.2. Verifying exact names

Compare `api.internal.example`, `api.internal.example.` (trailing dot), and the short name `api` if the app uses it. Queries may follow different suffix searches. Near-identical names, Unicode/IDN characters, or trailing dots must be recorded verbatim; do not normalize names while capturing evidence.

## 7. Resolve-DnsName Options Are Not Equivalent

| Option | Question the probe addresses | Do not infer |
|---|---|---|
| `-DnsOnly` | Restricts fallback mechanisms like LLMNR/NetBIOS, preferring DNS per parameter semantics | Automatically skips hosts/cache |
| `-NoHostsFile` | Ignores the hosts file | Queries authoritative DNS directly |
| `-Server "10.20.0.53"` | Queries a specific DNS server | Real Windows services/browsers always use that server |
| `-Type A` | Queries IPv4 record | Application does not use IPv6 |
| `-Type AAAA` | Queries IPv6 record | IPv4 does not exist |
| `-CacheOnly` | Inspects cached data per cmdlet | Current network DNS answer |
| `-TcpOnly` | Uses TCP for DNS query | UDP/53 also succeeds |
| `-QuickTimeout` | Uses shorter timeout | Real clients share the same timeout |

Commands testing individual assumptions:

```powershell
Resolve-DnsName -Name "api.internal.example" -Type A -DnsOnly
Resolve-DnsName -Name "api.internal.example" -Type A -NoHostsFile
Resolve-DnsName -Name "api.internal.example" -Type A -Server "10.20.0.53"
Resolve-DnsName -Name "api.internal.example" -Type A -CacheOnly
```

Each probe asks a **different question**. When combining findings, record flags, IP family, timestamp, network profile, and queried DNS server. Flag support and DNS behavior can vary by Windows/IP stack; check `Get-Help` on an authorized host if the cmdlet rejects a parameter.

### 7.1. Querying a DNS server directly with an FQDN

```powershell
Resolve-DnsName -Name "api.internal.example." -Type A -Server "10.20.0.53" -DnsOnly -NoHostsFile
```

The trailing dot marks an absolute FQDN in DNS and reduces search-suffix ambiguity. Still, this is only **the specified server's response**, not proof of which DNS server the application uses under NRPT/DoH/proxy rules.

### 7.2. Two different DNS servers can both match design

Suppose internal DNS returns A `10.20.30.50` while public DNS returns NXDOMAIN. With split-horizon zones, this may be intentional. A resolver over VPN may see a different view than Wi-Fi DNS. Do not decide “whichever server returns the IP I want is right”; verify with zone/record owners, client subnet, VPN, and conditional forwarding.

## 8. DNS Client Cache: State at Capture Time

Windows DNS Client can cache positive responses as well as negative responses. Additionally, browsers and runtimes may keep private caches or reuse open connections.

```powershell
# Inspect DNS Client cache if cmdlet is supported
Get-DnsClientCache

# Basic Windows utility equivalent
ipconfig /displaydns

# Check whether the cmdlet finds cached data for a name
Resolve-DnsName -Name "api.internal.example" -Type A -CacheOnly
```

**Pitfalls:**

- A cache entry is not necessarily a fresh DNS response from the network.
- Remaining TTL is a snapshot that may expire before the app makes its next request.
- Browser caches do not necessarily appear in the Windows DNS Client cache.
- Seeing no entry does not prove the app never resolved the name.
- The hosts file can influence local resolution/cache representations; cross-check the real file.
- Negative caching after NXDOMAIN can perpetuate errors briefly even after the zone owner creates the record.

### 8.1. Stale cache or stale hosts mapping?

Example:

```text
DNS server current A:    10.20.30.50
Client default A:        10.20.30.10
Client cache:            10.20.30.10
Hosts file:              10.20.30.10 api.internal.example
App remote endpoint:     10.20.30.10
```

With multiple candidate sources, you cannot blame “only cache” when hosts also points to the old IP. `-NoHostsFile` plus reading the hosts file separates the sources; the app's remote address confirms which entry was used.

### 8.2. Do not flush cache as a first step

`ipconfig /flushdns` and `Clear-DnsClientCache` **mutate state**, potentially destroying evidence and affecting other host apps. Do not flush out of habit whenever “DNS looks wrong”. Only do so when owner-approved, after capturing pre-change state, understanding impact, and having a post-check plan.

If you truly need to prove cache is the culprit, compare outputs/TTL/timestamps, query the target server, and verify the actual remote IP before performing controlled remediation.

## 9. DNS Servers Configured Across Multiple Adapters

A laptop may have Ethernet, Wi-Fi, VPN, vEthernet/Hyper-V, and IPv6 interfaces, each with its own DNS servers.

```powershell
# List DNS servers across all adapters
Get-DnsClientServerAddress

# By IP family
Get-DnsClientServerAddress -AddressFamily IPv4
Get-DnsClientServerAddress -AddressFamily IPv6

# Inspect interfaces, IPs, gateways
Get-NetIPConfiguration

# Per-interface DNS client settings
Get-DnsClient
```

Hypothetical output:

```text
InterfaceAlias  AddressFamily  ServerAddresses
--------------  -------------  ---------------
Wi-Fi           IPv4           {192.0.2.53}
VPN Corp        IPv4           {10.20.0.53, 10.20.0.54}
Ethernet        IPv6           {2001:db8:20::53}
```

Do not assume Windows always sends every DNS query to the first DNS server of the adapter holding the default route. Name Resolution Policy Table (NRPT), connection-specific suffixes, interface states, and VPN split DNS can alter resolver selection by **name**.

### 9.1. Additional read-only commands

```powershell
Get-NetIPInterface -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
```

A route to the **DNS resolver's IP** must exist, yet a valid route does not prove UDP/TCP 53 is unblocked. If packet captures show no query, check cache, browser DoH, proxy, or wrong interface binding.

### 9.2. Why testing on an admin machine instead of the failing client is insufficient

An admin machine may have different DNS/GPO/NRPT/VPN states, DNS caches, and client subnets. Split DNS can also depend on source address. Run tests on **the affected client** or an environment with the matching profile, then compare against a healthy machine as a control rather than generalizing backward.

## 10. Suffix Search, NRPT, and VPN Split DNS

Windows has domain settings such as primary DNS suffix, connection-specific suffixes, and search suffix lists. Short names may be expanded according to configuration.

```powershell
# System-wide DNS client settings, including suffix list where present
Get-DnsClientGlobalSetting

# Per-interface settings/suffix
Get-DnsClient

# NRPT policy if supported by the OS
Get-DnsClientNrptPolicy
```

Example:

```text
Input in app:       api
Possible expansion: api.corp.internal.example
VPN DNS server:     10.20.0.53
Outside-VPN DNS:    192.0.2.53
```

If the app sends `api` while the operator queries `api.internal.example`, the two are testing **different names**. Record the exact name from app configuration/logs.

### 10.1. Questions to answer about NRPT

- Which namespace matches the policy, e.g., `.internal.example`?
- Which DNS server applies to that namespace?
- Is NRPT currently active under VPN/device policy?
- Is the queried name an absolute FQDN or expanded via suffixes?
- Does the browser/app actually follow Windows resolver policy?
- Was a DNS entry cached before the VPN connected?

**Do not delete NRPT rules or disable VPN** just to compare results; those policies may be enforcing security controls.

### 10.2. Comparing short names and trailing-dot FQDNs

```powershell
Resolve-DnsName -Name "api" -Type A
Resolve-DnsName -Name "api.internal.example" -Type A
Resolve-DnsName -Name "api.internal.example." -Type A
```

A trailing dot indicates a DNS absolute name. If results differ, examine suffixes/policies/caching instead of claiming DNS servers are “random”. Applications may handle trailing-dot absolute names differently in TLS/HTTP; this is a DNS diagnostic probe, not an instruction to alter production URLs.

## 11. DNS-over-HTTPS, Browsers, and Private Resolvers

Windows, browsers, or apps can use DoH over HTTPS/443. When that happens:

- A packet capture filtering only UDP/53 may **show zero queries** even though the app resolves names.
- PowerShell `Resolve-DnsName` and the browser can use different resolvers/caches.
- Clients may keep using an old IP on existing connections even after DNS records change.
- A browser may enforce DNS protection policy; disabling DoH “to test” can violate security baselines.
- A valid DNS answer from Windows Client does not prove the browser used it.

Collect: app/version, DoH setting if authorized to view, Windows resolver output, per-request browser/app logs, proxy status, and actual remote IP. Never cite “no DNS UDP 53 seen” as proof that an application performed no name resolution.

## 12. Comparing with nslookup

`nslookup` is generally a tool that sends DNS queries directly to a resolver and does not fully represent the hosts file or caching/policy layers used by every application.

```powershell
# DNS query using nslookup's default server
nslookup api.internal.example

# Query a specific server
nslookup api.internal.example 10.20.0.53

# Compare with the Windows cmdlet path
Resolve-DnsName -Name "api.internal.example" -Type A
```

If `nslookup` returns `10.20.30.50` while `Resolve-DnsName` returns `10.20.30.10`:

1. Read the hosts file at the canonical path; check comments and aliases.
2. Compare with `-NoHostsFile`.
3. Inspect Windows DNS Client cache and timestamps.
4. Check per-adapter DNS servers, NRPT, and VPN state.
5. Verify the actual IP used by the application.

**No single command perfectly simulates** browsers, services, proxies, and the entire network path.

## 13. Types of DNS Error Results

| Result | Suggested interpretation | Distinguishing check |
|---|---|---|
| NXDOMAIN | Server/view reports name does not exist | Name/suffix, zone, negative cache |
| NOERROR with no A record | Name may exist but lacks A (NODATA) | AAAA/CNAME, record type |
| SERVFAIL | Server failed to complete query processing | Upstream DNS, DNSSEC validation, server logs |
| REFUSED | Server denied query by policy | DNS server ACL/view/client source |
| Timeout | No timely reply received | Reachability, UDP/TCP 53, VPN/ACL |
| Unexpected A record | Hosts/cache/split DNS/rollout | Default vs `-NoHostsFile` vs `-Server` |
| AAAA only | IPv6 may be preferred | IP family, v6 routes/service |
| Multiple A/AAAA | DNS balancing/multihoming | Actual IP chosen by app, backend health |
| CNAME without target | Alias chain lacks final record | DNS owner/zone |
| DNS OK, TCP fails | Post-resolution fault | Route, proxy, firewall, listener |
| DNS OK, TLS fails | SNI/CA/cert/endpoint | TLS logs / certificate SAN |
| DNS OK, HTTP 403 | Authorization/allowlist | App/gateway request ID |

### 13.1. NXDOMAIN vs. NOERROR/NODATA

- NXDOMAIN means the name is reported **non-existent** in the queried DNS server/zone/view.
- NOERROR/NODATA means the name may exist, but lacks a record of the **queried type**—for example, no A record while an AAAA exists.

Do not say DNS is completely down because `-Type A` returned no Answer. Always record record type, server, response code, and timestamp.

### 13.2. PowerShell errors do not always print as a table

`Resolve-DnsName` may emit error records with category/message; wording varies by Windows version, network policy, and response. When documenting, record the full command, timestamp, server, and sanitized error class/message rather than copying only a short snippet like “DNS name does not exist”.

## 14. DNS Runs Over UDP, TCP, or Other Transports

Traditional DNS typically uses UDP/53 and falls back to TCP/53 when needed. Some environments use DoT/TCP853, DoH/HTTPS443, or DoQ/UDP853. Therefore:

- `ping DNS_SERVER` tests ICMP only, not DNS service health.
- `Test-NetConnection -Port 53` tests TCP/53, not UDP/53.
- `Resolve-DnsName -Server` queries the DNS server using the cmdlet's transport.
- `-TcpOnly` tests DNS over TCP, **not** DNS over UDP.
- Large responses/EDNS0/truncation can cause protocol and reply-path differences.

```powershell
Resolve-DnsName -Name "api.internal.example" -Type A -Server "10.20.0.53"

# Compare using TCP DNS (within authorized scope)
Resolve-DnsName -Name "api.internal.example" -Type A -Server "10.20.0.53" -TcpOnly
```

If UDP and TCP DNS differ, investigate firewall/server transport/EDNS0/fragmentation/policy; **do not open UDP/TCP 53 broadly** just because one test failed under source-scoped ACLs.

## 15. From DNS to TCP: Test-NetConnection

DNS returning an IP does not prove that IP serves the port the application needs. When authorized to probe, run:

```powershell
Resolve-DnsName -Name "api.internal.example" -Type A

Test-NetConnection -ComputerName "api.internal.example" -Port 443 -InformationLevel Detailed
```

Hypothetical output:

```text
ComputerName       : api.internal.example
RemoteAddress      : 10.20.30.10
RemotePort         : 443
InterfaceAlias     : VPN Corp
SourceAddress      : 10.20.4.18
TcpTestSucceeded   : False
```

Fields vary by OS and path. If `Resolve-DnsName` returns `10.20.30.50` while `Test-NetConnection` connects to `10.20.30.10`, first check hosts/cache/NRPT/app resolution and the timestamps of both commands.

### 15.1. Testing the IP directly to isolate name resolution

```powershell
# TCP to the exact IP authorized for testing by the DNS owner
Test-NetConnection -ComputerName "10.20.30.50" -Port 443
```

If the direct IP test PASSes while the hostname test FAILs, investigate name resolution and address selection. However, `Test-NetConnection` tests TCP only; **it does not verify TLS SNI/certificate or HTTP Host**. An IP having a listener does not mean HTTPS with the hostname will succeed.

### 15.2. TCP fails even after IP is right

Possible causes:

- Wrong route/default gateway/VPN.
- Firewall/egress policy or DNS-based allowlist.
- Backend IP not listening on TCP/443.
- Server lacks a return route to the source.
- Public NAT/source differs from allowlist.
- Proxy is mandatory, and direct TCP to origin is blocked by design.
- IPv6 route/ICMPv6 PMTU or firewall differs from IPv4.

Never edit the hosts file to work around an error that happens **after DNS already returned the right IP**.

## 16. Confirming the Application's Actual Socket/IP

For live TCP connections, PowerShell can observe:

```powershell
# Inspect TCP connections to the target port under investigation
Get-NetTCPConnection -RemotePort 443 |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

# Inspect process details for an observed PID when authorized
Get-Process -Id 12345
```

Replace the example PID with the real PID when authorized. Never post raw command lines/tokens/process environments into tickets.

**Observation limits:**

- Connections may open and close faster than the command runs.
- Browsers/HTTP2 use connection pools; a new request may not open a new socket.
- Apps behind a proxy show the **proxy IP** as remote address, not the origin.
- IPv4/IPv6, QUIC UDP/443, and TLS/HTTP3 are not represented by the TCP/443 table.
- An app may use a separate worker process for connections; correlate PID with request IDs or logs.
- Socket local IP may differ from the public source seen after SNAT.

Therefore, socket evidence must be correlated with timestamps, app/proxy logs, and network routes.

## 17. TLS and HTTP: Separating Identity Errors from Name-Resolution Errors

Once a hostname yields an IP and TCP connects, TLS uses hostname/SNI to select the virtual host and validate the certificate SAN/chain. Even if hosts points to a valid server, TLS **hostname mismatch** can still occur if that server/vhost is not configured for the original name.

On Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`. Call `curl.exe` when you need executable cURL flags:

```powershell
# Read-only HTTP HEAD precheck on an authorized endpoint, keeping default TLS verification
curl.exe --verbose --connect-timeout 5 --max-time 15 --head "https://api.internal.example/health"
```

Observe:

- Remote IP or proxy used per verbose output and cURL build.
- TLS handshake/SNI, certificate trust, and ALPN where displayed.
- HTTP status from gateway/origin.
- Exit code, timeout, proxy CONNECT, or redirects.
- If redirected to another hostname, resolve the new hostname too.

**Never use `curl.exe -k`/`--insecure` to force a PASS result.** TLS certificate errors can reflect wrong IP/backend selection, SNI/virtual host, CA, or mTLS; the next step is inspecting logs and security validation, not disabling checks.

### 17.1. Testing a specific IP while preserving the TLS hostname

Over an **authorized direct path**, you can test a specific backend/edge:

```powershell
curl.exe --resolve "api.internal.example:443:10.20.30.50" --head --connect-timeout 5 --max-time 15 "https://api.internal.example/health"
```

Meaning:

- The URL still supplies the hostname for Host/SNI and validation.
- cURL applies a temporary mapping **inside the tool**, without touching the hosts file.
- If a proxy is used, the proxy may resolve the origin itself; client-side `--resolve` does not guarantee the proxy uses that backend.
- HEAD does not verify large body transfers or full business workflows.
- If a pinned IP succeeds while default fails, still check hosts/cache/DNS policy, load balancing, and proxies before concluding.

Never force a direct path against security policy, and never use IP-override flags to bypass CDNs/allowlists without authorization.

### 17.2. HTTP status codes are not DNS failures

| HTTP/TLS result | Layer to inspect first |
|---|---|
| TLS hostname mismatch | SNI/cert SAN/selected destination |
| TLS unknown CA | Trust chain/proxy inspection |
| HTTP 301/302 | Redirect target DNS and URL |
| HTTP 401 | App authentication |
| HTTP 403 | Authorization/remote IP allowlist/WAF |
| HTTP 407 | Proxy authentication |
| HTTP 502/504 | Proxy upstream routing/TLS/timeouts |
| HTTP 200 with truncated body | Transfer/content integrity/app |
| TCP connect fails | Route/firewall/backend/return path |
| Could not resolve host | Client/app or proxy resolution per output |

Wrong DNS can **indirectly** cause TLS/HTTP errors (by hitting the wrong backend), yet each layer still needs its own evidence.

## 18. Proxy Paths and Origin Name Lookups

Diagram:

```text
Windows client
  |
  | TCP/TLS to proxy.internal.example:8080
  v
Forward proxy
  |
  | proxy-side DNS for api.internal.example
  | TCP/TLS to origin 10.20.30.50:443
  v
Origin service
```

If an app is configured to use a proxy, `Resolve-DnsName api.internal.example` on the **client** is not necessarily the DNS lookup the **proxy** performs. Record:

1. Is the app configured for a proxy? Applied via system, WinHTTP, browser, or environment?
2. Does the client resolve the **proxy** name successfully?
3. Does the proxy receive CONNECT/HTTP requests?
4. Which origin IP does the proxy's upstream DNS return?
5. Does the proxy use a different cache, zone, or NAT?
6. Was HTTP 403/407/502 generated by the proxy or the origin?

A few read-only orientation commands:

```powershell
# Windows WinHTTP proxy settings; do not modify
netsh winhttp show proxy

# DNS for the proxy hostname if known
Resolve-DnsName -Name "proxy.internal.example" -Type A

# TCP to proxy if authorized
Test-NetConnection -ComputerName "proxy.internal.example" -Port 8080
```

**WinHTTP proxy settings do not necessarily equal browser proxy/PAC/WPAD.** Apps can use WinINET, WinHTTP, env vars, or custom proxies. Do not conclude “no proxy” simply because `netsh winhttp show proxy` shows Direct.

## 19. IPv4 and IPv6: One Hostname, Two Network Paths

Windows can resolve both A and AAAA:

```powershell
Resolve-DnsName -Name "api.internal.example" -Type A
Resolve-DnsName -Name "api.internal.example" -Type AAAA

Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
```

Hypothetical case:

```text
A record     : 10.20.30.50
AAAA record  : 2001:db8:20::50
IPv4 TCP/443 : PASS
IPv6 TCP/443 : FAIL (missing route or policy)
```

A browser may try IPv6 first or in parallel, then fall back via its own logic. If DNS A is correct yet users still experience timeouts, do not ignore AAAA and the IPv6 path.

**Do not delete AAAA records or disable IPv6 system-wide by guesswork.** Verify the IP used by the app, IPv6 policy/routes, server listener, and ICMPv6 Packet Too Big if MTU symptoms appear. Use `curl.exe -4` or `curl.exe -6` as controls over authorized paths; if using a forward proxy, family flags may apply only to the client→proxy hop.

## 20. When Do DNS Search Suffixes Cause Confusion?

An app calls `https://api/`, while the operator inspects `api.internal.example`. Depending on the DNS suffix list and connection-specific suffixes, Windows may expand the short name, for example:

```text
Input:          api
Search suffix:  corp.internal.example
Expanded name:  api.corp.internal.example
```

A different suffix pushed by VPN can cause the same short name `api` to point to a different service. How to investigate:

- Confirm the exact name in app configuration (do not rewrite it yourself).
- Inspect `Get-DnsClientGlobalSetting` and `Get-DnsClient`.
- Compare queries for `api`, the dotted FQDN, and the trailing-dot FQDN.
- Check NRPT / adapter DNS servers for that namespace.
- Verify the actual IP selected by the app.

Do not change a production URL to a different FQDN when the TLS certificate only contains a SAN for the original hostname, unless the owner evaluates all impacts.

## 21. Time Windows and TTL: Post-Error Data Can Differ from Error Time

A DNS record may switch from an old IP to a new IP at 10:15; the incident happened at 10:12. At 10:20 an operator queries the server, sees the new IP, and claims “DNS was right all along”. That claim **has no basis**.

Correlate:

- Error timestamp and the socket IP used then.
- Time when the owner updated the DNS record/zone.
- Pre-/post-change TTLs and negative caching.
- Remaining TTL in Windows DNS Client cache at capture time.
- Browser cache and HTTP connection reuse.
- DNS server/NRPT/VPN configuration at failure time, not just test time.

A single post-fix query only proves current state. If historical logs are missing, explicitly state **insufficient historical evidence**.

## 22. Security and Access Rules for Hosts/DNS Logs

The hosts file can expose internal hostnames; DNS caches can also reveal tenant IDs, service names, or sensitive domains. Browser/proxy logs hold URLs, headers, and identities.

Practice rules:

1. Read only necessary files/settings; never paste an entire hosts file or cache into public channels.
2. When sharing, select relevant lines, keep timestamps and context, and redact secrets.
3. Do not edit hosts with admin privileges without a change ticket and rollback plan.
4. Never use hosts entries to bypass mandatory WAFs, proxies, or VPNs.
5. Never flush cache as a first step, as it erases part of the evidence.
6. Never disable TLS certificate verification to “prove” DNS is fixed.
7. Never probe an unauthorized production backend IP.
8. When encountering suspicious hosts mappings, coordinate with endpoint/security teams; do not declare malware without checking change history.

## 23. 12-Step Diagnostic Workflow

### Step 1 — Ask a sufficiently specific question

Record exact hostname, URL/port, error, client, app, VPN, timestamp, and a request ID. Scope whether it affects one host or an entire subnet/region.

### Step 2 — Identify the app's resolution path

Windows resolver, browser DoH, private app cache, or forward proxy? If proxied, the local hostname resolved may be the proxy itself.

### Step 3 — Query A/AAAA and inspect aliases

Run `Resolve-DnsName`, recording record type, TTL, IP, CNAME chain, and timestamp. Do not mistake multiple A/AAAA records for a single fixed IP.

### Step 4 — Read the real hosts file

Use `$env:SystemRoot` with the standard path, checking mappings for the right name/family, including aliases and comments. Do not edit.

### Step 5 — Compare with and without hosts

Use `-NoHostsFile` to isolate mapping influence. Even if different, keep going—correlate cache, server, and app IP.

### Step 6 — Capture DNS cache

`Get-DnsClientCache` and `ipconfig /displaydns` as needed. Record TTLs/negative cache entries without flushing.

### Step 7 — Inspect per-adapter DNS client settings and policies

`Get-DnsClientServerAddress`, `Get-DnsClientGlobalSetting`, `Get-DnsClientNrptPolicy`, and VPN state. Note which server is authoritative/valid for the zone.

### Step 8 — Query a specific DNS server if authorized

`Resolve-DnsName -Server ... -DnsOnly -NoHostsFile` to compare server views, without mistaking it for the app's default path.

### Step 9 — Verify the app's real endpoint IP

Use `Get-NetTCPConnection`, `Test-NetConnection`, and logs; for HTTP3/QUIC or app caches/proxies, use corresponding evidence.

### Step 10 — Separate DNS from TCP/TLS/HTTP

If the IP is wrong, check hosts/cache/zone/NRPT. If IP is right but TCP times out, check routes/firewalls. If TLS/HTTP fails, check SNI/CA/auth/proxy.

### Step 11 — State hypotheses and falsifying tests

For example: “If hosts overrides resolution, default cmdlet and `-NoHostsFile` outputs differ and the hosts file contains the mapping.” Never lock onto a root cause from a single expected match.

### Step 12 — Report, decide changes, and verify post-change

Record evidence, owner, and untested limitations. If a change is approved, re-verify DNS **and** endpoint TCP/TLS/HTTP; verify multiple clients/adapters/VPNs where scope warrants.

## 24. Layer-by-Layer Comparison Matrix

| Hypothesis | Prediction | Read-only command / data |
|---|---|---|
| Hosts overrides DNS server | Default differs from `-NoHostsFile`; hosts has mapping | Two `Resolve-DnsName` calls, `Get-Content` hosts |
| Stale cache | Cache differs from current DNS server; app uses old IP | `Get-DnsClientCache`, `-Server`, socket logs |
| Internal DNS server wrong | Clients in same view receive wrong record | `-Server`, zone owner/replication |
| VPN split DNS | VPN on/off has different NRPT/servers | `Get-DnsClientNrptPolicy`, servers, VPN status |
| Different search suffix | Short name vs. FQDN diverge | `Get-DnsClientGlobalSetting`, 3 resolution forms |
| Browser private DoH | Browser IP differs from Windows cmdlet | Browser policy/logs, remote IP |
| Proxy-side DNS | Client socket hits proxy; proxy picks upstream IP | WinHTTP/browser proxy config, proxy logs |
| AAAA route failure | A TCP PASS, AAAA TCP FAIL | Resolve A/AAAA, v4/v6 routes/traces |
| Wrong backend TLS | IP connects, cert SAN mismatch | cURL TLS diagnostics and origin logs |
| Remote policy deny | DNS/TCP/TLS OK, HTTP 403 | App/gateway logs, public source IP |
| DNS UDP issue | TCP-only DNS PASS, normal DNS FAIL on same server | `-TcpOnly`, DNS packets/counters |
| DNS name not found | NXDOMAIN from right view/server | `-Server`, suffixes, DNS zone owner |

## 25. Case Study A — nslookup Correct, Stale Hosts File

**Context:** A Windows host gets HTTPS errors while the DNS server returns A `10.20.30.50`. A colleague assumes DNS has been ruled out.

```text
nslookup api.internal.example 10.20.0.53
  Address: 10.20.30.50

Resolve-DnsName -Name api.internal.example -Type A
  Address: 10.20.30.10

hosts:
  10.20.30.10 api.internal.example
```

**Hypothesis:** A stale hosts mapping affects the Windows resolver.

**Decisive test:** Read the canonical hosts file, compare `Resolve-DnsName -NoHostsFile`, and inspect the app socket IP and timestamps. If the real app connects to `10.20.30.10` and the mapping matches, the hypothesis is strongly supported. Ask the owner to update the mapping under change control and verify TCP/TLS/HTTP afterward.

**Pitfall:** Never cite `nslookup` as proof that “all apps select 10.20.30.50”.

## 26. Case Study B — Name Appears in a Comment, Not a Mapping

**Data:**

```text
# Decommissioned: 10.20.30.10 api.internal.example
10.20.30.50 api-new.internal.example
```

`Select-String -Pattern "api.internal.example"` matches the comment, yet both default `Resolve-DnsName` and `-NoHostsFile` return `10.20.30.50` from DNS.

**Conclusion:** There is no evidence of an active hosts mapping for that name merely because the string matched. Parse comments and syntax rather than deleting a comment line as a “fix” when the root cause lies elsewhere.

## 27. Case Study C — Staff Edited hosts.txt, Real Hosts Unchanged

A user reports they “fixed hosts”, but saved it to `C:\Windows\System32\drivers\etc\hosts.txt`; the extensionless `hosts` file still retains the old entry. Windows Explorer was hiding file extensions.

**Test:** Read the exact file via `$env:SystemRoot` and `Get-Content -LiteralPath` rather than trusting whatever filename the user mentions. Compare with cmdlet output. If remediation is needed, the owner must edit the canonical file through proper change control; this lesson does not ask you to create or alter files.

**Lesson:** A file that looks like the name does not mean the OS reads it.

## 28. Case Study D — Negative Cache Holds NXDOMAIN After Record Creation

**Context:** At 10:00 the hostname did not exist yet; the Windows client received NXDOMAIN. At 10:02 the DNS owner created the A record; querying the server directly returns `10.20.30.50`, yet the Windows app still reports name not found.

**Hypothesis:** Negative DNS cache or application cache is still active.

**Test:** Record timestamps and cache entries, query the specific DNS server, verify hosts/suffixes, and compare DNS logs with the app IP. Do not flush cache before capturing evidence. If requests after TTL/policy expiration resolve properly, evidence supports caching; a browser may also have its own resolver.

**Conclusion:** A DNS server currently having the right record **does not guarantee** every client stops failing immediately.

## 29. Case Study E — Internal Name Resolves Only When VPN Is On

```text
Outside VPN, Wi-Fi DNS: NXDOMAIN
VPN connected, corp DNS: A 10.20.30.50
NRPT namespace: .internal.example -> corp resolver
```

**Analysis:** VPN-based split DNS may be by design. If the app still fails to resolve while VPN is on, check VPN DNS servers, NRPT rules, suffixes/routes to the resolver, and cache. Querying public DNS and getting NXDOMAIN **does not prove internal DNS is broken**.

**Safety:** Do not switch Windows DNS to a public resolver or turn off VPN to “simplify” an environment that requires VPN.

## 30. Case Study F — Windows Cmdlet Right, Browser DoH Different

PowerShell `Resolve-DnsName` returns private A `10.20.30.50`, but the browser uses a private DoH resolver and receives a public IP or NXDOMAIN. The browser may reach a different backend or fail while an app using the Windows resolver succeeds.

**Test:** Record DoH/browser policy, the browser's actual record and remote address, and Windows NRPT/VPN profile. Only once you know which resolver the browser uses can you compare corresponding answers.

**Conclusion:** Do not edit the hosts file to mask a browser failing to follow the intended resolver policy. Endpoint/browser/network owners must align the valid configuration.

## 31. Case Study G — A Correct, AAAA Points to Broken IPv6 Path

```text
Resolve-DnsName -Type A:    10.20.30.50
Resolve-DnsName -Type AAAA: 2001:db8:20::50
IPv4 TCP 443: PASS
IPv6 TCP 443: FAIL
```

**Analysis:** If the app tries IPv6, IPv6 routes/ACLs/PMTU/listeners can cause delays or timeouts. Never say “DNS is fine so the IPv4 firewall must be broken” just from the A record. Inspect which IP the app selects, IPv6 routes/source, separate TCP tests, and server listeners.

**Avoid:** Deleting AAAA records or disabling IPv6 wholesale just to make one test pass.

## 32. Case Study H — Short Name Is Not Equivalent to FQDN

The app calls `https://api/`, while the failing host has suffix `lab.internal.example` and healthy hosts use `corp.internal.example`.

```text
api.lab.internal.example  -> 10.10.10.20
api.corp.internal.example -> 10.20.30.50
```

**Analysis:** The operator runs `Resolve-DnsName api.corp.internal.example` and concludes the app gets the right IP, whereas the app actually queries `api`. Compare `Resolve-DnsName api`, global/interface suffixes, NRPT, and socket IPs.

**Lesson:** Never substitute what you assume the app queries for the exact name used in the investigation.

## 33. Case Study I — Forward Proxy Uses Its Own DNS

**Context:** Browsers or services use a mandatory forward proxy. The Windows client resolves origin A `10.20.30.50`, but the proxy's upstream resolver picks backend `10.20.30.51` and returns HTTP 502.

**Analysis:** The local app connects to the **proxy**, not directly to the origin. Local `Resolve-DnsName api.internal.example` may not participate in the origin request at all. Inspect proxy access/upstream logs and the proxy's DNS server, separating client→proxy and proxy→origin hops.

**Pitfall:** Editing hosts on the Windows client may have zero effect on proxy-side DNS; bypassing the proxy may violate policy.

## 34. Case Study J — nslookup and Resolve-DnsName Differ Due to Cache

```text
Current DNS server answer: 10.20.30.50
Windows DNS Client cache:  10.20.30.10
Resolve-DnsName default:   10.20.30.10
hosts file:                no active entry for this name
```

**Test:** Compare cache TTL against DNS rollout timing; query the specific server and check the app's remote IP. A stale cache indicator does not mean every browser/app shares the same cache. Never run `Clear-DnsClientCache` before saving evidence and getting authorization.

## 35. Case Study K — DNS UDP Times Out, DNS TCP Answers

Normal queries to the DNS resolver time out, yet `Resolve-DnsName -TcpOnly -Server 10.20.0.53` returns the A record and ICMP ping to the resolver succeeds.

**Competing hypotheses:** UDP/53 dropped by policy, EDNS0/response truncation, DNS daemon failing to handle UDP properly, return-path route/NAT issue, or packet loss.

**Test:** Record server/source, timeouts, and DNS query IDs; use scoped packet captures, resolver logs, and firewall counters instead of inferring from TCP PASS that UDP DNS works. If DNS-over-HTTPS/DoT is involved, inspect those transports separately.

## 36. Case Study L — CNAME Points to Old Backend

`api.internal.example` has a CNAME to `api-v1.internal.example` instead of the v2 target expected by the owner. An A query returns the v1 target's IP; a technician sees only the IP and misses the chain.

**Test:** Query `-Type CNAME`, `-Type A`, and target A/AAAA against the authoritative/relevant view server, checking zone/rollout logs. Never put a CNAME in the hosts file because hosts only maps names directly to IPs; fix the alias in the DNS zone via the owner.

## 37. Case Study M — Multiple A Records, Only One Backend Fails

```text
api.internal.example:
  A 10.20.30.50
  A 10.20.30.51
Client to 10.20.30.50: PASS
Client to 10.20.30.51: TCP 443 timeout
```

**Analysis:** DNS may be working properly while one backend/network path is unhealthy. For intermittent failures, gather the actual IP per request, LB/CDN/health-check logs, TCP paths, and certificates/SNI. A single `Resolve-DnsName` returning both IPs **does not tell you** which address the app picked.

**Safety:** When testing a specific IP with `curl.exe --resolve`, preserve hostname/SNI/TLS verification and stay within authorized paths.

## 38. Case Study N — TLS Certificate Mismatch After Hosts Override

Hosts points `api.internal.example` to a dev server's IP. TCP/443 PASSes, yet the TLS certificate only lists SAN `dev.internal.example`, causing HTTPS to fail.

**Valid conclusion:** Name mapping sent the client to the wrong endpoint; TLS is properly blocking the identity mismatch as a security safeguard. Never use `curl -k` to call it fixed. Have the owner confirm the mapping/virtual host/certificate and apply changes via process.

## 39. Case Study O — WinHTTP Reports Direct, Yet Browser Uses PAC

`netsh winhttp show proxy` reports Direct, yet the browser obtains proxy settings from system PAC/WPAD or a managed browser profile; all HTTPS requests to the origin actually traverse a proxy.

**Analysis:** WinHTTP does not represent every HTTP stack. Inspect the proxy configuration of **the failing application**, observe socket remote IPs, and read proxy access logs. Do not conclude “no proxy” from WinHTTP output alone.

## 40. Case Study P — Hosts Contains 127.0.0.1 for an Unexpected Hostname

Software or an unknown owner added:

```text
127.0.0.1 api.internal.example
```

In certain contexts, the Windows resolver returns loopback, causing the application to connect to localhost instead of the server.

**Test:** Read the canonical hosts file, compare `-NoHostsFile`, check local socket IPs, and review change history/endpoint security alerts. This could be an intentional block policy or unauthorized tampering; involve the owner/security team rather than blaming the DNS server.

## 41. Three Rules Distilled from These Case Studies

1. **Do not equate tool output with app output:** `nslookup`, `Resolve-DnsName`, browser DoH, and proxies ask different questions.
2. **Do not equate DNS with TCP/TLS/HTTP:** A valid IP can still fail network, authn, mTLS, certificates, or backend logic.
3. **Do not modify config before evidence:** Editing hosts, flushing caches, bypassing proxies, changing DNS servers, or disabling IPv6 can hide symptoms, obscure root causes, and introduce security/availability risks.

## 42. Self-Check Exercises with Answers

### Exercise 1 — Do Resolve-DnsName and nslookup mean the same thing?

**Prompt:** `nslookup` queries the DNS server and gets A `10.20.30.50`; default `Resolve-DnsName` returns `10.20.30.10`. Can you conclude one tool is definitely broken?

**Answer:** No. The two tools can follow different resolution paths. Read hosts, cache, DNS servers, NRPT, and the actual remote IP; specifically compare with `-NoHostsFile`.

### Exercise 2 — What is the exact name of the Windows hosts file?

**Answer:** Typically `C:\Windows\System32\drivers\etc\hosts`, **with no extension**. `hosts.txt` is a different file and not the canonical hosts file read by the Windows resolver.

### Exercise 3 — Does a line starting with # create a mapping?

**Answer:** No. That is a comment. `Select-String` still matches strings inside comments, so parse the entire line's syntax before claiming a mapping is active.

### Exercise 4 — Does the hosts file support mapping a hostname to port 8443?

**Answer:** No. Hosts maps names to IPs; ports belong to URLs/sockets. Never try to use hosts entries in place of proxy or TCP service configuration.

### Exercise 5 — What does -NoHostsFile test?

**Answer:** It excludes the hosts file from the cmdlet's lookup. Differing from default supports a hosts override, yet does not prove every app shares that path and does not inherently bypass caches/NRPT.

### Exercise 6 — Does -DnsOnly automatically skip the hosts file?

**Answer:** Do not treat the two flags as equivalent. `-DnsOnly` targets using DNS mechanisms and avoiding LLMNR/NetBIOS fallback; when you need to exclude the hosts file, pass `-NoHostsFile` explicitly and record the exact flags used.

### Exercise 7 — How does -Server differ from the resolver used by the real app?

**Answer:** `-Server` picks a single DNS server for the probe. Real apps may follow NRPT/VPN policy, browser DoH, or proxy-side resolution; verify app logs/sockets rather than assuming the targeted server is used.

### Exercise 8 — Why query both A and AAAA?

**Answer:** A is IPv4 and AAAA is IPv6. An app may choose IPv6 while the operator only tested IPv4; defects in IPv6 routes or server listeners can cause timeouts even when A is right.

### Exercise 9 — Is CNAME an IP address or an alias?

**Answer:** CNAME is an alias to **another hostname**, not an IP record. Follow the target to A/AAAA and verify that the target/rollout matches the owner's intent.

### Exercise 10 — Resolve-DnsName returns A, yet TCP/443 times out

**Answer:** Having an IP does not prove the port is reachable. Check `Test-NetConnection`, routes, VPN, firewalls, listeners, NAT/return paths, and proxy policies. Do not alter DNS if the IP is already right and the fault is transport-level.

### Exercise 11 — Is HTTP 403 a name-resolution failure?

**Answer:** No. HTTP 403 is typically a response from a proxy, origin, WAF, or authz layer; DNS might still point to the wrong backend, so use request IDs, remote IPs, and logs to tell them apart.

### Exercise 12 — TLS certificate name mismatch after hosts override

**Answer:** Hosts can direct a client to a server lacking a matching certificate SAN. Verify hostname/SNI, certificate, and mapping with the owner; never use `curl.exe -k` to skip verification and declare PASS.

### Exercise 13 — Does a -CacheOnly query prove what the DNS server currently returns?

**Answer:** No. It only inspects cached data in the command's context. To check the live server, query the specific server in a separate test and record timestamp/view.

### Exercise 14 — Does an empty cache entry mean the app never queried DNS?

**Answer:** No. The entry may have expired its TTL, live in an app/browser cache, have been resolved by a proxy, or the request may use an existing pooled connection. Gather app-level evidence.

### Exercise 15 — Can negative caching cause failures after a record is created?

**Answer:** Yes. NXDOMAIN is cached per policy/TTL; even after a DNS zone serves the new record, clients may still report name not found briefly. Record timestamps/TTLs/servers and do not flush before capturing evidence.

### Exercise 16 — Why doesn't testing DNS TCP/53 prove UDP/53?

**Answer:** TCP and UDP are separate transports with different policies and packet handling. `Test-NetConnection -Port 53` checks TCP, whereas typical DNS queries may use UDP; use `Resolve-DnsName` and packet/log evidence to distinguish.

### Exercise 17 — Public DNS server returns NXDOMAIN for an internal name

**Answer:** This can match split-horizon DNS/VPN design. Query the authorized internal resolver and check NRPT/profile instead of switching the host to public DNS “to fix it”.

### Exercise 18 — Can `api` and `api.internal.example` return different IPs?

**Answer:** Yes. Search suffixes/connection-specific suffixes can expand short names per configuration. Record the exact name input by the app and inspect suffix lists rather than assuming an arbitrary FQDN.

### Exercise 19 — Browser DoH and PowerShell Resolve-DnsName return different results

**Answer:** Neither tool is automatically broken. Their resolver/cache paths can differ. Verify DoH/browser policy, DNS server, and app remote IP, then confirm with owners which configuration meets security design.

### Exercise 20 — Does WinHTTP reporting Direct prove the browser uses no proxy?

**Answer:** No. The browser may use PAC/WPAD or a separate proxy profile. `netsh winhttp show proxy` only reflects WinHTTP configuration in that context.

### Exercise 21 — Does curl.exe --resolve edit the hosts file?

**Answer:** No. It applies a temporary mapping inside the matching cURL invocation/tool while keeping the hostname in the URL for HTTP Host and SNI. With a forward proxy, it does not control which origin IP the proxy selects.

### Exercise 22 — Hosts has only an IPv4 mapping; can the app still use IPv6?

**Answer:** Yes, if the app/resolver obtains AAAA from another source and selects IPv6. Inspect both families and the actual remote IP. Do not assume an IPv4 hosts entry blocks all IPv6 paths.

### Exercise 23 — Should you run ipconfig /flushdns immediately when DNS fails?

**Answer:** Not by default. It mutates state, potentially masking root cause and erasing evidence. Capture hosts/cache/server/app IP first, obtain owner approval, and verify afterward if needed.

### Exercise 24 — One hostname has two A records, one backend times out

**Answer:** DNS may be returning the valid A set while one backend/path is unhealthy. Record the actual IP per request, test authorized backends/routes, and check LB logs and TCP/TLS status. A single successful `Resolve-DnsName` does not rule out a backend fault.

### Exercise 25 — When is there enough basis to declare hosts mapping the root cause?

**Answer:** When you have an unbroken chain of evidence: active mapping in the real file → cmdlet output differs from `-NoHostsFile` or an authorized server → app requests actually use that wrong IP → owner confirms that IP violates design → after an approved edit, the app uses the right IP and TCP/TLS/HTTP succeed. If any link is missing, explicitly state the remaining uncertainty.

## 43. Windows DNS Investigation Report Template

```text
Incident: Client cannot reach internal API
Window: 2026-12-08T10:10:00+07:00 -> 10:25:00+07:00
Host: client-win-17
Application: Windows desktop agent (app/version recorded)
URL: https://api.internal.example/v1/health
Network: corporate Wi-Fi, VPN connected
Proxy path: direct, confirmed from application settings
Expected result: A = 10.20.30.50 (confirmed by DNS owner)
Symptoms: TCP timeout from agent; other clients succeed

Resolve-DnsName (default, Type A):
  10.20.30.10
Resolve-DnsName (Type A, -NoHostsFile):
  10.20.30.50
Resolve-DnsName (-Server 10.20.0.53, Type A):
  10.20.30.50
Hosts file:
  10.20.30.10 api.internal.example (active entry)
DNS Client cache:
  observed, TTL/time recorded separately
Adapter DNS server:
  VPN Corp: 10.20.0.53
Actual agent remote IP:
  10.20.30.10 at request time, confirmed by agent/socket evidence
TCP test:
  10.20.30.10:443 failed
  10.20.30.50:443 passed in authorized diagnostic test
TLS/HTTP:
  not yet verified for agent after remediation

Working hypothesis:
  stale hosts mapping forces affected client toward retired backend
Evidence:
  assigned hosts path, resolution comparison, app remote IP,
  DNS owner expected A record, request timestamp
Limitations:
  browser behavior not evaluated; TLS/HTTP post-change pending
Action owner:
  endpoint/DNS team to review original purpose of mapping;
  decide approved change and rollback
Verification plan:
  confirm hosts state, default resolver and actual app remote IP;
  test TCP/TLS certificate/HTTP response on original URL;
  confirm no regression in dependent services
Security:
  no unapproved hosts edits, DNS cache flush or TLS bypass
```

**Illustrative template only.** If app remote IP or capture data is unavailable, record `unknown` instead of filling it in from `Resolve-DnsName`. When hundreds of endpoints are involved, verify representativeness across multiple machines/VPN profiles before declaring a fleet-wide issue.

### 43.1. Writing a concise, bounded conclusion

Example:

> “At 10:20, `client-win-17` resolved the name via default `Resolve-DnsName` to `10.20.30.10`; testing without hosts and querying the internal DNS server both returned `10.20.30.50`. The hosts file contains an active mapping to `10.20.30.10`; application logs confirm TCP attempted that IP. Evidence supports the stale mapping as the cause of wrong destination selection. Post-remediation HTTPS/TLS has not yet been evaluated; do not close the incident yet.”

This phrasing asserts only what was observed, clearly notes remaining gaps, and names who verifies next.

## 44. End-of-Lesson Checklist

- [ ] Recorded exact hostname/URL, request time, Windows host, app/process, and symptoms.
- [ ] Distinguished DNS errors, TCP timeouts, TLS validation errors, and HTTP status codes.
- [ ] Identified whether the app uses the Windows resolver, browser DoH, private cache, or forward proxy.
- [ ] Ran `Resolve-DnsName` for A/AAAA and CNAME when aliases exist.
- [ ] Obtained answers from a specific DNS server when needed without mistaking `-Server` for the app resolver.
- [ ] Read the **extensionless** hosts file at the canonical path, checking comments/aliases/IPv4/IPv6.
- [ ] Compared default vs. `-NoHostsFile` when suspecting a hosts override.
- [ ] Did not treat `-DnsOnly`, `-CacheOnly`, `-NoHostsFile`, and `-Server` as identical probes.
- [ ] Captured Windows DNS Client cache snapshot, TTL/negative cache, and app cache if relevant.
- [ ] Checked DNS servers per adapter, IPv4/IPv6, and VPN interface.
- [ ] Checked suffix search and NRPT when internal/single-label names diverge.
- [ ] Accounted for DoH transport/settings of the browser or app if applicable.
- [ ] Separated client→proxy DNS from proxy→origin DNS when a proxy is present.
- [ ] Recorded the actual IP used by the app rather than assuming the first line of `Resolve-DnsName`.
- [ ] Evaluated individual backends/edges and both IP families for multi-A/AAAA names.
- [ ] Distinguished DNS UDP/TCP probes instead of substituting ping for a DNS query.
- [ ] Checked routes/VPN/firewall/NAT/return path if TCP fails rather than editing hosts.
- [ ] Checked SNI, certificate SAN/CA, app/proxy status, and request ID if TLS/HTTP fails.
- [ ] Did not disable TLS verification, flush caches, edit hosts, or bypass proxies without approval.
- [ ] Conclusion explicitly documents evidence, hypotheses, uncertainty, owner, and post-change verification criteria.

**Conclusion:** Checking name resolution on Windows requires separating **DNS server answers** from **resolver/cached/hosts file results** and **the IP the application actually uses**. Use `Resolve-DnsName` across A/AAAA/CNAME alongside `-NoHostsFile`, `-Server`, and `-CacheOnly` controls to pinpoint discrepancies; read the true `hosts` file and DNS Client/NRPT/VPN settings without overlooking browser DoH and proxy-side DNS. Once you have the destination IP, verify TCP, TLS, and HTTP using independent evidence. Never edit hosts or flush caches by guesswork. That is the scoped, verifiable, and safe diagnostic approach in the `NETWORK_TROUBLESHOOTING` module.
