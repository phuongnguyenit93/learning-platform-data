# Firewall logging: recording, interpreting, and leveraging firewall logs

**Firewall logging** is the process of recording events processed or observed by a firewall: permitted traffic, denied traffic, session states, threat alerts, configuration changes, and operational errors. This data helps answer: **"Which source contacted which destination, using what protocol and port, at what time, matching which rule, what did the firewall do, and how reliable is that evidence?"**

In the **Firewall** chapter of the **SECURITY_NETWORK_SECURITY** module, logging connects network policy to effectiveness verification, traffic analysis, threat modeling, intrusion monitoring, and incident response. Even with segmentation, firewalls, VPNs, IDS/IPS, NAC, DNS, Wi-Fi, and cloud controls, administrators struggle to operate securely without knowing which flows are allowed, which are blocked, and why.

This lesson covers designing logs, reading fields accurately, understanding how logs interact with NAT and connection tracking, centralized collection, anomaly detection, data protection, and network-control verification. **A firewall log is a fact recorded by one observation point; it does not by itself verify user identity or prove an attack succeeded.**

## 1. What problems does firewall logging solve?

Common objectives:

| Purpose | Question to answer | Example |
|---|---|---|
| Policy verification | Does a rule actually block or permit the intended flow? | Guest → DB TCP/5432 is denied |
| Troubleshooting | Did the connection fail at the firewall, routing, server, or app? | VPN user cannot reach internal HTTPS |
| Anomaly detection | Is a source probing many targets/ports or spiking traffic? | Denies from one host to multiple admin ports |
| Investigation | Where did a host suspected of malware infection communicate? | Correlate host flows with DNS and EDR |
| Auditing | Who changed a rule, when, and what was added/removed? | TCP/22 opened outside maintenance window |
| ACL optimization | Does a rule get hits, overlap, or span too broadly? | Unowned allow-any rule |
| Operational health | Is the appliance emitting logs and is the collector healthy? | Full buffer or failed syslog delivery |

**Having logs does not mean the firewall is enforcing policy everywhere.** A deny log shows the device rejected the recorded packet/session at that point; alternate paths or systems outside the firewall's scope may still exist.

### 1.1. Distinguishing firewall logs from other logs

- **Firewall traffic logs:** record flows and allow/deny verdicts or session states.
- **Firewall threat/IPS logs:** record signature/behavioral evaluations, alert levels, and security actions.
- **Flow logs:** describe source, destination, protocol, bytes, packets, and status at the collection scope; not always tied to dedicated firewall rules.
- **Packet captures (PCAP):** contain raw packets/frames at the capture point, offering deeper detail alongside higher volume and privacy risk.
- **Proxy/application logs:** can record HTTP requests, response codes, accounts, app functions, and post-TLS-termination details.
- **Identity/VPN/DNS logs:** supply users, VPN sessions, and queried domains, complementing rather than replacing firewall logs.

For example, **TCP/443 allow** does not mean the API returned HTTP 200 or the caller was authorized. The firewall may permit the connection to a reverse proxy, while the proxy or app handles TLS, accounts, and permissions.

## 2. Event groups firewalls commonly log

| Group | Potential data fields | Meaning |
|---|---|---|
| Traffic/session | 5-tuple, action, rule, bytes, duration, session ID | Connection flow and matched policy |
| Deny/drop/reject | Discarded packet/flow, policy, reason | Segmentation verification, unauthorized access detection |
| Threat/IPS | Signature, category, severity, alert/block/reset | Suspicious behavior or content analysis |
| Application/URL filtering | Identified app, domain, URL category, verdict | Layer 7 rules where supported by the device |
| NAT/translation | Pre-/post-NAT IP and port, translation ID | Attribution across translated networks |
| VPN/authentication | Login, tunnel start/end, user/device, result | Binding tunnel addresses to identity |
| Configuration/audit | Actor, rule change, commit, version | Investigating control-plane changes |
| System/health | HA failover, reboot, resource usage, logging errors | Assessing log completeness |
| DNS/security service | Domain name and filter verdict if available | Adding context to access flows |

Not every firewall produces all log types. Some log only **deny** events, some log **allow** at session end, and some log only selected critical rules. Always verify the **exact logging settings enabled** before drawing conclusions from the presence or absence of events.

### 2.1. Action vs. severity

**Action** describes what the firewall actually did, such as:

- **allow/accept:** permits traffic across the enforcement point per policy.
- **deny/drop:** refuses traffic, often without replying to the source.
- **reject/reset:** refuses and sends an error reply or TCP reset if configured/supported.
- **alert:** records a suspicion without necessarily blocking.
- **block/quarantine:** prevents or isolates traffic when IPS/NAC features support it.

