# Evidence When a Connection Is Denied in Network Access Control

A user reports: “I'm connected to Wi-Fi and VPN, yet I can't open the internal app.” Firewall logs show a **deny**, the client reports *connection timed out*, and the application logs no request. Did Network Access Control (NAC) deny the connection? The answer must rest on **correlatable evidence**: the exact same symptom of being unreachable can stem from 802.1X, RADIUS, VPN permissions, DNS, routing, firewalls, cloud ACLs, TLS, or the application itself.

In **Network Security**, proving a connection was denied supports network segmentation, firewalls/ACLs, VPNs, IDS/IPS, and access models driven by identity, device, and policy. Valuable evidence establishes **who or which device requested access, to which destination, when, across which trust boundary, which control decided, and what actually happened**. This lesson shows how to collect, read, correlate, and report those facts using examples from a test network.

## 1. Distinguishing Connection Failure From Policy Denial

Separate three scenarios:

1. **Connection failure:** the client fails to complete a connection, with root cause still unknown.
2. **Policy denial:** an enforcement point—such as NAC, firewall, gateway, or identity-aware proxy—actively blocks the request.
3. **Application authorization denial:** the required network path and transport layers succeeded, yet the application or API forbids the operation.

For example, **HTTP 403 Forbidden** shows an HTTP component understood the request and refused to fulfill it. That does not prove a network-layer firewall blocked TCP. Conversely, a **TCP timeout** could result from a firewall drop, missing route, down server, or a return path that cannot find its way back.

| Observation | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- |
| Client timeout | Expected response did not arrive within timeout | That a firewall or NAC definitely blocked it |
| TCP RST | Some component closed/rejected the TCP session | Whether RST came from firewall or server, if viewing only one side |
| ICMP Destination Unreachable | A device reported unreachable or administratively prohibited, per code | That all ports and all flows are blocked |
| HTTP 401 | HTTP component requires valid authentication | That 802.1X or VPN auth failed |
| HTTP 403 | HTTP component denied the request | That an L3/L4 ACL blocked the flow |
| RADIUS Access-Reject | RADIUS server rejected the network session request | That all IP traffic from the device is blocked |
| Firewall log `action=deny` | A deny decision was recorded at that device | That every other device on the path also denies |
| No server logs seen | No request recorded in the inspected log system | That packets never reached the server without verifying log coverage |

**Root-cause conclusions must stay within the scope of your evidence.** A matching session deny entry on the firewall is direct evidence of a policy decision at that firewall; a client timeout alone only describes a symptom.

## 2. Journey of a Connection and Where It Can Be Denied

Suppose a user accesses an HTTPS application inside an internal VLAN over a VPN connection. Traffic may cross multiple control layers:

```mermaid
flowchart TD
    A["Client connects to Wi-Fi / Ethernet"]
    B{"Does 802.1X / NAC\ngrant network access?"}
    C["Port unauthorized\nor restricted role/VLAN"]
    D["Client gets IP, DNS, and route"]
    E{"Name and path to target\nvalid?"}
    F["DNS / IP / route error"]
    G["VPN, firewall, ACL,\ncloud policy"]
    H{"Rule allows flow?"}
    I["Drop / reject / deny"]
    J["TCP/UDP reaches service"]
    K{"TLS, WAF, API, or\napp accepts?"}
    L["TLS failure,\nHTTP 401/403/429"]
    M["Connection and operation succeed"]
    A --> B
    B -- No --> C
    B -- Yes --> D --> E
    E -- No --> F
    E -- Yes --> G --> H
    H -- No --> I
    H -- Yes --> J --> K
    K -- No --> L
    K -- Yes --> M
```

This diagram is a logical model; not every network has every device or processes steps in this exact order. Checkpoints may sit on the client, switch, AP, VPN concentrator, firewall, cloud virtual network, proxy, load balancer, or application.

