# Using dig, nslookup, or Resolve-DnsName to Check DNS

## 1. DNS as One Checkpoint in the Incident Isolation Workflow

When a user reports "cannot open the website", the cause might be that the domain fails to resolve, DNS returns an inappropriate address, the device cannot reach the target IP, the TCP port is blocked, TLS fails, or the application returns an HTTP error. Therefore, **checking DNS is a test to narrow hypotheses**, not a conclusion that "if the domain resolves, the whole service is healthy".

In the **NETWORK_TROUBLESHOOTING** module, we use three common tools:

- **dig** (*Domain Information Groper*): clearly inspects DNS response contents, status codes, TTL, answering server, and query time; convenient on Linux/macOS or environments with the DNS toolkit installed.
- **nslookup**: widely available on Windows and many other OSes, handy for quick record checks or querying a specific DNS server.
- **Resolve-DnsName**: a PowerShell cmdlet on Windows returning structured objects, convenient for comparing records and combining with other network commands.

**Learning objectives:** after this lesson, you can pick the right command, query the appropriate record type and DNS server, read NOERROR/NXDOMAIN/SERVFAIL/REFUSED/timeout responses, distinguish resolver faults from IP/TCP/TLS/HTTP-layer faults, and record measurements clearly enough for others to reproduce.

> All hostnames like `app.example.com`, `api.corp.example.com` and IPs in `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` in examples are **illustrative data**. Replace them with names and servers you are authorized to test. Do not expect example IPs to respond when running commands verbatim.

## 2. Understanding the DNS Resolution Flow Before Using Tools

An application calling `https://app.example.com/` typically needs the destination's network address. The lookup path may involve:

~~~mermaid
flowchart LR
    A["Application / Browser"] --> B["Local host resolver<br/>cache, hosts, policies"]
    B --> C["Configured DNS resolver<br/>or DoH/DoT"]
    C --> D["Recursive resolver cache"]
    D -->|No valid answer yet| E["Authoritative DNS servers"]
    E --> D
    D --> C
    C --> B
    B --> F["Connect to IP: TCP, TLS, HTTP"]
~~~

This is a conceptual diagram; **not every request traverses every step**. Browsers may maintain their own cache or use DNS over HTTPS (DoH); the OS may check the hosts file or VPN-specific DNS rules; resolvers may return cached answers without querying authoritative servers.

Three roles must be distinguished:

| Component | Role | Investigative Question |
| --- | --- | --- |
| **Client stub resolver** | Provides name resolution to apps; may use cache, hosts, and OS policies | Is the app using the expected DNS server/resolution path? |
| **Recursive/caching resolver** | Answers on behalf of clients, may query upstream servers and cache results | Which resolver is answering? What did it return, and when? |
| **Authoritative DNS server** | Publishes records for DNS zones over which it has authority | Are the source records in the zone correct? Do they differ from cached data? |

A **"Non-authoritative answer"** from a resolver is normal: it indicates the responding server is not the authoritative source of that data. This phrase does not mean "DNS is wrong".

Furthermore, **a successful DNS lookup only proves a DNS result was received within that test's scope**. You still must verify the IP route, TCP port, TLS, and HTTP if the symptom involves the application.

## 3. Choosing the Right Record Type and Question

| Record Type | Purpose | When to Check |
| --- | --- | --- |
| **A** | Name → IPv4 address | App cannot reach IPv4 address or receives the wrong IP |
| **AAAA** | Name → IPv6 address | Machine prefers IPv6, site only fails on certain networks |
| **CNAME** | Alias name → canonical target name | Need to trace alias chains to the real target; suspect misconfigured CNAME |
| **NS** | Authoritative name servers for a zone or delegation | Suspect zone/delegation config or need to locate authoritative servers |
| **SOA** | Zone administrative metadata, including serial and related timers | Compare zone updates, investigate negative caching or authoritative state |
| **MX** | Mail exchanger servers for a domain | Inbound email routing failures |
| **TXT** | Text strings, often holding SPF or verification tokens | Check domain verification, email config; TXT alone does not validate all email |
| **SRV** | Specifies service, target, port, and priority | Services relying on SRV-based discovery |
| **PTR** | Reverse mapping IP address → name | Investigate reverse DNS, logs, or mail server requirements |

