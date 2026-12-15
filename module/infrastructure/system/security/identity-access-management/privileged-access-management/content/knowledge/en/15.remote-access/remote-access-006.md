# SSH Proxy

## 1. Objectives and scope

An SSH proxy is an intermediary component on the SSH access path from an operator to a target system. In Privileged Access Management (PAM), the proxy helps centralize administrative paths, enforce access policies, and link technical activities to the requester's identity.

After this lesson, learners can:

- Distinguish a connection-forwarding jump host from a proxy that terminates and re-establishes SSH sessions.
- Identify where authentication, authorization, credential storage, and evidence collection take place.
- Design access paths according to least privilege and Just-in-Time (JIT).
- Use `ProxyJump` in a lab and recognize the security limits of this model.
- Test blocking bypass paths, restricting forwarding, and revoking privileges.

The scope is administrative access to organization-authorized servers. Addresses, accounts, and filenames below are lab examples only; configuration commands are not executed automatically in this lesson.

## 2. Starting scenario

The operations team needs to handle an incident on `app-01` in the application zone. Personal machines must not open direct connections to the server's SSH port. The on-call engineer must request access with a change ID, authenticate strongly, and be allowed access for only 30 minutes.

If the solution is merely adding a Linux machine that can SSH to every server, the organization only has a transit point. PAM goals also require answering the following questions:

1. Who initiated the access and which work request authorizes that access?
2. Which machine can this person reach, which account can they use, and which privileges can they exercise?
3. Where do credentials reside, who may use them, and when do they expire?
4. What kind of activity can be observed, and what lies outside observation capability?
5. When the request expires or is revoked, how are new connections and open sessions handled?

Answers must come from configurations and test evidence. The label "SSH proxy" on a diagram does not automatically create these controls.

## 3. Two models to distinguish

### 3.1. Connection-forwarding jump host

In this model, the SSH client authenticates with the jump host and requests TCP forwarding to the target machine. The SSH client then establishes an SSH connection to the target machine through that forwarded channel. The user must hold permissions at both points.

```text
User workstation
  ├─ SSH to jump host: authenticates user at gateway
  └─ SSH to target machine, transported via gateway
       └─ authenticates user and host key of target machine
```

