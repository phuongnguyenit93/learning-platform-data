# Service Enumeration and Fingerprinting in Network Security Testing

## 1. What Are Service Enumeration and Fingerprinting?

When assessing a network's security, knowing an IP address is active is only the first step. Testers need to know **which services are listening** at authorized access points, what protocols they speak, what software or configurations they run, and whether that state aligns with the asset inventory and security policy.

**Service enumeration** is the process of identifying and describing observable network services: endpoints, ports, protocols, access states, response behaviors, hostnames/virtual hosts, inferred functions, and relevant configuration traits.

**Fingerprinting** is the process of inferring characteristics of a device, operating system, application, or version from response patterns, banners, handshake parameters, certificates, HTTP headers, application protocols, or combinations of signals.

In the **Network Security Testing and Verification** chapter of the **SECURITY_NETWORK_SECURITY** module, this skill validates the effectiveness of network segmentation, firewalls, VPNs, IDS/IPS, DNS security, Wi-Fi, and cloud access controls. A well-defended system must **know and govern** which services are exposed per access zone, while preventing outsiders from easily harvesting sensitive details from admin interfaces or software versions.

### 1.1. Learning Objectives

After this lesson, learners can:

- Distinguish host discovery, port scanning, service enumeration, version detection, OS/device fingerprinting, and vulnerability assessment.
- Choose passive observation or active testing appropriate to the goal and authorized scope.
- Interpret TCP/UDP states, banners, TLS certificates, SSH host keys, HTTP responses, and DNS metadata without over-concluding.
- Use sample Nmap, curl, OpenSSL, dig commands, and log sources to observe services in a lab or authorized system.
- Correlate results with asset inventories, firewall configurations, CMDBs, Kubernetes/cloud control planes, and telemetry.
- Design before/after hardening measurement workflows, detect out-of-baseline configs, preserve evidence, and report confidence levels.
- Understand risks of querying live services: load, logs, IDS/IPS alerts, lockouts, fragile legacy devices, and sensitive-data leakage.

> **Principle:** Discovering an open port does not mean the service, version, or vulnerability is known for certain. Every conclusion requires an **observation vantage point, evidence, confidence level, and applicability scope**.

## 2. Distinguishing Testing Stages

| Stage | Primary Question | Typical Output | What Remains Unproven |
|---|---|---|---|
| Asset discovery | Which IPs, FQDNs, or devices belong in scope? | Preliminary inventory, addresses, hostnames | Whether hosts reply to ping or run active services |
| Host discovery | Does a host appear reachable? | ICMP/ARP/TCP responses, telemetry | No response does not mean the host does not exist |
| Port scanning | From one vantage, how do ports/protocols respond? | TCP open/closed/filtered, UDP open/filtered | Which software runs on the port and how secure it is |
| **Service enumeration** | What protocol/application does the endpoint speak? | HTTP, SSH, DNS, SMTP, SNMP, TLS, endpoint metadata | Exact certainty of product name/version |
| **Fingerprinting** | What software, version, OS, or device do responses suggest? | Banners, TLS stack traits, OS hints, product signatures | Definitive OS or release, especially behind proxies |
| Configuration assessment | Is the service hardened to baseline? | TLS versions, anonymous access, auth, ACLs, headers | Whether a weakness is exploitable |
| Vulnerability assessment | Are there signs of relevant CVEs or weaknesses? | Findings requiring verification, priority ratings | That a CVE applies and is exploitable from a banner match alone |
| Penetration test | Verify weakness impact within authorized bounds | Evidence of impact per Rules of Engagement | Never auto-expand scope or perform destructive tests |

Typical workflow: **inventory → scoping → reachability/port checks → enumeration → fingerprinting → config and version verification → risk evaluation → post-remediation retest**. Active scanning is not always required: sensitive production environments may prioritize existing telemetry, config APIs, and logs.

### 2.1. An Endpoint Is Not a Standalone Service

Distinguish carefully:

- **Socket/port:** `192.0.2.10:443/tcp` is a transport access point; the process behind it is not guaranteed to be a plain web server.
- **Protocol:** port 443 is commonly HTTPS, yet may serve another TLS-wrapped protocol or proxy. Protocols can run on non-standard ports.
- **Service instance:** one Nginx or load balancer can serve multiple virtual hosts via Host header/SNI, routing each domain to a different app.
- **Backend:** responses may come from a CDN/WAF/proxy and do not necessarily reflect backend app or OS versions.
- **Access path:** the same endpoint may appear differently from VPN, management VLAN, Internet, or cloud VPC sources.

Therefore, enumeration records should capture **test source + destination IP/port/protocol + FQDN/SNI (if applicable) + UTC time + result**.

## 3. Defensive Perspective: Why Enumeration Matters

A configuration inventory shows **what services ought to be enabled**; enumeration from each access zone shows **what services are actually observable** at test time. The two do not always align.

For instance, a firewall might restrict HTTPS to the management network on IPv4 while leaving IPv6 interface policies unapplied. Testing only from an internal IPv4 subnet would miss the IPv6 exposure. Likewise, a load balancer could expose an admin page on a private VPN IP reachable from regular user networks.

