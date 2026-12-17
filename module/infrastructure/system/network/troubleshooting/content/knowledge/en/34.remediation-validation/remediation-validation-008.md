# Writing Incident Reports with Evidence, Timelines, and Ruled-Out Hypotheses

## Learning Objectives

After this lesson, you will be able to:

- Write **reproducible, auditable network incident reports**: symptoms, blast radius, measurements, timeline, hypotheses, evidence-supported root causes, remediation, validation, and prevention actions.
- Distinguish **observed facts**, **interpretations**, **hypotheses**, **hypotheses refuted within test scope**, **confirmed causes**, and **unverified gaps**; never turn missing logs into proof something didn't happen.
- Construct timelines from logs and counters across **DNS → IP/route/NAT → TCP/UDP → TLS → HTTP/gRPC → application**; normalize UTC/timezones, measure clock skew, and respect timestamp precision limits.
- Anchor every claim to **data source, observation point, timestamp, 5-tuple or request ID, measurement method, completeness, and evidence link**.
- Write testable hypotheses with explicit falsification criteria; record **H1/H2/H3**, supporting and contradicting evidence, scoped conclusions, and why testing stopped.
- Separate **symptom restoration**, **cause identification**, **mitigation**, **root-cause repair**, **effectiveness validation**, and **rollback/failback** in reporting.
- Present metrics with **numerator, denominator, window, unit, baseline, and source**; never confuse retry attempts with logical requests or "green health checks" with all traffic.
- Write a complete report on an intermittent failure through a TLS reverse proxy, applying the framework to DNS, route/MTU, TCP, and firewall/NAT incidents.
- Protect sensitive data when sharing PCAPs, logs, and conclusions; distribute strictly per permissions without exposing credentials, private keys, tokens, or unnecessary sensitive payloads.

This lesson belongs to the **Remediation and Validation** chapter of the **NETWORK_TROUBLESHOOTING** module. The module teaches diagnosing network faults from symptoms and scope through DNS, IP, routing, TCP, TLS, and HTTP using measurement tools, packet captures, and logs—never guessing config changes.

> **Lesson principle:** A report is neither a raw list of commands run nor a story claiming "looks like the network." A strong report gives someone **not directly involved** enough facts to reconstruct events, see why each hypothesis stayed or fell, judge fix effectiveness, and know precisely what remains **unproven**.

**Sample data:** IPv4 ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, IPv6 `2001:db8::/32`, and FQDN `api.example.test` are documentation placeholders. Timestamps, request IDs, error rates, and diagnostic logs are hypothetical. Probe only authorized endpoints; never run stress tests, restarts, TLS verification bypasses, state flushes, or DNS/route/firewall edits in production without an owner, approval, scope, and rollback.

## 1. What Questions Should an Incident Report Answer?

### 1.1. Different Readers Have Different Questions

| Reader | Questions Requiring Answers | Relevant Report Sections |
| --- | --- | --- |
| Incident commander / on-call | When did it start, who is affected, is it restored yet? | Summary, impact, timeline, status |
| Network / infra owner | How far did packets travel, which hop/direction blocked them? | Topology, flows, routes/FIB, counters, PCAP |
| App / SRE owner | Where did calls fail/time out, did retries hide errors? | Traces, app logs, HTTP/gRPC status, SLO |
| Security / PKI owner | Did TLS trust/mTLS, ACLs, NAT identities, or policies change? | Chains, SNI, firewall/flow logs, change diffs |
| Change approver | Why this fix, what is the blast radius, how do we roll back? | Hypotheses, plan, canary, gates |
| Post-incident reviewer | What lessons can repeat, what prevents recurrence? | Root cause/confounders, action items, owners |

Maintain **one structured source of truth** while tailoring detail per audience. Executive summaries do not need raw `tcpdump`; technical appendices must hold enough detail for independent verification.

### 1.2. Minimum Questions to Cover

1. **What:** Concrete symptom at which layer—DNS, TCP connect, TLS handshake, HTTP status, gRPC, or app timeout?
2. **Who/where:** Tenant, client, CIDR, region, backend, post-NAT source IP, and IP family impacted?
3. **When:** Earliest reliable error, detection, triage, intervention, restoration, validation, and closure, with timezone/clock notes?
4. **How much:** Failed logical requests, retries, duration, p95/p99, and business impact with denominators.
5. **Why:** Evidence-backed failure mechanism, separating triggering event from root/contributing causes; which hypotheses were ruled out?
6. **What changed:** Who changed what, when, under which change ID, scope, and per-step result?
7. **Did it work:** Restoration and non-regression conditions; how long observed, on which cohorts, via which metrics?
8. **What remains:** Telemetry gaps, untested hypotheses, owners, and action items.

If an answer is unknown, write `UNKNOWN` or `NOT VERIFIED`; never write "unaffected" merely because dashboards fired no alerts.

### 1.3. One-Page Outline

~~~text
Incident ID / severity / status / owner
Summary (2-4 sentences; includes timing and impact)
Customer-facing impact & exact scope
Architecture / affected flow
Timeline with links to evidence
Observations and grouped measurements
Hypotheses: supported / rejected / not tested
Root cause and contributing factors (confidence)
Mitigation and permanent remediation (change control)
Validation before/after, regression and rollback gates
Open risks / owners / follow-up deadlines
Evidence register, appendices, redaction notes
~~~

Reports **can be marked INVESTIGATING/INTERIM**. Never force a "FINAL root cause" label when evidence only supports an initial hypothesis.

## 2. Language of Evidence: Stating Confidence Accurately

### 2.1. Observation, Interpretation, and Conclusion Are Three Distinct Tiers

Example:

- **Observation:** "On gateway `gw-b`, counter `upstream_cx_connect_fail` rose from 120 to 176 during 10:01–10:06 UTC."
- **Interpretation:** "The gateway recorded 56 additional upstream connection failures within this cluster/counter scope."
- **Hypothesis:** "TLS handshakes to origin `203.0.113.21:443` fail due to a mismatched certificate chain."
- **Additional evidence:** "Upstream TLS logs record `CERTIFICATE_VERIFY_FAILED`, and leaf/chain fingerprints differ from `.20` under identical SNI and client context."
- **Scoped conclusion:** "Upstream TLS verification failure directly caused the measured edge→origin `.21` HTTP 502 cohort; deploying the PKI-approved chain on `.21` and canarying returned errors to baseline."
- **Unproven:** "Why deployment validation failed to catch the bad chain pre-rollout remains undetermined."

Never write "firewall dropped packets" solely from a client `curl` timeout; cite packets, flow-log verdicts, routing, and return paths.

### 2.2. Evidence Strength by Cross-Check Capability

| Evidence Type | Example | What It Directly Proves | Limitations |
| --- | --- | --- | --- |
| Client socket outcome | Connect timeout to IP:443 | Client couldn't finish connecting within timeout | Does not identify which hop dropped packets |
| Resolver log | A/AAAA result + TTL | What resolver returned then | Apps may cache or ignore it |
| FIB lookup | `ip route get` per source/VRF | What current lookup picks | Does not prove real packet traversal or return path |
| Flow logs | src/dst/port + verdict | Recorded accept/reject/deny for flow | Sampling, aggregation, NAT stages differ |
| Packet capture | SYN→SYN-ACK→ACK/RST, retransmits | Packet crossed that tap at that instant | Wrong tap/offload/drops or proxies changing 5-tuples |
| TLS/JSSE logs | SNI, Certificate, alert, PKIX cause | Handshake phase and validator result | Does not replace server or other client logs |
| Gateway access log | request ID, upstream target, response flags | How gateway processed request | Proxy-local replies may never touch backend |
| Backend app trace | DB timeout, handler duration | Time/logic inside backend | Does not prove WAN latency |
| Counter metrics | 503 rate, loss, RST delta | Aggregate trend within label scope | Resets, sampling, or bad denominators mislead |
| Change/audit event | Config revision, approved rollout | Config action occurred | Time correlation does not prove causality |

"Empty logs" count as **negative evidence** only when logging was confirmed enabled, unsampled, lossless, at the exact vantage, properly filtered, time-synced, and guaranteed to log that error class.

### 2.3. Recommended Certainty Labels

| Label | Meaning | Usage Example |
| --- | --- | --- |
| `OBSERVED` | Directly recorded in data within scope | "PCAP P1 shows SYN at 10:02:05.123Z." |
| `SUPPORTED` | Multiple pieces fit hypothesis; alternatives not fully ruled out | "Wrong SNI routing is the leading hypothesis." |
| `REJECTED_IN_SCOPE` | Test refuted specific prediction within scope | "H1 does not explain flow X failures on IP Y." |
| `INCONCLUSIVE` | Mixed evidence or small sample prevents deciding | "Cannot yet conclude return path loss." |
| `NOT_TESTED` | Untested, not refuted | "IPv6 path untested." |
| `CONFIRMED` | Direct mechanism reproduced/corroborated and fixed in isolation | "Direct root cause in this scope..." |
| `MITIGATED` | Impact reduced without proving root fix | "Routed to backup; path A remains unfixed." |

Never write unconditional `REJECTED` when tests only disproved one narrow variant. "DNS never failed" is overbroad; evidence only proves "the 5 captured requests resolved valid IPs and initiated TCP."

### 2.4. Anchoring Every Claim to Source and Scope

Sentence pattern:

> "During [UTC time window], at [observer/namespace/region] for [client/source→dest/protocol], [metric/log/pcap ID] shows [exact numbers]. Therefore [scoped conclusion]. Unproven: [missing scope]."

Example:

> "From 10:02:00 to 10:07:00 UTC, gateway `edge-east` logged 74/400 upstream TLS attempts to `203.0.113.21` failing with `CERTIFICATE_VERIFY_FAILED` (E-014, unsampled). This confirms certificate verification failure on the edge→origin leg, **without** proving all clients or destination IPs failed."

