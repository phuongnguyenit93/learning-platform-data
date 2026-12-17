# Diagnostics Based on Hypotheses, Tests, and Verifiable Evidence

When users say "the network is down", that is only a **symptom**, not yet the cause. The very same message *unable to reach service* can stem from DNS returning the wrong address, the client selecting the wrong route, a blocked TCP connection, an invalid TLS certificate, a proxy returning an error, or a backend application responding too slowly. Editing DNS, opening firewalls, or restarting services without evidence might temporarily hide the symptom while simultaneously wiping out traces and creating new incidents.

In network diagnostic thinking, the objective is moving from guesswork to a verifiable chain: **observation → hypothesis formulation → test design → evidence collection → cross-checking → updating conclusions**. This approach applies from personal laptops, corporate networks, and VPNs to services running in containers or the cloud.

## 1. Distinguishing Symptoms, Hypotheses, and Evidence

| Component | Question to Answer | Example with `https://api.example.net/health` |
|---|---|---|
| **Symptom** | What was actually observed? | From the office network, 8/10 requests return HTTP 504 after ~5 seconds; no errors recorded from other networks. |
| **Hypothesis** | Which mechanism *could* produce this symptom? | Connections from the gateway to a backend are timing out. |
| **Prediction** | If the hypothesis holds, what signal will we see? | Clients still establish TCP/TLS with the gateway; gateway logs show upstream timeouts. |
| **Test** | What can check the prediction? | Measure each stage with `curl`; check gateway logs by request ID; try reaching the backend from the gateway itself. |
| **Evidence** | Measured data with source and timestamp? | `http_code=504`, time to first byte ~5 s; log `upstream connect timeout` on the same request ID. |
| **Interim conclusion** | Which part does evidence support or refute? | Client → gateway path worked for that test; isolate the gateway → backend leg. |

A well-structured statement looks like: **"Because observations A and B were recorded at the same time, hypothesis H fits better; the next test C will distinguish H from the remaining hypothesis."** Avoid declaring "must be firewall" just from seeing a timeout: timeout describes an *outcome*, not the device or component causing it.

**A useful hypothesis must be falsifiable.** For instance, "the network has issues" is too broad to lead to clear tests. "Internal DNS returns an old IP for the service name" is sharper: if the service name consistently resolves to the verified IP on the exact same resolver, there is reason to lower that hypothesis's priority (while still considering caches, multiple records, and subsequent attempts).

## 2. Seven-Step Diagnostic Workflow

### Step 1 — Quantify the phenomenon

Record **who, where, accessing what, over which protocol, starting when, how frequently, and with what impact**. Replace "API is very slow" with "`GET /health` over HTTPS has p95 around 6 seconds across 20 tries from VPN at 09:10–09:15 ICT; normally under 300 ms." If only a few tries were run, state the exact sample count and do not call it a reliable p95.

Also describe **blast radius**: one host or many hosts, one subnet or the entire network, IPv4 or IPv6, one domain or all domains, one URL or the whole service, continuous or intermittent. For intermittent errors, record success count over total attempts and measurement duration.

### Step 2 — Establish a control case and baseline

Find at least one comparable working case: the same URL from another network, the same host to another endpoint, the same service prior to the incident, or the same request to another backend. The *baseline* should come from measurements or monitoring metrics, not gut feel.

When comparing, try changing only **one variable**: client location, DNS resolver, destination IP, or network path. Hold constant the hostname, port, protocol, HTTP method, path, relevant headers, login state, and approximate measurement time. Comparing VPN access against 4G while also changing account and URL makes it hard to tell which variable caused the difference.

### Step 3 — Sketch the minimal dependency chain

A typical HTTPS request traverses these logical hops:

```text
Client application
    │
    ├─ Name resolution: DNS / local cache / hosts file
    ├─ Select source IP, interface, and route
    ├─ Traverse NAT, firewall, VPN, proxy, load balancer (if present)
    ├─ TCP handshake to target port
    ├─ TLS handshake: SNI, certificate, CA, hostname
    ├─ HTTP: Host, path, authentication, status code
    └─ Gateway → upstream/backend → downstream dependencies
```

This diagram does **not** mean every flow passes through every component. For instance, an HTTP proxy may resolve the target name itself; a VPN may use split DNS; HTTP/3 uses QUIC over UDP instead of TCP. Thus first verify the test's actual path: is there a proxy, which IP is connected to, is IPv4 or IPv6 used, and which protocol is negotiated?

