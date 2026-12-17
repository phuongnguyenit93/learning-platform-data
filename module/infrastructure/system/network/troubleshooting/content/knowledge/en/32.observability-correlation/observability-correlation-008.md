# Organizing an Evidence Dossier So Others Can Re-Verify Conclusions

An operations team receives an incident: **“Payment app returns HTTP 504 after a network route change.”** One person pastes a screenshot of a single `upstream timed out` log line; a second attaches a PCAP file without stating which interface it was captured on; a third declares “DNS is definitely broken” because post-incident `nslookup` returns a different IP. Once the incident ends, the next on-call shift cannot answer basic questions: *which exact requests failed, at what timestamps, which IP did the app actually connect to, who emitted the logs, were host clocks skewed, and is there evidence ruling out firewalls or DNS?* Without a verifiable dossier, even a correct conclusion is untrustworthy and cannot support ongoing operations.

This lesson belongs to the **Observability Correlation** chapter of the `NETWORK_TROUBLESHOOTING` module. The module's goal is network diagnostics grounded in symptoms, blast radius, DNS/IP/routing/TCP/TLS/HTTP, packet captures, and logs—**not guessing configuration changes**. This lesson focuses on **organizing a re-checkable evidence dossier**: separating observations from inferences, recording provenance and integrity, correlating timestamps and correlation IDs, stating measurement limits, documenting falsified hypotheses, protecting sensitive data, and handing off cleanly. Example domains, IPs, IDs, outputs, and measurements are **simulated** unless noted otherwise.

> **Practical definition:** A *re-checkable evidence dossier* does not necessarily let someone regenerate exact **historical packets** or reproduce the outage on demand. It must allow an authorized reviewer to **trace every conclusion back to raw evidence**, inspect formulas, filters, and timestamps, re-apply the analytical rules themselves, and know precisely what was *observed*, what is *only a hypothesis*, and what remains *unverifiable*.

## 1. Learning Objectives

After this lesson, you can:

- Design an evidence dossier for a network incident covering **scope, timeline, provenance, artifact registry, hypotheses, conclusions, and re-verification**.
- Distinguish **directly observed events**, **derived measurements**, **causal arguments**, **verified mitigations**, and **unknowns**.
- Collect and correlate logs, metrics, distributed traces, DNS records, route snapshots, socket/PCAP/flow logs, firewall/proxy/server events, and cloud/Kubernetes state.
- Define **UTC timestamps, clock offsets, uncertainties, and time windows**, separating wall-clock time from elapsed/monotonic durations.
- Apply proper correlation keys: **trace/span IDs, request IDs, DNS transactions, TCP five-tuples, NAT mappings, Pod UIDs, IP:ports, and deployment versions**.
- Store **raw data**, filtered/redacted views, commands/tool versions, SHA-256 digests, and chain of custody properly—understanding that hashes **do not automatically prove collection provenance**.
- Build a **claim → evidence → counter-evidence → confidence → next test** matrix instead of unsupported assertion tables.
- Document **how others can re-verify** every claim without changing firewalls, restarting production, or deliberately inducing outages.
- Minimize data collection, redact secrets, enforce least-privilege access, govern retention, and control sharing without destroying evidentiary value.
- Complete a diagnostic runbook and incident handoff template verifiable with transparent PASS/FAIL criteria.

## 2. What Does “Re-Checkable” Mean in Network Troubleshooting?

Distinguish three levels that are often lumped together:

| Level | What Can the Reviewer Do? | Prerequisites | Must Not Promise |
| --- | --- | --- | --- |
| **Audit trail** | See who collected evidence, when, how, and under what scope | Artifact IDs, origin, metadata, and access controls | Hashes/screenshots automatically prove content truth |
| **Re-analysis** | Re-run filters, queries, and formulas on the **same raw data** | Intact raw artifacts, filters, queries, timezones, tool versions | Running a live query today on mutating data matches yesterday's snapshot |
| **Reproduction** | Repeat measurements under equivalent conditions to confirm behavior | Sufficiently similar network/version/source/policy and test authorization | Transient faults will recur on demand; never break production intentionally |

**Minimum bar of this lesson:** every major claim must achieve **audit trail + re-analysis** within data retention limits. **Reproduction** is an optional goal when safe and feasible, not a prerequisite for calling every incident analysis valid.

### 2.1. An Unsupported Conclusion

~~~text
CONCLUSION: "Firewall blocks TCP/443."
EVIDENCE: "Could not telnet."
~~~

Missing at minimum: source IP/namespace, destination IP/port, timestamp, DNS answer, how TCP was tested, timeout vs RST, route, firewall decision/counters or capture, host/container context, and competing causes. DNS might have pointed to the wrong IP or the server was not listening.

### 2.2. A Re-Checkable Conclusion

~~~text
CL-04 — Between 09:14:21.0–09:14:27.0 UTC,
source Pod checkout-7b6d (Pod UID ...), IP 10.20.2.15,
sent TCP SYN to 10.42.7.12:443 on the observed interface,
without observing SYN/ACK at the source within the 3s connect timeout.

EVIDENCE:
E-014 — Client PCAP, capture interface eth0, filter,
        clock +20ms ±10ms, 172 packets, original SHA-256.
E-015 — DNS response at 09:14:20.8 UTC: A=10.42.7.12.
E-016 — ip route get 10.42.7.12: route via eth0.
E-017 — Firewall flow log for matching flow/source/dst and window,
        action=DENY at exact enforcement point (if available).

BOUNDED CONCLUSION:
TCP connect from this source did not complete; with E-017 verified
matching flow and time, firewall DENY is a consistent mechanism.
Does not prove server/backend failure or that all sources are affected.
~~~

If E-017 is **absent**, never write “firewall DENY” from the absence of SYN/ACK; write only “path prior to response is undetermined; route/SG/NACL/server return path remain hypotheses.”

## 3. Workflow Diagram: Raw Data → Verifiable Claims

~~~mermaid
flowchart LR
  S["Telemetry sources<br/>logs / metrics / traces / PCAP<br/>DNS / routes / cloud config"] --> C["Collect with metadata<br/>source, UTC, scope, query"]
  C --> R["Immutable raw artifact<br/>access control, digest"]
  R --> D["Derived view<br/>filter, normalize, aggregate"]
  D --> X["Correlation<br/>request ID, 5-tuple, timeline"]
  X --> H["Hypotheses & falsifiers<br/>alternative explanations"]
  H --> K["Confidence-rated claim<br/>linked to artifact IDs"]
  K --> V["Independent re-analysis<br/>query/filter + expected output"]
  V -. "Discrepancies explained or claim revised" .-> H
~~~

**Never overwrite raw data with derived output** and delete the original. Redacting logs to protect sensitive data is mandatory, yet the shared redacted copy must be labeled a **derived copy**, documenting which fields were masked and how authorized reviewers can verify against the raw vault.

### 3.1. Four Roles to Define

| Role | Responsibility | Example |
| --- | --- | --- |
| **Evidence collector** | Collects data and logs metadata; retains raw per policy | On-call network engineer |
| **Evidence custodian** | Manages access controls, integrity, retention, and handoff | SOC/SRE/incident platform owner |
| **Analyst** | Correlates data, drafts claims, and records counter-evidence | SRE/DB/network analyst |
| **Independent reviewer** | Audits evidence from scratch, re-runs filters, validates claims | Next-shift engineer, security reviewer |

One person may hold multiple roles in a small incident, yet **the reviewer must know exactly what the analyst transformed**, rather than just viewing dashboard screenshots or reading summaries.

## 4. Incident Scope Is Part of the Evidence

When opening a dossier, document **who/what was affected** before debating causes:

- **Source:** app/process, Pod UID, namespace, node/VM, OS, subnet/VPC/VNet, users/sites, IP family.
- **Destination:** FQDN, actual IP (A/AAAA/chosen IP), protocol/port, Service VIP, load balancer, backend resource, and region/AZ.
- **Time span:** onset, detection, mitigation, recovery, UTC with uncertainty where relevant.
- **Measurable symptoms:** DNS/TCP/TLS/HTTP timeouts, resets, 5xx, retrans, RTT/latency percentiles; **numerator/denominator and sample size**.
- **Comparators:** healthy sources/backends of the same class, before/after change periods, retry attempts; avoid saying “all” from a single sample.
- **Recent changes:** deployments, policies, routes, DNS, certificates, proxies, cloud services, or traffic patterns—*temporal proximity to an error does not automatically prove causality*.

Good scope statement example:

~~~text
From 09:14 to 09:20 UTC:
  31/420 HTTP requests from namespace checkout in zone-b
  to payments.internal.example:8443 returned HTTP 504 (7.38%),
  while zone-a saw 1/399 (0.25%).

Metrics source: gateway.requests_total; query + filters E-031.
Retries noted: metric counts gateway attempts, not
unique business transactions (no deduplication applied).
~~~

Illustrative figures are computed from **filtered raw counters in the same window**; never infer “7.38% of users failed” from a metric counting attempts. When counter resets or new series appear, `increase`/`rate` must be chosen and interpreted according to metric type, scrape interval, and missing series.

## 5. Separate “Observation,” “Interpretation,” “Conclusion,” and “Recommendation”

| Statement Type | Example | Proper Status |
| --- | --- | --- |
| **Observation** | “Client capture saw 4 SYN retransmissions and no SYN/ACK in the window.” | Observed fact within filter/time scope |
| **Derived measurement** | “Client read timeout after 2.98s between request send and exception.” | Includes formula, clock source, and event IDs |
| **Inference** | “The return path may be blocked.” | Hypothesis, not yet confirmed |
| **Cause claim** | “Firewall rule #R-24 at hub DENYs this exact flow per matched decision log.” | Conditional conclusion once rule/action and flow align |
| **Mitigation claim** | “After change R-24, source Pod tests PASS 100/100 and flow logs ALLOW.” | Specific test scope/run, not all future conditions |
| **Recommendation** | “Split rule strictly by source CIDR and port; deploy canary with rollback.” | Deliberated action, not yet executed |

Every assertion should carry a **claim ID** (`CL-001`), linked **artifact IDs**, and a certainty tier: `OBSERVED`, `SUPPORTED`, `PLAUSIBLE`, or `UNVERIFIED`. Organizations may use other labels provided definitions stay fixed throughout the dossier.

### 5.1. A Rule Against Overclaiming

**Seeing no reply packet in one PCAP is not conclusive proof no reply ever existed.** Ask: which interface was captured, what did filters drop, were there packet drops or offloads, was it before or after NAT, what was the host clock offset, and did the capture stop early? State **limiting conditions** directly inside the claim.

## 6. One Evidence Unit: Mandatory Metadata

Treat each log export, query result, capture, or snapshot as an **artifact with its own ID**. Minimum fields:

| Field | Content to Record | Example |
| --- | --- | --- |
| `evidence_id` | Unique, never reused ID | `E-014` |
| `type` | `PCAP`, `LOG`, `TRACE`, `METRIC_QUERY`, `DNS_QUERY`, `ROUTE_SNAPSHOT`... | `PCAP` |
| `origin` | Originating system and observation point | `checkout-pod UID..., eth0 netns` |
| `collector` | Authorized person/tool/service collecting | `oncall-network` |
| `time_range_utc` | Start/end and timestamp source | `09:14:18–09:14:30Z` |
| `clock_quality` | Offset/uncertainty/sync status | `+20ms ±10ms` |
| `scope` | Host/namespace, flow, filters, region, labels | `dst=10.42.7.12:443` |
| `collection_method` | Command/API/query, arguments, tool version | `tcpdump -i eth0 ...` |
| `source_version` | OS/kernel/app/service/config when relevant | `kernel 6.x, image digest...` |
| `raw_location` | Vault/object reference, no secret URLs | `incident://INC-247/E-014/raw` |
| `digest` | SHA-256 of raw artifact if file-based | `sha256:...` |
| `transformation` | Normalized/redacted view, filter, script/version | `Wireshark display filter...` |
| `access_and_retention` | Authorized readers, retention/deletion deadline | `SRE+SOC; 30d per policy` |
| `limitations` | Drops, sampling, missing segments, ACLs, timezones | `client-side only; snaplen 128` |
| `linked_claims` | Claims citing this artifact | `CL-002, CL-004` |

Not every artifact has a raw file and SHA-256 (e.g., live metric query results), yet **any absence must be stated**. When a file exists, record the **digest computed over original raw bytes**; editing newlines, encoding, or redacting creates a derived copy with its own distinct hash.

### 6.1. Lifecycle of an Artifact