### 2.5. Replacing Vague "Checked and Normal" Statements

| Vague Phrase | Verifiable Statement |
| --- | --- |
| "DNS is normal." | "Resolver R1 returned A .20/.21 at 10:04Z; 20 failed calls had remote IPs, so DNS doesn't directly explain those failures." |
| "Zero packet loss." | "30s capture on eth0 showed TCP retries=0 across 10 test flows; return routes outside capture point remain unassessed." |
| "Firewall OK." | "FW1 flow logs for 5-tuple X show bidirectional ALLOW in window; downstream FW2 not yet checked." |
| "TLS broken." | "Gateway upstream TLS logged `verify_error` because server-sent chain lacked intermediate I; Java trust path failed." |
| "Fixed." | "Post-change C-15, 0/500 canary calls failed over 20 min and prod cohort dropped from 18% to 0.2%; still watching failback." |
| "Ruled out DNS." | "Refuted wrong-A-record hypothesis for 10 flows whose actual dest .21 matched DNS; other resolvers/AAAA remain unchecked." |

## 3. Defining Blast Radius Properly So Denominators Stay Honest

### 3.1. Logical Requests, Attempts, and TCP Connections Differ

~~~text
User action R-42
  SDK attempt 1 -> origin .21 -> TLS error
  SDK attempt 2 -> origin .20 -> HTTP 200
  Final user outcome: success, latency 1.2 seconds
~~~

This yields **1 logical request, 2 upstream attempts, 1 failed attempt, 0 failed user requests**. If the proxy logs 1 error and the client logs 1 success, **both are right**, yet they must never share the same denominator.

| Measure | Unit | Question Answered |
| --- | --- | --- |
| User-facing errors | Logical request | How many user actions failed after retries? |
| Upstream TLS errors | Origin connection attempt | Which TLS leg failed verification? |
| HTTP 5xx responses | Gateway request | Who emitted the HTTP code—gateway or backend? |
| TCP resets | TCP connection | Which flow reset? |
| HTTP/2 stream errors | HTTP/2 stream | How many RPCs failed on the socket? |
| gRPC statuses | gRPC call | `UNAVAILABLE` or `DEADLINE_EXCEEDED`? |
| Unique impacted users | User/session (privacy-safe) | Blast radius and severity |

Always specify the **denominator** and deduplicate across reporters/attempts before quoting an "error rate."

### 3.2. Defining Time Windows and Cohorts

~~~text
Window: [2026-12-08T10:02:00Z, 2026-12-08T10:07:00Z)
Reporter: edge gateway request counter
Event unit: upstream connection attempt
Target group: edge-east -> 203.0.113.21:443
Numerator: TLS verify failures = 74
Denominator: total eligible attempts = 400
Observed rate: 74 / 400 = 18.5%
Sampling: none (assumed, needs verification)
~~~

`0 errors / 0 attempts` must read `N/A`, never "0%." If logging samples 1% of successes while keeping 100% of errors, counting log lines inflates error rates. Missing sources/observers must be marked `unknown`.

### 3.3. Grouping by Failure-Relevant Attributes

Group measurements by:

- Client user/tenant/SDK version/ISP or egress NAT pool (respecting privacy).
- Region/zone: client origin, proxy egress, CDN PoP, backend AZ, and DB region **are distinct fields**.
- Pre/post-NAT source IP; VIP/DNS A/AAAA destination; actual backend target.
- IPv4/IPv6 **per leg**: client→edge may use IPv6 while edge→backend uses IPv4.
- TLS SNI, `Host`/`:authority`, certificate fingerprint.
- Backend Pod UID/revision, target health, method, retry count, connection reuse.
- Pre/post-deploy windows under matching sampling policies.

A low global error rate can mask a 40% failure rate in **IPv6-East-to-B**; report global rate, cohort rate, and absolute failed counts together.

### 3.4. Baselines, Before/After, and Observation Length

Every recovery claim should include:

1. Pre-incident baseline or comparable same-hour/day traffic.
2. Incident window with numerator/denominator and p95/p99 latencies.
3. Exact mitigation/change timestamps.
4. Recovery window with adequate samples on **the previously failing cohort**, not just health checks.
5. **Side-effect** monitoring across other groups, source IPs, IPv6 vs. IPv4, and new vs. existing connections.
6. Limitations (natural traffic drop, caches, retries, sampling/clock caveats).

Never report "100% success" when only 2/2 canary probes passed. Write "2/2 PASS; sample too small to estimate production rates."

**Simpson's paradox trap:** A backend can show a **lower** error rate than peers in every region individually yet a **higher aggregate rate** if it serves more traffic from a harder region. Before comparing before/after or blaming a backend, stratify by region, revision, request class, and time bucket, computing `sum(failed)/sum(total)` across disjoint strata. Document traffic mix, retries, and sampling rather than averaging group rates with unequal denominators.

## 4. Building Reconcilable Timelines Across Systems

### 4.1. At Least Three Types of "Timestamp"

- **Event time:** when the event occurred per the client, firewall, gateway, app, or host clock.
- **Observation/ingest time:** when the collector received the log/metric, potentially delayed by queues, batching, or backpressure.
- **Analysis time:** when the responder ran queries, took screenshots, or drew conclusions.

Never confuse when you ran `grep` with when the packet dropped. Collectors can lag minutes or batch old event timestamps. Record `event_time`, `observed_at` when different, and clock accuracy.

### 4.2. Normalize to UTC While Retaining Raw Timestamps

Example:

~~~text
Client (Asia/Ho_Chi_Minh):
  2026-12-08 17:02:05.120 +07:00
Gateway (UTC):
  2026-12-08T10:02:05.118Z
Backend (UTC):
  2026-12-08T10:02:05.144Z
Log ingest:
  2026-12-08T10:03:02.400Z
~~~

Client and gateway describe **nearly the same instant**, not events 7 hours apart. Gateway→backend showing 26 ms fits sequencing, yet **does not prove 26 ms network latency** if clocks aren't tightly synced or events mark different stages.

Use ISO 8601 with offsets (e.g., `2026-12-08T17:02:05.120+07:00`) alongside normalized UTC (`2026-12-08T10:02:05.120Z`). Keep raw values in the evidence register for auditing; never alter source logs.

### 4.3. Clock Skew, Resolution, and Time Sources

One host's NTP drifts `+650 ms` while the gateway sits `-40 ms`. Comparing raw logs can make it look like "the server replied before the client sent" purely from skew.

Document:

| Field | What to Know |
| --- | --- |
| Device clock and timezone | UTC/offset/timezone of source timestamp |
| NTP/PTP sync state | Synchronized or not; time source |
| Estimated offset | Measured drift, measurement time, method |
| Resolution | ns, μs, ms, or 1s; rounding/truncation |
| Collection delay | Gateway log buffering, cloud flow log aggregation |
| Monotonic duration | Elapsed request times measured via monotonic clocks if available |

In fast timelines, write approximate times like `10:02:05.1Z ± 1s` if a source only logs whole seconds. Never impose strict causal ordering on events separated by 10 ms when clock uncertainty is ±500 ms.

### 4.4. Recommended Milestone Anchors

| Code | Milestone | How to Record |
| --- | --- | --- |
| T-1 | Pre-incident baseline | Window, baseline error rate, and representative traffic |
| T0 | First known symptom | "Earliest recorded error," never assumed absolute start |
| T1 | Monitoring detected | Alert fired plus threshold/window |
| T2 | Triage started | On-call acknowledged |
| T3 | Hypothesis H1 tested | Command/log/capture E-ID, outcome, and observer |
| T4 | H1 refuted in scope | Falsification criterion met |
| T5 | Mitigation approved | Change ID, owner, scope |
| T6 | Config/effective path changed | Device confirmed revision/FIB reload |
| T7 | First recovered request | Single success, **insufficient** for service recovery |
| T8 | Stable recovery window | Cohort/SLO/traffic/monitoring verified |
| T9 | Incident closed/handed off | Owner sign-off, residual risks |
| T10 | Long-term action completed | Post-incident follow-up, separate from incident closure |

**T0** often precedes alerts; knowing only "first observed error at 10:02" never proves the outage started precisely at 10:02. Separate **incident start estimate**, **detection time**, and **user-facing recovery**.

### 4.5. Two Complementary Timeline Views

1. **Chronological incident timeline:** who did/observed what over time, config changes, and user impact.
2. **Causal flow timeline:** a single request ID traversing DNS→TCP→TLS→HTTP across hops with step durations.

Incident example:

~~~text
10:00Z config r43 deployed to one edge (change log)
10:02Z first verified 502 at edge-east (gateway)
10:03Z alarm fired (monitoring)
10:04Z Java client request R-42 sees 502 (client)
10:05Z same SNI/CA verification to .21 fails (diagnostic)
10:06Z alternative DNS hypothesis restricted/rejected for R-42
10:07Z rollback r43 on edge .21 starts (change audit)
10:08Z new cert/route active; canary PASS (edge)
10:09-10:29Z cohort error rate returns near baseline (metric)
~~~

Per-request flow example:

~~~text
R-42, approximate UTC:
  10:04:01.000 client writes HTTP request to edge
  10:04:01.010 edge selects origin .21
  10:04:01.025 edge sends TLS ClientHello SNI=api.example.test
  10:04:01.040 origin returns leaf/intermediate chain
  10:04:01.043 edge verifies certificate -> FAIL
  10:04:01.045 edge returns HTTP 502 to client
~~~

**Caveat:** Flow timestamps are illustrative and require clock/trace normalization. An HTTP proxy terminates client→edge TLS independently, so the client passes TLS and still sees HTTP 502 when edge→origin TLS fails.

### 4.6. Durations Must Subtract Milestones with Matching Semantics

Standard calculations:

\[
T_{\text{detect}} = T_1 - T_0,\qquad
T_{\text{mitigate}} = T_5 - T_0,\qquad
T_{\text{recover}} = T_8 - T_0
\]

Remember `T_0` is **first known symptom**, not absolute start, and `T_8` is stable recovery, not the first green canary. Avoid claiming "MTTR=6 minutes" if you only measured alert-to-config-edit before production cohorts recovered.

For packet-level latencies, prefer timestamps from **the same observer/monotonic clock** to avoid cross-host skew; when spanning hosts, state error margins.

### 4.7. Coinciding Timestamps Do Not Prove Causality

A deploy at 10:00 and an outage at 10:02 establish **temporal association**. Causality remains unproven if concurrent events occurred:

- Partner certificate rotation.
- DNS traffic shifts / Anycast / BGP updates.
- Firewall policy updates or NAT pool edits.
- Regional traffic bursts or overload.
- Clock or metric ingestion gaps.

Prove mechanisms via config diffs, affected cohorts, handshake/flow traces, and **approved** rollbacks/canaries. Even if rollback restores service, rule out confounders like falling load or upstream self-healing.

## 5. Evidence Register: Tracing Every Claim Back to Data

### 5.1. Assign Durable Artifact Identifiers

Include at least:

| ID | Source / Observer | Window / UTC | Target & Filters | Result | Limits / Internal Link |
| --- | --- | --- | --- | --- | --- |
| E-001 | Client error log | 10:02–10:07 | Requests route `/v1/status` | 502/timeout counts | Sampled? |
| E-002 | DNS resolver R1 | 10:04 | A/AAAA `api.example.test` | A `.20`/`.21` | App cache unknown |
| E-003 | Gateway `edge-east` | 10:02–10:07 | Upstream `.21:443`, SNI api | TLS verify errors | Counter reset checked? |
| E-004 | OpenSSL probe | 10:05 | IP `.21`, same SNI/CA | Verify failure | Differs from JSSE policy |
| E-005 | Change audit | 10:00 | Edge config r43 | New cert chain deployed | Correlation only |
| E-006 | LB/edge logs | 10:09–10:29 | Affected cohort | Errors at baseline | Did traffic shift? |

Never put access tokens inside query-string artifact URLs. Use RBAC-protected ticket/evidence buckets with lifecycle policies. Externally, share only **redacted copies** with hashes if required.

### 5.2. Record Exact Provenance

For PCAPs:

- Capture ID, source/tap/interface, network namespace, direction, and filter.
- Start/end times, clock sync, snaplen/capture drops, offloading.
- Pre/post-NAT 5-tuples, VLAN/VRF, SNI/TLS leg if applicable.
- Capture tool/version, SHA-256 hash to verify integrity when permitted.
- Redaction/retention rules and authorized viewers.

For CLI commands:

- Command **stripped of secrets**, real environment, source host, run timestamp, exit code.
- Raw or redacted output per access rules; never cherry-pick 3 flattering lines.
- Tool version and critical flags (IPv4/IPv6, `-servername`, CA bundle, timeouts).
- Network state during run, since routes/Pod IPs shift afterward.

For metrics:

- Metric name, query expression, unit (request/attempt/connection), labels, source.
- Time range, resolution, scrape gaps, resets/sampling.
- Explicit numerator, denominator, baseline, and grouping.

### 5.3. State "Not Observed" Only with Sufficient Coverage

"Request ID R-42 not found in backend logs" can occur because:

- Proxy dropped the request before the backend.
- Backend logs sampled, disabled, or lagged ingestion.
- Request ID changed at a hop.
- Wrong namespace, timezone, or Pod UID filter.
- Request hit a different backend.
- Pod restarted or logs rolled over.
- HTTP/2 multiplexing or retries generated different IDs.

Stronger phrasing:

> "Across all three Pods A/B/C confirmed in the target pool during 10:02–10:07 UTC, unsampled access log queries for trace R-42 returned zero records (E-021), while gateway logs recorded `upstream_cx_connect_fail` prior to target selection. This supports failure occurring before app handlers, **without** ruling out requests hitting targets outside that pool."

### 5.4. Link Evidence Inline and Avoid Dumping Full Secrets

A concise paragraph reads:

> "TLS verify failures spiked 74/400 on origin `.21` (E-003). OpenSSL using matching SNI, hostname verification, and the PKI-approved CA bundle also failed verification (E-004). The server-sent chain omitted intermediate I (E-009)."

Never embed raw private keys, full PCAPs, or 100,000 lines of JSSE debug into the main report. Move sanitized details to restricted appendices. Redact/aggregate PII, IPs, session tokens, cookies, Authorization headers, internal DNS names, and sensitive paths per policy.

### 5.5. Time-Bound Reproducibility Limits

DNS A/AAAA, CDN PoPs, Pod IPs, and IPsec SAs shift constantly; post-incident commands cannot recreate past state. Capture change revisions, Pod UIDs, DNS TTLs, and deployment epochs anchored to real timestamps so future readers aren't left guessing.

## 6. Hypothesis Table: Actively Seek Falsifying Evidence

### 6.1. A Good Hypothesis Is Testable

Never write "H1: network." Write:

> **H1:** "During 10:02–10:07 UTC, 502s stemmed from DNS returning a nonexistent IP for `api.example.test`; if true, clients will fail DNS or never open TCP to a valid origin."

Or:

> **H2:** "Gateway `edge-east` fails TLS certificate verification specifically against origin `203.0.113.21:443` with SNI `api.example.test`; if true, gateway logs/chain checks fail on `.21` while passing on `.20` under identical CA/policy."

Every H requires **observable predictions, safe tests, pass/fail thresholds, scope, owner, and evidence sources**.

### 6.2. "Ruled Out" Must Carry Explicit Scope

Sample table:

| ID | Hypothesis | Prediction If True | Test / Cross-Check | Verdict |
| --- | --- | --- | --- | --- |
| H1 | DNS NXDOMAIN caused R-42 502 | Client gets no IP to connect | R-42 established TCP to edge; gateway hit upstream TLS error (E-001/E-003) | `REJECTED_IN_SCOPE`: fails to explain R-42 |
| H2 | Client→edge TCP cannot connect | No TCP handshake at edge | Edge logged R-42 and returned HTTP 502 (E-001) | `REJECTED_IN_SCOPE`: TCP reached edge |
| H3 | Origin `.21` cert chain invalid | Verify fails strictly on `.21` for same SNI/CA | E-003/E-004/E-009, post-fix canary passes | `SUPPORTED/CONFIRMED` per evidence |
| H4 | All backends unhealthy | Zero targets respond validly | Same client/SNI/CA passes TLS+HTTP 200 on `.20` (E-010) | `REJECTED_IN_SCOPE` for "all" claim |
| H5 | App handler emitted 502 | Gateway received upstream HTTP 502 from app | Gateway logged `upstream_tls_error` pre-HTTP; app lacked R-42 (E-003/E-021) | `REJECTED_IN_SCOPE` for R-42, not universally |
| H6 | IPv6 path caused all errors | Failing legs use IPv6 on broken hop | Failing edge→origin leg was IPv4 `.21`; client leg mixed (E-018) | `REJECTED_IN_SCOPE` here; IPv6 untested independently |

Avoid unqualified `REJECTED` lacking matched logs/conditions. For instance, H1 ("DNS failed intermittently") is **not** disproved globally just because one DNS query at 10:05 returned an IP.

### 6.3. Four Hypothesis Categories Never to Conflate

1. **Alternative root causes:** unresolved DNS, lost TCP route, untrusted cert, backend DB timeout.
2. **Contributing factors:** retry amplification, missing per-IP alerts, shallow health checks.
3. **Triggering event:** config r43 rollout, route edit, cert rotation.
4. **Mechanism of impact:** upstream TLS failure → gateway HTTP 502 → SDK retries → user p99 climbs.

A deploy can be the trigger, a broken TLS chain the direct mechanism, and missing preflight validation a process gap; never collapse them into a lazy "caused by deploy."

### 6.4. Refutation Is Never Infinite

Write:

> "H1 is refuted for 24 flows in window W1: clients resolved an IP and completed TCP handshakes prior to HTTP 502; this does not prove every global resolver was error-free."

Or:

> "H4 ('entire origin pool down') is refuted by 82/82 controlled TLS+HTTP successes on `.20` and live traffic on `.20`; `.21` and other edges still need checking."

**Bounding claims is a hallmark of engineering rigor**, not weakness.

### 6.5. Retain Untested Hypotheses Transparently

An incident may mitigate before distinguishing NAT state loss from asymmetric returns. Record:

~~~text
H7: Return path asymmetric after gateway failover
Status: NOT_TESTED
Reason: No reverse-side flow logs available in incident window
Needed: cloud return FIB for post-NAT client prefix; gateway session mapping
Owner: cloud networking
Risk: may recur at next failback
Decision: no production route change until evidence/design review
~~~

Never mark items "ruled out" just to tidy the table. `NOT_TESTED` warns future responders which risks remain open.

### 6.6. When Two Hypotheses Are Simultaneously True

A backend can suffer connection pool exhaustion **at the exact same time** as an IPv6 PMTU blackhole. If logs reveal two distinct error signatures, keep separate H1/H2 tracks and two causes—never force one cause when cohorts and evidence diverge.

## 7. Reconstructing Failure Mechanisms Layer by Layer

### 7.1. Diagram Request Flows and TCP/TLS Termination Points

~~~text
Client
  | DNS to resolver
  | TCP/TLS client leg: SNI api.example.test
  v
CDN / edge HTTPS endpoint
  | independent TCP/TLS origin leg
  v
Regional load balancer / proxy
  | new source/destination IP:port, optional NAT
  v
Backend application -> database/cache/dependencies
  |
  v
Return traffic through relevant stateful hops
~~~

