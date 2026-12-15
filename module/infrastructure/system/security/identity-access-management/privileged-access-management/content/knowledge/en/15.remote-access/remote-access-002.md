# Bastion Host

A **bastion host** is a hardened machine or component serving as a controlled entry point to a sensitive resource zone. In remote administrative access, a bastion typically centralizes SSH, RDP, or management protocol paths rather than letting user machines connect directly to every resource.

This lesson belongs to the **Remote access** chapter of Privileged Access Management (PAM), within the scope of protecting administrative accounts, service accounts, and sensitive infrastructure. The content combines permission inventory, least privilege, JIT/JEA, vaulting, credential rotation, session monitoring, and evidence retention for auditing and incident response.

A bastion creates a path control point. Individual authentication, permission constraints, credential management, and session content recording still depend on the implementation and integrated components. It is necessary to describe the controls actually present rather than assuming every intermediary machine already provides full PAM functionality.

After this lesson, you can:

- Explain the role of a bastion and distinguish it from VPNs, jump hosts, and session proxies.
- Design access flows along with network and identity boundaries.
- Distinguish SSH forwarding from protocol termination for session observation.
- Identify ways to protect credentials, hardening, auditing, and resilience.
- Propose verification scenarios for administrative access paths.

## 1. What problem does a bastion solve?

Suppose a system has many production machines in a private network zone. If each administrator can connect directly to every machine, the number of entry paths and configurations to protect grows. Changing permissions, investigating a connection, or blocking out-of-design management paths also becomes difficult to synchronize.

A model with a bastion might look like:

```text
Admin workstation → Permitted entry point → Bastion → Approved target resources
```

Objectives achievable when properly configured:

- Narrow the sources permitted to connect to management ports of target resources.
- Centralize authentication, logging, and part of access orchestration.
- Separate user workstations from the production management zone.
- Enforce policies by identity, resource, and duration.
- Reduce credential distribution when integrated with a broker or vault.

A bastion is simultaneously a high-impact asset. If it has paths to many systems and is compromised, an attacker can leverage its network position or identities present on it. The design must limit inbound paths, outbound paths, and the privileges of the bastion itself.

## 2. Distinguishing related components

| Component | Primary role | What to understand when combining with PAM |
|---|---|---|
| VPN | Provides policy-based network connectivity | Entering the network does not mean administering every resource |
| Jump host | Intermediary machine to reach other machines | May just be a shell machine without full credential management or session recording |
| Bastion host | Hardened and restricted entry point protecting a sensitive zone | Specific implemented controls must be identified |
| Session proxy | Protocol intermediary for access sessions | May enforce policy and record content depending on protocol termination model |
| Vault | Protects and manages secret lifecycles | Does not automatically route all connections through the bastion |
| IdP and MFA | Authenticates user identity | Does not automatically determine permissions on target resources |
| Identity-based per-resource access mechanism | Permits scoped policy-based connections | Can fulfill the entry-point role without a traditional jump machine |

Names can overlap across products. A bastion service may integrate a session proxy and vault; a machine called a bastion may merely accept SSH and let users connect onwards arbitrarily.

When reviewing an architecture, identify where authentication occurs, where authorization decisions are made, where credentials are handled, and where evidence is generated.

## 3. Architecture and trust boundaries

```mermaid
flowchart LR
    U[Admin workstation and personal identity] --> G[Controlled access entry point]
    G --> B[Bastion in management zone]
    B --> T1[Approved production resources]
    B --> T2[Other in-scope resources]
    I[IdP and MFA] --> G
    P[PAM policy if integrated] --> B
    V[Vault or credential issuer if integrated] --> B
    B --> A[Log and evidence collection]
    T1 --> A
    T2 --> A
```

The diagram represents logical roles; each box does not have to be a separate machine. Arrows from PAM or the vault are meaningful only when actual integration exists.

### 3.1 A bastion does not necessarily need a public port

Users may traverse a VPN, gateway, or identity-based access mechanism before reaching the bastion. A bastion can also have only private addresses and be reachable from a controlled management zone.