OpenSSH supports this access pattern via `ProxyJump` or the `-J` option. Jump host-specific settings must be declared for that host itself; do not assume target machine options also apply to the jump host. [OpenSSH documentation on ProxyJump](https://man.openbsd.org/ssh_config#ProxyJump).

When the client properly verifies the target machine's identity, the jump host merely forwards the inner SSH stream and does not inherently read commands or screen output of that stream. Packet capture at the gateway is therefore not equivalent to recording administrative session contents.

### 3.2. Session-terminating SSH proxy

Some PAM systems accept an SSH connection from the user and then create a separate SSH connection to the target machine. These are two separate trust relationships:

```mermaid
flowchart LR
    U[Operator] -->|User-side SSH| P[PAM Proxy]
    P -->|Target-side SSH| T[Target server]
    P --> A[Check policy and request]
    P --> V[Vault or credential service]
    P --> E[Store session evidence]
```

The proxy can observe content processed at its session termination point, depending on deployment features and configuration. With a credential injection model, the user may not directly receive the secret used at the target machine. In return, the proxy becomes a high-power component: it can access credentials, session contents, and many sensitive systems.

Not every product called an SSH gateway supports session termination, recording, command control, or session revocation. Capabilities must be confirmed through deployment documentation and real tests.

### 3.3. Comparison for architectural decisions

| Aspect | Forwarding jump host | Session-terminating proxy |
|---|---|---|
| SSH path to target | Client establishes through transit path | Proxy establishes target-side connection |
| Target-side credential | Client or client-side authentication mechanism uses it | Can be retrieved or issued by the proxy |
| Terminal content at gateway | Cannot natively read inner SSH stream | Observable if feature is enabled |
| Target host identity verification point | SSH client | Target-side SSH component of the proxy |
| Supplementary evidence needed | Target-machine audit and identity linkage | Target-machine audit to reconcile impact |
| If gateway is compromised | Transit risk and reach into target zone | Additional risk to target credentials and session contents |

Choose the model based on observation, credential protection, and operational requirements. A simple jump host may fit if trustworthy target-side auditing already exists; centralized content recording requirements usually call for a different design.

## 4. Three independent permission layers

An access grant should be described with verifiable metadata:

```text
Subject:               an / on-call engineer
Request:               CHG-LAB-014
Resource:              app-01 / 10.40.1.21
Target account:        an
Time interval:         30-minute JIT window
Purpose:               inspect application service
OS permissions:        read status; escalate privileges per separate rule
```

Three layers must be evaluated separately:

- **Reach gateway:** valid identity, compliant device, and appropriate authentication method.
- **Reach resource:** valid request, target and port within approved scope.
- **Act on target:** account, groups, and privilege escalation policies permit specific operations.

Permission to pass through the gateway must not be interpreted as permission to administer every machine behind it. Similarly, SSH permission into a regular account does not automatically mean `root` privileges. Just Enough Administration (JEA), in the sense of bounding needed administrative tasks, must be enforced at a task-supporting layer or on the target machine.

## 5. Designing network paths to force traffic through the proxy

An architecture has control value only when users lack an equivalent path to bypass it. For this lesson's example, the following flows can be designed:

| Source | Destination | Policy intent |
|---|---|---|
| Managed administrative device | Designated gateway | Allow authenticated access |
| Gateway | `10.40.1.21:22` | Open only the exact target needing administration |
| User workstation | Target machine SSH | Block direct path |
| Gateway | Out-of-scope servers | Block and log access attempts |
| Gateway | Vault, policy service, log store | Open only connections serving required functions |

Also inspect internal routes, VPN paths, IPv6 addresses, secondary management interfaces, and rules auto-generated by other systems. Leaving an uncontrolled backup path open can defeat forcing traffic through the proxy.

Block testing must be performed from the exact device and network zone representing users. Results from a test machine sitting in a different zone do not prove the real access path is blocked.

Beyond the network, target-machine policy must also align. If the server still accepts a long-lived shared key from a secondary administrative path, JIT requirements at the gateway do not cover all login capabilities.

## 6. Lab: accessing via OpenSSH ProxyJump

### 6.1. Assumptions

The lab uses three components:

- User workstation with OpenSSH client.
- Gateway `ssh-gw.lab.example`, with personal identity account `an`.
- Target machine `10.40.1.21`, also having account `an` but granted independent permissions.

Two illustrative keys are `id_lab_gateway` and `id_lab_target`. Private keys reside on the user device in the lab; do not copy the target-side key onto the gateway. Before connecting, host key information for both the gateway and the target machine must be distributed through a trusted channel.

### 6.2. Illustrative client configuration

The following is an example OpenSSH client configuration file on the user workstation:

```sshconfig
Host pam-gw-lab
    HostName ssh-gw.lab.example
    User an
    IdentityFile ~/.ssh/id_lab_gateway
    IdentitiesOnly yes
    ForwardAgent no
    StrictHostKeyChecking yes

Host app-01-via-pam
    HostName 10.40.1.21
    User an
    IdentityFile ~/.ssh/id_lab_target
    IdentitiesOnly yes
    ProxyJump pam-gw-lab
    ForwardAgent no
    StrictHostKeyChecking yes
```

Connect using the alias:

```bash
ssh app-01-via-pam
```

Client configuration supports proper usage, but is not an organizational authorization boundary: anyone controlling the client can alter it. Mandatory constraints must exist on the gateway, target machine, network, or policy-checking service.

With `StrictHostKeyChecking yes`, valid host key data must be prepared beforehand. When encountering an unknown or unexpectedly changed host key, stop to verify provisioning or key rotation; do not disable checks just to complete the connection. Trust can be organized via distributed managed `known_hosts` or appropriate host certificate mechanisms. [OpenSSH documentation on host key checking](https://man.openbsd.org/ssh_config#StrictHostKeyChecking).

### 6.3. Pinpointing the exact failure point

Two authentications serve two distinct permissions. A user may enter the gateway successfully yet be rejected by the target machine; or hold a valid key for the target machine yet be denied forwarding by the gateway.

When investigating, record which layer failed: name resolution and network path to gateway, authentication at gateway, forwarding permission, connection from gateway to target, target host key verification, or target account authentication. This avoids widening permissions unnecessarily to fix a routing error.

## 7. Lab: restricting accounts to gateway-only usage

The example below illustrates a group permitted only to forward to the exact target machine, without using the gateway as a work machine. This is a policy snippet to merge into the SSH daemon configuration following the current OS procedure, not a complete configuration replacing the existing file.

```sshconfig
Match Group pam-jump-only
    AllowTcpForwarding local
    PermitOpen 10.40.1.21:22
    MaxSessions 0
    PermitTTY no
    AllowAgentForwarding no
    AllowStreamLocalForwarding no
    X11Forwarding no
    PermitTunnel no
    PermitUserRC no
```

`AllowTcpForwarding local` satisfies the forwarding type used in the example. `PermitOpen` restricts targets; the name or address in the request must match the allowed value. `MaxSessions 0` blocks shells, remote commands, and subsystems while still permitting forwarding. Disabling PTY alone with `PermitTTY no` is insufficient to block command execution. [SSH daemon configuration documentation](https://man.openbsd.org/sshd_config).

The `pam-jump-only` group must be managed administratively. Users must not be able to add themselves to the group or edit policies. Group authentication methods, MFA, and JIT workflows must be configured separately via the identity system; the snippet above does not provide those functions.

With the alias from the previous section, the client requests forwarding to address `10.40.1.21` and port `22`, matching the allowlist. If the organization wishes to use DNS names, corresponding policies must be designed and tested rather than assuming every alias or address resolving to the same machine is handled identically.

Before applying, the administrator validates syntax and effective configuration for the exact user on the lab's OpenSSH version, keeps an authorized admin session open, and ensures a recovery path. Then test with a real group member. Do not apply these restrictions to gateway admin accounts without an appropriate operational plan.

`DisableForwarding yes` disables forwarding capabilities and does not fit the forwarding flow illustrated. Also do not rely solely on `ForceCommand` to control forwarding. [Relationship among forwarding options](https://man.openbsd.org/sshd_config#DisableForwarding).

## 8. Why agent forwarding is unnecessary for this example

With `ProxyJump`, the SSH client on the user workstation performs authentication to the target machine over the forwarded channel. Therefore, the example does not need to expose the agent socket to the gateway to run a second SSH client there.

Agent forwarding does not send the raw private key to the intermediary machine, but a subject holding sufficient privileges on that machine can abuse the forwarded agent to perform authentication operations. This is a different risk from copying key files and still requires control. [OpenSSH warning on agent forwarding](https://man.openbsd.org/ssh#A).

In PAM design, distinguish three scenarios:

- Client holds keys and authenticates itself to the target through a jump host.
- Proxy receives target-side credentials for the needed duration.
- User receives credentials directly from a vault to log in.

Each scenario has different revocation and investigation methods. Naming a component "vault" does not prove the user has never received a copy of the credential.

## 9. Credentials, vaults, and short-lived certificates

A deployment may use personal identity keys, short-lived SSH certificates, or vault-managed credentials. Choose the mechanism based on actual account lifecycle and target-machine support, rather than solely first-login convenience.

With a session-terminating proxy, the desired workflow may include: checking authorization, retrieving credentials for the exact resource, opening the connection, recording usage evidence, and handling credentials post-session. The proxy's own vault permissions must be restricted: permission to fetch credentials for one server group should not cover all infrastructure.

With short-lived certificates, the model must govern issuer, issued subject, usage scope, validity lifetime, and target trust anchor. Short lifetimes reduce credential reuse windows, but do not replace OS-level permission controls or active session management.

For static keys or passwords belonging to shared accounts, a mechanism is needed to reconcile the real user with each usage. Credential rotation must go alongside checking places retaining copies and service dependencies, avoiding secret changes that cause outages and leave behind an unmanaged recovery path.

## 10. Designing JIT and privilege revocation

A JIT window can be described by the following lifecycle:

```text
Request → check/approval → time-bounded grant → open session
        → monitor → expire or revoke → reconcile evidence
```

At grant time, record requester, approver or automated rule, resource, account, time interval, and work ID. At session-open time, bind the authorization decision to a session identifier.

Upon revocation, distinguish three objects:

1. **New authentication attempts:** whether current credentials and rights are still accepted.
2. **Already-authenticated SSH connections:** whether open connections still accept additional activity or new channels.
3. **Launched tasks:** whether processes on the target machine continue after the connection closes.

Credential expiration does not automatically guarantee running sessions terminate on time. If a hard 30-minute limit is required, the design must have an enforcement mechanism at the session-managing component and tests proving that behavior. Stopping background tasks requires a separate policy at the target machine; closing the terminal is insufficient to make that guarantee.

When using connection multiplexing, test the ability to open new operations over a connection authenticated before the expiration time. Do not test only an SSH command creating a brand-new connection.

## 11. Session recording and evidence limits

Evidence should link the access request, gateway, and target machine. A design record may contain:

```json
{
  "session_id": "lab-ssh-014",
  "request_id": "CHG-LAB-014",
  "actor": "an",
  "gateway": "ssh-gw.lab.example",
  "target_asset": "app-01",
  "target_account": "an",
  "decision": "allow",
  "requested_scope": "application-status-check",
  "evidence_type": "gateway-metadata-and-target-audit"
}
```

This is an illustrative schema for thinking about reconciliation, not a claim that a product outputs those fields automatically. Real systems also need timestamps, connection outcomes, termination reasons, log sources, and appropriate retention policies.

For a jump host, connection and forwarding logs do not provide terminal contents inside the SSH stream to the target. If command traceability is required, add target-side auditing or choose an architecture able to record content at an appropriate point.

Even with a session-terminating proxy, terminal recordings have limits: non-interactive tasks, file transfers, subsystems, and tunnels may require separate collection methods. A character stream displayed in a terminal does not fully prove final system state changes. Therefore, reconcile with target-side audits and application events.

Session contents may contain sensitive data. Permissions to read or export recordings must be separated from permissions to open admin sessions; access to recordings must also be logged. Storage design must address integrity protection, data retention limits, and cases where the recording pipeline is disrupted.

## 12. Separating SSH shell, file transfer, and tunnels

An SSH connection can serve multiple activity types. Organizations must decide separately on permissions to open a shell, run commands, use SFTP, forward ports, and auxiliary features.

With the jump host model in the lab section, restricting forwarding to `10.40.1.21:22` only limits where the gateway forwards TCP. It does not see and does not automatically restrict SSH features negotiated inside with the target machine.

For example, if the user successfully SSHs to the target machine and the target account is allowed to open onward forwarding, the target machine can become another transit point. Target SSH daemon permissions, OS permissions, and target-side network policies must be designed to match work scope.

Relying solely on blocking a client option like `-D` is also not an enforced boundary, because the user controls the client. Test different ways of using the same forwarding permission and inspect server-side results.

## 13. Lab acceptance test suite

Before running, prepare an allowed target and a prohibited test target owned by the organization. Do not probe resources outside lab scope.

| Test | Expected outcome | Evidence to retain |
|---|---|---|
| Authorized user accesses right target in JIT window | Connection succeeds with right account | Request, decision, and logs at both ends |
| User device connects directly to target | Blocked per network design | Result from the right network zone |
| Forwarding to off-allowlist target | Denied | Denial event and requested destination |
| Open direct shell on gateway with jump-only account | Denied | Outcome and effective configuration |
| Run non-PTY command on gateway | Denied | Command attempt and corresponding event |
| Use invalid credential at target machine | Target authentication fails | Clear distinction: gateway succeeded, target failed |
| Target host key changes without approval | Client rejects or warns per strict policy | Client log and verification result |
| Revoke rights when no session exists | Cannot open new session | Revocation timestamp and new attempt |
| Revoke when session already exists | Exact committed enforcement behavior | Timestamp and open session state |
| Evidence missing or recording store unavailable | Behavior matches defined policy | Failure event and allow/deny decision |

Command to inspect client configuration before connecting:

```bash
ssh -G app-01-via-pam
```

In an authorized test session, diagnostic verbosity can be increased:

```bash
ssh -vv app-01-via-pam
```

`-G` prints client configuration after processing conditionals; it does not check server-side permissions or prove connection success. Diagnostic output may contain account names, internal addresses, and key identifiers, so share only needed portions through authorized handling channels. [OpenSSH client options](https://man.openbsd.org/ssh).

## 14. Boundary-based troubleshooting

| Symptom | What to check | Avoid jumping to conclusions |
|---|---|---|
| Cannot reach gateway | DNS, network route, firewall, gateway service | "Target key is broken" |
| Gateway authentication fails | Gateway account, auth method, JIT permission | "Must open direct SSH to production" |
| Gateway reports forwarding denied | Account group, allowlist, actual target/port | "Need to allow all targets" |
| Forwards successfully but target auth fails | Target account, credential, target permissions | "Gateway must hold user's private key" |
| Logged in but no command recording visible | Proxy type, decryption point, audit source | "Every proxy records terminals" |
| Expired yet task still runs | Session management mechanism and process lifecycle | "Credential TTL automatically stops all activity" |

During investigation, pick a clearly identified test session, note timestamps, and reconcile each boundary. Any temporary change for diagnosis must have scope and duration; do not turn a troubleshooting exception into long-term access rights.

## 15. Availability and incident response

A proxy is a component on the administrative path, so its failure can impede incident response on other systems. Plan capacity, updates, recovery, and monitoring appropriate to service scope.

If using multiple gateways, they need consistent policies, clear host identity verification, and cross-node session reconciliation. Adding a secondary gateway while omitting controls on the secondary node creates a new bypass path.

Break-glass paths must be designed beforehand: authorized subjects, activation conditions, permitted resources, credential custody, and post-event reconciliation. This is an emergency procedure with clear accountability, not a default allowance for all administrators to connect directly when a gateway fails.

When a gateway is suspected of compromise, determine the deployment model to assess impact scope. For a forwarding-only gateway, review reachable targets and related auth evidence. For a session-terminating proxy, expand investigation to target-side credentials, session data, and vault access permissions. Then isolate, revoke, or rotate within actual scope and preserve necessary evidence.

## 16. Practical deliverables for handover

A reviewable SSH proxy design needs a diagram matching the proxy type, a list of network flows, a subject–target–account–time matrix, and credential storage locations. Include test results for both allowed and prohibited paths, along with clear descriptions of recording capabilities and evidence limits.

For the lab in this lesson, a passing outcome is: authorized user reaches the right machine via gateway; jump-only account cannot use gateway as a shell; direct paths are blocked; expiration and revocation behaviors are verified; logs suffice to connect the requester to the session and target machine. If only one SSH command connects successfully, the PAM control portion is not yet proven.
