# Protecting Proxy and Load Balancer Admin Endpoints

## Learning Objectives

After this lesson, you will be able to:

1. Identify **admin endpoints, dashboards, management APIs, command sockets, metrics, and diagnostic interfaces** of proxies, reverse proxies, load balancers, ingress controllers, and gateways; distinguish them from the **user-facing path (data plane)**.
2. Explain why **password protection on an admin URL does not replace network isolation**, and why binding to `localhost` is insufficient in the presence of SSRF, port-forwarding, or a compromised co-hosted process.
3. Design a dedicated **management plane** architecture that permits only controlled administrative entry points via bastion, VPN/ZTNA, strong authentication, authorization, and auditing.
4. Build distinct policies for **read-only status, metrics, config introspection, runtime control, and configuration changes**, avoiding granting administrative privileges just for health/monitoring collection.
5. Assess risks from **Host/SNI misrouting, improper proxy header trust, IPv6/HTTP/3, cloud APIs, Kubernetes NodePort/port-forward, firewall bypass, and shared listeners**.
6. Write lab-scoped configuration patterns for **Nginx, HAProxy, and Envoy** and identify necessary adjustments for **Traefik, cloud load balancers, and Kubernetes ingress/gateways**.
7. Design telemetry, exposure detection, change management, incident response, and **positive/negative** test suites; practice access rules with an **offline Python model**.

## 1. What Is a Proxy Admin Endpoint?

Proxies and load balancers serve as choke points for many applications. Beyond the user-facing HTTP, TCP, or UDP serving ports, they also expose **operational and control** surfaces:

- **Web dashboard:** monitors connection counts, backend health, statistics, and sometimes modifies configuration.
- **Admin/API endpoint:** views or modifies runtime state, listeners, upstreams, routes, certificates, policies, and sessions.
- **Command/control socket:** Unix domain socket or TCP socket for control tasks, statistics, or state updates.
- **Metrics endpoint:** exporters, Prometheus scrape endpoints, counters, and histograms.
- **Health/liveness/readiness:** provides serving status for orchestration or load balancers.
- **Diagnostic/debug endpoint:** displays running configuration, cluster/upstream details, certificates, log levels, and connection state.
- **Cloud control-plane API:** modifies managed load balancer policies even when there is no dashboard page hosted directly on the LB appliance.
- **Ingress/controller admin endpoints:** control interfaces often residing in a different process, pod, service, or cluster from the public traffic listener.

These functional groups carry **different** privileges and sensitivity levels: an endpoint that only returns `healthy` can carry less risk than an API that modifies listeners or a socket authorized to disable backends.

**The problem of "Protecting proxy admin endpoints" is not just putting HTTP Basic Auth in front of `/admin`.** The goal is to prevent unauthorized actors from **viewing sensitive information, modifying configurations, manipulating traffic flows, or disrupting service** through any administrative path.

Within the `SECURITY_NETWORK_SECURITY` module, this content belongs to the **Proxies, Reverse Proxies, and Load Balancing** chapter, connecting to **segmentation, firewalls, VPN/ZTNA, network access control, TLS/PKI, IDS/IPS, DNS protection, and cloud network architecture**.

> **Principle:** Separate the **data plane** from the **management/control plane** using network and identity boundaries; expose only the necessary functions under proper permissions and time bounds, and always verify the configuration actually being enforced.

### 1.1. Examples of Administrative Surfaces

| Component | Surface Examples | Primary Risk | Protection Direction |
|---|---|---|---|
| **Nginx OSS** | `stub_status` if enabled; SSH, reload, and config files on host | Statistics leakage; configuration modification via host | Loopback/internal binding, host ACL, OS/CI permissions |
| **Nginx Plus** | API/dashboard depending on version and module | Status disclosure, operational changes if authorized | Dedicated management network, identity-aware access |
| **HAProxy** | Stats web page, stats Runtime API socket | Backend details; runtime operations depending on socket privilege level | Private/UDS bind, socket mode/level, external RBAC |
| **Envoy** | Admin interface, `/stats`, `/config_dump`, `/certs`, and control endpoints | Config leakage or runtime/process control | Loopback/UDS bind, non-public, broker/OS ACL |
| **Traefik** | Dashboard and management/internal API | Dynamic configuration/topology leakage, misrouting | Disable insecure exposure; secured router + auth |
| **Kubernetes ingress controller** | Admin/metrics/health ports, controller Service, Kubernetes API | Access to config/secrets/controller | Namespace/network policy, RBAC, control-plane auth |
| **Cloud load balancer** | Provider console/API, IAM, and audit events | Modifying listeners, target groups, certs, and ACLs | Least-privilege IAM, MFA/PAM, change audit |
| **Service mesh gateway** | Control xDS/admin socket, metrics, certificate state | Routing modification, topology and service identity disclosure | Workload identity, private control network, RBAC |

Specific paths/ports **depend on the product and version**; this table is an inventory of surfaces to audit, not a list of default ports across all products.

## 2. Data Plane, Management Plane, and Control Plane

### 2.1. Do Not Conflate the Flows

- **Data plane:** receives, routes, and forwards user traffic; for example, HTTPS from customers through the edge to web backends.
- **Management plane:** human operators and operational automation accessing dashboards, shells, config APIs, certificate stores, or monitors.
- **Control plane:** components distributing and deciding configurations/policies, service discovery, xDS, Kubernetes controllers, cloud APIs, etc.
- **Telemetry/observability plane:** metrics, logs, traces, health signals, and debug snapshots.

These planes may reside in the **same process or host**, but **must never be treated as sharing the same trust zone**.

### 2.2. Reference Separation Diagram

```mermaid
flowchart LR
    I["Internet clients"] --> E["Public listener :443\\nData plane"]
    E --> F["App policy / WAF"]
    F --> B["Approved backends"]

    A["Managed admin workstation"] --> Z["ZTNA / VPN + IdP MFA"]
    Z --> P["Bastion / PAM"]
    P --> M["Mgmt firewall / network policy"]
    M --> C["Proxy management service\\nPrivate listener or UDS"]
    O["Monitoring collector"] --> R["Restricted metrics endpoint"]
    R -. "Telemetry" .-> S["SIEM / monitoring"]
    C -. "Audit" .-> S
    E -. "Access/security logs" .-> S
    I -. "No direct access" .-> C
    I -. "No direct access" .-> R
```

The diagram represents a **logical architecture**; metrics do not strictly require a reverse connection back to the collector. What matters is that metrics read access has its own dedicated scope, admin operations are accepted only via an **authenticated control path**, and the data plane does not create a bypass path to the control plane.

### 2.3. Why Is an Admin Endpoint More Critical Than a Regular URL?

An admin endpoint can affect **multiple applications and tenants simultaneously**:

1. Viewing backend IPs, internal hostnames, certificate metadata, routes, listeners, and clusters.
2. Increasing log verbosity, altering health/drain states, or controlling the process.
3. Modifying backend configurations, redirects/routes, headers, WAF/firewall integrations, and mTLS policies.
4. Reading or leading to secret storage locations if diagnostics/config outputs are not properly filtered.
5. Disrupting service via restart/shutdown/drain or tampering with health state.
6. Distorting investigations by altering logs and traffic paths.

**Exposing a read-only endpoint can still carry security significance** if it reveals internal topology, software versions, tenant names, or configuration metadata. However, a simple `/healthz` endpoint should not automatically be assigned the exact same risk level as a control socket authorized to mutate runtime state.

## 3. Threat Modeling for Admin Endpoints

### 3.1. Threat Actors and Access Paths

Scenarios to account for:

- An Internet client accidentally or intentionally accesses a dashboard URL due to misconfiguration.
- A user on a guest/BYOD/IoT VLAN reaches the management subnet due to a missing firewall rule.
- A partner with VPN access restricted to app A has a network route reaching the admin listener.
- A workload compromised via SSRF or RCE calls `127.0.0.1` or a reachable management private IP.
- A developer or automation pipeline has overly broad permissions on Kubernetes or the cloud provider.
- A shared reverse proxy application inadvertently forwards `/admin` to a **control-plane endpoint**.
- A pod running with `hostNetwork` or a container sharing a network namespace breaks isolation assumptions.
- A new version configuration change creates a NodePort, Service, Ingress, or IPv6 listener exposing admin functionality.
- A cloud IAM credential is leaked, even though the LB opens zero admin ports to the Internet.
- A monitoring credential is leaked or an exporter grants access to control APIs beyond its intended purpose.

Always distinguish between **reachability**, **being authenticated**, **being authorized**, and **successfully executing the operation**.

### 3.2. STRIDE Analysis

| Category | Admin Endpoint Examples | Appropriate Controls |
|---|---|---|
| **Spoofing** | Impersonating admin/automation, cookie theft, self-asserted headers | Phishing-resistant MFA, mTLS/workload identity, IdP/PAM |
| **Tampering** | Altering routes, upstreams, TLS, ACLs, or drain status | Per-action authorization, signed/config-reviewed changes |
| **Repudiation** | Inability to determine who modified a backend | Named identity, audit trail, immutable/centralized logs |
| **Information disclosure** | Dumping config, stats, cert names, internal endpoints | Non-public exposure, restricted read scope, redaction, RBAC |
| **Denial of service** | Shutting down listeners, disabling backends, heavy debug load | Avoid exposing control verbs, approvals, rate limits, and HA |
| **Elevation of privilege** | Escalating from read-only user to mutate API via wrong role | Least privilege, separate tokens/endpoints, deny testing |

STRIDE categorization only helps **ask the right questions**; it does not replace inspecting product-specific configurations and actual packet paths.

