# Changing One Variable at a Time to Test Hypotheses

## Lesson Objectives

After completing this lesson, you will be able to:

- Distinguish **observations**, **hypotheses**, and **controlled experiments** in network incident diagnosis.
- Select **one variable to change**, identify conditions that must be held steady, and choose the metric used to evaluate outcomes.
- Run safe tests with a baseline, controls, timestamps, evidence, and a way to return to the initial state.
- Interpret results within the boundaries of the test: know how far you have isolated the issue, and avoid asserting a cause before sufficient evidence exists.
- Apply the method across DNS, IP/routing, TCP, TLS, and HTTP layers, including systems with NAT, proxies, and load balancers.

This lesson belongs to the **Fault Isolation Workflow** chapter of the `NETWORK_TROUBLESHOOTING` module. The module’s goal is to build a diagnostic workflow from identifying symptoms and impact scope to measuring DNS, IP, routing, TCP, TLS, and HTTP. The guiding principle throughout is **using evidence to rule out hypotheses before changing configurations**.

## 1. Why Change One Variable at a Time?

Suppose an application cannot reach `https://api.example.com/health`. An engineer simultaneously switches the DNS resolver, disables VPN, turns off TLS certificate verification, and opens an extra firewall rule. Afterward, the request succeeds. The result only shows that **one or more changes in that group affected the outcome**; it cannot tell which change was necessary or whether the incident simply resolved on its own during testing.

A far more useful investigative approach is designing each test to answer **one concrete question**:

> Holding other conditions constant and changing only factor X, does metric Y change as predicted?

For example: “From the same client, same URL, same TCP/TLS protocol, and close in time, if I connect to IP A instead of IP B, does the error rate differ?” This question tests the hypothesis that the fault **is tied to the selected path or destination IP**. It is not yet enough to conclude backend A is broken, because changing the IP can also change the network route, load balancer, or firewall policy.

In network diagnosis, distinguish three activities:

| Activity | Examples | Purpose |
| --- | --- | --- |
| **Passive observation** | Reading logs, inspecting `ss`, packet captures, HTTP status statistics | Identify symptoms and event timelines without intentionally altering conditions. |
| **Active testing** | Calling the same URL with a pinned IP; querying two DNS resolvers in an isolated probe | Introduce one controlled condition into the system to collect more evidence. |
| **Operational change** | Modifying DNS, routes, firewalls, or timeouts serving real users | Intervene in the system; perform only with rationale, authorization, and a verification/rollback plan. |

**“Changing one variable” does not mean “modifying production config.”** Most hypotheses can be tested first with read-only commands, probe requests, or an isolated environment. When an operational change is unavoidable, limit scope, prepare rollback, and monitor impact.

## 2. Model of a Controlled Fault-Isolation Experiment

A good test consists of six components:

1. **Falsifiable hypothesis:** what is suspected of causing the fault and what prediction follows if true.
2. **Starting point (baseline):** description of current state and measurements prior to intervention.
3. **Variable changed:** a single option or parameter intentionally adjusted.
4. **Control conditions:** factors intentionally kept constant, or recorded if uncontrollable.
5. **Outcome metric:** what is observed, such as DNS answer, TCP handshake, TLS verification, HTTP status, latency, or error rate.
6. **Scoped conclusion:** whether the hypothesis is supported, refuted, or still inconclusive; points to the next measurement.

Execution flow:

```mermaid
flowchart TD
    A["Record symptoms and impact scope"] --> B["Collect baseline and evidence"]
    B --> C["State one testable hypothesis"]
    C --> D["Select one variable and control conditions"]
    D --> E["Test with bounds, save timestamps and results"]
    E --> F{"Does outcome match prediction?"}
    F -->|"Yes"| G["Increase confidence; check alternative hypotheses"]
    F -->|"No"| H["Refute or revise hypothesis"]
    F -->|"Missing data"| I["Improve measurement and retry"]
    G --> J["Restore if intervened, confirm state"]
    H --> J
    I --> D
    J --> K["Record conclusion and pick next diagnostic step"]
```

### 2.1. Record a Reproducible Baseline

Before testing, know accurately:

