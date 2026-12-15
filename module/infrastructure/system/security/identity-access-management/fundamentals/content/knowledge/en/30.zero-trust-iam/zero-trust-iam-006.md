# Network context

## 1. Network context is a signal for access decisions

In Zero Trust-oriented IAM, **network context** is the set of information about the network environment and connection path associated with an access request. It may include the observed source address, network zone, path through a managed VPN or proxy, inferred geolocation, and signs of connection changes.

For example, the same user may access the system from an office, via VPN when working remotely, or over a mobile network. A request over an organization-controlled administrative path has a different context from one arriving directly from the Internet.

However, network details do not fully answer two questions on their own: who the caller is and what the caller is permitted to do. Multiple people can appear behind a single IP address; a device sitting inside the internal network can still be compromised.

The core principle is:

> Use network context to supplement conditions and assess risk, while continuing to authenticate identity and verify resource permissions.

A request from the corporate network does not automatically become an administrative request. Conversely, a request from an external network does not necessarily have to be denied if system policy permits remote work when sufficient conditions are met.

## 2. Common components of network context

| Component | What it can help evaluate | Limitations to understand |
| --- | --- | --- |
| Observed source IP address | Which address the connection arrived from at the observation point | May be a NAT, VPN, or proxy address, not a single individual |
| Network range or zone | Whether the connection originates from a managed scope | Members inside the range still require authentication and authorization |
| VPN path or access gateway | Whether the request passed through a controlled connection path | Being on the VPN does not prove every action is valid |
| Proxy, gateway, or ingress path | Which checkpoints the request traversed | Path headers are trustworthy only if source and forwarding chain are protected |
| IP-inferred geolocation | Relative indicator of connection region | Not definitive proof of a person's physical location |
| Address or network zone change | Whether the session shifted context relative to earlier | May result from legitimate network switching, not necessarily session hijacking |
| Security intelligence on source address | Whether there are indicators warranting closer inspection | Quality, freshness, and coverage of intelligence feeds have limits |

Do not collapse everything into a single `trustedNetwork=true` flag without preserving the meaning and provenance of the data. An address in an office range and a connection passing through an authenticated administrative gateway can support different conditions.

Also distinguish network context from device context. An IP in a corporate range does not prove the machine meets patch policy, is managed, or is operated by its rightful owner. Those attributes require separate verification sources.

## 3. Why is an IP address not an identity?

### 3.1. Multiple principals share one address

NAT, proxies, and Internet egress gateways can make many users or workloads appear under a single public IP. If the system grants permissions based only on that IP, privileges may be handed to principals without the same role or responsibilities.

For example, the engineering team and accounting team exit through the same network gateway. Sharing a source address does not mean engineers are allowed to read accounting payroll data.

### 3.2. One principal can appear under multiple addresses

A person can switch from Wi-Fi to cellular, change VPN routes, or use different IPv4/IPv6 paths. Services can also change outbound addresses as infrastructure scales or adjusts.

Therefore, forcing every session to keep the exact same IP address under all circumstances can cause unnecessary disruption. Responses should suit the resource and session policy rather than treating every IP change as an attack.

### 3.3. Observed address depends on the observation point

An application behind a reverse proxy usually sees a direct connection from the proxy. A target service may only observe the IP of the gateway or nearest calling service. That address does not represent the original user by itself.

When analyzing network context, state clearly: where the IP was observed, which hop it belongs to, and which principal it is being used to evaluate.

## 4. Collecting network context through proxies safely

Consider an access path:

```text
Client
   |
   v
Edge proxy
   |
   v
Internal gateway
   |
   v
Application
```

The application may need the initial connection address forwarded by proxies. Headers like `Forwarded` or `X-Forwarded-For` can carry relevant details, yet header names do not create authenticity on their own.

If a client can freely send:

```http
X-Forwarded-For: 10.20.30.40
X-Network-Zone: corporate
```

then the application must not treat the request as originating from the corporate network merely because those values appear.

A design must clearly specify:

1. Which proxies or gateways are authorized to supply network information to the application.
2. How connections between those points are verified and protected.
3. How client-sent headers are stripped, overwritten, or sanitized at entry points.
4. By what rules valid proxies append data.
5. Which component parses the forwarding chain and produces normalized context for the policy engine.
6. Whether callers can bypass the inspection path to reach the application directly.

There is no "always take the first element" or "always take the last element" rule valid for every proxy architecture. Address selection must match the trusted proxy chain and implemented header-handling rules.

If a direct access path is permitted, it must have its own appropriate policy; clients must not be allowed to spoof information as though the request traversed the gateway. If the design requires all requests to pass through the gateway, direct paths must be blocked by corresponding controls.

