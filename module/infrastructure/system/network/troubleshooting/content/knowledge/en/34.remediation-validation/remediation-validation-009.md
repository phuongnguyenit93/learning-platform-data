# Updating Runbooks with Recurrence Detection Checks

An API incident in the ordering system was just resolved: around 08:10, customers reported intermittent HTTPS failures; operations discovered that one Ingress group was still presenting an old certificate, while clients traversing a backup network zone occasionally received TLS errors. After the controller reloaded the certificate and all test requests returned HTTP 200, the team closed the incident with the note: “Certificate fixed, continue monitoring.” Two weeks later, the issue returned in a different variant: the new Secret was updated, but one proxy replica had not reloaded, and this time the alert only showed aggregated HTTP 5xx, forcing the on-call engineer to investigate from scratch.

The first incident was **remediated**, but the organization had not built **recurrence detection** capability. A runbook that merely says “check certificate and restart ingress” is insufficient: it lacks conditions to identify the right proxy, evidence to distinguish TLS errors from TCP/HTTP errors, tests across **all intended endpoints**, safety boundaries, rollback signals, and post-fix verification steps. A periodic check that simply runs `curl -k https://api.example.invalid` is also useless for certificate errors: `-k` disables the exact check that needs monitoring. The proper deliverable must be an **on-call executable runbook** paired with a **reliable, measurable probe that alerts when the original failure scenario recurs**.

This lesson belongs to the **Remediation and Validation** chapter of the `NETWORK_TROUBLESHOOTING` module. The module trains a diagnostic workflow moving from symptoms and blast radius to DNS, IP, routing, TCP, TLS, and HTTP, using measurements, packet captures, and logs to locate the failure boundary instead of making speculative configuration changes. The focus here is turning **incident evidence → post-verified remediation → updated runbook → recurrence detection checks → maintenance and response workflows**.

> **Safety and data:** Hostnames, request IDs, IPs in documentation ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, metrics, and commands are all examples. Only test against authorized environments, endpoints, and accounts; every HTTP request, DNS query, or packet probe generates real traffic. Do not put tokens, cookies, private keys, client certificate keys, customer payloads, or outputs containing secrets into runbooks, logs, or check alerts. Do not use `curl -k`, proxy bypasses, allow-all firewalls, forced VPN/BGP failovers, service restarts, forced rekeys, or production route changes just to obtain a PASS. Operational changes require an owner, approval, a change window, rollback capability, and impact assessment.

---

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Distinguish **remediation**, **one-time verification**, **recurrence detection monitoring**, and **change safety validation**.
2. Turn a post-incident review into runbook steps with purpose, inputs, measurements, expected output, stop conditions, and responsible owners.
3. Tie each observed failure to a **distinctive failure signature** rather than creating a single aggregated HTTP 5xx alert.
4. Select minimal checks for DNS, IP/route, TCP, TLS/mTLS, HTTP/gRPC, proxies, and multi-hop paths.
5. Design **positive checks, negative controls, and regression checks** without weakening firewalls, TLS, or identity controls.
6. Understand why a standalone HTTP 200, ping, BGP Established session, or UP VPN tunnel does not prove the entire system is healthy.
7. Choose the right **probe source location** (same Pod/netns/AZ/ISP/tenant/proxy) and target (hostname/IP/port/instance).
8. Define baselines, frequency, timeouts, retries, success rates, sample sizes, SLO/SLI, and actionable alerts.
9. Avoid false positives/negatives when DNS caches, connection pools, TLS resumption, HTTP/2/HTTP/3, or SDK retries mask errors.
10. Ensure runbook versioning, review, ownership, access control, audit trails, and links to incident/change IDs.
11. Define rollback triggers independent of a single smoke test passing, and verify blast radius/canary behavior.
12. Structure an on-call response checklist: *alert → verify scope → gather evidence → escalate → approved remediation → validate*.
13. Recognize the limitations of synthetic probes, metric sampling, log ingestion, and network observability in detecting rare failures.
14. Write a handover report backed by evidence that “the previous failure was re-detected” in lab/staging or controlled testing, rather than unsupported claims.
15. Optimize alerts for actionability, reduce alert fatigue, and preserve data safety.

## 2. Four Distinct Deliverables After an Incident

| Deliverable | Question it answers | Required evidence |
|---|---|---|
| **Fix/remediation** | Which change fixed the issue? | Change ID, approved diff, owner, scope |
| **Immediate verification** | Is the previously failing path working right after the fix? | Per-layer DNS/TCP/TLS/HTTP checks, matching cohort |
| **Regression detection** | If this failure recurs next day/week, will the system detect it? | Recurring probe/alert/query, failure signature, runbook link |
| **Runbook update** | What will the on-call engineer do when this alert fires again? | Steps, expected output, safety, escalation, rollback |

Do not substitute one deliverable for another. A successful `kubectl rollout status` is orchestration evidence, not business-path verification. A runbook describing “how to restart Ingress” is not a detector. A dashboard showing an SLO still does not tell the on-call engineer **which log to inspect** or **when to stop**.

### 2.1. Two Commonly Confused Types of “PASS”

- **One-time post-fix verification PASS:** The check succeeds immediately after remediation.
- **Detector PASS:** The check/alert is able to report FAIL when the exact old incident recurs, within acceptable latency and noise bounds.

A detector that stays permanently green might be too shallow, placed in the wrong location, bypassing a security layer, or sampling too infrequently. Validating a detector requires both normal operating states and **a controlled simulated failure state** without breaking production.

## 3. The Evidence-to-Runbook-to-Detection Cycle

```text
Incident symptom & affected cohort
              |
              v
       Evidence & root-cause confidence
              |
              v
       Remediation/change with owner
              |
              v
       Verification on original failing path
              |
              +------> Fix fails? rollback/escalation
              |
              v
       Extract failure signature and predictors
              |
              v
       Versioned runbook with safe checks
              |
              v
       Scheduled synthetic / telemetry alert
              |
              v
       Test alarm path and rehearsal in safe scope
              |
              v
       On-call owns, reviews and updates runbook
              |
              +------> New incident feeds revised evidence
```

If the root cause remains a hypothesis because peer-side logs are unavailable, the detector should monitor **measurable symptoms** and explicitly document the hypothesis, rather than turning an unverified hypothesis into a mandatory restart command.

## 4. A Good Runbook Must Start from Specific Symptoms

Example of a verified failure:

```text
Incident: API external TLS errors for clients routed to edge-B
Failure signature:
  Fresh TLS handshakes to edge-B with SNI api.example.invalid
  are rejected due to peer leaf certificate mismatch/expiry.
Healthy control:
  New full TLS handshake to edge-A verifies certificate;
  backend HTTP /health returns 200 for approved test client.
Not in scope:
  TCP path loss before TLS; HTTP 503 after TLS; client app bug.
Affected cohorts:
  External IPv4 clients in zone-west, edge-B/standby route.
Remediation:
  Correct cert mapping and verify hot reload across all edges.
Detection:
  Scheduled TLS handshake with hostname verification per edge,
  plus request-level HTTPS synthetic for backend.
```

A `curl https://api.example.invalid/health` detector running from the office might always reach edge-A due to DNS/anycast and miss edge-B. The runbook must specify **how to identify and check all intended endpoints** via provider-supported routes or test identities, without requiring production route manipulation.

## 5. Impact and Evidence Source Map

| Layer | Symptom to record | Verification source |
|---|---|---|
| Client/app | Request timeout, retries, request IDs | App logs, tracing, monotonic duration |
| DNS | NXDOMAIN/SERVFAIL/stale A/AAAA | Resolver queries, cache, authoritative/recursive views |
| IP/route | Wrong next hop/no return path | OS route lookup, BGP selected routes, flow logs |
| TCP | SYN timeout/RST/retransmits | Socket state, bounded packet captures, firewall drops |
| TLS | SAN/chain/expiry/mTLS validation | TLS terminator logs, peer public certificate, client trust |
| HTTP/gRPC | 401/403/502/503/504, grpc-status | Proxy access/upstream logs, app request IDs |
| Deploy | Unready Pod/stale endpoint/port | Deployment revision, EndpointSlice, LB target states |
| VPN/NAT | Tunnel/SA mismatch, conntrack drops | Per-tunnel counters, peer logs, NAT map, allowed captures |
| Observability | Missing trace/logs, biased sampling | Telemetry pipeline status, sampling/ingestion metrics |

A runbook that just says “open the dashboard” is not enough. It needs to specify **which dashboard, which filters, which fields, which scope, and which PASS/FAIL conditions**, along with fallback paths if permissions are missing or retention has expired.

## 6. Structuring Evidence from Incident to Detector

Every failure signature should include at least:

1. **Exact scope:** source environment/namespace/region, destination FQDN/IP, protocol/port.
2. **Precondition:** required route, DNS, proxy, identity, test tenant, or certificate.
3. **Trigger:** condition causing the failure to manifest (new TLS handshake, Pod rollover, route failover, traffic peak).
4. **Observation:** measurable exception/log/packet/metric along with its expected value.
5. **Failure threshold:** how many occurrences within which window trigger an alert.
6. **Falsifier:** what observation disproves the initial hypothesis.
7. **Remediation authority:** which role is authorized to make which changes.
8. **Post-fix validation:** re-measuring from the same source/path, in both directions, with security controls intact.
9. **Recurring detector:** probe/query/alert owner, cadence, and maintenance policy.
10. **Limitations:** failure classes the detector cannot observe, sampling, caching, or retries.
11. **Runbook version & references:** incident ID, change ID, last tested date.

If one of these critical fields is missing, the detector may raise false alarms or end up measuring a completely different system.

## 7. Verification Must Match the Exact Cohort That Failed

An incident affected only Pod revision R12 in zone west; verifying HTTP 200 solely from a developer laptop in zone east is insufficient. You must match the decisive variables:

- Same source network/AZ/ISP/namespace/proxy policy as the failing cohort.
- Actual destination IP/edge/tunnel/backend revision if the issue is path-dependent.
- Same HTTP method, hostname, SNI, Host header, and required identity.
- Comparing fresh connections against connection reuse when TLS certs or routing are involved.
- Comparing IPv4 against IPv6 if dual-stack routes or edges differ.
- Evaluating retries/attempts; eventual success does not erase attempt-level failures.
- If the error occurs only under high load, ensure validation is not merely a single tiny request during a quiet window.

