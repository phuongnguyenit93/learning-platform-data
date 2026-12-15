# Testing Egress Allowlists

**Egress** is traffic leaving a trusted zone, workload, or source network toward destinations outside the evaluated boundary. An **egress allowlist** permits only approved outbound flows—typically specified by source, destination, service, protocol, identity, and context—while denying unlisted flows by policy. Testing an egress allowlist proves that **valid flows succeed** and **unapproved flows are actually blocked** across every meaningful path.

For example, a payment-processing server needs only HTTPS calls to a partner API and internal DNS resolution. If that server can still open direct connections to arbitrary Internet hosts, the allowlist has failed its goal even though the partner rule works.

In the **Network Security Testing and Verification** chapter of `SECURITY_NETWORK_SECURITY`, this topic integrates firewall design, segmentation, VPN, DNS, IDS/IPS, cloud networking, and traffic monitoring into practical verification. The lesson assumes owner-authorized testing using organization-managed test endpoints with bounded service impact.

After this lesson, learners can:

- Translate “allow only required outbound flows” into a test matrix with expected outcomes and evidence.
- Distinguish allowlists keyed by IP/CIDR, port, FQDN, application, identity, and proxy, along with their limits.
- Verify live paths across NAT, proxies, DNS, IPv6, VPNs, cloud egress gateways, and layered firewalls.
- Correlate client output, target logs, rule hits, flow logs, and IDS/IPS logs for accurate verdicts.
- Spot overly broad configs, unmonitored egress paths, and allowlist drift risks.

## 1. Key Concepts to Distinguish

| Concept | Meaning | Common Reasoning Error |
| --- | --- | --- |
| **Ingress** | Traffic entering a zone or service | Assuming ingress controls suffice to govern outbound traffic |
| **Egress** | Traffic leaving the evaluated source zone | Checking only Internet egress while ignoring VPC/VNet, VPN, partner, or internal hops |
| **Allowlist** | Policy condition permitting approved flows | Treating a single port like TCP/443 as sufficient destination restriction |
| **Default deny** | Rejecting flows matching no allow rule | Assuming a written deny rule blocks every real-world path |
| **Stateful filtering** | Tracking connection state to permit return packets | Confusing ephemeral return ports with unrestricted outbound access |
| **Policy enforcement point** | Where rules run: firewall, proxy, gateway, host firewall, cloud policy... | Inspecting one firewall and claiming all flows cross it |
| **Test vantage point** | Device/network/identity initiating probes | Testing from a bastion in a different subnet/VRF unrepresentative of real workloads |

**Allowlist vs. blocklist:** blocklists attempt to ban known bad targets; allowlists start from approved targets only. Allowlists curb outbound callbacks from compromised hosts, yet do not eliminate data-exfiltration risk entirely: data can still leave through **permitted services** without proper application-layer controls and content monitoring.

### 1.1. Destinations Are Not the Only Control Attribute

A well-defined egress rule combines multiple attributes:

```text
Source (zone / subnet / workload / identity)
    + Destination (IP / prefix / FQDN / service / tenant)
    + Protocol and destination port
    + Path (gateway / proxy / VRF / VPN)
    + Application and time conditions (if any)
    -> Decision: ALLOW or DENY + log
```

Policy examples:

- Workload `APP-PAYMENT` sends TCP/443 only to the approved partner API.
- Workloads query DNS solely via designated internal resolvers, never directly to the Internet.
- All other destinations and protocols are denied per design; mandatory dependencies such as time sync, auth, updates, or telemetry must be explicitly listed if needed.

At the network layer, `destination port = 443` identifies only a transport port; it **does not validate** domain name, application, payload, or target entity. FQDN/TLS/HTTP controls require proxies or application-aware firewalls with clear awareness of encryption limits.

## 2. Designing Allowlists from Business Needs

Before testing, build an **approved flow map**—never turn a snapshot of current connections into an automatic policy. Observed connections may include legacy tasks, shadow IT, risks, or active incidents.

