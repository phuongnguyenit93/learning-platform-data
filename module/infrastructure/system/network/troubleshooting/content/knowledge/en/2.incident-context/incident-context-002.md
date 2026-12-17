# Determining Whether an Issue Affects One User, One Host, One Zone, or the Entire System

## Learning Objectives

When receiving a report of "cannot access the system," an operations engineer needs to determine **who is affected, where, on which device, performing which action, and since when**. This is the incident scoping step before diving into DNS, IP, routing, TCP, TLS, or HTTP. After this lesson, you will be able to:

- Distinguish impact scope by **user/account**, **host/device**, **network or zone**, and **system-wide service**.
- Design control tests that change **one variable at a time**, avoiding guessing a cause from a single test.
- Collect and interpret evidence from workstations, DNS, TCP connections, HTTP, monitoring systems, and logs.
- Write an impact scope statement with confidence level, exceptions, next verification steps, and clear handoff details.

> **Principle:** "Cannot access" is a **symptom**, not a root cause. Scoping means identifying the boundary where the symptom appears and where it does not; finding the root cause requires further verification.

## 1. Understanding Impact Levels Correctly

| Initial scope | Indicative symptoms | Hypotheses to check | What cannot be concluded yet |
| --- | --- | --- | --- |
| **One user/account** | Same account fails on multiple devices; other accounts work under equivalent conditions | Access permissions, account status, SSO, MFA, login session, group policies | Insufficient evidence to conclude the network or device is completely healthy |
| **One host/device** | Multiple accounts fail on one machine; other machines on the same network can access | IP config, DNS, proxy, VPN, routes, firewall, trusted certificates, system clock, local app | Do not automatically blame the NIC or operating system |
| **One network, site, or zone** | Multiple users and devices fail in the same LAN/VLAN/branch/ISP/geographic zone; access works outside that scope | Local DHCP/DNS, gateway, routing, NAT, firewall, WAN, ISP, CDN/WAF, or geo-routing policy | A "zone" may be a logical network zone that does not match geographic boundaries |
| **Broad/system-wide** | Multiple independent networks, sites, and device types fail together for a service | Shared service components, centralized identity, authoritative DNS, load balancer, API/backend, release config | Cannot declare "system-wide" from only a few reports or a single dashboard |

These levels are **classification hypotheses**, not four mutually exclusive root causes. For example, a permission change can break an entire group of accounts; a CDN issue can affect customers on certain ISPs rather than by province; a payment feature failure can happen nationwide while the homepage still works. Always specify **which service/feature** and **which target group** are being evaluated.

### Six Dimensions to Lock Down When Comparing

1. **Identity:** account, role, permission group, login state, and authentication method.
2. **Device:** sanitized hostname, OS, browser/app, VPN/proxy, and recent updates.
3. **Access path:** Wi-Fi or wired, VLAN, DNS resolver, gateway, VPN, ISP, branch office, cloud region, or CDN PoP.
4. **Target and action:** hostname, port, URL/API, GET/POST, login/view data/file download; different paths may hit different backends.
5. **Time:** start time, timezone, continuous or intermittent, recently deployed changes, retry timestamps.
6. **Observation layer:** name resolution, address/route, TCP, TLS, HTTP status, application response, and server logs.

To conclude "one host," keep **user, target, time, and network** equivalent and change the host. To conclude "one network," keep **host, account, and target** equivalent and switch to an authorized control network. If you change account, host, network, and URL simultaneously, the result is only suggestive because you do not know which variable caused the difference.

## 2. Incident Intake: Standardizing the Same Test

An initial record should include:

| Question | Example of sufficiently specific notes |
| --- | --- |
| Who reported it and how many are similarly affected? | 3/5 queried staff at branch A; total count unverified |
| Which device and network path? | Windows laptop over corporate Wi-Fi, VPN enabled |
| Which target and action? | Login at https://app.example.com/login; other features unchecked |
| What error is observed? | Browser reports unable to resolve domain name; record verbatim message |
| When? | 09:12 on 2026-12-08, UTC+7; still occurring at 09:16 |
| Any working control point? | Same user, same URL, switching to an authorized mobile network succeeds |
| Supporting evidence? | Error code, request ID if present, command run time, DNS server used, sanitized logs |

The domain **app.example.com** in this lesson is only an example; in practice, replace it with a real hostname authorized by operations for testing. Do not store passwords, cookies, access tokens, MFA codes, customer data, or TLS session contents in tickets. When taking screenshots or extracting logs, keep only what is needed for correlation.

Before expanding scope, agree on **one repeatable check**: same URL or endpoint, same expectation (e.g., login succeeds or returns a specific HTTP code), same time window, and same recording method. A page returning HTTP 200 while the user still cannot log in **must not** be marked as a pass for the login check.