Do **not** generate heavy production traffic to reproduce performance regressions. Use quota-approved synthetic canaries, staging/lab environments, or policy-compliant observation of real traffic.

## 8. Comparing Smoke Tests, Synthetics, Canaries, and Real-Traffic Monitoring

| Method | Strengths | Limitations |
|---|---|---|
| **Post-fix smoke test** | Fast, can verify exact flow | Point-in-time snapshot only |
| **Scheduled synthetic probe** | Alerts before customers if on the exact path | May use dedicated identity, route, or payload size |
| **Canary deployment validation** | Detects regressions per revision | Requires representative traffic and traffic weights |
| **Real-user/application SLI** | Reflects actual user impact | Lagging signal, subject to sampling/retries, harder to pinpoint root cause |
| **Packet/flow metrics** | Pinpoints TCP/route/loss/trust failures | Does not prove full business workflow health |
| **Certificate inventory expiry alert** | Early warning for upcoming cert expiration | Valid cert in store does not prove the edge is serving that cert |
| **Runbook tabletop/lab rehearsal** | Validates operator procedures | Cannot replicate every production nuance |

These methods **complement** one another. Monitoring only the Secret expiration date will not catch a valid cert that an Ingress replica failed to reload; active TLS probes targeting actual endpoints are needed.

## 9. Checks Must Be Structured Before Deployment

Design template:

```yaml
# Illustrative contract, NOT a tool-specific manifest.
check_id: network-api-tls-edge-b
purpose: Detect wrong cert or handshake failure at edge-B
owner: platform-oncall
runbook: KB-NET-34-009
environment: staging
source: synthetic-prober-zone-west
target_host: api.example.invalid
target_port: 443
endpoint_identity: edge-b
protocol: tls
tls:
  sni: api.example.invalid
  verify_hostname: true
  verify_trust_chain: true
timeout_seconds: 5
interval_seconds: 60
attempts_per_interval: 1
fail_condition: 3 failed windows in 5 minutes
alert_severity: warning
maintenance_policy: explicit_silence_with_expiry_and_owner
labels:
  dependency: external-api
  failure_class: tls-peer-validation
```

**Note:** This schema is strictly a reviewable specification, **not** a ready-to-run configuration for Prometheus, Blackbox Exporter, Datadog, or any specific service. Before translating it into code, verify your organization's tooling, version, syntax, and permissions. Never put tokens, private keys, or client certificates into YAML runbooks.

## 10. Required Properties of a Safe Probe

A real probe must specify:

- **Source:** Pod/region/namespace/ISP/account, proxy policy, and network identity.
- **Target:** hostname/port, resolution method, actual remote IP, edge/tunnel, and expected owner.
- **Protocol:** ICMP, DNS UDP/TCP, TCP, TLS, HTTP/2, gRPC, QUIC — never substitute one for another.
- **Trust:** SNI/certificate verification/CA/mTLS per security policy.
- **Load profile:** request method/path, non-mutating, small payload, idempotent.
- **Timeouts:** connect, TLS/handshake, total; total duration must fit within the monitoring budget.
- **Cadence:** interval, number of attempts, burst budget, jitter to prevent thundering herds.
- **Thresholds:** how many failures over what duration; supplemented by event-driven and real-traffic signals.
- **Output:** status, duration, failure class, endpoint, timestamp, check version.
- **Notification:** alert owner, severity, runbook link, deduplication, escalation.
- **Stop conditions:** permission denied, health endpoint has side effects, or traffic exceeds quota → stop and report blocker.
- **Coverage:** what the check measures and what it does **not** measure.

Never design a check that sends `POST /charge` against real customer accounts; health/test APIs must have a non-mutating contract.

## 11. Pre-Fix Starting Point: Capturing a Comparable Baseline

Before intervening, when measurements are valid and permissions allow, record:

```text
2026-12-08T03:50:00Z baseline:
  60 one-minute windows over previous hour
  client TLS fresh handshake fail ratio (edge B) = 8/60 checks
  edge A healthy = 60/60
  backend R12 503 among same-path successful TLS = 6/120
  DNS A/AAAA and chosen remote IP distribution recorded
  route edge preference: primary=80%, backup=20%
  app p95 duration = 350 ms, 5xx rate = 1.2%
  telemetry sampling/clock uncertainty noted
```

This is illustrative data; the observation window must be long enough to reflect the failure cycle (certificate renewal cycles, DNS TTLs, rolling rollouts, network failovers). A 5-minute baseline can miss a once-daily glitch, and an average hides short spikes. When pre-fix data is unavailable, explicitly state **baseline missing** rather than fabricating estimates as historical measurements.

## 12. Immediate Post-Fix Verification: Three Independent Layers

1. **Configuration effective:** Have cert/route/Deployment changes actually rolled out to the right instance and revision?
2. **Transport/security functional:** Do DNS/route/TCP/TLS/mTLS PASS from the exact source/target without bypassing controls?
3. **User-level functional:** Have business HTTP/gRPC operations and real-traffic SLIs improved, not just probes?

Example:

```text
Config:
  edge-A/edge-B both report fingerprint NEW and valid SAN/chain
Transport:
  direct, approved-proxy, v4/v6 where applicable: TCP connected,
  fresh TLS handshake verifies with real client trust
Application:
  synthetic GET /health returns expected status/schema;
  R12 /checkout test with test tenant verifies without writes
Monitoring:
  active probes green across primary/backup, failure rate declines
Security:
  mTLS verification and egress restrictions remain enforced
```

A single `curl 200` might hit edge A and hide failures on edge B; a verified `openssl s_client` command does not prove the HTTP handler works. Record each PASS **at its specific boundary**.

## 13. DNS Checks: Which Question Are You Measuring?

Depending on the incident, distinguish whether:

- The resolver returns the correct **A/AAAA** records for the zone/region/service discovery.
- DNSSEC, TTL, or NXDOMAIN/SERVFAIL behavior matches policy requirements.
- Split-horizon/private DNS views resolve properly from the source network.
- Authoritative and recursive answers remain consistent across TTL/cache windows.
- Resolved endpoints are actually reachable over TCP/TLS/HTTP.
- Client caches or connection pools are still pinned to IPs removed from the serving pool.

Read-only illustrative commands:

```bash
# Run against an authorized resolver/context; do not arbitrarily query external public DNS.
dig +time=2 +tries=1 A api.example.invalid
dig +time=2 +tries=1 AAAA api.example.invalid

# OS resolver view may differ from dig:
getent ahosts api.example.invalid
```

**The `.invalid` TLD is strictly for documentation**, meaning queries are not expected to return real IPs. Replace it with an approved hostname when applying in practice. A `dig` result in a shell does not prove that Java/Netty/proxy runtimes use the same resolver or cache; real checks must run within the **exact runtime/path** or explicitly document the limitation.

### 13.1. A Positive DNS Check Can Miss Application Failures

An A record may be accurate while the application reuses pooled connections to an old IP: DNS probe PASS, HTTPS app FAIL. After DNS remediation, measure the **actual remote socket** and HTTP client retry/cache policies. Do not alter global TTLs or flush resolvers system-wide solely over one anomalous check result.

## 14. IP/Routing Checks: A Route Existing Is Not the Right Route

On an authorized host/netns:

```bash
# Replace documentation ranges with valid target addresses in your real environment.
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:abcd::20
ip -4 rule show
ip -4 route show
ip -6 route show

# Read-only interface packet/byte counters.
ip -s link show
```

A current route lookup is a point-in-time snapshot; it does not prove the path used during the incident or whether packets cleared firewalls and return paths. Where policy routing, VRF, or Pod netns differ, execute using the application's source interface/IP and namespace. Never modify routes with `ip route add/replace` as a “diagnostic” test.

### 14.1. Route Failover Checks Must Verify the Return Path

If a BGP preference change shifts the forward path from VPN-A to VPN-B while the return path still hits NAT state on A, TCP SYN-ACK packets may be dropped by a stateful firewall. A detector that only checks `BGP Established` or route presence produces a **false green**. Quota-bounded per-region TLS/HTTPS synthetics combined with flow logs on both sides provide stronger corroboration.

### 14.2. Why Traceroute Cannot Replace Service Probes

Tools like `traceroute`, `tracepath`, or `mtr` can help identify hops or path MTU issues, but their ICMP/UDP/TCP probes **do not necessarily match the protocol, 5-tuple, policy routing, or ECMP hash** of production HTTPS/gRPC traffic. Intermediate routers often rate-limit TTL-exceeded replies, showing `* * *` even when the application data plane works normally. Post-incident traces also fail to reconstruct historical routes. In runbooks, restrict them to authorized hypothesis-supporting checks, and never make “every hop responds to ICMP” a regression acceptance criterion.

## 15. TCP Checks: Handshake and Policy

Example for an authorized endpoint:

```bash
# Tests TCP connect only, not TLS/HTTP.
nc -vz -w 3 198.51.100.20 443

# Inspect sockets/listeners when you have admin privileges on the host:
ss -ltnp
ss -tnp
```

A TCP connect PASS proves the three-way SYN/SYN-ACK/ACK handshake succeeded under client semantics against that endpoint; it proves nothing about certificates or HTTP. A TCP connect FAIL must distinguish DNS (if hostname-based), routing, firewall REJECT/DROP, listener state, NAT/return path, conntrack, and proxies. Never assume a `ping` PASS substitutes for a TCP check; ICMP may be filtered differently from TCP.

### 15.1. UDP Has No Equivalent to “TCP Connect”

For DNS/QUIC/UDP-based protocols, calling `connect()` on a UDP socket usually only sets the local default peer without performing a handshake that proves the remote service is reachable. Detectors must verify an **application-level response** or transport-specific telemetry. Never treat UDP send success as a QUIC/DNS service PASS.

## 16. TLS Checks: Keep Hostname and Trust Validation Intact

For an authorized HTTPS service, inspect the exact TLS peer and enforce hostname verification:

```bash
# api.example.invalid and 192.0.2.20 are documentation placeholders.
# Force a fresh full handshake to inspect the certificate at a specific endpoint.
openssl s_client \
  -connect 192.0.2.20:443 \
  -servername api.example.invalid \
  -verify_hostname api.example.invalid \
  -verify_return_error \
  -showcerts </dev/null
```

Ensure you validate:

- `-connect` targets the actual endpoint IP/port; `-servername` sends SNI so the server selects the expected virtual host/certificate.
- `-verify_hostname` checks SAN/hostname according to OpenSSL version capabilities; never rely on Common Name when SAN mismatches.
- `-verify_return_error` ensures verification errors are treated strictly rather than ignored; checks must inspect exit codes/logs per tool/version.
- The chain includes the right intermediates and trust anchor for the **clients you need to protect**; OpenSSL's trust store does not automatically match JVM or browser trust stores.
- The leaf SHA-256 fingerprint differentiates certs between edges A and B; **different fingerprints are not inherently an error** if both certs are valid and trusted.
- An unexpired cert in inventory does not prove a live listener has reloaded it.
- A TLS handshake PASS does not prove the HTTP handler or upstream works.
- If TLS resumption is enabled, distinguish full handshakes from resumed sessions; only a fresh handshake validating the peer cert catches stale certificates.
- For **mTLS**, both server verification of client cert/trust and client verification of server cert apply, and each direction may have independent CA/identity rotation schedules.

### 16.1. Checking Public Certificate Expiration and SANs

When inspecting an authorized **public PEM certificate**:

```bash
openssl x509 -in public-leaf.pem -noout \
  -subject -issuer -serial -dates -fingerprint -sha256

openssl x509 -in public-leaf.pem -noout -ext subjectAltName
```

Do not include private keys in runbooks, do not run `openssl pkey` to dump keys, and do not log raw TLS traffic/headers containing credentials. An expiry alert should provide **lead time** aligned with rotation schedules (e.g., 30/14/7 days per policy), but only active TLS validation proves which certificate the listener is actually serving.

### 16.2. Constraints on mTLS Checks

If a probe requires a client certificate, it must be managed by an approved secret manager or workload identity; never embed private keys or PSKs into command lines, ConfigMaps, alert labels, or Git. Probes must also obey the same permission scopes, expiry, and revocation rules as real clients. A “probe missing mTLS reporting FAIL” is a false alarm if policy requires a client cert; conversely, a probe using a higher-privilege identity than real clients can create a false green.

## 17. HTTP Checks: Meaningful Status Codes and Payloads

More effective than checking only a TCP port:

```bash
# Example sending a time-bounded, non-mutating GET request.
curl --silent --show-error --fail-with-body \
  --connect-timeout 3 --max-time 10 \
  --output /dev/null \
  --write-out 'http=%{http_code} ip=%{remote_ip} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  'https://api.example.invalid/health'
```

`--fail-with-body` is available on supporting curl versions and should not be assumed where unsupported. A production probe should inspect **exit code + HTTP status + response contract**. `--fail-with-body` yields a nonzero exit code for most HTTP 4xx/5xx responses, though capturing response bodies through other means can leak internal data; avoid persisting bodies by default and constrain diagnostic verbosity.

**Separating status and response semantics:**

| Outcome | Maximum valid interpretation |
|---|---|
| DNS fail | Did not reach TCP/TLS; inspect resolver/path |
| TCP connect fail | Route/listener/firewall/proxy; does not prove cert failure |
| TLS verify fail | SNI/SAN/chain/trust/clock/mTLS at that exact hop requires investigation |
| HTTP 200 with expected schema | Health endpoint satisfies its declared contract |
| HTTP 200 with wrong body/schema | May be routed to a broken version or wrong application |
| HTTP 301/302 | Redirect; do not treat as PASS if target contract requires 200 |
| HTTP 401/403 | Possibly invalid synthetic identity or misconfigured policy; do not unilaterally open permissions |
| HTTP 502/503/504 | Proxy/upstream/backend failure; needs owner and request ID |
| Latency above threshold | Possible queuing/retries/GC/network issue; inspect phase timings |

### 17.1. Avoid Overly Shallow Health Endpoints

A `GET /health` returning 200 from a sidecar might not exercise `POST /checkout` or upstream mTLS; conversely, a high-frequency health probe hitting the database can overload it. Design **dedicated health contracts**: lightweight liveness, essential dependency readiness, and quota-approved/idempotent synthetic transactions using zero customer data.

## 18. Preserving Host/SNI Across Multiple IPs or Edges

Example strictly where direct connection is authorized:

```bash
# Same FQDN/SNI, two valid IPs within the test scope.
curl --resolve 'api.example.invalid:443:192.0.2.20' \
  --connect-timeout 3 --max-time 10 --fail-with-body \
  'https://api.example.invalid/health'

curl --resolve 'api.example.invalid:443:192.0.2.21' \
  --connect-timeout 3 --max-time 10 --fail-with-body \
  'https://api.example.invalid/health'
```

`--resolve` lets curl preserve the URL hostname, SNI, and Host header while pinning DNS mapping on a **direct path**. If curl traverses an explicit forward proxy, the proxy may resolve and connect to the origin independently, meaning client-side `--resolve` does not guarantee reaching a specific backend edge; record the actual remote socket and proxy logs. **Never bypass mandatory proxies** to force direct probing. If edges use anycast, hitting the same VIP still does not guarantee reaching the same PoP; rely on provider-supported edge identity headers or logs.

### 18.1. Per-Edge Probing Does Not Monitor Every Instance

An LB may sit in front of 50 worker replicas, two public VIPs, and three zones. Probing the two VIPs may validate external routing, yet **does not** prove every worker reloaded its certificate. Combine active probes against public-facing endpoints with per-instance configuration/metrics on each proxy and target; state exact coverage rather than claiming whole-fleet health from one sample.

## 19. Checking gRPC, HTTP/2, and HTTP/3 Using the Exact Protocol

- **gRPC:** An HTTP/2 status 200 can carry a nonzero `grpc-status`; verify RPC outcomes via trailers or client RPC status/deadline, not just HTTP status codes.
- **HTTP/2:** Multiple requests multiplex over one TLS/TCP connection; a health monitor reusing an existing connection fails to verify new handshakes or rotated certs.
- **HTTP/3/QUIC:** Typically uses UDP/443 with TLS 1.3 integrated into QUIC and no TCP SYN; a TCP port check can stay green even while blocked UDP/443 forces H3 fallback.
- **WebSocket/SSE:** A 101 switch or long-lived stream requires verifying handshake, heartbeats, and message delivery rather than treating long stream duration as latency failure.
- **DNS-over-TLS/HTTPS:** The TLS/HTTP endpoint may be healthy while resolver logic or answer payloads are wrong; verify application semantics.

Choose a probe/client that genuinely speaks the production protocol. When protocol fallback is valid by design, distinguish **degraded protocol** from **service down**; never use a `curl HTTP/1.1 200` check to declare HTTP/3 healthy.

## 20. Test Correctness: Defining PASS, FAIL, UNKNOWN, and SKIP

A detector needs at least four states:

| State | Meaning | Handling |
|---|---|---|
| **PASS** | Probe ran with the right source/target/config and met the contract | Record result, timing, and labels |
| **FAIL** | Probe completed and observed a contract violation or transport failure | Evaluate thresholds and corroboration |
| **UNKNOWN** | Probe lacked permissions/config/source/netns or telemetry was insufficient | Alert the monitoring owner; do not declare origin down |
| **SKIP** | Valid maintenance window or endpoint out of scope | Must have expiry/reason; never permanently mask failures |

**Never** report PASS when a job failed to run, telemetry is stale, DNS failed to resolve a placeholder hostname, or a health check silently disabled cert verification. Missing data must route to a dedicated **monitoring failure** branch to prevent false greens.

### 20.1. Separate Connect Timeout from Total Timeout

A probe configured with `connect_timeout=3s` and `total_timeout=10s` distinguishes:
- Exceeding 3s connect: suspect DNS, proxy, routing, or listener.
- Prolonged TLS handshake: TCP connected, but TLS/CA/proxy negotiation stalled.
- 8s HTTP response: TCP/TLS may be healthy while backend or proxy is queuing.
- 10s total: inspect payload size, retries, and server app behavior.

Never lump everything under one “timeout=10s” and blame “the network” for every FAIL.

## 21. Design Tests Around Failure Signatures, Not Familiar Commands

Three incidents sharing the symptom “API is slow”:

| Known root cause | Regression signature | Targeted probe |
|---|---|---|
| Expired cert on edge B | Fresh TLS with SNI at B fails verification | Per-edge TLS handshake + full HTTPS |
| BGP failover breaks return path | TCP SYN-ACK missing when backup is selected | Per-AZ/route TCP+TLS synthetic, route and flow metrics |
| Premature Pod readiness | HTTP 503 rises on the new revision only | Canary revision-specific HTTP semantics + target readiness |

Pinging a shared VIP misses all three regressions. If a detector is difficult to deploy from the exact source/path, document the limitation and add telemetry producers at appropriate hops instead of substituting a test from your laptop.

## 22. Intermittent Failure Distributions and Miss Probability

Suppose failures occur independently with probability `p` per probe across `n` independent probes. The probability of observing at least one FAIL is:

\[
P(\text{detect at least one failure}) = 1-(1-p)^n
\]

With `p=1%` and `n=100`, the result is approximately `1-0.99^{100} \approx 63.4\%`; **100 probes still carry a ~36.6% chance of missing the error**, assuming independence. If failures cluster in bursts, by zone, or via connection affinity, trials are **not independent**, and this formula cannot be applied directly.

### 22.1. Why a Once-Per-Minute Probe Can Miss a 3-Second Outage

A detector executing strictly once per minute can repeatedly miss random three-second glitches whenever its schedule falls outside the outage window. Mitigations:
- Instrument error counters on real traffic.
- Capture attempt-level failures and retries in client telemetry.
- Expand coverage across zones/sources **within your load budget**.
- Emit event-driven alerts on config changes, rekeys, and deployments.
- Apply sensible probe jitter/sampling to break scheduler lockstep.
- Use scoped, temporary elevated diagnostics with an owner when corroboration is needed.

Do not crank probe frequency up to the point of DDoSing dependencies or incurring unapproved costs.

## 23. Alert Thresholds: Don't Page the Company on One Timeout

Example signal definition:

```text
Probe interval: 60 s, one request per region
Critical: at least 3 failures in last 5 attempts
AND corroborated real-user 5xx/error budget burn
Warning: one region's TLS certificate verify failures >0 in 2 windows
No-data: expected probe missing for 3 minutes -> monitoring alert
Maintenance: explicit owner + expiration, still log outcomes
```

Thresholds are **illustrative** and must be tuned to baselines, SLOs, impact, traffic volume, receiver expectations, and failure classes. For security-critical issues like an invalid certificate, alerting may need to fire much faster than for latency variance; for unrepresentative 1-in-1,000 glitches, establish cohort scoping and statistical confidence.