### Step 4 — List competing hypotheses

Prioritize hypotheses that explain **both the failure and working cases**. No need to list dozens of causes; usually 3–5 distinguishable hypotheses suffice to begin. Rank priority by fit with impact scope, existing evidence, cost, and test safety.

### Step 5 — Choose high-discrimination tests

A good test produces different outcomes if different hypotheses hold. For example, an unanswered `ping` **cannot distinguish** an offline host from filtered ICMP. In contrast, establishing TCP to port 443 from the exact failing host is concrete evidence that TCP connectivity to that target works *at the time of testing*. One successful test does not prove all connections, all backends, or all times are healthy.

Ask beforehand: "If I get result X, which hypotheses do I rule out? If I get Y, where do I check next?" If you cannot answer, the test may generate extra data without reducing uncertainty.

### Step 6 — Record traces and correlate multiple sources

Save timestamps with timezone, measurement point, exact command and flags, target IP/hostname, error codes, timings, matching logs, and request/trace IDs if available. Prefer **independent evidence**: client results, reverse proxy logs, backend logs, and packet observations at both ends. Two log lines from the same source are not always two independent confirmations.

### Step 7 — Update conclusions before intervening

Distinguish three tiers: **confirmed**, **supported but alternatives not eliminated**, and **insufficient data**. When a config edit is needed, document the change, expected recovery signal, rollback plan, and how to check for side effects. After fixing, repeat the initial test on both affected and control groups; do not take a single successful `curl` as proof an intermittent issue is gone.

## 3. Build a Hypothesis Matrix Before Running Commands

Suppose a client cannot open `https://api.example.net/health`. The table below shows which tests distinguish causes:

| Hypothesis | Prediction If True | Test and Evidence to Gather | What **Cannot** Be Concluded Yet |
|---|---|---|---|
| **H1 — Wrong, failing, or inconsistent DNS** | Returned IP differs from verified record; `SERVFAIL`/`NXDOMAIN`; or error varies by resolver. | `dig`/`nslookup`; check status code, TTL, CNAME, A/AAAA; compare resolvers and control host. | Different IPs are always wrong: CDN, load balancing, and split-horizon DNS can legitimately vary. |
| **H2 — Route, firewall, or TCP issue** | TCP handshake fails to complete or traffic takes wrong route from failing location. | Check routes, `nc`/`Test-NetConnection`, capture SYN/SYN-ACK at appropriate points. | `ping` timeout does not prove TCP/443 is blocked; a timeout alone does not identify which firewall failed. |
| **H3 — Invalid TLS** | TCP connects yet TLS fails verification, hostname, cert validity, or negotiation. | `openssl s_client` with SNI and hostname check; `curl -v` keeping cert checks enabled. | Never use `curl -k` and conclude TLS is fixed; that flag skips verification. |
| **H4 — HTTP/gateway/backend error** | TCP and TLS succeed yet return 5xx, slow replies, or drops mid-request. | Capture HTTP status, latency, response headers, request ID; inspect gateway and backend logs at the same time. | HTTP 504 alone does not pinpoint app, upstream network, or timeout limits as final cause. |
| **H5 — Client- or proxy-only fault** | Other hosts/networks succeed; failing client has different proxy, cache, protocol version, or policy. | Compare `curl -v`, proxy env vars, VPN, hosts file, IPv4/IPv6, and control host results. | Success from another network does not prove the failing path is clear. |

Multiple hypotheses can hold at once. For instance, DNS selects the IP of a failing node, and that node also has a TCP issue. This method serves to **narrow layer by layer**, rather than forcing a single cause upfront.

## 4. Layer-by-Layer Practical Test Kit

The name `api.example.net`, address `203.0.113.10`, and internal IPs below are **illustrative values only**; substitute addresses belonging to authorized systems. Run commands at the **exact location of failure** before moving to gateways or control hosts.

### 4.1. DNS: Verify Answer, Answering Source, and Cache

On Linux/macOS with `dig`:

```bash
dig api.example.net A +time=2 +tries=1
dig api.example.net AAAA +time=2 +tries=1
dig @10.0.0.53 api.example.net A +time=2 +tries=1
getent ahosts api.example.net           # Linux: inspect result via OS NSS
```

