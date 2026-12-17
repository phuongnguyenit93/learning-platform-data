# Distinguishing Observed Results from Unproven Conclusions

## Lesson Objectives

In the **Fault Isolation Workflow** chapter of the **NETWORK_TROUBLESHOOTING** module, the most important skill is not memorizing lots of network commands, but knowing **what the evidence allows you to state and what remains only a hypothesis**. Diagnosing from symptoms through DNS, IP addressing, routing, TCP, TLS, and HTTP must rest on cross-checkable measurements, packets, and logs; changing configurations by guesswork often erases causal traces and causes further disruption.

After this lesson, you will be able to:

- Classify statements into **observation**, **scoped interpretation**, **hypothesis**, **verified conclusion**, and **action**.
- Recognize reasoning leaps that exceed what a network test can prove.
- Write falsifiable hypotheses, design tests separating multiple causes, and update conclusions as new evidence arrives.
- Record context, timestamps, commands, outputs, and measurement limits so colleagues can verify independently.
- Turn a “must be DNS/firewall/backend” discussion into an evidence-based investigation workflow.

## 1. Separating Five Often-Mixed Statement Types

Imagine a user reports: “Cannot access the admin portal; DNS must be broken.” This is **a symptom** paired with **a hypothesis**, not a conclusion.

| Statement type | Example | Recognition criteria |
| --- | --- | --- |
| **Reported symptom** | “Users in office A cannot open the page at 09:20.” | Describes experience; conditions and scope still need verification. |
| **Observation / measurement** | “Calling `curl` from machine A at 09:22 returned exit code 6, no HTTP status.” | Has source, timestamp, test action, raw result; others can re-check it. |
| **Scoped interpretation** | “This attempt could not resolve the hostname along the resolution path cURL used.” | Interprets closely to what the measurement shows; avoids premature blame. |
| **Hypothesis** | “Machine A uses the wrong DNS resolver or the record is misconfigured in the internal view.” | A *plausible* explanation; must have a test capable of falsifying it. |
| **Evidenced conclusion** | “Machine A points to resolver X; X returns NXDOMAIN, whereas the properly assigned resolver Y returns a valid record; fixing resolver config on machine A makes repeated calls succeed.” | States full scope, controls, and evidence linking phenomenon to cause. |

**Action** is a sixth category to record separately: “switch client back to resolver Y.” An action may alleviate symptoms without proving the initial hypothesis; for example, restarting a process can simultaneously clear caches, stale connections, and queues.

### Language Principles in Reports

- Write **“observed”** or **“measured”** for sourced results; quote error codes **verbatim** when needed.
- Write **“consistent with hypothesis”** or **“requires verification”** for unverified inferences.
- Write **“confirmed within scope…”** only when backed by strong tests or logs; state device, path, timestamp, and exceptions clearly.
- Avoid words like **“definitely”**, **“system-wide”**, or **“always”** based on a single measurement from one spot.

Example statement correction:

> **Overstated:** “Ping timed out, so the firewall is blocking the entire network.”  
> **Measured:** “ICMP Echo from the test machine received no replies in 4 attempts. TCP/443 connectivity has not been tested yet; correlate with HTTPS requests to the same target.”

Negative evidence, such as “no log line seen,” demands special caution: the system may sample logs, have clock skew, search the wrong request ID, log at another layer, or not have logged during that window.

## 2. Each Tool Sees Only Part of the Path

An HTTPS request typically depends on many layers, yet each tool measures only one slice:

~~~text
Client
  │
  ├── DNS / hosts / cache: find address for hostname
  │
  ├── IP / routing / NAT / firewall: forward packets toward destination
  │
  ├── TCP: establish connection to a port
  │
  ├── TLS: handshake, select SNI, validate certificate
  │
  └── HTTP: send request, receive status/headers/body
          └── application, database, dependent services…
~~~