Common defensive goals:

1. **Attack surface reduction:** uncover Telnet, plaintext HTTP admin UIs, FTP, debug ports, unneeded APIs, and leftover services.
2. **Segmentation verification:** confirm user networks cannot reach the management plane and app segments reach databases only per policy.
3. **Firewall/ACL validation:** check whether observed states from each source match intended rules.
4. **Hardening verification:** ensure only approved TLS protocols/versions are active, with no legacy ports left post-migration.
5. **Drift detection:** confirm services did not change unexpectedly after reboots, firmware upgrades, container/cloud deploys, or rule edits.
6. **Incident response readiness:** know what an endpoint actually serves when anomalous traffic appears so owners can be engaged quickly.

**Open port ≠ vulnerability.** Vulnerability depends on actual software build, configuration, access path, privileges, exposure, mitigations, and exploitability conditions. Nor does a service hidden from one test point prove it is disabled across the network.

## 4. Passive vs. Active Methods

### 4.1. Passive Enumeration

Observe from data the organization already authorizes collecting without generating extra query traffic toward tested services:

- NetFlow/IPFIX, firewall session logs, and VPC flow logs to see 5-tuples and bidirectional flows.
- PCAP/TAP/SPAN from deployed sensors to inspect TCP handshakes, TLS metadata, DNS, and plaintext HTTP where present.
- DHCP/IPAM/CMDB, container orchestration, cloud inventory APIs, and load balancer target groups.
- Reverse proxy/API gateway logs, TLS termination logs, and service mesh telemetry.
- IDS/IPS/NDR detections flagging unusual session behavior.

The advantage is minimal added service load. Limitations: **no traffic does not mean no service**; inventories can be stale; telemetry may sample/drop packets; TLS encrypts payloads; a single sensor sees only part of the network.

### 4.2. Active Enumeration

Generate bounded, approved requests to inspect direct responses: TCP connections, protocol handshakes, TLS inspection, HTTP HEAD/GET on internal public endpoints, DNS queries, or reading server-emitted banners.

Advantages: tests reachability by location and gathers protocol details missing from inventories. Risks: may trigger IDS/IPS, add load, hit rate limits, log sensitive data, or crash legacy appliances. Active tests require **Rules of Engagement** (RoE) detailing purpose, sources, targets, timing, intensity, and incident stop procedures.

| Criterion | Passive | Active |
|---|---|---|
| Extra traffic to target | None or minimal during observation | Yes |
| Ability to see idle services | Low | Can probe directly |
| Production impact risk | Usually lower, though capture/logging has cost | Depends on probe rate and payload |
| Vantage-point dependence | Yes | Yes, including ACLs/routing/firewalls from source |
| Risk of confusion with attack traffic | Low when reading existing data | May trigger IPS/WAF reconnaissance alerts |
| Visibility into backend config | Limited | Limited; proxy/WAF may reply instead |

Do not use evasion techniques or hide scan sources during routine hardening checks. Instead, coordinate with the SOC, log change/test IDs, and correlate alerts to validate monitoring workflows as well.

## 5. Scoping Before Testing

An enumeration task can stay tiny or accidentally turn into a network-wide sweep. Before starting, align on:

- **Approvers:** asset owners, security owners, network/SOC operations, and stop-authority contacts.
- **Scope:** IPs/CIDRs, hostnames, ports, protocols, interfaces, cloud accounts/regions, and environment (lab, staging, production).
- **Test sources:** test host, management subnet, VPN vantage, and zones to compare.
- **Timing:** test window, off-peak hours, deadlines, and rate/concurrency caps.
- **Activity depth:** banner reads, TLS handshakes, HTTP headers, DNS queries only; no bulk login attempts, brute force, exploitation, or impactful scripts.
- **Excluded services:** PLCs/OT, medical devices, sensitive wireless networks, end-of-life gear, or rate-limited appliances needing custom methods.
- **Stop conditions:** rising latency/loss, application errors, rate limiting, unintended IDS/IPS reactions, or owner request.
- **Evidence:** UTC timestamps, tools/versions, commands/parameters, scan source, outputs, logs, limitations, and secure storage location.

### 5.1. Scope Model

~~~mermaid
flowchart LR
    I["CMDB, IPAM, approved scope"] --> P["Bounded test plan"]
    P --> S1["Source: management zone"]
    P --> S2["Source: user zone"]
    P --> S3["Source: VPN or cloud segment"]
    S1 --> T["Authorized endpoint under test"]
    S2 --> T
    S3 --> T
    T --> R["Record with source, UTC, endpoint, evidence"]
    R --> V["Reconcile firewall, service owner, baseline"]
    V --> F["Findings and post-fix retest"]
~~~

For verifying segmentation, **one target tested from multiple sources** is typically more valuable than scanning thousands of ports from one source.

## 6. TCP Port Scanning and State Meanings

TCP normally establishes connections via SYN → SYN-ACK → ACK. Yet the state a tool reports depends on scan type, network path, firewalls, timeouts, rate limiting, and tool version.