**Note:** a hostname can have multiple A/AAAA records that change by location, time, load balancing, or CDN. Do not conclude something is "abnormal" merely because two users on different networks receive different IPs; you must understand the service architecture and expected resolution path.

A valid A record answer does not guarantee an AAAA record exists; DNS can return **NOERROR with zero records of the requested type**. This differs from **NXDOMAIN**, which means the queried name does not exist from the resolver's perspective.

## 4. Which Tool Fits Which Environment?

| Need | dig | nslookup | Resolve-DnsName |
| --- | --- | --- | --- |
| Query A/AAAA/MX/TXT/NS/PTR | Yes | Yes | Yes |
| Specify a target DNS server | `@SERVER` | Trailing server argument or interactive mode | `-Server SERVER` |
| Inspect status code, TTL, response flags | Very detailed | Partially visible, platform-dependent | Structured data and errors via PowerShell |
| Force TCP port 53 | `+tcp` | Often `-vc` on supporting builds | `-TcpOnly` |
| Trace public DNS delegation | `+trace` | No direct equivalent | No direct equivalent |
| Process output in PowerShell scripts | Requires text parsing | Requires text parsing | Convenient because it returns objects |
| Availability | Installed with BIND tools; not always present | Usually pre-installed | Available on Windows with appropriate DNS Client module |

**Principle:** pick a tool that is available and reproducible. If two tools return different results, first compare **queried name, record type, DNS server, protocol, timestamp, and cache**; do not jump to declaring one tool "right".

## 5. Using dig: Reading a Complete DNS Transaction

### 5.1. Querying a Name via the Default Resolver

On systems with `dig`:

~~~bash
dig app.example.com. A
dig app.example.com. AAAA
dig app.example.com. MX
~~~

The trailing dot in `app.example.com.` denotes an **absolute DNS name** (FQDN), reducing the chance of search suffixes being appended in some scenarios. When reproducing user behavior where an unqualified name was typed, record the exact typed name and search suffix; do not silently add a trailing dot and accidentally mask the root cause.

**Hypothetical** response example:

~~~text
; <<>> DiG <<>> app.example.com. A
;; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 12345
;; flags: qr rd ra; QUERY: 1, ANSWER: 1, AUTHORITY: 0, ADDITIONAL: 1

;; QUESTION SECTION:
;app.example.com.       IN A

;; ANSWER SECTION:
app.example.com.    120 IN A 203.0.113.20

;; Query time: 18 msec
;; SERVER: 192.0.2.53#53(192.0.2.53) (UDP)
~~~

Reading each section:

1. **`status: NOERROR`**: the server processed the query without returning a DNS error code. Inspect the Answer Section next because `NOERROR` **does not guarantee a record of the requested type exists**.
2. **`flags: qr rd ra`**: `qr` indicates a response, `rd` indicates recursion was desired in the query, `ra` indicates the responder supports recursion. When querying an authoritative server directly, you may see `aa` (*authoritative answer*). The `aa` flag does not verify that all network segments are healthy.
3. **`120 IN A 203.0.113.20`**: name, 120 seconds remaining TTL in the response, class IN, type A, returned address. TTL observed at a caching resolver counts down over time.
4. **`Query time: 18 msec`**: duration of **this dig transaction**, not page load time or total DNS latency experienced by the application (since the app may use cache/DoH).
5. **`SERVER: ... (UDP)`**: the DNS server and transport used in this measurement. Verify it matches the expected resolver before interpreting the result.

### 5.2. Querying a Specific DNS Server as a Control

~~~bash
# Query a hypothetical internal resolver (replace with real IP)
dig @192.0.2.53 app.example.com. A

# Compare with a second organization-managed resolver
dig @192.0.2.54 app.example.com. A

# Bound wait time during troubleshooting; inspect both status and timeout
dig @192.0.2.53 app.example.com. A +time=2 +tries=1
~~~

Use the same **FQDN, record type, and time window** when comparing. If one resolver returns an internal IP and another returns NXDOMAIN, determine whether the name belongs to **split-horizon DNS** or VPN DNS routing rules; that could be intended design rather than a bug.

**Do not send sensitive internal domain names to public resolvers** merely for comparison. When a control is needed, choose an authorized organizational resolver.

### 5.3. Compact Output While Knowing Its Limits

~~~bash
dig app.example.com. A +short
dig app.example.com. A +noall +answer
~~~