### 3.3. Assets and Security Invariants

Assets requiring protection:

- Availability of frontend listeners and backend pools.
- Routing configurations, TLS certificates, rate-limit/WAF rules, and security controls.
- Admin credentials, private keys, cloud API tokens, and Kubernetes ServiceAccount tokens.
- Internal information: hostnames, IPs, cluster topology, routes, and service identities.
- Audit trails and the identity of individuals executing changes.
- Isolation between tenants, network zones, and application owners.

Sample security invariants:

1. **Internet/Guest/BYOD/IoT has no direct path** to admin/control interfaces.
2. **Only authenticated and approved admins** can modify routes/certs/backends; monitoring accounts cannot mutate state.
3. Every change carries a **ticket, owner, timestamp, scope, configuration revision, effectiveness evidence, and rollback plan**.
4. No path via **IPv6, default vhost, QUIC, alternate ingress, port-forward, or cloud control API** bypasses policy.
5. During failover/restore, the **same management isolation policy** remains intact.
6. Compromise of an application backend **does not implicitly permit manipulation of the proxy control plane**.

## 4. Inventorying Administrative Surfaces Before Securing Them

### 4.1. Information to Collect

| Category | Inventory Fields |
|---|---|
| **Service** | Proxy ID, product/version, owner, business criticality |
| **Listener** | IP address, IPv4/IPv6, port, protocol, Unix socket path, bind interface |
| **Routing** | FQDN/SNI/Host, Ingress/Service, load balancer/forwarder, firewall/VRF/VLAN |
| **Functionality** | Read-only stats, health, metrics, debug, config read, runtime mutate |
| **Identity** | Admin users/groups, service accounts, IdP, certificate identity |
| **Permissions** | RBAC scopes, API verbs, socket privilege level, OS ACL |
| **Secrets** | Token/credential references, key custody; **do not store raw secrets** |
| **Dependencies** | SSH/bastion, VPN/ZTNA, DNS, PKI, cloud IAM, Kubernetes API |
| **Telemetry** | Access logs, control audit, config revision, policy events |
| **Lifecycle** | Last reviewed, next review, change ticket, break-glass owner |
| **Testing** | Expected allowed sources, denied sources, results, and timestamps |
| **Deployment** | Site, region, node, container, namespace, HA/DR peer |

**A single product can have multiple admin surfaces**, such as an HTTP status page, a Unix control socket, and management via a cloud/Kubernetes API. Securing just one UI is not enough.

### 4.2. Authorized Inventory Methods

Prioritize:

- Reading configuration/deployment metadata **managed within authorized ownership**.
- Querying CMDB/IPAM/cloud asset inventories and official listener/Service/Ingress objects.
- Cross-checking firewall/flow and reverse proxy logs.
- Checking socket and process permissions under granted admin privileges.
- Verifying endpoints by probing the **exact identified IP/port in the lab**, without scanning third-party networks.

Configuration data reflects **intent**; testing from the network path reveals **actual reachability**. An admin port might bind only to a private IP yet still be exposed externally indirectly by a **load balancer/NAT/Ingress**.

### 4.3. Public DNS Is Not a Sufficient Indicator

Having no public DNS record for `admin.internal.example.test` **does not mean the endpoint is unreachable from the Internet**. Users can connect directly to the IP or send an arbitrary `Host` header to an exposed listener.

Conversely, an FQDN existing in DNS does not prove the admin API is actually routed. **DNS, listeners, routes, PEP policies, and testing** must be evaluated together.

## 5. Designing Network Boundaries for the Management Plane

### 5.1. Three Common Levels

| Level | Access Organization | Recommended Usage |
|---|---|---|
| **Local Unix socket / loopback** | Local processes only, operational tooling over controlled channels | Suitable for dangerous admin APIs, especially without built-in auth |
| **Private management interface/VRF** | Only from bastion/VPN/ZTNA/admin zone, firewall allowlist | Distributed systems requiring remote management and auditing |
| **Controlled Internet-facing admin gateway** | Identity-aware gateway, MFA, authorization, device posture, TLS | Only when strictly necessary; never expose raw admin APIs directly |

**The default choice should be non-public**, followed by designing a controlled access path for admins and automation.

### 5.2. Loopback Is Not an Absolute Wall

Binding `127.0.0.1` or `[::1]` reduces **remote network exposure**, but does not prevent:

- SSRF/RCE in a co-hosted service calling loopback.
- Containers/pods sharing a network namespace with the admin API.
- Local unprivileged processes if the endpoint lacks additional OS ACLs/authorization.
- Port-forwarding/reverse tunnels created by authorized users or malware.
- Internal sidecar/proxy routes inadvertently exposing a public endpoint.
- Misconfigurations creating a second listener on `0.0.0.0` or `::`.

Therefore, **process isolation, Unix socket permissions, container security contexts, least privilege, and port-forward access control** are required—not merely relying on the bind address.

### 5.3. Management VLAN/VRF and Firewalls

A single-site architecture might look like:

```text
Internet / Guest / IoT -----------------------X----> Mgmt API
Corporate users -----------------------------X----> Mgmt API
Managed admin endpoint -> VPN/ZTNA -> Bastion/PAM
                                      |
                               Mgmt firewall
                                      |
                              Proxy admin listener
                                      |
                             Local control socket
```

A dedicated VLAN/VRF helps **constrain routing**, but if routers leak routes or firewalls permit `any-any`, segmentation is still broken. Check **inter-VLAN routing, IPv6, VPN pools, SD-WAN, cloud peering, overlays, and NAT** as well.

### 5.4. Enforcement Points Must Sit Directly on the Traffic Path

If the admin API uses `172.20.0.10:9901`, an ACL on the public VIP `203.0.113.10:443` **is not enough** if internal clients or compromised workloads can connect directly to the admin IP.

Controls must be placed at:

1. **Listener binding**: do not open admin interfaces on unnecessary network interfaces.
2. **Host/network firewall**: deny all sources outside approved management entities.
3. **Overlay/cluster network policy**: allow only required service accounts/namespaces if a pod hosts a listener.
4. **Admin access gateway**: authenticate users and devices, and restrict resources/actions.
5. **Application/socket privileges**: enforce both read and mutate permissions when supported by the product.
6. **Cloud IAM/Kubernetes RBAC**: protect the ability to alter listeners, expose services, or retrieve secrets.

## 6. Administrative Authentication and Authorization

### 6.1. Clear Role Separation

| Role | Responsibilities | Sample Permissions |
|---|---|---|
| **Monitoring reader** | Scrape metrics, check health | Read limited metrics; no sensitive secrets/configs |
| **Support read-only** | Investigate backend health, request errors | View necessary dashboards/logs; no mutations |
| **Traffic operator** | Drain a backend, adjust weights per approved change | Limited runtime permissions, logged |
| **Configuration maintainer** | Modify routing/listeners/timeouts and roll out | Must pass review, validation, change control |
| **PKI/certificate operator** | Update certificates within scope | No implicit right to alter arbitrary backends |
| **Privileged administrator** | Handle special incidents and recovery | PAM/JIT, strong MFA, session logging |
| **Automation/service identity** | Execute predefined operational tasks | Dedicated credentials, narrow API scope, rotation |
| **Break-glass** | Recover when IdP/management gateway fails | Limited rights/duration, audited and post-reviewed |

**Read-only and mutate privileges must be separated by genuinely enforced permissions.** A seemingly read-only dashboard that has an unprotected path to call control APIs remains a dangerous administrative surface.

### 6.2. Identifying Admins

- **Individually named** accounts; never shared `admin/admin` logins or credentials pasted on wikis.
- **IdP/SSO and phishing-resistant MFA** where appropriate, especially for production management.
- Administrative devices must be **managed and compliant** per risk requirements.
- **PAM/JIT access** for privileged tasks with session time limits.
- VPN/ZTNA/bastion channels configured with per-target-resource RBAC.
- Service accounts use **mTLS/workload identity** or dedicated scoped tokens, never personal user accounts.
- Separate privileges for **viewing metrics**, **viewing configs**, **modifying runtime**, and **modifying secrets/certs**.
- Never use an IP allowlist **as proof of admin identity**; VPN pools or NAT gateways can be shared.

### 6.3. Basic Auth Can Be an Auxiliary Layer, Never the Sole Boundary

HTTP Basic Auth transmits credentials with every request (protected by TLS when used) and has limitations regarding rotation, MFA, logout, and granular authorization. For sensitive admin endpoints, **Basic Auth alone in front of a public URL is insufficient**.

If using Basic Auth for a dashboard in a **lab or private network**:

- Only serve over HTTPS/management network or a protected local tunnel.
- Store credentials in a secret manager with proper hashing/password policy.
- Do not share passwords across the whole team or commit them directly into Git.
- Add gateway identity/RBAC, rate limiting, and access logging when deployed.
- Verify that every API route/debug path is protected identically to the UI.
- Maintain a procedure to revoke sessions/credentials immediately upon suspected compromise.

### 6.4. mTLS Does Not Replace Authorization

mTLS can authenticate **client keys/certificates** at a reverse proxy/gateway or service mesh. However, if all automation shares a single certificate and the admin API grants full permissions, that still constitutes overly broad privilege.

Verify identities issued per **workload/device**, check EKU/chain and revocation status, and map that identity to **read-status or configuration-action permissions**. A valid certificate **does not prove a mutation request was approved**.

## 7. TLS, PKI, and Secrets in Admin Channels

### 7.1. Protecting the Management Channel

