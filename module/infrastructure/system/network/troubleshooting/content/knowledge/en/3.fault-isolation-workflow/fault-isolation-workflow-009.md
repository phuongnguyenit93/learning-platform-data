# Defining Escalation Criteria and Required Handover Information

## Learning Objectives

After this lesson, learners will be able to:

- Recognize when to **continue investigating**, **consult another team**, **transfer technical ownership**, or **escalate incident coordination**.
- Select the receiving team based on **impact scope, isolated fault point, and evidence**, avoiding blame by guesswork.
- Assemble a handover package covering source, destination, protocol/port, timestamps, impact, tests, raw data, hypotheses, and next actions.
- Use timezone-aware timestamps, correlation IDs, and vantage points so the receiving team can cross-check DNS, routing, firewall/NAT, TCP, TLS, HTTP, and application logs.
- Confirm that a person/team has **accepted tracking responsibility** to prevent tickets from bouncing or stalling while an incident is ongoing.

This lesson belongs to the **Fault Isolation Workflow** chapter in the **NETWORK_TROUBLESHOOTING** module. The module focuses on resolving network incidents from understanding symptoms and impact scope to inspecting DNS, IP, routing, TCP, TLS, and HTTP using measurements, packet analysis, and logs to find causes. When a problem crosses one team’s boundary, handover quality determines whether the next team continues from existing evidence or starts over from scratch.

## 1. Distinguishing Technical Handoff from Incident Escalation

The three actions below serve different goals; in practice they may occur together.

| Action | When to use | Desired outcome |
| --- | --- | --- |
| **Consult** | Need visibility into firewall, DNS, or backend logs while current team keeps coordinating. | Partner team supplies data/insights; current owner keeps tracking. |
| **Transfer** | Evidence shows the next investigative branch belongs to another team’s system, needing their permissions or action. | Receiving team confirms scope and owns the next technical step. |
| **Escalate** | Wide impact, multiple services failing, security/safety risk, exceeded time/capability, or lack of coordination. | Activates on-call leads, incident commander, or organizational severity mechanisms. |

**Transferring does not mean concluding that team caused the fault.** A team may own the next measurement point without being the root cause. For example, HTTPS timeouts do not prove a firewall is blocking; the network team may be asked to verify paths and NAT logs while the application team monitors user impact.

Likewise, incident escalation is decided by **impact and controllability**; do not wait for full technical root cause if the system is suffering severe disruption.

### Consistent Terminology

- **Current owner:** the primary contact responsible for maintaining momentum, posting incident updates, and engaging the right teams.
- **Receiving owner:** the contact accepting a concrete investigation/intervention step after acknowledgment.
- **Incident commander / coordinator:** coordination role when multiple teams act together; not necessarily the person fixing the fault directly.
- **Handoff:** transferring context, evidence, ongoing work, and accountability—distinct from merely changing a ticket’s status.
- **Sev/Priority:** severity classification per organizational policy; never invent response SLAs or standard severity levels when the organization lacks an applicable policy.

## 2. When Should You Transfer or Escalate?

There is no universal time threshold for every organization. Follow your unit’s SLA/SLO, on-call roster, and incident procedures; if unspecified, decide based on **impact, urgency, and ability to execute the next step**.

### 2.1. Action Conditions

| Observed condition | Appropriate action | Rationale |
| --- | --- | --- |
| Fault affects many users, entire network zone, or critical service; rapidly worsening. | Escalate immediately per procedure; isolate layers in parallel. | Cuts time to recovery and prevents one person from handling multi-domain outages alone. |
| Severe outage risk, security risk, or risky production change. | Engage on-call leads and authorized teams; if security incident suspected, use security incident channel. | Ensures impact coordination and action controls. |
| Evidence points to a failing layer needing logs/captures/access managed by another team. | Consult or transfer to the team owning the next measurement point. | Current team cannot prove/disprove the hypothesis from its vantage point. |
| Conflicting results across points; failing layer still unclear. | Keep one owner; hold a joint triage session across involved teams. | Sequential ticket forwarding loses context, repeats tests, and creates ping-pong loops. |
| Investigation time budget exhausted or beyond tool expertise/access rights. | Notify lead, hand over to appropriate specialist with everything already tried. | Prevents incidents from stalling on missing permissions or missed response windows. |
| Trail leads to an ISP, managed DNS, CDN, or external SaaS provider. | Open vendor case via service management team; keep an internal owner tracking. | Providers require flow parameters, timestamps, and measurements from both sides. |
| Service recovered without root cause or recurrence risk remains. | Hand over to post-incident review owner per procedure. | Separates service restoration from completing root-cause analysis. |

