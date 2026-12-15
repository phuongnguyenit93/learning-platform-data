# DNS Tunneling Analysis

## 1. Investigative Objectives and Scope

**DNS tunneling** is a technique that embeds data or control messages into fields of the DNS protocol to transport them through domain name resolution infrastructure. In some cases, it is used for legitimate connectivity or authorized testing; in security incidents, it can be abused as a **command-and-control (C2)** channel, for receiving commands, exfiltrating data, or bypassing network access policies. Indicators of DNS tunneling must therefore be investigated in context and never concluded solely from a long domain name or an IDS/IPS alert.

Within the **Network Forensics** chapter of the **SECURITY_NETWORK_SECURITY** module, DNS tunneling analysis combines knowledge of DNS, network flows, firewalls, VLAN segmentation, VPNs, IDS/IPS, connection authentication, wireless systems, and cloud networks. The focus of this lesson is **collecting and corroborating network evidence**, testing hypotheses, tracing back to involved assets, assessing risk, and executing verifiable response actions.

Upon completion, learners will be able to:

1. Describe normal DNS resolution flows and where anomalous data can appear in queries/responses.
2. Distinguish DNS tunneling indicators from legitimate DNS with random-looking names, DGA, software updates, CDNs, and misconfigurations.
3. Extract, analyze, and correlate **PCAPs**, DNS resolver logs, firewall/flow logs, DHCP/IPAM, IDS/NDR, EDR, and identity data.
4. Compute useful metrics: query rate over time, QNAME length, unique domain ratio, label entropy, record types, RCODEs, byte ratios, and query cadence.
5. Design an end-to-end investigative workflow from alert to verification, scoping, evidence preservation, and reporting with appropriate confidence levels.
6. Recommend defenses such as DNS egress controls, resolver monitoring, network segmentation, anomaly detection, and incident management handling.

**Core principle:** "oddly shaped" data is a prompt to ask questions. Only when multiple independent sources reinforce one another should a conclusion be elevated from **suspicion** to **verified event**.

## 2. Normal DNS Flow and Potential Abuse Locations

### 2.1. Roles of DNS Components

When a workstation needs to access a service by domain name, it typically sends a query from the OS **stub resolver** to a **recursive resolver** configured via DHCP, VPN, or device policy. The recursive resolver checks its cache, queries authoritative DNS systems when needed, and returns the result to the client.

~~~mermaid
flowchart LR
    C["Endpoint device<br/>stub resolver"] -->|DNS query| R["Internal<br/>recursive resolver"]
    R -->|Cache miss| A["Authoritative<br/>DNS system"]
    A -->|DNS response| R
    R -->|DNS response| C
    R -.-> L["DNS query logs<br/>security analytics"]
    C -.-> E["EDR / process log"]
    R -.-> F["Firewall / NetFlow<br/>egress monitoring"]
~~~

- **QNAME (Query Name):** the name being queried, e.g., `www.lab.example.`.
- **QTYPE:** the requested record type, such as `A`, `AAAA`, `CNAME`, `TXT`, `MX`; each serves legitimate purposes.
- **RCODE:** response status such as `NOERROR`, `NXDOMAIN`, `SERVFAIL`; `NOERROR` can still contain zero answer records for the requested type.
- **TTL:** cache lifetime specified for a record; caching and negative caching affect the number of queries seen at each sensor.
- **Transport:** classic DNS normally uses UDP/53 and can use TCP/53; encrypted DNS uses mechanisms like **DoT** (typically TCP/853) and **DoH** (over HTTPS, potentially using HTTP/2 or HTTP/3). Port or transport alone cannot prove content.

A single DNS label (the segment between dots) has a maximum length of **63 octets in wire format**; a full DNS name has a maximum wire-encoded length of **255 octets**, including label length octets and the root label. Displayed length depends on representation—for example, Unicode names require IDNA normalization before byte-level comparisons.

### 2.2. Two Possible Data Transfer Directions

In DNS abuse scenarios, data may appear in the following locations:

| Direction | Observation Point | Potential Suspicious Signs | Inference Limits |
|---|---|---|---|
| Client → DNS infrastructure | Leftmost labels of QNAME | Long labels, near-random character distribution, many distinct QNAMEs under one zone | CDNs, app identifiers, and telemetry systems can generate similar names |
| DNS → client | Answer fields, e.g., TXT or other valid DNS data | Long responses or repeated answers for a host/zone | TXT is legitimately used for domain verification, SPF/DKIM, and many services |
| Bidirectional exchange | Sequence of consecutive queries/responses | Regular cadence, many non-repeating QNAMEs, varying response data | Requires correlation with process and app intent to determine nature |

Under normal DNS recursion, clients do not necessarily connect directly to the authoritative nameserver of a suspicious zone. **An internal resolver may act as an intermediary**: endpoint or resolver logs show which host asked, while Internet perimeter logs may show only the resolver's IP querying outward. Never misattribute the resolver's IP as the "compromised host".

### 2.3. How Tunneling Signals Differ from Unfamiliar Domains

