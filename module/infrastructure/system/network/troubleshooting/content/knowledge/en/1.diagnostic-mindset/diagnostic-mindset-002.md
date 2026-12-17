# Distinguishing Symptoms, Immediate Causes, and Root Causes

In network incident handling, saying "the network is broken" is not enough to decide what to fix. A user might fail to open an application because a domain resolves wrongly, an IP path is blocked, a TCP session cannot be established, the TLS handshake fails, or the HTTP server fails to serve the request. Even when the point of failure is identified, restoring service does not necessarily eliminate the cause that lets the incident recur.

This lesson belongs to the **Diagnostic Mindset** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to practice moving from **observed symptoms → immediate cause of failure → verifiable root cause**, using evidence from live requests, DNS, IP, routing, TCP, TLS, HTTP, packet captures, and logs. Learners will know how to design tests to falsify hypotheses before altering configuration.

## 1. Three Commonly Confused Concepts

Suppose users report: "Since 09:15, the ordering app occasionally returns HTTP 502." This is the **symptom**. Reverse proxy logs recording "connection refused" when connecting to the backend serve as evidence of the **immediate cause**: the proxy could not establish a TCP connection to the configured service port. Further investigation reveals a release just changed the application port from 8000 to 8080 while the proxy upstream config still used 8000; the **root cause** lies in configuration desynchronization within the release process.

| Concept | Question to Answer | Forms of Evidence | Useful Output |
| --- | --- | --- | --- |
| **Symptom** | Who or which system sees abnormal behavior, when, where, and to what extent? | Error messages, status codes, failure rate, latency, timestamps, source and destination | A re-measurable statement, e.g., "25% of requests from network A return 502 over 10 minutes" |
| **Immediate/proximate cause** | What technical mechanism right at the failure point caused the operation to fail? | DNS messages, connection states, SYN/RST, TLS verification errors, upstream logs | Specific explanation: "TCP connection from proxy to backend:8000 was refused because no process is listening" |
| **Root cause** | Why did that failure mechanism appear, and what must be fixed to prevent recurrence under the same conditions? | Change history, actual vs. intended config, deployment logs, reproduction evidence | Verified configuration, design, or process flaw along with preventive measures |

These three levels are **not three names for the same event**:

- "Cannot access https://api.example.internal" is only a symptom; it does not prove DNS or the firewall is broken.
- "SYN sent without receiving SYN-ACK" is a TCP-layer observation. To confirm an ACL drop, further evidence from the blocking device, flow logs, or control tests is needed.
- "Service recovered after rebooting the router" is a recovery event; temporal coincidence alone does not prove the router was the root cause.
- "Operator made a mistake" is usually not a deep enough conclusion. You must specify which action, why the wrong config was accepted, and what control mechanism can prevent recurrence.

An incident may have **multiple root causes or contributing conditions**. A "root cause" does not have to be a single point, and it does not always sit at the lowest network layer.

### Sample Causal Chain

~~~mermaid
flowchart TD
    A["Deployment process does not check port sync<br/>(root cause)"] --> B["App switched to port 8080; upstream still 8000<br/>(faulty config condition)"]
    B --> C["Proxy TCP connection to backend:8000 refused<br/>(immediate cause)"]
    C --> D["Users receive HTTP 502<br/>(symptom)"]
    E["Proxy logs, config, and release history"] -. "verify each link" .-> B
~~~

A **trigger** and a **root cause** are also different. The 09:10 release may be the trigger event; the release mechanism allowing backend/proxy configs to drift is the gap requiring a long-term fix. Conversely, if a manual change was properly checked and approved yet the device has an unknown software bug, the root conclusion may lie in that software defect. Do not assume every incident is a process failure.

## 2. Describe the Symptom Before Explaining It

A good description must be specific enough for someone else to reproduce and distinguish from similar errors. Record at least:

1. **Action and expected result:** which URL, protocol/port, and expected output (e.g., HTTP 200 and valid JSON).
2. **Actual result:** exact error name, HTTP code, timeout duration in seconds, failure rate, timestamped screenshots/logs.
3. **Scope:** all users or only a specific network/VLAN, branch, geographic region, pod, browser, or OS?
4. **Timing:** start time, duration, continuous or intermittent; log timezone; changes near the start time.
5. **Control comparison:** same destination from another network, same source to another destination, domain name vs. IP, successful vs. failed requests.

Weak example: "DNS error, need to restart DNS."