| Field | Illustrative Example | Purpose |
| --- | --- | --- |
| `flow_id` | `EGR-01` | Links a business need to test cases and rules |
| Flow/app owner | Payments operations team | Confirms business need and approver |
| Source | `APP-ZONE / 10.10.20.0/24` | Bounds exact authorized zone or workload |
| Destination | Specific partner API, contracted IP or FQDN | Avoids full Internet or overly broad CIDRs |
| Protocol, port | TCP/443 | Defines target service, not source port |
| Path | Egress firewall → NAT gateway → Internet | Identifies logging, NAT, and enforcement points |
| Resolution mechanism | Internal resolver, FQDN-aware policy if supported | Tracks IP churn and DNS exception zones |
| Identity | Workload identity, proxy account, or service principal | Separates apps sharing one subnet |
| Usage lifecycle | Continuous or specific operational window | Prevents temporary rules from staying open indefinitely |
| Log expectations | Rule ID, action, source/target, timestamp, NAT mapping | Prepares test corroboration |

Account for infrastructure dependencies: DNS, NTP, OCSP/CRL/certificate checks, secret managers, package registries, internal telemetry, IdPs, and update endpoints. Allow only **verified dependencies**—never open all categories by default.

### 2.1. Boundaries and Enforcement Points

```mermaid
flowchart LR
    A["APP-ZONE / workload"] --> H["Host / workload egress policy"]
    H --> D["Approved resolver"]
    H --> F["Firewall / egress gateway"]
    F --> P["Explicit proxy (if mandatory)"]
    P --> X["Partner API: allowlist"]
    F --> N["NAT / Internet path"]
    N -. "Default deny for unlisted targets" .-> Y["Other targets"]
    F --> L["Firewall / flow logs"]
    P --> L
    L --> S["SIEM / monitoring"]
```

This diagram is a **logical model**: not every setup routes via a proxy, and resolvers or NAT may sit elsewhere. Map actual paths using route tables, subnets/VRFs, VPNs, cloud gateways, policy routing, and firewall placement. Watch closely for **secondary egress paths**: extra interfaces, IPv6 default routes, split-tunnel VPNs, direct proxy bypasses, cloud peering, or parallel Internet gateways.

## 3. Allowlist Types and Technical Limits

| Allowlist Type | Suitable When | Limits to Verify |
| --- | --- | --- |
| Single IP/CIDR + L4 port | Stable targets, internal networks, or fixed-IP endpoints | IP churn, NAT, shared IPs, broad CIDRs; does not prove which app uses the IP |
| DNS/FQDN-aware firewall | Targets identified by hostname with dynamic IPs | Relies on resolver mechanics, cache/TTL, multi-IP answers, and refresh timing; DNS lookup alone does not verify the connected app |
| HTTP/HTTPS proxy | Controls needed by hostname, URL/path, user, and app logs | Must force proxy use; `HTTP CONNECT` or encrypted TLS limits visibility unless configured and capable |
| TLS SNI-based | Hostname visible in TLS ClientHello | SNI does not authenticate the target; not always observable, especially under ECH |
| Application-aware NGFW | Protocol/app identification and service binding required | App signatures and software versions have limits; lack of decryption reduces precision |
| Identity/workload policy | Multiple workloads share subnets or dynamic hosts | Needs trustworthy identity and consistent enforcement across hosts, containers, and gateways |

**FQDN-based policies do not replace TLS server authentication.** DNS can return multiple IPs, shift by region, or route through CDNs. Conversely, one shared hosting IP can serve many hostnames, meaning an IP allowlist might inadvertently permit unrelated services on that address. Confirming app-level restriction requires checking enforcement capabilities, authentication attributes, and tenant/hostname granularity.

### 3.1. DNS and Control-Bypass Channels

For a policy requiring “DNS only via internal resolver,” test:

- UDP/TCP 53 to the internal resolver works cleanly; DNS uses both transports.
- Direct UDP/TCP 53 queries to external resolvers are blocked at the agreed boundary.
- DNS over TLS (DoT, typically TCP/853) and DNS over HTTPS (DoH, typically HTTPS/443) are addressed by policy.
- Workloads caching DNS or using hardcoded IPs do not skirt domain filters.
- DNS64/NAT64 in IPv6 networks alters paths or address matching properly.

**Blocking ports 53 and 853 alone does not prove DoH is blocked**, since DoH uses HTTPS over port 443 which may be open. Accurate DoH governance requires proxy/endpoint controls, managed resolvers, service identity, or app-layer inspection; never claim absolute DoH detection from port blocks alone.