Some campaigns use Domain Generation Algorithms (**DGA**) to locate C2 endpoints: these typically exhibit many distinct base domains and many failed lookups. DNS tunneling instead typically produces **many changing subdomains under one or a small group of domains/zones** to carry message chunks. The two phenomena can co-occur but are not synonymous.

Structural illustration only (`.example` is reserved for documentation):

~~~text
portal.lab.example.                                  # Typical application query
status.corp.lab.example.                             # Common internal query
m7r2k9q4c6t8v3p5n2w7d9f4h6s1x8a3.case-lab.example. # Opaque structured label
p8f5k2r9v4m7h6s3c1w9q2n8t5d4a6b7.case-lab.example. # Varies across queries
~~~

The last two lines do not on their own prove encoded data, command responses, or data theft. Testing jobs, session identifiers, legitimate telemetry, or proprietary security mechanisms can produce opaque strings as well.

## 3. Threat Model and Investigative Questions

Before hunting for indicators, ask questions about **assets**, **paths**, **data**, **controlling entities**, and **observability**.

~~~mermaid
flowchart TD
    A["DNS anomaly alert"] --> B{"Source host<br/>identified?"}
    B -->|No| C["Check capture point,<br/>NAT, DHCP, resolver"]
    B -->|Yes| D["Analyze DNS traits<br/>by client + zone + time"]
    C --> D
    D --> E{"Reasonable business<br/>explanation?"}
    E -->|Yes| F["Cross-check app/EDR/<br/>config changes"]
    E -->|No| G["Seek other signals:<br/>EDR, egress, history, IOCs"]
    F --> H{"Evidence<br/>consistent?"}
    G --> H
    H -->|Unclear| I["Document gaps,<br/>collect more evidence"]
    H -->|Clear risk| J["Escalate, scope,<br/>preserve, and respond"]
    I --> D
~~~

Key questions:

- **Who generated the queries?** Does the source IP at that time map to a specific device via DHCP leases, NAC, VPN, or cloud asset inventory?
- **Where did the queries go?** Through an approved resolver or directly to external DNS? Do proxies/NAT/VPN alter observed IPs?
- **What is anomalous?** Frequency, name length, uniqueness, character traits, query types, RCODEs, responses, time of day, and deviation from baseline.
- **Is there host data?** Does EDR record which process initiated the queries, and any accompanying anomalous file/network activity?
- **Is there a business purpose?** Which service owns the zone, what does the owner confirm, and did software versions or configs change at that time?
- **What is the impact scope?** Hosts, subnets/VLANs, accounts, critical data, and other assets showing similar behavior.
- **How high is confidence?** Which exact records support each claim, what data is missing, and what could disprove the hypothesis?

An investigative team should maintain a **Fact / Hypothesis / Unknown / Next action** table. This reduces the risk of confusing "random-looking labels" with "confirmed exfiltration".

## 4. Data to Collect and What Each Source Proves

| Source | What It Reveals | What Cannot Be Concluded From It Alone |
|---|---|---|
| DNS resolver query log | Which QNAME the client asked, QTYPE, timestamp, RCODE, handling resolver | Client process or original data prior to encoding into QNAME |
| Passive DNS / authoritative log | Which zone received high query volume, QNAMEs, and responses | End host on the network if logs show only intermediate resolvers |
| PCAP at client/sensor | Observed DNS packets, timing, transaction ID, QNAME, responses if unencrypted | Absence of packets does not mean absence of traffic; capture point may miss packets |
| Firewall / proxy / NetFlow / IPFIX | Connections, ports, volume, ALLOW/DENY decisions, NAT, and trends | DoH/TLS payloads or exfiltration content |
| IDS/IPS / NDR | Rules or behaviors triggering alerts, suspicion level, metadata | A signature match does not prove successful compromise |
| DHCP / IPAM / NAC / 802.1X | Historical IP–MAC–switch port–user or network device identification | Absolute individual identity when devices/accounts are shared |
| EDR / endpoint logs | Processes, paths, user context, file operations, and host connections | Not all hosts have agents; logs may be missing or delayed |
| VPN / identity / cloud audit | Sessions, accounts, VPC/VNet workloads, configuration changes | Exact application behavior when host logs are lacking |
| DNS policy/config logs | Who changed resolvers, egress policy, DNS forwarding, conditional forwarding | Does not prove a long query is malicious |

**Choosing the right observation point:**

- **Before the recursive resolver:** best for tying queries to client IPs, though it can miss traffic going straight to external resolvers.
- **After the recursive resolver:** best for observing queries the resolver must send to the Internet, though it loses client identity and is shaped by caching.
- **At the endpoint:** provides originating processes, but requires permissions and agent logging.
- **At cloud/VPN/NAT:** must be read alongside session mappings, flows, and routes. On wireless networks, correlate Wi-Fi controllers/NAC with DHCP because roaming changes access points.

**Encrypted DNS:** if clients use DoH/DoT, ordinary network sensors cannot read QNAMEs simply by inspecting TLS flows. Do not automatically label HTTPS traffic to a resolver as DNS tunneling. Rely on managed resolver logs, endpoint telemetry, or authorized sources; any deep inspection or decryption must comply with organizational policy.

