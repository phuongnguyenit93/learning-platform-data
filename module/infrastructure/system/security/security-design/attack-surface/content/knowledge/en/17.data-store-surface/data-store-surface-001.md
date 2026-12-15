# Database listener

## Learning Objectives

After this lesson, you can:

- Identify database listeners, bind addresses, ports, and protocols exposed by a database management system.
- Map connection paths from applications, administrators, proxies, and workloads to the database.
- Assess risks of public listeners, wildcard interface binding, IPv6, DNS, and failover endpoints.
- Design network segmentation, private endpoints, firewall rules, and source-based allowlists.
- Configure authentication, TLS, certificate verification, and least-privilege database accounts.
- Distinguish application listeners, administrative listeners, replication, cluster, metrics, and backup listeners.
- Monitor connections, authentication failures, configuration changes, and anomalous access.
- Test database listeners within an approved scope using safe, controlled methods.

## 1. What is a database listener?

A **database listener** is a component that listens for network or IPC connections to accept requests from clients, applications, or administrative services. A listener can be a database server process, proxy, gateway, or endpoint managed by a cloud platform.

When an application connects to a database, the target details typically include a hostname or IP, port, protocol, and security options. The listener accepts the connection, performs or forwards the authentication process, and then allows a database session to be established according to policy.

Common database management systems have default listeners or typical configurations such as:

| Database Engine | Common Protocol/Channel | Common Default Port |
|---|---|---:|
| PostgreSQL | PostgreSQL wire protocol over TCP | 5432 |
| MySQL | MySQL protocol over TCP | 3306 |
| MariaDB | MySQL-compatible protocol | 3306 |
| Microsoft SQL Server | TDS over TCP | 1433 |
| Oracle Database | Oracle Net Listener | 1521 |
| MongoDB | MongoDB wire protocol | 27017 |
| Redis | RESP over TCP | 6379 |
| Cassandra | CQL native transport | 9042 |

Ports may vary by configuration, proxy, managed service, or multi-instance deployment. Do not treat a default port as definitive proof of service type or security posture.

A database listener is part of the **data-store attack surface**. If a listener is reachable from an inappropriate network, lacks authentication, or allows untrusted clients to establish a session, data and dependent services can be impacted.

## 2. Why do database listeners need to be inventoried?

A system often has more listeners than a single primary database endpoint:

- Listener for production applications.
- Read replica or reporting listener.
- Administrative and maintenance listener.
- Replication or cluster listener.
- Metrics, health check, and monitoring listener.
- Backup, restore, or data migration listener.
- Proxy, connection pooler, or database gateway listener.
- Managed database and private endpoint listener.
- Temporary listener in staging, test, or disaster recovery.

If an organization only inspects the primary port, it may miss administrative listeners, replica endpoints, internal ports, or auxiliary services exposed unexpectedly.

### 2.1. Minimum Inventory

| Field | Content |
|---|---|
| Listener ID | Internal identifier |
| Database/service | Database engine and instance/cluster |
| Hostname/IP | Address used by clients |
| Bind address | Interface on which the process listens |
| Port/protocol | TCP/UDP port or IPC and protocol |
| Environment | Production, staging, development, or DR |
| Owner | Responsible team |
| Network zone | Public, private, data, management, or isolated |
| Allowed sources | CIDR, workload identity, or principal |
| Authentication | Client authentication mechanism |
| TLS policy | TLS version, CA, and client verification |
| Listener purpose | App, admin, replication, metrics, or proxy |
| Dependencies | Applications, proxies, replicas, and failover |
| Monitoring | Connection, authentication, and configuration events |
| Evidence/review | Evidence and review date |

The inventory should link each listener to the database instance, network security group, firewall, DNS record, owner, and actual consumers.

## 3. Database listeners in the network attack surface

A listener is the connection entry point to a data store. Related components typically include:

- Client application and workload identity.
- DNS resolver and service discovery.
- Firewall, router, security group, and network ACL.
- VPN, private link, or private endpoint.
- Load balancer, proxy, and connection pooler.
- Database listener and authentication layer.
- Database engine, replication, and storage.
- Monitoring, backup, and management plane.

~~~mermaid
flowchart LR
    A[Application workload] --> B[DNS / service discovery]
    B --> C[Firewall / network policy]
    C --> D[Private endpoint or proxy]
    D --> E[Database listener]
    E --> F[Authentication and TLS]
    F --> G[(Database engine)]
    H[Admin workstation] --> I[VPN / bastion]
    I --> C
    G --> J[Replication / backup]
    G --> K[Audit and monitoring]
~~~

The diagram shows a reference model. In some systems, clients connect directly to the listener; in others, traffic must pass through a proxy or private endpoint. Document clearly where TLS is terminated and which principals can open sessions.

