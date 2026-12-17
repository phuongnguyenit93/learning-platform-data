# Correlating Deployment, Configuration, Certificate, and Infrastructure Changes Near Failure Time

In network operations, asking "**what just changed?**" often narrows down an incident faster than re-checking the entire system. However, a change occurring right before a service fails is **not enough to conclude it is the root cause**. A new deployment might skew DNS config, yet an old certificate might also happen to expire during the rollout, or only one group of users might be traversing a network path that already had an issue.

This lesson belongs to the **Incident Context** chapter of the **NETWORK_TROUBLESHOOTING** module. Its goal is to build a diagnostic workflow anchored on symptoms and impact scope, combining **DNS, IP, routing, TCP, TLS, and HTTP** checks with deployment, configuration change, certificate, and infrastructure data. Learners use logs, measurements, packet captures, and control comparisons to **verify hypotheses** rather than changing configs by guesswork.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Construct an **incident timeline** distinguishing when a change was recorded, when it actually took effect, when the first failure was observed, and when alerts fired.
2. Gather change evidence across layers: application versions, DNS/proxy/firewall/routing configs, TLS certificate lifecycles, and node/network/cloud infrastructure.
3. Run the **same measurements** on the failing group and a control group to identify whether a change actually affects the live access path.
4. Separate **temporal correlation** from **causation**; state conditional conclusions, confidence levels, and the next discriminating test.
5. Design safe post-rollback/post-fix verification and document findings for future incident handling.

## 2. Core Mindset: A Change Event Differs from a Failure Cause

A network incident usually sits at the intersection of **time**, **affected targets**, and **technical path**. Identify all three fully before concluding.

| Question | Facts to collect | Why is it necessary? |
|---|---|---|
| **When?** | First-failure time, deploy time, config effective time, cert expiry, alarm time | Establish sequence and lag between change and error |
| **Who/what is failing?** | Users, VLANs, regions, ISPs, app version, devices, hostnames, IPs, pods/nodes, error rate | Identify impact pattern; avoid concluding from one host |
| **At which hop?** | DNS lookup, routing, SYN/SYN-ACK, TLS handshake, HTTP status, proxy/upstream logs | Check whether the change touches the **exact failing hop** |
| **What is the control?** | Old version, unchanged node, other zone, other network, IPv4/IPv6, pre-change period | Rule out coincidental timing |
| **What is verified?** | Trace/request IDs, matching logs, packet captures, config diffs, reproduction tests, post-fix checks | Increase confidence and create auditability |

Example: HTTP `502` spikes at 09:05, and a release was recorded at 09:00. This yields a **reasonable hypothesis** but does not prove the new code is buggy. The release might have changed an upstream endpoint whose DNS does not resolve, or the failure might lie in TLS between gateway and backend. Inspect config and logs **for the proxy → backend hop**, not just deploy timestamps.

### 2.1. Distinguish Four Timestamps

- **Change requested/recorded in system:** PR merged, change ticket approved, certificate issued.
- **Change applied:** deploy finished, firewall rule activated, route advertised, load balancer reloaded, new pod serving traffic.
- **Failure actually started:** first reliable failing metric/log/request; account for delays from sampling, log shipping, and sparse user traffic.
- **Failure detected:** monitor fired an alert or user opened a ticket. This mark can lag **significantly** behind the real failure.

Many systems introduce lag: DNS caches wait for TTL expiry before seeing new IPs; canaries receive only a fraction of traffic; network gear applies rules in batches; certificates take effect at `notBefore` and expire at `notAfter`; old pods keep serving while new pods deploy. "Deployed at 09:00" does not guarantee **every request** moved to the new version right at 09:00.

### 2.2. Normalize Time to Avoid Misalignment

Record timestamps with **timezone/UTC offset**, source, and precision. For instance, `2026-12-08T09:15:12+07:00` equals `2026-12-08T02:15:12Z`. Synchronize clocks via NTP; if a system has clock skew, note the offset when comparing logs. Avoid sorting logs by bare local-time strings across hosts in different timezones.