| Observed result | What can be asserted | What **cannot** be concluded alone | Next verification check |
| --- | --- | --- | --- |
| `nslookup` returns an IP address | The queried resolver returned a DNS answer at that time. | Destination is reachable; all clients share that DNS; answer is always right. | Check which resolver the app uses, which IP cURL connects to, A/AAAA, and other environments. |
| `ping` gets no Echo Reply | No ICMP Echo reply was received during that test. | Server is dead, TCP/443 is blocked, DNS failed, or entire path is down. | Test TCP/443 or HTTPS for the real service; check ICMP policy. |
| `traceroute` / `tracert` shows `* * *` hops | Expected TTL/ICMP replies did not arrive from those hops. | That router drops app data; subsequent hops are definitely unreachable. | Verify whether destination is reached, compare TCP probes and reverse trace if authorized. |
| TCP/443 connection succeeds | A TCP connection was established to the endpoint the tool chose. | TLS is valid; HTTP or app works; access to every backend is open. | Test TLS with exact hostname/SNI, then HTTP. |
| TLS handshake succeeds | TLS negotiation for that test connection completed. | Certificate is valid for all clients; backend is healthy; API returns right data. | Verify name/cert under client policy and send an HTTP request. |
| `curl` receives HTTP 200 | Received an HTTP 200 response for the **tested request**. | Business flow always succeeds, data is accurate, other users see no errors. | Inspect body/JSON, request ID, app flow, and affected client set. |
| `curl` receives HTTP 504 | An HTTP component returned Gateway Timeout. | Definitely a DNS or TCP failure; definitely a dead backend. | Identify which component issued 504, inspect upstream status, request ID, and proxy/backend timings. |
| `curl` reports `http_code=000` | No valid HTTP status was received by cURL in that run. | Server returned “HTTP 000” — **000 is not an HTTP status code**. | Read exit code, stderr/verbose output, and timing milestones to pinpoint failing stage. |

A path can be **healthy at lower layers yet fail at upper layers**: DNS resolves, TCP connects, TLS handshakes, yet HTTP returns 503. Conversely, receiving HTTP 503 proves traffic traveled far enough to yield an **HTTP response** over the used path; you should not jump to claiming DNS itself is down.

## 3. Distinguishing Correlation, Indicators, and Cause

The three statements below carry very different evidential weight:

1. **Correlation:** “The spike in HTTP 502 errors coincided with the new release deployment.”
2. **Evidenced hypothesis:** “Gateway logs show failing requests hitting the newly deployed upstream pool; the deployment may be causing upstreams to reject connections.”
3. **Confirmed cause:** “Request IDs of failing attempts all logged `connection refused` connecting to the new upstream; the new app was not listening on the configured port. After fixing the port, tests along the same path succeeded and the 502 rate returned to baseline.”

Event A happening before B is **not sufficient** to prove A caused B. Coincident timing may stem from traffic shifts, DNS cache expiration, failover, another network path, or a dependency. Look for the **mechanism** linking cause to symptom and a control test ruling out competing explanations.

### Keeping a Simple “Evidence Ledger”

| ID | Statement | Type | Source and time | Limits / reliability |
| --- | --- | --- | --- | --- |
| E1 | Client A gets `curl: (6) Could not resolve host` | Observation | cURL stderr, 02:10 UTC | One machine, one run; client B’s DNS path unknown |
| E2 | Internal resolver returns NXDOMAIN for target hostname | Observation | `nslookup`, 02:11 UTC | Reflects only queried resolver; may reflect cache/view |
| H1 | Current resolver has misconfigured internal zone | Hypothesis | Inferred from E1, E2 | Needs check against right resolver and client config |
| E3 | Same machine querying right resolver receives valid address | Observation | Control query, 02:13 UTC | Does not yet prove HTTPS request succeeds |
| C1 | DNS fault on client A’s resolution path | Conditional conclusion | E1–E3 plus config | Still needs exact evidence of which resolver the app uses to confirm final cause |

**Rule:** every conclusion in a report must trace back to recorded evidence. When new data contradicts a hypothesis, update or discard the hypothesis—never bend the interpretation to “save” the initial conclusion.

## 4. Writing Falsifiable Hypotheses

A useful hypothesis states **mechanism**, **observable prediction**, and **results that would weaken it**.

| Hypothesis | If true, what do we expect to observe? | What evidence would weaken it? |
| --- | --- | --- |
| H1: client uses a resolver lacking the internal zone | Queries via current resolver fail; environment’s standard resolver returns record. | Both resolvers return the same valid address and app actually uses the standard resolver. |
| H2: port 443 is blocked between client and destination | TCP SYN is sent with no SYN-ACK or a reject signal arrives, matching network policy logs. | TCP 3-way handshake completes to exact IP/port over same network path during failure window. |
| H3: TLS certificate name mismatch | Client receives hostname verification error; cert SAN does not cover requested name. | Client uses hostname matching SAN, cert verification passes against same endpoint and trust store. |
| H4: gateway cannot wait on backend | Gateway has request ID, upstream timeout, or wait duration near gateway deadline. | Gateway never receives matching request, or evidence shows client fails before sending HTTP request. |

You do not need to run *every* test at once. Pick the test that **most clearly discriminates** between two or more competing hypotheses, prioritizing safe, small, comparable read-only tests.

A pragmatic rule: **one change at a time, same test context**. If you simultaneously change DNS, turn off proxy, and raise timeouts and the system recovers, you know an improvement occurred, not which change produced it.