### 3.1. Mapping Questions

- Which listeners are open, and which process owns each socket?
- Does the listener bind on loopback, a private interface, a public interface, or a wildcard?
- Which subnets or parts of the Internet can reach the port?
- Do IPv4 and IPv6 have the same policy?
- Is there a proxy, NAT, load balancer, or tunnel in between?
- Which applications are permitted to connect?
- Through which path do administrators access the database?
- Which listeners are used by replication, monitoring, and backup?
- Are authentication and TLS mandatory?
- Are there failover endpoints or stale DNS aliases?

## 4. Bind addresses and network interfaces

The bind address determines which address/interface the listener accepts connections on.

Common cases:

- 127.0.0.1: listens only on IPv4 loopback.
- ::1: listens only on IPv6 loopback.
- A specific private IP: listens on the selected interface.
- 0.0.0.0: listens on all IPv4 interfaces.
- The `::` address listens on all IPv6 interfaces; dual-stack behavior depends on the operating system and socket configuration.

### 4.1. Binding on All Interfaces

Wildcard binding may be necessary for containers or servers with multiple interfaces, but it increases the chance that the listener accepts connections over an unintended interface. Firewalls and network policies must restrict the actual sources.

Do not assume 0.0.0.0 automatically means public Internet; reachability also depends on routing and firewalls. However, it is a configuration that requires careful review.

### 4.2. Binding on Loopback

Loopback is appropriate when the client and database proxy share the same host or when only local agents are permitted to connect. If applications on other nodes need access, use a private interface or an explicitly designed proxy.

### 4.3. IPv6

A listener checked only for IPv4 may still accept IPv6 connections. Inspect IPv6 addresses, routes, firewalls, security groups, and DNS AAAA records. Do not assume IPv4 policies automatically apply to IPv6.

### 4.4. Bind Addresses Do Not Replace Firewalls

A bind address reduces the interfaces accepting connections, but it does not fully express network paths. Combine bind policies with firewalls, security groups, network policies, and verification from legitimate source zones.

## 5. Port and protocol exposure

A port is a connection routing point, not a security mechanism. Changing the default port may reduce some simple scanning connections, but it does not prevent unauthorized access if the listener remains open.

### 5.1. Open Only Necessary Ports

- Allow only identified application and service sources.
- Do not open database listeners to the entire internal network unnecessarily.
- Separate administrative ports from application ports when supported by the platform.
- Do not leave unauthenticated debug or metrics ports reachable from untrusted zones.
- Remove temporary firewall rules after completing migration or troubleshooting.

### 5.2. Do Not Rely on Port Numbers to Identify Services

A port may be changed or used by a proxy. The inventory should verify the process, protocol, and service owner. Use configuration data or approved administrative tools to confirm.

### 5.3. TCP and Unix Domain Sockets

Some databases support Unix domain sockets or named pipes in addition to TCP. Local channels still require file permission, group membership, and process access controls. Access to the socket can allow database login under local authentication settings.

## 6. Network segmentation and firewalls

Databases usually store critical data and therefore belong in a controlled network zone. Only workloads and operators with a business need should be able to connect to the listener.

### 6.1. Network Zoning

A common model:
- Public zone: frontend or API gateway.
- Application zone: business workloads.
- Data zone: databases and caches.
- Management zone: bastion, admin workstations, and control tooling.
- Backup/replication zone: restricted backup or synchronization flows.

The actual model depends on architecture, but clear boundaries must exist between untrusted clients, application workloads, and data stores.

### 6.2. Firewall Allowlists

Prefer specific source allowlists instead of arbitrarily broad network ranges. Review both inbound and outbound traffic:
- Inbound to the database listener.
- Outbound from the database to replicas, backup, DNS, KMS, or monitoring.
- Traffic between database nodes in a cluster.
- Traffic from proxies and connection poolers.

### 6.3. Stateful Firewalls and Network ACLs

Understand the difference between stateful security groups and stateless network ACLs per cloud provider. When modifying rules, verify both request and response directions, ephemeral ports, and routes.

### 6.4. Egress Control

Database servers rarely need arbitrary Internet connectivity. Restricting outbound traffic helps reduce the risk of exfiltration, tool downloads, or unintended access to metadata services.

### 6.5. Network Policies in Kubernetes

If the database runs in Kubernetes or client workloads run inside a cluster, NetworkPolicy or an equivalent mechanism can restrict which pods may connect to the listener. Verify that the CNI actually enforces policies and that rules cover both ingress and egress.

## 7. Public exposure and unauthenticated databases

