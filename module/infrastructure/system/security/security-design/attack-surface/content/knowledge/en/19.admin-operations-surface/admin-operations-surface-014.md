# Remote Command Interfaces

A remote command interface is an interface that allows administrators or automation to send commands to servers, containers, clusters, network devices, or cloud resources remotely. Common channels include SSH, RDP, WinRM/PowerShell Remoting, Kubernetes exec, cloud session managers, bastion hosts, and management agents. These interfaces support operations, troubleshooting, and change deployment, but can also grant direct code execution privileges on critical assets.

A **remote command interface** is the mechanism for authenticating, authorizing, transmitting, and executing commands on a remote system. It encompasses network entry points, protocols, user or workload identities, permission policies, sessions, command runners, file transfers, logging, and approval systems.

If credentials for a remote command interface leak or privileges are overly broad, attackers can run commands, read secrets, modify configurations, plant persistence, move laterally, or impact many machines. An operational account with access to hundreds of hosts can create a far larger blast radius than a typical application endpoint.

Secure design requires knowing who can connect, from where, to which assets, for how long, which types of commands may run, and how activity is recorded. Remote access must tie to individual or dedicated workload identities, least privilege, strong authentication, approvals when needed, controlled management networks, and traceable audits.

## 1. Remote command interfaces in the attack surface

Remote command interfaces create a direct administrative path into systems. Unlike business APIs, a shell or command endpoint can allow users to execute arbitrary actions within their account's privilege scope.

Common components include:

- **Entry point:** SSH daemon, RDP gateway, WinRM listener, Kubernetes API, cloud session service, or bastion.
- **Identity provider:** SSO, directory, certificate authority, workload identity, or cloud IAM.
- **Authorization policy:** admin groups, roles, `sudoers`, JEA endpoints, RBAC, or session policies.
- **Session broker:** bastion, privileged access management (PAM), remote access gateway, or cloud control plane.
- **Command execution:** shell, PowerShell, exec API, remote script runner, or agent.
- **File transfer:** SCP, SFTP, RDP drive redirection, clipboard, object storage, or artifact repositories.
- **Audit:** authentication logs, session metadata, command logs, session recordings, and cloud audits.
- **Target:** servers, database hosts, nodes, containers, network appliances, or cloud resources.

Each component can serve as an entry point or control point. Hardening SSH while leaving a bastion with broad admin rights and no auditing still leaves major risk.

### 1.1. Common interface types

| Interface | Purpose | Risks to consider |
|---|---|---|
| SSH | Shell and file transfer on Unix/Linux | Exposed private keys, root login, agent forwarding, port forwarding |
| RDP | Remote desktop on Windows | Credential theft, clipboard/drive redirection, session hijacking |
| WinRM / PowerShell Remoting | Windows administration and script execution | Overly broad endpoint permissions, delegation, and credential exposure |
| Kubernetes exec | Open shells or run commands in containers | Reading tokens/secrets, accessing workloads, escalating via service accounts |
| Cloud session manager | Connect to VMs via control plane | Overly broad IAM roles, missing session logging, unrestricted target permissions |
| Bastion / jump host | Intermediary into management network | Compromising bastion opens paths to many targets |
| Remote agent / orchestration | Run commands at scale | Agent credentials, script supply chain, and blast radius |
| Network appliance CLI | Administer routers, firewalls, switches | Altering routing, ACLs, or security configurations |

### 1.2. Interactive vs. non-interactive

Interactive sessions allow operators to enter commands in real time. Non-interactive execution runs a command or script via APIs, pipelines, or orchestration.

Interactive sessions require login controls, idle timeouts, session recording, and terminal restrictions. Non-interactive execution requires controlling source code, script approvals, runner identities, parameters, outputs, retries, and target permissions.

Never assume automation is safer merely because no human is typing commands. A compromised pipeline can execute commands across hundreds of machines at high speed.

## 2. Trust boundaries and administrative flows

A remote access flow typically traverses multiple systems:

~~~mermaid
flowchart LR
  operator["Operator / automation"] --> idp["Identity provider + MFA"]
  idp --> access["Access gateway / bastion"]
  access --> policy["Authorization + approval"]
  policy --> session["Session broker"]
  session --> target["Target host / cluster / device"]
  target --> audit["Central audit and recording"]
  session --> audit
  policy --> deny["Deny / expire"]
~~~

At each boundary, determine:

- Who authenticates identities?
- Who decides target access permissions?
- Which credentials are forwarded?
- Who can edit policies or gateway configurations?
- Which other assets can the session reach?
- Where are logs shipped and who can delete them?
- Are there direct access paths bypassing the bastion or gateway?