**Severity** reflects how the vendor or analytics engine rates the event. A high-severity threat with action **alert** may not have been blocked; a deny from a default policy may simply be routine operational noise.

### 2.2. When events are logged in the connection lifecycle

~~~text
Client              Stateful firewall               Server
  |---- TCP SYN ---------->|                             |
  |                       |  match policy, create state |
  |                       |  session start log?        |
  |                       |---- SYN ------------------->|
  |<---------------------- SYN-ACK ----------------------|
  |---- ACK / data -------->|--------------------------->|
  |                       |  bytes, packets, duration  |
  |                       |  session end log?          |
~~~

A firewall may log at **start**, **end**, both, or only on anomalies. If it logs only at session end, an entry may appear minutes or hours after the connection began. If a session ends abruptly from power loss or failover, end logs may be missing depending on the device.

Never treat traffic log record counts as packet counts. One session can exchange millions of packets yet generate one summary log; conversely, some devices log repeated individual deny packets.

## 3. Essential fields when reading firewall logs

| Field | Example | Interpretation |
|---|---|---|
| `event_time` | `2026-11-28T05:00:00Z` | When the event occurred per source; requires timezone |
| `device_id` | `fw-internal-01` | Device or instance emitting the event |
| `event_type` | `traffic_end` | Lifecycle stage or event category |
| `source_ip` | `10.20.50.27` | Source IP observed at logging point |
| `source_port` | `52314` | TCP/UDP source port |
| `destination_ip` | `10.20.30.15` | Destination IP observed at logging point |
| `destination_port` | `5432` | TCP/UDP destination port |
| `protocol` | `tcp` | Transport protocol |
| `source_zone` | `guest` | Configured source zone |
| `destination_zone` | `data` | Configured destination zone |
| `direction/interface` | `ingress / vlan50` | Direction and interface per device conventions |
| `action` | `deny` | Final verdict or event action |
| `rule_id` | `GUEST-DATA-DENY` | Matched rule |
| `session_id` | `s-12345` | Identifier linking session logs if supported |
| `bytes/packets` | `240 / 4` | Counters, possibly unidirectional or bidirectional |
| `duration` | `350ms` | Session length when tracked |
| `reason` | `policy-deny` | Device-reported cause |
| `nat fields` | `translated_ip/port` | Pre-/post-NAT mappings if logged |
| `identity` | `vpn-user-123` | Identity enriched from integrated sources |

The **5-tuple** is (source IP, source port, destination IP, destination port, protocol). For TCP/UDP, the two ports are distinct fields; the client's **source port 52314** is not the DB's service port 5432. ICMP/ICMPv6 lack TCP/UDP ports and typically need ICMP type/code instead.

### 3.1. Normalized firewall event example

The data below is **illustrative**, not a log from a live system or a mandatory vendor schema.

~~~json
{
  "event_time": "2026-11-28T05:00:00Z",
  "ingest_time": "2026-11-28T05:00:01Z",
  "event_type": "traffic",
  "device_id": "fw-internal-01",
  "source": {
    "ip": "10.20.50.27",
    "port": 52314,
    "zone": "guest"
  },
  "destination": {
    "ip": "10.20.30.15",
    "port": 5432,
    "zone": "data"
  },
  "network": {
    "transport": "tcp",
    "direction": "ingress"
  },
  "rule": {
    "id": "GUEST-DATA-DENY",
    "version": "2026-11-27"
  },
  "event": {
    "action": "deny",
    "reason": "policy-deny",
    "severity": "informational"
  }
}
~~~

Accurate reading: at **fw-internal-01**, TCP traffic from Guest `10.20.50.27:52314` to Data `10.20.30.15:5432` was **denied** by rule. This is insufficient to conclude the source is an attacker, the target is compromised, or no alternate access path exists.

**Normalization must never discard raw context.** Vendor-specific field names, NAT tuples, rule UUIDs, threat metadata, or session termination reasons can be critical during investigations. Retain original events or reliable references to them.

### 3.2. Source IP is not identity

- DHCP can reassign an IP to another host.
- NAT/proxies let multiple users share one IP.
- VPNs assign dynamic per-session IPs that change on each reconnect.
- Pods/VMs/cloud workloads get replaced and receive new IPs.
- MAC addresses can be spoofed or randomized.

To tie events to people or devices, correlate **DHCP leases, VPN sessions, 802.1X/RADIUS/NAC, AP associations, EDR/host inventories, cloud identities, or app logs** for the exact time window. Never infer human identity from source IP alone.

## 4. Stateful connection tracking and its meaning in logs

A **stateful firewall** tracks session state: once a new connection is permitted, valid replies pass via the session table. Devices may emit **session summary** logs rather than per-packet records.

