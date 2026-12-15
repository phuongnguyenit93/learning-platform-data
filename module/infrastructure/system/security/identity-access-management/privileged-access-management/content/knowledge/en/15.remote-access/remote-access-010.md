# Network Path Restriction in Privileged Admin Access

## 1. Objectives and scope

**Network path restriction** is restricting the network paths that a subject or component can use to reach a resource. In PAM-mediated remote access, the goal is typically forcing administrative traffic through designed enforcement points while reducing ways to bypass them.

For example, an engineer is granted SSH access to a production server for 30 minutes through a PAM gateway. The design fails its goal if the engineer can still use a VPN to SSH directly to the server with a known credential. That direct session can bypass time controls, identity linkage, and gateway activity recording.

This lesson focuses on four outcomes:

- Accurately defining sources, targets, and hops of administrative paths.
- Enforcing permitted paths and blocking out-of-scope paths.
- Combining network restrictions with least privilege, JIT/JEA, and credential management.
- Collecting evidence for allowed connections, denied connections, and remaining limitations.

Network path restriction is one layer of PAM. It does not authenticate humans by itself, does not replace target-side permissions, and does not automatically revoke all activity once a session drops.

## 2. Separating network paths, identity, and privileges

An administrative request passes through multiple distinct decisions:

| Layer | Question to answer | Example |
|---|---|---|
| Identity | Who is requesting access? | Engineer authenticated with personal identity and MFA |
| PAM authorization | Which session can that person open? | Server A only, 30-minute duration |
| Network path | Which component can connect where? | Only gateway G can reach A's SSH port |
| Credential | Which proof is used at target? | Credential issued by vault to gateway |
| Target permissions | Which operations can the account perform? | Only defined diagnostic tasks |
| Session and evidence | How is activity restricted and observed? | Session linkage, target logs, and gateway recording |

A firewall accepting connections from the gateway does not prove the user has permission to run all commands. Conversely, PAM displaying one server in its UI does not prove network paths to other servers are blocked.

Clearly describe the **decision** component and the **enforcement** component. For example, PAM decides the user may open a session to A; the firewall restricts connection sources into A; OS A enforces permissions of the account used.

## 3. Reference administrative path model

~~~mermaid
flowchart LR
    U["Administrator device"] -->|Permitted entry point| P["PAM: authentication and authorization"]
    U -->|Supported client flow| G["Administrative gateway"]
    P -->|Session decision| G
    G -->|Permitted admin protocol| T["Production resource"]
    V["Vault or broker"] -->|Permission-scoped credential| G
    G -->|Session events| L["Evidence storage system"]
    T -->|Target-side logs| L
    U -. "Direct path must be restricted" .-> T
~~~

The diagram illustrates logical responsibilities. Some products route all user traffic through the PAM portal; others let clients connect to the gateway after receiving authorization. Verify the actual flow before writing rules.

Access paths may consist of:

1. User device to entry point.
2. Client or entry point to gateway.
3. Gateway to target.
4. Gateway to vault, identity source, and monitoring systems.
5. Target to dependencies needed for permitted work.

Hop 4 is an important auxiliary path, yet the gateway reaching the vault does not mean it needs to reach all servers. Hop 5 also matters: a user entering the right target can still establish onward connections to other resources if target permissions and networking allow it.

## 4. Inventorying network paths before writing rules

### 4.1. Identifying protected objects

Each resource needs a clear identifier, owner, environment, and management endpoints. Do not list only server names; identify endpoints capable of administrative operations:

- SSH, RDP, or other interactive management protocols.
- Web administration and control APIs.
- Consoles, hypervisor interfaces, or centralized controllers.
- Out-of-band management ports.
- Endpoints reachable via private networks, public networks, or partner networks.
- IPv4 addresses, IPv6 addresses, secondary interfaces, and cluster-floating addresses.

One device can be managed over multiple protocols. Protecting SSH through a gateway while leaving web administration wide open yields only partial control coverage.

