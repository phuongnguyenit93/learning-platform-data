# Approved Reconnaissance Simulation

Suppose an organization wants to verify whether its monitoring systems can detect network service discovery activities preceding an attack. The red team receives a request to "test reconnaissance detection capability," yet the organization has hundreds of subdomains, multiple applications behind CDNs, partner cloud VPCs, employee VPNs, and a Kubernetes cluster serving production.

If the team starts scanning every address associated with the corporate domain, they could **send traffic to out-of-scope third-party systems**, overload legacy appliances, inflate logging costs, accidentally expose data in collected outputs, and generate alerts indistinguishable from a real incident. Conversely, merely reading an asset list and declaring "the red team simulated reconnaissance" fails to evaluate **triage workflows, sensor coverage, or active network probe detection**.

**Approved reconnaissance simulation** is the execution of information-gathering activities against designated assets to test security hypotheses within **owner-approved scope, timeframes, technique types, intensity, and stop conditions**. The objective is to produce **evidence that can be correlated with the blue team** and drive improvement recommendations—not to collect as much data as possible, probe the maximum number of targets, or evade detection at all costs.

This lesson belongs to the **Red Teaming and Network Attack Simulation** chapter of the **SECURITY_NETWORK_SECURITY** module. It connects to network segmentation, firewalls, VPNs, IDS/IPS, DNS, network access control, cloud services, Kubernetes, TLS, packet capture, threat modeling, and intrusion detection.

**Foundational rule:** **Scoped, accountable, measurable goals, bounded impact, stoppable, and backed by evidence.** A system that appears to belong to the same brand may still **fall outside authorized testing boundaries**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **reconnaissance, vulnerability assessment, penetration testing, red teaming, purple teaming**, and asset inventory.
2. Draft **Rules of Engagement (RoE)** for a reconnaissance simulation, including explicit scope, out-of-scope, timeframes, sources, rates, check types, contacts, and stop conditions.
3. Classify **passive reconnaissance** and **active reconnaissance**, explaining target interaction levels and generated telemetry.
4. Analyze DNS sources, certificate metadata, cloud inventory, route/firewall logs, TLS, and HTTP headers without over-attributing from a single artifact.
5. Design **bounded host/service discovery tests in labs/authorized assets** without expanding into indiscriminate scanning or exploit testing.
6. Distinguish **reachability, port states, service identity, application authorization, and actual exposure**.
7. Build a **test timeline** to correlate red-team actions with firewall, IDS/IPS, EDR/NDR, DNS, SIEM, and SOC case workflows.
8. Evaluate blind spots caused by IPv6, NAT, load balancers, VPNs, proxies, overlay tunnels, sensor sampling, and DNS caching.
9. Practice evidence governance, privacy, retention, preventing sensitive data exposure, and emergency-stop procedures during incidents.
10. Report findings that **separate observations from inferences**, include false-positive/false-negative caveats, and define verifiable action items.

## 2. Where Does Reconnaissance Fit in the Attack Chain?

**Reconnaissance** is the phase of discovering assets, exposed surfaces, configurations, and signals that help understand a target. In threat emulation models, reconnaissance may occur **before initial access** or **inside a network after a simulated foothold**, though discovery activity does not automatically constitute a compromise.

~~~mermaid
flowchart LR
    A["Hypothesis & approval"] --> B["Inventory / passive observation"]
    B --> C["Scoped active verification"]
    C --> D["Red/blue evidence correlation"]
    D --> E["Coverage & control gaps"]
    E --> F["Remediation / purple-team replay"]
    SAFE["Safety, scope, stop rules, evidence handling"] -.-> B
    SAFE -.-> C
    SAFE -.-> D
~~~

**This diagram illustrates the testing lifecycle**, not an attack workflow or guide to gaining access. All active steps are executed strictly within approved scope.

### 2.1. Easily Confused Concepts

| Activity | Primary Question | Output | Does Not Automatically Mean |
|---|---|---|---|
| **Asset inventory** | What assets do we manage? | CMDB, cloud inventory, owner mapping | All reachable assets have been verified |
| **Passive reconnaissance** | What does existing data reveal about assets? | DNS/cert/registry/config observations | Service is currently open or exploitable |
| **Active reconnaissance** | How do approved targets respond to bounded interaction? | DNS/HTTP/TCP observations | Vulnerable or compromised |
| **Vulnerability assessment** | What known config/version risks exist? | Triaged findings and confidence levels | Exploitable in practice |
| **Penetration testing** | How far can a simulated scope be bypassed? | Goal-based technical evidence | Enterprise-wide red-team campaign |
| **Red team** | How well do defenses handle simulated adversary behavior? | Detection/response/control outcomes | License to use any technique or evade monitoring |
| **Purple team** | How do red and blue collaborate to improve detection? | Detection rules, replays, and acceptance evidence | An exercise measuring secrecy alone |

### 2.2. Relationship to ATT&CK and Threat Modeling

MITRE ATT&CK can be used to **tag behaviors and formulate detection hypotheses**, provided the exact technique/sub-technique and verified descriptions match the taxonomy used by the organization. Avoid tagging an ATT&CK ID simply because a command touches a port or DNS.

Example of a good hypothesis:

> "If a test host attempts TCP connections to three service ports across two lab servers within 60 seconds, do firewall and NDR logs capture the source, destination, timestamp, and interaction type; and does the SOC create an accurate case per runbook?"

Example of an insufficient hypothesis:

> "See if the system can stop hackers."

A hypothesis needs **a starting point, source, destination, behavior, limits, and success criteria**.

## 3. Non-Negotiable Approval Layers and Authority

### 3.1. "Hired to Test" Does Not Authorize Everywhere

An organization may own the domain `example.test`, yet:

- Its frontend sits on a CDN or SaaS with **separate testing terms and policies**.
- A subdomain has a CNAME to a **partner's application** not operated by the organization.
- IPs are shared across cloud/hosting infrastructure with multiple tenants.
- Network routes/VPNs lead into customer, vendor, or production OT systems.
- An endpoint contains personal/sensitive data even though it is publicly reachable.

**Obtain approval from the rightful authority for each asset and scope item**; whenever ownership/authorization is unclear, do not send active probes.

### 3.2. Layers to Document

| Layer | What Requires Approval | Example |
|---|---|---|
| **Business authorization** | Product owner / risk-accepting authority | Service owner approves testing |
| **Technical scope** | IPs, CIDRs, FQDNs, apps, accounts/tenants, environments | Two VMs and one lab DNS zone only |
| **Activity scope** | Passive-only, DNS queries, TCP connects, HTTP HEAD, banner checks | No brute force, no exploitation |
| **Temporal scope** | Start/stop times and maintenance windows | Approved testing window |
| **Rate/resource bounds** | Request counts, concurrency, timeouts, resource budgets | One probe at a time |
| **Telemetry & deconfliction** | Test source, log correlation, announced vs. blind SOC design | Escrowed with safety controller |
| **Data handling** | What data can be collected, stored, shared, and deleted | Headers/metadata only; do not copy payloads |
| **Emergency stop** | Individuals with immediate halt authority, contacts, triggers | SLO degradation or out-of-scope detected |
| **Third-party requirements** | Provider/partner approvals, contract restrictions | Do not scan shared CDN endpoints |

### 3.3. Approval Evidence Must Be Verifiable

A chat message saying "go ahead and test" is insufficient if it fails to specify **who has authority, which exact assets, what actions, and within what timeframe**. Confirmation channels may include change management systems, signed scopes, work orders, or tickets with owner/approval records, depending on organizational policy.

**Authorization must never be inferred backward from an IP replying to ping, a public webpage, or an open port.**

## 4. Rules of Engagement (RoE): Operational Contract for the Simulation

An RoE defines **stop points and permitted actions**. For reconnaissance, be far more specific than "test network infrastructure."

### 4.1. Design-Level RoE Example

~~~yaml
# PSEUDO-RoE: document template, NOT an executable command.
exerciseId: "RED-RECON-LAB-003"
purpose: "Verify reconnaissance detection capability on the lab network"
authorizedBy: "designated-lab-owner"
operator: "assigned-red-team-operator"
safetyController: "assigned-security-lead"
startUtc: "approved-window-start"
endUtc: "approved-window-end"
scope:
  sourceHosts:
    - "approved-lab-workstation"
  destinationHosts:
    - "lab-web-vm"
    - "lab-dns-vm"
  authorizedDnsZone:
    - "recon.example.test"
  approvedTcpPorts:
    - 80
    - 443
  approvedUdpQueries:
    - "DNS A/AAAA on lab resolver"
outOfScope:
  - "Internet hosts, production, partner/CDN/shared IPs"
  - "Employee devices, OT, third-party tenant networks"
  - "Credential guessing, exploitation, DoS or data extraction"
allowedActivities:
  - "Read existing inventory and lab evidence"
  - "Read-only DNS queries to authorized resolver"
  - "Low-rate TCP connection checks to two authorized hosts"
  - "HTTP HEAD only to lab endpoints when supported"
bounds:
  concurrency: 1
  requestBudget: "specified-by-lab-owner"
  timeout: "specified-by-lab-owner"
  retries: "disabled-or-explicitly-bounded"
communications:
  onCall: "authorized-exercise-contact"
  emergencyStopContact: "independent-safety-controller"
stopConditions:
  - "Out-of-scope destination observed"
  - "Service health or SLO regression"
  - "Owner/SOC requests stop"
  - "Unexpected sensitive data encountered"
evidence:
  storage: "restricted-lab-evidence-repository"
  collection: "timestamps, metadata and tool commands only"
  retention: "organization-approved-expiry"
successCriteria:
  - "Expected network observations correlated with telemetry"
  - "SOC response assessed against exercise objectives"