At minimum, distinguish:
- `event_time`: when the action occurred at the source system;
- `ingestion_time`: when the collector/SIEM received the record;
- `reported_time`: what the dashboard or ticket displays.

If logs are buffered and shipped late, `ingestion_time` can mislead you into thinking errors started after a different deployment.

## 3. Evidence-Based Correlation Process

```text
1. Lock symptom and scope (who, where, which access path?)
                       |
                       v
2. Build timeline and identify credible first failure
                       |
                       v
3. List changes near t0 with owners and effective times
                       |
                       v
4. Map changes to DNS/IP/route/TCP/TLS/HTTP hops
                       |
                       v
5. Run the same test on failing and working groups
                       |
                       v
6. Correlate logs, metrics, packet captures, and live config/versions
                       |
                       v
7. Confirm / refute hypothesis; choose controlled intervention
                       |
                       v
8. Re-measure, compare, archive evidence, and update timeline
```

**Step 1 — Fix the measurement.** Write down the exact hostname, URL/path, protocol, port, source IP, DNS resolver, VPN/proxy, IPv4/IPv6, timestamp, error code, and latency. Turn "cannot access" into `NXDOMAIN`, TCP timeout, TLS verify failure, or `HTTP 503` so you do not measure the wrong target.

**Step 2 — Find the earliest credible failure mark.** Use server logs, error rates, synthetic probes, APM, access logs, and user history. If you only have an alert at 09:15 on a 5-minute interval, do not claim errors started at exactly 09:15; record a confidence range, such as "around 09:08–09:13."

**Step 3 — Gather changes from authoritative systems.** Use deploy histories, CI/CD, Git commits/tags, running versions, changelogs, CMDB/config audits, firewall/router activity, DNS zone history, certificates, cloud/network audits, node states, and maintenance events. Checking a Git commit alone **does not confirm** it was deployed.

**Step 4 — Form falsifiable hypotheses.** Example: "Only node `edge-b` is serving the old certificate, so users balanced onto it receive TLS errors." Discriminating test: inspect the leaf certificate and logs hitting **each node** with the same hostname/SNI; if both nodes serve the same valid cert, that hypothesis weakens.

**Step 5 — Compare with controls.** Hold URL, port, SNI, user role, and close timestamps constant; change **one intentional variable** such as load balancer IP, DNS resolver, zone, VLAN, or app version. Explicitly record what changed and what remained uncontrolled, such as proxy routing.

**Step 6 — Conclude according to certainty.** Separate "suspected," "strongly supported by evidence," and "reproduced/confirmed via intervention." When data does not show which hop dropped packets, do not write "firewall blocked" merely from seeing SYN retransmissions.

## 4. What Symptoms Do Change Categories Typically Produce?

Matching a change to signals at the **exact protocol layer** prioritizes hypotheses.

| Change category | Examples | Possible symptoms | Evidence to correlate |
|---|---|---|---|
| **Application deployment** | Release, canary, container image swap, schema, startup config, service port | HTTP `5xx`, health check failures, rising latency, proxy `502/504`, only new version fails | Actual image digest/commit, pod revision, readiness, request traces, errors by version |
| **Service/proxy config** | Upstream URL, backend pool, listener, timeout, mTLS, headers, rewrites | `502/503/504`, redirect loops, handshake failures on proxy → backend hop | Config diff, running config, proxy access/error logs, backend logs |
| **DNS** | `A/AAAA/CNAME`, TTL, private zones, split DNS, resolvers | Some hosts get stale/other IPs, NXDOMAIN, VPN-only failure | DNS answer with resolver, TTL, zone change audit, cache, and IP actually used by app |
| **Routing/NAT/ACL** | Routes, BGP, firewall policies, security groups, VPN, SNAT | TCP timeout/ICMP unreachable, only specific subnet/region/direction fails | Source/dest IPs, bidirectional routes, rule hit/deny counts, NAT translations, two-sided captures |
| **TLS/certificates** | Renewal, chain change, CA, SNI mapping, keys, trust store update | Hostname mismatch, expired, unknown CA, TLS alerts; only one node/client fails | Cert serial/fingerprint, SANs, `notBefore`/`notAfter`, chain, mTLS policy, reload timestamp |
| **Infrastructure** | Node restart, NIC/switch swap, LB pool, DNS appliance, storage, AZ failover | Intermittent drops, packet loss, `503`, reduced capacity, higher latency | Infra events, health probes, interface errors, CPU/memory, load, LB target states |
| **Client/endpoint** | VPN client, OS trust store, proxy/PAC, DNS config, IPv6 policy | Only one OS or device group fails | Client version, proxy settings, resolved IP, routes, trust store, app actually used |

