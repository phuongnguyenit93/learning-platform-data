# Signature-Based Detection in IDS/IPS: Principles, Rule Design, and Operations

## 1. What Is Signature-Based Detection?

**Signature-based detection** is a method of matching observed data against **known patterns or conditions** to identify indicators of behavior, protocols, content, or techniques requiring an alert. In an **Intrusion Detection System (IDS)** and **Intrusion Prevention System (IPS)**, signatures are typically represented as **rules** containing matching conditions and an action upon match.

For example, a security team wants to identify HTTP requests in a lab containing the header **User-Agent: TrainingClient/1.0**. A rule can inspect the decoded User-Agent field and generate an event when this value appears. The event **only confirms that the condition was observed**; it does not prove the sending host is compromised or that an attack succeeded.

In the **SECURITY_NETWORK_SECURITY** module, this is foundational knowledge for implementing defense in depth: segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS protection, wireless networks, and cloud. A sound detection system must know **which portion of traffic it sees**, **which signature matched**, **which action was executed**, and **what evidence is required before confirming an incident**.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain how an IDS/IPS engine decodes packets, reassembles streams, and matches signatures.
2. Distinguish signatures by payload, protocol field, flow state, and IOC.
3. Read a sample rule and explain each match condition and action.
4. Evaluate **true positives, false positives, false negatives**, and the limitations of signature detection.
5. Design workflows for testing, updating, tuning, rolling back, and monitoring rules.
6. Relate signature detection to TLS, NAT, segmentation, VPNs, cloud, and incident response.

## 2. IDS, IPS, and the Role of Signatures

| Concept | Placement/Characteristics | When a Signature Matches | Notes |
| --- | --- | --- | --- |
| **Network IDS (NIDS)** | Typically observes traffic from TAP/SPAN or equivalent network feeds | Generates alerts/logs or investigative data | Out-of-band, generally does not directly drop passing packets |
| **Network IPS (NIPS)** | Placed in the traffic processing path (*inline*) or integrated with enforcement | Can alert, drop, reject, or perform platform-supported actions | Availability and false positives directly impact services |
| **Host IDS/IPS (HIDS/HIPS)** | Collects data and/or enforces policy on endpoints/hosts | Alerts or blocks on host per capabilities | Different observation set than NIDS; can see process/file events |
| **NGFW / firewall with integrated IPS** | Combines connection policy with traffic/content inspection | Applies firewall rules and IPS profiles per policy | **ALLOW on the firewall** does not mean the payload is accepted by IPS |
| **WAF with signature rules** | Observes HTTP/API at the application layer | Blocks/alerts on web patterns per capabilities | WAF focuses on HTTP semantics; does not replace NIDS across the network |

In an **IDS**, alerts typically require operators or automation to verify and handle further. In an **IPS**, a rule may carry a block action, yet **not every matching rule should block**; many organizations run new rules in detection mode before considering enforcement.

**Signature** in this context is not a cryptographic **digital signature** using private/public keys. It is a **detection pattern**; it provides no cryptographic guarantee that a message is authentic or the sender is legitimate.

## 3. Processing Pipeline: From Packet to Alert

~~~mermaid
flowchart LR
    A["Traffic source: TAP, SPAN, or inline"] --> B["Capture and L2/L3/L4 decode"]
    B --> C["Flow tracking / TCP reassembly"]
    C --> D["Protocol parsing and normalization"]
    D --> E["Signature matching"]
    E --> F{"Rule conditions match?"}
    F -- "No" --> G["Continue processing"]
    F -- "Yes" --> H["Alert / log / metadata"]
    H --> I{"Inline IPS and blocking rule?"}
    I -- "Yes" --> J["Drop/reject per engine"]
    I -- "No" --> K["Forward traffic per other policies"]
~~~

This diagram is a conceptual model: exact ordering, fast-pattern engines, flow classification, app-layer detection, rule grouping, and packet-drop behavior depend on the engine/version. **Not all signatures run against the same payload representation.**

### 3.1. Packet Collection and Sensor Placement

Sensors can be placed at:

- **Internet/DMZ edge:** Observes inbound traffic to public services and egress traffic.
- **Between zones:** Monitors east–west traffic, especially User → Server, App → DB, or Dev → Prod.
- **Behind VPN decryption:** Views traffic exiting a VPN tunnel at an authorized observation point; if only outer IPsec packets are visible, application content remains hidden.
- **VPC/VNet/cloud:** Uses traffic mirroring, service insertion, virtual appliances, or host sensors per platform capabilities.

**SPAN does not guarantee receiving every packet** if the mirror port is overloaded or misconfigured. Placing a sensor on one path while traffic takes another creates a **blind spot**. HA/failover can shift routes and blind the sensor if topology is unchecked.

### 3.2. Protocol Decoding and Flow Construction

An HTTP request can traverse these layers:

~~~text
Ethernet frame
  └── IPv4 / IPv6 packet
        └── TCP segment
              └── HTTP request or response
                    ├── Method / URI
                    ├── Headers
                    └── Body
~~~

At the network layer, the engine reads IPs, protocols, ports, and TCP flags. To detect HTTP strings, the engine must properly parse **application data**. TCP may split a string across multiple segments, retransmit segments, or deliver segments out of order; searching raw individual packets may miss patterns.