### 23.1. An Alert Without a Next Step Is a Poor Alert

Every alert should include:
- Check name, symptom/failure class, and severity.
- Source region/netns and destination, protocol, resolved/actual remote IP.
- Timestamps/`last_success`/`last_failure`, and attempt counts in the window.
- Error class (DNS/TCP/TLS/HTTP/no data) and recent changes.
- Link to a **stable versioned runbook**, plus dashboard/log/capture queries.
- Owner, escalation path, maintenance state, and correlation/incident ID.
- Safe first action, e.g., “compare 2 failure signatures across edge A/B,” never “restart all pods.”

Never embed credentials or customer identifiers in alert labels or Slack payloads.

## 24. SLOs and Error Budgets Require the Right Denominator

Suppose an availability SLO is `99.9%` of **logical valid requests** over 30 days, giving an error budget of `0.1%`. A 2% error rate over 5 minutes across a sufficiently large cohort yields a burn rate of roughly `2% / 0.1% = 20×` when the error definition and denominator match the SLO. However:

- `20×` is valid only if SLI and error budget definitions align.
- Synthetic attempts do not automatically equate to user logical requests.
- HTTP 200 after retries can hide attempt-level TLS failures.
- Client p95 latency is not network RTT.
- Ratios across 10 synthetic probes have far higher variance than across 10,000 valid requests; always check sample counts.
- Multi-window burn rates/durations and alert severities require separate tuning.

### 24.1. Latency SLOs Usually Require Application Measurement, Not Just Ping

An SLO stating “95% of checkout responses complete under 500 ms” requires clear monotonic end-to-end client/server semantics spanning proxies, queues, and retries. It cannot be proven by a 5 ms ICMP ping. Network latency checks help isolate bottlenecks, but they remain a **contributing signal**, not a replacement for the SLO.

## 25. Metric Labels to Keep and Labels to Avoid

| Keep | Why | Caution |
|---|---|---|
| service, environment, region/zone | Narrow down blast radius | Use normalized values, low cardinality |
| protocol, IP family, probe class | Separate TCP/TLS/HTTP | Do not conflate QUIC with TCP |
| endpoint group, tunnel ID | Compare primary/backup | Do not expose secret topology publicly |
| failure_class | Actionable alerting | Standardize DNS/TCP/TLS/HTTP |
| client library/version class | Separate trust/reuse behavior | Avoid unconstrained free-form labels |
| bounded instance/revision | Catch canary regressions | Watch Pod/ephemeral ID volume |

Never use request ID, customer ID, TCP source port, or raw full query URLs as **Prometheus labels**: they cause cardinality explosions, high storage cost, and privacy leaks. Keep per-request details in RBAC-protected logs/traces with appropriate retention, linking via exemplars where supported.

## 26. Dashboards and Alerts Differ from Incident Postmortems

A strong dashboard answers:
- When did the check last run? Is there any **no data** gap?
- Failures by layer/cohort? Are retries masking attempts?
- Do certificates currently presented at **all intended endpoints** have valid chains/SANs?
- What is the status of primary/backup routes, selected nexthops, and BGP/VPN health?
- Did app error rates and latencies shift by release or region?
- What is the synthetic pass rate alongside confidence/sample count?
- Do alerts link directly to a runbook and owner?

Dashboards do not execute remediation. Runbooks must explain **how to query and interpret** panels and specify when NOT to act due to missing evidence. Never trigger automatic rollbacks purely from a red dashboard panel without guardrails.

## 27. Canary Validation with Stop Thresholds and Rollback Triggers

A change fixing TLS, routing, or application behavior should follow a plan:

1. Clear scope: one authorized Ingress replica, zone, or traffic cohort.
2. Baseline: pre-change error, latency, handshake, and version metrics for the same cohort.
3. Canary: small rollout confirming the updated configuration is effective.
4. Exact-path probes: DNS/TCP/TLS/HTTP/mTLS as applicable.
5. Guardrails: thresholds, data freshness, minimum request counts, timeouts.
6. Soak/wait: long enough to catch intermittent faults and cache propagation.
7. Expand only upon PASS and confirmed monitoring reliability.
8. Abort/rollback when pre-defined triggers fire, under proper authority.
9. Post-verify all paths, security policies, and fallbacks.
10. Record change ID, rollback decision, artifacts, and owner.

**Rollback triggers** may include TLS cert verification failures, 5xx spikes past threshold, unavailable dependencies, or lost routes. However, rollbacks must account for certificate expiration, DB schema migrations, compatibility, and network state; there is no universally safe default “revert everything” button.

### 27.1. When Metrics Lack Sufficient Sample Size

Never declare PASS if a canary processed only 2 requests in 5 minutes while targeting a rare 1% regression. Wait for or route additional **approved** traffic, or record the state as “insufficient evidence”; never force unbudgeted production load tests just to inflate sample counts.

## 28. Detectors Must Verify Security Regressions

A fix that “makes HTTP PASS” might open a firewall wide or disable certificate verification, creating a security incident. Run authorized negative controls:

- Requests lacking client mTLS identity **continue to be rejected** in lab/staging per policy.
- TLS hostname mismatches **continue to FAIL** on a designated lab endpoint.
- Forbidden egress destinations **remain blocked**; never probe outside approved target lists.
- NetworkPolicy segmentation across namespaces/tenants remains enforced.
- Proxy auth returns 407 for invalid test identities per policy, without real secrets.
- Unauthorized HTTP requests receive expected 401/403 rather than flipping to 200.
- Public listeners do not inadvertently expose management/admin ports.

**Negative security tests must run only in lab/staging or authorized environments** with test identities and approved scopes. Never send unauthorized traffic or probe across segmentation boundaries in production just to “prove policy works.”

## 29. Reproducing Failures to Validate Detectors Without Breaking Production

Three safe tiers for testing alert logic:

| Tier | Safe approach | Limitation |
|---|---|---|
| Unit/config test | Feed synthetic monitor inputs for FAIL/PASS/no-data | Does not test real network paths |
| Staging fault injection | Controlled staging cert mismatch, blocked test route, or backend 503 | Requires staging parity and owner; avoid real secrets |
| Production shadow observation | Compare telemetry/checks against real incidents and safe canaries | Never inject live faults to test |

A runbook may be marked **“detection verified”** only when evidence shows the detector recognizes the exact failure signature at the appropriate tier without false greens or no-data blind spots. If the fault path has not been exercised, record “detector configured; sensitivity not yet verified” rather than PASS.

### 29.1. Rehearsing Rollback and Escalation Scenarios

Tabletop exercises to walk through:
- Active TLS probe reports leaf expired on edge B: who owns the CA vs. Ingress?
- TCP fails before TLS: network receives the ticket—which logs or captures are needed?
- Probe engine loses its token or permission: who receives the monitoring-no-data alert?
- Rolling back a cert causes old mTLS client CAs to be rejected: how do we halt safely?
- BGP failover picks backup while HTTPS fails: is there a separate runbook for asymmetric return paths?

Such rehearsals validate **people, permissions, and observability** without causing real outages.

## 30. A Runbook Is Not Just a List of Commands

A production-grade runbook enables an on-call engineer who was never involved in the prior incident to understand:

| Field | Minimum content | Rationale |
|---|---|---|
| ID, title, and version | `NET-RUN-009 v1.2`, repo/review date | Traceability and doc rollback |
| Purpose/scope | Which failure, source/destination/path | Prevents applying to the wrong outage |
| Trigger | Alert name, query, threshold, link | Explains why the runbook was opened |
| Impact & severity | User cohorts, business impact, SLO | Prioritizes response |
| Prerequisite & access | RBAC, context, host/netns, owner | Prevents running in wrong cluster/tenant |
| Path diagram | Client→DNS/proxy→edge→backend/return | Shows which measurement points apply |
| First-safe-check | Read-only commands, expected observations | Avoids destroying evidence |
| Decision tree | DNS/TCP/TLS/HTTP branches | Prevents indiscriminate restarts |
| Diagnosis evidence | Request/flow/trace ID, timestamps, uncertainty | Establishes high-confidence findings |
| Remediation | Approver, approved change, preconditions | Separates observation from mutation |
| Rollback | Thresholds, executor, dependencies | Limits blast radius |
| Validation | Pre/post, exact cohort + negative controls | Confirms safe and accurate fix |
| Recurrence detector | Check ID, interval, threshold, owner | Prevents silent recurrence |
| Escalation | When to page Network/PKI/App/SRE | Eliminates finger-pointing delays |
| Known limitations | Sampling, unavailable logs, uncovered paths | Prevents overconfident conclusions |

Documentation lacking an owner or direct link from alerts is rarely usable under on-call pressure. Maintain a stable artifact path, regular review cadence, and **active/deprecated** status flags; never leave conflicting runbooks live without clear precedence.

### 30.1. Markdown Runbook Template

```markdown
# NET-RUN-009 — TLS handshake fails after edge cert rotation

Owner: Platform On-call / PKI
Reviewed: YYYY-MM-DD
Incident: INC-EXAMPLE
Change: CHG-EXAMPLE
Detector: network-api-tls-edge-b
Source cohort: synthetic-prober-zone-west
Target: api.example.invalid:443, edge-B
Severity: Warning unless user error budget burn confirms critical

## Trigger
- 3 failed TLS validation windows in 5 minutes; fresh handshakes.
- No-data alert is separate; do not treat missing samples as success.

## Safe triage (read-only)
1. Confirm alert freshness, source, target and maintenance state.
2. Check DNS/route/TCP from approved source. If TCP fails, go network.
3. If TCP passes, compare SNI+SAN+chain on intended edges.
4. Compare effective proxy cert fingerprint with PKI release record.
5. Check backend HTTP contract separately from TLS success.
6. Keep request ID, timestamp UTC and redacted evidence.

## Escalation and change
- PKI owns certificate, Platform owns proxy reload, Network owns path.
- No certificate verification bypass; no unapproved restart.
- Any configuration change requires existing change-control process.

## Validate
- New verified TLS handshakes across affected edges.
- HTTPS application synthetic and user-facing error SLI.
- mTLS/egress negative controls remain enforced.
- Monitor multiple windows and record exact results.
```

This is a curriculum template, not production commands or real tickets. When authoring internal runbooks, replace placeholders with owned resources and keep credentials/private keys out of files.

## 31. Decision Trees Should Start with the Observed Failure