A database listener may become exposed due to:
- Security groups allowing 0.0.0.0/0 or ::/0.
- Wildcard database binding on a host with a public IP.
- Unrestricted Kubernetes Services of type LoadBalancer or NodePort.
- A public IP attached to a managed database.
- A proxy or bastion forwarding ports too broadly.
- Temporary firewall rules never removed.
- Public DNS pointing to an unintended endpoint.

### 7.1. Risks

- Fingerprinting database version and type.
- Testing weak or reused credentials.
- Exploiting authentication flaws or service vulnerabilities.
- Reading, modifying, or deleting data if authorized.
- Opening sessions that exhaust connection pools.
- Abusing administrative or replication features.
- Using the database as a pivot point into internal networks.

### 7.2. Do Not Rely on Hostname Secrecy

Hard-to-guess hostnames, non-default ports, or unpublished IPs do not replace network access control and authentication.

### 7.3. Handling Public Exposure

When unintended public listener exposure is discovered:
1. Record the endpoint, rule, owner, timestamp, and detection source.
2. Identify the database, data, and accounts involved.
3. Preserve audit logs, connection logs, and configurations.
4. Narrow network access per the incident procedure.
5. Inspect authentication failures, sessions, and anomalous queries.
6. Rotate credentials if there are signs of exposure.
7. Check replicas, backups, and downstream copies.
8. Fix guardrails and retest from all network zones.

## 8. Authentication for database listeners

TLS protects the transport channel but does not replace client authentication. Listeners must require an authentication mechanism suited to the database and threat model.

Common mechanisms:
- Password authentication.
- SCRAM or equivalent challenge-response mechanisms.
- Certificate-based authentication.
- Kerberos or integrated authentication.
- Short-lived provider IAM/database tokens.
- mTLS combined with database identity mapping.
- Unix socket peer authentication for local access.

### 8.1. Do Not Use Shared Accounts

Each application or workload should have a distinct database identity. Separate read, write, migration, reporting, and administrative accounts. Separate credentials help restrict privileges and improve traceability.

### 8.2. Password Policy

Use random secrets of sufficient length that are unique per service. Do not store passwords in source code, images, logs, or unprotected configuration files. Use a secret manager and policy-driven rotation.

### 8.3. Default and Anonymous Accounts

Disable or change unnecessary default accounts. Remove anonymous accounts if supported by the database and not approved for operations. Never allow unauthenticated database connections merely because the listener resides in a private subnet.

### 8.4. Brute-Force and Connection Abuse

Monitor authentication failures, account lockouts, connection rates, and connection sources. Rate limits or firewall controls must balance protection with application resilience and connection pool behavior.

### 8.5. Local Authentication

Peer or trust authentication based on local users/processes can fit certain scenarios, but requires verifying OS accounts, groups, and socket permissions. Never extend trust rules across the network.

## 9. Database accounts and authorization

After the listener authenticates a client, the database engine enforces the database principal's privileges.

Separate:
- Database connection privileges.
- Read privileges on schemas/tables/views.
- Write and data modification privileges.
- Privileges to create schemas, functions, or extensions.
- User/role administration privileges.
- Backup, replication, and maintenance privileges.

### 9.1. Least Privilege

Normal applications should not use superuser or database owner accounts. Grant permissions only on required schemas/tables and separate migration privileges from runtime accounts.

### 9.2. Administrative Privileges

DBA and cloud database administrator accounts should use personal identities or privileged access workflows, MFA, and auditing. Do not embed DBA credentials in applications.

### 9.3. Role Inheritance

Inspect role memberships, groups, inherited privileges, and permissions granted via other roles. An account may hold broader effective privileges than direct grants suggest.

### 9.4. Service Account Lifecycle

When a workload is decommissioned or changes owner, revoke old database identities and credentials. Periodically review inactive accounts.

## 10. TLS and encrypting database connections

Database connections may carry personal data, tokens, queries, and query results. When traversing untrusted networks, TLS helps protect confidentiality and integrity.

### 10.1. Enforce TLS Where Appropriate

Configure both the database listener and clients to require TLS on paths needing protection. Do not merely enable TLS server-side while letting clients fall back to plaintext if policy requires mandatory encryption.

### 10.2. Certificate Verification

Clients must verify:
- The certificate chain up to a trusted CA.
- Hostname/SAN matching the endpoint.
- Certificate validity period.
- Key usage and extended key usage.
- Certificate rotation and trust updates.

Encryption-only modes that do not verify hostnames or CAs may fail to prevent connections to an impersonating server.

### 10.3. Client Certificates and mTLS

Some databases support client certificate authentication. Map certificate identities to database roles or principals and restrict privileges. A valid certificate must not automatically grant administrative permissions.

### 10.4. TLS Termination at Proxies

