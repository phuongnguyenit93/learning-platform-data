# Isolating Authentication, Address Assignment, and Captive Portal Failures

## Purpose and Context

A user reporting "connected to Wi-Fi but cannot access the network" does not tell you where the fault lies. The machine might only **see the SSID name**, have **associated with an access point (AP)** yet failed the security handshake, authenticated successfully yet **not received an IP address**, or obtained IP and DNS yet still sit inside a **guest network awaiting a captive portal**. Even seeing a login page appear does not prove the device was granted access after logging in.

This lesson belongs to the **Wi-Fi Connectivity** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to practice a workflow for identifying symptoms and impact scope, and using logs, packets, and IP/DNS/TCP/TLS/HTTP checks to find the exact failure boundary before changing configurations.

After completing this lesson, you can:

- Distinguish **SSID discovery, association, security authentication, data-access authorization, IP assignment, and captive portal login**.
- Isolate WPA2/WPA3-Personal, 802.1X/EAP with RADIUS, DHCP/VLAN, and guest portal issues based on concrete error messages.
- Collect evidence on Windows, Linux, AP/controller, RADIUS, DHCP, and firewalls without confusing "Wi-Fi connected" with "Internet connected."
- Design controlled tests across two devices, accounts, SSIDs, APs, VLANs, and network zones while keeping each changed variable explicit.
- Write bounded conclusions separating observed facts from hypotheses needing further verification.

> **Principle:** Never start by changing passwords, disabling WPA, disabling certificate verification, moving all clients to another VLAN, or bypassing the captive portal for all traffic. First determine which step the connection session stopped at and where that evidence comes from.

## 1. The Wi-Fi Connection Chain: Which Step Succeeded?

A typical enterprise or guest network flow can be pictured as follows:

~~~text
Device                AP / Controller               AAA/DHCP/Portal
   |                         |                             |
   |  Discover SSID/BSSID    |                             |
   |<----------------------->|                             |
   |  802.11 authentication  |                             |
   |  and association        |                             |
   |<----------------------->|                             |
   |                         |                             |
   |  WPA2 4-way handshake   |  (Personal/PSK)             |
   |  or SAE + 4-way         |  (WPA3-Personal)            |
   |  or EAP/802.1X          |-------- RADIUS ----------->| (Enterprise)
   |<----------------------->|<-------- result ------------|
   |                         |                             |
   |  Data port opened       |                             |
   |  DHCP Discover/Request  |---- VLAN/relay/DHCP ------->|
   |<------ Offer/ACK -------|<--------- DHCP -------------|
   |                         |                             |
   |  IP + route + DNS       |                             |
   |  HTTP probe, DNS        |------ firewall/portal ----->|
   |<----- redirect/portal status if restricted -----------|
   |  Portal authentication  |------ portal/backend ------>|
   |<----- access granted or pending/invalid status -------|
   |                         |                             |
   |  DNS → TCP/QUIC → TLS → HTTP/application              |
   |<----------------------------------------------------->|
~~~

This diagram shows **logical order**, not that every network uses every component. A WPA-Personal network does not necessarily have RADIUS; an enterprise network does not necessarily use a captive portal; an AP may integrate DHCP or routing. IPv6 networks also involve Router Advertisement (RA), SLAAC, DHCPv6, or combinations thereof, not only the DHCPv4 flow.

**A common point of confusion:** in IEEE 802.11, Open System *authentication* frames may appear before *association*. That does not mean the user authenticated with an enterprise account. With WPA2-Enterprise, 802.1X/EAP typically runs **after association** and before the normal data port is authorized; with WPA3-Personal, SAE handles authentication and key setup continues via the security handshake. OS UI stage names often simplify or merge multiple steps.

### Three Questions to Answer in Order

1. **Was the device accepted by the AP and did Wi-Fi security complete?** Identify SSID, BSSID, association state, security type, and disconnect reasons.
2. **Once permitted to pass data, does the device have a valid network config?** Identify VLAN/role, DHCP or IPv6 mechanism, IP/prefix, gateway, DNS, and routes.
3. **Is any portal/ACL policy restricting access?** Identify whether the client is pending login, logged in, or denied; test DNS, HTTP, TLS, and the application target.

Do not jump straight to testing public DNS if the machine has not yet passed EAP or been assigned an IP.

## 2. Symptom Differentiation Matrix

