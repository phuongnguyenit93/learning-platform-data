# Debug Port

A debug port is a network port or local endpoint opened by a runtime, application, or development tool to allow a debugger to attach. A debugger can inspect program state, read variables, set breakpoints, control execution flow, or evaluate expressions inside a running process. While essential for development and troubleshooting, if a debug endpoint becomes reachable from an unsuitable network zone, connecting actors can observe sensitive data or control the application with the process's privileges.

A **debug port** is an access point for diagnostics and debugging, typically exposed by a runtime, framework, application server, IDE agent, or operational tool. Its attack surface includes TCP/UDP ports, Unix domain sockets, named pipes, HTTP/WebSocket interfaces, tunnels, port-forwards, OS permissions, authentication settings, and the network paths reaching the endpoint.

Within the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, inventorying debug ports identifies which processes open diagnostic interfaces, what those interfaces can do, who can connect, and how long ports stay open. The goal is to prevent debug interfaces from appearing outside intended environments or timeframes, restrict authorized callers, minimize process privileges, and detect anomalous debug configurations.

## 1. How does a debug port work?

When an application runs in debug mode, its runtime or an attached agent may open an endpoint for an IDE or debugger tool to connect. Endpoints may use proprietary protocols, HTTP, WebSockets, TCP, Unix domain sockets, or named pipes. Depending on the technology, a debugger can:

- Read stack traces, threads, heaps, or runtime state.
- Inspect and modify variable values during a debug session.
- Set breakpoints and pause execution.
- Step through instructions or resume execution flows.
- Evaluate expressions within the program's execution context.
- Invoke methods or trigger actions via runtime debug APIs.
- Retrieve environment variables, configurations, and in-memory data.

Not every debug endpoint supports all of these capabilities. Actual power depends on the protocol, runtime version, configuration, adapters, and OS privileges of the process. Nonetheless, treat debug endpoints as privileged interfaces because they typically allow deep observation or state manipulation.

### Technology examples

| Technology | Common mechanism/interface | Common port examples |
|---|---|---:|
| Node.js | Inspector protocol over HTTP/WebSocket | 9229 |
| Java/JVM | Java Debug Wire Protocol (JDWP) | 5005 in many sample configs |
| Python | `debugpy` remote debugger | 5678 |
| .NET | Diagnostic IPC and debugger transport | Often dynamic sockets/pipes or custom settings |
| PHP | Xdebug remote debugging | Custom configured port, e.g., 9003 in Xdebug 3 |
| Ruby | Debugger/IDE adapters per runtime and tool | Configuration-dependent |
| Native applications | GDB server, LLDB server, or remote debug stubs | Device- and config-dependent |
| Mobile/emulators | Debug bridges, inspectors, or emulator consoles | Platform-dependent |

Port numbers are illustrative examples only—neither an exhaustive list nor proof that a port runs a debug service. Ports can be customized, mapped via containers, proxies, or tunnels, or use non-TCP sockets. Always verify the actual process and protocol.

## 2. Why are debug ports part of the attack surface?

Debug endpoints are built for highly privileged developers or operators. Several protocols lack strong authentication because they assume local-only or development-network access. If a port binds to all interfaces, is published by a container, opened in a security group, or forwarded through a tunnel, those original assumptions fail.

Key risks:

- Unauthorized parties reading sensitive data in memory, environments, or runtime state.
- Attackers steering execution flow or evaluating expressions inside the process.
- Exposure of secrets, tokens, connection strings, or customer data via the debugger.
- Pausing, restarting, or altering application state, causing service outages.
- Abusing process privileges to access filesystems, networks, or cloud APIs.
- Forgotten debug ports left open after troubleshooting becoming persistent entry points.
- Port-forwards or tunnels creating access paths past intended firewall policies.
- Debug endpoints inside pods or containers widening blast radius to workloads or nodes if privileges are excessive.