**Flow tracking** maintains connection context: client/server direction, established/new state, to-server or to-client flow. **Stream reassembly** reconstructs the TCP stream per engine rules; **normalization** resolves supported representation differences so one pattern cannot trivially evade matching via equivalent encodings.

### 3.3. Matching and Event Generation Steps

Engines may combine:

1. **Header/rule prefilter:** source/destination IP, port, protocol, direction, zone/address variables.
2. **Flow state:** established, to-server/to-client, or other engine-tracked states.
3. **Protocol buffer:** URI, Host, DNS query, TLS metadata, decrypted HTTP body content per capability.
4. **Pattern content/regex/byte test:** byte strings, regular expressions, or field conditions.
5. **Threshold/suppression and action:** emit alert, count frequency, throttle notifications; IPS enforces per policy configuration.

Two rules with the same content string but different **flow, scope, protocol buffer, or action** can exhibit very different behavior and false-positive rates.

## 4. Common Types of Signatures

| Type | Example Condition | Strengths | Limitations |
| --- | --- | --- | --- |
| **Byte/payload pattern** | Byte string or magic bytes in observable data | Easy to understand and fast to match clear patterns | Easily missed when encrypted, transformed, or overly specific |
| **Protocol field** | HTTP method/URI/User-Agent; DNS query type; visible TLS metadata | Fewer false matches when checking the right field | Depends on protocol parsers and protocol versions |
| **Flow/state signature** | TCP established, to-server direction, event sequence per flow | Adds context, reduces some accidental matches | Consumes state; may not always see the entire flow |
| **IOC/reputation** | Known IP, hostname, URL, or hash linked to campaigns | Adds detection of investigated infrastructure/artifacts | IOCs expire quickly, IPs are shared, intel becomes stale |
| **Exploit-behavior pattern** | Combination of fields/values suggesting known exploitation | May alert before exploitation succeeds | Matches may be legitimate testing or mere probing |
| **Policy signature** | Prohibited protocol, lab User-Agent, DNS queries outside allowed resolvers | Useful for catching internal policy violations | Policy violation does not equal intrusion |

A **signature** can contain multiple conditions rather than a single string; for example, "TCP established, request to server, URI in HTTP parser contains pattern A, and header X equals value B."

**Contrast with anomaly-based detection:** Anomaly detection compares behavior against a baseline or learned model, capable of catching behaviors without specific signatures, though sensitive to normal operational shifts. Practical systems often combine **signatures + anomalies + endpoint/application logs + threat intelligence** to minimize visibility gaps.

## 5. Reading a Sample Rule in Suricata Syntax

The snippet below is an **illustrative lab example** in Suricata rule style; it alerts on a harmless header purely to learn syntax. Variables **$HOME_NET** and **$EXTERNAL_NET** must match the monitored network. Never deploy rules to a Production IPS without syntax validation and testing on the target engine version.

~~~suricata
alert http $EXTERNAL_NET any -> $HOME_NET any (msg:"LAB HTTP User-Agent TrainingClient"; flow:established,to_server; http.user_agent; content:"TrainingClient/1.0"; nocase; sid:1000001; rev:1;)
~~~

| Component | Meaning |
| --- | --- |
| **alert** | Action to generate an alert on match; does not block by itself |
| **http** | Applies only to data identified and parsed by the engine as HTTP |
| **$EXTERNAL_NET any → $HOME_NET any** | Source/destination address and port criteria; does not inherently mean the real Internet because it depends on variable definitions |
| **msg** | Descriptive alert message for operators |
| **flow:established,to_server** | Restricts to established connections and client-to-server direction per engine semantics |
| **http.user_agent** | *Sticky buffer*: switches matching scope to the User-Agent field extracted by the HTTP parser |
| **content** | String to match inside the selected buffer |
| **nocase** | Case-insensitive matching for the corresponding content |
| **sid** | Signature ID, unique rule identifier within the configuration namespace/scope |
| **rev** | Rule revision number, aiding change tracking |

**Match criteria of the rule:** An HTTP request where the parser sees User-Agent containing **TrainingClient/1.0**, crossing the matching address zones and flow state. It does not prove the sender is a malicious tool; User-Agent is client-supplied and easily spoofed.

### 5.1. Rule for Lab DNS Queries

Another example detecting queries to the simulated domain **ids-lab.example** over DNS/53:

~~~suricata
alert dns $HOME_NET any -> $EXTERNAL_NET 53 (msg:"LAB DNS query marker"; dns.query; content:"ids-lab.example"; nocase; sid:1000002; rev:1;)
~~~

If the DNS resolver **resides inside HOME_NET** or clients use **DoH/DoT**, a rule with this direction/port may not match even though applications resolve the name. **dns.query** is a field provided by the DNS parser; it does not cover encrypted bytes in DNS over HTTPS or DNS over TLS.

A real-world DNS rule must also evaluate **name boundaries, query types, exact vs. substring semantics, and false positives**. Do not treat a simple string match as conclusive evidence of a malicious domain.

### 5.2. Differences Across Snort, Suricata, and Vendors

