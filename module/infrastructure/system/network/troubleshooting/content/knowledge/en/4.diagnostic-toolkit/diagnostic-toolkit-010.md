# Checking Tool Versions, Privileges, Network Namespaces, and Measurement Limits

During network troubleshooting, two engineers can run `curl` or `ping` and get different outcomes even when both believe they are testing "the same system". The cause is not necessarily in the service: they may be running different tool versions, lacking inspection privileges, standing in different network namespaces, or measuring different protocols. **A test result is only meaningful when you know where the tool ran, with what privileges, at what version, and what it actually measured.**

This lesson belongs to the **Diagnostic Toolkit** chapter of the **NETWORK_TROUBLESHOOTING** module. Its goal is to build the habit of checking execution conditions before using `dig`, `ip`, `ping`, `traceroute`, `nc`, `ss`, `curl`, `openssl`, `tcpdump`, or equivalent tools to investigate DNS, IP, routing, TCP, TLS, and HTTP. Throughout, the mindset is measuring and correlating packet captures and logs to isolate root causes rather than making guesswork configuration changes.

## 1. Four Questions Before Trusting Any Measurement

| Question | Examples to Record | Why Does It Affect Conclusions? |
| --- | --- | --- |
| **Version and packaging** | `curl -V`, SSL backend, HTTP/2 & HTTP/3 support; OpenBSD vs. BusyBox `nc` | Flags, defaults, and supported protocols can differ |
| **Execution privileges** | Regular user vs. admin/root; Linux capabilities; rights to read logs, inspect processes, capture packets | Missing privileges can hide data or fail the command before touching the network |
| **Network namespace / vantage point** | Host, container, pod, VM, WSL, VPN; DNS resolver, routes, proxy, interface | Different callers using the same hostname can traverse different routes and DNS |
| **Measurement limits** | `ping` tests ICMP, `nc` tests TCP, `curl` tests HTTP transactions; timeout duration | Success at one layer never guarantees success at another |

For example: `ping api.example.test` gets no reply, yet `curl https://api.example.test/health` returns HTTP 200. The accurate conclusion is **ICMP did not reply in that test**, not "network connectivity is lost". Conversely, TCP 443 connecting does not prove a valid TLS certificate or healthy application processing.

In the examples below, `api.example.test` is an illustrative hostname and `192.0.2.10` belongs to a documentation-reserved block; **they are not live systems**. Substitute authorized test destinations before practicing.

## 2. Checking Versions and Features Before Running Commands

### 2.1. On Linux

~~~bash
# Locate the binary the shell will execute; "type -a" also reveals aliases/functions.
command -v curl
type -a curl
command -v dig
command -v ip
command -v nc
command -v tcpdump

# Check versions and supported features on common builds.
curl -V
openssl version -a
dig -v
ip -V
ss -V
tcpdump --version

# View actual usage help for the installed binary:
nc -h
traceroute --help
~~~

Not every host has the full toolset installed. Minimal environments may ship BusyBox (`busybox nc`, `busybox nslookup`) with fewer flags than GNU/OpenBSD/BIND builds; app containers may lack a shell altogether. When `command -v` finds nothing, that indicates **a missing tool**, not a DNS, TCP, or server failure.

Especially with `curl -V`, inspect **version, SSL backend, protocols, and features**. A `curl` built with Schannel (Windows) relies on the OS certificate store, whereas an OpenSSL build may consult a different CA store/config. `--http2` and `--http3` only work if the build and linked libraries support them; inspect error messages if a requested protocol is unsupported. A newer `curl` version does not automatically guarantee every feature is compiled in.

### 2.2. On Windows and PowerShell

~~~powershell
# Inspect PowerShell version and command resolution:
$PSVersionTable.PSVersion
Get-Command curl, curl.exe, Resolve-DnsName, Test-NetConnection -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source, Version

# Invoke curl.exe explicitly if installed:
curl.exe --version
where.exe curl
~~~

