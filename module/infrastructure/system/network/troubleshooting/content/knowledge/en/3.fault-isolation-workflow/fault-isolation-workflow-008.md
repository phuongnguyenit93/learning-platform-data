# Prioritizing Low-Impact Checks and Saving Evidence Before Making Changes

## Lesson Objectives

In the **Fault Isolation Workflow** chapter of the **NETWORK_TROUBLESHOOTING** module, incident responders must choose checks that **yield useful information while minimally altering the failing system**. A command that accidentally generates heavy traffic, flushes DNS cache, restarts a service, or raises a timeout can mask the original symptom and make investigation results hard to verify. This lesson builds an evidence-gathering and testing workflow ordered from lowest impact to controlled intervention, applied to DNS, IP/routing, TCP, TLS, and HTTP.

After this lesson, you will be able to:

- Rank checks by **impact level, information value, and repeatability**.
- Record system state (*baseline*) before modifying DNS, routes, firewalls, proxies, timeouts, TLS, or redeploying applications.
- Capture error messages, exit codes, HTTP status, actual timings, request IDs, and logs aligned to the same timestamp.
- Pick the next test that discriminates causes without adding significant load to an unstable service.
- Plan small changes with stop criteria, verification methods, and rollback plans when intervention is required.

> **Principle:** observe current state first; use the safest measurement capable of discriminating hypotheses; make changes only after stating rationale, scope, and how outcomes will be evaluated.

## 1. Why Does Check Order Matter?

Suppose users report the API is slow and occasionally returns HTTP 504. If you immediately raise the timeout from 10 seconds to 60 seconds, 504 symptoms may drop while underlying causes—slow backends, connection bottlenecks, repeated retries, or deep queues—remain. Requests may also tie up resources longer and worsen the outage. If you restart the gateway, open connections and in-memory logs may vanish; success after a restart does not by itself prove the fault belonged to the gateway.

Conversely, reading logs for failing requests, measuring a single safe GET, and correlating timestamps across client/gateway/backend often separates multiple hypotheses while adding negligible traffic.

**“Low impact” does not mean “zero impact.”** DNS queries add DNS requests; a single HTTPS call still triggers TLS, routing, auth checks, and logging; packet capture consumes CPU/disk and can record sensitive data. Always evaluate against the real system, especially during overload incidents.

### Relative Impact Tiers

| Tier | Example activities | Diagnostic value | Risks to control |
| --- | --- | --- | --- |
| **A — Read existing state** | Read existing logs, metrics, active configs, authorized DNS/route/cache state | Builds timeline, identifies errors and scope | Logs may hold secrets; data may be sampled, delayed, or incomplete |
| **B — Single bounded probe** | One DNS query, one TCP connect to target port, one GET to a safe read endpoint | Confirms which layer responds on the tested path | Still adds load; cap repetitions and timeouts |
| **C — Bounded deep observation** | Short filtered packet capture, brief log-level bump on one component, multi-point probing | Identifies handshakes, resets, retransmissions, timeouts, path differences | CPU/disk, data exposure, log volume, access rights, capture duration |
| **D — Interventional testing** | Bypass cache in test env, pin verified IP, adjust one parameter in canary | Tests specific cause–effect relationships | Can shift route/load balancing; results may not represent whole system |
| **E — Production change** | Edit firewall/route/DNS, raise timeouts, restart gateway/backend, failover | Restores or fixes a verified cause | Disruption, blast radius, loss of evidence, and hard rollback |

These are **relative tiers**, not a blanket license to run commands. Even a read query on an overloaded system can carry risk; emergency mitigation may need to run before full investigation, yet you should still save minimal obtainable evidence and document what changed.

## 2. Ask Four Questions Before Running Any Tool

Before every test, answer four questions:

1. **What needs to be distinguished?** For instance, DNS resolution failure vs IP reachability failure: the test must separate those two possibilities.
2. **Which path will the test take?** Client, VPN, proxy, NAT, ingress, gateway, HTTP/2, or HTTP/3 can cause the test path to diverge from user flows.
3. **What is the maximum impact?** How many requests/packets, how long, which endpoint, who is authorized to run it, when to stop?
4. **How will results be saved?** UTC timestamp, verbatim error code, command/tool version, target address, timeout settings, and request ID.