- **Source:** machine, app/pod, source IP, network location, VPN/proxy, environment, and where the command ran.
- **Destination:** FQDN or URL, actual connected IP, destination port, source port if observable; position before/after NAT or proxy.
- **Protocol:** IPv4/IPv6, TCP/UDP; TLS and HTTP version if verified.
- **Time:** ISO 8601 start/end timestamps with timezone, clock skew if known, attempt count, incident occurrence window.
- **Result:** exit code, verbatim error text, DNS answer, TCP/TLS/HTTP status, latency, and request/trace ID if available.

For example, recording “VPN machine A, `10.20.8.17`, `GET https://api.example.com/health`, TCP/443, `2026-12-08T09:42:17+07:00`, 6/10 timeouts, each with `remote_ip`” is far more useful than “network is flaky.”

If the fault is intermittent, measure multiple times over a short window under **identical conditions**, tallying successes and failures; never treat a single anomalous result as a firm baseline. There is no fixed sample size for every incident: pick enough repetitions to reveal a trend while avoiding adding load to a struggling system.

### 2.2. Write Hypotheses in Testable Form

A good hypothesis has three parts: **suspected cause → measurable prediction → condition that would falsify it**.

| Statement | Assessment |
| --- | --- |
| “Maybe the network is broken.” | Too broad; specifies no measurement separating true from false. |
| “Maybe the VPN has an issue.” | Has a direction, but states neither the flow nor the prediction. |
| “If the fault occurs on the VPN A egress path, TCP/443 to the same destination will time out from VPN A while handshaking cleanly from the control path; egress logs should explain the difference.” | Measurable and falsifiable, though you must control whether both sources have the same access permissions. |
| “If only IP `203.0.113.11` has an issue, attempts pinned to that IP will fail more often than attempts pinned to `203.0.113.10` from the same source and URL.” | Clear prediction; results will isolate by IP/path, without yet pinpointing the final cause. |

Before each test, also write: “**If the outcome differs from my prediction, what will I conclude?**” This reduces confirmation bias toward your initial assumption.

### 2.3. Choose the Variable to Change and Variables to Hold Constant

Suppose you are testing the effect of the **selected destination IP address**. Hold constant the source machine and network, FQDN, scheme, path, HTTP method, port, tool, timeout, proxy, and run tests as close in time as possible. Only pin the connection alternately to IP A and IP B.

Conversely, if the goal is comparing **DNS resolvers**, hold the source device and DNS query constant (FQDN, record type, close timestamps), then query each resolver. That test determines **differences in DNS answer/latency**; it does not prove application connectivity quality because each resolver may return different IPs.

Suggested condition selection table:

| Hypothesis | Intentional change | Held constant | What can be observed |
| --- | --- | --- | --- |
| One destination IP is linked to the fault | Connected IP, via `curl --resolve` when direct | Source, hostname/SNI, URL, TCP/443, timeouts, proxy | Which IP has handshake/TLS/HTTP errors; does not immediately prove that backend is broken. |
| Two DNS resolvers return different results | Queried resolver | Source, FQDN, type A/AAAA, time window | Answer, TTL, response code, latency. |
| Fault only affects a specific HTTP path | Path `/health` vs another read-only endpoint | Same IP, hostname, method, auth session if appropriate | HTTP code, timing, request ID; app may process them differently. |
| A TLS setting is incompatible | TLS version in a lab test | IP:port, hostname/SNI, trust store, source | Handshake ability and TLS error; never downgrade production TLS just to test. |
| Fault depends on access network | Source via VPN vs office network | Same FQDN/port and tool; note DNS/egress differences | Impact by source; note changing source network also shifts routes and policies. |

A single intentional variable can still entail multiple consequences: changing destination IP often changes routing path, intermediate devices, and backend; switching IPv4 to IPv6 changes address, policy, and path together. **Interpret strictly at the level isolated**, never calling the result proof of a single component.

## 3. Step-by-Step Practical Workflow

### Step 1 — Prioritize Low-Impact Measurements