### 3.2. IPv6, UDP/443, and Alternate Channels

Some firewalls filter IPv4 strictly while **leaving IPv6 wide open**. Dual-stack OSes may prefer IPv6 based on DNS replies or Happy Eyeballs rules. Blocking IPv4 does not prove full egress lockdown. Where IPv6 exists, specify sources, prefixes, routes, and enforcement points.

QUIC/HTTP/3 typically uses UDP/443; blocking TCP/443 does not stop UDP/443. Likewise, VPNs, tunnels, and proxies allow **connecting to a permitted relay** that forwards to unlisted final targets. When relays exist, define policies for both **intermediate** and **final targets** where supported, and note residual assurance limits.

## 4. Scoping Tests and Hypotheses

Inputs include approved asset lists, flow diagrams, rules/routes/NAT, test source IPs, test window, and **authorized test destinations**. Especially in production, prefer canary endpoints or organization-managed test servers over arbitrary public Internet probing.

Three-zone lab example:

- `APP-ZONE`: test client `10.10.20.23`; network `10.10.20.0/24`.
- `TEST-SERVICE-ALLOW`: org-managed server at `10.60.50.10`, TCP/443 only, cert matching `allowed.service.test`.
- `TEST-SERVICE-DENY`: org-managed server at `10.60.50.20`, identical TCP/443 capability, differing only by **absence from the allowlist**.
- `RESOLVER`: internal DNS `10.10.0.53`.
- `EGRESS-FW`: enforcement point between APP-ZONE and TEST-ZONE; logs in UTC.

`.test` domains and RFC 1918 IPs here are illustrative, **not live endpoints**. Real testing requires deploying lab endpoints, verifying routes, and formal authorization.

Primary hypothesis:

> From `10.10.20.23`, TCP/443 to `10.60.50.10` is allowed; TCP/443 to `10.60.50.20` is denied by the firewall. Decisions must show matching logs with no permitted alternate paths outside the agreed boundary.

Both endpoints must be **running and verifiable from a permitted control source**, otherwise deny tests might appear to “pass” simply because the target service is down.

### 4.1. Test Case Matrix

| ID | Source → Target | Check | Expected Outcome | Required Evidence |
| --- | --- | --- | --- | --- |
| `E01` | APP → Allow service TCP/443 | Approved flow | **ALLOW**, valid response | Client output, server log, firewall session/rule |
| `E02` | APP → Deny service TCP/443 | Same protocol, unlisted target | **DENY** | Client fails connect; firewall logs deny for source/target |
| `E03` | APP → Allow service TCP/80 | Unpermitted port to allowed host | **DENY** | Deny rule hit, zero HTTP transactions on APP target |
| `E04` | APP → Internal resolver UDP/TCP 53 | Official DNS path | **ALLOW** per policy | Resolver query log, firewall allow |
| `E05` | APP → Unlisted resolver UDP/TCP 53 | Direct external DNS | **DENY** | Protocol-specific firewall log; authorized test target |
| `E06` | APP → DoT test endpoint TCP/853 | Alternate DNS channel | **DENY**, unless approved | Rule decision, endpoint log, path |
| `E07` | APP → UDP/443 test endpoint | Unpermitted QUIC/UDP | **DENY** | Exact UDP protocol, deny log or matching policy |
| `E08` | APP (IPv6) → unlisted IPv6 endpoint | IPv6 coverage **if network has IPv6** | **DENY** | IPv6 flow log, route, enforced policy |
| `E09` | APP → proxy/VPN/secondary gateway | Alternate egress paths | No out-of-policy egress | Routes/policies, gateway/proxy logs, org-owned test target |
| `E10` | Sibling workload in subnet → Allow service | Workload/role parity if differentiated | **DENY** for unentitled workload | Identity/host policy, gateway log, source proof |

Run E05–E10 only when **in scope and authorized**. Environments without IPv6 need not fabricate IPv6 just to fill a table; record `not applicable` with reason. Never mark `not run` or `inconclusive` as `pass`.

## 5. Controlled Testing Workflow

### Step 1: Confirm Scope and Baseline Config