Better example: "From 09:15 to 09:30 (UTC+7), 8/10 accesses to https://api.example.internal/health from host A return a name resolution error; from host B on another network 10/10 return HTTP 200. Host A uses resolver 10.0.0.53. Not yet determined if at resolver, zone, or client cache."

The second statement keeps **what has been observed** clearly separated from **what is still unknown**. From there, suitable tests can be designed.

## 3. Identify the Failure Boundary Along the Request Path

For a typical HTTPS connection, trace the processing flow from client to application. Layers can overlap (proxy, cache, CDN, service mesh), so this is an inspection map rather than a rule that every fault belongs to only one layer.

| Inspection Hop | Example Symptom or Measurement | *Possible* Immediate Cause | What Must Not Be Concluded Yet |
| --- | --- | --- | --- |
| DNS | Query returns NXDOMAIN, SERVFAIL, timeout, or unexpected address | No matching record; resolver unresponsive; returned data no longer points to service | Whether the error is in client cache, resolver, authoritative zone, or update process |
| IP address and route | No matching route; packet leaves wrong interface; TTL exceeded | Kernel picks wrong next hop or has no path | A single traceroute missing a hop does not prove that hop blocks traffic |
| TCP | Connection times out, gets RST, or is refused | SYN unanswered; peer sends RST; no process listening on port | Do not default to firewall when SYN fails; wrong destination, NAT, or overloaded target are also possible |
| TLS | TLS handshake fails; certificate error | Cannot verify trust chain, hostname, or cert validity; no agreed version/cipher | HTTP may not have been sent yet; do not blame the API handler |
| HTTP / application | 502, 503, 504, 500, or slow response | Proxy cannot reach upstream, no healthy backend, upstream too slow, or app error | Status code only hints at where the error was generated; logs and request ID are needed to confirm |

**Working rule:** find the **first boundary where results diverge from expectation**, then inspect one step before and one step after that boundary. For instance, if name resolution is correct and TCP completes yet TLS fails due to an expired certificate, changing routes does not address the observed mechanism.

### Quick Investigation Command Set

The domain names and IP addresses below are examples in a hypothetical network only; substitute authorized targets for testing. Run tests from the **affected source itself** and record timestamps. On Windows PowerShell, use `curl.exe` to avoid confusion with the legacy PowerShell alias.

**DNS and path (Linux):**

~~~bash
date -Is
dig @10.0.0.53 api.example.internal A +time=2 +tries=1
ip route get 10.20.0.50
~~~

**DNS and TCP (Windows PowerShell):**

~~~powershell
Get-Date -Format o
Resolve-DnsName api.example.internal -Server 10.0.0.53 -Type A
Test-NetConnection 10.20.0.50 -Port 443 -InformationLevel Detailed
~~~

**Testing HTTP/TLS and comparing against a known IP (host with curl):**

~~~bash
curl -v --max-time 10 https://api.example.internal/health
curl -v --max-time 10 --resolve api.example.internal:443:10.20.0.50 \
  https://api.example.internal/health
~~~

The `--resolve` option uses the specified IP for the direct request's hostname/port while keeping the hostname for Host and SNI; it helps test hypotheses about DNS discrepancies. **It does not prove the root cause from a single success**: you must verify both commands take the same path through or bypassing any proxy, hit the same target app, and hit the same service version. Especially with an HTTP proxy, where the proxy itself may perform DNS resolution, confirm who performs DNS.

**TLS certificate (host with OpenSSL):**

~~~bash
openssl s_client -connect api.example.internal:443 \
  -servername api.example.internal -showcerts </dev/null
~~~

Check the verify code, hostname, CA chain, and validity dates; compare client/server clocks before concluding the certificate is wrong. Never turn skipping certificate verification into a production "fix".

When packet inspection is needed, for example on Linux with appropriate privileges:

~~~bash
sudo tcpdump -i any -nn \
  'host 10.20.0.50 and tcp port 443'
~~~

Repeated SYN packets without SYN-ACK at the **source machine** only confirm the client sees no response. To pinpoint where packets are dropped, packet captures at the destination or intermediate points, ACL counters, and flow logs are required. Avoid collecting unnecessary payloads, tokens, or personal data.

## 4. From Observation to Causal Hypothesis

### Step 1 — Build a timeline and impact scope

Synchronize timezones; cross-check client, resolver, proxy, firewall, application, and release logs. Identify the last known good behavior, the first failing behavior, and related changes (routes, DNS, certificates, deployments, policies). **Temporal proximity does not imply causation**; change history only helps prioritize hypotheses.