One HTTP call traverses multiple **independent TCP connections**. Client TLS passing before receiving HTTP 502 **never** disproves edge→origin TLS failures. Document pre/post-NAT 5-tuples, IP families, SNI, observer points, and request IDs per leg. Never assume DNS returning a VIP proves traffic reached backend Pods.

### 7.2. Symptom Layer Hints and What They Do Not Prove

| Evidence | First Branch to Inspect | Premature Conclusion |
| --- | --- | --- |
| `UnknownHostException`/SERVFAIL | DNS resolver, cache, delegation, upstream | TCP route definitely broken |
| Client SYN timeout | Forward/return path, firewall, NAT, listener | Firewall definitely dropped it |
| Server RST after SYN | Listener/target reject, state, LB | TLS CA rejected |
| JSSE `PKIX path building failed` | Server chain, truststore, SNI, algorithms | Client DNS wrong |
| Hostname mismatch | URL FQDN, SNI-selected cert, SAN | Just import the CA |
| mTLS `bad_certificate` | Client identity/key alias, peer trust | Always Java truststore fault |
| HTTP 502 | Proxy upstream connect/TLS/reset/bad response | Backend app emitted 502 |
| HTTP 503 | No healthy upstream, overload, app maintenance | All backends dead |
| HTTP 504 | Deadline at gateway/backend, response path | Backend never got request |
| gRPC `UNAVAILABLE` | HTTP/2 stream/ALPN, proxy, backend | IPv6 is root cause |
| Small payload PASS, large stall | PMTU/MSS, ICMP PTB, app limits | Whole network healthy |
| Final call PASS, upstream errors | Retries, fallback, stale sockets | No incident occurred |

### 7.3. DNS: Returning an IP Does Not Mean the Socket Used It

Within authorized checks:

~~~bash
dig +time=2 +tries=1 api.example.test A
dig +time=2 +tries=1 api.example.test AAAA
getent ahostsv4 api.example.test
getent ahostsv6 api.example.test
~~~

Reports require DNS query timestamps, resolver identities, A/AAAA, TTL/caches, and the **actual remote IP** of failing requests. Post-incident `dig` does not reflect app resolvers, VPN split-DNS, or browser/Java caches during the outage.

To refute H1 ("R-42 failed on NXDOMAIN"), show R-42 got a destination IP and opened TCP to the edge—while noting this **does not** certify all DNS resolvers everywhere.

### 7.4. Routing/FIB: Lookups Do Not Equal Packets

~~~bash
ip -4 rule show
ip -6 rule show
ip -4 route get 203.0.113.21
ip -6 route get 2001:db8:40::21
ip -br addr
~~~

Log source/interface/namespace/VRF, table/policy/next hop, and timestamp. `ip route get` describes current host lookup only; it proves neither historical pathing during the outage nor return paths/NAT/sessions. Pair with firewall logs and two-sided captures when needed.

### 7.5. TCP Captures: Annotate Findings Instead of Attaching Raw PCAPs

Narrow authorized filter example:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -s 96 -c 120 \
  'host 203.0.113.21 and tcp port 443'
~~~

Report cleanly:

~~~text
E-031, client network namespace, 10:02:05-10:02:15Z:
  SYN client -> edge observed
  SYN-ACK edge -> client observed
  ACK client -> edge observed
  HTTP request sent over established TLS connection
Supported:
  TCP client-to-edge completed for this sampled flow.
Not proven:
  TCP/TLS on edge-to-origin leg; other clients/regions; return after proxy.
Limitations:
  eth0 tap, snaplen 96, possible NIC offloads and packet loss.
~~~

When captures miss packets, check interfaces/VRFs, NAT, IPsec inner vs. outer tunnels, ECMP/anycast, capture drops, and clock skew before declaring a packet drop.

### 7.6. TLS Certificate/SNI: Record Exact Probe Parameters

~~~bash
openssl s_client \
  -connect 203.0.113.21:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error </dev/null
~~~

`openssl` uses its own CA store/provider and may differ from Java/Envoy. To pin an IP while testing hostname/SNI with curl:

~~~bash
curl -v --resolve 'api.example.test:443:203.0.113.21' \
  --connect-timeout 3 --max-time 10 \
  'https://api.example.test/health' -o /dev/null
~~~

Record actual remote IP, TLS SNI/CA bundle, certificate fingerprint, issuer/intermediates, and proxy behavior. `CONNECTED` means little if OpenSSL didn't validate hostnames. Never use `curl -k`, trust-all managers, or disabled hostname verification in validation reports.

### 7.7. HTTP/gRPC: Distinguish Who Emitted the Status

A proxy can emit `503` from circuit-breaker overflow without touching the backend. Log `response_source`, gateway flags/details, selected upstream, request ID, per-try timeouts, retries, backend spans, and gRPC status. HTTP/2 stream resets differ from TCP connection resets; a backend HTTP 200 **after the client's deadline** does not mean the user saw success.

### 7.8. Stitching Evidence Across Hops

~~~text
Client: HTTP 502 from edge for request R-42
Edge: upstream TLS verification failed to origin .21
Origin: TCP accepted and server Certificate sent
App: HTTP request for R-42 not observed (with log-coverage caveat)
~~~

This chain supports **edge→origin** TLS failure, not "backend app returned 502." Confirm the exact root cause via cert chains, TrustManager/policy settings, and same-IP/SNI controls. Concurrent DNS errors remain separate findings—never purge them if evidence exists.

### 7.9. IPv6/NAT and Return-Path Specifics

When failures isolate to a source subnet, NAT egress IP, VPN tunnel, or IPv6, document:

- A/AAAA, actual socket dest IP, and family per **exact TCP leg**.
- Local and post-SNAT/CGNAT source IPs; partner-observed IPs.
- Forward/return FIBs, firewall conntrack, post-NAT tuples.
- PMTU/MSS and IPv6 ICMP Packet Too Big when large payloads stall.
- Old vs. new connections across failovers/route changes.
- Selected SNI/HTTP Host/backend target post-proxy.

Traceroute never proves end-to-end application routing because ICMP policies, ECMP/source ports, and return paths differ.

## 8. Reporting Remediation, Rollback, and Validation

### 8.1. Keep Mitigation and Permanent Fix Separate

| Phase | Goal | Example | Verdict to Record |
| --- | --- | --- | --- |
| Detection | Spot symptom | 502 breaches threshold | `DETECTED` |
| Triage | Isolate cohort/hop | Upstream TLS to origin `.21` | `INVESTIGATING` |
| Mitigation | Cut immediate impact | Drain `.21` per approval | `MITIGATED`, cert unfixed |
| Permanent fix | Fix causal mechanism | Deploy full chain on `.21` | `REMEDIATED` once verified |
| Validation | Re-test affected cohort/regressions | Same SNI/CA + prod success | `VERIFIED_IN_SCOPE` |
| Observation | Watch post-change | 5xx/PKIX/p99/target health | `MONITORING` |
| Closure | Finalize outcomes & action items | Incident reviewed | `CLOSED` per policy |

A service can **recover via backup traffic** while the primary root cause remains broken. Write "user impact mitigated; primary remains faulty" rather than "link fixed" when unfixed.

### 8.2. Maintain an Audit Trail for Every Change

~~~text
Change ID: CHG-EXAMPLE-07
Owner: edge network + PKI
Approver: incident commander / change owner
Scope: only origin endpoint .21
Start/commit time: 10:07:00Z / 10:08:03Z
Before revision: edge config r43 (illustrative)
After revision: corrected chain config r44 (illustrative)
Expected: upstream certificate verification PASS with same SNI/CA
Rollback plan: approved version and safe route, not restore known-bad cert
Preflight: fingerprints verified through PKI owner
Canary: readonly HTTPS, same target IP/SNI/trust policy
Validation IDs: E-012 and E-016
Security: no keys, passwords, JWT in incident ticket
~~~

Record **who executed, which device/cluster/zone, single vs. multiple variables changed, config diff, actual effective state, and app response**. Never write "restarted and looks fine" when restarts cleared TCP state and masked root cause.

### 8.3. Pre-Fix Acceptance Criteria

Example criteria for an incident:

- Certificate chain/full trust path passes for origin `.21` under **exact SNI and CA**.
- Upstream TLS failures and HTTP 502s on the affected cohort return near baseline at adequate traffic.
- p95/p99 latency, retries, and backend queues return to normal.
- IP `.20`, region West, IPv4/IPv6, and critical business methods show zero regressions.
- Source NAT identity, reverse routing, and firewall/inspection stay per design.
- Existing-session continuity checked if route/LB/HA state changed.
- **Abort triggers** set for unexpected TLS trust, route leaks, new 5xx spikes, or lost observability/OOB.
- Rollback approved; never revert to a known-bad config just for "auto-rollback."

**Never accept a criterion reading solely "`curl` health returned 200 once."**

### 8.4. Before/After Table with Explicit Denominators

Hypothetical data using matching `upstream TLS connection attempt` units:

| Phase | UTC Window | `.21` TLS Verify Failures/Total | `.20` Failures/Total | User Symptom |
| --- | --- | --- | --- | --- |
| Baseline | 09:30–09:55 | 2/300 ≈ 0.67% | 1/310 ≈ 0.32% | Normal |
| Incident | 10:02–10:07 | 74/400 = 18.5% | 2/420 ≈ 0.48% | 502s and p99 climb |
| Recovery | 10:09–10:29 | 1/600 ≈ 0.17% | 2/620 ≈ 0.32% | Returned near baseline |

Compare directly only when reporter, sampling, mix, and units match. If `.21` was drained and saw `0/0`, zero errors **does not prove** `.21` recovered. Log target health and actual post-change attempts.

### 8.5. Recovery Event vs. Confirmation Window