`+short` is handy for quick scripts to extract IPs, but it hides **status codes, flags, and DNS server details**. When troubleshooting empty answers, rerun the full command: blank output could be NXDOMAIN, NOERROR with no A record, or no reply at all, and each situation requires different handling.

### 5.4. Testing UDP vs. TCP on Port 53

~~~bash
dig @192.0.2.53 app.example.com. A
dig +tcp @192.0.2.53 app.example.com. A
~~~

Traditional DNS typically queries over UDP/53 and can use TCP/53 (e.g., for large responses or when UDP replies are marked truncated). If UDP times out while TCP succeeds, investigate path/UDP policies, middleboxes, MTU, or service behavior; **do not automatically conclude "the firewall blocks UDP"** from a single pair of samples.

If a response carries the **`tc`** (truncated) flag, the application/resolver may retry over TCP. Blocking DNS TCP/53 can cause failures only for queries yielding large answers. In DoH/DoT environments, DNS traffic uses HTTPS/TLS on different ports; DNS/53 tools do not fully replicate the application's resolution path.

### 5.5. Checking Delegation Against Authoritative DNS

~~~bash
# Check NS records for the domain
dig example.com. NS

# Trace the public DNS hierarchy
dig +trace example.com. A

# Example syntax to query a verified authoritative server directly
dig @198.51.100.53 example.com. A +norecurse
~~~

`+trace` queries sequentially from the root down to delegated servers to observe the **public DNS** hierarchy. It is not equivalent to querying via the application's resolver; it may fail due to network policy and is **unsuitable for checking private names via split-DNS/VPN**. Do not run `+trace` on internal names if doing so risks leaking information externally.

`198.51.100.53` in the third command is illustrative only. To check real authoritative servers, identify the actual authoritative server for the zone and verify you have authorized reachability. If querying the real authoritative server returns `aa`, you gain evidence about source data; still compare it against the caching resolver actually used by clients.

## 6. Using nslookup: Quick Checks on Windows and Multiple OSes

### 6.1. Basic Commands

In Windows Command Prompt or PowerShell (when `nslookup` is available):

~~~powershell
# Look up address using default DNS
nslookup app.example.com

# Query A/AAAA specifically
nslookup -type=A app.example.com
nslookup -type=AAAA app.example.com

# Query a specified DNS server directly
nslookup -type=A app.example.com 192.0.2.53

# Query MX or TXT records
nslookup -type=MX example.com
nslookup -type=TXT example.com
~~~

**Hypothetical** response example:

~~~text
Server:  dns01.corp.example.com
Address:  192.0.2.53

Non-authoritative answer:
Name:    app.example.com
Address: 203.0.113.20
~~~

`Server` shows the DNS server recognized by the tool; the `Address` right below it is the DNS server's address, while the `Address` in the answer section is the queried hostname's address. If you see `Server: UnKnown`, a common reason is a missing PTR record for the DNS server's IP; **the word "UnKnown" alone does not prove DNS resolution is broken**. Check whether the actual query returned an answer.

With `nslookup`, output formatting and error messages can vary between Windows and Unix versions. Focus on recording **answering server, name, record type, result, and timestamp**, and use `dig` when you need detailed status codes, flags, and TTLs.

### 6.2. Interactive Mode

~~~text
nslookup
> server 192.0.2.53
> set type=AAAA
> app.example.com
> set type=A
> app.example.com
> exit
~~~

This is useful when comparing A and AAAA on the **same DNS server**. Note that `server` and `set type` above are typed **inside** the `nslookup` session, not as standalone PowerShell commands.

### 6.3. What nslookup Does Not Prove

- `nslookup` usually sends direct DNS queries to its chosen server; its behavior can differ from apps using **hosts files, OS DNS cache, search suffixes, NRPT, VPN policies, or DoH**.
- Getting a different IP than another machine is not enough to declare an error, especially with CDNs, geo-DNS, or split-horizon setups.
- DNS returning an IP does not prove that host is listening on TCP/443 or serving a valid certificate.

Therefore, use `nslookup` to verify **DNS responses**, then cross-check how the real application accesses the target.

## 7. Using Resolve-DnsName: PowerShell on Windows

### 7.1. Querying and Selecting a DNS Server