Snort and Suricata share basic rule syntax concepts, yet **keywords, sticky buffers, decoder support, app-layer parsing, evaluation order, and version-specific features can differ**. A rule running in Suricata is not automatically compatible with Snort or an NGFW IPS.

For real rules, verify:

- Rule syntax and **engine version**.
- Definitions of **$HOME_NET**, **$EXTERNAL_NET**, address groups, and local variables.
- Supported HTTP/DNS/TLS buffers; whether the expected traffic types are actually parsed.
- **SID uniqueness**, revision, metadata, action, and policy interaction/ordering.
- Performance impact, flowbits/xbits/state tracking, and update management.

## 6. What "Indicators" Is a Signature Actually Detecting?

Do not conflate three levels of evidence:

| Level | Example | Valid Conclusion |
| --- | --- | --- |
| **Pattern match** | User-Agent contains lab string; URI contains a token | Observed data matched the rule |
| **Suspicious behavior** | Pattern matches a known technique with fitting network context | Worth investigating; does not prove exploitation succeeded |
| **Confirmed intrusion** | Alert correlates with app logs, unauthorized changes, endpoint evidence, and investigator validation | Grounds to confirm an event within the scope of evidence |

For instance, a CVE-tagged signature may flag a request resembling an exploit payload. **An alert alone does not prove the server runs a vulnerable version**, processed the payload, or was compromised. Confirming requires **asset inventory, vulnerability management data, service version, application logs, and response evidence**.

For IOC rules, an IP matching a threat list does not prove the destination host is malicious: it could be shared hosting, a CDN, reassigned IP space, stale threat intel, or erroneous data.

## 7. Why Does Signature-Based Detection Produce False Positives and False Negatives?

### 7.1. Four Basic Outcomes

| Reality / Decision | Rule Alerts | Rule Does Not Alert |
| --- | --- | --- |
| **Target event occurred** | **True Positive (TP)** | **False Negative (FN)** |
| **No target event occurred** | **False Positive (FP)** | **True Negative (TN)** |

**False positives** can arise from overly broad signatures, legitimate content matching patterns, lack of flow context, authorized testing activity, or stale IOCs.

**False negatives** can result from missing signatures, altered patterns, encrypted traffic, unsupported parsers, sensor blind spots, packet loss, or out-of-scope traffic.

### 7.2. Metrics on a Labeled Sample Set

Given test data with verified ground truth:

\[
\text{Precision} = \frac{TP}{TP+FP}
\]

\[
\text{Recall} = \frac{TP}{TP+FN}
\]

\[
\text{False Positive Rate} = \frac{FP}{FP+TN}
\]

Suppose a test set contains **100 cases requiring detection** and **1,000 normal cases**. The engine scores:

~~~text
TP = 80    FN = 20
FP = 20    TN = 980

Precision = 80 / (80 + 20)   = 80%
Recall    = 80 / (80 + 20)   = 80%
FPR       = 20 / (20 + 980)  = 2%
~~~

Even a small FPR creates many false alerts when normal traffic volume is massive. Thus, balance **detection coverage, investigation cost, latency, performance, and blocking impact**.

**Measurement limitation:** In production, missed events (FN) and true normal events (TN) are rarely known completely. Do not treat "zero alerts" as proof of TN without ground truth; measure on labeled test/exercise datasets.

## 8. The Biggest Limitation: Encrypted Traffic and Visibility Blind Spots

A NIDS observing TLS connection packets generally sees **IP addresses, ports, direction, size/timing, and partial handshake metadata depending on version/config**, but cannot read properly encrypted HTTP URIs, headers, or bodies directly.

| Sensor Location | Typically Visible | Limitations |
| --- | --- | --- |
| Before HTTPS termination | IP/TCP/UDP, visible TLS handshake metadata, flow statistics | No plaintext HTTP body; TLS 1.3 and ECH reduce exposed metadata in some cases |
| Behind a TLS-terminating reverse proxy | Plaintext HTTP on the backend leg if that leg uses HTTP | If the proxy re-encrypts with TLS, an on-wire sensor still cannot read payloads |
| At proxy/WAF with decryption rights | HTTP fields processed by the proxy | Depends on config, log access rights, and data restrictions |
| At endpoint/application | Request metadata, auth outcomes, processing behavior | Must protect privacy, secrets, and log integrity |
| Outside an IPsec VPN tunnel | Outer headers and tunnel parameters | Cannot read inner tunnel content from packet capture alone |
| Behind VPN termination | Decrypted IP flows per observation rights | If apps use HTTPS, HTTP remains encrypted |

**TLS 1.3 does not hide all handshake metadata**: depending on ECH and configuration, fields like SNI may still be visible; conversely, do not assume server certificates always appear in plaintext. Write signatures only on **metadata actually observable**.

### 8.1. Legitimate Solutions

- **Move detection to the right observation point:** WAF/API gateway/application logs after authorized TLS termination.
- **Combine NIDS with endpoint telemetry:** correlate network flows with host behavior when payloads are encrypted.
- **Controlled TLS inspection:** apply only where authorized and policy-compliant; govern certificates/private keys, sensitive data exclusions, and user security impact.
- **Supplement with behavior and metadata:** DNS logs, egress allowlists, anomalous connections, rates, and network fingerprints supported by the product—never treat a standalone fingerprint as proof of intrusion.