| Nmap State | Practical Meaning | Limitations |
|---|---|---|
| `open` | Response indicates the TCP port accepts connections or UDP replied to the probe | Does not confirm exact service or version |
| `closed` | Tool received a response consistent with no listener or port rejection | An intermediate device may have generated the reply |
| `filtered` | Cannot determine open/closed due to filtering or insufficient responses | Host may still be up; path may have issues |
| `unfiltered` | Filter status determinable by specific probes, but open/closed unknown | Not a guarantee the port is open |
| `open\|filtered` | Cannot distinguish open from filtered with the probe used | Common for UDP and certain scan types |
| `closed\|filtered` | Cannot distinguish closed from filtered | Depends on scan type; uncommon with connect scans |

These states are **Nmap inferences from responses**, not immutable properties of the device from every vantage. For example, `22/tcp open` from a bastion does not mean SSH is reachable from the Internet.

**Common inference traps:**

- Port 443 usually carries TLS/HTTPS, but may carry another protocol or reverse proxy.
- Port forwarding/NAT can redirect connections to another host, returning a banner from a different backend than the observed IP.
- A firewall reject can send TCP RST, making a port look `closed` even when a service runs behind it.
- `filtered` does not tell you which firewall dropped packets; multi-point logs/PCAPs are needed.
- Rate limiting, SYN cookies, overload, and middleboxes can alter outcomes across runs.
- TCP SYN scans generally need raw packet privileges; TCP connect scans use OS socket APIs. Choice affects execution requirements and logging.

### 6.1. Controlled TCP Check Example

Commands below use **documentation address** `192.0.2.10` and hostname `app.example.test` strictly for illustration in an authorized lab. Never run against systems outside approved scope.

~~~bash
# Scan one host and exactly three approved ports.
# -sT: TCP connect; -sV: service/version probing.
# --version-light: lighter probe set, which may reduce certainty.
# --max-rate and --max-retries: partially bound impact.
nmap -sT -sV --version-light \
  -p 22,80,443 \
  --max-rate 10 --max-retries 1 \
  --host-timeout 90s \
  -oN service-check.txt \
  192.0.2.10
~~~

This assumes Nmap is installed on the test machine and can reach the target. `--max-rate` limits packet emission rate in the relevant engine, **without guaranteeing** that all application-level requests generated by `-sV` share identical pacing; overall load also depends on scripts, timeouts, and concurrency. On sensitive gear, narrow scope, test one service at a time, use cautious timing, and monitor resources.

**Note on `-sV`:** the tool may send multiple protocol-specific probes to distinguish products/versions. This is not purely passive; legacy services or custom apps may log errors or behave unexpectedly. In production, obtain intensity approval and stop if impact occurs.

### 6.2. Hypothetical Output

~~~text
Nmap scan report for 192.0.2.10
PORT    STATE    SERVICE  VERSION
22/tcp  open     ssh      OpenSSH (version unverified)
80/tcp  closed   http
443/tcp open     ssl/http reverse-proxy (version unknown)
~~~

This output is illustrative for reading results. Do not infer a specific Linux distribution from `OpenSSH` or conclude HTTP/443 is completely safe because port 80 is closed. Verify actual package builds, TLS parameters, authentication policies, CVE applicability, and reachability per zone.

### 6.3. Why Not Start by Scanning All Ports?

Large port ranges across many hosts generate heavy connection counts, logs, and alerts; in production, that creates risk and noisy data. Start from inventory and the ports that actually need verification, expanding **only within approved scope** when justified.

Never enable automated exploit, password-guessing, or disruptive checks merely to identify service names. Keep enumeration and version detection at observation/handshake levels aligned with the objective.

## 7. UDP Enumeration: Why Conclusions Are Harder Than TCP

UDP lacks a three-way handshake, and many services **do not reply** to invalid datagrams. Thus receiving no response can mean:

- The service is running and silently discarded the invalid payload.
- A firewall dropped the packet or rate-limited ICMP replies.
- Asymmetric routing, packet loss, or VPN/NAT interfered.
- The server responds only to validly structured protocol messages.
- Network rate limits or IDS/IPS blocked probes.

With UDP, `open|filtered` is common; **never present it as confirmed open**. A matching ICMP Port Unreachable can indicate a closed port, yet source, NAT, firewalls, and tool handling must still be considered.

| Example Service | Common UDP Port | Stronger Evidence Than “No ICMP” |
|---|---|---|
| DNS | 53/udp | Valid DNS response with matching ID, question, flags/rcode |
| NTP | 123/udp | Well-formed NTP packet from authorized server |
| SNMP | 161/udp | Policy- and permission-compliant SNMP response |
| DHCP | 67/68/udp | Protocol messages within the appropriate segment/VLAN |
| QUIC/HTTP/3 | 443/udp | QUIC handshake/transport telemetry, server/client logs |

### 7.1. Bounded UDP Example

~~~bash
# Only on an authorized DNS/NTP host, three ports agreed with owner.
nmap -sU -sV --version-light \
  -p 53,123,161 \
  --max-rate 5 --max-retries 1 \
  --host-timeout 90s \
  -oN udp-check.txt \
  192.0.2.10