~~~powershell
# Query name using Windows DNS configuration
Resolve-DnsName -Name app.example.com -Type A
Resolve-DnsName -Name app.example.com -Type AAAA

# Force DNS protocol query, bypassing fallback name resolution mechanisms in this test
Resolve-DnsName -Name app.example.com -Type A -DnsOnly

# Query a specific DNS server for comparison
Resolve-DnsName -Name app.example.com -Type A -Server 192.0.2.53

# Force TCP to isolate transport behavior
Resolve-DnsName -Name app.example.com -Type A -Server 192.0.2.53 -TcpOnly
~~~

**Note:** `Resolve-DnsName` is a Windows cmdlet requiring the DNS Client module; it is not present by default in PowerShell on Linux/macOS. `-DnsOnly` is useful to restrict the test to DNS, though that is also why its result can differ from an application using composite name resolution.

To display concise output while retaining TTL:

~~~powershell
Resolve-DnsName -Name app.example.com -Type A |
    Select-Object Name, Type, TTL, IPAddress
~~~

When a query returns multiple A/AAAA records, record **the full set of addresses and TTLs**; do not take just the first address and assume every user takes the same path.

### 7.2. Inspecting DNS Client Configuration

~~~powershell
# DNS servers configured per interface
Get-DnsClientServerAddress

# Related network configuration (adapter, address, gateway, DNS)
Get-NetIPConfiguration

# View DNS client cache
Get-DnsClientCache

# Display Name Resolution Policy Table rules, if NRPT is configured
Get-DnsClientNrptPolicy
~~~

`Get-DnsClientNrptPolicy` may return nothing if NRPT is unused. In enterprise networks, VPN/NRPT policies can dictate which resolver handles `*.corp.example.com`. In such cases, simply reading one NIC's default DNS server and claiming "the machine uses DNS X" is incomplete.

Avoid clearing the DNS cache at the very start of troubleshooting: doing so alters test conditions and can destroy symptoms or TTL evidence. **Capture/record configuration and results first**, then consider cache tests per authorized procedure.

### 7.3. Controlled Resolver Comparison Script

The example below actively queries two organization-managed resolvers and logs errors when a server fails to respond:

~~~powershell
$dnsServers = @('192.0.2.53', '192.0.2.54')
$name = 'app.example.com'

foreach ($dnsServer in $dnsServers) {
    try {
        $answers = Resolve-DnsName -Name $name -Type A -Server $dnsServer -DnsOnly -ErrorAction Stop
        $answers |
            Where-Object { $_.Type -eq 'A' } |
            Select-Object @{Name='Resolver';Expression={$dnsServer}},
                          Name, Type, TTL, IPAddress
    }
    catch {
        [pscustomobject]@{
            Resolver = $dnsServer
            Name     = $name
            Type     = 'A'
            TTL      = $null
            IPAddress= $null
            Error    = $_.Exception.Message
        }
    }
}
~~~

This test compares **two DNS responses within the same environment**. Its output does not automatically describe browser cache/hosts, paths to the service, or DNS servers accessed via DoH. Replace server IPs and hostname before running; illustrative IPs in documentation are not live resolvers.

## 8. Interpreting Results: Separating DNS Replies from Timeouts

Record three independent dimensions: **response code** (if received), **Answer section**, and **reachability of the DNS server**.

| Observed Result | Primary Meaning | Verification Step |
| --- | --- | --- |
| `NOERROR` + A/AAAA in Answer | An answer exists for the queried type (or a name chain leading to it) | Compare IP/TTL against design and other authorized resolvers; test TCP/TLS/HTTP to target |
| `NOERROR` without requested record type | Name may exist, but requested record type is absent (**NODATA**); inspect Answer/Authority | Test appropriate A/AAAA type, inspect CNAME/SOA, compare authoritative if needed |
| `NXDOMAIN` | Queried name does not exist from the answering server's perspective | Check spelling, FQDN, search suffix, zone, split-DNS, negative cache |
| `SERVFAIL` | Server could not complete processing the query | Compare other authorized resolvers, check resolver/upstream logs, DNSSEC validation, and reachability to authoritative |
| `REFUSED` | DNS server refused to answer per policy or config | Check ACL, recursion permissions, request source, right server/DNS zone |
| `timeout` / no response | Test received no reply within the deadline | Check DNS server/UDP or TCP path, firewall, VPN, routing, load, and test conditions |
| Unexpected IP returned | May be stale cache, split-horizon, geo-DNS, deployment change, wrong record | Check DNS source, TTL, authoritative, VPN policy, and system design |
| `NOERROR` and correct DNS yet HTTP fails | DNS may not be the failing segment | Measure TCP connect, TLS handshake, HTTP status, TTFB, and app logs |