```text
Alert fires / synthetic FAIL
    |
    +--> Probe missing/no data?
    |      -> Monitoring job, credentials, permissions, collector
    |
    +--> DNS error?
    |      -> Resolver/QNAME/QTYPE/cache/source view
    |
    +--> TCP connect error?
    |      -> Actual IP, route, firewall, listener, NAT, reply
    |
    +--> TLS verification error?
    |      -> SNI/SAN/chain/expiry/client trust/mTLS
    |
    +--> HTTP 4xx/5xx or slow?
    |      -> Proxy upstream, revision/ready state, backend/logs
    |
    +--> Synthetic PASS, user SLI FAIL?
           -> Coverage gap, identity, method, payload, region,
              retry/connection reuse, real-user cohort
```

Document explicit **stop conditions** on every branch. If TCP cannot connect, do not tell the responder to inspect certificates against another hostname and alter CA stores. If the probe source lacks egress permissions, it may be a monitoring misconfiguration; verify ownership and policy before declaring the service down.

## 32. Runbook Commands Need Context and Expectations

**Insufficient:**

```text
Step: Run curl, ip route and tcpdump. If still broken restart gateway.
```

**Better:**

```text
Step: On affected Pod network namespace, note actual remote IP/port.
Command: ip -4 route get <approved destination IPv4>
Expected: route via approved egress gateway for source subnet.
If not: record table, source, time and escalate Network owner;
do NOT modify route in read-only triage.

Step: Use authorized synthetic identity to make one HTTPS request.
Expected: TLS verify=true, HTTP 200 with health response contract.
If TLS fail: stop HTTP conclusions; collect peer cert/SNI and PKI owner.
If HTTP 503 after TLS: collect proxy upstream target and App owner.

Stop: endpoint may mutate customer state or synthetic authorization
has expired; report BLOCKED rather than retrying indefinitely.
```

Commands with `<...>` placeholders are templates; substitute authorized values before execution. Never leave literal shell placeholders unreplaced or assume a command succeeded without running properly. **Never** ask operators to copy/run commands containing passwords exposed in process arguments or shell history.

## 33. A Minimal Safe Bash Probe and Its Limitations

The snippet below is strictly an **illustrative example intended for an authorized staging endpoint**. It does not handle scheduling, does not modify networking, and contains no credentials. Curl must support `--fail-with-body` if you opt to use it; here, HTTP status is inspected explicitly.

```bash
#!/usr/bin/env bash
# Example: one staging-only HTTP check, no writes to target.
set -u

url="https://api.example.invalid/health"
tmp="$(curl --silent --show-error \
  --connect-timeout 3 --max-time 10 \
  --output /dev/null \
  --write-out '%{http_code}' "$url")"
rc=$?

if [ "$rc" -eq 0 ] && [ "$tmp" = "200" ]; then
  printf 'PASS layer=http status=%s\n' "$tmp"
  exit 0
fi

printf 'FAIL layer=http curl_exit=%s status=%s\n' "$rc" "$tmp"
exit 1
```

Key caveats:

1. This is merely **a single HTTP status probe**; it does not validate body schema, certificate expiry margin, all edges, gRPC statuses, or mTLS unless explicitly configured.
2. Curl verifies TLS using runtime trust settings by default; never add `-k`.
3. If system proxy settings/env vars differ from the real application, the probe may take a different path; record the effective proxy and actual remote IP.
4. `curl --silent --show-error` may write error text/hostnames to stderr; production logs must enforce RBAC and avoid printing secrets.
5. Execute probes via an approved scheduler with bounded frequency/concurrency and ship outputs to monitoring; avoid homegrown infinite loops.
6. A 200 status can originate from a cache, proxy, or overly shallow health handler; verify where the response came from and whether it satisfies the contract.
7. If DNS resolution for `.invalid` fails in this example, that is expected because the documentation domain does not exist; never mistake running the sample for validating a live service.

### 33.1. An rc=0 Exit Code Is Not the Entire SLO

A script passing in staging does not prove the production path; a single production HTTP 200 does not prove every customer workflow works. Design separate checks for **transport security + app semantics + user SLIs**, and correlate signals when alerting.

## 34. Engineering Checklist for Runbook Pull Requests

Before merging documentation or monitor changes:

- Are incident/change IDs and root-cause confidence documented?
- Do alert names, probe sources/targets, and owners match the current system?
- Is every command clearly marked as read-only vs. mutating action?
- Are all input placeholders defined along with where to retrieve real values?
- Are expected PASS/FAIL outputs and per-branch next actions included?
- Are rollback triggers and approval authorities specified without defaulting to restarts?
- Are secrets, private topology details, and customer data kept out?
- Do timestamps include timezones and clarify event-time vs. ingest-time semantics?
- Are A/AAAA, proxy/noProxy, and source netns aligned appropriately?
- Do post-fix security negative controls remain effective?
- Are alert/runbook links permanent and escalation recipients valid?
- Do existing static lint/schema pipeline checks pass (maintained by pipeline owners), without requiring responders to run manual builds during incidents?

Runbooks should live under version control and undergo code-style reviews. Yet **text diffs alone are not enough**: periodically rehearse dashboard access, permissions, and measurements.

## 35. Governing Ownership, Status, and Lifecycle of Runbooks

Every runbook needs:

- **Owner:** a team accountable for maintenance, not merely the original author.
- **Reviewer:** network/PKI/security/application owners proportional to affected hops and risk.
- **Last verified:** date tested in staging or observed incident, plus tool versions.
- **Active/deprecated:** archive or redirect when endpoints or architectures change.
- **Change history:** rationale for changing thresholds, detectors/queries, or expected outputs.
- **Escalation path:** valid on-call rotation and backup owner.
- **Access prerequisites:** read-only dashboards/logs first; privileged actions solely via owners.
- **Runbook dependencies:** DNS/LB/CNI/PKI/monitoring changes that can break detectors.
- **Security/privacy:** minimize data and retention per policy; keep secrets out of Git and chat.

An outdated runbook with pre-migration hardcoded IPs can lead an operator to verify a retired edge and declare “healthy” while customers fail on the new edge. Reviews must point to dynamic inventory or an authoritative source of truth rather than stale diagrams.

## 36. Treat Every Detector as a Production Service

Detectors suffer outages too:
- Prober Pod crashes, gets evicted, or schedules into the wrong zone relative to source intent.
- Monitoring credentials or tokens expire.
- Stale truststore on the prober creates false-positive TLS failures.
- Service discovery target list misses newly added edges.
- New environments spin up with no probe or owner.
- Collector sampling drops or log ingestion lags.
- Alertmanager notification receivers or silences are misconfigured.
- Firewall edits block the prober's source IP while leaving user paths unaffected (or vice versa).
- Probes continuously reuse connections, missing fresh-handshake expiry bugs.
- Probes keep running with stale caches while dashboards display the last PASS.

Therefore, implement **meta-monitoring**: job uptime, last-successful-run timestamps, target inventory freshness, no-data alerts, notification delivery tests, and periodic reviews. Separate “service down” from “probe unhealthy” via failure class and owner; **losing the probe does not mean the service is healthy**.

### 36.1. Avoiding Circular Dependencies

If the alerting pipeline relies on the exact API being probed to deliver notifications, an outage in that API silences the alert. Design monitoring and notification transport with adequate architectural independence. Complete independence may be impossible, so explicitly document shared dependencies and fallback procedures for major outages.

## 37. Measuring Post-Operational Effectiveness of Runbooks and Detectors

Key metrics:

| Metric | Meaning | Pitfall |
|---|---|---|
| Time to detect (TTD) | Failure onset to actionable alert | True onset time can be obscured by clocks/sampling |
| Time to acknowledge | Alert firing to on-call ack | Acknowledging is not remediation |
| Time to mitigation | Incident start to reduced user impact | Retries can mask ongoing user pain |
| Mean time to recover (MTTR) | Failure start to defined recovery | Outliers skew means; cohorts vary |
| Detection coverage | % of failure modes with a detector | Counting rules does not prove sensitivity |
| Alert precision | % of alerts that are actionable true positives | Must not ignore false negatives |
| Alert recall/sensitivity | % of target incidents detected | Many errors lack complete ground truth |
| Runbook execution success | Responders complete safe triage/validation | Use for system improvement, not speed pressure |
| False-negative count | Incidents that recurred undetected | Must correlate customer tickets and logs |
| Security regressions | Any bypass/privilege widening post-fix? | HTTP 200s can mask policy violations |

An overly sensitive detector firing 500 alerts/day destroys responder trust; an overly quiet detector misses real outages. Tune for business impact, specificity, actionability, and signal quality rather than raw alert counts alone.

## 38. Post-Rollout and Pre-Closure Verification Checklist

Close the technical validation phase of an incident only when:

1. Applied changes have a recorded change ID and owner.
2. **Effective state** was read directly on live instances/hops, not merely desired config.
3. The **original failing cohort** and related dependencies were verified.
4. DNS, IP/route, TCP, TLS/mTLS, and HTTP/gRPC were verified cleanly by failure layer.
5. Negative security controls still pass.
6. Application SLIs/SLOs and error/latency rates improved over a sufficient window.
7. HA/failover/backup paths were safely inspected under authorization without forcing live faults.
8. Recurrence alerts/queries have an owner, schedule, and check version.
9. No-data handling, probe permissions, and alert routing were tested.
10. The runbook defines steps, expected outputs, rollback, escalation, and limitations.
11. No unmitigated unknown blockers remain likely to trigger recurrence without formal risk sign-off.
12. Unimplemented checks or follow-up learnings were tracked in the backlog with deadlines and owners.

If items 8–10 remain incomplete, you may mark **user impact mitigated**, yet you have not closed the “prevent recurrence” action item. Report accurate status instead of claiming “closed forever.”

## 39. Case Study A — New Certificate Updated, One Edge Not Reloaded

**Initial incident:** TLS handshakes on edge-B failed because the leaf cert SAN omitted the hostname; PKI fixed the Secret and edge-A served HTTPS 200.

**Flawed runbook:** “After rotation, verify Secret NotAfter and run one curl to the hostname.” This never inspects the leaf certificate actually presented by B.

**Proper design:** List every intended serving endpoint/instance, run fresh TLS handshakes with SNI/hostname verification from appropriate sources to both edge-A and edge-B, read SHA-256 fingerprints/chains, and check HTTP health per edge. Alert if any edge fails across multiple windows or if listener certificates diverge from approved inventory state, backed by a no-data alert.

