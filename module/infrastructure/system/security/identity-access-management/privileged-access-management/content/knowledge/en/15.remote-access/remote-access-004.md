# VPN Privileged Access

## 1. Where does VPN fit in privileged access?

A VPN creates a protected connectivity path between endpoints according to the deployment model, typically so users or a remote network can reach internal resources. In Privileged Access Management (PAM), a VPN can serve as the initial connectivity layer for operations engineers, vendors, or workloads to reach a controlled administrative path.

A successful VPN connection does not automatically authorize administering every internal system. Network entry, PAM session initiation, credential usage, and target task execution are distinct layers. If a VPN grants overly broad routes and firewall rules, a compromised endpoint can reach a larger surface than the job requires, even though the tunnel is encrypted.

For example, a vendor engineer needs to diagnose a production machine for 20 minutes. That person may be permitted to connect over VPN to the PAM portal, yet only open the approved session, use a diagnostic account, receive no admin password, and have no direct path to other machines. A longer VPN duration does not extend privileges on the target machine.

This lesson belongs to the Remote access chapter, focusing on administrative accounts, service identities, and sensitive infrastructure. The goal is to combine VPN with permission inventory, least privilege, JIT/JEA, vaulting, rotation, session monitoring, and evidence for auditing and incident response.

Diagrams and data configurations in this lesson are reference models. They are not configuration guides for a specific VPN product and do not assume every gateway shares identical authorization, device-checking, or session-control capabilities.

## 2. Separating trust layers

| Layer | Question to answer | Illustrative control |
|---|---|---|
| Remote identity | Who is connecting and at what assurance level? | Dedicated identity, MFA, or appropriate workload mechanism |
| Device | Is the endpoint within permitted scope and still meeting conditions? | Device identity, certificates, and posture from a trusted source |
| VPN connection | Which tunnel is opened, with what limit, and routed where? | Gateway policy, assigned address, duration limits |
| Network permissions | From that tunnel, which targets and ports can be reached? | Segmentation, firewall, direction and scope restrictions |
| PAM authorization | Is opening a specific session allowed in this context? | Approval, grant, duration, mandatory recording |
| Credentials and target account | Which identity is used with what effective privileges? | Vault, short-lived credentials, narrow roles, and JEA |
| Session and evidence | Is activity monitored and terminated properly? | Broker, target logs, recording, and revocation |

Tunnel encryption protects traffic within the tunnel's scope. Beyond the gateway, which path data takes and how it remains protected depends on the architecture. Management protocols to targets still require protection and appropriate host identity verification; do not skip SSH host key or certificate checks simply because traffic is inside a VPN.

An assigned IP address is not a durable identity. It can be reused, pass through NAT, or represent multiple subjects. Authorization decisions must bind to authoritative information, while IP and timestamp serve as supporting data to correlate network flows.

## 3. Common access models

### 3.1. VPN going directly to target systems

Gateways and firewalls allow remote clients to connect to a set of resources. This model requires narrow network permissions alongside authentication, authorization, and evidence on each target system. If credentials are given to users, risks of copying and out-of-path usage must be managed.

PAM does not automatically record content merely because users pass through a VPN. Recording requires a broker or authorized observation point on the right path, or an agent on the target per design. Gateway logs typically describe connections and traffic per product capabilities, not command transcripts by default.

### 3.2. VPN going to a PAM portal or broker

```mermaid
flowchart LR
    U[User and endpoint] --> G[VPN gateway]
    I[IdP / auth level / device context] --> G
    G --> F[Segmentation and network policy]
    F --> B[PAM portal / session broker]
    P[Session policy and approval] --> B
    V[Vault / credential issuance] --> B
    B --> T[Permitted admin resources]
    G --> E[Connection audit]
    B --> R[Session recording and audit]
    T --> L[Target system logs]
```

In this model, VPN may allow the client only to the PAM portal, while the broker reaches administrative resources. Users do not inherently have routes or rules going directly into the management network. Credentials can be used by the broker without being exported to the user when integration supports it.

A bastion or gateway does not by default include recording, credential masking, or command limits. Those capabilities must be implemented and tested. At the same time, bypass paths, standing privileged accounts, and target-side privileges must be controlled so the model holds real force.