If there is an Internet-facing entry point, expose only necessary functions with appropriate authentication and restrictions. Do not infer from needing remote access that every machine's management port must be exposed to public networks.

### 3.2 Separating zones by risk scope

A bastion with paths to both staging/test and production can create an unintended bridge. Separate bastion groups or connectors by environment, unit, or trust zone may be required.

Separating machines is insufficient if the same broad-privilege identities, same secrets, or same configuration administration permissions are shared. Consider network, identity, credential storage, and operators together.

### 3.3 A bastion is not a place for general business tasks

Avoid using a bastion as a development machine, for web browsing, or for storing unnecessary tools. Every additional piece of software, file, and service increases the management surface.

Applications and pipelines should have workload-appropriate identities and access mechanisms. Do not default to routing service flows through a human-facing bastion shell.

## 4. Three access models with different semantics

### 4.1 Log in to the bastion and proceed onward

Administrators get a shell or desktop on the bastion, then run a client to the target. This model is convenient, but requires controlling what they can run, connect to, and store on the intermediary machine.

If users copy private keys or passwords onto the bastion, the bastion becomes an additional secret store. A shared account on the bastion also reduces individual accountability.

It is necessary to restrict outbound paths and tools according to need, protect credentials, manage sessions on both hops, and avoid granting bastion administrative rights merely to use it.

### 4.2 SSH connection forwarding

An SSH jump can merely forward connections to the target. The user's client authenticates with the bastion and establishes a separate SSH session to the target machine through the intermediary path.

When the SSH session to the target remains encrypted between the client and the target, the bastion typically cannot see terminal contents from that stream itself. It can see metadata appropriate to the forwarding mechanism, but cannot natively record all commands or output at the target.

To obtain content evidence, a purpose-built mechanism is required: client/target recording, an agent, or a protocol-terminating proxy according to solution capabilities. Trust scope and data access rights also change with the choice.

### 4.3 Protocol-terminating proxy

In a PAM model, the intermediary component can terminate the connection from the user and then create a separate connection to the resource. In that case, it can observe and record data according to supported protocols.

Target credentials can be held on the broker side rather than delivered to the client, if integration permits. In exchange, the proxy becomes a component handling sensitive data and must be protected accordingly.

Do not simultaneously assume a bastion merely forwards an encrypted stream without seeing contents while still recording all operations from that same stream.

## 5. Designing network paths and blocking bypasses

A network policy must specify source, destination, protocol, and purpose for each flow.

| Flow | Purpose | Reference boundary |
|---|---|---|
| Admin workstation to entry point | Authenticate and initiate access | Only via permitted sources or access mechanisms |
| Entry point to bastion | Bring administrative session into intermediary zone | Correct identity, protocol, and duration per design |
| Bastion to resources | Administer approved resources | Restricted targets and required ports |
| Bastion to IdP, vault, or key service | Support authentication and credential issuance | Only required services and functions |
| Bastion and resources to log collector | Store evidence | Protected channel, source identification, and integrity |
| Bastion to Internet or other zones | Updates or auxiliary tasks when needed | Not arbitrarily open for all activities |

### Controlling both source and destination

Resources may accept management ports only from designated bastion groups or a controlled emergency path. The bastion should also only be allowed to connect to a resource set matching its role.

Restricting sources at the firewall alone does not replace authentication at the target. The target machine must still check the identity and actual privileges of the account.

### Inventorying other paths

Paths such as legacy VPNs, cloud consoles, hypervisors, remote support tools, local accounts, or other connectors may bypass the bastion. Each path needs an owner, purpose, usage conditions, and appropriate evidence.

Not everything must be forced through the exact same bastion. However, do not claim "all access is controlled" when an uninventoried direct administrative path remains.

## 6. Identity, privileges, and credentials

### 6.1 Personal identity at the entry point

Users should be identified by personal identity with appropriate authentication conditions. MFA or device context has value only when actually verified and enforced by the system.