- Prefer **TLS with hostname validation** for network connections; optionally add mTLS.
- Manage certificate SANs, issuers, expiration, truststores, and rotation.
- Never disable certificate verification when connecting to management APIs or backends.
- For SSH/bastions, verify host keys and manage keys according to procedure.
- If using local UDS only, focus on **file ownership/mode, process privileges**, and host hardening; do not assume UDS automatically authenticates every caller.
- Cloud consoles/APIs require MFA, session controls, and accurate roles; TLS is only one layer.

### 7.2. Prevent Secrets from Appearing in Diagnostics

Some debug/config endpoints may contain:

- Backend hostnames, internal IPs/ports, headers, and TLS metadata.
- Routing rules, certificate paths, and client identity hints.
- Runtime flags, environment variables, and health states.
- Authorization headers or token-related data if logs/configs are poorly designed.
- Configuration payloads that the proxy itself fails to redact completely.

Even on authenticated APIs, **do not grant `config_dump` just because someone needs `/stats`**. Restrict data exposure, apply redaction where needed, and limit retention.

### 7.3. Administrative Credential Lifecycle

```text
Provision (identity + scope) -> Use (audited)
    -> Rotate/renew -> Review/expire
    -> Revoke -> Verify no active access
```

When personnel depart, an admin device is lost, or an automation token leaks, revoke credentials at the **IdP/PAM/API/secret store** and verify whether active sessions/port-forwards remain valid. Deleting a row from an inventory does not guarantee access is cut off.

## 8. Trusting HTTP Headers and Client IP Sources

### 8.1. `X-Forwarded-For` Is Not Self-Validating Evidence

An architecture might consist of:

```text
Client -> CDN/WAF -> Reverse proxy -> Admin access gateway -> API
```

If the backend grants access based on `X-Forwarded-For: 10.0.0.1` **supplied by an arbitrary client**, an attacker can claim an IP different from the true peer IP.

Proper design:

1. Define **trusted proxy hops** using managed addresses/channels.
2. At the **trust boundary**, remove/overwrite client-controlled headers before forwarding.
3. Configure real-client-IP parsing using the product's **trusted source list**.
4. Never use unverified `X-Forwarded-Host`, `Forwarded`, or `X-Forwarded-User` headers to grant admin roles.
5. If using **PROXY protocol**, accept it only from trusted upstreams and restrict network peers; PROXY protocol headers are not self-authenticating either.
6. Log both the **immediate peer** and the **verified client identity** for investigations.

**Use caution with IP allowlists behind proxies** because the observed peer IP may be the CDN/LB IP; without proper trust chain handling, a rule might inadvertently allow everyone arriving via the CDN.

### 8.2. SNI and Host Headers Are Not "Admin Keys"

A reverse proxy might select a TLS certificate by SNI and then route HTTP by `Host`/`:authority`. These two values can differ due to client/proxy behavior or legitimate HTTP/2 coalescing. Never use an unauthenticated name like `admin.internal` to automatically unlock privileges.

For admin endpoints:

- Never map a public **default virtual host** to an admin service.
- Never route `/admin` on a public listener solely because the path is hard to guess.
- Enforce explicit **allowed origins/hosts** and tenant bindings at ingress.
- With HTTP/2/3, maintain consistent routing/authority policies; return 421/reject when a connection is unauthorized to serve an origin.
- Admin auth must be **enforced independently of URL, SNI, or Host**.
- Test both **HTTP and HTTPS**, redirects, IPv4/IPv6, and any secondary listeners.

### 8.3. Do Not Confuse Proxy Admin with App Admin

For example, `https://customer.example.test/admin` may be the **application's management page**, not the admin API controlling Nginx/Envoy. Both must be protected according to risk, yet they have different ownership and permission scopes. Avoid sharing paths in ways that allow application requests to accidentally reach proxy sockets/APIs.

## 9. Unix Sockets, OS Permissions, and Container Isolation

### 9.1. Unix Domain Sockets (UDS)

Attaching an admin API to a UDS avoids opening a TCP listener. For example, `/run/proxy/admin.sock` (not necessarily the default path across all products).

Controls:

- Parent directories grant traversal permissions only to accounts/groups that strictly need them.
- Socket ownership/mode aligned with approved operations groups.
- Proxy serving processes run with **least privilege**, avoiding unnecessary root execution.
- Never mount the admin socket into application containers, sidecars, or unrelated pods.
- Never expose a UDS over a public HTTP proxy or overly permissive Kubernetes port-forward rights.
- Separate **read-only** sockets from runtime-control sockets when supported by the product.
- Verify permissions from the **actual process/container namespace**, not just by running `ls -l` on the host.

**If a co-hosted workload can read/write the socket**, the UDS becomes a privilege escalation path even when zero TCP ports are exposed.

### 9.2. TCP Admin Listeners

When a TCP admin listener is mandatory:

- Bind to an appropriate management/private address or loopback.
- Avoid `0.0.0.0` or `::` for admin listeners without a formally reviewed requirement and layered defenses.
- Enforce host firewalls/network policies and an authenticated gateway.
- Check platform-specific **IPv6 dual-stack socket semantics** to avoid filtering IPv4 only.
- Never place an admin port on a default Kubernetes Service/Ingress/LoadBalancer.
- Check whether the container runtime publishes ports to the host/NodePort.
- Maintain audits of all connections/control calls and alert on configuration changes.

### 9.3. Additional Risks When Running in Containers/Pods

- Containers in the same **pod network namespace** can typically connect to each other's loopback addresses.
- `hostNetwork` weakens isolation assumptions between pod and host.
- `privileged` mode, mounted Docker sockets/container runtimes, or overly broad secret volumes expose paths to the control plane.
- Kubernetes NetworkPolicy has CNI-dependent limitations and does not natively govern **intra-pod loopback**.
- Port-forwarding is an operation governed via Kubernetes API/identity; a non-public Service does not automatically mean nobody can reach it.
- Sidecars/ingress controllers can route traffic to internal pod ports despite the absence of a dedicated admin Service if misconfigured.

**Always analyze attack paths starting from a compromised workload** and test with authorized privileges in a lab, rather than assuming "private ports are safe."

## 10. Nginx Example: Internal Status Without Exposing Management Paths

### 10.1. Distinguishing Nginx OSS from Other Products

Nginx Open Source includes the `stub_status` module (when built/supported), typically providing connection statistics. **`stub_status` is not a full admin API capable of modifying runtime state**. Nginx Plus offers an API/dashboard depending on version requiring separate policies; Nginx OSS configuration changes usually rely on the filesystem/process and deployment pipelines.

### 10.2. Lab Configuration Binding Only to Loopback

```nginx
# Illustrative for a lab environment and an Nginx version with stub_status.
# Place inside the http { ... } block of the appropriate configuration.
server {
    listen 127.0.0.1:8081;
    listen [::1]:8081;
    server_name localhost;

    # Expose only the required read-only endpoint locally.
    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        allow ::1;
        deny all;
        access_log off;
    }

    # Other URLs are not served by this listener.
    location / {
        return 404;
    }
}
```

Key takeaways:

1. `listen 127.0.0.1` and `listen [::1]` permit TCP loopback only under this configuration.
2. `location = /nginx_status` uses an exact path match and does not implicitly open `/nginx_status/admin`.
3. `allow/deny` is a secondary layer; **it does not replace listener isolation**.
4. `access_log off` is an example choice to reduce log noise for local status reads; if access auditing or abuse monitoring is required, **appropriate logging must be enabled at a managed layer**.
5. Read-only status still requires checking SSRF, local privileges, and container namespaces.
6. Never copy this snippet onto a public `listen 443` server block assuming `allow 127.0.0.1` covers all proxy-chain scenarios.

### 10.3. Changes That Commonly Leak Status

- Adding `proxy_pass http://127.0.0.1:8081` on a public location due to a routing mistake.
- Switching the bind to `0.0.0.0:8081` to "make Prometheus scraping easier."
- Publishing container `-p 8081:8081` to the host without restrictions.
- Creating a Kubernetes Service `type: LoadBalancer` or Ingress for `/nginx_status`.
- Trusting client-supplied `X-Forwarded-For` to bypass the allowlist.
- Testing success from localhost without verifying that denied sources fail.

**Need remote monitoring?** Use a narrowly scoped exporter/collector over a private network with clear policy, rather than exposing the status endpoint to the Internet.

## 11. HAProxy Example: Separating HTTP Stats from the Runtime API Socket

### 11.1. Stats Page and Runtime Privileges

HAProxy provides statistics features and a **Runtime API** over a socket, supporting privilege levels such as `user`, `operator`, and `admin` depending on commands and deployment. Granting higher socket privileges than required can allow backend manipulation or sensitive operations.

A status-only dashboard is **different from** a socket capable of altering server states and runtime values. Keep these requirements strictly separated.

### 11.2. Lab Read-Only Example

```haproxy
# LAB HAProxy configuration SNIPPET - integrate into a real config and
# validate syntax/version; do not apply verbatim to production.
global
    # Read-only UDS status with restricted permissions.
    stats socket /run/haproxy/stats-readonly.sock mode 660 level user

listen stats_local
    bind 127.0.0.1:8404
    mode http
    stats enable
    stats uri /stats
    stats hide-version
    stats refresh 10s
    # Intentionally DO NOT enable stats admin.
```

Ensure:

- `/run/haproxy` and the socket have proper **owner/group and OS permissions**; `mode 660` does not itself restrict which group members have access.
- The loopback stats listener cannot be accidentally forwarded by a public proxy.
- If a remote metrics collector is needed on another host, use a **management network or isolated exporter**, never change the bind directly to a wildcard.
- Read-only operational accounts cannot access any **separate admin socket** on the same host.
- Verify whether default configs enable additional stats pages/listeners.
- Do not treat `stats hide-version` as a security boundary; it merely reduces minor displayed metadata.