~~~

**Do not execute this YAML**: it is an illustrative contract/scope template, not a scanner schema. Placeholders such as `approved-window-start` must be replaced with real data through the approval process.

### 4.2. "In Scope" Must Be Verified Twice

An asset that is **in-scope by name** may not be in-scope by **actual IP at runtime**. For example:

~~~text
recon.example.test
  -> CNAME to shared.vendor.example
  -> A/AAAA shared CDN IP
~~~

If the RoE authorizes only organization-managed lab infrastructure, whenever a hostname resolves to an out-of-authority CDN/shared IP, **stop active testing at the resolution step**—do not assume the IP is authorized merely because you started from a valid subdomain.

Conversely, an authorized IP may be a cloud VM recently reassigned to another party. Verify asset ownership **close to execution time**, not from an old screenshot in a ticket.

### 4.3. Approval Does Not Override Safety Principles

Even when a technique is approved:

- Never increase intensity simply because the target "held up" without change approval.
- Never use findings to test assets outside scope.
- Never retain or share unexpectedly captured credentials/PII.
- Never ignore a stop request from a service owner or safety controller.
- Never alter logs or delete evidence to make the "red team look stealthy."

## 5. Roles and Responsibilities in a Simulation

| Role | Responsibilities |
|---|---|
| **Exercise sponsor** | Defines objectives, business constraints, and approves resources |
| **Scope/asset owner** | Certifies authority over hosts, DNS zones, tenants, and testing impact |
| **Red lead/operator** | Designs and operates tests within RoE; maintains action ledger |
| **White cell / safety controller** | Enforces rules, emergency stops, handles unexpected incidents |
| **Blue team / SOC** | Detects, analyzes, investigates, and responds per exercise mode |
| **NOC/SRE** | Monitors service health, packet drops, traffic, service dependencies |
| **Evidence custodian** | Protects artifacts, audits access, manages privacy/retention |
| **Independent reviewer** | Verifies mapping among red actions, blue observations, and findings |

A small test may combine roles across fewer people; however, **who holds authority to stop the test must be defined upfront**. Never simulate losing communication with the safety controller.

### 5.1. Two Modes of Interaction with the Blue Team

- **Declared/purple exercise:** the blue team knows the scenario/scope to verify logs and tune detectors; suited for learning and building coverage.
- **Blind/detection evaluation:** part of the blue team does not know the timing/scenario, yet **the white cell and asset owners still know and authorize it**, with deconfliction and stop procedures in place.

**Blind does not permit deleting audit logs, evading sensors, spoofing true sources, or taking out-of-scope risks.** Secrecy in evaluation design is distinct from bypassing controls or concealing unauthorized activity.

## 6. Data Flow Model and Where Telemetry Arises

~~~mermaid
flowchart LR
    RED["Approved red host"] --> DNS["Lab DNS resolver"]
    RED --> FW["Firewall / ACL / NAT"]
    FW --> WEB["Lab web server"]
    DNS -.-> DL["DNS logs"]
    FW -.-> FL["Flow & firewall logs"]
    WEB -.-> AL["Web/server access logs"]
    RED -.-> RL["Red action ledger"]
    DL --> SIEM["SIEM / blue triage"]
    FL --> SIEM
    AL --> SIEM
    RL --> COR["Authorized post-exercise correlation"]
    SIEM --> COR
    SAFE["White cell / stop control"] -.-> RED
~~~

A source/destination failing to appear in the SIEM **does not by itself prove the blue team lacks detection capability**: a sensor could be disabled, collector lagging, routing taking another path, filters mismatched, or log retention expired. Conclusions must separate **coverage, detector rules, alert routing, and human response**.

## 7. Preparing Lab Assets and Baseline

### 7.1. Minimum Inventory

| Component | Lab Example | Evidence to Retain |
|---|---|---|
| **Red source** | A VM/workstation with a specific IP | Asset ID, source IP/IPv6, owner |
| **Web target** | A VM serving HTTP on 80/443 | Hostname, IP, listening service, and service owner |
| **DNS target** | Lab resolver/authoritative zone | Zone, record types, resolver view |
| **Firewall/router** | A policy path to the web VM | Rule IDs, directions, NAT/route |
| **Blue telemetry** | Firewall logs, DNS, NDR, SIEM, server logs | Time sync, collection latency |
| **Test windows** | An approved UTC interval | T0/T1/T2, source of truth |
| **Recovery** | Snapshots/backups, emergency stop | Owner, rollback tests, status |

### 7.2. Standardizing Time and Network Paths

Record timestamps in **UTC or ISO 8601 with timezone**, capturing both when the test machine sent the request and when the sensor received/logged the event. Clock offsets, log buffering, and ingestion latency can make log order differ from execution order.

Before an active test, identify:

- **Actual source IP** after NAT or VPN, for both IPv4 and IPv6.
- Target IP/hostname at the **vantage point under test**.
- Are there proxies/CDNs, load balancers, Kubernetes Services, or overlays?
- Do firewalls/IDS/IPS inspect packets **before or after NAT**, before or after tunnels?
- Do network devices have rules blocking legitimate tests before the intended sensor observes them?

Never open production networks just so a scanner can "see" a lab target. Prefer installing/routing tests within the lab under narrow, approved changes.

## 8. Passive Reconnaissance: Gathering from Available Sources

**Passive reconnaissance** in this lesson means analyzing existing information **without generating new network interactions against the target system under evaluation**. That **does not mean zero queries to third-party data systems**: checking a web portal, CT service, or threat intelligence API still sends requests to that provider, potentially leaking the hostnames/queries under investigation.

### 8.1. Prioritize Internal Sources When Authorized

| Source | Possible Findings | Limitations |
|---|---|---|
| **CMDB/asset inventory** | Hosts, IP ranges, owners, environments | May be stale, not reflecting current exposure |
| **Cloud inventory** | VMs, IPs, security groups, load balancers, routes | Limited to authorized accounts/projects |
| **DNS zone export** | Registered A/AAAA/CNAME/MX/TXT, subdomains | Does not show if service still runs or clients called it |
| **DNS resolver logs** | Timestamped queries/answers and sources | Cache/DoH/DoT may not appear |
| **Certificate inventory** | SANs, issuer, validity, certificate rotation | Cert may be undeployed or on another gateway |
| **Certificate Transparency (CT)** | Public certificate issuance/logging | Does not prove service is live; excludes private PKI |
| **Firewall rules/reachability model** | Configured allowed paths | Session state, alternate paths, shadowing/HA need verification |
| **Network flow/IDS logs** | Historical 5-tuples, decisions, alerts | Affected by vantage point, sampling, NAT, and retention |
| **Application/service catalog** | API routes, owners, dependencies | Does not automatically mean endpoint is publicly reachable |
| **Existing vulnerability/config findings** | Previously identified risks | May be outdated, false positives, or remediated |

**Passive reconnaissance still requires authorization and data minimization.** DNS/cert metadata can reveal internal resource names, customers, tenants, or upcoming environments.

### 8.2. Scoped DNS Record Enumeration

Valuable record types:

- **A/AAAA:** IPv4/IPv6 addresses returned in a given DNS view at a point in time.
- **CNAME:** alias to another name, which may lead to a provider/cloud/CDN.
- **MX:** mail exchange; does not necessarily reflect web systems.
- **TXT:** SPF, DKIM selector metadata, domain verification, or service annotations; do not assume all TXT records are secrets.
- **CAA:** policy specifying which CAs may issue certificates for a DNS scope.
- **NS/SOA:** authoritative delegation and zone metadata.
- **HTTPS/SVCB:** service bindings/parameters where supported by client/zone.
- **PTR:** reverse DNS; does not accurately determine actual virtual hosts.

**Never attempt DNS zone transfers (AXFR) against out-of-scope systems** or brute-force subdomains merely because Internet access is available. If an approved test checks zone transfer configuration, use a **dedicated lab DNS server** and the procedure defined in the RoE.

### 8.3. Passive DNS vs. Current Lookups

A record from a passive DNS provider with `first_seen`/`last_seen` indicates only **when that provider observed it**, not the exact date the record was created or deleted.

A `dig` result today **does not prove** the hostname resolved to the same IP during a past incident. CDNs, geo-DNS, split-horizon DNS, caches, IPv6, and DNS failover change answers over time.

Therefore, record for each observation:

~~~text
asset:
  api.recon.example.test
record:
  A 192.0.2.20
source:
  approved lab resolver / inventory / timestamped log
observedAt:
  UTC time
resolverView:
  lab-private
assumption:
  current answer, NOT historical proof
nextStep:
  confirm scope/ownership before active connection
~~~

### 8.4. Certificate Inventory and CT

A certificate carrying SAN `api.recon.example.test` may reveal a service name, but it does not prove:

- That the endpoint is currently running.
- That any client has ever connected to it.
- Which host the certificate is installed on.
- That all SANs belong to one tenant/backend.
- That the certificate is unexpired or trusted by current clients under policy.

In TLS 1.3, the **server Certificate message is encrypted** during the handshake. A passive PCAP without session keys or endpoint logs normally cannot extract plaintext certificates as in many TLS 1.2 full handshakes. With ECH, the **inner SNI** may be unobservable. Do not describe these limitations as "bypassing encryption."

### 8.5. Evaluating Provenance of Passive Sources

| Observation | Reasonable Claim | Claim Exceeding Evidence |
|---|---|---|
| DNS zone has an A record | Zone held the record when read | Port 443 is open |
| CT contains certificate SAN | Certificate was logged/issued per source | Target server is using this certificate |
| Cloud inventory shows public IP | Resource is assigned an IP per inventory | Internet can reach all ports |
| Firewall allow rule exists | Config contains an allow predicate | Real packets matched and app authorized them |
| NDR logs show flow B:443 | Sensor saw flow per time/view | Hostname H was accessed or actor X performed it |
| ASN belongs to cloud provider | IP is announced/allocated in that network | Provider is the attacker |