For example: to know whether machine A can open TCP/443, a bounded TCP/443 probe is far more informative than continuous pings. To separate TLS faults from HTTP faults, you need an HTTPS request or handshake log; a successful DNS lookup is not enough.

**Preserve context:** if the app uses a proxy while you test direct connectivity, differing outcomes do not contradict each other. If the browser uses IPv6 while your test command forces IPv4, document the difference. If current load is abnormal, do not run request loops just to “reproduce for sure.”

## 3. Collect Baseline Before Any Change

Baseline is a technical snapshot at failure time: you do not need to capture everything, but you must have enough data to know how the system behaved **before you touched it**.

### 3.1. Fields to Record

| Category | Minimum evidence | Purpose |
| --- | --- | --- |
| Time and scope | UTC timestamp, local timezone, failure start/end, affected machines/networks | Correlate logs and compare with healthy zones |
| Failing request | Scheme, hostname, IP if known, port, method, redacted path; latest passing run | Know the exact destination to inspect |
| Raw error | Verbatim message, library/OS error code or cURL exit, HTTP status if received | Avoid confusing TCP/TLS errors with HTTP codes |
| Timings | DNS, TCP connect, TLS, time to first byte, total time; configured timeouts and retries | Pinpoint which phase needs deeper investigation |
| Path | DNS resolver, destination IP, proxy/VPN, route, gateway, load balancer if known | Distinguish communication paths |
| System correlation | Request/trace ID, gateway logs, upstream status, app and related metrics | Stitch multiple layers on the same request |
| Config/version | DNS, routes, ACLs, timeouts, certs, builds/deployments near failure time | Identify recent changes and enable rollback |
| Control | A working client or an error-free time window, if available | Avoid declaring “system-wide outage” from one machine |

A brief record must separate **measured values** from **configured thresholds**: “request failed after 5.003 s” differs from “configured timeout is 5 s.” Never write “server returned 504” when the client only reported timeout and **received no HTTP status**.

### 3.2. Preserve Volatile Evidence

Some signals vanish quickly: short-lived counters, rotating logs, open connection counts, DNS cache state, queues, replaced pods/containers, TLS sessions, and deployment timestamps. Prioritize capturing these before restarting, flushing caches, changing routes, or scaling.

When saving evidence:

- Keep **verbatim error messages**, timestamped logs, and source paths; summaries do not replace raw data.
- Record times in **UTC** plus known clock skew. Logs with different timestamps are not guaranteed to be ordered accurately if clocks drift.
- Keep request IDs/trace IDs, retry counts, and **passing** control samples; avoid collapsing multiple attempts into one event.
- If exporting log files, store read-only originals per policy, noting collector, timestamp, scope, and optionally SHA-256 checksums to verify integrity.
- Redact access tokens, cookies, API keys, passwords, customer data, and sensitive query strings; manage access controls and retention per organizational policy.
- Never delete/truncate logs, flush DNS, restart processes, or edit configs to “clean up the environment” before saving baseline.

### 3.3. Baseline Record Template

~~~text
Incident ID: INC-EXAMPLE
Recorder / UTC timestamp: ...
User-reported symptom: ...
Evidenced scope: ... failing clients; ... passing test clients
Vantage point: client/pod/VM ..., subnet ..., proxy/VPN ...
Destination and request: https://api.example.test:443/health, GET (example)
Verbatim error: ... ; tool/OS error code: ...
HTTP status received at client: ... or "none"
Attempts / retries observed: ...
Configured timeouts (type and layer): ...
Actual measured timings: DNS ...; TCP ...; TLS ...; TTFB ...; total ...
Observed target IP / DNS resolver / route / proxy: ...
Request ID / trace ID: ...
Related logs, metrics, config snapshots/versions: ...
Observations E1/E2/E3: ...
Hypotheses awaiting test: ...
Next check and impact limit: ...
Changes made since incident start: none / specify
~~~

`api.example.test` is a documentation name; in practice use an authorized, controlled endpoint. “None” under changes made is valid only after checking relevant operational activity.

## 4. Check Escalation Ladder: From Lowest Impact to Deeper Probing

Start with passive observation from existing logs/metrics/snapshots; then run **one small probe** to separate hypotheses. Not every incident needs to step through every layer.

