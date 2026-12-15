# Normal Traffic Baselines

A **network traffic baseline** is a model describing the characteristics **commonly observed under defined operating conditions**: which actors/applications communicate with which services, at what times, over which protocols, and with what throughput, connection counts, latency, and error rates. Baselines help operations and security teams spot **deviations from expected behavior**, evaluate network incidents, detect suspicious activity, and measure the impact of configuration changes.

For example, in an e-commerce platform, HTTPS traffic to the ordering API may rise steadily during shopping hours, backup jobs generate heavy flows in the early morning, while DNS queries and database connections scale with active Pods. Setting a single fixed threshold such as **“above 100 Mbps is anomalous”** across every subnet triggers false positives on backups while missing low-volume unauthorized access.

**“Normal” does not mean “safe” or “authorized.”** Internal scanning traffic active for weeks can become part of a statistical baseline. An approved new software rollout can produce major differences that are completely legitimate. Therefore, a baseline must combine **quantitative telemetry, application inventories, access policies, change calendars, and threat models**, rather than relying solely on outlier-detection algorithms.

Within the **Network Monitoring and Telemetry** chapter of the **SECURITY_NETWORK_SECURITY** module, this lesson connects with network segmentation, firewalls, VPNs, IDS/IPS, DNS, Wi-Fi, cloud/Kubernetes, and traffic analysis. The focus is on measurement methodology, normalization, learning traffic profiles, verifying baseline reliability, and turning deviations into **evidence-backed, explainable, and actionable alerts**.

> **Principle:** Measure at the right **observation point**, in the right **traffic direction**, using the right **units**, **entity groups**, and **time windows** before comparing against a baseline. A polished graph missing data sources, confusing NAT translations, or mixing backup hours with business hours leads to wrong decisions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define traffic baselines and distinguish **normal, expected, authorized, secure, and anomalous**.
2. Select the right observation sources: **interface counters/SNMP, NetFlow/IPFIX, sFlow, PCAP, eBPF/CNI, firewalls, DNS, TLS, cloud flow logs, and application telemetry**.
3. Normalize **bits/s, bytes/s, packets/s, flows/s, connections/s, latency, error/drop/retransmission metrics** without mixing quantities.
4. Build baselines scoped by **network zone, app/service, role, workload, endpoint, hour/day/week, and business events**.
5. Handle **sampling, counter resets, clock skew, NAT, asymmetric routing, IP churn, missing logs, and exporter drift**.
6. Apply **median, percentiles, interquartile range (IQR), median absolute deviation (MAD), rolling windows, ratios, and seasonality** under valid assumptions.
7. Design baselines for **DNS, TCP/UDP, HTTPS/TLS, Internet egress, East–West traffic, VPNs, and cloud/Kubernetes**.
8. Build multi-signal detectors distinguishing **load spikes, misconfigurations, outages, and suspicious behavior**.
9. Manage **cold starts, change points, concept drift, model versioning, false positives, and negative tests**.
10. Write observation procedures, aggregation queries, policy models, synthetic logs, runbooks, and verifiable safe labs.

## 2. What Is a Baseline, and What Is It Not?

### 2.1. Scoped Definition

A baseline can be stated as:

> For the **Orders API service** in the **production environment**, during **Monday–Friday, 09:00–17:00 local time**, Pods belonging to the **frontend** group normally generate distributions of **requests/s, bytes/s, active connections, p95 latency, and 5xx rate** within ranges measured across verified valid operating periods.

This statement is far more concrete than “normal network traffic is 200 Mbps” because it specifies **entity, conditions, metrics, and data sources**.

### 2.2. Three Types of Baselines

| Type | Question | Primary Data Sources |
| --- | --- | --- |
| **Statistical baseline** | What values occur commonly? | Time series, flow records, telemetry |
| **Operational expected baseline** | What behavior is expected by architecture and schedule? | Service inventory, SLOs, deployment/backup schedules |
| **Security/authorization baseline** | Which principals may talk to which destinations/ports? | Firewall policies, identities, NetworkPolicies, app authorization |

**Relying solely on a statistical baseline can “learn” unauthorized activity as normal.** Relying solely on an allowlist security baseline without empirical measurement can miss degradations or spikes inside permitted connections.

### 2.3. A Deviation Is Not a Verdict

| Observation | Proper Interpretation |
| --- | --- |
| Traffic rises 4x during a campaign | Possibly valid; check changes and SLOs |
| A new Pod connects to an unfamiliar service | Verify deployment, namespace, and policy |
| DNS NXDOMAIN rises | Could be misconfiguration, retries, or anomalous activity |
| Low outbound bytes yet connection to unapproved host | Potential security policy violation even without throughput deviation |
| Traffic drops to 0 | Could be sensor data loss, service outage, or genuinely zero traffic |
| Large flow to a backup destination | Possibly scheduled; verify owner and approved destination |

### 2.4. Baselines Have Lifetimes

Networks evolve as user counts grow, new releases ship, regions migrate, CNIs change, HTTP/2 shifts to HTTP/3, IPv6 is enabled, or CDNs change. Baselines require **owners, training windows, applicability conditions, versions, and review schedules**. Never assume a baseline learned last year still applies.

## 3. Why Are Baselines Needed in Operations and Security?

### 3.1. Operations

- Detect link saturation early before users experience errors.
- Identify abnormal changes in retries, latency, packet loss, and DNS errors.
- Validate routing, firewall, VPN, or load-balancing changes.
- Plan capacity, QoS, and traffic engineering.
- Compare before/after states across migrations, deployments, or architectural adjustments.

### 3.2. Security

- Detect **East–West** connections outside approved service dependencies.
- Prioritize investigation of new or uncatalogued Internet destinations.
- Spot sudden surges in connection attempts, port diversity, or DNS errors.
- Identify anomalies around VPN access, privileged workloads, or service accounts.
- Evaluate egress data volumes alongside endpoint/data-access telemetry for **suspected** data loss.
- Confirm whether a new firewall/NetworkPolicy rule caused traffic to shift paths.

### 3.3. A Single Spike Can Have Multiple Causes

~~~mermaid
flowchart TD
    OBS["Anomaly: outbound traffic spike"] --> QUALITY{"Is telemetry complete and directionally accurate?"}
    QUALITY -->|No| Q["Check exporter/NAT/counters/sampling"]
    QUALITY -->|Yes| CHG{"Approved campaign/deploy/backup?"}
    CHG -->|Yes| EXPECT["Verify SLO, scope, and schedule"]
    CHG -->|No or unclear| CORR["Correlate process, identity, DNS, app, policy"]
    CORR --> ASSESS{"Signs of unauthorized access or risk?"}
    ASSESS -->|Insufficient evidence| REVIEW["Assigned monitoring/triage"]
    ASSESS -->|Evidence present| IR["Targeted containment and investigation"]
~~~

**Traffic anomalies are starting signals**, never standalone root-cause determinations.

## 4. Defining Units and Measurement Targets

### 4.1. Core Network Quantities

| Metric | Units | Meaning and Caveats |
| --- | --- | --- |
| **Throughput** | bit/s, Mbit/s, Gbit/s | Transfer rate over a window; requires direction and vantage |
| **Byte rate** | B/s, KiB/s, MiB/s | Not identical to bit/s; distinguish SI/binary prefixes |
| **Packet rate** | packets/s (pps) | Many small packets can stress CPU even at low bps |
| **Flow rate** | flows/s | Depends on flow timeouts/aggregation and exporter rules |
| **Connection attempts** | attempts/s | Not equal to established connections; requires TCP/SYN or matching logs |
| **Concurrent connections** | count | Point-in-time gauge, not a cumulative counter |
| **Flow duration** | ms/s | Long-lived sessions skew averages differently than short connections |
| **Connection/handshake failures** | count/rate | Requires observation sources capturing failure types |
| **RTT/latency** | ms | Network RTT, proxy latency, and app response differ |
| **Packet loss/retransmission** | % or count | Depends on calculation method and measurement point |
| **Drop/reject count** | count/rate | Often firewall/CNI/router verdicts; policy-specific definitions |
| **DNS query/error rate** | queries/s, % NXDOMAIN/SERVFAIL | Depends on resolver and vantage point |

### 4.2. Converting Units Accurately

Measuring **150 MiB over 60 seconds** converts to approximately:

\[
R_{\mathrm{bit/s}} = \frac{150\times 2^{20}\times 8}{60}\approx 20{,}971{,}520\ \mathrm{bit/s}\approx 20.97\ \mathrm{Mbit/s}.
\]

**MiB (2^20 bytes)** and **MB (10^6 bytes)** differ. Any dashboard labeled “Mbps” must clearly signify **megabits per second**, not megabytes per second.

### 4.3. Counters and Rates

If an interface byte counter rises from \(C_{t-1}\) to \(C_t\) over \(\Delta t\) seconds:

\[
\text{bitrate} = \frac{8(C_t-C_{t-1})}{\Delta t}.
\]

Use direct subtraction only when the **counter is monotonic with no reset/wrap** and timestamps are valid. Negative counter deltas stem from interface restarts, exporter resets, or counter width overflows—never interpret them as negative traffic.

### 4.4. Traffic Direction

- **Ingress/egress on an interface** depends on that interface's orientation.
- **Client→server** and **server→client** depend on 5-tuple/session normalization, differing from “in/out at the NAT gateway.”
- **Network egress bytes** do not necessarily equal HTTP upload body bytes due to TLS overhead, retransmissions, proxies, and sampling.
- With overlay tunnels, the underlay sees **outer packets**, not always inner Pod-to-Pod flows.

Record **sensor_id, observation_point, source/destination pre/post NAT, direction_basis, unit, and sample interval** in normalized telemetry.

## 5. Telemetry Sources: Know What Tools Actually Measure

| Source | Typical Outputs | Limits to Understand |
| --- | --- | --- |
| **SNMP/interface counters** | Octets, packets, errors, discards, utilization | Interface totals; unaware of users/apps; counter resets/wraps |
| **NetFlow/IPFIX** | 5-tuples, bytes, packets, start/end, direction or NAT if supported | Aggregated/sampled, no payload, schema varies |
| **sFlow** | Sampled packets and interface counters | Requires understanding sampling rates, estimation, and bias |
| **PCAP/SPAN/TAP** | Packet-level observations at capture point | High storage, privacy risks, packet loss; TLS payloads encrypted |
| **eBPF/host telemetry** | Kernel/socket/flow/process metadata per agent | Hooks, permissions, and coverage vary |
| **CNI/NetworkPolicy telemetry** | Pod/namespace, policy verdict, flow identity | CNI-specific; hostNetwork/secondary paths may differ |
| **Firewall/IDS/IPS** | Allow/drop, rule ID, signatures, traffic counters | Does not always log every allow; signatures ≠ confirmed compromise |
| **DNS resolver** | Queries, NXDOMAIN/SERVFAIL, latency, RCODE | Misses caches, proxy-side DNS, or external resolvers |
| **SWG/TLS proxy** | User/host/URL/method if HTTP visible; bytes and policy | CONNECT tunnel ≠ HTTPS decryption; bypasses still exist |
| **Cloud flow logs** | VPC/VNet flow tuples, actions, counters per provider | Aggregation intervals, capture gaps, NAT, field semantics |
| **Ingress/service mesh** | Service request rates, mTLS identities, status, latency | Misses traffic bypassing gateways/meshes |
| **Application/APM** | HTTP/gRPC requests, errors, response times, business actions | Does not replace L3/L4 tracking outside the app |
| **EDR/endpoint DLP** | Process, file/identity, endpoint connections | Agent coverage, OS support, privacy bounds |

### 5.1. Do Not Count Only What One Collector Sees

A collector at the **Internet firewall** misses Pod-to-Pod traffic on the same node; a cloud NAT gateway misses traffic to **private cloud endpoints**; an employee SWG does not observe serverless workloads.

### 5.2. Sampling and Estimation

A **1:1000 sample** does not mean multiplying every observed flow by 1,000 yields exact truth. Estimation accuracy depends on **sFlow packet sampling, exporter flow sampling, observation duration, packet sizes, and estimator math**. Sampling can completely miss rare events; always record **coverage, sample rate, and confidence**.

