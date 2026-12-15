# Verifying No Remaining Network-Based Persistence

**Verifying no remaining network-based persistence** is the evidence-backed process of confirming that after isolating, investigating, eradicating, and recovering a compromised system, **the mechanisms enabling an unauthorized actor to maintain access or re-establish connections over the network have been effectively removed or disabled**. Verification must span **where persistence resides**, **still-valid identities and access paths**, **network control flows**, **infrastructure configurations**, and **monitoring results across an appropriate observation window**.

This topic belongs to the **Network Incident Response** chapter of the **SECURITY_NETWORK_SECURITY** module. Knowledge of **network segmentation, firewalls, VPNs, IDS/IPS, DNS security, cloud networking, Kubernetes, TLS/mTLS, packet capture, and telemetry** is applied to judge whether a system is truly safe to return to service or still holds a path back for an intruder.

A device emitting zero alerts for a few minutes **does not prove persistence is gone**. A beacon may fire on a schedule; an exposed VPN account may simply not have logged back in yet; a cloud role or firewall allow rule remains active even with zero current traffic. Conversely, an outbound connection seen post-remediation **does not automatically mean the attacker is still present**, as it could be legitimate business traffic, a security agent, cached DNS, or a lingering socket/session. Always **combine configuration evidence, identity checks, host/network telemetry, behavioral signals, and authorized test results**.

> **Scope and safety:** this guide covers investigation, verification, and defense strictly on **systems you are authorized to administer**—never how to build or hide persistence. All domains, IPs, traces, accounts, and scenarios are **simulated**. Never actively connect to suspected attacker infrastructure, deploy implants, or access unauthorized systems. Tests use sandboxes/synthetic events; production changes require Incident Commander oversight, change approval, and evidence preservation.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the differences between **persistence, command-and-control (C2), re-entry, credential reuse, lateral movement, and legitimate network connections**.
2. Map **attack-path hypotheses** and trust boundaries across endpoints/servers, IAM, VPN, remote management, cloud control planes, Kubernetes, DNS/firewalls/proxies, and external destinations.
3. Enumerate **network-impacting persistence mechanisms** including remote-access services, scheduled tasks/service startups, unauthorized accounts/keys, VPN/certificate trusts, cloud IAM roles, access routes, DNS edits, and network-device configs.
4. Distinguish an **indicator of compromise (IOC)**, **persistence-enabling conditions**, **evidence the mechanism was removed**, and **evidence of sustained inactivity over time**.
5. Collect and correlate **EDR/host audits, process–socket bindings, DNS, proxies, firewall/NAT, VPN/identity, IDS/IPS, PCAPs, cloud/Kubernetes audits, and app logs**.
6. Build an **observability inventory and blind-spot register** across endpoints, network segments, time windows, IPv4/IPv6, encrypted/proxied paths, regions, and failover paths.
7. Define verification criteria confirming **no inbound, outbound, remote access, delegated identity, or self-healing paths remain** post-incident.
8. Evaluate **residual risk** and confidence when absolute proof of zero persistence is unattainable.
9. Design **safe negative tests**, synthetic beacons, rule/identity checks, observation durations, canaries, and rollback/restore validation.
10. Execute a **triage → scope → containment → eradication → recovery → verification → sign-off → enhanced monitoring** runbook.
11. Decide between **rebuild/reimage, credential rotation, revocation, re-enrollment, and continued isolation** based on host trustworthiness and evidence.
12. Write incident closure reports detailing **sufficient evidence, missing sources, unexcluded hypotheses, owners, and follow-up dates**.

## 2. Foundational Concepts: What Is Network-Based Persistence?

### 2.1. Persistence Is the Capability to Retain or Re-Establish Access

In security investigations, **persistence** is any mechanism an intruder can use to retain or restore presence/access even if a connection closes, a process terminates, or the host reboots. Not all persistence produces continuous traffic. For instance:

- An autostart service after reboot may initiate scheduled **outbound connections**.
- An unauthorized SSH/VPN account or key allows **inbound re-login** without regular beaconing.
- A surviving cloud IAM rule or trusted federation enables **re-issuing sessions** later.
- An unapproved reverse-proxy, firewall, or NAT rule preserves **network reachability** to a sensitive backend.
- A tampered workload template or automation controller **recreates a Pod/agent** after an infected Pod is deleted.

These are distinct techniques: some are **code-execution mechanisms**, some are **persistent access conditions**, and others create **exploitable network paths**. Identify the actual mechanism and scope rather than labeling everything "C2 beacon."

### 2.2. Persistence Does Not Equal C2

| Concept | Brief Definition | Typical Observation | Sound Conclusion |
| --- | --- | --- | --- |
| **Persistence** | Mechanism retaining/re-establishing access | Autostart service, unrevoked cloud key | Inspect underlying mechanism and permissions |
| **C2** | Control exchange with external infrastructure | Repeated outbound connections to suspect destination | May be control traffic; verify originating process/source |
| **Beaconing** | Periodic or jittered traffic | Repeated DNS/HTTPS requests following timing pattern | Signal to investigate, not standalone proof |
| **Lateral movement** | Pivoting across internal hosts/resources | Remote admin traffic from host A to host B | Inspect principal, scope, and authorization |
| **Re-entry** | Re-entering from outside | VPN/SSH login post-remediation | Possible surviving credential or access path |
| **Residual session** | Leftover pre-existing session | Unexpired TCP/VPN/identity session | Verify timeout and forced kill semantics |
| **Benign periodic job** | Expected scheduled work | Monitoring, updates, backups | Never label C2 solely due to periodicity |

**Zero observed beacons** does not rule out VPN credential re-entry; likewise, **a lingering SSH key** does not prove the attacker actively used it. Always separate **capability**, **observed usage**, and **attribution**.

### 2.3. How Far Can "No Remaining Persistence" Be Confirmed?

Absolute absence of all unknown techniques cannot be proven mathematically. What *can* be confirmed is:

1. **Known/credible persistence hypotheses** are enumerated from case evidence and threat modeling.
2. **Identified mechanisms** have been removed or disabled with independent configuration readback.
3. Implicated **credentials, keys, sessions, remote access paths, and delegated grants** are revoked, rotated, and bounded.
4. Compromised hosts or workloads are **restored from trusted sources** whenever integrity cannot be assured.
5. Inspected **inbound, outbound, and control-plane paths** deny unauthorized re-entry.
6. **Telemetry coverage** adequately spans the selected window with zero recurrences inside monitored bounds.
7. Residual risks are **logged, formally accepted by authority, or scheduled for follow-up**.

Write **"no evidence of known persistence within scope and observation window X,"** never **"system 100% clean, re-infection impossible."**

### 2.4. Timeline of a Typical Case

~~~mermaid
flowchart LR
  A["Detection\nsuspicious network activity"] --> B["Containment\nrestrict access and preserve evidence"]
  B --> C["Scope analysis\nhosts, identities, routes"]
  C --> D["Eradication\nremove mechanisms/revoke access"]
  D --> E["Recovery\nrebuild, restore and harden"]
  E --> F["Verification\nconfig + identity + data plane"]
  F --> G["Enhanced monitoring\ncoverage and recurrence checks"]
  G --> H{"Evidence sufficient?"}
  H -- "No" --> C
  H -- "Yes, with residual risk" --> I["Authorized sign-off\nand scheduled follow-up"]
~~~

**Containment** can make traffic disappear while the persistence mechanism remains intact on disk or in the control plane. Always verify **eradication and re-entry removal** before returning assets to production.

## 3. Mapping Persistence Surfaces Affecting the Network

### 3.1. Endpoints and Servers

| Category | Mechanisms / Conditions to Inspect | Defensive Evidence |
| --- | --- | --- |
| **Startup / service** | Services/daemons, startup entries, scheduled tasks, agent launches | Host inventory, EDR timeline, startup config readback |
| **Network listener** | Remote admin, unknown services, unexpected port bindings | Process–socket mappings, listen address/interface, owner |
| **Remote identity** | Local/domain accounts, SSH authorized keys, RDP/remote management ACLs | User/group/key inventories, identity logins, access policy |
| **Outbound process** | Processes opening repeated/unusual HTTPS/DNS/TCP/UDP connections | EDR process lineage, DNS/proxy/flow correlation |
| **Dependency persistence** | Update scripts, plugins, service hooks, management agents | Package/config integrity, service templates, trusted baseline |
| **Credentials** | Still-usable tokens, passwords, certificates | IAM/secret stores, revocation and auth audits |
| **Trusted persistence** | Compromised admin/automation tools pushing tainted configs back | Signed deploys, PAM, and change-event audits |

Not every **listening socket** is malicious—compare against baselines and owners. Conversely, malware may **never listen**, opening strictly outbound connections or waiting on triggers, so port scans alone miss outbound persistence.

### 3.2. Identity / VPN and Remote Access Paths

- Active or unauthorized **VPN accounts, tokens, and certificates**.
- Unrevoked **SAML/OIDC/OAuth** refresh tokens, sessions, service principals, and federation grants.
- **SSH keys** planted in accounts reachable through bastions or VPNs.
- Unapproved **remote desktop/management** listeners enabled out of process.
- **Firewall/SG/NACL/VPN rules** opening direct paths to assets.
- Long-lived **PAM/jump-host sessions** or surviving session tokens.
- Uninventoried **remote-access apps or agents**.

**Rotating a password does not automatically kill sessions, tokens, or SSH keys**; handle each per identity, VPN, and application semantics. Likewise, deleting a user account may leave service principals, delegated permissions, or trust configurations intact.

### 3.3. Network Devices and Control Planes

An actor holding network-admin privileges can leave behind **re-entry or control paths** via configuration drift. Inspect:

- Firewall **allow/deny rules**, NAT, port forwarding, management ACLs.
- Routing/PBR, VPN peers/tunnels, remote-access portals, split tunneling.
- DNS resolvers/forwarders, static host overrides, dynamic DNS, DNS policies.
- Proxy/PAC/egress gateway routing, inspection bypasses, certificate trust stores.
- WAF/reverse-proxy backend exposures or direct-origin access.
- Local network-device admin users/keys, AAA/RADIUS/TACACS integrations.
- Syslog/NetFlow/IPFIX exporter settings and telemetry suppression.
- IaC/controller policy templates automatically pushing old rules back.

**Traffic silence does not prove an unauthorized port-forward was deleted.** Diff configs, perform readbacks across all HA members, and run reachability verification along exact paths.

### 3.4. Cloud and Kubernetes

Cloud and container control planes recreate resources even after current instances or Pods are terminated:

- **IAM users/roles/access keys, service principals, trust policies, workload federation**.
- **Automation schedules, serverless/managed functions, deploy hooks**, machine images/AMIs/container templates.
- Cloud security groups, network firewalls, VPC routes, NAT/VPN/peering/PrivateLink endpoints.
- **Compute user-data/bootstrap templates** and startup scripts.
- Kubernetes **Deployments, DaemonSets, Jobs, CronJobs, admission webhooks, operators**, and container image references.
- ServiceAccount tokens, projected credentials, RBAC/ClusterRoleBindings, secret mounts.
- **Ingress/Gateway/Service LoadBalancer/NodePort**, NetworkPolicies/CNI, and service-mesh mTLS rules.
- CI/CD pipelines, GitOps reconcilers, and shared deploy credentials.

Deleting a Pod achieves **nothing durable** if its Deployment or CronJob keeps spawning Pods from a tainted image/config. Rebuilding a cloud VM stays exposed if an unauthorized **IAM trust or SG rule** persists.

### 3.5. DNS and Time-Triggered Mechanisms

A domain may linger inside:

- DNS caches, resolver logs, proxy allowlists, or app configs.
- Scheduled automation jobs, agent configs, or service discovery.
- DNS failover records, dynamic DNS, CDN/cloud DNS, TTLs, and resolver policies.

**Zero queries during a short window** cannot exclude time-triggered persistence. Inspect **host/scheduler configs**, DNS sources, cache/TTL, DoH/DoT paths, direct IPs, and observation length.

### 3.6. Where Is Network Persistence Observed?

~~~mermaid
flowchart TB
  ID["Identity / VPN / IAM\nsession and credential rights"] --> HOST["Endpoint / server\nservice, task, key, agent"]
  HOST --> SEG["Host firewall / CNI\nnetwork segmentation"]
  SEG --> EGR["Proxy / firewall / NAT\nVPN and cloud routes"]
  EGR --> DST["External peer or\ninternal remote management"]
  DNS["DNS resolver / secure DNS"] -. "Name resolution" .-> HOST
  CTRL["IaC / cluster / device controller"] -. "Re-deploy or config drift" .-> HOST
  CTRL -. "Network policy changes" .-> EGR
  OBS["EDR + DNS + flow + auth + control audit"] -. "Cross-source evidence" .-> SEG
  OBS -. "Readback and activity" .-> ID
  OBS -. "Traffic + mapping" .-> EGR
~~~

This diagram shows **verification paths**, not a claim that every packet follows one linear hop order. In cloud environments, Node NAT, `hostNetwork`, secondary CNIs, or private VPC peering can bypass expected proxies.

## 4. Building Investigation Hypotheses and Defining Scope

### 4.1. Never Start With an Endless IOC Hunt

Rather than chasing every arbitrary IP or domain on the Internet, start from **case evidence**:

1. **Initial asset** showing anomalies: host, Pod, user, device, service.
2. **Capabilities likely used:** accounts, roles, tokens, admin credentials, VPNs.
3. **Network interactions:** source process/IP/identity, destination domain/IP/port/protocol, timestamps.
4. **Traversals:** DNS → proxy/gateway → NAT/cloud route → destination, including alternate paths.
5. **Specific persistence mechanisms?** service/task, key/account, trust policy, route, deploy template.
6. **Linked/shared assets:** shared credentials, subnets, images, clusters, VPCs, regions, vendors.
7. **Incident start window:** initial compromise window, log retention, clock sync.
8. **Containment/eradication anchor:** establishes the post-remediation baseline period.

Suspect IPs and ports rotate easily; searching solely for stale IOCs misses surviving **re-granting rules or scheduled tasks**. Prioritize **mechanism-centric verification**.

### 4.2. Scoping Template Per Hypothesis

~~~text
Hypothesis ID: H-01
Claim:
  Server orders-api might recreate an unauthorized outbound
  network session after reboot or service restart.

Scope:
  Host/VM/Pod UID, owner, image/build revision, region/zone
  Network source identity and current egress routes
  Process/service/scheduler inventory
  Historical DNS, proxy, firewall and EDR events

Evidence required:
  Persistence entry removed or trusted rebuild completed
  Process/socket state verified by EDR/host tools
  Credential/role and config paths verified
  Post-recovery telemetry covers normal duty cycle
  Targeted allow/deny tests and benign functionality PASS

Not sufficient alone:
  No IOC connection observed for 15 minutes
~~~

### 4.3. Hypothesis Groups and Matching Verification Evidence

| Hypothesis | Mechanism to Exclude | Readback / Control Evidence | Activity to Monitor |
| --- | --- | --- | --- |
| **H1: self-recovering outbound C2** | Service/task/agent + credential/route | Host integrity, startup entries, build/image | Process–socket, DNS/proxy/flows post-restart |
| **H2: remote inbound re-entry** | Account/SSH key/VPN/management ACL | Identity/key/SG/firewall lists | Login attempts/outcomes, denied access |
| **H3: cloud delegated access** | Access key, IAM role/trust, tokens/sessions | IAM diffs, revocation state, cloud audits | New API calls from implicated principals |
| **H4: K8s re-deploy** | Deployment/CronJob/operator template | Workload specs, image digests, GitOps commits | Recreated Pods and network flows |
| **H5: network-device backdoor path** | NAT/route/VPN/ACL/AAA configs | Config diffs, per-member readback | Reachability/flows on direct and alternate paths |
| **H6: malicious DNS/proxy setting** | Resolver, DNS records, PAC/proxy routes | Config and delegation validation | DNS/proxy targets and resolution history |
| **H7: persistent identity federation** | OAuth grants, session refresh, workload trust | IdP/API grants, session revocation | Auth and token-issuance audits |
| **H8: lateral movement foothold** | Remote account/service on peer hosts | Cross-host inventories and access rights | East–west remote management/logon activity |