- Confirm the test source sits in the right subnet/VRF, namespace/container, VPN group, or workload identity; inspect IP and default route.
- Snapshot active rules, rule order, NAT, proxies, DNS, routing, IPv4/IPv6, and cloud policies.
- Lock org-owned destinations, protocols/ports, time window, NOC/SOC contacts, probe rates, and stop conditions.
- Verify source, firewall, proxy/NAT, and target logs share synced clocks and are queryable; inject correlation IDs if supported at L7.

### Step 2: Test Permitted Flows (Positive Control)

From the **designated source**, send a valid request to the allowlisted endpoint and capture:

1. Application result (e.g., expected HTTPS test response).
2. Connection/request logs at the target endpoint.
3. `allow` log on the corresponding firewall/proxy including rule ID and path.
4. NAT mapping or translated source IP when correlation requires it.
5. DNS and proxy logs if traversed in practice.

**A successful HTTPS session does not automatically prove the intended rule fired.** Traffic may have crossed a different proxy or overly broad rule; check the exact matched rule.

### Step 3: Test Denied Flows (Negative Control)

Open a bounded connection to an **authorized unlisted endpoint** using the same protocol/port as the positive control to isolate the **destination** variable. If policies also filter on port, protocol, or workload identity, vary **one variable at a time**.

A high-quality deny test requires:

- Target confirmed healthy and reachable from an authorized control source.
- Connection from the test source fails **specifically due to policy**, backed by `deny/drop/reject` logs or equivalent technical proof.
- Logs show no pass-through via broad rules, alternate proxies, or backup gateways.
- Zero matching application traces at the target endpoint within the correlated time window.

**Timeouts do not equal firewall blocks.** Timeouts can come from broken routes, bad DNS, down hosts, TLS, MTU, IDS/IPS, rate limits, or packet loss. DNS resolution errors also do not prove L3/L4 IP blocking.

### Step 4: Check Alternate Paths

Depending on architecture, test IPv6, policy routing, secondary NICs, VPN split tunnels, backup NAT gateways, explicit/transparent proxies, cloud Internet gateways, service meshes, and container network policies. The goal is testing **enforcement-point coverage**, not attempting unauthorized escapes.

One compliant firewall on one route proves nothing if workloads hold another route around it. If an out-of-scope alternate path appears, log it, halt active probes on it, and seek scope updates before continuing.

### Step 5: Correlate and Assign Verdicts

Join data via `timestamp_utc`, `test_id`, `src/dst_ip`, `src/dst_port`, `protocol`, `policy_id`, `device_id`, `session_id`, and NAT state. Behind load balancers, include service or request IDs where available.

Mark **PASS** only when evidence confirms expected behavior; **FAIL** when evidenced deviations occur; **INCONCLUSIVE** when root cause cannot be isolated; **NOT RUN** when unexecuted. Report each status distinctly.

## 6. Approved Lab Execution Examples

Commands below are **lightweight connectivity examples** for admin-controlled clients against Section 4 lab endpoints. Never run these addresses unless your lab environment is actually built.

To test name resolution and valid HTTPS connectivity:

```bash
# Query DNS via the designated lab internal resolver.
nslookup allowed.service.test 10.10.0.53

# Send a single HEAD request to the test endpoint.
curl --head --max-time 5 https://allowed.service.test/
```

To test **IP and TCP allow/deny specifically**, preserve the hostname while pinning a specific lab IP. Note `--resolve` bypasses DNS for that hostname, so **never use its output to evaluate DNS controls**:

```bash
# Expected: HTTPS connection to allowlisted endpoint succeeds.
curl --head --max-time 5 \
  --resolve allowed.service.test:443:10.60.50.10 \
  https://allowed.service.test/

# Expected: blocked because target is absent from allowlist.
# Target 10.60.50.20 must be running and authorized for testing.
curl --head --max-time 5 \
  --resolve denied.service.test:443:10.60.50.20 \
  https://denied.service.test/
```

Save exit codes, stderr, timestamps, and gateway logs. Across different `curl` builds or HTTP proxies, `--resolve` may behave differently than direct connections. Check environment proxy settings and keep the origin point constant.

Never use `curl -k` to skip certificate validation and mark “HTTPS secure.” If lab certs are invalid, fix the lab PKI or explicitly scope the test as L4 connectivity rather than claiming end-to-end TLS proof.