### 11.3. When Runtime Operations Are Necessary

An operator may need a runbook operation such as **draining a backend** for maintenance. Best practices:

1. Use an individual identity, PAM/JIT, and change approval.
2. Access the socket/Runtime API through a hardened bastion or automation controller.
3. Grant the exact privilege level needed for the task; never use `admin` for monitoring.
4. Record **who, reason, backend, before/after state, timestamp, outcome, and rollback**.
5. Verify the change on the actual data plane (confirming drain/routing updated).
6. Never place runtime control sockets on volumes mountable by untrusted applications.

## 12. Envoy Example: The Admin Interface Is an Especially Sensitive Surface

### 12.1. Notable Paths

Depending on version and configuration, Envoy's admin interface may expose:

- `/stats` and metrics data.
- `/clusters`, `/listeners`, and `/server_info`.
- `/config_dump` and `/certs` for diagnostics.
- `/logging` or endpoints manipulating log levels.
- Control endpoints such as `/drain_listeners`, `/healthcheck/fail`, `/quitquitquit`, and `/runtime_modify`.

This list is **solely for identifying privilege scope and protection priorities**, not instructions for invoking proxy mutation commands. Specific endpoints and HTTP methods vary across releases; consult the running Envoy version's documentation.

### 12.2. Network Configuration Pattern

```yaml
# Illustrative configuration snippet; adapt to Envoy version and logging setup.
admin:
  access_log_path: /var/log/envoy/admin-access.log
  address:
    socket_address:
      address: 127.0.0.1
      port_value: 9901
```

The goal is **not binding admin to public networks**. Additionally:

- Configure proper log directory permissions and rotation.
- Do not expose the admin port via Service/NodePort/Ingress/sidecar routes.
- Enforce local/sidecar/container permissions; where supported by the product/deployment, consider UDS with ACLs.
- Serve metrics via a dedicated exporter or narrower endpoint rather than handing the full admin API to monitoring.
- Evaluate SSRF exposure from workloads in the same namespace/host.
- Across multiple Envoy replicas, verify that **every replica** keeps the admin interface private, not just one node.

### 12.3. Why Not Protect with a "Secret Path"?

An attacker who discovers the admin URL can probe other diagnostic or control endpoints if routing is open. **Renaming `/stats` to a hard-to-guess string does not replace authorization**. The true risk lies in **reachability and endpoint capabilities**.

If a frontend exposes a public diagnostics page, generate only a **filtered dataset** rather than reverse-proxying all requests to the admin listener.

## 13. Traefik and Dashboard/API: Insecure Exposure Is a Primary Control Point

In Traefik, the dashboard/API can be accessed via an internal Traefik service and configured routers/middlewares. Some deployment patterns support an **`api.insecure`** option that exposes the interface for development convenience.

In production:

1. **Do not enable public insecure dashboard/API** as a routine management method.
2. If using the dashboard/API, route it **through a dedicated management entrypoint**, never the default public frontend.
3. Enforce TLS, IdP/gateway auth, RBAC where available, MFA/managed devices, and private network firewalls.
4. Apply policies to **all dashboard and API paths**, not just the HTML page; a data-rendering dashboard calls backend APIs.
5. Never rely on **name-based Host rules** as the sole access control; HTTP Host is client-supplied and is not an identity.
6. Never use `BasicAuth` middleware as the single defense layer for sensitive mutation endpoints on the Internet.
7. Audit `api@internal`, IngressRoutes, router priorities, entrypoints, and TCP/UDP/IPv6 listeners per product version.
8. Separate observability permissions from configuration-change permissions via GitOps/cloud/CI pipelines whenever possible.

**Vendor-specific configurations must be verified against the deployed Traefik release**; this lesson focuses on trust boundary design and verification rather than providing a config file assumed to work across every version.

## 14. Health Checks, Metrics, and Debug: Protection Levels Are Not Identical

### 14.1. Classification by Privilege and Data

| Endpoint Type | Example Content | Risk | Typical Protection |
|---|---|---|---|
| **Liveness** | Is the process alive? | Lower if returning boolean/minimal status | Internal probes; no public exposure needed |
| **Readiness** | Is the instance ready for traffic? | Can disclose topology/operational state | Orchestrator/monitoring-only |
| **Minimal health** | `OK` or status code | Minimal info, though still abusable | Rate limit, service scope, separate path |
| **Metrics** | Counters, labels, backend names, client stats | Can leak internals, tenants, traffic patterns | Private collector, read-only, label hygiene |
| **Detailed stats** | Pool membership, IPs, failure reasons | Exposes topology or capacity | Authenticated support role |
| **Config dump** | Listener/cluster/cert metadata and options | Highly sensitive; potential secret leakage | Never public; JIT admin and redaction |
| **Runtime mutation** | Backend edits, drain, config flags, shutdown | Service outage / tampering | Elevated privilege, audit/change control |
| **Debug/profiling** | Heap/profile/stack or runtime info | Data leak, DoS, performance overhead | Local/time-limited, approval required |

Not every automated probe can perform user login or mTLS: kubelets or load balancers often require automated checks. **Health probe exceptions** should be scoped to **infrastructure sources, read-only endpoints, minimal payloads, and defined network paths**, rather than opening the entire management listener.

### 14.2. Metrics Are Commonly Over-Exposed

Metrics can reveal:

- Backend names and IP addresses in internal zones.
- Tenant labels, request volumes, error spikes, and throughput.
- Software versions, config revisions, and certificate expiration.
- Route names, method/path classes, and deployment environments.

Manage label cardinality and sensitive data; never put tokens, customer IDs, or full URLs containing secrets into metrics. For scrape endpoints, use a **monitoring identity and private endpoint**, and avoid granting mutation rights just because an exporter needs stats.

### 14.3. Readiness Is Not an Auth Gateway

An orchestration platform may probe `/ready` without user authentication, yet **the readiness path must never become a proxy into `/admin`**. Separate listeners/routes and verify handlers do not share permissions with control APIs.

**Verify health probes still work** after locking down admin access; inadvertently blocking liveness/readiness can trigger mass restarts or backend eviction.

## 15. Kubernetes, Ingress Controllers, and Paths to Admin Ports

### 15.1. Objects to Distinguish

In Kubernetes, control paths can exist across:

- **Pod/container port**: Envoy/HAProxy/Traefik/Nginx metrics or admin server listening inside the pod network namespace.
- **Service ClusterIP**: exposes an internal port to other pods in the cluster.
- **Service NodePort/LoadBalancer**: can expose ports outside the cluster depending on infrastructure and firewalls.
- **Ingress/Gateway API route**: routes HTTP/TLS services to clients through the gateway.
- **Kubernetes Control API**: lets authorized principals modify Deployments, Services, Secrets, ConfigMaps, Ingresses, and policies.
- **Port-forward/exec**: permissions traversing the API server to interact with pods; this is a **distinct** access path from Internet-facing ingress.
- **Service mesh/xDS controller**: distributes routing/policy down to proxy sidecars or gateways.

**Never assume "port is not exposed via Ingress" means "only admins can use it."** Pods in the same namespace, other workloads, or principals with port-forward rights may still reach it.

### 15.2. Example Architectural Flaw

```text
Deployment:
  container:
    443  = public HTTPS data plane
    9901 = Envoy admin

Service:
  ports:
    - 443  -> 443
    - 9901 -> 9901

Ingress:
  public hostname -> Service:443

Questions to ask:
- Can other workloads reach Service:9901?
- Is port 9901 exposed via NodePort/LoadBalancer anywhere?
- Are user port-forward/exec permissions restricted?
- Is admin still bound on localhost and other interfaces?
```

Even though the Ingress points only to 443, an internal Service on 9901 can still expose the control surface to many pods if **network policies do not restrict it**.

### 15.3. Protection Layers Inside the Cluster

1. **Do not declare admin ports in public Services/Ingresses**, absent a thoroughly vetted management design.
2. Bind admin to loopback or UDS where architecture allows; consider the realities of the **pod network namespace**.
3. Separate controller/admin workloads into appropriate **namespaces/security zones**, without expecting a namespace alone to act as a firewall.
4. Configure supporting **Kubernetes NetworkPolicy/CNI policies** with default deny, allowing only genuinely needed monitoring/controller sources.
5. Restrict Kubernetes **RBAC** for modifying Deployments/Services/Ingresses, reading Secrets, `pods/exec`, and `pods/portforward`.
6. Minimize **ServiceAccount token** privileges and workload identities; avoid mounting unnecessary tokens.
7. Never run proxy/containers with `privileged` or `hostNetwork` without formal approval.
8. Isolate secrets holding admin tokens/TLS keys from application containers and exporters that do not need them.
9. Manage via **GitOps/CI** with review/audit; do not directly edit production config outside change control.
10. Monitor network policies and config drift after upgrading Helm charts/CRDs/controllers.

**NetworkPolicy is not sufficient for all traffic** (such as intra-pod loopback or improperly enforced CNI implementations). Test from **authorized lab vantage points** to confirm actual enforcement.

## 16. Admin Endpoints in Cloud and Managed Load Balancers

### 16.1. Not Every Cloud LB Has an Admin URL

For managed load balancers, the control plane may be the **cloud API/console** instead of an appliance socket. Even when the customer-facing HTTPS listener is secure, an identity with overly broad cloud API permissions can:

- Alter listeners, TLS certificates, or default actions.
- Redirect target groups or backends to different infrastructure.
- Modify firewalls/security groups/network ACLs or private endpoints.
- Remove health checks or alter routing, WAF, or security policies.
- Read topology, logging, or sensitive configuration details.
- Create new access keys/service principals if IAM allows.

Therefore, protection scope encompasses **cloud identity/control planes**, not merely inbound firewalls to the proxy process.

### 16.2. Cloud API and Console Controls

| Control | Purpose |
|---|---|
| **IAM least privilege** | Permit only read-only monitoring, change approvers, or resource-scoped automation |
| **MFA/SSO and conditional access** | Verify admins, devices, and risk context |
| **PAM/JIT** | Time-bound privileges to modify LBs/certs/routes |
| **IaC/GitOps + review** | Prevent config drift and ensure auditable rollbacks |
| **Private connectivity where available** | Restrict API/management call paths per architectural requirements |
| **Change/audit logs** | Track who changed listeners, targets, certs, and security groups |
| **Key/service account rotation** | Limit lifetime of administrative credentials |
| **Guardrails/policy-as-code** | Detect or reject unintended public exposures |
| **Cross-account/tenant review** | Ensure principals in external accounts do not hold excessive rights |

**Do not assume "cloud-managed" means the provider handles your organization's authorization.** The organization remains responsible for IAM, secrets, network paths, configuration, and auditing.

### 16.3. HA and DR Failure Modes

- Standby LB holds a **different admin policy** than the active node.
- DR site retains API keys or passwords already revoked at the primary site.
- A node restored from backup re-opens a wildcard admin listener.
- IaC re-applies an older template containing `api.insecure=true` or a public stats endpoint.
- Emergency routing updates during an outage inadvertently bypass WAF/ZTNA.
- Monitoring checks only the primary region, missing an admin listener in a secondary region.

Acceptance testing must inspect **all nodes, sites, regions, standbys, and fallback management paths**, not solely the traffic-serving frontend.

## 17. Bypass Paths to Verify

### 17.1. Default Vhost, SNI, and HTTP Routing

Suppose a proxy defines:

```text
public.example.test -> public app
admin.internal.test -> admin UI
Default listener  :443
```

If the default vhost or wildcard host routes to admin, **withholding public DNS for `admin.internal.test`** does not protect the endpoint. SNI is metadata inside the TLS ClientHello, while HTTP `Host`/`:authority` is client-supplied; neither proves the user is entitled to admin access.

When protecting an admin UI through ingress:

- Route exclusively via a dedicated **management entrypoint** wherever possible.
- Never allow a public default route to reach admin.
- Protect **both UI and API/action endpoints** under the same policy.
- Constrain Host/authority, without treating it as authorization.
- Test HTTP/1.1, HTTP/2, and HTTP/3/QUIC where supported.
- Prevent path rewrites, redirects, or upstream fallbacks from landing on the wrong admin listener.
- For HTTP/2 connection coalescing, evaluate permitted origins rather than inappropriately forcing SNI to always equal authority.
- Consider ECH concealing inner SNI: a TCP middlebox cannot always classify origins based on cleartext SNI alone.

### 17.2. IPv4, IPv6, NAT, and Overlays

Blocking `127.0.0.1` from public access does not mean you have controlled:

- `::1` and host global/ULA IPv6 addresses.
- Docker/Kubernetes published ports and host firewalls.
- Public LB/NAT mappings pointing to private management IPs.
- Remote-user VPN pools routed into the MGMT VLAN more broadly than intended.
- Cloud VPC peering, private links, transit gateways, and service meshes.
- Jump hosts allowing arbitrary user TCP forwarding to admin ports.
- Unix sockets mounted into potentially compromisable containers/sidecars.

Map **every possible path from source zones to admin endpoints**, then verify against PEP logs and authorized test sessions.

### 17.3. SSRF and Request Proxying to Admin

**Server-Side Request Forgery (SSRF)** can cause a server to issue requests toward addresses a client cannot reach directly. For example, an application accepting user URLs to **fetch arbitrary URLs**; if hosted on the same node/pod or routed to the admin API, it can serve as a bypass vector.

Mitigations:

1. Keep admin APIs off networks reachable by untrusted Internet-facing workloads.
2. Enforce UDS permissions, process isolation, and container policies.
3. For URL-fetching features, apply a **destination allowlist**, contextually block loopback/private/link-local/metadata endpoints, re-validate after redirects, and handle DNS/IP resolution carefully.
4. Prohibit public proxies/URL fetchers from issuing arbitrary HTTP methods internally.
5. Restrict workload service account permissions and block outbound egress toward the management plane.
6. Monitor anomalous connections from app workloads toward admin interfaces.
7. Never consider SSRF solved merely by blocking RFC1918 ranges—account for IPv6, DNS rebinding, overlays, UDS/metadata, and platform-specific paths.

**This is defensive guidance**, not a directive to craft SSRF payloads or perform penetration testing on out-of-scope systems.

## 18. Runtime Mutation and Configuration Changes: Separate Controls

### 18.1. Privilege Classification by Impact

| Operation Group | Impact | Recommended Privilege |
|---|---|---|
| Basic liveness read | Provides simple status | Narrowly scoped probe identity |
| Read counters/metrics | Discloses partial operational details | Monitoring-only |
| Read config dump/certs | Discloses topology, identities, sensitive metadata | Support/JIT or forensic role |
| Change logging verbosity | May increase load and leak extra details | Audited/time-bound operator |
| Adjust weight/disable/drain backend | Affects traffic routing/availability | Change-approved operator |
| Reload/restart/terminate process | Can disrupt multiple services | Privileged operator/automation with HA |
| Change listener/certificate/route | Can expose apps or misdirect traffic | Reviewed configuration pipeline |
| Change identity/rules/WAF | Can introduce a security bypass | Dedicated security change approval |

Some products lack granular per-API-verb RBAC. In such cases, **do not grant direct access** to read-only roles; use an isolated exporter/filtering API/gateway or an automation broker exposing only the approved action set.

### 18.2. Runtime Operations Require Both "Intent and Verification"

Suppose an operator wants to drain a backend prior to maintenance:

```text
Change ticket -> Authorized operator -> Approved action broker
       -> Proxy runtime control -> Data-plane state readback
       -> Connection/application health check -> Audit/rollback
```

Do not merely record "command accepted." Verify:

- Is the backend genuinely draining or disabled?
- Are existing connections/sessions handled as expected?
- Is new traffic shifting according to the load-balancing policy?
- Are 502/503/timeout errors rising or capacity dropping?
- Could control-plane config sync/redeploy overwrite the runtime action?
- Can it be rolled back safely to the exact prior version?

**Never run admin mutation commands directly in educational examples.** Real operations require approved changes and product-specific safety controls.

## 19. Immutable Configuration, CI/CD, and Preventing Config Drift

### 19.1. Why Avoid "Quick Manual Fixes"?

If an admin API allows runtime edits while the configuration repository keeps the old state, the next restart or rollout can:

- Lose hotfixes because IaC re-applies the older state.
- Re-open listeners or dashboards that had been locked down.
- Alter target groups or drop route/mTLS policies.
- Create divergence between active and standby nodes.
- Make it hard for the SOC to attribute responsibility for changes.

### 19.2. Safe Change Workflow

1. Identify **business owner, traffic impact, and admin-control impact** of the change.
2. Author the config/proposal in version control with code review.
3. Run **static validation**: syntax, policy-as-code, secret scanning, and checks for exposed admin listeners.
4. Simulate/lab test **allow + deny**, HTTP/TLS, HA, and IPv4/IPv6.
5. Deploy to staging and canary with ready rollback conditions.
6. Roll out incrementally across nodes while maintaining health/capacity.
7. Compare **desired state vs. observed state** across both data and admin planes.
8. Record audit details, change ticket, policy version, certificates, and owner.
9. Monitor post-deploy: TLS handshakes, 4xx/5xx, latency, health, and admin access attempts.
10. Revoke temporary JIT grants/firewall openings and close the ticket once evidence is complete.

### 19.3. Illustrative Policy-as-Code Example

```yaml
# PSEUDOCODE; not an executable firewall policy.
policy_id: proxy-admin-protection-v1
invariants:
  public_admin_listeners: 0
  unknown_admin_ingress_routes: 0
  admin_sockets_mounted_to_app_workloads: 0
  management_ipv6_coverage: true
  runtime_mutation_requires_jit: true
  admin_tls_server_verification: required

allow:
  - source_identity: managed-admin
    via: approved-bastion
    destination: proxy-admin
    action: read-status
    require: [mfa, device-compliance]
  - source_identity: approved-ops
    via: approved-bastion
    destination: proxy-admin
    action: runtime-change
    require: [mfa, jit-grant, change-ticket]
  - source_identity: monitoring-agent
    destination: metrics-only
    action: read-metrics
    require: [workload-identity]

default: deny
```

**No firewall natively understands fields like `mfa` or `jit-grant` from this YAML alone.** IdP/PAM/PEP integration and enforcement evidence are required. This expresses **security intent**, not a substitute for product-specific configuration.

## 20. Logging, Auditing, and Anomaly Detection

### 20.1. What Should Be Logged?