Severity depends on debugger capabilities, process privileges, data sensitivity, and reachability. A loopback-bound debug port on an isolated developer workstation carries very different risk than an unauthenticated JDWP or inspector endpoint exposed on a production public interface.

## 3. Types of debug endpoints to identify

Do not search solely for a fixed list of ports. The debug surface appears in many forms:

| Type | Description | Points to inspect |
|---|---|---|
| TCP debug listener | Runtime listening on an IP address and port | Bind address, firewall, authentication |
| HTTP/WebSocket inspector | Debug interface over HTTP or WebSocket | Host, path, tokens, origin, and proxies |
| Unix domain socket | Local IPC over a filesystem socket | Owner, group, mode, and mounts |
| Named pipe | IPC on supporting operating systems | ACLs, process identity, and scope |
| IDE remote agent | Agent enabling remote IDE attachment | Credentials, tunnels, version, and lifetime |
| Container-exposed port | Container port published to host/network | Port mappings and network policies |
| Kubernetes `port-forward` | Temporary access path from operator machine to pod/service | RBAC, auditing, sessions, and duration |
| SSH tunnel/reverse tunnel | Port forwarded over SSH | Accounts, keys, destinations, and tunnel lifetime |
| Device/emulator debug bridge | Device management or debugging interface | USB/network exposure, pairing, and authorization |
| Runtime diagnostics endpoint | API or socket serving dumps, profiling, or attach | Data read permissions and process control power |

Some diagnostic endpoints provide only metrics or dumps, whereas full debug endpoints can control execution. Inventories must record exact capabilities rather than lumping everything under a generic "debug" label.

## 4. Bind addresses and listening scope

The bind address controls which interfaces accept connections to a debug port. This is one of the most critical settings.

Common binding patterns:

- **Loopback:** accepts connections only from the same host, typically `127.0.0.1` or `::1`.
- **Private interface:** accepts connections on an interface belonging to a specific internal network.
- **All interfaces:** listens on all IPv4/IPv6 interfaces depending on runtime settings.
- **Unix socket/named pipe:** uses no IP port yet remains accessible to local processes or users with matching permissions.

### Principles

- Prefer disabling debug listeners whenever unneeded.
- When required, bind to loopback or local sockets and connect via controlled management channels.
- Never bind all interfaces solely for IDE convenience.
- Inspect both IPv4 and IPv6; a listener verified closed on IPv4 may still listen on IPv6.
- Verify the actual bound address after the process starts.
- Do not let containers or host proxies automatically broaden listeners to external networks.
- For Unix sockets/named pipes, restrict owner, group, and ACLs.

Loopback reduces direct network exposure but does not protect against malicious users or processes on the same host. On multi-user hosts or shared kernels, enforce local permissions and socket access controls.

## 5. Development, staging, and production environments

Debug ports serve valid purposes in development and incident troubleshooting, yet policies must vary by environment.

| Environment | Recommended policy |
|---|---|
| Local development | May be enabled as needed; bind strictly to loopback or local sockets |
| Shared development | Open only to authorized teams; enforce authentication, network limits, and auditing |
| CI/test runners | Enabled only when tests require it; stop listeners after jobs and isolate runners |
| Staging | Disabled by default; exceptions require an owner, expiration, and controlled access path |
| Production | Disabled by default; if needed for emergencies, use approved, time-bound, monitored break-glass/JIT workflows |

Never leave debug flags enabled in production artifacts simply because they were used in staging. Manage configs per environment and validate them in release pipelines.

### Temporary debugging in production

Sometimes attaching a debugger is necessary during severe incidents. The workflow should:

1. Identify the incident/ticket and accountable owner.
2. Select the exact instance or workload to investigate.
3. Grant JIT access to the operator for a bounded duration.
4. Open access via an approved bastion, tunnel, or management tool.
5. Restrict source/destination, port, and identity.
6. Monitor the session, log audit records, and avoid capturing unneeded sensitive data.
7. Close listeners/tunnels and revoke permissions upon completion.
8. Verify no unexpected debug ports or agents remain.