Not every incident needs equal depth on all eight hypotheses. **Expand scope proportionally to evidence, asset criticality, and attack paths**, logging rationale for excluding or bounding each hypothesis.

## 5. Preparing Evidence Before Declaring Persistence Eliminated

### 5.1. Collect Volatile Data Before Destruction

Following **approved forensic procedures**, consider preserving:

- **Volatile state:** running processes, parent–child trees, sockets/listeners, active connections/sessions, memory captures where required and authorized.
- **Host logs:** process creation, service/task edits, authentication, endpoint detections, host firewall, and DNS cache/resolution history.
- **Identity logs:** VPN/SSO/PAM, access/refresh token issuance, service accounts, authorized keys, and delegated permissions.
- **Network telemetry:** DNS, proxy, firewall, IDS/IPS, flow/IPFIX, NAT translations, load balancers, egress gateways, cloud flow logs.
- **Control plane:** firewall/route/NAT/SG/VPN/AAA, IAM/federation, Kubernetes controllers and admission configs, IaC revisions.
- **Images / artifacts:** trusted image digests, software inventories, service/task manifests, disk snapshots, package integrity checks.
- **Timeline:** detection, last confirmed attacker activity, containment, rotation/revocation, rebuild, restart, and return-to-service.

**Rapid containment to stop active damage often outweighs collecting every byte.** The Incident Commander balances urgency, regulatory duties, and evidence loss from shutdown/rebuild—never leave an attacker connected merely to capture "nicer logs."

### 5.2. Minimum Evidence Record

~~~yaml
# Synthetic data: case format illustration containing no real secrets/PCAPs.
case_id: IR-NET-TRAINING-011
hypothesis_id: H-01
asset:
  environment: production
  cluster_or_site: region-a
  node_or_host_id: host-027
  workload_id: orders-api
  owner: app-security
observation:
  event_time_utc: "2026-11-28T02:00:00Z"
  collection_time_utc: "2026-11-28T02:01:10Z"
  source: edr-synthetic
  evidence_ref: evidence://case/host-027/network-event-01
  integrity_digest_ref: digest-record-001
  visibility: process-and-socket
  data_redacted: true
conclusion:
  mechanism: scheduled-outbound-connection
  mechanism_removed: unknown
  credentials_revoked: unknown
  recurrence_observed: unknown
  evidence_confidence: limited
  analyst: incident-team
~~~

Keep **observed facts** (source, timestamp, event) distinct from **interpretations** (persistence hypothesis, severity). Never fill in `actor=attacker` or `mechanism_removed=true` before verification.

### 5.3. Chain of Custody and Integrity

When forensic or legal use is possible:

1. Record collector person/role, method, timestamp, timezone, host, and authorization.
2. Store in an encrypted **evidence repository** with RBAC, retention, auditing, and **tamper-evident** controls where needed.
3. Save cryptographic hashes/checksums of artifacts alongside external **metadata**.
4. Never edit original files; work strictly on copies or redacted derivatives.
5. Keep **raw packets, credentials, and memory dumps** separated from ticket-safe metadata.
6. Log missing evidence, clock drift, and collection errors explicitly.

A checksum proves bytes remained unchanged **relative to the recorded hash**—not that the source was honest or uncompromised during capture. **Independent source corroboration** may be necessary.

### 5.4. Time Sync and Post-Recovery Anchors

Sources carry distinct timestamps:

~~~text
Host EDR event time:          10:00:00 UTC
Firewall session start time: 09:59:59 UTC
Proxy log ingest time:       10:01:40 UTC
VPN audit event time:        10:00:04 UTC

Case note:
  collector lag observed
  +/- clock offset measured and documented
~~~

To catch long-period persistence, define clear milestones:

- **T0:** last confirmed suspicious action / known compromise.
- **T1:** containment initiated.
- **T2:** known mechanisms removed / identities revoked.
- **T3:** asset rebuilt/recovered and reconnected.
- **T4:** observation window closed and sign-off recorded.

Connections seen at **T2+** may have started **before T2** or survived in NAT caches / long-lived sessions. Check **flow/session start times, fresh connection attempts, L7 operations, and stateful devices**—never assume every post-T2 byte is a new connection.

### 5.5. Source Reliability Classification

| Evidence Source | Strengths | Weaknesses to Note |
| --- | --- | --- |
| Host EDR with process lineage | Links executables to network activity | Agent may be offline/tampered; partial attribution |
| Forensic image / snapshot | Shows persistence config at capture time | Misses purely cloud control-plane mechanisms |
| Device config readback | Confirms active rules/routes/VPNs | Doesn't prove live packets or clean admins |
| Identity provider audits | Tracks logins, token grants, revocations | Some sessions/third-party tokens lag revocation |
| DNS / proxy logs | Captures targets and path HTTP metadata | Blind to DoH, direct IP, opaque TLS, unsupported protos |
| NetFlow / VPC flows | Captures tuples and byte volumes | NAT sampling; lacks payloads and process identity |
| Packet capture | Inspects exact packets/protocols at sensor | Can miss alternate paths; encryption hides content; privacy |
| Egress policy negative test | Proves one unapproved path stays blocked | Doesn't cover every possible path or identity |
| Trusted rebuild / immutable image | Cuts chance of lingering host artifacts | Shared credentials or control plane may still be tainted |

**Never treat one single source as sufficient proof of cleanliness.** Require **at least two independent sources** where asset criticality or risk demands; true independence depends on sharing control-plane, agent, or identity failure domains.

## 6. Network Telemetry: Hunting Post-Remediation Reconnections

### 6.1. Observation Layers and Verification Questions

| Layer | Inputs | Questions to Answer |
| --- | --- | --- |
| **DNS** | Resolver logs, answers/caches/DoH policies | Does the workload still resolve suspect hosts/domains? |
| **L3 / L4** | Firewalls, NetFlow/IPFIX, VPC flows, NACLs/CNIs | Any new flows/attempts toward non-allowlisted IPs/ports? |
| **NAT** | Translation / session logs | Which internal workload sits behind that pre-NAT IP? |
| **Proxy / SWG** | Destination hostname/SNI, HTTP methods/statuses when permitted | Any attempts through managed egress? |
| **IDS / IPS** | Alerts, protocol anomalies, signatures | Any behavior matching suspicious patterns? |
| **Endpoint** | Process–socket, DNS client, EDR | Which process/binary/service opened the connection? |
| **Identity / VPN** | Auth and session logs | Which accounts/keys logged in or reconnected? |
| **Cloud / K8s** | API audits, workload identities, resource events | Are configs or templates recreating access paths? |

**Absence of an IOC at the proxy** does not mean hosts aren't escaping directly over NAT, VPN, IPv6, or secondary networks. Always verify **path coverage** against host/flow logs.

### 6.2. Beaconing: Signal to Analyze, Never Absolute Proof

Repeated outbound connections can come from **monitoring agents, backups, auto-updaters, health checks, service discovery**, or C2. Analyze:

- **Periodicity:** intervals between events, jitter vs. fixed timer?
- **Destination novelty:** new endpoint compared to baselines/registries.
- **Process parentage:** spawning binary, path, signature, image digest.
- **Protocol / port:** HTTP(S)/DNS/QUIC/custom—does it match the workload?
- **Byte patterns:** consistent payload sizes and flow symmetry.
- **Timing context:** did it resume right after reboot, redeploy, or rotation?
- **Behavioral context:** paired with autostart tasks or newly granted network identities?
- **Cross-host correlation:** do multiple hosts beacon identically via a known approved agent?

**Jitter is not exclusive to attackers**, and encrypted TLS masks payload patterns. Never decrypt user private content just to check periodicity; stick to authorized metadata.

### 6.3. Simulated Flow Table

~~~text
Asset: host-027
Window: 2026-11-28 00:00–06:00 UTC

01:00:10  process=backup-agent    dst=backup.example.test:443    status=ALLOW
01:15:05  process=unknown-service dst=198.51.100.77:443          status=ALLOW
01:30:05  process=unknown-service dst=198.51.100.77:443          status=ALLOW
01:45:05  process=unknown-service dst=198.51.100.77:443          status=ALLOW
02:00:00  containment applied
02:15:06  firewall src=host-027 -> 198.51.100.77:443             status=DENY
02:30:06  firewall src=host-027 -> 198.51.100.77:443             status=DENY
03:00:00  known scheduled task removed; service registry corrected
03:15–06:00 no observed new attempts to this IOC
~~~

Useful working conclusion: **post-T1, a mechanism kept attempting connections despite network denies**; post-T2 attempts stopped. Yet 03:15–06:00 alone **cannot prove all persistence is gone**: verify **task/service deletion, credential rights, monitoring longer than the longest duty cycle, sensor health, and rotating destinations**. Synthetic example only, not beacon design instructions.

### 6.4. DNS Evidence and Its Analytical Limits

A DNS query to a suspect domain after T2 may come from:

- Browser/OS DNS cache refresh or prefetching.
- Service discovery, monitoring, or sandbox checks.
- A lingering old application process.
- An unremoved scheduled task.
- Authorized IR sandbox verification tooling.

Workflow:

1. Bind resolver query to **client identity/source IP and event timestamp**.
2. Check **process attribution** if EDR/DNS client telemetry supports it.
3. Verify whether the lookup led to an **actual connection**.
4. Inspect DNS answers, TTL/caches, split-horizon, and forwarding.
5. Check DoH/DoT/direct-IP blind spots outside resolver visibility.
6. Separate expected from suspicious using **business owners and baselines**.

**A DNS query does not prove successful C2 connection**, and an IP in a DNS response does not guarantee that path carried traffic.

### 6.5. TLS/SNI, QUIC, and Encrypted Payloads

Network sensors observe **destination IPs, ports, timing, packet counts, and TLS handshake/SNI metadata** when exposed, yet:

- TLS 1.3, ECH, certificate pinning, DoH/DoT, and QUIC/HTTP3 obscure or complicate metadata inspection.
- CDNs and shared IPs serve many unrelated tenants; IP match alone never proves recipient identity.
- Not all TLS streams carry HTTP; opaque TCP/custom protocols differ.
- TLS connections to a legitimate SaaS provider can still serve persistence if an identity/endpoint is abused, though **byte counts cannot reveal content**.
- Process lineage and cloud/provider audits resolve ambiguity on encrypted links.

Never disable TLS verification, decrypt unauthorized third-party traffic, or capture live user credentials to prove a host "clean." Any TLS inspection requires **explicit authority, privacy review, and tight scoping**.

### 6.6. NAT, IPv6, and Paths Bypassing Sensors

One cloud NAT public IP may front hundreds of Pods or instances. Therefore:

- Join NAT logs using **source Pod/VM identity, source port, translated port, and timestamp**.
- Under overlay CNIs, cloud flow logs may see only **node or tunnel IPs**.
- Inspect **both IPv4 and IPv6** in dual-stack networks.
- Check **secondary interfaces, `hostNetwork`, VPNs, private VPC peering, and direct egress bypasses**.
- Verify sensors on **both primary and failover/DR paths**.
- Document NetFlow/IPFIX sampling, aggregation intervals, and session timeouts.

Heavy post-T2 traffic seen at a NAT gateway **cannot be attributed to a workload** without translation logs. Wherever mappings are absent, report **attribution unknown** and pull CNI/host logs.

### 6.7. Comparing Pre/Post Baselines by Workload Type

Never apply one generic baseline across all hosts. Examples:

| Workload | Normal Outbound Profile | Deviations to Investigate |
| --- | --- | --- |
| Frontend API | Approved auth/backend endpoints, metrics | New external hosts, unusual long-lived tunnels |
| Database | Backups, replication, monitoring | New Internet egress, unauthorized admin peers |
| Build runner | Registries and package repos per job | Secret-manager hits + unexpected exfil targets |
| DNS resolver | Upstream DNS, known forwarders | Unapproved DoH/forwarders, config drift |
| VPN gateway | Registered peers / identity provider | Unknown tunnel peers, admin account edits |
| Kubernetes node | Control plane, registries, monitoring | Host-level sockets unattributed to any workload |

Legitimate deployments change destination sets routinely; verify **change tickets, release notes, and owners** before flagging IOCs. Conversely, approved changes can still introduce regressions if routes or identities open too widely.

## 7. Endpoint Verification: Startup Mechanisms and Process–Socket State

### 7.1. Why Always Return to the Host?

Flow logs show when a connection closed, not **which mechanism will relaunch it after reboot**. Sometimes the foothold is a live process; other times a **scheduled job, service registry entry, SSH key, or launch template** provides durable persistence. Host verification must check:

- **Processes:** executable path, parent, signer/hash, redacted command line, user/service identity.
- **Sockets:** local bind, remote peer, protocol, owning process, listen vs. established state.
- **Startup / autostart:** system services, scheduled tasks, user-session startups, service dependencies.
- **App / runtime artifacts:** startup configs, extensions/plugins, agent configs, package inventories.
- **Authentication:** local/domain users, groups, SSH authorized keys, RDP/remote-management ACLs.
- **Security agent:** EDR health, current policy, tamper protection, historical alerts.
- **System integrity:** verified image/package hashes, trusted boot/rebuild records where applicable.

**Some persistence cannot be confirmed gone via a live runtime snapshot alone**—such as an un-triggered cron job, offline host, or cloud controller set to respawn the service. Inspect both **declarative state and trigger paths**.

### 7.2. Read-Only Linux Checks in Managed Environments

Illustrative commands, strictly on **hosts you administer** and only when safe for forensic workflows:

~~~bash
# Sockets/listeners with PIDs and processes; may require elevated read privileges.
ss -tulpen
ss -tunap

# List systemd units and current service states.
systemctl list-units --type=service --all
systemctl list-unit-files --type=service

# Timers/schedulers managed by systemd.
systemctl list-timers --all

# Running processes and basic lineage.
ps -eo pid,ppid,user,etime,comm,args

# Interfaces and routing tables for network-path context.
ip -brief address
ip route show
ip -6 route show
~~~

Caveats:

- Read commands may expose **tokens inside CLI args or process environments** on misconfigured software. **Never paste raw output verbatim** into unredacted chat or tickets.
- **`ss` / `ps` capture only a point-in-time snapshot**; brief connections finish between polls.
- **`systemctl` misses non-systemd schedulers**, container runtimes, cron/at, and app-level timers—correlate with EDR and asset owners.
- Unfamiliar process names are not automatically malicious; verify against **package signatures/hashes, deploy records, CMDB, and change logs**.

### 7.3. Read-Only Windows Checks Under Operational Policy

~~~powershell
# TCP connections and listening sockets with owning PIDs.
Get-NetTCPConnection | Select-Object LocalAddress,LocalPort,
  RemoteAddress,RemotePort,State,OwningProcess

# UDP endpoints; UDP lacks TCP-style ESTABLISHED state.
Get-NetUDPEndpoint | Select-Object LocalAddress,LocalPort,OwningProcess

# Services, live states, and startup types.
Get-CimInstance Win32_Service |
  Select-Object Name,State,StartMode,PathName,StartName

# Scheduled tasks, read-only within current privileges.
Get-ScheduledTask |
  Select-Object TaskName,TaskPath,State

# Active firewall profiles and rules.
Get-NetFirewallProfile
Get-NetFirewallRule | Select-Object DisplayName,Enabled,Direction,Action
~~~

On Windows, **`Get-NetTCPConnection`** does not include full command lines or signatures; join PIDs against EDR or OS process audits. Task/service paths may also hold credentials or private arguments—protect collected output and avoid modifying services/tasks unapproved during preservation.

### 7.4. Process–Socket Correlation Needs History, Not Just Snapshots

A thorough check links:

~~~text
Host: app-027 (asset identity)
Time: 2026-11-28T03:20:00Z
Process GUID: proc-guid-001
Executable: /opt/app/bin/worker (trusted? pending)
Parent: service-manager
Service/task reference: worker-export-job
Destination: api.vendor.example.test:443
DNS process attribution: matching host DNS event
Proxy/flow: connection observed, TLS valid
Purpose: unknown; owner validation required
~~~