### 2.1. Do not trust internal networks by default

A machine in a private subnet is not automatically trustworthy. Workloads can be compromised, VPN endpoints can be hijacked, and a management host can become a pivot point. Enforce identity, device posture, network segmentation, and per-target policies instead of relying solely on internal IP addresses.

### 2.2. Separate control plane and data plane

The control plane manages identities, policies, approvals, session brokers, and auditing. The data plane is the connection path to targets and executed commands. If the same credential or host both manages policies and executes commands, compromising one component impacts both layers.

Separate administrative permissions across gateways, identity providers, logging, and targets. Protect the control plane with MFA, dedicated roles, and controlled change workflows.

### 2.3. Prevent bypass paths

If policy requires all connections to traverse a bastion, yet SSH/RDP remain open directly from many subnets, attackers can bypass auditing and approvals. Use firewalls/security groups, host firewalls, and network policies to permit only approved access paths.

Inspect IPv4, IPv6, private interfaces, public interfaces, alternate ports, and management agent endpoints.

## 3. Authentication and administrative identity

Remote command interfaces can grant very high privileges, so identities must be strongly verified and traceable to specific individuals or workloads.

### 3.1. Prefer individual identities

Never share administrative accounts across multiple people. Individual accounts tie activity to the actual actor, simplifying privilege revocation and incident investigation.

For automation, create dedicated service identities per pipeline or task. Never use an employee's personal account as a long-lived script credential.

### 3.2. MFA and phishing-resistant authentication

For administrative access, prefer phishing-resistant MFA such as security keys or passkeys where supported. OTP-based MFA beats passwords alone but remains more susceptible to phishing or relay attacks.

Require re-authentication for sensitive operations such as granting new privileges, opening root sessions, accessing production, or altering policies.

### 3.3. SSH keys and certificates

SSH public keys define which credentials may log in; private keys must be protected on user endpoints or via suitable HSMs/agents. SSH certificates issued by a trusted CA can carry principals, expirations, and policies, reducing the need to manage static `authorized_keys`.

Recommendations:

- Use distinct keys/certificates per person or workload.
- Set passphrases and protect private keys.
- Use short-lived certificates if supported by infrastructure.
- Revoke keys/certificates upon lost devices or personnel changes.
- Never transmit private keys via chat, email, or repositories.
- Never share a single private key across multiple hosts or users.

### 3.4. Host key verification

Clients must verify host keys to avoid connecting to rogue servers. Manage `known_hosts` or SSH host certificates via trusted sources; never disable host key checking in production solely to bypass connection errors.

When a host key changes, verify the change via an independent administrative channel before updating trust. Host key mismatch warnings must never be ignored automatically.

### 3.5. Credential delegation

Agent forwarding, credential delegation, or token forwarding lets targets use the operator's credentials to access other systems. Enable only when needed, restrict by host and duration, and prefer issuing short-lived credentials scoped to the exact purpose.

Never allow an operator's credentials to be usable from every host they log into.

## 4. Authorization and command execution privileges

Authentication establishes who is connecting; authorization decides what they may do on the target. Permission to open a shell is typically far broader than permission to execute a specific operational action.

### 4.1. Least privilege

Separate permissions by:

- Environment: development, staging, and production.
- Role: viewer, operator, deployer, database operator, and security administrator.
- Asset group: application hosts, database hosts, cluster nodes, and network devices.
- Task: viewing status, restarting services, rotating certificates, or deploying releases.
- Duration: standing privileges vs. just-in-time privileges.

Never grant `root`, local administrator, or `cluster-admin` merely because a user needs to restart a service.

### 4.2. Command allowlists

For repetitive tasks, prefer predefined commands or workflows over arbitrary shells. Each action needs:

- Action name and business description.
- Permitted targets.
- Typed and explicitly bounded parameters.
- Pre- and post-execution state checks.
- Required permissions.
- Timeouts and resource limits.
- Audit events and outcomes.

Allowlists must validate parameters, paths, service names, and targets. An allowed command accepting arbitrary parameters can still become a path to execute other commands.

### 4.3. `sudo` and privilege elevation

On Linux, `sudoers` can restrict users to running specific programs with elevated privileges. Configurations should use absolute paths, appropriate command argument policies, and prohibit editing files or spawning arbitrary shells when the goal is a narrow task.

Some programs—such as editors, pagers, interpreters, or package managers—can spawn shells or execute subcommands. Thus, merely allowlisting binary names without assessing behavior and arguments may fail to constrain actual privileges.

### 4.4. Windows JEA and constrained endpoints