## 5. Evidence-Based Fault Isolation Workflow

### Step 1 — Lock Down Incident Context

Record UTC time and display timezone; user/machine/namespace; internal network or Internet; hostname, scheme, port, URL path; method; environment; version; proxy/VPN; frequency; verbatim error codes; request ID/trace ID; timeout/retry settings; and control test. Establish **who is affected and who is not** with real data.

For example, “only office A fails” must be verified with matching requests in A, B, and possibly on the same machine switched cleanly to another network. Different networks typically alter DNS, proxies, NAT, and security policies, so record everything that changed.

### Step 2 — Preserve Raw Results

Record the executed command or reproduction steps, exit code, stderr, HTTP status, relevant response headers, per-stage timings, and logs carrying request IDs. Never write just “test failed.”

Example cURL command on Linux/macOS to gather multiple signals in **one attempt**; substitute an authorized test endpoint for the URL:

~~~bash
curl --silent --show-error \
  --output /dev/null \
  --connect-timeout 3 --max-time 12 \
  --write-out 'http=%{http_code} remote_ip=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://example.org/'
printf 'curl_exit=%s\n' "$?"
~~~

On Windows PowerShell, use `curl.exe` to avoid PowerShell’s legacy alias:

~~~powershell
curl.exe --silent --show-error --output NUL --connect-timeout 3 --max-time 12 --write-out "http=%{http_code} remote_ip=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n" "https://example.org/"
$LASTEXITCODE
~~~

**Limitations:** the cURL timings above are **cumulative times from invocation start**, not independent stage intervals. `time_connect` measures until TCP completes; `time_appconnect` measures until TLS completes if used; `time_starttransfer` measures until the first byte and includes multiple wait sources, not backend execution time alone. DNS cache, connection reuse, proxies, and HTTP/2 can make some milestones tiny or 0. The example explicitly sets 3/12-second timeouts; note clearly if these differ from app config.

**Distinguish codes:** cURL can return **exit code 0 when HTTP status is 500/504**, because it successfully received an HTTP reply; `http_code=000` typically accompanies failures before a status arrives and **is not HTTP 000**. Keep three fields distinct: stderr, exit code, and HTTP status. Never pass `-k` / `--insecure` to hide certificate errors when investigating TLS.

### Step 3 — Organize Facts by Layer Without Jumping Straight to Cause

~~~text
Is there a hostname to resolve?
   │
   ├── Are DNS result and active resolver known?
   │      └── No → measure DNS, compare clients/networks
   │
   ├── Right IP and port? Evidence of TCP connection?
   │      └── No → measure TCP, routes, firewall logs
   │
   ├── HTTPS? TLS handshake and name/certificate validation?
   │      └── No → inspect TLS alerts, SNI, cert chain
   │
   └── Is there an HTTP response?
          ├── No → inspect timeouts, resets, proxies, and per-request logs
          └── Yes → inspect status, headers, body, gateway/upstream/backend
~~~

This tree shows **evidence-gathering order**, not an assumption every fault traverses all steps: a client connecting directly by IP may skip DNS; paths through an HTTP proxy may perform DNS/routing/TLS elsewhere; HTTP/3 uses QUIC over UDP instead of TCP. Record the actual protocol and topology of the request.

### Step 4 — Design Discriminating Control Tests

Suppose someone reports “DNS failed” because HTTPS won’t open; competing hypotheses are DNS, blocked TCP, wrong TLS cert, or the app returning HTTP 503.

| Test | Result and valid inference |
| --- | --- |
| `nslookup example.org` or `dig example.org` | Shows what one resolver returns. If an IP is returned, confirms only **that tool’s** resolution step; does not prove the HTTPS path. |
| `curl -v https://example.org/` | Shows remote IP, connection messages, TLS, and HTTP for **that specific run**. Redact Authorization/cookies before sharing traces. |
| `Test-NetConnection example.org -Port 443` on PowerShell | Tests TCP to selected IP/port; `TcpTestSucceeded: True` does not confirm TLS or HTTP response. |
| `tracert example.org` on Windows; `traceroute example.org` on Unix with tools | Helps visualize TTL/ICMP response path; unanswered hops do not prove app packets are blocked. |
| Correlate gateway/backend by **same request ID** | Can show whether gateway received request, upstream status/timing, client disconnects, and processing errors. |

If you suspect DNS returns the wrong IP, use cURL `--resolve` with a **verified, authorized target IP** to preserve hostname/SNI while overriding the address for one call:

~~~bash
# IP 192.0.2.10 below belongs to the documentation range:
# this is a syntax example, NOT a real endpoint.
curl --resolve 'api.example.test:443:192.0.2.10' \
  --connect-timeout 3 --max-time 12 \
  'https://api.example.test/health'
~~~

Substitute the real server IP after verification. Differing outcomes between the normal test and `--resolve` increase confidence in a DNS or destination-IP hypothesis, yet you must still consider load balancing, CDNs, proxies, TLS, and topology. `--resolve` overrides only cURL’s host/port mapping and does not simulate the application’s full DNS mechanism. Never casually bypass proxies or TLS checks.

### Step 5 — Cross-Check at Least Two Perspectives Before Concluding Cause

For example, a client times out at 5.002 s while the reverse proxy logs an upstream timeout at 10.015 s for the same request ID. These **do not necessarily contradict**: the client hit its deadline and disconnected before the proxy’s timer expired. Concluding “the server returned 504 to the user” is only valid if client-side evidence shows HTTP 504 was received.

To conclude a stage is slow, compare cumulative client timings against gateway/backend logs while watching for clock skew across hosts. If no ID exists, match by timestamp, method, path, source, and non-sensitive attributes, and document match confidence.

### Step 6 — Update Hypotheses and Decide the Next Step

After each test, record:

1. **New data**: raw outcome, where from, when.
2. **Which hypotheses strengthened or weakened**; why.
3. **Remaining limits**: does the result apply to all users or only one path?
4. **Next test**: cheap, safe, discriminating, and yields fresh evidence.

Propose configuration changes only when the mechanism is clear enough or controlled mitigation is required. When immediate mitigation is needed, label it **mitigation** and monitor results; root-cause investigation can continue.

## 6. Three Scenarios of Flawed Reasoning

### Scenario 1 — “Ping Failed, Server Must Be Dead”

Observed data:

~~~text
ping 192.0.2.25
Request timed out.

curl -sS -o /dev/null -w 'http=%{http_code} total=%{time_total}\n' https://example.org/
http=200 total=0.190
~~~

These are **two tests to potentially different destinations**. You *cannot* use `example.org`’s HTTP result to refute a connection failure to `192.0.2.25`. To compare, test the exact same service hostname/address, confirm the IP cURL picks, path, and timestamp.

If a TCP/HTTPS test to **that exact target 192.0.2.25** succeeds while ICMP Echo gets no reply, you have evidence that **ICMP does not reply while HTTPS service remains reachable** on that test path. Whether ICMP is filtered, rate-limited, or disabled on the server still needs config/log checks to confirm specifically.

**Lesson:** only tests measuring the exact endpoint, protocol, and timestamp serve as direct controls.

### Scenario 2 — “Returned 504, So Firewall Must Be Blocking”

Illustrative data:

~~~text
curl_exit=0
http=504
time_connect=0.041
time_appconnect=0.102
time_starttransfer=10.127
time_total=10.129
~~~

**Observation:** cURL connected and completed TLS on this call; an HTTP layer returned 504 after ~10.13 seconds. **Valid interpretation:** wait time until the first byte far exceeds connect and TLS stages. **Hypotheses to test:** gateway timed out waiting on upstream, backend processing is slow, upstream lost connectivity, or an intermediary layer enforced a deadline.

**Impermissible conclusion:** “the firewall is blocking all connections to the server.” To separate causes, obtain the request ID and gateway/upstream logs, inspect effective timeouts, gateway-to-backend connectivity, and backend handling time for that same request.

### Scenario 3 — “Switched DNS and Error Stopped, So DNS Was the Cause”

Observed data: after a technician simultaneously **changed DNS, disconnected VPN, cleared cache, and restarted the browser**, the user regained access.

This is an **outcome after multiple changes**, insufficient to isolate the cause. It could have been DNS, a VPN proxy, a stale TLS session, app cache, or a transient glitch that cleared on its own. Record timestamps and all changes; inspect prior/current DNS responses (if logs remain), access route, VPN config, and error history. When re-testing is needed, vary only one controlled variable in an authorized environment without re-breaking real users.

**Lesson:** improvement after an action does not automatically turn that action into a verified root cause.

## 7. Handover-Ready Investigation Log Template

~~~text
Incident: INC-2026-EXAMPLE (illustrative)
Impact: 8/12 clients in office A report unable to reach /health;
        office B clients still connect (measured at same time).