### 3.3. Site-to-site VPN

A site-to-site tunnel can protect the path between two networks, but the identity of a machine or user behind it is not automatically proven merely because packets traverse that tunnel. Do not treat an entire branch or partner network as a trusted administrative group.

Individual identities are still required at PAM or target applications, along with segmentation and network permissions scoped to the work. If the gateway sees only an aggregated source, evidence must have ways to correlate further at other points instead of attributing all actions to a shared site account.

## 4. Inventorying before granting access

A privileged access request must be more specific than "grant entry to production VPN".

| Data group | Content to define |
|---|---|
| Subject | User or workload, organization, tenant, and accountable person |
| Device | Device reference, management status, and permitted conditions |
| Purpose | Task, incident or change reference, support scope |
| Entry path | Gateway, profile, authentication method, and policy group |
| Network permissions | Target, port, protocol, traffic direction, and timing |
| Target permissions | Account or role template, command and data scope |
| Session | Approval, start window, duration, recording requirement |
| Lifecycle | Approver, revocation method, consumers, and evidence to keep |

Resources must link to an authoritative inventory source. Do not rely solely on an IP or label typed by the requester. When addresses change or are reused, rules and bindings must be reconciled so the wrong resource is not opened.

For third parties, require an internal owner, partnership end date, individual identity, and support scope. Do not use a single shared VPN account for an entire vendor team and try to infer the actor from a display name in a session.

## 5. Identity, MFA, and device state

### 5.1. Individual identity and current permissions

Each administrator needs a traceable identity. Workloads need appropriate service identities rather than using an employee's VPN account. The gateway and PAM must verify identity sources, authentication levels, and memberships per the configured trust model.

MFA increases authentication assurance, but does not automatically restrict subnets, target accounts, or commands. Someone who passed MFA is still limited to granted tasks. When step-up authentication is needed for sensitive actions, define freshness and required conditions rather than assuming an old login suffices for all work.

Tunnel profiles or shared secrets should not become the sole evidence attributing an operation to an individual. If a shared secret is used in a connectivity relationship, manage it on its own lifecycle while preserving user or workload identity at the appropriate layer.

Client-side tokens, certificates, and private keys must be protected. Do not place target admin credentials into VPN profile files or distribute a config bundle containing a shared secret to everyone. When a device or member leaves permitted scope, there must be a way to revoke corresponding rights rather than just deleting a name from a UI list.

### 5.2. Posture needs a source and freshness

Device conditions can include management status, certificates, security configuration compliance, or organization-defined signals. A `compliant: true` value self-asserted by the client is insufficient evidence. An authoritative source bound to device identity with acceptable freshness is required.

A posture-compliant device must not be assumed immune to compromise. It still requires narrow permissions and protection for data received in sessions. For unmanaged devices, the organization must define whether access is permitted, which channels are allowed, and what data can be received; do not grant broad administrative network access simply because the user authenticated.

When posture or membership changes while a tunnel is open, clear behavior is needed: block new permissions, require re-authentication, restrict access, or terminate per policy. Do not assume checks at connect time cover the entire duration afterward.

### 5.3. Administering the gateway itself

The VPN admin interface, configuration API, and gateway control identities belong to a separate privilege scope. Tunnel users should not inherently reach them. Management paths, policy-editing permissions, admin credentials, and change evidence must be controlled.

An improperly administered gateway can expand network permissions for many users. Therefore, protecting this layer and managing changes are part of PAM, not just protecting credentials on target machines.

## 6. Network segmentation and tunnel policies

### 6.1. Routes are not the whole access control

Routes tell packets where to go, while policies on gateways, firewalls, and targets decide which traffic is accepted. Do not merely push a narrow route list and trust the client cannot alter paths. Enforcement is needed at points the caller cannot modify on their own.

Designs typically need to constrain source, destination, port, protocol, traffic direction, authenticated tenant or group, and duration. Apply default-deny within the chosen scope, opening what is needed rather than the entire internal network.

Network permissions allowing access only to a management port still do not constrain application permissions. Allowing SSH to a machine does not make the `root` account read-only. Accounts, roles, commands, and privilege escalation capabilities need separate control.

### 6.2. Split tunnel and full tunnel