**Common trap:** in Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`, not `curl.exe`; flags like `-v`, `-k`, and error formatting differ completely. PowerShell 7 and other environments may change command mapping. Always check `Get-Command` inside **the exact active shell session**.

`Resolve-DnsName` and `Test-NetConnection` are built-in cmdlets on eligible Windows environments; do not assume they exist in PowerShell on Linux or in stripped-down Windows images. When seeing "command not found", verify OS, shell, modules, and PATH before blaming the network.

### 2.3. Recognizing Syntax Differences That Skew Results

| Command / Group | What to Verify | Common Mistakes |
| --- | --- | --- |
| `nc` / `netcat` | OpenBSD, GNU, Nmap Ncat, or BusyBox build; whether `-z`, `-w`, `-v` are supported | Copying a command from another machine and mistaking "invalid option" for connection failure |
| `ping` | Linux iputils, BusyBox, or Windows; `-c`, `-n`, `-W` meanings differ | Running `ping -c 4` on Windows using Linux flags |
| `traceroute` / `tracert` | Probe type (UDP, ICMP, or TCP), privileges, and timeouts | Seeing `*` and concluding routers are dropping HTTPS traffic |
| `openssl` | Version, providers/default CAs, flag support | Comparing TLS logs from OpenSSL and Schannel as if using identical verification rules |
| `curl` | SSL backend, env proxies, HTTP version, redirects, and CA bundle | Blaming origin when the command actually went through a proxy |
| `tcpdump` | libpcap version, interface, filter, and capture privileges | Capturing `eth0` on host while real traffic flows in a pod/veth |

**Principle:** a command snippet copied from docs is only a starting point. Run `--help` or check the man page for **the exact installed binary** to confirm flag meanings before citing results as evidence.

## 3. Privileges: Did the Command Fail or Did the Network Fail?

Read-only network inspection commands usually work as a standard user; packet capture, inspecting other processes' sockets, or reading firewall state may be restricted. On Linux, **root and Linux capabilities are not identical**: a UID 0 process inside a container can still lack `CAP_NET_RAW` or `CAP_NET_ADMIN`.

~~~bash
# Check current identity and network namespace (all read-only):
id
whoami
readlink /proc/self/ns/net

# Measurements that usually need no admin privileges:
ip -br address
ip route
ip route get 192.0.2.10
ss -ltn

# Process info attached to sockets may be incomplete without privileges:
ss -ltnp

# Check packet-capture capability; limit packet count:
sudo tcpdump -ni any -c 20 'host 192.0.2.10 and tcp port 443'
~~~

`sudo` in the last example applies only when the operator holds authorized admin/capture rights on that host. `tcpdump` needs raw packet socket access and may be blocked by container capabilities or policies. Granting extra capabilities or relaxing security policy is **a separate operational decision**, never a default step to "fix" a measurement.

| Tool / Action | Typical Privileges | How to Interpret Results |
| --- | --- | --- |
| `dig`, `curl`, `openssl s_client` | Usually require no root, though governed by egress/proxy policy | If name lookup or connect fails, confirm the tool actually executed cleanly |
| `ip addr`, `ip route`, `ss -ltn` | Usually readable by standard users | Reflects current namespace; may hide some process details |
| `ss -ltnp` | Viewing other users' process/socket info may be restricted | Missing process name/PID **does not prove** no listener exists |
| `ping` | Depends on ICMP socket config, permissions, and Linux capabilities | "Operation not permitted" differs from receiving no ICMP reply |
| `tcpdump` / Wireshark capture | Capture/interface privileges, typically root or scoped capabilities | "Permission denied" shows missing capture rights, saying nothing about service traffic |
| Reading OS, firewall, journal logs | Often requires group/role permissions | No logs visible may reflect missing rights, wrong filter, or wrong host |

Never run `chmod 777`, disable SELinux, turn off firewalls, or strip protections just to execute diagnostics. Identify missing permissions first, request **least-privilege access per policy** from administrators, or use existing telemetry/logs. For packet captures, filter by host/port and cap packet count/duration to minimize sensitive data.

In Kubernetes, `kubectl get` or `kubectl exec` permissions are **caller RBAC rights**, distinct from Linux privileges inside the pod. Having `exec` access into a pod does not guarantee `tcpdump` works there; the container still needs both the binary and required capabilities.

## 4. Network Namespaces: Where Are You Measuring From?

Linux **network namespaces** isolate interfaces, IP addresses, routing tables, sockets, and portions of network configuration. A container or pod typically uses a different network namespace than its host. In Kubernetes, standard containers within the same pod share a network namespace, though not necessarily the same filesystem or environment variables.

~~~mermaid
flowchart TB
    U["Laptop on VPN"] -->|Own DNS, route, proxy| G["Gateway / API"]
    H["Linux Host"] -->|Host namespace| G
    P["Pod / container"] -->|Workload namespace| G
    style U fill:#f5f5f5
    style H fill:#f5f5f5
    style P fill:#f5f5f5
~~~

These three callers can see **different DNS IPs, different egress routes, different NAT source IPs**, and receive different access policies. Measuring from the host cannot prove container traffic works; measuring from a VPN laptop does not simulate pod egress.

### 4.1. Commands to Identify Your Vantage Point on Linux

~~~bash
# Check the current shell process's network namespace:
readlink /proc/self/ns/net

# Interfaces/addresses, routing table, expected route to destination:
ip -br addr
ip route
ip route get 192.0.2.10

# Resolver config mounted into the execution environment:
cat /etc/resolv.conf

# Print ONLY proxy environment variable NAMES to avoid leaking URLs with credentials:
env | cut -d= -f1 | grep -Ei '^(http|https|all|no)_proxy$'
~~~

`readlink /proc/self/ns/net` outputs an identifier like `net:[402653xxxx]`; comparing identifiers across processes on the same host tells whether they share a network namespace. This identifier is not an IP and cannot be compared across hosts.

`ip route get` shows the path **the kernel expects to pick for that query**, not a guarantee packets arrive; source/mark-based policy routing, NAT, VPNs, and service meshes can route real app traffic differently. Similarly, `/etc/resolv.conf` lives in the process's mounted filesystem; it is **not solely determined by the network namespace**. Entering a namespace with `nsenter -n` does not automatically switch mount namespaces, resolver files, environment variables, or app proxy settings.

### 4.2. Measuring Inside the Failing Container or Pod

If tools exist inside the workload and you hold proper read permissions:

~~~bash
# Docker: run inspection inside the exact container:
docker exec <container> sh -c 'ip route; cat /etc/resolv.conf'

# Kubernetes: specify Kubernetes namespace, pod, and container:
kubectl exec -n <namespace> <pod> -c <container> -- sh -c 'ip route; cat /etc/resolv.conf'

# Linux host: list named network namespaces managed by iproute2:
ip netns list
~~~

`<container>`, `<namespace>`, and `<pod>` are placeholders—**do not paste them literally into the shell**. `ip netns list` only lists **named namespaces** managed by iproute2, not all container/pod namespaces. If a minimal image lacks `ip` or `sh`, rely on platform observability or an authorized debug container; never alter production images merely to run examples.

On Windows, run `Get-NetIPConfiguration`, `Get-NetRoute`, and `Get-DnsClientServerAddress` in the exact host/session under study. With Windows + WSL2, Docker Desktop, or VPN, the host and virtual Linux/container environments can have distinct network paths. Name the exact environment when comparing, e.g., "PowerShell on Windows host" vs. "bash inside WSL2".

### 4.3. Four Sources of Divergence Even for the Same Hostname

1. **DNS:** laptop uses VPN DNS, pod uses CoreDNS, app uses DNS-over-HTTPS; `dig` and the app's resolver may disagree.
2. **IP family:** `A` returns IPv4, `AAAA` returns IPv6; a host preferring IPv6 may fail while forced IPv4 succeeds. Compare `curl -4` and `curl -6` if supported.
3. **Proxy:** `HTTPS_PROXY`, `HTTP_PROXY`, `ALL_PROXY`, `NO_PROXY`, and browser policies can steer traffic differently. `curl -v` can reveal active proxy usage; redact sensitive URLs or credentials before sharing.
4. **Service mesh/CDN/gateway:** HTTP responses may originate from intermediaries; a `502` at the gateway does not confirm backend DNS/TLS worked.

## 5. Limits: Each Tool Answers Only a Specific Set of Questions

| Tool | Questions It Can Test | What It Cannot Prove |
| --- | --- | --- |
| `dig` / `nslookup` / `Resolve-DnsName` | What the DNS resolver answers for the queried name/record | That the app uses the same resolver; that IP/port is reachable; that HTTP works |
| `getent ahosts` (Linux) | Resolution through Linux NSS name-service configuration | That browsers/apps use the same cache or DoH |
| `ip addr`, `ip route`, `ip route get` | Interface/route config and local expected route | That firewalls allow traffic or destination receives packets |
| `ping` | Whether ICMP echo replies arrive under test conditions | That TCP 443, HTTPS, or the app works |
| `traceroute` / `tracert` / `mtr` | Hop responses to the selected probe type | That every `*` hop is broken; that real app traffic follows the probe path |
| `nc` / `Test-NetConnection -Port` | Ability to establish TCP to IP:port | That TLS is trusted; that API logic works; that UDP works |
| `ss` / `netstat` | Local sockets and states in the inspected scope | That remote clients can reach listeners; that LB routing works |
| `openssl s_client` | TLS handshake and certificate info for chosen endpoint/SNI | That HTTP routes, tokens/permissions, or backends work; CA trust if verify result unchecked |
| `curl` | Requested transaction using current protocol/build/config; HTTP codes, timings | That all other IPs/clients work; that gateway 200 equals healthy business logic |
| `tcpdump` / Wireshark | Packets observed at the capture interface and timestamp | That missing packets don't exist anywhere; that encrypted TLS reveals HTTP bodies |
| `journalctl` / app logs | Events logged by the component at active log level and permissions | That missing logs mean events never occurred; that clocks across hosts match |

### 5.1. DNS: Tools May Query a Different Resolver Than the Application

~~~bash
# Direct DNS response per dig configuration:
dig api.example.test A
dig api.example.test AAAA

# Compare same name via Linux NSS name resolution:
getent ahosts api.example.test

# Test DNS-over-TCP port 53 instead of UDP only when testing a related hypothesis:
dig +tcp api.example.test A
~~~

`dig +short` is handy for grabbing values, yet hides details like `rcode` and DNS flags; when investigating `NXDOMAIN`, `SERVFAIL`, or timeouts, prefer full output. `dig +tcp` tests DNS-over-TCP on port 53, **not** DNS-over-HTTPS. A healthy DNS reply only proves **that resolver and record for that query**. `/etc/hosts`, search suffixes, browser DoH, or app caches may still return something else.

### 5.2. Ping and Traceroute: ICMP/Traceroute Are Probes, Not HTTPS

~~~bash
# Linux iputils: send a bounded packet count:
ping -c 4 api.example.test

# Traceroute on Linux; depending on build, may default to UDP:
traceroute api.example.test

# TCP connect directly tests port 443 (with nc builds supporting these flags):
nc -vz -w 3 api.example.test 443
~~~

On Windows:

~~~powershell
ping -n 4 api.example.test
tracert api.example.test
Test-NetConnection -ComputerName api.example.test -Port 443
~~~

ICMP may be blocked or rate-limited. Hops in traceroute may skip replying to probes while forwarding transit traffic normally; suspecting an intermediate hop requires additional evidence of impact on destination traffic. If `nc` uses UDP or non-TCP probes, record the exact mode used.

### 5.3. TCP, TLS, and HTTP: Check in Order

~~~bash
# Check TLS and SNI: read verification outcome, not merely certificate presence.
openssl s_client -connect api.example.test:443 \
  -servername api.example.test -verify_return_error

# Test HTTPS transaction, keeping connection logs and status codes:
curl -v --connect-timeout 5 --max-time 15 \
  -o /dev/null \
  -w 'ip=%{remote_ip} status=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s first_byte=%{time_starttransfer}s\n' \
  https://api.example.test/health
~~~

`openssl s_client` and `curl` may use different CA trust stores or TLS backends. When `s_client` prints a certificate chain yet reports a **verify error**, never treat TLS verification as passing. Never use `curl -k` or disable TLS verification as an operational fix. When HTTP status is `000`, usually no HTTP response arrived: read `curl`'s native error first.

`time_namelookup`, `time_connect`, `time_appconnect`, and `time_starttransfer` are **timestamps from transaction start**, not isolated durations for each stage; values are also affected by connection reuse, proxies, or protocol differences. For example, high `time_starttransfer` despite fast TLS points toward waiting on server/upstream, though not yet pinpointing which backend is slow.

`curl -I` sends **HEAD**, which is not equivalent to GET; `curl -L` follows redirects and may hit new hostnames/TLS endpoints. `curl --resolve api.example.test:443:192.0.2.10 https://api.example.test/health` temporarily pins name → IP for that connection while preserving SNI and HTTP Host; if traffic uses an HTTP proxy, the proxy may perform its own resolution, altering how the test behaves. Supply verified target IPs and document whenever using such overrides.

