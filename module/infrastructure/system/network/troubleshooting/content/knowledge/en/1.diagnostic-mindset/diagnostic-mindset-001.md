# What is Network Troubleshooting and Which Incident Groups Does It Solve?

## Lesson Objectives

After this lesson, you will be able to:

- Explain **network troubleshooting** (diagnosing and resolving network incidents) from an end-to-end service perspective, instead of equating every access error with "the network is down".
- Identify common incident groups ranging from physical link, IP, routing, and DNS to TCP, TLS, HTTP, and backend services.
- Choose tests appropriate for the symptoms; interpret **what a test result proves and what it does not prove yet**.
- Describe an incident using verifiable evidence to collaborate with infrastructure, security, or application teams.

## 1. What is Network Troubleshooting?

**Network troubleshooting** is a systematic process for detecting, isolating, identifying the cause of, and verifying the resolution of malfunctions affecting communication between devices or services. The input is typically a symptom such as "cannot open the web page", "API responds slowly", or "VPN connects but cannot reach internal systems". The output must be an evidence-based conclusion: **which component or hop is failing, what evidence supports it, who is affected, and what needs to be checked or changed next**.

The goal is not to run as many commands as possible or keep changing configurations until the system comes back up. Rebooting a router might make the symptom disappear, but it also erases traces, causing the error to recur without a clear cause. A better approach is to form hypotheses, use measurements to rule out each possibility, apply controlled changes, and re-measure after fixing.

For example, the statement "the user cannot reach `https://app.example.com`" does not indicate where the failure lies. Accessing a web application typically passes through multiple hops:

```text
Browser / application on the user's machine
    |
    +-- Ethernet / Wi-Fi connection and IP configuration
    |
    +-- DNS: app.example.com -> IP address
    |
    +-- Gateway -> route -> firewall / NAT / VPN (if any)
    |
    +-- TCP: establish connection to port 443
    |
    +-- TLS: negotiate encryption, verify certificate and domain name
    |
    +-- HTTP: send request, receive status code / data
    |
    +-- Proxy / load balancer -> application server -> database / dependent services
```

The hops do not necessarily reside on separate machines; DNS may already be cached, HTTP may run on HTTP/3 over QUIC/UDP instead of TCP, and a proxy may terminate the TLS session. The diagram above is a common model for asking the right questions, not a rule for every application.

**Foundational principle:** distinguish *symptoms* from *causes*. "Ping failed" is a test result; it is not enough to conclude "the server is dead". "HTTP 502" shows that an HTTP-handling component is returning an error; it does not necessarily mean the path from the user's device to that component has an issue.

## 2. Incident Groups That Network Troubleshooting Needs to Solve

Incidents can be grouped by their position along the packet path and by protocol layer. The following table provides initial signs, inspection directions, and ways to avoid jumping to conclusions:

| Incident Group | Common Symptoms | First Check Step | Key Caveats |
|---|---|---|---|
| **1. Physical and link connection (Layer 1–2)** | Network port loses link; Wi-Fi drops; abnormal link speed | Check interface status, cable, switch port, SSID, signal, and frame error counters | Having a Wi-Fi signal does not mean having a path to the Internet |
| **2. Addressing and local network configuration** | Link is up but cannot leave LAN; wrong IP range; missing gateway | Check IP, subnet/prefix, DHCP lease, default gateway, ARP/neighbor | Self-assigned IP `169.254.x.x` on IPv4 often suggests no DHCP configuration was received, but context must be checked |
| **3. Routing, NAT, and path** | Only a specific subnet/destination is unreachable; fails over VPN | Inspect route table, route to destination IP, return path, NAT/VPN policies | A missing hop in `traceroute` does not automatically prove that hop is broken |
| **4. Name resolution (DNS)** | Access by name fails while access by IP or an alternate test path works | Check domain name, A/AAAA/CNAME records, active resolver, cache | DNS returning an IP does not confirm that IP is correct for the user or environment |
| **5. Transport and service ports** | TCP connection timeout, refused, or reset; one port fails while another works | Check connectivity to the exact IP/port, listener, ACL, and firewall | A timeout can be caused by packet filtering, routing issues, an unresponsive service, or many other causes |
| **6. TLS and certificates** | Browser reports security error; TCP connects but HTTPS fails | Check domain name on certificate, expiration, CA chain, SNI, and system clock | Disabling certificate verification only masks the symptom; it does not fix the cause |
| **7. HTTP, proxy, and application** | 404, 401, 403, 502, 503, 504; only a specific API endpoint fails | Inspect status, headers, response time, request ID, proxy and application logs | Receiving an HTTP response proves traffic reached an HTTP component; it does not guarantee the backend is healthy |
| **8. Quality and performance** | Slowness, jitter, intermittent drops, unstable file downloads | Measure RTT, jitter, packet loss, bandwidth, retransmissions, and time of occurrence | High latency, low throughput, and server processing delay are different problems |
| **9. Access control and segmentation** | A group of users is blocked; LAN access works while VPN fails | Cross-check VLAN, ACL, firewall rules, VPN routes, authentication, and proxy policies | `403 Forbidden` is an HTTP response; it may come from application authorization or a security gateway |
| **10. Service dependencies / server-side** | Users reach the gateway but API returns an error; only one feature fails | Check backend health, database, internal DNS, connectivity from proxy to upstream | Requires collaboration with the service owner; do not treat every application error as a network error |

### 2.1. Link Layer, IP, and Path

At the endpoint device, verify that the interface is active and properly configured: IP address, subnet mask/prefix, gateway, and DNS server. When a machine on an office network has a valid IP but cannot reach the Internet, you can check sequentially: can it reach the gateway; is there a default route; is there a NAT/firewall policy blocking outbound traffic? On networks with VLANs, a switch port assigned to the wrong VLAN can cause the device to receive an IP from an unintended network. In cloud environments, also inspect the subnet route table, security policy, network ACLs, and return path.

Do not overlook the **return path** of a connection: packets from the client to the server may arrive, while reply packets take the wrong route or get filtered. This case often produces timeout symptoms even though the server is running.

### 2.2. DNS: Finding the Right Destination Before Connecting

Users access services by name, whereas IP communication requires an address. DNS failures can be `NXDOMAIN` (name not found according to the received answer), timeout to the resolver, stale records, selecting the wrong internal/external resolver, or the client preferring AAAA/IPv6 while the IPv6 path is experiencing an outage. Because DNS has TTLs, caches, and answers that vary by region/location, two machines accessing the same name may receive different results.

If DNS replies successfully, **do not stop investigating**: the resolved address must still have a valid route, the service port must be open, and the application must respond. When comparing access by name against access to an IP, HTTPS must preserve the hostname in HTTP Host and TLS SNI for the result to be meaningful.

### 2.3. TCP, TLS, and HTTP: Three Commonly Confused Boundaries

- **TCP**: a successful connection to `IP:443` only proves a TCP session can be established to that endpoint at the time of measurement; it does not verify the certificate or HTTP status code. `Connection refused` usually means the destination or an intermediate device actively rejected it, whereas `timeout` indicates the required response was not received within the wait window.
- **TLS**: after creating the connection, client and server must negotiate a secure session and verify the certificate and hostname. Wrong system time, a missing intermediate CA, incorrect SNI, or an expired certificate can all cause HTTPS to fail even when TCP works.
- **HTTP**: code 200 does not prove all features are healthy; 301/302 is a redirect, 401 usually relates to authentication, 403 usually relates to authorization or policy, and 404 indicates the resource was not found according to the responding component. 502 is often associated with a gateway/proxy receiving an invalid response from upstream; 503 usually indicates temporary unavailability; 504 usually indicates gateway timeout. Logs and system architecture are needed to pinpoint the exact cause.