A normalized context might contain:

```text
observedPeerAddress: address of the directly connecting peer
effectiveSourceAddress: source address resolved per rules
networkZone: system-mapped zone
ingressId: verified ingress path identifier
provenance: source and how information was established
observedAt: observation timestamp
quality: verified | partial | unknown
```

This is an illustrative model. A `verified` value only means the data passed defined verification mechanisms; it does not assert the principal or device is completely safe.

## 5. Combining network context with identity and permissions

An access decision needs to identify principal, action, resource, and mandatory conditions. Network context is one group of conditions within that decision.

For instance, an account management system has two operations:

- Employees view their own profile information from a permitted work environment.
- Administrators change another user's recovery method, under stricter administrative access conditions.

Illustrative policy:

```text
evaluate(subject, action, resource, context):
    if not subject.authenticated or not subject.active:
        return DENY

    if not authorization.hasPermission(subject, action, resource):
        return DENY

    if action == "profile.read-own":
        require resource.owner == subject.id
        require context.session.meetsStandardPolicy
        return ALLOW

    if action == "recovery-method.change-for-other":
        require context.session.meetsAdminAuthenticationPolicy
        require context.device.meetsAdminDevicePolicy
        require context.network.quality == "verified"
        require context.network.isFreshEnough
        require context.network.ingressId == "managed-admin-ingress"
        require context.network.zone in allowedAdminZones
        return ALLOW

    return DENY
```

In this pseudocode, any failed `require` results in denial; no resource modification commands execute prior to an allow decision. Network and device attributes are supplied by trusted components, not taken directly from self-asserted client data.

The example illustrates one concrete policy, not a requirement that every Zero Trust application route through the same kind of ingress. Systems can use different controls provided resource protection requirements are met.

Someone lacking permission to change recovery methods is still denied even from the right network zone. Likewise, performing extra MFA does not substitute for mandatory administrative path requirements or grant missing business permissions.

## 6. Distinguishing mandatory conditions from risk signals

Network context can be used in two distinct ways.

A **mandatory condition** is a constraint the request must satisfy. For example, infrastructure administration operations may only be performed over a controlled administrative path. If this condition cannot be proven, the system denies per policy.

A **risk signal** assists evaluation without deciding everything on its own. For example, logging in from a previously unseen geographic region may lead to additional verification, session restrictions, or further evaluation.

| Scenario | Appropriate interpretation | Possible designed response |
| --- | --- | --- |
| Admin request bypasses mandatory ingress path | Violates an access condition | Deny |
| IP changes after user switches from Wi-Fi to cellular | Context shifted; insufficient to conclude session hijacking | Re-evaluate per session and action sensitivity |
| IP-inferred location differs from familiar region | Signal to inspect alongside other evidence | Request additional verification or restrict access per policy |
| Network signal lacks verified source | No trustworthy evidence for the context under check | Apply missing-data rule; do not treat as passed |
| IP in office range, yet account is locked | Network cannot compensate for account state | Deny |

A low risk score should not disable mandatory conditions. If policy forbids cross-tenant resource access, a favorable network address does not create a cross-tenant exception.

Conversely, avoid overstating certainty from a weak signal. An IP location may reflect a VPN or proxy exit node. An impossible-travel alert should be interpreted in that context rather than treated as absolute proof of physical user location.

## 7. What roles do VPN, internal networks, and segmentation play?

### 7.1. VPN controls a connection path

A VPN can help protect transport and control connectivity into a network perimeter. It does not replace permission checks at the application.

If a user is granted VPN access to reach an HR application, that does not mean they may read infrastructure data or call identity administration APIs. Resources must still verify authentication evidence and required permissions.

A compromised VPN account, an infected endpoint, or overly broad permission rules can still open paths into the system. Therefore, never turn "connected to VPN" into a global trusted state.

### 7.2. Internal network is an operational scope, not an identity credential

Inside an internal network there may be employees, guests, shared machines, staging boxes, and workloads. These groups do not share the same access needs.

Allowing all internal connections to skip authentication or share one broad role destroys the ability to distinguish principals. Logging also becomes far less useful if the system only knows "some internal IP did it."

### 7.3. Network segmentation complements IAM

Network segmentation helps limit which connections can reach a resource. IAM continues limiting which principals and actions are allowed once the connection arrives.

For example, a reporting service is allowed to connect to a data API, yet may only read a specific dataset. Network policies cannot necessarily express all those business conditions; the target service must still enforce permissions.

Both layers add value: reducing unnecessary reachability and limiting operations executable over valid connectivity paths.

## 8. Network context in workload-to-workload communication