| What does the user see? | Missing evidence | Priority investigation direction |
| --- | --- | --- |
| Does not see SSID | BSSID/AP presence, band, channel, SSID config, coverage | RF, AP SSID broadcast, band compatibility, AP config or broadcast policy |
| Sees SSID, fails to associate | 802.11 status/reason code, radio, AP client events | AP admission, client count, PMF policy, security compatibility, RF/roaming |
| Wrong password on Personal network | Handshake state, WPA2/WPA3 mode, key configuration | PSK/SAE, passphrase, security mode, device policy |
| Enterprise network reports auth error | EAP phase, certificate, RADIUS Access-Accept/Reject/timeout | Identity/EAP, PKI, RADIUS, policy, clock, and trusted CA |
| Shows connected but IP is `169.254.x.x` or no suitable IP | Actual VLAN/role, DHCP Discover–Offer–Request–ACK | DHCP, relay, trunk, scope, DAI/ACL, post-auth data port |
| Has IP/gateway but no valid DNS resolution | DHCP DNS option/IPv6 RDNSS, resolver, DNS reply | Resolver, DNS policy, portal blocking DNS, guest network |
| Has IP, websites redirect to splash page | Portal state, redirect URL, portal auth source | Captive portal and guest policy, timeout/session, pre-auth allowlist |
| Portal fails to open or shows blank page | HTTP probe, DNS/route, portal reachability, cookies/JS | Portal, DNS, walled garden, redirect, TLS/HSTS, scripts, backend |
| Portal says login succeeded yet traffic stays blocked | Session ID/client ID, role/VLAN, firewall/CoA, accounting | Session sync, gateway enforcement, timeout, MAC change, account policy |
| One device fails, many on same AP work | Client logs, software, certs, private MAC, radio | Specific machine/identity/driver/certificate |
| All devices on one AP fail, adjacent AP works | AP uplink, VLAN tagging, controller events, DHCP relay | AP→switch path, AP/group/site config, tunnel, uplink port |
| Multiple APs/sites fail on the same Enterprise SSID | RADIUS, PKI, policy, controller, shared DHCP | Shared component, release/config change, AAA, or backend |

**There is no single uniform error code across all platforms.** An "authentication failed" string might refer to WPA key exchange, EAP policy, or a captive portal depending on where it appears. Always record the *message source*: OS Wi-Fi, controller, RADIUS, or web page.

## 3. Isolating Radio Connection and Security Before Looking at DHCP

### 3.1. Record SSID, BSSID, and Radio Conditions

**SSID** is the network name selected by the user; **BSSID** is the identifier of the specific BSS/AP radio serving the session. Multiple APs can broadcast the same SSID; testing the same SSID in a different location may actually change BSSID, channel, RF, controller path, and even VLAN/role.

Details to record:

- SSID, BSSID, band/channel, signal/RSSI, security mode, and AP/site.
- Error start time and last known-good connection time; did it fail on new connection or during roaming?
- Number of affected devices on the same BSSID, same SSID, or same account group.
- Association/disassociation, deauthentication, EAP, handshake events, reason/status codes, and AP/controller logs.
- Whether the client uses WPA2-Personal, WPA3-Personal, or WPA2/WPA3-Enterprise; does the device support required PMF or EAP methods?

Weak RSSI, interference, high channel density, or constant roaming can cause handshakes to fail due to dropped frames, yet **a single RSSI reading does not determine root cause**. When measuring RF, record channel utilization, retransmissions, signal/noise, and roam count at the time of failure; avoid changing channels or raising power by guesswork.

### 3.2. Personal: PSK and WPA3-SAE

With WPA2-Personal, the device uses a shared key and completes a 4-way handshake to derive session keys. With WPA3-Personal, SAE provides password-based authentication followed by the appropriate key establishment. Connections can fail if the password is wrong, security modes are incompatible, PMF is required without client support, or errors arise during the handshake.

Control tests should hold **the same SSID, same AP/BSSID, and same time** if possible, varying one authorized device or profile setting. One working machine while another fails is not enough to conclude "the network password changed." Updating saved device profiles or firmware should follow handshake logs and operational policy.

### 3.3. Enterprise: 802.1X/EAP/RADIUS

In WPA2/WPA3-Enterprise networks, the device is the **supplicant**, the AP/controller is typically the **authenticator**, and RADIUS is the **authentication server**. Depending on the EAP method, exchanges may use client/machine certificates, server certificates, and user or device identities. RADIUS may return **Access-Accept**, **Access-Reject**, or time out; vendor-specific attributes may specify VLAN/role.