If a proxy terminates TLS and connects in plaintext to the database, the proxy-to-database segment is unprotected by TLS. Evaluate the trust boundary and enable re-encryption when required by the threat model.

### 10.5. Protocols and Ciphers

Use modern TLS versions and cipher policies supported by the runtime. Disable legacy SSL/TLS versions and deprecated algorithms per baseline. Verify compatibility prior to rollout.

## 11. DNS, hostnames, and service discovery

Applications typically use DNS names rather than static IPs. DNS facilitates failover and service discovery, but misconfigured records or resolvers can route connections to the wrong target.

Verify:
- A/AAAA records and TTLs.
- CNAMEs and aliases.
- Split-horizon DNS.
- Search domains and internal resolvers.
- Read replica endpoints.
- Failover records.
- Private hosted zones.
- Stale DNS records after database deletion or migration.

### 11.1. Hostname Verification

TLS clients must verify the actual hostname used to connect. If a DNS alias changes, certificate SANs and client configurations must be updated accordingly.

### 11.2. DNS Spoofing and Routing

In threat models with untrusted networks, evaluate the risk of DNS spoofing or traffic redirection. Proper TLS hostname verification and trust chains detect connections to spoofed endpoints, though DNS and networking still require protection.

### 11.3. Endpoint Failover

Failover endpoints may point to another region, replica, or instance. Ensure the fallback endpoint enforces the same authentication, TLS, network allowlists, and monitoring policies.

## 12. Database proxies and connection poolers

Proxies or poolers can manage connections, multiplexing, routing, and authentication.

Examples:
- PgBouncer for PostgreSQL.
- ProxySQL for MySQL.
- Cloud database proxies or managed connection gateways.
- TCP load balancers or service mesh proxies.

### 12.1. Proxy Risks

- Public or overly broad proxy listener bindings.
- Shared database credentials held by the proxy.
- Backend authentication bypassed due to misconfigured trust rules.
- TLS enabled only for client-to-proxy connections.
- Unprotected admin consoles or metrics ports.
- Connection pools improperly sharing session state.
- Proxy logs containing queries or credentials.

### 12.2. Separating Client and Backend Identities

When a proxy authenticates clients and connects to the database using a shared account, the database may not distinguish individual end users. Maintain audit mappings across client identity, application identity, and backend sessions.

### 12.3. Protecting Admin Interfaces

Allow proxy administration only from the management network. Do not leave admin or metrics ports reachable from client applications or the Internet.

## 13. Administrative listeners and auxiliary ports

A database ecosystem may open multiple listeners or endpoints beyond the primary query port:

- Admin consoles or management APIs.
- Metrics exporters and health endpoints.
- Replication or cluster communication.
- Backup/restore services.
- Debug, profiling, or diagnostic interfaces.
- Database proxy admin ports.
- Cloud control plane endpoints.

These ports can leak sensitive details or allow configuration changes. Each listener needs its own owner, purpose, authentication, and network policy.

### 13.1. Metrics Endpoints

Metrics can reveal hostnames, database names, versions, query workloads, connection counts, or tenant labels. Restrict scrape sources and never expose unauthenticated metrics to public networks.

### 13.2. Health Endpoints

Health checks should return minimal information. Do not let health endpoints expose connection strings, credentials, schemas, or detailed query errors.

### 13.3. Debug Endpoints

Disable debug/profiling when not needed. If enabled temporarily, restrict duration, access sources, and auditing.

## 14. Replication, clustering, and failover listeners

Database clusters may use separate listeners for replication, consensus, node membership, or inter-node traffic.

Risks:
- Replication ports open to unnecessary networks.
- New nodes joining the cluster without proper verification.
- Overly broad replication credentials.
- Unencrypted internal traffic.
- Split-brain or erroneous failover.
- Replica endpoints allowing unauthorized writes.
- Replication logs leaking data or topology.

### 14.1. Traffic Separation

Separate client traffic, management traffic, and replication traffic when supported by the architecture. Use dedicated firewall rules for valid nodes/members.

### 14.2. Node Authentication

Use certificates or dedicated identity mechanisms for cluster members. Do not rely solely on IP addresses, as IPs can change or be reused.

### 14.3. Read Replicas

Read replicas still contain sensitive data. Apply authentication, TLS, network policies, and auditing equivalent to the source database. Do not treat replicas as less critical copies.

### 14.4. Failover

During failover, verify certificates, policies, DNS, logging, and access controls on the new endpoint. Periodically test failover in an approved environment.

## 15. Managed databases and cloud private endpoints

Managed databases reduce operational overhead for certain components, but do not eliminate network and identity configuration responsibilities.