## 5. Analytical Indicators (Features)

Metrics should be computed within explicit **time windows**, grouped by **client + zone/domain + observation point**, and compared against baselines for the same device class and operational period.

### 5.1. Core Metrics

| Metric | Calculation / Interpretation | Misinterpretation Warning |
|---|---|---|
| Query rate | Number of queries per 1/5/15 minutes by client, zone, and QTYPE | A resolver serving thousands of hosts cannot be compared to one endpoint |
| Distinct QNAME ratio | `COUNT(DISTINCT qname) / COUNT(*)` within window | Can be high for cache-busting, ad tech, or CDNs |
| QNAME length | p50/p90/p99 of QNAME length; also measure longest single label | Long names are common in DKIM, TXT verification, CDNs, or IDNs |
| Character entropy | Shannon entropy per label/suffix, in bits/character | Legitimate random-looking IDs also have high entropy; short samples are noisy |
| NXDOMAIN ratio | `count(RCODE=3) / count(responses)` | Successful tunnels may return NOERROR; NXDOMAIN is not mandatory |
| Query-type mix | Percentages of A/AAAA/TXT/CNAME and shifts over time | TXT or A alone is not automatically suspicious |
| Response-size trend | Distribution of DNS response size vs. request, answer count, and RCODE | EDNS(0), DNSSEC, truncation, and retries alter sizes |
| Burst / periodicity | Continuous query bursts or regular cadence per device | Monitoring, heartbeats, and updaters can be periodic |
| Rare destination / zone | Prevalence of the zone across the org; first-seen timestamp | Newly deployed authorized domains appear very rare |
| Policy deviation | Client uses unapproved DNS, new egress path, new rule | Could be DNS failover or an approved config change |

The `distinct ratio` metric must specify **domain name normalization**: DNS is case-insensitive; strip trailing dots where appropriate; convert IDNA consistently; distinguish duplicate questions from retransmissions vs. genuinely new queries.

### 5.2. Using Shannon Entropy Correctly

For a character string `s` with relative frequency `p(c)` of each character, entropy is:

\[
H(s)=-\sum_{c \in s} p(c)\log_2 p(c).
\]

Units are **bits per character** for the character distribution in the string. Long labels with nearly uniform character distributions generally yield higher entropy than natural-language names; however, entropy **cannot detect all encoding schemes** and does not reveal the purpose of the data.

Common causes of false positives:

- Hash/version strings, session IDs, content-addressed storage, and certain CDN hostnames.
- Randomly generated domain names used by security vendors for telemetry or anti-tracking.
- Internationalized domain names represented in Punycode (`xn--...`).
- Very short labels causing unstable entropy measurements.
- Labels containing encoded-looking characters that are actually business identifiers.

Prefer comparing **entropy on the variable labels** (labels to the left of the zone under review), after normalization, rather than entropy over the whole name including the fixed zone. Establish per-application baselines and measure the proportion of long labels to avoid over-scoring a single domain.

### 5.3. Correlating Multiple Signals

An investigative hypothesis warrants higher priority when signals appear **together**, such as:

1. A host that normally uses only the internal resolver suddenly sends many queries to an unfamiliar zone.
2. Many QNAMEs have long, constantly changing labels with a distinct ratio exceeding baseline.
3. Queries persist at an unusual cadence, concentrated under the same zone.
4. Firewall/flow and PCAP confirm traffic traversed the path, not merely a test alert.
5. EDR logs an unrecognized process or unusual task generating the queries.
6. Application owners do not recognize the domain and no system change explains the behavior.

There is no universal threshold like "entropy > X" or "more than Y queries/min" suited to every network. In large organizations, build rules with a **legitimate-service filtering step** and escalation logic when multiple independent sources align.

## 6. Step-by-Step Network Forensics Workflow

### Step 1 — Intake Alert and Preserve Context

Record **incident ID**, alert source, priority, assignee, event time, and alert receipt time (all in UTC or with explicit timezones). Save the SIEM query, time range, filters used, and original storage location.

Verify:

- Does the alert apply to an individual host or a centralized DNS resolver?
- Which sensor produced the log, does it filter TCP/UDP 53, and does it see DoH/DoT?
- Are there ingest delays, sampling, retention limits, or clock skew?
- Is this a valid detector alert or test/exercise traffic?

If an active incident is suspected, coordinate with the response team to evaluate early containment while preserving appropriate evidence.

### Step 2 — Trace IP Back to Asset at Event Time

Correlate DNS logs with **historical DHCP leases**, NAT mappings, VPN sessions, 802.1X/NAC, inventory, IAM, and host observation timestamps. Never use "who currently holds the IP" to attribute a past event.

For example, if a gateway PCAP shows only `10.30.0.53`, that may be the resolver, whereas internal query logs show the client as `10.30.14.25`. When devices run local DNS forwarding, trace the additional hops accordingly.

### Step 3 — Build a Multi-Source Timeline

Separate in the timeline:

- **Event time:** when the packet, query, or configuration change actually occurred per source.
- **Observed/ingest time:** when the sensor or SIEM received the log.
- **Analyst time:** when the investigator reviewed and logged the finding.