**Layering warning:** HTTP `504` means a gateway timed out waiting on upstream; the cause on the upstream hop could be TCP, TLS, DNS, high load, or slow app processing. Mapping an HTTP code straight to "app bug" and skipping lower-layer checks will miss root causes.

## 5. Finding Deployment Changes Properly

An incident can start right after a release without the cause simply being "new code." Deployments often simultaneously modify **images, environment variables, secret mounts, liveness/readiness probes, DNS service discovery, service ports, TLS/mTLS, and proxy configs**.

### 5.1. Distinguish "Released" from "Currently Serving"

Ask:
1. **Which artifact** is actually running on each pod/VM? Capture the image digest/version, not just the `latest` tag.
2. **What percentage of traffic** hits each version? Canaries, rolling updates, and blue/green deploys can cause only 10% of users to fail.
3. Do readiness/health checks reflect **real request-serving capability** or merely that the process is alive?
4. Did the deploy change any **network hop** (service target, port, proxy upstream, DNS endpoint, certificate mount)?
5. Did all nodes receive the new config? Did any node fail to restart or reload?

Illustrative **read-only** Kubernetes commands (namespace/resource names are examples; proper access privileges required):

```bash
kubectl rollout history deployment/api -n production
kubectl get deployment api -n production -o wide
kubectl get pods -n production -l app=api -o wide
kubectl get events -n production --sort-by=.lastTimestamp
kubectl describe deployment api -n production
```

`kubectl rollout history` shows rollout revisions retained by the cluster; it **does not replace** detailed audit logs or confirm which revision served a specific request. Kubernetes events have a retention limit and may be gone after the incident passes.

With Git, to narrow down relevant commits:

```bash
git log --since="2026-12-08 01:30:00 +0000" \
        --until="2026-12-08 03:00:00 +0000" --oneline --decorate
git diff --stat <old-commit> <new-commit>
```

**Remember:** commit/merge timestamps are not deploy timestamps. Reliable evidence of "taking effect" usually combines completed CI/CD jobs **with** live image/config status on nodes and traffic-serving logs.

### 5.2. Match Evidence to the Specific Error

Suppose after a deploy, the proxy returns `502`. Instead of rolling back immediately, inspect proxy access logs for `upstream_addr`/`upstream_status`/request ID; then trace backend logs by ID, listening port, and TLS on the proxy → backend channel. If the old version works while the new version fails **under identical conditions**, that evidence is far stronger than checking the clock alone.

A rollback restoring service can **support** a regression hypothesis, yet accompanying factors must still be checked: rolling back also restarts processes, resets connection pools, clears caches, or shifts traffic to other nodes.

## 6. Finding Configuration, DNS, Routing, and Network Policy Changes

### 6.1. Compare the **Running** Config Against the Baseline

For nginx, Envoy, HAProxy, firewalls, or routers, files on disk may not reflect runtime if a reload failed or config is dynamically generated. Record the **config version**, apply timestamp, and validation/reload status.

Given two valid snapshots, a comparison might look like:

```bash
diff -u /tmp/config-before.conf /tmp/config-after.conf
sha256sum /tmp/config-before.conf /tmp/config-after.conf
```