Elements to verify:
- Public accessibility flag.
- VPC/VNet/subnet placement.
- Security groups and firewall rules.
- Private endpoints or private service connections.
- DNS zones and endpoint hostnames.
- Database authentication and IAM integration.
- TLS enforcement.
- Backup, replica, and cross-region configurations.
- Admin/control plane permissions.
- Provider maintenance and certificate rotation.

### 15.1. Private Endpoints

Private endpoints allow clients to connect over a provider or organizational private network. Verify that DNS resolves to the private IP and that no unintended public path exists.

### 15.2. Public Access Exceptions

If a database requires public access for partners, restrict source IPs or identities, enforce TLS and strong authentication, and document the owner, purpose, and review expiration. Do not enable public access simply to avoid configuring VPN/private connectivity.

### 15.3. Cloud Control Plane vs. Data Plane

Permissions to modify firewalls, enable public access, reset passwords, or delete databases belong to the control plane. Permissions to query data belong to the data plane. Audit both.

## 16. Databases in Kubernetes

Databases may run in Pods or StatefulSets, or be accessed by workloads inside a cluster.

Review:
- Service types ClusterIP, NodePort, or LoadBalancer.
- Service selectors and EndpointSlices.
- NetworkPolicy ingress/egress.
- Headless services and DNS records.
- StatefulSets, persistent volumes, and storage classes.
- Secret mounts and service accounts.
- Sidecar proxies or service meshes.
- Node placement and host networking.

### 16.1. Service Exposure

Internal databases typically do not require NodePort or public LoadBalancers. Prefer ClusterIP or private endpoints where appropriate, and restrict source namespaces and pods using NetworkPolicy.

### 16.2. StatefulSets and Pod Identity

Ensure each database Pod has appropriate identity and volume bindings. Do not share administrative credentials between applications and the database operator.

### 16.3. Service Mesh

If using an mTLS service mesh, verify that database clients and database endpoints are properly supported. Do not assume mesh sidecars automatically secure database protocols or authentication.

### 16.4. NodePort and hostNetwork

These configurations can expose listeners via node IPs or the host network. Use only when required and restrict access sources.

## 17. Specific database engines and listener configurations to watch

The examples below serve as review checkpoints, not instructions for direct production changes. Parameter names and semantics may differ across versions.

### 17.1. PostgreSQL

Items to inspect:
- listen_addresses: interfaces on which the server listens.
- port: TCP port.
- pg_hba.conf: authentication rules by database, user, address, and method.
- ssl: enables TLS.
- hostssl: rules requiring SSL in host-based authentication.
- password_encryption: password verifier storage mechanism.
- Role membership and replication privileges.

Do not use broad rules allowing all databases/users/addresses without justification. Review rule ordering and scope in pg_hba.conf.

### 17.2. MySQL and MariaDB

Items to inspect:
- bind_address: listening interface.
- port: TCP port.
- require_secure_transport: requires secure connections when supported by the version.
- tls_version: permitted TLS versions.
- Account host patterns: allowed login host scopes.
- User privileges and authentication plugins.

Do not use wildcard host patterns for accounts unnecessarily. Distinguish local, application subnet, and administrative accounts.

### 17.3. Microsoft SQL Server

Items to inspect:
- TCP/IP protocol and static/dynamic ports.
- SQL Server Browser if enabled.
- Windows Authentication or SQL Authentication.
- Force Encryption and certificate configuration.
- Firewall rules for instances and management.
- SQL Server Agent, DAC, and auxiliary endpoints.

Do not expose SQL Browser or management ports to broad networks unnecessarily.

### 17.4. MongoDB

Items to inspect:
- net.bindIp or corresponding bind configuration.
- net.port.
- security.authorization.
- TLS mode and CA/certificate settings.
- Replica set authentication and keyfile/x.509.
- Roles and database users.
- Monitoring/diagnostic endpoints.

Never run MongoDB with authorization disabled on networks reachable from untrusted clients.

### 17.5. Redis

Redis is often used as a cache or data store, yet may hold sessions, tokens, queues, and sensitive data.

Items to inspect:
- bind and protected mode.
- Authentication/ACL users.
- TLS listener if supported.
- Command permissions and dangerous administrative commands.
- Replication credentials.
- Sentinel/cluster bus and auxiliary ports.
- Network allowlists.

Never expose Redis directly to the Internet. Restrict listeners, require appropriate authentication and TLS, and distinguish standard cache permissions from administrative permissions.

### 17.6. Oracle Database

Items to inspect:
- Oracle Net Listener and listener.ora.
- TCP ports and service name endpoints.
- TCPS/TLS and wallet/certificates.
- Listener administration.
- Database service registration.
- Authentication and DBA privileges.
- RAC/cluster interconnect and node communication.