### 8.1. NXDOMAIN Differs from NODATA

Consider a hypothetical `api.example.com.` that has an A record but **no AAAA record**:

- Querying `AAAA` may return `status: NOERROR`, `ANSWER: 0`: the name exists, but has no AAAA record.
- Querying a misspelled hostname like `ap1.example.com.` may return `status: NXDOMAIN`: that name does not exist according to the answering DNS server.

These require two different investigations. Missing AAAA records for IPv6 are not automatically a fault if the application operates over IPv4.

### 8.2. Timeouts Are Not Negative Answers

If `dig` reports `communications error ... timed out` and receives no DNS response, **there is no RCODE from a DNS server to draw conclusions from**. Never interpret a timeout as NXDOMAIN or "domain not found".

To isolate it, ask two independent questions:

1. Can the client reach the DNS server over **the right protocol/port**?
2. Can the DNS server answer **for the right name and record type**?

Testing an authorized public name against the same server can help distinguish a zone-specific fault from a full resolver issue, while remembering DNS policy: internal resolvers may intentionally disallow recursion to the Internet.

### 8.3. TTL and Caching Cause Results to Vary Over Time

TTL (Time To Live) governs how long a record may be cached. After a record is updated on the authoritative server, resolvers holding the older answer may keep serving it until TTL expires or caches refresh per policy. Avoid labeling every such case "DNS hasn't propagated yet" without identifying **which specific cache is returning stale data**.

To diagnose:

- Query the caching resolver the user actually uses and record the current TTL.
- Query the appropriate authoritative server (if authorized) to inspect source data.
- Check client or browser cache/resolver behavior if `dig` answers differ from the application.
- Record the record change timestamp, pre-change TTL, and failure timestamp; also check **negative caching** for NXDOMAIN/NODATA.

TTL returned by a caching resolver is usually the **remaining lifetime**, not necessarily the original authoritative TTL. Resolvers may also enforce their own min/max TTL caching policies.

### 8.4. Suspected DNSSEC Cases

A DNSSEC-validating resolver can return `SERVFAIL` when validation data is invalid. However, `SERVFAIL` can also stem from upstream timeouts, zone misconfigurations, server errors, or other issues; **do not immediately blame DNSSEC**.

With appropriate permissions and expertise, inspect resolver logs, authoritative responses, and DNSSEC chain status. The `ad` flag in a response generally means the resolver validated the data under its trust policy; lacking `ad` does not itself prove DNSSEC is broken. Avoid disabling DNSSEC validation on production resolvers as a quick workaround.

## 9. A Repeatable DNS Diagnostic Workflow

~~~mermaid
flowchart TD
    A["Record exact hostname, error, timestamp, device, network/VPN"] --> B["Identify actual DNS server and resolution mechanism"]
    B --> C["Query full A/AAAA: RCODE, Answer, TTL, SERVER, Query time"]
    C --> D{"Response received?"}
    D -->|No| E["Compare UDP/TCP, route, firewall, timeout, control machine"]
    D -->|Yes| F{"Matches expected design?"}
    F -->|No| G["Compare resolver, cache, search suffix, split-DNS, authoritative"]
    F -->|Yes| H["Test TCP/TLS/HTTP to actual target"]
    E --> I["Correlate logs/flows/captures, state hypothesis"]
    G --> I
    H --> I
    I --> J["Record next distinguishing test and result"]
~~~

### Step 1 — Pin Down Symptom and Scope

Record which machine, which network, VPN on or off, exact URL or hostname, protocol, and timestamp. Distinguish "cannot resolve name" from "got IP but cannot connect". Run a control test from a healthy machine if available, ideally at the same time.

### Step 2 — Identify the Resolution Path

On Windows, inspect:

~~~powershell
ipconfig /all
Get-DnsClientServerAddress
Get-DnsClientNrptPolicy
~~~

On Linux with systemd-resolved (if used):

~~~bash
resolvectl status
~~~