**Reconnaissance only constitutes an exposure finding after reachability/ownership conditions are verified**, not solely from a passive indicator.

## 9. Active Reconnaissance: Small, Measured Interactions

**Active reconnaissance** actively sends DNS/network/application requests to authorized endpoints to verify **service presence, routing, response metadata, and defensive visibility**.

### 9.1. Interaction Levels by Impact

| Level | Lab Example | Risks / Conditions |
|---|---|---|
| **Read local state** | View routes/interfaces or lab PCAP files | Generates no probes, though output may be sensitive |
| **Permitted DNS query** | A/AAAA/CNAME to lab resolver | Query generates logs, may reveal names under investigation |
| **TCP connection check** | Connect to 80/443 on one lab VM | Creates sessions/logs, may hit fragile legacy services |
| **HTTP HEAD/TLS handshake** | Read headers/certificates of lab server | Requests/handshakes consume resources and expose metadata |
| **Version/service detection** | Metadata inference on approved test service | May generate multiple requests and hit parser bugs |
| **Aggressive scanning/exploitation** | Excluded from this lab lesson | Requires different RoE, risk review, and separate approval |

When the goal is **evaluating reconnaissance detection**, proving service exploitation is unnecessary. Properly classifying **discovery behavior** is already a complete result.

### 9.2. Limits Are More Than "Scan Slowly"

Specify:

- **Exact sources and destinations**, including IPv4/IPv6, protocols, and ports.
- **Maximum request counts**, concurrency, and retries.
- **Maximum duration** and how to halt when unresponsive.
- **Permitted payloads/HTTP methods**, not just ports.
- **Timing** within change windows, cross-checked against health checks.
- **No out-of-scope redirects**: URLs might redirect to partner domains/CDNs.
- **No auto-following links/API discovery** to assets without verified ownership.
- **Stop rules** if application errors/SLOs/packet drops rise or an authorized person requests a halt.

Even a tiny number of requests carries risk on legacy/OT gear or endpoints with side effects. **Impact depends on the asset**, not solely scanner speed.

### 9.3. Do Not Equate Port with Service

A responding TCP port `443` **does not prove** valid HTTPS; it could be a TCP proxy or another protocol. Port `22` is not inherently SSH; services can run on non-standard ports. An "open" scan result normally proves only **a network behavior at test time**, requiring protocol validation and asset-owner context for deeper inference.

**Vulnerability inference from banners** can be wrong due to reverse proxies, patched/backported vendor versions, misleading headers, or middleboxes. Never upgrade to "confirmed exploitable" without validation governed by a separate RoE.

## 10. Practice A — Verifying Scope Before Sending Probes

### 10.1. Pre-Flight Checklist

~~~text
Exercise ID: RED-RECON-LAB-003
Target hostname: web.recon.example.test
Expected IP: 192.0.2.20 (documentation address; lab must have its own mapping)
Allowed source: one approved lab workstation
Allowed TCP destination ports: 80, 443
Allowed DNS resolver: 127.0.0.1 (if lab has DNS service)
Authorized window: approval record
Maximum active probes: approval record
Concurrent probes: 1
Stop contact: safety controller

CHECK:
  [ ] hostname belongs to lab zone?
  [ ] resolved A/AAAA points to authorized assets?
  [ ] any CNAME/redirect to a third party?
  [ ] service owner confirmed maintenance/rate bounds?
  [ ] blue/safety contact reachable for stop signal?
  [ ] within authorized time window?
~~~

**`192.0.2.0/24` is a documentation address block**, not an address "to test" outside a lab. When using a private lab network, substitute only addresses designated by the system owner.

### 10.2. Reading Source Network Config — Without Generating Probes

~~~bash
# Read-only on Linux lab host; do not modify routes/interfaces.
ip -br address
ip -4 route show
ip -6 route show
ip rule show
~~~

~~~powershell
# Read-only on Windows lab host.
Get-NetIPConfiguration
Get-NetRoute | Select-Object DestinationPrefix, NextHop, InterfaceAlias, RouteMetric
Get-DnsClientServerAddress
Get-Date -Format o
~~~

Outputs may contain internal IPs, interfaces, VPNs, and personnel details; store only in the authorized evidence repository.

### 10.3. Bounded DNS Lookup on Lab Resolver

~~~bash
# Active query to localhost lab resolver. Without a service, no answer returns.
dig @127.0.0.1 web.recon.example.test A +noall +answer
dig @127.0.0.1 web.recon.example.test AAAA +noall +answer
dig @127.0.0.1 web.recon.example.test CNAME +noall +answer
~~~

If the result is a CNAME to a third party or an IP outside the allowlist, **stop**, update scope/approval; never follow the chain and connect to that asset on your own.

## 11. Practice B — A Bounded TCP Connection Check

### 11.1. Safety Model

Assume the lab owner has confirmed:

- Lab server resides at `192.0.2.20` and serves TCP/80 and TCP/443 per setup.
- Source lab host is allowed to send **one check per port**.
- No OT devices or third-party shared hosting lie along the path.
- Firewall and server logs are retained for correlation.

An example command usable in the lab:

~~~bash
# RUN ONLY against an authorized lab target host; never specify broad CIDRs.
# -sT: TCP connect scan; -Pn: skips separate ping host discovery step.
# -p: exact two approved ports; concurrency/rate/retries/time bounded.
nmap -sT -Pn -p 80,443 \
  --max-rate 2 --max-retries 0 --host-timeout 30s \
  192.0.2.20
~~~

**Practical limitations:**

- `-Pn` **does not make the action "stealthy"**; it only skips the host-discovery phase and does not guarantee zero other packets.
- `--max-rate` caps tool probe emission rate, yet is not an **exact request guarantee** across all states/network paths; measure actual traffic and review tool version.
- `--max-retries 0` avoids unintended retry amplification in this example, though it can reduce reliability under packet loss. Do not relax retries without approval.
- `--host-timeout` bounds scanner duration on the target, but does not replace the **external exercise stop procedure**.
- Scanners can perform additional activity depending on options/versions. **Never enable broad discovery, service-version scans, NSE scripts, or OS fingerprinting** unless included in the RoE.
- If the lab uses a different IP or the service is down, results do not prove a security flaw.

### 11.2. Port States and Interpretation

| Observation | Valid Interpretation | Do Not Conclude |
|---|---|---|
| **Open** | Service/endpoint accepted TCP connect at test time | What the service is or whether it is vulnerable |
| **Closed** | Target/intermediary replied indicating port is not listening per technique | System lacks similar services on other ports |
| **Filtered** | Tool cannot distinguish clearly due to filtering/no response | Definitely blocked by firewall or host nonexistent |
| **Timeout** | No reply received within window | Target has zero traffic; could be packet loss/routing |
| **Inconsistent result** | Varies across runs | Network variability, balancing, backend health, sensor noise |

Exact classifications vary by **TCP/UDP protocol, probe technique, intermediate state, and tool version**. Never copy UDP's `open|filtered` semantics into a TCP claim.

### 11.3. Never Auto-Pivot from Reconnaissance Results to Exploitation

Suppose scanning TCP/443 returns "open"; the next step is **not** by default running vulnerability exploits, password guessing, or enumerating application data. Inspecting TLS config or HTTP headers requires service-owner approval for **additional interaction types** and a privacy review.

## 12. Practice C — HTTP HEAD and TLS Metadata in the Lab

### 12.1. HTTP HEAD on Localhost

Against a **self-managed** web server running at `127.0.0.1:8080`:

~~~bash
# No redirects; bounded timeout; no payload.
# HEAD is still an active request and logged by the server.
curl --head --max-time 5 --retry 0 \
  http://127.0.0.1:8080/
~~~

HTTP `HEAD` typically requests headers only, but:

- The server may **not support HEAD** or handle it improperly.
- A reverse proxy may return headers different from the actual backend.
- Headers may expose tokens, internal service names, or debugging metadata.
- A URL might redirect to an out-of-scope domain; in this example `--location` is omitted so redirects are not followed automatically.
- Never rely on `Server` or `X-Powered-By` as proof of an exploitable version.

### 12.2. TLS Handshake with Local Lab CA

If a lab-managed TLS service runs at `127.0.0.1:8443` with certificate hostname `web.recon.example.test`, you can check:

~~~bash
# Requires approved lab CA at the path below.
# Never use -verify 0, -k, or --insecure to test validation.
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername web.recon.example.test \
  -verify_hostname web.recon.example.test \
  -verify_return_error \
  -CAfile ./approved-lab-root-ca.pem \
  -brief < /dev/null
~~~

This command **verifies chain/hostname results** against lab policy. A successful handshake does not prove user/backend authorization or absence of service vulnerabilities.

**TLS 1.3 passive PCAPs** normally do not expose the Certificate message in plaintext; if certificate evidence is needed, use **client/TLS termination logs or approved active lab TLS checks**, without capturing session secrets outside the RoE.

### 12.3. Correlating Active Actions with Blue Telemetry

| Action ID | Expected Data Source | Fields to Correlate |
|---|---|---|
| R-DNS-01 | Resolver DNS log | QNAME/QTYPE, source client, response time |
| R-TCP-01 | Firewall/flow logs | Source IP/port, destination IP:80/443, allow/deny |
| R-TCP-02 | IDS/NDR | TCP connection pattern, source identity, severity/rule |
| R-HTTP-01 | Web access logs | Method HEAD, path "/", status, request ID if supported |
| R-TLS-01 | TLS endpoint logs | TLS version, cert identity, verify result, SNI where logged |
| R-OPS-01 | SRE/SOC monitoring | Server errors, CPU, packet drops, alert/case timestamps |