~~~text
App 10.20.20.21:52011 ---> DB 10.20.30.15:5432   TCP SYN
DB  10.20.30.15:5432 ---> App 10.20.20.21:52011  TCP SYN-ACK

Example session summary:
session_id=abc123 src=10.20.20.21 sport=52011
dst=10.20.30.15 dport=5432 proto=tcp
rule=APP-DB-ALLOW action=allow
bytes_client_to_server=1200 bytes_server_to_client=5200
duration_ms=1800 end_reason=tcp-fin
~~~

An **allow** session log does not prove the DB permitted the user's queries. It reflects only the firewall's handling of the flow within its observation scope.

**Stateless ACLs** evaluate individual packets; return traffic may match a separate rule. Investigating return traffic requires checking direction fields, reversed source/destination, NAT, and ephemeral ports. An ICMP error packet can relate to an earlier TCP/UDP flow, still requiring correlation of protocol/type/code.

### 4.1. Distinguishing start logs from end logs

| Indicator | Start log | End log |
|---|---|---|
| Timing | Near connection initiation/attempt | At close, timeout, or session termination |
| Bytes/duration | Typically incomplete or absent | Usually complete if device supports it |
| Conclusion | Initial policy decision occurred | Summarizes observed traffic volume |
| Limitations | Does not confirm handshake or app succeeded | May be missing on abrupt drops, sampling, or logging errors |

Consequently, searching a narrow **1-minute `event_time` window** may miss sessions that began then if `event_time` reflects session completion hours later.

## 5. How NAT, proxies, and load balancers change log reading

Consider the path:

~~~text
Internet client 198.51.100.24:51234
          |
          v
Public VIP 203.0.113.10:443
          |
      DNAT / proxy
          |
          v
Backend 10.20.20.10:8443
~~~

Depending on the firewall, logs may record **pre-NAT**, **post-NAT**, or both address/port pairs. With SNAT, the source IP seen by the backend also differs from the client's.

| Vantage point | Source | Destination |
|---|---|---|
| Pre-DNAT | 198.51.100.24:51234 | 203.0.113.10:443 |
| Post-DNAT, pre-SNAT | 198.51.100.24:51234 | 10.20.20.10:8443 |
| Post-SNAT if any | Translated IP/port | Actual backend |
| Behind reverse proxy | Proxy's new IP/port | Backend per proxy upstream |

Ranges **198.51.100.0/24** and **203.0.113.0/24** are reserved for documentation, not live endpoints. Crucially, firewall logs must be read according to the **product's NAT/filter order and logging stage**; no single default order applies across all platforms.

When multiple clients share a public IP, accurate attribution often needs **precise timestamps, source ports, and NAT translation/session IDs**. Public IP alone cannot identify an individual.

### 5.1. Hostnames do not always appear in firewall logs

DNS can map one hostname to many IPs or a CDN; many hostnames can share one VIP, reverse proxy, or load balancer. An L3/L4 firewall seeing only IP/port usually cannot determine **the domain or URL** accessed.

When service names are needed, correlate resolver logs, DNS responses, proxy logs, or TLS termination logs within authorized scope. TLS SNI may appear, though it is not always readable—especially when privacy extensions such as ECH are deployed.

## 6. Logging pipeline: from firewall to SIEM

A central logging system typically ingests events from perimeter firewalls, internal firewalls, host firewalls, cloud policies, and related systems.

~~~mermaid
flowchart TD
    E[Edge firewall] --> C[Log collector]
    I[Internal firewall] --> C
    H[Host/Cloud firewall] --> C
    C --> P[Parse + normalize + enrich]
    P --> S[(Storage / index)]
    S --> SIEM[SIEM query + correlation]
    SIEM --> SOC[Alerts / investigation]
    S --> A[Retention / archive / audit]
~~~

### 6.1. Pipeline design steps

1. **Emit:** verify which traffic, deny, threat, audit, and health logs each firewall produces. Confirm implicit deny and session-end logging are enabled as needed.
2. **Transport:** ship logs via syslog, agents, APIs, or cloud event streams per platform support; restrict authorized senders and encrypt in transit when needed.
3. **Buffer and retry:** handle collector outages, network interruptions, full queues, and backpressure; alert on dropped logs.
4. **Parse:** extract timestamp, IP, port, zone, action, session, and rule ID matching the exact firmware/version format.
5. **Normalize:** map to common fields for cross-vendor queries while preserving original events.
6. **Enrich:** attach asset owner, classification, IP-to-host mappings, or identity valid **at the event's timestamp**.
7. **Store/index:** retain and index with access controls, retention policies, and recoverability.
8. **Correlate/alert:** link events across flows, assets, or time windows to surface investigable behaviors.
9. **Audit pipeline:** monitor ingestion lag, parser errors, silent sources, and log access.