On Windows:

```powershell
nslookup api.example.net
Resolve-DnsName api.example.net -Type A
ipconfig /displaydns
```

Record the active resolver, response code (`NOERROR`, `NXDOMAIN`, `SERVFAIL`), IPs, TTL, timestamp, cache state, and CNAME chain if any. `dig` queries DNS directly, whereas applications may use hosts files, runtime caches, DNS over HTTPS, or proxies; thus `dig` output does not always match the application's resolution path. If multiple A/AAAA addresses exist, inspect the IP **actually chosen** when the request failed.

To separate a DNS issue from an issue at a specific IP, pin a name → IP mapping for a single HTTPS test:

```bash
curl -v --resolve api.example.net:443:203.0.113.10 \
  --connect-timeout 3 --max-time 10 https://api.example.net/health
```

`--resolve` keeps the hostname in the URL so it still sends matching HTTP Host and TLS SNI while explicitly choosing the IP for direct connection. Check beforehand whether `curl` uses a proxy; when a proxy is active, resolution and connection origin can shift, invalidating the comparison. Success when pinning an IP only **supports** a resolution/routing hypothesis; still check DNS, individual node health, and network policy.

### 4.2. IP, Route, and TCP: Test the Exact Service Port

On Linux:

```bash
ip -br addr
ip route get 203.0.113.10
nc -vz -w 3 api.example.net 443
```

On Windows PowerShell:

```powershell
ipconfig /all
route print
Test-NetConnection api.example.net -Port 443 -InformationLevel Detailed
```

`ip route get` tells you the route, interface, and source IP the kernel intends to use for that target; it does not confirm intermediate devices will forward successfully. Succeeding with `nc` or `Test-NetConnection` confirms **TCP connect** at measurement time, without proving TLS/HTTP works. `connection refused` typically indicates a rejection signal was received, unlike a timeout with no reply; both still require NAT, ACL, proxy, and repeat-attempt context.

`ping` and `traceroute` help when replies return, yet ICMP can be filtered, rate-limited, or follow a different path than TCP. Do not use a `*` at an intermediate hop as proof that device drops traffic to the target.

### 4.3. TLS: Separate Connectivity Failure from Verification Failure

```bash
openssl s_client -connect api.example.net:443 \
  -servername api.example.net \
  -verify_hostname api.example.net \
  -verify_return_error -brief </dev/null
```

Check TLS version, certificate chain validation, hostname, and exact error (`certificate has expired`, `hostname mismatch`, `unknown ca`, `handshake failure`, etc.). `-servername` sends SNI so the target device picks the right certificate. If TLS terminates at a load balancer, this test evaluates only **client → TLS termination point**, not the separate connection from load balancer to backend.

Do not disable certificate checking just to obtain an HTTP 200: that alters the test condition. If you must run an unverified test to isolate an issue, explicitly record that result **does not prove a secure TLS connection** and never use it as an official fix.

### 4.4. HTTP: Capture Status Code and Stage Timings Together

```bash
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'ip=%{remote_ip} code=%{http_code} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.net/health
```

The timing fields are **cumulative timestamps from request start**; for example, `time_appconnect` marks when TLS finished, not the TLS handshake duration by itself. `time_starttransfer` includes all preceding steps up to the first response byte. Differences between timestamps locate which phase stretched. `code=000` usually means no valid HTTP code was received—check the `curl` error instead of treating it as a server status code.

On Windows PowerShell, use `curl.exe` to avoid confusion with the `curl` alias in some versions; to discard output, use `-o NUL` instead of `/dev/null`. For errors needing header analysis, add `-v` or `-D -` and record error codes and request IDs if present. Always strip cookies, tokens, Authorization headers, and personal data before sharing logs.

An HTTP 200 on `/health` only proves that endpoint replied under test conditions; it does not guarantee other endpoints, databases, or login flows are healthy. Similarly, HTTP 401/403 may prove traffic reached the HTTP layer, yet requires checking authentication logic and access policy before blaming the network.

## 5. Practice Case: From "Cannot Reach API" to Upstream Isolation

**Hypothetical context:** At 09:15 ICT, users in an office report `https://api.example.net/health` is intermittently slow and returns 504; a group on another network sees no errors. Verified architecture has a reverse proxy/gateway in front of two backends `10.10.5.12:8080` and `10.10.5.13:8080`.