| Observed sign | Priority question | Verification source |
| --- | --- | --- |
| Client rejects authentication server certificate | Are CA, SAN/hostname, system clock, and EAP config valid? | Supplicant logs, PKI, EAP policy |
| EAP-TLS fails sending client certificate | Does the cert/key exist, is it unexpired, valid EKU/policy, and accessible? | Certificate store, supplicant logs, RADIUS/EAP server |
| RADIUS Access-Reject | Which policy rejected it, and which identity/group matched? | RADIUS/NPS/AAA logs matching client and error timestamp |
| RADIUS timeout | Can AP/controller reach the server, or is it filtered/overloaded? | Controller logs, RADIUS server, network path, and timing |
| Access-Accept yet client still passes no data | Did 4-way handshake, VLAN/role/dACL, and AP uplink work? | Client state, controller, switch trunk, DHCP |
| Only account or device group A fails | Policy/role, certificate, session, or dynamic VLAN attribute? | AAA logs and inventory, compared with working group B |

**Access-Accept does not equal Internet access.** It generally means RADIUS accepted one authentication attempt per policy; the session still needs to finish security keying, obtain VLAN/role config, and be served by DHCP/routing/DNS. Some RADIUS setups use UDP 1812 for authentication and UDP 1813 for accounting, though actual ports/transports and architectures vary; never treat an "open UDP port" test as proof that EAP exchanges complete.

When authenticating with certificates, **never disable RADIUS server validation or accept untrusted certificates just to test connectivity**. Doing so breaks security assumptions and produces results unusable for diagnosing the real cause.

## 4. After Authentication: Detecting Address Assignment and VLAN Failures

For IPv4 using DHCP, the common sequence is:

~~~text
Client                   AP/switch/relay                    DHCP server
  | DHCPDISCOVER (broadcast) |                                  |
  |------------------------->|---------- forwarded ----------->|
  |                          |<----------- DHCPOFFER -----------|
  |<------ DHCPOFFER --------|                                  |
  | DHCPREQUEST              |                                  |
  |------------------------->|------------ REQUEST ------------>|
  |                          |<------------- DHCPACK -----------|
  |<-------- DHCPACK --------|                                  |
  |                          |                                  |
  | Configure IP/prefix, gateway, DNS, lease, and routing table|
~~~

This is the DORA model for a new lease; **lease renewal** can use a different flow, including unicast DHCPREQUEST and DHCPACK. Do not conclude "Discover packets are lost" if you are observing a renewal. APs may bridge or tunnel traffic to a controller, and a DHCP relay may sit on an L3 gateway.

### 4.1. Recognizing That Having an IP Is Not Enough

On a client, verify:

- Does the received IPv4 belong to the **expected subnet for the SSID/role/VLAN**?
- Are the prefix/subnet mask, default gateway, DNS servers, and lease duration appropriate?
- Without valid IPv4, a **`169.254.0.0/16` link-local** address may appear via self-assignment; on enterprise networks expecting DHCP, this signals the expected configuration was not received.
- Having an IPv6 link-local `fe80::/10` address is normal and **does not** prove IPv6 Internet reachability. Inspect RA, prefix, default route, and IPv6 DNS.
- A client may hold an **old lease** yet fail to reach the gateway due to a VLAN switch, out-of-sync session role, or ARP/NDP; inspect routing/neighbor tables and test the exact next hop.

| Observed case | Possible hypothesis | Discriminating measurement |
| --- | --- | --- |
| No DHCPDISCOVER on AP→VLAN path though client claims sent | Client data plane not yet open, AP bridge/tunnel, VLAN, wrong filter/capture point | Client 802.1X state, AP forwarding, two-ended capture |
| Discover seen but no Offer at VLAN/server | Relay or DHCP server not receiving/processing, pool exhausted, ACL/route | DHCP server logs, relay config, scope monitoring, capture |
| Server sends Offer but client never sees it | Return path, VLAN/trunk, DHCP snooping/policy, AP tunnel | Time-aligned capture at server/relay/AP/client |
| Client sees Offer but no ACK | Request didn't reach server, DHCPNAK, policy, or conflict | DHCP transaction ID and logs by MAC/client ID |
| Receives ACK and IP but wrong subnet/gateway | Wrong scope/relay/VLAN/dynamic role or misconfiguration | Correlate AAA attributes, switch/AP VLAN mapping, DHCP options |
| Valid IP but cannot ping gateway | ARP/NDP, VLAN path, ACL, gateway, or ICMP filter | Neighbor table, ARP/NDP capture, test authorized TCP/UDP |
| Only post-roam clients lose network | VLAN/anchor changed, renew/ARP, tunnel handoff, client state | BSSID timeline, controller roam, DHCP and routes before/after |