~~~text
E-014 raw capture
  → A-014.original.pcapng (raw bytes, encrypted storage)
     SHA-256 raw digest
  → A-014.filtered-summary.txt (derived, no payload)
     query/display filter + tool version
  → CL-004 statement in report
     cites E-014 time span + packet numbers + limits
~~~

In this worker workflow, the structure above is **solely illustrative teaching content**; do not create any example directories or files outside the assigned Markdown deliverables.

## 7. Naming and Maintaining a Registry So Readers Never Guess

Filenames like `capture2.pcap`, `latest.log`, or `screenshot-final-new.png` tell reviewers nothing. An **independent ID** matters more than filenames: storage paths may move, whereas citation IDs in the manifest/report must never change.

A clean naming convention:

~~~text
Incident: INC-247
Artifacts:
  E-001  dns-client-before-change
  E-002  dns-client-during-failure
  E-003  app-log-request-id-rq-8d2
  E-004  proxy-access-log-window
  E-005  tcp-client-capture
  E-006  tcp-server-capture
  E-007  firewall-decision-log
  E-008  change-record-and-effective-config
  E-009  validation-after-change

Claims:
  CL-01  client DNS returned correct private IP at failure time
  CL-02  TCP connect failed to complete
  CL-03  firewall decision matched drop
  CL-04  after rule fix canary succeeded within verification window
~~~

IDs like `E-xxx` carry no implication of strong or weak evidence—they simply enable **precise citation**. Never renumber IDs when adding artifacts; mark revised claims `SUPERSEDED`/`RETRACTED` and preserve change history.

### 7.1. Sample Registry

| ID | Type | Source / Vantage | UTC Window | Digest or Query | Limitations |
| --- | --- | --- | --- | --- | --- |
| E-001 | DNS | Pod `checkout-1`, CoreDNS | 09:14:18Z | `dig output SHA-256` | Queried 1s after failure |
| E-002 | PCAP | Pod `checkout-1`, netns `eth0` | 09:14:19–09:14:31Z | `sha256:...` | Client-only, snaplen 128 |
| E-003 | LOG | Proxy `gateway-2` | 09:13–09:16Z | `query_id=q-29` | Log sampling=100% if proven |
| E-004 | METRIC | `gateway.requests_total` | 09:10–09:30Z | `PromQL + snapshot reference` | 30s scrape, counter reset |
| E-005 | CONFIG | Firewall R-24 effective policy | 09:14:25Z | `resource version/etag` | Control-plane snapshot |

**Never use `...` or `sha256:...` as real digests**: they are placeholders in this lesson. Production dossiers must hold full-length digests and valid storage references, never fake IDs.

## 8. Preserving Evidence: Raw Data, Checksums, Provenance, and Chain of Custody

To assure reviewers they are inspecting the exact dataset used for your conclusions, distinguish:

1. **Integrity:** have the artifact's bytes changed? Verified by comparing **SHA-256 digests** from collection and re-opening.
2. **Provenance:** which machine/app produced the file, under which account/tool, via which API/log pipeline, and at what time?
3. **Chain of custody:** who stored, transferred, read, redacted, and used which copy at each step?
4. **Authenticity:** are the collection source and records trustworthy? A hash **does not prove** a file came from the right server or was unaltered **before** hashing.

Thus never write “PCAP is definitely genuine because SHA-256 matches.” Hashes only detect **byte modifications** relative to a previously stored digest from a trusted source.

### 8.1. Computing Digests Read-Only

~~~bash
# Linux/macOS: compute SHA-256 of an existing evidence file, read-only.
sha256sum incident-247-client.pcapng

# macOS if sha256sum is unavailable:
shasum -a 256 incident-247-client.pcapng
~~~

~~~powershell
# Windows PowerShell: read-only hash of an existing file.
Get-FileHash -LiteralPath 'C:\Evidence\incident-247-client.pcapng' -Algorithm SHA256
~~~

**Run these only on authorized evidence files.** Never hash an edited/redacted copy and claim it is the raw original. Raw files require their own digest; redacted/normalized copies require separate digests plus transformation metadata.

### 8.2. Sample Chain of Custody

~~~text
2026-12-08T09:15:40Z
  Collector A exports PCAP from approved capture job,
  recording source interface, capture filter, snaplen, and drop counter.
  E-014 raw digest: SHA256_FULL_HEX_64_CHARS

2026-12-08T09:16:00Z
  Raw artifact E-014 uploaded to evidence vault,
  read access: incident responders, retention: policy-30d.
  Vault object version: v3, integrity digest verified.

2026-12-08T09:20:00Z
  Analyst B opens raw read-only, exports E-014-D1
  (filtered to SYN/RST only and user IPs masked per policy),
  recording filter, Wireshark version, and D1 digest.

2026-12-08T10:00:00Z
  Reviewer C re-applies filter on raw E-014,
  confirms findings linked to CL-004, and logs review status.
~~~

`SHA256_FULL_HEX_64_CHARS` is a placeholder, **not a valid hash**. Real systems use controlled object IDs/versions, audit logs, and digital signatures where legal/forensics require them. Never put usernames/passwords, credential URLs, or private keys into manifests just “to prove provenance.”

### 8.3. Keeping Immutable Originals and Reproducible Derived Views

| Copy | Nature | Management |
| --- | --- | --- |
| **Raw** | First capture straight from source | Immutable/object-versioned, hashed, restricted access |
| **Normalized** | Timezone-converted, JSON-parsed, label-mapped | Record transform version and mapping rules |
| **Filtered** | Subset of packets/logs for target request | Record filter expression, time window, sample count |
| **Redacted** | Tokens, user/IP values masked per policy | Keep raw under strict vault ACLs and protected redaction map |
| **Reported** | Summaries, charts, claim-evidence matrix | Link exact artifact IDs; never treat charts as raw |

**Never delete raw data right after taking screenshots.** If retention/compliance forces expiration later, document **the expiration date and that raw data is no longer available for re-analysis**; never pretend every packet remains re-checkable.

## 9. Timestamps: Unifying UTC and Separating Wall Clock From Duration

A classic reasoning error: app logs an error at “16:14:23”, proxy logs at “09:14:22”, database logs at “09:14:25”, and the investigator concludes requests traveled backward in time. Often **the app used UTC+07**, the proxy used UTC, and the database clock **was skewed**.

### 9.1. Mandatory Time Attributes

- **Time zone:** UTC `Z` or explicit offset, e.g., `2026-12-08T16:14:23.000+07:00` equals `2026-12-08T09:14:23.000Z`.
- **Clock source:** NTP/chrony/Windows Time/VM-host clock or appliance clock.
- **Offset estimate:** how fast/slow clock A runs relative to reference UTC.
- **Uncertainty:** error margin of timestamps and clock calibration, e.g., `±30 ms`.
- **Event semantics:** time generated at source, received by agent, ingested by collector, and indexed in search **are different timestamps**.
- **Duration source:** elapsed time should use monotonic clocks where supported; avoid wall-clock subtraction for timeouts across NTP steps or VM clock adjustments.

### 9.2. Event Time, Collect Time, and Ingest Time

~~~text
event_time_utc:  09:14:20.100Z  (JVM logs event)
collect_time:    09:14:20.650Z  (agent receives log)
ingest_time:     09:14:24.800Z  (log search index receives)

Near-4.7s ingest lag is NOT network RTT,
and cannot prove the server responded 4.7s later.
~~~

If search dashboards sort by `ingest_time` instead of `event_time`, events misalign with PCAPs. Always record which time field queries and charts use.

### 9.3. Clock Table Before Building a Timeline

| Source | Log Format | Assumed Offset vs Reference UTC | Uncertainty |
| --- | --- | --- | --- |
| JVM checkout | UTC ISO 8601 | `+120 ms` (fast) | ±20 ms |
| Proxy gateway | UTC ISO 8601 | `-80 ms` (slow) | ±25 ms |
| DB | UTC ISO 8601 | `+550 ms` (fast) | ±100 ms |
| PCAP collector | UTC ISO 8601 | `+15 ms` (fast) | ±10 ms |

To normalize: **corrected UTC timestamp = observed timestamp − source clock offset** (under convention `offset = source_clock − reference_clock`). For example, proxy log `09:14:19.920Z` with offset `−80 ms` gives corrected event ≈ `09:14:20.000Z`. Minimum uncertainty remains ±25 ms even before log emission lag.

**Never assert events 10 ms apart occurred in a strict before–after order** if sources A and B carry ±100 ms clock uncertainty without packet sequences or causal links.

### 9.4. Time Intervals With Uncertainty

~~~text
Client says:  09:14:20.000Z ±100ms
Server says:  09:14:20.050Z ±100ms

Client event interval: [09:14:19.900, 09:14:20.100]
Server event interval: [09:14:19.950, 09:14:20.150]

Intervals overlap → cannot prove strict ordering
from these two timestamps alone.
~~~

When timestamp windows overlap, rely on **protocol causality** (TCP SYN must precede received SYN/ACK; parent span precedes child span under valid context) and correlation IDs rather than forcing order from wall clocks.

### 9.5. Linux and Windows Read-Only Clock Checks

~~~bash
# Linux: read-only if available.
date -u '+%Y-%m-%dT%H:%M:%S.%NZ'
timedatectl status
chronyc tracking
chronyc sources -v
~~~

~~~powershell
# Windows: UTC and time sync source.
(Get-Date).ToUniversalTime().ToString('o')
w32tm /query /status
w32tm /query /source
~~~

Commands may be unavailable or require privileges per OS; never install/restart NTP without permission. Clock output **at inspection time** does not prove the offset **during an earlier incident window**: use historical time logs or explicitly document assumptions.

## 10. Correlation Keys: Linking Exact Entities Without Misattribution

**No single key works reliably from browser to backend.** One logical request can generate multiple retry attempts, multiple TCP connections, and cross NAT/proxies that rewrite source ports/IPs. Organize **layered correlation keys** instead.

| Layer | Useful Keys | Risks When Used |
| --- | --- | --- |
| **Business operation** | Operation ID/idempotency key, encrypted order ID | Does not equate one operation with one request attempt |
| **HTTP/API request** | `X-Request-ID`, request correlation ID, server request ID | Client may forge/collide/spoof headers, or gateway rewrites |
| **Distributed tracing** | `trace_id`, `span_id`, parent span, tracestate | Sampling, broken propagation, multiple spans across retries |
| **TCP conversation** | Protocol + src IP:port + dst IP:port + time | NAT/LB alters tuples, ports reuse over time |
| **DNS transaction** | QNAME/QTYPE, server/client IP:port, DNS transaction ID, time | 16-bit ID reuse/collision; encrypted DoH/DoT |
| **Infrastructure identity** | Pod UID, container ID, node, ENI/NIC, deployment revision | Pod names reuse, IPs change |
| **Network policy** | Rule ID, action, interface, VPC, flow record | Sampling/aggregation; DENY may belong to another attempt |

### 10.1. Correlation Keys Along the Path

~~~mermaid
flowchart LR
  USER["Request RQ-71<br/>trace T1"] --> APP["App span S1<br/>attempt A1"]
  APP -->|"TCP five-tuple F1"| PROXY["Gateway log<br/>upstream request U9"]
  PROXY -->|"TCP five-tuple F2"| BACK["Backend span S2<br/>request ID U9"]
  APP -->|"DNS transaction D3"| DNS["Resolver answer<br/>IP list, TTL"]
  PROXY -->|"NAT/proxy mapping"| FLOW["Cloud flow logs<br/>policy rule R24"]
~~~

`F1` and `F2` can **differ**: when a proxy terminates TCP, client↔proxy and proxy↔backend are **two independent connections**. Link via `trace_id`/proxy request IDs/timestamps/source maps rather than forcing client PCAP tuples to match server tuples.

### 10.2. Evidence Set Linking One TCP Attempt

~~~text
Connection attempt #2 of logical request RQ-71:
  Client: checkout pod UID=..., 10.20.2.15:52144
  Frontend: gateway 10.20.10.7:8443
  Protocol: TCP; address family IPv4
  Start: 2026-12-08T09:14:20.000Z ±30ms
  Connection pool: NEW, not reused
  DNS answer: 10.20.10.7 A, TTL=60s, E-021
  PCAP flow: 10.20.2.15:52144 → 10.20.10.7:8443, E-022
  Gateway downstream request ID: RQ-71, E-023
  Gateway upstream: 10.30.4.6:9443, connection F2, E-024
  Error: gateway 504 upstream timeout, E-025
~~~

Note: a `trace_id` persisting across retries does not isolate `attempt #2`; include **attempt number/span** and whether the socket was new or reused. If upstream request IDs are missing, state that correlation uses time window + source/dst (lower certainty) instead of claiming a 1:1 link.

