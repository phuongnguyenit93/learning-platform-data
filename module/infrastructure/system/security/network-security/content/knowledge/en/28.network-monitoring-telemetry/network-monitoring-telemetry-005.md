# DNS Telemetry for Anomalous Query Detection: Collection, Analysis, and Contextual Investigation

## 1. Why Is DNS an Important Security Telemetry Source?

The **Domain Name System (DNS)** helps devices and applications locate name resolution data, such as A/AAAA records for IP addresses, MX for mail servers, SRV for certain services, TXT for configuration information, or many other record types. DNS does not only occur when a user opens a browser: operating systems, containers, security software, SaaS applications, cloud infrastructure, malware, and internal services can all generate queries.

In network security monitoring, **DNS telemetry** is the set of observable events/metrics describing **who queried what name, when, from where, through which resolver, what response was received, and whether the behavior deviates from normal patterns**. It is especially useful when application content is encrypted with TLS and the firewall only sees connections to IPs: a sequence of queries can provide context about **which services a workload is attempting to use**.

For example: a server that only needs access to an internal database suddenly generates hundreds of queries to previously unseen subdomains. This signal is **worth investigating**, but it is not enough to conclude it is malware: telemetry libraries, cache busting, testing mechanisms, or misconfigurations can produce similar patterns.

Conversely, a compromised host can communicate with a known IP address **without generating any new DNS queries**. Therefore, DNS telemetry is **a complementary observation layer**, not a replacement for NetFlow, firewalls, proxies, IDS/IPS, endpoint detection, application auditing, or egress controls.

Belonging to the **Network Monitoring and Telemetry** chapter in the **SECURITY_NETWORK_SECURITY** module, this lesson connects DNS analysis with **network access control, segmentation, firewalls, VPNs, cloud/container networking, intrusion detection, and DNS infrastructure protection**, from collection through gathering sufficiently reliable evidence for investigation.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Describe the client–recursive resolver–authoritative DNS flow and select appropriate **observation points**.
2. Explain telemetry fields such as **QNAME, QTYPE, RCODE, flags, answer, TTL, client identity, query/response timestamp, and resolver**.
3. Distinguish between **DNS query logs, resolver metrics, passive DNS, authoritative logs, packet capture, and encrypted DNS**; clearly identify their scope and blind spots.
4. Normalize events by timestamp and device/workload identity, handling **caches, NAT, forwarders, Kubernetes Pod IP reuse, and clock skew**.
5. Build baselines and measurements for **NXDOMAIN rate, unique subdomain ratio, entropy, query burst, time periodicity, TTL/answer churn, and record-type distribution**.
6. Implement detection for **DGA-like names, DNS tunneling indicators, C2-like periodic queries, suspicious TXT bursts, resolver bypass, domain/answer drift, and DNS failures** without equating anomalies with attacks.
7. Conduct structured investigations combining **EDR/process, firewall/flow, proxy, PKI/TLS, DNSSEC, and cloud audit**, while managing false positives, privacy, retention, and reliability.
8. Independently analyze synthetic datasets through an offline lab, build tested detectors, and construct operationally usable dashboards and alerts.

## 2. How Does DNS Work and Where Is Telemetry Generated?

### 2.1. Components

| Component | Role | Available Telemetry |
| --- | --- | --- |
| **Stub resolver/client** | Application or OS originates the request | Process/device, queried hostname, result used by app |
| **Local cache / NodeLocal DNSCache** | Answers some queries close to the client | Cache hits, forwarded requests, hit/miss metrics |
| **Recursive resolver** | Answers the client from cache or queries other servers | Client query/response logs, RCODE, latency, upstream events |
| **Forwarder** | Forwards questions to another resolver | Source forwarder, upstream target, errors/latency |
| **Authoritative DNS** | Serves records for the zone over which it has authority | Requests to the zone, DNS answers, and observed requester source |
| **Network sensor** | Observes DNS as traffic crosses a measurement point | Packet metadata, query/response when unencrypted |
| **Endpoint/EDR** | Associates DNS with process/device when instrumented | Process tree, executable, device identity, resolver calls |
| **Cloud DNS telemetry** | Logs/metrics from cloud DNS services | Fields and scope per provider/feature |

**A single application name access does not mean a single query appears everywhere.** The stub/OS cache may answer before sending a packet; the recursive resolver may answer from cache; a forwarder may aggregate queries from many clients. The query frequency seen at the recursive resolver may differ from how many times the app calls the name resolution API.

### 2.2. Illustrative Resolution Flow

~~~mermaid
sequenceDiagram
    participant A as Application / stub
    participant L as OS or local cache
    participant R as Recursive resolver
    participant AU as Authoritative chain
    A->>L: Query api.partner.example A/AAAA
    alt Local cache hit
      L-->>A: Return result from cache
    else Local cache miss
      L->>R: DNS question
      alt Recursive cache hit
        R-->>L: Cached response
      else Recursive cache miss
        R->>AU: Resolve across relevant zones
        AU-->>R: Resource records / status
        R-->>L: Response
      end
      L-->>A: Result for application
    end
~~~

Simplified diagram: in reality there may be forwarding layers, CNAME/DNAME, DNSSEC validation, search suffixes, retries, EDNS(0), authoritative caching, dual-stack, and other security mechanisms. Do not infer that a client connected to an IP merely because the resolver returned an A/AAAA record.

### 2.3. What Does a Recursive Resolver See and Not See?

An internal resolver can typically record the **client source address** it observes, QNAME/QTYPE, RCODE, answer records or statistics, and processing time. However, if a **NodeLocal cache, forwarder, or NAT** sits in front, the source address seen by the resolver is not always the originating Pod/workload.

**A NOERROR response does not prove that the application connected successfully.** It only states the DNS result; TCP, TLS, policy, proxy, and backend can still fail. Similarly, an NXDOMAIN response does not prove a malicious domain; it can be a typo, search suffix expansion, or normal negative caching.

### 2.4. DNS Queries Can Traverse Multiple Transports

- **UDP/53:** the traditional DNS transport, with size limits and retry behavior depending on the protocol.
- **TCP/53:** used by DNS for certain queries/responses, zone transfers where authorized, retries, and other scenarios; do not treat TCP/53 as anomalous by default.
- **DoT (DNS over TLS):** commonly uses TCP/853, encrypting traffic between the client and the DoT-terminating endpoint, depending on profile.
- **DoH (DNS over HTTPS):** DNS over HTTPS; can run across different TLS and HTTP transports, not simply restricted to one port.
- **DoQ (DNS over QUIC):** DNS over QUIC, with implementation/port mechanisms depending on standards and products.
- **Private in-process resolver/other tunnels:** some applications may resolve names via proprietary mechanisms, proxies, or SDKs.

**TLS/HTTPS/QUIC encrypts DNS payloads in transit from sensors not located at the decryption endpoint.** Network sensors can still observe IP/port/bytes/timing, but cannot directly read QNAME/QTYPE. Accurate visibility requires telemetry **at the resolver/endpoint or an authorized decrypting proxy**.

## 3. Defining DNS Events and Fields to Understand

### 3.1. A DNS Question Is Not the Entire Packet

DNS wire format contains **header, question section, answer, authority, and additional sections**. A packet typically contains one question, though schemas can represent more complexity; logs may record one event for a **question, response, transaction, cache lookup, or upstream query** depending on the sensor. When aggregating, you must standardize the **unit of counting**.

Example question:

~~~text
event_time: 2026-11-28T08:45:00.000Z  (simulated)
client:     10.20.4.17
resolver:   10.20.0.53
qname:      api.partner.example.
qtype:      A
transport:  UDP
response:   NOERROR
answer:     192.0.2.40 (documentation address range)
latency_ms: 18
~~~

**Do not include raw packets or full answers in every alert** if only statistics are needed. DNS payloads may contain sensitive hostnames, identifiers, or data that an application mistakenly embedded into query names.

### 3.2. Key Fields and Common Misconceptions

| Field | Meaning | Analytical Caution |
| --- | --- | --- |
| **QNAME** | Queried name, in canonical/presentation form | Properly normalize case, trailing dot, IDNA/punycode |
| **QTYPE** | Queried record type: A, AAAA, MX, TXT, SRV, HTTPS, etc. | TXT/HTTPS/SRV are not inherently signs of malware |
| **QCLASS** | Class, usually IN | Do not hardcode conclusions when encountering other classes |
| **RCODE** | Response code such as NOERROR, NXDOMAIN, SERVFAIL, REFUSED | NOERROR can have no answer for the requested QTYPE |
| **Answer RRset** | Returned records, TTL, and relevant fields | Response may contain CNAME chains, multiple A/AAAA records |
| **TTL** | Logical cache duration of the returned record | Observed TTL may have decayed due to caching; not a session duration |
| **Flags RD/RA/AA/AD/TC** | Recursion desired/available, authoritative, authenticated data, truncated | Meaning depends on query/response and resolver role |
| **EDNS(0) / OPT** | Extension mechanisms for traditional DNS, metadata negotiation | OPT record is not TXT/data exfiltration by default |
| **Client source** | Source address observed by the resolver/sensor | May be NAT/forwarder, not the originating endpoint |
| **Resolver identity** | Which resolver served and logged the query | A client may use multiple resolvers |
| **Transaction ID** | Wire value used to match request/response in context | Do not use a 16-bit ID alone as a system-wide correlation key |
| **Event/ingest time** | When the DNS event occurred / when the log entered the system | Clock skew or collector lag distorts timelines |
| **Latency/timeout** | Response time at the measurement point | Client timeout differs from upstream resolver timeout |
| **Cache status** | Hit/miss/prefetch/stale if provided by the source | Many products do not expose it or define it differently |
| **Policy action** | Allow, block, rewrite, sinkhole per resolver | An NXDOMAIN response is not inherently a policy block |

### 3.3. Distinguishing NXDOMAIN, NODATA, SERVFAIL, REFUSED, and Timeout

- **NXDOMAIN (RCODE=3):** the queried name does not exist according to the DNS response; not all cases are malicious domains.
- **NOERROR without an answer of the requested QTYPE (NODATA):** the name may exist, but no record of the requested type exists; distinct from NXDOMAIN.
- **SERVFAIL (RCODE=2):** the resolver could not complete processing; may be caused by upstream/DNSSEC validation/configuration issues and many other factors.
- **REFUSED (RCODE=5):** the server refuses to serve the query based on policy or capability.
- **Timeout:** the client/observer received no response in time; may be due to firewall, network loss, resolver overload, or packet capture missing the response.
- **NOERROR with CNAME:** a result may contain an alias chain; inspect RRsets rather than counting only a single IP.

A detector that takes only the **NXDOMAIN rate** and declares DGA easily misfires when DNS search domains generate many queries to nonexistent names. You must analyze **source type, QNAME pattern, baseline, and correlated query groups**.

### 3.4. Domain Names: FQDN, Registered Domain, and Public Suffix

Example:

~~~text
FQDN:          a7b9d3.collector.vendor.example.
Subdomain:     a7b9d3.collector
Parent:        collector.vendor.example
Example suffix: example
~~~

**You cannot extract the registered domain by mechanically taking the last two labels.** Public suffixes can span multiple labels, and private suffixes vary by list/organization. When grouping data by eTLD+1/registrable domain, use the **Public Suffix List or an updated standard library** with proper IDNA/normalized QNAME handling. For private/internal zones, maintain an **organization-specific zone set** rather than applying Internet eTLD+1 rules to every name.

The **.example** pattern is reserved for documentation; hostnames and IPs here are synthetic. Do not use them to infer that external DNS will return real answers.

## 4. Observation Points and Their Specific Limitations

### 4.1. Telemetry Map by Location

~~~mermaid
flowchart LR
    APP["Application/process"] --> STUB["OS stub/cache"]
    STUB --> DNS["Internal recursive / forwarder"]
    DNS --> AUTH["Authoritative DNS / upstream"]
    APP -. "Process telemetry" .-> EDR["EDR / endpoint logs"]
    STUB -. "Local visibility" .-> HOST["Host/OS DNS events"]
    STUB -. "Packets if not encrypted" .-> NET["CNI / packet sensor"]
    DNS -. "Query/response metadata" .-> RES["Resolver logs / dnstap"]
    AUTH -. "Zone access activity" .-> ALOG["Authoritative logs"]
    NET --> JOIN["Normalization + SIEM"]
    RES --> JOIN
    EDR --> JOIN
    HOST --> JOIN
    ALOG --> JOIN
~~~

Seeing a query at an **authoritative server** does not guarantee knowing the end client directly: the requester may be an intermediate recursive resolver. Seeing a query in a **resolver log** does not guarantee the app did not use a cache. **Each observation point must document its own source identity semantics and coverage.**

### 4.2. Comparison of Data Sources