**Question to solve:** Where is the failing leg, and what data is strong enough to falsify the remaining hypotheses?

| Test Sequence | Illustrative Result Recorded at 09:15–09:17 ICT | Post-Test Interpretation |
|---|---|---|
| 1. Compare 10 tries from office and control network | Office: 4/10 HTTP 504; control: 0/10 errors. | Difference worth investigating; small sample, cannot yet blame office network. |
| 2. Cross-check DNS and actual target IP | Successful/failed tries both picked `203.0.113.10`; record matches verified config. | Lower priority of H1 for tested runs; does not completely rule out time-varying changes. |
| 3. Measure TCP/TLS on failing runs | TCP connected in ~0.04 s; TLS verified in ~0.11 s. | Client → TLS gateway leg completed on those runs; H2/H3 do not directly explain 504. |
| 4. Record HTTP and request ID | `code=504`, `first_byte≈5.1s`; `x-request-id: req-42` on a failing run. | HTTP response came from gateway/proxy after wait; correlate server-side logs. |
| 5. Inspect gateway log for `req-42` | `upstream=10.10.5.12:8080`, `upstream_connect_timeout` after 5 s; similar requests to `.13:8080` succeed. | Stronger isolating evidence on gateway → backend `.12` connection. |
| 6. Probe from gateway host/network namespace to each backend | TCP to `.12:8080` times out; to `.13:8080` succeeds at the same time. | Increases confidence in `.12`/path-to-`.12` fault zone; unclear yet if process, host firewall, or network path. |

Thus, the conclusion **proven within test scope** is: client-to-gateway flow completed DNS, TCP, and TLS and received HTTP 504; gateway output and matching logs point to failure connecting to upstream `10.10.5.12:8080`. There is insufficient evidence to write "firewall blocked" or "backend dead".

To advance toward root cause, gather evidence right at both ends of the gateway → `.12` leg:

```bash
# On gateway: check route and test exact backend port
ip route get 10.10.5.12
nc -vz -w 3 10.10.5.12 8080

# On backend .12: check whether a process is listening on port 8080
ss -lntp '( sport = :8080 )'

# Capture at one end, with authorization; observe only 20 relevant packets
sudo tcpdump -ni any -c 20 'host 10.10.5.12 and tcp port 8080'
```

If the gateway sends repeated `SYN` packets without seeing `SYN-ACK`, observe further at the backend or intermediate devices: does the backend receive `SYN`, does it reply, and does the reply return along the right path? If the backend has no listening process, the outcome may be `RST`/connection refused; if packets drop in between, only `SYN` retransmissions may appear. **A single capture at one point does not by itself identify where packets drop.** Captures and logs must match in time window, addresses/ports, and ideally request ID or connection tuple.

Only once the exact failing event is found should you consider fixing relevant config or processes. After changing, re-measure both client groups, both backends, and error rates over a window long enough to cover the original intermittency.

## 6. Making Evidence Comparable and Reproducible

A good measurement record contains these six groups of information:

1. **Context:** ISO 8601 timestamp with timezone offset, host/namespace/VPN tested, source subnet/IP if permitted to record, tool versions.
2. **Target:** hostname, IP actually used, port, protocol, HTTP method/path; proxy, SNI, IPv4/IPv6 details if relevant.
3. **Test:** exact command and timeout, retry, or DNS override flags; avoid saving tokens or passwords.
4. **Raw output:** return code, standard error, DNS/TCP/TLS/HTTP timings, headers/request ID, matching log snippet or capture.
5. **Control:** result on a healthy case, measured close in time and keeping fixed variables consistent.
6. **Interpretation:** supported/falsified hypotheses, confidence level, and remaining open questions.

Example short log suitable for pasting into an incident ticket:

```text
2026-12-08T09:16:12+07:00 | src=office-client-03 | proxy=none
target=api.example.net:443 | resolved=203.0.113.10 | GET /health
tcp=0.041s | tls=0.113s | first_byte=5.120s | http=504
request_id=req-42 | gateway_upstream=10.10.5.12:8080
gateway_log=upstream_connect_timeout | comparison=10.10.5.13:8080 OK
assessment=client->gateway OK for this attempt; gateway->.12 timeout
next=observe SYN/SYN-ACK at gateway and backend .12 during same failure
```