### 10.3. TCP Five-Tuples Require Pre/Post-NAT Addresses

~~~text
At client PCAP:
  TCP 10.20.2.15:52144 -> 10.20.10.7:8443

Through NAT gateway:
  TCP 10.99.3.9:61002 -> 10.30.4.6:9443

At backend:
  TCP 10.99.3.9:61002 -> 10.30.4.6:9443

Do not join purely by similar port or timestamp:
  requires NAT translation log / proxy request mapping
  or sufficiently strong causal signatures.
~~~

One PCAP without a NAT map cannot prove two flows represent the same request. When NAT logs are unavailable, record **low correlation confidence** and narrow conclusions accordingly.

## 11. Traces, Spans, and Context Propagation: Powerful Yet Not Omnipotent

In systems supporting standards like **W3C Trace Context** and OpenTelemetry, the `traceparent` header carries `trace-id`, `parent-id`, and flags to link spans. **Traces represent the application/instrumentation view**, never replacing network packet evidence:

- Traces can miss requests due to **head/tail sampling**, proxies stripping context, or uninstrumented libraries.
- Span timestamps suffer clock skew or export batching; **duration** may use monotonic clocks in the SDK, unlike wall-clock timestamps.
- A request can **retry multiple times**, needing per-attempt spans/attributes.
- HTTP proxies, service meshes, or LBs may emit separate spans; enforce proper propagation/trust boundaries rather than trusting arbitrary client headers.
- `trace_id` can serve as sensitive correlation metadata; keep it out of unauthorized public logs.

### 11.1. Essential Span Metadata

~~~text
trace_id:                  0af7651916cd43dd8448eb211c80319c
span_id:                   7336de08d7894292
parent_span_id:            optional
service.name:              checkout-api
service.instance.id:       instance-7
http.request.method:       POST
server.address:            payments.internal.example
server.port:               8443
network.peer.address:      10.20.10.7 (if instrumented and accurate)
attempt.number:            2 (custom attr with clear schema)
exception.type:            java.net.SocketTimeoutException
exception.message:         Read timed out
start/end timestamps:      UTC + clock quality
duration_ms:               3001, measurement source/mechanism stated
sampling_state:            sampled
~~~

Attribute names are **illustrative**; follow the semantic conventions of your active OpenTelemetry version rather than assuming every SDK emits these verbatim. Never pack payloads, tokens, passwords, or sensitive identifiers into span attributes.

### 11.2. When No End-to-End Trace ID Exists

Build a “bridge correlation table” from:

- Client `request_id` in logs, gateway `x-request-id`/response headers.
- Proxy downstream and upstream connection IDs.
- Backend application request IDs and calibrated timestamps.
- TCP five-tuples + source NAT mappings + HTTP host/method (when authorized).

**Tag certainty explicitly**: `DETERMINISTIC` when an immutable ID is forwarded end-to-end, `STRONG` when multiple keys match, `WEAK` when relying on timestamps and IPs, and `UNKNOWN` when no bridge exists. Never let the word “correlated” disguise guesswork joins.

## 12. Logs Are Scope-Bound Evidence, Not an All-Seeing Camera

Log lines can come from apps, proxies, service meshes, OS kernels, firewalls, DNS resolvers, or cloud control planes. **Seeing the string “timeout” in two sources does not prove they describe the same timeout.** For each log artifact, record:

- **Emitter:** which app/process/container, JVM, proxy, or cloud provider wrote it? Did it sit **before or after** request transformation?
- **Severity and event schema:** what do fields mean, and did pipelines normalize/rename them?
- **Event timestamp:** time of event, log generation, collection, or ingestion?
- **Cardinality and sampling:** logged for every request or only errors / 1% sample?
- **Request/flow identity:** request ID, trace ID, client IP/port, upstream ID, retry attempt, TLS SNI, HTTP method/status.
- **Version and config:** did log schemas differ between releases? Were exact dashboard queries/filters saved?
- **Retention, gaps, and dropped records:** agent backlogs, rate limits, shipping errors, sampling, Pod restarts, rotated files.

### 12.1. Structured Logs Supporting Correlation

~~~json
{
  "timestamp": "2026-12-08T09:14:22.700Z",
  "service": "checkout-api",
  "instance": "checkout-7b6d",
  "request_id": "rq-8d2",
  "trace_id": "0af7651916cd43dd8448eb211c80319c",
  "attempt": 2,
  "target_host": "payments.internal.example",
  "remote_ip": "10.20.10.7",
  "remote_port": 8443,
  "network_phase": "read_response_headers",
  "exception_type": "java.net.SocketTimeoutException",
  "exception_message": "Read timed out",
  "elapsed_ms": 3001
}
~~~

Technically, this log **only proves the client recorded a read timeout**; knowing whether the backend received the request or a firewall dropped packets requires server/proxy/flow/PCAP evidence. You must also verify whether `remote_ip` is the **actual instrumented socket peer** or merely the last DNS lookup.

### 12.2. Template So Recipients Can Re-Run Log Queries

~~~text
Log source/index:
  app-logs-prod, retention policy, object snapshot if any

Time filter:
  event_time UTC [09:14:18, 09:14:32]

Filter:
  service=checkout-api
  request_id=rq-8d2
  attempt=2

Selected fields:
  event_time, instance, trace_id, target_host, remote_ip,
  network_phase, exception_type, elapsed_ms

Expected result:
  1 failed read attempt at 09:14:22.700Z;
  no claim about other attempts until they are queried.

Query provenance:
  index/schema version, permission scope, number of matching rows,
  retrieval time, whether sampled/backfilled.
~~~

An unfrozen search URL can **change results as delayed logs ingest or retention expires**. To make queries re-checkable, store **exact query text + snapshot/result + source version/time window**, noting availability limits.

### 12.3. Do Not Abuse “No Logs Found”

**Seeing no request in server logs** can occur because:

- The request never reached the server.
- The server logs only upon completion, is still running, or crashed before logging.
- Logs were sampled/dropped, queried in the wrong index/tenant/timezone, or hit another Pod.
- A gateway/cache/third party handled the request.
- Tracing context was stripped or request ID rewritten.

“Not found” is merely a **negative observation within a log system of documented coverage**. It never proves packets never reached the server.

## 13. Metrics: Record Exact Queries, Windows, and Sample Definitions

Dashboards reveal **blast radius and trends**, yet screenshots cannot replace query/data provenance. Claiming “error rate increased 10×” requires stating:

- Metric name, type (counter/gauge/histogram), and filtered labels.
- **Numerator:** which errors? HTTP 5xx? Client timeouts? Are 499/cancelled and retries included?
- **Denominator:** all attempts, unique requests, active connections, or users?
- Time window, timezone, scrape interval, evaluation step, missing series/counter resets.
- Series aggregation: by region/AZ/service/pod/version, avoiding averages that hide failing cohorts.
- Does the backend exporter sample, aggregate, or drop high-cardinality series?

### 13.1. Self-Contained PromQL Examples

~~~promql
# Prometheus-style classic counter: HTTP 5xx count over 5 minutes.
sum(increase(http_requests_total{
  service="payments",status=~"5.."
}[5m]))

# Total attempts (do not assume these are unique business requests).
sum(increase(http_requests_total{
  service="payments"
}[5m]))

# Per-AZ error ratio, if labels exist and cardinality permits.
sum by (zone) (rate(http_requests_total{
  service="payments",status=~"5.."
}[5m]))
/
sum by (zone) (rate(http_requests_total{
  service="payments"
}[5m]))
~~~

Metric/label names are **application-dependent examples**; substitute actual deployed instrumentation. `increase`/`rate` apply to **counters** with reset handling; gauges or sparse samples behave differently. When denominators are 0 or series missing, define handling for `NaN`/no-data rather than writing “0% errors.”

### 13.2. Latency Percentiles Must Preserve Population

For classic histograms with `le` buckets:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (rate(http_request_duration_seconds_bucket{
    service="payments"
  }[5m]))
)
~~~

**Native histograms**, summary metrics, or other observability platforms use different query forms; never force this formula onto all histograms. Specify **units (seconds/ms)**, request population, client-side vs server-side latency, and whether errors/timeouts/queued requests are included. **Gateway p95 is not DNS p95**, and `avg(p95_per_pod)` is rarely cluster-wide **p95**.

### 13.3. Coverage and Sample Bias

~~~text
09:10-09:15 UTC:
  Gateway counted:          420 attempts
  App structured log:       399 entries
  Traces exported:           48 sampled traces
  Client PCAP:                1 source Pod, 12 attempts

Never assume:
  "PCAP shows 0/12 errors → all 420 attempts are healthy"
  or "48 spans = full coverage of 420 HTTP attempts".
~~~

Record **sampling policies**: head-based, tail-based, error-only, probabilistic, log drops; metrics/logs/traces rarely share denominators without verified instrumentation. An error-rate rise can also come from a deployment shifting labels or traffic mixes, not solely network faults.

## 14. Packet Capture: Raw PCAPs, Filters, and Observation-Point Limits

PCAP provides evidence at a **specific network observation point**, valuable for TCP SYN/SYN-ACK/RST/FIN, retrans, TLS handshake metadata, DNS queries/responses, and ICMP errors. It cannot read application logs past TLS encryption, see hops across NAT without mapping, or prove packets bypassed places **with no capture**.

### 14.1. Minimum Metadata for a PCAP

~~~yaml
evidence_id: E-014
capture_source: checkout-pod-7b6d
source_identity: pod-uid-placeholder
network_namespace: pod-network-namespace
interface: eth0
capture_start_utc: "2026-12-08T09:14:18Z"
capture_end_utc: "2026-12-08T09:14:32Z"
clock_offset_ms: 20
clock_uncertainty_ms: 10
capture_filter: "host 10.42.7.12 and tcp port 443"
snaplen_bytes: 160
packet_count: 172
capture_drops: "0 reported by tcpdump; not proof of zero loss"
original_digest: "sha256:<64-hex-digest>"
retention_class: restricted-incident
limitations: "client-side only; not all IP families; no backend capture"
~~~

This is an **illustrative schema in this lesson**, not a YAML file to create in the module. `<64-hex-digest>` is a placeholder; real usage requires the actual digest. If a tool does not report packet drops, write `NOT_REPORTED` instead of 0.

### 14.2. Bounded PCAP Collection Only When Authorized

~~~bash
# Linux: capture adds host load and creates evidence files;
# ONLY run on authorized hosts with time/capacity limits.
# Replace eth0 and address per incident. Never copy blindly to prod
# without data-collection policies and proper permissions.
sudo tcpdump -i eth0 -nn -s 160 -c 200 \
  -w incident-client.pcap \
  'host 10.42.7.12 and tcp port 443'

# After saving: record tool version and hash the raw file.
tcpdump --version
sha256sum incident-client.pcap
~~~

**Capture filters (BPF)** in `tcpdump` differ from **display filters** in Wireshark. For re-checkability, save **both filters** when used: the capture filter defines which packets **could be recorded**; the display filter selects a subset **from already-captured packets**. A reviewer cannot recover packets excluded upfront by BPF.

### 14.3. Useful Wireshark Display Filters

~~~text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.stream == 12
dns
tls
ip.addr == 10.42.7.12 && tcp.port == 443
~~~

`tcp.stream` is a **tool-assigned index within one capture**; it is not a global ID across separate PCAPs. For re-checkability, record **PCAP digest + Wireshark/TShark version + exact display filter + frame numbers/time range**, not just “stream 12.”

### 14.4. TShark Re-Analysis on Existing Files

~~~bash
# Offline read-only on an authorized PCAP in vault/lab:
tshark -r incident-client.pcap \
  -Y 'tcp.flags.reset == 1' \
  -T fields \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e tcp.srcport -e ip.dst -e tcp.dstport
~~~

For IPv6 traces, substitute `ipv6.src`/`ipv6.dst`; for tunnels/encapsulation, distinguish outer vs inner IPs. `-Y` is a **display filter**, re-runnable against raw PCAPs. Never claim empty `tshark` output proves zero RSTs in the system if capture filters, snaplen/drops, or vantage points were incomplete.

### 14.5. Capture Pitfalls to Document Explicitly