**Falsifier:** Edge B presents the valid cert yet clients still fail mTLS due to a separate client CA mismatch; do not blindly blame certificate hot-reload. Negative control: an invalid hostname continues to be rejected in staging.

## 40. Case Study B — Detector Using Insecure Curl Always Reports Green

**Incident:** A certificate expired and customers experienced browser/Java TLS errors, while the synthetic running `curl --insecure -I` kept returning HTTP 200.

**Root cause:** The check disabled the exact requirement clients depended on: certificate validation. `-I` also switched GET to HEAD, potentially hitting a different handler path.

**Action:** Fix the monitor to enforce hostname/SNI, trust verification, and the intended method/path; staging fault injection with a dummy expired cert must drive the monitor to FAIL. Never push dummy certs to production. Document safe check commands in the runbook and state explicitly that `--insecure` is **invalid** as an acceptance check.

## 41. Case Study C — Ping Is Green, TCP/443 Blocked by Egress Firewall

**Symptom:** A firewall rule edit prevented the application from opening TCP/443 to a partner API. Pings to a public IP still passed.

**Improved runbook:** From the same application namespace, check actual resolved/remote IPs, TCP SYN/route/firewall counters, TCP connect, and full HTTPS through the approved proxy path. Detectors must exercise the app-like TCP/HTTPS path rather than relying solely on ICMP reachability.

**Falsifier:** TCP establishes and TLS verification fails; in that case a TCP firewall deny no longer explains the failure. Never open allow-all egress as remediation.

## 42. Case Study D — BGP Backup Is Up, Return Path Remains Broken

**Incident:** After failover, the backup tunnel showed BGP Established while HTTPS suffered SYN timeouts. Flow logs showed SYNs reaching the backend, while SYN-ACKs dropped on a return path traversing a different stateful gateway.

**Right detector:** Synthetics originating from both source zones across primary and backup paths measuring TCP+TLS alongside per-tunnel route/flow telemetry; alert whenever backup is selected while fresh TCP fails to complete. Include forward/return path diagrams, NAT mappings, and read-only commands in the runbook.

**Limitation:** A probe from the office taking only primary never tests backup. Never force a BGP failover in production solely to exercise the detector.

## 43. Case Study E — Deploy R12 Is Ready, Business Endpoint Returns 503

**Incident:** R12 `/health` returned 200 while `/checkout` returned 503 because the database connection pool was unready.

**Flawed check:** Readiness probes and synthetic `GET /health` kept dashboards green.

**Better check:** Canary probing against a non-mutating test business endpoint with request ID tracking, checking backend revision, 503 rate, and latency; app owners align readiness probes with true critical dependencies.

**Falsifier:** R12 fails only in zone west while R12 east is healthy; investigate zonal routing, DB placement, and confounding factors before blaming the deployment artifact.

## 44. Case Study F — HTTP/2 Pooled Connections Mask Stale Certificates

**Incident:** Proxy-A loaded the new cert while proxy-B kept the old one. A long-lived synthetic HTTP/2 client reused an existing connection to A established before rotation, continuously reporting HTTP 200.

**Runbook and detector:** Maintain two independent checks: (1) fresh TLS handshakes targeting every intended TLS endpoint, and (2) request-level HTTP/gRPC SLIs reflecting real client usage. Record connection age, TLS resumption, and peer certificate context where telemetry supports it.

**Avoid:** Tearing down all production connections just to “test rotation”; use quota-bounded probers or staging for fresh-handshake validation.

## 45. Case Study G — mTLS “Fixed” by Disabling Client Cert Requirement

**Incident:** Client CA rotation lacked overlap, breaking mTLS handshakes. A temporary hotfix switched `clientAuth` from required to optional, turning HTTP probes green.

**Problem:** The service became reachable by unauthorized identities: PASS on availability, **FAIL on security**.

**Runbook requirement:** Positive mTLS validation using an authorized test identity alongside a staging negative control confirming missing or untrusted client certificates are rejected. PKI owners execute overlapping CA rollouts and scheduled revocations; security regression alerts stay independent of HTTP health.

## 46. Case Study H — Error-Rate Alert Miscounts Request Attempts

**Data:** 1,000 logical requests generated 1,200 attempts due to retries; 80 attempts timed out on connect, resulting in only 10 final logical failures.

**Assessment:** Attempt-level transport degradation is worth investigating, yet calling 80/1,000 the user-visible failure rate misstates impact when retries belong to the same logical request. Track both attempt failures and logical SLI error rates with explicit denominators.

**Verification:** Correlate request IDs, attempt numbers, and client retry/target switches. Never tweak production timeouts or retries merely to make metrics look cleaner before root-cause analysis.

## 47. Case Study I — Probe Lacks Permissions, Dashboard Shows Stale PASS

**Incident:** The prober identity expired and the job stopped running at 09:00. At 10:00 the dashboard still plotted the last `probe_success=1` value while the backend was actually failing.

**Detector fix:** Emit last-run timestamp/age metrics and alert on **no data / collector unhealthy**; dashboards must never treat the last green point as current PASS. Document how to check the prober service account, network source, scheduler, exporter/notification pipeline, and monitoring owner in the runbook.

**Falsifier:** Probes run freshly and pass while real users fail in another cohort: that indicates a coverage gap rather than a broken monitoring job.

## 48. Case Study J — Once-Per-Minute Probe Misses a 3-Second Outage

**Incident:** Three-second BGP route flaps occurred every few hours, spiking real-user TCP timeouts in short bursts. A probe scheduled at `:00` each minute stayed green.

**Explanation:** Sampling frequency and phase missed the failure window. Sparse checks or jobs synchronized with scheduled routing changes create false greens. Increase cadence carefully within load budgets, pair with real-user attempt-level error counters, monitor selected route/forwarding telemetry, and correlate alerts with BGP transitions rather than relying solely on a single SYN RTT probe.

**Verification:** Replay historical event logs against detector rules in a test environment; never force route flaps in production. Evaluate time-to-detect and missed-incident rates per cohort.

## 49. Case Study K — Certificate Inventory Is Green, Listener Still Serves Old Cert

**Context:** The new Secret expires in 300 days, so the inventory check reports PASS. One Ingress instance never reloaded and still serves an old certificate expiring in 2 days.

**Why the detector missed it:** The check inspected the **desired certificate object** rather than the **peer-presented certificate**. Update the runbook to track both store inventory and actual certificates observed via fresh handshakes per endpoint. Alert early when any edge's expiry margin falls below policy or when served versions/fingerprints fall outside the permitted rollout overlap.

**Note:** Differing fingerprints across edges during an active rollout are not automatically a FAIL if both certs are valid and authorized; check rollout policy and windows before paging.

## 50. Case Study L — Negative Security Control Forgotten After Firewall Fix

**Incident:** The network owner opened outbound HTTPS to resolve TCP timeouts. Application synthetics passed with HTTP 200, but the new rule also exposed an out-of-scope admin endpoint.

**Runbook adjustment:** Validate both availability **and** segmentation. In lab/staging or with approved synthetic identities, verify forbidden paths still DENY while permitted partner APIs PASS; inspect exact firewall rules, source IPs, and destination ports, raising a security regression if rules are overly permissive.

**Avoid:** Actively probing unauthorized production admin endpoints to test controls; never replace ACLs with `allow all` or flush NAT state indiscriminately.

## 51. Case Study M — Canary Marked PASS After Only Two Requests

**Incident:** A regression occurred on roughly 1% of new TLS connections; canary R14 received just two requests, both returning HTTP 200, prompting the pipeline to promote to 100% traffic.

**Analysis:** At `p=1%`, two samples easily pass by chance. Enforce minimum sample counts and windows, fresh connection tests, real-user attempt-level TLS error checks, route/edge cohort guardrails, and an **insufficient evidence** state instead of PASS. Grow traffic gradually with owner oversight rather than blasting unbudgeted load tests to collect samples.

**Falsifier:** Sufficient fresh-handshake samples across all target edges yield zero TLS errors at the required confidence level, allowing planned progressive rollout to proceed.

## 52. Case Study N — DNS Check Is Green, Java Still Connects to Old VIP

**Context:** After DNS cutover, `dig` from the prober returned the new VIP B correctly; Java clients in Kubernetes held pooled sockets to VIP A (whose backends were drained) and saw 503s.

**Analysis:** Shell DNS resolution and accurate DNS records do not prove in-app resolver or connection pool state. Enhance detection with per-client actual remote sockets, connection age, and HTTP attempt telemetry on the real path; link DNS TTL, caching, resolvers, and app pool metrics in the runbook. Never roll-restart fleets just to flush caches before verifying and securing owner approval.

## 53. Case Study O — HTTP/3 Falls Back to HTTP/2 While Monitor Reports HTTP 200

**Incident:** A firewall filtered UDP/443 on one source ISP; browsers/clients fell back to HTTP/2 over TCP and got HTTP 200, but latency climbed and H3 traffic dropped to zero.

**Detector:** Track negotiated protocol/ALPN and QUIC handshake, fallback, and error rates if HTTP/3 is a requirement; probe with an H3-capable client from the affected ISP using an authorized identity. A `curl HTTP/1.1 200` check proves only fallback viability, not QUIC path health.

**Runbook:** Separate protocol degradation from availability outages; coordinate with network/security owners rather than opening UDP/443 globally without checking policy.

## 54. Case Study P — Runbook Says “Restart Gateway,” On-Call Causes Wide Outage

**Context:** In an earlier incident, responders fixed a misloaded cert by restarting the proxy gateway. The resulting runbook merely stated `restart gateway when TLS fails`. When DNS NXDOMAIN later recurred, on-call restarted every gateway even though the fault was in the resolver.

**Mistake:** Turning a **context-specific remediation** into a blanket command for any TLS/HTTP symptom. Update the runbook with a DNS→TCP→TLS→HTTP decision tree, required evidence, approvals, service owners, blast radius, rollback, and stop conditions. Version the runbook with security/peer reviews and tabletop drills; never trigger automated restarts from alerts without validation predicates.

## 55. Case Study Q — Alert Generates 500 Pages/Day from Spurious Timeouts

**Data:** A prober Pod hit CPU throttling and DNS cache stalls; a strict 1-second single-check timeout generated 500 alerts/day while user SLIs remained healthy.

**Detector fix:** Monitor probe execution delay, resource limits, connect/TLS/total phase breakdowns, sample counts, and source labels; require sustained multi-window thresholds and user-impact corroboration, or relocate the prober with owner approval if the source is unrepresentative. Never blindly bump timeouts to 120s and hide genuine short outages.