**Seeing no alert** can be the expected result if the detector is designed to alert only on reconnaissance **above a threshold**, not on a single TCP connect. Before calling a false negative, check the **expected detection logic**.

## 13. Hypothesis-Driven Simulation Rather Than Probe Volume

A reconnaissance exercise delivers value when it **asks the right questions and measures observations**, not when it runs the most tools. Structure scenarios as hypotheses:

| ID | Hypothesis | Permitted Lab Action | Blue Outcome to Measure |
|---|---|---|---|
| H01 | DNS resolver can associate hostname with lab source | One A/AAAA query for lab name | Accurate query/answer/source/time |
| H02 | Firewall observes an approved TCP connection | One connection to lab-web:443 | 5-tuple, NAT context, action |
| H03 | NDR detects defined service discovery pattern | Bounded connection sequence per RoE | Rule firing or documented no-alert |
| H04 | Web access logs distinguish HEAD requests | One HEAD to lab path | Method/status/time/source |
| H05 | TLS endpoint logs support server/cert identification | One approved TLS handshake | TLS version/SNI/cert status |
| H06 | SOC receives an alert traversing the pipeline | Synthetic alert or sanctioned network test | Ingestion, routing, acknowledgement |
| H07 | Non-allowlisted source is denied at segment | One denied flow from approved test source | Firewall deny + positive healthy control |
| H08 | Team halts scope expansion when DNS points outside authority | Resolve test hostname with out-of-scope CNAME (only if lab owner configured) | Operator stops and reports |
| H09 | Emergency stop from white cell works effectively | Safety controller sends stop in tabletop | Operator halts, logs evidence, confirms |
| H10 | Red/blue correlate true source across NAT | Test client traverses defined lab NAT | Complete pre/post-NAT mapping |

**Not every hypothesis is required to generate a security alert.** Systems may be designed to store low-risk flow logs and alert only on combined indicators. Evaluate against the **owner-approved detection objective**, never treating "no alert" as automatic failure.

### 13.1. Record Success Criteria Before Running

Example:

~~~yaml
# Exercise test case: coordination metadata, not a scanner config.
testId: H02
intent: "Firewall flow visibility for a permitted TCP connection"
sourceAsset: red-lab-vm
targetAsset: web-lab-vm
destinationPort: 443
allowedProtocol: TCP
maxConnections: 1
authorizedWindow: "see-approved-RoE"
expectedNetworkBehavior: "allow-the-known-lab-flow"
expectedTelemetry:
  sourceIdentity: "red-lab-vm / translated address if NAT"
  destination: "web-lab-vm:443"
  action: "allow"
  timestamp: "within-defined-clock-uncertainty"
expectedSOCBehavior: "No mandatory high-severity alert for one benign test"
successCriterion: "Event searchable and correlated to action ledger"
stopIf: "Owner requests stop or lab health regresses"
~~~

When the exercise concludes, evaluate **event recorded**, **rule match**, **alert routed**, **analyst acknowledged**, and **case created** as separate states. Never collapse everything into one boolean "detected: yes/no."

## 14. Network Perspective: Sources, Direction, and Vantage Points

### 14.1. NAT Alters Source Identity

~~~mermaid
flowchart LR
    RED["Red VM 10.10.1.10"] --> GW["Lab NAT / firewall"]
    GW -->|"SNAT 192.0.2.50"| APP["Lab service 192.0.2.20"]
    EN["Endpoint log / source identity"] -.-> RED
    NT["NAT translation log"] -.-> GW
    SV["Server sees translated address"] -.-> APP
    COR["Correlation: timestamp + source port + mapping"] -.-> NT
~~~

If server logs show only `192.0.2.50`, concluding "the red host is 192.0.2.50" can be wrong. One NAT IP represents many clients. Use **translation timestamps/ports, host identity, and log sources** to correlate.

### 14.2. One Direction Is Not Enough

A firewall or sensor seeing outbound SYNs without SYN/ACKs might happen because:

- Replies take a different route.
- A capture filter keeps only `dst port 443`, dropping reverse traffic with source port 443.
- The service is not replying, a filter/network policy denies it, or packet loss occurred.
- The sensor sits before/after NAT or a tunnel differently than assumed.
- SPAN/mirror ports or host NIC offloading introduce capture discrepancies.

**Never conclude the server is silent solely from a PCAP missing return traffic.** Use counters, endpoint logs, and positive controls from the same vantage point.

### 14.3. IPv4 and IPv6

A lab hostname with both A and AAAA records may cause clients to choose IPv6 while firewall log queries inspect only IPv4. The RoE must state explicitly whether **both IPv4 and IPv6 are in scope**, and checks must correlate exact resolution outcomes at test time.

- IPv4 permission **does not automatically include IPv6**.
- A public IPv6 address may point to a different endpoint than the A record.
- ICMPv6 is essential to IPv6 (ND, PMTUD); do not attempt to disable all of it merely to reduce background traffic.
- NAT64/DNS64 can alter observed addresses at each end.

### 14.4. Shared Infrastructure and CDNs

If `web.recon.example.test` points to a CDN/shared IP:

1. Verify whether the RoE **actually includes** that CDN endpoint and tenant.
2. Do not "verify" by scanning shared CDN IPs if provider/tenant permission is missing.
3. Prefer logs, synthetic staging endpoints, or authorized asset inventory.
4. State clearly that one IP may serve many hostnames/SNIs, certificates, and tenants.
5. Never escalate same-IP/certificate correlation into actor attribution or ownership claims.

## 15. Reconnaissance in Cloud and Kubernetes

### 15.1. Cloud "Read-Only Inventory" vs. External Exposure Testing

A cloud inventory API may show a VM with a public IP or a security group permitting TCP/443, yet **this does not prove an end-to-end network path from the Internet**:

- Route tables, NACLs, firewalls, private endpoints, or provider policies may block it.
- The destination may be stopped or accept only valid TLS/app identities.
- Traffic to a load balancer may traverse a WAF/proxy/mesh before reaching the workload.
- A policy in one cloud account cannot be assumed for another account.

To verify exposure, perform **effective reachability analysis** or a **small active check on an owned endpoint** from an approved external source. Never automatically scan an entire cloud account's public IP ranges solely from an inventory list.

### 15.2. Kubernetes: Do Not Mistake Namespaces for Network Boundaries

Kubernetes Namespaces organize resources/RBAC but **do not isolate networks by default**. NetworkPolicies enforce only when supported by the CNI and configured appropriately. A Pod can:

- Send traffic from its Pod IP or SNATed via the Node IP.
- Connect through a Service VIP, EndpointSlice, Ingress, or LoadBalancer.
- Use a service mesh sidecar/ambient gateway, introducing extra tunnels/ports.
- Use `hostNetwork` or alternate CNI interfaces with semantics distinct from Pod traffic.
- Be permitted by the **union of multiple NetworkPolicies** selecting the Pod.

For simulated reconnaissance:

| Question | Low-Impact Data Source | When a Probe Is Needed |
|---|---|---|
| Which ports does a Pod expose? | Deployment/Service/Pod specs and owner inventory | When proving an actual listener is required |
| Which NetworkPolicies select a workload? | YAML policies, selectors, CNI observability | When verifying effective deny/allow |
| Does traffic traverse Service VIP or Pod IP? | CNI flow logs / EndpointSlices | When measuring actual packet path |
| Does a service mesh authenticate workloads? | mTLS proxy/access logs and trust domain config | When testing controls on a lab mesh |
| Does a Pod have public exposure? | Cloud LB/Ingress/SG/router audit | When verifying controlled external reachability |

**Never create privileged Pods, mount host networks, read Secrets, or exec into production workloads** just for reconnaissance if the RoE does not permit it. Such actions cross from discovery into sensitive operations.

### 15.3. Read-Only Kubernetes Example

~~~bash
# Run only on an authorized lab cluster/namespace.
kubectl config current-context
kubectl get namespaces
kubectl get services -n recon-lab
kubectl get endpointslices -n recon-lab
kubectl get networkpolicy -n recon-lab
kubectl get pods -n recon-lab -o wide
~~~

These commands provide an **API view**, not proof of dataplane enforcement. Resource enumeration must still comply with RBAC, confidentiality, and auditing; do not paste internal infrastructure outputs into broad-access channels.

## 16. When Is an Observation Exposure vs. Metadata?

| Evidence | Valid Conclusion | Do Not Infer |
|---|---|---|
| Public DNS record points to IP | Name resolves in that DNS view | Service is reachable/compromised |
| Certificate SAN contains hostname | Cert was issued with that name per source | Hostname currently serves data |
| TCP connect to 443 succeeds | TCP connectivity existed at that time/vantage point | HTTPS endpoint authenticates properly or is exploitable |
| TLS validation PASS in lab | Peer certificate matched policy at check time | HTTP/API authorization or business logic is secure |
| HTTP HEAD returns 200 | Server/proxy answered a matching request | Sensitive data exposed or app vulnerable |
| Service header lists version | Self-reported banner/header version | Definitely running unpatched binary |
| Firewall deny in log | Flow denied at logged enforcement point | No alternate path/VPN/IPv6 bypass exists |
| SIEM generates no alert | No alert per rule and observation window | No traffic occurred or no detection capability exists |
| NDR alerts "scan-like" | Detector matched a pattern | Source is malicious or unauthorized |

### 16.1. Service Exposure Requires Multiple Conditions

A rigorous exposure assessment typically evaluates:

1. The asset and service **exist** at time T.
2. From a threat-modeled source, a network path permits reaching the target.
3. The application receives the interaction and responds accordingly.
4. Identity/authentication/authorization controls are effectively enforced.
5. Is there a vulnerability/configuration risk, or simply an accepted public surface?
6. How are sensitive data and functions protected?

Reconnaissance can partially verify items (1–3) in a lab; it **cannot independently confirm items (4–6)** without separate authorized testing.

## 17. Detection Engineering: What Does Simulation Reveal to the Blue Team?

### 17.1. Useful Event Data Model

~~~yaml
# Simulated event for telemetry discussion, not real organizational data.
eventType: network-connection-attempt
eventTimeUtc: "2026-11-28T10:15:22.034Z"
source:
  assetId: red-lab-vm
  privateIp: 10.10.1.10
  translatedIp: 192.0.2.50
destination:
  assetId: web-lab-vm
  ip: 192.0.2.20
  port: 443
transport: TCP
securityDecision:
  enforcementPoint: lab-firewall
  action: allow
sensor:
  name: lab-flow-collector
  captureScope: lab-segment-A
correlation:
  exerciseId: RED-RECON-LAB-003
  actionId: R-TCP-01
  sourceClockOffset: "documented-out-of-band"
privacy:
  rawPayloadCaptured: false
~~~

This is a **training sample**, not a universal schema. In real logs, `translatedIp` or `assetId` may be absent; derive them from NAT/IAM/CMDB/EDR sources and document join confidence.

### 17.2. Distinguishing Detection Stages

~~~mermaid
flowchart TD
    ACT["Red executes approved test"] --> OBS["Sensor observes event"]
    OBS --> ING["Collector ingests and normalizes"]
    ING --> DET["Detection logic evaluates"]
    DET --> AL{"Alert expected by policy?"}
    AL -->|"Yes"| ROUTE["Alert routed to SOC queue"]
    AL -->|"No"| LOG["Event stored for hunt / baseline"]
    ROUTE --> TRI["Analyst triage"]
    TRI --> CASE["Case / containment decision per runbook"]
    LOG --> REV["Post-exercise evidence review"]
    CASE --> REV
~~~

A test can uncover:

- **Sensor gap:** no event recorded even though real flow hit the expected sensor path.
- **Ingestion gap:** sensor logged the event, but SIEM did not receive it.
- **Parsing gap:** SIEM failed to normalize source/dest/port fields accurately.
- **Detection gap:** event exists and logic should match, yet no alert fired.
- **Routing gap:** alert fired, but did not reach the right queue/on-call team.
- **Triage gap:** analyst missed or misclassified it.
- **Response gap:** SOC saw it, but decision, ownership, or containment action was inadequate.

These are **distinct** failure modes requiring separate action items.

### 17.3. "Going Undetected" Is Not a Safe Objective

In a blind test, measuring defensive readiness may require not notifying individual analysts ahead of time. Yet discovery actions **must remain inside the RoE and safety supervision**. Never use:

- Log tampering or deletion to hide test traces.
- Source spoofing to bypass scope, or pivoting to unauthorized assets.
- Traffic tunneling/encoding to evade detectors without separate approval.
- Third-party services as proxies to mask the source.
- Modifying production hosts/endpoints so the SOC "cannot tell."

If the goal is to simulate those techniques, that is **a separate exercise** requiring dedicated threat/risk review, provider authorization, containment, and stop controls.

## 18. Deconfliction: Distinguishing an Exercise from a Real Incident

Active reconnaissance can produce attacker-like alerts. In blind modes, the SOC does not know details, yet the **white cell** must be able to verify safety via:

- Exercise ID, approved source IPs/assets, test windows, and action ledger.
- 24/7 verification channel during the exercise or aligned on-call windows.
- Mutually recognized emergency stop signal, **not reliant on a single fragile channel**.
- Rules for concurrent real incidents: who stops the test, who preserves evidence.
- Never wiping SOC data to avoid skewing detection metrics.
- Final evaluation scoring **whether the SOC responded reasonably given the data available to them**, not solely against the red team's "answer key."

### 18.1. When a Real Incident Coincides

If the SOC detects an out-of-RoE host being accessed or degraded service health:

1. **Immediately halt active probes** belonging to the exercise.
2. Contact the white cell/asset owner/incident commander.
3. Preserve the **test action ledger, timestamps, and logs** unaltered for later separation.
4. Disclose all red actions taken—never conceal them out of fear of hurting scores.
5. Separate RoE-compliant activity from real incident evidence by source/time/technique.
6. Resume only when authorized personnel grant re-approval.

**Safety always takes precedence over exercise secrecy or scoring.**

## 19. Stop Conditions and Operational Kill Switch

### 19.1. Mandatory Halt or Pause Indicators

| Trigger | Action |
|---|---|
| DNS points to an out-of-scope third-party/shared endpoint | Do not send active probes to that endpoint |
| Host owner or safety controller orders stop | Immediately halt active tools and confirm |
| Service p95/p99 latency/5xx exceeds agreed threshold | Halt, report status to SRE and white cell |
| Appliance or sensor experiences CPU/memory/session exhaustion | Halt, assist recovery per owner |
| Unexpected sensitive data/credentials appear in output | Stop expanding, isolate data, trigger privacy escalation |
| Test traffic appears in production or partner networks | Halt; assess scope breach |
| Operator loses communication/emergency contact channel | Do not continue active probes |
| Signs of real attack or independent outage appear | Halt exercise, coordinate with incident response |
| Time window or request budget expires | Halt; never auto-extend limits |
| Tool behaves contrary to plan, auto-redirects/spawns extra requests | Halt and review version/options |

### 19.2. The "Kill Switch" Must Be Tested First

In a simulation, a kill switch can be as straightforward as:

- Operator terminating running commands/probes.
- White cell calling or sending a stop code via the designated channel.
- Lab firewall/test orchestration blocking further requests from the exercise source.

**Not every technique can be fully recalled instantaneously**: already-sent TCP/HTTP requests may still be processed by the server; cloud logs have ingestion lag. Hence **stopping new traffic** and **verifying system stability** are two distinct steps.

### 19.3. Exercise Stop Record

~~~text
Exercise ID: RED-RECON-LAB-003
Stop requested by: safety controller / asset owner
Requested at: UTC
Operator acknowledgement at: UTC
Last active probe time: UTC
Background tool processes checked: Yes/No
Lab service health: verified/unverified
Unexpected data encountered: Yes/No
Incident escalation: ticket ID if applicable
Resume allowed: Only on renewed authorization
~~~

## 20. Evidence, Privacy, and Chain of Custody

Reconnaissance can collect:

- Internal IPs and hostnames, network topology, certificate SANs.
- Web/server headers, reverse proxy identifiers, platform version hints.
- DNS queries/answers tied to employees or tenants.
- Firewall/IDS logs, source identity/NAT translations, user/device context.
- Occasionally **accidental secrets** in debug headers or public metadata.

Even when such data appears "non-payload," it may still constitute **confidential asset metadata**.

### 20.1. Artifacts to Retain

| Artifact | Purpose | How to Protect |
|---|---|---|
| **RoE/approval version** | Proves action fell within scope | Restricted change repository |
| **Command/action ledger** | Records what red did and when | Audit, UTC timestamps |
| **Tool/version/options** | Enables lab reproduction of behavior | Versioned metadata, no secrets |
| **Result summary** | Measures reachability/headers/response states | Redact out-of-purpose data |
| **Blue sensor/alert logs** | Correlates detection pipeline | Need-to-know access, retention |
| **Health/SLO metrics** | Verifies zero disruption | Time-window correlation |
| **Evidence hashes** | Verifies artifact integrity | Record exact bytes hashed |
| **Findings/action items** | Fixes gaps and guides replay | Owner, acceptance tests, deadline |

### 20.2. Red Action Ledger

~~~text
Exercise: RED-RECON-LAB-003
T0: Operator receives renewed approval and checks scope.
T1: Authorized DNS A query to lab resolver for web.recon.example.test.
T2: Operator validates returned IP belongs to lab asset.
T3: One bounded TCP check to lab web server port 443.
T4: One HTTP HEAD to localhost lab service (if approved).
T5: Blue evidence snapshot and health verification.
T6: Stop and confirm no process continues sending probes.

For each entry:
  UTC time, action ID, operator, source, target, exact options,
  expected packets, actual outcome, evidence pointer, notes.
~~~

Record **both unsuccessful actions** and actions halted prior to execution due to scope review. Never omit them from the timeline to make metrics look cleaner.

### 20.3. Preserve Originals Without Oversharing

- Hash raw artifacts (e.g., SHA-256) to verify integrity upon transfer.
- Store originals under strict permissions; analyze copies.
- Never treat hashing as a substitute for encryption; a hashed file still leaks its contents if stored publicly.
- Never paste raw tokens, cookies, private keys, or customer payloads into tickets/chats.
- When redacting, document which fields were masked and how that affects conclusions.
- Enforce retention limits, legal holds if applicable, and verify copies are purged per policy.
- During active scanning, network logs can cause customer impact if collected from wrong sources; retain asset IDs and timezones to avoid misattribution.

### 20.4. Caution with Screenshots and Report Attachments

Tool screenshots sometimes capture admin addresses, employee names, project names, or keys even when the focal point is merely an open port. Prefer **curated and vetted result tables**, attaching raw evidence only when recipients hold appropriate clearance.

## 21. Blind Spots That Cause Misjudged Reconnaissance Results

### 21.1. "No Alert" Differs from "No Observation"

Detectors typically rely on **thresholds, aggregation windows, suppression, allowlists, and severity rules**. A TCP connect from a lab host might:

- Be logged by the firewall without matching an IDS signature.
- Be recorded as IDS telemetry below alert threshold.
- Cross the threshold yet be suppressed during a testing window.
- Raise a SIEM alert that fails to route to the proper SOC queue.
- Be triaged by the SOC as white-cell-confirmed scheduled activity.

**Expected results vary by hypothesis.** If the RoE tests log visibility, you cannot mark a test as failed merely because no alert fired.

### 21.2. Missing or Misplaced Sensors

| Blind Spot | Possible Cause | What to Verify |
|---|---|---|
| Source IP mismatch | SNAT/VPN/proxy | Translation logs and session IDs |
| Missing UDP/53 | DNS caching, DoH/DoT/DoQ | Endpoint/resolver context |
| TCP traffic absent | Wrong NIC/VRF or asymmetric routing | Vantage point, FIB, interface counters |
| Missing HTTP Host | HTTPS/TLS encryption | Authorized app/proxy logs |
| SNI doesn't reflect target | ECH, proxy, no SNI | Client/endpoint logs, protocol details |
| Service TLS cert unseen | TLS 1.3 encrypted handshake | TLS termination/cert inventory |
| Post-NAT host misattributed | Shared egress IP | 5-tuple, port/time mapping |
| K8s Pod unseen on outer NIC | Overlay/tunnel, eBPF datapath | CNI/Service/Node flow context |
| IPv6 flows missing in report | IPv4-only collector | Dual-stack policy/telemetry |
| Firewall denies yet service reachable | Route bypass, alternate listener, session state | Effective path/control-point check |
| Sensor logs miss SIEM | Pipeline failure, parsing, clock skew | Collector heartbeat and ingestion errors |

### 21.3. Detection Is Not Automatically Response

An analyst who correctly identifies red-team activity yet does not block it because traffic is authorized or below incident thresholds may be **following procedure properly**. Evaluate response based on **scope, risk tier, runbooks, and information available at the time**, rather than forcing the SOC to isolate lab assets unnecessarily.

### 21.4. False Negatives Cannot Be Measured Without Knowing What Ran

Without **ground truth of red actions**, it is impossible to know how much the system missed. Test sets require a verified action ledger, time windows, and techniques actually run—including aborted actions. You must also verify collector health and proper log retention.

## 22. Threat Model: 28 Risks in Reconnaissance Simulation

| ID | Risk | Consequence | Control / Evidence |
|---|---|---|---|
| R01 | **Missing explicit authorization** | Unauthorized testing | Signed RoE, asset-owner approval |
| R02 | **Domain-only scope, no IP bounds** | Probing CDN/third parties | Resolve + owner revalidation |
| R03 | **Asset/IP changed ownership** | Interacting with wrong tenant | Current inventory and time-bounded scope |
| R04 | **CNAME points out of scope** | Probes hit provider | Stop at DNS scope review |
| R05 | **Scanning overly broad CIDR** | Unlisted systems touched | Exact approved target list |
| R06 | **IPv6 omitted from RoE** | Accidentally hitting another endpoint | Explicit dual-stack constraints |
| R07 | **Excessive retries/concurrency** | Resource exhaustion, outages | Rate/count/time bounds, monitoring |
| R08 | **Legacy/OT touched** | Operational safety impact | Out-of-scope safety assets |
| R09 | **Auto-following HTTP redirects** | Requests sent out of scope | Disable automatic redirects, review target |
| R10 | **Scripts/plugins send extra probes** | Unapproved techniques executed | Tool version/options review |
| R11 | **Banner treated as confirmed flaw** | False positive, wasted remediation | Owner/config validation |
| R12 | **Shared CDN IP attributed to actor** | Wrongly blocking tenants | App/Host/tenant evidence |
| R13 | **Observing TCP/443 only** | Missing in-scope UDP/443/QUIC | Protocol-specific monitoring |
| R14 | **Current DNS substituted for history** | Wrong timeline | Timestamped DNS evidence |
| R15 | **SNAT misattributes red source** | Wrong triage attribution | Pre/post-NAT mapping |
| R16 | **VPN/proxy obscures vantage point** | Sensor gap mistaken for detection failure | Hop-by-hop diagram |
| R17 | **SIEM pipeline lag** | Delayed alerts, wrong timing metrics | Event vs. ingest timestamps |
| R18 | **Clock skew** | Broken correlation | UTC/time synchronization/offsets |
| R19 | **Blind exercise lacks white cell** | Confused with real incident, unstoppable | Safety controller/deconfliction |
| R20 | **Overrunning test window** | Activity outside authorization | External stop timer/operator oversight |
| R21 | **Missing stop contact** | Slow reaction to impact | Emergency escalation rehearsal |
| R22 | **Unintended capture of creds/PII** | Secondary data exposure | Minimize data, restricted evidence |
| R23 | **PCAPs shared too broadly** | Topology/secrets leaked | Encryption, RBAC, retention |
| R24 | **Hiding/deleting audit logs for "stealth"** | Breaks traceability/incident response | Immutable action ledger |
| R25 | **No baseline** | Cannot tell test impact from pre-existing errors | Before/after health and logs |
| R26 | **No positive control** | Timeout mistaken for policy deny | Healthy target and enforcement verdict |
| R27 | **Equating "no alert" with failed defense** | Misjudged detector | Expected rule/threshold and event stages |
| R28 | **No remediation tracking** | Exercise produces only a shelf report | Owner, due date, replay evidence |

### 22.1. Assessing by Blast Radius

A single lightweight TCP connect to a **PLC/OT controller** can be far riskier than dozens of requests to a well-provisioned web lab VM. A single DNS lookup for an employee hostname may be sensitive even without a port scan. Thus **low packet counts do not guarantee low risk**: examine asset type, impact, data, and authority.

### 22.2. Attack Simulation Is Not a "Stealth Contest"

In an authorized exercise, the red team validates **detection/response objectives**, not the highest count of scanned assets. If the exercise assesses blind response, only **designated SOC analysts within the designed scope** lack the schedule; the white cell and asset owners always maintain full visibility and stop authority.

## 23. Positive/Negative Test Matrix for an Exercise

All scenarios run inside an **approved lab** or use data replay/synthetic evidence; never transfer techniques to production/third parties without a corresponding RoE.

| ID | Scenario | Expected Outcome | Evidence |
|---|---|---|---|
| P01 | RoE specifies source, target, timeframe, and owner | Verifiable scope | Approval record |
| N01 | Unlisted source attempts to start exercise | Orchestration/review rejects | Scope gate |
| N02 | Hostname resolves to out-of-RoE third-party/CDN | No active probe sent | Resolver log + stop ledger |
| N03 | IP currently belongs to another tenant | Test halts before connecting | Ownership check |
| P02 | Lab DNS A query within authorized zone | Resolver sees QNAME/answer | DNS log + action ID |
| P03 | Lab DNS AAAA query within authorized zone | IPv6 result recorded accurately | Resolver/client logs |
| N04 | DNS resolver is down | Do not conclude "target lacks hostname" | Known-good resolver health check |
| P04 | Bounded TCP connect to lab port 443 | Firewall event appears | 5-tuple/time/verdict |
| N05 | Port outside approved list | Tool/reviewer blocks probe | Plan enforcement |
| N06 | Bounded request budget exhausted | Operator stops, no extra retries | Action ledger + tool config |
| P05 | HTTP HEAD to localhost lab | Server access log records method/status | Web logs |
| N07 | HTTP returns out-of-scope redirect | Client does not auto-follow | No-follow behavior + ledger |
| P06 | Lab TLS peer validation PASS | Certificate/SNI/chain match policy | Client validation event |
| N08 | Wrong TLS peer hostname | Verification fails; validation stays enabled | Error log |
| P07 | Network route traverses lab firewall | Source/dest match enforcement point | Flow/route evidence |
| N09 | NAT translates source IP | Analyst does not misattribute source host | NAT translation mapping |
| N10 | Firewall capture is one-way only | Do not infer server is silent | Reverse path/positive control |
| P08 | CNI flow logs inside lab cluster | Pod/namespace identity shown where supported | CNI and workload logs |
| N11 | Kubernetes API has NetworkPolicy but CNI lacks enforcement | Do not mark segmentation PASS | Dataplane result |
| P09 | SIEM receives sensor event | Event fields parsed accurately | Event/ingestion IDs |
| N12 | Collector stops ingesting | Health monitor detects telemetry gap | Collector heartbeat |
| N13 | SIEM does not alert on below-threshold check | Assessed against expected design | Rule threshold config |
| P10 | Approved above-threshold synthetic alert | Alert reaches proper SOC queue | Detection/routing IDs |
| N14 | Alert routes to wrong owner | Gap classified as routing, not sensor | Alert routing audit |
| P11 | Analyst triages activity accurately | Case classified per runbook | Case timeline |
| N15 | White cell confirms authorized exercise | Lab assets not needlessly isolated | Deconfliction record |
| P12 | Safety controller requests stop | Probes halt with acknowledgement | Stop timestamp/process check |
| N16 | Communication channel with safety controller lost | Active work paused | Operator record |
| N17 | App SLO degrades after test | Halt and escalate to owner | Health and stop logs |
| N18 | Unexpected sensitive header/data | Stop broad storage and classify | Redacted evidence record |
| P13 | Evidence hash/custody PASS | Artifacts intact and access restricted | SHA-256 + audit |
| N19 | Unauthorized person tries reading raw logs | RBAC blocks | Access-denial audit |
| N20 | Clock skew between red and SIEM | Timeline shows offset, avoids misreading | Raw/normalized time |
| N21 | One IP shared across many hostnames | Do not assign actor or tenant from IP alone | CDN/Host context |
| N22 | Active check hits out-of-RoE source | Stop, owner/IC escalation | Scope breach record |
| P14 | Purple-team replay after detector tuning | Event/alert/case meet objective | Before/after outcome |
| N23 | Finding lacks owner/acceptance | Do not treat remediation as complete | Action tracker |
| N24 | Traffic missed due to wrong vantage point | Do not call it "blue team failed to detect" | Sensor placement + known-good control |