Join sources using a window wide enough to account for clock skew, without modifying timestamps inside original evidence. A good timeline answers: **when did it start**, **where did behavior change**, **which assets were reached**, **what actions were taken**, and **did those controls take effect**.

### Step 4 — Analyze by Client, Zone, and Time Window

Build an observation table: client, resolver, zone, query count, distinct QNAME count, QTYPE, median/max length, entropy, response RCODE, byte counts, destination addresses, and first/last seen timestamps.

Note on zone grouping: determining the registrable suffix (`eTLD+1`) requires the **Public Suffix List** to handle domains like `co.uk`; many organizations also maintain deeper internal zones requiring custom configuration. Do not mechanically slice the last two labels.

### Step 5 — Verify via Endpoint and Service Owner

Cross-check the querying process, DNS client configuration, recent changes, scheduled tasks/services, open sockets, updaters, and confirmation from application owners.

Ask what could **disprove the DNS tunneling hypothesis**:

- Did behavior begin immediately after an approved service update?
- Does vendor documentation explain the query pattern, and do responses match expectations?
- Do all endpoints running that application version emit similar traffic?
- Does process lineage show a legitimate signed binary from a verifiable release?

If solid evidence confirms benign activity, document "legitimate activity / false positive" with rationale—never delete evidence or skip tuning the detector.

### Step 6 — Assess Impact and Containment Decisions

The response team weighs confidence, number of affected assets, data sensitivity, ongoing risk, and business impact. Controls may include enforcing **DNS strictly through approved resolvers**, endpoint process investigation, host isolation, or blocking verified domains/destinations under change control. Plans must specify scope, approver, rollback, and post-change service checks.

**Never conclude "data exfiltration occurred" solely from byte counts or entropy.** Confirming data loss requires additional evidence such as lawfully recovered content from evidence, application/file logs, process activity, and temporal alignment; otherwise, record suspicion level and investigative gaps.

### Step 7 — Preserve, Recover, and Report

Retain raw PCAPs/logs, verify hashes, collection metadata, collector, source, timeframe, filters, and chain of custody. After remediation, verify policy DNS still works, critical applications remain healthy, telemetry continues ingesting, and suspicious behavior does not recur within a defined monitoring window.

## 7. Sample Scenario: A Workstation Querying an Unfamiliar Zone

All domains and addresses in this example are **synthetic lab data**. `198.51.100.0/24` and `.example` are reserved for documentation; no real connection to a control server exists. The goal is to illustrate analytical methods, not implement a data channel.

**Simulated Environment:**

- Workstation `Client-25`: `10.30.14.25`, in `VLAN 14`.
- Managed DNS resolver: `10.30.0.53`.
- External resolver included in lab: `198.51.100.53`.
- Zone under investigation: `case-lab.example`.
- Evidence sources: DNS resolver logs, firewall flows, DHCP leases, EDR, and PCAP on the client → resolver path.
- Suspicious window: **09:00–09:05 UTC on 2026-01-15**.

### 7.1. Simulated Observations

~~~text
2026-01-15T08:57:04Z DHCP    asset=Client-25 ip=10.30.14.25 vlan=14 lease=ACTIVE
2026-01-15T09:00:02Z DNS     client=10.30.14.25 resolver=10.30.0.53 qtype=A
                            qname=m7r2k9q4c6t8v3p5n2w7d9f4h6s1x8a3.case-lab.example. rcode=NOERROR
2026-01-15T09:00:03Z DNS     client=10.30.14.25 resolver=10.30.0.53 qtype=TXT
                            qname=p8f5k2r9v4m7h6s3c1w9q2n8t5d4a6b7.case-lab.example. rcode=NOERROR
2026-01-15T09:00:04Z FLOW    src=10.30.14.25 dst=10.30.0.53 proto=UDP dport=53 action=ALLOW
2026-01-15T09:01:06Z DNS     client=10.30.14.25 resolver=10.30.0.53 qtype=A
                            qname=f2c8r4v7n1p9k5d6s3m8w2t7q4h6a5b9.case-lab.example. rcode=NXDOMAIN
2026-01-15T09:04:31Z SIEM    alert=EX-DNS-006 indicator=rare_zone_high_unique_qname
2026-01-15T09:05:12Z EDR     asset=Client-25 status=process_review_required confidence=medium
~~~

This data is **for hypothesis generation**, containing no payload content or security conclusion. Real log formats vary; timestamps and fields in the example must be adapted when working with production systems.

In the same 5-minute window, simulated aggregated feature table:

| Metric | Client-25, zone `case-lab.example` | Historical Baseline for Same Client |
|---|---:|---:|
| Total queries / 5 min | 310 | 45 |
| Distinct QNAME count | 288 | 18 |
| Distinct QNAME ratio | 92.9% | 40.0% |
| NXDOMAIN responses | 32/310 = 10.3% | 2/45 = 4.4% |
| TXT queries | 120 | 0 |
| Median QNAME length (chars) | 76 | 27 |
| Zone first seen | In investigation window | Absent in baseline |