**Process names are weak evidence** when binaries can be renamed or signed LOLBins abused. Check **integrity, provenance/deployment, command lines, loaded extensions, authorization, and behavioral history** per incident scope.

### 7.5. Testing Restarts/Reboots Without Breaking Production

For suspected startup persistence:

1. Confirm the **mechanism is removed** or rebuild from a **trusted image**.
2. Verify clean host process, socket, and identity states post-remediation.
3. If restart verification is needed, run it in a **sandbox or approved maintenance window** with a recovery owner.
4. Check whether removed services/tasks **respawn**; audit IaC, config management, and deployment controllers.
5. Watch **post-restart network telemetry**, confirming source identities and allowed destinations.
6. Run **approved positive business checks**—avoid "securing" hosts by severing all connectivity.

Never intentionally reboot a transaction-critical host just for extra telemetry when a read-only check or canary rebuild serves better.

### 7.6. When the Host Can No Longer Be Trusted

If attackers held **high privileges** or tampered with security agents/OS internals:

- **In-place cleanup** lacks sufficient confidence.
- Favor **trusted rebuild/reimage from verified golden images** over deleting isolated IOC files.
- Verify **boot configs, image provenance, CI pipelines, and external configs**.
- Rotate/revoke **secrets and identities accessible from that host**.
- Inspect **adjacent systems and shared storage** to prevent recontamination.
- Reconnect to production networks only after verifying control planes and ingress/egress rules.

**Reimaging a host cannot restore safety if altered VPN credentials, cloud IAM keys, or Kubernetes controllers still hold re-entry rights.**

## 8. Confirming Zero Re-Entry Paths Across Identity, VPN, and Remote Access

### 8.1. Identity Is a Network Path Even Without a Beacon

An attacker needs zero malware running on hosts if a **remote credential, session, key, or federation trust** permits fresh logins. Audit:

- Identity provider **users, groups, roles, sign-in logs, MFA enrollments, recovery methods**.
- OAuth/OIDC **refresh sessions, app registrations, consent grants, client credentials**.
- VPN **accounts, assigned profiles, device certs, active sessions, peer configs**.
- SSH **authorized keys**, bastion principals, access groups, key rotation.
- RDP / remote management **allowlists, PAM sessions, gateways, privileged groups**.
- Cloud **access keys, assumed roles, cross-account trusts, token grants, resource policies**.
- Local admin accounts on **firewalls, routers, and hypervisors**.
- Secrets manager **read permissions** and credential issuance audits.

**Enabling MFA does not automatically invalidate pre-existing refresh tokens or sessions.** Token, refresh, federation, and session-revocation behaviors vary by vendor—track explicitly what is **revoked**, **waiting on TTL**, and **not immediately revocable**.

### 8.2. Remote-Access Entitlement Inventory

~~~text
Identity record:
  Principal: svc-automation-prod
  Type: service principal / workload identity
  Issuer: corporate identity provider
  Allowed use: deployment API only
  Trust: region-a workload identity federation
  Network path: management API gateway
  Credential types: short-lived assertion, client certificate
  Last rotated: documented in secret manager
  Active sessions: audited; state from issuer
  Owner: platform-security
  Expected revocation behavior: provider-specific
  Incident action: rotate/revoke compromised rights if scoped
~~~

A **valid-looking principal name** may conceal widened privileges or trust conditions allowing unapproved callers to mint tokens. Audit **trust policies, issuer/audience claims, role bindings, and permission policies**, beyond user rosters alone.

### 8.3. Post-Containment VPN Verification

Verification sequence:

1. Snapshot **VPN peer profiles, accounts, certificates**, and live sessions at T1/T2.
2. Diff before/after against **known-good inventories** and approved changes.
3. Disable/revoke implicated credentials or peers under IR authority.
4. Confirm **active sessions/tunnels** terminated or match approved state.
5. Verify **authorization rules, split-tunnel profiles, and management access**—not login checks alone.
6. Monitor VPN, IdP, firewall, and remote-admin logs across the observation window.
7. Run **negative auth/reachability tests** using dedicated authorized test identities—never test live compromised credentials over the Internet.

A single "VPN login failed" does not prove **all remote paths** are shut, nor is an active site-to-site tunnel malicious if owned by operations.

### 8.4. SSH Keys and Privileged Service Accounts

A classic trap is leaving an **authorized SSH key or service token** valid after changing passwords. Verify:

- Authorized keys/certs inventory, **fingerprints, and owners**.
- Unix/Windows local auth mappings, group memberships, inherited rights.
- Bastion/PAM and SSH CA configs, trusted principals, cert lifetimes.
- SSH daemon/access logs and last key-use timestamps where logged.
- **Policy-driven revocation/reissue** rather than blindly wiping critical system keys.
- Automation dependencies using those keys to avoid accidental outages.

Never paste raw private keys or recovery codes into IR tickets. Public key fingerprints are safe metadata yet still require controlled tracking.

### 8.5. OAuth / API and SaaS Integrations

SaaS connectors, webhooks, and service apps often hold:

- Long-lived refresh tokens or static API keys.
- Over-scoped OAuth consent grants.
- Webhook callback URLs and signing keys.
- Access to storage/logging workspaces or CI repos.
- Unreviewed cross-tenant integrations.

To close re-entry, audit **app registrations, grants, tokens, webhooks, and audit recipients**. Blocking one API endpoint leaves **valid API tokens** usable from other paths; revoke/rotate and down-scope per vendor docs.

### 8.6. Identity Persistence Sign-Off Criteria

~~~text
[ ] All incident-affected principals enumerated
[ ] Unauthorized accounts/keys/grants removed or disabled
[ ] Relevant passwords/tokens/certificates rotated/revoked
[ ] Active sessions and refresh paths evaluated/revoked where supported
[ ] VPN/SSH/remote management routes match approved design
[ ] Cross-account / federation trust policy validated
[ ] Approved automation still works under least privilege
[ ] Unauthorized test identity cannot authenticate or reach target
[ ] IdP/VPN/cloud audit telemetry healthy for follow-up period
[ ] Residual provider TTL/unknowns recorded with owner
~~~

**Never claim "persistence eliminated" after a simple password reset** if delegated grants or implicated service-account tokens went uninspected.

## 9. Verifying Firewalls, NAT, Routing, DNS, and Network Gear Hold No Unauthorized Paths

### 9.1. "Zero Connections Seen" Differs From "No Path Remains"

A firewall rule can stay open to an admin port even while no client connects today. A dormant VPN profile can remain ready to issue tunnels. A tampered DNS override can wait until queried. Network path verification therefore requires:

- **Configuration diffs:** pre/post incident against an approved source of truth.
- **Per-device effective readback:** active/standby HA peers, zones, VDOMs, VRFs, VPCs, and policy attachments.
- **Route reachability:** Internet, partner links, management networks, private peering, IPv6, secondary NICs.
- **Traffic proof:** observed inbound/outbound sessions plus positive and negative checks.
- **Approvals and owners:** verify no unapproved exceptions or self-reverting automation exist.
- **Telemetry:** config audits, session logs, NetFlow, DNS, IPS/WAF, collector heartbeats.

### 9.2. Configuration Readback Matrix

| Surface | What to Compare | Required Confirmation |
| --- | --- | --- |
| Firewall ingress | Source/dest/port/proto/action/zone/priority | Zero unexpected allows or deny bypasses |
| Firewall egress | Approved destinations, gateway/proxy dependencies | No direct arbitrary workload egress |
| NAT / port forward | Public/private mappings, exposed ports | Zero unauthorized published endpoints |
| Routing / PBR | Next hops, VRFs, VPN/peering, firewall insertion | No traffic paths bypassing inspection |
| VPN | Peers, identities, tunnel policies, allowed subnets | Approved peers only; revoked sessions gone |
| DNS | Records/forwarders/resolvers, dynamic zones, DoH policy | Zero unauthorized domain steering |
| WAF / reverse proxy | Routes, origin bindings, auth/inspection rules | Zero direct-origin or auth bypasses |
| Security profiles | IDS/IPS, TLS inspection, egress DLP | Critical controls remain enabled |
| Management plane | Local admins, AAA, API keys, management ACLs | Zero unauthorized privileged access |
| HA / config sync | Revisions, sync status, failover posture | All members share identical approved state |
| Log export | Destinations, filters, transport, retention | Zero config-induced logging blind spots |

**Checking rule names or zero hit counters is insufficient.** Expanding an address group or changing a security-group attachment quietly widens an old rule's reach.

### 9.3. Safe Configuration Readback Workflow

1. Pull the **trusted baseline** from Git/IaC/verified backup (checking integrity and timestamp).
2. Read running configs, object groups, and routes via authenticated **read-only management APIs**.
3. Redact **VPN PSKs, password hashes, private keys, SNMP secrets, and API tokens** before exporting diffs to SIEM/tickets.
4. Expand nested objects and dynamic memberships at **time of observation**.
5. Inspect rule ordering/priority, zones, NAT, and attachments—not just source/dest strings.
6. Verify **HA/DR peers** independently.
7. Confirm **admin/audit logs** show zero reversion after cleanup.
8. Flag **evidence refs and uncertainty** whenever any device or controller was offline.

**A broad allow rule in config does not automatically mean Internet reachability exists**—routing, NAT, zones, and outer firewalls still factor in. Even so, it remains **latent re-entry risk** that must match the approved baseline.

### 9.4. Verifying Inbound Paths

Example restored policy state:

~~~text
Sensitive service:
  backend=10.30.5.12:5432

Allowed:
  orders-api subnet through service firewall + app auth

Denied:
  Internet/partner/dev/untrusted namespaces -> backend port
  Direct management and alternate external routes

Evidence:
  firewall/SG/NACL/route readback
  approved test sources, positive/negative results
  database authentication audit
  HA/DR route parity
~~~

Run **negative network tests** strictly from authorized internal/lab sources against in-scope targets—never scan the public Internet or partners. If an outer SG blocks the probe before the internal firewall, claim **end-to-end deny proven** rather than attributing the block solely to the inner firewall.

### 9.5. Verifying Outbound / Egress Paths

Outbound persistence can keep trying even behind strict egress denies, so verify:

- **Egress rules** across host firewalls, CNI, cloud firewalls, proxy/SWG, VPN, and egress gateways.
- **DNS/DoH/DoT, IPv4/IPv6, QUIC/UDP, and raw TCP**, beyond HTTPS proxies alone.
- Absence of bypasses via **direct NAT, `hostNetwork`, VPC peering, or secondary NICs**.
- Correlated **denied attempts**: persistent post-T2 blocks prove a host mechanism survives.
- Separation of **network blocking** from **eradication**: a deny stops packets, not the cron job sending them.
- Rule expirations so broad temporary exceptions never linger.

For workloads rebuilt from clean images, verify **controllers, IaC, and Pod templates** won't re-expose old paths during autoscaling.

### 9.6. DNS Persistence and Zone Administration Rights

DNS serves **traffic steering, discovery, and re-entry configuration**. Audit:

1. **Authoritative zones/records**, delegations, and registrar/DNS-provider admin permissions.
2. Resolver settings, forwarders, conditional forwarding, and proxy/PAC scripts.
3. Dynamic DNS updaters, service accounts, API tokens, and scheduled record jobs.
4. DNS edits during the incident window, TTLs, and caches.
5. Post-T2 query behavior, including alternate permitted resolvers.
6. Destination peer identity / TLS certificate checks—never trust DNS resolution blindly.

Never "fix" DNS by editing a record and assuming clients updated immediately. TTLs, negative caching, split-horizon views, and CDNs cause lag; state the **expected propagation window and test from target resolver vantages**.

### 9.7. Network Appliances Are Assets With Identities

Routers, firewalls, and VPN concentrators hold **local admins, SSH keys, API tokens, syslog destinations, and trust relationships**. When a network appliance is suspected of compromise:

- Follow **vendor-supported recovery/reimage** rather than editing a single rule.
- Check management-plane ACLs and **out-of-band ports**.
- Rotate secrets, certificates, and AAA credentials in scope.
- Verify firmware/image integrity and configs against **approved versions**.
- Confirm **backups/automation** won't push tainted configs back.
- Watch admin sessions and tunnels post-recovery.

Changing an admin password does not undo routing/NAT changes, nor does restoring a backup config guarantee clean firmware or identity trust after privileged compromise.

## 10. Cloud, Kubernetes, and CI: Persistence Recreated via Control Planes

### 10.1. Cloud IAM and Automation

An actor locked out of every VM can still **drive cloud APIs** if an access key, role trust, or service principal survives. Audit at minimum:

- IAM users/roles/groups, access keys, federation conditions, and trust policies.
- Cloud API activity during and after the incident window, including source identities/resources.
- Auto-scaling launch templates, instance profiles, user-data, scheduled tasks/functions.
- Virtual network SGs, NACLs, cloud firewalls, routes, NAT, VPN, peering, and LBs.
- Secrets Manager, KMS usage, token issuance, and storage upload grants.
- CI/CD deploy roles and cross-account trusts.
- Cloud audit sinks, retention, and detectors covering **all active accounts and regions**.

Tampered IAM policies generate zero beacons until a token is redeemed. Inspect **current effective permissions and revocation state** alongside auth logs.

### 10.2. Container Images and Templates as Re-Infection Sources

When an anomalous Pod is deleted:

~~~text
Compromised Pod deleted
  -> Deployment controller reconciles desired replicas
  -> New Pod created from same affected image/template
  -> Suspicious outbound process or access path reappears
~~~

Verify:

1. **Deployment/StatefulSet/DaemonSet/Job/CronJob** specs with relevant owners.
2. Container **image digests**, provenance, registry permissions, and clean rollback digests.
3. Sidecars, init containers, mounted volumes, ConfigMaps, Secrets, and bootstrap scripts.
4. ServiceAccounts, RBAC/ClusterRoleBindings, admission webhooks, and operators.
5. Ingress/Service/Gateway/NodePort/LoadBalancer/egress rules and mesh enrollment.
6. GitOps reconciliations and unexpected resource respawns.
7. Live Pod UID turnover, process/network telemetry, and effective data-plane enforcement.

**Never delete arbitrary CronJobs or DaemonSets blindly** to "sweep persistence." Isolate or remove strictly verified artifacts under incident authority while protecting availability, forensics, and owner sign-off.

### 10.3. Read-Only Kubernetes Inspection in Approved Sandbox Scope

~~~bash
# Identify workload owners, Pods, and service accounts.
kubectl get pods -n ir-lab -o wide
kubectl get deploy,statefulset,daemonset,job,cronjob -n ir-lab
kubectl get serviceaccounts -n ir-lab

# Read networking configs/attachments inside the lab namespace.
kubectl get networkpolicy -n ir-lab -o yaml
kubectl get service,ingress -n ir-lab
kubectl get endpointslice -n ir-lab

# Inspect actual Pod/container specs and events.
kubectl get pod sample-app -n ir-lab -o yaml
kubectl describe pod sample-app -n ir-lab

# Inspect revision/rollout history without mutating rollout state.
kubectl rollout history deployment/sample-app -n ir-lab
kubectl rollout status deployment/sample-app -n ir-lab
~~~

These commands are **read-only**, yet Pod YAML and logs can reveal **env vars, secrets, or sensitive configs** if workloads were misconfigured. Protect outputs; never paste full manifests into public tickets, and **never dump cluster-wide Secrets** unless scope and hypothesis justify it.

### 10.4. When One Namespace Is "Cleaned" Yet Cluster-Level Entry Survives

Namespace Pods get rebuilt while a **ClusterRoleBinding, admission webhook, privileged controller, DaemonSet, or cluster API token** stays intact above them. Therefore:

- Audit relevant **cluster-scoped resources** within authorized scope.
- Preserve audits on **create/patch/delete** and RBAC changes.
- Verify no **controller respawns** removed objects.
- Inspect container runtime / `hostNetwork` policies when node-level risk exists.
- If cluster control-plane compromise is suspected, evaluate **rotating cluster-level CAs, trusts, and certificates** per platform runbooks.