**Priority rule:** when impact is severe, never delay coordination just because the responsible team is not yet pinpointed. Assign one owner for updates; technical teams can isolate in parallel.

### 2.2. Decision Questions Before Transferring

Before transferring a ticket, answer in order:

1. **Who is affected?** One host, one subnet/VPN, one pod cluster, one region, or all users? Which critical services stopped?
2. **Which failing step is already proven?** Name resolution, route selection, TCP handshake, TLS handshake/cert validation, or after server HTTP reply?
3. **What data exists and what is missing?** Do we have actual connected IP, 5-tuple, logs, request IDs, and exact timestamps?
4. **Who owns the next measurement/action point?** E.g., DNS resolver, VPN gateway, firewall/NAT, load balancer, reverse proxy, application, or vendor.
5. **Do we need full ownership transfer or just assistance?** When multiple hypotheses are equally plausible, joint collaboration beats wholesale transfer.
6. **Does the receiving team know the concrete task and have they accepted it?** If not, the tracking owner stays assigned until acknowledged or reassigned by an incident commander.

An answer like “looks like network” satisfies neither question 2 nor 4. An actionable description is: “From VPN A to `203.0.113.20:443/TCP`, client repeats SYN with no SYN-ACK seen; need egress team to check NAT and gateway captures during the same time window.”

## 3. Routing Ownership Based on Layered Evidence

The table below suggests **which team to engage first to gather the next piece of evidence**, not a claim that the fault belongs to that team.

| Symptom or evidence | Team to engage first | Specific investigative request | Conclusion not yet permissible |
| --- | --- | --- | --- |
| Resolver returns `SERVFAIL`, DNS timeout, or internal resolver differs from control. | DNS/resolver admins; plus network team if queries do not reach DNS. | Check query logs, upstreams, forwarding, DNSSEC, cache, resolver health, and timestamps. | “DNS record is wrong” from a single `SERVFAIL`. |
| `NXDOMAIN` for a name that should exist. | DNS zone owner, domain-managing app team, or DNS ops depending on source of truth. | Confirm exact FQDN, authoritative response, zone/delegation, TTL, and record changes. | “Public DNS is down” when client may use split-horizon. |
| Host lacks route; wrong VRF/interface; fails to reach first gateway. | Endpoint/host team or corresponding routing/VPN team. | Compare route table, source IP, interface, VRF/network namespace, tunnel/neighbor state. | “Core network is broken” before confirming host chose the right path. |
| DNS succeeds, SYN repeats, no SYN-ACK seen at source. | Network/egress, firewall/NAT, LB, or destination team along exact path. | Correlate flows across vantage points, ACLs, NAT translation, target logs, return path. | “Firewall is blocking” based solely on client timeouts. |
| Immediate TCP RST or connection closed. | Owner of IP/port, LB/proxy, firewall, and listening service depending on RST origin. | Identify actual RST sender, listening socket, policy, backend health. | “Application actively refused” when middleboxes can also emit RST. |
| TCP connects, TLS reports hostname mismatch, untrusted chain, or expired cert. | Owner of TLS termination, certificates, ingress/LB, or PKI. | Check SNI, actual cert served, SAN, CA chain, system clock, and TLS config. | “Network path is blocked” when handshake already reached TLS. |
| TLS completes; HTTP returns `502`/`503`/`504`. | Gateway/LB team and involved app/upstream team. | Correlate request ID, upstream address, connect/read timeouts, health, backend logs/metrics. | “Whole network is down” just from 5xx codes. |
| Only one subnet, ISP, or VPN fails; same service works from another source. | Owner of source network, VPN, egress, split-horizon DNS, or source policy. | Compare actual target IP, resolver, route, NAT/ACL, IPv4/IPv6 family, proxy. | “Server is 100% healthy” because control source works. |
| Endpoint fails on only one path or operation; TCP/TLS stable. | App/API, database, or post-gateway backend team. | Analyze method/path, dependencies, auth, trace/request IDs, latency. | “Zero network issues” if an upstream can still time out. |
| Alerts for attacks, leaks, anomalous traffic, or security policy blocks. | Security/SOC per security incident workflow; coordinate with network/service owners. | Inspect alerts/policies and logs under proper authorization. | “Remove block to test” without risk assessment and authority. |