| Pitfall | Consequence for Conclusions | How to Document in Dossier |
| --- | --- | --- |
| One-sided PCAP | Cannot tell which device dropped packets before/after | `client-only`, request peer capture if authorized |
| NAT/proxy/LB | IP:port transforms between hops | Record NAT mappings/connection IDs; do not misjoin |
| TSO/GSO/GRO/checksum offload | Artificial packet sizes/checksums in host captures | Record capture interface and offload context |
| `-i any`/overlay/eBPF | Possible duplicates or missed packets at hook | Record netns/veth/node/outer vs inner |
| Short snaplen | Missing upper-layer payloads/metadata | Record snaplen; make no claims on HTTP bodies |
| Capture packet drops | “Not seen” may be capture pipeline loss | Record drop counters and limits |
| TLS/QUIC encryption | Cannot read HTTP payloads directly | Join application/proxy logs/traces |
| Skewed clocks | Timeline order inverted | Record clock offsets, uncertainties, packet sequences |

**Never enable TLS key logging (`SSLKEYLOGFILE`) or decrypt production payloads** for routine DNS/TCP issues: that is a sensitive operation requiring legal, secrets, and dedicated scope approval.

## 15. DNS Evidence: Query Paths Differ From an `nslookup` Screenshot

Supporting a conclusion like “DNS returned the wrong IP” requires collecting:

1. **Client context:** host/Pod, actual resolver, namespace, network/zone/VPN, `/etc/hosts` or Windows `hosts` if relevant.
2. **Query:** absolute FQDN, QTYPE (`A`/`AAAA`/`CNAME`), timestamp, DNS server, transport (`UDP`/`TCP`/`DoH`/`DoT`).
3. **Response:** `RCODE`, answer chain, TTL, canonical name / private-vs-public view, DNSSEC status if relevant.
4. **JVM/browser cache:** cached answers can differ from a post-incident `dig`.
5. **Chosen remote IP:** the address the app actually connected to after lookup, which a proxy might override.
6. **Route to resolver and service IP:** a valid DNS answer does not guarantee TCP reachability.

### 15.1. Linux and Windows Read-Only Queries

~~~bash
# From the exact source Linux namespace, using available tools.
getent ahosts payments.internal.example
dig payments.internal.example A
dig payments.internal.example AAAA
dig payments.internal.example CNAME

# Query a specific server when authorized to compare DNS views.
dig @10.20.0.53 payments.internal.example A
ip -4 route get 10.20.0.53
ip -4 route get 10.20.10.7
~~~

~~~powershell
# Windows: read-only, recording timestamps and server context.
(Get-Date).ToUniversalTime().ToString('o')
Get-DnsClientServerAddress
Resolve-DnsName -Name payments.internal.example -Type A
Resolve-DnsName -Name payments.internal.example -Type AAAA
Resolve-DnsName -Name payments.internal.example -Server 10.20.0.53 -Type A
~~~

**Note:** `dig @server` and `Resolve-DnsName -Server` query a **forced server**, not proving the real process used it. `getent` follows the NSS/OS resolver path (subject to `hosts`/caches). `NXDOMAIN` proves the queried resolver returned non-existent **in that view**, not that all resolvers/zones lack the record.

### 15.2. Proper DNS Claim Format

~~~text
CL-DNS-01:
  For request rq-8d2/attempt2, the app used
  IP 10.20.10.7:8443; E-021 recorded chosen-IP at connection creation.

E-021: Client Java connection log + request ID + timestamp.
E-022: Client-side DNS response A=10.20.10.7 at 09:14:19.8Z.
E-023: /etc/resolv.conf + CoreDNS config snapshot at T1.

Limitations:
  E-022 is an independent test query. If JVM cache did not log chosen IP,
  we cannot assert with certainty the JVM used this exact result.
~~~

**Never extrapolate current DNS backward into the past** if records/TTLs/routes changed after a deploy. Without historical answers and chosen IP, mark `UNVERIFIED` rather than writing “DNS was definitely fine during the outage.”

## 16. Routes, Firewalls, and Flow Logs: Must Prove the Enforcement Point

A firewall rule named “Allow TCP443” does not prove packets hit it. A route table with a matching prefix does not prove end-to-end forwarding. Concluding a packet was blocked at the network layer requires correlating **source IP, destination IP, port, protocol, NAT, VPC/VNet/subnet/interface, time window, and policy decision**.

### 16.1. Linux/Windows Route Snapshots (Read-Only)

~~~bash
# Linux:
ip -br address
ip -4 route
ip -4 rule
ip -4 route get 10.42.7.12
ip -6 route
ss -tan
~~~

~~~powershell
# Windows:
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
Test-NetConnection -ComputerName 10.42.7.12 -Port 443 -InformationLevel Detailed
~~~

`ip route get` inside a guest/Pod namespace does not capture **cloud fabrics, SDN ACLs, NAT, VPN gateways, or firewall chains**. `Test-NetConnection` confirms a live TCP connect probe at run time, not which peer an earlier HTTP request used.

### 16.2. Properly Scoped Firewall/Flow Log Mapping

~~~text
E-032 firewall decision:
  event_time: 09:14:20.135Z ±15ms
  enforcer: fw-hub-2 / policy revision 17
  src: 10.20.2.15:52144
  dst: 10.42.7.12:443
  protocol: TCP
  action: DENY
  rule_id: R-24
  direction/interface: ingress/eth2
  original/pre-NAT tuple: documented

E-014 PCAP:
  src: 10.20.2.15:52144
  dst: 10.42.7.12:443
  SYN at 09:14:20.120Z

CL-04:
  At the identified enforcement point, the flow matching tuple and
  time window was denied by R-24; conclusion applies to this attempt.
~~~

Cloud flow logs may **sample/aggregate** packets over intervals, define `ACCEPT`/`REJECT` per provider semantics, or lack coverage for managed endpoints/ENIs. Seeing `REJECT` on a **broad prefix** does not prove it matched your exact request. Record lag, sampling, log format version, and why raw sources were inaccessible if applicable.

### 16.3. Negative Evidence at the Server

If a server capture **sees no SYN** while the client sees SYN going out, saying “SYN dropped before the server” holds only when:

- Both captures used the exact interface/namespace/subnet and full time window.
- Source/destination tuples were mapped across NAT/LB/proxies.
- BPF filters did not exclude post-NAT tuples and packet drop counters are clean.
- Server clock offset is calibrated and listener/Pod IPs did not rotate between windows.

If unmet, record `NO_MATCH_IN_CAPTURE` with those caveats—**never** call it proof of a firewall drop.

## 17. TCP, TLS, and HTTP Require Distinct Layer Evidence

| Claim to Verify | Strong Evidence Within Scope | Insufficient Evidence |
| --- | --- | --- |
| DNS resolved | Query/response + actual chosen IP or app resolver trace | Post-incident `nslookup` from laptop |
| TCP connect refused | SYN→RST/ACK, connect stack frame, peer/source | HTTP 503 or browser screenshot |
| TCP connect timed out | SYN retrans, timeout config, route/flow visibility | Single `ping` packet loss |
| TCP established | SYN/SYN-ACK/ACK or socket state/logs confirming | DNS A record alone |
| Read timeout | Client read timing + server/proxy request timeline | Proxy HTTP 504 alone |
| TCP connection reset | RST on exact flow + Java socket exception, reset direction | Isolated `HTTP/2 RST_STREAM` |
| Valid TLS certificate | Hostname/SNI + client-verified chain/trust | Passing TCP/443 |
| HTTP responder alive | Response status/headers/request ID | Completed TLS handshake |
| Backend received request | Backend access/trace/correlation + receipt time | Client sent TCP ACK |
| API authorized | Specific identity + 2xx/expected outcome | HTTP 200 on unrelated `/health` |

### 17.1. A Multi-Stage Flow

~~~mermaid
sequenceDiagram
  participant APP as Java client
  participant DNS as Resolver
  participant GW as Gateway
  participant S as Backend
  APP->>DNS: A payments.internal.example
  DNS-->>APP: A 10.20.10.7
  APP->>GW: TCP SYN
  GW-->>APP: SYN/ACK
  APP->>GW: ACK + TLS handshake
  APP->>GW: HTTP request RQ-71
  GW->>S: Upstream request U9 (different TCP)
  Note over S: Waits on DB connection pool
  GW-->>APP: HTTP 504 upstream timeout
  S-->>GW: Late response / client cancelled
~~~

This illustrates that **gateway HTTP 504 is not a Java TCP connect timeout**, and “slow server processing” requires server logs to prove. A reviewer can verify using `RQ-71/U9`, UTC/clock skew bounds, and knowing `F1` (client→gateway) **is not** `F2` (gateway→backend).

### 17.2. Scoping Conclusions to the Test Method

When `curl` returns `HTTP 200` from a gateway, you can only state “the **authorized test operation/endpoint** returned 200 along the active path”; if the client used `HTTPS_PROXY` or caches, direct private routing to origin remains unproven. When `openssl s_client` passes hostname verification, it proves **TLS identity within that trust context**, not authorization for all API actions.

## 18. Cloud and Kubernetes: Store Resource Identities, Not Just Display Names

In modern environments, a name like `payments` maps to changing Pods/Services/Ingresses/Gateways/Endpoints over time. IP addresses and Pod names also get reused. Dossiers must preserve **stable identities for the incident window**:

- Kubernetes: cluster/context, namespace, **Pod UID**, node, container/image digest, deployment revision, labels, Service `spec.ports`, EndpointSlice readiness, and NetworkPolicy/CNI version.
- Cloud: account/subscription/project, region/AZ, VPC/VNet/subnet, NIC/ENI, load balancer listener/target group, route table/policy **resource ID/version**, security policy/flow log scope.
- DNS: private zones/links/resolver forwarding rules and client query timing.
- Proxy/mesh: gateway instance ID, listener/cluster/upstream endpoints, routing policy/revision, mTLS/authorization state.
- CI/CD: deployment/change ID, image digest, rollout start/end, rollback status—never just “deployed near the error.”

### 18.1. Read-Only Kubernetes Inventory Commands When Authorized

~~~bash
kubectl config current-context
kubectl get pods -n checkout -o wide --show-labels
kubectl get pod checkout-api-1 -n checkout -o json
kubectl get svc payments -n payments -o yaml
kubectl get endpointslices -n payments \
  -l kubernetes.io/service-name=payments -o yaml
kubectl get networkpolicy -n checkout -o yaml
kubectl get networkpolicy -n payments -o yaml
~~~

**Redact metadata before sharing**; `-o json/yaml` can expose sensitive env vars, annotations, and service-account references. Commands reflect current state and **cannot reliably reconstruct past state**. If a Pod was recreated, pull audit/deployment events or pre-change snapshots. Never access Secrets/credentials just to prove a Pod UID.

### 18.2. Container Logs Can Vanish After Restarts

~~~bash
# Read within the exact Pod/container scope:
kubectl logs -n checkout pod/checkout-api-1 -c app \
  --since=20m --timestamps

# If container recently restarted and platform retains previous logs:
kubectl logs -n checkout pod/checkout-api-1 -c app \
  --previous --since=20m --timestamps
~~~

`--previous` only works while kubelet/runtime retains the previous container's logs; empty output does not prove the container never errored. Ingress log collector timestamps can also lag container log timestamps.

### 18.3. Cloud Flow Logs and Permission Context

Across AWS VPC Flow Logs, Azure network/flow telemetry, and Google Cloud VPC Flow Logs, coverage, sampling, and field semantics vary by NIC/subnet/resource type and org settings. To keep dossiers re-checkable:

1. Record **log product/config version, resource scope, aggregation interval, sampling**, action/reason fields, and retention.
2. Record cloud resource IDs under the **exact account/project/subscription/region**.
3. Preserve **pre-NAT/post-NAT tuples** when provided by the log schema.
4. Compare flow time windows with PCAPs; never treat 1 aggregated flow row as 1 HTTP request.
5. Never enable VPC/VNet-wide logging solely for extra evidence without approval; it adds cost, sensitive data, and observer overhead.

An `ACCEPT` at SG/VPC layers does not prove a service process accepted TCP or TLS; a `REJECT` requires identifying **rule/hop/tuple** before assigning blame.

## 19. Claim–Evidence–Counterevidence–Confidence Matrix

Every conclusion should be structured as an **argument unit**. Recommended template:

~~~text
Claim ID:
Narrowly phrased conclusion with source, time, and conditions:
Confidence: OBSERVED / SUPPORTED / PLAUSIBLE / UNVERIFIED
Evidence IDs (raw):
Derived evidence IDs (filters/formulas):
Counter-evidence or competing hypotheses:
Falsification criteria (what would make this claim false):
Tests performed and outcomes:
Missing sources / coverage limits:
Author, timestamp, reviewer:
Re-verification path from raw and expected outcome:
~~~

### 19.1. Example Matrix for a TCP Timeout Incident