**Lack of ICMP replies does not by itself prove the gateway is down.** A gateway may block ping while TCP/UDP flows through it work fine; check neighbors, routes, and the actual application protocol.

### 4.2. Dynamic VLAN and Role After RADIUS Success

In many enterprise systems, RADIUS policies or controllers assign a **dynamic VLAN**, **downloadable ACL (dACL)**, or role. The same SSID can place users onto different segments.

For example: RADIUS accepts two machines, placing Machine A into VLAN 120 (whose DHCP scope has free leases) and Machine B into VLAN 121 (not trunked to the gateway). Both report "authenticated," yet B gets no IP. Compare **each client's actual VLAN/role**, switch/trunk ports, relay, and DHCP logs; checking the password will not distinguish this scenario.

### 4.3. DHCP Snooping, ARP Protection, and Properly Reading Captures

Infrastructure may block Offers/ACKs from untrusted DHCP servers or rate-limit DHCP per port. ARP Inspection may block ARP for static-IP devices lacking matching bindings. Cross-check these mechanisms against switch/controller logs rather than disabling them wholesale to troubleshoot.

In Wi-Fi environments, workstations typically see data packets only after decryption, whereas capturing over-the-air management/EAPOL frames requires monitor-mode capture hardware/config and proper authorization. **Not seeing a packet in a capture at one spot** does not prove it never traversed another spot; compare multiple capture points and timestamps.

## 5. Captive Portal: An Authorization Layer After Joining Wi-Fi

A **captive portal** is a mechanism requiring users to accept terms, log in, or complete an authorization step before the network grants normal access. Portals can appear on guest networks using open SSIDs, WPA-Personal, or models with separate Wi-Fi authentication. Thus **the right Wi-Fi password and successful DHCP** may still land only in a **restricted access zone** (*walled garden*).

A typical flow:

~~~text
Client associated/authenticated and has an IP
       |
       +--> DNS queries portal name and target names
       |
       +--> HTTP to an authorized probe endpoint
       |       |
       |       +--> gateway returns redirect or login-required content
       |
       +--> Browser / Captive Network Assistant opens portal
       |
       +--> User completes login / terms acceptance
       |
       +--> Portal/backend notifies gateway/controller to update session
       |
       +--> DNS + TCP/TLS/HTTP to real services per allowed policy
~~~

Operating systems often use **connectivity probes** to detect portals. Detection methods, hostnames, and captive portal APIs vary by OS and enterprise policy, so never assume every client automatically pops up a login window. Some networks advertise captive portal info via DHCP/RA options; this does not replace measuring actual session state.

### 5.1. Do Not Force HTTPS Interception to Show a Portal Page

With HTTPS, a gateway cannot replace the valid HTTP content of a destination site while preserving browser TLS validation unless specific trust/configuration exists. Intercepting or redirecting HTTPS can trigger certificate warnings, HSTS blocks, or timeouts—especially if the user opens an HTTPS site before portal authentication.

To investigate:

1. Confirm the client has IP, gateway, DNS, and routes first.
2. Use a **non-sensitive, organization-approved HTTP test endpoint** whose expected HTTP status when online is known, to observe redirects or portal content.
3. Record response code, `Location` header, final URL, DNS source, and portal message; never enter real credentials into an unverified website.
4. Verify the portal hostname and valid TLS certificate when the portal uses HTTPS, then check the authentication API/backend and session policy.
5. After login, repeat the test on a valid HTTP/HTTPS endpoint and the exact application the user needs.

**Never disable TLS checks, bypass certificate warnings, or install unknown CAs just to make a portal work.** If the portal URL or certificate is untrusted, investigate the redirect source, DNS, proxy, and infrastructure configuration.

### 5.2. Common Scenarios After Opening a Portal