**Stop condition:** If the prober itself is unreliable, raise a monitoring-health alert and downgrade trust in that signal per policy instead of blaming every FAIL on the backend.

## 56. Case Study R — Detector Works, On-Call Cannot Execute the Runbook

**Context:** A TLS verification failure alert fired properly, linking to a previous team's runbook. The incoming on-call engineer lacked permissions for cloud VPN logs, the probe secret had expired, and the guide referenced a deprecated CLI that no longer existed.

**Analysis:** Detection worked, yet the **response chain** broke. Fix ownership, escalation paths, doc links/versions, read-only RBAC, fallback evidence paths, CLI versions/commands, and maintenance/no-data policies; run a tabletop exercise acting as the new on-call engineer. Never declare a runbook “ready” merely because a Markdown file exists.

**Verification:** Have an engineer uninvolved in the original outage walk through triage in an authorized environment, log gaps/assumptions, and update the documentation. Never share admin credentials to bypass access gaps during an on-call shift.

## 57. Self-Study Exercises with Answers

### Exercise 1 — Why isn't verifying a fix with HTTP 200 enough to close a “prevent recurrence” action item?

**Answer:** HTTP 200 reflects only one point in time, from one source, over one path. Closing a recurrence-prevention item requires a defined failure signature with a recurring detector, alert/owner, updated runbook, and safe evidence proving the detector catches the original fault condition. If the fault condition hasn't been verified, mark it `configured, not validated`.

### Exercise 2 — How does a runbook differ from a dashboard?

**Answer:** Dashboards visualize signals; runbooks guide responders through choosing filters/reading results, isolating failures by layer, gathering evidence, honoring stop conditions, escalating, exercising authority, and running post-validation. Linking “open dashboard” without expected outputs or branch actions is insufficient.

### Exercise 3 — The new Secret has a NotAfter date far in the future, so should expiry monitors PASS for every edge?

**Answer:** No. A Secret represents desired state; an Ingress proxy may have failed to reload and still serve an expired public cert. Active fresh TLS handshakes with SNI/hostname verification against live endpoints plus per-instance metadata are needed; inventory expiry complements rather than replaces live checks.

### Exercise 4 — Why is `curl -k` unsuitable as a certificate acceptance test?

**Answer:** `-k` disables peer certificate, trust chain, and hostname verification, allowing HTTP 200 while real clients fail TLS. Verification must preserve SNI, client truststores, CA chains, and mTLS policies; safe negative controls should prove invalid hostnames remain rejected.

### Exercise 5 — Does a BGP neighbor in Established state prove HTTPS over the backup VPN is healthy?

**Answer:** No. Prefixes might be wrong or unselected, return traffic may hit a stateless firewall, listeners may be down, or TLS may fail at the backup edge. Verify selected route/forwarding telemetry alongside cohort-matched TCP/TLS/HTTP synthetics in both directions as needed.

### Exercise 6 — If DNS returns the right A record while the app still uses the old IP, is the DNS detector wrong?

**Answer:** Not necessarily. Fresh DNS lookups may succeed while Java/client HTTP pools reuse old connections, in-app caches use longer TTLs, or a forward proxy handles resolution. Monitor actual remote IPs, connection age, and request outcomes rather than treating `dig` alone as proof.

### Exercise 7 — What does a passing `nc -vz host 443` check prove?

**Answer:** It proves TCP three-way connection establishment succeeded to that remote IP:port under current tool/path semantics. It does not prove certificate SAN/trust, mTLS, HTTP status, user authorization, or backend processing. Conversely, UDP provides no equivalent handshake simply via `connect()`.

### Exercise 8 — If a prober stops running for three minutes while the dashboard holds the last green value, how should this be classified?

**Answer:** It must be classified as `UNKNOWN/NO-DATA` or monitoring unhealthy, never service PASS. Track last-run timestamps, collector/exporter health, prober RBAC, target inventory freshness, and notification routing, backed by an independent monitor-failure alert.

### Exercise 9 — Why can a TLS probe stay green while Java clients fail with PKIX errors?

**Answer:** OpenSSL/probers often use a different truststore than the JVM; clients may also differ in CA chains, intermediate caches, mTLS identities, or SNI settings. Segment client versions/trust cohorts, verify actual TLS endpoints/certs, and add representative JVM-based checks.

### Exercise 10 — How does HTTP/2 connection reuse hide certificate faults from synthetics?

**Answer:** Multiple requests multiplex over a single TLS connection established prior to cert rotation, avoiding fresh handshakes and cert checks. Detectors need periodic fresh TLS handshakes validating SAN/chain against intended edges alongside application SLIs over pooled traffic.

### Exercise 11 — Will a once-per-minute probe always catch a 3-second outage?

**Answer:** No. Short outages falling between scheduled runs go unseen. Combine bounded cadence increases with event-driven route metrics, client attempt-level error counters, and multi-source coverage; respect load budgets rather than looping continuously.

### Exercise 12 — With p=1% and 100 independent probes, what is the probability of seeing at least one FAIL?

**Answer:** `1−(1−0.01)^100 ≈ 63.4%`, leaving roughly a `36.6%` miss chance. This assumes independent, identically distributed trials; bursty or affinity-bound failures violate independence, so do not quote this number as a coverage guarantee.

### Exercise 13 — Does a canary passing 2 requests prove a rare 1% regression is gone?

**Answer:** No. Two samples are far too small and may never hit triggers such as fresh handshakes, backup zones, or peak load. Require minimum sample counts/windows, cohort probes, real-user SLIs, and an `insufficient evidence` state; never inject unapproved production load just to hit sample minimums.

### Exercise 14 — With a 0.1% SLO error budget and a 2% error rate, what is the burn rate?

**Answer:** Assuming matching error and valid-request denominators, `2% / 0.1% = 20×`. However, small synthetic sample counts or raw attempt errors do not equal logical user SLIs; never declare an SLO burn rate when definitions diverge.

### Exercise 15 — Why shouldn't you subtract p95 backend latency from p95 client latency to deduce p95 network latency?

**Answer:** Percentiles can come from completely different requests and are not linearly additive or subtractive; client latency also includes DNS, pooling, proxies, retries, and payload transfer. Isolate network vs. backend timings via per-request phase timings and matched trace IDs on synchronized timebases.

### Exercise 16 — `GET /health` passes, yet gRPC business RPCs fail: how should the detector change?

**Answer:** The health contract isn't representative: gRPC over HTTP/2 can return status 200 with a failing `grpc-status` trailer, or require mTLS/protobuf calls. Build a gRPC-native probe with an authorized identity and non-mutating test method checking RPC status and deadlines while keeping dependency load light.

### Exercise 17 — When should a check report FAIL versus UNKNOWN?

**Answer:** Report FAIL when a valid check ran from the right source/target and observed a contract failure (TCP timeout, invalid TLS, bad HTTP status). Report UNKNOWN when the prober lacks permissions, source netns, scheduler health, or sufficient telemetry; never confuse monitoring outages with service outages or PASS.

### Exercise 18 — Which alerts should link to a runbook and what must they carry?

**Answer:** Every actionable alert should carry a stable versioned runbook link, check ID, source/destination/remote IP, protocol, failure class, window/count, severity, last success, owner, escalation path, and safe first step. Strip tokens, private keys, customer IDs, and raw headers.

### Exercise 19 — What is the risk of a runbook saying “restart gateway when TLS fails”?

**Answer:** TLS errors can stem from DNS, TCP resets, certs, client trust, or upstream mTLS, whereas a restart carries high blast radius, destroys forensic evidence, and risks outages. Require a decision tree, gating criteria, approvals, rollback, validation, and read-only checks first.

### Exercise 20 — Why are negative security checks critical after remediation?

**Answer:** Fixes that open firewalls or relax mTLS can make HTTP pass while breaking segmentation, authorization, or cert validation. Verify in staging/lab with test identities that forbidden traffic stays DENY and invalid certs remain rejected while legitimate flows pass; never bypass production policy to test.

### Exercise 21 — Can we declare a detector “validated” solely because the alert rule saved without syntax errors?

**Answer:** No. Exercise PASS, FAIL, and no-data paths plus notification routing via unit/replay tests or controlled staging fault injection matching the original failure signature. Until detection under failure is proven, label it `configured; sensitivity unverified`.

### Exercise 22 — How should you evaluate a direct origin probe passing while the app fails behind a mandatory proxy?

**Answer:** The probe took the wrong network path, generating a false green and potentially violating policy by bypassing the proxy. Align the probe with the app's source/proxy/identity, record whether TCP connected to proxy vs. origin, and isolate proxy CONNECT/auth from origin TLS/HTTP.

### Exercise 23 — When do you rely on synthetic checks vs. real-user SLIs?

**Answer:** Synthetics excel at deterministic path monitoring, early detection, and failure-signature regression checks; real-user SLIs measure broad impact but reflect sampling/retries and lag slightly. Combine both with app/proxy/route metrics rather than letting synthetics stand in for all customers.

### Exercise 24 — What causes a runbook to go stale even when its shell commands still execute?

**Answer:** Changed endpoints/hostnames/edges, updated proxy policies, CLI version drift, cloud API shifts, RBAC changes, NAT/VRF topology edits, team handovers, revised thresholds, or moved dashboards. Enforce ownership, periodic reviews, versioning, tabletops, and alert links rather than hardcoding retired IPs as truth.

### Exercise 25 — What are the completion criteria for “updating a runbook with recurrence detection checks”?

**Answer:** Documented evidence and root-cause confidence, exact symptoms/cohorts, remediation with DNS→TCP→TLS→HTTP validation on the original path; a versioned runbook with safe commands, expected outputs, decision tree, stop/rollback/escalation rules; an owned detector specifying source/target/identity/cadence/threshold/no-data, verified for both PASS and safe failure recognition with working alerts/links; intact security controls; and owners/tickets for remaining coverage gaps. If anything is missing, state the gap instead of claiming unconditional completion.

## 58. Sample Record for Runbook Updates, Detector Validation, and Checklists

### 58.1. Incident-to-Action-Item Record