~~~

UDP service probing can send unexpected requests to applications. Before running, verify the target actually serves those protocols; never send default SNMP community strings, test bulk credentials, or send amplification-capable payloads. Sensitive devices require API/log-based checks and lab validation first.

For DNS, a bounded compliant query identifies the service better than a generic UDP probe:

~~~bash
# Query only a DNS resolver inside authorized scope.
dig @192.0.2.10 app.example.test A +time=2 +tries=1
~~~

DNS responses like `REFUSED`, `SERVFAIL`, or `NXDOMAIN` still show a server processed the query per policy; distinguish **service existence** from **returning expected content**.

## 8. Application-Layer Service Enumeration

Once a port is observed reachable, **inspect the actual protocol** to identify the service. Common signals:

| Protocol | Usable Signals | Conditions and Limits |
|---|---|---|
| SSH | Identification string `SSH-2.0-...`, host key algorithms | Banner may be changed/hidden; host key does not prove OS |
| HTTP/HTTPS | Status, `Server` header, redirects, title, allowed methods | Reverse proxies/WAFs and apps may rewrite or spoof banners |
| TLS | Certificate, SAN, issuer, ALPN, negotiated protocol/cipher | Cert may come from LB/CDN; SNI determines endpoint |
| DNS | Authoritative/recursive behavior, rcode, EDNS flags | Caches, split DNS, policy, and client source affect output |
| SMTP | `220` greeting, STARTTLS support | Greeting may hide/spoof release; policy varies by source |
| FTP | Greeting and supported commands | Plaintext risk; observe only in lab/authorized scope |
| SNMPv3 | User/security-level config, authorized polling responses | Do not guess secrets; `authPriv` matters more than banners |
| RDP | Handshake and certificate metadata | NLA, gateway, ACLs, client/server versions affect behavior |
| SMB | Negotiated dialect, signing/encryption requirements | Never enumerate shares or test logins outside scope |
| Database | Protocol handshake/version, TLS support | Proxies and drivers can mask versions; avoid state-changing queries |

Some services emit banners only after receiving a properly formatted client message. **Do not send random payloads**, especially to industrial gear, controllers, or custom services; probes must be owner-approved and verified compatible.

### 8.1. HTTP and HTTPS

~~~bash
# Inspect response headers; -I sends HTTP HEAD.
# Servers may disallow HEAD, requiring another approved check.
curl --head --silent --show-error --max-time 5 \
  https://app.example.test/

# In lab, map hostname to an authorized IP while preserving
# hostname for TLS SNI and certificate verification.
curl --head --silent --show-error --max-time 5 \
  --resolve app.example.test:443:192.0.2.10 \
  https://app.example.test/
~~~

Notable fields: status, `Server`, `Via`, `Location`, `Strict-Transport-Security` (when present), cookie flags, `WWW-Authenticate`, and proxy/WAF indicators. However, **a single header is unreliable as sole proof of version**: banners can be customized, proxy-generated, or suppressed.

HTTP `403` or `401` does not mean no service exists; it shows the endpoint processed the request and enforced an access or authentication control. Do not pivot to credential guessing to “get a 200” when the objective is enumeration.

### 8.2. TLS Fingerprinting and Certificates

~~~bash
# Observe TLS handshake and certificate on an authorized FQDN.
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -verify_return_error \
  -verify_hostname app.example.test \
  </dev/null
~~~

Signals include negotiated TLS protocol/cipher, server certificate, chain, SAN, validity dates, issuer, public-key algorithm, and ALPN. **SNI is critical** on multi-hosted servers; connecting directly to an IP without SNI may return a default certificate unrepresentative of the target FQDN.

TLS fingerprints (such as ClientHello/ServerHello traits) can assist technology identification yet vary across library versions, proxies, load balancers, TLS policies, and middleboxes. JA3 primarily characterizes **client-side ClientHello**, so never cite a browser's JA3 as direct evidence of a server version. Server-side fingerprints are also inferential; different implementations can collide and configs change.

Never use `curl -k` or disable certificate verification to “get past errors” and claim a connection is secure. If cert validation fails, that failure itself is a finding to investigate: hostname, trust chain, expiry, client clock, or TLS interception.

### 8.3. SSH Banners and Host Keys

SSH servers normally send a protocol identification line and may expose implementation hints. Host key fingerprints also help track whether an endpoint has changed.

~~~bash
# Fetch public host key from an authorized endpoint.
# Output is for inventory only, not an authenticated key.
ssh-keyscan -T 5 -p 22 192.0.2.10

# Compare against host keys independently verified by the organization;
# do not auto-accept new keys when fingerprints differ.
~~~

`ssh-keyscan` **does not authenticate the server's identity**; an active MITM can present a different host key. Compare fingerprints against inventory/CA records or trusted channels. A banner like `OpenSSH_...` may reflect custom builds, backported patches, or overrides, so never map CVEs from version strings alone.

### 8.4. DNS, Proxies, and Virtual Hosts

Safe in-scope DNS enumeration inspects published or queryable A/AAAA/CNAME/SRV/TXT records; do not attempt zone transfers, enumerate internal accounts/services, or issue high-volume queries without approval.

