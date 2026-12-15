# Port scanning: probing ports and assessing network exposure

**Port scanning** is the technique of sending packets or connection requests to transport ports on a device to infer which ports have services accepting traffic, which ports reject connections, and which ports are filtered or inconclusive. It is a part of **reconnaissance**: gathering information about the network surface before performing security assessments, deploying services, or investigating incidents.

In the **SECURITY_NETWORK_SECURITY** module, port scanning connects directly to firewall controls, network segmentation, VPNs, IDS/IPS, connection authentication, DNS, Wi-Fi, and cloud environments. A scan result is meaningful when it explicitly identifies **where the observation is made from, which target, which protocol, at what time, and which network policies apply**.

Port scanning has two main uses: administrators inventorying services and validating connectivity policies; adversaries surveying reachable ports to select next targets. Therefore, all active scanning must stay within **owned assets or explicitly authorized testing scope**, with appropriate limits on port counts, rate, and impact.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain IP addresses, protocols, ports, and sockets, along with how a service listens for connections.
2. Distinguish **open**, **closed**, **filtered**, **unfiltered**, **open|filtered**, and **closed|filtered** states in scan output.
3. Explain differences in probing TCP, UDP, IPv4, and IPv6, as well as limitations when inferring services.
4. Run sample scans against **localhost in a controlled test environment** and cross-check with local service states.
5. Interpret results from the perspectives of firewalls, NAT, VPNs, VLANs, cloud security groups, and IDS/IPS.
6. Translate scan findings into attack-surface assessments and recommendations for reducing service exposure and improving monitoring.

## 2. What is a port and why inspect it?

### 2.1. Transport ports vs. physical ports

In TCP/IP, a **port** is a 16-bit number used to distinguish communication endpoints for TCP or UDP on an IP address. The numeric range is **0–65535**; port 0 is reserved and not used as a standard service port. In operational environments, services typically use ports 1 through 65535.

A communication session can be identified by a five-tuple: **source IP, source port, destination IP, destination port, transport protocol**. TCP and UDP share numeric port values, yet belong to separate protocol spaces; **TCP/53 and UDP/53 are two distinct destinations**.

~~~text
Client 192.0.2.10:51432 -- TCP --> Server 192.0.2.20:443
   Source IP      Source port          Target IP    Target port

Physical switch port: jack/uplink port on a network device.
TCP/UDP port: logical identifier for software communication.
~~~

An application can **listen/bind** on a specific address like `127.0.0.1`, on one host IP, or on all suitable addresses. Thus, the same port 8080 may be reachable from the host itself yet unreachable from another machine.

A host can have multiple IPs, multiple network interfaces, multiple namespaces/containers, and differing firewall policies. Finding a port open on one IP **does not mean** that port is open on every IP of the host.

### 2.2. Port numbers only hint at service type

| Common port | Protocol | Associated service | Notes |
|---|---|---|---|
| 22 | TCP | SSH | Port can be changed; requires authentication and admin restrictions |
| 53 | UDP/TCP | DNS | DNS uses both UDP and TCP; DoT/DoH use other ports |
| 80 | TCP | HTTP | May redirect to HTTPS or be a reverse proxy |
| 123 | UDP | NTP | UDP has no handshake like TCP |
| 443 | TCP | HTTPS | Could be a load balancer, reverse proxy, or another application |
| 443 | UDP | QUIC/HTTP/3 | Do not infer UDP results from TCP/443 |
| 445 | TCP | SMB | Generally should not be exposed directly to the Internet |
| 3389 | TCP/UDP | RDP depending on config | Requires source restrictions and authentication protection |
| 5432 | TCP | PostgreSQL | Default port, though the service may run on another port |
| 6379 | TCP | Redis | Do not treat an open port result as proof of data access |
| 8080, 8443 | TCP | Alternate web services | Common convention only, not a mandatory mapping |

IANA distinguishes **System/Well-Known Ports (0–1023)**, **User/Registered Ports (1024–49151)**, and **Dynamic/Private Ports (49152–65535)**. Registration or conventional use of a port does not force an actual application to run on that port.

**Interpretation rule:** "TCP/443 open" means the scanner has evidence that a service or network component is accepting TCP connections at that address/port. It **does not prove** that it is HTTPS, that the certificate is valid, that web content is safe, or that the application has a vulnerability.

## 3. Port scanning is a measurement from a vantage point

Consider the following diagram:

~~~mermaid
flowchart LR
    E[External Internet scanner] --> FW[Perimeter firewall]
    FW --> RP[Reverse proxy TCP/443]
    RP --> APP[Internal app TCP/8080]
    APP --> DB[(Database TCP/5432)]
    VPN[Tester over VPN] --> VFW[VPN policy]
    VFW --> APP
~~~

A machine on the external Internet might see only **443/tcp open**, while an authorized user in the application network sees **8080/tcp open**, and only authorized workloads see **5432/tcp open**.

Port scanning measures **reachability at a specific time and along a specific path**:

- **Source/vantage point:** source IP, VLAN, geographic location or cloud region, VPN state.
- **Destination:** target IP, IPv4/IPv6 address family, interface/resolved hostname.
- **Transport:** TCP, UDP; other protocols cannot be inferred from TCP/UDP results.
- **Path:** routes, ACLs, security groups, NAT, proxies, load balancers, host firewalls.
- **Time:** service states, rules, scaling, and rate-limit thresholds change over time.

If two scan sources receive different results, **that may be the exact intended outcome of segmentation policies**. Do not rush to conclude the tool is broken or the system is vulnerable.

### 3.1. IP addresses, DNS, and scan targets

A domain name can resolve to multiple IPv4/IPv6 addresses, a CDN, or a load balancer; one IP address can serve multiple domains based on SNI/Host headers. Scanning a single IP does not represent the entire application access path through DNS and reverse proxies.

In cloud/Kubernetes environments, DNS records, virtual IPs, or load balancers can change. Reports must record the tested hostname, resolved address, timestamp, observation source, and relevant network architecture.

## 4. How does TCP port scanning work?

TCP is a connection-oriented stateful protocol. Probing typically relies on **SYN, SYN-ACK, ACK, RST**, and network error responses.

### 4.1. TCP state when a port accepts connections

~~~text
Scanner                                 Listening TCP service
     | ------- SYN ------------------------> |
     | <------ SYN + ACK ------------------- |
     | ------- ACK ------------------------> |
     |              TCP connection established
~~~

A **SYN-ACK** response from the target indicates the port shows signs of being **open** to a SYN probe. A TCP connect scanner typically completes the handshake via the operating system and may close the connection immediately afterward.

### 4.2. TCP state when a port rejects connections

~~~text
Scanner                                 Host with TCP stack
     | ------- SYN ------------------------> |
     | <------ RST (often with ACK) -------- |
     |              Connection refused
~~~

An appropriate **RST** response usually leads tools to report **closed**: the host or a component acting on the target's behalf replies that it does not accept connections on this port. This response can be generated by the host, a firewall, or an intermediary device, so it is not absolute proof of processes on the target host.

### 4.3. State when packets are filtered or no response arrives

~~~text
Scanner                                 Firewall / target
     | ------- SYN ------------------------> |    [DROP]
     |                  ...                  |
     | <------ no response ----------------- |
~~~

A tool may report **filtered** if no response arrives after retries per policy or if certain ICMP unreachable errors indicating blocking are received. However, **silence** can also result from packet loss, network congestion, rate limiting, a down host, or an asymmetric return path failing to reach the scanner.

**Important:** not receiving a SYN-ACK does not prove no service is running. A firewall may hide services behind it.

## 5. Nmap states and how to interpret them properly

Nmap commonly uses six port state labels. These are **inferences from probes**, not fixed attributes inside the target operating system.

| Nmap state | Practical meaning | What cannot be concluded automatically |
|---|---|---|
| **open** | Indication that an application/component accepts connections or datagrams on the port | That the service is vulnerable or the scanner has permission to use it |
| **closed** | Target is reachable, but the port is not accepting the probed connection/packet type | That all other services are closed or no firewall exists |
| **filtered** | Filtering or path behavior prevents determining whether the port is open | That no process is listening at the target |
| **unfiltered** | Port is reachable by the probe, but open vs. closed is unknown; common in ACK scans | That an application is listening |
| **open|filtered** | Responses cannot distinguish an open port from filtering; common in UDP scans | That the service is definitely open |
| **closed|filtered** | Probe cannot distinguish closed from filtered in certain specialized scan types | That service configuration is confirmed |

A line such as **8080/tcp open http-proxy** carries two layers of information: **port state** and a **service label** derived from a database/matching logic. The service label may be wrong when apps run on non-default ports; version detection also has its own reliability limits and conditions.

### 5.1. Common TCP scenario table