| Source | Useful Evidence | Notes |
|---|---|---|
| Bastion/ZTNA/PAM | User/device, MFA, session ID, JIT grant, destination | Never log raw passwords/tokens |
| Admin access gateway | Request path/method, authenticated identity, decision, policy version | Every UI and API route must be covered |
| Proxy admin API/socket | Action type, target backend/listener, result, caller identity if available | Local sockets may not record named users automatically; use a broker |
| Proxy config pipeline | Commit/revision, reviewer, approval, deploy timestamp | Link revisions to live instances |
| OS/container audit | Process identity, socket access, secret mounts, service restarts | Restrict sensitive payloads |
| Kubernetes audit | RBAC principal, port-forward, exec, Service/Ingress/Secret edits | Do not assume an API call already changed the data plane |
| Cloud audit | IAM principal, LB listener/cert/target/policy changes | Check cross-account roles too |
| Firewall/flow | Source/dest zone/IP/port, allow/deny, timestamp | Cover NAT/VPN mappings and IPv6 fully |
| TLS/PKI | Admin certificate/issuer, handshake errors, cert rotation | Never log private keys |
| SIEM/NDR | Correlation between public requests and control-plane reachability | Avoid inferring identity from single NAT IPs |

### 20.2. High-Priority Alerts

- Admin endpoint opens a **listener on a public interface** or gains an unexpected Internet route.
- Changes to `api.insecure`, `stats admin`, runtime privileges, or default listeners outside change windows.
- Under-privileged accounts attempting **mutation operations**.
- Admin logins outside a JIT window or from unmanaged devices.
- Sudden request spikes targeting `/config_dump` or sensitive diagnostic paths.
- A public backend application unexpectedly connecting to loopback/admin subnets.
- Kubernetes port-forward/exec or cloud API control calls from unfamiliar principals.
- Runtime configuration diverging from IaC desired state or unapproved revisions.
- Admin endpoint remaining reachable after firewall/quarantine enforcement.
- HA/DR nodes exposing an uninventoried admin listener.
- **Log drop-offs** from access gateways/socket brokers/cloud audits while systems remain active.

Do not immediately label every unusual admin request malicious. Legitimate security scanners or engineers handling emergency changes can trigger signals too; apply audit logs, change context, and triage.

### 20.3. Sample SIEM Alert

```json
{
  "alert_id": "proxy-admin-exposure-lab-021",
  "event_type": "proxy.admin_path_exposure_suspected",
  "observed_at": "2026-11-28T10:00:00Z",
  "proxy_id": "edge-proxy-lab-01",
  "endpoint_class": "management_api",
  "listener": "198.51.100.10:9901",
  "source_zone": "guest",
  "reported_reachability": "unexpected",
  "evidence_sources": ["config-inventory", "firewall-flow"],
  "policy_id": "proxy-admin-protection-v1",
  "risk_priority": "high",
  "identity_confidence": "unattributed-network-path",
  "action_taken": "investigation_only",
  "owner": "network-platform",
  "next_step": "verify listener and PEP path before applying scoped containment"
}
```

The `198.51.100.0/24` range is reserved for **documentation**, not an actual live proxy IP. Alerts should distinguish between "config appears exposed," "network reachability confirmed," and "admin authorization bypass confirmed."

## 21. Runbook When an Admin Endpoint Exposure Is Detected

### Phase A — Confirm Without Causing Changes

1. Record proxy ID, product/version, owner, listener **IP:port/UDS**, FQDN, routes, and UTC timestamp.
2. Gather configuration, cloud/Kubernetes inventories, and firewall/flow logs without invoking mutation endpoints.
3. Determine which sources can reach it: Internet, guest, internal user, BYOD, VPN, workloads, monitoring.
4. Classify whether the endpoint is **health, metrics, read-only, config dump, or runtime mutation**.
5. Inspect **public LB/NAT/Ingress/IPv6/QUIC/port-forward/overlay** paths and default virtual hosts.
6. Review admin/gateway logs to check for unauthorized access, sensitive data returned, or runtime changes.
7. Separate **confirmed exposure** from **confirmed compromise**; do not conflate the two.

### Phase B — Controlled Risk Reduction

8. For an exposed endpoint, prioritize blocking **unauthorized paths** at the proper layer (listener/network policy/firewall/Ingress) without breaking the data plane.
9. If credential/token leakage occurred, revoke/rotate per policy and inspect active sessions/port-forwards.
10. If config tampering is suspected, compare against the approved version and execute a controlled change/restore.
11. If runtime commands impacted backends, coordinate with the incident commander and operations to balance security and availability.
12. For products lacking built-in auth, **never merely "enable Basic Auth on a public gateway" and consider it resolved** if direct paths to admin still exist.
13. Preserve audit/change logs and avoid actions that destroy evidence.
14. Verify proxy and backend health after changes to prevent widespread outages.

### Phase C — Verify Recovery

15. Test **allowed paths**: authorized admins/bastion can still perform legitimate functions.
16. Test **denied paths**: guest/public/regular VPN/user workloads cannot reach or lack permission.
17. Test **read-only monitors**: metrics scraping still works within scope without mutation access.
18. Re-examine **IPv4/IPv6, cloud control APIs, K8s RBAC, socket mounts, and HA/DR**.
19. Reconcile desired vs. observed config, audit principals, and policy versions.
20. Close the incident only with proof that no policy-violating exposure remains and service is stable.
21. Update templates/IaC, CI checks, ownership, and alerts to prevent recurrence.

**Never purge logs or mass-restart proxies solely to make an admin page vanish** before assessing operational impact; coordinate through change/incident processes with a recovery plan.

## 22. Offline Lab: Modeling Access Decisions

This lab uses **entirely simulated** data—it opens no sockets, sends no HTTP requests to live admin APIs, and modifies no proxies.

### 22.1. Policy Model

Assume:

```text
Access sources:
  public_client      -> INTERNET
  employee           -> CORP
  monitoring_agent   -> MONITORING
  managed_admin      -> BASTION
  operator           -> BASTION
  compromised_app    -> APP_WORKLOAD

Resources:
  public_app
  health_minimal
  metrics_read
  proxy_admin_status
  proxy_admin_mutate

Conditions:
  Admin read: managed device + MFA + via bastion.
  Admin mutate: conditions above + JIT grant + ticket.
  Monitor: workload identity, metrics_read only.
  Public app: public clients via data plane.
  Unknown/other: deny.
```

Note: `managed_admin` is a simulated role label. In production, **never trust client-supplied roles**; the PEP retrieves identity assertions from a trusted IdP/bastion/PAM or workload PKI.

### 22.2. Illustrative Python

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Request:
    identity: str
    zone: str
    resource: str
    action: str
    device_managed: bool = False
    mfa: bool = False
    jit_grant: bool = False
    change_ticket: bool = False
    workload_attested: bool = False

def policy(req):
    # Lab illustration: identity/zone fields are assumed to be verified
    # at the PEP, not arbitrarily claimed by the client.
    if req.resource == "public_app" and req.action == "read":
        return "ALLOW_DATA_PLANE"

    if req.resource == "metrics_read":
        if (req.zone == "MONITORING"
                and req.identity == "monitoring_agent"
                and req.workload_attested
                and req.action == "read"):
            return "ALLOW_METRICS"
        return "DENY"

    if req.resource.startswith("proxy_admin_"):
        trusted_admin_path = (
            req.zone == "BASTION"
            and req.identity in {"managed_admin", "operator"}
            and req.device_managed
            and req.mfa
        )
        if not trusted_admin_path:
            return "DENY"

        if req.resource == "proxy_admin_status" and req.action == "read":
            return "ALLOW_ADMIN_READ"

        if (req.resource == "proxy_admin_mutate"
                and req.identity == "operator"
                and req.action == "change"
                and req.jit_grant
                and req.change_ticket):
            return "ALLOW_ADMIN_CHANGE"

    return "DENY"

cases = [
    (Request("public_client", "INTERNET", "public_app", "read"),
     "ALLOW_DATA_PLANE"),
    (Request("public_client", "INTERNET", "proxy_admin_status", "read"),
     "DENY"),
    (Request("employee", "CORP", "proxy_admin_status", "read"),
     "DENY"),
    (Request("monitoring_agent", "MONITORING", "metrics_read", "read",
             workload_attested=True), "ALLOW_METRICS"),
    (Request("monitoring_agent", "MONITORING", "proxy_admin_mutate",
             "change", workload_attested=True), "DENY"),
    (Request("managed_admin", "BASTION", "proxy_admin_status", "read",
             device_managed=True, mfa=True), "ALLOW_ADMIN_READ"),
    (Request("managed_admin", "BASTION", "proxy_admin_mutate", "change",
             device_managed=True, mfa=True), "DENY"),
    (Request("operator", "BASTION", "proxy_admin_mutate", "change",
             device_managed=True, mfa=True, jit_grant=True,
             change_ticket=True), "ALLOW_ADMIN_CHANGE"),
    (Request("operator", "BASTION", "proxy_admin_mutate", "change",
             device_managed=True, mfa=True, jit_grant=False,
             change_ticket=True), "DENY"),
    (Request("compromised_app", "APP_WORKLOAD", "proxy_admin_status",
             "read"), "DENY"),
]

for request, expected in cases:
    observed = policy(request)
    assert observed == expected, (request, observed, expected)
    print(request.identity, request.resource, observed)