These figures are **synthesized for training**; they are not prescriptive thresholds or values from a real PCAP. Note that the baseline covers all normal queries of Client-25 whereas the suspicious column covers a single zone: this difference in grouping scope makes the comparison **indicative only**. In production detection, build both overall baselines and per-application/zone-class baselines.

### 7.2. Questions to Answer Before Concluding

1. Why did Client-25 suddenly query a new zone? Was there a config or application version change right at 09:00?
2. Are QNAMEs actually long and variable in the **leftmost labels**, or just suffixes containing valid IDs?
3. Were queries/responses captured at the right vantage point? Do TXT records contain unusual lengths or content?
4. Did queries go through the approved resolver or also out to external DNS; does flow `ALLOW` mean packets succeeded or only that a rule allowed them?
5. Might DNS logs have missed responses due to packet loss, caching, or retries?
6. Has EDR identified the **exact process**, signature, parent process, and user?
7. Did other hosts in the same subnet, VLAN, VPN, or cloud workload query the same zone?
8. Is there evidence of data access or sensitive content transfer? If not, explicitly record **unverified**.

### 7.3. Example of Classifying Findings by Evidentiary Level

| Finding | Classification | Rationale |
|---|---|---|
| 310 queries from Client-25 in 5 minutes | **Fact** | Counted from DNS resolver logs, scope stated |
| 288 distinct QNAMEs under one zone | **Fact** | After case/trailing-dot normalization |
| Client-25 shows indicators of DNS tunneling | **Hypothesis** | Features suggest it, but intent is unproven |
| Data was exfiltrated | **Unknown** | No content, process/file, or verified data-flow evidence |
| Which process generated queries | **Unknown** | EDR currently shows only "process_review_required" |
| Collect process telemetry and ask app owner | **Next action** | To refute or substantiate the hypothesis |

## 8. Safely Reading PCAPs and Querying Logs

The commands below are solely for **PCAPs/logs authorized for analysis in a lab or approved system**. Never send queries to external domains, establish tunnels, or decrypt out-of-scope traffic.

### 8.1. Inspecting Files Before Analysis

When handed a PCAP, record its source, timestamp, capture point, filter, and hash before moving to a working copy for analysis.

~~~bash
sha256sum /path/to/case-006.pcapng
capinfos /path/to/case-006.pcapng
~~~

`capinfos` reports file metadata (format, packet count, capture timestamps depending on version), **not** an assessment of evidence quality. Hashes verify file integrity at compute/compare time; they do not guarantee the file captured every packet on the network.

### 8.2. Identifying DNS Inside a PCAP

~~~bash
tshark -r /path/to/case-006.pcapng \
  -Y 'dns' \
  -T fields -E header=y -E separator=, -E quote=d \
  -e frame.time_epoch -e ip.src -e ip.dst \
  -e dns.id -e dns.flags.response -e dns.qry.name \
  -e dns.qry.type -e dns.flags.rcode
~~~

DNS field names in Wireshark/TShark can vary by version or require protocol decoding enabled. Filter `dns.flags.response == 0` for **queries**, and `dns.flags.response == 1` for **responses**. If the file includes IPv6, add `ipv6.src` and `ipv6.dst`; `ip.src` does not cover IPv6. Many columns may be empty on packets lacking the corresponding query/response fields.

To view only queries from the simulated workstation:

~~~bash
tshark -r /path/to/case-006.pcapng \
  -Y 'dns.flags.response == 0 && ip.src == 10.30.14.25' \
  -T fields -e frame.time_epoch -e ip.src \
  -e dns.qry.name -e dns.qry.type
~~~

To analyze answers to queried names, filter `dns.flags.response == 1`, inspect `dns.flags.rcode`, answer fields, and frame size. Transaction ID alone **is not enough to uniquely pair** queries and responses; add IPs, ports, protocol, direction, and timing, especially when IDs are reused.

### 8.3. Filtering in Wireshark

Useful display filters:

~~~text
dns
dns.flags.response == 0
dns.flags.rcode == 3
dns.qry.type == 16
ip.addr == 10.30.14.25 && dns
dns.qry.name contains "case-lab.example"
~~~

In DNS, QTYPE **16** is TXT. `contains` is a **substring match**, which can match unrelated names outside the target zone; when exporting data for analysis, normalize names and apply **label-boundary suffix matching** (i.e., exact match `case-lab.example` or ending with `.case-lab.example`).

For statistical analysis, use `Statistics → Conversations`, `Statistics → I/O Graphs`, or equivalents in your Wireshark version; charts from a PCAP reflect traffic captured at **that sensor**, not necessarily all client activity.

### 8.4. Querying SIEM with an Assumed Schema

The SQL example below assumes a `dns_events` table with columns `event_time_utc`, `client_ip`, `qname`, `qtype`, and `rcode`. This uses PostgreSQL-style syntax; adapt syntax, types, and field mappings to your real log platform.

~~~sql
SELECT
    date_trunc('minute', event_time_utc) AS minute_utc,
    client_ip,
    COUNT(*) AS query_count,
    COUNT(DISTINCT LOWER(TRIM(TRAILING '.' FROM qname))) AS distinct_qname,
    SUM(CASE WHEN rcode = 'NXDOMAIN' THEN 1 ELSE 0 END) AS nxdomain_count,
    SUM(CASE WHEN qtype = 'TXT' THEN 1 ELSE 0 END) AS txt_count,
    MAX(LENGTH(qname)) AS max_qname_length