**Successful delivery does not mean logs are searchable in the SIEM.** Test end-to-end from a known event to a queryable record across ingest, parsing, enrichment, indexing, and retention.

### 6.2. Syslog, JSON, CEF, and vendor formats

Syslog is widely used for network devices; messages may include **timestamp, hostname, facility, severity**, and vendor-defined payloads. Other platforms emit **CEF, LEEF, JSON**, or proprietary formats.

- Plain syslog over **UDP** can drop packets during congestion with no end-to-end acknowledgment.
- **TCP** provides connection-oriented delivery, yet cannot prevent log loss if queues overflow, services crash, or logs fail to flush to storage.
- Proper **TLS** protects logs in transit between hops, without replacing authorization after the collector receives them.
- **Syslog severity** is a sender-assigned log level, **not equivalent** to IPS threat severity.
- Parsers can break on firmware/format upgrades; validate schemas and retain raw events on parse failures.

### 6.3. Logging quality metrics

| Metric | Meaning | Action when abnormal |
|---|---|---|
| Devices reporting | Share of firewalls shipping logs as expected | Check agents, network paths, logging config |
| EPS (events/second) | Event volume by source/type | Investigate spikes; classify traffic changes |
| Ingest latency | Delay from event time to ingest time | Check buffers, queues, indexing lag |
| Parse failures | Events failing schema recognition | Fix parsers or update format definitions |
| Dropped/buffered events | Potential log loss | Scale pipeline, alert, review sampling |
| Missing fields | Blank rule ID, action, or 5-tuple | Check source settings and field mappings |
| Time drift | Clocks out of sync across sources | Verify NTP and timezone settings |
| Storage/retention | Insufficient capacity or retention window | Balance policy, access, and cost |
| Coverage | Share of zones/flows with usable logs | Audit blind spots on network diagrams |

If logging uses **sampling or aggregation**, never treat record counts as total connection counts. Statistical adjustments may be applied only if the sampling algorithm is thoroughly understood.

## 7. Timestamps and building an investigative timeline

Typically at least four timestamps exist:

- **Event time:** when the device reports the event occurred.
- **Session start/end:** boundaries of the session when present in the format.
- **Ingest time:** when the collector received the record.
- **Index time:** when the record became searchable.

Normalize pipeline timestamps to **UTC** while retaining original offsets if available. For instance, **2026-11-28T05:00:00Z** equals **12:00 on 2026-11-28 at UTC+7**. Never store bare strings like "12:00" without timezone context.

### 7.1. Why clock skew causes false conclusions

Suppose the firewall logs a connection at 10:00 while a VPN gateway running 6 minutes fast logs login at 10:06, even though VPN auth occurred right before the connection. Without adjusting timestamps, a report might claim the user connected before authenticating.

Monitor NTP/time sync, document **known clock offsets**, distinguish event time from ingest time, and assign **confidence levels** to each source when reconstructing timelines.

### 7.2. Session logs can arrive late

For a 2-hour connection, a session-end log is emitted only when it closes. Querying the SIEM solely around the connection start window will miss the log if `event_time` reflects closure. Distinguish session-start vs. session-end fields, search windows, and ingestion delays.

## 8. Reading a deny event in six steps

Hypothetical record:

~~~text
time=2026-11-28T05:00:00Z device=fw-segmentation-01
src=10.20.50.27 sport=52314 src_zone=guest
dst=10.20.30.15 dport=5432 dst_zone=database
proto=tcp action=deny rule=GUEST-TO-DATA-DENY
type=traffic direction=ingress
~~~

**Step 1 — Check source:** which device emitted the event; does it sit on the Guest → DB path? Was logging confirmed operational at that time?

**Step 2 — Read 5-tuple:** guest `10.20.50.27:52314` to `10.20.30.15:5432` over TCP. Port 5432 is commonly PostgreSQL, though it does not prove PostgreSQL is actually running there.

**Step 3 — Read action:** **deny** is the firewall's decision; it does not automatically imply a threat alert. Exact drop/reject/reset behavior depends on vendor and rule.

**Step 4 — Cross-check policy:** verify `GUEST-TO-DATA-DENY`, zones, config version, rule priority, and NAT tuples at that timestamp.

**Step 5 — Gather context:** which device held that guest IP then? Was it legitimate software, an approved scanner, misconfiguration, or suspicious probing? Were other targets/ports denied too?

**Step 6 — Draw a bounded conclusion:** "The firewall recorded and denied TCP traffic from guest → DB per policy X." Proving malicious intent or compromise requires corroborating evidence from endpoints, VPN/NAC, DNS, and applications.