| Model | Meaning of path per config | What to evaluate |
|---|---|---|
| Split tunnel | Part of traffic goes via VPN, other parts take other paths | Route scope, DNS, concurrent connections, and endpoint exposure |
| Full tunnel | Routes traffic per profile scope through the gateway | Capacity, latency, egress, exceptions, and actual enforcement |

A profile name does not prove every packet takes the expected path. Verify IPv4, IPv6, local network routes, DNS, and implementation exceptions. Do not assume full tunnel automatically creates least privilege or split tunnel always drops all controls.

If an endpoint connects simultaneously to another network, evaluate its potential to become an unintended forwarding path. Client controls, segmentation, and gateway-side policies must work together; do not place the entire security boundary on a setting users can change themselves.

### 6.3. Lateral movement and administrative scope

As needed, restrict client-to-client traffic, access to core infrastructure, identity services, and out-of-task management planes. A VPN pool should not become a broadly trusted zone merely because users enter the same gateway.

In a PAM-mediated model, clients may only reach the PAM portal while the broker-to-target path is controlled independently. Verify that no other rules, legacy profiles, or IPv6 allow direct paths outside the intended route.

DNS and inventory must be managed so rules track the right resources. Do not accept an arbitrary address or hostname from a request and let a high-privilege component connect to it. When resources change addresses or network IDs are reused, reconcile bindings and target trust.

### 6.4. Assigned addresses and NAT

Record relationships among identity, device, tunnel ID, assigned address, and time. If the gateway or broker performs NAT, know which address each point actually sees. A shared egress IP is insufficient to distinguish engineers behind it.

Temporary address-based rules must be managed alongside the lease lifecycle. When an address is reassigned, prevent stale rules or flow states from a previous subject from carrying privileges over to a new user. Clean up or reconcile by design before reuse when privilege-inheritance risk exists.

## 7. End-to-end authorization flow

An access flow through VPN and PAM may include:

1. Authenticate identity and device; verify trusted source, assurance level, and current conditions.
2. Select tenant, profile, and network scope from verified permissions, not client-supplied values.
3. Open tunnel, record tunnel reference and assigned address mapping; enforce network policy at enforcement points.
4. Allow the user to reach the PAM portal or exact granted network resources, without expanding to all infrastructure.
5. PAM verifies request, approval, grant, task, and conditions such as recording before opening the session.
6. Broker uses credentials from the vault or issues short-lived rights per supported model, verifying the right target.
7. Target enforces account permissions and task limits; monitoring sources record evidence within defined scope.
8. Upon expiration or revocation, handle tunnel, rules, sessions, credentials, and target permissions across impacted layers.

Each step needs a deterministic result or an unknown state that can be reconciled. A "VPN connected" event is not a decision to open an administrative session. An "approved" message also does not grant routes or credentials if enforcement conditions fail.

## 8. Lifetimes and credentials across layers

### 8.1. Do not use a single TTL for all privileges

| Limit type | Component responsible for enforcing |
|---|---|
| Authentication or certificate validity | Verifying component per policy and session semantics |
| Tunnel duration or idle timeout | Gateway and tunnel management mechanism |
| Temporary network rule or grant expiry | Controller, firewall, or corresponding enforcement point |
| Activation window and PAM session expiry | Grant service, broker, or appropriate agent |
| Credential or lease expiry on target | Issuance mechanism, target system, and revocation process |

Expiration of a token does not prove an existing tunnel has closed; that depends on the authentication mechanism and session policy. Credential expiration also does not automatically end previously authenticated connections. Behavior must be defined for each layer.

What activity idle timeout measures must be clarified. Keepalive packets or background traffic may not reflect user work operations. If a hard cap is required, do not allow heartbeats or reconnects to extend it automatically.

### 8.2. Using secrets without spreading them further

Someone opening a session through a broker does not necessarily need to read passwords or download private keys. Broker or workload identities must have narrow vault permissions, scoped to the right tenant and object. Target permissions must still satisfy least privilege and JEA via real mechanisms.

If business needs require delivering a secret to a client, manage read rights, caches, copies, and how it is rotated or revoked on the target. Disconnecting the tunnel does not invalidate a copied password. Rotation processes must also account for other consumers sharing the credential.