| Source | Strengths | Weaknesses/Blind Spots |
| --- | --- | --- |
| **Recursive resolver query logging** | Sees QNAME/QTYPE/RCODE for clients traversing the resolver | Query logs can be huge; misses bypasses/caches before the resolver |
| **dnstap or server-supported query–response capture** | Detailed structured DNS events, pipeline-friendly per implementation | Features and event types require configuration and carry overhead |
| **CoreDNS plugin logs/metrics** | Useful for Kubernetes service discovery | Does not automatically attach process/Pod UID if only node/forwarder source is seen |
| **DNS firewall/filtering logs** | Includes policy action/domain verdict | Only sees DNS passing through the filtering engine |
| **Endpoint EDR/DNS telemetry** | Links process, executable, and device where supported | Broad agent privileges, misses unmanaged devices, sampling |
| **Network packet sensor** | Fast when seeing plaintext UDP/TCP/53 DNS | DoH/DoT/DoQ are encrypted; packet loss, asymmetric routing |
| **CNI/eBPF flow logs** | Attaches workload identity, IP/port, policy verdict | Flow-only logs typically lack QNAME without an appropriate L7 parser |
| **Cloud DNS resolver logs** | Scoped to VPC/VNet/project where supported | Field coverage, pricing, retention, and client attribution vary |
| **Authoritative logs** | Observes traffic hitting an authoritative zone | Typically sees recursive resolvers, not the originating requester |
| **Passive DNS feeds** | Historical name↔answers from authorized networks/sources | Sensor bias, freshness, and completeness are hard to assess |

### 4.3. Choosing by Investigation Question

**“Which workload queried an unfamiliar domain?”** Prioritize **endpoint/process telemetry or resolver queries with client attribution**, combined with Kubernetes/asset inventory.

**“Why can't the app resolve names?”** Prioritize **RCODE, latency, DNS server errors, DNSSEC, forwarding, and routing/firewall checks**.

**“Are there queries going to unauthorized external DNS servers?”** Prioritize **host/network/CNI flows + egress enforcement**, because internal resolvers will not see bypassed queries.

**“Which IP did a domain resolve to during a specific time window?”** Use **historical DNS answers/passive DNS** with clear provenance and confidence; do not query current DNS and retroactively assign it to past events.

**“Was data actually exfiltrated?”** DNS query logs only show QNAME content and partial answers. Determining the nature of the data and actual impact requires **application/endpoint auditing, proxy logs, DLP, and incident evidence**.

## 5. Designing an Operable DNS Telemetry Pipeline

### 5.1. Steps from Source to Investigation

~~~mermaid
flowchart TD
    RES["Resolvers / DNS policy engines"] --> COLLECT["Collectors"]
    EP["EDR / endpoint DNS events"] --> COLLECT
    CLOUD["Cloud DNS query logs"] --> COLLECT
    NET["Packet / CNI network telemetry"] --> COLLECT
    COLLECT --> QC["Schema / clock / loss checks"]
    QC --> NORM["Normalize QNAME / QTYPE / RCODE / times"]
    NORM --> ID["Time-aware client/workload enrichment"]
    ID --> DERIVE["Metrics, grouping, baseline and feature extraction"]
    DERIVE --> STORE["Log store / time-series / case records"]
    DERIVE --> DET["Detections + correlation"]
    DET --> TRIAGE["SOC / SRE triage"]
    TRIAGE -. "Feedback: FP/TP/unknown" .-> DET
~~~

A resolver may emit **query events**, **response events**, or both; collectors must not count the same DNS transaction as two queries just because two records exist. Pipeline design must record **event_type and observation_point**.

### 5.2. Minimum Core Fields and Useful Enrichment Fields

**Core fields:**

- **event_time_utc**, **ingest_time_utc**, **sensor_id**, **cluster/site/region**.
- **event_type**: query, response, combined transaction, cache, policy action, timeout.
- **client_address**, **resolver_address**, **transport**, and client port if provided by the source.
- **normalized_qname**, **qtype**, **qclass**.
- **response_rcode** if present; if there is no response yet, use **unknown/pending**, do not assign NXDOMAIN.
- **policy_decision** (allowed/blocked/rewritten) if the resolver performs filtering.
- **collection_health**, **log_schema_version**, **sampling flag**.

**Additional fields:**

- **original_qname**, flags, answers (granularity restricted per use case), TTL, latency.
- **client_device_id / user_id / Pod UID / service account / process path** based on actual telemetry.
- **client_network_zone, site, subnet, NAT/forwarder identity**.
- **response source**, cache hit/miss, upstream resolver, and DNSSEC validation result if available.
- **session/process correlation**, request ID, or sensor-assigned event ID.
- **source confidence**, parser status, and enrichment timestamps.

Uncollected fields must remain **null/unknown**; do not fabricate a **process identity** from a shared NAT IP or treat a hostname as an exact user identity.

### 5.3. An Illustrative Normalized Event

~~~json
{
  "schema_version": "dns.telemetry.lab.v1",
  "event_time_utc": "2026-11-28T09:14:02.130Z",
  "ingest_time_utc": "2026-11-28T09:14:03.012Z",
  "event_type": "dns_transaction",
  "sensor": {
    "id": "resolver-lab-east-01",
    "observation_point": "recursive_client_interface",
    "dropped_events_known": false
  },
  "client": {
    "ip": "10.20.4.17",
    "workload_id": "finance-lab/report-worker",
    "pod_uid": "lab-uid-report-011",
    "attribution_confidence": "high"
  },
  "resolver_ip": "10.20.0.53",
  "dns": {
    "qname": "api.partner.example.",
    "qtype": "A",
    "rcode": "NOERROR",
    "answers": [
      {
        "type": "A",
        "data": "192.0.2.40",
        "ttl_seconds": 120
      }
    ],
    "latency_ms": 18
  },
  "policy": {
    "action": "ALLOW",
    "rule_id": "approved-business-dns"
  }
}
~~~

**All values here are synthetic**, including Pod UID, workload identity, and documentation answer IP. This is not an official schema of any CNI, DNS server, or SIEM. A real resolver may not know Pod UID; in that case, reliable historical enrichment is required.

### 5.4. Proper QNAME Normalization

A normalizer should:

1. Safely store the **raw/original QNAME** in an authorized location when needed as evidence.
2. Normalize letter case according to case-insensitive DNS name comparison rules where appropriate.
3. Consistently handle the **trailing dot** of an FQDN when grouping.
4. Handle **IDNA/punycode** using an appropriate library rather than arbitrary Unicode string substitution.
5. Distinguish **FQDN, internal suffix, registrable domain, and subdomain**.
6. Keep malformed/invalid name flags separate; do not silently “fix” a name and treat it as the raw packet.
7. Enforce data size limits and prevent log injection when QNAME contains special characters in presentation form.

**DNS name structures have label and total-name length limits in wire format.** Labels typically have a 63-octet limit, and total encoded name length is bounded by the DNS protocol. When building a “long names” detector, check **encoded wire length**, not merely visible Unicode character count on screen.

### 5.5. Transaction Grouping and Preventing Double Counting

Example of the same query:

~~~text
09:14:02.130  endpoint DNS_QUERY
09:14:02.132  recursive DNS_QUERY
09:14:02.146  recursive DNS_RESPONSE
09:14:02.151  endpoint DNS_RESPONSE
~~~

This can represent **one logical transaction** observed at two points. Counting four events as four DNS queries inflates rates and volumes. For correlation, use **sensor ID + client/resolver tuple + DNS transaction ID + QNAME/QTYPE + an appropriate time window** when available; a 16-bit DNS ID is **not a globally unique key**, and retries can cause duplicates.

Do not assume every endpoint query always matches a recursive query: **cache hits, forwarding, DNS over HTTPS, and packet loss** make correlation imperfect.

### 5.6. Retention and Granularity Choices

Not every environment needs to retain **all raw DNS answers** for years. A design can separate:

| Data | Purpose | Access Level |
| --- | --- | --- |
| Aggregated metrics per workload/site | Trend observation and alerting | Appropriate SRE/SOC teams |
| DNS query/response metadata for a bounded window | Investigating a recent incident | SOC, controlled administration |
| Suspicious events and enrichment | Case management, replay detection | Investigation team |
| Scoped packet capture | Protocol verification in approved lab/incident | Privileged access, short retention |
| Historical object/device mapping | Tracing owner at a specific point in time | Restricted platform/security teams |

Specific retention periods depend on **risk, laws, contracts, personal data, and budget**; there is no single number valid for every company.

## 6. Attributing DNS Events to the Right Device, Workload, and Process

### 6.1. A Client Address Is Not a Durable Identity

The resolver may see source IP **10.20.4.17**, yet an address:

- May be reassigned by DHCP.
- May be a **NAT or DNS forwarder** representing hundreds of endpoints.
- May be the IP of a Kubernetes Pod that was just replaced and reused.
- May be the node IP of **NodeLocal DNSCache or hostNetwork**.
- May belong to a VPN pool, VDI session, proxy, or shared network appliance.

Therefore, **time-aware identity mapping** is required:

~~~text
DNS event (time, sensor, source IP)
    |
    +-- DHCP/VPN assignment history  →  device/session
    +-- Kubernetes Pod UID history   →  namespace/workload owner
    +-- NAT/forwarder mapping        →  original source if available
    +-- EDR process observation      →  process lineage when supported
    +-- Identity/login telemetry     →  user account/session if grounded
~~~

Do not run **current kubectl get pods** today to attribute last week's DNS flow to whatever workload currently holds that IP.

### 6.2. Kubernetes and NodeLocal DNSCache

A Pod calling a Service often encounters **DNS search suffixes** and may query multiple names before finding a valid one. Depending on the Pod's DNS configuration, **ndots**, search domains, CoreDNS, NodeLocal DNSCache, or custom DNSPolicy can dramatically change QNAME volume and NXDOMAIN rates.

For example, an application querying **payments** in a namespace with search domains:

~~~text
payments.ns.svc.cluster.local.
payments.svc.cluster.local.
payments.cluster.local.
payments.
~~~

This list is illustrative only and **does not reflect a mandatory order or content for every resolv.conf**. Some NXDOMAIN lookups from search expansion **are normal valid behavior**. Detectors must account for **internal domain suffixes, Kubernetes cluster domains, ndots, Deployment rollouts, and the DNS cache path**.

If NodeLocal cache serves queries, CoreDNS might not see all events; conversely, a query from NodeLocal to CoreDNS may log the **source as the node/forwarder** instead of the Pod. Attributing Pod UID requires pod/host-level sources or reliable correlation.

### 6.3. VPN, NAT, and Roaming Endpoints

A laptop using home Wi-Fi, full-tunnel VPN, or split-tunnel VPN may send DNS through **different resolvers**. If you only watch the data-center resolver:

- Devices outside the observation zone may vanish from metrics.
- One public NAT IP may represent many devices.
- VPN lease addresses may change over time.
- BYOD or browsers using their own DoH may not appear.

Distinguish **“no query observed”** from **“device did not perform a DNS lookup”**. Endpoint agent health, VPN session logs, resolver policies, and device enrollment are independent signals to verify.

### 6.4. Process-Level Attribution

EDR or DNS client telemetry can identify:

- Executable/process ID, parent process, and software signature.
- Device ID and logged-on user over a time window.
- Process start time and related network activity.
- DNS API calls or queries observed at the endpoint.

However, you cannot assume a **recursive resolver event** always maps to one process: multiple processes share the **OS resolver/cache**, other apps may use their own DoH, and process IDs are reused. You need process **start time, device ID, and sensor confidence** to avoid misattribution.

## 7. DNS Baselines: Putting Anomalies in Context

### 7.1. Role-Based Baselines Rather Than Network-Wide Thresholds

A **developer workstation** may query hundreds of domains while fetching dependencies; a **domain controller** generates many SRV queries; a **database host** may make very little external DNS; a **Kubernetes node** generates many internal lookups from its workloads. Applying the same **50 NXDOMAIN per 10 minutes** threshold to all of them easily triggers false positives.

Group baselines by:

- **Environment:** prod/staging/dev/lab.
- **Asset role/workload owner:** database, CI runner, webserver, DNS resolver, user laptop.
- **Device management state:** managed/unmanaged.
- **Resolver/site/region** and DNS policy.
- **Namespace/service account**, if attribution is reliable.
- **Time-of-day/weekday**, release windows, batch/CronJob schedules.

Do not build a baseline by assuming **all observed traffic is benign**. Incorporate approved dependencies, incident history, and known faulty or malicious sources before “learning normal.”

### 7.2. Core Metrics