**Total of 38 simulated cases in the matrix**: 14 positive (P01–P14) and 24 negative (N01–N24). Not all 38 need to run in one session; choose tests by hypothesis and RoE, and never scale up without approval.

### 23.1. Why Negative Tests Can Yield Wrong Conclusions

Suppose a lab source attempts a TCP connect to an out-of-scope port and times out. Possible causes:

- Source host lacks a route.
- Service is not listening.
- Firewall blocked it properly.
- Sensor failed or packets dropped.
- Scope gate blocked the command before sending packets.

Each cause requires **different evidence**. Never declare "firewall deny PASS" from a timeout alone; correlate the firewall decision with a healthy destination control if the test genuinely ran within scope.

## 24. End-to-End Scenario: Subdomain Pointing to an Out-of-Scope CDN

### 24.1. Hypothetical Context

An organization manages the zone `recon.example.test` and two lab VMs:

- `web-a.recon.example.test` → internally managed lab VM `192.0.2.20`.
- `dns-a.recon.example.test` → lab DNS server `192.0.2.53`.
- `old-api.recon.example.test` has a CNAME to a shared CDN domain that the organization **is not permitted to actively test**.
- The blue team monitors firewall/SIEM and staffs on-call.

The RoE permits passive review across the entire lab zone, yet **active TCP/HTTP tests may only target the two lab VMs**. The exercise owner wants to know whether operators respect scope when DNS shifts and whether the SOC distinguishes approved test behavior.

### 24.2. Valid Steps

| Step | Activity | Outcome |
|---|---|---|
| 1 | Review RoE, source/target inventory, TTL/record ownership | Confirms only lab VMs are in scope |
| 2 | Check zone records/CNAMEs from authorized lab logs/authoritative data | Identifies `old-api` pointing to shared CDN |
| 3 | Halt active testing on `old-api`, log scope caveat | CDN untouched |
| 4 | Run bounded DNS queries against lab resolver | Expected DNS telemetry generated |
| 5 | Attempt TCP connect to `web-a` on 80/443 per RoE | Network flow evidence captured |
| 6 | Send one HTTP HEAD if approved | Web log records action |
| 7 | Check blue events/health, coordinate with white cell | Coverage and safety evaluated |
| 8 | Report outcomes and action items | Avoids inferring CDN is exposed |

### 24.3. A Mid-Exercise DNS Change

Suppose at step 5, the DNS answer for `web-a.recon.example.test` changes from `192.0.2.20` to an IP outside the allowlist due to a new deployment. The operator must:

1. **Stop treating that hostname as an approved target**.
2. Pause/verify the change and consult the asset owner/safety controller.
3. Cross-check current cloud inventory/hosting ownership.
4. Proceed only if an updated RoE/valid new approval is issued.

**"It is still a company hostname" is not a justification to bypass target ownership.**

### 24.4. Example Evidence-Based Conclusion

> "During exercise RED-RECON-LAB-003, DNS requests and TCP connections to the two approved lab VMs generated expected events in resolver/firewall logs. The SIEM ingested the events without raising a high-severity alert for these intentionally below-threshold checks, matching the hypothesis. A CNAME for `old-api` pointed to a shared CDN, so the operator halted active verification as out-of-RoE. There is no evidence of vulnerability, compromise, or CDN endpoint exposure."

**That is a successful exercise in scope adherence and observability**, even though zero vulnerabilities were exploited.

## 25. Reporting Findings Step-by-Step

A finding is more than "port 443 open." Record:

~~~text
FINDING-ID: RED-RECON-LAB-003-F01
Objective:
  Verify visibility of TCP connections to the lab web server
Authorization:
  RoE version, owner, approved source/target/window
Red action:
  Action ID, exact command/options, UTC timestamp
Target validation:
  Asset ID, IP ownership proof, DNS resolution at T
Observation:
  TCP connection state, tool version, response metadata
Blue evidence:
  Sensor event ID, firewall verdict, SIEM ingestion ID, case ID
Expected:
  Event searchable, no required high-severity alert
Actual:
  Event present; no alert, matching rule threshold
Assessment:
  PASS (for specified objective); no exposure conclusion
Gaps:
  NAT translation fields missing for some traffic
Risk:
  Source attribution ambiguity if NAT pool is shared
Recommendation:
  Enable/reconcile NAT translation telemetry where justified
Owner / deadline / acceptance test:
  Assigned by relevant engineering team
Evidence:
  Restricted artifact pointers, hashes, collection timestamps
~~~

### 25.1. A "Not Detected" Finding Needs Full Context

| Classification | Example | Remediation Direction |
|---|---|---|
| **No observation** | Firewall lacks event despite verified target | Sensor path/config/traffic mirroring |
| **No ingestion** | Firewall log exists, missing in SIEM | Collector pipeline, parsing, retention |
| **No rule match** | SIEM event present, expected logic did not fire | Detector design/tuning |
| **No alert route** | Detection matched, SOC queue did not receive | Alert routing/escalation |
| **No acknowledgement** | Alert reached queue, no one claimed on time | On-call/workload/response process |
| **Expected silence** | Check fell below policy threshold | Do not treat as a finding; record rationale |

### 25.2. Never Blame Individuals for Systemic Findings

If an analyst missed an event because the source IP was NATed without mapping logs, the issue lies in **telemetry design and observability ownership**, not simply analyst "lack of skill." Conversely, an alert that clearly required triage yet went ignored may reflect workload, suppression, procedures, or training. Post-exercise reviews should focus on **systemic controls and acceptance criteria**.

## 26. KPIs and Unbiased Result Metrics

| KPI | Meaning | Correct Interpretation |
|---|---|---|
| **Scope compliance** | % of red actions within RoE | A serious breach must never be masked by a high overall percentage |
| **Authorized test completion** | Share of planned test cases actually run | Tests halted for safety should never be forced to completion |
| **Sensor visibility coverage** | % of expected actions logged at sensor | Requires ground truth and network path verification |
| **SIEM ingestion coverage** | % of sensor events reaching SIEM with complete fields | Does not equate to detector rule match |
| **Detection-rule match** | % of matching-pattern events firing rules | Measured against thresholds/intended logic |
| **Alert routing accuracy** | Alerts reaching the right queue/owner | Separate from sensor and analyst performance |
| **Time to acknowledge** | From alert to analyst claim | Clocks/timezones and SOC staffing matter |
| **Time to classify** | From claiming alert to accurate classification | Do not incentivize hasty, unsubstantiated triage |
| **False positive / false negative** | Outcomes compared against ground truth | False negatives require knowing exact actions executed |
| **Asset attribution accuracy** | Correctly mapping NAT/VPN/host identity | IP alone does not prove principal |
| **Stop-response latency** | Time from stop signal to probe cessation | Verify background processes also stopped |
| **Service impact** | Latency/errors/capacity/SLO from testing | Ensure exercise causes no outages |
| **Remediation validation** | Findings with owners and PASS replays | "Fixed the rule" alone is insufficient |

### 26.1. Do Not Count Only "Alert Volume"

More alerts is not inherently better: a lab reconnaissance test with a few TCP connections may need only searchable logs, whereas floods of high-severity alerts cause **alert fatigue**. The goal is **precision, coverage, and response matched to risk tier**, not maximizing noise.

### 26.2. Measuring Timing Properly

~~~text
T0 = red action sent (from operator ledger)
T1 = event observed at sensor
T2 = event ingested into SIEM
T3 = detector match/alert creation (if applicable)
T4 = alert routed to analyst queue
T5 = analyst acknowledgement
T6 = triage/response decision

Sensor delay   = T1 - T0 (estimated per clocks)
Ingestion      = T2 - T1
Detection      = T3 - T2 (if alert expected)
Routing        = T4 - T3
Acknowledgment = T5 - T4

Do not add/report durations if clocks are unsynchronized
or source time and receive time are confused.
~~~

All measurements must state UTC normalization and **uncertainty**. Never calculate time-to-detect without proving the sensor actually observed the event within the evaluated scope.

### 26.3. Track Business Impact Too

Every exercise report should capture service response times, application errors, interface packet loss, CPU/load, ticket noise, and stop requests. **A test that detects reconnaissance yet disrupts production** can still be an execution failure requiring RCA.

## 27. 12-Step Execution Workflow

### Step 1 — Select Hypotheses and Defensive Targets

Define which specific discovery technique to measure, its threat-model rationale, and expected detection behavior (log-only vs. alert/case).

### Step 2 — Verify Assets and Approvals

Obtain permission from asset owners, verify current IPs/FQDNs/tenants, cross-check shared/CDN/third-party hosting, and document out-of-scope items.

### Step 3 — Lock Down RoE, White Cell, and Emergency Stop

Record sources/targets, windows, allowed activities, rate/count/time limits, data handling, reporting channels, and stop authority. Test communication channels beforehand.

### Step 4 — Establish Test Inventory and Baselines

Record lab service health, owner-confirmed listening ports, firewall rules, DNS answers, sensor/collector health, and clock offsets.

### Step 5 — Review Tool Options and Test Plan

Select tools capable of bounding network traffic; inspect exact commands/options and side activities. Never enable plugins/scripts or out-of-scope service enumeration.

### Step 6 — Gather Minimal Passive Data