This illustrates comparing **managed copies**, not encouraging dumping sensitive snapshots or exposing secrets in tickets. A hash only reveals whether two files differ; it does not explain which difference caused the error. When config logs contain credentials, strip/mask sensitive values before sharing.

Fields to watch: listen address/port, upstream address/port, timeouts, TLS client CA, `Host`/SNI, proxy headers, IP allowlists, DNS resolvers, source NAT, rule order and precedence, route specificity, IPv4/IPv6.

### 6.2. DNS Can Change "Slowly"

A record updated at 09:00 does not mean every client sees the new IP at 09:00. Different caches and TTLs make propagation asynchronous. Collect answers **from the specific resolver** and compare against the IP the application actually connects to.

```bash
# View answer/TTL provided by the active resolver
dig app.internal.test A +noall +answer
dig app.internal.test AAAA +noall +answer

# Compare against a known internal DNS resolver
dig @10.10.0.53 app.internal.test A +noall +answer

# Test HTTPS at a specific IP while preserving hostname for SNI/Host
curl -v --connect-timeout 5 \
  --resolve app.internal.test:443:10.20.8.15 \
  https://app.internal.test/health
```

`dig` does not necessarily share caches, hosts files, DNS-over-HTTPS, or resolvers with the application. `curl --resolve` keeps the URL hostname and forces the IP for that connection; if a proxy is in use, check the proxy path before interpreting results. Do not hit internal IPs/hops directly unless authorized to test them.

### 6.3. Routes Can Be Right in One Direction and Wrong in the Other

**Linux** (reading local config):

```bash
ip -br addr
ip route
ip route get 10.20.8.15
ip -6 route
```

**Windows PowerShell:**

```powershell
Get-NetIPConfiguration
Get-NetRoute
Test-NetConnection -ComputerName app.internal.test -Port 443 -InformationLevel Detailed
```

Compare paths from failing and working networks, actual source IP, subnet, VPN, NAT, policy routing, and firewall rule hit counters. When TCP SYN goes out without a SYN-ACK seen at the client, hypotheses include forward-path loss, unresponsive target, or return-path loss; firewall/destination logs or captures are needed to tell them apart. Asterisks `*` in `traceroute` do not prove that router is dropping application traffic.

For example, a new rule scoped only to `10.10.20.0/24` can produce "VLAN 20 fails, VLAN 30 works." Here, **impact scope** is stronger supporting evidence than a deploy timestamp nearby.

## 7. Correlating Certificate and TLS Changes

Certificates are an easily overlooked incident source because IP/TCP connectivity can appear completely normal. Common changes:

- Leaf certificate expired (`notAfter`) or not yet valid (`notBefore`), or client/server clock skew.
- Renewed properly, yet some proxy/LB nodes failed to reload and still serve the old certificate.
- New certificate lacks a `subjectAltName` for the hostname users visit; SNI mapping serves the wrong certificate.
- Changed intermediate chain or CA untrusted by clients; trust stores differ across OS/containers.
- Backend enforces **mTLS**, and changing client certificates/CA policy breaks gateway-to-upstream even though client-side TLS succeeds.
- Raising minimum TLS version or changing cipher suites breaks an older client group's handshake.

Inspect the certificate presented by an endpoint, e.g. on Linux/macOS with OpenSSL:

```bash
echo | openssl s_client \
  -connect app.internal.test:443 \
  -servername app.internal.test \
  -showcerts 2>/dev/null | \
  openssl x509 -noout -subject -issuer -serial -dates -fingerprint -sha256

# Test actual HTTPS behavior and validation errors from the client
curl -v --connect-timeout 5 https://app.internal.test/health
```

The first OpenSSL command reads info from the **leaf certificate presented on one connection**; it **does not replace** verifying the full trust chain. Inspect SANs, chain, client trust store, SNI, and mTLS config when in doubt. Test the **exact port** and **exact name**; hitting `https://IP/` directly without SNI/hostname can serve a default certificate.