On other Linux setups, inspect the actual resolver configuration and application/VPN settings; `/etc/resolv.conf` may point only to a local stub resolver, **not necessarily** the final recursive DNS server. For browsers or apps using DoH, inspect the app's own settings rather than inferring from DNS/53 commands.

### Step 3 — Query the Right Record Type and Server

Use full output so RCODE details are preserved:

~~~bash
dig @192.0.2.53 app.example.com. A +time=2 +tries=1
dig @192.0.2.53 app.example.com. AAAA +time=2 +tries=1
~~~

Or on Windows:

~~~powershell
Resolve-DnsName -Name app.example.com -Type A -Server 192.0.2.53
Resolve-DnsName -Name app.example.com -Type AAAA -Server 192.0.2.53
~~~

If only one name fails, compare it against another hostname in **the same zone** and another service hostname the resolver is designed to serve; this helps distinguish a zone-specific issue from a resolver outage.

### Step 4 — Run Valid Controls

Compare failing machine vs. healthy machine, resolver 1 vs. resolver 2, VPN on vs. off where authorized, or authoritative vs. recursive. **Change only one factor per iteration** and record results.

For instance, two resolvers returning different answers might reflect zone sync errors, unexpired TTL cache, or intentional split DNS. Verify policy before modifying records.

### Step 5 — Prove Whether DNS Affects the Application

Once an IP is obtained, test connectivity and application layers (on systems with the respective tools):

~~~powershell
# Windows: test TCP connection to service port
Test-NetConnection -ComputerName app.example.com -Port 443
~~~

~~~bash
# Linux/macOS: test HTTPS, observe HTTP status and stage timings
curl --connect-timeout 5 --max-time 15 -sS -o /dev/null \
  -w 'http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  https://app.example.com/health
~~~

DNS returning valid A/AAAA **does not prove** TCP/443, TLS, or HTTP endpoints work; conversely, HTTP 502/503 can happen even when DNS is completely correct. Curl's timing fields are **cumulative milestones** from request start, not additive segment durations.

When separating **DNS returning a wrong IP** from **target IP health**, curl's `--resolve` maps hostname:port to a verified IP for a single test while preserving URL hostname for Host/SNI. Only run this against authorized endpoints and note that regular DNS resolution was bypassed; behind CDNs or load balancers, a specific IP might not serve every hostname or session.

## 10. Real-World Scenarios: Applying the Toolkit to Isolate Faults

### Scenario A — Internal Names Fail to Resolve When VPN Is On

**Symptom:** staff accessing `api.corp.example.com` over VPN get "DNS name not resolved"; office Wi-Fi works.

**Hypothetical evidence:**

| Measurement | Result |
| --- | --- |
| Machine's default DNS server with VPN on | Resolver outside internal DNS group |
| `Resolve-DnsName -Name api.corp.example.com -Type A` | NXDOMAIN |
| `Resolve-DnsName -Name api.corp.example.com -Type A -Server 192.0.2.53` | A = 10.20.30.40 |
| Control machine with proper VPN policy | Queries internal resolver and gets A = 10.20.30.40 |

**Interpretation:** there is evidence that **resolver selection under VPN** differs from expectation. Root cause is not yet confirmed; inspect VPN/NRPT DNS policies, routing to DNS servers, and connection logs.

**Next distinguishing test:** compare name resolution policies across both machines, VPN client versions, tunnel state, and DNS client logs. Avoid manually setting public DNS or editing hosts to mask the symptom.

### Scenario B — DNS Returns Old IP After System Migration

**Symptom:** one group of users reaches the old server while another reaches the new server.

**Hypothetical evidence:**

~~~text
Resolver A: app.example.com.  35 IN A 203.0.113.10
Resolver B: app.example.com. 210 IN A 203.0.113.20
Authoritative:                A = 203.0.113.20
~~~

**Interpretation:** resolver A may hold an old cached answer with TTL counting down; resolver B returns the new IP. Verify the record update timestamp and cache policy, and also check whether multiple authoritative servers publish inconsistent data.

**Next test:** query each authoritative server for the zone if authorized, record SOA serials and A records; re-query resolver A after the observed TTL expires. If authoritative data is inconsistent, investigate zone publication/replication before blaming cache.

### Scenario C — One DNS Server Times Out Intermittently, Another Is Healthy