| Symptom | Question to answer |
| --- | --- |
| DNS cannot resolve even the portal hostname | Is the DNS resolver permitted in the walled garden and returning the right IP? |
| HTTP probe times out instead of redirecting | Is an ACL blocking, gateway not handling it, probe URL incompatible, or route missing? |
| Portal loads but images/scripts fail to load | Are auxiliary CDN/API hostnames included in the pre-login allowlist? |
| Portal redirect loop | Are cookies/sessions, client identifier, clock, HTTP method, proxy, policy, and callbacks synchronized? |
| Login succeeds, still captive | Did the portal backend send the result to gateway/controller? Were session/role/CoA applied? |
| Switching to randomized MAC prompts portal login again | Does infrastructure bind sessions to the old MAC or client identifier? |
| Some apps fail while browser works | Do apps use TLS pinning, custom DNS, QUIC, VPN, or lack portal interaction support? |
| Portal session vanishes after a few minutes | Session TTL, idle timeout, roaming, gateway failover, or session synchronization? |

A "logged in" status on a web page can differ from enforcement state on the gateway. Inspect the **same session/client** across the controller, captive portal service, firewall/NAT, and AAA. On networks using RADIUS Change of Authorization (CoA), inspect request logs and policy-application results, without assuming every portal architecture uses CoA.

## 6. Windows Tools: Building a Single-Connection Timeline

Run these read-only commands on the affected Windows machine. Replace interface names with real values; illustrative hostnames like `app.example.com` and documentation IPs are not real diagnostic servers.

~~~powershell
# Identify SSID, BSSID, radio/channel, association state, and security
netsh wlan show interfaces

# Saved Wi-Fi profiles (does not display secret keys)
netsh wlan show profiles

# View Wi-Fi adapter and status
Get-NetAdapter | Format-Table Name, Status, LinkSpeed, InterfaceDescription

# Received IP, gateway, DNS, DHCP
Get-NetIPConfiguration
ipconfig /all

# Identify route to gateway or target IP when a specific address is known
route print -4
route print -6

# View neighbors on appropriate interface when LAN connectivity is suspected
Get-NetNeighbor -AddressFamily IPv4

# View Windows Wi-Fi connection logs (if the log source exists)
Get-WinEvent -LogName 'Microsoft-Windows-WLAN-AutoConfig/Operational' -MaxEvents 50 |
    Select-Object TimeCreated, Id, LevelDisplayName, Message
~~~

**Layer-by-layer reading:**

- `netsh wlan show interfaces` reveals AP connection status, SSID/BSSID, and signal quality, yet does not confirm DHCP or captive portal.
- `ipconfig /all` reveals IP/gateway/DNS/DHCP used by the OS. Match the subnet against expected VLAN/role.
- If the OS logs a clear security failure before a data session exists, focus on Wi-Fi/EAP/controller logs; do not infer solely from lacking an IP.
- With valid IP and routes, test DNS, next hop, and an authorized HTTP probe, correlating with portal sessions.

Once IP is valid, test the service layer:

~~~powershell
# Test DNS using the active resolver as seen by Resolve-DnsName
Resolve-DnsName app.example.com

# Test TCP 443; does not prove TLS or HTTP
Test-NetConnection app.example.com -Port 443 -InformationLevel Detailed

# Test a valid HTTPS URL permitted in the environment
curl.exe -sS -o NUL -w 'http=%{http_code} remote=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' --connect-timeout 4 --max-time 15 https://app.example.com/health
~~~

The `/health` path applies only if the service actually provides and permits it. `http=000` means no valid HTTP code was received; inspect **stderr and exit code** to separate DNS/TCP/TLS/timeout. HTTP 302 can be a legitimate redirect or a portal depending on the **Location target** and expected test outcome.

Note that some Windows machines use **separate network detection** and browsers may use DoH/proxies. `Resolve-DnsName` succeeding does not prove the browser uses the same resolver or network path.

## 7. Linux Tools: Separating Supplicant, DHCP, and Portal

The examples below assume Linux using NetworkManager, Wi-Fi interface `wlan0`, and systemd journal. Service names, interfaces, and commands may differ by distribution or hardware.

~~~bash
# Identify connection, SSID/BSSID, signal, and security mode
nmcli device status
nmcli -f IN-USE,SSID,BSSID,CHAN,FREQ,SIGNAL,SECURITY device wifi list ifname wlan0
iw dev wlan0 link

# Address, gateway, and resolver config known to NetworkManager
nmcli -f GENERAL,IP4,IP6 device show wlan0
ip -br addr show dev wlan0
ip -4 route
ip -6 route

# If the OS uses systemd-resolved
resolvectl status
resolvectl query app.example.com

