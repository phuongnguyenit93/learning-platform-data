# Active scanning: active probing in network reconnaissance

**Active scanning** is the process of purposefully sending packets or requests to a device, service, or network range and analyzing the responses to learn what is reachable and observable. Unlike merely reading documentation or collecting pre-existing datasets, active scanning **generates new traffic** toward the target and can be detected by firewalls, IDS/IPS, server logs, or monitoring systems.

In the **SECURITY_NETWORK_SECURITY** module, understanding active scanning helps learners inventory the attack surface, validate segmentation and firewall rules, assess service exposure, verify IDS/IPS telemetry, and design secure network architectures across LAN, VPN, Wi-Fi, and cloud environments. This technique can be used by administrators to evaluate their own systems or by external actors to survey a target. **Scan results reflect what is observed from a specific vantage point and time**, not an absolute inventory of every asset or vulnerability.

> **Practice scope:** Only scan addresses, services, and accounts within a lab environment or systems with explicit authorization. Active scanning can add load, trigger protective controls, and disrupt fragile services or industrial/IoT devices; scope and rate limits must be defined before execution.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish **passive reconnaissance** from **active scanning**, as well as host discovery, port scanning, service discovery, and configuration checks.
2. Explain the roles of ICMP, TCP, UDP, ARP, and IPv6 Neighbor Discovery when probing for presence and services.
3. Interpret **open, closed, filtered, and open|filtered** results without equating them to security vulnerabilities.
4. Describe an authorized, rate-controlled scanning workflow with verifiable evidence.
5. Connect active scanning to firewalls, IDS/IPS, network segmentation, VPNs, DNS, and cloud access controls.

## 2. Where does active scanning fit in reconnaissance?

**Reconnaissance** is the phase of learning about a target, network, and reachable surface. There are two complementary groups of techniques:

| Criterion | Passive reconnaissance | Active scanning |
|---|---|---|
| Collection method | Reading public sources, inventory data, documentation, and existing logs, or observing authorized traffic | Sending probe packets/requests to the target system and inspecting responses |
| Interaction with target | May create no new sessions or traffic toward the target host | Involves network interaction with the target address or service |
| Examples | Reviewing internal network diagrams, existing DNS records, CMDB, flow logs | Host discovery, TCP/UDP port scans, service banner queries |
| Footprint | Usually less visible on the target host itself; accessing data sources may still be logged | Easily appears in firewall logs, NetFlow/IPFIX, web/server logs, and IDS alerts |
| Reliability | May be outdated or inaccurate at the source | More direct observation, but affected by scan vantage point, packet filtering, and timing |
| Operational risk | Usually low when reading authorized sources | Can cause load, log noise, or impact sensitive services |

Active scanning **does not equate to vulnerability exploitation**. Finding TCP/443 open indicates that a service or intermediary device accepts connections on that port; it does not prove the service has a CVE, allows code execution, or leaks data. Deep weakness testing requires its own scope, methodology, and authorization.

A typical workflow used by network security teams:

~~~text
Scope and testing authorization
          │
          ▼
Preliminary inventory, network diagram, assumptions
          │
          ▼
Scoped host discovery
          │
          ▼
Port scanning against the target port list
          │
          ▼
Service identification and configuration cross-check
          │
          ▼
Verify results with logs and system owners
          │
          ▼
Defensive recommendations, change records, and rescanning
~~~

## 3. What does active scanning see across protocol layers?

A **probe** is a packet or request sent to test a hypothesis. Responses may be a successful reply, a refusal, an error message, or silence. Receiving no response is **not sufficient** to conclude a host is powered off; it may be caused by packet filtering, unreachable routing, packet loss, or an unsupported protocol.

| Protocol / Layer | Controlled probe example | Observed signal | Limitations |
|---|---|---|---|
| **ARP / L2 IPv4** | Checking IP–MAC mapping on a local link | ARP reply, MAC address, and associated interface | Does not cross standard IPv4 routers; proxy ARP can alter behavior |
| **ICMP / L3** | ICMP Echo Request, error diagnostics | Echo Reply, Destination Unreachable, Time Exceeded | Many systems restrict/block ICMP; no Echo Reply does not mean host is offline |
| **ICMPv6 / IPv6** | Echo or Neighbor Discovery within appropriate link scope | Echo Reply; ND Neighbor Advertisement on the same link | ND is not a cross-network method; many ICMPv6 types serve essential functions |
| **TCP / L4** | Test connection to an authorized service port | SYN-ACK, RST, successful connection, or timeout | Proxies, firewalls, and load balancers may reply on behalf of the target |
| **UDP / L4** | Sending a minimal protocol-valid request to a specific port | UDP reply or ICMP Port Unreachable; may also remain silent | Silence is often ambiguous; rate limiting and ICMP policies easily skew interpretation |
| **Application / L7** | HTTP HEAD/GET requests, TLS handshake, DNS queries to an authorized resolver | HTTP headers, TLS certificate, banner, or DNS response | Versions/banners may be hidden, modified, spoofed, or served by a reverse proxy |