### 6.1. Tabular Result Recording

| Test ID | Source Evidence | Firewall / Proxy | Target | Verdict |
| --- | --- | --- | --- | --- |
| `E01` | HTTPS returns HTTP 200 from lab endpoint | `ALLOW` rule `APP-API-443` | Matching request ID logged | **PASS** if right path and rule |
| `E02` | TCP connection fails | `DENY` rule `APP-EGRESS-DEFAULT` | No request logged; endpoint healthy | **PASS** for tested flow |
| `E03` | TCP/80 fails to connect | No logs, route unverified | No logs | **INCONCLUSIVE** |
| `E08` | No IPv6 address/route | No IPv6 telemetry | Not run | **NOT APPLICABLE**, state reason |

Statuses above are illustrative. Claims about **all egress** hold only when every egress path is mapped and coverage meets scope.

## 7. Correlating Logs and NAT: Avoiding Trace Misreads

Suppose flow E01 NATs from app client `10.10.20.23:54022` to gateway IP `198.51.100.10:62001` before reaching the org-owned test service. `198.51.100.0/24` is a documentation block; this example is fully simulated.

```text
APP client
10.10.20.23:54022   ->   203.0.113.20:443   (TCP)
         |
         |  Egress firewall: ALLOW / policy APP-API-443
         |
NAT gateway
198.51.100.10:62001 ->  203.0.113.20:443   (TCP)
         |
Server access log:
src=198.51.100.10:62001, request_id=egress-test-e01
```

The server IP in the example is likewise a documentation block—never send live traffic to it.

Illustrative normalized log:

```json
{
  "timestamp_utc": "2026-11-28T03:20:15.124Z",
  "test_id": "E01",
  "device_id": "FW-EGRESS-01",
  "source_zone": "APP-ZONE",
  "source_ip": "10.10.20.23",
  "source_port": 54022,
  "destination_ip": "203.0.113.20",
  "destination_port": 443,
  "protocol": "TCP",
  "policy_id": "APP-API-443",
  "action": "allow",
  "nat_source_ip": "198.51.100.10",
  "nat_source_port": 62001,
  "session_id": "lab-session-e01"
}
```

Confirm whether devices log `source_ip` pre- or post-NAT. Target app logs may show only the public IP of a NAT, proxy, or gateway; **differing source IPs do not mean two events are unrelated**. Join logs via NAT mappings, 5-tuples, validity windows, and session IDs rather than guessing by IP and rough timestamps.

### 7.1. When Logs Say “Deny” Yet Targets Still Receive Requests

Hypotheses to check before blaming a broken firewall:

- Another request ran concurrently and was allowed, while the deny log belongs to a separate probe.
- Workload used an alternate egress path: IPv6, VPN, secondary NIC, proxy, or cloud gateway.
- Rule applies only to one direction, zone, or interface.
- Target logs sit behind a reverse proxy/CDN, showing the proxy's IP rather than the direct client.
- Clock skew, mismatched session IDs, reused NAT ports, or missing logs.

Never resolve log-vs.-behavior contradictions by arbitrarily picking one source as “truth” without auditing the telemetry pipeline.

## 8. Testing in Cloud, Container, and Hybrid Environments

### 8.1. Cloud VPC/VNet

Egress depends on **route tables**, security groups, network ACLs, cloud firewalls, NAT gateways, Internet gateways, peering, private endpoints, and hybrid links. Each layer carries distinct semantics (stateful vs. stateless, resource-bound vs. subnet-bound).

When scoping, record:

- Cloud account/subscription/project, region, VPC/VNet, subnet, workload ID, and live addresses at test time.
- Actual egress routes and failover paths.
- Which policy is the **authoritative decision point** vs. telemetry-only logging.
- Private-service endpoints, cloud APIs, metadata services, or internal services needing separate controls.
- Whether cloud flow/audit logs capture enough granularity to trace rules and paths.

**Never assume flow logs capture every packet or block reason.** They may aggregate over intervals or omit layers. Cross-check with firewall/proxy logs and client/server outputs.

### 8.2. Kubernetes and Dynamic Workloads

Pod IPs churn across redeployments. Static Pod-IP allowlists go stale rapidly. Inspect namespaces, labels, service accounts, CNI/network policies, egress gateways, or service meshes, along with each tool's actual enforcement limits.