Time: 2026-12-08 02:20:00–02:25:00 UTC
Test source: client-A1; network office-A; proxy/VPN: ...
Destination: HTTPS api.example.test:443 /health; method GET
Measurement method / tool version: curl ...; connect timeout 3 s, max 12 s
Observation E1: request #1, curl exit=6; http=000; stderr='Could not resolve host'
Observation E2: configured resolver returned NXDOMAIN at 02:21 UTC
Observation E3: environment standard resolver returned internal IP at 02:22 UTC
Observation E4: (if any) query via actual application path ...
Hypothesis H1: client A uses a DNS resolver lacking the internal zone
Supporting evidence: E1, E2, E3
Unknowns: whether the app uses the same DNS resolver; whether cache is stale
Next test: verify resolver used by app and test HTTPS with exact IP/SNI
Decision: no broad config changes until verified
Owner / next update time: ...
~~~

In real operations documentation, replace all illustrative values with real measurements. Redact tokens, cookies, personal info, sensitive query URLs, and payloads before storing/sharing. Attach **request ID**, **UTC timestamp**, **measurement conditions**, and **attempt count** so others can read independently; never write “root cause identified” when you only have E1–E3 as in the example.

## 8. Self-Assessment Exercises with Answers

### Exercise A — Identify Statement Types

Classify each sentence below:

1. “The browser showed `ERR_CERT_COMMON_NAME_INVALID` opening `https://service.example.test` at 10:15.”
2. “The system is definitely under a man-in-the-middle attack.”
3. “The server or proxy certificate may mismatch hostname/SNI; check SAN, path, and trust store.”
4. “Inspecting the client TLS handshake showed the returned cert’s SAN omitted the requested hostname; the TLS vhost config pointed to the wrong certificate, and after fixing the certificate name, verified TLS connections succeeded against the same endpoint.”

**Answer:** (1) reported error observation, keep logs to verify; (2) conclusion **without sufficient evidence**; (3) hypothesis and check; (4) a defensible conclusion if backed by config evidence, TLS session capture, and proper re-test. A certificate name error does not by itself prove an attacker.

### Exercise B — Check Evidence Limits

You see `nslookup` resolve an IP and `Test-NetConnection` report TCP/443 succeeded, yet the application still fails. Can you state the application works? Choose the next checks.

**Answer:** No. Those two tools confirm only that query’s DNS answer and that run’s TCP connection. Check TLS verification for exact hostname/SNI, a real HTTP request with right Host/path/method, status/body, and application logs with request ID. If the app uses a proxy while your test tool went direct, re-measure along the app’s actual path.

### Exercise C — Is One 200 Log Enough?

The backend logs HTTP 200 at 11:00:07; the client reports a timeout at 11:00:05. The investigator writes “The user definitely received HTTP 200.”

**Answer:** No. Status 200 at the backend proves the backend generated or logged 200 per its logging point; it does not prove response bytes reached the client before deadline. Correlate **same request ID**, gateway timestamps, client disconnect state, socket writes, and client-side read outcome.

### Exercise D — Pick a Discriminating Test

From one machine, `curl` fails to connect TCP/443 to hostname X. You are weighing two hypotheses: H1 DNS returns the wrong IP; H2 IP is right but connection is blocked. Choose the next test.

**Suggested answer:** Record `remote_ip` or the target address cURL uses and compare against the expected record from the environment’s authoritative resolver; if a verified valid IP exists, run TCP/443 and HTTPS keeping Host/SNI constant toward that IP along an authorized path (e.g., via `--resolve`). If the verified IP still fails at TCP, H1 weakens and you proceed to routes, ACLs/firewalls, or listening services. If pinning the IP connects while normal resolution fails, inspect DNS/cache/split-horizon; still not enough basis to ignore proxy or load-balancing differences.

## 9. Pre-Conclusion Checklist

- [ ] I separated **user reports**, **raw measurements**, **inferences**, **hypotheses**, and **conclusions**.
- [ ] Every observation has source, timestamp, machine/network, hostname/IP/port, method, and test conditions.
- [ ] Tool error codes, HTTP status, configured timeouts, and actual durations are recorded as separate fields.
- [ ] I stated **what each test proves** and **what it does not prove**.
- [ ] I considered at least one competing hypothesis and a test capable of falsifying the primary hypothesis.
- [ ] I did not infer TCP/TLS/HTTP from ICMP, connectivity from DNS, or business success from HTTP 200.
- [ ] Client, gateway, and backend observations are matched by the same request ID or their uncertainty is stated explicitly.
- [ ] I distinguished **system recovery after a change** from **proving root cause**.
- [ ] All credentials and sensitive data were redacted before sharing logs or traces.

**Closing principle:** a solid diagnosis can always be traced backward from conclusion to measured facts and states which test could falsify it. When evidence is still lacking, writing **“unverified”** is a far more honest and useful engineering result than a cause asserted on intuition.