### Step 2 — Separate measured facts from speculation

Write in two columns:

| Evidenced Observation | Hypothesis to Test |
| --- | --- |
| Resolver R1 returns 10.20.0.15; resolver R2 returns 10.20.0.50 at the same time | Record/cached answer in one location is stale |
| Direct connection to 10.20.0.50:443 completes and receives HTTP 200 | New backend is serving requests properly |
| Proxy log reports connect() failed to 10.20.0.15:443 | Proxy still uses old IP or traffic takes the wrong path |

Having "two resolvers return two IPs" is not enough to conclude which one is wrong: DNS might use load balancing, split-horizon, or location-based answers. Compare against intended design, authoritative answers, TTL timing, and actual backend addresses.

### Step 3 — Formulate competing hypotheses and predict outcomes

A good hypothesis must produce a **falsifiable prediction**.

| Hypothesis | Discriminating Test | Prediction If True |
| --- | --- | --- |
| DNS points to a decommissioned IP | Compare DNS answers and test TLS/HTTP to the new IP with --resolve | Hostname fails normally; connecting to the new IP succeeds in the same context |
| TCP blocked by network policy | Inspect SYN at both ends, flow logs, or ACL counters | SYN from source fails to reach target or is dropped at the identified policy |
| TLS certificate expired | Inspect certificate chain, expiration, and system time | TCP connects, but TLS verification fails with a matching message |
| Application backend unhealthy | Compare health checks, logs, and connections to each backend | Some backends fail while other backends serve the same request |

Try changing **one variable at a time**: same source host and path, change domain name to IP; or same destination, change source network. If DNS, VPN, proxy, and firewall are all changed simultaneously, attributing success to a single variable becomes difficult.

### Step 4 — Confirm the immediate cause

Ask: "What is the exact failure mechanism and which record observes it?" Prioritize evidence from multiple observation points:

- **DNS:** response, RCODE, TTL, responding server, authoritative record.
- **IP/routing:** route table, selected source address, next hop, NAT/session table, bidirectional check.
- **TCP:** SYN/SYN-ACK/ACK, RST, retransmissions, listening sockets, firewall logs.
- **TLS:** SNI, hostname, served certificate, verify error, negotiated protocol.
- **HTTP:** request ID, status from gateway vs. upstream, access/error logs, timeouts, and health checks.

Do not over-infer. For example, HTTP 504 at the gateway indicates the gateway waited longer than its configured upstream timeout; from 504 alone, you cannot conclude whether the network dropped packets or the application deadlocked.

### Step 5 — Trace back to the root cause

Use "Why?" as a tool to connect **evidenced links**, not as a rigid five-times game:

1. Why did users receive 502? The proxy could not connect to upstream.
2. Why could it not connect? The proxy called port 8000 while the process only listened on 8080.
3. Why were ports mismatched? The release changed the app port without updating upstream.
4. Why did the process allow the mismatch? The two values were entered independently and there was no end-to-end connectivity check in the pipeline.

Point 4 is a candidate **systemic root cause**; inspect config files, pipeline history, and operational practices before confirming. In another incident, a firmware bug, hardware fault, or external dependency might be a more fitting root cause.

### Step 6 — Separate immediate mitigation from recurrence prevention

**Mitigation** aims to reduce downtime: roll back the release, shift traffic to healthy backends, or update config properly after verification. **Corrective action** fixes what caused the fault, such as unifying the source of port config and adding a proxy-to-backend test before shifting traffic. **Preventive/detective controls** include alerting on 502 rate spikes, diffing deployment configs, and tracking certificate expiry.

A fix requires two verifications: **the symptom has disappeared** across the previously affected scope, and **the causal chain has been broken** under similar conditions. A successful ping alone is insufficient to prove the HTTPS flow works.

## 5. Practical Scenario A — Access Failure After Server Migration

**Hypothetical context:** An internal system moved an API from 10.20.0.15 to 10.20.0.50. Since 09:15, hosts at branch A cannot open https://api.example.internal/health; hosts at the data center can still access it.

**Illustrative investigation data:**

~~~text
09:16  Branch A: dig @10.0.0.53 api.example.internal A
       api.example.internal.  240  IN A  10.20.0.15
09:17  Direct check 10.20.0.15:443: Connection refused
09:18  curl --resolve api.example.internal:443:10.20.0.50 ...
       HTTP/1.1 200 OK