Never cite a namespace-only scan as proof the whole cluster is clean. Conversely, do not sweep unrelated namespaces without proper privacy, custody, and authority scope.

### 10.5. Service Meshes, Direct Paths, and Policy Scope

Service-mesh proxies enforce mTLS, authorization, and telemetry solely on **traffic traversing the mesh data plane**, noting:

- Not every Pod is sidecar-injected or enrolled.
- Specific ports, CIDRs, or interfaces may carry bypass exceptions.
- Ambient/sidecarless modes enforce at different boundaries.
- UDP, QUIC, and custom protocols bypass HTTP-oriented proxy rules.
- Direct Pod IPs, `hostNetwork`, VPC peering, or egress gateways can operate outside mesh visibility.

Verify **mesh identities/certs/policies** jointly with **CNI NetworkPolicies, cloud firewalls, and application authz**. When mesh telemetry stays silent, check **enrollment mode and collector health** before concluding traffic ceased.

### 10.6. CI/CD and GitOps as Controlled Persistence Channels

Automation can silently undo cleanup by:

- Re-deploying tainted images or configs on every rollout.
- Provisioning cloud resources, SGs, or IAM grants outside normal review.
- Using stolen deploy tokens to propagate policies into peer environments.
- Reconciling app configs from an unprotected repository or branch.
- Running scheduled jobs with unowned outbound connectivity.

Countermeasures:

1. Audit **repository branch protections, workflows, runners, and deploy permissions**.
2. Rotate/revoke implicated deploy tokens; favor tightly scoped OIDC/workload federation.
3. Verify **signed build artifacts, provenance, and approved image digests**.
4. Confirm release/rollback pipelines contain zero **tainted configs or templates**.
5. Run controlled dry-runs/plans/diffs before applying.
6. Watch **post-recovery reconciliations** across a real operational cycle.

**When a rebuilt clean workload gets re-compromised after deploy**, look first at the **pipeline/controller**, not solely host or network ACLs.

### 10.7. Partner Links and DR / Failover Sites

Audit across:

- Secondary regions, cloud accounts, and DR clusters.
- DR restore snapshots holding stale secrets, scripts, or ACLs.
- VPN/partner tunnels and route propagation.
- Broadly privileged backup agents or service accounts.
- Replicated images and volume snapshots from the incident window.
- Emergency exceptions still open in secondary sites.

**Security posture parity** is mandatory for recovery: never let a DR/backup path serve as a weakly guarded side door.

## 11. Designing Verification Criteria and Observation Windows

### 11.1. Four Layers of Proof Per Mechanism

Support every persistence hypothesis with **multi-layer evidence**, beyond "zero IOCs seen":

| Layer | Question | Example Proof | Limits |
| --- | --- | --- | --- |
| **Mechanism** | Were relaunch / re-grant mechanisms removed? | Trusted rebuild, deleted task/key, IAM readback | Other unknown mechanisms could remain |
| **Access path** | Do inbound/outbound/identity paths remain? | Firewall/route/VPN/SG/identity tests | One tested path doesn't cover all paths |
| **Activity** | Any suspicious post-T2 attempts or behaviors? | Correlated EDR/flow/DNS/IdP/proxy logs | Sensor gaps or dormant triggers |
| **Durability** | Does it respawn on restart/deploy/failover? | Controlled maintenance, GitOps, HA validation | Untested long-cycle triggers |

Propose conditional closure with documented residual risk only when all four layers match **risk and hypothesis severity**. Insufficient evidence requires extended monitoring or continued containment.

### 11.2. "Zero Activity Observed" Always Needs a Denominator

Writing just this is inadequate:

~~~text
No C2 events after cleanup.
~~~

Write scoped statements instead:

~~~text
From 2026-11-28T04:00Z to 2026-11-29T04:00Z:
  - 12/12 scoped servers reported EDR heartbeats.
  - 3/3 scoped VPC routes had flow-log coverage.
  - DNS and proxy collectors healthy except 10-minute gap on node B.
  - No observed new connections to investigated IOC destinations.
  - Source tasks/services and affected identities read back as removed/revoked.
  - Alternative path and longer scheduled triggers not yet fully excluded.
Conclusion: No recurrence observed within measured coverage;
            follow-up needed for the recorded gaps.
~~~

**Never copy these dates/hours as a rigid SLA.** Size observation windows around incident specifics, cron/beacon periods, business peaks, DR schedules, token lifetimes, DNS TTLs, and available telemetry.

### 11.3. Selecting Observation Durations With Rigor

Factor in:

- **Longest observed recurrence cycle:** watching 4 hours fails if a task fires weekly.
- **Trigger-driven behavior:** reboots, logins, deploys, cron schedules, failovers, token refreshes.
- **Credential / session TTLs:** surviving tokens or revocation propagation lag.
- **DNS caches / TTLs:** stale answers or direct-IP connections skipping DNS.
- **Business cycles:** weekly settlements, backups, or maintenance windows.
- **Monitoring uptime:** if EDR or proxies dropped for half the window, effective coverage drops accordingly.
- **Risk tier:** Tier-0 identity, payments, and databases justify stricter observation than low-risk test boxes.

**Never wait passively for a timer to expire before fixing known mechanisms.** Eradicate, read back configs, and restrict privileges first, then monitor to catch anything missed.

### 11.4. Trigger-Based Verification Beats Passive Waiting

Dormant mechanisms trigger on:

- Host/Pod **restarts**.
- User or privileged **logins**.
- **Cron / scheduler** firing times.
- **Deployments / GitOps reconciliations**.
- **VPN failovers** or DR activations.
- **IAM token / credential refreshes**.
- External integration reconnects.

For each trigger, determine whether a **safe test** is runnable. Whenever production reboots/failovers are unsafe, lean on **staging/DR game days, config integrity, and historical logs**, flagging untested hypotheses explicitly rather than assuming PASS.

### 11.5. Coverage Matrix

| Surface | Expected Sources | Current Coverage | Action When Missing |
| --- | --- | --- | --- |
| Scoped endpoints | EDR + process/socket | Full / partial / none | Restore agent; collect trusted host proof |
| DNS | Managed resolvers + DoH policy | By network segment | Audit alternate resolvers |
| Outbound Internet | Egress proxy + NAT/VPC flows | By route / IPv4/IPv6 | Check direct paths and exporters |
| Private east–west | CNI/firewall/flows | By subnet/cluster | Add host/app audits or collectors |
| Inbound remote access | VPN/PAM/SSH/RDP/IdP | By identity/channel | Enumerate every gateway/account |
| Cloud control plane | IAM/API audits | By account/region | Include DR and shared services |
| K8s control plane | API audits/registry/GitOps | By cluster | Inspect cluster-wide controllers |
| Appliance configs | Read-only snapshots + PAM | By firewall/HA peer | Inspect offline peers separately |
| Applications | Auth/resource audits, SLOs | By service | Owner validates functional outcomes |
| Data export | DLP/SWG/object audits | By protocol/resource | Document opaque/bypass routes |

Any **partial** row must carry a **reason, owner, compensating control, and remediation due date**—never fold it into "100% monitored."

### 11.6. Confidence Scale

An illustrative **qualitative guide**, not a statistical probability:

- **Insufficient:** missing host/control-plane evidence or offline sensors; mechanism unverified.
- **Limited:** a few IOCs quieted and access blocked, yet mechanisms/identities lacked readback.
- **Moderate:** known mechanisms removed, credentials audited, key paths tested, though trigger or coverage gaps remain.
- **High within scope:** trusted rebuild/remediation verified, identity revocation read back, multi-source healthy telemetry, approved negative tests, and trigger/HA checks complete; residual risks logged.

Never claim **"99.9% guaranteed clean"** without an audited statistical model. Certainty **does not grow automatically as days pass** when logs stay blind or scope is flawed.

### 11.7. Residual Risk and Reopen Criteria

Every unresolved gap requires an entry:

~~~text
Risk R-01:
  Issue: Quarterly DR scheduled job not exercised after rebuild
  Impact: Could reintroduce old connector configuration
  Compensating control: Egress restrictions and approved image baseline
  Owner: DR operations
  Due: Next approved DR game day
  Trigger for reopening: Unexpected job/image hash or external session
  Status: accepted temporarily by incident authority
~~~

Define clear **reopen triggers**: reappearing IOCs/behaviors, use of revoked keys, unauthorized logins, respawning tasks/images, config drift, prolonged collector blackouts, or unexpected data-plane paths. Closing an operational ticket never deletes underlying risk automatically.

## 12. Detection Engineering and Post-Incident SIEM Correlation

### 12.1. Look Beyond Stale IPs and Domains

IOC matching helps but falls short alone. Combine:

- **Known indicators:** associated IPs, domains, certs, hashes, process lineage.
- **Behavioral analytics:** new periodic outbound traffic, unexpected remote management, unusual long-lived sessions.
- **Mechanism changes:** new services/tasks, unapproved keys/grants, new VPN peers, edited routes/SGs.
- **Policy drift:** relaxed firewall/WAF/proxy/egress allows, DNS forwarders, Kubernetes controllers.
- **Response friction:** post-revocation retries, auth failures, hits to blocked destinations.
- **Telemetry health:** missing agents/exporters, readback failures, unmonitored regions.

**Watch for false positives:** legitimate updates, backups, probes, recovery scripts, and IR tests alter baselines. Cross-check owners, change records, and source attribution.

### 12.2. Post-Eradication Detection Matrix

| ID | Rule / Hypothesis | Sources | Signal to Investigate |
| --- | --- | --- | --- |
| P-01 | Known IOC connection post-T2 | EDR + proxy/firewall | Post-remediation attempt |
| P-02 | New destination from affected workload | CNI/VPC/DNS + baseline | Possible C2 rotation |
| P-03 | Recurring egress by unexpected process | EDR/process-socket + flows | Surviving scheduled agent |
| P-04 | Suspect process/service returns | EDR/OS config audit | Respawned persistence mechanism |
| P-05 | New scheduled task post-cleanup | OS audit / IaC | Replanted trigger |
| P-06 | Unauthorized listener spawns | Host sockets / EDR | Newly opened remote surface |
| P-07 | Revoked identity authenticates | IdP/VPN/PAM logs | Reuse attempt or revocation gap |
| P-08 | New SSH key / admin group edit | Host/identity audit | Unauthorized access path |
| P-09 | Unapproved VPN peer/tunnel | VPN/device audit | Persistent remote path |
| P-10 | Firewall/NAT allow reappears | Config diff / route audit | Policy-based network persistence |
| P-11 | DNS forwarder/record drift | DNS/registrar audit | Traffic steering/tunnel config |
| P-12 | Egress proxy bypass | NAT/VPC flows vs. proxy | Unmonitored outbound path |
| P-13 | Cloud access key/trust recreated | IAM/API audit | Cloud control-plane persistence |
| P-14 | New privileged role binding | K8s RBAC / cloud audit | Privilege/controller persistence |
| P-15 | Pod/DaemonSet/CronJob respawned | K8s API / GitOps / registry | Template/controller recurrence |
| P-16 | Suspect image digest deployed | Registry/deploy audit | Reintroduced tainted artifact |
| P-17 | HA peer configuration drift | Per-device readback | Latent failover re-entry path |
| P-18 | Traffic slips past denied route | CNI/firewall + app logs | Live enforcement gap |
| P-19 | Unexpected secrets-manager reads | Secrets / IAM audit | Surviving credential authority |
| P-20 | Unapproved SaaS connector/webhook | App/IdP/SaaS audit | External control side channel |
| P-21 | Node metadata/`hostNetwork` anomaly | Node/CNI/cloud logs | Traffic outside normal Pod policy |
| P-22 | Unapproved DoH destination | Egress/DNS governance | Resolver visibility bypass |
| P-23 | EDR/flow collector goes dark | Health/heartbeats | Blind spot during recovery |
| P-24 | Legacy service-principal token minted | IdP federation audit | Incomplete trust/grant revocation |
| P-25 | Appliance admin account edited | PAM/AAA/configs | Privileged network foothold |
| P-26 | Unexpected partner/VPN ingress | Firewall/VPN + app auth | Re-entry or lateral movement |
| P-27 | Restore brings back stale config | Backup/GitOps/deploy audit | Persistence embedded in backup |
| P-28 | Direct Pod IP traffic misses mesh | CNI + app + proxy | Mesh enforcement/capture gap |
| P-29 | New CA/certificate trust added | PKI/device/OS audits | Unauthorized trust anchor |
| P-30 | Backend action after suspect login | Auth/resource audits | Downstream impact past network |

Not every hit automatically warrants declaring an incident—legitimate changes emit similar logs. Tune with **risk tiers, validated change suppressions, identity attribution, and time-bounded exceptions**.

### 12.3. Correlating Against the T0–T4 Timeline

~~~mermaid
flowchart LR
  A["Identity/token audit"] --> C["Normalize:\nasset + principal + event time"]
  B["EDR process/socket"] --> C
  D["DNS, proxy, NAT, CNI and flow"] --> C
  E["Firewall/Cloud/K8s config"] --> C
  C --> F["Case timeline T0–T4\nmechanism hypotheses"]
  F --> G["Recurrence/coverage detection\nseverity + confidence"]
  G --> H["Investigate, contain,\nupdate evidence and tests"]
~~~

**Never correlate solely by current IP address:** Pod/VM IPs recycle, public NAT IPs aggregate tenants, and DNS records shift. Always join via **Pod UID/VM ID, process GUID, token principal, NAT tuple, and event-time leases**.

### 12.4. Synthetic SIEM Event Example

~~~json
{
  "event_id": "IR011-SYN-0009",
  "event_time": "2026-11-28T06:30:00Z",
  "case": "IR-NET-TRAINING-011",
  "asset": {
    "host": "host-027",
    "workload": "orders-api",
    "environment": "production"
  },
  "hypothesis": "H-01 outbound recurrence",
  "source": {
    "type": "edr-network",
    "process_ref": "proc-guid-002"
  },
  "destination": {
    "host": "suspect.example.test",
    "ip": "198.51.100.77",
    "port": 443
  },
  "observation": "attempted_connection",
  "network_decision": "blocked",
  "mechanism_removed": "unknown",
  "priority": "high",
  "evidence_confidence": "moderate",
  "raw_secret_in_event": false,
  "synthetic": true
}
~~~

A **`blocked`** decision shows policy stopped the data-plane connection, yet the **host process still attempted it** and demands triage. If correlation maps it to an approved **IR test host/script**, correct attribution rather than raising a persistence alarm.

### 12.5. Pseudocode for Assessing Recurrence

~~~text
function assessRecurrence(event, caseState):
    if not sourceIsAuthenticated(event):
        return FINDING("untrusted telemetry source", confidence="low")

    asset = resolveAssetAtEventTime(event)
    if asset not in caseState.scope:
        return REVIEW("new related asset", scope_expansion_needed=true)

    if event.event_time < caseState.verified_eradication_time:
        return HISTORICAL("before eradication", preserve=true)

    if not sensorCoverageVerified(asset, event.event_time):
        return UNKNOWN("coverage insufficient")

    if correlatesWithApprovedTestOrMaintenance(event):
        return REVIEW("approved activity", verify_scope=true)

    if matchesKnownMechanismOrAccessPath(event):
        return ALERT("possible persistence recurrence",
                     confidence=correlateHostIdentityAndNetwork(event))

    if isNewUnapprovedRemoteAccessOrControlPlaneChange(event):
        return ALERT("new re-entry capability", confidence="contextual")

    return BASELINE_REVIEW("not a confirmed persistence indicator")
~~~

Never auto-**kill processes, revoke identities, or roll back firewalls** purely from pseudocode detectors. Production responses require incident authority, evidence verification, and impact assessment.

### 12.6. Auditing False-Negative Conditions

Evaluate at minimum:

- IOC domains/IPs rotated outside old watchlists.
- Flows escaping over **unmonitored paths**: IPv6, `hostNetwork`, VPN, secondary CNI, DR.
- EDR offline/tampered, hiding process attribution.
- Scheduled tasks with long cycles or login/reboot triggers.
- Identity grants remaining active despite unused tokens.
- Cloud resources/Pods respawning from stale IaC.
- Flow sampling or proxies blind to encrypted/opaque traffic.
- Cached DNS or direct IPs skipping managed resolvers.
- NAT/Pod-IP reuse misattributing traffic.
- Skewed timestamps or late log delivery.

Pair detection metrics with **telemetry health indicators**—never rely on "zero alerts" alone to close a case.

### 12.7. Detections Themselves Must Not Leak Secrets

Host logs and EDR capture **CLI arguments, URLs, session tokens, VPN configs, usernames, internal IPs, and PCAPs**. Inside SIEM findings:

- Use **evidence references** and redacted summaries.
- Enforce tight retention and forensic RBAC.
- Omit raw secrets or unnecessary public attributions.
- Test detections using synthetic markers, never live compromised credentials.
- Hold raw artifacts solely in a **secure case store** under chain-of-custody rules.

**Persistence monitoring must never create secondary secret or customer-data leaks.**

## 13. Offline Lab: Verifying a Suspected Network Persistence Case

### 13.1. Objectives and Guardrails

This lab uses **simulated records and analytical review**—zero implants, real C2 infrastructure, live secrets, or external probing. Learners must:

1. Reconstruct the timeline across **detection, containment, eradication, recovery, and monitoring**.
2. Separate **firewall-denied attempts** from **verified mechanism removal**.
3. Formulate hypotheses across **host autostart, identity/VPN, routes/cloud IAM, and Kubernetes controllers**.
4. Audit **evidence completeness and collector health**, never accepting log silence as PASS.
5. Spot **dormant re-entry capabilities** lacking active traffic.
6. Decide between **return-to-service vs. continued isolation** based on coverage and residual risk.
7. Produce an **evidence matrix**, runbook decisions, and sign-off noting uncertainties.

**Never execute synthetic IOC traffic over the Internet**, test stolen credentials, or spin up beacons on external infrastructure. In isolated sandboxes, emit strictly **benign synthetic logs** against approved internal lab targets.

### 13.2. Topology

~~~mermaid
flowchart LR
  V["VPN / Identity Gateway"] --> FW["Firewall / NAT\napproved ingress and egress"]
  FW --> APP["app-027\nVM workload"]
  FW --> K8S["Kubernetes cluster\napp controller"]
  APP --> DNS["Managed DNS"]
  APP --> EGR["Egress proxy\nTLS and logs"]
  K8S --> EGR
  EGR --> EXT["Approved external APIs"]
  FW -. "Denied unapproved" .-> BAD["suspect.example.test\nsynthetic IOC"]
  EDR["EDR / host evidence"] -. "Process/socket" .-> APP
  IAM["IdP / Cloud audit"] -. "Sessions/grants" .-> V
  SIEM["SIEM / case timeline"] -. "Collect" .-> EDR
  SIEM -. "Collect" .-> IAM
  SIEM -. "Collect" .-> EGR
  SIEM -. "Collect" .-> FW
~~~

**`suspect.example.test` is purely a placeholder**; never issue live DNS or HTTP traffic to external hosts to simulate IOCs.

### 13.3. Simulated Asset and Identity Inventory

~~~yaml
case: IR-NET-TRAINING-011
environment: training
incident_window:
  detection: "2026-11-28T01:00:00Z"
  containment: "2026-11-28T02:00:00Z"
  eradication_claimed: "2026-11-28T03:00:00Z"
  recovery: "2026-11-28T04:00:00Z"
assets:
  - id: host-027
    type: linux-vm
    owner: orders-platform
    role: orders-worker
    edr_expected: true
  - id: fw-east-01
    type: network-firewall
    owner: netsec
    policy: ir-egress-baseline
  - id: vpn-gw-01
    type: vpn-gateway
    owner: identity-platform
  - id: k8s-cluster-a
    type: kubernetes
    owner: platform-security
scoped_identities:
  - name: svc-orders
    type: workload-identity
  - name: vpn-legacy-operator
    type: vpn-user
  - name: deploy-agent
    type: cloud-service-principal
indicators:
  - type: destination
    value: suspect.example.test
  - type: ip
    value: 198.51.100.77
notes:
  - "All identifiers are synthetic."
  - "No credential material is included."
~~~

Lab timestamps are **illustrative**; in real cases, never treat **`eradication_claimed`** as verified just because a ticket says closed.

### 13.4. Synthetic Event Dataset

~~~json
[
  {
    "id": "IR01",
    "time": "2026-11-28T01:00:00Z",
    "source": "edr",
    "asset": "host-027",
    "event": "unexpected_service_and_outbound_connection",
    "process_ref": "proc-guid-a",
    "destination": "198.51.100.77:443",
    "confidence": "investigate"
  },
  {
    "id": "IR02",
    "time": "2026-11-28T01:15:00Z",
    "source": "proxy",
    "asset": "host-027",
    "event": "outbound_connection",
    "destination": "suspect.example.test:443",
    "decision": "allow"
  },
  {
    "id": "IR03",
    "time": "2026-11-28T02:00:00Z",
    "source": "firewall-change-audit",
    "asset": "fw-east-01",
    "event": "ioc_destination_block_added",
    "revision": "r204",
    "actor": "ir-operator",
    "approved_incident": "IR-NET-TRAINING-011"
  },
  {
    "id": "IR04",
    "time": "2026-11-28T02:15:00Z",
    "source": "firewall-flow",
    "asset": "host-027",
    "event": "connection_attempt",
    "destination": "198.51.100.77:443",
    "decision": "deny"
  },
  {
    "id": "IR05",
    "time": "2026-11-28T02:30:00Z",
    "source": "firewall-flow",
    "asset": "host-027",
    "event": "connection_attempt",
    "destination": "198.51.100.77:443",
    "decision": "deny"
  },
  {
    "id": "IR06",
    "time": "2026-11-28T03:00:00Z",
    "source": "host-remediation",
    "asset": "host-027",
    "event": "suspicious_service_removed",
    "evidence_ref": "remediation-ack-1",
    "verification": "operator-reported"
  },
  {
    "id": "IR07",
    "time": "2026-11-28T03:05:00Z",
    "source": "identity-audit",
    "asset": "vpn-gw-01",
    "event": "unapproved_vpn_user_still_enabled",
    "principal": "vpn-legacy-operator",
    "active_session": false
  },
  {
    "id": "IR08",
    "time": "2026-11-28T03:15:00Z",
    "source": "cloud-audit",
    "asset": "k8s-cluster-a",
    "event": "deploy_agent_role_trust_changed",
    "principal": "deploy-agent",
    "approved_change": "unknown"
  },
  {
    "id": "IR09",
    "time": "2026-11-28T04:00:00Z",
    "source": "host-state",
    "asset": "host-027",
    "event": "restored_from_approved_image",
    "image_digest_verified": true,
    "network_reconnected": true
  },
  {
    "id": "IR10",
    "time": "2026-11-28T04:15:00Z",
    "source": "edr-heartbeat",
    "asset": "host-027",
    "event": "edr_online",
    "healthy": true
  },
  {
    "id": "IR11",
    "time": "2026-11-28T04:30:00Z",
    "source": "firewall-flow",
    "asset": "host-027",
    "event": "no_attempts_to_known_ioc_in_window",
    "coverage": "ipv4_primary_path_only"
  },
  {
    "id": "IR12",
    "time": "2026-11-28T04:45:00Z",
    "source": "k8s-audit",
    "asset": "k8s-cluster-a",
    "event": "unexpected_cronjob_template_present",
    "owner": "unknown",
    "running_pods": 0
  },
  {
    "id": "IR13",
    "time": "2026-11-28T05:00:00Z",
    "source": "collector-health",
    "asset": "fw-east-01",
    "event": "ipv6_flow_exporter_offline",
    "healthy": false
  },
  {
    "id": "IR14",
    "time": "2026-11-28T05:15:00Z",
    "source": "vpn-audit",
    "asset": "vpn-gw-01",
    "event": "vpn_legacy_operator_disabled_and_sessions_revoked",
    "verification": "readback_confirmed"
  },
  {
    "id": "IR15",
    "time": "2026-11-28T05:30:00Z",
    "source": "cloud-identity",
    "asset": "k8s-cluster-a",
    "event": "deploy_agent_trust_restored",
    "verification": "readback_confirmed"
  },
  {
    "id": "IR16",
    "time": "2026-11-28T06:00:00Z",
    "source": "investigation-note",
    "asset": "k8s-cluster-a",
    "event": "unexpected_cronjob_not_yet_investigated",
    "case_state": "open"
  }
]
~~~

This is a **synthetic training dataset**, not real logs. **IR03** applies containment (blocking); **IR04–IR05** prove **denied outbound attempts** continued afterward, disproving eradication; **IR06** is operator-claimed and needs readback. **IR07/IR08/IR12** represent latent re-entry or persistence off `host-027`. **IR11** covers only primary IPv4 while **IR13** exposes a telemetry blind spot. The case cannot be signed off at IR16.

### 13.5. Reconstructing the Investigation Timeline

~~~text
01:00–01:15  suspicious process/network evidence (IR01/IR02)
02:00        containment firewall block applied (IR03)
02:15–02:30  connection attempts persist but denied (IR04/IR05)
03:00        host service removal asserted, readback pending (IR06)
03:05        unauthorized VPN account still enabled (IR07)
03:15        suspicious cloud trust change requires investigation (IR08)
04:00        host restored from trusted image (IR09)
04:15        host EDR healthy (IR10)
04:30        no primary IPv4 IOC attempts in observed window (IR11)
04:45        unexpected K8s CronJob template (IR12)
05:00        IPv6 flow logging unavailable (IR13)
05:15–05:30  VPN account and cloud trust remediated (IR14/IR15)
06:00        CronJob hypothesis still open (IR16)
~~~

Keep **facts** distinct from **hypotheses**: "CronJob template present with unknown owner" is an observed fact, whereas "CronJob is attacker persistence" is a hypothesis needing owner, change-audit, and payload verification. Never delete production CronJobs purely due to an unfamiliar name.

### 13.6. Simulated Decision Matrix

| Hypothesis | Existing Evidence | Missing Evidence | Status |
| --- | --- | --- | --- |
| **H1 host outbound service** | IR01/IR02, deny attempts, trusted rebuild | Config/image cross-check, post-restart/long-cycle watch | Partially addressed |
| **H2 VPN re-entry** | Account enabled IR07, revoked/readback IR14 | Negative auth test / audit window | Remediated, verify |
| **H3 cloud IAM trust** | Altered/unknown trust IR08, restored IR15 | Prior API-abuse / sibling grant review | Remediated, verify |
| **H4 K8s CronJob recurrence** | Unexpected template IR12, open IR16 | Owner/provenance/spec/remediation/trigger check | **Unresolved** |
| **H5 network bypass** | Firewall block / primary IPv4 flow | IPv6 / private routes / HA coverage | **Visibility gap** |
| **H6 IOC recurrence** | Zero new attempts on primary IPv4 brief window | Extended window, alternate destinations | Not sufficiently excluded |

**Never close the case purely because H1 got a clean rebuild** while H4/H5 stay unresolved or identity checks remain incomplete.

### 13.7. Suite of Safe Verification Checks

| ID | Synthetic Test / Scenario | Expected Judgment |
| --- | --- | --- |
| V01 | IOC outbound pre-containment | Detect event and attribute asset |
| V02 | Firewall block logged | Read back rule, approval, exact scope |
| V03 | IOC attempts post-block | Flag surviving mechanism attempting egress, not clean |
| V04 | Service removal lacking readback | Mark unverified |
| V05 | Trusted host image rebuild | Digest/provenance verified |
| V06 | Host EDR healthy post-restore | Record heartbeat and policy version |
| V07 | Zero IOC flows for 30 min on weekly task | Insufficient evidence |
| V08 | VPN account idle yet enabled | Re-entry capability survives |
| V09 | VPN revoked yet old tunnel active | Check session termination behavior |
| V10 | VPN revoked/readback + negative check | Verify in scope via test identity |
| V11 | Cloud trust policy edited | Audit role assumptions and scope |
| V12 | Cloud role fixed, other API keys unchecked | Residual risk persists |
| V13 | K8s Pod deleted, CronJob template survives | Controller can respawn persistence |
| V14 | CronJob removed in sandbox lab | Confirm controller doesn't recreate it |
| V15 | Signed image redeployed | Validate provenance and network behavior |
| V16 | IPv6 collector offline | Coverage gap, never "zero traffic" |
| V17 | Primary IPv4 flow healthy | Excludes secondary/VPN/IPv6 coverage |
| V18 | Public NAT IP fronts many Pods | Resolve event-time identity |
| V19 | DNS lookup to IOC with zero connection | Never claim C2 session occurred |
| V20 | Proxy log missing while CNI logs exist | Check bypass vs. exporter outage |
| V21 | Approved monitoring short beacon | Baseline as benign post-owner confirmation |
| V22 | Unexpected service respawns post-reboot | Reopen investigation, audit trusted build |
| V23 | Legitimate scheduled backup job | Never flag solely by periodicity |
| V24 | Stale access token used post-rotation | Audit revocation/TTL and caller source |
| V25 | New API key minted for unknown principal | Prioritize identity/control-plane triage |
| V26 | HA standby still holds old NAT allow | Partial fix until per-peer sync |
| V27 | Cloud SG closed while VPC peering remains open | Path hypothesis stays open |
| V28 | WAF blocks public route, direct origin reachable | Lock down backend access |
| V29 | Lab host scan spots listener | Check process/owner; not automatic IOC |
| V30 | Host shows zero listening ports | Doesn't rule out outbound-only persistence |
| V31 | Alert embeds raw token | Redact and treat as secondary exposure |
| V32 | Operator tests login using stolen credential | Reject test; use authorized test identity |
| V33 | Unapproved restart scheduled on critical prod | Abort; plan safe maintenance window |
| V34 | Block breaks legitimate app dependency | Narrow policy with risk review |
| V35 | Snapshot restored from tainted image | Insufficient integrity assurance |
| V36 | Known IOCs silent, new external host appears | Behavioral and owner review |
| V37 | Wrong timezone shifts post-T2 events | Normalize timestamps before judging |
| V38 | DNS DoH egress unmonitored | Flag limited DNS visibility |
| V39 | DR failover untested | Record residual risk and game-day owner |
| V40 | All mechanisms/readbacks/checks pass with bounded gap | Conditional sign-off with risk owner |

For V29 use strictly **approved localhost/lab endpoints**. Testing "no remaining persistence" **never requires offensive intrusion, live malware execution, or sending real payloads to the Internet**.

### 13.8. Decision Pseudocode

~~~text
function evaluateEradication(caseRecord, hypotheses, evidence):
    decision = "NOT_READY"
    unresolved = []

    for hypothesis in hypotheses:
        if not hasMechanismReadbackOrTrustedRebuild(hypothesis, evidence):
            unresolved.append(hypothesis.id + ": mechanism unverified")
        if not hasAccessPathAndIdentityReview(hypothesis, evidence):
            unresolved.append(hypothesis.id + ": re-entry path unknown")
        if not hasHealthyMultiSourceCoverage(hypothesis, evidence):
            unresolved.append(hypothesis.id + ": telemetry coverage gap")
        if hasConfirmedPostEradicationRecurrence(hypothesis, evidence):
            unresolved.append(hypothesis.id + ": recurrence detected")
        if missingRequiredTriggerBasedTest(hypothesis, evidence):
            unresolved.append(hypothesis.id + ": trigger not tested")

    if unresolved is empty and approvedBusinessTestsPass(evidence):
        decision = "READY_FOR_AUTHORIZED_SIGNOFF"

    return {
      "decision": decision,
      "unresolved": unresolved,
      "evidence_refs": collectRefsWithoutRawSecrets(evidence),
      "residual_risk": caseRecord.acceptedRiskRegister
    }
~~~