| Layer | Evidence to Look For | Notes |
| --- | --- | --- |
| L2 / Wi-Fi / 802.1X | AP/controller association, EAPOL/EAP, RADIUS, port state | Picking up Wi-Fi signal does not mean network access is granted |
| DHCP / IP | Lease, subnet, gateway, ARP/ND, IP address | Having an IP may still mean quarantine VLAN |
| DNS | Resolver, query/response, returned IP at test time | `NXDOMAIN` differs from a firewall deny |
| VPN / ZTNA | Login outcome, session, role, route/entitlement, posture | Tunnel Connected does not mean all resources are allowed |
| Firewall / ACL / cloud | Rule hit, action, zone, interface, flow/NAT | Must match exact session and direction |
| TCP / UDP / ICMP | SYN/SYN-ACK/RST, retries, datagrams, ICMP errors | Never use timeouts to blame a device |
| TLS / WAF / API | TLS alerts, HTTP status, request ID, WAF rule | Can be denied even after TCP handshake succeeds |

## 3. Connection Identification Template for Gathering Evidence

A “can't open web app” report must be turned into a searchable record:

| Field | Illustrative Example | Purpose |
| --- | --- | --- |
| Timestamp and timezone | `2026-11-28T09:15:32+07:00` | Align facts across sources |
| Test identity | `user-test-27` | Check AuthN/AuthZ |
| Device and zone | `laptop-test`, VLAN 20, VPN-user zone | Identify origin |
| Source | `10.20.5.23:51432` | Identify pre-NAT flow |
| Destination | `192.0.2.20:443` | Identify target and service |
| Protocol | TCP | Choose how to read packets |
| Hostname | `app.example.net` | Cross-check DNS, SNI, HTTP Host where present |
| Session ID | `vpn-demo-117`, `fw-demo-8f2b` | Link VPN/firewall sessions |
| Expected outcome | Employee role allowed to HTTPS | Tell whether deny is right or wrong |
| Symptom | TCP timeout / HTTP 403 | Investigation starting point |

The address `192.0.2.20` belongs to a documentation-reserved block; all addresses, accounts, and IDs in this lesson are illustrative examples, not real incidents.

Always record the **5-tuple**: source IP, source port, destination IP, destination port, and protocol. If NAT exists, record **pre- and post-NAT** 5-tuples; a flow on the firewall may no longer show the client's original IP/port pair. Through a proxy, an HTTP request may create a separate backend TCP session distinct from the client's. With HTTP/2 or HTTP/3, multiple application requests share one transport connection—capture request IDs / trace IDs beyond the 5-tuple.

In dual-stack IPv4/IPv6 environments, record the actual address family the client chose. A successful IPv4 connection does not prove IPv6 is also permitted, and vice versa.

## 4. Understanding TCP, UDP, and ICMP Signals

### 4.1. TCP: Success, Timeout, and Reset

TCP normally opens with a three-way handshake:

```text
Client                               Server
SYN -------------------------------->
<---------------------------- SYN+ACK
ACK -------------------------------->
              Established
```

When SYN gets no reply, the client retransmits and then times out:

```text
Client                [unknown point]              Server
SYN --------------------> ?                           ...
SYN (retransmit) -------> ?                           ...
Client: timeout
```

**Drop** means discarding packets without sending an error reply. Yet timeout alone cannot prove policy drop, since missing routes, downed hosts, lost ARP, asymmetric paths, or misplaced captures cause timeouts too.

**Reject** may return a TCP RST or ICMP error, depending on device and protocol. **TCP RST** can also come straight from a server whose port is not listening, a proxy actively closing a session, or an app tearing down a connection. Check the RST origin, captures on both ends, and decision logs.

| Packet Pattern | Minimal Interpretation | Next Evidence |
| --- | --- | --- |
| SYN → SYN+ACK → ACK | TCP handshake completed | TLS, HTTP, application authorization |
| Repeated SYN, no reply | Client sees no handshake response | Dual-ended capture, routes, ACLs, firewalls |
| SYN → RST | TCP rejected/closed before establishment | Identify who sent RST |
| Established → RST later | Session torn down mid-connection | App, middlebox, policy inspection, session logs |
| Handshake succeeds, HTTP 403 | HTTP layer denied request | WAF/API gateway/app rules and request ID |