If debugging cannot be enabled safely within security boundaries, prefer logs, traces, profiles, or dumps filtered according to data policies.

## 6. Authentication and authorization for debug access

Many debug protocols assume trusted environments and lack strong built-in authentication. Never expose such endpoints directly on the network; place them behind an authenticated, access-controlled layer.

Controls:

- Permit only approved operators or developers.
- Enforce individual identities; never share accounts.
- Require MFA or step-up authentication for sensitive environments.
- Enforce JIT access with short expirations.
- Scope by host, workload, namespace, project, or environment.
- Separate log/metric read privileges from debugger-attach privileges.
- Never bundle debug access automatically with cloud or cluster admin rights.
- Record who opened the session, target, timestamps, and relevant admin actions.

If the debug protocol lacks authentication, access control must be enforced externally via bastions, authenticated proxies, VPN/ZTNA, or managed tunnels. The outer layer must verify identity and restrict targets; placing a port inside a private subnet alone is insufficient.

## 7. SSH tunnels, port-forwarding, and indirect access paths

A debug port absent from public firewalls may still be reachable through forwarding mechanisms.

Common mechanisms:

- SSH local port forwarding.
- SSH remote/reverse forwarding.
- Kubernetes `port-forward`.
- IDE remote development tunnels.
- VPN or ZTNA application connectors.
- Bastions/jump hosts.
- Service mesh proxies or sidecars.
- Container port publishing and host networking.

### Risks

- Tunnels can reach listeners bound strictly to localhost.
- Bastion accounts may permit forwarding to more hosts/ports than needed.
- Port-forwards persist after users finish tasks.
- Audits may log the SSH session without recording the target debug endpoint.
- Reverse tunnels can initiate outbound connections from workloads to external hosts.
- An operator holding cluster-wide `port-forward` rights can reach debug endpoints across namespaces.

### Controls

- Manage tunnels exclusively through approved accounts and tools.
- Restrict destination hosts/ports and namespaces.
- Disable unnecessary forwarding in SSH policies.
- Use session recording or audit metadata per policy.
- Enforce timeouts and automatic session closure.
- Monitor `port-forward`, reverse tunnels, and unusual outbound connections.
- Revoke keys/tokens and permissions when sessions end.

## 8. Debug ports in containers and Kubernetes

Containers may listen on debug ports inside their network namespaces. Publishing ports to the host, attaching to host networking, or exposing via Services/Ingresses widens reachability unexpectedly.

### Containers

- Never publish debug ports in production images or deployments unless required.
- Avoid `hostNetwork` for debug workloads without explicit justification.
- Inspect `ports`, `hostPort`, port mappings, and network modes.
- Run as unprivileged users with restricted filesystems.
- Never mount Docker/container runtime sockets into debug containers.
- Never mount host filesystems or broad secrets just to make a debugger work.
- Use production images stripped of unnecessary debug tools when policy mandates surface reduction.

### Kubernetes

- Check container `args`/`env` for enabled inspectors or debug agents.
- Inspect `containerPort`, `hostPort`, Services, Ingresses, and NetworkPolicies.
- Restrict `pods/portforward` permissions in RBAC.
- Verify which namespaces and workloads operators can `port-forward` to.
- Audit `exec`, `attach`, and `port-forward` actions.
- Restrict permissions to create ephemeral containers or override pod commands.
- Check whether debug sidecars can access localhost or shared process namespaces.
- Remove debug containers and ephemeral debugging access post-incident.

A `containerPort` in a manifest does not automatically make a port public; reachability depends on Services, `hostPort`, networks, nodes, and policies. Conversely, listeners remain reachable via `port-forward` even without a public Service. Verify actual access paths.

## 9. Debug ports in cloud and network infrastructure

In the cloud, a debug listener's scope can be expanded by security groups, firewall rules, load balancers, private endpoints, peering, or routes.

Inspect:

- Do security groups/firewalls permit broad sources to reach debug ports?
- Do rules use `0.0.0.0/0` or IPv6 equivalents?
- Are temporary operator IP rules missing expiration dates?
- Is the listener exposed via a public load balancer or bastion?
- Do VPC/VNet peering or transit gateways open paths from other networks?
- Are private endpoints reachable by unintended accounts/projects?
- Can cloud shells or management agents tunnel to debug ports?
- Are flow logs capturing connection origins?

Prefer identity- and session-based management access rather than opening ports directly to entire subnets for support convenience. In production, use platform-managed control planes or session managers where supported.

## 10. Secrets and data in debug sessions

Debuggers typically observe full process state. Memory or environments may contain:

- Access tokens, refresh tokens, and session secrets.
- Database connection strings and credentials.
- API keys and temporary cloud credentials.
- Personal data or active business data under processing.
- Request/response contents.
- Encryption keys or pre-/post-decryption data.
- Internal configurations and filesystem paths.

Consequently, debug access often grants visibility exceeding normal log access. Treat debug access as a privileged right governed by least privilege.

Controls:

- Avoid production debugging when logs/traces suffice.
- Limit who can attach and cap session durations.
- Never store heap dumps or core dumps in public/shared storage.
- Encrypt stored dumps and restrict read access.
- Mask or strip secrets from diagnostic output where tools support it.
- Enforce short retention periods for dumps and diagnostic artifacts.
- Audit dump creation, downloads, sharing, and deletion.
- Revoke credentials if evidence shows secrets were exposed via dumps or debug sessions.

## 11. Debug ports and process privileges

A debugger typically operates in the context of the target process. If the process runs with admin rights or broad workload identities, debug access yields commensurate impact.

Evaluate:

- Which user/group runs the process?
- Does it have write access to executables, configs, or app directories?
- Can it read files holding secrets or data of other workloads?
- Can it call cloud APIs, metadata services, or the Kubernetes API?
- Does it have network egress to databases, control planes, or management systems?
- Does it hold special capabilities, privileges, or host namespaces?

Minimizing runtime privileges reduces blast radius if a debug endpoint is abused. Use dedicated workload identities, read-only filesystems where suitable, network egress policies, and narrow secret scopes. Never grant admin privileges merely for debugger convenience.

## 12. Debug endpoints over HTTP and WebSockets

Some runtime inspectors or debug adapters use HTTP to initialize sessions and upgrade to WebSockets. Behind reverse proxies, API gateways, or ingresses, inspect both HTTP and upgrade handling.

Areas to review:

- Are debug paths routed onto public hostnames?
- Do proxies forward WebSocket upgrades?
- Does the endpoint enforce tokens or authentication?
- Are `Origin`/`Host` validated per policy?
- Can the endpoint be reached via alternate hostnames or paths?
- Do access logs inadvertently capture tokens in query strings?
- Is CORS mistakenly relied upon as authentication?
- Are rate limits and connection timeouts enforced?

Do not host inspector endpoints on the same host/origin as public applications without clear justification and boundaries. CORS does not protect endpoints from non-browser clients and never replaces authentication.

## 13. Discovery and inventorying of debug ports

Inventories must combine configurations, process state, and network observations. Scanning only common ports misses listeners on custom ports or local sockets.

### Discovery sources

- Runtime flags, environment variables, and application configurations.
- Process command lines and service definitions.
- Container images, Docker/Compose/Kubernetes manifests.
- IDE agents, debug adapters, and remote development configs.
- Firewalls, security groups, load balancers, and ingress policies.
- Host listening sockets and process-to-port mappings.
- Cloud asset inventories and network flow logs.
- SSH/bastion/session manager audits.
- CI jobs and staging deployment configs.
- Runtime diagnostic sockets and filesystem permissions.

### Fields to record