### 4.1. DNS — Read Results and Identify the Resolver in Use

First, read the current DNS config on the exact failing client, then run **one bounded query**. Example:

~~~bash
# Linux; exact tools depend on distro and resolver setup
resolvectl status
getent ahosts api.example.test
# If dig is installed, inspect answer from the chosen resolver path:
dig +time=2 +tries=1 api.example.test A
~~~

~~~powershell
# Windows PowerShell: read current DNS configuration
Get-DnsClientServerAddress
# Query one A record
Resolve-DnsName -Name "api.example.test" -Type A
~~~

**What can be observed:** configured resolvers and the query’s answer. **Not yet concluded:** that the app uses the exact same resolution mechanism, no cache is involved, everyone receives the same IP, or the target server is up.

Watch out for split-horizon DNS, A/AAAA, DNS caches, hosts files, container DNS, proxies, and app-level DNS-over-HTTPS. Do not switch to public DNS to “test quickly” on internal names, as that can leak hostnames, bypass private zones, and make the test path unrepresentative.

**Do not do before baseline:** `ipconfig /flushdns`, restarting resolvers, editing hosts, or changing system-wide nameservers. Those actions erase or alter the very state you are investigating.

### 4.2. IP, Routing — Inspect the Selected Route on the Failing Machine

Observe current addresses, gateways, routes, and network interfaces:

~~~bash
# Linux: read-only status commands, send no app traffic
ip -brief address
ip route
# Look up local routing decision to a documentation IP:
ip route get 192.0.2.10
~~~

~~~powershell
# Windows PowerShell
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
# When Windows-format routing table is needed:
route print
~~~

**What can be observed:** which interface/gateway/route the host expects to use for that IP right now. **Not yet concluded:** that each hop forwards packets successfully, the return path is symmetric, or intermediate firewalls permit traffic.

`traceroute`/`tracert` sends active probes and may encounter hops that withhold ICMP due to rate-limiting or filtering. `* * *` at a hop **is not sufficient** to prove that hop drops app traffic. Use it only when hop info has clear value and probes are bounded.

### 4.3. TCP — Test the Exact Port, IP, and Path

If DNS returns multiple IPs, record the actual IP chosen by the tool. A connection test to the target port is usually far more useful than ping:

~~~powershell
# Windows PowerShell: run a single TCP/443 check
Test-NetConnection -ComputerName "api.example.test" -Port 443 -InformationLevel Detailed
~~~

On Linux/macOS, use cURL for HTTPS or `nc` if available, with a short timeout:

~~~bash
# Example single check to an authorized endpoint:
nc -vz -w 3 api.example.test 443
~~~

**What can be observed:** TCP connection succeeds or fails per the tool from that vantage point. **Not yet concluded:** DNS is right for all clients; TLS is valid; backend returns HTTP; or a firewall definitely blocks on timeout. Connection failures may stem from routing, unlistening port, policy, middleboxes, or wrong target IP.

Failed ICMP ping does not prove TCP/443 fails. A successful TCP handshake does not prove TLS or HTTP works either.

### 4.4. TLS and HTTP — One Safe Read Request with Timing

Use the exact scheme, hostname, port, method, and path of the affected flow if that operation is a **safe read**. Where POST/PUT/PATCH/DELETE has side effects, prefer an authorized diagnostic/health endpoint and note clearly it is a **different control** from the failing request; never blindly repeat data-mutating requests.

Linux/macOS example:

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'
curl --silent --show-error \
  --output /dev/null \
  --connect-timeout 3 --max-time 12 \
  --retry 0 \
  --write-out 'http=%{http_code} remote_ip=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/health'
printf 'curl_exit=%s\n' "$?"
~~~

Windows PowerShell:

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")
curl.exe --silent --show-error --output NUL --connect-timeout 3 --max-time 12 --retry 0 --write-out "http=%{http_code} remote_ip=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n" "https://api.example.test/health"
$LASTEXITCODE
~~~

These are **command templates**; replace with a real, authorized URL. Never run unbounded loops. The 3-second connect and 12-second total limits are **limits of this measurement**, not assumed application config. `--retry 0` keeps cURL to one attempt, though underlying proxies or systems may still retry.