```

Result: all assertions pass when executed as written. Public clients reach only the **data plane**, monitoring reads only metrics, operators mutate only with MFA/JIT/ticket, and a compromised app remains **denied admin access**.

**Limitations:** This is simulated policy decision logic; it **does not simulate network reachability, HTTP routing, TLS, Kubernetes RBAC, socket privileges, or proxy implementations**. In production, conditions must be proven via verified identities and PEP logs.

### 22.3. Extension Exercises

1. Add a `device_posture_stale` state and deny mutations when posture is outdated.
2. Add source zone `GUEST` even if the user holds MFA: should direct admin access be opened?
3. Add a JIT grant TTL and verify denial once the grant expires.
4. Add `resource=health_minimal` allowing only the corresponding kubelet/LB health identity.
5. Add `proxy_admin_config_dump` requiring a higher role than basic admin read.
6. Model service identity using a certificate instead of a plain string account name.
7. Create a test where "monitoring_agent holds mutation privileges due to misconfig" and verify the test FAILS.
8. Simulate two proxy nodes with differing policy versions and block rollout on drift.
9. Add IPv6 paths to the inventory and compare positive/negative test coverage.
10. Distinguish cloud control-plane APIs from local admin ports and write separate IAM rules.

## 23. Field Verification in an Authorized Lab

This section performs **read-only actions strictly on managed endpoints**, without calling dangerous mutation/shutdown/debug APIs in live environments.

### 23.1. Checking Local Listeners on a Linux Lab Host

```bash
# Run only on authorized LAB hosts/containers; never scan the Internet.
ss -lnt

# If HAProxy UDS exists in the lab: inspect file/socket permissions.
ls -ld /run/haproxy
ls -l /run/haproxy/stats-readonly.sock

# Lab read-only Nginx stub_status:
curl --noproxy '*' --max-time 3 \
  http://127.0.0.1:8081/nginx_status

# Read-only metrics/health endpoint designated in the lab:
curl --noproxy '*' --max-time 3 \
  http://127.0.0.1:8404/stats
```

These commands **do not prove the endpoint is unreachable externally**. `ss` shows local sockets only; NAT, port-forwards, UDS mounts, ingress routes, or cloud control planes may still exist. Test from **authorized source zones in the lab** using approved methods.

### 23.2. Validating Nginx/HAProxy Configurations

```bash
# In the lab only, using appropriate config read permissions.
nginx -t

# Validate syntax prior to approving HAProxy changes in the lab.
haproxy -c -f ./haproxy-lab.cfg
```

`nginx -t` may read referenced files/secrets to validate config; run only with proper permissions. **Do not automatically reload/restart production** merely because a syntax test passes.

### 23.3. Inspecting Kubernetes Metadata Without Viewing Raw Secrets

```bash
# Only on authorized namespaces/clusters.
kubectl get pods -n lab -o wide
kubectl get services -n lab
kubectl get ingress -n lab
kubectl get networkpolicy -n lab