## 3. Control Matrix to Separate User, Host, and Network

Suppose account **A** on host **M1**, network **N1** is failing. Create intentional tests:

| Test | Keep constant | Change only | Interpretation if result is good |
| --- | --- | --- | --- |
| A on M2, still N1 | Account A, network N1, action | Device M1 → M2 | Points toward M1 or config tied to M1 |
| B on M1, still N1 | Host M1, network N1, action | Account A → B | Points toward A's identity, permissions, or session |
| A on M1, via N2 | Account A, host M1, action | Network N1 → N2 | Points toward N1 or path-dependent policy |
| A on M1, N1, another endpoint | Account A, host M1, network N1 | Service/path | Possibly only one feature, backend, or hostname is failing |

**Reading results requires examining both failure and success:**

- **A fails on M1 and M2; B succeeds on both**: leans toward account A or permission group. Check authentication logs and server-side policies.
- **Both A and B fail on M1; same accounts succeed on M2 on the same network**: leans toward M1. Continue checking the machine's proxy, DNS, routes, VPN, firewall, and certificates.
- **A and B on multiple hosts fail on N1, yet those same hosts work on N2**: leans toward N1 or interaction between the source network and the service. Check resolver, gateway, firewall, WAN, ISP, and source-IP filtering at the destination.
- **Multiple independent networks fail the same action**: expand investigation to shared service components; still cannot call it "system-wide" without checking representative regions, features, and access paths.

For example, one host failing only when logging in with account A is **not enough** to conclude account A is broken: M1's browser might hold cookies or a client certificate specific to A. Likewise, switching to 4G and seeing the error disappear does not prove the old ISP is broken; DNS, source IP, CDN edge, WAF, and VPN usage may have changed simultaneously. That is why every accompanying variable must be recorded.

### Selecting Samples by Suspected Scope

| Suspected scope | Meaningful minimum sample | Additional verification sources |
| --- | --- | --- |
| One user | Failing account and control account, on at least two suitable devices | SSO/IdP logs, permissions, and session errors |
| One host | Failing host and healthy host on same network; test multiple accounts if permitted | OS logs, VPN, proxy, endpoint agent |
| One VLAN/branch | Multiple hosts and at least two connection types there; one network outside the branch | DHCP/DNS, gateway, firewall, WAN, device monitoring |
| One region/ISP | Independent measurement points inside and outside the region; same URL, same timestamp | Synthetic monitoring, RUM, CDN edge, WAF, ASN, load balancer logs |
| Broad/system-wide | Probes from multiple independent regions and networks, testing multiple core features | Service-wide SLO/error rate, backend, control plane, deployment timeline |

"Minimum" here means **logically necessary controls**, not a fixed statistical sample size. An urgent report may need immediate action before full sampling is complete; in that case, clearly mark the **provisionally confirmed** scope and the **unchecked** scope.

## 4. Measuring from Outside Layers Inward

To compare fairly, run the same test at a **failing point** and a **working control point**, recording both timestamps and outcomes. The commands below are read-only diagnostics; depending on OS and environment, equivalent tools may be needed.

### On Windows

~~~powershell
# View IP, gateway, DNS servers, DHCP, and adapter status
ipconfig /all

# Check IPv4 routes on the machine
route print -4

# Query DNS using the resolver the machine is currently using
Resolve-DnsName app.example.com

# Verify only TCP connectivity to port 443
Test-NetConnection app.example.com -Port 443

# Measure HTTPS connection and status code; /health path must be confirmed by operations
curl.exe -sS -o NUL -w "http=%{http_code} remote=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n" --connect-timeout 3 --max-time 12 https://app.example.com/health
~~~

### On Linux with systemd-resolved

~~~bash
ip -br addr
ip route
resolvectl status
resolvectl query app.example.com

curl -sS -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  --connect-timeout 3 --max-time 12 https://app.example.com/health
~~~

If the host does not use **systemd-resolved**, replace **resolvectl** with an appropriate tool such as **getent hosts**, **dig**, or **nslookup**, and inspect the actual resolver configuration. On macOS, you can use **scutil --dns**, **route -n get**, and **curl**. Some endpoints do not implement a `/health` path; in that case, test an authorized business URL and define the expected response clearly.