Do not downgrade application TLS security just to let a sensor read payloads easily. Weigh **detection goals, data protection, and enforcement points**.

## 9. NIDS/IPS Placement, Network Segmentation, and Path Changes

~~~mermaid
flowchart TB
    I["Internet"] --> F["Firewall / inline IPS"]
    F --> W["DMZ / Web API"]
    W --> A["App zone"]
    A --> D[("DB zone")]
    F -. "Mirror/TAP if supported" .-> N["NIDS sensor"]
    A -. "East-west visibility" .-> E["Internal sensor"]
    N --> S["SIEM / investigation"]
    E --> S
~~~

**North–south monitoring** catches traffic entering from or leaving to the Internet. **East–west monitoring** is vital when a compromised account or workload in one zone attempts to access another zone. Base sensor placement on **data flows and threat models**, not merely where installation is convenient.

### 9.1. Effects of NAT and Routing

- If a sensor sits **before NAT**, the IPs it sees may differ from those seen by the application.
- If a sensor sits **behind NAT**, many clients may appear under one translated IP.
- Asymmetric routing or load balancing can cause a sensor to see only one direction, breaking flow state or missing packets.
- Firewall HA paths change after failover; verify sensors still receive traffic on both paths.
- VLANs/trunks, VXLAN overlays, tunneling, and cloud virtual networking require appropriate decapsulation to avoid misparsing headers.

### 9.2. Signatures Do Not Replace Access Policy

A rule detecting access to an administrative port does not replace a **firewall DENY** or **administrative authentication**. Defense design should restrict connectivity via segmentation and ACLs; authenticate via IAM/mTLS/VPN/NAC; and use IDS/IPS to catch/block suspicious behavior patterns missed by prior layers.

## 10. IDS Alerting, IPS Blocking, and Fail-Open/Fail-Closed Policies

Moving a signature to **IPS block mode** requires greater caution than alert-only. A false positive on rules affecting DNS, payments, or authentication can cause major outages.

| Mode/Action | Behavior | When to Consider |
| --- | --- | --- |
| **Alert** | Logs event; traffic continues per other policies | New rules, medium-confidence rules, or rules needing tuning data |
| **Drop / block** | Discards matching packet/flow per platform | Well-tested rules, clear scope, acceptable impact |
| **Reject** | Sends rejection/reset response per engine/protocol | When active rejection is an approved goal; check app interaction |
| **Threshold / suppression** | Throttles alerts by frequency/source | Cuts noise without inherently altering all enforcement behavior |
| **Disabled** | Rule is not evaluated in the policy set | Incompatible, obsolete, or problematic rule needing rollback |

**Fail-open:** When an inline IPS component cannot inspect traffic, certain deployments can continue passing traffic. **Fail-closed:** Traffic is dropped when policy cannot be enforced. Both choices carry risk; tie the choice to **service type, data sensitivity, and availability requirements**.

Do not assume every sensor/IPS shares identical hardware bypass, fail-open, or action mechanics. In HA configurations, test scenarios where the sensor/engine hangs while interfaces stay up.

## 11. Lifecycle of a Signature from Detection Idea to Operations

A good rule requires **provenance, clear intent, test evidence, an owner, and a rollback path**.

~~~mermaid
flowchart LR
    A["Detection requirement / threat intelligence"] --> B["Write or select rule"]
    B --> C["Define scope and test data"]
    C --> D["Syntax validation & offline replay"]
    D --> E["Deploy alert-only / canary"]
    E --> F["Measure FP, TP, performance"]
    F --> G{"Sufficiently reliable?"}
    G -- "Not yet" --> B
    G -- "Pass" --> H["Approve action, rollout"]
    H --> I["Monitor, review, expire/rollback"]
    I --> A
~~~

### Step 1. State the Hypothesis and Target Behavior

Instead of writing "need to block hackers," state:

> "Detect plaintext HTTP requests to the lab application group carrying User-Agent marker TrainingClient/1.0, in order to verify the rule and logging pipeline."

For production rules, state **assets, technique, preconditions, confidence, observation source, desired action, and limitations**.

### Step 2. Define Scope Using Assets and Data Flows

Specify exact **HOME_NET**, source/destination zones, traffic direction, ports, protocols, applications, network exceptions, and NAT info. Avoid running rules configured for "any IP/port/protocol" when the target involves a specific endpoint.

### Step 3. Prepare Labeled Data

The test corpus should include:

- **Positive samples:** legitimate lab fixtures proving the signature fires when conditions hold.
- **Negative samples:** similar normal traffic, other protocols/ports, and cases that should not match.
- **Segmented/stream variants:** requests split across multiple TCP segments, bidirectional sessions, retransmissions, and edge cases parsers might miss.
- **Approved production-representative samples:** sanitized to protect sensitive data and compliant with retention rules.

**Never send live exploit payloads against unauthorized systems to "test an IPS."** Use harmless markers, authorized traces/pcaps, and lab verification scripts.

### Step 4. Syntax Check and Replay

With engines like Suricata, workflows typically include **rule validation** and **offline pcap replay** in a test environment. Conceptual example (filenames and flags vary by version/config):

~~~text
rule file lab.rules -> syntax validation -> offline sample.pcap
                                       -> alert logs -> compare expected