### 4.2. Building a permitted-flow matrix

A useful matrix needs source, destination, purpose, and owner rather than just a port list.

| Source | Destination | Illustrative service | Purpose | Condition |
|---|---|---|---|---|
| Managed admin device | PAM entry point | Secure app channel | Authenticate and request access | Valid identity and policy |
| Production gateway pool | Production target group A | SSH | Granted admin session | Exact target and protocol |
| Production gateway pool | Vault | Protected API | Fetch credential per policy | Authorized service identity |
| Gateway | Approved name resolution service | DNS per design | Resolve endpoints | Restricted resolver and path |
| Gateway and target | Log system | Supported collection channel | Store evidence | Send permissions and transport protection |
| User device | Production target A | Direct SSH | Outside normal flow | Denied |
| Production target A | Production target B | Admin channel | No need in scenario | Denied by scope |

Services in the table are illustrative. Ports, initiation direction, and protocols must come from the real deployment, including auxiliary connections required by the product.

### 4.3. Recording observation points

For each hop, know where evidence can be collected:

- PAM decision logs.
- Gateway connection logs.
- Network-layer flow logs or deny logs.
- Host firewall logs.
- Target authentication and activity logs.

No single logging point sees the entire path. Flow logs can prove a network flow was accepted, but cannot conclude which commands a user ran inside an encrypted session.

## 5. Key design principles

### 5.1. Open only flows with specific purposes

Start from known needs and allow corresponding flows. A rule like "gateway to all internal subnets, all services" creates a wide blast radius if the gateway or a session is abused.

Rule scope should be narrow across enforceable dimensions:

~~~text
Managed source
  + inventoried destination
  + needed service
  + connection direction
  + matching environment
  + owner and change lifecycle
~~~

Not every device supports all dimensions above. If network rules distinguish only addresses and ports, conditions like identity, time, or task must be enforced at other layers.

### 5.2. Enforce on the resource side when possible

Entry-point limits reduce unsuitable traffic, but should not be the sole protection guarding the target. A new network route, another VPN, or an intermediary host can bypass that entry point.

Depending on platform, combine:

- Inter-zone network controls.
- Rules attached to interfaces or resource groups.
- Host firewalls on targets.
- Source access constraints inside management services.
- Workload identities or authenticated channels between components.

Layer count is not an end in itself. What must be achieved is blocking relevant bypass paths and having accountable owners for each layer.

### 5.3. Segment zones by impact scope

Do not assume a single gateway must administer every environment. Gateways or connectors can be separated by production, non-production, sensitive tiers, network zones, or tenants.

Separation helps limit targets reachable by a compromised component. In return, it increases component counts, rules, dependencies, and operational overhead.

Decisions must rest on blast radius and manageability, not merely gateway count.

### 5.4. Maintain controls on auxiliary paths too

Gateways often need identity sources, vaults, DNS, time sync, logs, and update channels. Opening full egress "so the system works" can turn auxiliary paths into spreading or data exfiltration routes.

Inventory these flows by purpose and define behavior when dependencies drop. For example, if policy mandates evidence retention, log-store connectivity failures need clear behavior rather than switching to a broader direct admin path.

## 6. The source seen by the target may differ from the original source

### 6.1. Proxies and NAT

In many proxy models, the target sees the gateway's address rather than the user device's address. With NAT, the target or firewall may see only the translated address.

Therefore define **source addresses at each enforcement point** rather than taking the user's address and applying it to every hop.

Example:

~~~text
User:             192.0.2.25
Gateway:          198.51.100.10
Post-NAT source:  198.51.100.20
Target:           203.0.113.40
~~~

These are documentation-reserved illustrative addresses. In designs, rules at the target must use the actual observed source per architecture and verify it.

If multiple systems share one NAT source, permitting that address can open connectivity to more subjects than intended. Consider separating sources, adding identity at another layer, or adjusting enforcement boundaries.