| Field | Content |
|---|---|
| Debug surface ID | Identifier |
| Application/workload | Service name, process, pod, or host |
| Environment | Local, dev, test, staging, production |
| Runtime/tool | Node inspector, JDWP, debugpy, Xdebug, GDB server, or other |
| Protocol/endpoint | TCP/UDP, HTTP/WebSocket, Unix socket, or named pipe |
| Bind address | Loopback, private interface, all interfaces, or local IPC |
| Port/path | Port number or socket path |
| Access path | Direct, VPN, bastion, SSH tunnel, port-forward, or proxy |
| Authentication | Auth mechanism and permitted identities |
| Capability | Read state, evaluate, pause, attach, dump, or other action |
| Process identity | User, group, service account, or workload identity |
| Network policy | Firewalls, security groups, NetworkPolicies, and routes |
| Owner | Responsible app/ops team |
| Lifetime | Active duration, expiration, and teardown method |
| Evidence | Config, process mapping, flow logs, and verification date |

### Reconciling configuration and runtime

- Declarative configs may disable debug while live processes launch with debug flags enabled.
- Firewalls may block ports while tunnels still provide reachability.
- Container manifests may omit Services while `hostPort` or host networking exposes listeners.
- Runtimes may open local sockets invisible to network scans.
- Common ports may host unrelated services; map ports to exact processes and protocols.

Conclusions must rely on process-to-listener mappings and actual reachability paths rather than port numbers alone.

## 14. Controlled discovery and verification

Debug port discovery must be tightly scoped because attaching, pausing, dumping, or evaluating expressions can disrupt live processes.

Procedure:

1. Confirm in-scope hosts, clusters, accounts, workloads, and environments.
2. Prefer reading runtime configs, manifests, process lists, and network policies.
3. Map listeners to process owners and runtimes/tools.
4. Identify bind addresses, routes, firewalls, and tunnel paths.
5. Inspect authentication and authorized operator lists.
6. Determine endpoint capabilities and observable process data.
7. Verify state from authorized test hosts using low-impact methods.
8. Inspect logs and audits for opening, usage, and closure of sessions.
9. Close test listeners/tunnels and confirm access ceases.
10. Document evidence, limitations, and owners.

Do not send debug commands, attach, pause processes, or trigger dumps in production solely for inventorying without explicit approval. Verify using configs, socket ownership, policies, and test workloads.

### Safe verification checks in staging

- When debug is disabled, no listener appears.
- When authorized debug is enabled, listeners bind strictly to designated addresses.
- Unauthorized sources cannot establish connections.
- Only authorized operator identities can open tunnels/`port-forward`s.
- Upon TTL expiration, listeners or tunnels close and permissions revoke.
- Containers/workers do not expose debug ports to hosts/networks outside policy.
- Logs capture operator, target, and timestamps without storing secrets.
- Process runtime identities retain least privilege.

## 15. Monitoring and detecting anomalous debug ports

Debug ports may open only briefly, so combine desired state with runtime telemetry.

### Signals to monitor

- Processes launching with debug flags or new diagnostic agents.
- New listeners appearing on ports or sockets absent from the inventory.
- Listeners shifting from loopback to private or all-interface binds.
- New rules opened for debug ports in firewalls/security groups/NetworkPolicies.
- Containers or pods newly publishing debug ports.
- Unscheduled `port-forward`, SSH tunnels, or remote IDE agent sessions.
- Connections from unusual subnets, accounts, or identities.
- Debugger attachments, runtime pauses, or diagnostic dump generation.
- Dump files or core files appearing in unauthorized locations.
- Debug ports persisting after incidents or change windows close.

### Logging and auditing

Record:

- Host/workload and process ID.
- Runtime/tool and debug endpoint.
- Bind address and port/socket path.
- Person or identity initiating tunnels.
- Target, namespace, project, and environment.
- Open, usage, and close timestamps.
- Ticket/change/incident ID.
- Verification outcome and exception justification.

Never log variable contents, tokens, cookies, or sensitive memory data into monitoring logs. For dumps, record metadata and controlled storage paths rather than ingesting contents into general logs.