~~~

Ensure testing uses the **same engine version, parser settings, HOME_NET, and relevant features** as the target system; passing on simulated data does not prove production traffic will be visible.

### Step 5. Deploy in Observation Mode

Deploy with `alert` action to a small group or monitor mode if supported. Gather alert metadata, alert-to-flow/request ratio, confirmed false positives, CPU/memory, packet drops, and latency.

### Step 6. Tune Based on Root Cause

Adjust **source/destination**, zones, flow direction, app-layer buffers, additional content conditions, tightly scoped exceptions, thresholds, and actions. After every tuning change, re-test **both positives and negatives**: silencing alerts by disabling rules or excluding overly broad subnets can hide detection gaps.

### Step 7. Controlled Rollout and Rollback

Blocking rules require review, an owner, and a rollback schedule. For critical traffic, monitor **HTTP errors, DNS failures, latency, session resets, and DENY/ALLOW policies** before and after rollout.

### Step 8. Rule Updates and Retirement

Signatures age out as apps are patched, protocols evolve, or IOCs expire. Track **signature set version, SID/rev, changelog, release date, threat intel source, confidence, review date, and exceptions**. Automated updates can also introduce regressions; test and roll out in waves.

## 12. Designing Rules to Reduce False Positives

| Weak Design | More Accurate Design | Reason |
| --- | --- | --- |
| Match string anywhere in raw payload | Select proper app-layer buffer such as URI, HTTP header, or DNS query | Avoids matching unrelated data |
| Match any source/destination | Restrict zones, services, direction, and relevant assets | Adds context and narrows scope |
| Use old IP IOCs to block enterprise-wide | Check freshness, ownership, CDN/shared hosting, context | Reduces risk of blocking legitimate services |
| Match short, collision-prone strings | Combine multiple distinctive conditions if supported by detector | Reduces accidental matches |
| Ignore TCP reassembly | Use parser/flow awareness and test segmentation | Reduces misses from split strings |
| Label any signature match "compromised" | Keep alert wording aligned with observed conditions and evidence | Avoids overclaiming during investigations |
| Enable drop immediately after writing | Validate, run alert-only, measure FP/FN, then consider block | Prevents breaking services with untested rules |

**Tuning is not only about accuracy.** Overly complex rules, expensive regexes, or excessive state tracking can spike CPU and memory, causing **packet drops** and **reduced visibility**. Balance rule complexity against sensor capacity at real load.

### 12.1. Fast Pattern, Rule Ordering, and Performance

Many engines use **prefilter/fast pattern matching** to narrow down which rules undergo full evaluation. Some rules support optimization keywords like **fast_pattern** per syntax. Picking a common, overly short string or the wrong buffer can degrade performance.

Do not assume **"top rules evaluate first and stop at the first match"** like firewall ACL first-match semantics. IDS/IPS engines may evaluate multiple signatures against the same traffic, applying **action precedence**, rule groups, and distinct threshold logic. This governs **alert counts**, **drop** behavior, and rule interactions.

## 13. Offline Practice: Simulating Signature Matching on Log Events

This lab processes only **simulated HTTP data**; it makes no network connections, scans no services, sends no requests, and runs no live IPS rules.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class HttpEvent:
    id: str
    direction: str
    protocol: str
    established: bool
    user_agent: str
    should_alert: bool  # Ground truth label for lab data


events = [
    HttpEvent("e1", "to_server", "http", True,
              "TrainingClient/1.0", True),
    HttpEvent("e2", "to_server", "http", True,
              "Mozilla/5.0", False),
    HttpEvent("e3", "to_client", "http", True,
              "TrainingClient/1.0", False),
    HttpEvent("e4", "to_server", "dns", True,
              "TrainingClient/1.0", False),
    HttpEvent("e5", "to_server", "http", True,
              "lab-trainingclient/1.0 variant", True),
    HttpEvent("e6", "to_server", "http", False,
              "TrainingClient/1.0", False),
]


def signature_match(event: HttpEvent) -> bool:
    """Simulates http + established/to_server + content/nocase conditions."""
    return (
        event.protocol == "http"
        and event.established
        and event.direction == "to_server"
        and "trainingclient/1.0" in event.user_agent.lower()
    )


tp = fp = tn = fn = 0
for event in events:
    hit = signature_match(event)
    print(event.id, "ALERT" if hit else "NO_ALERT")
    if hit and event.should_alert:
        tp += 1
    elif hit and not event.should_alert:
        fp += 1
    elif not hit and event.should_alert:
        fn += 1
    else:
        tn += 1

print(f"TP={tp} FP={fp} FN={fn} TN={tn}")
precision = tp / (tp + fp) if tp + fp else 0
recall = tp / (tp + fn) if tp + fn else 0
print(f"Precision={precision:.0%}; Recall={recall:.0%}")
~~~

Expected output:

~~~text
e1 ALERT
e2 NO_ALERT
e3 NO_ALERT
e4 NO_ALERT
e5 ALERT
e6 NO_ALERT
TP=2 FP=0 FN=0 TN=4
Precision=100%; Recall=100%
~~~