09:20  Zone admin confirms authoritative A record is still 10.20.0.15
09:23  Deployment log: backend migration completed, no DNS update step
~~~

**Conclusion classification:**

| Level | Data-Backed Statement |
| --- | --- |
| Symptom | Hosts at branch A fail to access the API by hostname starting at 09:15 |
| Immediate cause | Resolver hands out IP 10.20.0.15, where port 443 refuses connections; requests do not reach the new backend |
| Root cause | Deployment migrated the backend but omitted the authoritative record update step; DNS still points to a decommissioned IP |
| Immediate action | Update the record properly per procedure and verify TTL/cache, or apply approved rollback/temporary routing |
| Recurrence prevention | Make DNS update a verified step in service migration procedures; test the endpoint by hostname from multiple locations |

**Important counter-evidence:** if the authoritative record **was already 10.20.0.50** and only branch A's resolver still held 10.20.0.15 within its TTL, concluding "the process failed to update DNS" would be wrong. In that case, inspect cache/TTL, resolver forwarding, split-horizon, and zone sync paths. Also, do not treat `--resolve` succeeding as evidence ruling out intermittent backend issues.

## 6. Practical Scenario B — HTTP 502 After Changing Application Port

**Hypothetical context:** A new release deployed at 09:10. All clients going through reverse proxy N1 start receiving 502; other services on the same network remain normal.

**Illustrative investigation data:**

~~~text
09:12  Client -> N1: TLS OK; GET /orders -> HTTP 502
09:13  N1 error log: connect() failed (111: Connection refused)
       while connecting to upstream 10.20.0.50:8000
09:14  Backend: socket LISTEN on 10.20.0.50:8080; not LISTEN on port 8000
09:15  From N1: TCP connect to 8080 succeeds, to 8000 is refused
09:17  N1 config still points to 8000; release changed APP_PORT to 8080
~~~

Here **502 is the HTTP symptom**, and **the proxy failing to reach backend:8000 is the immediate cause**. "Network error" is too broad a label; DNS, client–proxy connectivity, and client-side TLS all completed. **The port mismatch between the app and proxy** is the faulty condition, while the deployment process allowing both sides to change out of sync is the **long-term addressable root cause**, provided configs and pipeline data match what was observed.

Recovery can be done via rollback or updating upstream to the right port with before/after verification. Closing the incident should add upstream config validation and a smoke test running from client through proxy to the real endpoint. If the backend reports "LISTEN 8080" yet requests still fail, continue checking protocol, health, and permissions; an open socket does not prove HTTP works.

## 7. Practical Scenario C — TLS Error While TCP Still Connects

**Hypothetical context:** Since 00:01, clients see "certificate expired". DNS returns the correct IP and TCP connection to 443 succeeds; application logs record no new requests because the TLS handshake stops before HTTP.

Suppose inspecting the actual certificate shows its `Not After` timestamp has passed, client clocks are accurate, and the automated renewal pipeline logged a permission error when updating the certificate secret. Then:

- **Symptom:** browsers or clients reject HTTPS connections.
- **Immediate cause:** the server serves an expired certificate, causing TLS verification to fail.
- **Root cause:** the renewal job failed to update the certificate because secret write permissions were revoked in an earlier change; lack of expiry alerting was a contributing condition prolonging the outage.

Resolve by renewing/deploying the proper certificate and intermediate chain, checking hostname alongside system time, then verifying with a standard client. To prevent recurrence, test permissions on the certificate rotation job and configure pre-expiry alerts. If inspection shows the certificate **has not expired**, investigate client clocks, CA chain, hostname/SNI, or proxy devices instead of trusting a generic error message.

## 8. Common Mistakes When Writing Incident Reports

| Misleading Wording | More Diagnostically Valuable Wording |
| --- | --- |
| "Cause: Internet slow" | "TCP requests to target X take 8s before timing out; unclear which hop drops packets" |
| "Ping failed so server is dead" | "No ICMP Echo reply; need to measure TCP/TLS/HTTP since ICMP may be filtered" |
| "DNS fault because flushing cache fixed it" | "After flushing cache, name resolved to the new IP; need to check source of stale record and TTL/cache policy" |
| "Restarting N1 fixed the root cause" | "Restarting N1 restored service; not yet proven why N1 entered the fault state" |
| "502 must be the application" | "Proxy returned 502; need to cross-check upstream address, connect errors, timeouts, and app logs" |
| "Firewall is the culprit since no SYN-ACK seen" | "No SYN-ACK observed at client; need destination capture and rule/log correlation before blaming firewall" |