Across multiple nodes, record **fingerprint/serial + hostname/SNI + node IP + timestamp**. If two nodes serve different certificates, check whether it is intentional or an unsynced rollout. A "certificate renewed" event in an issuance system **does not prove** all TLS terminators are serving the new certificate.

To test a specific IP while preserving hostname:

```bash
curl -v --connect-timeout 5 \
  --resolve app.internal.test:443:10.20.8.11 \
  https://app.internal.test/health
```

Use `-k`/`--insecure` only when **comparing to isolate** in an authorized environment: it bypasses certificate verification and **must never be treated as a fix or proof of a secure connection**.

## 8. Correlating Infrastructure Changes and Live State

Infrastructure changes can be human-driven or automated: node eviction/restart, autoscaling, LB removing targets from pools, AZ shifts, firewall reboots, dropped BGP/VPN sessions, uplink swaps, firmware upgrades, or routing-table updates.

Key signals to measure:

| Component | Changes to correlate | Observed signals |
|---|---|---|
| **Load balancer** | Pool membership, health checks, listeners, TLS termination, balancing algorithm | Target healthy/unhealthy, `502/503/504` per target, traffic skew |
| **Host/container** | Restarts, evictions, resource limits, DNS config, interface/port binds | Restart counts, OOMs, connection refused, error rate per node |
| **Firewall/NAT** | Policies/zones, session tables, SNAT pools, IPS | Deny/hit counters, NAT mappings, timeouts, connection resets |
| **Router/VPN** | Routes/prefixes, adjacencies, split tunneling, tunnel flaps | Unidirectional/subnet-only reachability, route diffs, session resets |
| **Switch/NIC/Wi-Fi** | Port flaps, physical errors, duplex/MTU, roaming | Link up/down, CRC/drops, packet loss, fluctuating RTT |
| **DNS service** | Resolver failover, zones/split DNS, forwarding | NXDOMAIN/SERVFAIL/timeouts or differing answers by network |
| **System clock** | NTP failure, timezone, or clock skew | TLS errors or misaligned log timelines |

On Linux, when authorized to view host logs:

```bash
date -Is
timedatectl status
journalctl --since "2026-12-08 08:40:00" \
           --until "2026-12-08 09:30:00" --no-pager
```

`journalctl` interprets input timestamps in the system timezone unless specified otherwise. Normalize timestamps and filter down to the relevant service/unit to avoid log noise. On Windows:

```powershell
Get-Date -Format o
Get-WinEvent -FilterHashtable @{
  LogName='System'
  StartTime=(Get-Date).AddHours(-2)
} -MaxEvents 100
```

Host events and cloud dashboard timelines may use different timezones; convert to one standard before ordering events. When logs/metrics have gaps, explicitly report the gap rather than inferring "no changes occurred."

## 9. Organizing the Investigation: Timeline Table and Hypothesis Table

### 9.1. A Verifiable Timeline

**Simulated scenario:** internal HTTPS app `app.internal.test` runs on two edge nodes `10.20.8.11` and `10.20.8.12`. The old certificate expires at **09:00 +07:00**. The renewal system issued a new certificate, and a deployment job was expected to update both nodes.

| Timestamp (+07:00) | Event | Source | Meaning/confidence |
|---|---|---|---|
| 08:48 | CA issued new cert, serial `B204` | Certificate inventory | Cert issued, **does not prove deployment** |
| 08:52 | CI/CD reported edge pool update job succeeded | Deployment log | Must verify which nodes reloaded cleanly |
| 08:53 | `edge-a` reloaded TLS listener cleanly | Edge-a config/service log | Evidence one node picked up config |
| 08:54 | `edge-b` logged reload failed due to wrong cert file path | Edge-b error log | Direct evidence of unsynced rollout |
| 09:00 | Old cert serial `A103` expired | `notAfter` field | Failures can start on nodes still holding old cert |
| 09:02 | TLS verify errors spiked for a subset of clients | Client telemetry | Matches traffic proportion hitting edge-b |
| 09:08 | Monitoring alerted on rising TLS errors | Monitoring | This is **detection time**, not first failure |
| 09:15 | Test capture: edge-a serves `B204`, edge-b serves `A103` | TLS probe, same SNI | Direct controlled evidence |