Protect listener administration and management endpoints separately from client connections.

## 18. Connection pooling and connection limits

A listener can be overwhelmed by excessive connections or long-lived sessions. Connection pools help reuse connections, but can create resource concentration points.

Controls needed:
- Maximum connections per application/service.
- Pool size and queue length.
- Connection timeout and idle timeout.
- Statement timeout and transaction timeout.
- Retry/backoff when the database is unavailable.
- Connection leak and session cleanup handling.
- Fairness across tenants or workloads.
- Limits on administrative and monitoring sessions.

### 18.1. Connection Exhaustion

A buggy or abused client can open many connections, preventing legitimate applications from connecting. Apply rate controls, pool limits, and baseline-based alerting.

### 18.2. Retry Storms

During database slowdowns or failovers, many clients may retry simultaneously. Use exponential backoff, jitter, circuit breakers, and retry caps to reduce burst load.

### 18.3. Session Timeouts

Set idle/session timeouts appropriate for the application. Avoid closing valid sessions prematurely, while preventing inactive sessions from holding resources indefinitely.

## 19. Logging, auditing, and anomaly detection

Listeners and database engines provide several types of telemetry:

- Connection accept/reject events.
- Authentication success/failure events.
- Client addresses and database users.
- TLS versions or certificate identities if available.
- Connection counts, durations, and idle sessions.
- Policy-driven query audits.
- Privilege changes and account lifecycles.
- Configuration changes.
- Listener start/stop or port changes.
- Replication, failover, and cluster events.

### 19.1. Signals to Monitor

- A listener starts binding on a new interface.
- Public firewall rules or security groups change.
- Authentication failures spike from a source.
- An account connects from an unfamiliar subnet or workload.
- Connection counts spike abnormally.
- Administrative accounts log in outside normal schedules.
- TLS is downgraded or clients skip certificate verification.
- New replicas or cluster members appear.
- Audit logging is disabled.
- A database proxy opens additional ports or switches backends.

### 19.2. Protecting Logs

Never log passwords, tokens, or full connection strings. Query logs may contain personal data or business secrets; apply masking, access controls, and retention policies.

### 19.3. Time Synchronization

Synchronize clocks across apps, proxies, databases, and network devices for accurate event correlation. Record timestamps in a consistent standard with clear timezones.

## 20. Managing listener configuration and changes

Changes to bind addresses, ports, firewalls, certificates, or authentication can alter the attack surface and cause service disruption.

A change process should include:
- Request and business justification.
- Owner and approver.
- Affected listeners/endpoints.
- Source CIDRs and service identities.
- TLS/authentication requirements.
- Impact on clients, replicas, and monitoring.
- Rollback plan.
- Post-deployment validation.
- Expiration for exceptions or temporary firewall rules.

Use configuration management or infrastructure as code where appropriate. Review drift between desired and running configurations.

## 21. Responding when a database listener is exposed or compromised

### Step 1: Confirm the Endpoint

Record the database, hostname/IP, port, protocol, owner, cloud account, network path, and detection time.

### Step 2: Preserve Evidence

Collect firewall/security group rules, listener configs, authentication logs, connection logs, database audits, proxy logs, and change history. Protect evidence from modification or deletion.

### Step 3: Containment

With the incident commander:
- Narrow network access or temporarily close the exposed listener.
- Block unauthorized sources.
- Revoke potentially compromised sessions and credentials.
- Restrict administrative or proxy access.
- Isolate related replicas or auxiliary endpoints if involved.
- Do not delete logs or databases before impact assessment.

### Step 4: Assess Access

Identify potentially affected principals, source IPs, sessions, databases, objects, and queries. Check for data reads/writes/deletions, privilege escalation, and signs of exfiltration.

### Step 5: Remediation

- Fix bind addresses and firewall rules.
- Enforce authentication and TLS policies.
- Restrict database roles and service accounts.
- Rotate credentials/certificates.
- Update proxies, DNS, and failover endpoints.
- Enable missing logging/alerts.
- Patch the database engine or proxy if needed.

### Step 6: Recovery

Verify connectivity for legitimate workloads, replication, backups, and failover. Confirm the listener accepts only approved sources.

### Step 7: Lessons Learned

Update the inventory, network diagrams, owners, baselines, and firewall review processes. Add automated checks to detect public listeners or bind drift.

## 22. Controlled database listener testing procedure

### Step 1: Confirm Scope

Record hostnames/IPs, ports, databases, environments, source networks, test principals, timing, and permitted actions. Do not scan or attempt logins on out-of-scope databases.

### Step 2: Gather Configuration