### 4.2. UDP Has No TCP Handshake

Receiving no UDP reply may be due to a firewall, closed service port, malformed datagram, one-way protocol, or packet loss. Sometimes **ICMP Port Unreachable** arrives, though not always. Hence a UDP timeout test rarely pinpoints root cause alone.

For DNS over UDP/53, inspect **actual DNS queries and responses**, resolver, transaction ID, response code, and timing; sending an arbitrary UDP packet is not a valid DNS check.

### 4.3. ICMP Has Distinct Error Codes

ICMPv4 and ICMPv6 carry *type/code* fields. Unreachable messages can signify network/host/port unreachable or administratively prohibited. Inspect the exact code, sender address, and embedded original packet inside the ICMP payload, then correlate against routes and policies. **Failed ping** only shows an ICMP test failed; it does not prove HTTPS is blocked.

### 4.4. TLS and HTTP

TCP can establish while TLS fails due to certificates, trust chains, hostnames, mTLS, SNI, ciphers, or proxy policies. A TLS alert is not by default a NAC error.

Common HTTP codes:

- **401 Unauthorized**: valid authentication required for the resource.
- **403 Forbidden**: HTTP component denied the request per its policy.
- **407 Proxy Authentication Required**: proxy demands authentication.
- **429 Too Many Requests**: request rate-limited at an HTTP component.
- **502/503/504**: typically upstream/gateway/service issues, not proof of an access denial.

Crucially, determine **which component generated the HTTP response**: CDN, WAF, reverse proxy, API gateway, or application. A request ID or trace ID correlates far more reliably than a single header name.

## 5. Evidence From 802.1X, EAP, RADIUS, and NAC

An 802.1X setup consists of a **supplicant** (client), **authenticator/NAS** (switch/AP/controller), and **RADIUS/NAC server**. The client exchanges EAP with the authenticator; the NAS relays relevant authentication data inside RADIUS messages to the policy server.

```mermaid
sequenceDiagram
    participant C as Supplicant
    participant N as Switch/AP - NAS
    participant R as RADIUS / NAC
    C->>N: Port link / Wi-Fi association
    N->>C: EAP Request
    C-->>N: EAP Response
    N->>R: RADIUS Access-Request
    R-->>N: Access-Challenge (if needed)
    N-->>C: Continue EAP
    C-->>N: Next EAP Response
    N->>R: Follow-up Access-Request
    alt Policy accepts
        R-->>N: Access-Accept + privilege attributes
        N-->>C: EAP-Success / authorized per role
    else Policy denies
        R-->>N: Access-Reject
        N-->>C: EAP-Failure / unauthorized
    end
```

Message flows and round-trips are illustrative; actual sequences depend on EAP method, posture checks, network gear, and deployment. A guest network not using 802.1X follows a different access flow.

### 5.1. Evidentiary Weight of RADIUS Events

| Event | Evidence | Limitations |
| --- | --- | --- |
| **Access-Request** | NAS forwarded authentication/authorization request | Not yet an acceptance decision |
| **Access-Challenge** | Further EAP/auth exchange needed | Does not mean denial |
| **Access-Accept** | RADIUS accepted, optionally returning VLAN, ACL, role | Does not prove client can reach every resource |
| **Access-Reject** | RADIUS rejected the session request | Need reason/policy/session to know why |
| **Accounting Start/Stop/Interim** | NAS reported session accounting if configured | Missing accounting does not prove no session existed |
| **NAS port/session state** | Authenticator authorized/restricted/denied/disconnected | Watch for fallback, MAB, guest/quarantine VLANs |

To link an `Access-Reject` to the user reporting an error, collect **timestamp**, NAS identifier, client/device identifier, SSID/port, session/`Acct-Session-Id` if available, EAP method, reason code, and policy ID. Protect identifying fields according to internal privacy rules.