# NetworkManager messages during the incident window
journalctl -u NetworkManager --since '2026-12-08 09:00:00'
~~~

If using `wpa_supplicant`, `iwd`, or another manager, read logs from the service **actually controlling Wi-Fi** rather than assuming NetworkManager is present. Record timestamps and timezone. Reading logs may require elevated privileges.

### Observing DHCP via Capture on the Right Interface

~~~bash
# When authorized and needing to trace DHCPv4 briefly
sudo tcpdump -ni wlan0 -tttt -c 80 'udp port 67 or udp port 68'

# Observe ARP once IPv4 is present to verify gateway/next hop
sudo tcpdump -eni wlan0 -tttt -c 60 'arp'
~~~

If the client has not passed Wi-Fi authentication, DHCP traffic may **not yet be allowed through**; that is evidence to re-check supplicant/AP state, not automatic proof of a broken DHCP server. Some systems show packets only after driver decryption and do not expose full EAPOL/management frames to normal `tcpdump`. Over-the-air protocol capture requires authorized hardware/monitoring points; avoid injecting deauth frames or spoofing APs.

### Testing Captive Portal HTTP Redirects

Use only an HTTP test endpoint **controlled/approved by the organization** carrying no sensitive data:

~~~bash
# URL below is illustrative; do not assume a live service exists.
# In the lab, replace with an approved HTTP endpoint
# with a known expected status, such as HTTP 204.
curl -sS -D - -o /dev/null --connect-timeout 4 --max-time 12 \
  http://probe.example.com/generate_204
~~~

Read the HTTP status and `Location` (if present) to distinguish the expected response from a portal redirect. The example URL is not guaranteed live. **Do not use `-L` on the first test** if your goal is seeing the initial redirect step; when following redirects in a subsequent test, log the full hostname, scheme, and certificates traversed by the client.

## 8. Control Tests: Change One Variable, Read the Same Failure Point

To separate scope:

| Control test | Held constant | One changed variable | Indicative result |
| --- | --- | --- | --- |
| Machine A and B on same SSID/BSSID, same VLAN; B works | AP, SSID, location, time, app type | Device | If only A fails, focus on A's profile, NIC/driver, cert, or identity |
| Accounts X and Y on the same Enterprise device | Device, SSID, AP, time | Account | If X fails and Y works: focus on identity/policy, while still checking session/cert |
| Same device moves from AP1 to AP2 on same SSID | Device, profile, action | BSSID / AP path | If only AP1 fails, inspect AP1/controller uplink, VLAN, RF, DHCP |
| Same device on corporate SSID vs guest SSID | Device, radio, location | SSID and associated policies | Directional test; auth/VLAN/policy all changed, so read each factor before concluding |
| Authenticated machine gets DHCP in VLAN 120, not VLAN 121 | Device, SSID, auth mode | VLAN/role after AAA | Check VLAN 121 tagging, relay, scope, ACLs |
| Same client before and after captive login | AP, device/IP, test URL | Portal state | If still captive post-login, check session propagation and enforcement |

**Important limitation:** "Same SSID" does not guarantee the same VLAN, controller, subnet, or policy set. With multiple APs, know which BSSID your test point actually uses. When switching to cellular data makes a website work, many variables change at once—DNS, route, source IP, WAF/CDN, and proxy; it helps scope the issue without pointing directly to the root cause.

### Collecting Evidence in Proper Time Sequence

Sample timeline:

~~~text
09:02:11  Client sees SSID Guest-A, BSSID 02:00:00:00:AA:01
09:02:13  Association succeeds, WPA handshake succeeds
09:02:14  Client placed in role "guest-preauth", VLAN 230
09:02:15  DHCPDISCOVER from client ID X (AP monitoring zone)
09:02:16  DHCPOFFER / DHCPACK for 192.0.2.61/24, GW .1, DNS .53
09:02:18  HTTP probe receives 302 to portal.example.com
09:02:29  Portal logs login success for session X
09:02:30  Gateway still shows role "guest-preauth"
09:02:35  HTTP probe still gets 302 to portal
~~~

This is **hypothetical data**. With this sequence, there is **no evidence of WPA or DHCP failure**: both completed in the test. The clearest anomaly is **desynchronized portal login and gateway enforcement state**. Cross-check session ID, client identifier/MAC, VLAN/role, controller/gateway, and CoA/callback logs rather than changing DNS or asking the user to re-enter the Wi-Fi password.