PowerShell Just Enough Administration (JEA) creates endpoints exposing only a controlled set of commands/functions. Use appropriate role capabilities and virtual accounts/groups; avoid granting full administrator rights to everyone needing a few operations.

Verify whether exposed commands can invoke other programs, access files, or alter configurations unexpectedly. Test endpoints using the exact real identities and roles.

### 4.5. Kubernetes RBAC

Permissions like `pods/exec`, `pods/attach`, `pods/portforward`, and `ephemeralcontainers` allow direct interaction with workloads. Permissions to create or patch Pods/Deployments can also allow choosing a different ServiceAccount and image.

Never grant broad `exec` permissions across all namespaces. Separate log reading, workload restarts, container exec, and cluster administration. Use admission policies to protect sensitive workloads.

## 5. Network exposure and access gateways

Remote command services should not be exposed to the Internet without business need and matching controls.

### 5.1. Bastions and jump hosts

Bastions create controlled entry points for operators reaching management networks. Bastions must:

- Reside in a segmented management subnet.
- Accept connections only from approved sources.
- Enforce individual identities and MFA.
- Avoid storing unnecessary private keys or long-lived credentials.
- Run no unrelated business applications.
- Be hardened, patched, and monitored.
- Log session metadata and audits centrally.
- Prohibit arbitrary pivoting to all subnets.

Bastions are privileged assets. If a bastion is compromised, attackers gain paths to many targets; manage it as a sensitive control plane.

### 5.2. VPN and Zero Trust Network Access

VPN or ZTNA provides remote connectivity, but network access does not grant permission to administer every host. Continue enforcing identity, device posture, MFA, and per-target authorization.

Never use a single VPN group granting SSH/RDP access to all of production.

### 5.3. Private endpoints and firewalls

Open administrative ports strictly from gateways or management subnets. Use host firewalls and network ACLs to constrain paths. Inspect both inbound and outbound rules, as remote command sessions can be abused to access internal services or download tools from the Internet.

### 5.4. Source IP is not identity

IP addresses can change, be shared via NAT, or be spoofed at certain network layers. Use IPs as supporting conditions, never as proof of identity or authorization.

## 6. SSH hardening

SSH provides shells and file transfers, requiring protection across authentication, sessions, and extended features.

### 6.1. Baseline configuration

Illustrative baseline for an OpenSSH server:

~~~text
PermitRootLogin no
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitEmptyPasswords no
X11Forwarding no
AllowAgentForwarding no
AllowTcpForwarding no
PermitTunnel no
MaxAuthTries 4
LoginGraceTime 30
ClientAliveInterval 300
ClientAliveCountMax 2
~~~

This is an example requiring adaptation to the OS, OpenSSH version, MFA/certificate method, and operational needs. Never disable password or keyboard-interactive auth without a tested alternative in place; authentication changes can lock administrators out of hosts. Validate syntax and test in staging before broad rollout.

### 6.2. Restricting users and groups

Use `AllowUsers`, `AllowGroups`, or `Match` blocks where appropriate to limit permitted connection groups. Never grant login shells to service accounts that do not need them. Separate operational accounts from application runtime accounts.

### 6.3. Forwarding and tunneling

Agent forwarding, TCP forwarding, X11 forwarding, and tunnels can open paths to internal services or reuse credentials from targets. Disable by default; enable only for specific groups and hosts with an approved use case.

### 6.4. Authorized keys

Control file permissions and ownership of `authorized_keys`. Where needed, use key options to restrict source, command, forwarding, and PTY per use case. Avoid managing keys by manual copying without inventory or expiration.

### 6.5. SSH host certificates

CA-managed host certificates let clients verify servers by principal rather than maintaining static host key lists. Protect CA signing keys, restrict principals, rotate, and audit certificate issuance.

## 7. RDP and Windows remote administration

RDP provides interactive desktops and can transfer clipboards, drives, printers, or devices between clients and servers. These features introduce bidirectional data channels.

### 7.1. Network Level Authentication

Enable Network Level Authentication (NLA) where supported by OS and clients. NLA requires authentication before creating desktop sessions, mitigating certain pre-authentication connection risks. NLA does not replace MFA, patching, or authorization.

### 7.2. Restricting access groups

Only members of `Remote Desktop Users` or approved groups should be allowed to log in. `Local Administrators` should not be the default group for all operators.

### 7.3. Clipboard and drive redirection

Disable or restrict clipboard, drive, printer, USB, and device redirection unless required by business needs. These channels can pull data off servers or bring untrusted files into management environments.

### 7.4. Session policies