In service-to-service communication, workload IP addresses can change due to restarts, scaling, or infrastructure updates. Many workloads can also share the same outbound address.

Consequently, an IP-only allowlist rarely captures workload identity and responsibility adequately. Workloads must be authenticated with platform-appropriate mechanisms, then granted permissions by function and resource.

For example, a payments API receives requests from an internal gateway. An authenticated gateway does not mean every backend request is authorized to issue refunds. The API still needs to know the executing identity, delegation model, and permissions for the target transaction.

If the gateway forwards information about the original user or original network, that data must be protected and have clearly defined semantics. Services should not mix the gateway's IP with the user's IP and treat them as identical evidence.

Network context can still serve as a supplementary condition: right environment, right connection path, right service zone. It should not replace workload identity or grant broad permissions simply because two services run in the same cluster.

## 9. Freshness, caches, and in-session changes

Network context is mutable data. Information observed at login does not necessarily describe the connection when performing a sensitive task hours later.

It is necessary to determine:

- Which attributes are re-observed on every request or connection.
- Which attributes are inherited from the session and for how long they remain valid.
- Which change events trigger re-evaluation or additional authentication.
- For long-lived sessions or persistent connections, which mechanism detects and handles relevant changes.

Do not simply store an "in-office login" flag on the session and rely on it for all future tasks. If administrative privileges depend on the current ingress path, there must be a way to verify that condition at the moment policy requires it.

Authorization decision caches must also account for contexts affecting the decision. An allow result for a request over an administrative path should not be reused for a request over another path simply because it shares the same user and API.

When context no longer satisfies requirements, the response may be rejecting the operation, narrowing scope, re-verifying, or terminating the session depending on design. Understand actual system capabilities: changing a policy does not automatically guarantee all existing connections and tokens are invalidated instantaneously.

## 10. Configuring network ranges and handling unknown data

A network range list needs an owner, purpose, applicability scope, and change process. An office range should not automatically be permitted for every administrative task.

When evaluating whether an address belongs to a range, parse and compare network addresses using proper libraries, explicitly handling IPv4, IPv6, and system-supported representations. Do not use simple string checks like `startsWith("10.")` in place of network policy logic.

Check all actually supported access paths. If an application supports both IPv4 and IPv6, a policy verified on only one path can leave the other operating unexpectedly.

If the IP resolver, geolocation source, or configuration store fails, the system must apply defined rules. `unknown` differs from "proven outside the range" and also differs from "proven inside the range."

For mandatory network conditions on sensitive tasks, an unverifiable condition must not silently turn into allow. If degraded or emergency access modes exist, their scope, duration, authorized operators, and monitoring must be separately designed.

## 11. Logging and verifying network context

Logs should help explain decisions: which principal, which action, which resource, where network context was established from, and which conditions were applied.

An illustrative event:

```json
{
  "subjectId": "principal-1042",
  "action": "recovery-method.change-for-other",
  "resourceId": "account-2050",
  "ingressId": "managed-admin-ingress",
  "networkZone": "admin-zone",
  "networkContextQuality": "verified",
  "decision": "DENY",
  "reasonCode": "MISSING_REQUIRED_PERMISSION",
  "correlationId": "request-902"
}
```

The example intentionally shows that a request with compliant network context can still be denied for lacking permissions. Logging only IP addresses or only "trusted network" makes it difficult to explain this result.

Network details can reflect user activity and relative location. Restrict who can read logs, usage purposes, and retention windows appropriately. Do not include passwords, tokens, or unnecessary secrets in logs for network analysis.

Important verification scenarios include:

| Scenario | What to verify |
| --- | --- |
| Client self-declares internal IP in forwarding headers | Cannot spoof trusted network context |
| Request attempts direct access to app behind gateway | Blocked or subjected to separate policy per design |
| Valid user lacking permission connects from office | Not granted extra permissions solely due to network location |
| Multiple users share one NAT IP | Decisions and logs still bind to exact identities |
| User switches from Wi-Fi to cellular | Responds per policy; does not assume every change is session hijacking |
| Proxy or VPN changes exit node | IP location interpreted within connection-path limits |
| Request switches from admin ingress to standard path | Does not reuse allow decision with old context |
| IPv4 controlled while app still exposes IPv6 | No access path exists outside intended policy |
| Network signal source fails or is stale | Mandatory condition is not self-marked as satisfied |
| Workload on same network calls unauthorized API | Denied at permission enforcement point |

Network context adds value when collected from proper sources, interpreted within its real limits, and combined with identity, permissions, and session state. In Zero Trust, the network helps describe access conditions; final decisions must still bind to a specific principal, action, and resource.