### 8.1. Reading an allow event within proper bounds

~~~text
time=2026-11-28T05:05:00Z device=fw-segmentation-01
src=10.20.20.21 sport=52011 src_zone=app
dst=10.20.30.15 dport=5432 dst_zone=data
proto=tcp action=allow rule=APP-DB-ALLOW
session_id=abc123
~~~

You can conclude the firewall **allowed the App → DB flow** per policy at observation time. From this alone, you cannot conclude:

- That the TCP handshake succeeded, if it is a session-start event.
- That every other firewall/host along the path also allowed it.
- That the DB accepted credentials and queries.
- That the session is benign or the App host is uncompromised.

Verify business behavior by combining DB, application, connection outcome, and access logs.

## 9. Rule logging and verifying network segmentation

A flow matrix defines "correct" before searching logs:

| Source | Destination | Traffic | Expected | Evidence to correlate |
|---|---|---|---|---|
| Staff | Internal web | TCP/443 | Allow | Firewall log + web log |
| App | DB | TCP/5432 | Allow | Session log + DB audit |
| Guest | DB | TCP/5432 | Deny | Firewall deny at Guest/Data boundary |
| Internet | Admin SSH | TCP/22 | Deny | Edge firewall / host log |
| Admin VPN | Jump host | TCP/22 | Role-based allow | VPN session + firewall + SSH auth |
| App | Internal DNS resolver | UDP/53, TCP/53 | Allow per dependency | Firewall + DNS resolver log |
| Unlisted host | Sensitive service | Out-of-policy flow | Deny | Distributed/host firewall log |

Seeing **allow** never proves the entire system is healthy. Flow A can pass firewall A and fail at firewall B, or complete network setup and receive HTTP 403/401 from the application.

### 9.1. Distinguishing rule hits from inactive rules

A rule with zero logs over a week is not automatically obsolete:

- Traffic may occur only during periodic backups or failover.
- Allow logging might be disabled on that rule.
- Long-lived sessions have not yet emitted end logs.
- An earlier rule shadows it (rule shadowing).
- Path changes or NAT altered which rule matches.
- Sampling or pipeline loss dropped events.

Review with business owners and data-flow diagrams before deleting rules. Conversely, a rule with **hits** is not guaranteed necessary, as hits may reflect misconfigured or anomalous traffic.

### 9.2. Ordered ACLs and shadowed rules

Example on a **first-match** firewall:

~~~text
10 ALLOW ANY          -> DB TCP/5432
20 DENY  GUEST_SUBNET -> DB TCP/5432
~~~

Guest traffic matches rule 10 and is allowed before rule 20 runs. **An allow log citing rule ID 10** is direct evidence of an overly broad policy. On certain cloud/Kubernetes platforms, rule precedence differs; verify product semantics rather than assuming first-match mechanically.

## 10. Using firewall logs to detect anomalies

Firewall logs support detection when combined with **asset context, operational baselines, authorized exclusions, and identity sources**.

| Signal | Potentially related scenario | How to avoid false conclusions |
|---|---|---|
| One source hits many destination ports | Port scan or misbehaving app | Check authorized scanner inventory and schedules |
| One source hits one port across many targets | Service discovery or reconnaissance | Check source identity/owner |
| Sudden spike in denies to Management | Unauthorized attempts or routing change | Cross-check VPN, NAC, deployments |
| App calls unfamiliar external DB | Misconfiguration or compromised host | Verify business changes and IAM |
| Outbound surge to unfamiliar target | Backup, batch job, or unusual transfer | Compare bytes, schedules, DNS, apps |
| Unusually long session / high bytes | Long-lived service or suspected exfiltration | Compare baselines, app logs, host telemetry |
| Threat alert paired with allow | IDS-only alerting or non-inline mode | Check exact action and signature |
| New traffic after rule change | Valid rollout or mis-scoped policy | Verify actor, ticket, diff, scope |

### 10.1. Correlating port scan patterns

A conceptual detector might search for:

~~~text
Same source identity/IP within a 5-minute window:
  multiple distinct destination ports denied on a host
  exceeding the zone/endpoint-type baseline
  and outside authorized scanner scope
=> Raise alert for investigation
~~~

No single port count or window fits every enterprise. Software dev networks, corporate offices, and OT environments differ sharply. Tune rules to baselines, asset criticality, maintenance calendars, and measured false positives.

### 10.2. Useful dashboards