~~~text
10:08:03Z config r44 effective
10:08:05Z first canary HTTP 200
10:08:20Z first real client request 200
10:09-10:29Z cohort .21 1/600 failures; .20 stable
10:30Z incident command marks service recovered
~~~

A passing canary at 10:08 **does not mean** the service recovered at 10:08. Require a stable-window criterion; if SLO demands 30 minutes, never trim to 20 minutes just for cleaner numbers.

### 8.6. Reading Recovery Data Against Competing Hypotheses

Error rates can drop due to:

- Natural load drop or upstream self-healing.
- DNS caching/anycast steering traffic elsewhere.
- LB/backend ejecting the failing target.
- Retry policy changes hiding attempt failures.
- Metric resets or ingestion lag.
- Simultaneous CA, route, timeout, and proxy edits.

Stronger proof pairs **exact origin `.21`, identical SNI/CA/traffic scope, corrected certificate chain, and disappearance of the failure signature** with before/after cohort metrics. When multiple variables change concurrently, report lowered causal confidence.

### 8.7. Failover: Separate Four Distinct Outcomes

1. **New connections:** new TCP/HTTPS succeeds via path B.
2. **Existing connections:** pre-failover TCP/gRPC/WebSocket sessions survive or reset; check NAT/conntrack/symmetry.
3. **Application recovery:** reconnects/retries, data replay/idempotency, HTTP p99, and business operations.
4. **Security/policy correctness:** traffic still respects inspection/allowlists/egress identity and return routes.

If fresh `curl` passes while old SSH sessions reset, report `new-flow PASS; session continuity FAIL`. Never claim "zero disruption" just because client dashboards auto-reconnected.

## 9. Communication, Action Items, and Report Limits

### 9.1. Well-Structured Root-Cause Statement

> "Within scope `edge-east→origin .21`, upstream TLS verification failed because the presented certificate chain omitted intermediate I. Gateway response flags/JSSE validation and chain fingerprints at that exact IP/SNI confirm this mechanism (E-003/E-009), while control origin `.20` passed (E-010). Post-PKI-approved correction r44 (C-07), `.21` TLS errors returned to baseline across window E-016. Correlated trigger was deploy r43; preventive gap was missing preflight full-chain validation. Why the packaging pipeline dropped the intermediate remains undetermined."

Separate **direct mechanism**, **trigger**, **contributing/process gap**, and **unproven deeper cause**. Never blame individuals from process evidence alone.

### 9.2. Action Items Must Be Measurable

| Action | Owner | Done Criteria |
| --- | --- | --- |
| Verify full server cert chain across all origin IPs/SNIs pre-LB registration | PKI/edge | CI/canary correctly rejects chains missing intermediates |
| Alert on per-origin upstream TLS verify errors | Observability/SRE | Approved lab fault injection triggers expected alert |
| Log backend ID, route revision, and response source | Platform | Sample incident query correlates full flow |
| Document rollback/validation gates | Incident mgmt | Runbook reviewed and safely dry-run |
| Audit trust-anchor rotation across Java/proxy clients | Security/PKI | Fingerprint inventory and PKI review completed |

In real tickets, add organizationally confirmed priorities, specific owners, target dates, and references—never invent fake deadlines.

### 9.3. Dual-Audience Summaries Using Identical Facts

**Stakeholder summary:**

> "From 10:02–10:08 UTC, part of requests via Edge East received HTTP 502. Errors isolated to upstream TLS to origin `.21`, where 74/400 attempts failed certificate verification. We deployed a PKI-verified chain under change C-07. Twenty minutes of post-change monitoring show `.21` errors back near baseline; remaining edges are under review and pre-rollout chain checks are being added."

**Technical note:**

> "Client→edge TLS established and gateway emitted 502 `upstream_tls_error`; edge→origin `.21` sent SNI `api.example.test`, and verification failed to build a path to trust anchor due to missing intermediate I (E-003/E-009). Identical CA/SNI to origin `.20` passed (E-010). Post-correction, canary verify+HTTP passed and unsampled `.21` counters logged 1/600 failures (E-016)."

Never claim "100% system-wide healthy" when only one PoP/route was measured.

### 9.4. Neutral, Handoff-Ready Language

- Write "change r43 coincided with an aligned config diff" instead of "team X deployed carelessly."
- Write "current data cannot yet refute the return-path hypothesis" instead of "wasn't seen so it doesn't exist."
- Attach sources and confidence levels per conclusion so the next shift can pick up open H-IDs.
- Separate system faults, observability gaps, process flaws, and action owners; avoid personal blame.

### 9.5. Protecting Artifacts

To keep audits leak-free, store raw PCAPs, firewall NAT maps, certificate details, HTTP headers, JWTs/cookies, personal source IPs, and JVM debug in RBAC/retention-governed vaults; main reports carry redacted samples and evidence IDs only. Never publish private keys, truststore passwords, mTLS keying material, or raw `jcmd VM.system_properties` containing secrets.

### 9.6. INTERIM Reports Have Real Value

~~~text
STATUS: INTERIM
Observed: TLS failures concentrated on origin .21 / edge East
Mitigation: removed .21 from rotation with approval
User impact: reduced after 10:10Z (measured cohort)
Hypothesis: certificate chain issue at .21
Not proven: precise deployment step dropping intermediate
Next evidence: PKI source chain, app truststore and edge config
Owner: PKI + edge
Risk: failback to .21 reintroduces failures until correction
~~~

Never feel pressured to mark all hypotheses "ruled out" once mitigation eases customer pain if telemetry is missing. Keep `NOT_TESTED` transparent and hand off follow-ups.

## 10. Complete Sample Incident Report: Single Origin IP Causing HTTP 502

This section is a **hypothetical teaching case** with no real logs or systems. It demonstrates documenting metrics, evidence, refuted hypotheses, actions/validation, and transparent unknowns.

### 10.1. Header and Executive Summary

| Attribute | Illustrative Value |
| --- | --- |
| Incident ID | `INC-NET-20261208-008` |
| Severity | Hypothetical SEV-2 (classify per real business impact) |
| Status | `RESOLVED_IN_SCOPE; FOLLOW_UP_OPEN` |
| Owner | Edge/SRE, PKI, Network |
| Time | 2026-12-08, UTC |
| Impact | HTTP 502 across cohort `edge-east→origin .21` |
| Root-cause confidence | `CONFIRMED_IN_SCOPE` for server-sent chain missing intermediate |
| Unverified scope | Regions/clients outside `edge-east` and long-lived flows |

**Sample report summary:**

> "Starting at 10:02 UTC, a subset of HTTPS calls to `api.example.test` via Edge East returned HTTP 502. Gateway logs and TLS cross-checks isolated failures to upstream origin `203.0.113.21:443` under SNI `api.example.test`: its certificate chain lacked intermediate I, failing edge verification. Between 10:02–10:07 UTC, 74/400 upstream TLS attempts to `.21` failed (18.5%) vs. 2/420 (0.48%) to `.20`. After deploying PKI-approved chain r44 at 10:08, `.21` dropped to 1/600 across 10:09–10:29 and client-facing 502s returned to baseline. Why packaging step r43 dropped the intermediate remains open; an action item tracks preflight full-chain validation."

### 10.2. Architecture and Scope

~~~text
Client
  -> DNS api.example.test (A .20 and .21 candidates)
  -> CDN/edge-east terminates client TLS
  -> HTTPS upstream to origin .20 OR .21
      - origin .20: valid server certificate chain
      - origin .21: missing intermediate I after r43 rollout
  -> origin regional reverse proxy / backend app
~~~

**Affected scope:** Upstream proxy TLS leg from `edge-east` to `.21` during the incident window. Individual user clients may still succeed via SDK retries to `.20`; do not equate 18.5% upstream errors with user-facing failure rate without counting logical calls. Impact in other regions remains unconfirmed.

**Unchanged controls:** Client URL/SNI, edge CA policy/trust anchors, origin port, and request types stayed identical across the `.20` vs. `.21` comparison. In live production, back each claim with real E-IDs.

### 10.3. Evidence Register

| ID | Type / Source | UTC Window / Time | Illustrative Observation | Limits |
| --- | --- | --- | --- | --- |
| E-001 | Client+edge access logs | 10:02–10:07 | HTTP 502s concentrated on `edge-east` | User retry outcomes vary |
| E-002 | Resolver logs | 10:04 | A-record candidates `.20`/`.21` | App caching not fully known |
| E-003 | Edge upstream TLS logs/counters | 10:02–10:07 | `.21` had 74/400 verify fails, SNI api | Counters assumed unsampled |
| E-004 | Approved OpenSSL probe | 10:05 | `.21` verify fail with same SNI/CA | OpenSSL differs from edge JSSE |
| E-005 | Change audit | 10:00 | r43 deployed to origin `.21` | Needs config diff to prove effect |
| E-006 | Edge metrics | 10:09–10:29 | `.21` 1/600, `.20` 2/620 | Traffic mix may differ from baseline |
| E-009 | Certificate chain inventory | 10:05 | `.21` missing intermediate I; leaf issuer is I | Protect cert metadata |
| E-010 | Controlled IP `.20` comparison | 10:05 | TLS+HTTPS PASS with same SNI/CA | Note sample size / proxy path |
| E-012 | Post-fix canary | 10:08 | `.21` trust path + HTTP success | Single canary doesn't prove all traffic |
| E-016 | App/edge recovery view | 10:09–10:29 | Client 502/p99 near baseline | Client final outcomes need own sample |
| E-021 | Backend access logs | 10:04 | R-42 never hit app handler | Valid only if log coverage verified |

References here are **pedagogical IDs**. Real incidents must link to access-controlled query snapshots, log bundles, or PCAPs—never inventing links or logs.

### 10.4. Evidence-Backed Timeline