Modern applications may also use HTTP/3 over QUIC/UDP 443. When failures only appear with HTTP/3, also check UDP, network policies, and fallback behavior, rather than testing only TCP 443.

## 3. Isolating the Incident Before Searching for the Cause

An error that looks the same on the surface can come from very different blast radii. Ask:

1. **Who is affected?** A single user, multiple machines on the same Wi-Fi, one VLAN, one office, all regions, or only a specific group of accounts?
2. **Which destination is affected?** One hostname, one IP/port, one API endpoint, all websites, or only internal resources?
3. **When does it happen?** Always, intermittently, during peak hours, after a DNS/firewall change, after a deployment, or when VPN is turned on?
4. **What still works?** Can the same machine open other websites? Is the same service reachable over a mobile network? How does direct LAN connectivity differ from going through a proxy?
5. **What are the specific signs?** DNS error, TCP timeout, TLS certificate error, HTTP status, OS message, or increased response time?

Certain comparisons yield high diagnostic value:

| Comparison | Diagnostic Value |
|---|---|
| One machine fails, another machine on the same network works | Prioritize checking the failing machine, DNS cache, proxy, host firewall, routes, and account |
| All machines in one VLAN fail, another VLAN works | Prioritize gateway, DHCP, VLAN, ACL, and the VLAN-specific path |
| Works from mobile network, fails on office Wi-Fi | Focus on the office network path, DNS, proxy/firewall, and policies |
| TCP 443 succeeds, TLS fails | Focus on handshake, SNI, certificate, TLS version, and intercepting devices |
| TCP/TLS/HTTP to reverse proxy succeeds, `/api` returns 502 | Check the proxy's upstream, backend connectivity, and application logs |
| Slow only during peak hours | Correlate timing with load, queues, packet loss, retransmissions, and server resources |

Comparisons only help **prioritize hypotheses**; they do not automatically rule out all remaining possibilities. One machine working and another failing can happen because both are routed to two different backends.

## 4. Evidence-Based Diagnostic Process

### Step 1 — Rewrite the symptom in a testable form

Instead of "flaky network", write: "From machine A in VLAN 20, HTTPS requests to `app.example.com:443` time out about 8/10 times between 09:00–09:10, while requests from machine B in VLAN 30 succeed." Record timestamps with timezone, source, destination, protocol, port, frequency, and impact.

### Step 2 — Map the path and define test boundaries

Identify the relevant client, DNS resolver, gateway, VPN/proxy, firewall, load balancer, server, and backend. For each hop, pose a question with a verifiable answer: does the client have a valid IP; what does DNS return; do packets have a route to the destination; does the port connection complete; what does TLS report; what does HTTP return?

### Step 3 — Formulate distinguishable hypotheses

For example, for "cannot open HTTPS": (H1) DNS returns the wrong IP; (H2) TCP 443 is blocked; (H3) the TLS certificate is invalid; (H4) the backend is failing. Each hypothesis needs at least one suitable test. Do not start by changing DNS, firewall, and server configuration all at once.

### Step 4 — Run tests from the right location

A `curl` from a laptop does not represent a `curl` from an application container; the two locations have different DNS, routes, firewalls, and proxies. Record the execution location, timestamp, command, output, and conditions that may affect results (VPN on/off, IPv4/IPv6, proxy, hostname).

### Step 5 — Combine results by layer

If DNS resolution fails, inspect the resolver first. If DNS is good and TCP 443 times out, look at path/policy or listener, avoiding blaming TLS. If TCP is good but certificate verification fails, isolate TLS. If HTTP 502 is received, investigate the component generating 502 and the relevant upstream. When measurements contradict one another, check caches, load balancing, source host differences, and timing.

### Step 6 — Apply a controlled fix, re-measure, and save evidence