| Metric | Question Answered | Caveats |
| --- | --- | --- |
| **Queries/s (QPS)** | Has query rate changed relative to baseline? | Caching and sampling affect counts |
| **Unique QNAMEs / window** | Are there many previously unseen names? | Search suffixes, CDN/cache busting |
| **Unique registered domains** | Are many new domain families appearing? | Public suffix/IDNA must be normalized |
| **Distinct subdomains per parent** | Are many distinct labels appearing under one domain? | Legitimate telemetry/service discovery |
| **NXDOMAIN ratio** | Is the proportion of nonexistent names rising? | Compute only over responses with known RCODE |
| **SERVFAIL/timeout ratio** | Are resolver/upstream failures rising? | Distinguish outages from suspicious queries |
| **QTYPE distribution** | Has A/AAAA/TXT/SRV/HTTPS mix shifted sharply? | Legitimate services also use TXT/HTTPS |
| **Mean/p95 QNAME length** | Are names unusually long? | App identifiers/UUIDs cause FPs |
| **Subdomain entropy** | Do labels look less structured? | Randomness does not equal attack by default |
| **Time periodicity** | Do queries repeat at regular intervals? | Heartbeats/monitoring are also periodic |
| **Answer IP/ASN churn** | Are destination IPs changing rapidly? | CDN/geo routing/anycast are very common |
| **TTL distribution** | Are TTLs very short or unusual? | Decayed cache TTLs, legitimate providers |
| **Resolver bypass flows** | Are apps using unapproved resolvers? | QNAME is invisible when encrypted |
| **Policy block count** | What are DNS filters/egress rules blocking? | High block counts may just be a client retry loop |

### 7.3. Ratios Must Have the Right Denominator

For example:

\[
\operatorname{NXDOMAIN\ ratio} =
\frac{\text{DNS responses with RCODE=NXDOMAIN}}
{\text{DNS responses with known RCODE in window}}
\]

Do not use **query request count** as the denominator if response events are lost or uncollected, because the ratio will be misleading. **Timeout** transactions require separate metrics; a client may retry and abnormally inflate the denominator.

A host with 2/2 NXDOMAIN (100%) is not necessarily more noteworthy than one with 800/1000 (80%): you need **minimum sample size, absolute count, and asset-role baseline**.

### 7.4. Unique Subdomain Ratio per Parent Domain

To detect a parent domain receiving many varying labels:

\[
\operatorname{unique\ subdomain\ ratio} =
\frac{\operatorname{distinct}(\text{subdomain labels under parent})}
{\operatorname{count}(\text{queries under parent})}
\]

A ratio near 1 can occur because each query uses a **random token/UUID** or certain legitimate telemetry mechanisms. Therefore, also check **volume, QNAME lengths, entropy, workload role, destination reputation, answer/response profile**, and recent application changes.

### 7.5. Calculating Entropy: Informative Signal, Prone to False Alarms

For a label string composed of characters from set \(C\), Shannon entropy can be written as:

\[
H(X)=-\sum_{c\in C}p(c)\log_2p(c)
\]

Where \(p(c)\) is the proportion of character \(c\) in the string. **High entropy** can indicate a label containing a near-random string, however:

- UUIDs, hashes, session nonces, and analytics/correlation IDs legitimately produce high entropy.
- A dictionary-based DGA may not have high entropy.
- Short string lengths make entropy estimates very noisy.
- Punycode and encoding alter character distributions.
- Mixing the full FQDN with common suffixes can dilute the signal in the **suspect label**.

Therefore, **never use a hard entropy threshold to automatically block every domain**. It is best used as a **feature in a multi-signal model**, combined with labeled samples and investigation feedback.

### 7.6. Baselines Must Adapt to Operational Change

A build/deploy, auto-scaling event, service discovery update, vendor migration, or DNS provider outage can sharply shift metrics. Baselines need to:

1. Cover a reference window representative of **weekdays, weekends, batch jobs, and deployments**.
2. Link **change records** and owners.
3. Separate **availability anomalies** from suspected **security anomalies**.
4. Avoid immediately re-learning periods containing an active incident under investigation.
5. Maintain a rollback/tuning plan for detectors after false positives.

**You cannot measure false negatives solely from fired alerts**; you need labeled test datasets, incident retrospectives, and controlled simulated scenarios.

## 8. Detecting Anomalous Queries: Signal Families

### 8.1. Frequency and Temporal Distribution Anomalies

**Signal:** a workload that normally sends only a few DNS queries per minute suddenly spikes severalfold or produces a steady stream of queries over a long period.

**Possible causes:** retry loops, client bugs, DNS amplification/reflection activity within applicable scope, changed application dependencies, scheduled software polling, or malware attempting to maintain contact.

**Required data:** event time, client/workload identity, QNAME group, queries/s, unique names, retry/response profile, process name, and change history.

**Do not conclude malware from a brief burst**: when a machine boots, an application opens many tabs, or a cluster deploys, DNS volume rises naturally. Compare against baselines for the same hour, workload role, and overall resolver query volume.

### 8.2. NXDOMAIN Bursts and DGA-Like Patterns

Some malware uses a **Domain Generation Algorithm (DGA)** to generate numerous candidate domain names, trying to find one that has been registered/controlled. Telemetry may show:

- Many **distinct QNAMEs** with a high NXDOMAIN rate.
- Names with labels that look random or sequentially generated.
- A cluster of queries concentrated from an unusual endpoint/process.
- Sharp deviation from peers running similar software or belonging to the same device group.
- Following a series of failures, one or more names resolving successfully or leading to an investigable connection.

**This is a hypothesis, not a definitive signature.** Dictionary-based DGAs can look “normal”; telemetry/SDKs using identifiers can also exhibit randomness and NXDOMAIN. Combine with **EDR process tree, executable signer, asset role, answers, proxy/flows, and threat intelligence**.

Pattern illustration only:

~~~text
09:00  pc-17 -> 7b2q4p.checks.example.     A  NXDOMAIN
09:01  pc-17 -> 1m9x5n.checks.example.     A  NXDOMAIN
09:02  pc-17 -> 2r8k3v.checks.example.     A  NXDOMAIN

09:00  ci-02 -> artifact-42.build.example. A  NOERROR
09:01  ci-02 -> artifact-43.build.example. A  NOERROR
09:02  ci-02 -> artifact-44.build.example. A  NOERROR
~~~

Both groups vary their labels, but **RCODE, client role, and intent** differ. The names here are **synthetic documentation data** and do not indicate malicious infrastructure.

### 8.3. TXT/NULL/Record-Type Anomalies

DNS TXT records are legitimately used for **SPF, DKIM, domain verification, ACME challenges, service configuration**, and many other purposes. Certain DNS abuse techniques can also use data-bearing record types or unusual patterns.

**Signal to investigate:** a client that normally queries mostly A/AAAA begins sending many TXT queries under a new parent domain, with long QNAMEs and data volumes/answer lengths deviating from baseline.

**Do not treat a TXT lookup as exfiltration.** Evaluate **application purpose, QNAME pattern, volume, network egress, endpoint process, and authorized inspectable content**. When a sensor does not store TXT answers due to privacy policy, do not speculate about unseen payloads.

### 8.4. DNS Tunneling / Exfiltration Candidates

An unauthorized channel may attempt to encode data in **DNS query labels or responses**. Observable indicators include:

- Long, highly variable subdomains under a single parent domain.
- Dense or steady query sequences from a workload with minimal DNS needs.
- High entropy, with label lengths/distributions differing from the client's remaining queries.
- QTYPE/response/record-size combinations inconsistent with the service's history.
- Correlation with file/data reads, suspicious process runtime activity, or network policy violations.
- Rare domains and domain/authoritative infrastructure unrelated to business objectives.

**You cannot prove which data was disclosed merely from labels that “look encoded.”** DNS tunneling can also exist in authorized administrative or lab activities. Confirming data loss requires **investigative authorization, endpoint/application evidence, DLP/auditing, event timelines, and appropriate collection controls**.

### 8.5. Periodic Queries Like Heartbeats or C2-Like Beacons

**Signal:** an endpoint queries a domain at nearly constant intervals, such as every 60 seconds, over many hours. Check:

- **Inter-arrival time** statistics for the same source/domain.
- Variance in intervals between queries.
- Alignment with uptime and process/network status.
- Whether other endpoints running the same software exhibit identical behavior.
- Whether corresponding connections occur after DNS resolution and whether behavior changes when idle.

Legitimate services such as **monitoring agents, auto-updaters, certificate checkers, and service health probes** also query periodically. **Periodic DNS alone is a weak signal**; prioritize alerting when combined with rare domains, unapproved processes, policy denies, and anomalous network behavior.

### 8.6. Fast-Flux-Like Answer Churn

Some abusive infrastructure rotates through many destination IPs over short intervals. Indicators:

- One QNAME returning many different **A/AAAA answers** over time.
- Short TTLs or frequent answer changes.
- Addresses belonging to disparate ASNs/geographies or inconsistent with approved providers.
- Newly seen domains with multiple endpoints connecting to returned IPs.

**CDNs, geo load balancing, anycast, failover, and managed SaaS also frequently change IPs/TTLs.** Only by comparing against **provider, service role, historical DNS, threat intelligence, and process/traffic** can risk be assessed.

**Low TTL alone does not prove fast flux.** TTLs observed from a recursive cache also count down over time or may reflect policy rewrites.

### 8.7. Queries to New Domains Outside the Dependency Graph

A database workload that only needs private DNS suddenly queries a public service name. This could be:

- A legitimate change from an SDK/telemetry library.
- A new package added outside architectural approval.
- A CronJob, monitoring check, or update client.
- Signs of unintended egress, SSRF, or software compromise.

**Corroborating sources:** Deployment/code dependency changes, runtime/EDR events, DNS, HTTP proxy, and cloud egress logs. Measure **new for this workload** rather than solely **new for the entire enterprise**; a common SaaS domain can be highly unusual for a database workload.

### 8.8. Domains Returning Inappropriate IPs

Examples:

- A public hostname unexpectedly returns a **private/link-local address**.
- A critical hostname suddenly points to a different network owner than baseline and provider announcements.
- An internal FQDN returns a public IP during a VPN/split-DNS change.
- A response shows signs of **DNS policy rewrite/sinkhole**, yet the client still opens a connection to an unintended destination.

Possible legitimate causes: **split-horizon DNS, internal CDNs, disaster recovery, cloud private endpoints, or configuration updates**. DNS rebinding/hijacking may be suspected, but **never conclude an attack automatically** from a single changed answer.

Cross-check **resolver identity, DNSSEC validation status if available, DHCP/VPN DNS settings, cloud DNS change audits, TLS server identity, and actual routing**.

### 8.9. DNS Errors and Availability Incidents

Not every DNS anomaly is a security incident. Patterns:

| Indicator | Primary Hypothesis | Verification |
| --- | --- | --- |
| **Widespread SERVFAIL spike** | Resolver/upstream/DNSSEC issue | Resolver health, upstream reachability, validation logs |
| **Timeout spike in one subnet** | Firewall/NAC/VPN route or packet loss | Network flows, drops, DNS path |
| **NXDOMAIN spike during rollout** | Search suffix/ndots, config typo | Pod resolv.conf, deployment diff |
| **REFUSED for a client group** | ACL/resolver policy, split DNS | Resolver decision logs, source attribution |
| **No answer for AAAA while A exists** | Domain/service lacks suitable IPv6 answer | Response type and dual-stack application behavior |
| **p99 latency spike** | Resolver CPU, upstream retry, DNSSEC, cache miss | Cache metrics, upstream latency, capacity |
| **DNS success but app TLS failure** | Certificate/SNI/hostname mismatch | TLS/client logs, actual destination |

A detector should track **security hypotheses** and **service-health hypotheses** separately, then correlate them when evidence warrants. For instance, a client generating many retries during a resolver outage should generally not be classified as tunneling.

## 9. Specific Blind Spots in DNS Telemetry

### 9.1. DNS Caching and Queries Never Reaching Monitored Resolvers

Suppose a client resolved **api.partner.example** at 09:00, then opened many connections within the valid cache lifetime. The resolver may see only one query, while the firewall sees dozens of connections. You must not conclude there was only one application access based on DNS query counts.

Similarly, if an application connects directly by IP or uses a hardcoded hosts entry, it may never query DNS. **DNS telemetry does not completely measure destination reachability.**

### 9.2. DoH, DoT, DoQ, and Applications Using Private Resolvers

~~~mermaid
flowchart LR
    APP["Endpoint application"] --> OS["OS resolver"]
    OS --> ENTERPRISE["Enterprise DNS"]
    APP -. "DoH/DoT/DoQ (if permitted or bypassed)" .-> ENCRYPTED["Other encrypted DNS resolver"]
    APP -. "Direct IP / cached answer" .-> IP["External service"]
    ENTERPRISE -. "Query logs" .-> SOC["SOC"]
    ENCRYPTED -. "No QNAME at enterprise resolver" .-> SOC
    IP -. "Network flow only" .-> SOC
~~~

When a browser uses DoH to an external resolver, network sensors see only an **encrypted HTTPS connection** unless authorized endpoint or DoH-resolver telemetry exists. Do not label every HTTPS connection to an IP as **confirmed DoH**: you need verified endpoint/resolver identity and protocol context.

Controls may include **managed browser/endpoint policies, approved DNS resolvers, egress firewalls, secure proxies, and authorized L7 observability**. You do not need to decrypt all user HTTPS traffic just to obtain DNS telemetry.