A reverse proxy can serve different applications based on **Host header** and **TLS SNI**. When reporting a web service, record the FQDN, target IP/port, HTTP/HTTPS scheme, and test source; `443/tcp open` does not equate to “all apps on this IP are enumerated.”

## 9. OS, Device, and Software Fingerprinting

**Service fingerprinting** typically combines:

- Banners/greetings/response codes.
- Protocol fields and feature negotiation.
- TLS version, cipher suites, and ALPN.
- HTTP response patterns, headers, redirects, cookies/challenges.
- SSH identification, host-key algorithms, and extensions.
- Error formats, header ordering, and responses to invalid inputs **within safe test bounds**.
- Metadata from inventories, cloud tags, controller configs, or host-verified package versions.

**OS/device fingerprinting** sometimes infers from the TCP/IP stack: estimated initial TTL, TCP window, MSS/options, option ordering, replies to crafted packets, and ICMP behavior. Yet NAT, load balancers, proxies, firewalls, tuned OS kernels, and heterogeneous stacks distort these traits.

| Evidence | Can Support | Insufficient to Prove |
|---|---|---|
| HTTP `Server: nginx` | A proxy/server claims to be Nginx | Backend OS, patch level, vulnerability status |
| SSH banner `OpenSSH_X.Y` | Indication of an SSH implementation | Package build, backported fixes, applicable CVEs |
| TLS certificate SAN | List of names the certificate was issued for | That every listed name hosts an active service |
| TCP TTL/options | Stack traits at observation point | Exact OS behind intermediaries |
| SNMP sysDescr (when authorized) | Model/OS self-reported by device | Authenticity if config/agent was modified |
| Cloud API inventory | Instance type, image, software metadata | Absolute accuracy of runtime/sidecar state |
| Package inventory and vendor advisories | Real build and relevant patches/backports | Exploit risk in context without verification |

### 9.1. Using Confidence Levels

Reporting systems should classify certainty:

- **Confirmed:** verified via multiple independent or authoritative admin sources, e.g., `rpm/dpkg`, image digest, and change records on an authorized host combined with handshakes.
- **High confidence:** protocol responses match multiple traits and align with inventory, lacking direct build verification.
- **Tentative:** single banner or fingerprint suggests a product/version.
- **Unknown:** insufficient data, results obscured by proxies/filters/timeouts, or potentially spoofed source.

In reports, write “Server header suggests Nginx” rather than “Host runs Nginx version X with CVE Y” until the actual build is verified. Ask asset owners to confirm package/firmware versions, since vendors frequently backport security fixes while keeping original version strings.

### 9.2. Why OS Scans Frequently Misidentify

Active OS detection generally needs diverse responses—ideally at least one open and one closed port—to compare stack signatures; proxies/WAFs/LBs disrupt this. Some probes need raw sockets and elevated privileges; in sensitive production networks, avoid running them merely to populate a neat OS label in a report.

Label results “OS suspected” or “indeterminate” when uncertain, especially for network gear, specialized appliances, containers, NATted hosts, service meshes, and firewalled targets.

## 10. Testing by Defensive Layer and Vantage Point

Enumeration reflects the **path from test source to destination**. Network security tests must position sources to match segmentation objectives.

### 10.1. Expected Reachability Matrix

Hypothetical policy example:

| Source | Target | Permitted Port | Expectation |
|---|---|---|---|
| Bastion in management zone | Switch management | 22/tcp | SSH open to authorized identity |
| User VLAN | Switch management | None | No direct access to management port |
| App subnet | Database | 5432/tcp | Only authorized apps connect |
| Guest Wi-Fi | Corporate internal DNS | None | Cannot query internal DNS service |
| VPN admin group | Firewall management UI | 443/tcp per policy | HTTPS with identity/RBAC verification |
| External Internet | Internal admin API | None | Endpoint not publicly exposed |
| Monitoring segment | Network device | 161/udp per policy | SNMPv3 authPriv, restricted read access |

All rows above are **illustrative test cases**, not universal defaults. Test from each zone using approved accounts/hosts; check IPv4/IPv6 and OOB/backup paths where present.

### 10.2. Findings Requiring Corroboration

- **Seen `open` from user VLAN when policy says deny:** verify IPs/routes, firewall hit logs, NAT, alternate interfaces, ACL precedence, and admin services bound to other interfaces.
- **Seen `filtered` from bastion when policy says allow:** could be firewall block, wrong route, host down, or sensor/probe limit; do not disable ACLs hastily.
- **TLS certificate differs from expectation:** check SNI, backend switch, cert rotation, interception, or wrong target.
- **Multiple test sources see identical behavior:** raises confidence, yet still verify whether all paths cross the same middlebox.
- **Old port remains open after device migration:** could be proxy/vhost, unstopped service, unconfigured IPv6, or secondary management path.

Cloud networks stack multiple policy layers: security groups, network ACLs, route tables, private endpoints, load balancers, Kubernetes NetworkPolicies, or service mesh authorization. Enumerating from one VM does not verify every layer; inspect control planes and telemetry too.