Obtain listener configs, bind addresses, ports, firewall/security group rules, DNS, proxies, authentication, and TLS policies. Prefer read-only access.

### Step 3: Inspect Host Sockets

Verify the process owning each listener, its bind address, and port. Compare against the inventory and desired configuration.

### Step 4: Verify Network Paths

From approved source networks, verify:
- Legitimate workloads can connect.
- Unauthorized networks cannot reach the listener.
- IPv4 and IPv6 comply with policy.
- No public paths exist outside approved exceptions.

### Step 5: Verify Authentication

Use a dedicated test account to confirm valid connections succeed and unauthorized accounts are rejected. Do not test default passwords or other users' credentials.

### Step 6: Verify TLS

Confirm clients require TLS, validate certificate chains and hostnames, and reject untrusted certificates. Check both client-to-proxy and proxy-to-database paths.

### Step 7: Verify Database Privileges

Use the test account to confirm access is limited to granted databases/schemas/tables. Perform no destructive operations or production data modifications.

### Step 8: Check Auxiliary Listeners

Review admin, metrics, replication, cluster, backup, and debug endpoints. Verify owners, authentication, and network scope.

### Step 9: Verify Monitoring

Generate a test connection and an approved failed authentication event to confirm logs/alerts trigger. Do not cause large volumes of failed logins or connection floods.

### Step 10: Record Evidence

Record listener ID, source zone, timestamp, test principal, TLS result, status, and owner. Redact credentials, connection strings, and sensitive data.

## 23. Read-only inspection command examples

The following commands illustrate inspecting listeners and configurations in an approved environment. They do not replace policy or authorization reviews.

On Linux, view TCP listeners and processes:

~~~bash
ss -lntp
~~~

Filter a common PostgreSQL port:

~~~bash
ss -lntp | grep ':5432'
~~~

On Windows PowerShell, view TCP listeners:

~~~powershell
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Identify a process by PID on Windows:

~~~powershell
Get-Process -Id 1234
~~~

Check PostgreSQL readiness from an authorized client:

~~~bash
pg_isready -h db.internal.example -p 5432
~~~

Check MySQL connectivity using a client with a test account:

~~~bash
mysqladmin --host=db.internal.example --port=3306 --user=healthcheck --connect-timeout=3 ping
~~~

View Kubernetes Services in an authorized namespace:

~~~bash
kubectl get services,endpoints,endpointslices -n application-namespace
~~~

These commands require appropriate permissions, and output may reveal addresses, processes, or topology. Redact sensitive data before saving reports. Do not use these commands to scan beyond approved scope.

## 24. Practical example: application connecting to a PostgreSQL private endpoint

A web application runs in an application subnet and accesses a managed PostgreSQL database via a private endpoint. DBAs connect via VPN and a bastion. The database has a read replica serving reporting.

Assessment workflow:

1. **Mapping:** identify the app subnet, private DNS, private endpoint, primary database, replica, bastion, and firewalls.
2. **Listener:** verify the database has no public accessibility outside exceptions; listeners accept only required application, bastion, and replication sources.
3. **DNS:** confirm hostnames resolve to private addresses from workloads with no stale records.
4. **Authentication:** applications use distinct database roles; DBAs use personal identities and MFA through the administrative path.
5. **TLS:** clients verify CA and hostname; replicas and proxies follow equivalent policies.
6. **Authorization:** app roles hold privileges only on required schemas; reporting roles can read only granted data.
7. **Network:** firewalls separate app, management, and replication traffic.
8. **Monitoring:** log connections, authentication failures, admin activity, and listener configuration changes.
9. **Failover:** test that failover endpoints retain private DNS, valid certificates, and proper policies.
10. **Evidence:** record listener inventory, source allowlists, certificate fingerprints, and test connection results.

The desired outcome is that the database accepts connections only from legitimate workloads and operators, every session is authenticated, traffic is protected, and failover endpoints preserve the same baseline.

## 25. Sample database listener inventory

Illustrative metadata example:

~~~yaml
listener_id: CUSTOMER-DB-PRIMARY-01
database:
  engine: postgresql
  instance: customer-primary
  environment: production
network:
  hostname: db.internal.example
  port: 5432
  protocol: tcp
  bind_address: private_interface
  exposure: private_endpoint
  allowed_sources:
    - application-subnet
    - approved-bastion
    - replication-subnet
authentication:
  method: individual_service_roles
  default_accounts_reviewed: true
  least_privilege: enforced
tls:
  required: true
  hostname_verification: required
  trusted_ca: approved-database-ca
  client_certificate: as_required
purpose:
  application: enabled
  administration: bastion_only
  replication: restricted
monitoring:
  connection_events: enabled
  authentication_failures: enabled
  configuration_changes: enabled
  listener_drift: monitored