| Observation | Scoping clue | Caveat to remember |
| --- | --- | --- |
| Host has no valid IP or wrong subnet/gateway | Device, DHCP, VLAN, switch port, Wi-Fi | Access over IPv6 or VPN may still differ |
| DNS returns SERVFAIL/NXDOMAIN or times out in one network only | Resolver, DNS forwarding, split DNS, network-based policy | NXDOMAIN may be the valid response for a non-existent name; compare against a valid hostname |
| DNS succeeds but TCP 443 times out at one site | Route, ACL/firewall, WAN, NAT, ISP, or destination source-IP filtering | Timeout alone does not identify which hop failed |
| TCP 443 succeeds but TLS handshake/certificate fails | SNI, certificate chain, host clock, TLS inspection proxy, TLS policy | TCP success does not prove HTTPS works |
| HTTP 401/403 on a group of accounts | Authentication, authorization, tokens, WAF, or application policy | 401/403 is sometimes the expected response for endpoints requiring login |
| HTTP 5xx increases across multiple independent sources | Load balancer, reverse proxy, dependent service, or backend | 5xx can originate at a local edge, not necessarily the global backend |
| HTTP 200 yet feature still fails | JavaScript, secondary API, data, permissions, or application logic | Do not substitute homepage 200 for the business workflow result |

When reading **curl** timings, the DNS/TCP/TLS/total timestamps are cumulative from the start of the request; to get individual stage durations, subtract the corresponding cumulative marks. `http=000` simply indicates no valid HTTP response was received; read the accompanying error to see whether DNS, TCP, or TLS failed. Do not pass options that skip certificate verification to "prove" a TLS issue is fixed.

**Ping and traceroute:** failed pings may only mean ICMP is filtered; traceroute may miss hops because devices do not send TTL exceeded replies. They are supporting signals, insufficient to conclude an HTTPS service is down. When testing HTTP with login redirects, status 302 is not inherently an error. For endpoints returning 405 to HEAD, use a supported method instead of treating 405 as a network incident.

## 5. From Measurements to a Scope Statement

A consistent practical workflow:

1. **Confirm the symptom:** reproduce a specific action, recording verbatim error, timestamp, account/device/network/URL, and actual result.
2. **Establish a good point and a failing point:** choose the closest control; if only one failing point exists, explicitly state that scope is unconfirmed.
3. **Vary one factor at a time:** change account, host, network, probe location, or endpoint, keeping remaining variables as constant as possible each time.
4. **Layer technically:** compare IP and routing → DNS → TCP → TLS → HTTP → application functionality. Do not test deeper layers under the assumption earlier layers succeeded.
5. **Cross-check with telemetry:** inspect logs and metrics by site/VLAN/ASN/region, hostname, HTTP status, request ID, app version, and deployment timestamps; verify "healthy" groups too.
6. **Lock provisional scope with confidence level:** record sample counts tested, where it fails and succeeds, test conditions, hypotheses, and next verification steps; update as new evidence arrives.

<details>
<summary>Quick way to determine the investigation branch</summary>

~~~text
Same account fails across multiple devices?
  Yes → test another account under the same conditions.
        Other account works → check identity/permission groups.
  No → test multiple accounts on the failing host.
        Multiple accounts fail together → check the device.

Multiple hosts in the same network fail?
  Yes → move one host to an authorized control network.
        Other network works → check source network, DNS, path, firewall, CDN/WAF.

Multiple independent networks across multiple regions fail together?
  Yes → check metrics and logs of shared service components.
        Confirmed same action fails identically → consider a wide-scale incident.
~~~

</details>

This is a **decision aid**, not an absolute deduction rule. When results conflict, revisit the effects of DNS caching, cookies, VPNs, account/device policies, IPv4/IPv6, load balancing, and sampling methods before asserting scope.

## 6. Practical Scenario: Branch Cannot Access the Application

**Hypothetical context:** At 09:12 (UTC+7), the helpdesk receives reports that the warehouse management app at **app.example.com** cannot be opened from the Da Nang office. One user describes it as "the whole company network is down." The on-call team runs the same login page access check and collects:

| Test point | Account/device/network | DNS | HTTPS result |
| --- | --- | --- | --- |
| P1 | A / laptop M1 / Da Nang corporate Wi-Fi | SERVFAIL via branch internal DNS | Cannot access |
| P2 | B / laptop M2 / Da Nang wired LAN | SERVFAIL via same internal DNS | Cannot access |
| P3 | A / laptop M1 / authorized mobile network | Resolved successfully via control network's resolver | Login page loads |
| P4 | C / laptop M3 / Hanoi corporate LAN | Resolved successfully | Login page loads |
| P5 | Synthetic monitor from independent cloud region | Resolved successfully | Check passes |

Assuming operations has confirmed the hostname is valid and the test times are close together. **Reasonable assessment:** current evidence indicates the failure is concentrated on the corporate network at the Da Nang branch, most clearly at **name resolution via internal DNS**. There is no evidence that account A is broken, machine M1 is broken, system-wide HTTPS is broken, or the ISP itself is the root cause.

**Next verification steps:**