**Interpretation:** This dataset is tiny and contrived to match cleanly, so 100% Precision/Recall **cannot be treated as an operational guarantee**. The Python function checks pre-decoded fields; it does not parse pcaps, reassemble TCP, validate HTTP, or replace a real rule engine.

### Extension Exercises

1. Add an event whose User-Agent contains the marker but comes from **authorized testing**; adjust **should_alert** per investigation goals and analyze FP.
2. Add a valid HTTP event that should alert but uses a slightly altered User-Agent string; demonstrate **FN** and discuss signature coverage limits.
3. Add a **zone** field and restrict the rule to external sources and lab destinations; compare alert counts.
4. Add a **transport_is_encrypted** flag: explain why a NIDS without plaintext access cannot run this function on HTTP headers inside TLS.

## 14. From Alert to Investigation: Required Data Fields

A signature-based IDS/IPS event should carry enough **context to reconstruct the decision**, while avoiding placing secrets and sensitive data into logs.

| Field | Use |
| --- | --- |
| Timestamp with standard timezone | Correlate events across sensors, firewalls, DNS, servers, and endpoints |
| Sensor ID, interface/zone, capture location | Know where traffic was seen and whether NAT/routing altered it |
| Source/destination IP, port, protocol | Identify flow and parties after accounting for NAT |
| Direction/flow ID, session metadata | Correlate multiple packets/alerts in the same connection |
| SID, revision, signature message | Know **which exact rule** and revision matched |
| Signature source, category, severity, confidence | Gauge rule quality; not automatically equivalent to real incident severity |
| Action: alert/drop/reject | Distinguish observation from enforcement |
| App protocol, matched fields | Understand why the signature conditions triggered |
| Hostname/SNI/DNS query when lawfully visible | Assist service identification; evaluate spoofing and encrypted metadata |
| Asset owner, environment, business context | Distinguish production/staging, sensitive assets, test traffic |
| Authorized log/packet reference | Retrieve evidence without indiscriminately copying sensitive plaintext |

### 14.1. Handling an Alert

1. **Verify source:** Is the sensor healthy? Does the alert have a valid timestamp, SID/rev, event type, and packet/flow context?
2. **Understand the rule:** Which exact field matched? Content, flow, DNS name, IOC, or decoded protocol?
3. **Enrich asset:** Which machine/service owned that IP at alert time? Are NAT, load balancer, VPN, proxy, or cloud NAT involved?
4. **Correlate other sources:** Firewall actions, WAF, DNS, application logs, EDR, vulnerability inventory, or deployment changes.
5. **Classify:** False positive, legitimate activity violating policy, suspicious needing investigation, or confirmed intrusion.
6. **Scoped response:** With sufficient evidence, apply controls such as rate limiting, rule updates, access adjustments, host isolation, or app fixes per playbook.
7. **Feed back to rules:** Record evidence for upgrading action, tuning, lowering severity, or retiring the signature.

### 14.2. Illustrative JSON Event Example

This is a **self-described lesson schema**, not a claim to match every Suricata EVE JSON record:

~~~json
{
  "timestamp": "2026-01-10T10:15:00Z",
  "sensor": "nids-dmz-lab",
  "event_type": "alert",
  "source_ip": "198.51.100.10",
  "destination_ip": "192.0.2.10",
  "destination_port": 80,
  "protocol": "TCP",
  "application_protocol": "http",
  "signature_id": 1000001,
  "signature_revision": 1,
  "signature_name": "LAB HTTP User-Agent TrainingClient",
  "action": "alert",
  "observed_field": "http.user_agent",
  "observed_value": "TrainingClient/1.0",
  "assessment": "untriaged"
}
~~~

Addresses **192.0.2.0/24** and **198.51.100.0/24** are TEST-NET documentation ranges. The **observed_value** field is illustrative for the lab; production requires **data minimization**, masking, retention, and proper log access controls.

## 15. Case Study: DNS Signature Disrupts Legitimate Queries

**Hypothetical scenario:** An enterprise enables an IPS on DNS egress from the employee network. A domain-based signature from an IOC feed is set to **drop** immediately upon update. Minutes later, a department loses access to a partner application.

### 15.1. Ordered Investigation

| Step | Question | Evidence to Inspect |
| --- | --- | --- |
| Confirm impact | Are DNS failures caused by the IPS or resolver/ISP? | DNS client logs, resolver logs, service health |
| Identify rule | Which SID/rev began spiking hits and drop actions? | IPS alert logs, deployment history |
| Inspect match content | Did exact domain, suffix, substring, DNS type, or metadata match? | Rule definition, parsed DNS fields |
| Assess IOC source | Is the indicator fresh? Could the domain/IP be shared or reassigned? | Threat intel metadata and authorized sources |
| Check scope | Does the rule apply enterprise-wide or only to one group? | Zone, source/destination, policy bindings |
| Decide adjustment | Can we narrow it, switch to alert-only, or roll back the new rule? | Approval, impact, and test plan |
| Confirm recovery | Do legitimate domains resolve again while needed rules remain effective? | DNS query test, allow/deny matrix, business telemetry |

**Hypothetical root cause:** The IOC expired or the rule performed substring matching, catching a legitimate domain. **Note:** This is an illustrative scenario, not proof that every DNS outage is caused by a signature.

### 15.2. Remediation Measures