Only make changes after defining the scope and having an appropriate rollback plan. After fixing, re-run the **same test**, from the **same source**, to the **same destination**, and observe long enough to confirm the error is gone. Record the confirmed cause, the change made, and monitorable warning signs to prevent recurrence.

## 5. Basic Diagnostic Toolkit

The commands below help distinguish key incident layers. Replace `app.example.com` with an authorized hostname to test, and use accounts and diagnostic hosts appropriate to the system. `example.com` and `203.0.113.0/24` addresses belong to documentation example space.

### 5.1. On Linux

```bash
# Check interface addresses and path to an IP
ip -br address
ip route
ip route get 1.1.1.1

# Verify which addresses the machine resolves a hostname to
getent ahosts app.example.com
dig app.example.com A
dig app.example.com AAAA

# Test a TCP connection to the exact port (if netcat is available)
nc -vz -w 3 app.example.com 443

# Read DNS, TCP, TLS, and HTTP errors from a single HTTPS request
curl -v --connect-timeout 3 --max-time 10 https://app.example.com/

# Measure DNS, TCP connect, TLS, first byte, and total time
curl -sS -o /dev/null --connect-timeout 3 --max-time 15 \
  -w 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total} status=%{http_code}\n' \
  https://app.example.com/
```

`ip route get` shows the route the machine intends to use; it does not itself confirm that packets pass the firewall or that the server responds. The `curl -w` timestamps are cumulative times measured from when the request starts; to estimate the TLS phase alone, you can take `time_appconnect - time_connect` in an appropriate test run. Measure repeatedly and compare against a baseline, as a single measurement is easily noisy.

When you need to test a specific IP while preserving the HTTP/TLS hostname:

```bash
# 203.0.113.10 is an illustrative IP only: replace with the actual IP to test.
curl -v --resolve app.example.com:443:203.0.113.10 \
  https://app.example.com/
```

`--resolve` forces `curl` to use the specified address for `host:port` while still sending the correct Host/SNI and verifying the certificate hostname. This isolates the impact of DNS in a test; by itself it cannot prove the DNS record is the cause.

### 5.2. On Windows (PowerShell)

```powershell
# Check interfaces, DNS, and default gateway
Get-NetIPConfiguration

# Inspect the DNS answer
Resolve-DnsName app.example.com

# Check TCP connectivity to the service port
Test-NetConnection app.example.com -Port 443

# Hints on the IP path; unresponsive hops can happen
tracert app.example.com

# HTTPS test if the Windows version includes curl.exe
curl.exe -v --connect-timeout 3 --max-time 10 https://app.example.com/
```

If an enterprise proxy is in use, determine whether the tool goes through the proxy; browsers and CLI commands may use different paths. With a VPN, record the VPN state and inspect routes to the destination IP, rather than just looking at the "Connected" icon.

### 5.3. Which Tool Proves What?

| Tool | Answers Well | Insufficient to Conclude |
|---|---|---|
| `ip`, `Get-NetIPConfiguration` | What IP, gateway, DNS, and routes does the host have? | Whether actual connectivity to the service succeeds |
| `dig`, `Resolve-DnsName` | What does the resolver reply for this name? | Whether TCP/TLS/HTTP to that IP works |
| `ping` | Is there an ICMP Echo reply and what is the observed RTT? | Whether TCP 443 service is alive; no ICMP reply does not mean the host is dead |
| `traceroute`, `tracert` | At which hops do routers respond to path probes? | Whether a silent hop is the failure point; whether the return path matches the forward path |
| `nc`, `Test-NetConnection` | Can TCP be established to the specified port? | Whether TLS, application access, or data is valid |
| `curl -v` | What messages and status do resolution, connection, TLS, and HTTP produce? | Whether the backend behind the proxy is fully working |
| `tcpdump` / Wireshark | What outgoing/incoming packets, retransmissions, RSTs, and handshakes are observed on the interface? | What the network certainly did at unobserved hops |
| Firewall / proxy / server logs | Which accept/deny, upstream error, or request ID did the component record? | The entire end-to-end path, if logs from other components are missing |