| UTC | Event | Source | Certainty |
| --- | --- | --- | --- |
| 09:30–09:55 | Baseline `.21` 2/300 errors; `.20` 1/310 | E-015 (illustrative baseline) | OBSERVED in case |
| 10:00:00 | r43 applied to origin `.21` | E-005 | OBSERVED |
| 10:02:00 | First known `edge-east` HTTP 502 spike | E-001 | OBSERVED; may have started earlier |
| 10:03:00 | Alert fired, on-call acknowledged | E-013 (illustrative alert) | OBSERVED |
| 10:04:01 | Request R-42 hit edge, upstream TLS verify failed | E-001/E-003 | OBSERVED |
| 10:04:30 | DNS hypothesis evaluated via R-42 socket IP | E-002/E-001 | REJECTED_IN_SCOPE |
| 10:05:00 | Same SNI/CA tested: `.20` PASS, `.21` FAIL | E-004/E-010 | SUPPORTED H3 |
| 10:05:30 | Chain inventory confirmed `.21` lacked intermediate I | E-009 | SUPPORTED/CONFIRMED |
| 10:06:00 | Chain fix approved by PKI | Change C-07 | APPROVED |
| 10:07:00 | C-07 started | Change audit | OBSERVED |
| 10:08:03 | Full chain config r44 active on `.21` | Change audit | OBSERVED |
| 10:08:05 | Canary TLS/HTTP to `.21` PASS | E-012 | OBSERVED, not yet stable recovery |
| 10:09–10:29 | `.21` 1/600 and cohort latency at baseline | E-006/E-016 | SUPPORTED RECOVERY |
| 10:30:00 | Incident moved to MONITORING/CLOSED per gates | Incident commander | Workflow event |

**Clock caveat:** If real logs show >1s skew, bracket sub-second event ordering with error margins. Baseline E-015 and alert E-013 must tie to real artifacts in live incidents.

### 10.5. Hypotheses and Falsification

| ID | Hypothesis | Evidence / Cross-Check | Status and Scope Limits |
| --- | --- | --- | --- |
| H1 | DNS returned NXDOMAIN; R-42 lacked IP | R-42 has edge request ID and TCP/TLS reached edge; DNS holds IP | `REJECTED_IN_SCOPE` for R-42; not ruling out all DNS clients |
| H2 | Client→edge TCP failed to connect | Edge received R-42 and returned HTTP 502 | `REJECTED_IN_SCOPE` for R-42 |
| H3 | Origin `.21` server chain missing intermediate | E-003, E-004, E-009; `.20` passes same policy; full chain fixes it | `CONFIRMED_IN_SCOPE` |
| H4 | All origin IPs lack listeners | `.20` shows TLS/HTTP success and traffic counts | `REJECTED_IN_SCOPE` for "all" claim |
| H5 | App handler emitted 502 for R-42 | Proxy logged `upstream_tls_error` pre-HTTP; app lacked R-42 | `REJECTED_IN_SCOPE` assuming verified log coverage |
| H6 | IPv6 client leg caused all 502s | Broken edge→origin `.21` leg was IPv4 TLS chain; clients mixed | `REJECTED_IN_SCOPE` for this direct mechanism; v6 untested |
| H7 | Rollout pipeline drops intermediates on all edges | Only r43/`.21` and partial artifacts inspected | `NOT_TESTED` deployment-wide |
| H8 | Proxy CA/truststore just changed | CA fingerprint unchanged (if verified by E-ID) | `REJECTED_IN_SCOPE` or `NOT VERIFIED` without audit |
| H9 | Traffic burst is main cause | Verify errors track exact chain/target, not load; `.20` passes at same load | `LOWER_PRIORITY`, doesn't exclude all overload |

**Rigor note:** "Ruled out H1" must specify **the narrow form of H1**. An unrelated DNS bug on another client cohort could still exist—keep it in the report if evidenced.

### 10.6. Direct Cause, Trigger, and Contributing Factors

- **Direct cause (in cohort):** Edge upstream TLS verification failed because `.21` omitted intermediate certificate I.
- **Evidenced trigger:** Config revision r43 deployed to origin `.21` prior to the spike; diff/chain inventory confirms it altered the server-sent chain.
- **Mechanism:** Gateway distrusted origin TLS leg → emitted HTTP 502 to clients → SDK retried onto other origins for some calls → final outcomes and tail latency suffered.
- **Contributing condition:** Preflight checked only TCP/health endpoints without verifying full chains per SNI/IP. Confirm via pipeline evidence rather than guessing.
- **Still unknown:** Why packaging/rollout dropped the intermediate and where gates belong; pending full review.

Without a config diff for r43, write "temporal association" instead of "proven trigger."

### 10.7. Remediation and Outcome Validation

**Mitigation:** Draining `.21` if severe reduces 502s, explicitly noting `.21` receives `0/0=N/A` traffic so its cert remains unverified.

**Permanent remediation:** PKI/server owner deploys full-chain cert r44 across `.21` and all related vhosts/SNIs via approved config—never tweaking client truststores blindly or disabling verification.

**Validation:** Pin `.21` with exact SNI/CA, compare pre/post chain fingerprints, run read-only canaries, and measure per-target TLS errors plus client 502/p99 in matching cohorts. Check `.20`, region West, IPv4/IPv6, HTTP/2/gRPC, and reused sockets for regressions.

**Recovery status:** `VERIFIED_IN_SCOPE` after 20 minutes of stable monitoring and sufficient illustrative samples—**not** certifying every global region or tenant.

### 10.8. Follow-Up and Residual Risks

1. PKI owner adds preflight full-chain checks across every origin IP/SNI (done proof: invalid-chain canary fails).
2. Edge owner enables per-target/pool `upstream_tls_verify_failures` alerts instead of global 502s alone.
3. Observability owner logs `response_origin`, actual target IP, TLS failure reasons, and request IDs.
4. Release owner audits config diffs/artifact provenance, rotation procedures, and cross-signed/intermediate policies.
5. Incident commander verifies whether other IPv6/HTTP/2 cohorts saw concurrent errors; if unmeasured, mark `NOT VERIFIED`.
6. Security owner governs raw JSSE logs, cert metadata, and retention; never upload private keys.

**Lesson:** A good report explains **why** DNS/TCP/app hypotheses were rejected in scope instead of claiming "everything checked OK," and proves the fix on the actual failing target rather than one random 200.

## 11. Three Report Variants: Not Every Outage Is TLS

### 11.1. Scenario A — VPN Failover: New Connections Pass While Old Sessions Reset

**Symptom:** After VPN flips Tunnel A→B, fresh HTTPS `curl` returns 200, yet pre-failover SSH and gRPC sessions reset.

**Likely needed evidence:**

| ID | Source | Signal |
| --- | --- | --- |
| V-001 | BGP/route/FIB logs | Prefix next hop shifted A→B at T3 |
| V-002 | IPsec/SA counters | Packets encrypting/decrypting over B |
| V-003 | Gateway HA/NAT/conntrack | C1 5-tuple/mapping on A missing on B |
| V-004 | Client TCP capture | C1 RST/retransmits, fresh C2 success |
| V-005 | App/gRPC logs | Stream reconnects and message replays |
| V-006 | Cloud return FIB | Post-NAT source routes back cleanly to Tunnel B |

**Partially refuted hypotheses:**

- H1 ("Tunnel B completely down") refuted by passing fresh TCP/TLS C2 over B + bidirectional tunnel counters. Never claim B works for every subnet/service.
- H2 ("BGP hasn't converged") may be refuted if B's FIB installed **before** C1 reset and C2 passed; still check source/VRF and more-specific static routes.
- H3 ("C1 kept session identity") refuted if NAT mapping/5-tuple shifted and apps reconnected—proving session continuity FAIL.
- H4 ("Cloud return path works for all prefixes") remains unrefuted if only one source IP was tested.

**Proper conclusion:** `new-flow recovery PASS, existing-session continuity FAIL`. Up tunnels/BGP do not prove stateful HA. Never mark the entire incident resolved if contracts demand persistent sessions. Reports must capture approvals, abort/rollback, and separate failback checks.

### 11.2. Scenario B — Large IPv6 Responses Stall; DNS Is Not the Direct Cause

**Symptom:** IPv6 clients pass TCP/TLS and small GETs, yet large HTTP responses over an overlay time out; IPv4 passes on the same endpoint around the same time.

**Evidence:**

- Captures show large IPv6 TCP retransmissions, with ICMPv6 Packet Too Big missing or failing to reach sender.
- A/AAAA, actual socket IPv6, and route path documented cleanly.
- Server logs sending response bytes while client receives only part.
- Same client/route passes small packets and fails large packets past a size threshold.
- Overlay/IPsec overhead and effective PMTU/MSS measured rather than inferred from interface MTU.

**Hypothesis table:**

| H | Prediction | Descriptive Verdict |
| --- | --- | --- |
| H-DNS: NXDOMAIN | Cannot pick IP, no TCP | `REJECTED_IN_SCOPE` for flows that finished TLS |
| H-TLS-CA: missing root | Validation fails pre-app | `REJECTED_IN_SCOPE` if handshakes verified and small GET returns 200 |
| H-MTU: PMTU blackhole | Large-flight drops / PMTUD PTB fault | `SUPPORTED` with bidirectional captures and size threshold |
| H-App: body size limit | HTTP 413/4xx or server log reject | `NOT VERIFIED` lacking app logs/response source |

**Conclusion:** PMTUD leads, yet **never mark CONFIRMED** before checking ICMP, capture completeness, and controlled size tests. Never shrink MTU network-wide or disable IPv6 from one large curl timeout.

### 11.3. Scenario C — One Backend Returns 503; Overall Rate Looks Low

**Symptom:** Global user-facing error rate is 0.8%, yet backend group B in AZ-B has 18% failed attempts. Gateway retries B→A give final success on many calls.

**Evidence:**