**Example of evidence limits:** successful `ping` proves only ICMP exchange at test time, not TCP/443, TLS, or app health. `traceroute` stopping at a hop does not prove packet loss there: routers may rate-limit TTL-expired replies. `Test-NetConnection -Port 443` succeeding verifies only a TCP connection attempt, not certificates or HTTP.

### When the Failing Layer Is Still Unclear

Do not force a pick of one single team. Spin up a brief working session with a **clear coordination lead** and owners for each observation point:

```text
Client/app -> DNS -> host route/VPN -> firewall/NAT -> VIP/LB
          -> TLS termination -> reverse proxy -> backend/app
```

For example, endpoint team checks source IP and route; network team grabs egress captures; LB team checks listeners/backends; app team traces request IDs. Only once an evidenced divergence is found does technical focus shift to that branch. Partner teams can join concurrently if severity demands it.

## 4. Minimum Information Package for Immediate Handover

A good handover package answers **what is happening, where, when, what was checked, and what the receiver needs to do**. Never forward just an error screenshot or “please check network.”

### 4.1. Required Fields in a Handover Package

| Data group | What to record | Example |
| --- | --- | --- |
| **Incident ID and status** | Incident/ticket ID; current owner; policy-defined impact level; detection time. | `INC-20261208-027`; investigating; 09:41 UTC+07. |
| **Actual impact** | User/customer count, affected sites/subnets/regions, frequency, constant vs intermittent, recent changes if known. | 18/20 attempts fail from VPN A; office source passes at same time. |
| **Source** | Host/app/pod, source IP, interface, subnet/VLAN, VPN/proxy, region, and where test ran. | `vpn-client-07`, `10.20.8.17`, VPN A, egress NAT unverified. |
| **Destination** | FQDN/URL, resolved IP and **actual connected IP**, port, IP family, VIP/LB/backend if evidenced. | `api.example.com` → `203.0.113.20:443` on failing run. |
| **Protocol and flow** | TCP/UDP/ICMP; observed source/dest ports; direction, pre/post-NAT 5-tuple at observation points. | `10.20.8.17:51842 -> 203.0.113.20:443 TCP` at client. |
| **Timestamps** | Start/end and every reproduction, with date, timezone/UTC offset, clock skew if known. | `2026-12-08T09:42:17+07:00` = `02:42:17Z`. |
| **Technical symptom** | Expected vs actual outcome, verbatim redacted error message; failing DNS/TCP/TLS/HTTP stage. | TCP connect timeout after 3 s; no HTTP status. |
| **Tests and evidence** | Commands/tools, version if relevant, flags, pass/fail counts, controls, logs/captures, and vantage point. | Client capture shows repeated SYNs, no SYN-ACK; gateway logs missing. |
| **Hypotheses and confidence** | Proven findings; current hypothesis; what is not yet ruled out. | Signs of failure on path to target IP; drop hop unidentified. |
| **Next action** | Requested team, specific task, scope/deadline per workflow, assignee, and update channel. | Egress team to check NAT mapping and gateway capture for exact 5-tuple/time. |
| **Changes and rollback** | What was edited, when, who approved, current state, whether rollback/mitigation exists. | No config changes; no rollback needed. |

`api.example.com` and `203.0.113.0/24` in the examples are documentation data; use real authorized names/addresses in practice.

### 4.2. Distinguish Facts, Hypotheses, and Gaps Precisely

Separate three statement types so the receiving team never mistakes speculation for measurements:

- **Observed:** “Client sent 3 SYNs in capture from `09:42:17` to `09:42:20+07:00`; no SYN-ACK seen at this capture point.”
- **Inference/hypothesis:** “Possible packet loss outbound or on return, ACL, NAT, or unresponsive target.”
- **Unverified:** “No captures yet at egress and firewall; post-NAT IP/port unknown.”

**Not seeing a packet at one measurement point** does not pinpoint where the packet vanished. On handover, always tie evidence to interface, network namespace, capture window, filter, and observation direction.

### 4.3. Attach Reusable Evidence

A typical evidence bundle includes:

1. **Commands and short outputs**: `dig`/`Resolve-DnsName`, `ip route get`/`Test-NetConnection`, `curl`; record timestamp, host, flags, and exit code.
2. **Logs/correlation IDs**: request ID, trace ID, error codes, firewall/NAT, proxy/LB, and backend logs in the same time window.
3. **Bounded packet captures**: filter by host/port/protocol, packet count or duration, interface name; if attaching PCAPs, apply storage access controls.
4. **Control comparisons**: passing and failing runs from the same or equivalent source; note any test condition differences explicitly.
5. **Timeline and recent changes**: deploys, DNS updates, VPN/ACL policies, upstream incidents; treat as linked only with time/impact evidence.

Never attach tokens, cookies, passwords, auth headers, user data, or unnecessary payloads. `curl -v` and PCAPs may contain sensitive data; filter/redact before sharing and store files with appropriate access controls. When sharing with external vendors, provide only what is necessary and authorized.

## 5. Clear-Accountability Handover Process

### Step 1 — Prioritize by Impact

Record affected user/business-flow counts, start time, critical services, load-amplification risk, and available workarounds. Follow organizational priority rules; if severe risk or rapid deterioration exists, trigger on-call/coordination channels immediately even if cause is unknown.

### Step 2 — Isolate Far Enough to Specify the Next Measurement

Use existing evidence to state the failing layer and limits:

- DNS: queried name, resolver, record type, response, timestamp.
- Routing/IP: source and target IP, interface/route, segment/VPN, test point.
- TCP/UDP: per-capture flow, SYN/SYN-ACK/RST or datagrams, firewall/NAT if any.
- TLS: whether TCP succeeded, SNI/hostname, cert/alert, terminating server.
- HTTP: status, method/path, request ID, upstream/backend, and latency.

If evidence cannot yet pinpoint a layer, label it “unisolated” and request targeted data collection rather than guessing a cause.

### Step 3 — Pick the Receiving Team with a Concrete Action Request

Phrase requests as measurable tasks with concrete outputs:

> Request egress team inspect TCP flow from `10.20.8.17:51842` to `203.0.113.20:443` between `2026-12-08T02:42:17Z`–`02:42:25Z`; provide NAT translation, ACL decision, and pre/post-gateway captures if available. Client sees repeated SYNs without SYN-ACK.

Asking to “check the network” lacks a target and invites round-trip delays. When two teams are needed, specify which question each team answers and who synthesizes results.

### Step 4 — Send Evidence, Transition State, and Request Acknowledgment

Handovers should live in the unified ticket/incident channel, linking authorized logs/traces and naming a concrete recipient. The sender must:

- Confirm **the receiving team/person accepted**, can access the data, and understands the next action.
- Record **handover time**, current status, and next update checkpoint per policy.
- Transfer primary ownership only when the receiving team agrees or the coordinator assigns it. If nobody has accepted yet, keep the current tracking owner and escalate per procedure; never leave a ticket unowned.
- For urgent incidents, use the on-call bridge alongside the ticket so teams act and update a single source of truth.

When responsibilities overlap, keeping incident ownership with on-call triage while assigning specific technical tasks prevents tickets from bouncing with zero user updates.

### Step 5 — Track, Receive Findings, Close the Loop

The receiving team replies with measurement data, timestamps, observation points, and answers to the assigned task. The coordinator synthesizes:

1. Which hypotheses did the new measurements support/refute?
2. Has service impact or status changed?
3. Is another team or escalation needed?
4. Have the ticket/timeline and stakeholder updates been posted per procedure?
5. If mitigated, has recovery been re-verified from the **user perspective** with a root-cause follow-up plan?