## 11. Avoiding Service Disruption During Testing

Some network devices, embedded systems, or legacy services cannot handle bursts of unusual connections/handshakes. Even light probes can fill logs or trigger rate limits. Therefore:

1. **Test lab/staging first** when impact is unknown.
2. Bound host count, port count, frequency, retries, and concurrency; set explicit stop conditions.
3. Avoid login probing, brute force, default-password checks, config edits, or exploit checks when tasked only with enumeration.
4. Restrict active probes against OT/IoT, VPN concentrators, firewalls/IPS, and sensitive controllers; coordinate with vendors and owners.
5. Monitor CPU, RAM, session tables, response latency, IDS/IPS alerts, and packet drops.
6. Log scanner source and change ID so SOC distinguishes authorized tests from suspicious activity.
7. If any disruption symptom appears, stop testing, notify the owner, and preserve logs/captures.

**Process boundary:** discovering a new service does not authorize attempting logins, account enumeration, downloading data, or testing exploits. Deeper assessments require separate scope and approval.

### 11.1. Protecting Collected Evidence

Banners sometimes expose usernames, file paths, tenant IDs, internal names, versions, and configuration details. Classify enumeration outputs appropriately; never post sensitive outputs in public issue trackers or broad-access chat rooms.

Hash final output files once complete and store them under the incident/test ID so authorized reviewers can reproduce commands per the documented method. When transferring outputs across teams, track repository paths, recipients, timestamps, and versions.

## 12. Repeatable Testing Workflow

~~~mermaid
flowchart TD
    A["Scope + authorization + baseline"] --> B["Collect asset inventory and telemetry"]
    B --> C["Select test sources and approved window"]
    C --> D["Bounded TCP/UDP survey"]
    D --> E["Protocol-specific service enumeration"]
    E --> F["Confidence-rated fingerprinting"]
    F --> G["Correlate config, vendor, asset owner"]
    G --> H["Finding: exposure, owner, evidence, risk"]
    H --> I["Hardening or approved exception"]
    I --> J["Re-test from identical source zones"]
    J --> K["Archive results, compare baseline, track drift"]
~~~

### 12.1. Consistent Evidence Collection

For each test, record at minimum:

~~~yaml
test_id: NST-2026-004
authorized_scope:
  source_zone: "management-lab"
  target: "192.0.2.10"
  allowed_tcp_ports: [22, 80, 443]
  allowed_udp_ports: [53]
  time_window_utc: "2026-11-28T04:00:00Z/2026-11-28T04:15:00Z"
  purpose: "Verify service surface of test device"
evidence:
  scanner: "nmap"
  command_ref: "lab-runbook/nst-004-command"
  output_ref: "secure-evidence/NST-2026-004/service-check.txt"
  sha256: "<compute once file is finalized>"
  notes: "Hypothetical example; check packet drops and rate limits"
finding:
  endpoint: "192.0.2.10:443/tcp"
  observed_state: "open"
  suggested_protocol: "HTTPS via reverse proxy"
  confidence: "medium"
  corroboration_needed: "certificate, app owner, config"
owner_role: "network-security"
~~~

This is a **sample record**, not real scan output. `observed_state` must accompany test source and timestamp; avoid treating port state as a permanent asset attribute.

### 12.2. From Raw Data to a Finding

A useful finding includes:

| Field | Example |
|---|---|
| Asset | `switch-branch-01`, owner Network Operations |
| Observation | `23/tcp open` from `user-vlan` during test window |
| Method | TCP connect + banner correlated with logs, UTC range |
| Baseline expectation | Management plane accessible only via bastion SSH |
| Evidence | Hashed output, firewall log ref, config snapshot ref |
| Confidence | High for reachability; ACLs on alternate paths not yet fully verified |
| Risk | Plaintext Telnet can expose credentials/commands; user VLAN has direct reachability |
| Recommendation | Migrate to SSH, restrict management ACL, disable Telnet after verification |
| Validation | Retest from user VLAN and bastion; test both IPv4/IPv6 |
| Status | Open/mitigated/verified, accountable owner, and due date |

From this result, vulnerability management may inspect package/firmware builds, auth configs, and patch policies. **Never assign a CVE from a banner alone.**

## 13. Case Study: Discovering a Management Service Exposed Outside Authorized Zones

### 13.1. Hypothetical Context

A branch office runs routers, switches, and a firewall segmenting user VLAN, guest Wi-Fi, admin VPN, and management VLAN. Policy mandates management via SSH or HTTPS from a bastion. After hardware changes, the test team verifies the management surface of a switch in an integration lab.

### 13.2. Observations

| Vantage | Endpoint | Observation | Initial Interpretation |
|---|---|---|---|
| Bastion | `192.0.2.10:22/tcp` | Open, returns SSH banner | SSH reachable as designed |
| User VLAN | `192.0.2.10:22/tcp` | Filtered | Suggests ACL enforcement; confirm via firewall logs |
| User VLAN | `192.0.2.10:23/tcp` | Open, Telnet banner | Violates plaintext management elimination goal |
| Guest Wi-Fi | `192.0.2.10:443/tcp` | No response | Indeterminate between filtering and routing |
| Bastion | `app.example.test:443/tcp` | HTTPS, valid cert | Determine whether endpoint is proxy or switch UI |