- Gateway per-target attempts/5xx in exact window, response origin, and selected Pod UID/revision.
- Backend B app logs and DB pool/queue saturation.
- Retry amplification and client p99, not just final HTTP 200.
- Pod revisions/zones to isolate confounders.
- Separate health endpoints not representing business methods.

**Refuted hypotheses:** "All backends failing" fails if A/C succeed on the same route/time. "DNS NXDOMAIN explains HTTP 503" fails for calls reaching the gateway and routing to B. "B fails due to AZ networking" stays **neither refuted nor proven** without sufficient app/DB pool and route telemetry.

**Conclusion:** Report group B separately—never let a 0.8% global average bury a critical cohort. If caused by DB pools, fix app/dependencies via the owner instead of altering WAN/firewalls.

### 11.4. Key Contrasts Across the Three Reports

| Aspect | VPN Failover | IPv6 PMTU | Backend 503 |
| --- | --- | --- | --- |
| Measurement unit | Connections C1/C2 + app streams | TCP packets / HTTP requests | Upstream attempts + logical calls |
| Primary vantage | Gateway/conntrack/route/PCAP | Client/server/tunnel captures | LB/Envoy/app/DB traces |
| Falsifying prediction | B fully down vs. C2 PASS | DNS fail vs. established TCP | All backends down vs. per-target passes |
| Recovery criterion | New + existing + policy | Payload-size / family / PMTU | User SLO + B target health |
| "Trial-fix" risk | Route asymmetry / state loss | MTU side effects, ICMP policy | Retry storms/load, unsafe restarts |

## 12. Copyable Report Template for a New Incident

This is a **Markdown skeleton**, not a filled report. Replace every placeholder with real evidence or mark `UNKNOWN`. Never drop raw timestamps, filters, or metric origins when summarizing.

~~~~markdown
# Incident [INC-ID] — [short symptom, no premature root-cause claim]

**Status:** INVESTIGATING / MITIGATED / VERIFIED_IN_SCOPE / CLOSED  
**Severity/impact:** [per organization definition, quantified]  
**Start estimate:** [ISO 8601 UTC, uncertainty]  
**Detected at:** [ISO 8601 UTC]  
**Stable recovery at:** [ISO 8601 UTC or NOT VERIFIED]  
**Owner(s):** [functional team, incident commander, change owner]  
**Prepared/reviewed:** [approver, revision, date]

## 1. Executive summary
[2-5 sentences: when, who/where, symptom, mitigation, current confidence.]

## 2. Impact and exact scope
- Logical requests failed / total: [N / D; window; reporter]
- Upstream attempts failed / total: [N / D; window; reporter]
- Affected / unaffected cohorts: [backend, AZ, client source/egress IP,
  destination IP, IPv4/IPv6 per leg, SNI/route/protocol]
- Latency/p95/p99 / retries: [before/during/after, unit]
- Unknown scope and data quality: [sampling, gaps, skew]

## 3. Architecture and flow
[Client -> DNS -> NAT/proxy -> CDN/LB -> backend -> dependency]
[For each leg: source IP:port, destination IP:port, protocol/family,
 TLS termination and return path.]

## 4. Timeline (UTC)
| UTC event time | Event | Evidence ID | Confidence/clock caveat |
| --- | --- | --- | --- |
| [T0] | First known symptom | [E-...] | [uncertainty] |
| [T1] | Alert detected | [E-...] | [...] |
| [T2] | First safe experiment | [E-...] | [...] |
| [T3] | Approved mitigation | [change ref] | [...] |
| [T4] | Stable recovery | [metric ref] | [...] |

## 5. Observations and evidence
| E-ID | Observer | Window/filters | Observation | Sampling/limits | Link |
| --- | --- | --- | --- | --- | --- |
| E-001 | [client/edge/etc] | [...] | [...] | [...] | [RBAC link] |

## 6. Hypotheses and falsification
| H-ID | Falsifiable prediction | Test/evidence | Status | Scope/limitations |
| --- | --- | --- | --- | --- |
| H1 | [...] | [...] | REJECTED_IN_SCOPE | [...] |
| H2 | [...] | [...] | SUPPORTED | [...] |
| H3 | [...] | [...] | NOT_TESTED | [...] |

## 7. Root cause, trigger and contributors
- Direct mechanism: [CONFIRMED/SUPPORTED/UNKNOWN, evidence]
- Trigger and change correlation: [what was deployed and why causal]
- Contributing factors: [policy, monitoring, retries, architecture]
- What is *not* proven: [...]

## 8. Change, containment and rollback
| Time | Change ID | Owner/approval | Scope | Before/after revision | Result |
| --- | --- | --- | --- | --- | --- |
| [...] | [...] | [...] | [...] | [...] | [...] |
Rollback / abort criteria: [...]

## 9. Validation
- Canary and same-path proof: [FQDN/IP/SNI/source/family/method]
- Affected cohort recovery: [failed/total, time, comparison baseline]
- Global regressions: [other regions, protocols, NAT/return path]
- Session continuity when relevant: [old vs new]
- Monitoring window and limitations: [...]

## 10. Follow-up
| Item | Owner | Priority/due | Evidence of completion |
| --- | --- | --- | --- |
| [...] | [...] | [...] | [...] |

## 11. Restricted evidence and review
[Redaction, access/retention, reviewer, doc revision.]
~~~~

### 12.1. Using the Template Without Fabricating Conclusions

- When `Start estimate` is unknown, state the range `[last-known-good, first-known-bad]`; **never pick** the deploy timestamp arbitrarily as failure onset.
- When `Root cause` is still a hypothesis, mark `SUPPORTED` with the next test rather than `CONFIRMED`.
- When a cohort has zero traffic, write `N/A (0 denominator)` rather than "0% errors."
- When rollback restores service without fixing the underlying flaw, mark `MITIGATED` and open a follow-up.
- When reverse-side captures are absent, mark `NOT VERIFIED` for return routing.
- When lacking PCAP permissions, request evidence from the owner; never escalate unauthorized access or write "packet never existed."
- Update timelines with new evidence IDs while preserving revision/audit history rather than silently rewriting history.

### 12.2. Five-Minute Shift-Handover Version

While an incident stays active, send a concise summary:

~~~text
STATUS / SEVERITY:
WHAT: exact client symptom and error phase
WHEN: first known error + UTC timestamp quality
WHERE: affected source/dest/region/family/backend
HOW MANY: failed/total + unit/window + confidence
TOP EVIDENCE: E-IDs and one-line observations
TOP HYPOTHESES: H-IDs with status
MITIGATION: change/owner/approval/abort/rollback
NEXT SAFE MEASURE: who/what/when
UNKNOWN: explicit gaps and risks
~~~

Once stable, expand into the full template. **Urgency of communication** never justifies sacrificing honesty about confidence or scope.

## 13. Practice Exercises with Guided Answers

### Exercise A — Rewriting "Flaky Network"

**Prompt:** A ticket states "Network broke at 10am, DNS normal, reboot fixed it." List what is required before finalizing the report.

**Answer:** Exact FQDN/source/dest/port, client error class, UTC/timezone timestamps, affected cohort, failed/total requests, DNS query/logs and actual socket IP, reboot change ID, and before/after metrics. Current facts cannot establish root cause. Mark `OBSERVED` for the reboot and error drop if metrics exist, `NOT VERIFIED` for DNS/root cause.

### Exercise B — Timezone Offset

**Prompt:** Client logs `17:02:05.120+07:00`; edge logs `10:02:05.118Z`. Are they 7 hours apart?

**Answer:** No. Client equals `10:02:05.120Z`, differing by 2 ms in logged timestamps. Without verifying NTP/clock offsets, do not claim 2 ms represents network latency.

### Exercise C — First Observed Is Not True Start

**Prompt:** Alert fires 10:05, earliest stored error is 10:02, logs before 10:00 are missing. When did the incident begin?

**Answer:** We only know **first known symptom at 10:02**; true onset could be earlier. Record `start estimate` with log-retention limits, and never treat 10:05 as onset merely because the alert fired then.

### Exercise D — Counter Reset

**Prompt:** Gateway TLS error counter before restart was 900, and 12 post-restart. On-call writes errors fell by 888. Accurate?

**Answer:** False due to counter reset; compute windowed rates/deltas respecting resets, matching reporters, and denominators, plus client outcomes. Absolute counts post-restart cannot be subtracted directly from pre-restart counts.

### Exercise E — 503 with No App Request Logs

**Prompt:** Client sees 503; backend app logs lack R-42. Is it proven the backend wasn't called?

**Answer:** Not yet. Verify logs aren't sampled, check Pod ID/namespace/time, confirm request ID propagation, and rule out ingest lag. Proxy flags like `no healthy upstream`/circuit breaker support pre-handler failure, yet state conclusions with limits.

### Exercise F — Retried Requests

**Prompt:** 100 logical requests trigger 125 upstream attempts, 20 failed attempts, and 3 final failed calls. What do you report?

**Answer:** User-facing failure rate `3/100 = 3%`, upstream failed attempt rate `20/125 = 16%`, retry amplification `125/100 = 1.25×`. Never report "16% of users failed."

### Exercise G — Zero Samples

**Prompt:** After draining origin `.21`, errors read `0/0`. Can you write "`.21` 0% errors, fixed"?

**Answer:** No; `0/0 = N/A`. Draining is a mitigation removing traffic, not validating `.21`. Report `MITIGATED`; restore canary/live traffic to `.21` with chain checks before confirming remediation.

### Exercise H — Scoped DNS Refutation

**Prompt:** 24 failed HTTP requests all resolved valid IPs and established TCP to the edge. Can you write "global DNS is error-free"?

**Answer:** No. Only `REJECTED_IN_SCOPE` for "these 24 calls failed to resolve an IP"; other resolvers, times, split DNS, or DNS64 remain untested.