Hostnames and internal addresses in reports should follow organizational sharing rules. For sensitive incidents, store raw logs in access-controlled storage and redact credentials and user data in shared copies. Time accuracy matters greatly: clocks drifting by a few minutes across two hosts can break log correlation, so check time synchronization before inferring event order.

## 7. Common Reasoning Traps

| Trap | Why It Leads to Wrong Conclusions | How to Fix |
|---|---|---|
| Running one command and naming the cause | A single observation often fits multiple mechanisms. | State at least two competing hypotheses and find a discriminating test. |
| "Ping failed, must be network down" | ICMP may be blocked even while TCP/HTTPS works. | Test the exact service protocol/port and compare a working case. |
| "DNS returned a different IP so it's wrong" | CDNs, internal DNS, multiple A/AAAA records, and load balancing legitimately vary. | Compare against verified expectations and the IP actually used by the client. |
| "TCP 443 is open so the service is healthy" | TCP connect does not check certificates, HTTP, app, or upstream. | Continue testing TLS, status/latency, and server logs. |
| "HTTP 504 proves the backend is down" | Timeouts can also stem from ACLs, routes, connection pools, or gateway limits. | Correlate request ID, probes from gateway, and dual-ended captures. |
| Changing multiple configs at once | Unclear which variable improved or worsened the situation. | Make one deliberate change at a time; save before/after results. |
| Ignoring proxies, VPNs, caches, IPv6 | Test does not follow the same path as the real app. | Record the actual connection path, matching protocol and environment. |
| Disabling TLS verification to "fix" errors | Hides auth/trust failures and can create security risks. | Inspect CA, hostname, SNI, system clock, and certificate chain. |
| Concluding from one successful attempt | Intermittent, per-node, or load-dependent faults may not appear yet. | Repeat within safe bounds, logging error rate, duration, and IP/backend per attempt. |

**Prefer safe, bounded tests.** Set clear timeouts, cap retry counts, avoid adding load to struggling systems; only capture packets, read logs, or test from systems you are authorized to use. Do not leave verbose debug logging running on production services without assessing impact.

## 8. Self-Check Practice

**Scenario A:** Users report "DNS error" because the browser won't open `https://shop.example.net`, yet `dig` returns a valid IP and `Test-NetConnection` to port 443 succeeds. `curl -v` displays `SSL certificate problem: certificate has expired`.

- Which hypothesis is best supported? **TLS certificate verification failure** along the path used by `curl`.
- Is there enough data to say DNS has zero issues? **Not yet**; however, the connection reached TLS in this run, so DNS does not explain the observed certificate error.
- Next test? Check system date, certificate chain, hostname/SNI, the cert served at the actual IP, and compare with a healthy client; do not use `-k` as a fix.

**Scenario B:** One pod cannot reach `10.20.0.50:5432`, while another pod in the same cluster connects fine. `ping` fails on both pods, while TCP connection succeeds on the control pod.

- Which evidence is most useful? **TCP test on the exact port** from each pod close in time, recording node, namespace, source IP, routes, and relevant network policies.
- Can you conclude "database is dead"? **No**, since at least one pod connects; check path, policy, identity, and server-side logs.
- Why is `ping` output of little value? Neither the healthy pod nor the failing pod receives ICMP replies, so the test fails to distinguish the two states.

## 9. Checklist Before Closing Root Cause

- [ ] Reproducible failure description with time, location, target, frequency, and impact level.
- [ ] Healthy control comparison controlling for important differing variables.
- [ ] At least two hypotheses with distinct predictions, including falsification conditions.
- [ ] Tests traverse the true path: DNS, IP, route, proxy, TCP/UDP, TLS, HTTP as applicable.
- [ ] Results include raw data, timestamp/timezone, and identifiers for log or packet capture correlation.
- [ ] Conclusion asserts only evidenced legs; unknowns are recorded as next tests.
- [ ] If intervened, before/after metrics exist and both failing and control cases were verified.

The crux of hypothesis-driven diagnostics is that **every test must change our understanding of the incident**. A solid negative result rules out an unfitting line of inquiry; a positive result must be backed by matching traces. When evidence is cross-checked across client, network infrastructure, and server, isolating causes becomes faster and far more reliable than changing configurations by guesswork.