**Close an incident only** under agreed operational criteria: live observations confirm service recovery, the responsible owner approves, and remaining follow-ups are handed off. Never treat “ticket transferred” or “rule edited” as proof the fault is gone.

## 6. Commands Supporting Handover Package Creation (Linux and Windows)

The commands below are for **scoped observation and testing**; substitute authorized real targets. They do not determine fault ownership by themselves.

### 6.1. Linux: Time, DNS, Route, TCP/TLS/HTTP

```bash
date --iso-8601=seconds
ip -br addr
getent ahosts api.example.com
dig +time=2 +tries=1 api.example.com A
dig +time=2 +tries=1 api.example.com AAAA
ip route get 203.0.113.20
```

Save execution timestamps and real IPs so the receiving team can repeat tests. `ip route get` shows kernel-intended route/source address; it does **not** confirm firewall passage or post-NAT IP.

```bash
date --iso-8601=seconds
curl -sS -o /dev/null --connect-timeout 3 --max-time 10 \
  -w 'remote_ip=%{remote_ip} local_ip=%{local_ip} local_port=%{local_port} http_code=%{http_code} connect_s=%{time_connect} tls_total_s=%{time_appconnect} total_s=%{time_total}\n' \
  https://api.example.com/health
```

Save **exit code and error message** alongside timing stats. `time_connect` measures until TCP connect completes; `time_appconnect` is cumulative time until TLS completes, not standalone TLS handshake duration. `http_code=000` on connection errors is **not** a server-returned HTTP code. If `curl` uses a proxy, `remote_ip` may be the proxy IP; check and record proxy/`NO_PROXY` settings before interpreting.

To inspect sockets or take a bounded capture:

```bash
sudo ss -tnp
sudo tcpdump -i any -nn -tttt -c 40 'host 203.0.113.20 and tcp port 443'
```

`tcpdump -tttt` prints timestamps in the host’s timezone; state timezone and clock sync explicitly. Avoid dumping payloads or auth data when only IP/TCP flags and timestamps are needed. Some interfaces or offloading features can make host captures differ from wire traffic; note capture points and cross-check intermediary devices when needed.

### 6.2. Windows PowerShell: DNS and TCP

```powershell
Get-Date -Format o
Get-NetIPAddress
Resolve-DnsName api.example.com -Type A
Resolve-DnsName api.example.com -Type AAAA
Test-NetConnection api.example.com -Port 443 -InformationLevel Detailed
```

TCP test output does not confirm TLS/HTTP. When DNS returns multiple addresses, record the **actual destination** tested; do not assume all IPs behave identically. To inspect the path to an IP on Windows, `tracert 203.0.113.20` can be used within authorized bounds, though hops withholding ICMP replies do not prove where application packets drop.

When detailed TLS or HTTP logs are needed, prioritize client, reverse proxy/LB, and backend records linked by request ID rather than relying only on browser error strings.

## 7. Ready-to-Use Incident Handover Template

The template below fits directly into tickets or shift logs. Fields without evidence must be marked **“unverified”** rather than guessed. This is a **hypothetical example** using documentation IPs and does not reflect a real incident.