1. Inspect the DNS configuration handed out to P1/P2, resolver health, and query logs at the exact failure timestamp.
2. Compare queries through the branch internal resolver against an approved healthy corporate resolver; do not switch production DNS to a public server on your own.
3. Determine whether the resolver is failing at cache, internal DNS zones, forwarders, path to upstream, or blocking policies; check whether other domains are also affected.
4. Measure how many VLANs/host groups in the branch share the symptom and confirm other branches/regions remain healthy.
5. Make configuration changes or failover switches only through change control once sufficient evidence and impact assessment are in place.

Sample status update at 09:20:

> Confirmed `app.example.com` resolution failure from two machines on corporate Wi-Fi and wired LAN at the Da Nang branch. The same machine and account succeed over a mobile network; Hanoi test point and external monitoring remain healthy. **Provisional scope:** Da Nang branch corporate network; full list of affected VLANs/apps not yet determined. **Priority hypothesis:** branch DNS resolver or DNS forwarding path. Inspecting resolver logs and expanding sampling; will update as further verified.

If later all 40 synthetic probes across multiple regions return HTTP 503 for the same API while DNS and TCP/TLS from these probes are normal, you must **expand the scope** to the shared application/destination layer. Do not cling to the "branch issue" hypothesis when new evidence contradicts it.

## 7. Common Traps Leading to Wrong Conclusions

- **First reporter ≠ only person affected.** Ask others in the same group and check telemetry.
- **Many tickets ≠ many independent failure locations.** Tickets may come from one office, one subnet, one ISP, or one browser.
- **Switching networks succeeds ≠ router is definitely broken.** You may have simultaneously changed DNS resolver, path, source IP, CDN edge, VPN, or WAF policy.
- **Many users failing ≠ system-wide outage.** A group permission bug or a shared VLAN issue can affect hundreds of people.
- **DNS resolves to an IP ≠ application access succeeds.** You still must verify routing, TCP, TLS, HTTP, and business actions.
- **Green dashboard ≠ all users are fine.** Probes may run inside the same data center and not represent user branches/ISPs/devices.
- **No error logs ≠ no errors.** Packets may not be reaching the logging component; clocks across log sources may also be skewed.
- **One successful check ≠ incident is over.** Intermittent issues or load balancing onto one bad backend may require repeated checks and rate tracking.

For environments with multiple tenants, data partitions, or access policies, add **tenant, role, app version, HTTP method, and endpoint** to sampling criteria. For apps accessed over both IPv4 and IPv6, outcomes across both address families must also be separated.

## 8. Recording and Handing Off Mid-Investigation

A good assessment separates **observations**, **inferences**, and **unverified items**. Short template for tickets:

~~~text
Incident: [App name + failing operation]
First observed: [Date, time, and timezone]
Symptom: [Error message/HTTP code/failed operation]
Provisionally confirmed scope: [Account/host/VLAN/site/region/feature]
Failing points: [Sample count, target group, network, timestamp]
Working control points: [Sample count, target group, network, timestamp]
Technical evidence: [DNS/IP/TCP/TLS/HTTP, logs, sanitized request ID]
Priority hypothesis: [Conditional statement]
Not yet checked: [Regions/networks/features/tenants without data]
Next step and owner: [Specific test + executing team]
Last updated: [Date, time, and timezone]
~~~

If business impact is severe, still prioritize notification and coordination even when sample counts are small. **Severity** and **breadth of scope** are distinct criteria: a single workstation executing critical transactions can be a high-severity incident; conversely, a minor broad display glitch may not block business operations.

During handoff, the recipient must be able to read **what failed, what succeeded under equivalent conditions, where data was collected, and which questions remain open**. That enables the responding team to test hypotheses rather than guessing with DNS edits, router reboots, disabling firewalls, or speculative config changes.

## 9. Self-Check Exercises

**Scenario A.** User A fails to log in on both laptop and phone, across office Wi-Fi and mobile data; User B logs in successfully on the same devices and networks. Which team do you prioritize?  
**Hint:** check IdP/SSO logs, A's permissions, and policies; provisional scope is identity A. Still verify the exact same action and do not overlook config/sessions tied specifically to A.

**Scenario B.** Both A and B cannot access the app on laptop M1 across two networks; they can use it on M2 across those same two networks. Next step?  
**Hint:** collect IP/DNS, routes, VPN/proxy settings, certificates, and endpoint logs on M1; no basis to declare a company-wide incident.

**Scenario C.** 90% of checkout requests return 503 across three different ISPs in two regions; login and catalog browsing still return 200. How do you state the scope?  
**Hint:** broad incident **scoped to the checkout function**, do not write "entire website is down"; correlate request IDs, checkout API/backend, load balancer, and regional metrics.

**Lesson completion criteria:** For a new incident, you can construct at least one **failing/working** pair with clear comparison conditions, propose tests separating user–host–network–service dimensions, identify the failing technical layer, and write a **provisionally confirmed scope statement with evidence limits**.