Start with existing data: DNS logs, ingress/egress logs, HTTP statuses, TCP sessions, per-IP/backend metrics, and tightly scoped packet captures. Run active queries only after knowing where to measure. Never clear DNS caches, restart services, change routes, or open firewalls just to “see if the error goes away”; those actions destroy baseline state and can impact other users.

### Step 2 — Separate Questions by Layer

When a URL is unreachable, ask independent questions in sequence:

| Layer | Verifiable question | Evidence to collect |
| --- | --- | --- |
| DNS | What IP is the domain resolved to, by which resolver, and when? | A/AAAA/CNAME records, status/rcode, TTL, response time. |
| IP/routing | Which interface and next hop does the source machine intend to send packets through? | `ip route get`, route table, traces at hops if authorized. |
| TCP | Are SYNs answered? Are there RSTs, timeouts, or retransmissions? | Socket state, `tcpdump`/Wireshark, firewall/NAT logs. |
| TLS | TCP succeeded; how far do TLS handshake and certificate validation get? | TLS error, SNI name, names on cert, chain, TLS version, system clock. |
| HTTP | TLS succeeded, so what status does the server return? Does it vary by path/header/backend? | HTTP status, latency, request ID, proxy/backend logs. |

Do not use a successful `ping` to assume TCP/443, TLS, or HTTP succeeded. ICMP may be allowed or blocked independently of TCP. Similarly, HTTP 503 is an **application/gateway response**; it is not in the same class as a TCP connect timeout.

### Step 3 — Define Test Conditions, Data, and Stop Criteria

Before running, record:

- **Which source**, **what time window**, and maximum request count.
- Which factor changes; what must stay identical or be documented if different.
- **Primary metric** (e.g., 3 s TCP connect timeout; HTTP 200; 5xx rate; TLS verification) and signal deciding the next step.
- How to restore prior state if config was edited or a temporary override was used.
- Stop threshold if extra errors, abnormal load, or non-comparable data arise.

**Note:** “read-only” tests still generate load. On sensitive systems, use lightweight read endpoints at low frequency; coordinate with service owners if measurement could have an impact.

### Step 4 — Execute and Record Negative Results Too

Record exit codes and outcomes for both **successes** and **failures**. If conditions vary over time (load, DNS records, deploys), interleave controls: A → B → A → B or A → B → A. Running all A samples during low load and all B samples during peak load mistakes **time** differences for factor B.

For tests requiring operational changes, measure before → change **one** parameter in a small scope → measure again → rollback → measure again. If rollback is impossible during an emergency, record the decision, scope, and before/after data; experimental evidence is weaker then due to missing recovery control.

### Step 5 — Evaluate Support for the Hypothesis

After testing, use one of three descriptions:

- **Supported:** data changed as predicted, reproducible, no major confounders seen; additional evidence still needed to establish root cause.
- **Refuted under tested conditions:** prediction did not appear; consider alternative hypotheses or re-scope.
- **Inconclusive:** small sample size, intermittent outcomes, uncontrolled external changes, or measurement only proved a different layer.

Avoid concluding “firewall blocks traffic” merely from seeing SYN without SYN-ACK at the client: lost replies can also come from routing, NAT, the server itself, or the return path. Correlate packet captures/logs at intermediate points with matching timestamps and flows.

## 4. Controlled Walkthrough: One FQDN Returning Two IPs

### Context and Hypothesis

A Linux machine in a test network accesses `https://api.example.com/health` over TCP/443 and occasionally times out. Its DNS can return two IPv4 addresses:

```text
api.example.com.  A  203.0.113.10
api.example.com.  A  203.0.113.11
```

These belong to the documentation range; real practice must substitute actual authorized system addresses. Hypothesis: **the incident correlates with one of the two specific destination IPs/paths**.

The variable under test is **the IP chosen as TCP destination**. Keep machine, VPN, proxy policy, FQDN, URL, TCP port, HTTP method, timeout, and tool constant.

### Collect Baseline

On Linux, capture timestamp, addresses, and DNS:

```bash
date --iso-8601=seconds
ip -br addr
getent ahostsv4 api.example.com
dig +time=2 +tries=1 api.example.com A
```

