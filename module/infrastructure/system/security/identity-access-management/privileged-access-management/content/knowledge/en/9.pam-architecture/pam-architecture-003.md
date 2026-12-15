# Session proxy

In Privileged Access Management (PAM) architecture, a **session proxy** is an intermediary component that establishes and forwards privileged access sessions between a user and a target resource. This component creates a policy enforcement point along the session path while providing data to monitor and investigate administrative activity.

This lesson belongs to the **PAM Architecture** chapter, within the scope of controlling administrative accounts, service accounts, and sensitive infrastructure. The focus is on designing a session proxy integrated with resource inventory, least privilege, Just-in-Time (JIT) access, Just Enough Administration (JEA), vaults, credential rotation, and audit evidence retention. For automated service tasks, distinguish administrative sessions routed through a proxy from application flows that retrieve secrets or use workload identities; not every service connection needs to become an interactive session through a session proxy.

After this lesson, you can:

- Explain the role of a session proxy and its relationship to the vault, policy engine, and session recording system.
- Describe the flow of opening, monitoring, and terminating an administrative SSH or RDP session.
- Identify proxy-bypass access paths, limitations of session recording, and risks originating from the proxy itself.
- Propose operational policies, availability designs, and evidence requirements for a production access scenario.

## 1. What problem does a session proxy solve?

Suppose an administrator needs to modify configuration on a production server. If they receive an administrative password and connect directly, the organization must solve several problems separately: who actually used the account, how long access was granted, what the session did, whether the session can be terminated immediately, and whether the password remains usable after the maintenance window.

A session proxy routes connections through a PAM-managed component:

```text
Administrator → Session proxy → Target resource
                      ↑
        Policy, credentials, session recording
```

This model can help:

- Bind a session to an individual identity, resource, justification, and approved duration.
- Use target credentials without displaying them to the user, when supported by the protocol and integration method.
- Restrict which protocols or sub-channels are permitted.
- Monitor, record activity, and terminate proxy-managed connections upon violations.
- Correlate sessions with evidence for auditing and incident response.

These benefits must be deliberately designed and configured. Simply placing an intermediary host on the network does not produce all of those controls. Nor does a session proxy automatically reduce the target account's privileges: if the target account is still `root` or holds full system-wide administrative rights, the session's potential impact remains vast.

## 2. Distinguishing from adjacent components

| Component | Primary role | Relationship to session proxy |
|---|---|---|
| Identity provider (IdP) | Authenticates identities, supplies context such as MFA or user groups | Provides authentication input; does not prove a specific administrative action is permitted |
| PAM policy engine | Evaluates who may access which resource under what conditions and duration | Makes authorization decisions; the proxy enforces decisions related to connections and sessions |
| Vault | Protects secrets, controls retrieval and credential rotation | Can supply credentials to the proxy; does not itself forward or record sessions |
| Session proxy | Mediates protocols and enforces controls along the session path | Connects users to target resources and emits session data |
| Bastion or jump host | Provides an entry point into an administrative network | May just be a host to log into and then SSH/RDP onward; control depth depends on implementation |
| VPN | Provides network transport according to network policy | Can serve as an initial access layer; does not replace per-account and privileged-session policies |
| Session recorder and evidence store | Collects, stores, and protects activity data | May be co-located with or separate from the proxy; requires dedicated access controls and integrity protection |
| Agent on target host | Enforces controls or collects events at the resource | Supplements visibility into what happens inside the operating system |

A product may combine several roles into one service. When designing the architecture, still explicitly identify where authentication happens, where authorization decisions are made, where credentials are handled, and where evidence is stored.

A jump host that merely gives users a shell can also become a place from which they open arbitrary connections. To use it as a PAM control component, add appropriate policies, credential management, monitoring, and egress restrictions.

## 3. Trust boundaries in the architecture

The architecture can be divided into three flows with different protection requirements:

1. **Control flow:** authentication, approval, policy evaluation, authorization grant, and privilege revocation.
2. **Session data flow:** SSH, RDP, or proxy-supported protocol traffic between client, proxy, and target host.
3. **Evidence flow:** events, session recordings, metadata, and verification data sent to storage.

```mermaid
flowchart LR
    U[Administrator] -->|Auth and request| C[PAM control]
    I[IdP and MFA] --> C
    C -->|Time-bound session grant| P[Session proxy]
    U -->|Approved session connect| P
    V[Vault or credential issuer] -->|Authorized credential| P
    P -->|SSH or RDP| T[Target resource]
    P -->|Events and recordings| E[Evidence store]
    T -->|Target audit| A[Log collection system]
    C -->|Policy decisions| A
    A --> S[Monitoring and investigation]
    E --> S
```

The diagram illustrates logical roles; each role does not have to be a separate server.

### 3.1 Two connection legs and visibility

A proxy capable of inspecting content typically terminates the client connection and initiates a separate connection to the target. This creates two security legs:

- Client to proxy: the client must verify the proxy service's identity.
- Proxy to target: the proxy must verify the exact target host and use the credential authorized for that resource.

For SSH, verifying target host keys or certificates reduces the risk of connecting to an impostor machine. For RDP, verify machine identity and configure security settings appropriate to the deployed authentication mechanism. Do not skip target identity verification by default merely because the connection originates inside an internal network.

If the proxy merely forwards an end-to-end encrypted stream without terminating or decrypting the protocol, content visibility is limited. Designs must state clearly whether the proxy sees connection metadata, terminal content, screen images, or application-level events. You cannot simultaneously assume the proxy sees zero content and still expect it to record every action inside that exact stream.

### 3.2 The proxy becomes a high-sensitivity asset

Depending on architecture, the proxy may handle credentials, screen data, administrative commands, or connections into many production zones. If compromised, the proxy can become a launchpad for attacking numerous resources.

Required safeguards include hardening, patching, a dedicated service identity, least-privilege secret retrieval, network path controls, key protection, and configuration-change monitoring. Proxy administration permissions, vault management permissions, and evidence viewing permissions should be separated by responsibility.

## 4. Lifecycle of a controlled session

A reference flow can proceed as follows:

1. **Resource identification:** the user selects a target machine from an inventoried catalog. Each resource has an owner, environment, sensitivity level, and supported protocol set.
2. **Identity authentication:** PAM authenticates the user via the IdP and applies MFA per policy. Device or location context should only be used if the system actually collects and verifies those attributes.
3. **Access request:** the request specifies resource, target role, purpose, change or incident ID, and requested duration.
4. **Evaluation and approval:** policy checks permissions, scope, time, and approval requirements. If conditions are insufficient, no session is created.
5. **Session grant creation:** the system issues a time-bound authorization or token bound to the user and resource. The proxy checks validity before connecting; mechanisms must limit replay or opening sessions outside approved scope.
6. **Credential preparation:** the proxy receives credentials from the vault, uses a short-lived certificate, or obtains a temporary credential depending on integration capabilities. The credential holds only needed target permissions.
7. **Connection establishment:** the proxy verifies the target machine, logs in with the provisioned identity, and enforces policies on protocol channels. A session-start event is logged with a unique session ID.
8. **Operation and monitoring:** activity traverses the proxy and is recorded per policy. Anomalous events can trigger alerts, re-checks, or session termination.
9. **Session termination:** the user disconnects, duration expires, or the session is terminated. The proxy closes related connections and logs the termination reason.
10. **Revocation and reconciliation:** temporary permissions are revoked, and credentials are destroyed or rotated where appropriate. Recordings and target events are reconciled to verify whether revocation completed or follow-up actions remain.

Distinguish these time bounds:

| Time bound | Meaning |
|---|---|
| Session grant activation window | How long the user is allowed to initiate the connection |
| Access approval window | The time window during which activity is permitted |
| Maximum session duration | Limit on total elapsed time of an opened session |
| Inactivity timeout | Idle duration before the session is closed, as measured by the protocol |
| Credential or certificate lifetime | When the credential is no longer accepted for new authentication |

Expiration of a credential or session-launch token does not mean an already-authenticated connection automatically closes. For instance, an SSH certificate expiring after login does not automatically disconnect an active SSH session. To bound active sessions, dedicated enforcement is needed on the proxy or target.

## 5. Controlling SSH through a session proxy

SSH encompasses multiple channel types and tasks. Checking login success alone is insufficient to define the entire access scope.

| SSH capability | Risk or limitation to consider | Reference control |
|---|---|---|
| Interactive shell | Users run multiple actions in one shell and may escalate if target permits | Minimum OS privileges, scoped `sudo`, target auditing |
| Non-interactive command execution | May not allocate a terminal like interactive sessions | Verify recording support for exec channels and command metadata |
| SCP or SFTP | Data can be exfiltrated or uploaded to the system | Separate file-transfer policy, log metadata, and enforce location controls where possible |
| TCP forwarding | Can tunnel to other services, exceeding approved resource scope | Disabled by default when unneeded; enable only with specific purpose and scope |
| Agent forwarding | Allows remote hosts to request signatures from the user's agent, increasing abuse risk if that host is compromised | Restrict or disable when unneeded; avoid carrying auth capabilities to unintended targets |
| X11 forwarding and extended channels | Creates extra data transfer and interaction surfaces outside the shell | Enable only channels defined in approved policy |

A session proxy does not automatically support inspecting or blocking all items above. Verify both proxy capabilities and target-side SSH configuration, especially when alternative clients can connect or multiple channels can open within a single connection.

### 5.1 Why command string filtering is not JEA

An allowlist based on regular expressions can be bypassed or affected by shell expansion, scripts, aliases, interpreters, editors with shell-escape features, or commands invoking other programs. When a user still holds a shell with broad privileges, blocking a few command names does not form a reliable authorization boundary.

To properly constrain operational capability, combine target-side permissions: OS roles, carefully crafted `sudo` rules, constrained administrative endpoints, or task runners with controlled inputs. JEA in the Windows ecosystem also carries a specific meaning involving constrained PowerShell endpoints; an RDP proxy or command filter does not create that mechanism on its own.

### 5.2 Terminal output is not the host's full behavior

Terminal recordings show what passes through the terminal channel, yet they may miss file transfers, tunneled connections, or changes made by background programs. Displayed output also does not always map one-to-one with actual processes and syscalls executed.

Consequently, investigating SSH sessions typically requires combining the PAM session ID with authentication logs, privilege-escalation events, and target host auditing. Collection scope must be documented clearly so auditors understand what the evidence proves.

## 6. Controlling RDP through a session proxy

With RDP, administrators interact with a graphical interface. Depending on the solution, the proxy or recorder can capture the screen and related events, though video recording alone does not fully explain every change inside the operating system.

Key design considerations include:

- **Login identity:** specify whether personal accounts, ephemeral accounts, or managed shared accounts are used; clearly link the PAM user to the actual Windows account.
- **Target permissions:** which groups the account belongs to, how privilege elevation works, which applications can run, and how long permissions last.
- **Device and data redirection:** clipboard, drives, printers, and other redirection channels must be permitted only per need. A screen recording does not guarantee visibility into all data transferred across these channels.
- **Interface scope:** if only one administrative tool is needed, evaluate publishing a single application or restricted environment. Even a remotely published app requires checking whether the app can spawn a shell or other tools.
- **Sign-out and disconnect:** closing the proxy connection may merely leave the Windows session in a disconnected state. Check logoff policies and mechanisms handling lingering target sessions.
- **Machine reboot:** a reboot may terminate the current connection; reconnecting must respect still-valid access rights and be recorded under the proper or new session per design.