### 5.3. Flow Records Differ from Packets

NetFlow/IPFIX emit **aggregated records**, not per-packet logs. Exporters enforce active/inactive timeouts: a long-lived connection emits multiple flow records. “Flow counts” can shift simply when timeout configs change while application traffic stays identical. Record **exporter version, template ID, timeouts, and sampling**.

### 5.4. No Log ≠ No Traffic

Missing records can stem from lost sensors, route shifts, log quotas, sampling, crashed agents, or pipeline errors. Maintain **telemetry freshness/coverage** dashboards and dedicated **visibility-loss alerts** rather than substituting zero for missing data.

## 6. Collection and Baseline Calculation Architecture

~~~mermaid
flowchart LR
    R["Router/Switch: SNMP/IPFIX"] --> ING["Telemetry ingestion"]
    FW["Firewall/IDS/SWG"] --> ING
    K["Cloud/K8s/CNI"] --> ING
    D["DNS + TLS + Endpoint"] --> ING
    A["App/APM/Change events"] --> ING
    ING --> NORM["Validate + normalize<br/>time/units/identity/NAT"]
    NORM --> STORE[("Time-series / flow storage")]
    STORE --> B["Baseline by service/zone/time"]
    CMDB["App ownership + policy inventory"] --> B
    B --> DET["Anomaly and policy checks"]
    DET --> CASE["Alert with evidence/limitations"]
    CASE --> SOC["SOC/SRE triage"]
    SOC -. "Verified labels, tuning, changes" .-> B
~~~

### 6.1. Separate Observation Pipelines from Baseline Learning

A sound architecture separates:

1. **Raw ingestion:** incoming telemetry with source and timestamps.
2. **Normalization:** converting units, resolving NAT/identity, validating schemas.
3. **Aggregation:** computing metrics across valid time buckets.
4. **Baseline training:** learning distributions over verified clean data.
5. **Detection:** comparing against baselines and checking policy/known events.
6. **Triage/feedback:** determining which alerts represent meaningful deviations.

If a collector stops shipping data, step 3 must emit a **missing-data state** instead of reporting 0 Mbps for the service.

### 6.2. Scalable Architecture

- Maintain **pre-aggregated 1-minute/5-minute metrics** for high-volume traffic.
- Retain raw/unsampled records strictly per investigative need and approved retention.
- Flag **high-cardinality attributes** such as IPs, Pod UIDs, and ephemeral ports to control cost.
- Avoid dumping all endpoints into one unexplainable histogram.
- Monitor ingestion lag, dropped records, schema drift, and processing errors.

### 6.3. Protecting Telemetry Data and the Monitoring System Itself

Telemetry exposes users, visited domains, network topology, resource names, and data flows. Enforce **RBAC, encryption, retention limits, access auditing, secrets management, and separation of duties**. An attacker controlling the log pipeline can poison baselines or suppress alerts; pipeline integrity and availability are integral to design.

## 7. Preflight: Asset, Traffic, and Entitlement Inventories

Before training models, map out:

| Group | Required Fields | Key Question |
| --- | --- | --- |
| **Network zones** | Corp, data, DMZ, cloud, Kubernetes, VPN, partner | Where are trust boundaries? |
| **Resources** | App ID, Service, FQDN, CIDR, owner, environment | Which application does an IP/hostname represent? |
| **Identities** | User, workload/service account, device, Pod/VM ID | Who generates the traffic? |
| **Protocols** | TCP/UDP/QUIC, DNS, SSH, HTTPS, ports | What protocols and ports are legitimately used? |
| **Normal schedules** | Backups, batches, payroll, campaigns, deploy windows | Which spikes are pre-approved? |
| **Security policies** | Firewall/NetworkPolicy/Zero Trust/CASB rules | Which flows are permitted? |
| **Data sources** | Sensor owners, ingestion intervals, coverage | Which metrics are trustworthy? |
| **Operations** | Change tickets, SLOs, maintenance windows | When must baselines exclude windows or increment versions? |

### 7.1. Moving from IP Addresses to Stable Identities

Pods, autoscaled VMs, and VPN users rotate IPs continuously. Baselines keyed **solely on IP** break once IPs are reused. Prefer **service IDs, Pod UID/namespace, cloud instance IDs, user+device session IDs, and app owners**, correlated to IP/NAT records over time.

### 7.2. Baselines by Zone and Role

A DNS resolver handles thousands of short connections; a database interacts with relatively few sources and ports; an ingress gateway serves numerous external clients. Never share a single **flows/s** baseline across all three. Partition into **peer groups with matching architecture and business purpose**.

### 7.3. Explicitly Document Uncovered Scope

If collectors see only IPv4 and TCP, document **IPv6/UDP/cloud private endpoints not covered** rather than calling the baseline “total egress.” When adding new telemetry sources, sudden jumps may simply reflect **expanded coverage**, not higher real traffic.

## 8. Normalizing Telemetry Before Learning

### 8.1. Timestamp Rules

Store **event time** in UTC alongside **original timezone/offset and sensor clock source** where needed; convert to local time only at display. Distinguish:

- **Event time:** when traffic actually occurred or the flow ended.
- **Collection time:** when the collector received the record.
- **Processing/ingestion time:** when the pipeline processed it.

A collector delayed by 10 minutes does not mean the network just experienced a spike. Compare baselines on event time and handle **late-arriving events**.

### 8.2. Clock Skew

If a firewall logs 09:00:00 while EDR logs 09:03:00 for the same session, correlation breaks. Monitor **NTP/time sync health, clock offset, drift, and precision**. Establish justified tolerance windows rather than widening windows arbitrarily and misjoining unrelated events.

### 8.3. Schema Normalization

A logical record may include:

~~~text
event_time_utc, observation_point, sensor_id, source_type
src_ip_original, src_port_original, src_ip_translated, src_port_translated
dst_ip_original, dst_port_original, dst_ip_translated, dst_port_translated
transport_protocol, ip_family, direction_basis
bytes_up, bytes_down, packets_up, packets_down
first_seen, last_seen, duration_ms, sampling_method, sampling_rate
network_zone, service_id, workload_id, identity_ref
action, rule_id, exporter_version, evidence_quality
~~~

**Populate only fields grounded in authoritative sources.** If a firewall emits only total bytes, leave bytes_up/bytes_down as **unknown** rather than guessing directional splits.

### 8.4. Deduplication

The same packet or flow may cross **host, switch, firewall, load balancer, and cloud flow collectors**. Summing byte counters across sensors double-counts traffic. With multi-point telemetry:

1. Designate a **canonical observation point** per metric.
2. Match using connection/flow IDs and timestamps when available.
3. Compare **individual hops** to spot loss/NAT rather than summing indiscriminately.
4. Flag cases where deduplication is uncertain.

### 8.5. Cardinality and Ephemeral Identities

Ephemeral IPs/ports, Pod UIDs, and per-request IDs explode time-series counts. Tier your storage:

- **Aggregate baselines:** service + zone + 5-minute slot.
- **Drill-downs:** top talkers, exact processes/users, trace/request IDs.
- **Incident storage:** bounded raw events under strict access control.

Never turn every 5-tuple into a long-term time series if service-level capacity and traffic-shape detection suffice.

### 8.6. Missing vs Zero

| Value | Exact Meaning |
| --- | --- |
| **0 bytes in a bucket with verified coverage** | Evidence shows the sensor recorded zero bytes under that methodology |
| **NULL/missing bucket** | Insufficient data to conclude anything |
| **0 due to exporter restart** | Detect counter reset; do not subtract across reset |
| **0 due to ACL drops upstream of sensor** | Do not conclude clients made no connection attempts |
| **0 due to service outage** | Incident signal, not a new baseline normal |

## 9. Segmenting Baselines by Network Zone, App, and Identity

### 9.1. Why Cluster-Wide Baselines Have Little Value

Suppose total cluster traffic is 3 Gbit/s. A single Pod sending an anomalous 50 Mbit/s to an unapproved host disappears in the aggregate; meanwhile, a nightly backup pushing total traffic to 5 Gbit/s fires false alarms despite being harmless. Separate **business functions and trust boundaries**.

### 9.2. Multi-Level Baselines

| Level | Illustrative Key | Used For |
| --- | --- | --- |
| **Organization/region** | region, environment | Capacity and network-level outages |
| **Zone-to-zone** | src_zone, dst_zone, protocol | East–West segmentation, policy drift |
| **Service-to-service** | src_service, dst_service, port | Application dependencies and lateral movement |
| **Role/device group** | user_role, managed_device | Remote access/SaaS behavior |
| **Workload identity** | namespace, service account, workload label | Kubernetes and cloud workload egress |
| **Endpoint/process** | host_id, process_entity_id | Suspicious process behavior |
| **Data destination/account** | approved SaaS tenant, cloud account ID | Data-transfer authorization context |

Groups with **sparse observations** cannot support tight percentiles or MAD. Fall back to a **peer baseline** (similar role/app) flagged with lower confidence instead of faking a precise norm.

### 9.3. Directional Service Pairs

Inside a cluster:

~~~text
frontend → orders-api:8443   = expected
orders-api → postgres:5432   = expected
postgres → public-internet   = normally prohibited
build-job → artifact-store   = expected in release window
hr-portal → dev-workstation  = not in approved dependency inventory
~~~

**Traffic “absent from the baseline” yet explicitly prohibited by policy** warrants alerting regardless of tiny byte volumes. Statistical baselines never replace approved connectivity inventories.

### 9.4. Request vs Response Direction

A database returning large query results to an application is normal workload behavior; seeing **outbound traffic on a DB interface** does not mean data is leaving for the Internet. Track **zone/peer, connection initiator, direction, and NAT/proxy placement** to separate legitimate service responses from external exfiltration.

### 9.5. Risk-Weighted Segmentation

Apply tighter baselines to payment, HR, and identity infrastructure:

- Approved peer sets and ports.
- Approved data volumes and query intensities.
- Administrative and batch time windows.
- Source/workload identities and device posture.
- Alert sensitivity scaled to asset/data classification.

Never apply identical auto-blocking rules to a sandbox lab and sensitive production tiers; false-positive consequences differ drastically.

## 10. Seasonality: Time of Day, Day of Week, and Business Events

An enterprise network exhibits clear rhythms:

- Rising web/app requests during business hours.
- Monday spikes in SSO/VPN logins as staff start work.
- Month-end financial reporting surges.
- Early-morning backups and batch runs.
- Promotional sale spikes in requests and CDN egress.
- Holiday shifts varying by regional user calendars.

### 10.1. Time Buckets

| Bucket | Suitable For | Tradeoffs |
| --- | --- | --- |
| **30 seconds–1 minute** | Bursts, packet rates, brief incidents | Higher noise and ingestion cost |
| **5 minutes** | Web traffic, link capacity, typical anomalies | Smooths out sub-minute microbursts |
| **15–60 minutes** | User activity baselines and long trends | Masks brief outages |
| **1 day/week** | Capacity planning, SaaS upload totals | Too slow for real-time detection |

Choose bucket widths according to **SLOs and required detection speed**, rather than forcing one interval everywhere. A 30-second 5xx outage vanishes inside an hourly average.

### 10.2. Calendar-Based Seasonality

A straightforward grouping key:

~~~text
baseline_key = (
    environment,
    service,
    traffic_direction,
    day_type,           # weekday / weekend / holiday / special campaign
    hour_of_day,
    deployment_phase
)
~~~

Apply local-time mapping for display or align with application calendars; for multi-region services, use **service-specific calendars and timezones**. During Daylight Saving Time transitions, avoid merging duplicate local hours by keeping full UTC timestamps and timezone metadata.

### 10.3. Accounting for Event Days

An approved promotional campaign is an **authorized outlier**, not permanent baseline material. Tag events using **change/calendar records** and evaluate against an **event-aware baseline**, rather than permanently raising thresholds after one sale.

### 10.4. Pre- and Post-Change Baselines