### 5.4. Packet Capture: "Not Seen" Does Not Mean "Did Not Happen"

~~~bash
# Check capture interfaces visible to the tool:
sudo tcpdump -D

# Capture up to 30 packets for target TCP 443:
sudo tcpdump -ni any -c 30 'host 192.0.2.10 and tcp port 443'
~~~

If no packets appear, verify **namespace, interface, post-NAT IP, port, capture window, filter, privileges, and whether traffic was actually generated**. For instance, `tcp port 443` misses QUIC on UDP 443. On TLS-encrypted links, HTTP payloads are hidden; captures usually show DNS, SYN/SYN-ACK/RST, TCP retransmissions, TLS handshakes, and relative timing rather than HTTP contents.

Other telemetry like proxy/gateway logs can provide request IDs or `502/504` codes; correlate logs across hosts carefully with clock skew and timezones in mind. Avoid retaining broad captures containing sensitive data.

## 6. Workflow for Verifying Measurement Conditions Before Diagnosing

~~~mermaid
flowchart TD
    A["Record caller, target, timestamp, symptom"] --> B{"Right environment/namespace?"}
    B -- "No" --> B1["Remeasure from the failing source"]
    B -- "Yes" --> C{"Right binary/version/features?"}
    C -- "No" --> C1["Check PATH, aliases, help, and build features"]
    C -- "Yes" --> D{"Sufficient privileges to measure?"}
    D -- "No" --> D1["Note privilege limits; use authorized telemetry"]
    D -- "Yes" --> E["Pick layer-appropriate test, log timeouts and flags"]
    E --> F["Correlate DNS → route/TCP → TLS → HTTP → logs/packets"]
    F --> G["State proven facts and next hypothesis"]