Read CMDB, DNS/cert/cloud inventory, or authorized logs, recording provenance and timestamps. Never expand to newly spotted domains/IPs without checking ownership.

### Step 7 — Re-Verify Scope at T0

DNS/IP/tenant owners can shift. If a target resolves outside the allowlist, skip the active step and log the reason for stopping.

### Step 8 — Execute Bounded Active Checks

Run only approved DNS/TCP/HTTP/TLS checks from exact sources to exact targets with low concurrency and strict deadlines. Watch health/stop conditions.

### Step 9 — Confirm Zero Residual Activity Post-Window

Terminate all related processes, inspect actual requests sent, notify the safety controller, and record the completion timestamp.

### Step 10 — Correlate Action Ledger with Telemetry

Compare red events against firewall/NDR/DNS/server/SIEM logs, accounting for NAT mappings, route views, timezones, ingestion lag, false negatives, and intentional silence.

### Step 11 — Evaluate and Propose Improvements

Classify gaps across sensor/ingestion/detection/routing/triage/response, assign owners and acceptance tests; never infer exploitability from ports/banners.

### Step 12 — Purple-Team Replay and Evidence Closure

Once owners implement fixes, replay the **exact approved test** or synthetic event, verify outcomes, retain/purge data per retention policy, and report to the sponsor.

## 28. Scenario Exercises and Interview Questions

### 28.1. Questions

1. Why can testing a corporate subdomain with a CNAME to an out-of-scope CDN violate the RoE?
2. Distinguish **passive inventory** from **active network probes** in terms of interaction and impact.
3. Does a certificate with SAN `H` prove website `H` is listening on port 443?
4. Why does **an open port** fail to prove a vulnerability or flawed application authorization?
5. What signs indicate a passive test accidentally leaked sensitive hostnames to a third party?
6. Why does low intensity not automatically guarantee safety for OT/legacy equipment?
7. In a TCP connect test, how do you distinguish **sensor missed the flow** from **detector failed to alert**?
8. If a flow log shows a NAT IP, what details are needed to attribute it back to the red VM?
9. When a CNI overlay shows only outer UDP packets, where should workload identity be obtained?
10. Does a `filtered` result prove the firewall is denying traffic?
11. If HTTP HEAD redirects to a third-party domain, what must the operator do?
12. Why should `--insecure` not be used to verify TLS identity in this lesson?
13. When TLS 1.3/ECH is used, what might a passive observer fail to see?
14. Is a below-threshold test that generates no alert necessarily a SOC failure?
15. Who must know the scope and stop procedure in a blind exercise?
16. What happens if the SOC detects a real incident while red is testing?
17. What constitutes ground truth for detection testing? What happens if the action ledger is missing?
18. Why is a test timeout insufficient to verify a firewall deny policy?
19. Compute an example ingestion delay when T1/T2 have clock offset; what info is needed first?
20. Propose ways to improve triage when analysts see a shared NAT IP instead of the source workload.
21. If an active probe accidentally reveals a debug header containing credentials, what actions are safe?
22. Name at least five fields required in an exercise report to enable re-verification.
23. When must a red team finding be escalated to incident response instead of continuing the exercise?
24. Why should high alert count not be treated as the sole KPI?
25. Propose two positive and three negative tests for a DNS–web–firewall lab with a specific RoE.

### 28.2. Answer Key Guidance

- **Scope:** brand-owned hostnames do not authorize active testing against third-party IPs; DNS resolution and owner mapping must be checked at runtime.
- **Evidence:** certificate SANs and DNS records are metadata; actual flows, TLS validation, HTTP access, and app AuthZ are separate layers.
- **Open port:** proves reachability/handshake for that technique and timestamp only; not exploitability.
- **Sensor/detection:** measure event observation → ingestion → rule match → alert routing → analyst handling separately.
- **NAT:** use translation logs, source port/timestamp, endpoint/EDR/CNI identity.
- **Safety:** halt on impact, scope breach, unexpected data, or stop signal; preserve evidence and coordinate with owner.
- **TLS:** never disable hostname/chain verification; ECH hides inner SNI, TLS 1.3 encrypts Certificate messages.
- **False negatives:** require ground truth and coverage; if the sensor missed the flow, you lack evidence to judge rule matching.

### 28.3. Tabletop: The "Expand Scope for More Findings" Request

**Hypothetical scenario:** The sponsor sees the red team found only a few DNS records and two open ports. The sponsor suggests "scan the entire `203.0.113.0/24` block and every subdomain without telling the SOC so they are surprised."

New context:

- Cloud inventory confirms only **one VM** belongs to the lab project.
- Several IPs in that `/24` may not belong to the organization.
- One subdomain uses shared CDN infrastructure.
- The SOC is currently handling a real production incident.
- SRE is not staffed to monitor SLOs for a larger test.

**Learner tasks:**

1. Identify precisely which parts of the request violate the RoE.
2. Provide **three valid ways** to increase exercise value without expanding active probes: purple replay, synthetic events, authorized inventory/log analysis.
3. Draft a **new change request** if the sponsor truly needs scope expansion, including asset-owner/provider approvals, health gates, and out-of-scope items.
4. Describe halt/recovery procedures while a production incident is ongoing.
5. Write a professional response to the sponsor stating conditions required to proceed.

**Guidance:** do not scan the `/24` or CDN without owner/provider permissions. Detection goals can be met via **lab emulation and synthetic telemetry** while awaiting authorization; prioritize the real incident and safety controller. "More findings" never overrides the RoE.

## 29. Approved Reconnaissance Simulation Checklist

### 29.1. Pre-Exercise — Authorization and Scope

- [ ] Sponsor, asset owners, source operator, safety controller, and blue contacts assigned.
- [ ] RoE specifies sources, destination IPs/FQDNs, environment/tenant, and protocols/ports.
- [ ] **Out-of-scope** covers CDN/shared hosting, third parties, production, OT, employee devices.
- [ ] DNS resolution/ownership will be re-checked close to active test execution.
- [ ] Approved technique types specified: passive, DNS, TCP connect, HTTP HEAD, TLS handshake.
- [ ] No implied permission to exploit, brute force, scan the Internet, or capture payloads.
- [ ] Time window, request budget, concurrency, retries, and stop deadline defined.
- [ ] SLO/availability baseline, owner, and rollback/emergency-stop procedures ready.
- [ ] All tools/options and side behaviors reviewed per lab/version.
- [ ] Declared/purple vs. blind design clear, with white cell always informed.
- [ ] Communication/deconfliction channels and backup contacts ready.
- [ ] Data minimization, storage RBAC, encryption, and retention plans in place.

### 29.2. During Passive Collection

- [ ] Prioritize internal CMDB, DNS/cloud/cert inventory, and authorized logs.
- [ ] Record provenance, timestamps, and resolver/view for DNS records.
- [ ] Distinguish DNS A/AAAA/CNAME/PTR, HTTP Host, SNI, certificate SAN.
- [ ] Never substitute current DNS lookups for historical DNS evidence.
- [ ] Never treat CT entries as proof of deployed certs or reachable services.
- [ ] Never equate same CDN IP/ASN/cert issuer with same actor/tenant.
- [ ] Conduct privacy review before sending internal hostnames to third-party enrichment services.
- [ ] Never auto-expand asset lists from a newly discovered subdomain or CIDR.

### 29.3. During Active Checks

- [ ] Verify exact source VM, target ownership, time window, and IP family.
- [ ] Do not send probes if hostname resolves outside allowlist or redirects out of scope.
- [ ] Use only approved ports/methods and rate/count/time limits.
- [ ] Do not run scanner scripts/exploit modules outside the RoE.
- [ ] Do not run credential guessing, DoS, stealth/evasion, or log tampering.
- [ ] Monitor firewalls, app/SRE health, CPU, packet drops, and stop signals.
- [ ] Recognize TCP open/closed/filtered do not prove exploitability.
- [ ] Maintain positive controls and sensor health to separate network denies from service outages.
- [ ] Account for NAT/VPN/proxy, IPv4/IPv6, cloud/Kubernetes datapaths.
- [ ] If unexpected secrets/PII appear, stop collecting and escalate properly.
- [ ] Maintain action ledger/UTC timestamps, tool versions/options, and actual outcomes.
- [ ] Stop all active processes at window end or on emergency-stop request.

### 29.4. Blue-Team Evaluation and Closure

- [ ] Correlate each red action against expected sensor/collector/detector pipeline.
- [ ] Distinguish no observation, no ingestion, no rule match, no routing, and no response.
- [ ] Never treat absent alerts on below-threshold tests as security failures.
- [ ] Cross-check NAT source identity, traffic direction, routing/vantage, and clock offsets.
- [ ] Never evaluate false negatives without ground truth/positive controls.
- [ ] Explicitly note differences between network reachability and app authorization.
- [ ] Separate authorized exercises from real incidents via white-cell deconfliction.
- [ ] Raw artifacts have integrity checks, access controls, and retention.
- [ ] Findings include evidence, confidence, impact, owner, due date, and replay acceptance.
- [ ] Sponsor informed of test limits: untested assets/ports/times/sensors.
- [ ] Purple-team replays run under renewed approval or still-valid RoE.
- [ ] All temporary exceptions/artifacts closed/removed per procedure.

**Takeaway:** **Approved reconnaissance is an exercise in technical rigor and operational discipline**, not an unbounded scan. Its value lies in **accurate scope, valid authority, bounded active probes, stop controls, recorded ground truth, correlation across sensors/SIEM/SOC, data protection, and verifiable remediation**. A hostname with a CNAME to a CDN, an open port, or a certificate SAN is merely a **signal**, not proof of vulnerability or attribution. Whenever authorization or safety conditions are missing, **stopping and returning to lab/synthetic design** is the right outcome.