- Move the offending rule to **alert-only** or roll it back per procedure if blocking lacks sufficient evidence; do not disable the entire IPS over one faulty rule.
- Add exact domain boundary checks, IOC provenance, confidence TTLs, and target scoping; re-test legitimate DNS/HTTPS traffic.
- Separate **experimental rules** from **rules verified safe for blocking**.
- Set canaries/monitors on DNS queries, critical APIs, latency, and drop rates before each update.
- Record rule ID, revision, change timestamp, owner, test results, and rollback plan.

**Lesson:** An IPS is only valuable when **accuracy, scope, and availability** are governed. A technically valid signature match can still cause harm if its action and scope are wrong.

## 16. Pre-Production Signature Test Matrix

| Test ID | Scenario | Expectation |
| --- | --- | --- |
| SIG-01 | Plaintext HTTP in lab with User-Agent marker and valid flow | Alert generated with expected SID/rev |
| SIG-02 | Normal HTTP without marker | No alert from the lab rule |
| SIG-03 | Marker string appears in an unrelated buffer | No match if rule inspects User-Agent only |
| SIG-04 | DNS traffic instead of HTTP | Does not match HTTP rule |
| SIG-05 | HTTP inside TLS undecrypted at sensor | No claim of HTTP payload matching on encrypted traffic |
| SIG-06 | Traffic from out-of-scope source/zone | Does not match scope-restricted rule |
| SIG-07 | Marker split across multiple TCP segments in lab | Detected per verified reassembly/parser capability |
| SIG-08 | New rule in alert-only mode | Traffic is not dropped merely by alert action |
| SIG-09 | Approved IPS block in lab | Blocks positive samples cleanly without breaking negative samples |
| SIG-10 | Simulated packet loss/sensor overload in authorized lab | Metric/alert raised for visibility loss |
| SIG-11 | Firewall HA fails over to peer node | Sensor continues seeing flows or reports blind spot |
| SIG-12 | Ruleset update causes errors/FPs | Rule/version rollback works and service recovers |
| SIG-13 | NAT/proxy changes IP seen at sensor | Asset correlation still resolves true source |
| SIG-14 | DNS via internal resolver or DoH/DoT | Do not assume DNS/53 rule sees all queries |
| SIG-15 | Normal application load spike | CPU/memory/latency/drop rate stay within approved limits |

Each case should record **engine version, config version, sensor placement, source/destination, protocol, ground truth label, SID/rev, action, actual outcome, and authorized log/pcap evidence**. Test in **passive mode first**, then evaluate enforcement changes only if approved.

## 17. Monitoring Detection Quality and Sensor Reliability

IDS/IPS monitoring must cover both **device health** and **signature quality**:

| Group | Metrics/Signals | Action When Anomalous |
| --- | --- | --- |
| Capture | Packet drops, missed flows, interface errors, SPAN congestion | Check topology, bandwidth, capture mode, sensor sizing |
| Engine | CPU, memory, flow table, reassembly/decoder errors | Optimize ruleset, parser config, or scale capacity |
| Detection | Alert volume/SID, distribution by zone, verified false positives | Tune scope, thresholds, severity, and rule logic |
| Coverage | Encrypted or uncollected flows/protocols | Adjust placement, integrate endpoint/WAF/logs |
| Update | Signature age, feed freshness, revision drift across nodes | Audit sources, update schedule, and config synchronization |
| IPS impact | Drops/rejects by SID, HTTP errors, DNS failures, latency | Correlate with rollouts, tune, or roll back |
| Response | Time to triage, triage completion rate, duplicate alerts | Improve grouping/correlation, runbooks, owner assignment |
| Governance | Ownerless rules, expired rules, unreviewed exceptions | Audit and retire rules/exceptions per process |

**Do not treat "high alert count" as proof of good detection.** It could reflect legitimate traffic, overly broad rules, or real attacks. **Do not treat "low alert count" as safety**, as sensors may be blind, lack signatures, or fail to see TLS payloads.

### 17.1. Rule Quality Across Environments

A rule suited for **Production Web API** may not fit **Dev/QA**, where test tools and approved anomalous traffic run. Thus, **per-environment policy/rule profiles** can be used, while ensuring Dev/QA never becomes a bypass path into Prod simply because test traffic is permitted.

Governance example:

~~~text
Signature:       LAB_HTTP_UA_001
Owner:           SOC / Detection Engineering
Scope:           Lab HTTP service only
Environment:     Staging training
Default action:  Alert
Expected FP:     Legitimate test connections if using the same marker
Validation:      Positive/negative fixture
Review date:     Per operational schedule
Rollback:        Disable only this rule via configuration workflow
~~~

## 18. Common Misconceptions