Pseudocode is not automated forensic judgment. Real sign-off weighs **evidence confidence**, legal/privacy rules, asset criticality, IAM vendor semantics, baselines, and safe test feasibility; automation supports analysts and commanders.

### 13.9. Deliverable Report Template

~~~text
Case: IR-NET-TRAINING-011
Primary question:
  Has network-enabled persistence been eradicated?

Evidence accepted:
  ...
Unknowns:
  ...
High-priority unresolved mechanisms:
  ...
Coverage:
  EDR ... / DNS ... / proxy ... / IPv4 ... / IPv6 ... / IAM ...
Positive/negative tests:
  ...
Current conclusion:
  Not ready for full sign-off because ...
Next owner/action/deadline:
  ...
Proposed triggers for reopening:
  ...
~~~

**Passing criteria:** cite at least **two verified proofs, two telemetry gaps, and one clear reason why IOC silence alone cannot declare cleanliness**, alongside a safe containment/verification plan.

## 14. Real-World Execution Runbook: From Containment to Sign-Off

### 14.1. Roles and Authorities

Persistence cases typically involve:

| Role | Responsibilities |
| --- | --- |
| **Incident commander** | Priorities, containment decisions, risk acceptance, sign-off |
| **SOC / DFIR analyst** | Hypotheses, timeline, evidence quality, forensic scoping |
| **Endpoint / EDR team** | Process/network artifacts, host integrity, rebuilds |
| **Identity / IAM team** | Accounts, sessions, keys, federation, token revocation |
| **Network / security team** | Firewall/VPN/DNS/NAT/route readbacks, segmentation checks |
| **Cloud / platform / K8s team** | Roles, controllers, templates, clusters, CNI/ingress |
| **Application owner** | Business flows, resource-level auth, SLOs, dependency maps |
| **Legal / privacy / compliance** | Evidence handling, notification and retention duties |
| **Change / recovery owner** | Rollbacks, rollouts, DR, monitoring handoff |

Exact splits vary per organization. **Actions affecting availability, credentials, evidence, or private data** demand explicit authority—never assume every responder may unilaterally alter production systems.

### 14.2. Phase A — Triage and Hypothesis Register

1. Log **alert/source/time**, sensor health, and attribution.
2. Map implicated assets/identities via **asset and network inventories**.
3. Construct timeline T0–T4 and **last known suspicious action**.
4. Enumerate explanatory mechanisms beyond raw IP IOCs.
5. Separate **network vs. host vs. identity vs. control-plane** surfaces.
6. Assess **asset criticality and active harm**.
7. Decide **what needs immediate containment** vs. cautious collection first.

Template:

~~~text
Hypothesis Register
H-01 service persists on host-027     OPEN
H-02 VPN account remains usable        OPEN
H-03 cloud role trust persists         OPEN
H-04 K8s CronJob can recreate agent    OPEN
H-05 direct NAT/IPv6 path exists       UNKNOWN

Each H contains:
  owner, asset scope, specific evidence required,
  confidence, remediation, validation and residual risk
~~~

### 14.3. Phase B — Containment

Under incident authority and business-impact balancing:

- **Isolate** hosts, segments, or workloads via EDR isolation, NetworkPolicies, or scoped firewalls.
- Block **known malicious egress targets** narrowly while tracking potential IOC rotation.
- Restrict **inbound VPN/SSH/RDP/management** or suspend implicated accounts/peers.
- Suspend/revoke **compromised identities, keys, and sessions** per provider and recovery needs.
- Freeze **unapproved config changes** while preserving control-plane audits.
- Halt **automated redeploys** of tainted images/templates without blindly wiping whole fleets.
- Keep approved **DNS, identity, telemetry, and critical recovery dependencies** alive.

**Network denies provide containment, never proof of eradication.** Surviving services keep trying and generate IOC-denied logs—valuable proof cleanup isn't done.

### 14.4. Phase C — Evidence-Driven Scope Expansion

Check:

1. Sibling hosts sharing credentials, images, processes, or hashes.
2. Linked identity, VPN, or cloud sessions.
3. Lateral movement / east–west flows leaving compromised sources.
4. Firewall/route/SG/VPC/VPN edits made during the incident window.
5. K8s controllers, CI pipelines, and DR backups capable of respawning footholds.
6. Secondary cloud regions, DR sites, tenants, and partner tunnels.
7. Disabled or uncollected monitoring/logging streams.

**Follow attack paths strictly within scope/authority**; whenever new environments surface, request scope expansion through the Incident Commander.

### 14.5. Phase D — Eradication

Focus on:

- Removing/disabling **verified unauthorized startups, services, jobs, and listeners** or rebuilding from trusted images.
- Revoking/stripping **unapproved accounts, keys, refresh sessions, service principals, and VPN peers**.
- Resetting **IAM trusts, admin RBAC, K8s controllers/templates, and network appliances** to approved states.
- Closing **firewall/NAT/route/DNS/proxy/management ACLs** offering re-entry paths.
- Rotating **all implicated secrets** in scope—never rotate one password while leaving API keys untouched.
- Verifying deploy/backup pipelines won't respawn legacy artifacts.
- Protecting **logs/monitoring** and relying on evidence references.

**Never delete unfamiliar artifacts solely because their names look odd**; verify via findings and take forensic copies prior to removal unless emergency danger forbids delay.

### 14.6. Phase E — Recover From a Trusted State

Options:

| Condition | Strategy |
| --- | --- |
| Host integrity credible; mechanism narrow and mapped | Targeted cleanup + readback + monitoring |
| Privileged compromise or EDR tampered | Trusted rebuild/reimage + credential reissue |
| Cloud IAM / control plane altered | Reset trusts/permissions, audit linked resources |
| K8s image / controller affected | Rebuild/redeploy from approved digest and clean templates |
| Firewall / router admin compromised | Vendor-supported integrity recovery, policy restore + credential rotation |
| VPN / identity federation compromised | Revoke/rotate sessions/keys/trusts, enforce MFA/least privilege |
| DR / backup artifact suspected tainted | Verify provenance and restore point before use |

Restore with **baseline segmentation, host hardening, MFA, full logging, and certificate verification**—never deploy a "temporary allow-all" shortcut without formal risk review.

### 14.7. Phase F — Per-Hypothesis Verification Checklist

For each hypothesis H:

1. **Owner confirms exactly which mechanism was removed, rebuilt, or revoked**, attaching proof.
2. Read back **live running state** from an independent source where feasible.
3. Verify related **identities, sessions, and access paths**.
4. Test **live network reachability** at actual enforcement boundaries.
5. Correlate post-T2 host/flow/DNS/IdP/cloud telemetry.
6. Run safe **trigger checks** if feasible (controlled restart, redeploy, rotation, DR drill).
7. Run **positive business checks** and **negative unauthorized-access checks**.
8. Record **coverage, confidence, and unknowns**.
9. If suspicious post-remediation attempts continue, loop back to scoping/eradication.

### 14.8. Phase G — Conditional Sign-Off

Sign-off requires:

~~~text
Case ID: ...
Incident commander: ...
Scope of assets/identities/networks: ...
Known mechanisms eradicated: yes/no/partial
Trusted rebuild/restore evidence: ...
Credential/identity revocation state: ...
Network path and route verification: ...
Activity monitoring since T2: ...
Coverage and missing sensors: ...
Trigger-based tests: completed / deferred and why
Business positive/negative tests: ...
Residual risks and risk acceptances: ...
Owners and follow-up dates: ...
Reopen triggers: ...
Decision: return to service / hold isolation / partial return
~~~

**"Return to service" is an explicit risk-managed decision**, not absolute certainty that every conceivable persistence trick is absent. Unresolved high-risk mechanisms or high-privilege exposures generally demand **hold isolation** or tightly bounded partial recovery.

### 14.9. Phase H — Enhanced Monitoring

Post-recovery:

- Expand **monitoring coverage** across implicated hosts, identities, and paths for an explicit term.
- Track **failed re-entry attempts** and any newly issued credentials/trusts.
- Alert if removed **services, tasks, controllers, routes, or SG rules** reappear.
- Re-baseline processes and flows after every deploy or restart.
- Watch **direct egress, alternate DNS, IPv6, VPN, and DR paths**.
- Monitor **collector health**, not just IOC hit counts.
- Schedule **periodic owner reviews** to close residual risks once verified.

### 14.10. When Must an Investigation Reopen?

Reopen or file a fresh incident if:

1. Any removed mechanism respawns.
2. A revoked identity or credential authenticates successfully.
3. Unapproved **remote sessions, VPN peers, or IAM grants** appear.
4. Stale Pods, controllers, or images redeploy post-cleanup.
5. Credible behavioral/known C2 traffic resumes with clear process lineage.
6. Firewalls, proxies, NAT, or routes drift outside baseline.
7. Critical sensors **lose coverage** or show unauthorized tampering.
8. Fresh evidence proves **broader incident scope** than estimated.

A single alert might be a false positive—yet **never dismiss it** solely because the ticket closed. Triage on evidence and adjust confidence.

## 15. Threat Modeling and Common False-Assurance Failure Modes

### 15.1. STRIDE During Post-Incident Verification

| STRIDE | Example Residual Risk | Countermeasure |
| --- | --- | --- |
| **Spoofing** | Impersonating valid principal via surviving token | Revoke/rotate, IdP audits, strong identity binding |
| **Tampering** | Altering host logs, EDR config, firewall readback, or CI templates | Independent telemetry, config integrity, restricted admin |
| **Repudiation** | Re-entry via unattributed shared VPN login | PAM/session logs, MFA, individual identities |
| **Information disclosure** | Stealing secrets over restored egress routes | Least privilege, DLP, egress allowlists, resource audits |
| **Denial of service** | Containment blocking DNS, identity, or business flows | Narrow denies, SLO monitoring, staged recovery plans |
| **Elevation of privilege** | Surviving cloud roles or ClusterRoleBindings | IAM/RBAC diffs, key rotation, admission guards |

### 15.2. Common Failure Modes Matrix

| ID | Pitfall | Why Conclusion Fails | Required Action |
| --- | --- | --- | --- |
| PF-01 | Zero IOC traffic for 15 min → clean | Dormant or scheduled mechanism | Inspect configs + right-sized window |
| PF-02 | Firewall blocks target → clean | Host process still attempting | Remove host persistence + readback |
| PF-03 | Host reimaged → clean | Identity/routes/CI still altered | Audit shared control planes |
| PF-04 | Pod deleted → clean | Deployment/CronJob respawns it | Audit owners/controllers/images |
| PF-05 | Password changed → clean | Refresh tokens/SSH keys/VPN sessions survive | Revoke every implicated auth path |
| PF-06 | Zero DNS queries → clean | Cached answers, direct IP, DoH | Combine EDR/flows and resolver governance |
| PF-07 | Zero proxy hits → clean | Direct NAT, VPN, secondary NIC | Audit alternate paths, CNI, cloud flows |
| PF-08 | Cloud SG denies → inbound closed | Alternate SG, route, or IPv6 path open | Check effective graph and multi-path probes |
| PF-09 | Firewall rules clean → appliance clean | Firmware, AAA, or admin account tainted | Check device integrity and credentials |
| PF-10 | Zero IDS alerts → clean | Signature blind spots or encryption | Behavioral + host telemetry |
| PF-11 | EDR healthy on 1 host → cluster clean | Other hosts blind/unmonitored | Track asset coverage denominator |
| PF-12 | Token expired → risk over | Refresh grants or replay windows left | Full identity/audience/scope audit |
| PF-13 | One negative test PASS → all blocked | Only checked one source/path | Run multi-path/identity matrix |
| PF-14 | Zero active sessions → no persistence | Re-entry capability needs zero traffic | Audit IAM/VPN/SSH/configs |
| PF-15 | App emits 403 → network blocked it | Traffic reached app before AuthZ denial | Separate network vs. app layers |
| PF-16 | IOC domain purged → all hosts safe | Rotated IOCs or remaining host implants | Check underlying mechanisms |
| PF-17 | Suspect process name gone → binary gone | Binary renamed or hidden | Verify integrity / trusted rebuild |
| PF-18 | Collector silent → zero activity | Sensor crashed or tampered | Check heartbeats and peer telemetry |
| PF-19 | DR site quiet → safe | Dormant standby environment | Audit DR configs and run game days |
| PF-20 | Full firewall rollback post-fix | Wipes emergency containment denies | Diff narrowly and re-test |
| PF-21 | Cloud IAM readback OK | Pre-existing tokens/grants survive | Verify vendor session/token lifetimes |
| PF-22 | Host startup entries clean | App or orchestrator cron still runs | Inventory multi-layer triggers |
| PF-23 | Shared NAT IP = single compromised Pod | Shared egress / IP reuse | Map exact event-time identity |
| PF-24 | Same hostname = same backend | CDN/multi-tenant/DNS drift | Check peer cert identity and app audits |
| PF-25 | Zero false positives = perfect detection | Ignores blind spots and misses | Test coverage against realistic corpora |
| PF-26 | Raw PCAP pasted into public ticket | Secondary credential/privacy breach | Use restricted forensic stores |
| PF-27 | Allowed app works → persistence gone | Positive tests never prove negative blocks | Pair positive and negative tests |
| PF-28 | Account disabled while webhook stays active | SaaS tokens/connectors persist | Audit full SaaS integration registry |
| PF-29 | HA peer A fixed, peer B ignored | Failover restores tainted route | Read back every HA member |
| PF-30 | CMDB tracks only primary region | Secondary cloud region bypassed | Maintain cross-region inventory |

### 15.3. Defensive Verification Tree

~~~mermaid
flowchart TD
  ROOT["Post-incident access can return"] --> M{"Residual mechanism"}
  M --> HOST["Host startup / process\nor affected restore image"]
  M --> ID["VPN/SSH/IAM/refresh token\nor delegated trust"]
  M --> NET["Firewall/NAT/route/DNS\nor alternate egress"]
  M --> CLOUD["Cloud/K8s/CI controller\nrecreates access"]
  HOST --> A["Trusted rebuild + EDR\nprocess/socket and trigger checks"]
  ID --> B["Identity inventory, revoke,\naudit and negative tests"]
  NET --> C["Semantic readback, route graph,\nsegmentation and flow validation"]
  CLOUD --> D["Template/IaC/role audit,\nreconciliation and DR tests"]
  A --> E["Evidence-based sign-off\nwith scope/coverage/residual risk"]
  B --> E
  C --> E
  D --> E
~~~

This tree guides **defensive verification** and never substitutes for forensic analysis. Real compromises combine **host tasks, stolen tokens, and cloud route drift**, requiring independent validation of every branch.

### 15.4. Limiting Blast Radius When Full Exclusion Isn't Possible Yet

When business urgency forces recovery before closing every verification thread:

- Enforce tight **network segmentation** avoiding unrestricted ingress or egress.
- Apply **least-privilege IAM**, short-lived tokens, MFA, and scoped service accounts.
- Keep **application/resource authorization** strong independently of network position.
- Enforce egress allowlists, approved DNS resolvers, and watch alternate routes.
- Heighten **logging, EDR, and SIEM alerting** backed by on-call response.
- Restrict **admin/management access** from unapproved origins.
- Bind every temporary exception to an **expiration and owner**.
- Record formal **risk acceptance** with clear reopen triggers.

**Compensating controls never convert an unremoved mechanism into "eradicated."** They merely bound exploitation while investigation and hardening finish.

## 16. Practical Scenarios: Distinguishing Persistence, Re-Entry, and Blind Spots

### Scenario A — Beacon Disappears After Firewall IP Block

Post-incident, the firewall blocks an IOC IP and dashboards show zero `ALLOW` sessions. However, firewall **`DENY` counters tick up periodically** from the quarantined host.

**Analysis:** containment severed the traffic path, yet a **host process/scheduler keeps attempting connections**. Map process–socket lineage, remove the mechanism, or run trusted remediation. Never close the case simply because allowed proxy traffic stopped.

### Scenario B — Silent Because the Scheduled Task Runs Weekly

EDR spotted a malicious job during the compromise, yet monitors watch only 24 hours post-cleanup and see zero traffic—missing that the job fires only on weekends.