## 16. Responding to unexpected open debug ports

When discovering a listener outside the inventory or reachable from an improper zone:

1. Identify the process, host/workload, owner, and environment.
2. Collect configs, listener state, and connection logs per investigation procedures.
3. Assess reachability, authentication, and endpoint capabilities.
4. If no valid need exists, close the listener or block access via operational workflows.
5. If supporting an active investigation, transition to an authenticated channel with explicit scope and expiration.
6. Check whether the endpoint was accessed and whether memory/dumps/secrets may have been read.
7. Revoke or rotate credentials if exposure is possible.
8. Inspect related tunnels, `port-forward`s, security groups, and policies.
9. Update inventories, incident records, and preventive controls.

Never delete logs or dumps that may serve as forensic evidence before incident response decides handling. When emergency isolation is required, coordinate with owners to minimize service impact while preserving relevant evidence.

## 17. Common misconfigurations and controls

| Scenario | Risk | Control |
|---|---|---|
| Debug listener bound to all interfaces | Reachable from unintended networks | Disable or bind to controlled loopback/private interfaces |
| Unauthenticated debug port | Connecting actors can control the runtime | Never expose directly; place behind authenticated access layer |
| Production image enables debug flags | Exposes privileged interface in live environments | Environment-specific configs and release validation |
| Container publishes debug port | In-container listener reachable from host/network | Remove port mappings; restrict network policies |
| Overbroad Kubernetes RBAC `port-forward` | Operators can reach debug endpoints across many pods | Scope permissions by namespace/workload and audit |
| SSH tunnels lacking expiration | Access paths outlive operational need | TTLs, session management, and auto-closure |
| Process running with admin privileges | Debug access carries wide blast radius | Least privilege and dedicated workload identities |
| Heap/core dumps stored publicly/shared | Leaks tokens, data, and secrets from memory | Private encrypted storage, access controls, and retention |
| Debug agents left behind post-incident | Long-lived, ownerless entry point | Cleanup checklists and listener verification |
| Checking default ports only | Misses custom ports or sockets | Process-to-endpoint inventory and config discovery |
| Firewall closed while `port-forward` open | Indirect access paths remain open | Control RBAC, bastions, and tunnels |
| Unaudited debug access | Hard to determine who accessed processes | Session auditing and change/incident linkage |

## 18. Risk prioritization

Evaluate based on reachability, debugger capabilities, process privileges, in-memory data, and environment.

| Scenario | Potential impact | Priority |
|---|---|---|
| Execution-capable debug protocol exposed on public interface | Full application control and data access at process privilege level | Critical |
| Unauthenticated production debug port exposed on broad management network | Foothold holders in that zone can attach or inspect processes | High |
| Broadly granted Kubernetes `port-forward` | Reachability to debug endpoints across numerous workloads | High |
| Staging debug port holding production data without access controls | Real data or credential leakage | High |
| Loopback listener on isolated dev workstation with test data and no tunnels | Narrower reachability | Lower, still managed |
| JIT-opened debug listener with narrow scope, auditing, and auto-closure | Risk bounded by process controls | Monitor |

Never rank by port number alone. Determine which process owns the listener, what the protocol permits, who can connect, and what privileges the process holds.

## 19. Debug access lifecycle management

Treat debug access as a time-bound exception rather than a default operating state.

| Phase | Required actions |
|---|---|
| Request | Document reason, incident/ticket, target, and required duration |
| Approval | Owner confirms environment, accessor, and capabilities |
| Provisioning | JIT identity, tunnel/bastion, and host/port scope |
| Activation | Enable listener briefly, bound to intended interface |
| Monitoring | Track sessions, targets, audits, and collected data |
| Closure | Stop listeners, tunnels, and debug agents |
| Revocation | Revoke tokens/keys/temporary roles and remove firewall exceptions |
| Verification | Confirm processes, sockets, port mappings, and policies return to desired state |

In production, separate requester and approver for high-impact access. Exceptions must carry automatic expirations or clear reminder/revocation enforcement.