This is **simulated data for learning**, not representing a live system. The table's value is **matching effective time + impact scope + live observation**, rather than merely saying "there was a deploy 8 minutes before the alert."

### 9.2. Hypothesis, Discrimination, and Decision Table

| Hypothesis | Supporting evidence | How to refute / control test |
|---|---|---|
| API code deploy caused errors | HTTP `5xx` clusters on new revision | Test the same request on old/new revisions; see if TLS errors occur before HTTP |
| DNS points to wrong IP | Failing clients resolve to a different IP than healthy group | Compare resolvers/answers/TTLs, `curl --resolve` with hostname and each endpoint IP |
| New firewall rule blocks a subnet | SYN timeouts only from sources in subnet; deny rule hits | Capture at both ends, check return path and policy; test a source outside subnet |
| Uneven cert rollover | Only one edge serves old cert, reload logs show failure | Check SNI/cert fingerprint from each node and `notAfter` time |
| Node resource exhaustion, slow upstream | `504`, backend latency/CPU rise together | Compare healthy vs failing nodes, request traces, queues, and saturation |

Record conclusions as: **"Observation → hypothesis → discriminating test → result → conditional conclusion."** If only temporal correlation exists without a discriminating test, keep the status as "unconfirmed."

## 10. Complete Case Study: HTTPS Failure After a Certificate Renewal

Continuing the `edge-a` and `edge-b` scenario above. All IPs, certificates, metrics, and logs below are **illustrative**.

**Symptoms:** some users receive `certificate has expired` after 09:00; others on the same network access normally. DNS returns two IPs `10.20.8.11` and `10.20.8.12`; TCP/443 connects to both. This directs priority to **TLS at the endpoints** instead of re-checking every route.

**Control test with exact hostname/SNI:**

```bash
curl -v --connect-timeout 5 \
  --resolve app.internal.test:443:10.20.8.11 \
  https://app.internal.test/health

curl -v --connect-timeout 5 \
  --resolve app.internal.test:443:10.20.8.12 \
  https://app.internal.test/health
```

Illustrative observations:

```text
edge-a / 10.20.8.11:
  TCP connected; TLS certificate serial B204; TLS verify OK; HTTP 200

edge-b / 10.20.8.12:
  TCP connected; TLS certificate serial A103; certificate expired; TLS verify failed
```

**Evidence chain:**

1. Same URL and same hostname/SNI, changing only the destination IP; edge-a succeeds, edge-b fails. Thus the difference lies at the endpoint/segment tied to that endpoint, not a universal client bug.
2. TLS data on edge-b shows the **old serial and `notAfter` prior to failure time**; failure source matches the certificate expired message.
3. The CI/CD job reported success while edge-b logs recorded reload failed. Combining **runtime state** and logs gives grounds to conclude **certificate rollout onto edge-b did not complete**.
4. Inspecting DNS, load-balancing config, and per-node errors explains why only part of users were hit. If traffic passes through a single LB, check actual backend/edge mappings; `--resolve` tests only isolate TLS endpoints when each IP represents a distinct TLS endpoint.

**Controlled remediation:** authorized operators verify the certificate path and file permissions, check chain/SANs, deploy the proper cert/key, and reload per deployment procedure. For immediate mitigation, consider draining edge-b from the pool per approved procedure after checking capacity. Do not mass-edit DNS or instruct users to disable TLS validation.

**Verification:** after operators apply the fix, repeat tests against both IPs and via the normal hostname; verify serial/fingerprint, chain, TLS validation, HTTP status, per-node error rate, and synthetic probes from the affected group. Confirm endpoints remain healthy across DNS/cache TTL expiry or subsequent LB selections. Save timestamped "before/after" records.

### 10.1. What Is Proven, and What Still Needs Asking?