To keep an automatic proxy from shifting the target under test, the example below assumes a **direct** flow and consistently passes `--noproxy '*'` to **every** `curl` command. If the failing application actually uses a proxy, test through that exact application proxy rather than treating a direct test as equivalent.

Baseline command:

```bash
date --iso-8601=seconds
curl --noproxy '*' -sS -o /dev/null --connect-timeout 3 --max-time 8 \
  -w 'remote=%{remote_ip} code=%{http_code} tcp_s=%{time_connect} tls_total_s=%{time_appconnect} total_s=%{time_total}\n' \
  https://api.example.com/health
```

`remote_ip` logs the actual destination chosen. `time_connect` is cumulative time until TCP connect finishes; `time_appconnect` is cumulative time from start until TLS completes, **not** standalone TLS duration. On early connection failures, subsequent stage timings may be 0. Record both curl’s exit code and error message; HTTP status `000` is not an HTTP code returned by the server.

### Test A and B: Preserve Hostname/SNI, Vary Destination IP

Test A:

```bash
date --iso-8601=seconds
curl --noproxy '*' -sS -o /dev/null --connect-timeout 3 --max-time 8 \
  --resolve api.example.com:443:203.0.113.10 \
  -w 'remote=%{remote_ip} code=%{http_code} tcp_s=%{time_connect} tls_total_s=%{time_appconnect} total_s=%{time_total}\n' \
  https://api.example.com/health
```

Test B (changing only the pinned IP):

```bash
date --iso-8601=seconds
curl --noproxy '*' -sS -o /dev/null --connect-timeout 3 --max-time 8 \
  --resolve api.example.com:443:203.0.113.11 \
  -w 'remote=%{remote_ip} code=%{http_code} tcp_s=%{time_connect} tls_total_s=%{time_appconnect} total_s=%{time_total}\n' \
  https://api.example.com/health
```

`--resolve` forces `curl` to use the specified IP for the hostname:port pair while keeping the URL as `api.example.com`; thus normal HTTP hostname and TLS SNI are preserved. Do not substitute `https://203.0.113.10/` because doing so simultaneously changes hostname, SNI, and certificate verification. Do not bypass certificate validation with `-k` to force a failing test through: that introduces yet another changed factor.

Repeat A/B a few times at low load and tabulate results; if time drift is suspected, alternate A–B–A–B and compare.

**Hypothetical example data (not real measurements):**

| Attempt | Pinned IP | Result | Evidence |
| --- | --- | --- | --- |
| A1 | `203.0.113.10` | HTTP 200 | TCP/TLS completed, 180 ms |
| B1 | `203.0.113.11` | TCP timeout | Did not complete TCP connect within 3 s |
| A2 | `203.0.113.10` | HTTP 200 | TCP/TLS completed, 195 ms |
| B2 | `203.0.113.11` | TCP timeout | Did not complete TCP connect within 3 s |

**Appropriate conclusion:** the fault strongly correlates with selecting `203.0.113.11` from the tested source; failure occurs before TCP completes. It is **not yet possible to conclude** server `.11` is shut down or which firewall blocks it, because that IP may map to a different route, ACL, NAT, or target device. Next step: compare routes and SYN/SYN-ACK packets toward both IPs at observation points, or cross-check LB/firewall logs by timestamp.

**If both A and B succeed** while baseline still fails intermittently, do not force the initial hypothesis to fit. Re-check baseline representativeness, IPv6/AAAA, proxies, caching, other DNS answers, connection reuse, or time-based variance.

## 5. Another Example: Separating TCP and TLS Without Changing Multiple Parameters

Scenario: an HTTPS request establishes TCP but fails TLS verification. Someone proposes raising timeouts, changing DNS, and disabling certificate verification simultaneously. That would mask evidence.

Instead:

1. Hold hostname, IP/port, source, and network path constant; record the normal HTTP test along with the certificate error message.
2. Verify whether TCP completed using connection logs or packet capture. If TCP completed, the error does not lie in TCP session setup for that attempt.
3. Read TLS error details: hostname mismatch, expired certificate, missing CA, system clock error, or version incompatibility. Inspect chain and SNI on the **same destination**.
4. Change only **one** factor in a verification environment, such as intentionally selecting a different valid trust store; compare results while keeping IP, SNI, and TLS policy constant. Never turn skipping verification into a production “fix.”
5. Cross-check server/gateway evidence and certificate chain to pinpoint which condition caused verification to differ.