`time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are **cumulative timestamps from start**, not five independent durations. `time_starttransfer` (TTFB) includes network, proxy, and upstream wait, **not** backend code runtime alone. Caching, keep-alive, HTTP/2 multiplexing, and proxies can make some milestones 0 or alter path meaning. If HTTPS goes through an HTTP proxy, IP and connection timings may reflect the proxy; record the actual proxy explicitly.

**Code distinction:** cURL can exit 0 when the server returns HTTP 404 or 504; `http_code=000` indicates the tool received no HTTP status, **not “HTTP 000”**. Browsers showing “status 0” also do not mean a real HTTP code. Never use `curl -k`/`--insecure` to mask certificate errors. Never replace GET with `curl -I` (HEAD) and treat responses as equivalent: servers may handle HEAD differently from GET.

When deeper inspection is needed, read client TLS messages and gateway logs; `openssl s_client` helps observe certificates and handshakes, yet **printing a certificate does not mean hostname and trust chain passed verification**. Never post verbose logs containing cookies, Authorization headers, or URLs with tokens to uncontrolled channels.

### 4.5. Logs and Packet Capture — Expand Only When Questions Remain Unclear

If a small probe shows TCP connections resetting or timing out at an unclear spot, inspect firewall counters or capture packets at client and gateway. Prefer **existing pcaps** or existing counters; if a new capture is required, specify interface, IP/port, packet count, duration, size, authorization, and storage location.

Linux example when authorized to capture and certain of the interface/IP under investigation:

~~~bash
# Illustrative example; IP 192.0.2.10 belongs to the documentation range.
# Capture at most 200 packets of the exact TCP/443 flow; typically requires elevated privileges.
tcpdump -i eth0 -nn -c 200 -s 96 \
  'host 192.0.2.10 and tcp port 443'
~~~

**Read limits accurately:** repeated SYNs without SYN-ACK at *one capture point* do not prove a firewall is blocking: the target may not be replying, packets may be dropping, return path may differ, or the capture interface may be wrong. RSTs can come from either the endpoint or an intermediary. Capturing at **two points** when appropriate helps separate outbound faults, return faults, and intermediaries.

Even the first 96 bytes of each packet can contain sensitive metadata; when saving `.pcap` files, apply access and retention policies, use tight filters, and guard customer data. On busy hosts, capturing or enabling global debug/tracing can spike CPU/disk; define start times, durations, and stop conditions.

## 5. Choosing the Optimal Test Among Multiple Hypotheses

Order tests by **discriminating power** and **cost/impact**, not by a habit of “running every command.”

Suppose four hypotheses exist for an HTTPS failure:

| Hypothesis | Low-impact starting check | Which outcome weakens the hypothesis? |
| --- | --- | --- |
| H1: Wrong DNS | Read DNS config/answers from exact failing client; inspect IP cURL picks | Client uses verified IP matching control DNS, yet TCP still fails |
| H2: Routing/firewall blocks TCP | Read routes, firewall logs/counters; try one time-bounded TCP/443 | TCP handshake completes to exact endpoint from failing client/path during fault |
| H3: TLS/certificate error | Preserve TLS stderr, SNI, SAN, chain, trust store, and system clock | TLS validates cleanly on exact endpoint/client under same conditions |
| H4: Gateway/upstream timeout | Read request ID, upstream status, and timeouts in gateway/backend logs | Gateway never receives request, or failure occurs before HTTP request reaches gateway |

No single passing test “proves the entire system is healthy.” In multi-region, multi-IP, anycast, CDN, NAT, or proxy environments, always document **which path was tested**.

A simple decision tree:

~~~text
Are raw data and clear scope available?
    ├─ No: record timestamp, error, route/proxy/DNS, existing logs
    └─ Yes:
         Which small read/measurement splits the most hypotheses?
            ├─ Found: pick 1 test; set bounds; save output
            └─ None: identify missing logs/signals and collection cost
         ↓
         Is evidence sufficient to conclude within this scope?
            ├─ No: continue targeted measurements, or report uncertainty
            └─ Yes: propose small change and verification plan
~~~

During high-severity outages, operations may need **emergency mitigation** before reaching a full conclusion. Still capture a minimal baseline and decide based on real impact; do not let “must gather every log” delay essential recovery action.

## 6. Change Control Workflow: From Proposal to Verification

When evidence supports a change, plan before acting:

1. **State a concrete hypothesis:** “Gateway sets 5 s upstream timeout while valid backend responses take 7 s on one legitimate flow”; avoid “network is flaky.”
2. **Define smallest scope:** one route, one upstream/canary, one hostname, one client group, or one rule, where architecture permits.
3. **Record prior config and reversion path:** timeouts, DNS, ACLs, routes, deploy versions; know how to restore them.
4. **Choose before/after metrics:** error rate by request ID, p95/p99 latency, timeouts, open connections, CPU, queues, error rate, and user metrics.
5. **Set observation window and stop criteria:** roll back if errors rise or resources cross operational thresholds; never expand a harmful change.
6. **Change one variable when possible:** log who changed what, when, where, and post-change measurements under the **exact same conditions** as baseline.
7. **Separate recovery from root cause:** errors stopping after restart/scale does not prove restart is a permanent fix; it may only mask symptoms temporarily.

### Change Proposal Record Template

~~~text
Pre-change observations: [E1, E2, E3 and sources]
Hypothesis under test: ...
Confidence level / unknowns: ...
Low-impact tests already run and results: ...
Proposed change: [exact parameter/rule/target]
Scope and risk: ...
Where current config is backed up: ...
Success criteria: ...
Alert metrics and stop conditions: ...
Rollback: [procedure-compliant reversion steps]
Executor and UTC time: ...
Post-change observations / vs baseline: ...
Current conclusion and remaining investigation: ...
~~~

Never write “root cause identified” before you have an evidence chain connecting cause, mechanism, and verification outcomes.

## 7. Practical Scenarios: Prioritizing the Right Checks

### Scenario A — Only One Group of Machines Reports “Could Not Resolve Host”

Initial info: machines on office A network cannot open `https://api.example.test/health`, while office B can. Responder proposes **switching company-wide DNS**.