### 3.1. Host discovery: is the device responding?

**Host discovery** estimates which addresses may be active and reachable from the scanner's vantage point. Tools may use ICMP, TCP probes, or—on some local networks—ARP/Neighbor Discovery.

- **ICMP Echo Reply** supports inferring that the target responded to ICMP at test time.
- **TCP SYN-ACK or TCP RST** from the target can show that a host/network stack responds to TCP probes even when ICMP Echo is blocked.
- **ARP reply** is useful when identifying IPv4 neighbors on the same link layer; it does not definitively prove the identity of the end application because proxy or virtualization mechanisms may be involved.
- **No response** is an uncertain state: paths, ACLs, logs, and inventory sources must be cross-checked.

For example, a server may not answer ping from a guest network while still accepting HTTPS from an application network. Reporting "host dead" based solely on a single ping would be incorrect for this access model.

### 3.2. TCP port scanning: is a TCP service accepting connections?

TCP uses a connection handshake mechanism. With a common TCP probe:

~~~text
                       TCP SYN
Scanner ---------------------------------> Target :443

Case A: receives SYN-ACK  ──> port shows signs of open
Case B: receives RST      ──> port shows signs of closed
Case C: no response or filtering error
                          ──> may be filtered / undetermined
~~~

In a **TCP connect scan**, the tool uses the operating system's TCP connect API; if successful, it may complete the handshake and then close the connection. In a **SYN scan**, the tool observes the result from SYN without completing a normal application session; this typically requires raw packet privileges or equivalent capability. Both methods send traffic to the target and both can be logged.

Several factors affect the result:

- A firewall may **drop** the probe, causing the scanner to see a timeout, or **reject** it with a specific error/reset response.
- A stateful firewall may allow packets belonging to established sessions while denying new probes.
- A host-based firewall may filter a port even while a process is listening on the machine.
- Load balancers and reverse proxies may open a port on a public address even when multiple backends are not directly reachable.
- Results are valid only for the **protocol, target IP, port, network path, scan source, and timestamp** tested.

### 3.3. UDP scanning: silence does not prove a port is open

UDP has no handshake equivalent to TCP. Receiving a protocol-valid reply from a UDP port is stronger evidence that a service received the request. Receiving **ICMP Destination Unreachable / Port Unreachable** (for IPv4, type 3 code 3) from the target host is usually a sign that no service is listening on that port.

However, many UDP services respond only to properly formatted payloads; firewalls may drop packets; and devices may rate-limit ICMP errors. Therefore, tools may report **open|filtered**—unable to distinguish between a listening service and packet filtering. Ambiguous states should not be rewritten as "open" in reports.

Common UDP services include DNS on port 53, NTP on 123, and certain VPN modes. Understand the protocol before choosing probes and avoid sending high request volumes or unexpected payloads to services.

### 3.4. Service detection: a port number is not an application version

Port **22** is commonly used for SSH, **53** is commonly associated with DNS, and **443** is commonly used for HTTPS, but actual services are not bound to default ports. A TCP listener on 443 could be a reverse proxy, API gateway, or a non-HTTPS service.

**Service detection** sends application-level probes or inspects responses such as SSH greetings, HTTP headers, or TLS handshake details to estimate the service and version. Results still have limitations: banners may be spoofed, proxies may mask backends, and software distributions may **backport** patches without changing the version string in the way a tool expects.

**Inference rule:** Service indicators are not automatic proof that a service is exploitable. Conclusions about weaknesses require verification through configuration, patch status, vendor advisories, and an authorized vulnerability assessment process.

## 4. Reading scan results accurately

Many tools, especially Nmap, use the following port state labels. These are **observed conclusions under a specific scan method**, not permanent properties of the host:

| State | Practical meaning | What cannot be concluded from the state alone |
|---|---|---|
| **open** | A response indicates the port accepts traffic under the technique used | Does not prove the service is secure or vulnerable |
| **closed** | Target responded indicating the port is not accepting connections/services at measurement time | Does not prove the host does not exist or will stay closed |
| **filtered** | Filtering or lack of response prevents determining port state | Cannot confirm whether a process is listening |
| **unfiltered** | Port is reachable by the probe technique, but open/closed cannot be distinguished | Not equivalent to open |
| **open|filtered** | Cannot distinguish between a live service and filtering; common in UDP scans | Must not be recorded as definitively open |
| **closed|filtered** | Cannot distinguish between closed and filtered in certain scan techniques | Must not be recorded as definitively closed |

Hypothetical report example:

~~~text
Target: 192.0.2.25
Vantage point: Lab management VLAN
TCP/22    open          SSH (predicted)
TCP/443   open          HTTPS (predicted)
TCP/3389  filtered      Service on target undetermined
UDP/53    open|filtered Insufficient evidence to confirm DNS
~~~

The address **192.0.2.25** is an example from the documentation IP range; the output above is **fabricated for illustration**, not an actual scan result.

When evaluating findings:

1. Record the **scan vantage point** and source IP: hosts in the same VLAN, employee network, VPN, cloud subnet, or Internet point may see different surfaces.
2. Record the **timestamp**, method, and target ports: a brief measurement could encounter packet loss or a service mid-update.
3. Verify **who owns the asset** and whether the service is intentional: CMDB records, host configuration, load balancers, and firewalls are more reliable than a standalone banner.
4. Separate **observed findings** from **risk hypotheses**: an exposed management port warrants a policy check; an open port alone does not prove misconfiguration if proper controls exist.

## 5. Designing an authorized scan with controlled impact

A trustworthy active scan must allow administrators to know precisely **who is scanning, from where, targeting what, at what rate, and for what purpose**.

| Item to define upfront | Example requirement for a lab / internal assessment |
|---|---|
| **Scope** | Owner-approved list of IPs/hosts; cloud addresses and third-party systems may require separate approval |
| **Vantage point** | Admin machine in the lab VLAN, management VPN, or scanner in an authorized subnet |
| **Probe type** | Host discovery, a specified TCP port list, light service checks; avoid intrusive probes unless approved |
| **Timing** | Off-peak window; coordinated with SOC/NOC and operations teams |
| **Load limits** | Host count, port count, concurrency/rate matched to system capacity; sensitive devices require separate methods |
| **Stop rules** | Halt if service errors occur, latency spikes, high-severity alerts fire, or the owner requests a stop |
| **Evidence retention** | Timestamp, source/target, parameters, tool version, relevant logs, and handling of sensitive data |
| **Result validation** | Cross-check with firewall rules, CMDB, listening processes, and owners before publishing findings |

Devices such as PLC/OT equipment, legacy printers, embedded systems, or industrial sensors may react unpredictably to ordinary probe traffic. For this group, prioritize **passive inventory, management data, or vendor-approved methods** until risk is assessed and an appropriate test window is arranged.

In cloud environments, public or private IP addresses do not necessarily fall under the direct control of the same team. Read account/platform policies, confirm ownership scope, and coordinate with workload owners before generating test traffic.

## 6. Lab practice: observing your own machine

The examples below run against **loopback 127.0.0.1**, meaning the machine executing the command. Returned data depends on services listening locally; no port is assumed open by default. Nmap must be installed on the lab machine with permission to run the tool within authorized scope.

### Step 1. Observe TCP connections to a few ports

~~~bash
nmap -sT -p 22,80,443 127.0.0.1
~~~

Parameter meanings:

- **-sT**: uses **TCP connect scan** via the operating system's connect API.
- **-p 22,80,443**: tests only these three TCP ports.
- **127.0.0.1**: loopback on the current host, preventing accidental targeting of other assets.

If all three ports show **closed**, understand that from this vantage point no service is accepting TCP connections on those ports. If **open**, verify the listening process using administrative tools rather than inferring the actual service solely from the port number.

### Step 2. Identify an intentionally enabled lab service

If you have configured a test HTTP service listening on TCP **8080** on loopback, you can run a light probe:

~~~bash
nmap -sT -sV --version-light -p 8080 127.0.0.1
~~~

**-sV** enables service detection; **--version-light** selects lighter version probing than the default. If no service is running on 8080, a closed result is normal; there is no need to start a service merely to force an open result.

### Step 3. Observe a scoped UDP test

If the lab has a UDP service authorized for testing, such as a local resolver on port 53:

~~~bash
nmap -sU -p 53 127.0.0.1
~~~

The **open|filtered** state may appear when no distinguishing response is received. It does not prove DNS is running. Check the service configuration or issue a valid application query within the lab if verification is needed.

### Step 4. Record an observation sheet