- Allow/deny counts by zone, rule, firewall, and time.
- Top deny-generating sources enriched with inventory/role when verified.
- Sensitive targets receiving blocked attempts and targeted destination ports.
- Broad rules seeing traffic, long-unhit rules, and recently modified rules.
- Egress shifts by application, DNS name, and destination category.
- IPS alerts broken down by actual action taken.
- Log loss, parse errors, ingest lag, and silent appliances.

**Rising denies are not always bad.** A well-placed rule may simply be blocking noisy retries or Internet scans. Identify what generates the denies and whether authorized business flows are impacted.

## 11. Blind spots in firewall logs

A firewall logs only traffic **traversing or processed by it**. This is a fundamental constraint of any investigation.

| Flow or event | Fully visible to perimeter firewall? | Supplemental log sources |
|---|---|---|
| Internet → public website | Usually yes if inline | Reverse proxy, WAF, app |
| App VLAN → DB VLAN via internal firewall | Internal firewall sees if forced inline | DB, L3 gateway, flow logs |
| Two hosts in same VLAN communicating directly | Usually misses perimeter firewall | Host firewall, EDR, switch telemetry |
| Pod → pod on same node | Depends on datapath architecture | CNI/NetworkPolicy flow logs |
| VPN user → internal asset | Depends on tunnel/decryption point | VPN identity, post-VPN firewall |
| Cloud security group modification | Not data-plane traffic | Cloud audit/IAM logs |
| Private peering bypassing firewall | Perimeter firewall misses it | VPC/VNet flow logs at right points |
| Un-decrypted TLS | Typically metadata only | TLS termination / app logs |

### 11.1. Encryption and visibility

With TLS, mTLS, IPsec VPN, or MACsec, devices without decryption keys or not positioned at termination points cannot read **plaintext payloads**. They can still log metadata such as IP, port, time, byte counts, and certain handshake attributes depending on protocol.

Never assume firewall logs contain HTTP URLs, bodies, or usernames from TCP/443 alone. If TLS inspection is used, define decryption scope, certificate governance, access limits, and privacy rules. **TLS protects content, not network availability**; firewalls still observe and can block congested or unauthorized encrypted flows.

### 11.2. IPv6, NAT, Wi-Fi, and alternate paths

IPv4 rules/logs do not cover IPv6. A guest SSID may traverse different NAT or firewalls than staff. VPN IPs get reassigned across sessions over time. Peering links, overlays, load balancers, and service meshes route traffic across different checkpoints.

Every report should state its **observation points** and coverage limits; never claim network-wide visibility without verifying topology.

## 12. Combining firewall logs with other telemetry

### 12.1. IDS/IPS

IDS detects and alerts via signatures/behavior within sensor visibility. IPS can block when inline or via enforcement hooks. When a firewall allow log coincides with an IPS alert:

1. Check alert severity and signature.
2. Check whether **IPS action** was alert, drop, reset, or something else.
3. Match 5-tuple, session ID, and timestamp.
4. Confirm whether the endpoint/app observed the corresponding effect.
5. Never infer solely from a "critical" label that all traffic was blocked.

### 12.2. DNS

DNS resolver logs link domain names to returned answers; firewall logs show traffic to IPs/ports. A DNS query does not prove the client opened TCP to the returned IP; multiple domains can share CDN IPs, and DNS caching skews timing. With DoH/DoT, DNS visibility shifts; L3/L4 firewalls may see only HTTPS/TLS to resolvers.

### 12.3. VPN, NAC, and Wi-Fi

When investigating VPN or Wi-Fi IPs, use authentication logs, VPN sessions, DHCP, 802.1X/RADIUS, AP associations, and device inventories to map devices/identities **at the event's timestamp**. MAC addresses can change and IPs are reused; never bind a person permanently to an IP.

### 12.4. Cloud and Kubernetes

Cloud flow logs report ACCEPT/REJECT per observation point and rule type, without guaranteeing app success. Supplement with firewall policy logs, cloud audits, VPC/VNet telemetry, load balancer, host, workload, and database logs.

Kubernetes NetworkPolicy depends on CNI enforcement; a policy existing in the API server does not guarantee traffic is blocked. Collect logs from CNI datapaths, service meshes, or nodes. Control-plane audit logs show who changed labels, policies, or network configs.

## 13. Security and privacy of firewall logs

Logs can expose network topology, private IPs, accounts, access patterns, hostnames, and occasionally app-related content. Protect logs as sensitive assets.

**Core principles:**