FROM dns_events
WHERE event_time_utc >= TIMESTAMPTZ '2026-01-15 09:00:00+00'
  AND event_time_utc <  TIMESTAMPTZ '2026-01-15 09:05:00+00'
  AND client_ip = '10.30.14.25'
GROUP BY minute_utc, client_ip
ORDER BY minute_utc;
~~~

This is solely a **metric aggregation** step; it does not compute entropy or prove tunneling. In real datasets, many systems separate **query events** and **response events**; filter the exact event type so you do not double-count or divide NXDOMAIN against the wrong query denominator. `LENGTH(qname)` counts characters in the string representation, which is not identical to DNS wire octets.

A separate query to sample domain names for review:

~~~sql
SELECT event_time_utc, client_ip, qname, qtype, rcode
FROM dns_events
WHERE event_time_utc >= TIMESTAMPTZ '2026-01-15 09:00:00+00'
  AND event_time_utc <  TIMESTAMPTZ '2026-01-15 09:05:00+00'
  AND client_ip = '10.30.14.25'
  AND (
       LOWER(TRIM(TRAILING '.' FROM qname)) = 'case-lab.example'
       OR LOWER(TRIM(TRAILING '.' FROM qname)) LIKE '%.case-lab.example'
  )
ORDER BY event_time_utc;
~~~

Never paste full QNAMEs into third-party tools to "try decoding" before classifying data sensitivity. QNAMEs can contain session IDs, encoded emails, or other protected data.

### 8.5. Gathering Evidence When DoH or DoT Is Present

When sensors see only TLS to a resolver, answer these questions by correlating metadata and authorized sources:

- Which resolver is configured on the endpoint; do MDM/GPO/VPN policies enable DoH/DoT?
- Which processes and network sessions align with the anomalous timeframe?
- Do enterprise resolver logs or endpoint logs reveal QNAMEs?
- Were there policy change logs or proxy state shifts affecting DNS routing?
- Where are observability gaps, and which conclusions must therefore remain "unknown"?

**Never claim to have read QNAMEs inside a TLS session from a PCAP without decryption keys.**

## 9. Distinguishing DNS Tunneling from Similar Phenomena

| Phenomenon | Similarities | Distinguishing Signals to Collect |
|---|---|---|
| Suspected DNS tunneling | Many queries under one zone, variable labels, unusual responses | Originating process, domain purpose, transfer direction, change history, multi-source consistency |
| Domain Generation Algorithm (DGA) | Unreadable names and high NXDOMAIN | Many changing base domains/zones rather than many subdomains of one zone |
| CDN and ID-generated hostnames | Random-looking subdomains, high distinct ratio | Domain owned by approved provider, many legitimate clients share same pattern |
| DKIM/SPF/domain verification | Long TXT or many TXT records | QNAME/QTYPE belongs to email/verification workflows in appropriate context |
| DNSSEC/EDNS(0) | Larger response sizes, retries/TCP fallback | DNSSEC records, extension options, truncated flag, resolver changes |
| Application or resolver bug | Spike in NXDOMAIN/SERVFAIL, repeated queries | Config logs, app errors, retry handling, upstream status |
| Monitoring software and heartbeats | Steady cadence, continuous queries | Service owner confirmation, valid binary/process, consistent baseline |
| Legitimate DNS cache-busting | Many unique names under one zone | Documentation, app version, cache-control purpose |
| Actual DNS abuse | DNS volume and anomalies may overlap all cases above | Requires technical evidence chain showing unauthorized mechanism and behavior |

**Sound elimination process:** start with verifiable evidence, seek legitimate explanations, consult app owners, correlate processes and independent telemetry; only then raise confidence in an abuse scenario.

## 10. Defenses and Post-Detection Response

### 10.1. Multi-Layered Network Controls

| Layer | Control | Verification |
|---|---|---|
| Endpoint | Manage DNS policy, monitor processes and resolver config, EDR | Queries from valid apps show process lineage; config drift triggers alerts |
| Segmentation / firewall | Allow DNS only to managed resolvers per business need; control DNS egress | Lab client tests DNS over approved path; unapproved external connections blocked |
| Resolver | Enable policy-compliant query logging, RPZ or approved domain filtering, rare-zone alerts | Logs capture client identity, QTYPE, RCODE, timestamp; policies tested |
| IDS/IPS / NDR | Correlate distinct QNAMEs, label length, periodicity, TXT ratio, and process signals | Replay lab data: accurate detection and false-positive reporting |
| VPN / Wi-Fi / NAC | Preserve device, user, and network mappings at event time | Trace devices accurately despite roaming or VPN IP changes |
| Cloud infrastructure | Monitor VPC/VNet flows, DNS query logs, and workload DNS policies | Bind hostname/instance/service identity to queries and timestamps |
| SIEM / SOAR | Enrich alerts with assets, NAT/DHCP, service groups, rules, and investigative workflows | Cases auto-enriched while keeping human verification before major actions |