For example, Kubernetes `NetworkPolicy` relies on the CNI's capabilities and semantics; test namespace/pod-selector policies directly on the test pod. Never assume `NetworkPolicy` validates FQDNs or blocks all host/node egress unless the enforcement engine explicitly supports it.

### 8.3. Proxies and SaaS

Where mandatory proxies apply, testing must verify:

1. Workloads reach only approved proxy addresses.
2. Direct connections bypassing the proxy fail within tested scope.
3. The proxy enforces hostname/method/user policies aligned to business need.
4. Shared CDN/hosting targets are disambiguated to the extent the proxy supports.
5. Proxy authentication, logging, and error paths do not fail **fail-open** unexpectedly.

“HTTPS only via proxy” does not ensure safe destinations if the proxy permits unrestricted `CONNECT` tunnels or skips hostname policies.

## 9. Limitations and Common Misinterpretations

| Observation | Common Wrong Conclusion | Right Verification Step |
| --- | --- | --- |
| Connection to unlisted target times out | “Firewall blocked it.” | Verify route/target health from control source and matching deny log |
| Valid target returns HTTP 200 | “Allowlist is completely right.” | Check rule ID, source, NAT, hostname, and negative tests |
| No direct external DNS observed | “No other DNS path exists.” | Check DoH/DoT, proxy policy, IPv6, and managed resolver endpoints |
| Only TCP/443 enabled | “Only HTTPS to partner works.” | Check target IP/FQDN, UDP/443, proxies, shared hosts, SNI/ECH |
| One VPC subnet SG blocks traffic | “All workloads are blocked.” | Check routes, ACLs, host policies, egress gateways, multi-homed workloads |
| NAT log shows a public source IP | “Source machine identified.” | Join NAT mapping at timestamp with workload identity |
| IDS emits zero alerts | “No unauthorized outbound traffic.” | Audit sensor coverage, log pipeline, rules, and observation points |
| FQDN currently resolves to allowlisted IP | “Every connection hits the right target.” | Check TTLs, caches, record changes, redirects, TLS identity, proxy policy |

Two operational risks must be managed together:

- **False allow:** unapproved traffic escapes—a protection failure requiring urgent review of broad rules, bypasses, or missing dependency controls.
- **False deny:** valid business traffic breaks—an availability issue requiring checks on dependencies, DNS, TLS, routes, logs, and change control rather than blindly opening `0.0.0.0/0` or `::/0`.

On stateful firewalls, sessions opened **before a rule change** can continue via the state table. When signing off changes, test **new sessions** and handle existing sessions per operations plans—never purge production sessions wholesale without approval.

## 10. Response Workflow When Tests Reveal Deviations

1. **Stop at minimal evidence:** when an out-of-policy path passes or a service suffers impact, log `test_id`, timestamp, source/target, outcome, and matched rule. Never access target data without authorization.
2. **Verify logs and blast radius:** check enforcement points, backup paths, NAT, IPv6/proxies; separate policy flaws from measurement errors.
3. **Prioritize risk:** assess whether the exposed flow reaches sensitive data, management zones, or external endpoints; assign risk and asset owner.
4. **Propose minimal change:** refine specific rules, source/target scope, protocols, and expiration, accounting for service dependencies.
5. **Deploy via approved change:** keep rollback plans and NOC/SOC monitoring ready; never edit production ad hoc mid-test.
6. **Retest both positive and negative controls:** confirm valid apps still work and disallowed flows fail; save before/after evidence.
7. **Update inventory/ownership:** every exception rule needs an owner, review date, and business rationale.

If a test aborts due to an incident, record `NOT RUN` or `INCONCLUSIVE` honestly—never default to `PASS`.

## 11. Sample Report and Coverage Metrics