**Analysis:** verify **task definitions, owners, registered schedulers, and trusted builds**, not passive network counters alone. Test triggers inside authorized maintenance/sandboxes or log residual risk until the next scheduled cycle—never launch a suspect job on production "to see what it does."

### Scenario C — Compromised VPN Account Still Logs In

The initial host was reimaged and IOC destinations blocked, yet a shared VPN account remains active without MFA resets, session revocation, or tightened management ACLs.

**Analysis:** this creates **host-independent re-entry capability**. Audit principal owners, session revocations, keys, MFA/PAM, and VPN policies; validate with an authorized test identity. Reimaging hosts alone never warrants sign-off.

### Scenario D — Stale SSH Key Survives in Bastion

Responders changed the Linux server password, leaving an unauthorized SSH `authorized_keys` entry active for a user allowed through the bastion.

**Analysis:** password resets do not revoke SSH keys. Inventory keys and fingerprints, trace creation source, revoke keys/trusts, and audit privileges while preserving approved automation keys.

### Scenario E — Cloud IAM Trust Still Mints Fresh Tokens

Static access keys were revoked, yet an IAM role trust policy still lets an external account or unapproved service principal assume the role. Cloud audit shows zero API calls for 3 hours.

**Analysis:** **privilege re-minting capability** remains live. Inspect IAM role trusts, federation conditions, audiences, and callers; restore approved policies, verify readbacks, and monitor token issuance—three quiet API hours prove nothing.

### Scenario F — Infected Kubernetes Pod Deleted While CronJob Survives

An operator deletes a Pod emitting suspicious traffic, leaving its CronJob spec referencing the tainted image digest ready to spawn an identical Pod at the next schedule.

**Analysis:** Pods are ephemeral instances while controllers/templates persist. Inspect CronJob owners/configs, image provenance, schedules, RBAC, and egress; remediate under approval and verify the controller stops respawning unauthorized Pods.

### Scenario G — `hostNetwork` DaemonSet Bypasses Mesh Visibility

Application Pods sit behind NetworkPolicies and sidecar proxies, yet a node-level `hostNetwork` DaemonSet sends outbound traffic invisible to the app proxy.

**Analysis:** zero sidecar logs never means zero egress. Check host-level CNI/EDR/socket inventories, DaemonSet specs, VPC flows, and egress firewalls against approved node agents—while avoiding assuming all `hostNetwork` flows are malicious.

### Scenario H — Standby HA Firewall Retains Stale NAT Rule

The active firewall was cleaned, yet the standby peer failed to sync and still exposes an admin port-forward. Dashboards only display active config.

**Analysis:** remediation is incomplete. Read back **every HA member and VDOM/context**, verifying sync and planned failover posture. Never fail over production unapproved; enforce containment at adjacent layers until peers align.

### Scenario I — Unowned Partner VPN Tunnel Found

A quiet site-to-site VPN tunnel lingers post-incident outside the asset inventory. One engineer proposes deleting it immediately as "persistence."

**Analysis:** establish the **business owner, remote peer, encryption/identity config, approved change records**, and associated routes first. Disable under IR authority if unauthorized; update inventories and monitoring if it is a legitimate DR link—never sever business connectivity blindly without verification.

### Scenario J — DNS IOC Purged Yet Direct-IP Flows Continue

Operations removes a malicious resolver override. DNS logs go silent, yet EDR and firewalls record connections straight to the old IP.

**Analysis:** the process relies on **cached DNS or hardcoded IP addresses**; fixing DNS leaves the outbound implant intact. Trace process–socket bindings and schedulers, enforce egress blocks, and confirm zero post-eradication attempts.

### Scenario K — DoH Bypass Leaves DNS Logs Blind

Managed resolvers stop seeing the suspect domain, yet workloads hold outbound HTTPS flows to an unapproved resolver or bypass DNS collectors entirely.

**Analysis:** a DNS blind spot—either benign SDK behavior or ungoverned resolution. Inspect originating process/owner, egress allowlists, DoH/DoT controls, and flow telemetry without declaring C2/exfiltration solely from HTTPS to a resolver.

### Scenario L — HTTPS to Shared CDN IP Flags False Positives

Firewalls flag an IOC IP hosted on a major CDN shared by legitimate business apps, triggering alerts blaming every host as infected.

**Analysis:** shared CDN IPs cause noisy false positives. Correlate process owners, HTTP hostnames/TLS SNI where permitted, DNS/recipient identities, request behavior, and baselines—never blackhole an entire CDN on production without impact analysis.

### Scenario M — Post-T2 Flow Was Actually a Pre-T2 Session

Firewall byte counters advance after adding a deny rule, yet the flow's start timestamp precedes containment. Responders fear the implant is still making new connections.

**Analysis:** distinguish **established long-lived sessions** from **fresh connection attempts** and stateful re-evaluation behavior. When containment requires severing live sockets, terminate strictly targeted sessions under IR authority rather than flushing the whole state table impulsively.

### Scenario N — Revoked IAM Token Triggers App Auth Errors

Post-rotation, a service keeps retrying an expired/revoked token and logs repeated auth failures with zero successes.

**Analysis:** could be a **stale legitimate cache** or an uncleaned persistent process; locate the caller process and fix secret distribution. **Auth failures** confirm rejection at the provider, yet the **originating caller** still needs resolution.

### Scenario O — Primary Region Clean While DR Backup Holds Old Bootstrap

Primary systems are cleanly rebuilt; the dormant secondary region still holds an old backup image with tainted startup scripts. Zero anomalous DR traffic exists.

**Analysis:** DR poses **latent persistence risk** upon failover/restore. Audit DR image provenance, launch templates, and secrets, testing safely in approved game days. Never sign off "all environments clean" solely from primary telemetry.

### Scenario P — Unexpected Inbound Reaches API, Receives HTTP 403

Firewall `ALLOW` passes a connection from a partner subnet to an internal API, where AuthZ returns HTTP 403. An initial report labels it "confirmed data breach."

**Analysis:** evidence shows **network exposure** or unauthorized probing, yet **resource access failed** per available records. Audit auth logs, request IDs, direct-origin vs. gateway paths, and backend activity; contain the unintended network path without overstating breach impact.

### Scenario Q — Legitimate Health Agent Beacons Like Malware

EDR observes a health agent sending vendor HTTPS traffic every 15 minutes both before and after the incident.

**Analysis:** regularity does not prove C2. Verify signer/hash, installation owner, fleet baselines, and contract/telemetry endpoints. Record an approved baseline exception with owner rather than blindly allowlisting bare process names.

### Scenario R — Public Cloud SG Closed While Peered VPC Path Stays Open

Security locks down Internet-facing SG ingress on a VM, leaving a peered partner VPC route/SG attachment open. Negative checks only ran from the public Internet.

**Analysis:** test a **complete path matrix** spanning Internet, private peers, VPNs, management subnets, and IPv4/IPv6. Public negative tests cannot certify private inbound blocks; inspect effective attachments and backend IAM.

### Scenario S — EDR Goes Dark Right After Cleanup

A host generates zero alerts after T2, yet its final EDR heartbeat occurred before T2 and the service shows stopped.

**Analysis:** report **insufficient coverage**, never "clean." Restore the agent or collect independent forensic/read-only proof; if privileged tampering is suspected, pursue a trusted rebuild.

### Scenario T — SIEM Misattributes Old Flow via Recycled Pod IP

A pre-T2 flow came from Pod IP `10.244.2.11`. That Pod was deleted and a new Pod got the IP later; SIEM labels the old flow with the new Pod's name.

**Analysis:** classic IP-reuse misattribution. Join against **event-time Pod UID/IPAM records, node, and NAT mappings**—never quarantine a fresh innocent workload over an IP collision.

### Scenario U — Dormant Reverse-Proxy Route With Zero Traffic

A reverse proxy preserves a legacy route pointing to an internal management backend with zero recent hits. Flow logs sit quiet.

**Analysis:** **latent inbound access** survives; diff/read back proxy configs and backend origin ACLs to prove removal/hardening. Safe authorized probes can verify blocked status without scanning out-of-scope targets.

### Scenario V — Log Destination Redirected to Hide Edits

Control-plane logs show firewall syslog forwarding redirected to an unapproved sink, blinding SOC SIEM to recent policy edits.

**Analysis:** possible **evidence tampering or telemetry suppression**. Preserve controller/PAM snapshots, verify source integrity, read back logging destinations, and rotate credentials—never mistake SIEM silence for zero changes.

### Scenario W — CI Runner Retains Rights to Push Tainted Image

Hosts rebuilt cleanly, yet a CI runner holding over-broad tokens and an unprotected branch can still deploy tainted images.

**Analysis:** persistence may sit in the **software supply chain**. Audit repo protections, CI jobs, provenance, deployed digests, and image signatures; rotate runner secrets and watch GitOps reconciliations.

### Scenario X — Claiming "100% Clean" Despite Blind IPv6 / DoH / DR

SOC observes zero IOC hits on IPv4 egress proxies over 24 hours while dual-stack IPv6, DoH egress, and DR regions lack monitoring.

**Analysis:** limit claims to **"no recurrence observed on IPv4 proxy path."** Document residual risks, owners, due dates, and whether Tier-0 assets must hold isolation until visibility expands.

### Scenario Y — Reimaging One Host Misses Peer Compromised via Shared Credential

A compromised service account accessed multiple hosts. Host A gets rebuilt, yet IdP audits reveal the same principal authenticating from un-scoped Host B.

**Analysis:** switch to **identity-centric scoping** covering grants, authorized/unauthorized activity, and every host holding that secret. Revoke/rotate broadly and inspect peer hosts before closing.

### Scenario Z — Full Firewall Rollback Reopens C2 Path

Operations rolls back an entire firewall snapshot to fix an outage, accidentally deleting an emergency IOC block added during IR.

**Analysis:** rollbacks must account for **intervening security changes**, especially active containment. Diff narrowly, read back effective rules, run negative checks, and keep sources of truth synced.

## 17. Acceptance Checklist for "No Remaining Network Persistence"

### 17.1. Scoping and Hypotheses

- [ ] Incident case ID, commander, owners, impacted services, and severity are clear.
- [ ] T0 (detection/last suspect event), T1 (containment), T2 (eradication), T3 (recovery), T4 (monitoring/sign-off) logged in UTC.
- [ ] Inventory covers in-scope **hosts, Pods, VPN, network gear, cloud accounts, clusters, IAM, SaaS links, and DR**.
- [ ] Each hypothesis lists **mechanism, access path, required evidence, owner, and status**.
- [ ] Scope expanded across shared credentials, templates, and lateral paths where evidence warrants.
- [ ] Out-of-scope systems explicitly noted rather than assumed safe.
- [ ] Evidence copies meet chain-of-custody and privacy rules.

### 17.2. Host and Workload Integrity

- [ ] Known unauthorized services, tasks, and startup items removed or hosts rebuilt from trusted images.
- [ ] **Running services, scheduled tasks, listeners, and process–socket states** read back.
- [ ] Process lineage, signatures, and image digests checked against baselines where needed.
- [ ] EDR agents **healthy** with active post-recovery heartbeats and policy versions.
- [ ] No respawn observed after appropriate controlled restart, redeploy, or trigger checks.
- [ ] For privileged compromises, **trusted rebuild/reimage** completed or in-place rationale formally accepted.
- [ ] Secrets/credentials reachable by affected hosts reviewed and rotated/revoked in scope.
- [ ] Neither zero listeners nor zero active sockets treated as standalone proof.

### 17.3. Identity, VPN, and Remote Access

- [ ] Unauthorized accounts, SSH keys, admin groups, and VPN peers/profiles audited.
- [ ] Related passwords, API keys, refresh tokens, certs, cloud keys, and delegated grants handled.
- [ ] **Active session / revocation semantics** verified per identity/VPN/app provider.
- [ ] Federation trusts, role-assumption policies, and token audiences/scopes verified.
- [ ] Remote-access ACLs, management subnets, bastions, PAM, and AAA match approved baseline.
- [ ] Negative auth/path checks run strictly with **authorized test identities**, never suspect credentials.
- [ ] Auth, cloud, and VPN logs span the follow-up window with healthy collectors.
- [ ] Unrevocable token TTLs or lingering refresh paths logged as residual risks.

### 17.4. Network Configuration and Reachability

- [ ] Firewall ingress/egress rules, address/service groups, schedules, ordering, and inspection profiles read back.
- [ ] NAT/port forwarding, routes/PBR/VRFs, VPC peering, VPN, and cloud SG/NACL links show zero unauthorized paths.
- [ ] DNS records, forwarders, proxies, PACs, resolver policies, and dynamic updaters checked.
- [ ] HA/DR peers share **approved effective revisions** without hidden legacy peers.
- [ ] Egress proxy, SWG, IDS/IPS, DLP, WAF, and mesh controls cover intended paths properly.
- [ ] Direct-to-origin, direct Pod IPs, `hostNetwork`, secondary NICs, and dual-stack IPv4/IPv6 checked.
- [ ] UDP/QUIC/DoH/DoT and non-HTTP traffic governed per use case.
- [ ] Fresh negative tests **prove denied paths**, paired with positive business tests.
- [ ] Live stateful sessions and NAT mappings checked when immediate containment is needed.
- [ ] Rule/route exceptions carry owners, scopes, expirations, and review dates.

### 17.5. Cloud, Kubernetes, and CI/CD

- [ ] Cloud IAM roles, trusts, access keys, and multi-account/region audits reviewed.
- [ ] Instance launch templates, user-data, and scheduled functions/jobs checked.
- [ ] Relevant K8s **Deployments, DaemonSets, CronJobs, controllers, operators, and admission webhooks** read back.
- [ ] Image digests, signing, provenance, and registry ACLs verified.
- [ ] Workload ServiceAccounts, RBAC/ClusterRoles, secret mounts, and projected tokens checked.
- [ ] NetworkPolicy, CNI, Ingress, Gateway, LoadBalancer, and NodePort paths won't re-expose access.
- [ ] GitOps, CI runners, permissions, and pipelines cannot redeploy tainted artifacts.
- [ ] DR/backup images, configs, and snapshots validated against trusted restore points.
- [ ] Deleting a single Pod or VM never used as proof the entire control plane is clean.

### 17.6. Telemetry and Observation Windows

- [ ] EDR/host process–socket logs captured across all scoped assets or documented exceptions logged.
- [ ] DNS/managed resolver and proxy/SWG logging coverage verified.
- [ ] Firewall, NAT, VPC, CNI, IDS/IPS, and flow logs carry event-time attribution on key paths.
- [ ] IdP, VPN, PAM, cloud, and K8s admin audits retained and correlatable.
- [ ] **Collector heartbeats, ingest lag, clock skew, retention, and sampling** evaluated.
- [ ] Observation window sized to **duty cycles, triggers, token TTLs, and risk tiers**—not an arbitrary hour count.
- [ ] Blind paths (IPv6, DoH, secondary networks, DR) carry owners and compensating controls.
- [ ] Zero recurring activity for known mechanisms within **declared monitored scope**.
- [ ] Absence never claimed for unmonitored paths.

### 17.7. Evidence Grading and Sign-Off

- [ ] Every hypothesis evaluates **mechanism removal, access path, activity, and durability** separately.
- [ ] **Blocked attempts**, **live connections**, **re-entry capabilities**, and **confirmed unauthorized actions** distinguished.
- [ ] False-positive sources and benign scheduled traffic validated with owners/baselines.
- [ ] Missing/ambiguous proof marked **unknown**, never padded as PASS.
- [ ] Unresolved high-risk persistence kept open or isolated appropriately.
- [ ] Residual risks assigned **risk owners, approvals, due dates, and compensating controls**.
- [ ] Explicit **reopen triggers** and on-call runbooks active.
- [ ] Return-to-service carries **IC, application-owner, and security sign-off** per policy.
- [ ] Report omits raw credentials, private keys, and sensitive PCAPs outside secure stores.

### 17.8. Per-Layer Acceptance Table