**Access-Accept does not mean every flow is allowed.** NAC might assign a **quarantine VLAN**, downloadable ACL, or restricted role. Users may still get an IP and reach only a remediation portal. MAC Authentication Bypass (MAB) or failover policies also alter state interpretation; check effective configuration.

### 5.2. AuthN, AuthZ, and Posture Differ

- **Authentication (AuthN)**: is the identity/certificate valid?
- **Authorization (AuthZ)**: does that identity have permission to access the VLAN, service, or resource?
- **Posture/Compliance**: does the device meet OS, certificate, MDM, and security-state rules?

For instance, a laptop completes EAP-TLS authentication yet receives a restricted role due to failed posture. The `Access-Accept` log is genuine, while the **assigned role/ACL content** explains why the app is unreachable.

Expired EAP-TLS certificates, untrusted CAs, or wrong identity configs must be fixed via proper certificate issuance/verification workflows. **Never disable server certificate verification** to bypass an error.

## 6. Evidence at Firewalls, ACLs, VPNs, and Cloud

### 6.1. Reading Deny Logs With Full Context

**Hypothetical** sample log line, not a specific vendor's schema:

```text
timestamp=2026-11-28T02:15:32Z
device=fw-app-zone
src_zone=vpn-users dst_zone=applications
src_ip=10.20.5.23 src_port=51432
dst_ip=192.0.2.20 dst_port=443 protocol=tcp
action=deny rule_id=ACL-204 reason=policy-deny
session_id=fw-8f2b ingress=port5 egress=port7
```

Check:

1. **Does it match the failing flow?** Compare 5-tuple, timestamp, NAT, zones, and session ID.
2. **Did packets actually traverse this device?** Check interfaces, VRFs, routing/ECMP, and policy-based routing.
3. **Which rule matched?** Rule ID, policy version, identity/device groups, and rule order at the time of failure.
4. **What does the action mean?** Drop, reject, reset, IPS block, WAF policy, or log-only?
5. **Are there other paths?** Return path, load balancer, host firewall, cloud network ACL.
6. **Are logs complete?** Watch for sampling, buffering, flow aggregation, clock skew, or delayed forwarding.

**Strong evidence**: client capture shows SYN to exact IP/port; firewall log at the same time/5-tuple shows `rule_id` and `action=deny`; verified egress capture confirms no SYN exited. From this, you can state the firewall blocked the **test flow**. A screenshot of today's rule set shows only what exists right now, not what matched at the time of failure.

### 6.2. VPNs Have Two Decision Layers

**Successful VPN login** proves the tunnel auth/establishment layer passed. Reachability to applications still depends on user groups, assigned address, pushed routes, split tunneling, firewalls, ZTNA entitlements, and app authorization.

For example, a VPN client shows **Connected**, yet resource access fails because:

- Split-horizon DNS returns the wrong IP or the client uses another resolver.
- No route exists to the app subnet, or traffic routes out another interface.
- A VPN-user → admin-zone policy explicitly denies access.
- Device fails posture and gets a restricted role.
- The app returns HTTP 403 even though network transit works.

To prove root cause, correlate **VPN session ID**, identity, assigned IP, and role/policy with firewall logs at the exact timestamp; after reconnecting, assigned IPs and session IDs may change.

### 6.3. Cloud Controls

| Component | Typical Decision Mechanism | Evidence to Check |
| --- | --- | --- |
| Stateful firewall or security group | Flow state plus rules for initiated direction | NIC, applied policies, session state, ingress/egress |
| Stateless network ACL | Independent inbound/outbound evaluation | Return traffic, ephemeral ports, subnet association |
| Kubernetes NetworkPolicy | Ingress/egress rules on pods/namespaces via CNI | Selectors, enforcement support, default policy, both directions |
| Identity-aware proxy/ZTNA | Access by user, device posture, application | Auth session, entitlement, policy result, and request ID |