Data is illustrative. Tests must record **post-NAT** addresses, DNS/IPv6 state, and actual source interfaces.

### 13.3. Joint Analysis with the Owner

- Switch config shows Telnet still enabled on the management interface; management ACL omits one zone.
- Firewall policy hit logs confirm sessions from user VLAN reaching port 23.
- Device supports SSH host keys/AAA; Network team verifies console/OOB paths prior to migration.
- `app.example.test` sits behind a reverse proxy; the proxy's HTTPS certificate does not verify switch firmware.
- One collector still uses SNMPv2c; dependencies must transition before disabling the legacy community.

### 13.4. Remediation and Retest

1. Enable/govern SSH and AAA with proper roles and auditing; verify host key from trusted inventory.
2. Update management zone ACLs for IPv4/IPv6; roll out in phases with rollback/OOB ready.
3. Migrate the collector to SNMPv3 authPriv and verify telemetry.
4. Disable Telnet and SNMPv2c once dependencies finish migrating.
5. Retest from bastion, user VLAN, guest Wi-Fi, and admin VPN; compare before/after outputs using the same method.
6. Record service owner, config change, firewall log evidence, and `verified` status.

**Lesson:** enumeration verified **exposure of an administrative path**; fingerprinting only helped describe technology. Prioritization rests on actual access paths, plaintext configs, administrative takeover potential, and affected assets.

## 14. Evaluating Confidence and Resolving Conflicting Results

When data sources disagree, never pick one arbitrarily. Common scenarios:

### 14.1. Nmap Reports Open, Inventory Says Disabled

Possibilities include config drift, auto-restarted services, port forwarding, proxies, virtual hosts, stale inventories, or recycled IPs. Verify owner/asset identity, network path, effective config, banner/host key, and change logs. Do not immediately label it an “unauthorized service” before disambiguating the endpoint.

### 14.2. Banner Shows Outdated Version, Owner Says Patched

The vendor may have backported fixes, the banner may be pinned/spoofed, a proxy may inject different headers, or inventory is outdated. Request package/firmware build details, patch history, and vendor advisories. Separate **version observed** from **version verified** and CVE applicability in reports.

### 14.3. TCP Shows Filtered from One Zone, Open from Another

This may reflect intended segmentation, or changes in routes, DNS, ACLs, NAT, or health checks. Check exact sources/destinations, timestamps, firewall logs, and rules on all relevant interfaces.

### 14.4. UDP Shows `open|filtered`, No Server Logs

Evidence is insufficient to claim the UDP service exists or was blocked by the intended firewall. Probes may be malformed, logs sampled, routes asymmetric, ICMP rate-limited, or sensors off-path. Run an approved protocol-compliant query and check server configs and telemetry.

### 14.5. TLS Returns a Certificate Mismatching the Hostname

Check SNI, FQDN, DNS mapping, load balancers, CA/trust, cert rotation, and host clocks. This is a configuration finding requiring root-cause isolation—never disable verification to force a test to “succeed.”

## 15. Before/After Hardening Verification

The goal is not just finding services. You must prove changes narrowed the exposed surface while preserving legitimate services.

| Scenario | Before Hardening | Expected After Hardening |
|---|---|---|
| SSH from bastion | Open | Open; host key verified; AAA and audit working |
| Telnet from user VLAN | Potentially open | Unreachable |
| HTTPS management from guest | Potentially open via bad ACL | Unreachable per policy |
| TLS to admin UI from allowed source | Version/cert below baseline | Certificate/hostname and TLS policy compliant |
| SNMPv2c | Collector still using it | Collector moved to SNMPv3 authPriv; v1/v2c disabled |
| Debug/database ports from unneeded subnets | Open/filtered per config | No access outside permitted paths |
| IDS/IPS monitoring authorized scan | May alert | SOC correlates test ID accurately; logging works |
| IPv6 management | Unassessed | Policy parity with IPv4 where applicable |

Keep retest conditions consistent: same sources, hosts/endpoints, ports, protocols, equivalent tools/methods, recorded time windows, and log correlation. Where dynamic cloud IPs or load balancers are used, tie results to asset identity and FQDN rather than IP alone.

If hardening closes SSH from the bastion alongside Telnet, that is an **operational regression**, not a win for reducing open ports. Verify essential admin paths, business services, and OOB/rollback availability.

## 16. Common Misconceptions