When rolling out HTTP/3, switching CDNs, or enabling caching, TCP connections, UDP 443 flows, and gateway bytes can shift even while requests/s stays unchanged. Record **change points** and cut a **new baseline version** once operational stability is verified.

### 10.5. Never Train on Maintenance Windows

During network cutovers, traffic drops toward zero. Training on outages as normal drags lower bounds downward. Tag and exclude **maintenance, incident, and telemetry-gap windows** before computing statistics.

## 11. Pragmatic Statistics: Median, Quantiles, IQR, and MAD

### 11.1. Mean and Standard Deviation

Mean:

\[
\mu=\frac{1}{n}\sum_{i=1}^{n}x_i.
\]

Standard deviation measures dispersion but is **highly sensitive to outliers and heavy-tailed traffic**. A single 120 GB backup pulls the mean far above a small app's everyday behavior.

### 11.2. Median and Percentiles

- **Median (p50):** 50% of observations fall at or below this value.
- **p95/p99:** upper-tail quantiles describing the distribution for the same entity/window.
- **IQR:** \(Q_3-Q_1\), capturing the central 50% spread.

Example 5-minute throughput (Mbit/s):

~~~text
12, 13, 14, 14, 15, 15, 16, 16, 17, 90
Median ≈ 15
Mean   = 22.2
~~~

The 90 value could be a backup or an incident; the median stays stable compared to the mean. This **tiny synthetic sample is strictly illustrative**, far too small for production baselines.

### 11.3. Median Absolute Deviation

\[
\mathrm{MAD}=\operatorname{median}_i(|x_i-\operatorname{median}(x)|).
\]

Under near-normal assumptions, **scaled MAD ≈ 1.4826 × MAD** is sometimes used as a robust dispersion measure. However, **never treat scaled MAD as an exact Gaussian standard deviation** for strongly skewed, zero-inflated, or multi-seasonal traffic.

### 11.4. Illustrative IQR Rule

A detector might flag points above \(Q_3+1.5\times\mathrm{IQR}\) for **review**, never as automatic proof of attack. On heavy-tailed traffic or scheduled backups, this rule alone triggers excessive alerts.

### 11.5. Quantiles Depend on Exact Definitions

Different engines use different percentile interpolation methods, and **the p95 of daily totals does not equal the p95 of 5-minute samples**. Always hold **metric definition, bucket size, aggregation level, and quantile algorithm constant**.

### 11.6. Ratios and Relative Deviations

A ratio:

\[
r = \frac{x_{\mathrm{observed}}}{\max(x_{\mathrm{baseline}},\epsilon)}
\]

can help normalize scale, yet when baseline values sit near zero, even a tiny flow inflates the ratio dramatically. Pair ratios with **absolute minimums, count/volume floors, asset risk**, and duration checks. Conversely, for **prohibited connections**, do not wait for bytes to cross thresholds.

### 11.7. Never Assume Traffic Follows a Normal Distribution

Network traffic is frequently **bursty, heavy-tailed, zero-inflated, and schedule-driven**. Choose models after inspecting histograms and seasonality rather than applying Gaussian z-scores uniformly. When sample counts are low or gaps occur, display **uncertainty / low confidence** rather than rigid pass/fail bounds.

## 12. Data Quality and Baseline Reliability

### 12.1. Good Data Is Measurable

| Criterion | Assessment Question |
| --- | --- |
| **Coverage** | How many nodes/interfaces/users/zones have active sensors? |
| **Freshness** | How recent was the latest event, and what is pipeline lag? |
| **Completeness** | Are expected time buckets, records, and fields present? |
| **Accuracy** | Are counter resets, sampling, units, and directions handled properly? |
| **Consistency** | Are schema/exporter versions, timezones, and IDs uniform? |
| **Uniqueness** | Are duplicate records from overlapping collectors eliminated? |
| **Identity fidelity** | Are NAT/Pod/workload/user mappings bound accurately? |
| **Security** | Are integrity, access controls, and retention enforced on logs? |

### 12.2. Training Window

There is no universal “7 days is enough” rule for every application. **1–4 weeks** may capture steady workloads, whereas systems with **payroll runs, month-end close, seasonal sales, Patch Tuesday, or DR drills** require longer horizons or event-keyed baselines. Confidence depends on **usable observation count, representativeness, and stability across changes**, not calendar days alone.

### 12.3. Holdout Validation

Separate the **training period** from a **validation/holdout period**. Test detectors against:

- Clean operating days containing authorized spikes.
- Classified past incidents backed by ground-truth evidence.
- Synthetic anomaly scenarios in the lab.
- Telemetry gaps, counter resets, and sampling changes.

Models overfit to training data fire floods of false positives once deployed.

### 12.4. Data Poisoning and Contaminated Baselines

If an attacker or buggy service already generated unauthorized traffic during training, statistical “normal” absorbs that traffic. Prevent this by:

1. Auditing **approved network reachability and dependency matrices**.
2. Excluding or tagging known incident and outage windows.
3. Cross-checking against comparable peer groups.
4. Refusing to auto-learn high-risk new destinations simply because they repeat for days.
5. Requiring **owner review** for substantial baseline shifts.

### 12.5. Changing Collectors Changes the Measurement

Upgrading an IPFIX exporter, CNI plugin, or cloud flow log version can shift byte or flow counts via **sampling differences, active timeouts, NAT vantage points, or new fields**. Stamp new baselines with **telemetry version**, run side-by-side comparisons, and verify before stitching historical series together.

## 13. NAT, Proxies, Tunnels, and Observation Paths

### 13.1. NAT Breaks Attribution Without Session Correlation

An Internet-edge firewall sees one **public NAT IP** representing hundreds of internal devices or Pods. Accurate attribution demands **pre-NAT tuples, translated tuples, timestamps, user/workload IDs, and flow IDs**.

~~~text
Endpoint:  10.12.5.77:53012   → HTTPS destination
NAT:       198.51.100.20:62120 → 203.0.113.40:443
Observed:  Internet firewall sees public NAT tuple
Identity:  endpoint-017 / workload-xyz via authorized NAT mapping
~~~

Illustrative IPs use **documentation-only ranges** and do not depict live infrastructure.

### 13.2. Proxy Aggregation

When 1,000 users traverse an SWG, network firewalls see **SWG IP→SaaS IP** rather than individual endpoints. Baselines keyed on **SWG public IP** help capacity planning but cannot isolate individual user anomalies. Correlate proxy auth logs, IdP events, and endpoint telemetry.

### 13.3. Overlays and CNIs

Pod-to-Pod traffic across VXLAN/Geneve tunnels rides inside node-to-node encapsulations; underlay sensors see **node IPs and tunnel bytes**, not inner service ports. In VPC-native or direct-routing modes, Pod IPs may appear directly at some hops. Select **eBPF/CNI/host sensors or cluster flow logs** to build workload-level baselines.

### 13.4. Asymmetric Routing

Requests and replies can traverse **different firewalls or sensors**. A unidirectional sensor reports skewed upload/download ratios or apparent connection drops. Measure **observation coverage** and combine vantage points or connection tracking rather than inventing missing directions.

### 13.5. VPN, IPsec, and Tunnels

Sensors **outside a VPN tunnel** see only tunnel endpoints and aggregate encrypted packets, while sensors inside the VPN gateway see inner client/service flows. Maintain separate baselines for **tunnel capacity** versus **inner users/apps**; never attribute outer tunnel packet sizes directly to specific users.

### 13.6. IPv4 and IPv6

Dual-stack environments create parallel paths to the same service. Enabling IPv6 shifts traffic off IPv4, causing IPv4 baselines to drop while **total application traffic** stays flat. Maintain **per-address-family** dashboards alongside **combined service views**, and ensure IPv6 firewalls and DNS AAAA records are equally monitored.

## 14. Protocol-Specific Baselines: TCP, UDP, ICMP, and QUIC

### 14.1. TCP

Key metrics:

- New/established connections, SYN attempts, and failures **when sensor data suffices**.
- RTT, retransmissions, and resets where TCP instrumentation supports them.
- Connection duration, bytes per flow, and concurrent sessions.
- Destination port and source/service pair diversity.

A **SYN attempt spike** could reflect client retries, health checks, a new deployment, or scanning/DoS; distinguish them via **handshake completion, destination spread, app logs, and change events**.

### 14.2. UDP

UDP has no TCP handshake, so never call a UDP packet sequence an **“established TCP connection.”** Baseline UDP using **datagrams/s, bytes, timeout-delimited flows, source/destination distributions, and application-layer status** where visible.

For example, DNS over UDP tracks query–response ratios, whereas QUIC/HTTP/3 follows its own session semantics. Never apply **SYN failure** thresholds to UDP.

### 14.3. ICMP

ICMP reflects **network diagnostics, PMTU discovery, reachability checks**, or anomalous activity. Separate **ICMP types/codes**, zones, and expected behaviors. Dropping all ICMP merely because volume rose breaks **Path MTU Discovery** and troubleshooting.

### 14.4. HTTP/3 / QUIC

QUIC commonly uses UDP 443 with its own security mechanisms. “Connection” counts depend heavily on sensor parsers; migrating HTTP/2→HTTP/3 reduces TCP 443 while boosting UDP 443 without changing **application request rates**. Baseline alongside app/protocol versions and proxy/APM data.

### 14.5. TLS Metadata Does Not Equal Payload

TLS 1.3 and ECH restrict handshake visibility. Passive sensors cannot inspect HTTP Hosts/paths/bodies or TLS 1.3 server certificates like older TLS versions. Combine **connection metrics, endpoint/app/proxy telemetry, and authorization records**; never claim “saw a file upload” solely because TCP/443 bytes increased.

## 15. DNS Baselines: Query Mix, Errors, and Resolver Behavior

DNS is far more than web browsing startup: DNS fluctuations expose **service discovery churn, retry storms, CoreDNS/resolver faults, client misconfigurations, or suspicious behavior**.

### 15.1. Useful Metrics

| Metric | Meaning |
| --- | --- |
| Queries/s per resolver/client group | Resolver load and shifting usage |
| RCODE distribution | NOERROR/NXDOMAIN/SERVFAIL/REFUSED and errors |
| p50/p95/p99 resolution latency | DNS slowdowns relative to baseline |
| Cache hit ratio (when exposed) | Cache efficiency and TTL effects |
| A/AAAA/PTR/SRV/TXT query mix | DNS use cases, dual-stack adoption, service discovery |
| Unique queried domain counts | Name diversity, sensitive to normalization |
| New/rare FQDNs per workload/role | Application shifts or investigative leads |
| Resolver/upstream error counts | Health of the resolution chain |

### 15.2. An NXDOMAIN Spike Is Not Automatically an Attack

Possible causes include:

- Application retry loops or malformed hostnames.
- Kubernetes DNS search domains / ndots multiplying lookups.
- Stale references to DNS records deleted after a deployment.
- Captive portals or domain-validation workflows.
- Invalid test domains queried in staging.

Distinguish causes using **client/process identity, queried name patterns, response times, rate against baseline, and change tickets**. Never conclude malware or DNS tunneling solely from an NXDOMAIN rise.

### 15.3. DNS Caching and Newly Observed Domains

Zero DNS queries over 5 minutes does not prove zero connections: OS/browser caches, proxy resolution, or DoH/DoT alter visibility. When correlating DNS with flows, factor in **TTL, query timestamps, and mapping confidence**; never assign a shared CDN IP exclusively to one domain.

### 15.4. Domain Baselines vs Approval

A brand-new domain belonging to an approved software-update service may be benign, whereas a domain seen for years may still violate policy. Ask two parallel questions:

1. **Does it deviate from baseline?**
2. **Is it on the approved application/service allowlist?**

### 15.5. DNS and IPv6 Traffic

When clients shift preference toward AAAA/IPv6, A queries and IPv4 flows drop without reducing total application requests. Track **A vs AAAA and IPv4 vs IPv6** baselines to avoid mistaking routing shifts for attacks or outages.

## 16. HTTPS/TLS and Internet Egress Baselines

### 16.1. Measurable Signals