| Signal from TCP SYN | Common inference | Factors to cross-check |
|---|---|---|
| Valid SYN-ACK | open | Load balancer, proxy, SYN proxy, or the host itself may respond |
| Valid RST | closed | Response may come from the host or a firewall |
| No reply after suitable retries | filtered or indeterminate | Drop, host down, packet loss, rate limit, routing |
| ICMP administratively prohibited unreachable | filtered | ICMP type and which router/intermediary generated the reply |
| Connection opens then closes immediately | TCP may be open | Application policy, TLS, allowlist, load conditions |

**Example:** if `22/tcp` is **filtered** from the Internet yet **open** over an administrative VPN, that may be the intended result of the security architecture. Verify the VPN path and access permissions before concluding controls are effectively enforced.

## 6. Common port probing methods

### 6.1. TCP connect scan

The tool uses the operating system's TCP connect interface to attempt establishing a session. In Nmap, this is typically **-sT**.

- **Advantages:** works in environments without raw socket privileges; simple mechanism, easy to explain and cross-check.
- **Limitations:** creates full connections to services, which can produce connection logs, consume application resources, or trigger protective controls.
- **When to use:** authorized surveys, checking a small set of ports in a lab, or testing legitimate access points.

### 6.2. TCP SYN scan

The tool sends TCP SYN packets and analyzes SYN-ACK, RST, or lack of reply without necessarily completing a full application TCP session. In Nmap, this is typically **-sS**.

- **Advantages:** assesses TCP state from initial handshake signals.
- **Limitations:** usually requires privileges to send/receive raw packets; systems, firewalls, and IDS can still log or alert on it; SYN proxies, packet loss, and intermediary policies can alter results.
- **Note:** the phrase "half-open" describes the handshake method; **it does not mean invisible to monitoring systems**.

### 6.3. UDP scan

UDP has no session-establishment handshake like TCP. Tools must rely on application replies or network error messages:

- Valid UDP reply from the service → grounds to conclude **open**.
- ICMP Destination Unreachable, **Port Unreachable** (IPv4 Type 3 Code 3) from the target under proper conditions → usually **closed**.
- No response → may be **open|filtered**, because UDP apps may answer only valid requests, firewalls may drop packets, or ICMP may be rate-limited.
- Certain error replies indicating network filtering → may be **filtered**, depending on ICMP code and probe.

Because of this mechanism, UDP scans can be **slow** and harder to interpret than TCP. Services like DNS, NTP, and QUIC may require properly formatted messages to respond. Never infer whether UDP/443 is open or closed solely from TCP/443 results.

### 6.4. ACK scan and filter testing

A TCP ACK probe can help infer whether packets pass through certain filters, yet **does not directly determine whether a port is open**. For instance, **unfiltered** does not mean "a service is listening." A stateful firewall may handle ACK packets outside established connections differently, affecting inferences.

Therefore, distinguish **port/service inventory scans** from **path or packet-filtering policy probes**. They answer different questions.

### 6.5. Service discovery and version checking