**Symptom:** domain resolves sometimes and times out other times; HTTP also drops intermittently.

**Hypothetical evidence:** within the same failure window, from one client:

- `dig @192.0.2.53 app.example.com. A`: 7/10 queries replied.
- `dig @192.0.2.54 app.example.com. A`: 10/10 queries replied.
- Toward `192.0.2.53`, UDP/53 timed out on several tries; TCP/53 succeeded in a separate test.

**Interpretation:** signs of degraded interaction with the first resolver, particularly over UDP/53 under test conditions. Not yet proven whether it is the server itself, network filtering, load, NAT, packet loss, or firewall rules.

**Next test:** collect resolver logs, CPU load, query rates, interface counters, firewall flows, and measurements from a second source point. Query the same hostname/record type/time window; do not mass-change DNS client configs before verifying.

### Scenario D — DNS Is Normal Yet Application Still Won't Open

**Symptom:** browser reports a TLS error for an internal application.

**Hypothetical evidence:** dig, nslookup, and Resolve-DnsName all return the right A record; TCP/443 succeeds; curl or browser reports certificate hostname mismatch.

**Interpretation:** DNS measurements show no fault; focus on TLS/SNI configuration, certificates, and the TLS termination point or reverse proxy. Changing DNS to "fix" a certificate error risks misdiagnosing the cause unless evidence shows the IP is wrong.

### Scenario E — IPv4 Works, IPv6 Fails

**Symptom:** some IPv6-enabled machines cannot load the site; IPv4-only machines succeed.

**Hypothetical evidence:** A query returns the right IPv4 address, and AAAA also exists; connecting to the IPv4 address succeeds while IPv6 connections to the AAAA address time out.

**Interpretation:** DNS may publish a syntactically valid AAAA record, yet the IPv6 path or service at that address is nonfunctional. Check IPv6 routing, firewalls, listeners, and backend health per IP family; **do not blame "DNS" merely because users see a generic browser error**.

## 11. Common Mistakes That Skew Results

| Mistake | Why It Is Wrong | Better Approach |
| --- | --- | --- |
| Running only `dig +short`, seeing blank output, concluding name doesn't exist | Loses RCODE and timeout info | Run full output, inspect status/Answer/Authority |
| Querying a public resolver for internal names and seeing NXDOMAIN | Split DNS may intentionally withhold internal names | Use the DNS server designated by VPN/organization |
| Seeing `Non-authoritative answer` and thinking DNS is spoofed | Recursive resolvers are normally not authoritative for external zones | Compare results, resolver source, and authoritative if needed |
| Seeing `Server: UnKnown` in nslookup and concluding DNS server is down | May simply lack a PTR record for the DNS server IP | Check whether the actual record query returned an answer |
| Testing only A and concluding all connections use IPv4 | Apps may query AAAA, prefer IPv6, or use proxy/DoH | Check A, AAAA, app config, and actual connections |
| Comparing tool outputs across different times and DNS servers | Cache/TTL, CDN, and split DNS can alter answers | Keep FQDN, type, server, time consistent; note all differences |
| Immediately disabling DNSSEC or editing zones upon seeing SERVFAIL | SERVFAIL has multiple causes | Correlate logs, resolver, authoritative, and DNSSEC validation |
| Changing client DNS immediately when a site is slow | DNS may already be fast; latency may be in TCP/TLS/HTTP | Measure DNS time relative to connection and HTTP times |
| Clearing cache right before measuring | Destroys state needed to prove stale/negative cache | Record cache, TTL, timestamps, and controls before making changes |
| Treating "DNS took 20 ms" as "website should load in 20 ms" | That is only a single DNS transaction | Measure TCP/TLS/HTTP, TTFB, and app processing |
| Assuming CLI tool answers always match the browser | Browser may use its own cache/DoH, hosts, or proxy | Check the resolution mechanism used by the failing app |

## 12. Practice Exercises: Choosing Tools and Reading Evidence

### Exercise 1 — Comparing DNS Resolvers

**Scenario:** machine A on VPN cannot open `app.corp.example.com`. You have two authorized internal resolvers: `192.0.2.53` and `192.0.2.54`.

1. Write `dig` commands querying A and AAAA records from each resolver with bounded wait times.
2. Write equivalent commands using `nslookup` or `Resolve-DnsName`.
3. Name at least three fields to record when comparing and one non-error reason why answers might differ.