| Claim | Supporting Data | Counter-Evidence / Limits | Confidence | Next Test |
| --- | --- | --- | --- | --- |
| CL-01: Client DNS returned `10.42.7.12` in window | E-001 client DNS query, E-002 app chosen IP | Separate query may miss JVM cache if E-002 lacking | SUPPORTED | Check connection log |
| CL-02: Client failed to complete TCP connect | E-014 SYN retrans, E-016 Java connect timeout | PCAP on one interface only; any drops? | OBSERVED at source | Server-side capture |
| CL-03: Firewall R-24 blocked exact flow | E-017 matched DENY on tuple/time, policy revision | Missing NAT map weakens correlation | SUPPORTED or PLAUSIBLE | Verify NAT map/policy owner |
| CL-04: Slow backend caused client read timeout | App/server logs request ID, backend DB metrics | Must prove prior TCP/TLS succeeded | PLAUSIBLE before log join | Backend timeline |
| CL-05: Post-change client canary PASS 100/100 | E-090 post-change test, E-091 flow allow | Does not cover all regions/peak hours | OBSERVED for canary | Multi-source watch & negative tests |

A claim's confidence may **be downgraded** when new data emerges. Good dossiers preserve this revision history and reasoning rather than erasing wrong early claims to make the team look “never mistaken.”

### 19.2. Distinguish Confidence From Severity

“`PLAUSIBLE`” does not mean “low severity,” and “`OBSERVED`” does not mean “root cause known.” For instance, `OBSERVED: 504 spike` may be a severe outage while `firewall rule` remains `UNVERIFIED`. **Severity (impact)** and **confidence (strength of argument)** must be separate fields.

## 20. Counter-Evidence and Competing Hypotheses Are Mandatory

Dossiers containing only evidence favoring one cause invite **confirmation bias**. Before concluding “DNS caused it,” ask:

- If DNS really returned the wrong IP, did the **IP the app connected to** differ from expected right at failure time?
- If DNS was wrong, does **pinning IP while preserving Host/SNI** (in an authorized lab) restore TCP/TLS/HTTP?
- If Java DNS cache was stale, does running an **OS resolver query now** describe the earlier cache?
- If the return path is blocked, do we see SYN/ACK leaving the server yet missing at the client?
- If the gateway sent HTTP 504, why blame DNS as root cause when TCP/TLS already succeeded?

**Good falsification tests can actually force you to abandon your favorite hypothesis**, not just tests rigged to always PASS.

### 20.1. Layer-by-Layer Exclusion Table

| Hypothesis | Expected If True | Weakening / Falsifying Data |
| --- | --- | --- |
| DNS returned wrong IP | Chosen IP wrong or unresolved at request time | App chosen IP matches expected and DNS query/trace aligns |
| Route/firewall DROPs SYN | Client SYN retrans, zero SYN/ACK | Client sees SYN/SYN-ACK/ACK and TLS succeeds |
| Server not listening | SYN→RST/refused at exact backend | Server listener active on exact IP:port and connects succeed concurrently |
| TLS certificate error | `SSLHandshakeException`/verify fail, TLS alert | TLS verified with exact hostname/SNI in same request |
| Slow backend queue/DB | Server received request, response exceeds deadline | Server returned response early, client failed to receive bytes |
| LB idle timeout reset | Reset only after idle on pooled reused socket, LB log close | Resets new connections immediately after connect, idle policy mismatches |
| Proxy/NAT changes peer | Client tuple differs from backend tuple, proxy correlation | Verified end-to-end direct connection with no proxy |

### 20.2. A Change Near Incident Time Is Not Automatically Root Cause

~~~text
09:10:00  Deploy v17
09:14:00  Error rate rises
09:20:00  Rollback v16
09:21:00  Error rate drops
~~~

This is a **temporal association** worth investigating, insufficient alone to prove v17 code caused it. Firewall/DB failovers, cache TTL expirations, traffic shifts, or metric label changes could have coincided. To raise confidence:

1. Identify the **exact change** in v17 affecting the network path.
2. Collect **mechanism evidence** (e.g., v17 changed `targetPort`, empty EndpointSlice, client SYN→RST).
3. Compare the **exact same cohort** before/after with error bounds, baselines, and sample sizes.
4. Where authorized, run a **controlled canary** observing outcomes and negative tests.

Improvement after rollback is valuable evidence, yet **confounding factors** must still be noted before declaring the exact mechanism.

## 21. Verifiable Timeline: Event Sources, Offsets, and Causal Chains

Build timelines using **ID-tagged events** instead of loose narrative paragraphs:

| Event ID | Calibrated UTC Event Time | Source | Artifact | Phase | Limitations |
| --- | --- | --- | --- | --- | --- |
| T-001 | 09:14:19.780 ±30ms | Client DNS | E-001 | Private A DNS response | Separate query or app query? |
| T-002 | 09:14:20.010 ±15ms | Client PCAP | E-014 | TCP SYN sent | Client-only capture |
| T-003 | 09:14:20.035 ±25ms | Firewall flow log | E-017 | DENY matched tuple | Aggregated? NAT mapping? |
| T-004 | 09:14:21.010 ±15ms | Client PCAP | E-014 | SYN retrans | TCP retry interval |
| T-005 | 09:14:23.015 ±30ms | Java log | E-016 | Connect timed out | 3s deadline, request ID |
| T-006 | 09:15:11.000 ±50ms | Change management | E-061 | Approved rule rollback | Does not prove network effect alone |
| T-007 | 09:15:20.000 ±30ms | Client/flow logs | E-090 | TCP/HTTPS canary PASS | Single source and test window |

All timestamps in this table are **simulated**. When uncertainty ranges overlap, never infer strict order from event time alone; rely on TCP causality, request IDs, and log semantics.

### 21.1. Simulated Sequence Diagram With Evidence Links

~~~mermaid
sequenceDiagram
  participant App as App JVM
  participant DNS as Internal DNS
  participant FW as Hub Firewall
  participant S as Service
  Note over App,S: Window 09:14:18–09:14:27 UTC
  App->>DNS: Resolve payments (E-001)
  DNS-->>App: A 10.42.7.12 (E-001)
  App->>FW: TCP SYN to 10.42.7.12:443 (E-014)
  Note over FW: Rule R-24 DENY (E-017)
  App->>FW: SYN retrans (E-014)
  Note over App: Connect timed out (E-016)
  Note over FW: Approved policy correction (E-061)
  App->>FW: Fresh TCP SYN (E-090)
  FW->>S: Forward allowed flow (E-091)
  S-->>App: TLS/HTTP response (E-092)
~~~

This diagram depicts an **assumed conclusion backed by those evidence IDs**; if E-017 matched DENY did not actually exist, revise the diagram to “unknown drop point” rather than drawing the firewall as a proven culprit.

### 21.2. How to Make Timelines Re-Checkable

Reviewers need:

1. Offset/uncertainty table for every source.
2. Raw event timestamps and the **exact time field used** (`event_time` vs `ingest_time`).
3. Timezone + offset conversion rules and `+/-` sign convention.
4. Correlation keys/joins: request IDs, flow tuples, NAT mappings, packet sequences.
5. Handling of missing events and delayed ingestion.
6. **Expected event ordering** restricted to causally proven edges.

Without these, a timeline is just an **illustrative graphic** arranged by the analyst, uncheckable by others.

## 22. Data Quality and Coverage: Identify Blind Spots Before Concluding

Even a lengthy dossier fails if collection sources hide **systematic blind spots**:

- **Metrics sampling:** retention downsampling erases multi-second spikes; 60s steps mask 3s outages.
- **Trace sampling:** only a fraction of requests have spans; error traces may be biased/uneven.
- **Log drops:** full agent queues or app rate limits make “no logs” untrustworthy.
- **PCAP packet loss:** capture drops, narrow BPF filters, offloads, or wrong netns.
- **Cloud control plane vs data plane:** seeing `ALLOW` in a policy snapshot does not prove the dataplane enforced that revision at the failing second.
- **Clock skew:** delayed ingestion or skewed clocks scramble ordering.
- **Snapshot races:** Pod, DNS, route, or LB targets may rotate while collecting across sources.
- **Health checks vs real transactions:** `GET /health` 200 does not verify `POST /checkout` or SQL write permissions/backends.
- **Error-only selection bias:** keeping only failed requests without healthy controls hides impact boundaries.

### 22.1. Quantitative Coverage Reporting

~~~text
Window UTC: 09:14:00–09:15:00
Gateway HTTP attempts:  420 (metric)
Gateway access log rows: 419 (unexplained missing row)
Client structured logs:  380 (client sampling policy unknown)
Traces sampled:           45 (head sampling configured 10%)
Client PCAP:               12 attempts from one Pod
Server PCAP:                0 (capture permission not granted)
Flow logs:                 60-second aggregation

Confidence notes:
  Cluster scope: metrics support trends, not per-flow analysis.
  Request rq-8d2: log+PCAP cover one Pod only.
  No server PCAP => cannot confirm which packets reached backend.
~~~

“0 server PCAPs” means **no PCAP was collected**, not “0 packets at the server”! Distinguish **`MISSING_DATA`**, **`ZERO_OBSERVED`**, and **`NOT_APPLICABLE`** in dossiers to prevent false reporting.

### 22.2. Source Quality Checklist

| Question | Expected Record |
| --- | --- |
| Clear origin/owner? | Emitter, account/cluster, and permission scope |
| Reliable timing? | UTC, clock offset, uncertainty, event vs ingest |
| Full window coverage? | Start/end, gaps, backfill, retention, drops |
| Sampling/filtering? | Rate/policy and packet capture filters |
| Same request/flow? | Trace/request IDs, NAT tuples, retry attempts |
| Control comparators? | Healthy cohort, before/after change |
| Raw/snapshot preserved? | Hash, source version, access control |
| Readable by others? | Tool version, exact query, runbook, permissions |

## 23. Security and Privacy When Assembling Dossiers

“Collect everything possible” is **not** a sound observability principle. PCAPs, DNS logs, and HTTP traces can contain **PII, access tokens, cookies, database identifiers, customer data, and internal domain names**. A verifiable dossier must carry **sufficient evidence** while adhering to least privilege, data minimization, and retention policies.

### 23.1. Data Classification

| Data Type | Sharing Risk | Recommended Action |
| --- | --- | --- |
| HTTP Authorization/Cookies, API keys, SAS URLs | Credential exposure | Avoid collecting; redact / never export from vault |
| Raw TLS/HTTP payloads | PII, credentials, transactions | Short snaplen/filters; do not decrypt by default |
| DNS query names | Internal service/user/project names | Scope FQDN/time window; pseudonymize when sharing |
| Source IP / Pod UID / hostname | Topology/tenant/user mapping | RBAC; pseudonymize while keeping protected mapping |
| Trace/request IDs | Cross-system and user correlation | Limit scope and retention |
| Firewall rules / resource IDs | Sensitive architecture and control paths | Share strictly need-to-know |
| Secret-bearing env/Java system properties | Severe credential leak | **Never dump verbatim** into tickets |

**Never run `kubectl get secret -o yaml` or dump full environments just to have “complete evidence.”** Policy names/versions, rule IDs, configured endpoints, exit codes, and timestamps usually suffice.

### 23.2. Separate Raw Vault From Reviewer View

~~~text
Restricted raw vault:
  Raw PCAP, full logs, resource IDs, and trace links
  Accessible only to authorized personnel; audited access.

Reviewer dataset:
  Filtered packets/logs, sanitized identities,
  provenance + IDs + transformation/version.

Public/management summary:
  Impact, cause confidence, time range, remediation,
  no tokens, internal IPs, or network secrets.
~~~

A **redacted copy** remains re-checkable **if analytical keys survive**: timestamps/sequences, HTTP statuses, matching-identity links, flow directions, and rule actions. Masking all IPs and ports into `[REDACTED]` stops reviewers from separating flows; use **consistent pseudonyms** like `SRC-A` and `DST-PE-1` with mappings kept in the vault.

### 23.3. Deterministic Redaction and Pitfalls

- Pseudonymize source IPs **consistently within one scope** so correlation still works.
- Record transformation/version and derived digest; never alter raw files.
- Never apply raw unsalted SHA-256 to small-space fields (IPs/user IDs) and call it anonymous; **dictionary/re-identification attacks** break it easily. Where stability is required, use security-managed keyed mappings/HMACs with keys **excluded from the dossier**.
- Keep timestamp precision sufficient for correlation while honoring PII policies.
- If a reviewer lacks raw access, note **“verification limited to redacted data”** and name the custodian group able to audit raw data upon approval.
- Keep audit logs when forensics require them, without escalating routine incidents into mass user surveillance.

## 24. Recommended Dossier Structure: Easy Access to Raw Data, Queries, and Conclusions

Example logical layout **when an organization maintains an evidence repository**:

~~~text
INC-247/
├── 00-index.md
├── 01-scope-and-impact.md
├── 02-timeline.csv
├── 03-claims-and-hypotheses.md
├── 04-artifact-registry.yml
├── 05-analysis-methods/
│   ├── log-query-text.txt
│   ├── promql-query-text.txt
│   └── pcap-display-filters.txt
├── raw-restricted/
│   ├── E-001-dns.txt
│   ├── E-014-client.pcapng
│   ├── E-017-firewall-log.json
│   └── E-020-proxy-log.json
├── derived-sanitized/
│   ├── E-014-D1-packets.csv
│   └── E-017-D1-flow-summary.csv
├── 06-validation-before-after.md
├── 07-security-and-retention.md
└── 08-review-and-handoff.md
~~~

**The tree above only illustrates dossier organization within this lesson**, not an instruction to create these files inside the module directory. In the current worker step, **only one Markdown file is written and YAML status updated**; sample artifacts remain illustrative code blocks.

### 24.1. A Re-Checkable Manifest

~~~yaml
incident_id: INC-247
language: vi
time_basis: UTC
analysis_revision: "3"
analysis_author: "network-oncall"
analysis_last_updated_utc: "2026-12-08T11:00:00Z"
data_window_utc:
  start: "2026-12-08T09:10:00Z"
  end: "2026-12-08T09:30:00Z"
clock_assumptions:
  app: "source fast by 120ms ±20ms"
  proxy: "source slow by 80ms ±25ms"
artifacts:
  - id: E-014
    type: pcap
    origin: "checkout pod UID ...; interface eth0"
    raw_location: "incident://INC-247/raw/E-014"
    sha256: "<64-hex-digest>"
    captured_utc: "2026-12-08T09:14:18Z/2026-12-08T09:14:32Z"
    capture_filter: "host 10.42.7.12 and tcp port 443"
    caveat: "client capture only; snaplen=160"
  - id: E-017
    type: firewall_decision
    origin: "fw-hub-2 policy revision 17"
    source_snapshot: "incident://INC-247/raw/E-017"
    query_id: "q-2026-12-08-017"
    caveat: "aggregated logs; NAT mapping separately verified"
claims:
  - id: CL-02
    statement: "TCP connect to 10.42.7.12:443 did not complete"
    evidence_ids: [E-014]
    confidence: observed_at_client
  - id: CL-03
    statement: "R-24 denied the correlated attempt at fw-hub-2"
    evidence_ids: [E-014, E-017]
    confidence: supported
limitations:
  - "server-side capture unavailable"
  - "validation covers source checkout zone-b only"
~~~

**Manifest audit point:** it does more than list files—it captures **relationships between files and claims**. `sha256: "<64-hex-digest>"` is illustrative; real manifests require full 64-hex digests and vault references with proper versioning/ACLs. If raw PCAPs are unavailable due to policy, state “raw unavailable” and the resulting verification limits.

### 24.2. Structuring the Index Around Recipient Questions

`00-index` should answer in 60 seconds:

1. **What is the incident?** Impact, UTC window, source/dest, primary symptom.
2. **What are current conclusions?** Claim IDs, confidence, decision owner, and uncertainties.
3. **Where is raw data?** Evidence registry, permissions, and retention expiration.
4. **How to re-verify?** Linked recipe/query/filter for each claim.
5. **What changed?** Change ID, before/after tests, rollback plan.
6. **What remains open?** Uneliminated hypotheses, telemetry needed, review status.

## 25. Re-Analysis Recipes: Inputs, Commands, Interpretation, Expected Outputs

A **recipe** gives a reviewer exact steps to repeat **analysis on raw data**, rather than running random `ping` checks. It should include:

~~~text
Recipe ID: RV-CL-02
Purpose: verify claim "TCP SYN received no SYN/ACK at source"
Prerequisites: read access to raw E-014, compatible tcpdump/tshark version
Input: E-014 raw PCAP (full digest), E-016 Java connect-timeout log
Time range: 09:14:18–09:14:32 UTC, clock offset +20ms ±10ms
Flow: TCP 10.20.2.15:52144 → 10.42.7.12:443
Exact filter: ip.src==... && tcp.dstport==443 (in Wireshark)
Method:
  1. Verify SHA-256 raw digest vs registry.
  2. Apply filter, inspect SYN, SYN/ACK, RST, retransmissions.
  3. Check frame numbers/pcap packet drops/capture interface.
  4. Correlate E-016 attempt#2 and 3s timeout.
Expected observed outcome:
  SYN at 09:14:20.010, retrans at 09:14:21.010,
  no SYN/ACK in E-014 client capture during window.
Failure to reproduce:
  Stop, note mismatch/version/filters and amend claim;
  do not overwrite original PCAP or quietly change time window.
Limit:
  Cannot by itself establish which device dropped the packet.
~~~

### 25.1. Recipe to Read HTTP 504 From Logs

~~~text
Recipe ID: RV-CL-07
Input: E-021 gateway access log snapshot + E-022 backend trace
Filters:
  request_id=rq-8d2, attempt=2, UTC [09:14:18,09:14:25]
Fields:
  upstream_response_time, downstream_status, response_origin,
  backend_span_start/end, proxy_instance, request_id
Expected:
  Gateway returned downstream status=504,
  upstream deadline at 09:14:22.000Z;
  backend span still processing at that point.
Conclusion supported:
  HTTP gateway upstream timeout, not JVM TCP connect failure.
Limit:
  Backend reason (DB/CPU/queue) requires separate evidence.
~~~

Never run `kubectl logs`, `tshark`, or live queries with vague filters and overwrite old results. Recipes must **pin versions, snapshots, and time fields**, since live search results shift under retention/backfills.

### 25.2. Re-Analysis Does Not Mean Replaying Production Traffic

**Re-analysis:** reading frozen file/log/metric snapshots and re-running filters and math—generally safe.

**Reproduction:** sending new requests/probes or re-enabling old configs to trigger the error—carries operational and security risks. Run only with **authorization, QPS caps, test identities, cleanup, and rollback**. For POSTs, database writes, and payment/order operations, use idempotent test data or sandboxes; **never replay production payloads**.

## 26. Independent Review Workflow: What Must Others Verify?

A reviewer must do more than check “the file exists.” Split review into **5 layers**:

| Check Layer | Question | PASS When? |
| --- | --- | --- |
| **Completeness** | Includes scope, timeline, evidence index, claims, alternatives, gaps? | No critical cited milestone/source missing |
| **Integrity** | Raw digests match; versions/retention/ACLs clear? | Used data matches exact raw artifact/version |
| **Correlation** | Same request/attempt/flow after NAT and clock calibration? | Clear keys/bridges/uncertainty; no timestamp-only guessing |
| **Inference** | Do claims truly follow from evidence with falsifiers? | Narrowly scoped without ignoring competing causes |
| **Re-analysis** | Can queries/filters be re-run per recipe with matching results? | Expected observations repeat or discrepancies are documented |

If any layer fails, return the dossier to **`REVIEW_REQUIRED`/`PARTIAL`**—never delete older evidence or inflate confidence just to close a ticket quickly.

### 26.1. Scoped Sign-Off Form

~~~text
Reviewer:
Review UTC:
Artifact versions reviewed:
Claims reviewed: CL-01, CL-02, CL-03
Hash integrity: PASS / FAIL / NOT_AVAILABLE
Timeline uncertainty documented: PASS / PARTIAL / FAIL
Re-analysis recipe results: PASS / DIFFERENT / NOT_POSSIBLE
Counter-evidence considered: YES / NO
Conclusions accepted:
Conclusions requiring narrower wording:
Missing raw/log permissions or retention blockers:
Next review owner and due date:
~~~

Never treat `PASS` as “zero remaining risk”; it means **the dossier met defined review criteria** for the cited data and claims. A claim valid today may still be updated when fresh telemetry arrives.

### 26.2. Revising Conclusions While Preserving History

Example:

~~~text
Revision 1:
  CL-03 = "Firewall blocks SYN"; confidence PLAUSIBLE
  Evidence E-014 client PCAP only.

Revision 2:
  E-017 firewall log: action ALLOW for exact flow.
  CL-03 marked RETRACTED; reason: contradicted by E-017.
  New CL-08 = "SYN/ACK may be lost on return path";
  confidence PLAUSIBLE; server PCAP pending.

Revision 3:
  E-041 server PCAP shows SYN/ACK sent, client does not see reply.
  CL-08 confidence SUPPORTED for this flow/window.
~~~

**Never overwrite Revision 1 straight into Revision 3 without logging changes**, as readers must see why the investigation pivoted. A re-checkable dossier preserves the **error-correction trail**.

## 27. Canonical Case: From HTTP 504 to a Re-Checkable Conclusion

Suppose production runs:

~~~text
checkout JVM client
  → gateway/proxy
  → payments backend (Kubernetes Service)
  → database pool

URL: https://payments.internal.example:8443/charge
Symptom: ~7% of request attempts fail with 504 in zone-b after deploy.
Do not replay POST on production: charge has side effects.
~~~

### 27.1. Initial Guesses

| Hypothesis | Stated Reason | Pre-Check Status |
| --- | --- | --- |
| H1: Wrong DNS | EndpointSlice changed post-deploy | PLAUSIBLE, lacking chosen IP on failing requests |
| H2: Firewall drops TCP | Some clients report timeouts | PLAUSIBLE, connect vs read unclear |
| H3: TLS failure | HTTPS uses new certificate | PLAUSIBLE, lacking handshake logs |
| H4: Gateway upstream timeout | HTTP 504 appears in access logs | SUPPORTED for **symptom**, backend cause unknown |
| H5: Backend DB pool wait | DB pool pending metrics rose | PLAUSIBLE for cause |

**First action** is picking one clear request ID, recording **attempt number**, locking the window, and gathering evidence for that exact request rather than blasting commands across hosts without keys.

### 27.2. Collected Evidence Registry (Illustrative Figures)

| ID | Source | Key Data | Limitations |
| --- | --- | --- | --- |
| E-101 | Java client log | `rq-8d2`, attempt 2, HTTP status 504, elapsed 2.15s | Java log records response; no matching client PCAP |
| E-102 | DNS connection metadata | chosen upstream gateway IP `10.20.10.7` at 09:14:20.0Z | Does not prove backend IP behind proxy |
| E-103 | Gateway access log | `rq-8d2` downstream=504, upstream timeout=2s | Gateway clock offset needs correction |
| E-104 | Gateway→backend trace | Upstream request `U9`, backend Pod UID, 4.5s span | Sampling policy must be audited |
| E-105 | Backend structured logs | `U9` received immediately, DB pool wait 2.6s, query 1.7s | Timings from cited instrumentation |
| E-106 | DB pool metrics snapshot | Pending connections rose on `payments-v17` | 10s aggregated; does not isolate `U9` without logs |
| E-107 | Gateway TCP capture | TCP handshake established, TLS OK downstream | Gateway PCAP only; does not decrypt HTTP |
| E-108 | Change record | Deployed `payments-v17` prior to window | Temporal association, not automatic cause |
| E-109 | Canary validation | After DB pool fix, 100/100 sandbox requests PASS | Sandbox only; does not cover peak production load |

Entries `E-101`... are simulated illustrations with no real backing files. Real cases require **raw digests, queries, tool versions, and clock assumptions** per the templates shown.

### 27.3. Timeline Joined by Request ID

~~~text
09:14:20.000Z  JVM starts attempt 2               [E-101]
09:14:20.030Z  DNS/chosen gateway IP 10.20.10.7   [E-102]
09:14:20.080Z  Gateway receives rq-8d2            [E-103]
09:14:20.100Z  Backend receives upstream U9       [E-104/E-105]
09:14:20.120Z  Backend starts waiting on DB pool  [E-105]
09:14:22.080Z  Gateway 2s upstream deadline       [E-103]
09:14:22.100Z  JVM receives HTTP 504              [E-101]
09:14:22.720Z  Backend acquires DB connection     [E-105]
09:14:24.420Z  Backend query completes            [E-105]
09:14:24.600Z  Backend starts late response       [E-105]
~~~

For this timeline to hold in reality, you need **offset-corrected UTC**, uncertainties, and verification of E-103 gateway time vs E-105 backend time; timestamps here were chosen for clarity, not captured from a live environment.

### 27.4. Permissible Conclusions

**CL-101 — OBSERVED:** The JVM received an **HTTP 504 response** from the gateway for `rq-8d2/attempt2`. Evidence E-101/E-103 share the matching request ID. This was **not** a `java.net.ConnectException` on that attempt.