Start in **monitor-only** mode, then roll out narrow or policy-driven blocks after verifying dependencies. Some apps require specific resolvers for technical reasons, so DNS policy changes need prior discovery and staged rollout.

Encrypted DNS requires environment-specific governance: endpoint policies, logging at managed resolvers, and scoped access controls to DoH/DoT services. Blocking UDP/53 alone **does not guarantee** all DNS paths are controlled.

### 10.2. Triage → Containment → Eradication → Recovery

1. **Triage:** intake alert, identify asset, prioritize evidence collection.
2. **Containment:** if risk is sufficiently high, isolate host or apply narrow, approved DNS egress controls with rollback.
3. **Eradication:** remediate verified root cause—such as an unauthorized process, misconfiguration, compromised account, or DNS policy gap.
4. **Recovery:** test legitimate DNS, applications, VPN, cross-VLAN links, and cloud dependencies; monitor for recurrence.
5. **Lessons learned:** improve detections, asset mapping, investigative runbooks, and response standardization.

At every step, document **business impact**: blocking a resolver or zone can disrupt internal DNS, authentication, email, or cloud workloads. Measure changes on both "suspicious traffic reduced" and "normal services remain healthy".

### 10.3. Verification Criteria for Controls

- Suspicious traffic is constrained per IC-approved objectives.
- Legitimate DNS queries resolve and critical apps pass health checks.
- Sensors continue ingesting data—alerts did not stop merely because a pipeline broke.
- Rule counters, resolver logs, flows, and endpoint telemetry corroborate across the same period.
- Root cause is resolved or residual risk has an approved owner.
- New rules, exceptions, rollback steps, and case closure decisions are documented.

## 11. Evidence Preservation and Network Forensics Reporting

### 11.1. Evidence Manifest

Every piece of evidence should have a manifest entry, for example:

| Field | Illustrative Example |
|---|---|
| Case ID | NF-DNS-006 |
| Evidence ID | NF-DNS-006-E04 |
| Type | DNS query log export or `case-006.pcapng` |
| Source | Resolver `10.30.0.53`, capture point `VLAN 14` |
| Event timeframe | 2026-01-15 09:00–09:05 UTC |
| Collection time | 2026-01-15 09:20 UTC |
| Collector | Designated analyst |
| Technique / filter | Client+time-scoped DNS log export, or saved capture filter |
| SHA-256 | Actual value computed from file at collection (never fabricated) |
| Storage | Access-controlled evidence vault with retention and audit logs |
| Handoff | Sender, recipient, timestamp, purpose |

Manage personal data and sensitive strings that may sit inside QNAMEs, such as tokens or user identifiers. Mask sensitive values when distributing reports broadly while keeping originals in the evidence vault and logging every transformation.

### 11.2. Sample Investigation Summary

~~~text
CASE: NF-DNS-006
Priority: Under assessment (e.g., P2 per internal procedure)
Timeframe: 2026-01-15 09:00–09:05 UTC
Observation sources: DNS resolver, firewall flows, DHCP, EDR
Suspected asset: Client-25 / 10.30.14.25 at event time

FACTS:
- 310 DNS queries in 5 minutes, 288 distinct QNAMEs in sample metrics.
- TXT queries and numerous subdomains under case-lab.example observed.
- DHCP logs link the source address to Client-25 in that timeframe.

HYPOTHESIS:
- Behavior exhibits characteristics consistent with DNS tunneling; requires verification.

UNKNOWN:
- Process originating queries; corresponding legitimate service; whether any
  actual data exited the network.

ACTIONS:
- Check process lineage, app owner, responses, NAT, and DNS policy.
- Preserve logs/PCAP, verify telemetry completeness.
- Align on escalation thresholds and narrow containment plan with rollback.

INTERIM CONCLUSION:
- DNS tunneling is the primary investigative hypothesis; evidence is not yet
  sufficient to conclude confirmed C2 or data exfiltration.
~~~

The final report must cite sources and confidence for each finding, scope of impact, approved decisions, control effectiveness, evidence gaps, open items, and accountable owners.

## 12. Common Mistakes When Analyzing DNS Tunneling

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Relying on entropy alone to judge | False positives on CDNs, IDs, and valid software | Combine frequency, zone, process, owner, and baseline |
| Treating all TXT queries as suspicious | False alarms on SPF/DKIM/verification | Check QTYPE context and domain function |
| Treating high NXDOMAIN as exfiltration | Confuses DGA or resolver errors with tunneling | Distinguish changing subdomains vs. base domains |
| Attributing resolver IP as originating host | Investigates/isolates the wrong asset | Use client-side query logs, DHCP/NAT/VPN mappings |
| Taking last two labels as base domain | Misgroups public suffixes like `co.uk` | Use Public Suffix List and internal zone config |
| Failing to deduplicate queries/responses | Inflates query counts and error rates | Specify event type, direction, and retransmissions |
| Ignoring caches and capture vantage | Thinks traffic was absent or misreads counts | Document vantage, caching, sampling, and packet loss |
| Inferring content from flow metadata | "Proves" exfiltration from byte counts alone | Report observed metrics and require corroborating evidence |
| Ignoring DoH/DoT | Misses activity or misreads TLS PCAPs | Correlate endpoints and managed resolvers |
| Blocking all DNS without testing | Breaks name resolution for critical services | Apply narrow blocks, verify apps, define clear rollback |
| Omitting case closure criteria | Unclear if incident was resolved or merely paused | Obtain approved recovery criteria and monitoring window |
| Sharing unclassified QNAMEs | Leaks tokens/identifiers in evidence | Restrict access, mask reports, keep protected originals |

