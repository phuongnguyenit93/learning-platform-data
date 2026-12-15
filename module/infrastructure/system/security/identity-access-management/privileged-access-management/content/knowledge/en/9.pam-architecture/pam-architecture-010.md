# Control plane and data plane separation in PAM architecture

## 1. Why separate the two planes?

A Privileged Access Management (PAM) system must both decide who may use administrative privileges and handle the actual use of those privileges on live systems. These two sets of tasks have different operational characteristics and risk profiles.

Approving a production administrative request requires identity info, policies, tickets, and time limits. Forwarding an SSH or RDP session requires stable connections, bandwidth, protocol handling, and continuous monitoring. If everything sits in one block without clear boundaries, heavy session traffic can impact authorization decisions, and a flaw in a protocol parser could reach policy-administration functions.

Separating the **control plane** and **data plane** clarifies where decisions are made, where enforcement occurs, what data crosses each boundary, and how components behave on failure. In PAM, the goal is maintaining least privilege for administrative accounts, service accounts, and sensitive infrastructure, while supporting Just-in-Time (JIT) access, Just Enough Administration (JEA) task limits, credential management, session monitoring, and audit evidence retention.

Plane separation is primarily a decision about responsibilities and trust boundaries. Both planes may be deployed as separate services, processes, clusters, or network zones depending on requirements. Simply naming two service groups differently does not achieve isolation if they share full-privilege admin accounts or can alter each other's internal state.

## 2. Behavioral definitions

### Control plane: decision and orchestration

The control plane manages desired state and conditions for privileged access. Typical functions include:

- Administering catalogs of resources, privileged accounts, and owners.
- Receiving requests, evaluating policies, and orchestrating step-up MFA and approvals.
- Defining privilege scope, JEA profiles, JIT lifetimes, and session recording conditions.
- Distributing versioned configuration to enforcement points.
- Orchestrating provisioning, revocation, and reconciliation of temporary access.
- Orchestrating credential rotation, ingesting status, and supporting investigations.

The control plane does not need to see the contents of every SSH session, every SQL query, or the plaintext value of every secret to perform these duties.

### Data plane: executing access and enforcing controls

The data plane sits on the path of privilege usage or resource access. Typical functions include:

- Gateways or proxies accepting connections within granted scope.
- Brokers using or issuing credentials based on verified authorization.
- Connectors establishing connections to target resources.
- Endpoints or agents enforcing JEA profiles and temporary rights on targets.
- Forwarding SSH, RDP, database streams, or management APIs as supported by the platform.
- Enforcing session limits, terminating sessions, and collecting usage evidence.

The data plane is not a blind pipe devoid of security logic. It must verify execution authority, lifetimes, obligations, and required current state before letting actions proceed. Having the control plane make a decision does not excuse the data plane from verifying that decision.

### Classify operations rather than rigidly labeling services

A single service can perform both types of operations. For example, a vault has APIs to manage access policies alongside APIs that use secrets to establish connections. A credential broker may query the policy engine over a control channel and then use credentials on the access path.

| Activity | Primary role in this lesson's model | Key distinction |
|---|---|---|
| Editing production grant policies | Control plane | Can impact many resources without forwarding a single session |
| Returning a decision for a session request | Control plane | Decision must bind to exact scope |
| Verifying a grant and opening an SSH connection | Data plane | Must verify authorization before granting access |
| Using a vault secret to log into a target | Data plane / sensitive access-path operation | Must not export secrets to users by default |
| Scheduling password rotation | Control plane | Orchestrates timing and workflow only |
| Actually changing a password on a resource | Execution operation via connector | Requires dedicated target rights and outcome handling |
| Capturing session content | Tied to data plane | Should not force every byte through the central control API |
| Searching evidence for audit | Evidence management service | Can be a separate component using appropriate read permissions |

This division is an architectural model for analysis; names in concrete products may vary.

## 3. Reference architecture