On-screen information may contain secrets or sensitive data. RDP recordings therefore require viewing permissions, access logging, retention limits, and masking or data-minimization methods where feasible while still meeting control objectives.

## 7. Preventing proxy bypass paths

A proxy controls only the sessions that actually pass through it. If an administrative workstation can still SSH directly to production using another credential, users can bypass this checkpoint.

### 7.1 Design network and authentication controls together

For example, a production Linux zone might apply:

- Administrative SSH ports accept traffic only from designated proxy nodes or an independently controlled emergency path.
- User workstations have no direct administrative network path to this production host group.
- Target accounts and auth policies leave no uninventoried personal credentials with broad privileges.
- Egress from the proxy reaches only required target resources and supporting services, rather than the entire internal network.
- Across multiple trust zones, use zone-appropriate proxy or connector pools to reduce blast radius if one component is compromised.

Network source restrictions do not replace target-side authentication and authorization. The target machine still must verify connecting identity and the account's actual permissions.

### 7.2 Inventory other administrative paths as well

Paths to include in the threat model may encompass hypervisor consoles, cloud consoles, legacy VPNs, remote support tools, device management ports, management agents, or local emergency accounts.

Not every path must route through the same session proxy. However, each path needs an owner, purpose, risk-appropriate equivalent controls, and evidence capture. An emergency path independent of PAM may be necessary to recover PAM, yet it must not become an unmonitored routine access channel.

## 8. Coordinating with vault, JIT, and least privilege

### 8.1 Hiding credentials is only one layer of defense

Having the proxy use credentials on the user's behalf reduces the need to share or copy passwords. Credentials may still exist in memory or processing pipelines of participating components, depending on the integration approach.

Users can also perform dangerous actions inside a legitimate session without ever knowing the password. Therefore, combine least privilege, time bounds, channel controls, and activity monitoring.

A proxy should only be allowed to retrieve credentials belonging to the resource set it serves. The proxy's service identity must be protected and revocable; do not grant every proxy read access to the entire vault merely to simplify deployment.

### 8.2 JIT must tie into target state

JIT can be implemented in several ways: adding a temporary permission, creating a temporary account, issuing a short-lived certificate, or opening a time-bound connection grant. Distinguish between:

- **Connection grant:** the user is allowed to open a session through the proxy.
- **Account grant:** the login identity is accepted by the target.
- **Action grant:** the account on the target is permitted specific tasks.

A design that only time-bounds opening a proxy session while leaving a shared admin account permanently privileged still leaves broad privileges on the resource. If JIT creates or modifies target permissions, permissions must be revoked and verified after the session.

### 8.3 Credential rotation must consider dependencies

For shared managed credentials, avoid uncoordinated password changes that break active sessions or other tasks using that credential. Service accounts may also be used by applications outside PAM; rotation must update dependent consumers and have an appropriate recovery plan.

For ephemeral credentials, favor designed expiration or revocation and check cleanup of created accounts, permissions, or keys. Closing a connection does not mean permission changes have been cleaned up.

## 9. Accountability and evidence protection

### 9.1 Linking individual identity to target sessions

If multiple users share one administrative account, target host logs may show only that account name. Attribution requires a correlation chain:

```text
Individual identity
  → Request and approval decision
  → PAM session ID
  → Target account, resource, and connection
  → Session recording and target events
```

Individual accounts or per-session ephemeral credentials typically improve distinguishability when supported by the environment. If a shared account must be used, store sufficiently accurate mappings and control direct access paths that could break that mapping.

### 9.2 Minimum metadata for a session

Fields to consider include:

| Data group | Examples |
|---|---|
| Correlation | `session_id`, `request_id`, change or incident ID |
| Identity | User identifier from IdP, target account, proxy identity |
| Scope | Target resource, environment, protocol, granted role |
| Policy | Policy rules and version, approver, authorized duration |
| Timing | Start, end, grant issuance and revocation timestamps |
| Outcome | Connection success or failure, disconnect reason, revocation result |
| Evidence | Recording reference, recorded scope, gaps, and transfer status |