Do not use an IP address or "already inside the internal network" as sufficient proof of who is accessing. Multiple subjects may share a NAT or network zone.

### 6.2 Privileges on the bastion and privileges at the target

Permission to use a bastion does not need to mean a full-privilege shell or administering the bastion OS. Separate platform operator roles from resource-accessing users.

At the target, assign accounts or roles by job function. JEA, constrained endpoints, OS permissions, or application policies must be designed separately. Blocking a few command strings in a broad-privilege shell does not itself create a reliable action boundary.

### 6.3 Reducing secret storage locations

Options may include vaults, credential injection, short-lived certificates, federation, or controlled signing mechanisms. It is necessary to identify where credentials or authentication capabilities appear and who can use them.

Do not place shared private keys into a bastion image or a world-readable directory. If secrets must reside on a machine, restrict permissions, lifecycle, copies, backups, and diagnostic data.

### 6.4 Agent forwarding

Agent forwarding can allow a remote machine to use the agent's authentication capability under certain conditions. It expands the scope in which authentication capability can be abused if the intermediary machine is compromised.

Do not enable it out of habit. An SSH jump flow can be designed so the client authenticates to the target without forwarding the agent to the bastion. Client, server, and permitted channels must be verified according to the specific implementation.

Even when the private key is not copied, the permission to ask an agent or signing service to perform authentication remains a sensitive privilege.

## 7. Example SSH connection path through a bastion

The following example illustrates an OpenSSH client configuration for a jump flow. Machine names and keys are fictitious data; this snippet does not configure PAM, a vault, or session content recording.

```sshconfig
Host bastion-prod-example
    HostName bastion.example.invalid
    User personal-operator
    IdentityFile ~/.ssh/id_example_bastion
    IdentitiesOnly yes
    ForwardAgent no
    StrictHostKeyChecking yes

Host application-prod-example
    HostName app-prod-01.internal.example.invalid
    User maintenance-operator
    IdentityFile ~/.ssh/id_example_target
    IdentitiesOnly yes
    ProxyJump bastion-prod-example
    ForwardAgent no
    StrictHostKeyChecking yes
```

The client can initiate with:

```text
ssh application-prod-example
```

This is a learning example, not a command that was executed or a production-ready configuration.

### What the example demonstrates

- Authentication identities to the bastion and the target can differ.
- The client uses the bastion as a path to the target machine.
- Forwarding the agent to the bastion is not required in the illustrative model.
- Both hops have host identity verification configured.

With strict host key checking, trust data must be provisioned or verified through a trustworthy process. Do not automatically accept new keys or clear key-change warnings just to make a connection succeed.

### What the example does not yet provide

Client configuration does not enforce server-side policy: anyone with permission to edit the client can change many options. Server-side controls on both the bastion and the target are needed for forwarding, sources, resources, and allowed identities.

An SSH jump uses connection forwarding capability. If all forwarding is disabled on the bastion, the jump flow itself may stop working. The design must allow the right forwarding type and approved targets/ports while blocking unneeded tunnel types.

The example still uses keys on the client and does not prove the user lacks target credentials. Supporting a broker model that holds credentials or issues short-lived credentials requires appropriate additional integration. It also does not automatically produce terminal recordings on the bastion because the session to the target has its own encryption semantics.

## 8. Administrative access flow integrated with PAM

A reference workflow may include:

1. The user selects a resource and task from the inventoried catalog.
2. PAM authenticates the identity and checks MFA or applicable conditions.
3. Policy evaluates role, resource scope, justification, and time window; requests approval if needed.
4. The system grants a time-bounded capability to open a session, bound to the user and resource.
5. The bastion or proxy executes the chosen connection model, verifies the target, and uses appropriate credentials.
6. The session is monitored and evidence actually provided by the architecture is collected.
7. The session terminates, temporary permissions are revoked, and credentials are handled according to the applicable mechanism.
8. Incomplete items are reconciled, such as lingering target sessions or failed rotation.

### Coordinating expirations