- TCP/443 and UDP/443 flows/s by **app, user/device, and region**.
- Client-to-server vs server-to-client bytes where sensors track direction.
- TLS handshake success/failure logged by gateways/proxies.
- TLS version/cipher policy compliance at observable vantage points.
- Approved hostnames/categories/accounts/tenants via proxy/CASB telemetry when present.
- HTTP requests/s, 4xx/5xx, URI route classes, and p95 latency at terminating proxies/APMs.
- Certificate expiration/rotation events in **server/gateway management telemetry**.

### 16.2. Separating Flows, Requests, and Data

| Observation | Permitted Conclusion |
| --- | --- |
| Outbound TCP 443 bytes increase | Network volume rose at that point |
| Proxy sees CONNECT to hostname | A tunnel request was opened toward the named host |
| Proxy terminates TLS and logs POST 201 | App/proxy observed HTTP POST; check body/upload evidence separately |
| Application audit logs object upload | Business action confirmed by application logs |
| SaaS audit confirms external share | Sharing permissions changed inside SaaS tenant |

**Never escalate a weak signal into unobserved claims.** A 200 MB flow must never be reported as “a 200 MB file was stolen.”

### 16.3. Accounting for Protocol Changes

Enabling **HTTP/2 multiplexing** sends many requests over fewer TCP sockets. Enabling **HTTP/3** increases UDP 443 flows. Baseline **application requests/latency** alongside **transport flows/connections** to recognize stack changes without misreading user volume.

### 16.4. Approved SaaS Tenants Differ from Approved Domains

One cloud storage domain serves millions of accounts. Provider-domain volume baselines aid capacity planning, whereas catching unauthorized data transfers requires **tenant/account identification, source data labels, and policies** where supported.

### 16.5. SNI, ECH, and TLS 1.3

Cleartext SNI aids hostname grouping, yet ECH conceals true hostnames from passive sensors. TLS 1.3 encrypts server certificates away from passive sensors lacking keys. Never design detectors assuming **“all HTTPS exposes SNI and certificates.”**

## 17. Application Baselines and SLO Alignment

A network showing normal throughput can still suffer severe application failures. Pair network telemetry with service **golden signals**—traffic, latency, errors, and saturation—where instrumentation exists.

### 17.1. Metrics for a Web/API Service

| Metric | Example Source | Reason to Track |
| --- | --- | --- |
| Requests/s | Ingress proxy/APM | Reflects actual application demand |
| Concurrent requests | Service runtime/proxy | Measures queuing and saturation |
| p50/p95/p99 response latency | APM/trace/ingress | Reflects user experience |
| 4xx/5xx rate | Proxy/application | Validation and service errors |
| Connection pool utilization | DB/client metrics | Highlights bottlenecks and retry storms |
| Bytes sent/received per request | Proxy/APM | Traffic shape and compression shifts |
| CPU/memory/sockets | Node/container metrics | Capacity context |
| Network retransmissions/loss | Host/router telemetry | Separates network vs app issues |
| Dependency call rate | Tracing/service mesh | Upstream/downstream fan-out shifts |

### 17.2. Correlating Rather Than Collapsing Into One Number

If request rate stays flat while network throughput triples, check **larger response payloads, cache changes, retries, disabled compression, or telemetry noise**. If throughput stays steady while 5xx spikes, investigate app, DB, and dependencies rather than link bandwidth.

### 17.3. An SLO Is Not a Baseline

A measured p95 latency baseline of 180 ms does not mean the SLO permits 180 ms or that users are satisfied. **SLOs are defined by business/service owners**; baselines record historical reality. Never loosen SLOs simply to match a sluggish baseline.

### 17.4. Correlation with Deployments

Track **version/release IDs, rollout start/end times, feature flags, CDN/cache configs, and canary traffic percentages**. Post-deploy connection spikes often stem from reconnects or retries rather than scanning. Conversely, an approved deploy can still introduce a policy violation if it alters trust boundaries.

### 17.5. From Service Dependencies to Traffic Graphs

~~~mermaid
flowchart LR
    C["External clients"] --> EDGE["Ingress Gateway"]
    EDGE --> API["Orders API"]
    API --> DB[("Orders DB")]
    API --> PAY["Payment service"]
    API -. "Unexpected connection" .-> MGMT["Node management port"]
    GRAPH["Approved dependency graph"] -. "Defines expected peer sets" .-> API
~~~

Connections to a **node management port** warrant policy alerting even at tiny byte counts. That is why **traffic graphs + policy inventories + statistical baselines** must work together.

## 18. Firewall, Segmentation, and IDS/IPS Baselines

### 18.1. Per-Rule and Per-Zone Statistics

Firewall logs support:

- Allow/deny counts by rule ID and source/destination zone.
- Deny rate per 1,000 connection attempts (with a reliable denominator).
- Top talkers and protocol/port diversity.
- Unexpected inter-zone traffic after policy edits.
- Session creation failures and firewall state-table saturation.

A post-loosening **allow spike** calls for policy review; a post-tightening deny spike may simply confirm the rule works as intended.

### 18.2. Do Not Mechanically Count Denies as Attacks

Misconfigured health checks or stale DNS entries can flood firewall deny logs. Inspect **sources, destinations, ports, timing, retry patterns, host logs, and change events**.

### 18.3. IDS/IPS Alert Baselines

Thousands of IDS signature firings do not equal thousands of incidents. Track:

- Alerts by signature/category, asset criticality, and sensor source.
- Alerts after deduplication and clustering.
- True-positive confirmation rates, false-positive trends, and coverage.
- Signature/engine updates alongside sensor traffic distributions.

A new signature or engine upgrade can spike alert counts without any traffic change. Include **detection-rule version** as a baseline dimension.

### 18.4. Policy Anomalies Differ from Volume Anomalies

If SSH from frontend workloads to admin ports is **prohibited**, a single attempt of a few packets matters. Conversely, an approved 100 GB backup to the authorized storage account need not trigger a security incident merely on bandwidth.

### 18.5. Stateful Firewalls

Most firewalls enforce **state tracking**. Permitted return traffic does not require an independent allow rule mirroring connection initiation. When baselining directional allow/deny counters, account for **connection state, NAT order, and rule evaluation stages**.

## 19. Cloud and Kubernetes: Baselines in Dynamic Systems

### 19.1. Autoscaling Shifts IPs and Traffic

When HPA or cluster autoscaling creates new Pods or VMs:

- Flow source/Pod IPs shift constantly.
- Total connections may climb with more replicas.
- Requests/replica may drop even as total traffic holds steady.
- Node-to-node/overlay traffic changes with Pod placement.

Baselines keyed on **deployment/service identity, namespace, and replica count** stay far steadier than per-IP baselines. Track **traffic per replica or per resource unit** to distinguish scaling from abnormal load.

### 19.2. eBPF CNIs and Service Meshes

An eBPF/CNI dataplane can expose **Pod/namespace/service identities and policy verdicts**, while service meshes record **mTLS principals and HTTP/gRPC metrics** per configuration. Still:

- Not all CNIs emit identical fields.
- CNI flow logs do not carry HTTP payloads by default.
- Mesh telemetry misses non-enrolled Pods and unmanaged interfaces.
- Accepted Kubernetes NetworkPolicy objects do not enforce anything if the underlying CNI lacks a policy engine.

### 19.3. HostNetwork and Node Traffic

Traffic from **hostNetwork Pods, node agents, kubelets, or host daemons** traverses different observation/enforcement paths than Pod-to-Pod traffic. Maintain separate baselines for **node-to-Pod, Pod-to-node, and Pod-to-Internet**, never assuming default-deny NetworkPolicies govern host traffic.

### 19.4. Service VIPs and SNAT/DNAT

Calls to a **ClusterIP Service** get translated to backend Pod endpoints by kube-proxy or CNI dataplanes. Pre-translation sensors observe the **Service VIP**, while post-translation sensors observe the **Pod IP**. Service-to-service graphs require **Service, EndpointSlice, workload labels, and NAT context** aligned with the cluster's dataplane.

### 19.5. Cloud Private Endpoints

A workload writing to cloud object storage over a private endpoint **never traverses the Internet egress firewall**. Baselines must incorporate cloud storage/API audits, IAM role identities, VPC flow logs, or service telemetry; “zero Internet traffic” never rules out internal cloud data movement.

### 19.6. Multi-Region and Disaster Recovery

Regional failover shifts traffic down in Region A and sharply up in Region B. Record **failover drills, routing weights, regions, AZs, load balancer events, and topology updates** to tell planned shifts apart from DDoS or lateral movement.

### 19.7. Service Accounts and Workload Entitlements

Service-account baselines are informative yet never replace **authorization**. A compromised legitimate workload can abuse valid credentials to talk to allowed targets outside approved business data scope. Pair egress baselines with app/data audit logs.

## 20. Designing Detectors: Volume, Novelty, Topology, and Failure Rates

No single “anomaly” detector works for every signal. Separate detector types:

| Detector | Observed Signal | Useful For | Limitations |
| --- | --- | --- | --- |
| **Rate deviation** | bps/pps/flows above baseline | Bursts, capacity, retries, transfer spikes | False positives on backups/campaigns |
| **Unexpected peer** | Service/zone contacting host outside graph | Segmentation checks, lateral movement | Service inventory may lag reality |
| **New destination** | Newly observed external FQDN/IP/account | Egress reviews, shadow SaaS | CDN churn, updaters, noisy FPs |
| **Connection failure spike** | TCP failures/resets, dead backends | Routing/firewall faults, outages | Sensors may miss full handshakes |
| **DNS error spike** | NXDOMAIN/SERVFAIL/latency jumps | Resolver/app misconfigurations | Cache/DoH blind spots |
| **Protocol shift** | TCP→UDP443, A→AAAA, TLS versions | Migrations, policy drift | Often legitimate post-deploy |
| **Directional anomaly** | Upload/download ratio flips | Data movement or retries | NAT, sampling, streaming |
| **Privilege/source identity anomaly** | New admin workstation or service-account peer | Credential/privilege misuse | Demands solid identity attribution |
| **Data transfer correlation** | Sensitive reads + anomalous egress | Exfiltration leads | Flows alone never prove payload |

### 20.1. Separating Volume Anomalies from Policy Violations

**Volume anomaly:** traffic diverges markedly from historical statistical peers.

**Policy violation:** flow, identity, or port breaches permitted connectivity rules. A violation of **0.5 KiB** can matter far more than a legitimate **100 GiB** scheduled backup.

### 20.2. Multi-Signal Correlation

Example when **Outbound HTTPS rises**:

1. Verify ingestion and coverage remained intact.
2. Identify source user/workload, process, and zone.
3. Compare against baselines for hour, day, service, and backup schedules.
4. Inspect destination domain/account and allowlists.
5. Correlate DNS, endpoint, file, and app logs if available.
6. Check change tickets and deployments.
7. Weigh asset and data criticality before escalating.

Heavy traffic following a CDN switch rarely merits a security incident; similar heavy traffic from a privileged service to an unapproved storage account alongside bulk data exports warrants immediate triage.

### 20.3. Multi-Window Detectors

Short-term and long-term windows catch different behaviors:

- **1–5 minutes:** microbursts, connection storms, DNS spikes, abrupt drops.
- **1–4 hours:** user/workload volume shifts across work shifts.
- **1–7 days:** slow drift, unusual daily totals, dormant identities waking up.
- **Multi-cycle business windows:** payroll/quarter-end seasonality, capacity/cost trends.

Never rely solely on long-term aggregates for real-time incidents, nor page on-call engineers for every 10-second wiggle.

### 20.4. Unknown Confidence

Whenever sampling rate, destination account ID, or process identity is unavailable, mark fields **not observed/unknown** and lower confidence rather than filling defaults to fabricate a neat narrative.

## 21. Alert Thresholds and Reducing False Alarms

### 21.1. What Makes a Good Alert?