**Reasonable order:**

1. Verify scope via several concurrent reports and test results, preserving verbatim errors. Record client, VPN/proxy, hostname, and environment version.
2. On machine A, **read** nameservers/hosts and run one DNS lookup; compare with machine B on the internal DNS view. Record NXDOMAIN/SERVFAIL/timeout or A/AAAA answers and TTL.
3. If A gets an IP back yet HTTPS still fails, move to routing/TCP/TLS/HTTP rather than blaming DNS. If A queries a different resolver than B, investigate why config differs; do not change broadly yet.
4. Only after proving resolver config is wrong, propose a scoped fix with rollback.

**Evidence to keep:** chosen resolver, timestamped answer, target IP used by cURL, error codes, before/after config; avoid flushing DNS before reading active values.

### Scenario B — Gateway Intermittently Returns 504

Illustrative metrics from one call:

~~~text
client curl_exit=0
http=504
dns=0.020s tcp=0.045s tls=0.112s ttfb=10.081s total=10.084s
gateway upstream_status=504 upstream_response_time≈10.0s
~~~

**Valid observation:** client received HTTP 504 after ~10 seconds; connect/TLS on this run finished quickly; gateway logged waiting ~10 seconds on upstream. **Not yet concluded:** “firewall is dropping packets” or “raising timeout will fix everything.”

**Low-impact path:** pull request IDs for 504s, inspect upstream connection logs, queue/backend latency, gateway deadlines, and per-endpoint latency distributions. Compare with passing requests. If extra measurement is needed, send **one** safe read GET along the same path with proper timeouts and no auto-retry; never run load tests on a failing system just to measure.

**Changes to weigh after evidence:** slow processing/queuing or timeouts misaligned with SLA. Raising timeouts can make clients wait longer, hold sockets open longer, and fail to help clients with shorter deadlines than the gateway.

### Scenario C — After Certificate Replacement, Some Clients Report TLS Errors

Initial info: older mobile clients report `certificate verify failed`, while newer browsers connect fine.

**Priority:** preserve exact TLS message and deploy timestamp; read certificate chain/SAN config and gateway logs; inspect system clock, SNI, and trust store of **affected clients**. Run one authorized handshake/HTTPS probe with proper TLS verification. Avoid editing/deleting trust stores or enabling `--insecure` in production as a “workaround.”