Session-opening authorization, session duration, credentials, and target-side bindings may have different lifetimes. Expiration of a certificate or token does not automatically close an already-authenticated connection.

If access is approved for 30 minutes, the system must define how long a session opened at the last minute may persist. Reconnecting should not automatically create a new time window outside the policy decision.

### Using shared accounts

If forced to use a shared target account, map individual identity, request, session, and target account. Also restrict direct access that could break accountability.

Rotation after use can reduce the value of a copied password, but requires coordinating sessions and other consumers. It does not automatically terminate old sessions or revoke newly issued PAM authorizations.

## 9. Hardening and administering the bastion itself

A bastion must be managed as privileged infrastructure:

- Install only services and tools needed for the chosen access model.
- Update, review configurations, and monitor changes per procedure.
- Separate bastion operator accounts from user accounts.
- Restrict administrative privileges, secret-retrieval rights, and network paths of service identities.
- Protect authentication configurations, trust stores, host keys, and audit integrations.
- Control uploaded files, additional software, and temporary data storage locations.
- Restrict diagnostic privileges, dumps, and access to backups that may contain sensitive data.
- Monitor account creation, permission changes, forwarding channel edits, and audit disabling.

### Do not place every layer under a single unchecked privilege

Someone who can edit policies, retrieve secrets, change trust, and delete logs has massive impact, even if the UI does not let them click to view passwords. Separation of duties must examine those indirect privileges.

Not every deployment needs to completely separate platform administrators from data. What matters is understanding actual privileges, protecting high-impact roles, and having appropriate independent evidence.

### Protecting user workstations

A bastion does not remove the user workstation from the trust model. A compromised machine can send commands or request access in the context of the logged-in user.

Strong authentication, narrow permissions, policy-compliant devices, and monitoring must work together. Do not treat a single MFA prompt as a guarantee that all subsequent actions are well-intended.

## 10. Logs, session recording, and evidence limits

### 10.1 Evidence sources

| Source | Can provide | Limits to verify |
|---|---|---|
| Entry point or IdP | Identity, authentication result, and related conditions | Does not yet describe all actions at the target |
| Bastion | Logins, forwarding, processes, or configured events | Encrypted forwarding does not automatically expose target session contents |
| PAM control plane | Requests, approvals, policy, duration, and session ID | An allow decision does not prove an action succeeded |
| Session proxy or recorder | Content within supported protocols and scope | Does not automatically cover every channel or background task |
| Target resource | Authentication, privilege elevation, and OS/application audits | Shared accounts may require additional mapping |
| Network devices | Metadata and flow decisions | Does not replace identity, authorization, and content evidence |

Keep correlation IDs, asset identifiers, and timestamps consistent. A log recording the source as the bastion's address does not itself identify the individual user behind it.

### 10.2 Protecting evidence data

Do not log passwords, tokens, or private keys into metadata or diagnostic outputs. Terminal or screen recordings may contain secrets displayed by the user or application; recording scope, viewing permissions, and retention periods must be controlled.

Audit data should be shipped to a location protected from unauthorized modification or deletion as required. Monitor the health of the log pipeline to know when evidence is missing, rather than checking only the last successful delivery.

### 10.3 Monitoring for anomalies

Useful signals include connections outside approved resources, unexpected host key changes, newly enabled forwarding, users no longer valid, new credential creation, policy modifications, and attempts to disable auditing.

Key-change notices may result from valid maintenance or an incident. Verify against records and owners rather than automatically trusting every change or ignoring it by default to avoid disruption.

## 11. Availability and emergency access

### 11.1 The bastion is an operational dependency

A single machine can become a point of outage. Multiple nodes, redundant entry paths, capacity during single-node loss, and maintenance plans may be needed.

Dependencies such as IdP, DNS, vault, key systems, time synchronization, and evidence stores must also be considered. Two bastions sharing a dependency on a single service with no recovery plan can still become unavailable together.

### 11.2 Active sessions and new sessions

A standby node does not automatically migrate active connections. Users may have to reconnect and permissions must be checked per policy.