Once a port is known to be reachable, tools can send application requests to attempt identifying the protocol, banner, or version (such as Nmap's **-sV** mode).

This adds context but provides no guarantees:

- Banners can be altered, hidden, or generated by a reverse proxy.
- Two applications can share a port, and one application can run on a non-standard port.
- TLS requires completing an appropriate handshake before reading inner application behavior.
- Displayed versions may not reflect backported patches.
- Version detection **does not equal** confirming an exploitable vulnerability.

In sensitive production environments, sending service-detection probes requires separate limits because it generates more requests than a basic connection check.

## 7. Defining scope before scanning

For inventory or security validation, lock down scope in writing or an equivalent operational agreement before running any active command:

| Scope element | Questions to confirm |
|---|---|
| **Assets** | Which IPs, hostnames, CIDRs, endpoints, and lab/staging/production environments are authorized? |
| **Authorization** | Who owns the assets, who grants approval, and which assessment methods are permitted? |
| **Protocols/ports** | TCP/UDP, which port sets to check, and is IPv6 in scope? |
| **Scan source** | Which source IP, VLAN, VPN, or cloud network is the appropriate observation point? |
| **Timing/rate** | When is it permitted, and what are the rate and concurrency limits? |
| **Avoidance zones** | Are there OT/ICS systems, medical devices, legacy hardware, or connection-limited services? |
| **Data and logs** | Where are results stored, who has access, and which sensitive addresses must be redacted? |
| **Stop/response plan** | Who monitors, and what anomaly thresholds mandate halting the check? |

A single scan can generate traffic flagged as anomalous by IDS/IPS, fill logs, trigger automated blocks, or exhaust legacy service resources. A small, controlled scan generally yields **more useful results** than a broad scan without knowing what is being measured.

## 8. Safe practice on localhost

This section uses **127.0.0.1** (IPv4 loopback). All illustrative Nmap commands target the local machine running the lab. Do not substitute other parties' assets without authorization. Examples assume **Python 3** and **Nmap** are installed; these are practice instructions for learners to execute in a lab, not actions already executed in this article.

### 8.1. Start a test HTTP service

Open the first terminal:

~~~bash
python3 -m http.server 8080 --bind 127.0.0.1
~~~

On Windows, the equivalent command may be:

~~~powershell
py -3 -m http.server 8080 --bind 127.0.0.1
~~~

The service binds only to loopback, serving HTTP/TCP on port **8080**. Run it inside a test directory containing no confidential data, because a simple HTTP server serves files from the working directory to connecting clients. Stop with **Ctrl+C** when finished.

### 8.2. Check TCP ports with Nmap

Open a second terminal:

~~~bash
# Check exactly two ports on the local host
nmap -sT -p 8080,8081 127.0.0.1
~~~

**Illustrative** output, which varies by service, OS, firewall, and lab conditions:

~~~text
PORT     STATE  SERVICE
8080/tcp open   http-proxy
8081/tcp closed blackice-icecap
~~~

Labels in the **SERVICE** column in basic output usually come from a port→service lookup table, **not necessarily from actual protocol confirmation**. In this lab, we know **8080 is an HTTP server** from the command we launched; the **open** state indicates the port accepts connections from localhost. If port 8081 is already used by another app, it will no longer appear closed.

You can request service detection for port 8080:

~~~bash
# Request additional detection only on a single lab port
nmap -sT -sV -p 8080 127.0.0.1
~~~

Additional probing may return details about HTTP or the Python server, though accuracy depends on versions, service responses, and Nmap version.

### 8.3. Cross-check listening state on the host

On Linux:

~~~bash
# View TCP listening sockets, inspect the Local Address column
ss -lnt

# Filter lines containing port 8080 if needed
ss -lnt | grep ':8080'
~~~

On Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 8080 |
  Format-Table LocalAddress, LocalPort, State, OwningProcess
~~~

**Compare the two perspectives:**

- **Local listener:** which address and port the process binds to.
- **Remote scan:** whether a specific source can connect to that address/port.

A listener bound to **127.0.0.1:8080** normally cannot be reached from another machine via the server's LAN IP. To test controls along a real network path, you need a multi-host lab or an authorized isolated virtual network with clear path diagrams and rules.

### 8.4. Small-scale UDP check

UDP requires more cautious interpretation; a localhost observation example:

~~~bash
# A specific UDP port on the lab machine itself
nmap -sU -p 5353 127.0.0.1
~~~

State may be **closed**, **open**, or **open|filtered** depending on the application and OS response. If a UDP port has no replying service, do not treat silence as proof of a service. Only use protocol-specific probes when you understand the protocol and have test authorization.

### 8.5. IPv6 is a separate space to check

If the OS and Nmap support IPv6 loopback:

~~~bash
nmap -6 -sT -p 8080,8081 ::1
~~~

Because the server in step 8.1 bound only to **127.0.0.1** (IPv4), **::1:8080** may not be open even though **127.0.0.1:8080** is open. This is a practical example showing **IPv4 and IPv6 do not always share the same listeners or policies**.

If the machine lacks IPv6 support or appropriate routes, the result may be a connection error rather than a port state.

## 9. Analyzing packets and logs to understand results

Lab traffic can be observed using OS-supported packet capture tools. On Linux, with appropriate privileges and loopback interface **lo**:

~~~bash
# Observe lab TCP traffic on loopback
sudo tcpdump -i lo -nn 'tcp port 8080 or tcp port 8081'
~~~

This is an **observation** command; the tool may require network administration privileges. On some platforms, loopback interface names or capture support differ. The goal is to correlate:

- **SYN → SYN-ACK → ACK:** TCP connection established.
- **SYN → RST:** port refused.
- **SYN with no response:** inspect firewalls, routes, measurement points, and packet loss further; insufficient basis to claim the issue lies on the server.

Common Wireshark display filters:

| Display filter | What is observed |
|---|---|
| **tcp.port == 8080** | TCP traffic with either endpoint on port 8080 |
| **tcp.flags.syn == 1 && tcp.flags.ack == 0** | Common initial SYN packets |
| **tcp.flags.reset == 1** | TCP packets with the RST flag set |
| **udp.port == 5353** | Corresponding UDP traffic |
| **icmp \|\| icmpv6** | Network error/path status messages |
| **ip.addr == 127.0.0.1** | Filter IPv4 loopback traffic in supported capture files |

**Capture limitations:** packets may be omitted by drivers/offloading, absent due to selecting the wrong interface, or blocked by a firewall elsewhere before reaching the machine. On switched Ethernet, a normal host does not automatically see unicast traffic between other ports; authorized SPAN/mirror/tap configuration is needed to observe at that point.

## 10. Why does the same port yield different results?

### 10.1. Host firewall vs. network firewall

A **host firewall** running on the receiving machine and a **network firewall** along the path may enforce different policies. A service can still be listening when a network scan returns **filtered**.

Example:

~~~text
Admin machine via VPN -- allow TCP/22 --> Firewall --> SSH Server:22
Internet host         -- deny TCP/22  --> Firewall --> SSH Server:22

SSH listener on server: running.
Internet scanner: may see filtered.
VPN scanner: may see open.
~~~

When testing, record network rules, host rules, process state, and actual source IP.

### 10.2. NAT, reverse proxies, and load balancers

A public address may be NATted or proxied to another service. The responding port sometimes belongs to a **load balancer or reverse proxy**, not the final application. A public service on TCP/443 may forward to backends on TCP/8080 or TCP/8443 that Internet sources cannot reach directly.

With stateful NAT, direction, mappings, and port forwarding determine reachability. Do not infer internal results solely from scanning a public address; some devices do not support or restrict NAT hairpinning.

### 10.3. ACLs by source, time, or identity

Firewalls can filter by source, network zone, established connections, time schedules, or authentication state. Some services open only after VPN login, role assignment, device posture checks, or policy updates.

**Results from one source address do not prove the same rule applies to all sources.**

### 10.4. Dynamic services and resource limits

In auto-scaling, containers, Kubernetes, or failover systems, backends can disappear or change state. Overloaded services, rate limiting, or packet loss can also skew inferences.

When results conflict, verify via **logs, routing, firewall policies, target addresses, and listener states at the same timestamp**, rather than immediately increasing scan speed.

### 10.5. IPv4 and IPv6

A service may listen on **0.0.0.0**, **127.0.0.1**, a specific IPv4 address, **::**, **::1**, or a specific IPv6 address. Dual-stack behavior for IPv6 listeners depends on the OS and socket configuration. IPv6 firewalls and routes can also be independent of IPv4.

In threat modeling, "no port seen on IPv4" is not enough to conclude the host does not expose that service over IPv6.

## 11. Port probing workflow for security validation

A recommended operational workflow for administration teams:

### Step 1 — Define the question

Ask specific questions instead of "scan to see what's there":

- Is SSH management exposed from the guest network?
- Does internal DNS accept UDP/TCP 53 only from authorized subnets?
- After a firewall update, are Internet connections to database ports blocked?
- Did any new TCP/UDP ports appear on the server after a deployment?

### Step 2 — Gather diagrams and intended policies

Document an asset table: hostname, IP, owner, server role, expected services, subnet/VLAN, zone, firewall/security group, VPN scope, across both IPv4 and IPv6.

Example intended policy for a hypothetical environment:

| Target | Test source | Expected service | Expected outcome |
|---|---|---|---|
| Web frontend | Internet | TCP/443 | open |
| Web frontend | Internet | TCP/22 | filtered or unreachable by design |
| Database | Application subnet | TCP/5432 | open if authorized |
| Database | Guest network | TCP/5432 | unreachable |
| Admin server | Valid admin VPN | TCP/22 | open for authorized users |
| Admin server | Public Internet | TCP/22 | unreachable |

This table is only an **architectural example**, not a verified configuration. Add IPv6 addresses, special rules, and reverse-direction flows per reality.

### Step 3 — Select minimal test ports and sources

First probe only the services needing verification from each vantage point required to confirm policy. In sensitive networks, coordinate with operations to cap bandwidth, connection counts, and timing.

A tightly scoped result set is often more useful than large scans: knowing that Guest VLAN **cannot reach TCP/5432**, while the app subnet **can reach TCP/5432**, is direct evidence for a segmentation control.

### Step 4 — Record results and context

Each record requires at minimum: **timestamp, source host, target IP/hostname, protocol, port, state, tool/method, recent policy changes, supporting evidence**.

Standardize the record:

~~~yaml
asset_id: "database-lab"
timestamp: "2026-01-15T10:00:00+07:00" # Illustrative timestamp
source_zone: "test-app-subnet"
source_ip: "192.0.2.10"              # RFC 5737 documentation address
target_ip: "192.0.2.20"              # Not a live endpoint
protocol: "tcp"
port: 5432
observed_state: "open"
expected_state: "open-for-approved-apps"
method: "tcp-connect"
assessment: "Needs cross-check with rules and DB auth permissions"
evidence: "Authorized test output and corresponding logs"
confidence: "observed-once"
~~~

Ranges **192.0.2.0/24, 198.51.100.0/24, and 203.0.113.0/24** are reserved for documentation; do not use them to look for live Internet assets.

### Step 5 — Verify unexpected results

If a port is **open** unexpectedly:

1. Confirm exact IP, protocol, VLAN/route, and timestamp.
2. Check host listeners, bound IPs, processes, containers, or corresponding load balancers.
3. Cross-check firewalls, NAT, security groups, ACLs, and logs for the same flow.
4. Check whether the service is approved and configured with authentication/encryption and source restrictions.
5. Record the owner, impact, and required changes; re-verify after remediation.

If a port is **filtered** when expected **open**, prioritize checking path outages, service status, DNS, routing, policies, packet loss, and NAT/proxy points before claiming the firewall is "blocking properly."

### Step 6 — Assess risk rather than just counting ports

**The count of open ports is not the sole measure of risk.** A public TCP/443 application that is hardened, strongly authenticated, and patched may be acceptable; an unexpectedly open admin or database port can be severe even if it is just **one** port.

Assess based on: asset sensitivity, reachability, authentication/authorization, encryption, configuration, version and patches, impact of compromise, monitoring, response capability, and evidence certainty.

## 12. Port scanning in threat modeling and layered architecture

Place adversary capabilities in their proper context:

| Adversary profile | Survey capability | What cannot yet be inferred |
|---|---|---|
| Internet actor | Attempts connections to public services and logs own replies | Sees ports open only within employee VLANs |
| Device on guest Wi-Fi | Probes network targets permitted by guest policy | Can bypass VLANs or read HTTPS payloads |
| Standard VPN account | Observes services permitted by VPN ACLs | Holds admin rights or access to all subnets |
| Host in application subnet | Probes DB/API ports reachable from that host | Holds DB credentials or data modification rights |
| Principal with firewall/cloud policy edit rights | May alter reachability if permissions allow | Independently holds secrets, compromises workloads, or decrypts all traffic |

Port scanning is a **source of evidence about attack paths**: which TCP/UDP ports can reach the target? Yet an actual exploitation path also depends on applications, credentials, configurations, vulnerabilities, security controls, and operational conditions.

~~~mermaid
flowchart TD
    A[Adversary at source S] --> B{IP path to target T?}
    B -->|No| Z[Cannot evaluate port along this path]
    B -->|Yes| C{Firewall / ACL allows probing port P?}
    C -->|No or unclear| D[Filtered / verify path]
    C -->|Yes| E{TCP/UDP gives valid response?}
    E -->|Yes| F[Open or Closed depending on protocol & response]
    E -->|No| G[Filtered or Open|Filtered depending on probe]
    F --> H[Assess auth, encryption, and app permissions]
    G --> I[Cross-check logs, policy, listener, and packet loss]
~~~

This diagram supports **reasoning**, not an algorithm guaranteed to emit a single state: scanners differ in how they handle timeouts, retries, and responses, which can yield different labels.

## 13. Detecting scanning activity via network monitoring

Port scanning often produces access patterns distinct from normal application behavior. Defensive teams can observe via firewalls, IDS/IPS, flow logs, endpoint management, and service logs.

### 13.1. Indicators that may appear

| Indicator | Possible interpretation | Limitations |
|---|---|---|
| One source probes **many ports on one target** quickly | Deep survey of one host | May be an approved asset check or monitoring system |
| One source probes **the same port across many targets** | Surveying one service type across hosts | Could also be health checks or legitimate apps |
| Many incomplete SYN connections | May be probes, connection errors, congestion, or SYN scan | Insufficient alone to conclude an adversary |
| Spike in RST/ICMP Port Unreachable rates | Many refused connections / closed ports | May result from deployment or misconfigured service discovery |
| Many firewall denies across port or host ranges | Flows dropped by rules, possibly probing | Retrying applications can cause similar patterns |
| Service banner requests deviating from user behavior | Service detection or health checking | Requires context, timestamps, and authorized source info |

IDS/IPS systems like Suricata or Snort can have rules detecting scan signals; connection analyzers like Zeek, NetFlow/IPFIX, and firewall logs reconstruct behavior over time. **IDS detection does not mean IPS blocked the traffic**, and visibility is only complete where sensors actually see the relevant traffic.

### 13.2. Correlate instead of merely counting packets

An alert is more reliable when combining:

1. **Source:** which IP, which VLAN/VPN/role, is it an authorized scanner?
2. **Targets:** how many hosts, did it touch sensitive systems or management zones?
3. **Port distribution:** same port across many hosts or many ports on one host?
4. **Time window:** rate, retry counts, changes over time.
5. **Outcomes:** TCP RST rate, connection successes, ICMP errors, and firewall denies.
6. **Other evidence:** 802.1X/NAC, DNS, VPN, workload logs, firewall changes, and ops tickets.

One source IP might be a NAT gateway shared by many devices, aggregating multiple clients; or it might be an authorized internal test machine. Do not automatically label every scan pattern an attack without context.

### 13.3. Conceptual detection rule example

To reduce noise, an internal rule might watch for **one source attempting connections to distinct destination ports exceeding a threshold on the same host within a short window**, while excluding managed asset scanners and endpoints with specific automated workloads.

Concrete thresholds must be tuned to the organization's baseline: software dev networks behave differently from OT networks, and monitoring managers differ from employee laptops. Document timing, exceptions, approvers, and log retention policies.

## 14. Measures to reduce exposure surface

Port scanning is not something to "disable completely"; what matters is that **only necessary services are reachable from appropriate sources**.

### 14.1. Host-level controls

- Remove or disable unnecessary listeners; manage services and proper bind IPs.
- Do not publish admin interfaces, debug endpoints, metrics, or databases to the Internet without need.
- Use host firewalls following least privilege across both IPv4 and IPv6.
- Enforce strong authentication, TLS/mTLS where needed, software updates, and sound secret policies.
- Log access and configuration changes; do not treat hiding banners or changing ports as authentication.

### 14.2. Network-level controls

- **Firewall/ACL:** restrict source–destination–protocol–port by use case; do not permit everything for convenience.
- **VLAN/subnet segmentation:** separate users, guests, servers, databases, and management; enforce inter-zone policies.
- **VPN/ZTNA:** open paths only to resources needed by authenticated, authorized roles.
- **IDS/IPS:** observe/restrict anomalous behavior at effective boundaries.
- **NAT and reverse proxies:** can reduce backend exposure, provided there are no unintended bypass paths or public interfaces.
- **Physical port/Wi-Fi management:** 802.1X, NAC, guest isolation to restrict devices joining privileged zones.
- **DNS governance:** DNS does not prove open ports, yet record controls and logs help spot public services or new endpoints.

A **deny** rule on an external firewall does not stop hosts in the same VLAN from accessing a service directly if traffic never crosses that firewall. Know where policy is actually enforced.

### 14.3. For cloud and Kubernetes

- Inspect **security groups, network ACLs, routes, public IPs, Internet gateways, load balancer listeners**, and host policies.
- Do not assume "private subnet" guarantees safety if VPNs, peering, Transit Gateways, private endpoints, or broad cloud control-plane permissions exist.
- For containers and Kubernetes, inspect container listening ports, Service/Ingress/Gateway/NodePort configs, and actual NetworkPolicies; an app exposing a port internally does not necessarily mean public Internet exposure.
- Cloud firewalls may use stateful or stateless rules; understand how return traffic is permitted along the path.
- Monitor configuration drift, especially admin/database ports opened by automated deployments.

**Desired outcome:** an approved service catalog, valid connectivity paths, least-privilege policies, test evidence from observation zones, and change-monitoring mechanisms.

## 15. Limitations and common mistakes

### 15.1. "Closed" does not mean secure

A **closed** port simply is not accepting connections at that test time and scope. Services on other ports, intermittent services, or non-network vulnerabilities can still exist. Moreover, state from one source does not represent the entire network.

### 15.2. "Open" does not mean vulnerable

An open port may be a required service that is hardened and intentionally public. Vulnerability assessment requires version data, configuration, authentication, and technical evidence; standalone port scanning is **information gathering**, not exploitation validation.

### 15.3. "No response" does not strictly mean filtered

Timeouts can come from lost connectivity, firewall drops, overloaded services, or UDP behavior. Nmap uses retries and classification rules; confidence requires combining telemetry at network points.

### 15.4. An open port does not prove the backend application

TCP/443 may receive SYN-ACK from a reverse proxy while the actual backend is down. Conversely, an app may run on a non-standard port, use a UNIX domain socket, or listen only on loopback.

### 15.5. Scanning from the Internet does not reflect internal exposure

A port filtered externally may be open to hosts in the app VLAN; guest networks, VPNs, and site-to-site links may each see different services. Valid conclusions must tie to a **specific vantage point**.

### 15.6. Scanning only TCP misses UDP and IPv6

DNS, NTP, QUIC, and many other protocols use UDP. An IPv4 policy may not apply equivalently to IPv6. Test scope must match actual assets and network flows.

### 15.7. Increasing speed does not always add value

Aggressive scanning can flood logs, hit rate limits, trigger alerts, or disrupt services. Especially for legacy network gear, OT, or resource-constrained products, coordinate to cap rates and monitor impact.

## 16. Scenario analysis exercises

### Scenario A — SSH from two vantage points

From the Internet, an administrator sees **22/tcp filtered**. After connecting to an authorized VPN, the same target reports **22/tcp open**.

**Question:** do the results conflict, and what additional evidence is needed?

**Hint:** not necessarily conflicting. The VPN and firewall may allow TCP/22 only from the admin subnet. Confirm target address, VPN permissions, source-based rules, firewall logs, SSH listener state, and IPv6 path if used. Do not conclude that filtered means SSH is stopped.

### Scenario B — Silent UDP/53

A probe reports **53/udp open|filtered** from a client; meanwhile, checking the DNS service on the server shows the DNS server is running.

**Question:** can you conclude DNS accepts queries from that client?

**Hint:** not yet. The scanner may have sent an unsuitable probe, the device may answer only authorized subnets, ICMP may be rate-limited, or a firewall may drop packets. Cross-check with an authorized valid DNS query, resolver logs, and firewall logs; distinguish a local listener from client reachability.

### Scenario C — Private database has an open port

From an application host, **5432/tcp open** appears on the database. From an Internet host, **5432/tcp filtered**.

**Question:** should the database port be closed?

**Hint:** this may be the intended design: the app needs DB access while the Internet must be blocked. Evaluate network policies, authentication, encryption, workload DB permissions, and alternate paths next. Do not close a business-required port without a design change request.

### Scenario D — HTTP service on port 8080

A lab host runs an HTTP server on **127.0.0.1:8080**. A local scan returns **open**, while another machine on the same LAN cannot reach **LAN-IP:8080**.

**Question:** why?

**Hint:** the listener is bound to IPv4 loopback; LAN-IP is a different address. Check the bind address, host firewall, and routes. A local loopback scan does not predict reachability from other hosts.

### Scenario E — IDS reports many probed ports

An IDS logs one source probing 15 ports on an admin server within one minute. The source is an approved scheduled scanner.

**Question:** how should the alert be handled?

**Hint:** verify the scan schedule, scope, scanner host identity, change ticket, and traffic type; document an evidence-based conclusion. Do not label it an "attack" solely for hitting multiple ports; nor should you ignore every event from a scanner if anomalies appear in targets, rate, or credentials.

## 17. Port inventory and verification checklist

- [ ] Obtained testing authorization, asset scope, timing window, and impact limits.
- [ ] Distinguished **TCP ports**, **UDP ports**, and physical ports.
- [ ] Recorded **observation source**, target address, and scan timestamp.
- [ ] Identified target ports to probe based on services and business functions.
- [ ] Considered both IPv4 and IPv6, DNS names, and resolved addresses.
- [ ] Understood the meanings of **open, closed, filtered, unfiltered, open|filtered, closed|filtered**.
- [ ] Cross-checked unexpected findings with listeners, firewalls, NAT, routes, proxies, and logs.
- [ ] Documented VLAN/VPN/cloud policies applied to each flow.
- [ ] Distinguished **port reachability** from **authentication, authorization, and vulnerabilities**.
- [ ] Reviewed scan detection mechanisms and false-positive handling.
- [ ] Identified unexpected ports to close, restrict by source, or protect further.
- [ ] Re-verified after changes and archived evidence per procedure.

**Academic conclusion:** port scanning provides a slice of **services reachable from a network vantage point**. Its greatest value lies not in the number of ports listed, but in using results to validate segmentation design, firewalls, VPNs, cloud policies, and service states—thereby reducing attack paths, spotting drift, and maintaining a secure network architecture.