Configure idle timeouts, session limits, reconnect policies, and concurrent session caps. When operators finish duties, sessions must disconnect/log off per policy rather than persisting indefinitely.

### 7.5. Remote PowerShell

Use PowerShell Remoting over secure channels with proper server and client authentication. Prefer JEA endpoints, restrict modules and commands, disable unnecessary delegation, and audit script execution.

## 8. Kubernetes exec and container administration

Kubernetes `exec` enables running commands inside live containers. It helps diagnostics but can allow reading files, tokens, environment variables, and data accessible to the container.

### 8.1. Sensitive permissions

Review these permissions specifically:

- `pods/exec` and `pods/attach`.
- `pods/portforward`.
- `pods/ephemeralcontainers`.
- `get`/`list` `secrets`.
- `create`/`patch` `deployments`, `jobs`, and `daemonsets`.
- `serviceaccounts/token`.
- `impersonate`, `bind`, and `escalate`.

A principal permitted to create Pods in a sensitive namespace can pick a privileged ServiceAccount unless blocked by admission policies. Thus, `exec` controls must pair with workload creation controls and RBAC.

### 8.2. Debug containers

Prefer ephemeral debug containers using approved images, short lifetimes, and auditing rather than baking permanent tools into production images. Restrict who can attach ephemeral containers and omit host access unless required.

### 8.3. Kubernetes auditing

Record actor, verb, resource, namespace, Pod, container, and timestamp for `exec`/`attach`/`portforward`. Avoid logging sensitive secret contents or command outputs without controls. Correlate audits with workload owners and change tickets for investigation.

## 9. Cloud session managers and remote command services

Cloud providers offer session managers, serial consoles, run-command services, or agents to administer VMs without opening public SSH/RDP.

This model reduces network entry points while creating dependencies on cloud IAM, control planes, agents, and logging services.

Review:

- Which principals can start sessions or run commands?
- Are permissions scoped by account, subscription/project, tag, resource ID, and environment?
- Can sessions access metadata or instance credentials?
- Who can edit documents/scripts executed by the service?
- Are sessions logged to private, protected storage?
- Are agents patched and authenticated to the control plane?
- Can the command service execute commands across large fleets simultaneously?
- Are direct fallback paths open via SSH/RDP?

Never grant fleet-wide `run-command` permissions to a developer role merely for debugging convenience. Separate interactive session, command execution, file transfer, and agent administration permissions.

## 10. Just-in-time access and approvals

Standing administrative privileges expand the window attackers can exploit stolen credentials. Just-in-time (JIT) access grants privileges for a bounded time and scope.

### 10.1. JIT workflow

A request flow may include:

1. Operator selects target and task.
2. System verifies identity, MFA, and device posture.
3. Requester provides justification, ticket, or incident ID.
4. Policy determines role, command scope, and duration.
5. Approver confirms if the request is sensitive.
6. System issues short-lived credentials or sessions.
7. Session is audited and optionally recorded per policy.
8. Privileges auto-expire and credentials are revoked.

### 10.2. Risk-based approvals

Manual approvals are not required for every read-only status check. However, production access, firewall changes, data deletions, IAM edits, or fleet-wide commands may require dual approval or change windows.

Approvals must bind to specific targets, actions, actors, and timeframes. Never let one generic ticket grant unbounded access for arbitrary operations.

### 10.3. Break-glass access

Break-glass is reserved for emergencies when normal workflows are unavailable. It requires protected credentials, accountable owners, immediate alerts, full auditing, short durations, and post-event reviews.

Never use break-glass for routine daily work. Test periodically to verify readiness while ensuring revocation and credential rotation after use.

## 11. Session lifecycle and session management

Remote sessions can persist beyond initial need or retain access after a user's privileges are revoked.

### 11.1. Session controls

- Idle timeouts and maximum session durations.
- Concurrent session limits.
- Re-authentication on privilege elevation or sensitive actions.
- Session revocation when users are disabled or roles revoked.
- Session termination when targets or gateways show compromise signs.
- Binding session IDs to users, targets, approvals, and tickets.
- Prohibiting sessions from self-elevating without policy checks.

### 11.2. Session recording

Recordings aid investigations yet capture sensitive data. Enforce access controls, encryption, retention, and auditing on recordings. Provide notice and comply with applicable privacy, HR, and legal policies.

Avoid recording raw secrets where possible; use secret brokers or masked secret inputs. Where recording is inappropriate, retain sufficient audit metadata and command events for investigation.

### 11.3. Session termination

When durations expire or privileges are revoked, gateways must terminate sessions and block reconnects with old credentials. Check for lingering session processes on targets, detached processes, and tunnels created during the session.

## 12. Secure command execution