### 9.3. Authoritative Visibility and Resolver Attribution

An authoritative server for zone **example** may receive queries from the **organization's recursive resolver**, not the real client. Counting distinct source IPs in authoritative logs and calling them “affected hosts” is wrong.

Conversely, **authoritative DNS query volumes** can be useful for spotting abuse against a zone, provided query paths and caching behavior are factored in.

### 9.4. VPN Split DNS and Private Namespaces

On a remote laptop, internal domains may go via the VPN resolver while public domains go via a local resolver. If DNS policy shifts, the system may observe:

- Internal domains mistakenly sent to a public resolver.
- The internal resolver failing to see application queries.
- Apps failing to resolve when the tunnel drops.
- Software independently using DoH outside the VPN.

Investigating this requires **VPN assignment/policy history, endpoint DNS settings, device/network identity, and resolver logs**, avoiding the assumption that missing data means safe behavior.

### 9.5. Security Mechanisms That Alter Observability

- **DNSSEC:** provides data authentication for DNS records when validated properly; validation failures may manifest as SERVFAIL. It does not encrypt QNAME and is not itself a malicious-query filter.
- **Encrypted ClientHello (ECH):** can limit inferring domains from parts of the TLS handshake; DNS and TLS telemetry must be evaluated according to actual protocol behavior.
- **EDNS(0):** carries protocol metadata, UDP size, and options; do not treat all EDNS options as covert activity.
- **Serve-stale and prefetch:** resolvers may return cached/stale answers or proactively query upstream, causing timing and rates to differ from client intent.
- **DNS policy sinkhole/rewrites:** RCODE/answers may reflect a security control's decision rather than authoritative truth.
- **DNS load balancing/anycast:** the same resolver address may be served by multiple backends; node/region attribution requires corresponding logs.

**Monitoring platforms must clearly state which entity answers which question**, rather than merging sources and treating all events as equivalent.

## 10. Building Multi-Signal DNS Detectors

### 10.1. Detectors Must Define Hypotheses and Observation Conditions

Before writing a rule, specify:

1. **Threat hypothesis:** are you trying to detect DGA-like lookups, tunnel candidates, C2-like periodic queries, resolver bypass, or a DNS outage?
2. **Data source:** resolver logs, EDR, cloud DNS, CNI flows, or authoritative telemetry?
3. **Coverage:** are client identities, record types, response codes, and encrypted DNS fully visible?
4. **Unit of analysis:** source workload, endpoint process, QNAME, registrable domain, time window, or DNS transaction?
5. **Expected benign behavior:** batch jobs, CDNs, update agents, search suffixes, deployments?
6. **Action:** alert, enrich, observe, require manual review, or block per approved policy?
7. **Validation:** positive tests, negative tests, false-positive review, and behavior when sensors lose data?

A rule lacking clarity on **denominator, observation point, or data source** can execute “successfully” yet produce wrong conclusions.

### 10.2. Rule A — NXDOMAIN Spike Accompanied by New Names

~~~text
GROUP dns_transactions BY source_workload, 10-minute window
CALCULATE:
    total_responded = count(rcode is known)
    nxdomain_count  = count(rcode == NXDOMAIN)
    distinct_qname  = count_distinct(normalized_qname)
    baseline_ratio  = learned_nxdomain_ratio(source_role, time_context)

IF total_responded >= minimum_sample_size
   AND nxdomain_count >= minimum_absolute_count
   AND nxdomain_count / total_responded > role_adjusted_threshold
   AND distinct_qname is above source baseline
THEN
    ALERT "Unusual failed DNS name generation candidate"
    INCLUDE source, affected suffixes, top qtypes, change context
    REQUIRE process and domain-context enrichment before escalation
~~~

This is **pseudocode**, not a directly executable rule. There is no universal **10-minute**, count, or ratio threshold across all environments. Test against labeled logs and verify that RCODEs come from **response/transaction events** rather than query-only events.

### 10.3. Rule B — Subdomain Churn and Long-Name Clusters

~~~text
GROUP BY source_identity, parent_domain, time_window
FEATURES:
    number_of_queries
    distinct_leftmost_labels
    distinct_subdomain_ratio
    qname_length_p95
    leftmost_label_entropy_distribution
    qtype_distribution
    observed_rcodes

IF source has no approved high-cardinality DNS dependency
   AND volume and distinct-label features exceed its baseline
   AND long-name/entropy indicators are consistent over multiple windows
THEN
    ALERT "DNS high-cardinality subdomain activity"
    CORRELATE with endpoint process, app data-access and egress flows
~~~

Do not conclude tunneling solely because the **leftmost label** is long: legitimate uses can span multiple labels, payloads can sit across **multiple labels**, and entropy must be interpreted alongside encoding and normalization. This is an **investigation-prompting detector**, not proof that content was exfiltrated.

### 10.4. Rule C — Periodic Queries to Rare Domains

~~~text
GROUP BY source, normalized_domain
CALCULATE:
    inter_arrival_times_seconds = successive_query_time_diffs
    event_count
    median_interval
    interval_variability
    domain_prevalence_across_peer_group

IF event_count >= minimum_observations
   AND periodicity is unusual relative to source role
   AND domain is not an approved heartbeat/update dependency
THEN
    ALERT "Unusual periodic DNS behavior"
    ENRICH with EDR process and follow-up network flows
~~~

A legitimate agent querying every 60 seconds can show very high periodicity. Check **asset role, signed software inventory, domain ownership, and recent changes**. Additionally, malware may use jitter to mask periodicity; absence of regular intervals **does not eliminate risk**.

### 10.5. Rule D — Resolver Bypass

DNS query logs at internal resolvers are **insufficient to detect bypass**; outbound network observation is required:

~~~text
IF source_asset IN managed_assets
   AND outgoing_flow.destination IN known_or_verified_DNS_resolver_set
   AND destination NOT IN approved_resolvers_for_asset
   AND protocol/port behavior matches relevant DNS transport evidence
THEN
    ALERT "Unapproved DNS resolver path candidate"
    INCLUDE policy context, network path, device agent health
~~~

For **encrypted DNS**, simply connecting to a host that provides DoH does not prove a specific request carried DNS; that host may serve multiple applications. Require **verified service evidence, endpoint configuration, or policy context**, and record confidence explicitly.

**Do not infer bypass from the absence of enterprise DNS logs** if the application had a cache hit or issued no queries.

### 10.6. Rule E — Answer Drift on Sensitive Domains

~~~text
FOR each protected_application_domain:
    compare observed_dns_answers_to:
       approved provider / private zone / change record
       expected resolver viewpoint and region
       historical TTL and IP/ASN distribution
    flag unexpected and persistent answer drift
    correlate with TLS hostname/certificate validation and route
~~~

With CDNs and multi-region architectures, **expected addresses must be scoped by provider/region and time**; a “new” IP is not enough to conclude DNS hijacking. Use managed domains, inside/outside VPN resolution paths, and cloud DNS change audits.

### 10.7. Rule F — DNS Availability Anomaly

~~~text
GROUP BY resolver, site, query_type, 5-minute window
METRICS:
    served_transactions
    servfail_count, refused_count
    timeout_count (when visible)
    latency_p50, latency_p95, latency_p99
    recursive_cache_hit_ratio (if available)

IF failure rate and/or latency exceed site-specific SLO
THEN
    PAGE DNS/SRE owner
    CORRELATE firewall, upstream, DNSSEC validation, deployment
~~~

This is a **reliability detector**; it may carry security significance when DNS is attacked or altered, but first and foremost it confirms that name resolution experience is degraded.

### 10.8. Prioritization Rules: High-Confidence vs Exploratory

| Category | Examples | Appropriate Action |
| --- | --- | --- |
| **Clear policy violation** | Managed host calls a confirmed unapproved resolver; egress firewall observes flow | High-priority review, blockable per runbook |
| **Multiple correlated signals** | High NXDOMAIN + domain churn + anomalous process + unexpected external connections | SOC investigation, containment based on evidence |
| **Single weak indicator** | New TXT query, high-entropy label, low TTL | Enrichment/triage, no auto-quarantine |
| **DNS availability incident** | Elevated SERVFAIL across multiple clients on the same resolver | SRE/DNS incident, security joins if suspicious signs appear |
| **Visibility gap** | DoH policy changed, resolver logs stopped, collector dropping events | Restore coverage/verify enforcement |

Severity should factor in **source/destination criticality, number of affected workloads, data privileges, deviation from peer group, attribution confidence, and impact if true**. Never use a single entropy score as grounds to isolate production servers.

## 11. Correlating DNS with Other Security Layers

### 11.1. DNS → Flow → TLS → Application

~~~mermaid
sequenceDiagram
    participant W as Workload
    participant D as DNS resolver
    participant F as Network firewall / flow sensor
    participant P as HTTPS proxy or TLS endpoint
    participant A as Application audit
    W->>D: Query api.partner.example
    D-->>W: Response 192.0.2.40
    W->>F: TCP connection to 192.0.2.40:443
    F-->>P: Flow forwarded per policy
    P-->>A: HTTPS request/app action if authorized
    Note over W,A: Correlation via time + identity + appropriate tuples/IDs
~~~

The diagram shows observation points that can be linked together; **a DNS answer does not guarantee the client used it**. The client may discard the answer, use a cache, pick another A/AAAA record, or rely on a proxy to resolve names. Name→IP correlation **requires time windows, resolver viewpoints, TTL/answer sets, and network source context**.

### 11.2. One Flow Does Not Necessarily Have One DNS Query

| Scenario | Why There Is No 1:1 Mapping |
| --- | --- |
| **OS DNS cache hit** | Connection does not trigger a new query at the resolver |
| **HTTP/2/keep-alive** | Multiple HTTP requests share one TCP/TLS session |
| **CDN shared IP** | Multiple hostnames can point to the same IP |
| **DNS load balancing** | One name returns multiple IPs; client uses only one |
| **Proxy** | Proxy may resolve names on the client's behalf |
| **Forwarder/NAT** | Observed source IP differs from the originating client |
| **Pod IP reuse** | Source identity changes over time |
| **Encrypted DNS** | Network sensors cannot see QNAME |
| **Direct-IP connection** | No hostname lookup required |
| **Background prefetch** | DNS query occurs without a subsequent app connection |

**Do not state “source accessed domain X” merely because the source received DNS answer X** without traffic/app evidence. Safer phrasing: **“source initiated or was recorded in connection with a DNS lookup for X.”**

### 11.3. Endpoint Process Evidence Is Crucial

When a laptop exhibits DNS churn, EDR can tell whether queries belong to:

- A browser profile/tab or an auto-updater process.
- A legitimately signed monitoring/configuration agent.
- A newly executed script/CLI launched from a nonstandard path.
- A child process spawned after opening a document or email attachment.
- A legitimate SDK inside a recently upgraded application.

**A valid process path or signer does not prove absolute safety**, and process identities can be spoofed or partially logged. Still, correlation dramatically reduces false positives compared to looking at QNAME alone.

### 11.4. Egress Control and DNS Policy

An organization may **require endpoints/Pods to use enterprise DNS** and **block direct Internet access** via firewall/NetworkPolicy/secure web gateway. In that model:

- The DNS filter makes policy decisions on queried domain names.
- The egress firewall/proxy prevents direct-IP bypass when configured properly.
- The proxy can inspect destination applications/TLS hostnames within its capabilities.
- DLP/application security determines whether content is permitted to be shared.

**A DNS DENY policy alone does not prevent direct-IP connections.** Conversely, an egress firewall DENY on TCP/443 does not classify suspicious domains: these are defense layers with distinct roles.

### 11.5. Using Threat Intelligence Appropriately

Threat intelligence may contain **malicious domain indicators, passive DNS histories, registration features, reputation, and infrastructure associations**. You should:

1. Verify the **source, age, scope, usage terms, and confidence** of each indicator.
2. Distinguish **historically associated** from **currently malicious**.
3. Avoid mistakenly blocking **shared hosting/CDNs/compromised legitimate infrastructure**.
4. Use approved allow exceptions, avoiding broad whitelisting of all traffic under a wide domain.
5. Combine with **process/user/device context and DNS/flow evidence**.

An old indicator may later be reused by a legitimate service; a new domain lacking reputation **is not inherently malicious**.

### 11.6. DNSSEC Is Not a Reputation System

DNSSEC enables validating resolvers to **authenticate DNS data along a chain of trust**, yet a validly signed domain can still serve abusive infrastructure. Conversely, validation errors can result from operational or zone issues rather than attacks by default.

In telemetry, record **DNSSEC validation results** when supported by the resolver, while avoiding:

- Treating the **AD flag** in any response as absolute proof without understanding trust boundaries.
- Treating unsigned domains as malicious.
- Concluding a SERVFAIL is DNS poisoning without validation logs.

## 12. Detecting DNS Configuration Changes and Bypass Paths

### 12.1. Control-Plane Changes to Monitor