## 13. Practical Exercises and Review Questions

### Exercise 1 — Identifying Indicators and Limits

A client emits 800 DNS queries/10 minutes under one zone with 95% distinct QNAMEs, 40-character leftmost labels, and high entropy. State **at least four explanations**, both benign and suspicious; then select **three evidence sources** to refute or support each hypothesis.

**Hint:** abusive DNS channel, CDN/cache-busting, monitoring software, misconfiguration, newly deployed app. Use resolver logs, process/EDR, DHCP/NAT, firewalls, and service-owner confirmation. Elevated metrics **are not enough** to prove data leakage.

### Exercise 2 — Reading Logs from Multiple Vantage Points

The Internet firewall shows only `10.30.0.53` querying an unfamiliar zone, while DNS resolver logs show `10.30.14.25` as the client. Explain:

1. Why do the two source addresses differ?
2. Which steps bind `10.30.14.25` to the exact asset?
3. Why must you not isolate `10.30.0.53` based solely on the Internet flow?

**Answer guide:** the recursive resolver queries authoritative servers on the client's behalf; correlate timestamped leases and inventory/NAC/VPN; isolating the resolver can break DNS across the organization without fixing the endpoint root cause.

### Exercise 3 — Designing a SIEM Query

Using `event_time_utc`, `client_ip`, `qname`, `qtype`, and `rcode`, propose a table grouped per 5 minutes and per zone showing: total queries, distinct QNAMEs, NXDOMAIN ratio, TXT ratio, p95 QNAME length, and first/last seen.

**Pass criteria:** filters queries vs. responses accurately, normalizes QNAMEs, defines zone extraction clearly, avoids universal thresholds across all clients, and notes percentile syntax differences across SIEMs.

### Exercise 4 — DoH Blind Spots

A sensor sees only HTTPS to an external resolver, without QNAME content. Which conclusions are permissible? Which sources support follow-up investigation?

**Hint:** connection metadata is confirmed per telemetry; do not assert queried names, record types, or tunneling from TLS flows alone. Inspect endpoint policy, authorized resolver logs, EDR, proxies, and relevant cloud logs.

### Exercise 5 — Decision-Making on Critical Services

An endpoint linked to an authentication server shows anomalous DNS signals; blocking the whole subnet would break many applications. Write a decision log covering: priority, basis, narrowest change, approver, impact check, rollback, and containment verification criteria.

**Pass criteria:** balances evidence, risk, and service continuity; avoids unverified destructive changes.

### Exercise 6 — Writing Forensic Conclusions

Based on Client-25's metrics, write a 5–7 sentence brief for the Incident Commander containing: **two facts**, **one hypothesis**, **two unknowns**, and **two next actions**.

**Passing example:** "Over 5 minutes, resolver logs recorded 310 queries from Client-25, with 288 distinct QNAMEs. Activity is concentrated under a rare zone with numerous TXT records, consistent with a DNS tunneling hypothesis. The originating process has not yet been identified, and no evidence confirms data exfiltration. The team is collecting process telemetry and checking the service owner's change logs, while preparing a narrow DNS egress control with rollback pending impact review."

## 14. Pre-Completion Investigation Checklist

- [ ] Identified observation points and which DNS types tools can/cannot see.
- [ ] Bound IPs to assets via **point-in-time** mappings, including DHCP, NAT, and VPN where relevant.
- [ ] Built timeline separating event time, ingest time, and analyst review time.
- [ ] Analyzed QNAMEs by client + zone + window; normalized case, trailing dots, and IDNA.
- [ ] Checked query types, RCODEs, label lengths, distinct ratios, entropy, and query cadence.
- [ ] Compared against appropriate baselines, accounting for caching, retransmissions, and sampling.
- [ ] Correlated endpoint processes, app owners, firewall/flow logs, and DNS resolver logs.
- [ ] Distinguished facts, hypotheses, unknowns, and verification plans.
- [ ] Assessed whether DoH/DoT or external DNS paths caused visibility gaps.
- [ ] Maintained an evidence manifest with sources, timeframes, raw hashes, storage, and chain of custody.
- [ ] Scoped response actions clearly with approval, rollback, and business-dependency testing.
- [ ] Final report states confidence, impact, residual risk, and owned remediation actions.

Effective DNS tunneling analysis relies on **interpreting DNS within network and asset context**, not hunting for a single isolated metric. Forensic outcomes may verify unauthorized behavior, confirm legitimate operations, or conclude data is insufficient; all three are valuable when transparently substantiated and translated into sound network protection decisions.