Never claim a **specific security group** caused a denial solely from a `REJECT` flow log if the platform omits rule IDs in that log. Cross-check effective rules, routes, network ACLs, endpoint firewalls, and related telemetry.

A stateful policy permitting replies for valid sessions does not guarantee every return packet arrives: NAT bugs, asymmetric routing, state timeouts, or an unresponsive app can still cause timeouts.

## 7. Packet Captures: Observing Packets at the Right Points

A packet capture proves packets were **seen at the captured interface**, not that they cleared downstream devices.

| Observation | Plausible Hypothesis | Verification Step |
| --- | --- | --- |
| SYN retransmits, no SYN-ACK | Forward or return packet lost/blocked, or endpoint silent | Capture at client, both sides of firewall, server |
| SYN + SYN-ACK + ACK | TCP handshake completed | Check TLS, HTTP, application auth |
| SYN → RST | Component closed/rejected TCP | Check RST source and device logs |
| Server gets SYN, client gets no SYN-ACK | Problem creating/sending reply or return path | Server capture and return route |
| DNS NXDOMAIN | Resolver reported name does not exist as observed | Check name, resolver, split DNS, timestamp |
| RADIUS Access-Reject | RADIUS denied session | NAS session state, reason/policy |
| Firewall ingress sees packet, egress does not | Packet likely processed/dropped at boundary | Policy logs, capture validity, alternate routes |

Always record interface, VLAN/VRF, timestamps, capture filters, direction, capture-point reliability, and potential drops. SPAN mirrors can drop packets under load; NIC offloading makes captured frames look different from wire frames; ECMP or asymmetric routing can send traffic across different interfaces.

### 7.1. Scoped Inspection Commands in Administered Environments

On Linux:

```bash
# Check IP and route to test destination
ip -4 address
ip route get 192.0.2.20

# Check name resolution through OS resolver mechanism
getent ahosts app.example.net

# Observe HTTP/TLS connection progress
curl --verbose --connect-timeout 5 https://app.example.net/

# Capture only packets for the test target and port
sudo tcpdump -ni eth0 -tttt \
  'host 192.0.2.20 and (tcp port 443 or icmp or icmp6)'
```

On Windows PowerShell:

```powershell
Get-NetIPConfiguration
Resolve-DnsName app.example.net
Test-NetConnection app.example.net -Port 443 -InformationLevel Detailed
Get-NetRoute -AddressFamily IPv4
```

Replace hostnames, interfaces, and IPs with **targets you are authorized to test**. `TcpTestSucceeded=False` only confirms a TCP test failed—not a policy denial. `curl --verbose` can expose headers/cookies if credentials are attached; use test sessions and avoid sharing logs holding real tokens. `getent` uses the host's name service switch, which is not always identical to a direct DNS query.

For Wi-Fi/NAC, gather supplicant/OS, AP/controller, and RADIUS logs. Never run broad port scans, generate heavy load, or probe out-of-scope targets to verify a denied connection.

## 8. Correlating Timestamps, NAT, and Log Systems

Each system may use different timezones or buffer log shipping. SIEM entries have an **ingestion time** distinct from **event time**; correlate using original event timestamps and account for clock skew.

Correlation workflow:

1. Record when the user attempted access and normalize to **UTC**.
2. Identify the actual **hostname → IP** the client used at that instant.
3. Gather 5-tuple, VLAN/zone, identity, and VPN/802.1X session.
4. Trace across NAT, proxies, or load balancers via session/flow/request IDs.
5. Inspect policy decisions at each enforcement point.
6. Seek independent observations on client/server or ingress/egress.
7. Document gaps and **confidence level** instead of making absolute claims.

```mermaid
sequenceDiagram
    participant C as Client
    participant F as Firewall
    participant S as Application
    participant L as SIEM
    C->>F: TCP SYN (10.20.5.23:51432 to 192.0.2.20:443)
    F-->>L: ACL-204, deny, session fw-8f2b
    Note over F,S: SYN not forwarded past firewall per rule
    C->>C: SYN retry, timeout
    C-->>L: Timestamp and test outcome
    Note over L: Correlate time, 5-tuple, NAT, and policy version
```