Changes that can cause DNS telemetry to vanish or become inaccurate:

- Modifying DHCP-provided resolver addresses.
- Changing VPN/split-DNS configurations.
- Enabling browser DoH policies outside approved infrastructure.
- Changing Kubernetes **dnsPolicy, dnsConfig, CoreDNS ConfigMap, NodeLocal cache, or CNI egress policies**.
- Modifying cloud private zones, forwarding rules, conditional resolvers, or DNS firewall lists.
- Changing recursive resolver logging levels or exporter/collector endpoints.
- Opening outbound UDP/TCP/53, TCP/853, or external resolver endpoints.
- Switching an application to a public DNS library invisible to endpoint/host logging.

**A successfully deployed change is not necessarily an intentional change.** Verify against source-of-truth, actor, approval, and before/after behavior.

### 12.2. A Detector for “Loss of Visibility”

You cannot rely on **“0 DNS queries = no traffic.”** Design instead:

~~~text
FOR each monitored site/resolver/collector:
    expected_traffic = baseline for active assets and time window
    observed_events = count(sensor events)
    agent_health = heartbeat / export status
    network_activity = independent flow / resolver metrics

IF active_assets > 0
   AND observed_events drop unusually
   AND (agent_unhealthy OR independent_traffic_persists)
THEN
    ALERT "DNS telemetry coverage degraded"
    SET detection_confidence_for_gap_period = low
~~~

This is a **coverage detector**. It cannot reconstruct lost queries on its own; mark the **gap window** in incident timelines and restore the collector/resolver before concluding no suspicious queries occurred.

### 12.3. Blocking Bypass Through Independent Layers

An architecture can:

1. Configure **approved resolvers** for OS/Pods/endpoints.
2. Apply network egress controls to restrict **unapproved DNS paths**.
3. Manage browser/endpoint policies on managed devices.
4. Monitor cloud/VPN/Kubernetes routes and interfaces.
5. Measure DNS coverage as **active assets vs observed assets**.
6. Handle exceptions for services needing specialized resolvers/transports through formal review.

**Do not enable TLS inspection across the entire network merely to read QNAME** when less invasive authorized resolver/endpoint sources exist. Balance visibility, privacy, security, and availability.

## 13. SOC/SRE Workflow: From DNS Alert to Evidence-Based Conclusion

### 13.1. Practical Triage Flow

~~~mermaid
flowchart TD
    A["DNS alert: abnormal query pattern"] --> B["Validate sensor + schema + time window"]
    B --> C{"Sufficient client identity?"}
    C -->|No| D["NAT/forwarder/DHCP/VPN/Pod history"]
    C -->|Yes| E["Enrich asset role / process / change"]
    D --> E
    E --> F{"Availability or operational cause?"}
    F -->|Possibly| G["Resolver / DNSSEC / rollout / cache investigation"]
    F -->|Unexplained| H["Domain/QNAME/answer/time pattern analysis"]
    H --> I["Correlate EDR + flows + proxy + app audit"]
    G --> J["Classify: benign, config fault, suspicious, unknown"]
    I --> J
    J --> K["Owner-approved action + evidence preservation"]
    K --> L["Verify control and update baseline/rule"]
~~~

**Do not automatically isolate a production server over a single TXT query or one long name.** First verify telemetry and business impact. When substantial evidence of compromise exists, apply the approved incident-response runbook.

### 13.2. Step 1 — Validate the Alert and Source Data

Check:

1. Detector/rule version, threshold conditions, and time window.
2. Is the event type a **query**, **response**, **combined transaction**, **policy decision**, or flow?
3. Is there an **actual RCODE from a response**, or a timeout/missing response?
4. Are event times synchronized in UTC, and is there collector/sensor ingest lag?
5. Is the data affected by sampling, double counting, retries, duplicate logs, or resolver caching?
6. Did the alert fire on one resolver or simultaneously across multiple resolvers?
7. Is the client/source identity the originating device/workload or a NAT/forwarder?

If the data is unreliable, **mark confidence as low** and investigate the pipeline before taking actions affecting many users.

### 13.3. Step 2 — Identify the Affected Entity

Given a **DNS source IP at time T**:

- Look up DHCP lease/VPN session history for endpoints if the source is a user machine.
- Use Pod UID, namespace, workload owner, node, and timestamp for Kubernetes.
- For proxies/forwarders, trace original client mappings if logging supports it.
- Cross-reference asset inventory, owner, environment, and data classification.
- With EDR, examine process ancestry and executable signatures/behaviors.

**Do not attribute actions to a specific user solely from a public IP or resolver cache.** NAT and shared devices reduce attribution confidence; gather stronger evidence before personnel actions.

### 13.4. Step 3 — Examine the Pattern, Not Just One Domain

An evaluation checklist:

| Perspective | Questions |
| --- | --- |
| **Timing** | When did it spike? How long does it repeat? Does it align with a deployment/schedule? |
| **QNAME** | Same parent domain or widespread? How long/random are the names? |
| **QTYPE/RCODE** | Mostly A/AAAA, TXT, HTTPS, SRV? NXDOMAIN or SERVFAIL? |
| **Answer** | Do returned IPs/TTLs/ASNs match expected providers/regions? |
| **Asset role** | Database server, build worker, endpoint, or resolver? |
| **Process** | Which process performed the lookup? Is it new or off-allowlist? |
| **Data path** | Are there firewall/HTTP connections after lookup? Direct Internet or proxy? |
| **Data access** | Any suspicious reads/exports/uploads in application audits? |
| **Change context** | Any approved release, vendor move, or policy/DNS config update? |
| **Confidence** | Are there sensor gaps, missing logs, or uncertain client mappings? |

### 13.5. Step 4 — Classify

An investigation outcome should state both a **conclusion and supporting scope**:

- **Benign/expected:** explained by an application, owner, or business workflow matching logs and approved dependencies.
- **Operational misconfiguration:** DNS search loop, invalid hostname, stale resolver config, broken TLS/DNSSEC, upstream outage.
- **Suspicious, not confirmed:** combination of anomaly and unexplained process/domain/flow requiring further collection.
- **Confirmed policy violation:** source used an unapproved resolver/destination with enforcement/audit evidence.
- **Confirmed compromise/exfiltration:** only when investigative evidence demonstrates that behavior, never from entropy or NXDOMAIN alone.
- **Unknown due to visibility gap:** event loss, insufficient NAT mapping, encrypted DNS outside sensors, or unable to attribute source.

**“Insufficient data” is a valid outcome.** Never upgrade suspicion into certainty in an incident report.

### 13.6. Step 5 — Respond and Preserve Evidence

Depending on risk level and procedure:

1. Record **original event references, sensor ID, timestamps, normalized/raw QNAME where permitted, and rule version**.
2. Save **asset owner, process, DHCP/VPN/Pod mappings**, and how identity was attributed.
3. Capture time-correlated **firewall/proxy/EDR/application audit references**.
4. If an unauthorized destination is confirmed, consider scoped **DNS filtering/egress policy/endpoint containment**.
5. Do not purge logs or arbitrarily modify resolver configs before preserving evidence, except for emergency containment per runbook.
6. Assess the impact of blocking: is the hostname **shared infrastructure/CDN** or a business dependency?
7. Close the case only after documenting **root cause/hypothesis, evidence, unknowns, action owner, and outcome**.

### 13.7. Do Not Let the Response Cause a New Outage

If a domain belongs to a shared DNS/CDN provider, blocking the entire domain or IP can disrupt many legitimate services. When controls are needed:

- Prefer **source workload / application scope** over network-wide blocks when evidence is localized to one host.
- Use **time-bound exceptions/quarantine**, testing, and rollback plans.
- Verify the exact authoritative/registrable domain, avoiding overly broad suffix matches.
- Distinguish between blocking QNAME, resolver-level policy, and network-level IP blocking.
- Verify whether clients can still use DNS caches or DoH after a name block; never claim all traffic stopped based solely on a DNS filter.

## 14. Offline Lab: Analyzing Synthetic DNS Events and Avoiding Hasty Conclusions

**Safe scope:** this lab uses **self-generated data** and domain names reserved for documentation. There is no need to query the Internet, scan hosts, send data externally, or create real DNS tunnels. Perform work only on systems you are authorized to use. The analysis commands below are **jq** examples, not production pipeline code.

### 14.1. Data Source Model

Three source groups:

1. **web-01:** a web server querying a few legitimate application-related domains.
2. **dev-01:** a build/dev workstation querying varying artifact names, with some resolution errors.
3. **db-01:** a database server that normally makes minimal external DNS suddenly querying many distinct names under one parent.

The goal is to identify **deviations from baseline**, not to label “db-01 is infected with malware” solely because QNAMEs look random.

### 14.2. JSON Lines Dataset

Copy these lines into a lab file named **dns_lab.jsonl** if you want to run queries locally:

~~~jsonl
{"time":"2026-11-28T09:00:00Z","source":"web-01","role":"web","qname":"api.partner.example.","qtype":"A","rcode":"NOERROR"}
{"time":"2026-11-28T09:00:05Z","source":"web-01","role":"web","qname":"api.partner.example.","qtype":"AAAA","rcode":"NOERROR"}
{"time":"2026-11-28T09:01:00Z","source":"web-01","role":"web","qname":"auth.partner.example.","qtype":"A","rcode":"NOERROR"}
{"time":"2026-11-28T09:00:00Z","source":"dev-01","role":"development","qname":"artifact-101.build.example.","qtype":"A","rcode":"NOERROR"}
{"time":"2026-11-28T09:01:00Z","source":"dev-01","role":"development","qname":"artifact-102.build.example.","qtype":"A","rcode":"NOERROR"}
{"time":"2026-11-28T09:02:00Z","source":"dev-01","role":"development","qname":"artifact-103.build.example.","qtype":"A","rcode":"NOERROR"}
{"time":"2026-11-28T09:03:00Z","source":"dev-01","role":"development","qname":"missing.build.invalid.","qtype":"A","rcode":"NXDOMAIN"}
{"time":"2026-11-28T09:00:03Z","source":"db-01","role":"database","qname":"9f3bx2.status.example.","qtype":"A","rcode":"NXDOMAIN"}
{"time":"2026-11-28T09:00:20Z","source":"db-01","role":"database","qname":"6a8qr1.status.example.","qtype":"A","rcode":"NXDOMAIN"}
{"time":"2026-11-28T09:00:39Z","source":"db-01","role":"database","qname":"x2m7p9.status.example.","qtype":"A","rcode":"NXDOMAIN"}
{"time":"2026-11-28T09:01:04Z","source":"db-01","role":"database","qname":"q7c2h4.status.example.","qtype":"A","rcode":"NXDOMAIN"}
{"time":"2026-11-28T09:01:27Z","source":"db-01","role":"database","qname":"n9v4t8.status.example.","qtype":"A","rcode":"NXDOMAIN"}
{"time":"2026-11-28T09:01:49Z","source":"db-01","role":"database","qname":"8k2z5m.status.example.","qtype":"A","rcode":"NXDOMAIN"}
{"time":"2026-11-28T09:02:05Z","source":"db-01","role":"database","qname":"monitoring.internal.example.","qtype":"A","rcode":"NOERROR"}
~~~

**The .invalid name** illustrates a nonexistent domain; **.example** is reserved for documentation. The NOERROR/NXDOMAIN responses here are **synthetic dataset labels**, not real Internet DNS outcomes. Neither db-01 nor status.example is asserted to be malicious.

### 14.3. Viewing Events in Table Format

~~~bash
# Process only the offline JSONL file just created.
jq -r '[.time, .source, .qname, .qtype, .rcode] | @tsv' dns_lab.jsonl
~~~

This task sends no network queries. If **jq** is not installed, do not install tools on a production system unnecessarily; use an approved JSON reader in the lab.

### 14.4. Counting NXDOMAIN by Source

~~~bash
jq -s '
  group_by(.source)
  | map({
      source: .[0].source,
      total: length,
      nxdomain: (map(select(.rcode == "NXDOMAIN")) | length),
      unique_qnames: ([.[].qname] | unique | length)
    })
  | map(. + {
      nx_ratio: (if .total > 0 then .nxdomain / .total else null end)
    })
' dns_lab.jsonl
~~~

Expected output from this dataset:

| Source | Total Transactions | NXDOMAIN | Unique QNAME | NXDOMAIN Ratio |
| --- | ---: | ---: | ---: | ---: |
| **web-01** | 3 | 0 | 2 | 0% |
| **dev-01** | 4 | 1 | 4 | 25% |
| **db-01** | 7 | 6 | 7 | approx. 85.7% |

**The high ratio on db-01 warrants follow-up**, yet the dataset contains only 14 synthetic events with no historical baseline. Do not use these numbers to set production thresholds.

### 14.5. Grouping by Role to Detect Peer Outliers

When multiple devices share the same role, you can compute **median/percentile metrics across the peer group**. In this small lab, the **database** role has only one host, so there is **insufficient peer data** to establish a stable norm.