In this example, observations strongly support the conclusion: **edge-b was still serving the expired old certificate due to an incomplete certificate rollout**, causing TLS validation errors for clients landing on edge-b. However, without checking runtime file/path permissions and reload logs, do not state the exact failure reason was "wrong file permissions" merely because it is common.

**Preventive improvements** could include: checking certificate fingerprints post-deploy on **every endpoint**, monitoring expiry against the live serving endpoints, catching reload failures in pipelines, canary verification, and per-node failure alerts. These improvements should be confirmed in the postmortem after service recovery.

## 11. Using Packet Captures, Metrics, and Logs to Verify Causality

When suspecting a network change caused failures, collect concurrently from **at least two observation points** if possible: client and server/LB, or client and firewall. A single TCP test or single metric is not enough to identify where packets drop.

```bash
# Observe TCP/443 to the endpoint under investigation on the identified interface
sudo tcpdump -ni eth0 'host 10.20.8.12 and tcp port 443'

# Check traditional DNS; DoH/DoT will not expose queries in the same way
sudo tcpdump -ni eth0 'port 53'
```

| Evidence | Valid conclusion | Insufficient to conclude |
|---|---|---|
| Client sends SYN, no SYN-ACK seen at client | Handshake did not complete at observation point | Packets were blocked by a **specific firewall** |
| Server sees SYN and sends SYN-ACK, client never receives | Issue worth investigating on return path / middleboxes | Which specific router/hop caused the drop |
| TCP/TLS to edge works, HTTP `502` | An HTTP termination point returned an error | Backend is "dead" vs internal network/proxy/TLS failed |
| One edge has a different cert serial than another | Non-uniform TLS endpoints or intentional per-host cert | Definitely wrong without checking hostname/client-group mappings |
| Error rate climbed after deploy | Temporal correlation exists | Code deploy is the cause |
| New canary fails, stable passes with same request/network | New-change hypothesis strongly reinforced | Which exact line of code or config caused it |

Before correlating, align timezones, check clock skew, IP/port pairs, NAT, request IDs, and capture locations. For HTTPS, payloads are encrypted, so captures outside the TLS endpoint usually cannot show HTTP codes or app details. Focus on handshakes, TCP flags, TLS alerts, and logs at authorized TLS termination points.

A repeatable comparison measurement:

```bash
curl -sS -o /dev/null \
  --connect-timeout 5 --max-time 20 \
  -w 'ip=%{remote_ip} http=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  https://app.internal.test/health
```

`time_*` values are **cumulative from request start**, not standalone stage durations. Depending on curl version, proxies, and protocols, figures can differ; when connections fail before HTTP, `http_code` may be `000`. Measure repeatedly under constant conditions and compare against a control group.

## 12. When to Roll Back or Change Configuration?

During severe incidents, rapid service recovery may be needed, yet actions must still rest on impact assessment and sufficient evidence. Before changing anything, record:

1. **Planned action** and exact scope: rollback revision, revert config, drain node from LB, fix certificate, restore route...
2. **Hypothesis being tested** and success criteria: TLS verify OK on both nodes, HTTP success rate recovers, timeouts stop for affected subnet...
3. **Side risks:** is rollback data/schema compatible? Does draining a target leave enough capacity? Will route changes affect other networks?
4. **Observation window and revert plan**, plus who approves/executes per operations process.
5. **Before/after evidence** using the same tool, URL, and path; watch the control group too so errors are not merely shifted elsewhere.

A rollback making errors vanish **does not by itself prove** a specific code/config cause; it might simultaneously restart services, shift traffic, or refresh caches. Investigate those factors further before writing the final root cause.

## 13. Notes Template for Incident Review

Use a concise template so the next shift can continue investigating smoothly:

```text
Incident ID:
Measured symptom:
Observed first failure (timezone, precision):
Detection time:
Affected group / control group:
URL - protocol - port - source/dest IP - proxy/VPN/DNS:
Change timeline:
  - time | source | action | effective time | confidence
Evidence across DNS/IP/route/TCP/TLS/HTTP layers:
  - time | measurement point | command/probe | result
Hypotheses and discriminating tests:
  H1: ... | supports: ... | refutes: ... | status: ...
  H2: ... | supports: ... | refutes: ... | status: ...
Remediation changes (if any): executor, scope, result:
Post-change verification: identical before/after tests and controls:
Unknowns / next actions:
Access-controlled links to logs, traces, dashboards, and tickets:
```

When request IDs or correlation IDs exist, trace from gateway to upstream; in NAT environments, attach matching IP/port mappings and timestamps. Never copy payloads, private keys, secrets, or sensitive user data into shared documents.

## 14. Self-Check Exercises

**Exercise 1 — Misleading timestamps.** An alert fires at 10:00, CI/CD finished at 09:57, yet application logs already showed rising `5xx` from 09:45 and a DNS change took effect at 09:40. Can you immediately conclude the 09:57 deploy caused it?

*Suggested answer:* No; errors already appeared before the deploy. Prioritize comparing DNS answers, traffic, logs, and impact across resolvers since 09:40. The 09:57 deploy may have worsened or lessened the incident, requiring independent evidence.

**Exercise 2 — One node fails after rollout.** Node A runs the new revision and responds `200`; node B also reports the new revision yet returns `502`. What should you check first?

*Suggested answer:* Snapshot B's runtime state: image digest, config, target port, readiness, proxy/upstream logs, network routes, and TLS/mTLS. Sharing a "revision label" does not guarantee identical runtime/config or backend segment.

**Exercise 3 — Deciding after TCP timeouts.** After a firewall rule change, only VLAN 20 fails TCP/443. Client capture shows repeated SYNs; what else do you need before concluding?

*Suggested answer:* Rule audit/diff with effective timestamp, hit/deny counters matching the exact 5-tuple, captures before/after the firewall or on the server, bidirectional routes, and a test from a healthy VLAN. Never pinpoint the exact blocker solely from one client capture.

**Exercise 4 — Did certificate renewal succeed?** Certificate inventory shows the new serial and CI/CD job is green; 20% of users still hit `certificate expired`. State a discriminating test.

*Suggested answer:* Enumerate all TLS terminators/edges and test with identical hostname/SNI directly against each endpoint to inspect fingerprint, serial, `notAfter`, and chain. Correlate errors by endpoint, reload logs, and LB routing. Inventory/CI status does not replace live serving state.

**Exercise 5 — Rollback restores `200`.** After rollback, `502` errors stop. Can you immediately record root cause as "buggy new code"?

*Suggested answer:* Not yet. Rollback can alter config, restart processes, or shift traffic. Compare request traces, versions/images, upstream config, connection pool events, and reproduce safely in an appropriate environment.

## 15. Pre-Conclusion Checklist

- [ ] Recorded **first-failure time**, detection time, and precision of each source.
- [ ] Timeline uses one timezone standard, accounting for clock skew and log ingestion lag.
- [ ] Separated commit/issuance time from **runtime effective time**.
- [ ] Listed changes relevant to the exact client, VLAN, IP, hostname, proxy, node, and access path.
- [ ] Collected measurements under **identical conditions** for failing target and working control.
- [ ] Correlated at least the relevant layers: DNS, IP/route, TCP/UDP, TLS, HTTP.
- [ ] For TLS, inspected the certificate **actively served by the endpoint**, name/SNI, chain, and validity dates.
- [ ] Have logs/metrics/captures supporting the hypothesis, and stated what data would refute it.
- [ ] Any remediation change includes scope, owner, impact assessment, and before/after results.
- [ ] Final verification confirms **users can perform the required business action**, while monitoring control networks/versions.

**Key takeaway:** "A change occurred near the failure" is an **investigation lead**, not a root cause. Solid evidence connects **change effective time → affected group and path → reproduction measurement → post-fix verification**, while explicitly stating any hypotheses that remain open.