**CL-102 — SUPPORTED:** The gateway received the request and downstream TCP/TLS established cleanly for that request (E-103/E-107). There is **no** evidence of wrong client DNS on the chosen gateway IP. Cannot yet rule out DNS failures on other requests.

**CL-103 — SUPPORTED:** In upstream request `U9`, backend DB pool wait exceeded the gateway's 2s deadline (E-104/E-105/E-106). This is a consistent mechanism causing the gateway 504. If E-105 only logs estimates, phrase accordingly.

**CL-104 — PLAUSIBLE:** Deploying v17 increased DB pool wait. E-108/E-106 show temporal correlation, yet raising confidence requires proving the code/config change increased pool contention and ruling out traffic shifts or DB incidents.

**MUST NOT CONCLUDE:** “DNS never fails,” “cluster-wide firewalls are healthy,” “DB is the sole cause of all HTTP 504s,” or “rolling back v17 proves 100% root cause” from this dataset alone.

### 27.5. How Does a Reviewer Re-Verify?

1. Confirm E-101/E-103 share `rq-8d2` and `attempt2`, not two coincidental requests to the same URL.
2. Read raw gateway log E-103; verify HTTP 504 was **gateway-generated**, not backend-generated.
3. Follow mapping `U9` into E-104/E-105; verify the backend received the request **before** the gateway deadline under calibrated UTC and uncertainty.
4. Recompute DB pool wait and query duration from raw spans/logs rather than trusting rounded summary numbers.
5. Cross-check E-106 metrics to confirm trend aligns with queue pressure, without claiming 10s buckets prove single requests.
6. Inspect E-107 confirming downstream TCP/TLS while checking capture completeness/snaplen and proxy termination.
7. Show H1/H2/H3 were weakened **for this request**, without claiming cluster-wide refutation.
8. Inspect E-109 validation with identity, endpoint, QPS, and limitations; if sandbox-only, write “canary PASS” rather than “production fixed.”

This is an **argument-auditable report**, not just a stack of logs or a green screenshot.

## 28. Eight More Evidence Pitfalls Easily Misread

### Case A — Route Changes While Dashboard Stays “Green”

Network team edits a route table at 10:00 UTC; the 5-minute average latency dashboard stays green, yet the first 15 seconds saw TCP connect failures. **Zero errors on a 5m chart** does not prove the route change had zero impact: query at 5–15s steps (if raw metrics retain it), inspect connection logs, and check request IDs in the exact window; never invent granularity metrics lack.

### Case B — DNS Is Right Now, Yet JVM Used an Old IP During Failure

`dig` at 10:30 returns `A=10.10.1.20`; at incident time 10:00, the Java client held `chosen IP=10.10.1.21` from cache and got connection refused. **Concluding “DNS was fine during failure” is baseless** from a post-incident `dig`. Dossiers must preserve `E-actual-choice` and DNS history/cache TTLs.

### Case C — Client-Side PCAP Shows RST, Yet It Came From a Proxy

Client opens TCP to `proxy:3128`, which opens a separate upstream flow. Client PCAP sees an RST from the proxy tuple after 60s idle; backend sees no RST on the client tuple. **Never blame the backend app for the reset** without upstream mappings, proxy close reasons, and connection-pool metadata.

### Case D — Cloud Flow Log `ACCEPT` While Pod Still Hits TCP Timeout

VPC logs record `ACCEPT` at one policy layer, yet a Kubernetes CNI NetworkPolicy drops packets before or after that point, or Pod routes/return paths fail. `ACCEPT` **does not equal end-to-end ACK**. Gather CNI verdicts, Service metadata, and Pod captures if authorized, noting enforcement scope.

### Case E — Two Clocks Skewed by 500 ms Create False Reordering

Server logs “response sent” at `09:14:20.100Z`; client logs “request sent” at `09:14:20.300Z`. If the server clock is 600 ms slow, calibrated server time moves to `09:14:20.700Z`. Under ±150 ms uncertainty, interpret cautiously; never claim response preceded request from raw wall clocks.

### Case F — Missing Backend Logs Due to Ingestion Outage

Client/proxy retain request IDs, yet the log collector queue overloaded for 2 minutes. Log search returns 0 rows. **Proper status: `MISSING_DATA` / ingestion gap**, not “backend never received requests.” Check log agent metrics, surviving local logs/snapshots, or synthetic control traces without fabricating evidence.

### Case G — A Correlation ID Reused Incorrectly

A reverse proxy reuses/forwards `X-Request-ID` across retries, or a client deliberately sends duplicate IDs. Joining solely on that ID pulls successful requests into failing timelines. Add **attempt IDs, span IDs, method/path, clock windows, connection IDs, and server-side trusted IDs** to resolve ambiguity.

### Case H — Post-Change Config Snapshot Mistaken for Pre-Failure State

A `kubectl get svc` captured at 10:30 after rollout shows `targetPort=8443`, and the analyst assumes the Service used 8443 at 10:00. This is a **snapshot race / historical state gap**. Pull audit/deployment revisions, IaC diffs, or historical config exports; if unavailable, record `UNVERIFIED_AS_OF_10:00`.

## 29. Practice: Building and Critiquing a Dossier (24 Questions With Answers)

### 29.1. Raw Evidence and Re-Verification

**Q1.** Why is a screenshot of a “high error rate” dashboard insufficient as standalone evidence?

*Answer:* It lacks exact query, source metric, labels, window/evaluation step, denominator, timezone, sampling, and raw/snapshot data. Screenshots illustrate but cannot re-compute ratios.

**Q2.** Having PCAP `E-014` and a matching SHA-256 hash—is that enough to confirm it came from the right Pod?

*Answer:* Not yet. Hashing protects integrity **after a trusted digest was computed**, whereas provenance requires Pod UID/netns/interface, collector/tool/permissions, capture metadata, and chain of custody.

**Q3.** Why should a filtered PCAP have a different digest from the raw PCAP and record its transform?

*Answer:* Filtering/redaction changes bytes. Reviewers need to know which raw artifact, filter, and tool version produced the derived copy; a derived hash **never replaces** the raw hash.

**Q4.** If raw PCAPs expire after 30 days by policy, is the dossier still fully re-analyzable after 40 days?

*Answer:* Not for checks requiring raw bytes. Document retention expiration, surviving derived summaries, re-analysis limits, and approved exception paths; never assume reviewers still have raw access.

**Q5.** How does artifact ID `E-024` differ from filename `capture-new-final.pcap`?

*Answer:* The ID is a stable citation key in registries/claims even if files move or rename; filenames are merely hints. Manifests still need source/hash/version for the ID to be meaningful.

**Q6.** If an analyst converts log timezones to draw a timeline, must they still keep raw timestamps?

*Answer:* Yes. Preserve raw times, timezone/offset calibration rules, clock uncertainties, and normalized times; never overwrite raw records to UTC and erase source error clues.

**Q7.** Does an identical request ID on client and server prove they shared the same TCP flow?

*Answer:* No. Proxies terminate TCP, NAT translates, and retries open multiple connections. Require request/attempt/span mappings and per-hop five-tuples.

**Q8.** Are raw files alone without exact queries/filters enough for “reproducible analysis”?

*Answer:* No. Reviewers wouldn't know which subset or formula yielded the claim; you need recipes with inputs, filters, versions, expected outputs, and limitations.

### 29.2. Timelines, Sources, and Impermissible Conclusions

**Q9.** Proxy logs `09:14:19.920Z`, and the proxy clock runs **80 ms slow** vs reference UTC. Corrected time?

*Answer:* `09:14:20.000Z`, because corrected = observed − (−80 ms). Preserve uncertainty of the offset measurement.

**Q10.** Client event at `09:14:20.000 ±100ms`, server at `09:14:20.050 ±100ms`. Does this prove the server event followed the client?

*Answer:* Not from wall clocks alone; intervals overlap. Need request/packet causality, higher-accuracy timestamps, or same-source ordering.

**Q11.** Log `ingest_time` lags by 5 seconds; can you claim client→server network RTT is 5 seconds?

*Answer:* No. Ingest pipeline lag is not network RTT; use event timestamps, socket timings, or clock-verified PCAPs.

**Q12.** Client capture sees no SYN/ACK. Is concluding “firewall blocked it” valid?

*Answer:* Not yet. Could be routing, server listener, return path, capture filter, or packet drops. Confirming a firewall requires matched rule/action/flow decisions or two-sided evidence isolating that boundary.

**Q13.** Firewall flow log records `ACCEPT`. Can you assert the HTTP API succeeded?

*Answer:* No. `ACCEPT` at a network policy layer proves neither TCP reply, TLS, HTTP status, nor app auth.

**Q14.** No matching server log appears in the search index. Can you conclude the server never received the request?

*Answer:* No. Audit coverage, sampling, ingest lag, queue overflows, container restarts, index/timezone/permissions, and server logging semantics; record bounded `MISSING_DATA` or `NO_MATCH`.

**Q15.** Prometheus counter `http_requests_total` shows 420 requests while tracing has 42 spans. Can you say 378 requests skipped the service?

*Answer:* No. 10% trace sampling explains it normally; check tracing instrumentation/sampling rate, metric source, retries, and log completeness.

**Q16.** Does a gateway HTTP 504 prove a JVM `ConnectException` occurred?

*Answer:* No. The gateway returned an HTTP response, meaning client TCP/TLS may have succeeded. Distinguish HTTP 504 from Java connect/read timeout exceptions.

### 29.3. Hypotheses, Verification, and Security

**Q17.** A deploy occurred 4 minutes before errors, and rollback reduced errors. Is that enough to conclude the code change was the exact root cause?

*Answer:* Shows temporal correlation and rollback improvement, not mechanism. Need change diffs, intermediate network/app evidence, cohort controls, and confounder checks.

**Q18.** Should a claim still record counter-evidence even when 3 logs support it?

*Answer:* Yes. Three logs may originate from the same proxy or share sampling bias. Document competing hypotheses and falsifiers.

**Q19.** Is sharing unsalted SHA-256 hashes of internal IPs truly anonymous?

*Answer:* No. Finite IP spaces fall easily to dictionary/re-identification attacks. Use controlled mappings/pseudonymization or security-managed keyed HMACs, keeping keys out of reports.

**Q20.** A reviewer lacks raw PCAP access and sees only a redacted copy; can they mark the full review PASS?

*Answer:* Only PASS checks verifiable on redacted data. Mark `PARTIAL`/`RAW_ACCESS_REQUIRED` for integrity/raw-dependent analyses and note escalation to an authorized custodian.

**Q21.** If an analyst discovers a firewall DROP claim is contradicted by an exact-flow `ALLOW` log, what should they do?

*Answer:* Keep the old claim with status `RETRACTED`, attach the counter-evidence, and open new hypotheses (return path, server)—never delete history or edit silently.

**Q22.** Should full TLS payload captures be enabled in production for all staff “to prove HTTP 504”?

*Answer:* No. Exposes secrets/PII, adds overhead, and exceeds scope. Use gateway HTTP access logs with request IDs, statuses, and timings; run bounded captures only when approved.

**Q23.** Is replaying `POST /charge` from production logs so reviewers can reproduce the bug appropriate?

*Answer:* No if it carries real side effects/credentials without authorization. Prefer re-analysis first; if reproduction is needed, use sandboxes, test identities, idempotency, and change/safety approval.

**Q24.** Re-analysis produces a different number than the original summary. What should the reviewer do?

*Answer:* Check digests, queries/filters, timezones, tool/schema versions, sampling/retention, and calculations; document the discrepancy and request claim revision/retraction. Never alter raw data or fudge filters to match the summary.

## 30. Decision Tree: Is Evidence Sufficient to Conclude?

~~~mermaid
flowchart TD
  A["Network incident conclusion ready to share"] --> B{"Does claim define scope<br/>source, dest, UTC, operation?"}
  B -->|"No"| SCOPE["Add scope, impact, exact request/attempt"]
  B -->|"Yes"| C{"Are evidence IDs linked to<br/>raw/query snapshots?"}
  C -->|"No"| RAW["Create registry/provenance, retain raw if intact"]
  C -->|"Yes"| D{"Are sources and timestamps<br/>trustworthy?"}
  D -->|"Unclear"| CLOCK["Audit clock offset, time field, sampling, ingest lag"]
  D -->|"Yes"| E{"Trusted correlation keys<br/>across DNS/TCP/proxy/NAT?"}
  E -->|"Time/IP only"| WEAK["Lower confidence; gather request/trace IDs and maps"]
  E -->|"Verified"| F{"Includes counter-evidence<br/>and measurement limits?"}
  F -->|"No"| ALT["Document competing hypotheses and missing evidence"]
  F -->|"Yes"| G{"Can re-analysis recipe<br/>be re-run?"}
  G -->|"No"| RECIPE["Save query/filter, versions, expected output"]
  G -->|"Yes"| H{"Independent reviewer<br/>criteria PASS?"}
  H -->|"Discrepancy"| REVIEW["Log review failure; revise/retract claim"]
  H -->|"PASS"| DONE["Publish claim with confidence and narrow scope"]
  SCOPE --> C
  RAW --> D
  CLOCK --> E
  WEAK --> F
  ALT --> G
  RECIPE --> H
  REVIEW --> F