```mermaid
flowchart TB
    U[User or workload]
    subgraph CP[Control plane]
        API[Access request API]
        POL[Policy engine and approvals]
        ORCH[JIT and revocation orchestration]
        CFG[Versioned config management]
        API --> POL
        POL --> ORCH
    end
    subgraph DP[Data plane by zone or trust domain]
        G[Gateway / session proxy]
        B[Broker / connector]
        E[Agent or target-side restrictions]
        G --> B
        B --> E
    end
    V[Vault / secrets service]
    T[Target resource]
    AUD[Protected evidence store]
    U -->|Access request| API
    U -->|Authenticated connection| G
    POL -->|Scoped, time-bound decision| G
    ORCH -->|Grant / revoke tasks| E
    CFG -->|Verified configuration| G
    B -->|Use secret within permitted scope| V
    E --> T
    CP -->|Decision and change events| AUD
    DP -->|Execution events and session evidence| AUD
```

The diagram depicts logical relationships; a data flow may connect in the reverse direction or use queues depending on deployment. For example, a connector inside a private network may proactively initiate outbound control channels rather than permitting inbound administrative connections from the central control plane.

The vault and evidence store are drawn separately because they have data boundaries and access permissions requiring independent design. Do not force every component into one of the two boxes and overlook protecting secrets or session recordings.

## 4. Three flows to diagram separately

### Control flow

The control flow carries requests and decisions: which identity gets access, on which resource, for which action, and for how long. It also carries configuration, revocation commands, approval outcomes, and execution status.

An authorization message should use registered resource IDs and profiles. Never let callers specify arbitrary target addresses, admin accounts, or OS commands and treat them as trusted configuration.

### Access flow

The access flow carries live operational traffic: keystrokes and RDP screens, SSH sessions, database queries, API calls, or credential-using actions. This is typically the part needing clear bandwidth, protocol handling, and connection limits.

In a proxy model with content visibility and control, the proxy usually terminates or participates in setting up protocol-level secure channels. That makes it a sensitive component requiring protection. Do not simultaneously assume content is completely opaque to the proxy and expect it to record or filter every action inside.

### Evidence flow

Decision events, provisioning status, and session recordings must correlate, yet can use different transports, priorities, and stores. Large session videos need not travel through the same queue handling interactive authorization requests.

Evidence flows are typically persisted durably before transfer to central storage. Define clearly what "recorded" means: event created in memory, persisted durably locally, or acknowledged by the central store. Those milestones are not equivalent.

## 5. Contract between decision and enforcement

The most critical boundary is the contract from the control plane to the data plane. A standalone `allow=true` value is insufficient to open a safe administrative session.

A grant or lease should specify at least elements fitting the design:

| Contract element | Purpose |
|---|---|
| Request ID and grant ID | Correlation, deduplication, and traceability |
| Authenticated subject | Prevents another identity from using the privilege |
| Resource, account, and action | Bounds where and how access is used |
| Privilege profile | Maps to the executable task set at the target |
| Enforcement point or audience | Restricts which components may accept the decision |
| Policy and related config versions | Explains decisions and detects version skew |
| Activation deadline and access expiration | Bounds when the grant can be redeemed and how long access lasts |
| Mandatory obligations | Session recording, no credential export, file-transfer limits, or other conditions |
| Anti-replay mechanism | Restricts reusing a grant beyond allowed count or scope |

The illustrative example below is not directly deployable configuration:

```json
{
  "grant_id": "grant-610",
  "request_id": "req-610",
  "subject_id": "user:an",
  "resource_id": "server:billing-prod-03",
  "account_id": "account:billing-operator",
  "action": "session.start",
  "profile_id": "billing-service-restart",
  "audience": "proxy:zone-prod-a",
  "policy_version": "pam-access-v8",
  "activate_before": "2026-11-26T03:01:00Z",
  "access_expires_at": "2026-11-26T03:15:00Z",
  "obligations": {
    "record_session": true,
    "credential_export": false,
    "file_transfer": false
  }
}
```

The data plane must verify issuer, integrity, connecting identity, audience, scope, lifetimes, and usage/revocation state per protocol. JSON messages are not inherently tamper-proof. Designs can use authenticated service channels, signed decisions, or online lookups, combined with proper key management and anti-replay state.

Transport encryption and decision signatures solve different problems. Signatures do not hide content; encrypted channels do not prevent an application from replaying a valid grant multiple times. A `grant_id` only identifies; preventing reuse requires enforcing usage counts or equivalent bindings.

The data plane must reject if it cannot support a mandatory obligation. For example, a proxy lacking session recording must never ignore `record_session=true`. Verify the profile is properly deployed on the target before treating JEA constraints as active.

## 6. Complete flow for a JIT/JEA session