```yaml
incident_id: INC-20261208-027
title: "TCP connect timeout to API from VPN A"
state: "investigating"
priority: "assessed per organizational on-call policy"
reported_at: "2026-12-08T09:41:00+07:00"
current_owner: "systems on-call team"
impact:
  users: "VPN A user group, count being verified"
  symptom: "Intermittent HTTPS timeout"
  reproducibility: "6/10 attempts fail from VPN A; office source succeeds"
  business_effect: "Some API requests cannot be sent"
expected_result: "GET /health returns HTTP 200 within 2 seconds"
observed_result: "TCP connect timeout after 3 seconds; no HTTP response"
source:
  host: "vpn-client-07"
  ip_before_nat: "10.20.8.17"
  source_port_at_capture: 51842
  vpn_or_segment: "VPN A"
  proxy: "unverified"
  egress_nat_ip: "unverified"
destination:
  fqdn: "api.example.com"
  resolved_ip_at_reproduction: "203.0.113.20"
  connected_ip: "203.0.113.20"
  ip_family: "IPv4"
  transport: "TCP"
  destination_port: 443
time_window:
  first_observed: "2026-12-08T09:41:00+07:00"
  reproduced_from: "2026-12-08T09:42:17+07:00"
  reproduced_to: "2026-12-08T09:42:25+07:00"
  client_clock_sync: "unverified"
observations:
  - "DNS A returned 203.0.113.20 during test"
  - "Client sent multiple SYNs; no SYN-ACK seen at client"
  - "Office source succeeded during control window"
hypotheses:
  supported: "Difference by source or TCP connection path"
  unverified:
    - "Packet-drop location or return-path issue unknown"
    - "ACLs, NAT translation, and target listener not yet checked"
evidence:
  - "dig and curl outputs (sensitive data redacted)"
  - "Client PCAP filtered strictly to TCP/443; stored in incident repository"
  - "Per-attempt timestamps and flow addresses"
changes_made: "No configuration changes"
requested_team: "egress/firewall team"
requested_action: >-
  Correlate flow 10.20.8.17:51842 -> 203.0.113.20:443 TCP between
  2026-12-08T02:42:17Z and 02:42:25Z; verify NAT mapping, policy,
  and packets at gateway. Return timestamp, vantage point, policy
  decision, and SYN/SYN-ACK traces.
handoff_owner: "systems on-call team, awaiting egress team acknowledgment"
next_update: "per on-call schedule / incident bridge"
acceptance_status: "pending"
```

**How to read the template:** `acceptance_status: pending` means the requested team has not yet acknowledged acceptance; `current_owner` must keep tracking. Fields marked “unverified” show where data must still be collected. Never transfer ownership solely by tagging a team name in a ticket.

If the cause later shifts to DNS, TLS, or backend, **there is no need to create a new incident** just to change technical teams. Record the new finding milestone, new evidence, and ownership/task history to maintain one continuous timeline.

## 8. Sample Escalation Decisions and Short Handover Messages

### Scenario A — DNS Failure from One Network

**Observation:** Employees on VPN A querying `portal.example.com` via the internal resolver receive continuous `SERVFAIL` for 5 minutes; office sources using another resolver receive A records normally. No data yet separates upstream error, query policy, or VPN traffic failing to reach the resolver.

**Appropriate handover:** invite the DNS/resolver team to inspect queries, forwarding config, caches, and response codes by timestamp; have VPN/network check packets to the resolver if resolver logs show no queries. Keep one incident owner. Avoid concluding “wrong DNS record” because `SERVFAIL` does not equal `NXDOMAIN`.

### Scenario B — TCP Connects, TLS Hostname Mismatch

**Observation:** TCP/443 connects from multiple sources; TLS client reports `hostname mismatch`, returned certificate does not match the URL name. Timestamps, SNI, and certificate chain for failing sessions are captured.

**Appropriate handover:** owners of TLS termination/ingress and certificate management check listeners, SNI mappings, certs, and recent changes. Network team can still assist if intermediary devices need verification; do not open firewall rules when TCP handshakes already succeed and evidence lies in TLS name validation.

### Scenario C — HTTP 503 for Many Users

**Observation:** HTTP requests reach LB and TLS completes; gateway returns surging `503`s across multiple paths, with request IDs and backend health turning unhealthy. Critical service directly impacted.

**Appropriate handover:** **escalate coordination immediately per policy**, while assigning LB/ingress and application teams to inspect upstream health, backend logs, dependencies, and changes near onset time. Preserve request IDs/timeline; do not wait for root cause before opening the bridge.

### Short Handover Message for Tickets/Bridges

> **INC-20261208-027 | Requesting egress team support** — From `vpn-client-07 (10.20.8.17)`, accessing `api.example.com (203.0.113.20:443/TCP)` during `09:42:17–09:42:25 UTC+07` hit TCP connect timeouts. Client capture shows repeated SYNs with no SYN-ACK; office source succeeded in control test. No evidence yet on NAT/ACLs or packet-drop location. Please check flow, NAT translation, policy, and gateway capture; reply with timestamps/vantage points. Logs and PCAP are attached in the ticket under access control. On-call continues tracking the incident until ownership transfer is confirmed.