| Misconception | Correct Explanation |
| --- | --- |
| "Signature-based IDS detects every attack." | Detects only behaviors/patterns matching rules and visible to the sensor; unknown threats or variants can be missed. |
| "A signature match means exploitation succeeded." | A match only confirms rule conditions; investigate with asset and application evidence. |
| "IDS and IPS are the same because both use signatures." | IDS typically alerts out-of-band; IPS can block when placed in the traffic processing path. |
| "Enabling drop on all signatures is safer." | FPs can take down services; actions must follow testing and risk assessment. |
| "Signatures are digital signatures." | Signatures here are condition patterns, not cryptographic authentication. |
| "NIDS always reads HTTPS content." | TLS encrypts payloads; requires an authorized decryption point or endpoint telemetry. |
| "One regex on raw packets catches every HTTP request." | TCP segmentation, retransmissions, and protocol normalization can cause raw scanning to miss or mis-match. |
| "No alerts means no attacks." | The sensor may miss traffic, drop packets, lack rules, or see encrypted patterns. |
| "One IP IOC match proves a malicious endpoint." | IPs can be shared or IOCs stale; verify context and provenance. |
| "First matching rule always wins like a firewall ACL." | IDS/IPS engines may evaluate multiple signatures, action precedence, and policy groups differently from first-match. |
| "Having IDS/IPS eliminates the need for firewalls, segmentation, and authentication." | Each layer addresses different risks; IDS/IPS complements defense in depth. |
| "A syntactically valid rule is guaranteed effective." | It also needs the right buffers, flows, HOME_NET, capture placement, performance, and semantic testing. |
| "During firewall failover, sensors always see full traffic." | Paths may shift, creating blind spots unless mirrors/sensors cover both branches. |

## 19. Self-Check Questions

1. **What does signature-based detection observe and compare?** Collected fields/packets/flows against patterns and conditions defined in rules.
2. **Why can the same string in different buffers produce different results?** HTTP User-Agent, URI, and body carry different semantics; sticky buffers and parsers scope the match area.
3. **Does an IDS alert mean traffic was blocked?** No. Blocking only occurs if an IPS/enforcement mechanism and corresponding action were actually applied.
4. **Why is stream reassembly needed?** Because a single application string can span multiple TCP segments or arrive out of order.
5. **Does a CVE-signature alert prove the server was successfully exploited?** No; you must verify vulnerable versions, request handling, system state, and corroborating evidence.
6. **How does a True Positive differ from a False Positive?** TP is an alert on an event truly needing detection; FP is an alert when that event did not occur.
7. **When does a rule carry high false-negative risk?** When the pattern is missing, mutated, TLS-encrypted, unsupported by parsers, or when the sensor drops packets/sits off-path.
8. **Why must HOME_NET be configured accurately?** Because scope governs matching conditions; misconfiguration causes blind spots or false alerts.
9. **When should a rule move from alert-only to drop?** After verifying target, scope, performance, FP/FN, business impact, and securing approval/rollback.
10. **How do you tell "no attack" apart from "sensor not seeing traffic"?** Check health/capture metrics, topology, packet drops, supplementary log sources, and controlled positive tests.

### Scenario Exercise

A system runs a public HTTPS Web API, a NIDS placed in front of the reverse proxy, and an IPS on the internal HTTP link from proxy to backend. The SOC wants a signature checking HTTP request URI and User-Agent:

1. Diagram sensor placements and state **which device can observe which fields** when the proxy terminates TLS and forwards HTTP to the backend.
2. Write a **detection hypothesis** using only a harmless marker and an illustrative rule specifying source/destination, flow, buffer, and **alert** action.
3. Define at least three **positive samples** and five **negative samples**, including requests placing the same string in other fields.
4. Explain why a plaintext HTTP rule on the outer-TLS NIDS **cannot directly detect** HTTPS URI/User-Agent values.
5. Outline a plan to transition to IPS block mode given good test results, including owner, approvals, canary, and rollback.
6. Identify metrics that detect visibility loss during firewall HA failover.

## 20. IDS/IPS Signature Operations Checklist

- [ ] Identified assets, threat scenarios, data flows, and sensor placements?
- [ ] Confirmed whether rules analyze raw packets, streams, or app-layer fields?
- [ ] Aligned HOME_NET, EXTERNAL_NET, zones, sources/destinations, protocols, and ports with the environment?
- [ ] Verified visibility for HTTP, DNS, TLS, VPN, and encrypted traffic?
- [ ] Version-managed engine/version, keywords, SID/rev, and rulesets?
- [ ] Created labeled positive and negative test samples for rules?
- [ ] Verified parsers/reassembly and traffic legs crossing NAT, proxies, HA, or cloud?
- [ ] Measured false positives, misses, throughput, packet drops, and latency?
- [ ] Aligned alert/drop/reject actions and fail-open/fail-closed behavior with policy?
- [ ] Tested in lab/canary/monitor mode prior to enforcement changes?
- [ ] Assigned owners, IOC/signature review schedules, and update/rollback policies?
- [ ] Ensured alerts provide sufficient investigative metadata without exposing secrets/PII?
- [ ] Correlated signatures with firewall, DNS, WAF, endpoint, and application logs?
- [ ] Tested both traffic that must **ALLOW** and cases that must **DENY/BLOCK**?
- [ ] Planned coverage re-checks after routing, TLS termination, and failover changes?

**Conclusion:** Signature-based detection enables IDS/IPS to quickly spot **defined patterns**, yet security value only emerges when **patterns are sound, flows are fully observed, rules are tested, and alerts are interpreted with evidence**. To build secure networks, pair signatures with **segmentation, firewalls, authentication, TLS, endpoint monitoring, and response procedures**, weighing both detection efficacy and outage risk before enabling IPS blocking.