Time synchronization and consistent correlation IDs aid log cross-referencing. Do not record passwords, private keys, or authentication tokens in metadata for investigative convenience.

### 9.3 Integrity, availability, and retention

The evidence store requires appropriate encryption, read access controls, access auditing, and mechanisms to detect or prevent unauthorized modification/deletion. Immutable storage per policy and key protection separated from proxy operational privileges can be used.

Hashes help detect tampering against a trusted reference value. If an attacker can alter both the recording and the hash in the same store, hashing alone does not provide tamper-evident proof. Designs may require signatures, timestamps, or an independent store holding verification values.

Retention periods depend on investigative, audit, and organizational regulatory needs. Post-retention deletion must also follow policy. Playback capability must be tested periodically to avoid cases where data exists yet decryption keys or playback tools are missing.

## 10. Availability and failure behavior

Sitting on the administrative access path makes the proxy both a control point and an operational dependency. A single-node design can remove the ability to maintain infrastructure if that node fails.

### 10.1 Scaling and redundancy

- Deploy multiple nodes across zones and required capacity; load balancing must understand protocol and connection requirements.
- Size for concurrent sessions, protocol-processing CPU, bandwidth, recording buffers, and evidence upload throughput.
- Account for latency to target hosts and recording stores; RDP and SSH have different resource profiles.
- Protect and make redundant the control service, vault, name resolution, time sync, and evidence store according to actual dependencies.

Adding a standby proxy does not automatically migrate active sessions. If the node handling a session dies, the connection may drop; users typically must open a new session per policy. Document and test actual session-persistence, reconnect, or recovery capabilities offered by the solution.

### 10.2 Explicit decisions when dependencies fail

| Failure | Reference behavior to design |
|---|---|
| Cannot authenticate or evaluate policy | Reject new sessions when no valid authorization basis exists |
| Vault unavailable | Reject new sessions needing vault credentials; evaluate established sessions separately |
| Recorder or evidence store interrupted | For sessions requiring recording, use bounded protected buffering if permitted; define when to reject or terminate |
| Control service loses contact with proxy | Specify up to what limit existing sessions may continue and how the proxy enforces expiration |
| Proxy node fails | Alert, identify affected sessions, handle target-side state, and allow reconnection via valid workflow |
| Permission revocation or rotation fails | Emit an outstanding remediation event with an owner and completion verification step |

For mandatory recording, local buffers must be encrypted, capacity-bounded, and monitored. Specify what happens when the buffer fills, the node loses storage, or outage duration exceeds thresholds; never silently treat an evidence-deficient session as fully recorded.

Active-session policy should be separate from new-session policy. A session that already holds credentials and a target connection might continue during a brief vault outage, yet still must honor designed lifetimes and continuation rules. If deciding to terminate active sessions, consider the impact of interrupting ongoing maintenance operations.

### 10.3 Emergency access

Break-glass paths require clear identities, permissions, trigger conditions, lifetimes, and usage evidence. When needed independently of PAM to recover from an outage, ensure you know how to audit that path and reconcile once the system returns. Emergency credentials are protected, tested for availability, and rotated after use per appropriate policy.

## 11. Example: maintaining a production Linux service

An engineer needs to restart the `billing-api` service on `prod-linux-07` during a maintenance window. Requirements allow only that task for 30 minutes, with no file transfer and no tunneling to other services.

### 11.1 Desired policy

The configuration below is an **illustrative model**, not syntax of a PAM product or a directly deployable config:

```yaml
access_policy:
  name: production-service-maintenance
  requester_group: production-operators
  target_asset: prod-linux-07
  protocol: SSH
  target_role: billing-service-operator
  justification_required: true
  change_reference_required: true
  approval_required: true
  mfa_required: true
  maximum_session_minutes: 30
  idle_timeout_minutes: 5
  recording_required: true
  channels:
    interactive_shell: true
    file_transfer: false
    tcp_forwarding: false
    agent_forwarding: false
    x11_forwarding: false
```