Command injection occurs when applications or automation concatenate untrusted data into shell commands. A remote command API can become arbitrary command execution if actions and parameters are not bounded.

### 12.1. Avoid shell string concatenation

Never concatenate user input directly into command strings. When launching processes from applications, prefer APIs passing executable and arguments as separate arrays without invoking a shell. Validate every argument by data type and allowlist.

Safe design mindset example:

- Fixed action: `restart-service`.
- Service name drawn from an allowlist.
- Target drawn from a verified inventory.
- Bounded timeout.
- Output treated as untrusted data.

Avoid designing APIs that accept an arbitrary `command` field and pass it verbatim to a shell.

### 12.2. Paths and file arguments

Paths must be canonicalized and restricted to permitted directories. Check for path traversal, symbolic links, Windows alternate data streams, and file overwrites. Never trust client-sent filenames.

### 12.3. Environment and `PATH`

Sanitize environment variables before executing commands. Use a fixed `PATH`, explicit executable paths, and defined working directories. Never inherit environment variables from untrusted sessions if they can alter library loading, proxies, or command resolution.

### 12.4. Output and exit codes

Command output is also untrusted input. Escape when rendering in web UIs or logging; cap output sizes; prevent terminal control sequences from spoofing content. Record exit codes and timeout states separately.

### 12.5. Timeouts and resource limits

Enforce timeouts, CPU, memory, process counts, and output sizes. Prevent commands from spawning indefinite background processes or keeping sessions alive post-job. Implement platform-specific process-tree termination.

## 13. File transfer and clipboard

Remote command interfaces often include file transfer features. These represent separate data ingress/egress paths from command execution.

### 13.1. SCP and SFTP

- Restrict permitted users and directories.
- Use `chroot` or suitable subsystems where needed.
- Separate upload and download permissions.
- Validate filenames, paths, and symbolic links.
- Limit file sizes and types.
- Scan for malware or verify artifacts per policy.
- Verify checksums/signatures when transferring deployment binaries.
- Prevent upload directories from executing automatically.

### 13.2. RDP clipboard and drive mapping

Clipboard and drive redirection can copy data between targets and endpoints. Disable by default for sensitive groups; if needed, restrict by device posture and log enablement.

### 13.3. Scripts and artifacts

Scripts run in production require a source repository, owner, review, version, and hash. Never download scripts from arbitrary URLs during admin sessions and run them directly. Use approved artifact repositories and verify integrity.

## 14. Secrets in remote sessions

Remote sessions may access database passwords, API tokens, private keys, kubeconfigs, and cloud credentials.

Do not:

- Type secrets on command lines where process lists or history can capture them.
- Leave secrets in shell histories, PowerShell transcripts, or command outputs.
- Store secrets in unencrypted scripts or temp files.
- Copy production credentials onto personal machines.
- Print entire environments during debugging.
- Record tokens or passwords into session recordings.

Prefer secret managers or credential brokers issuing short-lived secrets scoped to exact targets. Limit who can read secrets, rotate upon suspected exposure, and audit issuance.

## 15. Automation and remote orchestration

Ansible, orchestration platforms, CI/CD runners, configuration management agents, or cloud automation can run commands across many hosts simultaneously. This is an administrative surface with a large blast radius.

### 15.1. Separate identities by job

Use dedicated identities per pipeline, environment, and task. Never share a fleet-wide admin private key or token across all automation.

### 15.2. Script supply chain

Scripts, modules, plugins, and actions can alter remote command behavior. Pin versions, review changes, verify sources, inspect dependencies, and store immutable artifacts.

### 15.3. Target inventory

Never accept arbitrary host lists from users and execute commands broadly. Targets must resolve from an inventory carrying owners, environments, classifications, and policies.

### 15.4. Blast radius and canaries

Roll out in small batches, canaries, and bounded concurrency. Halt rollouts if errors or anomalous metrics exceed thresholds. Destructive or wide changes require approvals and rollback plans.

### 15.5. Idempotency and retries

Automation should behave idempotently where possible. Retries must enforce limits and backoff; avoid re-executing irreversible actions like deleting data or rotating keys without checking state.

## 16. Auditing, logging, and monitoring

Remote command interfaces must generate evidence answering who connected, to which target, under which privileges, and with what outcome.

### 16.1. Events to record

- Authentication successes/failures and MFA outcomes.
- Session start, end, disconnect, and timeout.
- Actor, identity provider, device, and source context.
- Target ID, hostname, cluster, namespace, or resource.
- Role, elevation, approval, and ticket.
- Command/action names, script versions, and argument metadata per policy.
- Exit codes, durations, timeouts, and result statuses.
- File uploads/downloads, checksums, and destinations.
- Port forwarding, tunnels, clipboards, or drive redirection if enabled.
- Policy changes, key issuance/revocation, and agent updates.
- Break-glass activations and post-incident reviews.