owner: data-platform
review_date: "2027-05-01"
~~~

Values are illustrative only. A real inventory must reflect configurations, principals, network paths, and policies confirmed by the owner.

## 26. Common mistakes

**Assuming a private subnet is sufficient:** compromised workloads or overly broad internal rules can still reach the database.

**Binding wildcard without review:** listeners may accept connections on unintended interfaces.

**Checking only IPv4:** IPv6 may create an unprotected access path.

**Changing ports as a substitute for authorization:** ports are not an authentication or access-control mechanism.

**Opening databases to the entire VPC:** allowlists must reflect actual workloads and sources.

**Using superuser accounts in applications:** increases blast radius if credentials leak.

**Disabling TLS for internal traffic:** internal networks can still face eavesdropping or traffic redirection.

**Encrypting without verifying certificates:** clients may connect to impersonating servers.

**Trusting proxies while ignoring backend hops:** the proxy-to-database segment may lack encryption or authentication.

**Forgetting auxiliary listeners:** admin, metrics, replication, and debug ports can expose administrative paths.

**Not testing DNS failover:** fallback endpoints may lack certificates, firewalls, or logging.

**Enabling temporary public access and forgetting it:** exceptions require an owner, expiration, and monitoring.

**Enabling only control-plane auditing:** insufficient to know who connected or read data.

**Treating read replicas as less sensitive:** replicas usually contain data similar to the primary and require equivalent protection.

## 27. Database listener review checklist

- [ ] Inventoried primary, replica, admin, metrics, replication, and proxy listeners.
- [ ] Each listener has hostname/IP, port, protocol, owner, and purpose.
- [ ] Bind addresses include only necessary interfaces.
- [ ] IPv4 and IPv6 reviewed separately.
- [ ] Public exposure blocked or governed by an approved exception.
- [ ] Firewalls/security groups use specific source allowlists.
- [ ] App, management, replication, and backup traffic are separated.
- [ ] DNS, CNAMEs, private zones, and failover endpoints reviewed.
- [ ] Authentication is mandatory and default accounts are addressed.
- [ ] Workloads use distinct database identities and least privilege.
- [ ] Superuser accounts are not used in normal applications.
- [ ] TLS is enforced per policy.
- [ ] Clients verify certificate chains and hostnames.
- [ ] Proxy-to-database hops are protected.
- [ ] Admin and metrics listeners have dedicated authentication and network scopes.
- [ ] Replication nodes and credentials are verified.
- [ ] Connection pools, rates, and timeouts have limits.
- [ ] Managed database public access and private endpoints inspected.
- [ ] Kubernetes Services and NetworkPolicies do not unintentionally expose listeners.
- [ ] Connection, authentication, and configuration events are logged.
- [ ] Logs contain no passwords, tokens, or full connection strings.
- [ ] Alerts exist for new listeners, bind drift, and public rule changes.
- [ ] Incident response procedure exists for exposed listeners.
- [ ] Testing from valid and invalid sources is documented with evidence.
- [ ] Owners, exception expirations, and review schedules are up to date.

## 28. Conclusion

Database listeners are the connection entry points to data stores and directly affect data protection. The attack surface spans bind addresses, ports, IPv4/IPv6, DNS, firewalls, private endpoints, proxies, authentication, TLS, database roles, administrative listeners, replication, and monitoring.

Secure design requires opening listeners only to workloads and operators with a legitimate need, using clear allowlists and segmentation, enforcing authentication, verifying TLS at both clients and intermediate hops, and separating application privileges from administrative privileges. Inventories and monitoring must cover auxiliary listeners, failover endpoints, and data-plane connection events. Controlled testing from multiple network zones using dedicated principals confirms actual access paths match policy.

## Key Terms

- **Database listener:** component listening for connections to a database.
- **Bind address:** address/interface on which a process listens.
- **Wildcard bind:** configuration listening on all applicable interfaces.
- **Network segmentation:** dividing a network into zones with distinct access permissions.
- **Private endpoint:** endpoint accessing a service over a private network.
- **Database proxy:** intermediary receiving and forwarding database connections.
- **Connection pooler:** component managing and reusing database connections.
- **mTLS:** mutual TLS, two-way certificate-based authentication.
- **Least privilege:** granting only the minimum required permissions.
- **Replication listener:** listener serving data synchronization between database nodes.
- **Failover endpoint:** endpoint used when failing over to a standby instance/region.
- **Data plane:** plane executing connections and data queries.
- **Control plane:** plane managing configurations, permissions, and resources.
- **Connection exhaustion:** condition where available connections are depleted.
- **NetworkPolicy:** Kubernetes policy restricting traffic to/from Pods.