Once the traffic to observe is identified and proper authorization is held, you can capture packets briefly, limiting filters and storage scope. For example, for a specific destination host:

```bash
# Run on an interface and host authorized to observe the relevant traffic.
# Replace 203.0.113.10 with the actual IP; Ctrl+C to stop.
sudo tcpdump -ni any 'host 203.0.113.10 and tcp port 443'
```

If only repeated SYNs are seen without a SYN-ACK at **this measurement point**, that is evidence the handshake did not complete here; check at the destination or intermediate devices to see where packets drop. If an RST is seen, determine who sent the RST. TLS encrypts application content, so normal packet captures cannot by themselves show encrypted HTTP payloads. Packet data and logs may contain personal IPs, tokens, or sensitive information; restrict access and redact sensitive data before sharing.

## 6. Practical Scenarios

### Scenario A — "Cannot access by name, yet the service still works"

**Symptom:** Machine A reports `Could not resolve host: app.example.com`; machine B in the same environment resolves it and opens HTTPS successfully.

1. From machine A, check the resolver configuration and run `Resolve-DnsName` or `dig`; record the exact error type (e.g., timeout or NXDOMAIN).
2. From machine B, record the returned A/AAAA addresses and active resolver. Compare DNS configuration, VPN, search domains, cache, and timing.
3. If a valid IP is obtained from a trusted source, test `curl --resolve` from machine A to preserve hostname/TLS and verify the connection path, only when that IP truly belongs to the service under test.
4. If the test with the correct IP succeeds while the DNS query still fails, raise priority on investigating the resolver, resolution config, or cache. If the test with the IP also fails, a connectivity or application issue also exists.

**Appropriate conclusion:** there is evidence name resolution on machine A is not working as expected; it is not enough to single out a broken DNS server without distinguishing misconfiguration, DNS zones, VPN, or network policy.

### Scenario B — "DNS is right, but port 443 times out"

**Symptom:** `api.example.com` returns the expected IP; testing TCP 443 from VLAN 20 times out, while from VLAN 30 it succeeds.

1. Confirm both machines are using the same destination IP, port, timing, and equivalent proxy/VPN path.
2. Compare routes, gateway, and ACL/firewall by source VLAN 20 vs. VLAN 30; check whether the server only allows certain source ranges.
3. Read firewall flow logs or capture packets at both ends at test time: does SYN leave the source host, reach the destination, and receive a SYN-ACK?
4. Only if there is a deny record matching source, destination, and port should it be treated as direct evidence of a blocking policy. Without logs or captures, keep multiple hypotheses open, such as asymmetric routing, packet filtering, NAT, or the server not listening on the port for the path under inspection.

**Lesson:** DNS success does not guarantee TCP connectivity; a timeout alone does not pinpoint which device dropped packets.

### Scenario C — "Website opens, but API returns HTTP 502"

**Symptom:** The home page returns 200, yet `GET /api/orders` returns 502. `curl -v` shows TCP and TLS connections to the proxy complete.

1. Record the HTTP code, timestamp, URL/path, and request ID if provided by the response; do not include tokens or cookies in the report.
2. Identify which proxy/load balancer generated the 502 via config and logs; do not assume every 502 comes from the same layer.
3. From the proxy environment, check upstream internal DNS, backend port, health check status, network connectivity to the backend, and application logs.
4. Correlate 502 errors with deployment events, backend restarts, overload, or dependency failures. After fixing the right cause, re-test `/api/orders` and related paths.

**Lesson:** users can connect successfully to the proxy while the flow from proxy to backend fails; this is still an end-to-end troubleshooting case requiring network and application coordination.

### Scenario D — "Application is intermittently slow"

**Symptom:** Users report page loads taking 5–10 seconds during peak hours; occasionally operations feel normal.