### 6.2. Gateway clusters and failover

A standby gateway may use a different address or egress path from the active gateway. Allowing only the first node can break access during failover. Solving that by opening an overly broad CIDR degrades control scope.

Inventory all valid sources, failover routes, and update mechanisms. Testing must include real failover scenarios within safe scope, not just inspecting primary node settings.

### 6.3. Security groups and resource labels

Some platforms let rules reference resource groups or component identities instead of static addresses. This reduces IP maintenance, yet scope depends on how groups and memberships are governed.

If any workload can join the "PAM gateway" group, rules referencing that group no longer restrict to the intended source. Membership modification rights are part of the security boundary.

## 7. Dynamic targets, DNS, and host verification

DNS names help identify endpoints, but do not automatically guarantee the destination resource is valid.

Separate three steps:

1. PAM selects the target from a managed catalog.
2. The system resolves the endpoint per design.
3. The gateway verifies host identity using protocol mechanisms.

An IP-based rule can grow stale when resources change addresses. An FQDN-based rule depends on product capabilities: resolution method, refresh timing, caching, wildcards, and multi-address handling.

Do not assume an FQDN rule acts as a URL filter or proves the host at that address holds the right identity.

If a valid name points to an unintended endpoint, host key, certificate, or service identity verification layers must still act. Encrypting a connection while skipping target verification can protect traffic to the wrong destination.

Target catalogs and catalog-editing rights must also be controlled. If users arbitrarily supply hostnames and ports to the gateway, the gateway can become a pivot to out-of-scope destinations.

## 8. Commonly missed bypass paths

### 8.1. VPN granting access to the entire management zone

VPN provides connectivity, but does not automatically force sessions through PAM. If user devices can reach target management ports directly, fix relevant network and service rules.

A design may allow VPN to the PAM portal while blocking targets. This capability must be tested from the exact intended locations and user groups.

### 8.2. Targets with multiple interfaces or dual-stack addresses

Rules protecting an IPv4 management interface do not automatically protect an IPv6 address, public interface, or separate backup network.

Inventory actually existing paths and define corresponding policies. Do not generalize test results on one address to claim all endpoints of a resource are protected.

### 8.3. Web, API, console, and out-of-band paths

Blocking direct SSH does not address privileged management APIs, web consoles, or out-of-band interfaces. Each path must be:

- Brought into a managed flow.
- Restricted with equivalent controls where capable.
- Or documented as an exception with owner, scope, and duration.

A documented exception remains an exception; it does not become proof that all access passes through PAM.

### 8.4. Forwarding, tunnels, and side channels

An SSH session granted to A can support forwarding or tunnels if client, gateway, and target permit. These channels can open paths to services the user is not allowed to reach directly.

Evaluate according to actual protocol and product capabilities:

- Is port forwarding permitted?
- Is agent forwarding or identity delegation permitted?
- Are file transfer, drive mapping, or clipboard permitted?
- Are destinations of side channels restricted?
- Is activity on those channels observable?

Blocking one forwarding type at the gateway does not guarantee preventing all ways programs running on the target can open connections. Target privileges and target egress still need to fit the job.

### 8.5. Target becoming a pivot point

If a user can run programs on A and A can reach B, allowing the gateway to connect only to A is insufficient to isolate B from that session.

Combine measures as needed:

- JEA or target roles restricting execution capability.
- A's egress restricted to required dependencies.
- B restricting management sources and identities.
- Minimizing credentials or tokens usable from A.
- Monitoring onward connection behavior within permitted scope.

Do not claim lateral movement is prevented merely because the PAM menu lists only one target.

## 9. Combining with vaulting, JIT, and JEA

### 9.1. Vaulting reduces credential exposure; networking limits where used

If the gateway retrieves credentials from a vault without disclosing them to users, the risk of out-of-band secret reuse can drop. Still, credentials may have other exposure paths and the gateway remains a privileged component.