1. **Least privilege:** separate viewing, exporting, retention edits, and deletion by role; ideally separate firewall admin rights from log deletion rights.
2. **Source authentication:** collectors accept logs only from trusted firewalls/agents; record device ID and ingestion path.
3. **Transport protection:** prefer authenticated/encrypted transport where appropriate; plain UDP syslog risks loss and spoofing on untrusted links.
4. **Storage security:** encrypt at rest, manage keys, maintain backups, and restrict access.
5. **Integrity:** audit all edits/deletions and consider tamper-evident retention where required.
6. **Data minimization:** keep secrets, tokens, request bodies, and PII-laden URLs out of unnecessary fields.
7. **Defined retention:** retain per operational, investigative, and compliance needs, with secure disposal.
8. **Pipeline monitoring:** alert on disconnected collectors, full queues, parse errors, and clock drift.
9. **Query auditing:** log who searches and exports sensitive records.
10. **Recoverability:** test restoring and querying historical logs across defined retention windows.

### 13.1. Balancing logging detail and performance

Per-packet logging on high-throughput links consumes storage, bandwidth, and firewall CPU. Practical options:

- Log **denies at sensitive boundaries** and critical rules.
- Log **session summaries** for key allow flows.
- Log **threat/IPS** and **config audits** thoroughly within system capacity.
- Use sampling/aggregation for performance when needed, documenting statistical limits clearly.
- Tier storage (hot/warm/archive) by query needs.
- Size for peak EPS, buffering/retries, and acceptable loss limits.

**There is no universal optimal config.** Choose based on empirical data, system sensitivity, and operational needs—especially ahead of DDoS events or topology changes.

## 14. Workflow for investigating a blocked connection

Example question: **"Between 09:00 and 09:20, why couldn't App A reach DB B on TCP/5432?"**

### Step 1 — Define the exact subject

Record source host/IP, destination host/IP, protocol/port, time window, timezone, zones, and reporter. If the app used a hostname, capture the DNS answer resolved at failure time.

### Step 2 — Map the path

Trace switches, VLANs, routers, firewalls, VPNs, NAT, load balancers, cloud policies, and host firewalls. Specifically, if both hosts share a subnet, an inter-VLAN firewall will not see the traffic.

### Step 3 — Query traffic logs at the right point

Filter by 5-tuple, timestamp, rule ID/action, and session/NAT ID; widen the time window for delayed end logs or ingest lag. If no event appears, verify logging is enabled, event types, routing path, pipeline health, and clocks before concluding no traffic occurred.

### Step 4 — Inspect responses

If TCP SYN occurs without SYN-ACK or with resets, check counters, authorized packet captures, return routes, state tables, and host listeners. Not every firewall log captures all TCP flags.

### Step 5 — Check application and identity

If the firewall logs allow while the DB logs authentication failure, focus on credentials, TLS, DB authorization, or app config rather than widening ACLs.

### Step 6 — Document conclusions

Separate **confirmed**, **hypothesis**, and **unknown**; attach timestamps, log sources, rule/versions, impacts, owners, proposed changes, and verification steps. Never open **Any → Any** in production just "to see if it works."

### Step 7 — Verify after remediation

After applying an approved change, retest both allowed and blocked flows from proper sources, check logs, and verify business health. Update runbooks or detection rules if missing logs or bad parsers hid the cause.

## 15. Safe observation commands in managed environments

The following commands **read state or logs only**. They do not enable logging and do not guarantee events if logging is unconfigured.

### 15.1. Linux

~~~bash
# List active ruleset if firewall uses nftables
sudo nft list ruleset

# Read recent kernel events recorded by journald (if any)
sudo journalctl -k --since "30 minutes ago"

# If using UFW, view status and policies
sudo ufw status verbose

# Check time synchronization status
timedatectl status
~~~

**Note:** `nftables` logs only events configured via log/trace rules; some systems use NFLOG/ulogd, syslog files, or dedicated agents. Absence of logs in journald does not prove absence of traffic.

### 15.2. Windows PowerShell

~~~powershell
# Firewall profile status and logging settings
Get-NetFirewallProfile |
  Select-Object Name, Enabled, LogFileName, LogAllowed, LogBlocked

# List a subset of existing rules
Get-NetFirewallRule |
  Select-Object -First 20 DisplayName, Direction, Action, Enabled

# Read sample Windows Filtering Platform events if auditing is enabled
Get-WinEvent -FilterHashtable @{
  LogName = 'Security'
  Id = 5152, 5156, 5157
} -MaxEvents 20
~~~

Windows Filtering Platform audit events and **pfirewall.log** (if enabled) differ in format and detail. Security log read permissions and audit policies determine whether events are captured.

### 15.3. Cloud

Use authorized organizational logging services and query tools to inspect **firewall logs, VPC/VNet flow logs, load balancer logs, and cloud audit logs**. Before querying, verify account/project, region, scope, time range, retention, and data-protection rules.

## 16. Practice scenarios with answers

### Scenario A — Repeated denies from a Guest host