# Do not perform port-forwarding to admin sockets in basic labs.
# Review permissions for pods/portforward, pods/exec, secrets, and workloads
# through your organization's approved RBAC review workflow.
```

Checking a `ClusterIP` Service alone is insufficient to claim safety; examine **network policy enforcement, pod port bindings, and reachability from other workloads**.

### 23.4. Proper Definition of PASS/FAIL

- **PASS for allow cases:** authorized admins access permitted resources/actions through the bastion, with authentication and policy satisfied.
- **PASS for deny cases:** unauthorized sources are blocked at the PEP or denied authorization with evidence, not merely timing out.
- **INCONCLUSIVE:** probe times out while listener health is unknown, DNS/routing is broken, or the collector lacks logs.
- **FAIL:** unauthorized public/guest/workload sources can reach the API, or monitoring can perform mutations.
- **Availability FAIL:** hardening admin access unintentionally disrupts legitimate apps, the data plane, or valid probes.

For sources blocked at the network layer, timeouts/drops can occur; correlate with **firewall counters, route observations, and listener health**. For HTTP auth denials, `401/403` may appear; however, relying on a `403` on one path alone can leave other API routes open.

## 24. End-to-End Acceptance Matrix

| Case | Verification | Expected Outcome |
|---|---|---|
| Public data plane | Internet client → public HTTPS | Application operates normally |
| Public admin TCP | Internet client → admin IP:port | No route or blocked by policy |
| Guest admin | Guest VLAN → MGMT listener | Deny |
| BYOD/VPN user | Regular remote user → proxy admin | Deny even when VPN is connected |
| Authenticated read-only | Support via bastion → approved stats | Scoped read only, no mutation |
| Monitoring metrics | Collector identity → metrics | Read-only, no admin API access |
| Monitoring mutate | Collector → runtime control API | Deny |
| Admin runtime change | Operator MFA + JIT + ticket | Allow scoped action/target |
| JIT expired | Operator with expired grant → runtime mutate | Deny or terminate session |
| Unmanaged admin device | Admin role from non-compliant laptop | Deny/restricted per policy |
| Unknown SNI/default Host | Public VIP with unknown SNI/Host | Does not route to admin |
| Admin URL path rewrite | Public route accidentally rewrites to admin | Reject and audit |
| HTTP/2/3 path parity | Same origin over h2/h3/QUIC | Equivalent policy or out-of-scope protocols blocked |
| IPv6 management | Public/guest IPv6 → admin IPv6 | Deny identically to IPv4 |
| Admin socket permissions | Unprivileged local account → UDS | Deny outside authorized group |
| SSRF boundary | Untrusted workload → admin loopback/private | Network/process policy blocks path; safe lab testing |
| Host header spoof | Client self-asserts internal Host/XFF | Neither escalates privileges nor routes to control plane |
| PROXY protocol trust | Untrusted upstream | Forged source metadata rejected |
| Kubernetes Service | Admin container port omitted from public Service | No LB/NodePort/Ingress route |
| Kubernetes port-forward | Unauthorized user | Denied by Kubernetes API |
| Kubernetes secret access | Monitoring role → admin secret | Deny |
| Cloud IAM view | Read-only IAM principal → LB configuration | Necessary read-only access |
| Cloud IAM mutation | Read-only IAM principal → alter listener | Deny |
| Envoy admin config dump | Monitoring user → config introspection | Deny |
| HAProxy stats level | Read-only socket user → mutation command | Deny |
| Traefik insecure API | Production config review | No insecure public exposure enabled |
| LB health probe | Kubelet/LB → minimal health | Allowed from valid source, discloses no config |
| Proxy app health | After admin hardening | Application SLO within bounds |
| HA failover | Active drops, standby promotes | Isolation, IAM, listener policies unchanged |
| DR restore | Restore configuration backup | Does not re-expose public admin |
| Metrics availability | Valid collector scrapes after hardening | Scoped telemetry remains intact |
| Audit trail | Operator changes route | Traceable to principal/ticket/config/revision |
| Misconfiguration rollback | Public admin exposure detected | Scoped rollback keeping data plane healthy |
| Certificate rotation | New admin mTLS/TLS cert | Client verifies properly without skipping hostname check |
| Incident revoke | Admin credential leaked | Revoke token/session/port-forward and verify |

**A strong test suite includes both allowed and denied cases**; seeing a 404 on an admin URL through one public hostname does not prove every listener and route is isolated.

## 25. Anti-Patterns and Fixes

| Anti-Pattern | Risk | Fix |
|---|---|---|
| Admin dashboard sharing public VIP | Direct public attack surface | Dedicated private management entrypoint |
| Relying on a "secret admin URL" | Path leaks via logs/links/guessing | Authentication + authorization + isolation |
| Basic Auth alone over the Internet | Lacks MFA, RBAC, JIT, and session controls | IdP/PAM/ZTNA, private path, and read/write separation |
| One shared token for monitoring and admin | Monitoring compromise yields control-plane access | Separate scoped credentials |
| Client-supplied `X-Forwarded-For` as IP allowlist | Clients can spoof proxy headers | Trusted proxy chain and real-peer verification |
| Every VPN user reaches MGMT VLAN | One compromised account sees multiple admin APIs | Per-role/asset ZTNA, least-privilege firewall |
| Treating loopback bind as absolute security | SSRF, pod sharing, port-forward, local user risks | OS ACL/container isolation, egress policy |
| Opening `0.0.0.0` for exporter scraping | Exposes debug/config/control APIs | Private metrics endpoint/exporter |
| Granting metrics role admin socket privileges | Unnecessary privilege escalation | Runtime API level / read-only identity |
| Public default vhost → admin | Bypasses expected hostnames/paths | Default deny, separate mgmt listener |
| Locking down HTTP/1.1 only | HTTP/2/3 or QUIC takes another path | Policy parity and multi-protocol testing |
| Filtering IPv4 only | IPv6 admin listener remains open | Dual-stack firewall/config tests |
| "Safe" because public Ingress omits admin path | Service/port-forward/NodePort paths remain | Cluster network policy + RBAC + inventory |
| Cloud IAM with `*` permissions | Can alter LB/certs/policies without admin port | IAM least privilege, PAM/JIT, audit |
| App container mounts admin UDS | RCE/SSRF reaches control API | Separate processes/volumes/service accounts |
| Leaving debug/config dump public | Topology/cert/secret metadata disclosure | JIT admin only; redaction |
| Disabling TLS verify for admin APIs | Breaks server authentication | Proper PKI/SAN/CA and cert rotation |
| Assuming HTTP 403 on one route suffices | Other APIs or TCP sockets stay open | Full surface inventory + PEP tests |
| Runtime edits left out of config repo | Restart silently reverts security changes | GitOps/IaC reconciliation |
| Hardening primary node only | Failover/DR exposes admin | Test every node/region/standby |
| Blocking admin and breaking monitoring | Blind spots, higher MTTR | Separate metrics path and health tests |
| Logging tokens/cookies in audit logs | Turns SIEM into a secret store | Redaction, RBAC, retention |
| Disabling ports before checking data plane | Risks widespread outages | Scoped containment, change + rollback |

## 26. Review Questions and Answers

**Q1 — SSID and VLAN separation.** An HAProxy stats page binds only to `10.0.90.10` in the management VLAN, yet every laptop on the corporate VLAN has a route to it. Is isolation sufficient?

**Answer:** **No.** Private IPs/VLANs do not block traffic by themselves. Identity/zone-based firewalls/PEPs and tests proving only approved admin sources can reach it are required.

**Q2 — Nginx status.** An Nginx OSS instance uses `stub_status`. Should `stub_status` be assumed to be an API for modifying backends?

**Answer:** No. `stub_status` typically supplies connection metrics; Nginx OSS administration resides in configs/processes/OS, while other products provide distinct APIs.

**Q3 — Envoy admin.** Why does an admin interface on loopback still need container and SSRF protections?

**Answer:** Workloads sharing the host/pod network namespace or apps vulnerable to SSRF/RCE can reach loopback. Process isolation, UDS ACLs, and blocking untrusted apps from reaching control interfaces are necessary.

**Q4 — HAProxy socket.** A monitoring agent needs to read stats. Should it be granted a stats socket at `level admin`?

**Answer:** No. Grant only the **read-only** level needed along with proper OS permissions. Mutation tasks require separate identities/privileges with audit and JIT.

**Q5 — Basic Auth.** An Internet-facing dashboard uses Basic Auth over HTTPS. Does this satisfy access control design?

**Answer:** **Insufficient** for sensitive admin endpoints. Network path restrictions, strong authentication, role/action policies, device posture, and auditing are required—not just a password.

**Q6 — X-Forwarded-For.** The backend observes `X-Forwarded-For: 10.0.0.5` and treats it as an admin IP. Is this safe?

**Answer:** No, if the header is client-supplied or the proxy chain is unverified. Trust metadata only from verified upstreams and never equate an IP with user authorization.

**Q7 — Default vhost.** An admin endpoint has no public DNS entry, but the default HTTPS vhost forwards unmatched requests to admin. Is that dangerous?

**Answer:** Yes. Public clients can connect via IP/default route without needing official DNS records. Separate listeners and enforce default deny.

**Q8 — K8s port-forward.** No LoadBalancer Service exists for Envoy admin. Does that prevent everyone in the cluster from accessing it?

**Answer:** Not by default. ClusterIP Services, pod networking, hostNetwork, `pods/portforward` permissions, and socket namespaces must still be evaluated.

**Q9 — Cloud LB.** A managed load balancer has no public admin port. Do you still need to protect admin endpoints?

**Answer:** Yes. The cloud console/API and IAM form the **control plane** capable of altering listeners, targets, certs, and policies. RBAC, MFA, JIT, auditing, and guardrails are essential.

**Q10 — Read-only metrics.** Why should a read-only metrics endpoint still remain private?

**Answer:** It can disclose backend IPs, topology, tenant/traffic volumes, or software details. Only trusted collectors need read access; avoid public exposure without clear justification.

**Q11 — Revocation.** An operator token leaked and was deleted from the vault. Is access revoked?

**Answer:** Not necessarily. You must revoke the token at the issuer/PEP, terminate active sessions/port-forwards, rotate related credentials, and inspect logs.

**Q12 — False positive.** A public probe to admin times out, so an analyst marks "isolation PASS." Is that sufficient?

**Answer:** No. The listener might be down or misrouted. Positive tests from valid admin paths alongside PEP logs/route evidence are needed to prove correct denial.

**Q13 — Failover.** The primary proxy is hardened, but the standby uses an older backup config with `api.insecure` enabled. Acceptable?

**Answer:** No. Failover/DR becomes a path re-exposing the control plane. Enforce policy parity testing and IaC reconciliation across all nodes.

**Q14 — Client cert.** A monitoring agent holds a valid mTLS cert yet is permitted to call the admin mutate API. What must change?

**Answer:** mTLS authenticates identity without inherently scoping privileges. Separate the monitoring certificate/service identity and enforce read-only authorization.

**Q15 — Logs.** The audit log says "change succeeded," yet the backend still receives traffic as before. What should be checked next?

**Answer:** Check data-plane readback, routes/health/flows, config revisions, and whether a controller overwrote runtime state. An API response alone does not prove enforcement.

**Q16 — IPv6.** The firewall blocks public IPv4 to the dashboard while an IPv6 listener remains active. Is the security objective met?

**Answer:** No. Dual-stack policies must be verified and enforced across listeners and real network paths.

**Q17 — Health probes.** After blocking admin access, the LB repeatedly drops backends due to failing readiness probes. What is the takeaway?

**Answer:** **Separate a minimal probe endpoint** accessible only to the LB's proper identity and network path. Admin hardening must neither break availability nor re-open management APIs to restore health checks.

**Q18 — Admin access bypassing bastion.** A managed admin has MFA but calls the runtime API directly using a private IP on the corporate subnet. Should it be allowed?

**Answer:** Under the illustrative policy, **deny**, because routing via bastion/PAM is required. Valid identity does not override path requirements and approved JIT sessions.

## 27. Admin Endpoint Protection Checklist

- [ ] Inventory all **dashboards/APIs/sockets/metrics/health/debug/cloud control interfaces** and owners.
- [ ] Record listeners, FQDNs, SNIs, IP:ports, Unix sockets, IPv4/IPv6, and deployment nodes/regions.
- [ ] Distinguish read-only health/metrics, config introspection, and runtime mutation.
- [ ] Give **data plane and management plane** distinct paths, zones, and PEPs.
- [ ] Maintain zero admin listeners on public/wildcard interfaces unless formally vetted.
- [ ] Map zero admin APIs onto public default vhosts/Ingresses/Services/NodePorts.
- [ ] Enforce OS ACLs and container isolation on loopback/UDS; never treat localhost as absolute defense.
- [ ] Configure firewalls/VRFs/NetworkPolicies to deny Internet, guest, BYOD, IoT, and unauthorized app workloads.
- [ ] Provide admin access via bastion/VPN/ZTNA and risk-appropriate managed/compliant devices.
- [ ] Require named admin identities, strong MFA, RBAC, PAM/JIT, and session expiry.
- [ ] Restrict monitoring to necessary metrics/status reads with zero runtime mutation rights.
- [ ] Set proper privilege levels and file ownership on Runtime API sockets; never mount into unrelated apps.
- [ ] Configure `X-Forwarded-For`/`Forwarded`/PROXY protocol trust chains accurately.
- [ ] Never use SNI/Host/`:authority` as identity evidence or authorization.
- [ ] Prevent default virtual hosts/HTTP/2/3/QUIC/IPv6 from misrouting into admin interfaces.
- [ ] Mitigate SSRF from public workloads toward admin/private/loopback targets.
- [ ] Include `pods/portforward`, `pods/exec`, Secrets, and Service/Ingress edits in Kubernetes RBAC reviews.
- [ ] Apply least privilege, MFA/JIT, auditing, and policy-as-code to cloud IAM/service accounts.
- [ ] Verify health probes and metrics collectors work post-hardening without exposing admin functions.
- [ ] Enforce hostname/trust-chain verification, rotation, and revocation on admin TLS/mTLS channels.
- [ ] Keep secrets/tokens/private keys out of repos, diagnostics, and SIEM logs.
- [ ] Enforce config reviews, staged rollouts, canaries, rollbacks, and drift detection.
- [ ] Test both **allow and deny** across all sources and roles, rather than relying on HTTP status codes on one path.
- [ ] Validate production, staging, DR, HA/standby, and multi-region/edge nodes.
- [ ] Link audit records across principal → action → target → config revision → PEP outcome → ticket.
- [ ] Monitor exposure changes, unauthorized access, mutations, config drift, and telemetry drop-offs.
- [ ] Maintain an incident runbook for exposed admin APIs or compromised credentials.
- [ ] Periodically review unused status ports, debug endpoints, admin accounts, and expired exceptions.

## 28. References

- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): identity- and resource-based access, PDP/PEP, no implicit trust by network location.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): access control, configuration management, auditing, and system security.
- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): zoning/pathing and firewall policy.
- [NIST SP 800-61 Rev. 2 — Computer Security Incident Handling Guide](https://csrc.nist.gov/pubs/sp/800/61/r2/final): incident handling concepts, preparation, detection, and recovery (align with your organization's current procedures).
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): transport security and server authentication.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP authority, status codes, request semantics.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): streams, authority, and connection reuse.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP/3 protocol over QUIC.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): `Forwarded` header and proxy metadata semantics.
- [NGINX — ngx_http_stub_status_module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html): enabling basic status in Nginx OSS.
- [HAProxy Configuration Manual](https://docs.haproxy.org/): stats, Runtime API/sockets, and access levels (select the matching version documentation).
- [Envoy — Administration Interface](https://www.envoyproxy.io/docs/envoy/latest/operations/admin): admin endpoint groups and warnings on access privilege levels.
- [Traefik — API & Dashboard](https://doc.traefik.io/traefik/operations/api/): API/dashboard configuration and access modes.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): restricting pod traffic according to CNI capabilities.
- [Kubernetes — Role Based Access Control](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): controlling API permissions in the cluster.
- [OWASP — API Security Top 10](https://owasp.org/API-Security/): authorization, authentication, and API configuration risks.
- **Documentation for your active reverse proxy/load balancer, ingress controller, cloud IAM, and CNI:** features and syntax must be verified against the running version; configurations in this lesson are illustrative examples, not verbatim production templates.

**Remember:** **A proxy admin endpoint is a control surface with far broader privileges and blast radius than an ordinary web page.** Proper protection requires **inventorying every surface, avoiding public listeners, isolating the management plane, authenticating users and devices, separating read/mutate privileges, protecting sockets and secrets, blocking bypass paths, auditing changes, and testing both allow and deny paths in practice**. Security is confirmed only when **policies are genuinely enforced and the data plane stays healthy**.