~~~

Practical workflow:

1. **Describe the transaction:** which caller, hostname, TCP or UDP, port, URL/path, timestamp, and whether proxy/CDN/VPN is involved.
2. **Capture context:** OS, shell, container/pod/namespace, routes, resolver, IP family, proxy type; avoid pasting credentials into reports.
3. **Confirm the tool:** binary path, version/features, and syntax; separate command errors from network errors.
4. **Confirm privileges:** if capture or socket access is restricted, document the gap and use logs or metrics from authorized sources instead.
5. **Measure the right layer:** DNS before hostname-based TCP; matching TCP/UDP before TLS; HTTP status and logs to verify application replies.
6. **Establish controls:** same target, same method/port, comparing a healthy source against a failing source; if sources differ, treat that difference itself as the hypothesis under test.

## 7. Practice Scenarios

### Scenario A — "Machine A Has a Network Error Because curl Reports Invalid Flag"

On Windows PowerShell 5.1, an engineer runs `curl -k https://api.example.test` and gets an invalid parameter error. `Get-Command curl` shows `curl` is an alias for `Invoke-WebRequest`. Running `curl.exe --version` confirms the actual binary, and they switch to the right syntax for the tool.

**Classification:** environment/command-invocation error, **not evidence of a TLS or DNS fault**. If testing certificates is the goal, keep TLS verification enabled; never adopt `-k` as a fix.