A VPN gateway can observe traffic within its capabilities, but unwrapping a tunnel does not automatically decrypt an independent SSH or TLS session inside it. Recording administrative content requires an authorized capture point and a profile covering the right protocol. VPN flow logs do not replace target-side recordings or task logs.

## 9. Privilege revocation, service failures, and failover

### 9.1. Revocation by impact scope

Reasons for termination include task completion, grant expiration, device falling out of compliance, member offboarding, or suspected compromise. Determine which scope must be blocked rather than always applying a single action to all cases.

A revocation flow may include:

1. Record the decision along with subject, tenant, device, request, and related scope.
2. Prevent issuing new tunnels, network grants, or PAM sessions beyond remaining valid rights.
3. Revoke or expire affected network rules and leases.
4. Disconnect the tunnel when policy requires, while requesting termination of related PAM sessions.
5. Handle credentials, tokens, temporary rights, or target accounts according to risk and integration type.
6. Reconcile results per layer, cleaning up state and assigned addresses per design.
7. Retain evidence and alert on unconfirmed items rather than recording only intent state.

If only one diagnostic session expires, the tunnel may still remain allowed to the PAM portal for other purposes within remaining rights. If an identity or device is fully revoked, the impact scope may be broader. Decisions must follow verified relationships, avoiding closing another person's session merely due to a shared NAT IP or shared target account.

### 9.2. Distinguishing blocking new flows from closing existing flows

Firewalls and gateways have different state-handling semantics. Deleting a rule may not immediately terminate previously permitted connections depending on implementation. Check behavior, flow-state cleanup conditions, and appropriate enforcement points if the requirement is ending access within a committed bound.

Disconnecting a tunnel also does not delete background tasks or privileges already created on target systems. A broker closing a channel does not automatically revoke every API key or password a user previously retrieved. Track network, session, and credential outcomes separately within real scope.

States such as "revocation recorded", "disconnect command sent", and "termination confirmed" must not be collapsed into one milestone. If the gateway or target has not responded, retain pending or unknown status and continue reconciliation.

### 9.3. Old permissions must not resurrect from late events

Controllers may receive duplicate or out-of-order events. Before applying a rule or re-granting network paths, verify authoritative state, revision, and expiry. A stale approval message must not reinstall a revoked rule.

Idempotency keys and bindings should include tenant, subject, request or grant, tunnel, or appropriate lease. Reconnecting must not automatically create a new permission window once the old grant has expired. Reassigned addresses must be reconciled against rules and leftover state from the prior subject.

### 9.4. Failures and HA must have predefined behavior

| Situation | Behavior to design |
|---|---|
| Mandatory identity or policy cannot be verified | Do not grant new permissions on the normal path |
| Posture source is stale | Handle per thresholds and policy; do not trust client-asserted values |
| Policy controller loses connection | Define active rights, lease limits, allowed cache, and stop conditions |
| Gateway failover | Preserve or re-verify identity, expiry, and revocation status; do not extend grants |
| VPN drops while broker holds target session | Apply reconnect or termination rules, keeping original deadline |
| Mandatory recorder unavailable | Block or handle sessions per PAM policy; do not switch to direct access |
| Revocation cannot be confirmed | Alert and reconcile; do not report confirmed termination |

HA configuration synchronization does not guarantee synchronizing all authentication states, leases, or revocations. Verify real capabilities, acceptable staleness, and takeover node behavior. Do not treat having two gateways as proof that all sessions maintain identical assurance after failover.

If break-glass is needed, provide a prepared path with separate identity, scope, duration, evidence, and post-audit. Do not hand out a network-wide profile or a shared admin credential as an automatic fallback branch when IdP, policy, or recording fails.

## 10. Example: vendor entering a diagnostic session over VPN

Suppose a vendor engineer uses an allowed endpoint to diagnose the Payments production machine. Personal identity, device context, and support request have been verified. The design chooses a VPN model reaching only the PAM portal, without opening direct SSH paths from the VPN pool to target machines.

Milestones on the same day and server timezone are defined:

| Permission | Illustrative scope |
|---|---|
| VPN | Connects from 09:00, maximum tunnel cap until 10:00 per policy |
| Network from client | Only to the PAM portal via permitted path |
| PAM | One diagnostic session for the exact machine, activated before 09:10 |
| Target session | Accepted starting 09:05, max 20 minutes, hard stop 09:25 |
| Data and channels | Recording mandatory, no file transfer permission under this profile |

An illustrative permission description may look like:

```yaml
access_ref: remote-diagnostic-241
tenant_ref: tenant-payments
principal_ref: vendor-engineer-17
device_ref: approved-device-17
vpn_scope:
  gateway_ref: vpn-entry-01
  maximum_session_until: "2026-11-26T10:00:00+07:00"
  network_profile_ref: pam-portal-only
network_scope:
  allowed_destinations:
    - resource_ref: pam-portal-prod
      transport: tcp
      port: 443
  direct_management_access: denied
pam_scope:
  resource_ref: linux-payments-prod-01
  account_profile_ref: diagnostic-readonly
  activate_before: "2026-11-26T09:10:00+07:00"
  session_max_seconds: 1200
  absolute_access_until: "2026-11-26T09:25:00+07:00"
  recording_required: true
  file_transfer: denied
```

This is fictitious data describing intent, not a gateway or PAM configuration that can be applied directly. Every attribute participating in authorization decisions must be checked by the server against authoritative sources; do not accept client-asserted payloads as proof of authorization.

After VPN connects, the engineer must still pass through PAM decisions. The broker retrieves or uses scoped credentials without sending the password to the browser. The target account performs only diagnostic tasks supported by appropriate permission and JEA mechanisms.

At 09:25, the administrative session must terminate according to actual limits and be reconciled. The tunnel may remain until 10:00 for permitted scope, but must not be used to extend the old session or create a new target session once the grant has expired.

If the engineer attempts to go directly to the target machine's SSH in an authorized lab test, network policy must block it as designed. If the broker or recording fails, the system must not open a direct path to compensate.

### 10.1. Early revocation branch

If the identity or device is revoked at 09:12, the controller and enforcement points must process affected permissions. Merely blocking new VPN logins is insufficient while tunnels and PAM sessions remain active.

Results must be confirmed independently: the tunnel is disconnected per policy, rules or leases no longer grant access, the broker handled the session, and temporary target rights were cleaned up per model. If commands were only sent, the UI and audit must reflect pending status.

### 10.2. Temporary connectivity loss branch

If the client network drops, policy may specify a narrow reconnect window or immediate termination based on risk and protocol capabilities. Either way, do not reset the 09:25 deadline or skip identity checks on reconnect.

If a launched job remains on the target, identify its scope and permitted handling. Do not infer from "VPN disconnected" that all target-side activity has stopped, nor terminate unrelated jobs in bulk by shared account name.

## 11. Evidence and access monitoring

The correlation chain must run from identity and device to tunnel, network permissions, PAM request, session, and target outcomes:

```text
Principal + device context
    -> VPN session / tunnel reference
    -> address lease and network policy changes
    -> PAM request, grant, and activation
    -> session, target account, and recording
    -> observed actions and revocation results
```

VPN logs should contain enough data to identify gateway, actor, device as verifiable, timestamp, source, assigned address, tunnel reference, profile or policy reference, and outcome. With NAT or multiple intermediaries, record needed relationships to reconcile at the exact timestamp.

PAM and target logs need session references, resources, effective account used, and related events. Correlate by trustworthy references rather than merely matching all events sharing an IP. When IPs are reused, time intervals and lease identities are critical factors.

Do not log passwords, private keys, usable tokens, or complete profiles containing secrets. Packet captures, recordings, and device metadata can also contain sensitive data; restrict viewers, collection scope, export, and retention according to purpose.

Monitor signals such as requests to out-of-scope resources, profile changes, unusual multiple tunnels, non-compliant devices, policy errors, slow revocations, and overdue temporary rules. High traffic or a single access error does not by itself prove compromise; cross-check context and other evidence.

Permissions to edit gateway policies, memberships, PAM scopes, and delete evidence must be governed. A tenant admin should not be able to use support paths or configuration APIs to open permissions for another tenant. Privileged operations on the VPN/PAM platform itself must record actor, reason, and corresponding trail.