Illustrative correlation table for one connection:

| Source | UTC | Observation | Meaning |
| --- | --- | --- | --- |
| Client pcap | `02:15:31.900` | SYN `10.20.5.23:51432 → 192.0.2.20:443` | TCP attempt originated |
| Firewall log | `02:15:32.010` | `action=deny`, `rule=ACL-204`, matching 5-tuple | Direct deny decision |
| Server-side capture | `02:15:32–02:15:40` | No SYN seen; capture verified active | Consistent with pre-server deny |
| Client event | `02:15:37.200` | Timeout after retransmits | Final observed symptom |

**Appropriate conclusion:** “The firewall at the VPN-user → application boundary denied the test flow under ACL-204.” Avoid generalizing to “all users are blocked by NAC” without evidence.

## 9. Three Analytical Scenarios

### 9.1. Scenario A: 802.1X Denies Wi-Fi Access

**Symptom:** laptop sees the corporate SSID, yet cannot join the corporate network.

**Collected evidence:** client reports EAP authentication failure; AP shows port/session unauthorized; RADIUS at the same timestamp returns **Access-Reject** citing an invalid EAP-TLS certificate. No usable DHCP lease obtained.

**Conclusion:** 802.1X access authentication/authorization was denied. Lacking a lease is merely a downstream symptom; primary evidence sits in RADIUS, AP, and client EAP logs.

**Remediation:** verify certificate validity/chain/trust, identity attributes, and EAP config; issue or renew certificates via standard procedures. Post-fix, confirm `Access-Accept`, authorized port state, VLAN/role, and app access. Never disable server certificate verification.

### 9.2. Scenario B: VPN Connected, Yet ACL Blocks Service

**Symptom:** VPN connects and assigns IP `10.20.5.23`, yet HTTPS to `192.0.2.20:443` times out.

**Evidence:** VPN/IdP shows authenticated with role **contractor**; client has a route and sends TCP SYN; firewall logs **deny** on rule **ACL-204** targeting contractor role; egress capture shows no packet exiting. An employee account accesses the exact same service successfully.

**Conclusion:** application access policy from the VPN zone for the contractor role denied the TCP flow. The fault is not in VPN authentication.

**Remediation:** confirm whether the denial is intentional or a wrong role assignment. If access should be opened, use change control for that specific role/resource, test both allow and deny flows, and never widen the entire subnet.

### 9.3. Scenario C: API Denies After TCP/TLS Succeeded

**Symptom:** an app calls HTTPS on an API and gets **HTTP 403**.

**Evidence:** DNS, TCP, and TLS succeed; response carries illustrative request ID `req-demo-4f1`; API gateway logs for that ID record **authorization_denied** because the user lacks a required scope; network firewall shows flow allowed.

**Conclusion:** the API gateway denied application authorization. Changing firewall ACLs will not fix it; inspect identity, role, scope, or API rules.

**Lesson:** “cannot reach it” can refer to three distinct layers. Always pinpoint the enforcement point before modifying policies.

## 10. When Direct Deny Evidence Is Missing

Sometimes policy logs are absent because logging was off, expired, or the issue cannot be reproduced. In that case:

- Explicitly list **which data is missing**, which sources were inaccessible, and which window needs inspection.
- Phrase conservatively—e.g., “timeout with unconfirmed cause”—when only client symptoms exist.
- Check routes, interface/drop counters, policy hit counters, flow tables, NAT, cloud flow logs, RADIUS/NAC audits, and server access logs.
- Run **a scoped, authorized reproducible test** with pcaps on both sides of the suspected checkpoint.
- Document competing hypotheses: firewall drop, routing, return path, host down, or bad DNS.
- If unconfirmed, assign an owner and required follow-up data; never state uncertain conclusions as facts.

Example of accurate phrasing:

> Client attempted TCP to `192.0.2.20:443` at 02:15 UTC and timed out. Client capture shows SYN retransmits. Firewall logs and server-side captures for that window are currently missing; evidence is insufficient to confirm a policy deny. Next step is inspecting paths and logs at the VPN → applications boundary.

**An allow log alone does not prove the session succeeded either**, because packets may be dropped at a subsequent boundary or fail on the return path.

## 11. Checking Asymmetric Paths and Stateful Sessions

Forward and return paths can diverge:

```text
Client -- VPN -- Firewall A -- Load balancer -- Server
                   [ingress]                |
                                            |
               <-- Firewall B <-------------+
                    [return path]
```

When a stateful firewall sees only forward or only return packets, session state fails to establish properly. Stateless NACLs require return-traffic rules; NAT can rewrite source ports so flow logs show only translated addresses. Apps may also reply from a different backend.

Always check:

- DNS (multiple A/AAAA records), IPv4/IPv6, backend chosen by load balancer.
- Client routes, VPN pushed routes, VRFs, policy-based routes, and ECMP.
- NAT translations, session state, flow timeouts, return ephemeral ports.
- Both inbound and outbound rules on cloud ACLs; host-based firewalls on servers.
- Ingress/egress captures on the exact interfaces and return paths.
- Log coverage, sampling, mirror packet loss, and clock skew.

A single-point capture is just a snapshot of traffic visible there; interpret it within the real topology and timeline.

## 12. Auditable Incident Reporting

A report should separate **observations, inferences, and recommendations**. The YAML sample below is an evidence-record schema, not a network device config:

```yaml
case_id: NAC-TEST-013
observed_at: "2026-11-28T02:15:32Z"
event_type: "connection_denied"
scope: "Authorized test: VPN-user -> application"
client:
  identity_ref: "user-test-27"
  device_ref: "managed-device-05"
  vpn_session: "vpn-demo-117"
flow:
  protocol: tcp
  source: "10.20.5.23:51432"
  destination: "192.0.2.20:443"
  hostname: "app.example.net"
  nat_translation: null
symptom: "TCP timeout"
observations:
  - source: client-pcap
    detail: "SYN retransmit, no SYN-ACK received"
  - source: firewall-log
    detail: "deny; ACL-204; fw-8f2b"
  - source: post-firewall-capture
    detail: "no SYN seen; capture verified active"
conclusion: "ACL-204 denied the test flow at the firewall"
confidence: high
expected_behavior: "Verify user group role policy"
owner: "Network Security Team"
next_action: "Confirm role permissions before adjusting"
```

For governance trails, record log source, event time and timezone, interface, filter, policy version, session/request IDs, collector, and observation limits. For formal audits or forensics, follow **chain of custody**, access controls, and integrity/hashing standards per organizational policy.

**Sensitive data:** RADIUS, VPN, DNS, HTTP, and pcaps can expose accounts, device addresses, tokens, cookies, or user data. Collect only what the case needs, restrict access, redact identifiers when sharing, limit retention, and never paste passwords/private keys/bearer tokens into tickets.

### 12.1. Confidence Ratings

| Level | Example Basis |
| --- | --- |
| **High** | Policy decision log tied to session + consistent independent capture/observation |
| **Medium** | Direct policy log present, yet missing independent view or minor time/NAT ambiguity |
| **Low** | Client symptom only, current rule screenshot, or unverified inference |

These levels are reference conventions; always state scope, assumptions, and uncertainties rather than a bare label.

## 13. Access Policy Acceptance Testing

Hypothetical network design:

- Valid employees may access `app.example.net:443`.
- Guest Wi-Fi cannot access internal VLANs.
- Ordinary users cannot open network management interfaces.
- Admins reach management systems only via an approved bastion.
- Non-compliant posture devices enter only the remediation zone.