An analytical framing:

~~~text
feature source=db-01:
  nx_ratio = 6/7
  unique_qnames = 7
  queries to status.example = 6

Questions:
  Is db-01 expected to perform external DNS lookups?
  Which process initiated them?
  Did a deployment or agent update occur?
  Does network flow evidence show a follow-up connection?
  Is resolver/client attribution reliable?
~~~

### 14.6. Identifying Gaps and Permissible Conclusions

A good lab summary:

> “db-01 showed a high NXDOMAIN ratio and unique-name count during 09:00–09:02 compared to the other two sources. Need to verify role, owner/process, resolver mapping, and change records. Cannot yet conclude DGA, DNS tunneling, or data exfiltration from this sample.”

This is **evidence-based** writing: stating **what was measured**, **hypotheses**, and **missing evidence**.

### 14.7. Data Sensitivity Testing

Never inject real user emails, device serials, tokens, or customer names into a **subdomain** to “test DLP.” To verify masking capabilities, use synthetic strings unrelated to real people, then confirm the log pipeline does not retain raw payloads outside approved scope.

## 15. Authorized Lab: Testing Resolution Paths and Telemetry Capabilities

### 15.1. Preparation

This lab applies only inside an **authorized test VM, container/cluster, or lab network**. The goal is to issue **a small number of normal DNS questions** to a test resolver, cross-check logs, and measure coverage. Do not generate floods of names to stress resolvers, perform unauthorized zone transfers, or embed secrets in QNAMEs.

Preparation:

| Entity | Example | Must Verify |
| --- | --- | --- |
| **Lab client** | VM web-lab-01 or Pod dns-lab | Authorized to issue approved test queries |
| **Lab resolver** | authorized enterprise resolver | Query logging/metrics enabled appropriately |
| **Lab zone** | internal app.lab.example | Record prepared by the owner |
| **Log backend** | test SIEM/collector | Correct sensor/client IDs, time/RCODE |
| **Network sensor** | CNI/host flow along path | No event loss or explicit sampling indicator |

These are placeholder names for instruction. Do not assume **app.lab.example** exists on public DNS; without an internal zone, use only domains/records provided by the lab owner.

### 15.2. Checking Client DNS Configuration

On a Linux lab host, **read-only** commands:

~~~bash
cat /etc/resolv.conf
ip -br address
ip -4 route show
ip -6 route show
~~~

This identifies the DNS servers and search domains currently seen by the client. Note that **/etc/resolv.conf** may be generated by systemd-resolved/NetworkManager, DHCP, container runtimes, or Kubernetes; it does not necessarily show the entire upstream resolver path. Minimal images may lack some utilities.

### 15.3. Bounded DNS Queries

Only when using a **real lab resolver and FQDN**:

~~~bash
# Replace <lab-resolver-ip> and app.lab.example with authorized values.
# One short query for an A record; does not fetch application content.
dig @<lab-resolver-ip> app.lab.example. A +time=2 +tries=1

# Query AAAA to check dual-stack; absence of AAAA can be normal.
dig @<lab-resolver-ip> app.lab.example. AAAA +time=2 +tries=1
~~~

**The dig command sends network queries**, rather than merely reading configuration. Therefore, run it only in authorized environments; do not use nonexistent placeholder addresses/names as acceptance criteria.

Check:

1. Did the log record the exact QNAME/QTYPE?
2. What is the **RCODE**, and does it match the zone configuration?
3. Did the **client IP** at the resolver match the endpoint, a forwarder, or NodeLocal cache?
4. Was response latency consistent between dig and the resolver within measurement tolerances?
5. How many pipeline events did one client question produce?
6. Can **Pod UID/process** be attached with supporting evidence, or only the source IP?

### 15.4. Do Not Equate an NXDOMAIN Response with a Policy Block

In a lab environment, you can query a nonexistent name chosen by the owner and expect **NXDOMAIN** when the resolver works normally. However:

- A DNS security product may **sinkhole/rewrite** the response instead of returning NXDOMAIN.
- A private zone with wildcards, split-horizon, or forwarding may return a different response.
- NODATA and NXDOMAIN differ; inspect QTYPE and answer/authority sections.
- Timeouts or SERVFAIL do not mean the same thing as NXDOMAIN.

**Expected results must be grounded in actual resolver and zone configuration**, not an assumption that “a strange-looking name always returns NXDOMAIN.”

### 15.5. Read-Only Kubernetes/DNS Server Inspection

In a lab cluster with appropriate RBAC:

~~~bash
# DNS service Pods and deployment inventory if that namespace is viewable.
kubectl get pods -n kube-system -o wide
kubectl get services -n kube-system

# DNS config from a lab Pod; replace with the actual Pod name.
kubectl describe pod -n dns-lab <pod-name>

# Egress policies that could block the path to the resolver.
kubectl get networkpolicies -n dns-lab
~~~

These commands do not directly prove that DNS queries were logged or that NetworkPolicies are enforced; verify **CNI flow verdicts, resolver access logs, and actual Pod DNSPolicy/dnsConfig**.

Do not inspect all production CoreDNS logs without scope, as they may contain **internal service names and personal/customer information**. When the platform supports filtering by namespace/source/time and RBAC, prefer scoped queries.

### 15.6. Deliberately Comparing Sensor Points

A possible lab verification matrix:

| Observation Point | Expectation | When Missing |
| --- | --- | --- |
| **Endpoint** | Process query event (if supported by EDR) | Check agent/OS cache/telemetry scope |
| **Pod/host sensor** | DNS flow to approved resolver | Check namespace, interface, packet sampling |
| **Recursive resolver** | Query event or cache/response event | Possible NodeLocal hit or alternate resolver |
| **Authoritative** | May see upstream query if uncached | Not required to see one query per client |
| **SIEM** | Event normalized with correct client/sensor/time | Check queue, parser, collector, auth |

**Observing “no authoritative event” during a recursive cache hit does not mean the sensor is broken.** Labs must define **clear expectations per measurement point**.

### 15.7. Testing Telemetry Loss

In staging/lab with infrastructure owner approval, you can simulate a collector losing its input or briefly stop sensor export **without disrupting DNS service**. The goals are:

- The **coverage gap** detector fires an alert.
- Other security alerts do not report “normal” from missing data.
- When the pipeline recovers, backlog/ingest lag is recorded.
- Without replay for the gap period, incident timelines clearly document the blind spot.

**Never intentionally disable production logging or DNS resolvers for testing** without a maintenance window and explicit approval.

## 16. Case Study: Post-Rollout NXDOMAIN Spike or DGA?

### 16.1. Context

An organization operates two environments:

- **Production shop cluster:** ordering Pods use CoreDNS and NodeLocal DNSCache.
- **Endpoint fleet:** employee laptops running EDR and accessing the Internet via approved DNS resolvers.

Dashboard alert:

> “NXDOMAIN ratio spiked from 6% to 47% in 15 minutes, accompanied by a rise in unique QNAMEs.”

These are **synthetic case-study figures**, not real observations. Avoid immediately concluding the entire cluster or user fleet is compromised.

### 16.2. Simulated Timeline

| UTC | Source | Fact |
| --- | --- | --- |
| 09:00 | GitOps | Rollout of checkout v2 service with updated service name configuration |
| 09:02 | CoreDNS metrics | NXDOMAIN increases from sources across several nodes/pods |
| 09:03 | Resolver logs | Multiple lookups from checkout-api using search domains |
| 09:04 | App traces | Checkout sees rising dependency lookup errors |
| 09:05 | CNI network | No unexpected external egress from checkout within measured coverage |
| 09:06 | EDR endpoint | An unrelated employee laptop also issues high-entropy QNAMEs, outside checkout namespace |
| 09:08 | Config diff | Checkout app calls a nonexistent service name |
| 09:10 | SOC | Splits into two separate hypotheses and two investigation owners |

### 16.3. Analyzing the Checkout Issue

**Plausible explanation:** checkout v2 misconfigured a service name, causing the resolver to perform search suffix expansion and return NXDOMAIN. Evidence:

1. NXDOMAIN began immediately after the rollout.
2. QNAMEs carry internal suffixes and relate to the same dependency.
3. App logs record name resolution errors.
4. Source Pod UIDs map directly to the checkout v2 Deployment.
5. Unrolled Pods do not show the same pattern.

This is an **availability/configuration issue** supported by evidence, not DGA merely because the NXDOMAIN ratio rose.

**Remediation:** fix the dependency name in the source-of-truth, perform a canary rollout, and confirm DNS success and app health. Do not block internal suffixes or isolate checkout Pods without evidence of compromise.

### 16.4. Analyzing the Separate Endpoint Event

The employee laptop generated many high-entropy QNAMEs under a parent domain absent from the approved software inventory. This fact alone is **insufficient to conclude malware**. The SOC should:

- Inspect EDR **process tree, signer, start time, and recent downloads**.
- Check whether the parent domain belongs to browser telemetry or enterprise software.
- Examine **response RCODEs, distinct-label ratio, and timing**.
- Check for follow-up outbound connections to returned IPs.
- Check endpoint DNS settings/DoH policy and resolver coverage.
- Review asset role/user environment and recent change events.

If a suspicious process, policy-violating outbound traffic, and signs of compromise emerge, escalate the incident per runbook. If it turns out to be a newly approved agent, **tune the detector by role/software**.

### 16.5. Lesson on Correlation

A resolver-wide dashboard can mix together:

- Broken Kubernetes DNS search expansion.
- Legitimate browser/EDR agent telemetry.
- Genuinely suspicious endpoint DNS queries.
- Forwarder retries following upstream errors.

**Never investigate or execute containment from a single resolver-wide KPI.** Group by **asset/workload, QNAME suffix, process, event time, and data source**.

### 16.6. Case Practice Questions

1. Why does a 47% NXDOMAIN ratio not prove DGA on its own?
2. How can you verify the checkout failure came from the rollout?
3. Why might a CoreDNS source IP not be the actual Pod?
4. When clients query short names with search suffixes, how should they be grouped?
5. Which field indicates the query received a DNS response rather than timing out?
6. Why does a DNS A answer not prove the app connected to that IP?
7. What legitimate software can produce high entropy on an endpoint?
8. What non-DNS evidence is required to confirm exfiltration?
9. When a sensor loses part of its data, how should confidence be reported?
10. Why is “block the unfamiliar domain” the wrong fix for checkout?

**Hints:** (1) baseline/search expansion/operational context; (2) GitOps, Pod UID, app logs, event time; (3) NodeLocal/forwarder/NAT; (4) separate internal suffixes from the root dependency; (5) response RCODE and event_type; (6) caching/unused answers/proxy; (7) updaters/telemetry/analytics; (8) app/endpoint data auditing, flows, DLP; (9) document gaps and unknowns without guessing; (10) fix configuration and verify resolver/app health.

## 17. Securing the DNS Pipeline and Protecting Privacy

### 17.1. DNS Queries Are Not Harmless Data

Query names can inadvertently contain **customer IDs, hostnames, internal system names, device names, service paths, UUIDs, or even tokens in poorly designed applications**. Consequently, DNS telemetry can expose:

- User/team service-access habits.
- Internal zone names, cluster names, and system architecture.
- Activity schedules and application dependency graphs.
- Sensitive data embedded inside DNS labels.

Do not retain raw DNS logs indefinitely just because they are metadata. Define **purpose, access control, retention limits, masking, encryption, and legal/policy basis**.

### 17.2. Minimizing Unnecessary Collection

1. Prefer **aggregated metrics by service/role/sensor** for broad dashboards.
2. Use an **access-controlled event store** for granular QNAME/device attribution.
3. Filter/mask labels known to contain identifiers when not needed as evidence; enforce consistent policy without corrupting forensic integrity.
4. Never place raw **usernames, cookies, or access tokens** in tag/metric labels.
5. Consider **pseudonymizing** client/user IDs in aggregate dashboards.
6. Bound retention based on classification, incident needs, and organizational obligations.
7. Audit who reads/exports DNS logs, especially during individual investigations.
8. Separate **resolver administration** privileges from **investigative log deletion** privileges where integrity guarantees are required.

### 17.3. Protecting DNS Collectors

Collectors may need network access and API credentials to read telemetry. Protect them using:

- Least-privilege identities/credentials, rotation, and secure secret storage.
- Encrypted/authenticated connections to log backends.
- ACLs/network policies on export paths.
- CPU/memory/queue/retention limits and backpressure handling.
- Versioned parsers/schemas with rollback paths on upgrades.
- Alerts for expiring certificates, dead agents, or rising dropped events.
- No arbitrary Internet egress for collectors merely “to ship logs.”

**A compromised collector can observe many asset names and DNS behaviors.** Prefer lightweight, narrowly scoped agents with regular privilege reviews.

### 17.4. Evidentiary Data for Investigations

When records must be retained longer for an incident:

- Record **original source, event time, ingest time, sensor/version, and normalization transforms**.
- Store references/hashes and enforce access controls in the investigation repository.
- Never alter raw events to fit a hypothesis; keep normalized views separate.
- Document **telemetry gaps, source identity confidence, and inference logic**.
- Restrict PCAPs and response payloads containing sensitive data; collect strictly within approved scope.

**Log fidelity and explainability of data** matter more than the sheer number of fields collected.

## 18. Phased Deployment of DNS Anomaly Monitoring

### Phase 1 — Select Use Cases and Sources

Do not turn on system-wide logging at maximum verbosity before knowing what questions you need to answer. Start with:

- **DNS availability:** rising SERVFAIL/timeout/latency on resolvers serving production.
- **DNS policy violations:** devices/workloads using unapproved resolvers.
- **Security anomalies:** NXDOMAIN + high-cardinality names deviating from baseline on sensitive workloads.
- **Investigation support:** ability to look up QNAME/time/source with sufficient confidence.

Inventory sources: endpoint/EDR, office DNS, VPN DNS, cloud resolvers, Kubernetes CoreDNS/NodeLocal, service mesh, egress firewalls, and authoritative providers. Explicitly document **encrypted DNS scope**.

### Phase 2 — Map Identity and Datapaths

Diagram:

~~~text
Device / workload / process
    |
    +-- OS stub/cache
    |    +-- enterprise resolver
    |    +-- VPN conditional resolver
    |    +-- NodeLocal DNSCache -> CoreDNS
    |    +-- approved encrypted DNS resolver
    |
    +-- flow to a destination resolved from cache
    +-- direct IP connection (DNS-independent)

Evidence:
  DHCP/VPN leases, Pod UID history, EDR, NAT/forwarder mappings,
  resolver logs, egress flow verdicts, policy change audit
~~~

If original identity is missing, **set explicit source_attribution_confidence** and never generate alerts accusing a process or user from a shared NAT IP.

### Phase 3 — Build Schema and Validate Data

Normalize event_type, QNAME/QTYPE/RCODE, resolver/client, timestamps, answer summaries, and policy decisions. Test that:

1. The same query is not **double-counted** across request/response records.
2. Missing responses are not labeled **NXDOMAIN**.
3. **NOERROR/NODATA** is distinguished from NXDOMAIN.
4. **Caching, sampling, truncation, and DNS over TCP** are flagged where supported by the source.
5. Source identity matches DHCP/Pod/VPN time windows.
6. The log pipeline alerts on lost or delayed data.

### Phase 4 — Establish Role-Based Peer Baselines

Choose appropriate time ranges:

- Representative weekdays/weekends and workload cycles.
- Release/deployment/batch and incident windows.
- Asset types, office/VPN/remote, namespaces, and regions.
- Varying DNS policies and resolver configurations.

Never allow models to immediately retrain over unexplained incident periods, risking **normalizing malicious behavior**. Build **owner-verified dependency allowlists** rather than blanket whitelists across a broad public suffix.

### Phase 5 — Build Hypothesis-Driven Detectors

Start with verifiable rules:

1. Unapproved resolver paths backed by firewall/EDR evidence.
2. DNS availability SLO failures.
3. New parent domains from sensitive workloads.
4. NXDOMAIN spikes with minimum sample sizes.
5. Multi-signal DGA/tunneling/beacon candidates.
6. Answer drift for domains with clear ownership.

Each detector requires **an owner, expected inputs, severity, response procedure, known limitations, and test cases**.

### Phase 6 — Run Shadow Mode / Triage

Where the pipeline allows, alert before auto-blocking:

- Review false positives from build systems, monitoring, CDNs, telemetry, and autoscaling.
- Verify sensor coverage and thresholds.
- Measure **alert volume, actionable findings, and investigation cost**.
- Check differences after DNS/EDR/CNI upgrades.
- Ensure a detector never blocks the **resolver or SOC telemetry itself** due to its own unusual query patterns.

### Phase 7 — Integrate Controlled Response

Permitted actions may include:

- Routing alerts to the right SOC/SRE owner.
- Opening a case with events + timeline + confidence.
- Collecting bounded additional logs with approval.
- Temporarily adjusting DNS firewall policies or egress rules per runbook.
- Endpoint isolation or credential response when multiple lines of compromise evidence exist.
- Monitoring recovery, false-positive rollback, app health, and availability.

**Do not auto-block every newly observed domain** in production environments with rapidly changing dependencies. Policy enforcement requires understanding **scope, business criticality, and data provenance**.

### Phase 8 — Maintain and Re-Verify

After upgrades:

- Did DNS server/CoreDNS/BIND/Unbound/PowerDNS versions or log formats change?
- Did cloud provider logging features, pricing, or data fields change?
- Did DHCP/VPN, managed browser DoH settings, or endpoint agent policies change?
- Does IPv6/DoQ/QUIC/HTTPS RR behavior affect coverage?
- Did Kubernetes workload ownership labels or NodeLocal rollouts skew attribution?
- Are there new assets lacking collectors, retention, or identity mappings?

**Do not maintain detectors merely by tweaking thresholds.** Verify **coverage, parsers, enrichment, false positives/negatives, and rule intent**.

## 19. Dashboards, Effectiveness Evaluation, and Acceptance

### 19.1. Audience-Specific Dashboards

| Audience | Required Views |
| --- | --- |
| **Network/DNS SRE** | Query rate, NXDOMAIN/SERVFAIL, response time, cache hit, upstream failures, resolver health |
| **SOC** | Suspicious sources, new domains, high-cardinality queries, denied DNS policy, cross-sensor correlations |
| **Platform/Kubernetes** | Query rate per namespace/workload, Pod UID attribution, CoreDNS/NodeLocal coverage, CNI policy drops |
| **Endpoint team** | Device/process DNS activity, unmanaged/roaming coverage, policy bypass, EDR agent health |
| **Cloud security** | Resolver rule changes, private zones, outbound paths, DNS firewall/flow logs |
| **Data protection** | Suspected data exposure via sanctioned/unsanctioned paths, application/DLP correlation |

**Never let the SOC dashboard become a place where anyone can browse individual DNS histories.** Enforce granular RBAC, aggregated views, and access auditing.

### 19.2. Operational Detector Metrics

| Metric | Usage | Caution |
| --- | --- | --- |
| **Coverage ratio** | Active assets with DNS/endpoint visibility / in-scope active assets | Define active assets and source confidence |
| **Detection latency** | Event time → alert time | Separate ingest lag from rule processing |
| **Alert precision** | TP/(TP+FP) on labeled cases | Never automatically classify unknown as FP or TP |
| **Recall (estimated)** | TP/(TP+FN) on ground-truth test sets | FNs outside test sets are usually invisible |
| **False-positive workload** | Alerts/hour or triage hours spent | Prioritize operational cost, not just percentages |
| **Data loss rate** | Sensor dropped events/ingest failures | Intentional sampling must be tracked separately |
| **Attribution completeness** | Events with reliable source identity | Do not confuse “has IP” with “has user/Pod UID” |
| **Parser/schema error rate** | Malformed logs per source/version | Upgrades can cause silent data loss |
| **Time-to-containment** | Time from confirmed incident to active control | Do not apply to unconfirmed anomalies |
| **Availability impact** | Service outages caused by detectors/policies | Overblocking can be dangerous |

### 19.3. Do Not Report Fake Recall Without Ground Truth

Suppose a detector flags 50 events; the SOC confirms 10 as malicious, 20 as benign, and leaves 20 as **unknown**. You cannot announce “precision = 10/50 and recall = 100%” while unknowns remain and **undetected events** have not been measured.

A more accurate report:

~~~text
Alert cases: 50
Confirmed true positive: 10
Confirmed false positive: 20
Unresolved/unknown: 20
Detection coverage: specified sensor population and time range
Recall: not estimated from these alerts alone
Next validation: labeled datasets and controlled negative tests
~~~

**Label accuracy and explicit data scope** matter far more than attractive ratios lacking valid denominators.

### 19.4. Technical Acceptance Checklist

| Item | Acceptance Question | Evidence |
| --- | --- | --- |
| **Inventory** | Are resolvers/forwarders/DoH paths and scope mapped? | Architecture + asset list |
| **Source instrumentation** | Are query/response event types logged accurately? | Test logs per sensor |
| **Normalization** | Are QNAME/RCODE/QTYPE canonical with no double counting? | Parser tests and sample records |
| **Timing** | Are event/ingest times and clock sync verified? | Lag/clock metrics |
| **Device identity** | Is DHCP/VPN lease timeline resolution accurate? | Temporal mapping tests |
| **Pod identity** | Are old flows prevented from attaching to reused Pod IPs? | Pod UID/history checks |
| **Cache and forwarding** | Are cached queries and forwarder sources distinguished? | Resolver path test |
| **Encrypted DNS** | Is DoH/DoT/DoQ coverage explicitly stated? | Endpoint/proxy policy inventory |
| **RCODE semantics** | Are NXDOMAIN vs NODATA vs SERVFAIL/timeout clear? | Unit tests and lab responses |
| **Baseline** | Scoped by asset/workload role and deployment cycles? | Baseline report and owner |
| **Multi-signal detection** | Are DGA/tunneling hypotheses correlated? | Labeled tests and review |
| **Operational alerts** | Do resolver outages alert separately from security anomalies? | SRE test and dashboard |
| **Policy bypass** | Are external DNS paths and direct-IP flows visible? | CNI/firewall/EDR evidence |
| **Collector health** | Does log loss trigger a coverage alert? | Synthetic event/loss test |
| **Privacy** | Are secrets/PII prevented from excessive exposure? | Access review and retention policy |
| **Investigation playbook** | Are owner, source confidence, and triage flow defined? | Case template |
| **Block safeguards** | Do shared/CDN domains have review and rollback? | Change approval + negative test |
| **Maintenance** | Are CNI/DNS/EDR upgrades regression-tested? | Versioned test history |

### 19.5. Decision Questions Before Allowing Auto-Block

Before moving a detector from alerting to blocking, answer:

1. Is the **false-positive impact** on payments, identity, DNS, and cloud dependencies measurable?
2. Does the rule rely on **multiple signals** or a single weak entropy/TTL threshold?
3. Can a **DNS resolver** block be bypassed via direct IP or DoH?
4. Is the domain a dedicated malicious host or a **shared public service**?
5. Are change review, scope, TTL/exceptions, rollback, and an owner defined?
6. When revoking an endpoint's access, is evidence preserved and business impact minimized?

**Automated response requires higher confidence than automated observation.** An alert can be a hypothesis; a block can immediately impact customers and systems.

## 20. Self-Check Questions with Suggested Answers

**1. What does DNS telemetry help the SOC accomplish that IP/port flow logs cannot always do?**

It provides **QNAME/QTYPE/RCODE, answers, and name resolution behavior**, helping identify which services a source is asking about at authorized observation points. However, a DNS query does not prove the client connected successfully.

**2. Why must DNS query counts not be equated with website visits?**

Because OS/recursive caches, retries, prefetching, and persistent HTTP connections create a non-1:1 relationship between DNS lookups and HTTP requests.

**3. Does a recursive resolver always see the originating Pod/device address?**

No. NodeLocal caches, DNS forwarders, NAT, or VPNs can make it see only an intermediate source. Temporal mapping and endpoint/host sensors are needed for attribution.

**4. Can an authoritative DNS server identify the end user solely from source IP?**

No. It normally sees upstream recursive resolvers as clients; architecture and logging must be examined before attributing.

**5. How does NXDOMAIN differ from NODATA?**

NXDOMAIN indicates the queried name does not exist according to the response; NODATA is a **NOERROR response containing no records of the requested type**, even though the name may exist.

**6. Does SERVFAIL prove DNS poisoning on its own?**

No. It can stem from upstream errors, DNSSEC validation failures, misconfigurations, or many other issues; server/resolver logs are required.

**7. What RCODE does a timed-out DNS query have?**

A timeout is not an RCODE returned by a server. Without a response, **response_rcode should be unknown/missing**, never NXDOMAIN or SERVFAIL.

**8. What does DNSSEC protect, and what does it not protect?**

DNSSEC authenticates the integrity/origin of DNS data along a chain of trust when validated properly; **it does not encrypt QNAME**, does not stop apps from calling signed malicious domains, and does not replace a firewall.

**9. How do DoH/DoT/DoQ affect telemetry?**

They encrypt DNS payloads over the network, so packet sensors outside the decrypting endpoint cannot read QNAME. **Endpoint/resolver telemetry** or network metadata with clearly stated limitations is required.

**10. Why does “no DNS queries at the enterprise resolver” not prove an endpoint is not accessing the Internet?**

The client may use caches, hosts entries, direct-IP connections, alternate resolvers, or encrypted DNS paths.

**11. Why are TXT queries not automatically DNS tunneling?**

TXT has many legitimate uses including SPF, DKIM, domain verification, and ACME. You must inspect **volume, source role, name/answer patterns, and process/application context**.

**12. Is high Shannon entropy in a DNS label enough to conclude DGA?**