### 16.2. Do not log secrets

Command logging must not expose passwords, tokens, private keys, or customer data. Use redaction and structured audit events. For commands potentially carrying sensitive data, store action IDs and parameter classifications rather than raw arguments where appropriate.

### 16.3. Protecting logs

Ship audits to a centralized system that target operators cannot modify or delete. Restrict access, set appropriate retention, and monitor for missing logs or disconnected agents.

### 16.4. Anomaly detection

Monitor:

- Off-hours logins or logins from new devices.
- Repeated MFA failures or authentication failures.
- Access to targets outside the operator's workgroup.
- Privilege elevations or break-glass activations lacking tickets.
- Previously unseen commands or scripts.
- Unusually long sessions.
- Unapproved port forwarding or file transfers.
- Fleet-wide commands across many hosts.
- Changes to `authorized_keys`, `sudoers`, local admin groups, or remote access policies.
- Disconnected audit agents or logging gaps.

## 17. Remote command inventory

Inventories must connect entry points, identities, policies, targets, and audits. A port list alone fails to show who can execute commands.

### 17.1. Fields to include

| Field | Purpose |
|---|---|
| Interface ID | Identifier for the remote command interface |
| Protocol | SSH, RDP, WinRM, Kubernetes exec, or cloud session |
| Entry point | Hostname, endpoint, gateway, or API |
| Owner | Operations team |
| Target scope | Hosts, clusters, namespaces, or devices |
| Exposure | Public, private, VPN, ZTNA, or bastion-only |
| Identity provider | SSO, directory, certificate CA, or cloud IAM |
| Authentication | MFA, keys, certificates, or workload identity |
| Authorization | Roles, groups, `sudoers`, JEA, or RBAC |
| Privilege level | Viewer, operator, admin, or root |
| Session policy | Timeouts, recording, and concurrency |
| File transfer | SCP/SFTP, clipboard, drive mapping |
| Forwarding | Agent, TCP, X11, or tunnels |
| Approval | JIT, tickets, dual approval, or break-glass |
| Audit destination | Log platform and retention |
| Credential lifecycle | Issuance, rotation, revocation, and expiry |
| Agent/version | Server, broker, or agent version |
| Last reviewed | Review date |

### 17.2. Sample inventory

~~~yaml
remote_interface:
  id: prod-linux-ssh
  protocol: ssh
  entry_point: admin-bastion-prod
  owner: platform-operations
  target_scope:
    environment: production
    group: invoice-api-hosts
  exposure: bastion_only
  authentication:
    provider: corporate_sso
    mfa: phishing_resistant
    credential: short_lived_ssh_certificate
  authorization:
    role: service_operator
    privilege: scoped_sudo
    root_login: disabled
  session:
    idle_timeout_minutes: 10
    maximum_minutes: 60
    recording: enabled
  forwarding:
    agent: disabled
    tcp: disabled
    x11: disabled
  approval:
    production_access: just_in_time
  audit:
    destination: central_security_logging
    tamper_protection: enabled
~~~

Values are illustrative only. Live inventories must reflect the actual configuration and capabilities of the operating platform.

## 18. Secure remote access design process

### Step 1: Identify use cases

Specify what users need to do, on which assets, and why a shell or remote command is necessary. If a fixed workflow suffices, prefer narrow actions over a general shell.

### Step 2: Select entry points

Choose bastions, ZTNA, cloud session managers, or private endpoints per architecture. Eliminate unnecessary access paths and check for bypass routes.

### Step 3: Authenticate identities

Enforce individual or dedicated workload identities, MFA, short-lived certificates/tokens, and host verification.

### Step 4: Grant least privilege

Bound targets, commands, durations, and privileges. Use JIT or approvals for production and sensitive actions.

### Step 5: Protect sessions

Configure timeouts, concurrency, re-authentication, forwarding policies, file transfer rules, and session termination.

### Step 6: Protect commands and artifacts

Use typed arguments, allowlists, reviewed scripts, artifact integrity, and secret brokers. Never concatenate arbitrary inputs into shells.

### Step 7: Audit and monitor

Record session lifecycles, actors, targets, actions, approvals, and outcomes. Protect logs from target operators.

### Step 8: Test and review

Test allow/deny enforcement, bypass paths, privilege escalation, file transfers, session expiry, and credential revocation.

## 19. Security testing of remote command interfaces