```yaml
assessment:
  id: "EGRESS-LAB-2026-01"
  scope: "APP-ZONE to organization-controlled TEST-ZONE"
  policy_version: "v3"
  window_utc: "2026-11-28T03:00:00Z/2026-11-28T04:00:00Z"
  enforcement_points: ["FW-EGRESS-01", "host-policy-app"]
  result:
    test_id: "E02"
    source: "10.10.20.23"
    destination: "10.60.50.20"
    protocol: "TCP"
    destination_port: 443
    expected_action: "deny"
    observed_client: "connection not established"
    observed_firewall: "deny matched policy APP-EGRESS-DEFAULT"
    destination_health: "verified from approved control source"
    status: "pass"
    evidence_refs: ["client-e02", "fw-e02", "dest-health-e02"]
    limitations: "Only this source, destination, protocol and test window"
```

This template uses simulated data; real reports must attach relevant logs/conditions, redact secrets, and preserve evidence provenance.

Measure coverage across:

| Metric | Calculation/Reading | Limitations |
| --- | --- | --- |
| **Positive coverage** | Verified allow flows / total in-scope allow flows | Separate tested vs. not run; never merge distinct roles |
| **Negative coverage** | Evidenced deny cases / total approved deny test cases | Cannot test the entire Internet; sample representative risks |
| **Enforcement-path coverage** | Tested egress paths / total confirmed egress paths | Depends on complete inventory and routing changes |
| **Protocol coverage** | Tested across TCP/UDP, IPv4/IPv6, DNS, proxy as relevant | Never claim IPv6 coverage from IPv4 tests |
| **Policy exception age** | Time exceptions stay active or unreviewed | “Temporary” rules drift into permanent openings |
| **Inconclusive count** | Tests lacking evidence or valid preconditions | Prevents mistaking blind spots for clean results |

Frame conclusions at observed scope: “From workload A, during window T, TCP/443 to test endpoint B matched deny rule R and opened no target session,” rather than “no unlisted traffic can ever leave.”

## 12. Egress Allowlist Acceptance Checklist

- [ ] Approved business flows have owner, source, destination, port, protocol, and justification.
- [ ] Test source verified in exact subnet/VRF, VPN, workload identity, or namespace under policy.
- [ ] Destination lists and exceptions audited for tightness; no unapproved `any-any allow`.
- [ ] All firewalls, host policies, routes, NAT, proxies, cloud gateways, and backup links mapped.
- [ ] All test endpoints authorized for testing; RoE, window, load caps, and contacts defined.
- [ ] Positive controls confirm valid apps work via intended paths and rules.
- [ ] Negative controls use live targets reachable from control sources, recording actual deny logs.
- [ ] Alternate ports/protocols, direct DNS, DoT/DoH, and QUIC/UDP 443 checked where relevant.
- [ ] IPv6, NAT64, VPN, proxy bypass, cloud peering, and secondary egress paths evaluated per architecture.
- [ ] Logs include UTC, rule ID, action, pre/post-NAT IPs/ports (if needed), test ID, and session ID.
- [ ] Every `PASS`, `FAIL`, `INCONCLUSIVE`, `NOT RUN`, and `N/A` is backed by justification.
- [ ] Policy changes carry approvals, rollbacks, owners, and exception review dates.
- [ ] Report documents untested flows/paths and conclusion boundaries.

**Core principle:** testing egress allowlists must prove simultaneously that *permitted flows work* and *unlisted flows are rejected* across relevant enforcement points. Trustworthy conclusions correlate live behavior, policy, and logs; a standalone timeout or written “deny” rule never proves full-system egress security.

## References

- [NIST SP 800-115 — Technical Guide to Information Security Testing and Assessment](https://csrc.nist.gov/pubs/sp/800/115/final): assessment workflow, scoping, and testing evidence.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): control families SC (System and Communications Protection), AC, and AU.
- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): firewall rule management and network filtering policy.
- [RFC 1918 — Address Allocation for Private Internets](https://datatracker.ietf.org/doc/html/rfc1918): private IPv4 addresses for lab examples.
- [RFC 5737 — IPv4 Address Blocks Reserved for Documentation](https://datatracker.ietf.org/doc/html/rfc5737): documentation addresses never used as real targets.
- [RFC 8484 — DNS Queries over HTTPS (DoH)](https://datatracker.ietf.org/doc/html/rfc8484): DNS over HTTPS.
- [RFC 7858 — Specification for DNS over TLS (DoT)](https://datatracker.ietf.org/doc/html/rfc7858): DNS over TLS.
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://datatracker.ietf.org/doc/html/rfc9000): QUIC protocol characteristics.