## 9. Four Practice Scenarios with Solutions

### Scenario A — An Enterprise User Group Cannot Authenticate

**Hypothetical context:** On the same SSID `Corp-Secure`, machines use organization-configured EAP-TLS; two new devices cannot connect while older devices still access the network.

| Observation | Result |
| --- | --- |
| SSID/BSSID and signal | Both new machines see the AP with good signal; association occurs |
| Supplicant logs | EAP-TLS fails before the client is granted a data session |
| RADIUS logs | Policy rejects the client certificate due to invalid attribute/certificate chain |
| DHCP logs | No DHCP transactions from the two devices during the failure window |
| Old machine on same AP | EAP succeeds, expected VLAN assigned, receives IP |

**Assessment:** Focus on **certificates/PKI or EAP-TLS policy for the new device group**. The lack of DHCP is an expected consequence of not being authorized to pass data, not evidence of a broken DHCP server. Check EAP profile, certificate chain, EKU, device clock, enrollment, and RADIUS policy; never disable certificate checks just to "make it work."

### Scenario B — Authentication Succeeds Yet No IPv4 on One AP

**Hypothetical context:** Users on the 3rd floor connect to `Corp-Secure`, the controller logs Access-Accept, and clients are assigned VLAN 120, yet they only get link-local IPv4. The 2nd floor works fine with the same SSID/accounts.

**Additional evidence:** The 3rd-floor AP's uplink trunk is missing VLAN 120; captures at the AP show DHCPDISCOVER, while the relay on the VLAN 120 gateway sees nothing. The DHCP server has an active scope with available leases.

**Assessment:** The fault lies on the **data/VLAN path from the 3rd-floor AP to the gateway/relay**, not passwords or RADIUS. Confirm mapping, trunk allowed VLANs, tunnel/controller path, and switch logs; coordinate a config fix via change management. Afterward, verify DORA/lease, gateway, DNS, and application access to the same endpoint.

### Scenario C — Portal Appears Yet Redirects Persist After Login

**Hypothetical context:** A guest joins `Guest`, receives valid IPv4 and DNS, and an HTTP test redirects to the portal. The portal logs login success, yet subsequent HTTP tests keep redirecting; another machine on the same AP/SSID works after logging in.

**Additional evidence:** The portal session bound to the old MAC; the device is using private/randomized MAC addressing that changed upon reconnecting. The gateway keeps the current client in the preauth role.

**Assessment:** Suspect **session binding / client identification and permission sync between portal and gateway**. Inspect timestamps, client ID, MAC/BSSID, accounting/CoA, and applied roles. Do not disable captive portal globally or turn off random MACs on all devices without verifying policy and impact; resolve according to the system's client-identification mechanism.

### Scenario D — Wi-Fi Connected, DNS Good, HTTPS Still Fails

**Hypothetical context:** A device completes association and WPA, gets IPv4/gateway, and resolves `app.example.com` accurately; `curl` to the service reports a TLS certificate name mismatch. Another machine on the same VLAN gets a valid HTTPS response.

**Assessment:** There is no evidence of Wi-Fi authentication or DHCP failure in this test. Inspect **URL/SNI, proxy/inspection, captive state, and the certificate at the connected endpoint**; check actual resolved IP, URL hostname, and CA chain. If the machine has not cleared a portal, improper HTTPS blocking can cause TLS errors; never use `--insecure` and declare the app healthy.

## 10. Brief Layer-by-Layer Diagnostic Flowchart

~~~text
User cannot access network over Wi-Fi
   |
   +-- Cannot see SSID / cannot associate?
   |      -> RF, BSSID/AP, channel, supported security, AP admission
   |
   +-- Associated, security fails?
   |      -> WPA/SAE/PMF or 802.1X/EAP/RADIUS/certificate
   |
   +-- Authenticated but lacks valid IP/route?
   |      -> data role/VLAN -> DHCP/relay/scope/ACL;
   |         if IPv6, check RA/SLAAC/DHCPv6
   |
   +-- Has IP + gateway, DNS fails?
   |      -> resolver, DHCP DNS option, policy, VPN/proxy
   |
   +-- DNS works but HTTP probe shows captive?
   |      -> portal/walled garden/session/gateway enforcement
   |
   +-- Portal cleared yet application still fails?
          -> TCP/QUIC, TLS/SNI, HTTP status, API, WAF,
             routing/NAT, and application logs
~~~