| Field | Example |
| --- | --- |
| **Who/what** | service=orders-api, namespace=payments |
| **Where** | src_zone=backend, dst_zone=Internet |
| **When** | UTC window + local business time |
| **Metric** | verified bytes_up/s over 5 minutes |
| **Expected** | role/service-specific baseline p95/p99, model version |
| **Observed** | 180 Mbit/s from verified sensor |
| **Context** | no approved export job, new destination tenant |
| **Confidence** | High/Medium/Low noting missing signals |
| **Action** | triage/runbook; no auto-blocking without sufficient evidence |
| **Linkage** | Flow ID, policy ID, trace/change ticket when available |

### 21.2. Static vs Dynamic Thresholds

- **Static:** suits hard physical, contractual, or SLO caps like interface saturation.
- **Dynamic/seasonal:** suits traffic cycling with time of day or workload intensity.
- **Policy-based:** volume-independent rules, such as forbidden backend→admin-port flows.

Combine **absolute caps + relative baselines + policy context**; never let dynamic thresholds override explicit security prohibitions.

### 21.3. Hysteresis and Alert Dwell Time

To stop flapping alerts:

- Require **N out of M buckets** above threshold where appropriate.
- Set lower clear thresholds than trigger thresholds.
- Enforce bounded cooldown/quiet periods with an owner and policy.
- Never debounce **high-confidence** security violations for too long.

Sensitive data incidents follow stricter rules than link-utilization warnings.

### 21.4. Baseline Guardrails

Never hike thresholds simply because an alert fires repeatedly until verifying whether **it is genuinely false or an ongoing incident**. Every threshold change needs:

1. Empirical evidence and verified source data health.
2. Impact evaluation across positive and negative test cases.
3. An owner, ticket, version, and expiration date for temporary exceptions.
4. A rollback mechanism.
5. Ongoing tracking of false-negative exposure.

### 21.5. Severity Scaled by Asset Criticality and Evidence

| Observation | Suggested Priority |
| --- | --- |
| Bandwidth spike tied to approved backup ticket | Operational check or no alert |
| Rising DNS SERVFAIL failing app requests | SRE incident |
| New frontend→DB port outside dependency graph | Security triage |
| Privileged workload→unknown external account + export audit | High-priority investigation |
| Sensor stopped reporting | Telemetry coverage incident |

Priority depends on **organizational policy and disruption impact** rather than universal constants.

## 22. Concept Drift, Change Points, and Updating Baselines

**Concept drift** occurs when true operational behavior shifts: added services, growing users, protocol changes, traffic shifts, autoscaling, or lasting customer-pattern changes. **Data drift** occurs when sensors or exporters alter fields, sampling, or coverage even though actual traffic stayed constant.

### 22.1. Three Types of Change to Separate

| Type | Example | Action |
| --- | --- | --- |
| **Business/workload drift** | API called more often after market expansion | Owner confirms; train new baseline version |
| **Infrastructure/telemetry drift** | CNI upgrade or NetFlow sampling shifted 1:100 → 1:1000 | Recalibrate measurement; do not blame traffic |
| **Suspicious/unknown drift** | Service gradually sends data to unfamiliar targets | Pause auto-learning; triage and review policies |

### 22.2. Change Point Evidence

Maintain a timeline covering:

- Deployments/releases, autoscaling, and feature flags.
- Routing, firewall/ACL, certificate, and TLS changes.
- DNS, load balancer, CDN, and cloud regional failovers.
- Telemetry source, exporter template, and parser version changes.
- Security incident windows and data-policy exceptions.

Change-point algorithms spot **step changes** in telemetry, but cannot diagnose why they happened. Correlate **change tickets and telemetry versions** before promoting a new baseline.

### 22.3. Shadow Baselines

During model transitions:

1. Keep the **current production baseline** frozen.
2. Train a **candidate baseline** on verified fresh data.
3. Run the candidate in **shadow / report-only** mode.
4. Compare false positives/negatives against holdout test sets.
5. Confirm approved service dependencies did not silently expand.
6. Approve and version the model before cutover.
7. Keep rollback ready if alert quality degrades.

### 22.4. Guardrails on Auto-Learning

Never let systems **automatically whitelist new domains just because access repeats**, or raise egress bounds for a potentially compromised workload. On sensitive assets, new peers and external accounts require **owner approval**, even after becoming statistically frequent.

### 22.5. Cold Starts

Newly launched services or clusters lack historical data:

- Borrow a **peer-group baseline** tagged with lower confidence.
- Rely on **policy allowlists, SLOs, and known capacity caps**.
- Gather telemetry across representative business cycles first.
- Never extrapolate rigid p99 bounds from a handful of requests.
- Clearly display **model not ready** status so the SOC does not overestimate coverage.

### 22.6. Retirement and Retention

When services retire, mark their baselines retired with owner and timestamp. If IPs get recycled, prevent stale asset baselines from attaching to new workloads. Retain models and raw logs per investigative needs and data policies, never indefinitely.

## 23. Governance, Privacy, and Audit Evidence

Network baselines can reveal employee routines, sensitive systems, customer segments, and business operations. Build **data governance** in from day one.

### 23.1. Roles and Responsibilities

| Role | Responsibility |
| --- | --- |
| **Network/SRE** | Sensor health, measurements, capacity, operational incidents |
| **Security/SOC** | Threat models, detection policy, alert triage, evidence handling |
| **Application owner** | Service dependencies, approved schedules, release tracking |
| **Data governance/privacy** | Data classification, retention, lawful telemetry usage |
| **IAM/platform** | Identity attribution, workload labels, agent permissions |
| **Change manager** | Approving threshold, coverage, and baseline version updates |

### 23.2. Data Minimization

Not every dashboard requires user-level history or full PCAPs. Capacity views need only aggregated bytes; user/device/process/flow drill-down belongs only to authorized incident workflows. Enforce:

- **Least-privilege access** to flow, DNS, and endpoint logs.
- Pseudonymization or coarse aggregation wherever feasible.
- Use-case-bound retention limits.
- Auditing of SIEM/data-warehouse queries and exports.
- Secret/token redaction; never capture TLS private keys just to simplify monitoring.
- Encryption and integrity protection for telemetry pipelines.

### 23.3. Threats Against the Monitoring Pipeline

- **Tampering:** altering/deleting logs or weakening rules to hide flows.
- **Sensor outages:** blinding visibility to create false calm.
- **Data poisoning:** polluting training windows with malicious behavior.
- **Data exposure:** leaking topology and user/app graphs through overly open dashboards.
- **Privilege escalation:** telemetry admins modifying alert suppressions or thresholds unchecked.

Enforce **RBAC, approvals, audit trails, separation of duties, immutable storage where needed, and coverage alarms** commensurate with sensitivity. Never allow SIEM admins to quietly override business policies without review.

### 23.4. Explainability

Every alert should explain itself clearly:

~~~text
Source:      payments/orders-api (verified workload identity)
Metric:      outbound_bytes_per_5m (client-to-server)
Observed:    1.8 GiB
Expected:    0.2-0.4 GiB during this hour/day class
Change:      +new destination account (unapproved)
Context:     no release/backup ticket
Data quality: 98% buckets present; sampling unchanged
Limitations:  HTTP body not inspected; data classification unknown
Decision:    manual security triage, not confirmed exfiltration
~~~

**Figures above are illustrative only**, not evidence of a real incident.

### 23.5. Policy vs Conclusion

A detector flags statistically unusual activity for a user or device. Only **authorized personnel** determine whether policy was violated, and quantitative telemetry alone must never assert **intent, motive, or legal culpability**.

## 24. Vendor-Neutral Baseline Policy Model

The YAML specification below documents **design and verification requirements**. It is **not a drop-in configuration** for SNMP servers, NetFlow collectors, SIEMs, eBPF agents, CNIs, firewalls, or Kubernetes.

~~~yaml
networkTrafficBaselineRequirements:
  name: approved-network-telemetry-baseline
  environment: isolated-training
  ownership:
    telemetry: network-observability
    security: soc
    applications: approved-service-owners
    privacy: data-governance
  sources:
    expected:
      - interface-counters
      - ipfix-or-flow-export
      - firewall-policy-events
      - dns-resolver-events
      - cloud-and-kubernetes-flows
      - application-and-endpoint-context
    recordObservationPoint: true
    recordExporterVersionAndSampling: true
    monitorCollectionFreshnessAndGaps: true
    doNotTreatMissingAsZero: true
  normalization:
    storeEventTimeUtc: true
    retainRelevantTimezoneForSeasonality: true
    verifyBitByteAndCounterUnits: true
    distinguishRequestDirectionFromInterfaceDirection: true
    correlatePreNatPostNatWhenAvailable: true
    preserveUnknownFieldsAsUnknown: true
    deduplicateRepeatedSensorsBeforeSummation: true
    protectHighCardinalityRawData: true
  segmentation:
    useStableServiceOrWorkloadIdentity: true
    separateProductionFromStaging: true
    separateInternalExternalAndTrustZones: true
    separateIpv4AndIpv6: true
    classifyApprovedApplicationsAndDestinations: true
    documentLegacyVpnAndPrivateCloudPaths: true
  baseline:
    dimensions:
      - service-and-network-zone
      - traffic-direction
      - protocol-and-application
      - weekday-weekend-business-calendar
      - validated-release-or-backup-window
    compute:
      - median
      - p95-and-p99-when-sample-size-sufficient
      - iqr-or-mad-when-appropriate
      - sample-count-and-confidence
    excludeKnownTelemetryGaps: true
    labelIncidentsAndMaintenance: true
    reviewUnknownDependenciesBeforeAutoLearning: true
    validateOnHeldOutTimeWindows: true
  anomalyDetection:
    useRateAndTopologySignals: true
    includeSecurityPolicyViolationsRegardlessOfVolume: true
    correlateServiceIdentityWithDnsAndAppTelemetry: true
    includeSloAndChangeEvents: true
    useEvidenceConfidenceAndMissingDataTags: true
    avoidDuplicateAlertsFromSameFlow: true
  lifecycle:
    baselineVersioning: true
    shadowCandidateModelsBeforePromotion: true
    detectSensorAndDistributionDriftSeparately: true
    requireOwnerApprovalForRiskyBaselineExpansion: true
    maintainRollback: true
    retireBaselinesForDeletedResources: true
  response:
    lowConfidence: observe-or-review
    confirmedUnauthorizedFlow: security-triage
    outageIndicators: sre-triage
    irreversibleAction: human-approved-incident-process
  privacy:
    collectMinimumRequiredFields: true
    enforceRoleBasedAccess: true
    redactSecretsAndSensitiveIdentifiers: true
    retentionPerApprovedPolicy: true
  validation:
    testAuthorizedTrafficSpikes: true
    testUnauthorizedSmallFlows: true
    testClockSkewSamplingChangesAndMissingData: true
    verifyIpv6CloudAndHostNetworkCoverage: true
~~~

### 24.1. Turning Intent into Real Controls

For example, **doNotTreatMissingAsZero: true** must be backed by pipeline data-quality states and dashboard queries that do not backfill NULLs with zero. **recordExporterVersionAndSampling: true** requires real collector metadata or out-of-band inventory. A declarative string creates no enforcement by itself.

### 24.2. Separating Anomalies from Authorization

**includeSecurityPolicyViolationsRegardlessOfVolume** means any flow breaching an approved dependency or egress allowlist warrants evaluation even when byte volumes look normal. Authorization must derive from **authoritative policy inventories**, never guessed from past traffic.

### 24.3. Pipeline SLOs

Define operational targets:

- Bounds on **ingestion lag/freshness** per SRE/SOC needs.
- Alerts whenever nodes or sensors go silent.
- Tracking of sampling rate and exporter template shifts.
- Clear data lineage from dashboard panels to source sensors/event classes.
- Explicit display of confidence or **insufficient data** states.

Without these guarantees, an attractive baseline chart can mask blind spots or outages.

## 25. Example SQL Queries and Baseline Calculation Workflows

The following is **illustrative SQL** on a normalized telemetry table, not a copy-paste query for every SIEM. Never use queries to scan networks or access live data outside authorized scope.

### 25.1. Assumed Schema