1. **“No ping reply means the host does not exist.”** ICMP may be blocked while TCP/UDP services or hosts remain active.
2. **“Port 443 open means HTTPS is secure.”** It could be misconfigured TLS, a proxy, or another protocol; verify certificates and access controls.
3. **“Port 22 open is a vulnerability.”** SSH may be a legitimate admin path properly bounded by source, identity, and config.
4. **“Server banners state exact builds.”** Banners can be hidden, altered, proxied, or retain legacy version strings after backports.
5. **“No UDP response means closed.”** UDP services may drop probes silently, yielding `open|filtered`.
6. **“Nmap detected OS X, so it must be right.”** Stack signatures are distorted by middleboxes and shared across OSes.
7. **“One Internet scan validates internal segmentation.”** Each source zone has distinct routes and ACLs.
8. **“No service on standard TCP ports means it is not running.”** It may run on custom ports, tunnels, UDP/QUIC, or proxies.
9. **“Banner matches a CVE, so exploit testing is allowed.”** CVE verification and exploitation belong to a separate approved scope/stage.
10. **“No packets in PCAP means no traffic.”** Sensors, filters, drops, offloads, or asymmetric paths can omit packets.
11. **“Faster scans are better.”** High intensity distorts data, adds load, triggers false alarms, and risks outages.
12. **“Hiding banners removes all risk.”** Reducing disclosure is secondary; patching, hardening, IAM, and segmentation are primary.
13. **“TLS certificate errors can be ignored during testing.”** Disabling verification hides real risk.
14. **“No need to record scan source or timestamp.”** Without them, discrepancies across runs when policies/paths change cannot be explained.

## 17. Operational Checklist

### Before Testing

- [ ] Scope, assets/owners, test sources, time window, and approvers are documented.
- [ ] Objective is defined: service exposure, fingerprinting, segmentation, TLS/SSH/SNMP, or drift.
- [ ] Baseline/inventory and target port/protocol list are ready.
- [ ] Relevant passive sources were reviewed first; active probes are justified.
- [ ] Sensitive devices evaluated; rate/retry/parallelism limits and stop conditions set.
- [ ] SOC/on-call notified per process; secure output storage prepared.

### During Testing

- [ ] Record UTC, scan source, IP/FQDN/SNI, port/protocol, tool/version, and command.
- [ ] Distinguish `open`, `closed`, `filtered`, and `open|filtered`.
- [ ] Treat banners/headers/certs/host keys as indicators, not absolutes.
- [ ] Test SNMP/DNS/TLS/HTTP with compliant protocols and approved authority.
- [ ] Monitor service health, packet loss, SOC alerts, and target behavior.
- [ ] Never brute-force passwords, disrupt services, or alter configs outside the RoE.
- [ ] Account for VPN, firewall/NAT, LB/proxy, and IPv4/IPv6 effects on results.

### During Synthesis and Retesting

- [ ] Tie every conclusion to observation point, evidence source, and confidence level.
- [ ] Reconcile against config/CMDB/vendor builds before assigning vulnerabilities.
- [ ] Assign owner, impact, remediation, acceptance criteria, and due date.
- [ ] Retest before/after under matching conditions or document differences.
- [ ] Verify legitimate services still work and OOB/rollback remain usable.
- [ ] Apply classification, checksums, access control, and retention to outputs and logs.
- [ ] Document unverified scope, exceptions, residual risk, and next review date.

## 18. Self-Check Questions

**1. How does service enumeration differ from port scanning?**

Port scanning observes port reachability along an access path; enumeration examines protocol and service behavior—such as handshakes, HTTP headers, or DNS responses—to characterize the endpoint.

**2. Nmap reports `161/udp open|filtered`. Can we state conclusively that SNMP is running?**

No. That state means open and filtered are indistinguishable; confirm via authorized protocol responses, configs, and logs/counters.

**3. A banner shows OpenSSH version X. Can a CVE immediately be assigned to the host?**

No. Verify package/firmware builds, backported patches, configuration prerequisites, access controls, and applicable advisories; banners can be spoofed or proxied.

**4. Scanning HTTPS by IP returns a different certificate than the expected domain. What are possible causes?**

Missing SNI, LB/proxy default certificate, DNS/CDN mapping, incorrect SAN/chain, or wrong endpoint. Retry with FQDN and verify chain/hostname within approved scope.

**5. Why test from both the bastion and user VLAN?**

Reachability depends on source. SSH open from the bastion may comply with policy, whereas open from the user VLAN violates management-plane segmentation.

**6. If all management ports appear `filtered` after hardening, is the job done?**

Not necessarily. Confirm authorized admin access via bastion/OOB still works, monitoring/automation remain functional, and auditing is intact; you might have locked out management.

**7. Why is an HTTP `Server` header not proof of the backend host's OS?**

Headers can be set arbitrarily by reverse proxies, CDNs/WAFs, or apps; one IP can sit in front of many backends and virtual hosts.

**8. Why avoid heavy multi-probe scans by default on OT/IoT gear or legacy firewalls?**

Resource-constrained devices and protocol stacks may mishandle abnormal traffic, causing load or outages. Test in labs first, minimize scope/intensity, and coordinate with owners.

**9. Does fingerprinting replace vulnerability verification?**

No. Fingerprinting offers clues about technology or versions; vulnerability assessment requires verifying actual builds, configurations, reachability, mitigations, and affected conditions.

---

**Remember:** **service enumeration and fingerprinting** reveal gaps between **intended services** and **actually observable network surfaces**. Results are valid only when tied to test source, method, timestamp, confidence level, and corroborating evidence—and then used to verify segmentation, hardening, surface reduction, and remediation effectiveness.