### Exercise I — Traceroute and Firewalls

**Prompt:** Traceroute drops hop 3 and times out. Operator writes "FW3 definitely drops app traffic." Right?

**Answer:** No. ICMP filtering, ECMP, asymmetric returns, or quiet intermediate hops occur normally. Check TCP/443 flow logs, firewall rule hits, pre/post captures, and return paths to confirm drops.

### Exercise J — Chain Trust and HTTP 502

**Prompt:** Client→edge TLS succeeds and edge returns HTTP 502. Operator rules out TLS across all hypotheses. Correct?

**Answer:** No. Edge→origin is an independent TLS leg; broken origin chains/SNI/mTLS cause proxies to return 502. Reports must map TLS termination boundaries and upstream errors.

### Exercise K — "Command Succeeded" Evidence

**Prompt:** OpenSSL `s_client` prints `CONNECTED`; Java still throws hostname mismatch. Can you refute the TLS/SNI hypothesis?

**Answer:** No. Include `-servername`, `-verify_hostname`, `-verify_return_error`, and the relevant CA bundle; `CONNECTED` mostly means TCP connected, not certificate identity acceptance.

### Exercise L — Before/After Rates

**Prompt:** Pre-fix 74 failed/400 attempts, post-fix 1/600 attempts on the same target. What are the rates?

**Answer:** Before `18.5%`, after `0.167%`. Confirming remediation still requires matching SNI/trust policy, live target traffic, complete logging, baselines, regression checks, and unconfounded changes.

### Exercise M — Route Converged While Old SSH Resets

**Prompt:** BGP backup and new HTTPS probes PASS, yet existing SSH sessions reset. What do you report?

**Answer:** `new-flow recovery PASS; existing-session continuity FAIL`. Check NAT/conntrack/state sync, 5-tuples, and return routes; never claim zero downtime merely because BGP backup is UP.

### Exercise N — Untestable Hypothesis

**Prompt:** No cloud return-side logs exist from a VPN incident. What status fits the asymmetric-return hypothesis?

**Answer:** `NOT_TESTED`/`INCONCLUSIVE`, logging missing FIB/flow logs and the owner needed to provide them—never marking `REJECTED` or `CONFIRMED`.

### Exercise O — Deploy Correlation vs. Causality

**Prompt:** Deploy r43 happened at 10:00; incident began at 10:02. Did the deploy definitely cause it?

**Answer:** Not yet. Check change diffs, traffic/cert/route behaviors, and controlled fixes/rollbacks. Concurrent upstream cert rotations, traffic spikes, or CDN reroutes must be separated. Temporal correlation ≠ causality.

### Exercise P — Mitigation Worked, Fault Source Unknown

**Prompt:** Rollback cut 502s, yet nobody knows whether it reverted a CA, DNS route, or TCP timeout. Can we mark `CONFIRMED ROOT CAUSE`?

**Answer:** No. Mark `MITIGATED` and `SUPPORTED` for candidate hypotheses, list every variable reverted, and isolate mechanisms in lab/canary while checking affected cohorts.

### Exercise Q — Two Simultaneous Failures

**Prompt:** One mobile IPv6-only cohort hits PMTU stalls while an IPv4 group gets proxy 503s from overload. Combine into one root cause?

**Answer:** No when signatures and hops differ. Track two H/causal chains with separate cohorts and denominators under the same incident umbrella—never lump everything under "IPv6 network issue."

### Exercise R — gRPC Errors Inside HTTP 200

**Prompt:** Gateway logs HTTP/2 status 200 while RPC returns `grpc-status=UNAVAILABLE`. Success or failure?

**Answer:** Failure for that gRPC operation. Report both HTTP transport status and gRPC app status, stream ID, and deadlines rather than defaulting to HTTP 200 = user success.

### Exercise S — Packet Capture Shows Nothing

**Prompt:** PCAP on host eth0 sees no SYN, so on-call says the client never sent it. Proven?

**Answer:** No. Wrong namespace/interface, outer VPN encapsulation, NAT tuple changes, bad filters, or capture drops can hide packets. Verify tap points, source captures, and client sockets.

### Exercise T — Long Sessions and Failover Validation

**Prompt:** New WebSockets connect post-reroute while pre-failover WebSockets lost sessions. Close under "all sessions preserved"?

**Answer:** No. Report new connections PASS, existing sessions FAIL; if contracts only require app reconnects, document app recovery separately with message loss/dedup checks. Never conflate the two criteria.

### Exercise U — Evidence Register and Secrets

**Prompt:** Someone attaches raw `jcmd VM.system_properties` holding keystore passwords plus a full PCAP to a public ticket to prove root cause. Appropriate?

**Answer:** No. Redact, store raw artifacts under RBAC/retention, and cite only evidence IDs plus necessary metadata (hashes, timestamps, scope). Never leak keys, secrets, or credentials.

### Exercise V — Backend "200" Arrives After Deadline

**Prompt:** Backend logs 200 at 10:02:06; client timed out at 10:02:05. Record user success?

**Answer:** No, not from backend 200. Check client final status, trace correlation, and clock skew. Backend finishing post-deadline is plausible without proving the client got a response.

### Exercise W — Hypothesis by AZ

**Prompt:** All failed calls sit in AZ-B, which uniquely runs revision r43. Can you rule out software bugs and confirm AZ networking broke?

**Answer:** No. Region/zone and revision are confounded; inspect per-revision/per-zone app logs, routes, DB dependencies, and canaries. Keep `SUPPORTED` until isolating evidence separates them.

### Exercise X — Writing a Polished Conclusion

**Prompt:** Rewrite "Fixed the network, all good" after fixing origin `.21`'s certificate chain.

**Illustrative answer:** "On `edge-east→origin .21` with SNI `api.example.test`, TLS path validation failed because the server omitted intermediate I (E-003/E-009). PKI owner deployed the approved chain at 10:08:03Z (C-07). Across 10:09–10:29Z, that target handled 600 TLS attempts with one verify failure vs. 74/400 pre-fix; client 502s/p99 returned to baseline (E-006/E-016). Out-of-scope edges remain unverified, and root-cause analysis of the cert packaging pipeline stays open."

## 14. Report Completion Checklist

1. Does the title state the **symptom** rather than assuming an unproven root cause?
2. Are incident ID, severity/status, owner, author/reviewer, timezone, and revisions listed?
3. Does the one-paragraph summary cover what/when/who/impact/action/current confidence?
4. Are client source, destination FQDN/IP:port, protocol, method, and SNI/Host cleanly specified?
5. Are proxy/LB/NAT/mesh hops and TLS/TCP termination boundaries mapped?
6. Do metrics separate user-facing logical requests from upstream attempts?
7. Are numerators, denominators, windows, observers, and sampling explicit for every percentage?
8. Is no-traffic marked `0/0=N/A` instead of "0% errors"?
9. Are data stratified by backend instance/revision, region/AZ, post-NAT source IP, destination IP, and per-leg IPv4/IPv6?
10. Are baseline, incident, mitigation, and stable recovery windows all included?
11. Is T0 treated as first known symptom rather than assumed true onset?
12. Does the timeline use UTC/ISO 8601 while preserving raw timestamps/timezones?
13. Are clock skew/NTP, resolution, ingest lag, and ordering uncertainties noted where relevant?
14. Are detection, triage, experiments, approvals, config effective time, canary, and stable recovery marked?
15. Does every claim cite an **E-ID** with observer, filter, and window?
16. Does the evidence register list artifact sources, limits, access controls, and retention?
17. Did you distinguish true drops from wrong taps, bad filters, NAT, ECMP, or PCAP loss?
18. Did you correlate DNS A/AAAA with actual socket IPs rather than post-incident `dig` alone?
19. Did you separate FIB route lookups from real forward/return packet flow?
20. Did you verify TLS SNI/CA/cert paths/hostnames without disabling verification?
21. Do HTTP 502/503/504 findings include response sources, proxy flags, and backend app evidence?
22. Do H-IDs list predictions, falsifying tests, thresholds, statuses, and scopes?
23. Are `REJECTED_IN_SCOPE` verdicts strictly bounded by evidence instead of overgeneralized?
24. Are `NOT_TESTED/INCONCLUSIVE` items given owners and next checks instead of dropped?
25. Did you separate direct mechanisms, triggering changes, contributing factors, and preventive gaps?
26. Are mitigation and permanent remediation separated with per-stage results?
27. Does every change record ID, approver, exact scope, before/after version, outcome, and rollback?
28. Were acceptance and abort gates defined **pre-change**?
29. Did validation test the exact **affected cohort** plus regression cohorts?
30. Were new connections and existing-session continuity evaluated where route/HA/NAT/LB changed?
31. Were p95/p99, retries, throughput, and business SLOs checked as appropriate?
32. Did you verify errors didn't simply drop due to drained targets, falling traffic, or sampling lag?
33. Do follow-up action items include owners and done criteria without invented deadlines?
34. Were IPs/tokens/keys/PCAPs redacted under RBAC/retention policies?
35. Can an independent reader immediately see **what is proven, what is refuted, and what remains unknown**?

## Key Takeaways

**A strong incident report is an auditable engineering argument, not a log of actions.** Every claim needs direct observations, sources, timestamps, scope, and caveats; every hypothesis needs falsifiable predictions and clear retention/rejection reasoning within tested bounds. Timelines must separate event time, ingest time, clock skew, earliest known symptom, and stable recovery. Remediation claims stand only when **the originally failing cohort** is re-measured with honest numerators/denominators, intact return paths, and enforced security policies—never from a single passing `curl`. Where evidence lacks, mark `NOT VERIFIED` with an owner; where fixes deploy, document changes, canaries, aborts, and rollbacks. The goal is enabling **evidence-driven decisions**, cutting recurrence, and preventing guesswork-induced outages.