Where feasible, restrict where credentials can be used, target account scope, and lifetimes. An exposed credential has lower impact if the resource also enforces appropriate access sources, permissions, and time limits.

Rotation must consider dependencies. Do not rotate credentials of a running service merely to prove a network rule was closed.

### 9.2. JIT does not mean creating firewall rules per session

JIT can be enforced via temporary grants, short-lived credentials, session policies, or combinations across layers. An architecture may keep stable gateway-to-target network paths and grant session-opening permission only when needed.

If choosing per-request temporary network rules, design:

- Request ID and associated rule linkage.
- Start and expiration times.
- Behavior when rule creation or deletion fails.
- Orphaned-rule cleanup mechanisms.
- Handling race conditions between two sessions sharing source and destination.
- Evidence of rule expiration.

Deleting a rule does not necessarily end all existing connections immediately. Stateful devices may retain state according to specific behaviors; verify and add session termination when the goal requires it.

### 9.3. JEA governs operations inside the opened path

Network path restriction limits reaching the service. JEA limits tasks a subject can execute once inside that service.

If the target account still holds full privileges and opens outbound connections on its own, a path to the right server can still lead to broad impact. Effective privileges must match the task, not just the role displayed in PAM.

## 10. Design example: diagnosing a production server

### 10.1. Context

Engineer Linh needs to inspect service health on `app-prod-a` for 30 minutes. The work does not require editing configuration, accessing `app-prod-b`, or connecting to administrative databases.

Assume the environment has a production gateway, vault, and diagnostic role on the target. Each component's capabilities were verified prior to use in the scenario.

### 10.2. Policy intent

~~~yaml
# Pseudocode describing intent; not a configuration for direct deployment.
request:
  subject: engineer-linh
  target: app-prod-a
  role: diagnostics
  duration_minutes: 30

session:
  entry: approved-pam-entry
  gateway_pool: prod-diagnostics
  credential_source: approved-vault
  credential_export: false
  additional_tunnels: disallowed

network_intent:
  allow:
    - source: prod-diagnostics-gateways
      destination: app-prod-a-management
      service: approved-ssh-service
  deny_in_scope:
    - source: remote-user-network
      destination: app-prod-a-management
      service: direct-admin-access
    - source: app-prod-a
      destination: app-prod-b-management
      service: admin-access-without-approved-need
~~~

The policy above describes desired intent. It does not prove firewalls or operating systems enforce those conditions.

### 10.3. Permitted flow

1. Linh authenticates with personal identity and satisfies PAM conditions.
2. PAM issues a session for exact `app-prod-a` and the diagnostic role.
3. Gateway resolves the target from the catalog and verifies the host.
4. Gateway retrieves credentials under granted permissions.
5. Gateway-to-`app-prod-a` flow passes through matching network rules.
6. Target permissions restrict actions to diagnostics.
7. Logs correlate request, gateway, target account, and activity.

### 10.4. Items requiring separate proof

| Requirement | Scoped verification method |
|---|---|
| Linh cannot SSH directly from user network | Controlled connection attempt from exact source; check deny logs |
| Gateway reaches only granted target | Inspect target policy and enforcement rules; test out-of-scope request |
| No extra path opened to B | Check session rights, side channels, and relevant rules on A/B |
| Diagnostic role cannot edit config | Verify effective permissions via safe operations |
| After 30 minutes access terminates per policy | Observe new issuance, active session, and target outcome |
| Credentials follow proper lifecycle | Inspect related grants or credentials rather than inferring from network results |

If the A-to-B hop has not been tested, the report keeps an untested status. Do not merge it into results from Linh's device to A.

## 11. Rolling out changes while maintaining operability

### 11.1. Preparation

Before enforcing restrictions, prepare:

- Owner-confirmed flow matrix.
- Necessary gateway and target dependencies.
- Log collection and result verification methods.
- Authorized recovery path if access is lost.
- Clear rollout scope and rollback criteria.