### Scenario B — "Host Can Reach It, Pod Cannot"

On the Linux host, `curl` returns HTTP 200; the app inside a pod reports DNS timeouts. `readlink /proc/self/ns/net` and `/etc/resolv.conf` show the pod uses a different network namespace and resolver than the host. Retesting from **inside the pod** (or matching telemetry) confirms queries to the pod's resolver receive no reply.

**Classification:** evidence points toward name resolution / path to the pod's resolver. TCP 443 working on the host **does not prove** pod egress works. Inspect CoreDNS, DNS policies, NetworkPolicies, and relevant component logs per permissions; do not rush config changes.

### Scenario C — "TCP Port Is Open, HTTPS Still Blocked"

`Test-NetConnection -Port 443` succeeds, yet `curl.exe -v` reports `certificate verify failed`. Inspect the SSL backend, client CA store, SAN entries, validity dates, SNI, and system clock.

**Classification:** TCP connected in that test; the observed failure is **TLS/identity verification**. Do not conclude generically "the network is still broken", and never disable certificate verification as a workaround.

### Scenario D — "No Packets on Host, So the App Isn't Sending"

An engineer runs `tcpdump -i eth0 tcp port 443` on the host and sees zero packets. The app runs in a pod and uses HTTP/3 over UDP 443. Interface, namespace, **and transport filter** all need correction before concluding anything.