For example, `openssl s_client` can display handshake details against a fixed target:

```bash
openssl s_client -connect 203.0.113.20:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error < /dev/null
```

Do not look solely at “CONNECTED”: creating a TCP socket does not mean the certificate is valid. Inspect verification output, chain, validity dates, hostname, and handshake outcome. The command above uses a documentation IP range; real practice must use an authorized endpoint.

## 6. Common Confounding Factors in Networks

Not everything outside the intentional variable can always be held constant. When uncontrollable, **record it** to prevent false conclusions.

| Confounding factor | How it interferes | How to reduce impact |
| --- | --- | --- |
| DNS TTL/cache, multiple A/AAAA | Each attempt may pick a different IP. | Record actual IP used; pin IPs intentionally for IP comparison tests; note TTL/resolver. |
| Load balancer, CDN, anycast | Same FQDN/IP may hit different backends or edges. | Record request ID, entry point, backend ID if logged, timestamp. |
| Proxy, VPN, NAT | Server-side 5-tuple differs from client side; adds hops and policies. | Record path and observation points; never compare direct vs proxied tests without noting the difference. |
| Retry/keep-alive/connection pool | One call may reuse a connection or auto-retry. | Record retry config, fresh/reused socket, request ID; inspect actual logs/captures. |
| IPv4 vs IPv6 | Different IPs, routes, policies, and target devices. | Record IP family and treat as comparing two **path branches**, not proof of one cause. |
| Deploy/rollout/traffic spike | System changes mid-A/B test. | Interleave control tests, timestamp everything, check deploy logs and load. |
| Clock skew across hosts | Logs sort events out of order. | Record timezone/UTC offset and NTP sync status. |
| Differing buffers/timeouts | Outcomes differ despite similar network paths. | Hold timeout, required cookies/headers, method, URL, and client config constant. |
| Source-based permissions/ACLs | Two networks do not share identical access policy. | Compare policies and identities; do not treat two sources as fully equivalent controls. |

In distributed systems, “one variable at a time” is an **experimental design principle**. A logical variable like “destination IP” sometimes triggers several physical changes. When deeper conclusions are required, combine multi-layer metrics and multiple vantage points to rule out confounders.

## 7. Recording Experiments for Independent Verification

Each experiment should have an **independent record**. Sample template:

```yaml
experiment_id: NET-20261208-004
incident: "Intermittent HTTPS timeout from VPN A"
hypothesis: "Fault tied to destination IP 203.0.113.11 or path to that IP"
predicted_result: "Same client/URL, connections to .11 time out more than .10"
source:
  host: "vpn-client-07"
  ip_before_nat: "10.20.8.17"
  vpn: "VPN A"
  proxy: "not used in this measurement"
destination:
  fqdn: "api.example.com"
  url: "https://api.example.com/health"
  transport: "TCP"
  port: 443
  addresses_tested: ["203.0.113.10", "203.0.113.11"]
controlled_conditions:
  - "same host and network"
  - "same URL, HTTP method GET, TLS SNI"
  - "direct curl with --noproxy '*', timeouts 3/8 seconds"
changed_factor: "destination IP pinned via --resolve"
baseline: "6/10 normal DNS attempts timed out; remote_ip recorded"
samples:
  - { time: "2026-12-08T09:42:17+07:00", target: "203.0.113.10", outcome: "HTTP 200" }
  - { time: "2026-12-08T09:42:32+07:00", target: "203.0.113.11", outcome: "TCP timeout" }
  - { time: "2026-12-08T09:42:48+07:00", target: "203.0.113.10", outcome: "HTTP 200" }
  - { time: "2026-12-08T09:43:03+07:00", target: "203.0.113.11", outcome: "TCP timeout" }
interpretation: "Supports hypothesis linked to IP/path .11; packet-drop hop undetermined"
remaining_uncertainty: "No captures at egress and destination yet"
next_test: "Compare SYN/SYN-ACK at both network points for exact flow and timestamp"
rollback: "No configuration changed; drop --resolve flag after test"
```