1. Measure multiple runs with `curl -w` from the same source, separating DNS, TCP, TLS, first byte, and total times; record the timestamp of each run.
2. Compare with another location and server metrics: CPU, queues, connection counts, request processing time, error rate.
3. If TCP connect increases and retransmissions/packet loss appear on that exact path, investigate network quality, congestion, shaping, or intermediate devices.
4. If connect is fast while `time_starttransfer` spikes, investigate proxy, backend, database queries, and dependencies; do not immediately blame the network.
5. Also check IPv4/IPv6, Wi-Fi vs. Ethernet, or VPN when signs indicate different paths produce different results.

**Lesson:** "slow" is a symptom that must be broken down into connection latency, processing latency, and data transfer rate. A fast `ping` does not prove the application is fast.

## 7. Common Mistakes

- **Fix first, measure later:** changing DNS, turning off firewalls, or mass-restarting obscures causes and introduces new risks. Record evidence and scope before changing config.
- **Treating ping as a full-service test:** ICMP may be rate-limited or blocked while HTTPS runs fine. Test the actual protocol and port.
- **Concluding from a single result:** one traceroute, one curl, or one HTTP 5xx is insufficient to name the culprit. Combine evidence from source, path, and destination.
- **Ignoring IPv6 and proxies:** AAAA resolution, auto-proxies, or VPN split tunneling can cause two tools on the same host to take two different paths.
- **Ignoring time differences:** DNS cache, load balancing, peak-hour overload, and session-based policies can make an error non-reproducible immediately.
- **Disabling security to "clear the error":** `curl -k` or skipping certificate verification may help observe behavior in authorized tests, but it is not a fix for TLS errors. You must find why certificate verification failed.
- **Reading logs without context:** a "connection reset" line needs source, destination, request ID, timestamp, and connection direction; avoid blaming the wrong component.

## 8. Incident Recording and Handover Template

A short, reproducible report should contain:

```text
Symptom           : HTTPS /api/orders returns 502, about 7/10 requests
Started           : 2026-12-08 09:05 ICT (UTC+07:00)
Scope             : Users in office A; office B not yet reported
Source            : Test host in VLAN 20 (record internal IP in ticket system)
Destination       : app.example.com:443, path /api/orders
Evidence          : DNS returns expected IP; TCP and TLS complete;
                    proxy returns HTTP 502; request ID recorded
Control           : /health returns 200; from network B /api/orders returns 200
Hypothesis        : Upstream error along office A's path/backend group
Next to check     : Proxy logs by request ID, backend status, and related routes
After change      : Repeat the same test, record error rate and response time
```

The values above are **hypothetical examples only**, not real incident data. For live systems, store raw output in a managed location, synchronize timestamps, and strip passwords, tokens, cookies, and unnecessary info before sharing.

## 9. Self-Check Knowledge Questions

1. A service returns HTTP 503. What have you proven about the path from client to the component returning 503? Which layers still need investigation?
2. DNS returns the right IP, but `Test-NetConnection -Port 443` fails. Why can you not conclude yet that the firewall is the cause?
3. A machine connects to VPN successfully but cannot reach an internal subnet. What information would you cross-check regarding IP addresses, routes, split tunneling, DNS, and ACLs?
4. If `curl` reports a certificate verification error, why is re-testing with `curl -k` not a fix?

**Hints:** (1) an HTTP response was received from an HTTP component, yet the backend may still be failing; (2) listener, route, return path, and filtering devices may all be involved; (3) cross-check routes to the destination IP, DNS, and policies for VPN traffic at both ends; (4) disabling verification only hides the security error—check the certificate chain, hostname, system time, and TLS configuration.

Good network diagnostic thinking starts by clearly describing **who experiences the error, how far it gets, at which layer, when, and what evidence shows it**. By checking sequentially from DNS/IP/routing to TCP/TLS/HTTP and application dependencies, responders can narrow the root cause scope before changing the system and verify the incident is truly resolved.