**Suggested solution:**

~~~bash
dig @192.0.2.53 app.corp.example.com. A +time=2 +tries=1
dig @192.0.2.53 app.corp.example.com. AAAA +time=2 +tries=1
dig @192.0.2.54 app.corp.example.com. A +time=2 +tries=1
dig @192.0.2.54 app.corp.example.com. AAAA +time=2 +tries=1
~~~

~~~powershell
nslookup -type=A app.corp.example.com 192.0.2.53
Resolve-DnsName -Name app.corp.example.com -Type AAAA -Server 192.0.2.54
~~~

Record **server**, **FQDN/type**, **RCODE or error**, **answer**, **TTL**, **timestamp**, and VPN state. Differences may arise from split-DNS, caching, zone rollout timing, or DNS policy.

### Exercise 2 — Distinguishing NXDOMAIN, NODATA, and Timeout

Given three **hypothetical** `dig` responses:

~~~text
(1) status: NXDOMAIN; ANSWER: 0
(2) status: NOERROR;  ANSWER: 0;  AUTHORITY contains SOA
(3) communications error ... timed out; no servers could be reached
~~~

**Question:** what condition does each represent? What test should follow?

**Suggested solution:** (1) name does not exist from the resolver's perspective: check name, search suffix, zone, or negative cache; (2) query processed successfully, but no record of the requested type exists: test appropriate A/AAAA/CNAME and verify against design; (3) no DNS reply received: check path to DNS server, UDP/TCP 53, network policy, and another vantage point. Do not interpret (3) as "name does not exist".

### Exercise 3 — Choosing Next Steps After Successful DNS

**Scenario:** all three DNS tools return `app.example.com A = 203.0.113.20`. Browser still cannot connect; `Test-NetConnection -Port 443` to the hostname fails.

**Question:** can you conclude DNS is healthy and a firewall is blocking port 443? What is needed to distinguish?

**Suggested solution:** you can say the A record was returned under test conditions, but cannot claim all browser DNS mechanisms match those tools. TCP failure could stem from IP/route, ACL/firewall, non-listening server, gateway, or return path. Check **the actual target IP chosen by the client (A/AAAA)**, routes, TCP reachability from a control host, firewall flows, listeners, and authorized packet captures/logs.

### Exercise 4 — Handover-Ready DNS Measurement Sheet

Record measurements using this template:

~~~text
Incident ID / symptom:
Timestamp (timezone), device, network, VPN:
Exact application / URL / hostname:
Test target: A / AAAA / CNAME / MX / TXT / other:
Actual resolution mechanism (OS DNS, VPN, DoH, proxy):
Default resolver:
Directly queried resolver:
Command + flags:
RCODE / error message:
Answer (all records), TTL, CNAME chain:
Protocol UDP/TCP, query time, attempt count:
Comparison with control machine/network/resolver:
Authoritative comparison (if applicable):
TCP/TLS/HTTP check results (if performed):
Verified observations:
Hypotheses and areas lacking sufficient evidence:
Next distinguishing test, owner:
~~~

**Passing criterion:** another engineer can read the sheet, rerun an equivalent test, and clearly separate **name resolution failure** from **IP connectivity failure** or **application failure**. Conclusions must be tied to timestamp, source, DNS server, record type, and protocol used.

## 13. Key Takeaways

When checking DNS, always ask five questions:

1. **Did I query the right name and record type?** Distinguish A, AAAA, and others; mind FQDN and search suffixes.
2. **Who is answering?** OS resolver, VPN resolver, internal caching resolver, authoritative DNS, or application DoH?
3. **What response was received?** Distinguish NOERROR with records, NOERROR without records, NXDOMAIN, SERVFAIL, REFUSED, and timeout.
4. **Is the result consistent under the same conditions?** Compare TTL, cache, DNS server, timestamp, IPv4/IPv6, and control hosts.
5. **After DNS, do TCP/TLS/HTTP connections work?** DNS is one isolation point in a dependency chain, not a full-system health check.

**A reliable workflow measures and compares against hypotheses before changing configurations based on evidence.** `dig`, `nslookup`, and `Resolve-DnsName` answer "what did the DNS server say?"; to resolve network incidents completely, connect that finding with IP/routing, TCP, TLS, HTTP, logs, and actual user experience.