**Classification:** incomplete capture evidence; cannot claim the app isn't sending. Measure in the right namespace/interface, include UDP where relevant, verify request timing, and confirm capture privileges.

## 8. Self-Assessment Exercises

For each observation, determine what conclusion is supported and what to check next.

| Observation | Sound Conclusion | Next Step |
| --- | --- | --- |
| `curl` is missing on a minimal image | Binary absent in measurement environment | Use authorized telemetry/debug tools; do not conclude the network is broken |
| `ss -ltnp` hides PIDs under a normal user | Process details likely restricted by privileges | Check sockets with `ss -ltn` and request logs/appropriate read rights |
| `dig` returns an A record, app says `Could not resolve host` | `dig`'s resolver answered; app's resolution path unproven | Check NSS, `/etc/hosts`, DoH, proxy, namespace, and caller context |
| Ping times out yet HTTPS returns HTTP 200 | ICMP got no reply; HTTPS received an HTTP response | If app still fails, inspect status/body and business logic |
| TCP 443 succeeds, `s_client` reports hostname mismatch | TCP works, TLS name verification failed | Check SNI, SAN, virtual hosts, and issued certificate |
| `tcpdump` on host sees no SYN from pod | Capture did not observe SYN on that interface/filter | Verify namespace, veth, NAT, timestamps, filter, and privileges |

A **minimal measurement log** per test should record:

~~~text
Timestamp / timezone:
Caller: host | VM | container | pod | WSL | VPN
OS / shell:
Tool + binary path + relevant version/features:
User / capture or log privileges:
Network namespace / interface / route / resolver / proxy (as applicable):
Target: hostname, actual IP, port, protocol, URL/method:
Command + flags + timeouts (tokens/credentials redacted):
Verbatim output + HTTP status / request ID / logs / packets if available:
Confirmed facts:
Unknowns and next test:
~~~

## 9. Key Takeaways

Network incidents can **look identical on the surface while stemming from different mechanisms**; tools can also mislead when run in the wrong context. Before declaring "DNS is good", "port is open", or "no packets exist", answer completely: **good for which resolver; open from which source to which IP:port; missing on which interface/namespace/filter; and did the tool have the right version, features, and privileges to see it?** Explicitly stating evidence boundaries and measuring from the exact failing vantage point makes DNS, IP/routing, TCP, TLS, and HTTP diagnosis accurate and repeatable.