~~~text
Exercise: Active scanning on loopback
Scope: 127.0.0.1 of authorized personal machine
Time: [actual time and timezone]
Scan source: [hostname and relevant interface address]
Tool: Nmap [actual version]
TCP ports: 22, 80, 443; lab service 8080 if present
UDP port: 53 (only if applicable)
Observed state: [open/closed/filtered/open|filtered]
Additional verification: [listening process, logs, configuration]
Conclusion: [findings and confidence level]
~~~

Each scan is an observation; record actual results rather than copying illustrative example outputs.

## 7. How does active scanning traverse firewalls, VPNs, and segmentation?

A device may have a listening service that is reachable only from an authorized subnet or identity.

~~~text
                   +----------------------+
                   | Internal application |
                   | TCP 443; TCP 22      |
                   +----------+-----------+
                              |
                       [Firewall / ACL]
                       /              \
        Source A: Admin VLAN         Source B: Guest network
        HTTPS allowed                HTTPS denied
        SSH admin-only               SSH denied
~~~

If Source A scans TCP/443 as **open** while Source B sees **filtered**, this **may** indicate that segmentation policy is taking effect. Cross-check the same target IP, routes, timestamps, and firewall logs to rule out differences caused by unreachable networks or different scan targets.

Defensive layers that affect scan results:

- **Firewall/ACL:** determines which sources, destinations, protocols, ports, and connection directions are permitted; may drop or reject.
- **Stateful firewall:** distinguishes new connections from traffic belonging to established sessions; an open port does not reveal the full stateful rule set.
- **VPN:** creates an alternate path and may assign dedicated IPs/routes to the test machine. Scanning over VPN may see internal services, which must not be reported as exposed on the public Internet.
- **IDS/IPS:** can record multiple probes to different ports or unusual connection sequences; an IPS can also block/terminate connections per policy.
- **Load balancer/API gateway:** may listen at the front and forward to backends based on host/path, TLS SNI, and application routing rules.
- **Cloud security group/NACL:** results depend on subnet, attachments, traffic direction, and applied policies; platform-specific differences require checking vendor documentation.

A helpful test for **network segmentation validation** is building an intended access matrix and comparing it against traffic that actually succeeds:

| Allowed source | Target | Expected service | Scan observation | Evaluation action |
|---|---|---|---|---|
| Admin VLAN | Internal admin host | SSH 22 allowed | open | Check authentication, logging, and admin group restrictions |
| Employee VLAN | Internal admin host | SSH 22 blocked | filtered | Cross-check deny rules and firewall logs |
| Guest VLAN | Internal API | HTTPS 443 blocked | filtered or unreachable | Verify boundaries and routes; do not conclude from timeout alone |
| Admin VPN | Internal API | HTTPS 443 allowed | open | Verify TLS certificates and API authorization |

This table is a **hypothetical scenario**, not a test result from a real environment. A rule allowing TCP/443 may still require identity conditions, mTLS, or application-layer authorization.

## 8. Detecting scanning activity from a defensive perspective

Because active scanning generates traffic, operators look for signals across multiple observation points:

| Data source | Signals that may indicate scanning | What to verify |
|---|---|---|
| **Firewall logs** | Many new connections or target ports from one source, spike in drop/reject counts | Is the source a registered scanner? Was there a rule change or legitimate app behavior? |
| **NetFlow/IPFIX/VPC flow logs** | One source contacting many targets or ports in a short time | Is this scheduled inventory, health checking, service discovery, or anomalous activity? |
| **IDS/IPS** | Port scan, host sweep, SYN pattern, or protocol error alerts | Are detection rules false-positiving on load balancers, uptime monitors, or NAT? |
| **Server/application logs** | Repeated connection opens, HTTP errors, or incomplete handshakes | Behavior of a real client, legitimate bot, or scanner? |
| **DNS logs** | Sequential hostname queries or changes in queried zones | Normal administrative, monitoring, and DNS cache activity? |
| **Endpoint telemetry** | Unusual process initiating connections to many addresses/ports | Is a scanning tool approved? Could the endpoint be compromised? |

**Not all scanning is malicious.** Vulnerability management, asset inventory, monitoring services, and compliance checks produce similar traffic patterns. Triage workflows should combine **source, timing, scope, executing account, scheduled maintenance notices, and subsequent behavior**.

### Example alert analysis

The SOC receives an alert: "An internal IP attempted TCP connections to 40 ports across 12 servers in 3 minutes." A sound workflow:

1. Identify the executing IP, interface/VLAN, related NAT/VPN, and machine owner.
2. Cross-check approved scan schedules and the scanner inventory.
3. Inspect target ports, target hosts, connection direction, success/deny ratio, and timestamps.
4. Distinguish bounded inventory checks from anomalous behavior such as login attempts, high-volume app requests, or unauthorized execution on endpoints.
5. If unapproved or compromise is suspected, escalate to incident response to collect evidence and contain per operational authority.

Do not declare "an attack occurred" simply because an IDS labels traffic as a port scan. Conversely, an internal source IP alone is not proof of safety: legitimate devices can be compromised.

## 9. Common mistakes and how to fix them

| Mistake | Why it is wrong | Proper approach |
|---|---|---|
| Concluding a host is offline because ping fails | ICMP may be blocked or host refuses to reply | Cross-check CMDB, routes, permitted probes, and logs |
| Reporting an open port immediately as a vulnerability | An open port only indicates a reachable service signal | Verify owner, policy, authentication, configuration, and patches |
| Recording `open|filtered` as `open` | UDP may stay silent even when filtered | Preserve uncertainty and verify at the application layer |
| Scanning only from VPN and concluding the Internet is protected | VPN and Internet have different paths and policies | Verify from each approved vantage point |
| Identifying a service solely by port number | Services can change ports, sit behind proxies, or use another protocol | Check application responses and server configuration |
| Trusting version banners completely | Banners may be stale or customized, and patches may be backported | Check packages, patch advisories, and inventory |
| Scanning sensitive systems without rate limits | Probes can slow down or crash fragile services | Limit scope, schedule windows, and use device-appropriate methods |
| Ignoring IPv6 in dual-stack networks | IPv6 can have different paths and rules than IPv4 | Build inventory and access matrices for both IPv4 and IPv6 |
| Relying on results from a single point in time | Service states and configurations change | Store timestamps, retest under control, and monitor drift |

## 10. Scenario exercise: cross-checking an access matrix

**Hypothetical context:** A company has an internal server running an API on **TCP/8443** and administration on **TCP/22**. Intended policy:

- Admin VLAN may connect to TCP/22 and TCP/8443.
- Employee VLAN may connect only to TCP/8443.
- Guest VLAN may connect to neither port.

The operations team runs authorized checks from three representative sources and records:

| Scan source | TCP/22 | TCP/8443 |
|---|---|---|
| Admin VLAN | open | open |
| Employee VLAN | filtered | open |
| Guest VLAN | filtered | open |

These results are **exercise data**, not findings from a live environment. Seeing TCP/8443 **open** from the Guest VLAN **conflicts with the intended policy** and must be verified before concluding a firewall misconfiguration: there could be an alternate route, proxy, load balancer, another ACL rule, or the wrong target IP.

### Recommended resolution steps

1. Verify all three scan sources are reaching the actual same target; if routed via different proxies or DNS, note that explicitly.
2. From the Guest VLAN, verify connectivity to the **exact IP/port** in an authorized manner and cross-check firewall, router, and load balancer logs.
3. Inspect ACL/security group configurations, source conditions, and session state rules to find unintended permit entries.
4. If a policy violation is confirmed, propose rule changes through change management and validate application impact.
5. Perform a scoped rescan after the change, update the "intended → observed → evidence" matrix, and set up monitoring to detect recurrence.

**Self-check questions:**

1. If a host does not reply to ICMP Echo but TCP/443 is open, is that contradictory? Why or why not?
2. When Nmap shows UDP/53 `open|filtered`, what additional evidence is needed to conclude DNS is serving requests?
3. Why does scanning from an admin VPN not replace testing from the Guest VLAN or an authorized Internet vantage point?
4. Does a reverse proxy with TCP/443 open prove that every backend also has TCP/443 open?
5. An IDS reports connection attempts to 50 ports from an internal IP: what information helps distinguish a managed scanner from unauthorized activity?

## 11. Core takeaways

**Active scanning sends active probes to measure the reachability of hosts, ports, and services from a defined vantage point.** Host discovery, TCP/UDP scanning, and service detection provide different types of evidence; states such as **open, closed, filtered, or open|filtered** must be interpreted in the context of protocol behavior, firewalls, and scan source.

Active scanning is valuable for **attack surface inventory, segmentation validation, firewall/VPN verification, cloud configuration review, and IDS/IPS alert correlation**. A quality workflow begins with authorized scope, chooses lightweight probes, limits impact, records vantage point and timing, verifies with authoritative management sources, and rescans after changes. **Reachability is a measurement; risk must be assessed using policy, configuration, and corroborating evidence.**