Suppose engineer An needs to restart the billing service on a production server for up to 15 minutes. Policy requires fresh MFA, a scoped ticket, independent approval, and session recording. Lifetimes in the example are illustrative choices, not universal standards.

1. **Request:** control plane receives a request bound to an authenticated identity, inventoried resource, account, and specific profile.
2. **Evaluation:** policy engine verifies groups/roles, identity status, MFA, device, ticket, and related conditions from authoritative sources.
3. **Fulfill prerequisites:** if waiting for approval or step-up auth, access is not yet usable. Once fulfilled, the request is re-evaluated against current state.
4. **Provisioning:** orchestrator picks the right zone's data plane and requests preparing temporary access. The connector may create access only within granted scope; tasks carry IDs for safe retry handling.
5. **Confirmation:** data plane and target confirm the profile, temporary rights, recording capability, and related limits. Partial preparation failures must roll back or enter tracked remediation.
6. **Activation:** data plane verifies the grant before activation expiry; maps the exact connecting user and resource. Broker uses a managed credential to establish the connection without returning plaintext to An when policy disallows export.
7. **Usage:** actions traverse defined enforcement points. Proxy, endpoint, and target roles cooperate to bound tasks; never grant a full admin shell merely because the user entered the proxy.
8. **Monitoring:** session evidence and execution events correlate to request ID, grant ID, session ID, and policy version.
9. **Termination:** upon expiry or revocation, the system handles sessions, tokens, and target rights per policy. A reconciler verifies removal and detects residual access.

Control messages may be resent due to timeouts or lost responses. Grant/revoke tasks need idempotency or equivalent state checks so one request does not create extra unintended privileges. Not receiving a response does not suffice to conclude the target operation never occurred.

## 7. Trust boundaries and component permissions

Plane separation provides security value only when permissions and network paths are also constrained. The data plane handles content and protocols from many sources; the control plane can change policies across many resources. Both require protection proportional to their real impact.

| Boundary | Design rule |
|---|---|
| User → control plane | Authentication, anti-forgery, submit and approval permission checks |
| Control plane → data plane | Service identities, mutual auth where appropriate, per-API permissions, scope verification |
| Data plane → control plane | Report status or call needed APIs only; never edit policies or self-issue grants |
| Data plane → vault | Use only secrets granted within resource scope; no rights to list or export all secrets |
| Connector → resource | Least privilege for supported tasks, separated by zone/resource when needed |
| Operator → both planes | Admin privileges separated by function; admin access audited and controlled |
| Component → evidence store | Appropriate write and read rights; restrict trail modification/deletion |

Allowing a proxy to call all control-plane admin APIs using one internal credential expands blast radius if that proxy is compromised. Likewise, giving the control plane direct read access to all secret values or session recordings unnecessarily increases exposed data volume.

Network isolation helps narrow access paths without replacing API authorization. Services inside the same private network still require authentication and permission checks. Status messages from connectors must also be source-verified and bound to valid tasks; a self-reported "privileges removed" message should not be the sole evidence for highly sensitive resources.

### Do not turn connectors into arbitrary relays

Connectors typically have network reach to sensitive resources. They should accept only cataloged resources and operations, verify resource mappings at execution time, and restrict outbound connections per need.

Allowing requests containing arbitrary URLs, hostnames, or command strings can turn a connector into an internal access pivot outside PAM scope. Resource IDs from the control plane must resolve via trusted config, never unverified user-supplied strings.

## 8. Partitioning to limit blast radius

One control plane can coordinate multiple data-plane pools placed near resources in each zone, environment, or trust domain. This reduces latency and contains failures or compromises within a single execution pool.

For example:

- Production data planes reach only designated production resources.
- Development data planes use separate credentials, identities, and configs.
- Sensitive zones have dedicated connectors and management paths per zone requirements.
- Workloads receive dedicated identities instead of sharing operator accounts.

However, a shared control plane can still be a high-impact point. If one administrator can edit policies for all zones, splitting proxies by zone does not stop them from expanding access via policy. Separate admin permissions, config-rollout scopes, and review workflows accordingly; for stricter isolation, separate control domains as well.

Never assume plane separation automatically produces tenant isolation or prod/dev isolation. Those properties must be verified across identities, keys, data, network paths, admin workflows, and authorization policies.

## 9. Connectivity loss and degraded behavior