The message states only **observations, scope, needed task, and accountability**; it avoids blaming a firewall while evidence is still incomplete.

## 9. Common Handover Mistakes

| Ineffective practice | How to improve |
| --- | --- |
| Forwarding a ticket just because the error mentions “network.” | Provide evidence tying to DNS/routing/TCP/TLS/HTTP and request a measurement at a point the other team manages. |
| Sending “Cannot ping, please check server.” | Provide source, destination, ICMP type, timestamp, and actual TCP/443 or HTTP results; ping failure can reflect ICMP policy. |
| Attaching screenshots with no timestamp/timezone. | Record ISO 8601 with UTC offset, logging system, and request IDs. |
| Failing to distinguish DNS-returned IP from socket-connected IP. | Include FQDN, A/AAAA records, resolver, and actual remote IP of the failing session. |
| Omitting capture location and NAT/proxy context. | State interface, filter, direction, pre/post-NAT, and mappings if known; avoid treating 5-tuples from both sides as an unchanged flow. |
| Marking “transferred” before the receiving team acknowledges. | Retain current owner, request acknowledgment, and escalate coordination if delayed or disputed. |
| Changing DNS, restarting services, or opening firewalls before saving evidence. | Preserve baseline; test one hypothesis at a time, recording changes, timestamps, results, and rollback. |
| Posting raw PCAPs or `curl -v` into broad channels. | Redact sensitive info, restrict scope, share in access-controlled repositories. |
| Closing incident after one passing test from a laptop. | Re-verify affected source group experience, error trends, and recovery criteria per procedure. |

## 10. Practice Exercise: Deciding Recipient and Handover Content

**Context:** At `2026-12-08T14:03:00+07:00`, 60% of requests to a payment API return `HTTP 504` from the reverse proxy. TLS completes and request IDs exist; gateway logs show upstream response timeouts. The application team sees no request IDs in some pod logs; network team has not been engaged yet. One engineer says “504 is definitely a firewall issue, send ticket to network.”

**Requirements:**

1. Should you escalate coordination immediately? Based on which factors rather than the 504 code alone?
2. Which teams should engage first, and what single question should each team check?
3. What minimum information must the handover include to separate network, proxy, and application timeouts?
4. From missing request IDs on pods, can you conclude packets were blocked by a firewall? What is the next piece of evidence?
5. Write one concrete action request with a time window and measurement point.

**Suggested answer:**

- For a payment API at a 60% error rate, business impact may be severe: check severity/on-call policy and trigger coordination early without waiting for exact cause.
- Engage reverse proxy/ingress team to verify chosen upstreams, connect/read timings, connection pool/retry state, and request IDs; app team to check handlers, dependencies, and pod logs; network team if signs of connect timeouts, RSTs, retransmissions, or path-specific differences need verification.
- Hand over source, FQDN, actual IP:port, protocol, path/method, offset timestamps, error rate plus pass/fail samples, request IDs, proxy upstream addresses, configured timeouts, recent changes, and observation points.
- Missing request IDs on pods have multiple explanations: requests never reached pods, proxy retried to other backends, pod logs dropped/sampled, connect timeouts, or errors before logging middleware. Correlate proxy–LB–pod logs by ID/timestamp and dual-sided captures to distinguish; **cannot blame a firewall yet**.
- Example task statement: “Between `2026-12-08T07:03:00Z`–`07:08:00Z`, ingress team please export upstream targets and connect/read timeouts matching failing request IDs, while app team checks pods and dependencies for those IDs; on-call will synthesize and update the bridge.”

**Completion criteria:** the receiver can start concrete measurements without asking “which source, which target, when, what error, what was already tried?”, while the incident retains one coordination owner until service recovers and follow-ups are logged.

## Shift Reminder

A good handover is a **controlled step inside the fault isolation workflow**. Measure just enough to identify **the next point to inspect**, pick the right team with visibility or authority at that point, and deliver evidence alongside concrete tasks and update checkpoints. When impact is high, escalate immediately; when multiple hypotheses remain open, keep one owner and collaborate rather than bouncing tickets around. Every decision must rest on symptoms, scope, and measured data—never on guesses from a technology’s name.