~~~text
normalized_traffic_events(
    event_id,
    event_time_utc,
    source_type,
    sensor_id,
    service_id,
    source_zone,
    destination_zone,
    traffic_direction,
    ip_family,
    transport_protocol,
    bytes_observed,
    packets_observed,
    bytes_direction_verified,
    sample_rate,
    telemetry_quality,
    exporter_version,
    change_event_id
)
~~~

A service may produce flow records bucketed per 5 minutes or interface counter deltas converted to **byte increments**. Never sum cumulative raw counters alongside flow byte totals.

### 25.2. Aggregating by Service and One-Minute Bucket

~~~sql
-- PSEUDO SQL on normalized lab telemetry:
-- Adjust date_trunc/bucketing syntax per actual SQL engine.
SELECT
    service_id,
    source_zone,
    destination_zone,
    traffic_direction,
    transport_protocol,
    DATE_TRUNC('minute', event_time_utc) AS minute_bucket,
    SUM(bytes_observed) AS observed_bytes,
    SUM(packets_observed) AS observed_packets,
    COUNT(*) AS observed_records
FROM normalized_traffic_events
WHERE event_time_utc >= :period_start
  AND event_time_utc < :period_end
  AND telemetry_quality = 'valid'
  AND bytes_direction_verified = TRUE
GROUP BY
    service_id,
    source_zone,
    destination_zone,
    traffic_direction,
    transport_protocol,
    DATE_TRUNC('minute', event_time_utc);
~~~

This query creates **1-minute buckets**, not 5-minute buckets; computing 5-minute windows requires matching engine bucket functions or grouping 5 UTC-aligned 1-minute buckets. Keep time widths explicit to avoid mixing distributions.

### 25.3. Five-Minute Bucket Formula

For a Unix timestamp in seconds \(t\), a 5-minute (300-second) bucket aligns to:

\[
b(t)=300\left\lfloor \frac{t}{300}\right\rfloor .
\]

In production SQL, use native epoch/time-bucket functions anchored to UTC. **Long flows spanning multiple buckets should not blindly assign all bytes to the ending timestamp** when high precision matters; apportion across intervals or collect finer granularity, documenting uncertainty.

### 25.4. Day/Hour Baseline Aggregation

~~~text
Training input:
  validated 5-minute buckets
  service_id + zone_pair + protocol + direction
  day_type + hour_or_bucket_slot
  exclude data_gaps, confirmed incidents, maintenance

For each peer group + seasonal slot:
  n = count(usable observations)
  if n < required_minimum_for_model:
      baseline_status = "insufficient_data"
  else:
      baseline = {
          "median": median(samples),
          "p95": percentile(samples, 95),
          "iqr": percentile(samples, 75) - percentile(samples, 25),
          "sample_count": n,
          "training_window": [start, end],
          "data_quality": measured_quality
      }
~~~

### 25.5. Detection Pseudocode

~~~text
function evaluateNetworkMetric(observation, baseline, policy, context):
    if not observation.sensorHealthy:
        return TELEMETRY_COVERAGE_ALERT

    if not observation.unitsAndDirectionVerified:
        return INSUFFICIENT_EVIDENCE

    if policy.explicitlyDenies(
          observation.sourceIdentity,
          observation.destinationService,
          observation.port
       ):
        return SECURITY_POLICY_REVIEW  # even if bytes are small

    if baseline.status != "ready":
        return BASELINE_NOT_READY_WITH_OBSERVATION

    if context.isConfirmedMaintenanceOrApprovedBackup:
        return EXPECTED_CHANGE_WITH_SLO_CHECKS

    deviation = compareToSeasonalDistribution(
        observation.value, baseline.median, baseline.p95, baseline.iqr
    )

    if deviation is strong:
        evidence = correlate(
            appTelemetry,
            identityAndWorkload,
            dnsAndDestination,
            policyAndDeploymentChanges
        )
        return EXPLAINABLE_TRIAGE_FINDING(evidence)

    return WITHIN_EXPECTED_STATISTICAL_RANGE
~~~

**This function is defensive pseudocode**, neither specifying production thresholds nor supporting automated blocking. Production implementations require rate limits, missing-data states, deduplication, backtesting, and change approvals.

### 25.6. Percentile Pitfalls on Small Samples

A brand-new service with only a handful of 5-minute buckets cannot produce reliable p95/p99 values; never turn them into hard thresholds. Check **sample_count/coverage**, fall back to comparable peer groups, or apply policy/SLO limits until the model matures.

### 25.7. Do Not Present Sampled Flow Aggregates as Exact Byte Totals

When exporters sample flows, label dashboards clearly with **estimated throughput, sampling method, and confidence**, never “exact total bytes.” Multiplying small sampled counts naively when assumptions fail distorts detections.

## 26. Synthetic Logs: Three Distinct Baseline Scenarios

All records below are **synthetic training examples**, not any specific SIEM or cloud vendor schema. They highlight evidence and explicit limitations rather than inventing unobserved data.

### 26.1. Scenario A: Approved Backup Bandwidth Surge

~~~json
{
  "timestamp_utc": "2026-11-28T01:15:00Z",
  "dataset": "synthetic-training-event",
  "event_type": "network_baseline_deviation",
  "source_service": "nightly-backup-job",
  "destination_service": "approved-enterprise-backup",
  "observation_point": "lab-egress-proxy",
  "window_seconds": 300,
  "observed_megabits_per_second": 820,
  "baseline_median_megabits_per_second": 145,
  "approved_change_reference": "LAB-BACKUP-SCHEDULE-01",
  "identity_verified": true,
  "destination_account_approved": true,
  "sensor_quality": "healthy",
  "decision": "expected_scheduled_activity",
  "followup": "validate_backup_completion_and_capacity"
}
~~~

A legitimate backup can still trigger **network saturation** needing SRE review. **Never open a security incident purely for exceeding throughput baseline** when business context, identity, account, and data policy align.

### 26.2. Scenario B: Tiny Flow Violating Service Policy

~~~json
{
  "timestamp_utc": "2026-11-28T02:22:00Z",
  "dataset": "synthetic-training-event",
  "event_type": "unexpected_service_peer",
  "source": {
    "namespace": "shop",
    "service": "frontend",
    "pod_uid_ref": "synthetic-pod-017"
  },
  "destination": {
    "zone": "management",
    "service": "node-admin",
    "port": 22,
    "protocol": "TCP"
  },
  "observed_bytes": 512,
  "approved_dependency": false,
  "policy_verdict": "deny",
  "baseline_status": "rare_or_unobserved",
  "action": "review_unexpected_attempt",
  "impact": "connection_blocked",
  "confidence_limitation": "no_evidence_of_successful_login"
}
~~~

This is a **policy violation candidate** with minimal byte volume. A firewall deny proves no node login succeeded; investigation should trace the source process and why the connection attempt happened.

### 26.3. Scenario C: Missing Sensor Faking Zero Throughput

~~~json
{
  "timestamp_utc": "2026-11-28T03:00:00Z",
  "dataset": "synthetic-training-event",
  "event_type": "telemetry_quality_warning",
  "sensor_id": "ipfix-lab-node-05",
  "last_event_age_seconds": 780,
  "expected_reporting_interval_seconds": 60,
  "observed_records": null,
  "estimated_throughput": null,
  "baseline_comparison": "suspended",
  "decision": "telemetry_coverage_incident",
  "do_not_infer": "network_traffic_is_zero",
  "followup": "check_exporter_and_ingestion"
}
~~~

**NULL means unknown**, never zero traffic. Self-monitoring is critical in network observability: the monitoring system must continuously **verify its own health**.

## 27. Authorized Lab Baseline Test Matrix

All cases below rely on **lab traffic, synthetic logs, or systems explicitly authorized for testing**. Never scan unauthorized subnets, run DDoS tests, congest production links, probe real admin planes, or use sensitive production datasets. Policy-violation tests should run on **synthetic events** or dedicated lab resources where denied attempts are authorized.

### 27.1. Collection and Data-Quality Tests

| Code | Scenario | Expected Outcome |
| --- | --- | --- |
| T-01 | Steadily increasing interface counter in lab | Bitrate computed accurately in right units and intervals |
| T-02 | SNMP counter reset upon interface bounce | Produces neither negative bitrate nor phantom spike |
| T-03 | Simulated 32-bit counter wrap | Wrap or counter-width switch handled per capability |
| T-04 | Sensor stops reporting data | Coverage alert fires; bucket marked missing, not zero |
| T-05 | 10-minute ingestion lag introduced | Events bucketed by event time without false spikes |
| T-06 | Collector clock skewed 2 minutes vs endpoint | Correlation flags skew and notes attribution limits |
| T-07 | Same flow reported by two overlapping sensors | Traffic totals avoid double-counting |
| T-08 | IPFIX template or exporter version changes | Schema validation flags the shift |
| T-09 | Exporter sampling rate changes | Model flags measurement drift |
| T-10 | Flow spans multiple 5-minute buckets | Bytes are not dumped solely into end bucket if apportionment needed |
| T-11 | Record omits directional byte breakdown | System avoids fabricating upload/download splits |
| T-12 | Multiple users behind shared NAT public IP | Attribution uses temporal mapping logs or marks unknown |

### 27.2. Statistical Baseline and Business-Schedule Tests

| Code | Scenario | Expected Outcome |
| --- | --- | --- |
| T-13 | Approved 100 GB scheduled backup | Volume does not auto-escalate as security incident |
| T-14 | Campaign multiplies HTTPS request rate | Event-aware baseline and owner context applied |
| T-15 | Traffic drops legitimately after hours | Seasonal baseline avoids false outage alerts |
| T-16 | New service with only 4 buckets | Model marks insufficient data instead of fake p99 |
| T-17 | Training span includes an outage day | Window tagged and excluded from normal training |
| T-18 | Training span includes confirmed incident | Incident window excluded rather than learned as benign |
| T-19 | Steady organic user growth over weeks | Shadow candidate baseline generated for owner review |
| T-20 | HTTP/2 replaces HTTP/1.1 | Connection drop contextualized against request rate |
| T-21 | HTTP/3 / QUIC enabled | TCP/443 decline and UDP/443 rise tied to release |
| T-22 | Autoscaling triples replica count | Per-service and per-replica baselines remain consistent |
| T-23 | Pod reschedule rotates Pod IP | Workload-identity baseline avoids unnecessary reset |
| T-24 | Approved regional failover | Regional and global baselines track traffic shift cleanly |
| T-25 | 1-minute spike inside 1-hour baseline | Evaluates aggregation blind-spot visibility |
| T-26 | Small byte deviation over near-zero baseline | Ratio guardrails suppress spurious critical alerts |

### 27.3. Protocol and Security Tests

| Code | Scenario | Expected Outcome |
| --- | --- | --- |
| T-27 | Lab frontend calls backend on allowed port/zone | Permitted flow matching expected topology |
| T-28 | Lab frontend attempts SSH to restricted management zone | Policy violation alert triggered despite tiny byte count |
| T-29 | DNS NXDOMAIN spike from lab hostname typo | Triage separates misconfiguration from threat |
| T-30 | Managed resolver emits SERVFAIL | Reliability detection routes to SRE triage |
| T-31 | IPv4 drops as IPv6 activates | Dual-stack combined service view avoids false outage |
| T-32 | IPv6 egress path missing firewall logging | Coverage gap surfaced and escalated |
| T-33 | Large byte flow over HTTP CONNECT tunnel | Does not fabricate HTTP POST paths or uploaded filenames |
| T-34 | Passive TLS 1.3 capture lacks certificate | Does not invent server certificate metadata |
| T-35 | Supported ECH test enabled | Passive sensor does not demand cleartext inner SNI |
| T-36 | DNS query observed without follow-up flow | Does not falsely conclude connection occurred |
| T-37 | Firewall drops spike following approved policy ticket | Linked to rollout rather than assumed attack |
| T-38 | IDS signature update spikes alerts | Rule-version-aware baseline catches measurement shift |
| T-39 | TCP retry storm from unhealthy backend | Correlates 5xx/RTT/retransmissions rather than assuming DDoS |
| T-40 | ICMP types/codes emitted during PMTU testing | ICMP preserved rather than blanket-blocked |