| Layer | Minimum Evidence | Pass Condition |
| --- | --- | --- |
| **Host integrity** | Trusted image/config + process/service/scheduler readback | Zero known mechanisms; in-scope host integrity assured |
| **Identity re-entry** | IAM/VPN/SSH/OAuth audit + revocation states | Unauthorized principals/keys/grants hold zero rights |
| **Network path** | Firewall/NAT/DNS/VPN/route snapshots + tests | Out-of-policy paths unreachable |
| **Control plane** | Cloud/K8s/CI/GitOps diffs + audits | Templates/roles/controllers cannot respawn footholds |
| **Activity** | Correlated post-T2 EDR/DNS/proxy/flow/IdP logs | Zero recurrence inside covered telemetry |
| **Durability** | Approved restart/redeploy/failover/trigger checks | Known mechanisms stay absent |
| **Business recovery** | Positive connectivity, health, SLO, and auth checks | Normal workflows succeed without weakening security |
| **Telemetry** | Source inventory, heartbeats, clock/retention checks | Gaps remediated or accepted by authority |
| **Evidence handling** | Secure refs, hashes, audits, redaction | Preserved cleanly with zero secondary leaks |
| **Sign-off** | Hypotheses, confidence, risks, owners/dates | Recovery decision grounded in evidence |

**One PASS row never offsets a critical FAIL row.** For instance, **rebuilding the host** cannot justify closing the case if **an unauthorized VPN user can still log in**. Mark unverified rows **NOT TESTED / UNKNOWN** with reasons.

### 17.9. Sample Verification Sign-Off Record

~~~yaml
case_id: IR-NET-TRAINING-011
asset_scope:
  - host-027
  - vpn-gw-01
  - k8s-cluster-a
identity_scope:
  - svc-orders
  - vpn-legacy-operator
  - deploy-agent
known_persistence_hypotheses:
  total: 5
  verified_resolved: 3
  pending: 2
controls:
  trusted_rebuild: verified
  identity_revocation: partial
  network_path_tests: partial
  data_plane_telemetry: limited
  controller_templates: unverified
decision: HOLD_SIGNOFF
evidence:
  - forensic-ref-001
  - identity-audit-ref-002
open_items:
  - owner: platform-security
    issue: unexpected_cronjob_template
    status: investigating
  - owner: network-security
    issue: ipv6_flow_coverage
    status: incomplete
synthetic: true
~~~

**Intentionally holds `HOLD_SIGNOFF`:** despite several passing controls, persistence cannot be cleared while an unowned CronJob and blind IPv6 path remain open.

## 18. Design Exercise and Review Questions

### 18.1. Architecture Exercise: Certifying Cleanliness After a Network Incident

Suppose an organization runs:

~~~text
Production:
  - Two datacenter regions with HA firewalls
  - Site-to-site VPNs and remote-user VPN gateways
  - A cloud Kubernetes cluster, plus one DR cluster
  - Orders API, Payments API, database and object storage
  - Central DNS, SWG/egress gateway, IDS/IPS and SIEM
  - Cloud IAM, PAM/SSO and workload identities

Incident:
  - Repeated outbound HTTPS from one VM
  - Unknown privileged service found by EDR
  - VPN service account potentially compromised
  - Cloud audit shows IAM trust change
  - One K8s CronJob template cannot be attributed
  - Firewall block stops external sessions, but some denied
    attempts continue after containment

Recovery:
  - VM reimaged from verified baseline
  - Known IOC blocked
  - Password changed, some active sessions not reviewed
  - Primary IPv4 egress proxy shows no new IOC traffic
  - Secondary region and IPv6 paths not yet covered
~~~

**Requirements:**

1. Draw the **trust-boundary map**: hosts, identities, VPN, firewalls, K8s/CI, cloud control plane, DNS/proxy/DR.
2. Formulate at least **six hypotheses** covering persistence or re-entry.
3. For each hypothesis, specify **mechanism evidence, access-path evidence, activity evidence, durability test, and owner**.
4. Plot timeline T0–T4, separating **containment applied** from **eradication verified**.
5. Explain why **continued firewall DENY hits** point to lingering host mechanisms.
6. Design checks for **VPN/SSO/OAuth/API sessions, keys, SSH access, and IAM federation** without exposing secrets.
7. Audit **firewall/NAT/route/SG/VPC peering**, HA/DR parity, and IPv4/IPv6.
8. Audit **Kubernetes Deployments/DaemonSets/CronJobs, image digests, RBAC, and CI/GitOps**.
9. Join EDR process–sockets with DNS/proxy/NAT flow logs across NAT translations.
10. Build the **observability coverage matrix** and fallback plan when collectors go dark.
11. Design **positive tests** for valid business flows and **negative tests** for unauthorized remote entry.
12. Size **monitoring windows and trigger checks** around longest likely cron schedules and credential TTLs.
13. Write detections for **IOC recurrence, new targets, respawned services, unexpected IAM grants, and controller redeploys**.
14. Plan **isolation/rebuild/rotation** without breaking critical business dependencies.
15. Write a **risk acceptance register** for untestable gaps alongside reopen triggers.
16. Define when **conditional return to service** is justified vs. mandatory **`HOLD_SIGNOFF`**.
17. Draft a 1-page report separating **facts vs. interpretations vs. unknowns**.
18. Propose postmortem hardening across **segmentation, logging, IAM, and supply-chain controls**.

**Pass criteria:** never rely solely on "zero C2 traffic"; address **host mechanisms, identities, network paths, cloud controllers, and temporal coverage**, stating confidence limits and owners for every open hypothesis.

### 18.2. Self-Check Questions

**Q1.** What is network-based persistence?

*Hint:* Mechanisms allowing an actor to retain or re-establish access or connectivity over the network, not always generating continuous traffic.

**Q2.** Are C2 and persistence synonymous?

*Hint:* No. C2 is command-and-control communication; persistence is retaining/re-establishing access, which may need zero regular beacons.

**Q3.** Why doesn't firewall blocking an IOC prove eradication?

*Hint:* The underlying process, service, or identity may survive and keep attempting connections despite network drops.

**Q4.** What do persistent firewall DENY hits after containment suggest?

*Hint:* A live local mechanism keeps initiating connections; investigate host process–sockets and schedulers.

**Q5.** Why is a few minutes of quiet IOC domains insufficient?

*Hint:* Scheduled triggers, DNS caches, rotated targets, offline hosts, or telemetry blind spots.

**Q6.** Which three sources link a process to an outbound network connection?

*Hint:* EDR process/sockets, DNS client/proxy logs, and event-time-matched firewall/CNI/NAT flows.

**Q7.** Why is a bare process name weak evidence?

*Hint:* Binaries get renamed or signed binaries abused; verify lineage, hashes, and provenance.

**Q8.** Does "no listening ports" rule out outbound persistence?

*Hint:* No. Outbound-only beacons and cloud/identity re-entry need zero local listeners.

**Q9.** Does rebuilding a host from a golden image neutralize a stolen VPN token?

*Hint:* No. Identity, VPN, and refresh sessions must be audited and revoked independently.

**Q10.** Does changing a password automatically revoke all SSH keys?

*Hint:* No. Inventory keys, revoke unauthorized ones, and audit bastion/sshd access.

**Q11.** Why does an idle enabled VPN account still pose residual risk?

*Hint:* It preserves re-entry authentication capability even with zero current sessions.

**Q12.** How must OAuth refresh tokens and consent grants be treated?

*Hint:* As credential/authorization paths capable of minting fresh sessions; check issuer revocation and scopes.

**Q13.** Is revoking cloud access keys enough if an IAM role trust remains widened?

*Hint:* No. Unauthorized principals can still assume the role to mint fresh short-lived tokens.

**Q14.** Is deleting an infected Pod enough when its CronJob/Deployment uses the old template?

*Hint:* No. Controllers recreate matching Pods automatically; audit specs, image digests, and GitOps.

**Q15.** Why can a `hostNetwork` DaemonSet create a blind spot?

*Hint:* It often operates outside sidecar proxies and Pod-level CNI enforcement/capture hooks.

**Q16.** Does a clean firewall running config prove router/firewall firmware integrity?

*Hint:* No. Privileged compromise demands vendor-supported firmware/integrity recovery as well.

**Q17.** Does a public NAT IP uniquely identify one Pod?

*Hint:* No. Correlate NAT tuples/ports/timestamps with event-time Pod UID/IPAM allocations.

**Q18.** What can a quiet DNS log for an IOC miss?

*Hint:* Direct-IP connections, cached records, alternate resolvers, DoH/DoT, or dormant processes.

**Q19.** Does encrypted TLS flow metadata reveal payload intent?

*Hint:* No. Pair flow metadata with host process lineage and endpoint/resource audits.

**Q20.** Why can HTTPS hits to an IOC-matched CDN IP be false positives?

*Hint:* Multi-tenant CDN hosting shares IPs across benign domains; check hostnames, peer certs, and process owners.

**Q21.** If a data-plane negative test is blocked by a cloud SG, does that prove the WAF also blocks it?

*Hint:* No. It proves end-to-end denial at the outer layer only; verify WAF rules directly if testing WAF enforcement.

**Q22.** How does dormant post-containment persistence differ from active C2?

*Hint:* Dormant mechanisms stay quiet until triggered, yet retain full re-activation capability.

**Q23.** Why inspect Cloud/Kubernetes control planes even after reimaging VMs?

*Hint:* Compromised IAM trusts, controllers, templates, or routes recreate footholds automatically.

**Q24.** Are "zero EDR alerts" trustworthy when agent heartbeats also vanished?

*Hint:* No. That indicates a visibility gap; restore sensors and check independent sources.

**Q25.** What should determine monitoring-window duration?

*Hint:* Duty cycles/triggers, token lifetimes, business schedules, risk tiers, and verified collector coverage.

**Q26.** Should disruptive production reboot/failover tests run unapproved?

*Hint:* No. Run them in sandboxes, approved maintenance, or DR game days—or document untested residual risks.

**Q27.** Name the four evidence layers for verifying any persistence hypothesis.

*Hint:* Mechanism removal, access-path blocking, post-T2 activity, and durability/trigger checks.

**Q28.** Why can't "no IOCs seen" ever prove "100% clean"?

*Hint:* Unknown methods, blind spots, dormant schedules, rotated targets, and finite observation windows.

**Q29.** Does high certainty equal simply waiting many days?

*Hint:* No. Coverage health, identity/mechanism readbacks, trigger checks, and independent corroboration matter far more.

**Q30.** Does an established TCP connection continuing past a new deny prove a fresh connection bypassed policy?

*Hint:* No. Check session start timestamps and stateful firewall session-re-evaluation settings.

**Q31.** Why must IP-to-asset mapping match exact event time?

*Hint:* Pod/VM IP reuse, NAT, and dynamic DHCP cause current lookups to blame innocent hosts.

**Q32.** What else must be verified on a VPN peer showing zero traffic?

*Hint:* Peer/account/cert/profile states, routing/ACLs, and authorizations—not session counters alone.

**Q33.** Is a traffic spike to an approved SaaS vendor automatically C2?

*Hint:* No. Verify originating process, business reason, releases, owners, and destination identity.

**Q34.** Logs show attempts to a known IOC blocked while the app logs zero traffic. What can you conclude?

*Hint:* Network containment likely holds, though the originating host mechanism may remain unremoved.

**Q35.** Why can a full firewall rollback reopen a C2 path?

*Hint:* Rolling back to an older snapshot deletes emergency blocks or restores stale NAT/routes; apply narrow diffs.

**Q36.** What must happen if an IPv6 collector goes offline in a dual-stack cluster?

*Hint:* Log the coverage gap, rely on compensating controls while restoring telemetry, and withhold sweeping clean claims.

**Q37.** Is a CronJob with zero running Pods guaranteed safe?

*Hint:* No. Its template still spawns Pods on schedule.

**Q38.** Does an HTTP 403 from an application prove network deny worked?

*Hint:* No. HTTP 403 means the connection crossed the network and hit app-layer authorization rejection.

**Q39.** Why must sign-offs include residual-risk owners and reopen triggers?

*Hint:* Zero-blind-spot certainty is impossible; clear accountability and triggers ensure rapid re-engagement.

**Q40.** Minimum conditions to return a recovered asset to production post-persistence incident?

*Hint:* Known mechanisms, identities, and access paths remediated and read back; positive/negative/trigger checks and monitoring sufficient; residual risks formally decided by authority.

### 18.3. Integrated Log-Analysis Exercise

~~~text
00:30Z EDR detects unknown service opening outbound HTTPS
01:00Z Firewall adds temporary deny for known destination
01:15Z Firewall logs new denied attempts from same host
02:00Z Operator stops suspicious service, reports removed
02:30Z Host rebuilt from trusted image
03:00Z No further primary IPv4 proxy events for known IOC
03:10Z VPN audit shows legacy-operator account still enabled
03:15Z Cloud IAM audit shows trust policy grants external principal
03:20Z Kubernetes audit shows CronJob owner unknown; not currently running
03:30Z IPv6 flow-exporter reports offline
04:00Z Operations asks SOC to mark incident resolved
~~~

**Questions:**

1. What is proven at 01:00 and what remains **unproven**?
2. What might the 01:15 denied attempts indicate about host mechanisms?
3. Which hypotheses can the 02:30 rebuild close, and what still needs checks?
4. Why is the absence of primary IPv4 IOC proxy events after 03:00 insufficient?
5. Which three surfaces needing **zero active C2 beacons** remain open at 03:10–03:20?
6. How does the 03:30 offline IPv6 exporter affect overall evidence confidence?
7. Which negative checks/readbacks are needed for VPN, IAM, and Kubernetes?
8. Draft a sound 04:00 assessment across three parts: **facts, unresolved risks, decision**.

**Reference answer:** Firewall deny is containment; continued denied attempts indicate a still-active host mechanism before rebuild. The trusted rebuild supports H1 host integrity yet leaves the legacy VPN user, IAM trust policy, and unowned CronJob unaddressed. Primary IPv4 proxy silence is a **bounded observation**, weakened further by the IPv6 visibility gap. Consequently, **full sign-off must be withheld**; resolve each open hypothesis and expand telemetry coverage proportional to risk.

## 19. Summary

- **Network-based persistence** takes many forms: **services/tasks, remote credentials, VPN/SSH accounts, IAM trusts, cloud roles, firewall/NAT/route configs, DNS/proxy overrides, or Kubernetes/CI controllers**. Few generate traffic nonstop.
- **Containment differs from eradication:** firewall blocks halt traffic while processes keep retrying, and host reimaging fails to revoke cloud/VPN secrets or clean tampered controllers.
- **C2/beaconing is one evidence thread**, not the definition of persistence. Periodic traffic can be benign, while silent IOCs may hide behind dormant schedules, alternate routes, or offline sensors.
- Verification must combine **removed mechanisms, cleared identities/routes, clean post-T2 telemetry, and durability across restarts, deploys, rotations, and failovers**.
- Correlate **EDR process–sockets, DNS, proxies, firewall/NAT, CNI/VPC/IDS, VPN/identity, and cloud/K8s audits** strictly by **event time and durable principal/asset IDs** rather than transient NAT or recycled IPs.
- **Config readbacks across firewalls, routes, DNS, VPN, SGs, and K8s** expose latent re-entry paths even with zero live traffic. Never mistake an API commit for data-plane enforcement.
- Size **observation windows** to triggers, duty cycles, token TTLs, and **verified coverage**; silence from offline sensors never proves safety.
- **Trusted rebuilds, credential revocation, IaC/template audits, and segmented recovery** block re-infection while preserving least-privilege business continuity.
- **SIEM monitoring** must watch behaviors, mechanism respawns, privilege/remote-access edits, and collector health—never domain/IP watchlists alone.
- **Incident sign-off** is an accountable risk decision stating **evidence, confidence, residual risks, owners, review dates, and reopen triggers**—never claiming "100% absolute cleanliness" while identities, network paths, or controllers remain unverified.
- The ultimate goal of network incident response is **blocking unauthorized access, eliminating re-foothold capabilities, restoring services from trusted baselines, and sustaining visibility to catch recurrence**, stating conclusions strictly proportional to evidence.