A key design question is: "If the control plane fails during an active administrative session, what happens?" There is no single answer for every resource. Behavior must be predefined by request type, session phase, and sensitivity.

| Scenario | Behavior to define |
|---|---|
| Cannot evaluate new requests | Never convert errors into allow; return trackable error state |
| Valid grant not yet activated | Activate only if local checks/revocation mechanics and policy allow; if mandatory online checks cannot run, block |
| Active session loses control channel | Apply lease bounds and pre-approved continuation/termination rules |
| Proxy restarts | Flag interruption, clean up residual rights, evaluate reconnect requests |
| Vault unavailable | Do not open connections needing unretrievable credentials; handle active sessions per real session mechanics |
| Cannot record mandatory session | Block new session launches; handle existing sessions per recording-loss policy |
| Cannot ship evidence to central store | Continue only within defined durable buffering and limits |
| Target unreachable during privilege removal | Record unverified state, retry with bounds, trigger remediation |

"Fail closed" must be spelled out concretely. Blocking new grants does not automatically dictate how active sessions behave; killing all sessions instantly can disrupt sensitive work. Policies must clarify when sessions may continue until expiry, when they must close early, and which component enforces that.

### Limits of offline operation

The data plane can verify signatures, expirations, and some local attributes when disconnected from the control plane. It cannot know someone was just suspended in the identity system or a grant was just revoked if that info has not reached enforcement.

Therefore, allowing privilege use while disconnected creates a revocation lag window. Short leases, periodic re-evaluation, event notifications, and max stale-data windows bound this lag. If a resource requires online confirmation on every use, losing confirmation capability must block that action.

Caching policy bundles and caching decisions are not the same. A verified policy bundle can still evaluate against stale risk attributes or identity states. Engines need freshness rules per fact, not merely policy version checks.

### Emergency access

Break-glass paths must be pre-designed with protected identities/credentials, minimal feasible scope, trigger conditions, evidence capture, and post-use reconciliation. Never treat an unresponsive control plane as an excuse to open an uncontrolled admin backdoor.

If break-glass is meant for when central components fail, dependencies like ticketing, approvals, and evidence capture also need appropriate plans. An emergency workflow wholly dependent on the very failing service will fail its operational objective.

## 10. Revocation is a distributed workflow

The control plane marking a grant revoked does not mean real privileges vanished. Proxy sessions, login tokens, group memberships, database permissions, or exported credentials may remain.

A revocation flow must distinguish milestones:

```text
Expiration detected / risk event
    -> Revocation decision
    -> Block new activations or grants
    -> Dispatch requests to enforcement points
    -> Enforcement points confirm processing
    -> Verify target-side state
    -> Close task or alert on residual privileges
```

While incomplete, keep states like `REVOKE_REQUESTED` or `REVOKE_UNCONFIRMED` rather than reporting immediate success. Exact state names depend on the product; what matters is not conflating "sent" with "enforced."

Removing a group member may not invalidate issued tokens. Changing a password rarely kills all authenticated sessions. The data plane and target systems must coordinate closing sessions, removing rights, invalidating tokens, or taking other protocol-supported measures.

If credentials can be exported, revocation carries extra risk: recipients may use them outside the proxy. Designs must decide whether export is allowed, restrict usage paths, use short-lived credentials where suitable, and rotate/disable per procedure. Sessions already opened with that credential still require inspection.

A useful operational metric is latency from revocation decision until privilege is genuinely unusable. Track both latency and unconfirmed tasks to avoid a false picture of success built by counting dispatched messages.

## 11. Scaling, availability, and version compatibility

Both planes usually scale differently:

| Component | Primary load driver | Scaling constraints |
|---|---|---|
| Request API and policy engine | Request rate, attribute lookup cost, decision latency | Policy consistency, fact freshness, deduplication |
| JIT/rotation orchestrator | Task count and target response times | Retries, idempotency, privilege bounds, reconciliation |
| Session proxy | Concurrent sessions, bandwidth, protocol processing | Session state, memory, network paths to targets |
| Session recorder | Write throughput, storage speed, data transfer | Buffer capacity, durability, retention limits, content protection |
| Connector | Connection and operation count per zone | Target resource limits and fault isolation |

Adding proxies does not guarantee live SSH/RDP sessions migrate without interruption. If the platform lacks session-state migration, proxy failures drop connections. HA plans must accurately state guarantees for new requests versus existing sessions.