### 27.4. Cloud, Workload, and Response Tests

| Code | Scenario | Expected Outcome |
| --- | --- | --- |
| T-41 | Same-node Kubernetes Pod-to-Pod bypasses Internet firewall | CNI/host telemetry covers path as required |
| T-42 | Cross-node VXLAN overlay traffic in lab | Distinguishes outer tunnel from inner service flow |
| T-43 | hostNetwork Pod sends traffic | Documented host-level coverage or exception verified |
| T-44 | Cloud workload writes via private endpoint | Covered via cloud API/flow audits beyond Internet SWG |
| T-45 | Personal SaaS vs approved corporate tenant | Account-aware baseline applies when source supports it |
| T-46 | High egress bytes lacking data classification | Alert bounds claims without declaring exfiltration |
| T-47 | Log quality gap coincides with traffic drop | Telemetry incident prioritized before declaring app outage |
| T-48 | Change introduces new service peer outside app graph | Requires owner review and policy approval before learning |
| T-49 | Noisy detector rule triggers FPs in lab | Canary, versioned thresholds, and rollback tested |
| T-50 | Multi-signal cascade from single root cause | Alert correlation groups findings without alert storm |
| T-51 | Revoked privilege still sees old peer traffic | Policy violation fires independently of statistical baseline |
| T-52 | Percentile calculation method changes on dashboard | Metric definition versioned to preserve trend comparability |

### 27.5. Minimum Evidence Per Test

1. **Test case ID**, authorized scope, environment, and owner.
2. **Sensor ID, observation point, telemetry version**, sampling rate, and freshness.
3. **Time-verified resource/service/zone identity**.
4. **Metric/unit/direction, bucket interval, timestamps**, IPv4/IPv6/protocol.
5. Baseline version, training/validation windows, seasonality, and sample counts.
6. **Expected vs observed outcome** with confidence and missing-data notes.
7. Related policy, SLO, or change-ticket references.
8. Detection category, severity, suppression rules, action, and rollback.
9. Privacy verification ensuring zero raw tokens, private keys, confidential files, or unnecessary PII.

### 27.6. Positive and Negative Tests Must Pair Together

**Positive:** valid business traffic, scheduled backups, and autoscaling stay quiet and SLO-compliant.

**Negative:** out-of-policy peers/services, unauthorized direct egress, sensor outages, IPv6 bypasses, and host-network paths produce explicit evidence. Zero alerts never proves success if logs were dropped or signals over-suppressed.

## 28. Runbook: Investigating a Fresh Network Traffic Anomaly

**Scenario:** SOC/SRE receives an alert that **Orders API egress traffic surged 5x in 5 minutes** in one region. Firewalls show traffic as allowed, leaving unclear whether this stems from a release, backup, retry storm, or unauthorized transfer.

### Phase 1 – Verify Signal Validity

1. Record alert ID, metric definition, **sensor, source zone, destination zone, and protocol**.
2. Check ingestion freshness, sampling rate, exporter version, and missing buckets.
3. Verify **bits vs bytes, interval length, and counter delta**.
4. Confirm direction: node outbound vs true **client-to-server** direction?
5. Inspect NAT/proxy/tunnel mappings; did the observation point shift?
6. Check for duplicated multi-sensor flows, delayed delivery, and source attribution.

If a sensor dropped data or reset counters, resolve the **telemetry quality incident** before chasing a phantom traffic surge.

### Phase 2 – Compare Against Properly Scoped Baselines

| Question | Reference Source |
| --- | --- |
| Which baseline applies? | Service/zone/time bucket/model version |
| Are training samples sufficient? | Sample count, coverage, holdout metrics |
| Does it align with backup/campaign windows? | Business and change calendars |
| Did a deploy, autoscale, or traffic shift happen? | CI/CD, HPA, LB, cloud events |
| Did requests/s rise alongside bps? | Flow + ingress/APM telemetry |
| Did latency, 5xx, or retries also climb? | SLO, APM, host/network metrics |
| Are there new destinations or peers? | DNS, firewalls, service dependency graphs |
| Are any sources unauthorized? | IAM/workload identity + firewall/CNI policies |

### Phase 3 – Isolate Scope

1. Separate individual **source services, workloads, or users**; never pin an entire public NAT IP on one actor.
2. Identify top destinations, ports, and endpoint processes if available.
3. Contrast **IPv4/IPv6**, TCP/UDP, internal/external, and same-node/cross-node flows.
4. Check firewall/IPS drop/reject counters and recent policy edits.
5. Inspect app request profiles, HTTP/gRPC status codes, and database load.
6. Check private cloud endpoints and SaaS traffic outside Internet SWGs.
7. Correlate with DNS answers and verified identity telemetry.

### Phase 4 – Classify Root Cause

| Scenario | Supporting Evidence | Action Path |
| --- | --- | --- |
| Scheduled backup/ETL | Verified owner, ticket, destination account | SRE capacity review if saturating links |
| Organic campaign surge | Matching requests/s, approved business event | Scale or rate-limit per SLO |
| Retry storm | Rising errors/retransmissions, unhealthy backend | Tune timeouts, circuit breakers, dependencies |
| DNS misconfiguration | NXDOMAIN/SERVFAIL paired with client retries | Fix DNS or application configuration |
| Policy change | Topology shift aligned with change ticket | Audit ACL/NetworkPolicy; roll back if unintended |
| New suspicious destination | Missing app owner, risky context/identity | SOC triage and authorization review |
| Confirmed policy violation | Unapproved destination/port with flow evidence | Execute owner-coordinated containment |
| Exporter/collector fault | Missing fields, sampling shift, counter reset | Remediate telemetry pipeline |

### Phase 5 – Containment and Remediation

**Never lock down an entire subnet or cut all Internet egress over a raw rate spike.** Where strong risk evidence exists, coordinate with owners to:

- Block **only the verified destination/port/identity/session** at approved policy enforcement points (PEPs).
- Revoke credentials/tokens only when grounded in incident evidence.
- Protect critical workloads via rate limits or capacity scaling during outages.
- Document change tickets, alert IDs, blast radius, and rollback procedures.
- Preserve raw logs untouched for forensic integrity.

### Phase 6 – Verify Recovery

1. Traffic, request rates, latency, and error rates satisfy **SLOs and business norms**.
2. Sensors and flow pipelines emit clean, complete records again.
3. Allow/deny policies preserve all approved boundaries.
4. Negative tests confirm no bypass paths opened.
5. Exclude the incident window so baselines never learn anomaly traffic as normal.
6. Document root cause, detector tuning, and owner sign-off.

### 28.1. When Telemetry Stops Instead of Traffic

If a dashboard suddenly falls to **0 Mbit/s**, check:

- Is the latest event timestamp fresh?
- Are SNMP targets, exporters, eBPF agents, or cloud log sinks healthy?
- Did a host reboot, reset counters, or rotate credentials?
- Are collector queues, drop rates, or processing errors elevated?
- Do independent sources like APM or ingress proxies still log requests?

If apps keep serving traffic while flow collectors fail, open an **observability incident** rather than claiming a service outage or writing zero into baselines.

### 28.2. When a Real Incident Fails to Alert

Investigate common blind spots:

- Detectors watching only global throughput, missing service-peer anomalies.
- Overly wide aggregation buckets smoothing away short bursts.
- Sampling rates hiding rare or short flows.
- Models contaminated by prior incident traffic during training.
- Overly broad alert suppressions or orphaned rule ownership.
- Traffic traversing CNI, hostNetwork, or cloud private paths outside sensors.
- Broken identity/NAT correlation.

Fixes rarely stop at lowering numeric thresholds; often you need **better data sources, volume-independent policy rules, or finer baseline segmentation**.

## 29. Integrated Case Study: “400% Egress Surge” After Infrastructure Changes

### 29.1. Context

An online learning platform operates:

- A **public ingress gateway** routing HTTPS to the frontend.
- **course-api** and **payment-api** inside Kubernetes.
- **PostgreSQL** and object storage inside a private cloud.
- **CI/CD release jobs** pushing artifacts via HTTPS.
- **Cloud NAT / egress firewalls** alongside Pod-level CNI telemetry.
- **VPN/ZTNA** for staff and internal administrative apps.

SRE maintains a dashboard showing total outbound bandwidth across one Internet gateway. After a Tuesday rollout, firewall telemetry shows an almost **400% spike** over one 5-minute window, while the IDS emits a “high outgoing flow volume” alert. SOC suspects data exfiltration; SRE suspects a network failure.

### 29.2. Initial Readings

| Signal | Initial Observation | Limitations |
| --- | --- | --- |
| Internet gateway bytes_out | 950 Mbit/s vs 190 Mbit/s baseline | Shows aggregate interface traffic only |
| Service request rate | Practically unchanged | APM covers only instrumented APIs |
| Payment API errors | Minimal change | Not all downstream dependencies checked |
| New UDP/443 flows | Elevated | Potential HTTP/3 rollout; needs confirmation |
| CI job | Approved release running | Must verify destination account and byte volume |
| CNI telemetry | Several Pod IDs rotated during rolling update | IP churn alone is not an attack |
| Firewall rule logs | Mostly allowed | Allow verdicts do not certify payload legitimacy |
| Data auditing | No anomalies seen yet | Coverage might be partial |

### 29.3. Checking the Numbers

Further investigation reveals in this scenario:

1. The cloud team upgraded a **flow exporter**, changing its active timeout. **Flow records/s jumped**, making direct historical comparison invalid.
2. A release job uploaded **large container artifacts** to an approved enterprise registry.
3. HTTP/3 went live for selected clients, pushing **UDP/443 up** while TCP/443 fell.
4. One newly deployed backend Pod attempted an **unexpected connection** to an uncatalogued endpoint, transferring minimal bytes before NetworkPolicy denied it.

Thus, **four separate phenomena** overlapped:

- A real, legitimate bandwidth surge from the release job.
- A flow-count distortion caused purely by measurement configuration.
- A protocol mix shift driven by HTTP/3 rollout.
- One **policy-violation candidate** requiring SOC triage rather than dismissal due to low volume.

### 29.4. Why the Global Baseline Misled Everyone

An aggregate outbound baseline mixes together:

- Customer-facing frontend traffic.
- CI artifacts and backups.
- Database egress.
- Public/approved cloud accounts.
- Denied connection attempts toward restricted zones.

Monitoring only **total Mbit/s** blurs business workloads together while **burying tiny unauthorized flows**.

### 29.5. Redesigned Baseline Segmentation

| Group | Key Metrics | Context and Rules |
| --- | --- | --- |
| **CI/build releases** | Bytes up, artifact count, failures | Approved registries + release schedules |
| **Frontend/ingress** | Requests/s, p95 latency, 4xx/5xx, TLS mix | Campaigns and traffic shifts |
| **Course API** | Service peers, requests/s, DB latency | Approved dependency graph |
| **Payment API** | Allowlisted peers/ports, denied attempts | Strict security policy |
| **Database** | Query/export counts, connections, egress | Data owner and backup schedule |
| **Internet edge** | Link utilization, bps/pps, drops | Capacity/SLOs and sensor health |
| **CNI/Kubernetes** | Pod/workload identity, policy verdicts, node paths | HPA, deployments, hostNetwork coverage |
| **DNS** | Queries/s, RCODE, latency, A/AAAA mix | Resolver and application changes |

### 29.6. Triage Classification Flow

~~~mermaid
flowchart TD
    ALERT["Alert: Internet outbound spike"] --> SENSOR["Check exporter/sampling/NAT"]
    SENSOR --> CHANGE["Release/HTTP3/CI job calendar"]
    CHANGE --> METRIC["Compare service + protocol + owner baselines"]
    METRIC --> A["Approved artifact upload"]
    METRIC --> B["Exporter flow-count drift"]
    METRIC --> C["New UDP443 traffic from HTTP3"]
    METRIC --> D["Unexpected small peer attempt"]
    A --> OPS["Operational capacity review"]
    B --> QA["Telemetry model revalidation"]
    C --> VALID["Protocol-shift acceptance tests"]
    D --> SEC["Security triage with policy verdict"]