```text
Incident:
  INC-EXAMPLE-2026-12-08, API intermittent TLS failures after rotation
Affected service:
  checkout -> api.example.invalid:443 HTTPS
  Network path: synthetic zone-west -> approved egress -> edge-B
  Other paths: edge-A, zone-east, IPv4/IPv6 as applicable

Original failure:
  New TLS handshake to edge-B fails hostname/cert validation
  Existing pooled TLS connections sometimes remain healthy
  Distinguish from TCP connect timeout and upstream HTTP 503
  Root-cause confidence: confirmed by peer leaf/SNI/log and request mapping

Fix and authority:
  PKI owner: approved certificate mapping/chain
  Platform owner: approved Ingress reload and config propagation
  Change ID: CHG-EXAMPLE
  Risk: in-flight TLS/HTTP2 connections, mTLS client trust, region failover
  Rollback: authorized by owner; precondition and dependency documented

Before-fix evidence:
  event_time_utc; probe source; actual edge; SNI and leaf fingerprint
  TCP connect result, TLS verification error, HTTP not reached
  App/client attempt IDs and correlation with routed edge
  Clock offset, DNS/cache, telemetry sampling/retention limitations

After-fix immediate verification:
  edge-A: approved leaf, chain/hostname trusted, fresh TLS PASS
  edge-B: approved leaf, chain/hostname trusted, fresh TLS PASS
  approved proxy path: CONNECT/auth then origin TLS/HTTP PASS
  application synthetic: expected HTTP status and response contract
  backend readiness / correct revision and request logs PASS
  backup route: inspected without forcing production failover
  forbidden access and invalid-cert controls remain DENY in staging

Runbook update:
  ID: NET-RUN-009
  Version: v1.2
  Owner: platform-oncall
  Reviewers: PKI, Network, Security, Application
  Last reviewed: YYYY-MM-DD
  Link: owned documentation path, not an expiring attachment
  Change history: new per-edge TLS branch and no-data classification
  Required access: read-only dashboards + approved synthetic identity
  Stop/escalation/rollback conditions explicitly recorded

Recurring detector:
  Check ID: network-api-tls-edge-b
  Owner: platform-oncall
  Source: approved synthetic prober zone-west
  Destination: edge-B via approved egress, SNI api.example.invalid
  Cadence: 60 seconds, bounded timeout and request rate
  Contract: peer cert chain+hostname trusted; separate HTTP contract
  Alert: illustrative 3 FAIL in 5 checks; security errors may alert sooner
  No-data: if expected results missing beyond 3 minutes, notify monitor owner
  Maintenance: time-bounded/approved silences with owner and expiry
  Data: timestamp, outcome, protocol, endpoint cohort and failure_class
  Secret policy: no private key/token/body in monitor metrics/logs

Detector validation:
  Test 1 normal state -> PASS on both intended edges
  Test 2 staging expired/mismatched cert -> FAIL, alert route correct
  Test 3 monitoring job disabled in staging -> UNKNOWN/no-data alert
  Test 4 wrong HTTP status/body contract -> FAIL
  Test 5 invalid mTLS identity (staging) -> rejected per policy
  Test 6 post-change app SLI -> trend returns within agreed threshold
  Tests carried out only under approved staging/change authority

Unverified and limitations:
  Edge choice via global anycast may be incomplete from one prober
  Real-user truststores and long-lived sessions differ from synthetic
  Rare failures may be missed by one-minute probes
  Traffic outside approved probes not used as fault injection

Acceptance / owner signoff:
  Incident user impact mitigated: YES / NO / UNKNOWN
  Fix validated on original cohort: YES / NO / UNKNOWN
  Runbook reviewed and accessible: YES / NO / UNKNOWN
  Detector configured: YES / NO / UNKNOWN
  Detector recognition tested: YES / NO / UNKNOWN
  No-data and notification delivery tested: YES / NO / UNKNOWN
  Security negative controls still enforced: YES / NO / UNKNOWN
  Residual risks and follow-up owners: ticket / owner / due date
```

**Important:** This is an illustrative template. Never mark “detector validation PASS” merely because an alert rule exists; never assume edge-B was verified if the probe passed through anycast/LB to a different edge. `UNKNOWN` is valid operational information and must be recorded alongside the missing evidence.

### 58.2. Post-Incident Responder Checklist

- [ ] Recorded actual symptoms and error classes, including request/attempt IDs if available.
- [ ] Identified affected source/destination, namespace, IP family, proxy, zone, and path.
- [ ] Captured pre-fix baseline, or documented that historical data is missing.
- [ ] Distinguished root cause from temporal correlation and hypotheses.
- [ ] Remediation has an owner, change ID, and approved scope.
- [ ] Verified both desired state **and** effective state on live endpoints.
- [ ] Validated the exact failing flow from the source/network cohort that originally failed.
- [ ] Distinguished DNS/cache behavior from actual remote IPs and connection pooling.
- [ ] Inspected route lookups, forward/return paths, and NAT/VRF/BGP where relevant.
- [ ] Separated TCP SYN/SYN-ACK/RST/timeouts from TLS handshake errors.
- [ ] Verified TLS hostname/SAN, chain, truststore, expiry, and SNI without skipping validation.
- [ ] Preserved mTLS client identity/trust with no degradation in negative controls.
- [ ] Checked HTTP/gRPC status, body/contract/trailers, and backend identity.
- [ ] Probe clearly specifies timeouts, source, protocol, request rate, owner, and error format.
- [ ] HTTP/2 connection reuse or TLS session resumption does not mask fresh-handshake checks.
- [ ] Tested HTTP/3/QUIC separately where required by scope.
- [ ] Probes still traverse approved proxy/egress paths rather than bypassing policy for PASS.
- [ ] Covered rare failures via cadence/cohort design and stated detection probability limits.
- [ ] Confirmed security regression tests in lab/staging keep forbidden flows as DENY.
- [ ] Post-fix verification covers a sufficiently sampled window, not a single HTTP 200.
- [ ] App user-visible SLIs and attempt/transport SLIs use clear denominators.
- [ ] Cross-checked healthy synthetics against real-user error trends without substituting one for the other.
- [ ] Documented failure modes the detector **cannot** observe.
- [ ] Configured separate alerts for no-data/probe unhealthy instead of treating gaps as PASS.
- [ ] Documented severity, thresholds, time-bounded suppression/maintenance, and escalation.
- [ ] Dashboards/alerts link to the exact runbook version at a stable source of truth.
- [ ] Runbook includes triggers, environments, prerequisites, safe commands, and expected outputs.
- [ ] Runbook includes a DNS→route→TCP→TLS→HTTP decision tree without arbitrary restarts.
- [ ] Configuration-changing steps are clearly marked with owner, rollback, and stop conditions.
- [ ] Excluded tokens, private keys, session tickets, user data, and secret YAML from documentation.
- [ ] Tested runbook command versions/syntax and permissions in authorized environments.
- [ ] Verified a fresh on-call responder can inspect evidence and triage using standard read-only access.
- [ ] Assigned detector owner and review cadence; target inventory aligns with architecture.
- [ ] Tested alert notification routing and no-data paths in staging or authorized safe tests.
- [ ] Recorded evidence that the detector reports FAIL when the failure signature is reproduced **within a safe scope**.
- [ ] Logged tickets, owners, and due dates for missing evidence or coverage gaps.
- [ ] Defined action-item closure criteria and scheduled re-evaluation after release/PKI/routing changes.

### 58.3. On-Call Checklist When a Recurrence Alert Fires

1. **Verify alert freshness:** timestamps, sample count, source/target, check version, maintenance/no-data state.
2. **Confirm scope:** same service/zone/edge/revision/path as the previous incident, or different?
3. **Run safe layered triage:** DNS/route/TCP/TLS/HTTP, checking mTLS/proxy where applicable.
4. **Correlate evidence:** 5-tuple/remote IP, request ID, handshake/certificate, backend revision, and log/capture window.
5. **Falsify the old cause if data conflicts:** e.g., if TCP SYN never arrives, do not blame the CA.
6. **Identify the accountable owner:** Network, PKI, Platform, Application, or Monitoring.
7. **Avoid unapproved mutations:** never restart services, flush caches, disable TLS verification, or alter routes “just to test” without authorization.
8. **If changes are approved:** save before-evidence, apply the change, monitor rollback triggers, and verify end-to-end.
9. **Post-verify:** repeat the exact failing path, confirm security negative controls, and check user SLIs.
10. **Update the runbook:** add newly observed failure signatures or measurement caveats and share feedback with the owner so the next responder doesn't start from scratch.

### 58.4. Example Properly Scoped Action-Item Closure Statement

> “Runbook NET-RUN-009 has been updated with branches distinguishing TCP, TLS certificate verification, and HTTP upstream errors, along with clear ownership and escalation/rollback conditions. Synthetic TLS probes from zone-west to both intended edges are live with SNI/hostname validation, separate no-data tracking, and windowed alerting. In staging, the detector alerted FAIL on a mismatched-SAN certificate and PASS on valid endpoints; notification delivery was confirmed. Production validation on the previously affected cohort remained stable over the agreed window with no security bypasses. Limitations remain for a client cohort using a separate truststore and traffic reaching anycast PoPs lacking probers; tracking tickets have been assigned to owners for both gaps.”

This documents **what was done, what was verified, and what remains uncovered**, rather than promising that a single alert catches every outage or that failures will never recur.

### 58.5. Five Knowledge-Check Questions

1. At which layer—**DNS, IP/route, TCP, TLS, or HTTP**—and in which cohort did the previous incident occur?
2. After remediation, did operators **measure the exact failure boundary** or merely look at a green summary dashboard?
3. Does the recurring probe have the right source, target, trust settings, cadence, and threshold to **catch the exact same failure signature**?
4. When the detector reports FAIL or UNKNOWN, does on-call have a **safe runbook and the permissions required** to verify and route to the right owner?
5. When everything reports PASS, are **security controls, rollback conditions, and coverage limits** formally recorded and verified?

**Conclusion:** Fixing a network incident does not end at a configuration edit or a single HTTP 200. A repeatable engineering practice turns incident root causes and evidence into a runbook specifying preconditions, probe sources, safe checks, DNS–IP–routing–TCP–TLS–HTTP branching, owners, and rollback rules. Simultaneously, teams must deploy or refine recurring probes specific enough to detect **that failure recurring**, separate FAIL from UNKNOWN/no-data, avoid false greens caused by caching, proxies, session reuse, or sampling, and preserve security controls. When runbooks and detectors are rehearsed, measured for coverage, version-controlled, and owned by real on-call rotations, every incident strengthens operational resilience instead of leaving behind a vague “fixed” note. That is how you sustain evidence-driven remediation and recurrence detection in the `NETWORK_TROUBLESHOOTING` module.