~~~

When raw data is missing due to retention/permissions, you can still issue a **bounded conclusion** if surviving sources support it, provided you mark `NOT_REANALYZABLE_FULLY` or partial review status. **Never write `ROOT_CAUSE_CONFIRMED` when readers only have a dashboard screenshot and a guess.**

## 31. 18-Step Runbook to Package an Evidence Dossier

1. **Assign incident ID and goal:** who needs which decision; active incident vs postmortem; identify volatile evidence needing preservation before retention expires.
2. **Lock scope:** source, destination, FQDN/IP/port, namespace/account/project, affected cohorts, UTC window, and measurable symptoms.
3. **Define terms:** `attempt` vs logical request, HTTP response vs socket exception, chosen IP vs DNS answer, event vs ingest time, success criteria.
4. **Keep baseline/healthy controls:** same workload class, AZ/region, protocol, and comparable time window; never collect only failing samples.
5. **Collect authorized raw artifacts:** app/proxy/server logs, metric snapshots, trace links, DNS/route/config, and authorized PCAP/flow records. Never alter configs just to generate logs.
6. **Record provenance at collection time:** source ID, collector, method/filter/query, version, start/end UTC, network namespace, sampling, permissions, and retention.
7. **Hash and assign IDs:** SHA-256 for raw files, object/version references, `E-xxx` registry; separate raw from derived/redacted copies.
8. **Lock clock model:** UTC, timezones, source clock offsets/uncertainties, event vs ingest time, monotonic durations, and when offsets were measured.
9. **Normalize without mutating raw:** parse fields, map labels, calibrate clocks, and redact; record transformation scripts/versions/hashes of derived views.
10. **Correlate identities:** request/trace IDs, retry attempts, Pod UIDs, IP/ports, DNS transactions, TCP five-tuples, and NAT/proxy mappings.
11. **Assemble source-linked timeline:** each event carries an ID, calibrated UTC ± uncertainty, artifact ID, and event semantics; avoid forcing order across overlapping error intervals.
12. **Draft layer-separated claims:** DNS, route, TCP, TLS, HTTP/backend; each claim states only what its cited sources **actually support**.
13. **Document competing hypotheses and falsifiers:** how claims could be wrong, falsification tests, and remaining gaps.
14. **Calculate metrics transparently:** exact query/time window, numerator/denominator, counter resets, sample/label coverage, and retries.
15. **Write re-analysis recipes:** raw input ID/hash, tool/schema versions, exact filters/queries, commands/parameters, expected outputs, and mismatch criteria.
16. **Audit privacy/compliance:** redaction, pseudonymization, least privilege, restricted vaults, retention expiration, access auditing, zero secret leaks.
17. **Conduct independent review:** check integrity, correlation, inferred causality, and recipes; record PASS/PARTIAL/FAIL, reviewer ID/time, and claim revisions.
18. **Hand off and track follow-ups:** root-cause confidence, mitigation status, owner, open questions, negative security tests, rollback, observability gaps, and telemetry improvements.

### 31.1. Low-Impact Sources Prioritized Early

| Stage | Lowest-Impact Evidence |
| --- | --- |
| App scope | Existing structured logs, trace/request IDs, error counters |
| DNS | `getent`/`dig`/`Resolve-DnsName` from real source, resolver metadata |
| IP/routing | `ip route get`/`Get-NetRoute`, existing cloud route snapshots |
| TCP | Existing socket states/flow logs, existing PCAPs |
| TLS | Proxy/server TLS handshake logs and certificate metadata |
| HTTP | Gateway access statuses/upstream timings/request IDs |
| Kubernetes | Authorized `kubectl get` inventory and `kubectl logs` |
| Cloud | Read-only resource/flow log APIs for exact account/region |
| Analysis | Offline filtered views over vault artifacts |

**Important note:** “read-only command” means not modifying configs directly, **not zero resource cost or zero information exposure**. `kubectl get -o yaml`, debug logs, and query logs still require scoped permissions and safe data handling.

### 31.2. Verification Gate Before “Incident Resolved”

- Do **`E-before`** and **`E-after`** prove both the prior failure and the new outcome on the same source/request class?
- Does the applied fix carry a **change ID, policy/config version, and approval**?
- Did positive tests verify **DNS→route→TCP→TLS→HTTP/operation**, not just ping/health?
- Did negative tests prove firewalls/access/TLS still block unauthorized sources without opening `0.0.0.0/0` or disabling verification?
- Do time-series metrics span a long enough window and multiple cohorts while accounting for retries in denominators?
- Could the interpretation be **cleanly reversed** if a reviewer surfaces a contradicting packet or log?
- Are rollback steps and owners assigned for open items if errors return?

## 32. Dossier Quality Assessment Checklist

| Criterion | PASS | PARTIAL | FAIL |
| --- | --- | --- | --- |
| Scope & impact | Full source/dest/time/cohort details | Missing minor groups/milestones | Unclear which requests failed |
| Timeline | Calibrated UTC + offsets/uncertainties | UTC yet clock quality missing | Mixed local times, unconverted |
| Raw/provenance | Source/digest/version/ACL clear | Only derived/snapshots remain | Unsourced screenshots only |
| Claim-evidence links | Every major claim cites IDs | Some claims lack IDs | Assertions only |
| Correlation | Valid trace/request/attempt/NAT bridges | Time correlation with caveats | Misjoined flows/requests |
| Counter-evidence | Competing hypotheses and falsifiers present | Listed yet untested | Single-cause claim with no falsification |
| Metrics quality | Query+window+coverage+denominator | Partial sampling details missing | Raw % with no source/denominator |
| Capture quality | Interface/filter/drops/time/limits clear | One-sided capture with caveats | Unknown vantage point/filter |
| Re-analysis | Recipe re-runnable with expected output | Lacks raw access/perms, limits stated | Impossible to re-verify |
| Privacy | Valid raw vault and redaction | Minor fields need cleanup | Leaked secrets or missing controls |
| Mitigation validation | Before/after, positive+negative, rollback | Limited-scope canary | Simply says “fixed” |
| Independent review | Reviewer/time/findings documented | Review incomplete | Nobody else checked |

**Minimum handoff standard:** zero `FAIL` ratings on policy-blocking criteria; if `PARTIAL` due to expired data, narrow the corresponding claims and assign an owner for the gap. Never “polish” a dossier by hiding FAIL rows.

## 33. Common Mistakes That Make Dossiers Uncheckable

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Attaching only dashboard screenshots | Lacks query/denominator/window | Save query, source, snapshot, and time basis |
| Attaching PCAP without interface/filter | Unknown which packets were excluded | Save capture metadata and drop counters |
| Hashing redacted copy as raw | Breaks integrity auditability | Hash raw/derived separately; log transforms |
| Using `ingest_time` as event time | Scrambles chronology/causality | Record event/collect/ingest separately with offsets |
| Joining requests by nearest timestamp | Mixes retries/flows | Use request/trace IDs, attempts, tuples, NAT maps |
| Omitting source/zone/user cohorts | Overly broad conclusions | Record scope, healthy controls, sample size |
| “No log” = “no packet” | Wrong under sampling/retention | Report coverage; mark `MISSING_DATA` |
| “TCP/443 PASS” = “API PASS” | Ignores TLS/HTTP/identity | Separate DNS→TLS→HTTP layers |
| “Firewall ALLOW” = “reached backend” | Ignores routing/CNI/return path | Verify at exact enforcement point and endpoint |
| “Deploy near error” = “deploy caused it” | Confirmation bias | Check change diffs, mechanisms, controls, falsifiers |
| Deleting revised claims | Reviewer cannot trace pivots | Keep revision history and `RETRACTED` claims |
| Omitting how to re-run queries | Reviewer only reads prose | Save recipe inputs/versions/filters/expected output |
| Keeping all headers/tokens/PCAP payloads | Security and legal risk | Data minimization, restricted vault, redaction |
| Calling retried success “zero errors” | Hides failed attempts/duplicate side effects | Separate attempts from unique operations |
| Pooling multi-AZ traffic into one p95 | Hides failing cohorts | Stratify by zone/version/source |
| Enabling captures/full logs without permission | Overhead, PII, blast radius | Bound scope, get approval, set retention |
| Keeping strong claims after raw expires | Unverifiable conclusions | Note expiration, narrow confidence, cite derived views |

## 34. Final Handoff Template: Copy and Fill With Verified Evidence

~~~markdown
# Incident evidence dossier — INC-<ID>

## 1. Summary
- Impact and affected users/requests:
- UTC window and clock quality:
- Severity level:
- Status: INVESTIGATING / MITIGATED / VERIFIED / PARTIAL
- Root cause hypothesis with confidence and limits:
- Decision requiring owner approval:

## 2. Scope and Control Group
- Source: Pod UID/host/interface, account/project/region/AZ
- Destination: FQDN, chosen IP:port, protocol, proxy/NAT path
- HTTP/API operation, request ID, attempt ID
- Healthy cohort / before-after comparison
- Sampling/coverage, denominator, SLO definition

## 3. Clocks and Time
- Event time field, timezone, UTC normalization
- Clock offsets/uncertainties, sync sources
- Timeline events T-001..T-N with artifact IDs

## 4. Evidence Registry
- E-001..E-N: type, origin, time, tool/query/filter/version
- Raw location, SHA-256 hash, access/retention
- Derived/redacted transforms, limitations

## 5. Claim Matrix
| Claim ID | Narrowly Scoped Claim | Evidence | Counterevidence | Confidence |
| --- | --- | --- | --- | --- |
| CL-001 | ... | E-001 | E-004 | SUPPORTED |

## 6. Re-Analysis Recipes
- Recipe ID, raw input ID/digest, tool version
- Exact query/filters and time range
- Expected count/frame/event/derived figure
- Mismatch/error procedure and known gaps

## 7. Cross-Layer Diagnostics
- DNS/AAAA/CNAME/chosen IP
- IP route, network policy, NAT mapping
- TCP handshake/RST/FIN/timeout
- TLS/ALPN/verification
- HTTP status/server request and backend timings

## 8. Cause + Alternatives
- How primary argument can be falsified
- Eliminated hypotheses and supporting evidence
- Uneliminated hypotheses and missing data

## 9. Mitigation/Validation
- Change ID, owner, approval, rollback
- Before/after artifacts and scope
- Positive tests
- Negative security tests
- Monitoring error rate/latency/retry/identity

## 10. Review, Privacy, and Handoff
- Raw vault/retention, redaction policy
- Reviewer, UTC, verdict PASS/PARTIAL/FAIL
- Revisions/retracted claims
- Open questions, owner, and due date
~~~

This template is a **reference presentation format**; teams may store it in tickets, wikis, incident repositories, or approved evidence platforms. **Never fill placeholders with guessed values**: if data is missing, write `UNKNOWN` and state who can collect it next or why it no longer exists.

## 35. Key Takeaways

**A good evidence dossier is not the longest dossier, but the one allowing someone else to trace every claim back to raw data, re-run the analysis, and see where the argument could fail.** In network troubleshooting, that demands **accurate scope, UTC timelines with clock uncertainty, artifact IDs/provenance/hashes, correlation keys across DNS–TCP–TLS–HTTP, distinguishing network logs from application logs, hypothesis–falsification matrices, repeatable re-analysis recipes, and explicitly stated data limits**.

Without server-side captures or NAT mappings, write **“drop point undetermined”** instead of “firewall definitely blocked it.” When the JVM receives HTTP 504, never write “TCP connect failed” if TCP/TLS already completed. When you only have a post-change `dig`, never declare the JVM used that IP in the past. During recovery, **positive tests** never replace **negative security tests**; when sharing reports, **redaction** must not destroy authorized correlation keys.

Final sequence: **define claims and scope → collect raw artifacts with provenance and retention → calibrate timestamps → link requests/attempts/flows across hops → build timeline and weigh competing evidence → record confidence and limitations → save queries/filters/recipes → pass independent review → execute narrow approved fixes → validate and hand off investigation history**. This transforms vague reports of “probably a network glitch” into engineering conclusions the next shift **can safely re-verify**.