Distinguish human administrative access from application and automation traffic. A server can be both an admin target and a service component; overly broad rules by host or subnet can cause unintended disruption.

### 11.2. Small-group rollout

Start with a representative target group, verify permitted and denied flows, then expand based on results.

If the platform supports observing or evaluating policies before blocking, that data helps discover dependencies. However, historical logs do not guarantee catching every periodic task or rarely used recovery path.

When expanding, re-check memberships, NAT sources, failover, and regional differences. Do not copy rules based solely on environment names.

### 11.3. Scoped break-glass

Emergency paths must be designed beforehand: who can use them, from where, to which resources, which credentials, duration, and evidence.

If an emergency path stays permanently wide open and credentials are usable routinely, it can become an ordinary bypass path.

After use, revoke temporary rights, handle credentials per design, check rules, and record the accountable person. The system working again does not prove the emergency exception was closed.

### 11.4. Targeted rollback

If a new rule breaks legitimate administrative paths, rollback must revert the exact applied change. Do not open all sources to all ports to solve an unclassified error.

Determine whether the failure stems from network paths, name resolution, host verification, authentication, or target permissions. Each layer requires a different fix.

## 12. Testing allowed and denied paths

A verification suite should cover both normal behavior and relevant bypass paths:

| Scenario | Outcome to observe |
|---|---|
| Authorized user opens right target via gateway | Session succeeds with linked evidence |
| Unauthorized user uses same gateway | Does not open session merely because network path is open |
| Direct connection from user network | Blocked at the designed layer |
| Gateway to out-of-scope target | Blocked by policy or corresponding network layer |
| Access via secondary address or IPv6 | Creates no out-of-scope path |
| Client requests arbitrary hostname or port | Does not make gateway connect outside catalog |
| Standby gateway takes session | Uses right source and permitted scope |
| DNS changes address | Behavior matches design; still verifies target identity |
| Out-of-scope tunnel or forwarding | Cannot open prohibited capabilities |
| Target attempts reaching other admin resources | Restricted per defined requirements |
| Revocation while session is open | Outcome measured at each layer |
| Temporary rule expires | No new rights; old sessions handled per design |
| Rule modified out of process | Detectable and owner identifiable |
| Critical dependency lost | Behaves per policy; no broad path opens automatically |

Tests must use endpoints and accounts within authorized scope. Do not scan broadly or open connections to out-of-scope resources just to fill a table.

A timeout does not definitively prove the firewall blocked properly. It can also stem from missing routes, stopped services, or wrong endpoints. Combine service status, test source, and enforcement-point logs to distinguish causes.

## 13. Evidence and incident handling

### 13.1. Minimal evidence dossier

For a verification, store:

~~~text
Request or change ID
Target and owner
Logical source and observed source at enforcement point
Destination, protocol, and service
Timestamp, timezone, and environment
Relevant rule or policy with version
Expected result
Observed result and evidence source
Observation limits
Verifier and remaining follow-up work
~~~

Do not put credentials, tokens, or unnecessary sensitive contents into dossiers. When correlating multiple log sources, use matching identifiers such as request ID, session ID, and flow info as supported by the system.

### 13.2. Hop-by-hop diagnosis

When a valid session fails to open, trace the path:

1. Did the client reach the right entry point?
2. Are identity and PAM authorization valid?
3. Did the gateway receive the request and pick the right target?
4. Did DNS or the catalog resolve the right endpoint?
5. Where was the gateway-to-target flow denied?
6. Could the host be verified?
7. Are credentials and target permissions appropriate?
8. Are side channels or return flows supported?

Preserve failure evidence before fixing. Do not reset credentials merely because a TCP connection failed; likewise do not open firewalls merely because authentication was denied.

### 13.3. When a bypass path is discovered

Determine actual scope: which source reaches which target, over which protocol, and whether usable credentials or rights exist.