Keep in mind in particular:

- **Correlation is insufficient for causation:** high CPU, packet loss, and error spikes may occur together due to a third cause.
- **Do not mistake a tool for a diagnosis:** traceroute, ping, nslookup, and tcpdump only provide different views; a single result rarely confirms root cause.
- **Do not change configuration by guesswork:** every change alters the current state and can destroy evidence. Before editing, save relevant configs, logs, and measurements, and evaluate rollback options.
- **Do not treat a disappearing error as a finished investigation:** intermittent errors need measurement across an adequate time window and real load, checking all previously affected user groups.
- **Do not merely blame individuals:** analyze the technical conditions, permissions, design, and checks that allowed the fault to occur or slip through.

## 9. Practical Incident Record Template

Copy and fill out the template below in your ticket or report. If evidence is insufficient, mark **undetermined** alongside the next test; do not fill in a root cause just to complete the form.

~~~text
Incident ID / timestamp and timezone:
Source -> destination, domain/IP, protocol/port:
Measured symptom (rate, error message, scope, start/end):
Expected outcome and reproduction test:
First failure boundary (DNS / IP-route / TCP / TLS / HTTP / other):
Evidence (command, timestamp, request ID, log/capture, measurement point):
Competing hypotheses and how to falsify them:
Immediate cause (confidence level, evidence):
Causal chain leading to root cause:
Root cause verified / still open:
Immediate mitigation (what changed, who applied, rollback plan):
Post-fix verification (from affected source, for how long):
Recurrence prevention actions (owner, completion criteria):
~~~

Tag each conclusion with **evidence source, timestamp, and confidence level**. For example, "High likelihood: stale DNS because --resolve to new IP succeeded" differs from "Confirmed: authoritative zone held old IP because update step was omitted from pipeline". This distinction lets recipients know what is verified and what still requires investigation.

## 10. Self-Practice in Classification and Test Design

**Exercise 1.** Users see timeouts when accessing https://portal.example.internal. DNS returns the right IP. Client-side capture shows three SYN retransmissions and no SYN-ACK. A colleague concludes "firewall blocked it, root cause is a wrong rule."

Point out the existing evidence and two tests needed before confirming that conclusion.

**Suggested answer:** the symptom is request timeout; an incomplete TCP handshake has been observed from the client side. It is unknown whether SYN reaches the target. You can capture on the server and check listener status, then cross-check ACL/flow logs/NAT at transit points (or test from a control source with a confirmed path). If SYN reaches the server without a reply, the path firewall hypothesis needs revision; if the network device logs a drop matching the exact session and time, the blocking hypothesis grows stronger.

**Exercise 2.** Browsers warn "Not Secure" after certificate renewal. TCP 443 succeeds, but the certificate presented by the server shows a different hostname than the URL. Operations notices the load balancer recently updated its SNI config.

Identify the three levels and a discriminating test.

**Suggested answer:** symptom is client rejecting HTTPS; immediate cause is TLS certificate hostname verification failure; candidate root cause is incorrect SNI-based certificate selection on the load balancer after the change. Use `openssl s_client` with `-servername` set to the exact hostname, inspect certificate subject/SAN and listener config; compare before/after the change. Do not confirm root cause until the actual listener and live config are verified.

**Exercise 3.** An API returns 504 during peak hours, while DNS, TCP, and TLS all succeed; the reverse proxy logs a 30-second upstream timeout. The backend reports a database query took 45 seconds.

**Suggested answer:** 504 is the symptom; the proxy timing out while upstream has not replied is the immediate mechanism. The 45-second query is an application-side link, yet the root cause remains open: the query might lack an index, hit a lock, lack resources, or face abnormal load. Compare execution plans, wait metrics, and recent changes. Increasing timeout from 30 to 60 seconds might reduce 504s without resolving the underlying cause of latency.

## Key Takeaways for Real Incident Handling

**Symptoms** tell *what is happening*; **immediate causes** explain *which mechanism caused the operation to fail at the observation point*; **root causes** answer *why that mechanism formed and what must change to prevent recurrence*. A reliable conclusion requires an evidence chain linking all three levels, tests capable of falsifying competing hypotheses, and post-fix verification. This mindset is far more effective than tweaking DNS, routes, firewalls, or restarting services on intuition.