During planned maintenance, stop accepting new sessions, handle existing sessions and buffered recordings before stopping the node. When a node fails abruptly, inspect remaining sessions or tasks at the target and avoid re-running work with unclear outcomes.

### 11.3 Failure behavior

If there is no valid authentication or authorization basis for a new request, do not automatically fall back to an uncontrolled broad path. Running sessions, temporary permissions, and recording sources need risk-appropriate behavior.

If session recording is mandatory, define rejection, bounded buffering, or termination when evidence preservation is no longer possible. Do not silently treat sessions missing data as fully recorded.

### 11.4 Break-glass

An emergency path must work during the designed failures, avoiding circular dependencies such as needing the broken bastion to fix the bastion itself. Permission scope, authorized users, activation conditions, and evidence must be clear.

After use, revoke temporary privileges, reconcile actions, and handle credentials per policy. An emergency path should not become an unmonitored day-to-day administrative route.

## 12. Example design for a production zone

An operations team has Linux and Windows machines in a private zone. The goal is to open administrative paths only through a managed entry-point group, preserve individual identities, and reduce standing privileges.

### Reference design

- Users authenticate through an entry point with appropriate conditions and receive resource-scoped authorization.
- Production bastion or proxy group is separated from staging/test environments along chosen boundaries.
- Target resources accept administrative paths only from designated sources alongside a controlled emergency path.
- For pure SSH jump, control forwarding to exact targets/ports; target-side auditing supplements content the bastion cannot see.
- For proxies with injection and recording, protect service identities, vaults, and evidence stores.
- Target accounts have minimal privileges; session-opening and target-side privileges are time-bounded when supported by the platform.
- Session termination, rotation, and failure-handling policies have designated owners.

### A flaw to detect

A user only needs permission to operate one service but is given a shell on a bastion that reaches the entire network and holds a shared administrative key. Even though everyone passes through an intermediary machine, the blast radius remains very wide.

It is necessary to narrow targets and outbound paths, separate identities, reduce key storage locations, and use appropriate target roles. If content evidence is required, select a recording mechanism with real capability rather than relying on having a bastion login log.

### When a bastion is suspected of compromise

Identify potentially affected sessions, accounts, credentials, and resources. Restrict access paths per response decisions, preserve evidence, check sessions and tasks at targets, and handle related credentials or trust when needed.

Rebuild the bastion from a trusted configuration and verify integrations before restoring access. Simply changing one password does not prove all persistence mechanisms have been removed.

## 13. Verification practice and handover

In an authorized lab environment, use test accounts and test data. The scenarios below are learning suggestions, not test reports for a specific system.

| Scenario | What to confirm |
|---|---|
| Authorized user accesses the right resource | Correct identity, role, path, and duration |
| User workstation connects directly to target management port | Blocked or handled under controlled exception |
| Bastion connects to out-of-scope target | Outbound path does not widen just because user logged in |
| Unauthorized forwarding channel attempted | Policy enforced at the appropriate layer |
| Target host key or service identity mismatch | Stops and verifies; does not skip trust check |
| Session opened with different account or credential | Cannot bypass scope via client parameters or secondary API paths |
| Trace activity of one person | Can link identity, request, connection, and target evidence |
| Inspect records on an SSH jump model | Understand clearly what metadata exists and what content is absent |
| Access duration expires | New requests, sessions, and target permissions handled accurately per layer |
| Loss of a bastion or dependency | Know behavior of existing sessions, re-opening, and recovery path |
| Break-glass used | Bounded privileges, evidence, and post-use cleanup exist |
| Review logs, temp files, and images | No secrets stored outside design or overly broad read access |

Before handover, ensure a resource catalog, owners, connection model, identity policy, network scope, credential protection, and evidence scope exist. Runbooks must state how to handle invalid trust, connectivity loss, sessions with unknown state, vault failures, and emergency paths.

A bastion has value when a hardened entry point goes together with narrow privileges, restricted paths, and evidence matching the protocol model. These controls must continue to be reviewed as resources, identities, and operations change.