~~~

### 29.7. Separating Proven Facts from Open Questions

**Confirmed in this lab scenario:** the release job drove the main bandwidth rise; the exporter upgrade altered flow counting; a policy-denied connection occurred; the HTTP/3 rollout shifted transport ratios.

**Unproven from current metrics alone:** whether data exfiltration occurred; whether the denied peer attempt was malicious; whether HTTP/3 bypassed any controls; or whether sensitive records were uploaded. Resolving those requires **destination account IDs, source data audits, app logs, IAM events, and verified coverage**.

### 29.8. Post-Investigation Actions

1. Scope the **release job** baseline to approved schedules, owners, and registries without opening broad cloud allow-alls.
2. Version baselines **before and after the flow exporter upgrade**.
3. Pair HTTP/3 metrics with **requests/s and UDP/TCP mix** context.
4. Alert on **approved peer-graph violations** independent of byte volume.
5. Verify egress policy coverage across IPv6, hostNetwork, and private endpoints.
6. Run canary/holdout tests before promoting updated baseline models.
7. Maintain log integrity, review thresholds, and link incidents to change tickets.

### 29.9. Acceptance Criteria

- Legitimate business uploads avoid false security alerts while still notifying SRE if links near saturation.
- Flow-count shifts tie cleanly to exporter versions without mixing incompatible definitions.
- Low-volume policy violations receive triage attention.
- Sensor outages continue firing coverage alarms.
- Service- and region-level baselines reflect workload and protocol transitions accurately.
- Every finding documents **source data, confidence, owner, and model version**.

## 30. Common Mistakes, Review Questions, and Key Takeaways

### 30.1. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| “Normal means safe” | Baselines absorb unauthorized activity | Combine with policy and approved dependency graphs |
| “One Mbps threshold fits every service” | Backups cause FPs; small apps evade detection | Build baselines per service, role, and schedule |
| “Missing logs mean zero traffic” | Zeroed dashboards create false negatives | Enforce freshness/coverage alerts; keep NULL ≠ 0 |
| “SNMP counters are bitrates” | Confuses cumulative bytes with throughput | Compute deltas over time and handle resets |
| “Mbps equals MB/s” | Off by factor of 8 and unit prefixes | Label bit/s, bytes/s, and SI/binary cleanly |
| “Every flow record is a new connection” | Active timeouts inflate counts | Record exporter timeouts and templates |
| “1:1000 sampling recovers exact flows” | Poor estimates and missed rare flows | Document sampling and confidence bounds |
| “NAT public IP equals one user” | Blames wrong user or device | Use pre/post NAT logs, identity, and timestamps |
| “Large outbound flow equals exfiltration” | Claims exceed evidence | Inspect source data, accounts, and app authorization |
| “Any TCP 443 flow is HTTPS” | Misclassifies protocols | Verify with TLS/proxy/app telemetry |
| “Any UDP 443 flow is HTTP/3” | Misreads custom UDP traffic | Use protocol-aware parsers |
| “Passive TLS 1.3 sensors read certs and payloads” | Fabricates invisible metadata | Verify actual TLS hooks and visibility |
| “No DNS query means no HTTPS” | Ignores caches and DoH/proxy DNS | Correlate DNS + flow + endpoint telemetry |
| “Every spike is an attack” | Breaks approved campaigns or releases | Correlate business/change calendars |
| “p99 of 10 samples is reliable” | Unstable noisy thresholds | Enforce minimum samples and holdout sets |
| “1-hour p95 equals 5-minute p95” | Compares incompatible distributions | Standardize bucket width and quantile definitions |
| “MAD/Gaussian z-scores fit all traffic” | Floods alerts on heavy-tailed flows | Use distribution-aware, seasonal models |
| “Low traffic means healthy service” | Misses app crashes or blind sensors | Track APM/SLOs and sensor coverage |
| “A narrow allow overrides wide rules” | Effective security posture drifts | Audit rule precedence per engine |
| “Exporter upgrades don't touch baselines” | False drift alerts | Version models alongside telemetry schemas |
| “Global bandwidth catches lateral movement” | Small lateral flows hide in totals | Monitor zone/service graphs and policy checks |
| “Pod IPs are stable baseline keys” | Rescheduling breaks history | Key on workload/Pod UID + service identity |
| “Cloud Internet firewalls see all traffic” | Misses private endpoints and SaaS-to-SaaS | Add cloud API/flow audits and CNI telemetry |
| “Existing NetworkPolicy guarantees enforcement” | Unsupported CNIs silently pass traffic | Test effective policy behavior |
| “Falling IPv4 means falling demand” | Misses IPv6 shift | Provide dual-stack per-family and combined views |
| “Many alerts mean many incidents” | Root-cause cascades trigger storms | Deduplicate/group related evidence |
| “Just raise thresholds when noisy” | Masks real prolonged incidents | Triage root cause, review with owner, run shadows |
| “Auto-learning unfamiliar domains is safe” | Poisons baselines and allowlists | Mandate owner review and policy invariants |
| “Baselines eliminate app authorization” | Leaves data-access abuse unchecked | Enforce independent IAM/mTLS/API authZ checks |
| “A finished dashboard means done” | Lacks response workflows and testing | Pair positive/negative tests, owners, and rollback |

### 30.2. Review Questions

**1.** How does a statistical baseline differ from a security allowlist?

*Hint:* A baseline describes what commonly happens; an allowlist defines what is permitted. Common behavior can still be prohibited.

**2.** Why cannot raw SNMP byte counters be plotted directly as throughput?

*Hint:* They are cumulative counters requiring time-delta computation, reset handling, and proper unit conversion.

**3.** Can the p95 of 5-minute samples substitute for the p95 of daily totals?

*Hint:* No; aggregation scales and underlying distributions differ fundamentally.

**4.** Whenever traffic drops to 0, why check sensor health first?

*Hint:* Missing telemetry never proves traffic actually stopped.

**5.** What limits NetFlow/IPFIX for detecting HTTPS data uploads?

*Hint:* No HTTP payload visibility, directional/sampling/aggregation limits, and reliance on NAT mapping logs.

**6.** Switching from HTTP/2 to HTTP/3 can alter which network metrics without changing requests/s?

*Hint:* TCP vs UDP/443 flow splits, concurrent sessions, and transport-layer counters.

**7.** Why is a Pod IP unsuited as a long-term baseline key?

*Hint:* Rescheduling and autoscaling rotate Pod IPs; key on workload/service identity instead.

**8.** A new firewall rule triples deny counts. Should you declare a security incident immediately?

*Hint:* Review the policy change, sources/destinations, expected tightening impact, and actual disruption; denies alone do not prove attacks.

**9.** What does MAD help with, and when does it still fall short?

*Hint:* It resists outliers better than mean/standard deviation, yet still requires seasonality, adequate samples, and distribution awareness.

**10.** Why do global egress byte baselines miss lateral movement?

*Hint:* A handful of unauthorized internal packets disappear inside large aggregate totals.

**11.** When ECH hides true SNI, which data sources help fill context?

*Hint:* Endpoint/process telemetry, managed DNS/proxies, and authorized app/SaaS telemetry.

**12.** How do you separate a real traffic spike from an exporter or sampling change?

*Hint:* Verify exporter versions, templates, active timeouts, independent sensors, and APM metrics.

**13.** If an app maintains flat requests/s while bytes/s climbs, what might be happening?

*Hint:* Larger payloads, disabled compression, cache misses, retries, or altered measurement boundaries.

**14.** Why do business-hour baselines fail on backup or payroll jobs?

*Hint:* Batch schedules, seasonal cycles, and calendar spikes diverge completely from interactive user traffic.

**15.** If telemetry lacks user identity, should you attribute actions from a public NAT IP?

*Hint:* No; mark unknown or join pre/post-NAT mappings using exact timestamps and trustworthy logs.

**16.** How can you estimate whether models miss real incidents?

*Hint:* Test with labeled holdout positive/negative sets, audit sensor coverage and sampling, and inspect policy-violation telemetry.

**17.** Why do cloud private endpoints still need traffic and data baselines?

*Hint:* Cross-account or bulk object transfers can traverse private backbones without ever touching the Internet firewall.

**18.** When is a baseline considered operationally ready?

*Hint:* Verified data quality, representative training windows, clear owner, versioning, sufficient sample counts, holdout testing, and documented scope.

### 30.3. System Design Exercise

An organization operates **branch offices, remote VPN/ZTNA, 2 cloud regions, and a Kubernetes cluster** running sales/HR/payment applications, databases, SaaS storage, and CI/CD artifact pipelines. Design a normal traffic baseline and anomaly detection platform without hurting operations.

Tasks:

1. Diagram the topology: **interface/router → NetFlow/IPFIX/host/CNI/cloud flows → collector → normalization → time series → baseline → detector → SOC/SRE**.
2. Map **network zones, service IDs, ingress/egress boundaries, and approved dependency graphs**.
3. Define metrics and units for bps, pps, flows/s, DNS error ratio, requests/s, and p95 latency.
4. Specify observation points, exporter templates/versions, sampling, direction, and NAT correlation.
5. Separate baselines for **frontend, DB, backup, CI, HR, VPN, and Kubernetes**, explaining why pooling fails.
6. Choose buckets and seasonality covering **weekdays, weekends, nightly backups, and month-end runs**.
7. Show how median, p95, IQR, or MAD are computed alongside minimum sample criteria.
8. Design **missing vs zero** handling and sensor freshness alarms.
9. Write a policy rule catching **unexpected tiny peers regardless of low byte count**.
10. Write a **throughput anomaly** rule tied to release/change calendars.
11. Design DNS, TLS/HTTP/3, and IPv4/IPv6 baselines with explicit coverage tracking.
12. Distinguish app requests/s, flow records/s, and byte throughput when selecting SLOs.
13. Design **model versioning, shadow baselines, and rollback** preventing learning during incidents.
14. Build at least 15 positive and negative lab tests with synthetic events/traffic.
15. Specify log schemas protecting user privacy and evidence integrity.
16. Write runbooks for both **bandwidth spikes** and **telemetry dropouts faking zero**.
17. Define KPIs: sensor coverage, ingestion lag, false-positive rate, time-to-detect/triage, and stale baseline ratio.
18. Assign owners across network, SOC, app, platform, privacy, and change approval.

**Success criteria:** detectors distinguish **statistical outliers from policy violations**, anchor baselines in consistent metrics/sources/schedules, never assume traffic=0 when sensors drop, recognize legitimate spikes, and still catch low-volume unauthorized flows.

### 30.4. Key Takeaways

- **Baselines model typical behavior under specified conditions**, never granting authorization or proving safety.
- **Define metrics, units, direction, sensor, and timing** rigorously before interpreting numbers; never confuse Mbps/MBps, counters/rates, or records/connections.
- **Missing data is not zero**; pipelines require coverage and freshness alarms independent of anomaly detectors.
- **NAT, proxies, overlays, VPNs, and asymmetric routing** reshape visibility; attribution demands verifiable correlation.
- **Partition baselines by service, zone, role, protocol, and business calendar** instead of setting uniform global thresholds.
- **Median, quantiles, IQR, and MAD help under proper bounds**; sample sizes, tail shape, seasonality, and sampling dictate reliability.
- **DNS, TLS, TCP, UDP/QUIC, application, and cloud metrics** offer distinct lenses; encrypted TLS never gives passive observers HTTP plaintext.
- **Policy violations need not exceed traffic volume norms**; a few bytes to a forbidden port/peer still matter.
- **Anomalies do not equal attacks**: campaigns, backups, deploys, autoscaling, protocol shifts, and exporter changes all drive legitimate shifts.
- **Model updates need versioning, holdout validation, shadow evaluation, owner approval, and rollback**; never learn new normals from active incidents.
- **Kubernetes, cloud, IPv6, hostNetwork, and private endpoints** create diverse paths requiring explicit telemetry coverage beyond Internet firewalls.
- **Actionable alerts state evidence, data quality, inference bounds, and runbooks**, protecting both privacy and service availability.