The record above only illustrates structure—**not measurements from a real system**. For real incidents, attach required evidence (logs, stats, trace/request IDs, capture filters) after masking tokens, cookies, personal data, and sensitive details. Never paste raw `curl -v` containing authentication headers into public tickets.

When multiple teams collaborate, a shared tracking table prevents duplicated tests and aids hypothesis critique:

| Hypothesis | Test/change | Evidence | Provisional conclusion | Next step |
| --- | --- | --- | --- | --- |
| DNS resolver X returns wrong IP | Compare resolver X/Y answers on same client | A record, rcode, TTL, timestamp | DNS difference present/absent | Test path to corresponding IP |
| IP .11 has TCP fault | Pin .10/.11, preserve URL/SNI | Exit code, SYN/SYN-ACK packets | Fault linked to IP/path .11 | Capture at egress and destination |
| HTTP fails only on one backend | Compare request ID and backend logs | HTTP status, backend ID | Which backend correlates with error | Inspect upstream by ID |

## 8. Mistakes to Avoid

**Changing multiple parameters at once.** For example, changing DNS and disabling proxy together, then calling the URL again. If it succeeds, you do not know which factor mattered. Split into sequential experiments or build a planned multi-variable matrix when a single factor is insufficient.

**Reading results beyond test scope.** `curl --resolve` to IP A succeeding does not prove DNS is broken; it only proves the execution path to IP A with the given hostname could succeed on that run. Check DNS answers, actual IP used on failing runs, and paths to the remaining IPs.

**Omitting baseline or timestamps.** Connectivity recovering due to a deploy or traffic drop can coincide with your test. Save before/after metrics and repeat controls to distinguish them.

**Confusing routing differences with application differences.** Two IPs or two VPNs can traverse different firewalls, NATs, proxies, and backends. Without correlating flows/hops, conclude only at the level “fault correlates with this path branch.”

**Treating protection bypasses as valid outcomes.** Disabling TLS verification, opening `0.0.0.0/0`, or turning off firewalls can mask faults and raise risk. Tests must be bounded and approved when system-impacting; prioritize log collection and non-intrusive experiments.

**Ignoring data that contradicts your prediction.** A single success on a suspect branch is valuable information. Record it and consider whether the hypothesis should be revised to “intermittent under load.”

## 9. Practice Exercise and Suggested Answer

**Scenario:** An internal app occasionally receives `HTTP 502` calling `https://orders.example.com/status`. You see two A records, but do not know which IP the errors tie to. A colleague suggests: “Switch DNS to a public resolver, raise the timeout, and restart the gateway all at once.”

**Requirements:**

1. Write a falsifiable hypothesis without **assuming** DNS is the cause.
2. State one changed variable, at least five held-constant conditions, and the outcome metric.
3. Describe how to run an A–B–A–B test at request level, recording timestamps and actual IPs.
4. If IP A returns 200 while IP B returns 502 across multiple runs, what conclusion is valid? What cannot be concluded yet?
5. If both A and B return 200 while users still report 502, what is the next verification step?

**Suggested answer:** A valid hypothesis is “the HTTP 502 error correlates with a selected upstream IP/branch.” Pin each IP using the same FQDN and URL, holding source, network, method, TLS/SNI, port, proxy, timeout, and close test times constant; record HTTP status, duration, `remote_ip`, and request ID. If 502 consistently ties to IP B, there is basis to prioritize checking gateway/upstream on branch B, **not** yet enough to claim DNS is broken or pinpoint a specific backend fault. If both pinned IPs succeed, check endpoint representativeness, users’ actual IP, IPv6, proxies, connection reuse, untested IPs, load, and reproduction timing. Do not restart the gateway or change production DNS when evidence has not shown the need.

## Applying It in Practice

Before every diagnostic action, answer five questions: **Which hypothesis am I testing? What exactly am I changing? What am I holding constant or recording? Which outcome am I measuring? If the result differs from prediction, what next?** When you can answer all five, every test shrinks uncertainty around the cause. When you cannot, gather more observations and logs before touching configuration.