SIEM shows 20 deny events from `10.20.50.27` to `10.20.30.15:5432` over five minutes under rule `GUEST-DATA-DENY`.

**Question:** Does this prove the DB was successfully compromised?

**Hint:** No. These events show the firewall at that checkpoint denied the recorded attempts. Verify who held that source IP at that time, whether an authorized scanner ran, whether alternate paths exist, and whether DB/endpoint/IDS logs show anything else.

### Scenario B — Firewall allows, application reports authentication failed

An event shows App → DB TCP/5432 **allow**, while the app logs a login failure.

**Question:** Should a broader allow rule be added?

**Hint:** No justification. Check DB auth, credentials, TLS, account privileges, hops downstream of the firewall, and app logs. L3/L4 allow does not authorize the caller inside the DB.

### Scenario C — Multiple users behind one NAT IP

The firewall sees public IP `198.51.100.24`. A suspicious session occurred while multiple users shared NAT.

**Question:** Can you attribute accountability by IP alone?

**Hint:** Insufficient. You need source port, timezone-aware timestamps, NAT mappings, VPN/proxy/user session logs, and accurate correlation. One public IP can represent many hosts.

### Scenario D — No deny events yet connection fails

The application cannot reach the server; SIEM shows zero denies.

**Question:** Can you conclude the firewall allowed it?

**Hint:** Not yet. Packets might bypass that firewall, implicit deny might not log, logs might be dropped/sampled, parsers might fail, clocks might be skewed, or a host firewall might block it. Verify topology and pipeline first.

### Scenario E — Only session-end logs appear

Logs show a 15-minute session with bidirectional bytes, with no start log.

**Question:** Were logs lost?

**Hint:** Not necessarily. The device may be configured to log only at session end. Check logging mode, start/end timestamps, pipeline health, and HA failover before assuming data loss.

### Scenario F — Port scan alert from inventory scanner

One source probes multiple ports on hosts, yet inventory confirms it is an approved scanner running a scheduled job.

**Question:** Should all alerts from that scanner be suppressed?

**Hint:** Create an exception **narrowly scoped to the authorized source, target scope, and schedule** after verifying the job; keep alerting if the scanner runs outside scope or behaves anomalously.

### Scenario G — Cloud rule widened off-schedule

Audit logs show a principal added security group rule `0.0.0.0/0 TCP/5432`, though flow logs show no unauthorized connections yet.

**Question:** What has been verified?

**Hint:** A control-plane change increased exposure surface. It does not prove the DB is publicly reachable (depends on routes, public IP, NACL, DB auth) or that data exfiltration occurred. Review actor/ticket/IAM, revert if unauthorized, audit exposure, and continue monitoring.

## 17. Firewall logging maturity checklist

- [ ] Inventoried firewalls/zones and verified which traffic traverses each checkpoint.
- [ ] Enabled appropriate deny, allow/session, threat, system, VPN, and config/audit logs.
- [ ] Captured timezone-aware timestamps, device ID, 5-tuple, action, rule, and zone/interface where supported.
- [ ] Documented whether logging occurs at session start/end, per packet/flow, or via sampling.
- [ ] Accounted for pre-NAT/post-NAT, session IDs, source ports, and proxy placement.
- [ ] Synchronized clocks and distinguished event time from ingest time.
- [ ] Preserved original events to interpret vendor-specific fields.
- [ ] Monitored log ingestion, parse errors, EPS, buffering, and silent sources.
- [ ] Protected logs via transport security, access control, encryption, storage, retention, and access audits.
- [ ] Maintained allow/deny flow matrices to verify segmentation and firewall rules.
- [ ] Correlated logs with VPN/NAC, DNS, IDS/IPS, EDR, apps, and cloud audits when needed.
- [ ] Documented blind spots for same-VLAN traffic, cloud datapaths, IPv6, alternate routes, and encryption.
- [ ] Established baselines, tuning, and false-positive workflows for anomaly alerts.
- [ ] Bounded report conclusions strictly to evidence; avoided inferring identity or compromise from one event.
- [ ] Verified end-to-end flow from firewall to SIEM and queryability across retention windows.

## 18. Conclusion

**Firewall logging** turns security policies into verifiable operational records. Value comes from accurately interpreting **source–destination–protocol–port, policy verdict, timing, and observation point**, while respecting limits imposed by NAT, state tracking, TLS, logging settings, and network paths.

Combined with **segmentation, VPNs, NAC, DNS, IDS/IPS, endpoints, applications, and cloud audits**, firewall logs enable traffic analysis, change detection, evidence-based intrusion investigations, connection troubleshooting, and a resilient network security posture. Achieving this requires designing a pipeline upfront with coverage, data quality, searchability, access controls, and regular verification.