**Limitation:** newer browsers succeeding does not prove all clients share trust stores, TLS versions, or paths to the same load balancer backend. Do not roll certificates again without recording the old cert, presented chain, and serving endpoint map.

### Scenario D — “Restart Cleared Errors, So Bug Must Be in the Process”

Info: after restarting the API, timeout rate dropped for 15 minutes and then climbed back.

**Observation:** temporary symptom relief after an operation. **Competing hypotheses:** connection leaks, queue buildup, slow upstream dependency, refreshed caches, or shifting traffic. **Next step:** capture connection pool, worker queues, socket counts, backend/upstream metrics, and request traces **before the next restart** if the system allows. If restarting is required to protect users, save a quick snapshot and monitor metrics immediately afterward; never treat restarts as root-cause proof.

## 8. Applied Exercises and Answers

### Exercise 1 — Pick the First Action

An HTTPS service sees 30% failing requests over 10 minutes; operations proposes four actions:

- A. Restart all API instances.
- B. Increase client retries from 1 to 10.
- C. Inspect request IDs, error code distribution, and gateway/backend logs over time.
- D. Disable TLS certificate verification.

**Answer:** choose **C** to locate the fault with minimal impact. A wipes in-memory state signals, B can amplify load, and D degrades connection security. If impact demands immediate recovery, emergency mitigation may run alongside, still requiring a minimal snapshot, stop criteria, and an owner.

### Exercise 2 — One Test Says DNS Works; Is That Enough?

`nslookup api.example.test` returns an address while `curl` reports `Could not resolve host` on the same machine. Can you conclude cURL is broken or the server is down?

**Answer:** no. The two tools can differ in resolver selection, proxy, search suffixes, caches, or IPv4/IPv6 handling. Save verbatim outputs of both, verify exact name/port/URL passed and the DNS/proxy config cURL actually uses, then run one controlled re-test. Do not rush to edit DNS or flush caches.

### Exercise 3 — Pick Evidence Before Changing Timeout

Client disconnects after 5 s, gateway has a 10 s upstream timeout, and backend returns success after 8 s. A colleague suggests raising gateway timeout from 10 to 20 s.

**Answer:** this change **does not directly solve** the client’s 5-second deadline: even if the gateway waits 20 s, the client may already have closed the connection. Correlate the same request ID and timings across all three tiers; identify SLA, which deadline governs, why the backend takes 8 s, and retry/load impacts. Decide changes only with connection analysis and evaluation metrics.

### Exercise 4 — Proving After a Change

You switch one DNS resolver in a canary group, and HTTPS tests all succeed. What can you state?

**Answer:** “Tests from the canary group with the new config succeeded during the check window; this supports a resolver-related hypothesis.” To assert root cause, preserve prior DNS data, know the exact hostname/IP used, compare canary conditions with the failing group, monitor long enough cycles, and rule out simultaneous changes. Canary success does not automatically prove every group has recovered.

## 9. Incident Handover Checklist

- [ ] Preserved **verbatim error messages**, keeping exit codes, HTTP status, measured timings, and configured timeouts distinct.
- [ ] Recorded **UTC timestamps, vantage points, paths, hostname/IP/port, request IDs**, and real affected user scope.
- [ ] Collected existing baseline logs/metrics/configs before restarting, changing DNS, editing routes/ACLs, raising timeouts, or flushing caches.
- [ ] Every test had a clear question, bounded request/packet count, authorized endpoint, and stop criteria.
- [ ] Started by **reading available data** and running **one small targeted test**, expanding only when needed.
- [ ] Documented limits of each tool, especially ping, traceroute, DNS lookup, TCP probe, TLS, and HTTP.
- [ ] Avoided retry storms, unplanned load tests, global debug logging, or unbounded pcaps during incidents.
- [ ] Prior to changes, documented prior state, scope, success criteria, rollback conditions, and before/after comparison method.
- [ ] Protected and redacted sensitive data in logs, commands, screenshots, and packet captures.
- [ ] Final conclusions are strictly proportional to evidence; **symptom recovery** is recorded separately from **confirmed root cause**.

**Core takeaway:** a good check produces evidence that narrows the cause while preserving the state under investigation. Every change must answer: *Why change it? What will prove it worked? And if it is wrong, how do we restore the system to its prior state?*