No. UUIDs, hashes, telemetry IDs, and cache busting can have high entropy; dictionary-based DGAs can have low entropy. Entropy is only one feature.

**13. If a source has 1 NXDOMAIN out of 1 query, is a 100% ratio more alarming than 800/1000?**

You cannot compare ratios alone; minimum sample size, absolute count, baseline, and source role are required.

**14. Why can search suffixes in Kubernetes generate many NXDOMAIN responses?**

Resolvers may try short names appended with configured suffixes per ndots rules. Nonexistent intermediate names legitimately produce NXDOMAIN.

**15. Why must Pod IPs be bound to event timestamps and UIDs?**

Pod IPs are reused; querying historical logs by current IP easily attributes past activity to the wrong workload.

**16. If a client queries an A record and receives two public IPs, does that mean it connected to both?**

No. A DNS answer only provides choices; the client might pick one IP, use neither, or go through a proxy.

**17. Why is a low TTL insufficient to prove fast-flux?**

CDNs, failover, and provider routing use short TTLs; TTLs seen through caches also count down. Historical answers, provider context, and network evidence are needed.

**18. Is a “periodic query every 60 seconds” definitely a C2 beacon?**

No. Health checks and monitoring agents are also periodic; combine domain prevalence, process, destination, and asset role.

**19. Does a NOERROR result mean the application request succeeded?**

No. HTTP/TLS/network policies/application authorization can still fail.

**20. When a DNS response returns an unexpected IP, what must be verified?**

Resolver viewpoint, split DNS/private zones, cloud DNS change history, CDN/provider behavior, DNSSEC/trust, and TLS destination identity. Never conclude hijacking from a single changed IP.

**21. Why should registered domains not be extracted using the last two QNAME labels?**

Public suffixes can contain multiple labels and private/internal zones follow separate rules. Use the Public Suffix List or an appropriate zone registry.

**22. What hypothesis is suggested by high NXDOMAIN RCODEs across many Pods right after a rollout?**

Possible misconfigured service name, DNS search expansion, or upstream issue; inspect Deployment/Pod UIDs, resolver logs, and app traces before assuming DGA.

**23. Why can a single DNS transaction generate multiple log records?**

Because endpoints, network sensors, resolver query logs, and response logs may all observe it; record event_type/observation_point and apply deduplication/correlation.

**24. Can the DNS transaction ID alone serve as a global event key?**

No. The DNS ID is a short field scoped to a connection/transaction; retries and multiple clients collide. Combine sensor, tuples, QNAME/QTYPE, and an appropriate time window.

**25. What makes a DNS alert actionable?**

It provides **source identity/confidence, timestamp, QNAME group, RCODE/metrics, baseline, rule ID, correlations, business owner, and unknowns**, along with triage/rollback guidance.

**26. Why should you avoid blocking a CDN IP solely because one domain behind it is suspicious?**

The IP may host many legitimate services; broad blocking risks outages. Evaluate **host/service-specific policies, provider context, and scope**.

**27. How does an out-of-policy DNS flow differ from an exfiltration investigation?**

An out-of-policy flow can demonstrate a **connection-path policy violation** when attribution/enforcement is reliable; proving **data theft** requires data access/application audits, DLP, content evidence, and timelines.

**28. Why are collector health metrics needed alongside DNS QPS?**

QPS can drop to zero because the sensor or log exporter stopped, not because clients stopped querying. Heartbeats, loss rates, and independent activity expose coverage gaps.

**29. Are DNS logs inherently non-personal data?**

No. QNAMEs and source identities can reveal user behavior and identifiers; apply data minimization, access control, retention limits, and privacy reviews.

**30. When is DNS anomaly detection considered complete?**

When it has **clear sensor scope and blind spots, proper schemas, time-aware identity, role-based baselines, tested detectors, SOC/SRE runbooks, telemetry health monitoring, privacy controls, and post-incident validation**—not merely a dashboard chart of NXDOMAIN counts.

## 21. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| “Every network connection must be preceded by a fresh DNS query.” | Caches, proxies, hosts files, direct IPs, and connection reuse may generate no new query. |
| “Resolver saw a query, so the user opened the website.” | A lookup does not prove a connection or application action. |
| “One DNS query equals one network request.” | Caching layers and transaction logging create different counts. |
| “NXDOMAIN always means malware.” | Typos, search suffixes, deployments, or misconfigurations also produce NXDOMAIN. |
| “NXDOMAIN and SERVFAIL are the same.” | One is a name error; the other means the server failed to process the query. |
| “No answer means NXDOMAIN.” | NOERROR/NODATA, timeout, and SERVFAIL are distinct cases. |
| “NOERROR DNS response means HTTP success.” | DNS and application protocols are independent layers. |
| “TXT records mean DNS tunneling.” | TXT has many legitimate uses and requires multi-signal analysis. |
| “High entropy proves DGA.” | UUIDs/hashes/telemetry also have high entropy; some DGAs use dictionaries. |
| “Low entropy rules out DGA.” | Dictionary-based or structured name algorithms can have low entropy. |
| “A periodic query is a malicious beacon.” | Health checks, agents, and scheduled jobs can be highly regular. |
| “Low TTL proves fast flux.” | CDNs, caching, and failover also exhibit short TTLs. |
| “Changed DNS answer means DNS hijacking.” | Regions/CDNs/private zones and legitimate DNS updates change answers. |
| “DNSSEC makes DNS traffic confidential.” | DNSSEC authenticates data; it does not encrypt QNAME. |
| “A DNSSEC-signed domain is guaranteed safe.” | Malicious domains can still be validly signed. |
| “DoH usage means the browser is trying to bypass controls.” | Managed/approved DoH can be an intentional security configuration. |
| “All HTTPS to a resolver provider is DoH.” | Endpoints may host multiple services; protocol/device context is needed. |
| “Blocking UDP/53 blocks all DNS.” | TCP/53, DoT, DoH, DoQ, caches, proxies, and app-specific paths remain. |
| “A network sensor reads every QNAME.” | Encrypted DNS, interface selection, NAT, and sampling create blind spots. |
| “Authoritative source IP is the end user's IP.” | It is usually an intermediate resolver/forwarder. |
| “A Pod IP always identifies the same workload.” | Pod IPs rotate and get reused; UID and timestamps are needed. |
| “EDR process name is always sufficient for attribution.” | Process IDs/names can be reused or incomplete; lineage/timestamps are needed. |
| “Cloud DNS logs automatically know the Kubernetes service account.” | Only with specific enrichment/features; many logs show only IP/VPC. |
| “The last two labels are the registered domain.” | Public suffixes can be multi-label; private zones have separate rules. |
| “A 100% NXDOMAIN ratio on 1 query is critical.” | Sample size is too small; consider count and baseline. |
| “Installing a query logger makes the originating actor obvious.” | Forwarders/NAT/NodeLocal can obscure sources; identity history is required. |
| “No alerts means no suspicious DNS.” | Sensors may lack coverage or drop data; unknown does not equal safe. |
| “No DNS query seen means the source isn't reaching the Internet.” | Direct IP/caches/alternate encrypted DNS may lie outside visibility. |
| “Blocking at DNS prevents all egress.” | Clients can connect directly by IP; firewalls/proxies remain necessary. |
| “Any unfamiliar parent domain should be blocked org-wide.” | It may be a legitimate vendor or shared infrastructure; owner/approval is required. |
| “DNS telemetry proves data was stolen.” | It is only an indicator; app/endpoint data evidence and incident analysis are needed. |
| “Logging as much raw payload as possible is always better.” | DNS names can expose identifiers/secrets; privacy and retention matter. |
| “Once SIEM ingests logs, data cannot be missing.” | Schema errors, lag, dropped events, and source outages still occur. |
| “Just raising thresholds solves false positives.” | Fix attribution, normalization, baselines, and use-case logic first. |
| “Adding auto-block to every anomaly is Zero Trust.” | Misblocking causes outages; confidence, policy scope, and rollback are required. |

## 22. Summary

**DNS telemetry for anomalous query detection** provides critical visibility into the **name-resolution behavior of devices, applications, and workloads**. However, a queried name **does not prove** a connection occurred; an NXDOMAIN **does not prove** DGA; a high-entropy label **does not prove** tunneling or data loss.

An effective system requires:

1. **Understanding resolution flows and caching:** stub, NodeLocal, recursive, forwarder, authoritative, DNSSEC, and encrypted DNS have distinct observation points.
2. **Collecting the right data:** QNAME/QTYPE/RCODE, answers/TTL, client/resolver identity, timestamps, event type, policy action, and sensor health where available.
3. **Time-aware identity attribution:** DHCP, VPN, Pod UID, NAT/forwarders, and endpoint processes; never attribute from current IP or unverified user guesses.
4. **Careful normalization/correlation:** avoid double-counting queries/responses, distinguish NXDOMAIN/NODATA/SERVFAIL/timeout, and record source confidence.
5. **Role/workload-based baselines:** query volume, unique names, NXDOMAIN, QTYPE, entropy, periodicity, and answer changes must be contextualized.
6. **Multi-signal detectors:** DGA-like, DNS tunneling candidate, suspicious beacon, resolver bypass, and answer drift detectors require clear conditions, bounds, and tests.
7. **Combining network and application layers:** DNS + firewall/CNI flows + proxy/TLS + EDR + cloud/IAM + app/data auditing distinguish suspicion from proof.
8. **Maintaining operability:** resolver SLOs, pipeline health, owner-assigned alerts, false-positive feedback, privacy, retention, and periodic testing.
9. **Confidence-calibrated response:** never auto-isolate devices from a single QTYPE or entropy score; separate DNS health issues from security incidents.

Within the **SECURITY_NETWORK_SECURITY** module, DNS telemetry bridges **DNS protection, IDS/IPS/NDR, network segmentation, egress control, VPNs, cloud/Kubernetes, service authentication, and intrusion response**. The quality of a DNS monitoring program is measured not by the **volume of logs collected**, but by its **ability to answer with evidence: who asked for what name, where, when, what was unusual, and what data is still missing to act safely**.

### References and Further Reading

- **RFC 1034 — Domain Names: Concepts and Facilities:** domain architecture, components, and resolution.
- **RFC 1035 — Domain Names: Implementation and Specification:** DNS message sections, header/flags, questions, and resource records.
- **RFC 2308 — Negative Caching of DNS Queries (DNS NCACHE):** negative caching, NXDOMAIN/NODATA considerations.
- **RFC 8499 — DNS Terminology:** resolver, authoritative, cache, delegation, and DNS response terminology.
- **RFC 6891 — Extension Mechanisms for DNS (EDNS(0)):** DNS extensions and OPT pseudo-RR.
- **RFC 4033, RFC 4034, RFC 4035 — DNS Security Extensions:** DNSSEC concepts, resource records, and protocol validation.
- **RFC 7858 — Specification for DNS over Transport Layer Security (TLS):** DoT and trust requirements.
- **RFC 8484 — DNS Queries over HTTPS (DoH):** DNS mapping over HTTPS, visibility/trust considerations.
- **RFC 9250 — DNS over Dedicated QUIC Connections:** DoQ transport.
- **RFC 9460 — Service Binding and Parameter Specification via the DNS (SVCB and HTTPS RRs):** newer record types affecting query distributions.
- **RFC 8767 — Serving Stale Data to Improve DNS Resiliency:** stale cache responses and availability.
- **RFC 6761 — Special-Use Domain Names:** special-purpose names such as .invalid.
- **RFC 2606 — Reserved Top Level DNS Names:** .example and documentation names.
- **RFC 5737 — IPv4 Address Blocks Reserved for Documentation:** illustrative IP addresses used in this lesson.
- **MITRE ATT&CK — T1071.004 Application Layer Protocol: DNS, T1568.002 Domain Generation Algorithms:** detection concepts, not a substitute for investigative evidence.
- **NIST SP 800-61 — Computer Security Incident Handling:** detection, analysis, response, and lessons learned workflows; consult current revisions when implementing.
- **NIST SP 800-207 — Zero Trust Architecture:** leveraging network/identity signals and policy to minimize resource access.
- **OWASP SSRF Prevention Cheat Sheet:** DNS resolution, URL allowlisting, and outbound request controls.
- **Kubernetes Documentation — DNS for Services and Pods, CoreDNS, Pod Lifecycle:** resolver configuration, search domains, and Pod identity mapping.
- **BIND 9 / Unbound / PowerDNS Recursor / CoreDNS documentation:** query logging, dnstap, metrics, caching/forwarding, and version-specific data limits.
- **AWS Route 53 Resolver Query Logging, Azure DNS, and Google Cloud DNS logging documentation:** cloud DNS fields, logging scope, identity, and retention per provider.
- **OpenTelemetry and SIEM/NDR/EDR documentation for deployed systems:** pipelines, schemas, entity correlation, and sensor health.
- **Public Suffix List/IDNA specifications and parser library documentation:** registered domain grouping and DNS name normalization.