Test only approved assets, accounts, and environments. Use test targets and benign operations; never execute destructive commands or test credentials on production out of scope.

### 19.1. Testing matrix

| Item | Scenario | Expected outcome |
|---|---|---|
| Authentication | Connect without valid credentials | Denied |
| MFA | Admin access lacking MFA | Denied |
| Host verification | Host key mismatch | Client warns and halts per policy |
| Shared accounts | Multiple users sharing an identity | Eliminated or controlled transition |
| Authorization | Operator accesses out-of-scope target | Denied |
| Privilege elevation | Standard user requests root/admin | Granted only per policy and approval |
| Command allowlist | Send out-of-allowlist action or parameter | Denied |
| Shell injection | Parameter contains out-of-contract metacharacters | No unintended commands executed |
| Session timeout | Session idle or exceeds maximum duration | Closed |
| Revocation | User/role revoked while session open | Session terminated per policy |
| Bastion bypass | Direct connection to target | Blocked by network policy |
| Forwarding | Unauthorized agent/TCP/X11 forwarding | Denied |
| File transfer | Upload/download outside directory or quota | Blocked and audited |
| RDP redirection | Disallowed clipboard/drive mapping | Unavailable |
| Kubernetes exec | User lacking `exec` permission | Denied by API server |
| JIT approval | Production access without approval | Session not issued |
| Automation scope | Job targets out-of-inventory host | Denied |
| Script integrity | Script with wrong version/hash | Not executed |
| Audit | Session or command event | Recorded centrally |
| Log protection | Target operator attempts to delete audits | Unable to delete central logs |
| Break-glass | Emergency identity used | Alerted, audited, and post-event review |
| Credential expiry | Expired key/certificate | Cannot establish new sessions |

### 19.2. Verifying effective privileges

Assess both connection rights and post-login privileges. Inspect group memberships, `sudoers`, local administrators, PowerShell endpoints, Kubernetes RBAC, cloud IAM, and file permissions. Do not inspect gateway configs alone.

### 19.3. Testing bypass paths

From permitted and unpermitted network zones, confirm targets accept connections strictly through designated entry points. Test IPv4/IPv6, private/public interfaces, alternate ports, and agent command endpoints.

### 19.4. Testing revocation

Revoke roles, certificates, or sessions in a test environment. Verify new sessions are blocked and active sessions terminate within policy timeframes.

## 20. Monitoring and incident response

### 20.1. Anomalous signals

- Successful logins with keys or certificates absent from inventory.
- One operator accessing many targets beyond baseline.
- Shell or command sessions originating outside the management network.
- `sudo`/admin elevation outside tickets or change windows.
- Creating users, adding SSH keys, or modifying local admin groups.
- Disabling audit agents, EDR, or session recording.
- Unusual port forwards or tunnels.
- Running unapproved scripts across multiple hosts.
- Cloud `run-command` or session manager invoked by unfamiliar principals.
- Kubernetes `exec` into sensitive workloads off-hours or by non-owners.

### 20.2. When remote access compromise is suspected

1. Identify actor, identity, source device, gateway, target, and session ID.
2. Terminate sessions and revoke related credentials or certificates.
3. Block compromised access paths or principals per procedure.
4. Preserve audit logs, session recordings, endpoint telemetry, and command metadata.
5. Determine executed commands, file transfers, tunnels, and impacted targets.
6. Check for persistence such as new keys, accounts, scheduled tasks, services, or `authorized_keys`.
7. Assess secrets and credentials potentially read; rotate as needed.
8. Inspect other targets reachable from the compromised session.
9. Restore configurations from verified sources.
10. Re-test access policies, network paths, and auditing.
11. Review approvals and privileges granted during the incident window.
12. Update inventory and lessons learned.

Never merely change a password and declare remediation complete. Identify all impacted credentials, sessions, targets, and pivot paths.

## 21. Common mistakes

- **Opening SSH/RDP directly to the Internet:** increases scanning and credential attacks.
- **Sharing admin accounts:** loses accountability and individual revocation.
- **Granting a shell when one action suffices:** creates unnecessary broad privilege.
- **Enabling agent forwarding by default:** credentials can be abused from intermediate targets.
- **Allowing arbitrary port forwarding:** creates tunnels to internal services.
- **Assuming a bastion alone is sufficient:** neglects IAM, host hardening, and target authorization.
- **Skipping host key verification:** risks connecting to rogue hosts.
- **Granting full `sudo` to operators:** minor operations escalate into root shells.
- **Leaving `pods/exec` uncontrolled:** users can read tokens and secrets inside containers.
- **Using long-lived credentials for automation:** prolongs abuse windows upon exposure.
- **Not scoping `run-command` targets:** one pipeline can impact the entire fleet.
- **Not shipping audits off-target:** root users can erase local traces.
- **Capturing secrets in session recordings:** creates another sensitive credential store.
- **Not revoking active sessions:** privileges survive user disablement.
- **Neglecting file transfer management:** opens data exfiltration or code drop paths.