During upgrades, a new control plane may emit obligations an older data plane does not understand. Version contracts and enforcement-capability info are needed; mandatory obligations must never be silently ignored. Canary rollouts on one execution pool can be monitored before expanding, with rollback to known versions.

Config rollback does not remove grants issued under a faulty config. Locate affected grants/sessions and decide to re-evaluate, terminate, or revoke. While multiple versions coexist, evidence must show which version actually decided and which version enforced.

## 12. Observability and audit evidence

Separating planes increases the need for evidence correlation. A control-plane event proves only what the system decided or orchestrated; data-plane events and target state show what actually happened.

| Source | Suggested evidence |
|---|---|
| Control plane | Requester, resource, action, approver, policy version, grant, and lifetime |
| Data plane | Handling proxy/connector, verification time, applied obligations, session ID, and execution errors |
| Target system | Created/removed rights, target identity used, task outcomes, and login trails |
| Evidence system | Durable storage state, recording references, integrity, and evidence access events |

Correlate request IDs, grant IDs, task IDs, and session IDs across protocols. Synchronizing clocks and recording both occurrence and ingestion timestamps aids latency analysis; do not infer global ordering across all events solely from central log arrival times.

Metrics to monitor include evaluation latency, provisioning failure rate, concurrent sessions, recording capacity, remaining buffer capacity, config freshness, and unconfirmed revocation tasks. Alerts should distinguish a control plane unable to decide from a data plane unable to enforce.

Never log passwords, private keys, or tokens for tracing convenience. Session recordings can contain sensitive data and require viewing rights, encryption, integrity protection, and retention management. Someone allowed to edit policies does not automatically need access to view all session recordings; investigators do not automatically need rights to issue grants.

## 13. Common misconceptions and design mistakes

| Misconception or mistake | Impact | Remediation |
|---|---|---|
| Splitting two services yet sharing full-privilege accounts | Compromising one compromises the other | Dedicated identities, functional permissions, protected APIs |
| Data plane only needs to trust an `ALLOW` flag | Access reused for wrong subject, resource, or duration | Scoped grants, verification, and enforcement obligations |
| Control plane must forward every session byte | Session traffic impacts authorization path | Separate control, access, and evidence flows per need |
| Data plane allowed to operate indefinitely on stale config | Cannot bound exposure of revocations or policy edits | Explicit staleness limits, leases, and disconnect rules |
| Revocation done once message is sent | Undetected residual privileges | Confirm enforcement and reconcile target state |
| Credential rotation always closes old sessions | Authenticated sessions keep running | Handle sessions/tokens and credentials per mechanism |
| Proxy guarantees least privilege for all tools | Broad shell or target rights bypass intended profile | Constrain at endpoint, target roles, and access-path controls |
| Plane separation automatically creates zone isolation | Shared control plane or credentials still have wide blast radius | Partition across admin rights, identities, keys, and network |
| Losing audit is merely a minor error | Unproven privileged activity | Predefine durable buffering, blocking, or termination per case |

## 14. Design exercise and self-check criteria

Suppose an organization has production resources in two regions and one development environment. Engineers need JIT/JEA admin sessions; a workload needs database credentials; security needs session investigation and verified revocation under high risk.

Sketch the architecture with the control plane, data-plane pools, vault, target systems, and evidence store. On every link, note data type, service identity, permitted operations, and behavior if that link drops.

Scenarios you must be able to explain:

1. **Valid request:** who decides, who prepares temporary access, who verifies the grant, and where is the JEA profile enforced?
2. **Scope spoofing:** what prevents a development grant from opening a production session?
3. **Recording failure:** what does the system do if the recorder fails before or during a session requiring recording?
4. **Control-plane outage:** how are new requests, unactivated grants, and active sessions handled differently?
5. **Risk event:** when a user is suspended, how long does it take to block new access and verify old access was removed?
6. **Compromised connector:** which resources, secrets, and control APIs can that component reach?
7. **Credential rotation:** who orchestrates, who changes at the target, and how is app health verified?
8. **Audit:** from a target session, can you trace back to approval, grant, policy version, and revocation outcome?

An acceptable design must demonstrate clear boundaries between decision and enforcement, least privilege between components, scoped/time-bound contracts, explicit failure behavior, and evidence reflecting true state. Together, these ensure separating the control plane and data plane directly serves daily privileged access control and incident response.