This chart does not require running every command. If you already have a clear EAP failure log, start at RADIUS/supplicant; if IP/TCP/TLS succeed and the server returns HTTP 503 on the exact request, move immediately to service and proxy checks. Always verify the **exact operation failing for the user**.

## 11. Recording Evidence and Handing Off Incidents

~~~text
Time, timezone, and impact scope: ...
Device/OS, driver version (if relevant): ...
SSID / BSSID / AP / location / radio band & channel: ...
Security mode: Personal/SAE or Enterprise/EAP: ...
Association state / reason-status code / roaming: ...
EAP/4-way handshake result (if any) and timestamps: ...
RADIUS transaction/policy/result (redact sensitive identities): ...
Client role/dynamic VLAN per controller: ...
DHCP: Discover/Offer/Request/ACK or renew, transaction ID: ...
Actual IP/prefix/gateway/DNS/IPv6 RA/routes: ...
ARP/NDP to next hop, DNS results: ...
Captive portal status: preauth/authenticated/expired/unknown
HTTP probe: expected status, actual status, Location if redirected: ...
TCP/TLS/HTTP of target application to verify: ...
Good control point: ...
Confirmed observations: ...
Hypotheses and open possibilities: ...
Next discriminating test, owning team: ...
~~~

Never attach Wi-Fi passwords, PSKs, private keys, tokens, cookies, OTP codes, credentials, or payloads containing personal data to tickets. MACs, IP addresses, and RADIUS identities can also be identifying; share strictly on a need-to-know basis under data protection policies. When inspecting packet captures or sensitive logs, choose authorized collection points, limit duration, filter data, and restrict access.

## 12. Self-Check Questions

**Question 1.** A user sees the SSID and `Connected` status, yet has IPv4 `169.254.14.8` on a network requiring DHCP. Can you conclude the network is working?

**Answer:** Not yet. Verify completed association/security, VLAN/role, and DHCP Discover–Offer–Request–ACK. Link-local IPv4 shows the expected IPv4 config was not present at measurement time, without pinpointing the DHCP server as the sole cause.

**Question 2.** RADIUS logs Access-Accept yet the client has no IP. What is confirmed, and what is not?

**Answer:** AAA accepted an authentication attempt per policy; it is not confirmed that the security handshake completed, the data session opened, the dynamic VLAN is right, or DHCP works. Inspect controller client state, VLAN/role, and DHCP logs.

**Question 3.** A client joins Guest and HTTPS websites warn about certificates before showing a portal. Should TLS verification be disabled?

**Answer:** No. Check IP/DNS and hit an authorized HTTP probe to observe the captive portal; verify the portal URL and certificate. HTTPS/HSTS traffic cannot have content altered arbitrarily while keeping valid TLS.

**Question 4.** Two machines share an SSID, yet one is in VLAN 120 and the other in VLAN 121. Can this be treated as a same-network comparison?

**Answer:** No. The same SSID can yield different dynamic VLANs/roles. Record each machine's VLAN, AP, gateway, DHCP scope, and policy when comparing results.

**Question 5.** RADIUS timeouts appear simultaneously across multiple APs while some clients report wrong password. What is the most useful step?

**Answer:** Check controller–RADIUS reachability, service status, and request/timeout logs over time; do not assume users typed wrong passwords when the AAA server is unresponsive.

**Question 6.** Portal logs login success, yet the gateway remains `preauth` and the client keeps getting redirected. What should responders measure?

**Answer:** Compare session/client identifier, MAC, role/VLAN, clock, portal callback/CoA logs, and enforcement state; verify whether the login result reached and was applied on the gateway.

**Question 7.** DNS and TCP 443 from the client both work, yet the application returns HTTP 503. What does this say about Wi-Fi?

**Answer:** At least the Wi-Fi/IP/DNS path and TCP connection for that test worked up to the request handler. Do not blame Wi-Fi authentication or DHCP for a 503 without extra evidence; shift to inspecting proxy/backend and request IDs while documenting scope.

**Closing practice:** On an authorized test SSID, capture one failing session and one succeeding session. For each, build a timeline of **SSID/BSSID → association → WPA/EAP → VLAN/role → IPv4/IPv6 → DNS → portal → TCP/TLS/HTTP**. Pick the first point where the two timelines diverge, state two competing hypotheses, and propose one non-disruptive discriminating test for production. The conclusion must explicitly state **what is verified, what is unverified, and the supporting log or packet sources**.