## 20. Applied example: Node.js inspector in Kubernetes

A development team needs to debug a Node.js service in staging. The container launches with the inspector enabled on the common port 9229. Initially, the manifest creates a Service for easy workstation access, making the Service reachable across many pods in the cluster.

The team maps the surface:

| Component | Current state | Control |
|---|---|---|
| Node.js process | Inspector enabled via runtime argument | Enable only in temporary debug deployments |
| Pod network | Listener accepts connections on pod interface | Bind loopback if tool model allows |
| Service | Exposes debug port across namespace | Remove persistent Service; use controlled `port-forward` |
| Kubernetes RBAC | Developers hold broad `port-forward` rights | Restrict roles to staging namespace and workload |
| Access path | Developer machine via cluster credentials | Enforce MFA, JIT, and platform session auditing |
| Runtime identity | Service account reads broad secrets | Separate workload identity and narrow secret scope |
| Lifecycle | Debug deployment may be forgotten | TTL, cleanup jobs, and post-session checks |

The team spins up a dedicated debug deployment from the same artifact using synthetic staging data and enables the inspector for a bounded period. Operators receive JIT `port-forward` access to that exact pod under a tracked ticket and expiration. Afterward, the debug deployment is deleted, JIT rights are revoked, and the team verifies zero remaining debug listeners or Services.

They also verify the app's service account cannot read out-of-scope secrets and audit logs capture the session opener, target pod, and timestamps. Lessons learned are added to the inventory so future debugging follows the same workflow.

This example shows `port-forward` can help without publishing debug Services cluster-wide. However, `port-forward` permissions and pod identities remain parts of the security boundary requiring governance.

## 21. Tracking metrics

Useful metrics:

- Count of debug listeners by environment, runtime, and service.
- Percentage of listeners bound to loopback or local sockets per policy.
- Count of discovered debug ports lacking owners.
- Count and duration of active production listeners.
- Count of debug/JIT sessions by user, target, and incident.
- Count of unscheduled `port-forward` or tunnel sessions.
- Mean time from opening to closing debug listeners.
- Count of overdue firewall/security group/NetworkPolicy exceptions.
- Count of debug accesses lacking tickets or audits.
- Detections of debug flags in production artifacts.

Clearly define data sources and scope. A metric of "zero debug ports" is credible only if the inventory covers TCP listeners, local sockets, container mappings, tunnels, and runtime diagnostic endpoints.

## 22. Self-check list

Before considering debug ports managed, verify:

1. Have active runtimes, debuggers, agents, and diagnostic endpoints been identified?
2. Are listeners mapped to exact processes, hosts, containers, or pods?
3. Are bind addresses restricted to loopback/local sockets wherever appropriate?
4. Have IPv4, IPv6, private interfaces, and indirect access paths been reviewed?
5. Does debug access enforce authentication, authorization, and individual identities?
6. Are MFA/JIT, target scoping, and expirations enforced for sensitive environments?
7. Are SSH tunnels, reverse tunnels, bastions, and Kubernetes `port-forward` governed?
8. Do containers, Services, Ingresses, `hostPort`, and NetworkPolicies expose debug ports unexpectedly?
9. Do cloud security groups/firewalls have overly broad rules or overdue exceptions?
10. Do process identities hold least privilege without broad secret or host resource mounts?
11. Do heap/core dumps use dedicated encrypted storage, access controls, and retention?
12. Are debug flags disabled by default in production artifacts?
13. Do debug sessions enforce auditing, ticketing, and post-completion cleanup?
14. Are alerts configured for newly appearing listeners, tunnels, or debug agents?
15. Is evidence collected confirming listeners are closed and permissions revoked?

If any answer is missing, record the process, endpoint, bind address, access path, identity, capability, and owner needing verification. A useful debug-port inventory answers who can connect to which debugger, over which path, what they can do inside the process, and how the system restricts and revokes that access once diagnostic needs end.