Attributes such as `mfa_required` or `recording_required` express policy intent. Actual deployment must specify the checking component, check evidence, and behavior when that component is down.

### 11.2 Actual permissions and connection paths

- The target account holds only operational rights required for `billing-api`; if `sudo` is used, restrict commands, arguments, and dependencies that could broaden privilege. Also assess permissions to edit scripts or unit files invoked by the administrative command.
- Production hosts accept administrative SSH only from designated proxy pools. File transfer and forwarding channels are restricted at layers capable of enforcing them.
- The proxy uses vault-managed or short-lived credentials; the user is mapped to the exact request and session ID.
- Service logs and target auditing confirm restart timestamps. Terminal recordings add operational context.

Allowing an interactive shell still lets users perform actions within the account's base permissions. If the requirement is truly a single fixed operation, evaluate whether a constrained administrative task is more appropriate than granting a shell.

### 11.3 Termination and reconciliation

When the engineer exits or 30 minutes elapse, the proxy closes the session per policy. The system revokes temporary privileges and handles credentials per the chosen mechanism. Operators reconcile restart events, change IDs, session duration, and revocation state.

If the connection drops while a background process or task continues on the target host, evaluate that task separately. Disconnecting the session proxy does not guarantee every action started on the target has stopped or been rolled back.

## 12. Incident response scenario

Monitoring detects a session approved for service maintenance attempting to access a different resource. A response procedure may include:

1. Identify the session ID, user, resource, target account, and authorizing policy.
2. Check visibility scope: did the event originate from the proxy, target host audit, or another monitoring tool?
3. Terminate the suspected session and revoke rights to open new sessions per incident decision.
4. Inspect other active sessions, credentials, tokens, network connections, and tasks on the target. Disable accounts or rotate credentials per incident scope as needed.
5. Preserve relevant recordings and logs, restrict evidence access, and log responder actions.
6. Determine whether a bypass path or excess privilege enabled the behavior; fix controls before restoring access.

Revoking privileges in PAM, closing connections, and revoking operational capability on the target are distinct actions. Procedures must confirm outcomes of each action appropriate to the incident.

## 13. Verifying the design in practice

In an authorized lab environment, the following scenarios can validate the architecture. These are practice suggestions for learners, not test results of a specific product.

| Scenario | What to observe |
|---|---|
| Open session without permission or past expiration | Connection denied, explanatory event logged, no unintended privilege created |
| Direct access from user machine to target host | Out-of-design admin path blocked or handled as a controlled exception |
| Use forwarding or file transfer when prohibited by policy | Channel denied at enforcing layer; attempt logged per design |
| Keep session open up to maximum duration | Session handled per policy, rather than only expiring the launch token |
| Lose connectivity to vault or evidence store | New and active sessions behave per failure design |
| Stop one proxy node | Know which sessions dropped, how to reconnect, and how target state is handled |
| Privilege revocation fails | Alert and follow-up task generated; session not treated as cleanly revoked |
| Trace a session for audit | Can link user, request, target account, recording, and relevant audits |

Useful operational metrics include session launch success rate, setup latency, concurrent sessions, evidence upload lag, missing recordings, out-of-band bypass attempts, and revocation completion time. A dashboard showing only that the proxy is alive is insufficient to reflect access control and evidence preservation.

## 14. Key takeaways

A session proxy provides a control point for privileged sessions, yet its effectiveness depends on policies, target permissions, and controlling alternate access paths. The vault protects credentials; JIT bounds when access is active; least privilege and action constraints reduce scope; session recording and auditing provide complementary evidence.

An operable design must clearly answer: who is accessing, which resource, with what permissions, for how long, over which channels, where the evidence resides, and how access and target tasks are handled when failures occur.