An open network path is a finding requiring remediation, not sufficient proof of compromise by itself. If unauthorized usage indicators exist, follow authorized incident response procedures: preserve logs, restrict related paths, assess sessions and credentials, and verify impact.

After remediation, re-test both the bypass path and valid paths. Successfully blocking direct paths while breaking all recovery access also needs resolution.

## 14. Long-term operations and configuration drift detection

Network path restriction can degrade as resources change. Changes requiring governance lifecycle inclusion:

- Adding targets, interfaces, endpoints, or protocols.
- Expanding gateway pools or resource group memberships.
- Changing NAT sources, routing, peering, or VPNs.
- Changing DNS and addressing models.
- Adding automation tools or vendor support paths.
- Creating emergency exceptions.
- Changing proxying, session recording, or target authentication methods.

Assign owners for rules and exceptions, and inspect upon change events. Periodic reviews catch backlogs, yet do not replace updating controls during new deployments.

Useful metrics include percentage of targets with inventoried admin paths, count of out-of-scope direct paths, overdue exceptions, and uncleaned temporary rules. Denominators must be explicit: coverage within PAM-onboarded targets does not represent all infrastructure if uninventoried resources remain.

Permissions to edit firewalls, gateways, target catalogs, and resource groups can all alter administrative boundaries. Those permissions themselves require least privilege, accountability, and appropriate evidence.

## 15. Common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Allowing gateway to all subnets and all ports | Gateway holds overly broad reach | Narrow by target, service, and purpose |
| Having VPN treated as all sessions going through PAM | Direct admin paths remain | Restrict from user networks to targets |
| Protecting only one protocol | Web, API, or console may bypass | Inventory all management endpoints |
| Rules based on pre-NAT IP | Opens wrong source or blocks valid source | Verify source at each enforcement point |
| Testing only primary gateway node | Failover loses access or forces emergency widening | Test cluster and standby sources |
| Trusting every workload in gateway subnet | Opens access for unintended sources | Separate sources or add appropriate bindings |
| FQDN treated as host verification | May connect to unintended endpoint | Control resolution and verify target |
| Blocking SSH forwarding treated as stopping all pivoting | Programs on target can still open connections | Combine target permissions and egress |
| Deleting rule treated as stopping old sessions | Connections or tasks may persist | Verify state and handle sessions |
| A timeout treated as proof of denial | Actual cause unclear | Reconcile logs and hop states |
| Break-glass left permanently wide open | Emergency path becomes bypass path | Scope, monitor, and handle post-use |
| Firewall logs treated as activity audit | Operations inside session unknown | Link network, PAM, and target evidence |

## 16. Applied exercise

An enterprise grants a vendor VPN access to the entire management network. PAM logs SSH sessions through the gateway, yet targets still accept direct SSH from the VPN range. Primary and standby gateways use two different NAT paths. Devices also expose web administration on a secondary interface. When support expires, operations deletes a temporary rule and reports all access revoked.

Formulate a plan answering these questions:

1. Which administrative paths were inventoried and which are missing?
2. Which source does the target see in each flow through the gateway?
3. Which rules must be constrained to force normal SSH paths through PAM?
4. How must web administration on the secondary interface be handled?
5. Does failover change permitted sources and scope?
6. What has deleting the temporary rule proved and not proved regarding open sessions?
7. Which evidence sources must be linked to confirm scoped revocation?
8. Who is responsible for closing exceptions and updating when endpoints change?

A sound analysis starts from the source–destination–service matrix, verifies real flows through NAT, and identifies enforcement layers per path. Then combine network restrictions with individual identity, target-side privileges, credential lifecycle, and session termination.

The outcome is satisfactory when allowed paths, blocked paths, enforcement mechanisms, evidence, and untested items are clearly stated. Simply configuring one rule or observing one session pass through a gateway is insufficient to conclude all administrative access is inside PAM scope.