| Test | Expected Result | Evidence |
| --- | --- | --- |
| Employee → app 443 | Allow | NAC role, firewall allow, HTTP/app success |
| Guest Wi-Fi → internal app | Deny | Client test, deny rule, and matching packet/flow |
| Employee → management port | Deny | Policy deny log, no management session granted |
| Admin via bastion → management | Allow per role | Bastion auth log, policy allow, session audit |
| Non-compliant posture device → app | Deny or quarantine | NAC posture/role decision, effective ACL |
| Non-compliant posture device → remediation portal | Restricted allow | Path to remediation portal operates properly |

Run tests with authorized test accounts/devices, small connection counts, and exact target ports—no mass scanning. When changing rules, log policy version and rollback plan; test **both paths that must block and paths that must allow** to avoid business outages.

**Fail-closed** policies protect sensitive zones better, yet require RADIUS redundancy, critical-device exceptions, and recovery plans. Choosing fail-open vs. fail-closed must follow approved requirements—never ad-hoc troubleshooting shortcuts.

## 14. Common Mistakes

| Wrong Inference | Why It Is Wrong | Right Verification |
| --- | --- | --- |
| “Ping failed so firewall blocked web” | ICMP and TCP/443 have separate policies | Test actual protocol/port, check logs |
| “VPN Connected means access to every subnet” | Tunnel auth differs from resource authZ | Inspect role, routes, VPN policy, and ACLs |
| “Access-Accept means the app is open” | NAC may assign restricted VLAN/ACL | Read session attributes, test end-to-end flow |
| “RST must be the firewall” | RST can come from host or proxy | Capture at multiple points, check policy logs |
| “No server logs means packets didn't arrive” | Logging may be off, sampled, or omitting event type | Verify logging/capture and timestamps |
| “Firewall allow means whole connection works” | Return path, NAT, TLS, or app can still fail | Inspect both directions and all layers |
| “HTTP 403 is an 802.1X block” | HTTP 403 comes from an HTTP component | Check API/WAF/app request ID and policy |
| “Current deny rule proves past failure” | Rule may have changed or missed that flow | Check hit logs, policy version, event time |
| “Turn off MFA/802.1X to re-test” | Alters conditions and weakens controls | Use test accounts/certs and logs |
| “Capture full payloads just to be sure” | Captures secrets and unnecessary personal data | Filter captures, limit retention |

## 15. Checklist Before Concluding a Connection Was Denied

- [ ] Recorded exact timestamp with timezone, source, and authorized test asset.
- [ ] Captured hostname, actual resolved IP at connection time, protocol, source/destination ports, and 5-tuple.
- [ ] Identified identity, device, VLAN/zone, role, and NAS/RADIUS/VPN session where applicable.
- [ ] Separated connection failure, policy denial, and application authorization denial.
- [ ] Checked IP/DHCP, DNS, routes, NAT, IPv4/IPv6, and return paths.
- [ ] Read Access-Request/Accept/Reject, posture, and port/session state if 802.1X/NAC applies.
- [ ] Identified the policy-deciding device and effective rule/action at event time.
- [ ] Correlated independent logs/captures, or documented evidence gaps.
- [ ] Normalized clocks, checked log sampling/forwarding, and noted capture limits.
- [ ] Scoped conclusions strictly to what evidence proves, never equating timeout with deny.
- [ ] Post-change, verified both flows that must deny and flows that must allow.
- [ ] Recorded owner, ticket, policy version, remediation decision, and residual risk.
- [ ] Protected sensitive data and minimized retention of logs/captures.

## 16. Key Takeaways

**A failed connection does not prove a policy denial.** Good evidence links **specific request → identity/device → path → enforcement decision → observed outcome**. RADIUS `Access-Reject`, firewall policy deny, and HTTP `403` all carry meaning, yet **each proves only one layer and one specific scope**.

Knowing how to read TCP/UDP/ICMP, EAP/802.1X, RADIUS, firewalls, VPNs, cloud flow logs, and TLS/HTTP lets operators pinpoint root causes, avoid unnecessary permission openings, and verify that the network architecture **blocks unauthorized access while letting legitimate work proceed**. That is the foundation of monitorable, auditable, and maintainable Network Access Control.