## 22. Design and operations checklist

Before deploying a remote command interface to production, verify:

- [ ] Every interface has a clear owner, purpose, and target scope.
- [ ] No unnecessary administrative entry points or ports exist.
- [ ] Access traverses approved gateways or network paths.
- [ ] Individual/dedicated workload identities are used; no shared accounts.
- [ ] Phishing-resistant MFA is enabled for administrative privileges where supported.
- [ ] SSH host keys or server identities are verified.
- [ ] Credentials are short-lived, rotated, and revocable.
- [ ] Root logins and default admin rights are restricted.
- [ ] Commands/actions are allowlisted and parameters validated.
- [ ] `sudo`/JEA/RBAC grant only required privileges.
- [ ] Agent forwarding, tunneling, and port forwarding are disabled unless needed.
- [ ] RDP clipboard/drive redirection is restricted.
- [ ] Kubernetes `exec`/`attach`/`portforward` enforce separate permissions and auditing.
- [ ] Cloud session manager IAM is scoped by target and action.
- [ ] JIT, approvals, and break-glass have owners, expirations, and reviews.
- [ ] Sessions enforce idle timeouts, maximum durations, and revocation.
- [ ] File transfers enforce path, size, integrity, and malware controls.
- [ ] Secrets do not appear in command lines, histories, or logs.
- [ ] Automation uses approved identities, scripts, and inventories.
- [ ] Audits ship to centralized, tamper-resistant systems.
- [ ] Alerts exist for elevations, anomalous sessions, and fleet-wide commands.
- [ ] Testing covers bypasses, authorization, revocation, and incident response.

## 23. Practical example: accessing production Linux via a bastion

Suppose a platform team needs to restart a service across a group of production hosts. Operators do not need permanent root shells and only need to run an approved action.

### 23.1. Access request

1. Operator logs into SSO and completes MFA.
2. Operator selects the service, target group, and change ticket.
3. Policy verifies group membership, device posture, and change window.
4. Approval grants a short-lived JIT role.
5. An SSH certificate is issued with matching principal and expiration.

### 23.2. Connection and execution

1. Client verifies the bastion's host certificate.
2. Firewall permits SSH to targets strictly from the bastion.
3. Bastion authenticates the operator and creates a session ID.
4. Operator invokes the predefined `restart-service` action.
5. Action validates the service name against an allowlist and targets against inventory.
6. Runner uses narrow `sudo` permissions to restart the service.
7. Outcome, exit code, target, and ticket are recorded in audit logs.

### 23.3. Closure

1. Session closes after the action completes or times out.
2. JIT role and certificate expire.
3. Audit logs are stored centrally.
4. Approval and outcome link to the change record.
5. On failure, roll back per reviewed runbook.

### 23.4. Testing

- Users without the role cannot obtain certificates.
- Expired certificates cannot open new sessions.
- Direct connections from laptops to targets are blocked by firewalls.
- Operators cannot run out-of-allowlist actions.
- Invalid service parameters are rejected.
- Operators cannot read unrelated secrets.
- Session timeouts close connections.
- Audits capture actor, target, action, approval, and exit status.

This example shows operational capabilities can be provided while bounding privileges by action, target, and time. General shells should only be granted when justified and protected by commensurate controls.

## 24. Self-check

1. Why do remote command interfaces carry a large blast radius?
2. Which boundaries does a bastion protect, and which controls does it not replace?
3. What risks do SSH agent forwarding and TCP forwarding introduce?
4. Why is host key verification important?
5. How does JIT access differ from standing administrative privileges?
6. What data access can Kubernetes `pods/exec` lead to?
7. Why must command allowlists still validate parameters?
8. Which data-transfer features require control in RDP?
9. How can privileges and open sessions be revoked?
10. What should audits record without leaking secrets?

Remote command interfaces are among the most critical privileged access paths in infrastructure. Secure design begins with inventory and trust boundaries, strong authentication, least privilege by target/action, JIT and session lifecycles, network segmentation, command and file transfer controls, and centralized auditing. When SSH, RDP, WinRM, Kubernetes `exec`, cloud session managers, and automation are governed under a unified identity and policy model, organizations reduce operational takeover risks and limit impact when a credential or endpoint is compromised.
